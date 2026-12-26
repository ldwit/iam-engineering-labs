#!/usr/bin/env python3
"""A pretend Okta that runs on your own computer, for practice and for tests.

  python3 01-okta-lifecycle/mock_okta.py

It copies the parts of the Okta API this project uses, including the rules that
catch people out: only ACTIVE users can be suspended, only deactivated users can
be deleted, long lists come in pages, and there is a limit on requests. It keeps
everything in memory, so stopping it (Ctrl+C) wipes it clean. It is not Okta:
passing here means the logic is right, not that your tenant is set up correctly.
"""

from __future__ import annotations

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

TOKEN = "mock-token"
PAGE_SIZE = 5  # tiny on purpose, so paging is always exercised


class MockOkta(ThreadingHTTPServer):
    def __init__(self, port: int = 0, rate_limit_every: int = 0, email_domain: str = ""):
        super().__init__(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server_address[1]}"
        self.rate_limit_every = rate_limit_every  # answer 429 to every Nth request
        self.email_domain = email_domain  # like a free org: refuse emails at any other domain
        self.requests: list[str] = []
        self.users: dict[str, dict] = {}
        self.groups: dict[str, dict] = {}
        self.membership: dict[str, set[str]] = {}
        self.next_id = 1
        self.add_user({"login": "svc-iam-automation@iamlab.example"})

    def new_id(self, prefix: str) -> str:
        self.next_id += 1
        return f"{prefix}{self.next_id:06d}"

    def add_user(self, profile: dict, status: str = "ACTIVE") -> dict:
        user = {"id": self.new_id("00u"), "status": status, "profile": profile}
        self.users[user["id"]] = user
        return user


class Handler(BaseHTTPRequestHandler):
    server: MockOkta

    def log_message(self, *args):
        pass

    def reply(self, code: int, body=None, headers: dict | None = None) -> None:
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def fail(self, code: int, summary: str) -> None:
        self.reply(code, {"errorSummary": summary, "errorCauses": []})

    def reply_page(self, items: list[dict], path: str, query: dict) -> None:
        start = int(query.get("after", ["0"])[0])
        end = start + PAGE_SIZE
        headers = {}
        if end < len(items):
            headers["Link"] = f'<{self.server.url}{path}?after={end}>; rel="next"'
        self.reply(200, items[start:end], headers)

    def handle_any(self) -> None:
        srv = self.server
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        url = urlsplit(self.path)
        path, query = url.path, parse_qs(url.query)
        srv.requests.append(f"{self.command} {path}")
        if srv.rate_limit_every and len(srv.requests) % srv.rate_limit_every == 0:
            return self.reply(429, {"errorSummary": "API call exceeded rate limit"},
                              {"X-Rate-Limit-Reset": str(int(time.time()))})
        if self.headers.get("Authorization") != f"SSWS {TOKEN}":
            return self.fail(401, "Invalid token provided")

        parts = [unquote(p) for p in path.removeprefix("/api/v1/").split("/")]
        route = (self.command, *parts)
        if parts[0] == "users" and len(parts) > 1:
            key = parts[1]
            user = next(iter(srv.users.values())) if key == "me" else srv.users.get(key) or next(
                (u for u in srv.users.values() if u["profile"]["login"] == key), None)
            if user is None:
                return self.fail(404, f"Not found: Resource not found: {key} (User)")
            return self.user_request(user, parts[2:], body)
        if route == ("POST", "users"):
            login = body["profile"]["login"]
            if any(u["profile"]["login"] == login for u in srv.users.values()):
                return self.fail(400, "Api validation failed: login")
            if srv.email_domain and not body["profile"]["email"].endswith("@" + srv.email_domain):
                return self.fail(400, "Api validation failed: In a free org, the email and secondary email domain "
                                      "must match the email domain of the org creator.")
            user = srv.add_user(body["profile"])
            for group_id in body.get("groupIds", []):
                srv.membership[group_id].add(user["id"])
            return self.reply(200, user)
        if route == ("GET", "groups"):
            return self.reply_page(list(srv.groups.values()), path, query)
        if route == ("POST", "groups"):
            group = {"id": srv.new_id("00g"), "type": "OKTA_GROUP", "profile": body["profile"]}
            srv.groups[group["id"]], srv.membership[group["id"]] = group, set()
            return self.reply(200, group)
        if parts[0] == "groups" and len(parts) > 1 and parts[1] in srv.groups:
            members = srv.membership[parts[1]]
            if self.command == "DELETE" and len(parts) == 2:
                del srv.groups[parts[1]], srv.membership[parts[1]]
                return self.reply(204)
            if self.command == "GET" and parts[2:] == ["users"]:
                return self.reply_page([srv.users[i] for i in sorted(members)], path, query)
            if self.command == "PUT" and len(parts) == 4:
                members.add(parts[3])
                return self.reply(204)
            if self.command == "DELETE" and len(parts) == 4:
                members.discard(parts[3])
                return self.reply(204)
        return self.fail(404, f"The simulator doesn't support {self.command} {path}")

    def user_request(self, user: dict, rest: list[str], body: dict) -> None:
        if self.command == "GET" and not rest:
            return self.reply(200, user)
        if self.command == "POST" and not rest:
            user["profile"].update(body["profile"])
            return self.reply(200, user)
        if self.command == "DELETE" and rest == ["sessions"]:
            return self.reply(204)
        if self.command == "POST" and rest == ["lifecycle", "suspend"]:
            if user["status"] != "ACTIVE":
                return self.fail(400, "Cannot suspend a user that is not active")
            user["status"] = "SUSPENDED"
            return self.reply(200, {})
        if self.command == "POST" and rest == ["lifecycle", "deactivate"]:
            if user["status"] == "DEPROVISIONED":
                return self.fail(400, "User is already deactivated")
            user["status"] = "DEPROVISIONED"
            return self.reply(200, {})
        if self.command == "DELETE" and not rest:
            if user["status"] != "DEPROVISIONED":
                user["status"] = "DEPROVISIONED"  # like Okta: the first DELETE only deactivates
            else:
                del self.server.users[user["id"]]
                for members in self.server.membership.values():
                    members.discard(user["id"])
            return self.reply(204)
        return self.fail(404, f"The simulator doesn't support {self.command} /{'/'.join(rest)}")

    do_GET = do_POST = do_PUT = do_DELETE = handle_any


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a pretend Okta on this computer.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--rate-limit-every", type=int, default=0, metavar="N",
                        help="answer 'too many requests' to every Nth request")
    parser.add_argument("--email-domain", default="", metavar="DOMAIN",
                        help="refuse emails at any other domain, like a free Okta org")
    args = parser.parse_args()
    server = MockOkta(args.port, args.rate_limit_every, args.email_domain)
    print(f"Pretend Okta is running at {server.url}  (stop it with Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. All pretend accounts are gone.")


if __name__ == "__main__":
    main()
