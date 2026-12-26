import json,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from readonly_core import evaluate
from windows_worker import validate,process

def req(kind="status"):
 id=str(uuid4())
 return id,{"schema_version":1,"request_id":id,"domain":"deploycenter","kind":kind,"parameters":{},"created_at":datetime.now(timezone.utc).isoformat()}
def fixture():
 a="a"*40;b="b"*40
 return ([{"id":"crm","type":"crm","enabled":False},{"id":"crm_stage","type":"crm","enabled":True,"staging_only":True}],
 {"schema_version":1,"project":"crm","observed_at":datetime.now(timezone.utc).isoformat(),
 "local":{"sha":a,"dirty":False},"github":{"sha":a,"production_sha":b},
 "server":{"reported_sha":b,"verified":True},"flags":{"server_production_attested":True,"local_github_equal":True}})

class Tests(unittest.TestCase):
 def test_status(self):
  id,r=req();self.assertEqual(validate(r,id+".json")[1],"status")
 def test_prepare(self):
  id,r=req("prepare");self.assertEqual(validate(r,id+".json")[1],"prepare")
 def test_publish_denied(self):
  id,r=req("publish");self.assertRaises(ValueError,validate,r,id+".json")
 def test_rollback_denied(self):
  id,r=req("rollback");self.assertRaises(ValueError,validate,r,id+".json")
 def test_parameters_denied(self):
  id,r=req();r["parameters"]={"cmd":"whoami"};self.assertRaises(ValueError,validate,r,id+".json")
 def test_old_denied(self):
  id,r=req();r["created_at"]=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat();self.assertRaises(ValueError,validate,r,id+".json")
 def test_preflight_is_not_approval(self):
  c,o=fixture();v=evaluate(c,o,"prepare");self.assertTrue(v["preflight_pass"]);self.assertFalse(v["publish_permitted"]);self.assertEqual(v["actions_performed"],[])
 def test_prod_enabled_denied(self):
  c,o=fixture();c[0]["enabled"]=True;self.assertFalse(evaluate(c,o,"prepare")["preflight_pass"])
 def test_sha_mismatch_denied(self):
  c,o=fixture();o["server"]["reported_sha"]="c"*40;self.assertFalse(evaluate(c,o,"status")["preflight_pass"])
 def test_no_secret_leak(self):
  c,o=fixture();c[0]["secret"]="SUPERPRIVATE";self.assertNotIn("SUPERPRIVATE",json.dumps(evaluate(c,o,"status")))
 def test_queue_replay_protection(self):
  id,r=req()
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);dir=root/"job-bridge/windows/requests";dir.mkdir(parents=True)
   (dir/(id+".json")).write_text(json.dumps(r))
   with patch("windows_worker.handle",return_value={"request_id":id,"status":"SUCCEEDED"}) as fn:
    self.assertEqual(len(process(root)),1);self.assertEqual(process(root),[]);self.assertEqual(fn.call_count,1)
if __name__=="__main__":unittest.main()
