"""AWS Lambda entry point: the same sync, with the inputs coming from AWS.

HR file from S3, Okta token from SSM Parameter Store, audit log to CloudWatch.
"""

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
import jml
from okta_client import OktaClient


def handler(event, context):
    parameter = boto3.client("ssm").get_parameter(Name=os.environ["TOKEN_PARAMETER"], WithDecryption=True)
    client = OktaClient(os.environ["OKTA_ORG_URL"], parameter["Parameter"]["Value"])

    with tempfile.TemporaryDirectory() as folder:
        hr_path = Path(folder) / "hr.csv"
        boto3.client("s3").download_file(os.environ["HR_BUCKET"], "hr.csv", str(hr_path))
        # print() goes to CloudWatch Logs, so each audit line becomes a log event.
        failures = jml.sync(client, hr_path, datetime.now(timezone.utc).date(), write_line=print)

    if failures:
        # Raising marks the run as failed, so it shows up in Lambda's Errors metric.
        raise RuntimeError(f"{failures} account change(s) failed. See the log lines with result=failed.")
    return {"dry_run": jml.is_dry_run(), "failures": failures}
