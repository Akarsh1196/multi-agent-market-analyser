"""The setup of the public demo on Render."""

import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from api import limits, main
from api.jobs import Jobs

ROOT = Path(__file__).resolve().parent.parent
SERVICE = yaml.safe_load((ROOT / "render.yaml").read_text())["services"][0]
SETTINGS = {item["key"]: item.get("value") for item in SERVICE["envVars"]}


def read_versions(name):
    return dict(re.findall(r"^([\w-]+)(?:\[.*?\])?==(\S+)", (ROOT / name).read_text(), re.MULTILINE))


def test_the_demo_uses_the_same_versions_as_the_app():
    small, full = read_versions("requirements-demo.txt"), read_versions("requirements.txt")
    assert len(small) == 6
    assert small.items() <= full.items()
    assert not {"torch", "transformers", "crewai", "langgraph"} & small.keys()


def test_render_starts_the_demo_without_a_key_and_for_free():
    assert (SERVICE["plan"], SETTINGS["API_MODE"], SERVICE["healthCheckPath"]) == ("free", "demo", "/api/health")
    assert set(SETTINGS) == {"PYTHON_VERSION", "API_MODE", "CLIENT_IP_HEADER", "FRONTEND_ORIGIN"}  # no key, because this file is in git
    assert "--no-proxy-headers" in SERVICE["startCommand"]


def test_only_our_website_may_use_the_demo():
    assert main.read_origins(SETTINGS["FRONTEND_ORIGIN"]) == ["https://multi-agent-market-analyser.vercel.app"]


def make_client(ip_header):
    jobs = Jobs(None, "demo")
    return TestClient(main.create_app(["http://localhost:3000"], jobs, None, ip_header=ip_header), client=("10.0.0.1", 5000))


def ask(client, address, times=1):
    headers = {"CF-Connecting-IP": address, "X-Forwarded-For": f"{address}, 10.0.0.1"} if address else {}
    return [client.get("/api/reports/unknown/messages", headers=headers).status_code for _ in range(times)][-1]


def test_behind_the_proxy_each_visitor_has_an_own_limit():
    client = make_client(SETTINGS["CLIENT_IP_HEADER"])
    ask(client, "203.0.113.7", limits.REQUESTS_PER_MINUTE)
    assert ask(client, "203.0.113.7") == 429
    assert ask(client, "198.51.100.1") == 404
    assert ask(client, None) == 404  # without the header, the address of the connection counts


@pytest.mark.parametrize("ip_header", [None, ""])
def test_without_the_setting_a_made_up_header_does_not_help(ip_header):
    client = make_client(ip_header)
    ask(client, "203.0.113.7", limits.REQUESTS_PER_MINUTE)
    assert ask(client, "198.51.100.1") == 429
