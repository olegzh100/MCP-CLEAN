"""Windows-only one-shot GitHub queue worker. No DeployCenter imports, no SSH, no publish."""
from __future__ import annotations
import argparse,json,re,subprocess,tempfile
from pathlib import Path
from datetime import datetime,timezone,timedelta
from uuid import UUID
from readonly_core import load,evaluate

REPO="https://github.com/olegzh100/MCP-CLEAN.git"
REQ="job-bridge/windows/requests"
RES="job-bridge/windows/results"
CONFIG=Path(r"D:\DeployCenter\config\projects.json")
OBS=Path(r"D:\DeployCenter\data\crm-sync-status.json")
UUID_RE=re.compile(r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")

def git(cwd,*args):
 proc=subprocess.run(["git",*args],cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=60)
 if proc.returncode:raise RuntimeError("git_operation_failed")
 return proc.stdout.strip()

def validate(record,name,now=None):
 now=now or datetime.now(timezone.utc)
 keys={"schema_version","request_id","domain","kind","parameters","created_at"}
 if not isinstance(record,dict) or set(record)!=keys:raise ValueError("invalid_envelope")
 id=record["request_id"]
 if not isinstance(id,str) or not UUID_RE.fullmatch(id) or str(UUID(id))!=id or name!=id+".json":raise ValueError("invalid_request_id")
 if record["schema_version"]!=1 or record["domain"]!="deploycenter":raise ValueError("invalid_domain")
 if record["kind"] not in ("status","prepare") or type(record["parameters"]) is not dict or record["parameters"]:raise ValueError("operation_not_allowed")
 stamp=record["created_at"]
 if not isinstance(stamp,str):raise ValueError("invalid_time")
 try:created=datetime.fromisoformat(stamp.replace("Z","+00:00"))
 except ValueError as exc:raise ValueError("invalid_time") from exc
 if created.tzinfo is None or now-created>timedelta(minutes=30) or created-now>timedelta(minutes=2):raise ValueError("expired_request")
 return id,record["kind"]

def handle(path):
 if path.is_symlink() or path.stat().st_size>2048:raise ValueError("unsafe_request")
 record=json.loads(path.read_text(encoding="utf-8"))
 id,kind=validate(record,path.name)
 try:
  result=evaluate(load(CONFIG,1048576),load(OBS,262144),kind)
  status="SUCCEEDED"
 except (OSError,ValueError,TypeError):
  status="FAILED"
  result={"schema_version":1,"domain":"deploycenter","kind":kind,"read_only":True,"preflight_pass":False,"blockers":["local_read_failed"],"publish_permitted":False,"actions_performed":[]}
 return {"schema_version":1,"request_id":id,"domain":"deploycenter","kind":kind,"status":status,"result":result,"finished_at":datetime.now(timezone.utc).isoformat()}

def process(root):
 root=Path(root)
 reqdir=root/REQ
 outdir=root/RES
 if not reqdir.is_dir():return []
 outdir.mkdir(parents=True,exist_ok=True)
 done=[]
 for path in sorted(reqdir.glob("*.json"))[:50]:
  if not UUID_RE.fullmatch(path.stem) or (outdir/path.name).exists():continue
  try:answer=handle(path)
  except (ValueError,OSError,TypeError,KeyError,json.JSONDecodeError):
   answer={"schema_version":1,"request_id":path.stem,"domain":"deploycenter","status":"REJECTED","result":{"read_only":True,"publish_permitted":False,"actions_performed":[]}}
  with (outdir/path.name).open("x",encoding="utf-8") as file:
   json.dump(answer,file,ensure_ascii=False,indent=2,sort_keys=True)
   file.write("\n")
  done.append((path.stem,answer["status"]))
 return done

def execute(root):
 git(root,"fetch","--depth","1","origin","main")
 if git(root,"status","--porcelain"):raise RuntimeError("queue_checkout_not_clean")
 git(root,"checkout","-B","main","FETCH_HEAD")
 done=process(root)
 if done:
  for id,_ in done:git(root,"add",f"{RES}/{id}.json")
  git(root,"-c","user.name=DeployCenter Readonly Bridge","-c","user.email=deploycenter-bridge@users.noreply.github.com","commit","-m","chore(job-bridge): sanitized Windows readonly receipts")
  git(root,"push","origin","HEAD:main")
 return done

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--once",action="store_true",required=True)
 args=parser.parse_args()
 try:
  with tempfile.TemporaryDirectory(prefix="deploycenter-queue-") as tmp:
   root=Path(tmp)/"queue"
   git(tmp,"clone","--depth","1","--branch","main",REPO,str(root))
   done=execute(root)
  print(json.dumps({"worker":"deploycenter-readonly","processed":len(done),"receipts":done},ensure_ascii=False))
  return 0
 except (RuntimeError,OSError,subprocess.TimeoutExpired):
  print('{"worker":"deploycenter-readonly","ok":false,"error":"transport_unavailable"}')
  return 2

if __name__=="__main__":raise SystemExit(main())
