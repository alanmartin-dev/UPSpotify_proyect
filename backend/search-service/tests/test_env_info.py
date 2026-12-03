import json

from app.tools.env_info import collect_env


def test_collect_env_reports_machine_specs_and_versions():
    env = collect_env()

    assert env["cpu"]["model"]
    assert env["cpu"]["logical_cores"] >= 1
    assert env["ram_gb"] > 0
    assert env["python"].startswith("3.12")
    assert env["os"]["kernel"]
    assert isinstance(env["in_docker"], bool)
    assert "sqlalchemy" in env["packages"]
    json.dumps(env)
