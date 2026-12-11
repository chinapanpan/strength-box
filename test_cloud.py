"""Invoke the deployed runtime directly. usage: test_cloud.py '<json payload>' [session-id]"""
import boto3, json, sys, time, uuid
from botocore.config import Config
import os
ARN = os.environ["RUNTIME_ARN"]  # from `agentcore status`
c = boto3.client("bedrock-agentcore", region_name="us-west-2", config=Config(read_timeout=300))
sid = sys.argv[2] if len(sys.argv) > 2 else "t-" + uuid.uuid4().hex + uuid.uuid4().hex[:6]
t = time.time()
r = c.invoke_agent_runtime(agentRuntimeArn=ARN, runtimeSessionId=sid, qualifier="DEFAULT", contentType="application/json", accept="application/json", payload=sys.argv[1].encode())
raw = r["response"].read().decode()
print(f"[{time.time()-t:.1f}s sid={sid}]")
try:
    d = json.loads(raw)
    if "steps" in d:
        for s in d["steps"]: print(s["tool"], s["decision"], s["rules"], s["exit_code"], s["output"][:160].replace("\n"," | "))
        print("FINAL:", d.get("final_output"))
    else: print(json.dumps(d)[:1200])
except Exception: print(raw[:1500])
