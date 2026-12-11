#!/usr/bin/env bash
# Deploy the boxed OpenAI Agents SDK agent to AgentCore Runtime (us-west-2).
set -euo pipefail
export PATH=$HOME/.local/box:$PATH            # box CLI 0.3.3 (required by agentcore build)
export AWS_REGION=us-west-2
# GitHub token -> AgentCore Identity API key (the agent only ever sees a stand-in)
export GITHUB_TOKEN=${GITHUB_TOKEN:-$(aws secretsmanager get-secret-value --secret-id github-token \
  --region us-west-2 --query SecretString --output text | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')}
cd "$(dirname "$0")/OaiBoxPoc"
agentcore deploy --region us-west-2
agentcore status --region us-west-2
