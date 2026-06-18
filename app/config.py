from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal, Optional, Union

import yaml
from pydantic import BaseModel, Field, HttpUrl, ValidationError, field_validator


HttpMethod = Literal["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


class MonitorConfig(BaseModel):
    name: str = Field(min_length=1)
    url: HttpUrl
    expected_status: int = Field(default=200, ge=100, le=599)
    timeout: float = Field(default=5.0, gt=0, le=60)
    method: HttpMethod = "GET"

    @field_validator("method", mode="before")
    @classmethod
    def normalize_method(cls, value: Optional[str]) -> str:
        return (value or "GET").upper()


class AppConfig(BaseModel):
    monitors: list[MonitorConfig] = Field(default_factory=list)


def _read_config_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        loaded = yaml.safe_load(text) or {}
    elif path.suffix.lower() == ".json":
        loaded = json.loads(text)
    else:
        raise ValueError("Config file must be .yaml, .yml, or .json")

    if not isinstance(loaded, dict):
        raise ValueError("Config root must be an object with a monitors list")
    return loaded


def load_config(path: Optional[Union[str, Path]] = None) -> AppConfig:
    """Load monitor config from an explicit path, env JSON, env file path, or defaults."""
    inline_json = os.getenv("PUBLIC_OPS_MONITORS_JSON")
    if path is None and inline_json:
        try:
            payload = {"monitors": json.loads(inline_json)}
        except json.JSONDecodeError as exc:
            raise ValueError("PUBLIC_OPS_MONITORS_JSON must be valid JSON") from exc
        return AppConfig.model_validate(payload)

    config_path = Path(path or os.getenv("PUBLIC_OPS_CONFIG", "monitors.yaml"))
    if config_path.exists():
        return AppConfig.model_validate(_read_config_file(config_path))

    return AppConfig(monitors=[])


def explain_config_error(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return exc.errors()[0]["msg"] if exc.errors() else str(exc)
    return str(exc)
