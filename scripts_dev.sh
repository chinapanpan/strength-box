#!/usr/bin/env bash
# Start the agent locally inside Strands Box (agentcore dev).
set -euo pipefail
export PATH=$HOME/.local/box:$PATH
export GITHUB_TOKEN=${GITHUB_TOKEN:-$(aws secretsmanager get-secret-value --secret-id github-token --region us-west-2 --query SecretString --output text | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')}
cd "$(dirname "$0")/OaiBoxPoc"
exec agentcore dev --no-traces
