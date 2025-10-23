"""Settings service translated from the Go implementation."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select

from ..database import resolve_model, session_scope


class SettingService:
    """Access panel configuration values.

    Supports two schemas:
    1) Key-Value table: columns (key, value)
    2) Flat settings row: columns like (tg_bot_token, tg_chat_id, ...)
    """

    def __init__(self) -> None:
        self._setting_model = resolve_model("setting", "settings")
        # Detect schema flavor once
        # kv-mode when table has 'key' and 'value'; otherwise, flat-mode
        self._is_kv = all(hasattr(self._setting_model, c) for c in ("key", "value"))

    def _get_value(self, key: str) -> Optional[str]:
        # Key-Value schema
        if self._is_kv:
            with session_scope() as session:
                stmt = select(self._setting_model.value).where(self._setting_model.key == key)
                result = session.execute(stmt).scalar_one_or_none()
            return result

        # Flat schema: map known keys to column names
        mapping = {
            "tgBotToken": "tg_bot_token",
            "tgBotChatId": "tg_chat_id",
            "tgBotProxy": "tg_bot_proxy",  # may not exist
            "tgBotAPIServer": "tg_bot_api_server",  # may not exist
            "subDomain": "sub_domain",
            "subPath": "sub_path",
            "subJsonPath": "sub_json_path",
            "subKeyFile": "sub_key_file",
            "subCertFile": "sub_cert_file",
            "webDomain": "web_domain",
            "tgRunTime": "tg_run_time",
        }
        column = mapping.get(key)
        if not column or not hasattr(self._setting_model, column):
            return None
        with session_scope() as session:
            # Assume a single row (id=1 or any) — take the first
            row = session.execute(select(self._setting_model)).scalars().first()
            if not row:
                return None
            return getattr(row, column, None)

    def _get_bool(self, key: str, default: bool = False) -> bool:
        value = self._get_value(key)
        if value is None:
            return default
        return value.lower() == "true"

    def _get_int(self, key: str, default: int = 0) -> int:
        value = self._get_value(key)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError:
            return default

    def GetTgBotToken(self) -> Optional[str]:
        return self._get_value("tgBotToken")

    def GetTgBotChatId(self) -> Optional[str]:
        return self._get_value("tgBotChatId")

    def GetTgBotProxy(self) -> Optional[str]:
        return self._get_value("tgBotProxy")

    def GetTgBotAPIServer(self) -> Optional[str]:
        return self._get_value("tgBotAPIServer")

    def GetSubDomain(self) -> Optional[str]:
        return self._get_value("subDomain")

    def GetSubPort(self) -> int:
        return self._get_int("subPort", 0)

    def GetSubPath(self) -> str:
        return self._get_value("subPath") or "/sub/"

    def GetSubJsonPath(self) -> str:
        return self._get_value("subJsonPath") or "/json/"

    def GetSubJsonEnable(self) -> bool:
        return self._get_bool("subJsonEnable", False)

    def GetSubKeyFile(self) -> Optional[str]:
        return self._get_value("subKeyFile")

    def GetSubCertFile(self) -> Optional[str]:
        return self._get_value("subCertFile")

    def GetWebDomain(self) -> Optional[str]:
        return self._get_value("webDomain")

    def GetSubEncrypt(self) -> bool:
        return self._get_bool("subEncrypt", True)

    def GetTgbotRuntime(self) -> str:
        return self._get_value("tgRunTime") or "@daily"

    def GetTgBotBackup(self) -> bool:
        return self._get_bool("tgBotBackup", False)

    def GetTgBotLoginNotify(self) -> bool:
        return self._get_bool("tgBotLoginNotify", True)

    def GetTrafficDiff(self) -> int:
        return self._get_int("trafficDiff", 0)

    def GetExpireDiff(self) -> int:
        return self._get_int("expireDiff", 0)
