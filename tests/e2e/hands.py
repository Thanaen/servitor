#!/usr/bin/env python3
"""Stands for the containers in tests: same protocol, commands run in a folder per place."""
import base64, json, os, subprocess, sys
q = json.loads(sys.stdin.readline()); d = f"{sys.argv[1]}/{q['place']}"; os.makedirs(d, exist_ok=True); p = os.path.join(d, q.get("path") or ".")
def out(**k): print(json.dumps(k), flush=True)
if q["op"] == "run":
    try: r = subprocess.run(["bash", "-c", q["command"]], cwd=d, capture_output=True, text=True, timeout=q["secs"]); out(code=r.returncode, out=r.stdout + r.stderr)
    except subprocess.TimeoutExpired: out(code=124, out="")
elif q["op"] == "put": open(p, "wb").write(base64.b64decode(q["data"])); out(code=0, out="")
elif q["op"] == "get": out(code=0, out="", data=base64.b64encode(open(p, "rb").read()).decode()) if os.path.exists(p) else out(code=1, out="absent")
else: out(code=0, out="https://bon.test/")
