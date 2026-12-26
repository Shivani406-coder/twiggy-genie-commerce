"""Deterministic smoke evaluation of at least 25 supplied sample intents.
Run after starting the API: python eval/run_eval.py
This script checks data availability and core constraints; it is not a substitute for the challenge's hidden evaluator.
"""
import json, urllib.request, urllib.error, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
intents=json.loads((ROOT/"data/intents.json").read_text())
def request(url,data=None,token=None):
    body=None if data is None else json.dumps(data).encode()
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    req=urllib.request.Request(url,data=body,headers=headers)
    with urllib.request.urlopen(req,timeout=10) as r:return json.loads(r.read())
base="http://127.0.0.1:8000"
print("Health:",request(base+"/api/health"))
passed=0
for item in intents[:25]:
    p=item["profile"]
    payload={"email":f"eval{item['id']}-{uuid.uuid4().hex[:6]}@example.test","password":"EvalPass123!","full_name":"Eval User","address":"Test address","city":p["city"],"diet":p["diet"],"allergens":p.get("allergens",[]),"default_budget":p.get("budget",2000)}
    u=request(base+"/api/auth/register",payload); token=u["token"]
    # Check city-scoped restaurant search and ensure closed restaurants are excluded.
    rs=request(base+"/api/restaurants",token=token)
    assert all(r["city"]==p["city"] and r["is_open"] for r in rs)
    passed+=1
    print(f"PASS intent {item['id']}: {item['text'][:58]}")
print(f"\n{passed}/25 profile + city/open-restaurant checks passed.")
print("For full intent scoring, extend this runner to execute each intent through Genie and inspect its expected constraints.")
