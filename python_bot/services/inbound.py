"""Inbound management service."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import select, and_

from ..database import resolve_model, session_scope


@dataclass(slots=True)
class InboundRecord:
    id: int
    remark: str
    protocol: str
    settings: dict[str, Any]
    stream_settings: Optional[dict[str, Any]]
    tag: Optional[str]


@dataclass(slots=True)
class ClientTrafficRecord:
    id: int
    email: str
    up: int
    down: int
    total: int
    enable: bool
    expiry_time: int
    tg_id: Optional[int]
    sub_id: Optional[str]
    remark: Optional[str]


class InboundService:
    """Replicates a subset of the Go InboundService behaviour.

    Adapts to two possible schemas:
    - x-ui style: tables 'inbounds', 'client_traffic' (automatically resolved)
    - bundled schema: tables 'users', 'xray_clients', 'subscriptions'
    """

    def __init__(self) -> None:
        # Try x-ui style first; if not present, fall back to bundled schema
        try:
            self._inbound_model = resolve_model("inbound", "inbounds")
        except Exception:
            self._inbound_model = None  # type: ignore[assignment]
        try:
            self._client_traffic_model = resolve_model("client_traffic", "clienttraffics", "client_traffics")
        except Exception:
            self._client_traffic_model = None  # type: ignore[assignment]

        # Bundled schema models (may or may not exist)
        try:
            self._user_model = resolve_model("users", "user")
        except Exception:
            self._user_model = None  # type: ignore[assignment]
        try:
            self._client_model = resolve_model("xray_clients", "xray_client")
        except Exception:
            self._client_model = None  # type: ignore[assignment]
        try:
            self._sub_model = resolve_model("subscriptions", "subscription")
        except Exception:
            self._sub_model = None  # type: ignore[assignment]

    def _row_to_inbound(self, row: Any) -> InboundRecord:
        settings_str = getattr(row, "settings", "{}") or "{}"
        stream_settings_str = getattr(row, "stream_settings", None)
        return InboundRecord(
            id=getattr(row, "id"),
            remark=getattr(row, "remark", ""),
            protocol=str(getattr(row, "protocol", "")),
            settings=json.loads(settings_str),
            stream_settings=json.loads(stream_settings_str) if stream_settings_str else None,
            tag=getattr(row, "tag", None),
        )

    def _row_to_traffic(self, row: Any) -> ClientTrafficRecord:
        return ClientTrafficRecord(
            id=getattr(row, "id"),
            email=getattr(row, "email"),
            up=getattr(row, "up", 0),
            down=getattr(row, "down", 0),
            total=getattr(row, "total", 0),
            enable=bool(getattr(row, "enable", False)),
            expiry_time=getattr(row, "expiry_time", 0),
            tg_id=getattr(row, "tg_id", None),
            sub_id=getattr(row, "sub_id", None),
            remark=getattr(row, "remark", None),
        )

    def GetInbound(self, inbound_id: int) -> Optional[InboundRecord]:
        if not self._inbound_model:
            return None
        with session_scope() as session:
            inbound = session.get(self._inbound_model, inbound_id)
            if inbound is None:
                return None
            return self._row_to_inbound(inbound)

    def GetAllInbounds(self) -> list[InboundRecord]:
        if not self._inbound_model:
            return []
        with session_scope() as session:
            rows = session.execute(select(self._inbound_model)).scalars().all()
        return [self._row_to_inbound(row) for row in rows]

    def GetClients(self, inbound: InboundRecord) -> list[dict[str, Any]]:
        clients = inbound.settings.get("clients", [])
        if not isinstance(clients, list):
            return []
        return [client for client in clients if isinstance(client, dict)]

    def GetClientTrafficByEmail(self, email: str) -> Optional[ClientTrafficRecord]:
        # x-ui style schema
        if self._client_traffic_model is not None and hasattr(self._client_traffic_model, "email"):
            with session_scope() as session:
                stmt = select(self._client_traffic_model).where(self._client_traffic_model.email == email)
                row = session.execute(stmt).scalars().first()
            if row is None:
                return None
            return self._row_to_traffic(row)

        # bundled schema: derive traffic from xray_clients + subscriptions + users
        if not (self._client_model and self._sub_model):
            return None
        with session_scope() as session:
            client = (
                session.execute(
                    select(self._client_model).where(self._client_model.email == email)
                ).scalars().first()
            )
            if not client:
                return None

            sub = (
                session.execute(
                    select(self._sub_model).where(
                        and_(
                            self._sub_model.client_id == getattr(client, "id"),
                            self._sub_model.status == "active",
                        )
                    ).order_by(self._sub_model.id.desc())
                ).scalars().first()
            )

            tg_id = None
            remark = getattr(client, "inbound_tag", None)
            if sub and self._user_model:
                user = session.get(self._user_model, getattr(sub, "user_id"))
                tg_id = getattr(user, "tg_id", None) if user else None

            limit_gb = getattr(client, "traffic_limit_gb", None)
            used_gb = getattr(client, "used_gb", 0) or 0
            total = int((limit_gb or 0) * (1024**3))
            used = int((used_gb) * (1024**3))
            return ClientTrafficRecord(
                id=getattr(client, "id"),
                email=getattr(client, "email"),
                up=0,
                down=used,
                total=total,
                enable=bool(getattr(client, "is_active", 1)),
                expiry_time=0,
                tg_id=tg_id,
                sub_id=None,
                remark=remark,
            )

    def GetClientTrafficTgBot(self, tg_id: int) -> list[ClientTrafficRecord]:
        # x-ui style schema
        if self._client_traffic_model is not None and hasattr(self._client_traffic_model, "tg_id"):
            with session_scope() as session:
                stmt = select(self._client_traffic_model).where(self._client_traffic_model.tg_id == tg_id)
                rows = session.execute(stmt).scalars().all()
            return [self._row_to_traffic(row) for row in rows]

        # bundled schema: join users -> subscriptions -> xray_clients
        if not (self._user_model and self._client_model and self._sub_model):
            return []
        with session_scope() as session:
            user = session.execute(
                select(self._user_model).where(self._user_model.tg_id == tg_id)
            ).scalars().first()
            if not user:
                return []
            subs = session.execute(
                select(self._sub_model).where(self._sub_model.user_id == getattr(user, "id"))
            ).scalars().all()
            results: list[ClientTrafficRecord] = []
            for sub in subs:
                client = session.get(self._client_model, getattr(sub, "client_id"))
                if not client:
                    continue
                limit_gb = getattr(client, "traffic_limit_gb", None)
                used_gb = getattr(client, "used_gb", 0) or 0
                total = int((limit_gb or 0) * (1024**3))
                used = int((used_gb) * (1024**3))
                results.append(
                    ClientTrafficRecord(
                        id=getattr(client, "id"),
                        email=getattr(client, "email"),
                        up=0,
                        down=used,
                        total=total,
                        enable=bool(getattr(client, "is_active", 1)),
                        expiry_time=0,
                        tg_id=tg_id,
                        sub_id=None,
                        remark=getattr(client, "inbound_tag", None),
                    )
                )
            return results

    def GetClientByEmail(self, email: str) -> tuple[Optional[ClientTrafficRecord], Optional[dict[str, Any]]]:
        traffic = self.GetClientTrafficByEmail(email)
        if traffic is None:
            return None, None

        clients = self._find_clients_by_email(email)
        client = clients[0] if clients else None
        return traffic, client

    def _find_clients_by_email(self, email: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for inbound in self.GetAllInbounds():
            for client in self.GetClients(inbound):
                if str(client.get("email", "")).lower() == email.lower():
                    results.append(client)
        return results

    def SearchInbounds(self, remark: str) -> list[InboundRecord]:
        if not self._inbound_model:
            return []
        remark_lower = remark.lower()
        matches = []
        for inbound in self.GetAllInbounds():
            if remark_lower in inbound.remark.lower():
                matches.append(inbound)
        return matches

    def FilterAndSortClientEmails(self, emails: Iterable[str]) -> tuple[list[str], list[str], None]:
        uniques: list[str] = []
        duplicates: list[str] = []
        seen = set()
        for email in emails:
            norm = email.lower()
            if norm in seen:
                duplicates.append(email)
            else:
                seen.add(norm)
                uniques.append(email)
        uniques.sort()
        duplicates.sort()
        return uniques, duplicates, None
