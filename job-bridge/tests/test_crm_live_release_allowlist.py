"""Bridge allowlist for CRM process observation: no arbitrary commands/paths."""
import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest


WORKER = Path(__file__).resolve().parents[1] / "server" / "worker.py"
spec = importlib.util.spec_from_file_location("job_bridge_worker_live_release", WORKER)
assert spec and spec.loader
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


def payload(request_id, kind="live-release", parameters=None):
    return {"schema_version": 1, "request_id": request_id,
            "domain": "crm", "kind": kind, "parameters": {} if parameters is None else parameters}


def test_only_zero_parameter_live_release_accepted():
    request_id = str(uuid4())
    data = payload(request_id)
    assert worker.validate(data, request_id + ".json") == (
        request_id, "crm", "live-release", {},
    )


@pytest.mark.parametrize("parameters", [
    {"command": "id"}, {"path": "/etc/shadow"}, {"pid": 2},
    {"service": "ssh.service"}, {"reset": True},
])
def test_denies_all_live_release_parameters(parameters):
    request_id = str(uuid4())
    with pytest.raises(ValueError, match="accepts no parameters"):
        worker.validate(payload(request_id, parameters=parameters), request_id + ".json")


def test_no_shell_job():
    request_id = str(uuid4())
    with pytest.raises(ValueError, match="not allowed"):
        worker.validate(payload(request_id, kind="shell"), request_id + ".json")


def test_filename_and_request_id_must_match():
    request_id = str(uuid4())
    with pytest.raises(ValueError, match="filename"):
        worker.validate(payload(request_id), str(uuid4()) + ".json")
