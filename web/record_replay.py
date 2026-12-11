"""Record real scenario results into web/replay.json.

--api URL   : record through the deployed demo API (cloud runtime)  [default]
--local     : record against `agentcore dev` on localhost:8080 (dev only)
"""
import argparse, datetime, json, pathlib, sys, time, urllib.request, importlib.util, os
ROOT = pathlib.Path(__file__).resolve().parent.parent

def post(url, body, headers=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", **(headers or {})})
    return json.loads(urllib.request.urlopen(req, timeout=300).read())

def get(url):
    return json.loads(urllib.request.urlopen(url, timeout=60).read())

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--api"); ap.add_argument("--local", action="store_true"); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    out_p = ROOT / "web/replay.json"
    out = json.loads(out_p.read_text()) if out_p.exists() else {}
    os.environ.setdefault("RUNTIME_ARN", "x"); os.environ.setdefault("TABLE_NAME", "x"); os.environ.setdefault("RUNTIME_LOG_GROUP", "x")
    os.environ.setdefault("ORIGIN_SECRET_ARN", "x"); os.environ.setdefault("DEMO_KEY_SECRET_ARN", "x"); os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")
    spec = importlib.util.spec_from_file_location("h", ROOT / "cdk/lambda/handler.py"); h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
    for sid, calls in h.SCENARIOS.items():
        if a.only and sid not in a.only: continue
        t0 = time.time()
        if a.local:
            steps, finals, info = [], [], None
            for c in calls:
                r = post("http://localhost:8080/invocations", c)
                if c.get("mode") == "info": info = r
                steps += r.get("steps", []) or []
                if r.get("final_output"): finals.append(r["final_output"])
            rec = {"steps": steps, "finals": finals, "info": info, "records": [], "elapsed": int((time.time()-t0)*1000), "source": "local agentcore dev"}
        else:
            j = post(a.api + "/api/run", {"scenario": sid})
            while True:
                time.sleep(2); job = get(a.api + "/api/run/" + j["jobId"])
                if job.get("status") in ("DONE", "ERROR") and ("records" in job or time.time()-t0 > 200): break
                if time.time() - t0 > 400: break
            rec = {k: job.get(k) for k in ("steps", "finals", "info", "records", "elapsed", "status")}; rec["source"] = "AgentCore Runtime us-west-2"
        out[sid] = rec
        print(sid, rec.get("status", ""), [(s["tool"], s["decision"], s.get("rules")) for s in rec["steps"] or []], flush=True)
    out["_recorded"] = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    out_p.write_text(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
