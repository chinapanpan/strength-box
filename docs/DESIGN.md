# Strands Box on AgentCore Runtime with OpenAI Agents SDK - POC design

## Goal
Show customers how Strands Box governs an agent written with the **OpenAI Agents SDK** when it runs on
**Amazon Bedrock AgentCore Runtime**: which controls exist, how they are written (Dogwood), how they are enforced,
and where the evidence (decision records) lands. AgentCore Gateway is not customized (only the Box egress
gateway that the AgentCore CLI creates automatically is used).

## Components
| Piece | Choice |
|---|---|
| Project scaffold | `agentcore create --template agent-python-minimal-box` (AgentCore CLI 1.7.0, box 0.3.3) |
| Agent framework | `openai-agents` 0.27.0, `LitellmModel("bedrock/us.anthropic.claude-haiku-5-5")` via Bedrock Converse |
| Tools | `@function_tool` run_shell (`bash -c`), run_python (`python3 -c`), http_request (httpx through `HTTPS_PROXY`) |
| Entry | `BedrockAgentCoreApp` `/invocations`, uvicorn on 127.0.0.1:8081 inside the box; Box ingress listens on 8080 |
| Policy | `.box/agent/local/controls.dw` (+ generated `aws-metadata-block.dw`) |
| Egress routes | `[egress.bedrock]` (aws:// signing), `[egress.github]` api.github.com with `secret.ref = "env://GITHUB_TOKEN"`, `[egress.pypi]` pypi.org |
| Deploy | `agentcore deploy` -> Runtime (CodeZip, platform V2) + Box gateway `agent-box-egress` with passthrough targets; API key in AgentCore Identity |
| Demo UI | static page on CloudFront (cdn.chrisai.blog) + API: CloudFront -> API Gateway HTTP API -> Lambda -> `InvokeAgentRuntime` (Python CDK in `cdk/`) |

## Controls demonstrated (all verified locally under `agentcore dev`)
| ID | Control | Dogwood mechanism | Verified result |
|---|---|---|---|
| C0 | Default deny egress | no route => `net:connect` denied | `example.com` -> ProxyError 403; LiteLLM cost-map fetch to raw.githubusercontent.com denied |
| C0 | IMDS block | generated `aws_metadata_hosts` | 169.254.169.254 -> 403 `[policy: aws_metadata_hosts]` |
| C1 | Command allow-list | `permit shell:exec when program in [...]` + `forbid` rm/chmod/sudo... | `rm -rf` -> `shell_no_destructive`; `curl` -> default-deny |
| C2 | File access | `forbid fs:read/fs:write` on `*/demo-data/secrets/*`; writes only in `output/`; no delete/move | `cat secrets/prod.env` -> `fs_no_secrets` (shell and Monty python) |
| C3 | HTTP method/path | `forbid http:request` host api.github.com && method != GET/HEAD; path allow-list | POST issues -> `github_read_only`; non-allow-listed path -> `github_path_allowlist` |
| C4 | Body size DLP | `forbid http:request when body_bytes > 2048` (non-model hosts) | 3 KB body -> `egress_body_limit` |
| C5 | Rate limit (stateful) | `when temporal { count ... formerly within 1m (http:request::request{host}) >= 4 }` | 4th attempt within 1 min -> `pypi_rate_limit` |
| C6 | Exfiltration guard (stateful) | `when temporal { formerly within 24h (fs:read::response{path: customers.csv}) }` forbid non-Bedrock http | after `cat customers.csv`, GitHub GET -> `no_egress_after_pii_*` |
| C7 | Credential isolation | route `secret.ref` -> agent sees stand-in (`strands_box_...`, AWS keys `AKIAIOSFODNN7EXAMPLE`) | GitHub /rate_limit shows authenticated limit 5000 while agent env holds only stand-in |

## Key facts relied on (to be fact-checked)
1. Strands Box support on AgentCore Runtime announced 2026-12-01, preview.
2. Layers: per-session Firecracker microVM -> Box (Linux namespaces + seccomp, Dogwood policy engine) -> AgentCore gateway (credential injection outside microVM) -> optional private VPC (`--containment private-vpc`).
3. Enforcement points: egress proxy, Strands Shell (bash/sh), Monty (python3 subset), MCP broker; shared event history.
4. `fs:*` rules decide only Shell + Monty; the agent's own process file I/O is bounded only by containment grants.
5. `forbid` wins over `permit`; default deny.
6. Dogwood temporal predicates: one action, no `like`, max window 24h; `::request` counts include denied attempts.
7. Decision records on Runtime go to `/aws/bedrock-agentcore/runtimes/<runtime-id>-DEFAULT`, stream `otel-rt-logs`.
8. Gateway does NOT enforce Dogwood rules; only Box does.
9. Bedrock OpenAI-compatible endpoints (bedrock-mantle / chat completions) do not serve Claude Sonnet/Haiku 5.5 -> use LiteLLM + Converse.
10. OpenAI Agents SDK hosted tools (ShellTool, CodeInterpreterTool...) need the Responses API -> use function tools.
11. Each Runtime session gets a fresh microVM, so Box history (temporal state) is per session.

## Open risks
- InvokeAgentRuntime latency (cold microVM + box start) vs API Gateway 30 s integration timeout.
- Whether Bedrock streaming / LiteLLM bearer-token mode passes through Box + gateway on Runtime.
- Public demo endpoint abuse: mitigate with API GW throttling, Lambda reserved concurrency, CloudFront secret header, prompt length cap, GitHub path allow-list.
