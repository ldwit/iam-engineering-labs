"""A small Okta API client that only uses Python's standard library.

It knows how to do three things well: send the API token safely, read results
that come back in pages, and wait politely when Okta says "slow down" (HTTP 429).
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

MAX_ATTEMPTS = 5
MAX_WAIT_SECONDS = 90
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class OktaError(Exception):
    """Okta answered with an error. `status` is the HTTP status code (0 = no answer)."""

    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}" if status else message)
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects, so the token can't be sent to another host."""

    def redirect_request(self, *args, **kwargs):
        return None


class OktaClient:
    def __init__(self, org_url: str, token: str, sleep=time.sleep):
        parts = urlsplit(org_url.strip().rstrip("/"))
        local = parts.hostname in LOCAL_HOSTS
        if not parts.hostname or parts.path or (parts.scheme != "https" and not (local and parts.scheme == "http")):
            raise ValueError(f"OKTA_ORG_URL must look like https://integrator-1234567.okta.com, got {org_url!r}")
        if "-admin." in parts.hostname:
            raise ValueError("OKTA_ORG_URL is the admin address. Remove '-admin' from it.")
        if not token or token == "replace-me":
            raise ValueError("OKTA_API_TOKEN is not set. Fill it in in your .env file.")
        self.base = f"{parts.scheme}://{parts.netloc}"
        self._token = token
        self._sleep = sleep
        self._opener = urllib.request.build_opener(_NoRedirect)

    # -- plumbing ----------------------------------------------------------

    def _request(self, method: str, url: str, body: dict | None = None):
        """Send one request, retrying when it is safe. Returns (json, headers)."""
        if not url.startswith(self.base + "/"):
            raise OktaError(0, "Refusing to send the API token to a different host")
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            request = urllib.request.Request(url, data=data, method=method, headers={
                "Authorization": f"SSWS {self._token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "iam-engineering-labs",
            })
            try:
                with self._opener.open(request, timeout=30) as response:
                    raw = response.read()
                    return (json.loads(raw) if raw else None), response.headers
            except urllib.error.HTTPError as exc:
                raw = exc.read()
                last = attempt == MAX_ATTEMPTS
                if exc.code == 429 and not last:
                    self._sleep(self._rate_limit_wait(exc.headers))
                    continue
                # A POST might have worked even though the answer got lost, so
                # it is not repeated. The next sync sees the real state anyway.
                if exc.code >= 500 and method != "POST" and not last:
                    self._sleep(2 ** attempt)
                    continue
                raise OktaError(exc.code, self._error_message(raw)) from None
            except (urllib.error.URLError, TimeoutError) as exc:
                raise OktaError(0, f"Could not reach {self.base}: {getattr(exc, 'reason', exc)}") from None

    @staticmethod
    def _rate_limit_wait(headers) -> float:
        """Okta says when the limit resets, as a Unix time in X-Rate-Limit-Reset."""
        try:
            wait = int(headers["X-Rate-Limit-Reset"]) - time.time() + 1
        except (KeyError, TypeError, ValueError):
            wait = 10
        return min(max(wait, 1), MAX_WAIT_SECONDS)

    @staticmethod
    def _error_message(raw: bytes) -> str:
        try:
            error = json.loads(raw)
            causes = "; ".join(c.get("errorSummary", "") for c in error.get("errorCauses", []))
            return f"{error.get('errorSummary', 'unknown error')}" + (f" ({causes})" if causes else "")
        except (ValueError, AttributeError):
            return "unexpected answer (not JSON)"

    def _call(self, method: str, path: str, body: dict | None = None):
        return self._request(method, f"{self.base}/api/v1{path}", body)[0]

    def _pages(self, path: str) -> list[dict]:
        """GET a list, following the 'next' links until there are no more pages."""
        url, items = f"{self.base}/api/v1{path}", []
        while url:
            page, headers = self._request("GET", url)
            items.extend(page)
            links = ", ".join(headers.get_all("Link") or [])
            match = re.search(r'<([^>]+)>;\s*rel="next"', links)
            url = match.group(1) if match else None
        return items

    # -- users -------------------------------------------------------------

    def me(self) -> dict:
        return self._call("GET", "/users/me")

    def find_user(self, login: str) -> dict | None:
        try:
            return self._call("GET", f"/users/{quote(login, safe='')}")
        except OktaError as exc:
            if exc.status == 404:
                return None
            raise

    def create_user(self, profile: dict, password: str, group_ids: list[str]) -> dict:
        return self._call("POST", "/users?activate=true", {
            "profile": profile,
            "credentials": {"password": {"value": password}},
            "groupIds": group_ids,
        })

    def update_profile(self, user_id: str, changes: dict) -> None:
        self._call("POST", f"/users/{user_id}", {"profile": changes})

    def suspend(self, user_id: str) -> None:
        self._call("POST", f"/users/{user_id}/lifecycle/suspend")

    def clear_sessions(self, user_id: str) -> None:
        self._call("DELETE", f"/users/{user_id}/sessions?oauthTokens=true")

    def deactivate(self, user_id: str) -> None:
        self._call("POST", f"/users/{user_id}/lifecycle/deactivate")

    def delete_user(self, user_id: str) -> None:
        self._call("DELETE", f"/users/{user_id}")

    # -- groups ------------------------------------------------------------

    def groups(self) -> dict[str, str]:
        """Every group made in Okta, as {name: id}."""
        return {g["profile"]["name"]: g["id"] for g in self._pages("/groups?limit=200")
                if g.get("type") == "OKTA_GROUP"}

    def create_group(self, name: str, description: str) -> dict:
        return self._call("POST", "/groups", {"profile": {"name": name, "description": description}})

    def delete_group(self, group_id: str) -> None:
        self._call("DELETE", f"/groups/{group_id}")

    def members(self, group_id: str) -> list[dict]:
        return self._pages(f"/groups/{group_id}/users?limit=200")

    def add_to_group(self, group_id: str, user_id: str) -> None:
        self._call("PUT", f"/groups/{group_id}/users/{user_id}")

    def remove_from_group(self, group_id: str, user_id: str) -> None:
        self._call("DELETE", f"/groups/{group_id}/users/{user_id}")
