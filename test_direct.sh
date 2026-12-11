#!/usr/bin/env bash
# Usage: test_direct.sh <tool> '<json args>'   -> invokes local box agent in direct mode
URL=${URL:-http://localhost:8080/invocations}
curl -s -X POST $URL -H 'content-type: application/json' --max-time 120 -d "{\"mode\":\"direct\",\"tool\":\"$1\",\"args\":$2}" | python3 -c 'import sys,json; d=json.load(sys.stdin); s=d["steps"][0] if "steps" in d else d; print(json.dumps({k:s.get(k) for k in ("decision","rules","exit_code","output")} if "steps" in d else d, ensure_ascii=False)[:900])'
