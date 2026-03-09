from __future__ import annotations

import os
from dataclasses import dataclass, asdict, field
from typing import Optional, Dict, Any

from .utils import ensure_app_dir, CONFIG_PATH, read_json, write_json


@dataclass
class AWSConfig:
    region: Optional[str] = None
    profile: Optional[str] = None
    access_key_id: Optional[str] = None
    secret_access_key: Optional[str] = None
    session_token: Optional[str] = None


@dataclass
class LLMConfig:
    provider: str = "dummy"  # one of: openai, ollama, dummy
    api_key: Optional[str] = None
    base_url: Optional[str] = None  # used for ollama or custom endpoints
    model: Optional[str] = None


@dataclass
class AppConfig:
    aws: AWSConfig = field(default_factory=AWSConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    show_motd: bool = True

    @staticmethod
    def load() -> "AppConfig":
        ensure_app_dir()
        raw = read_json(CONFIG_PATH)
        aws_raw = raw.get("aws", {})
        llm_raw = raw.get("llm", {})
        return AppConfig(
            aws=AWSConfig(**aws_raw) if isinstance(aws_raw, dict) else AWSConfig(),
            llm=LLMConfig(**llm_raw) if isinstance(llm_raw, dict) else LLMConfig(),
            show_motd=bool(raw.get("show_motd", True)),
        )

    def save(self) -> None:
        ensure_app_dir()
        write_json(
            CONFIG_PATH,
            {
                "aws": asdict(self.aws),
                "llm": asdict(self.llm),
                "show_motd": self.show_motd,
            },
        )

    def to_dict(self) -> Dict[str, Any]:
        return {"aws": asdict(self.aws), "llm": asdict(self.llm)}


def infer_default_region() -> Optional[str]:
    return os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")

