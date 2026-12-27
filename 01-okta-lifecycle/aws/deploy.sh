#!/usr/bin/env bash
# Package the code and create or update the AWS stack.
# Usage: bash 01-okta-lifecycle/aws/deploy.sh [DryRun=false] [ScheduleState=ENABLED]
# Settings you leave out keep their current value (or the safe default the first time).
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; . ../.env; set +a
# Let jml.py read and tidy the address, so AWS gets exactly the one that works in Part B.
OKTA_ORG_URL=$(env -u OKTA_ORG_URL -u OKTA_API_TOKEN python3 -c '
import os, jml
jml.load_env(jml.HERE.parent / ".env")
print(jml.OktaClient(os.environ["OKTA_ORG_URL"], os.environ["OKTA_API_TOKEN"]).base)')
echo "Okta address: $OKTA_ORG_URL"
export AWS_DEFAULT_REGION="$AWS_REGION"  # the AWS CLI reads this name
account=$(aws sts get-caller-identity --query Account --output text)
code_bucket="iam-lab-code-${account}-${AWS_REGION}"

rm -rf package && mkdir package
cp okta_client.py lifecycle.py jml.py lambda_function.py ../data/generate_hr.py package/

aws s3api head-bucket --bucket "$code_bucket" >/dev/null 2>&1 || aws s3 mb "s3://$code_bucket"
aws cloudformation package --template-file aws/template.yaml \
  --s3-bucket "$code_bucket" --output-template-file package/packaged.yaml >/dev/null
aws cloudformation deploy --stack-name iam-lab-jml \
  --template-file package/packaged.yaml --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset --parameter-overrides "OktaOrgUrl=$OKTA_ORG_URL" "LabMailbox=${OKTA_LAB_MAILBOX:-}" "$@"
rm -rf package

aws cloudformation describe-stacks --stack-name iam-lab-jml \
  --query "Stacks[0].Outputs[0].OutputValue" --output text
