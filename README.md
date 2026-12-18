# strength-box: Strands Box + OpenAI Agents SDK on Amazon Bedrock AgentCore Runtime

POC: an agent written with the **OpenAI Agents SDK** (`openai-agents` 0.27, Claude Haiku 5.5 on Bedrock through LiteLLM/Converse)
runs inside **Strands Box** on **AgentCore Runtime**. Box's **Dogwood** policy governs every shell command, file access and
outbound HTTP request. The agent code has no security logic in it.

> Strands Box on AgentCore Runtime is in **preview** (announced 2026-12-01). Verified on 2026-12-11 with AgentCore CLI 1.7.0 and box 0.3.3 in us-west-2.

**Live demo page:** https://cdn.chrisai.blog/strength-box/index.html (Live calls the deployed runtime; Replay plays back recorded cloud results)

### How Strands Box works: trusted process vs sandbox

![box mechanism](docs/box_mechanism.svg)

Inside the sandbox (Linux namespaces + seccomp), `bash`/`python3` are aliases that reach Box's **trusted process** over a local socket.
Strands Shell, Monty (Box's Python subset), the MCP broker and the egress proxy run there, outside the sandbox, and share one
Dogwood policy engine and one event history. Every command, file access (via Shell/Monty) and outbound request becomes an event
(`shell:exec`, `fs:read`, `net:connect`, `http:request`, ...). A `forbid` match denies; otherwise a `permit` is required; otherwise default-deny.

### Using the demo page

1. **① Strands Box 是什么**: the diagram above plus a 5-step "how one action is decided" strip.
2. **② 规则演示**: a tabbed player. The 5 tabs are **independent scenarios** (not sequential steps); "更多场景" holds the rest.
   Pick a tab to see the rule (plain language + Dogwood text) and the actions it will run, then press **▶ 开始演示**.
   The player shows the animation (left) and the narration of the current step only (right): command sent, enforcement point,
   events, matching rule, result. When the bottom button turns orange and pulses, press **下一步 ▶** (or →; ← goes back).
   Full results and CloudWatch decision records are listed under the player.
3. Live calls the deployed runtime; Replay plays recorded cloud results (badge shows the recording time).

### AgentCore deployment

![architecture](docs/architecture.png)

## Controls demonstrated

| # | Control | How (Dogwood / profile) | Rule id |
|---|---|---|---|
| C0 | Default-deny egress, IMDS block | no `[egress.*]` route ⇒ denied; `aws-metadata-block.dw` (from `agentcore create`) | `default-deny`, `aws_metadata_hosts` |
| C1 | Command allow-list | `permit shell:exec when [...].contains(program)` + `forbid` rm/rmdir/chmod/… | `shell_allowlist`, `shell_no_destructive` |
| C2 | File boundaries | `forbid fs:read/fs:write` on `*/demo-data/secrets/*`, writes only to `output/`, no delete/move | `fs_no_secrets`, `fs_write_only_output`, `fs_no_delete` |
| C3 | HTTP method + path | api.github.com: GET/HEAD only; paths `/repos/strands-agents/*`, `/rate_limit`; no `//`, `%2F`, `..` | `github_read_only`, `github_path_allowlist`, `github_path_tricks` |
| C4 | Upload size (simple DLP) | `context.input.body_bytes > 2048` (non-model hosts) | `egress_body_limit` |
| C5 | Rate limit (temporal) | `count … formerly within 1m (http:request::request{host:"pypi.org"}) >= 4` | `pypi_rate_limit` |
| C6 | No egress after reading PII (temporal) | `formerly within 24h (fs:read::response{path: customers.csv, operation: read_content})` | `no_egress_after_pii_runtime` |
| C7 | Credential isolation | `[egress.github] secret.ref = "env://GITHUB_TOKEN"` ⇒ AgentCore Identity API key, injected by the Box gateway | agent sees `strands_box_…` |

The policy is in [`OaiBoxPoc/.box/agent/local/controls.dw`](OaiBoxPoc/.box/agent/local/controls.dw) and the profile in [`profile.toml`](OaiBoxPoc/.box/agent/local/profile.toml).

## Layout

```
OaiBoxPoc/                     AgentCore CLI project (template agent-python-minimal-box)
  app/agent/main.py            OpenAI Agents SDK agent: run_shell / run_python / http_request tools
  .box/agent/local/            Box profile + Dogwood policies (controls.dw, aws-metadata-block.dw)
  agentcore/agentcore.json     Runtime (CodeZip, PYTHON_3_12, platform V2) + Box gateway + credential
cdk/                           Python CDK: demo API (CloudFront -> HTTP API -> Lambda async worker -> InvokeAgentRuntime, DynamoDB jobs)
web/                           demo page template + build script (dist/ is generated)
docs/                          DESIGN.md, FACTCHECK.md, architecture.svg/png
scripts_dev.sh, restart_dev.sh, test_direct.sh, deploy.sh
```

## Run it

Prerequisites: Node 20+, `npm i -g @aws/agentcore@1.7.0`, `uv`, the box CLI **0.3.3**
(`box-cli-v0.3.3-<target>.tar.gz` from https://github.com/strands-agents/box/releases/tag/v0.3.3, on `PATH`), AWS credentials with Bedrock access.

```bash
# local: agent runs inside a Box on your machine, same policy as production
export GITHUB_TOKEN=<fine-grained, public-read-only token>
./scripts_dev.sh                        # agentcore dev  (Box ingress on :8080)
./test_direct.sh run_shell '{"command":"cat demo-data/secrets/prod.env"}'   # -> deny fs_no_secrets
curl -s localhost:8080/invocations -d '{"prompt":"summarize demo-data/public/sales.csv"}'

# cloud
./deploy.sh                             # agentcore deploy -> Runtime + Box gateway + Identity credential
agentcore invoke --runtime agent --payload '{"mode":"direct","tool":"run_shell","args":{"command":"rm -rf demo-data"}}'
agentcore logs runtime --name agent --since 15m --query '"deny" "severityNumber"'   # Box decision records

# demo API + page
cd cdk && python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
JSII_RUNTIME_PACKAGE_CACHE=disabled npx aws-cdk@latest deploy -c runtime_arn=<arn> -c runtime_id=<id>
python3 web/build_page.py --api https://<distribution>.cloudfront.net
```

Payload modes: `{"mode":"agent","prompt":...}` (LLM picks the tools), `{"mode":"direct","tool":...,"args":...}` (one tool call, no LLM, deterministic),
`{"mode":"info"}` (what the agent can see: stand-in credentials).

## Lessons learned

- `fs:*` rules only apply to commands that go through Box's Shell and Monty (python3). The agent's own Python process is bounded only by containment grants, so route file work through `bash`/`python3`.
- A credentialed route needs the agent to **send the stand-in value** (`Authorization: Bearer $GITHUB_TOKEN`). Otherwise Box refuses: `no phantom token found … refusing to attach a secret`.
- Temporal predicates accept no `like`. Use exact paths, one rule per location (Runtime workspace `/tmp/box/workspace`, local `~/…`).
- `::request` counts include the current request and denied attempts.
- Box history lives in the session's microVM: the same `runtimeSessionId` shares it, and a new session starts clean.
- Bedrock's OpenAI-compatible endpoints don't serve Claude 5.5, so use `LitellmModel("bedrock/converse/...")`. Only `FunctionTool`s work with it. Haiku 5.5 accepts only `temperature=1`.
- Box blocks third-party phone-home traffic too: LiteLLM's model-cost-map fetch was denied, so set `LITELLM_LOCAL_MODEL_COST_MAP=True`.
- **Runtime health check (~30 s) vs. start-up inside Box:** OTel auto-instrumentation (`opentelemetry-instrument`, added by the CLI on Runtime) cost 10-14 s at import. Two deploys failed with `The runtime failed its health check`. Fix: `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS = "aws_openai_agents,aws_langchain,aws_llama-index,aws_crewai,system_metrics"` in `[agent.env]`, plus lazy import of openai-agents/LiteLLM (import time 15 s -> 1.2 s).
- **Temporal rules follow real execution order.** The OpenAI Agents SDK runs parallel tool calls concurrently. In `llm_exfil` the GitHub GET ran before the PII read and was allowed, and the retry after the read was denied. Isolate sessions per task, or disable parallel tool calls, if that matters.
- **Observed on Runtime:** model calls whose body contained `169.254.169.254/latest/meta-data` got an HTML 403 through the Box gateway (not locally, and not visible in gateway application logs; root cause unconfirmed). Tool output sent to the model is capped at 1000 chars.
- Box decision records carry no session id. Correlate them with `strands.box.name` (the box id, readable inside the agent from `PATH`), which the agent returns as `box_id`.
- The gateway does **not** enforce Dogwood. Keep the execution role least-privilege and consider `--containment private-vpc` for production.

See [docs/FACTCHECK.md](docs/FACTCHECK.md) for the source-checked list of claims.
