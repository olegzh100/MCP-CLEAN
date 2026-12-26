"""No-side-effect DeployCenter assessment; never imports DeployCenter execution code."""
import json,re
from datetime import datetime,timezone,timedelta
from pathlib import Path
SHA=re.compile(r"^[0-9a-f]{40}$")
def load(path,limit):
 p=Path(path)
 if p.is_symlink() or not p.is_file() or p.stat().st_size>limit: raise ValueError("invalid_input_file")
 return json.loads(p.read_text(encoding="utf-8-sig"))
def evaluate(config,obs,kind,now=None):
 now=now or datetime.now(timezone.utc)
 if kind not in ("status","prepare") or not isinstance(config,list) or not isinstance(obs,dict):raise ValueError("invalid_input")
 projects={p.get("id"):p for p in config if isinstance(p,dict)}
 crm,stage=projects.get("crm"),projects.get("crm_stage")
 if not crm or not stage or crm.get("type")!="crm" or stage.get("type")!="crm":raise ValueError("missing_crm_profiles")
 locked=crm.get("enabled") is False and stage.get("enabled") is True and stage.get("staging_only") is True
 try:
  seen=datetime.fromisoformat(obs["observed_at"].replace("Z","+00:00"))
  fresh=seen.tzinfo is not None and -timedelta(minutes=2)<=now-seen<=timedelta(minutes=11)
 except (KeyError,ValueError,TypeError,AttributeError):fresh=False
 local=obs.get("local") or {}; github=obs.get("github") or {}; server=obs.get("server") or {}; flags=obs.get("flags") or {}
 values=[local.get("sha"),github.get("sha"),github.get("production_sha"),server.get("reported_sha")]
 valid=all(isinstance(v,str) and SHA.fullmatch(v) for v in values)
 match=bool(valid and server.get("reported_sha")==github.get("production_sha"))
 attested=server.get("verified") is True and flags.get("server_production_attested") is True
 synced=local.get("dirty") is False and flags.get("local_github_equal") is True
 errors=[]
 if not locked:errors.append("unsafe_profile_settings")
 if not (obs.get("schema_version")==1 and obs.get("project")=="crm" and fresh):errors.append("missing_or_stale_observation")
 if not valid:errors.append("invalid_sha_evidence")
 if not attested:errors.append("live_release_unverified")
 if not match:errors.append("production_sha_mismatch")
 if not synced:errors.append("source_not_clean_or_synced")
 return {"schema_version":1,"domain":"deploycenter","kind":kind,"read_only":True,"profile_locked":locked,"staging_enabled":stage.get("enabled") is True,"observation_fresh":fresh,"live_release_verified":attested,"production_sha_matches":match,"local_source_synced":synced,"preflight_pass":not errors,"blockers":errors,"publish_permitted":False,"actions_performed":[]}
