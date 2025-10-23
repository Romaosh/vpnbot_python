"""Runtime configuration for the aiogram-based Telegram bot."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

DEFAULT_CONFIG_PATH = Path("config.json")


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(slots=True)
class DatabaseConfig:
    """Database connectivity settings."""

    # Default to the bundled SQLite database with absolute path
    url: str = f"sqlite:///{(PROJECT_ROOT / 'bot.db').resolve().as_posix()}"


@dataclass(slots=True)
class BotConfig:
    """Telegram bot configuration pulled from the panel settings."""

    token: Optional[str] = None
    chat_ids: list[int] = field(default_factory=list)
    proxy_url: Optional[str] = None
    api_base: Optional[str] = None
    language: str = "en-US"


@dataclass(slots=True)
class XrayConfig:
    """Paths and toggles for interacting with the Xray binary."""

    executable: str = "xray"
    restart_command: Optional[str] = None


@dataclass(slots=True)
class ServiceConfig:
    """Aggregate configuration for the Python port."""

    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    bot: BotConfig = field(default_factory=BotConfig)
    xray: XrayConfig = field(default_factory=XrayConfig)
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "ServiceConfig":
        """Load configuration by merging env vars, optional json file, defaults."""
        cfg = cls()
        # 1) Load optional .env file (simple KEY=VALUE parser)
        env_path = Path(".env")
        if env_path.exists():
            try:
                for raw in env_path.read_text(encoding="utf-8").splitlines():
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "#" in line:
                        # strip inline comments
                        line = line.split("#", 1)[0].strip()
                    if "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip()
                    # preserve existing env values
                    os.environ.setdefault(key, val)
            except Exception:
                pass
        if DEFAULT_CONFIG_PATH.exists():
            data = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
            cfg = cls._merge_dict(cfg, data)

        db_url = os.getenv("SERVICE_DATABASE_URL")
        if db_url:
            # If sqlite path is invalid, keep default to avoid breaking
            if db_url.startswith("sqlite:///"):
                path = db_url[len("sqlite:///"):]
                if Path(path).exists():
                    cfg.database.url = db_url
            else:
                cfg.database.url = db_url

        bot_token = os.getenv("SERVICE_BOT_TOKEN")
        if bot_token:
            cfg.bot.token = bot_token

        bot_chat_ids = os.getenv("SERVICE_BOT_CHAT_IDS")
        if bot_chat_ids:
            cfg.bot.chat_ids = [int(item.strip()) for item in bot_chat_ids.split(",") if item.strip()]

        proxy_url = os.getenv("SERVICE_BOT_PROXY_URL")
        if proxy_url:
            cfg.bot.proxy_url = proxy_url

        api_base = os.getenv("SERVICE_BOT_API_BASE")
        if api_base:
            cfg.bot.api_base = api_base

        language = os.getenv("SERVICE_BOT_LANG")
        if language:
            cfg.bot.language = language

        restart_cmd = os.getenv("SERVICE_XRAY_RESTART_CMD")
        if restart_cmd:
            cfg.xray.restart_command = restart_cmd

        executable = os.getenv("SERVICE_XRAY_EXECUTABLE")
        if executable:
            cfg.xray.executable = executable

        return cfg

    @classmethod
    def _merge_dict(cls, base: "ServiceConfig", data: dict[str, Any]) -> "ServiceConfig":
        """Merge raw dict data into the dataclass structure."""

        def update_dataclass(instance: Any, payload: dict[str, Any]) -> None:
            for key, value in payload.items():
                if hasattr(instance, key):
                    current = getattr(instance, key)
                    if isinstance(current, (DatabaseConfig, BotConfig, XrayConfig)):
                        if isinstance(value, dict):
                            update_dataclass(current, value)
                    elif isinstance(current, list) and isinstance(value, list):
                        setattr(instance, key, value)
                    else:
                        setattr(instance, key, value)
                else:
                    base.extra[key] = value

        update_dataclass(base, data)
        return base


CONFIG = ServiceConfig.from_env()
