import json

import pytest

from app.config import load_config


def test_loads_yaml_config(tmp_path):
    config_file = tmp_path / "monitors.yaml"
    config_file.write_text(
        """
monitors:
  - name: Chainlog Server
    url: https://chainlog.example.com/health
    expected_status: 200
    timeout: 4
    method: head
""",
        encoding="utf-8",
    )

    config = load_config(config_file)

    assert len(config.monitors) == 1
    assert config.monitors[0].name == "Chainlog Server"
    assert config.monitors[0].method == "HEAD"
    assert config.monitors[0].timeout == 4


def test_loads_inline_env_config(monkeypatch):
    monkeypatch.setenv(
        "PUBLIC_OPS_MONITORS_JSON",
        json.dumps(
            [
                {
                    "name": "Discord Bot",
                    "url": "https://bot.example.com/health",
                    "expected_status": 204,
                    "timeout": 2,
                }
            ]
        ),
    )

    config = load_config()

    assert config.monitors[0].name == "Discord Bot"
    assert config.monitors[0].method == "GET"
    assert config.monitors[0].expected_status == 204


def test_rejects_invalid_status(tmp_path):
    config_file = tmp_path / "monitors.json"
    config_file.write_text(
        json.dumps(
            {
                "monitors": [
                    {
                        "name": "Bad",
                        "url": "https://example.com",
                        "expected_status": 99,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(Exception):
        load_config(config_file)
