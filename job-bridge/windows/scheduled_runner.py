"""Locked, bounded Task Scheduler entrypoint. No deploy and no privileged actions."""
from __future__ import annotations
import json
import msvcrt
import os
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]
WORKER=Path(__file__).with_name("windows_worker.py")
LOCK=BASE/".deploycenter-readonly.lock"
LAST=BASE/".deploycenter-readonly-last-run.json"

def main():
 if os.name!="nt" or not WORKER.is_file():return 3
 with LOCK.open("a+b") as handle:
  if handle.tell()==0:
   handle.write(b"0");handle.flush()
  handle.seek(0)
  try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:return 0 # Previous instance is still running; ignore overlap.
  try:
   started=time.monotonic()
   try:
    proc=subprocess.run([sys.executable,str(WORKER),"--once"],cwd=BASE,
     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
     timeout=180,check=False,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    code=proc.returncode
   except (OSError,subprocess.TimeoutExpired):
    code=2
   data={"schema_version":1,"worker":"deploycenter-readonly",
    "ran_at":datetime.now(timezone.utc).isoformat(),
    "ok":code==0,"exit_code":code,"duration_seconds":round(time.monotonic()-started,2),
    "can_publish":False}
   temporary=LAST.with_suffix(".tmp")
   temporary.write_text(json.dumps(data,sort_keys=True)+"\n",encoding="utf-8")
   temporary.replace(LAST)
   return code
  finally:
   handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)

if __name__=="__main__":raise SystemExit(main())
