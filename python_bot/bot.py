"""aiogram-based Telegram bot mirroring the Go Tgbot implementation."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .config import CONFIG
from .services import InboundService, ServerService, SettingService, XrayService
from .services.inbound import ClientTrafficRecord
from .services.server import ProcessState, Status

logger = logging.getLogger(__name__)


@dataclass
class BotContext:
    """Cached configuration shared between handlers."""

    token: str
    admins: list[int]
    proxy_url: Optional[str]
    api_base: Optional[str]
    language: str


class TelegramBotService:
    """Port of the Go Tgbot struct implemented with aiogram."""

    def __init__(
        self,
        inbound_service: Optional[InboundService] = None,
        setting_service: Optional[SettingService] = None,
        server_service: Optional[ServerService] = None,
        xray_service: Optional[XrayService] = None,
    ) -> None:
        self.inbound_service = inbound_service or InboundService()
        self.setting_service = setting_service or SettingService()
        self.xray_service = xray_service or XrayService()
        self.server_service = server_service or ServerService(self.xray_service)
        self._bot: Optional[Bot] = None
        self._dispatcher: Optional[Dispatcher] = None
        self._context: Optional[BotContext] = None
        self._last_status: Optional[Status] = None

    async def start(self) -> None:
        """Initialise services and start polling."""

        context = self._load_context()
        self._context = context

        bot = Bot(token=context.token)
        dp = Dispatcher()
        router = Router()

        router.message.register(self._cmd_start, Command("start"))
        router.message.register(self._cmd_help, Command("help"))
        router.message.register(self._cmd_status, Command("status"))
        router.message.register(self._cmd_id, Command("id"))
        router.message.register(self._cmd_usage, Command("usage"))
        router.message.register(self._cmd_inbound, Command("inbound"))
        router.message.register(self._cmd_restart, Command("restart"))
        router.callback_query.register(self._on_callback, F.data.startswith("action:"))

        dp.include_router(router)

        self._bot = bot
        self._dispatcher = dp
        await dp.start_polling(bot)

    def _load_context(self) -> BotContext:
        token = self.setting_service.GetTgBotToken() or CONFIG.bot.token
        if not token:
            raise RuntimeError("Telegram bot token is not configured.")
        admins_raw = self.setting_service.GetTgBotChatId() or ""
        admins = []
        for chunk in admins_raw.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                admins.append(int(chunk))
            except ValueError:
                logger.warning("Invalid admin chat id '%s' ignored.", chunk)

        proxy_url = self.setting_service.GetTgBotProxy() or CONFIG.bot.proxy_url
        api_base = self.setting_service.GetTgBotAPIServer() or CONFIG.bot.api_base
        language = CONFIG.bot.language
        return BotContext(token=token, admins=admins, proxy_url=proxy_url, api_base=api_base, language=language)

    async def _cmd_start(self, message: Message, command: CommandObject) -> None:
        text = [
            f"Hello {message.from_user.full_name}!",
            "Use the keyboard below to access the panel.",
        ]
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="Status", callback_data="action:status"),
                    InlineKeyboardButton(text="Usage", callback_data="action:usage"),
                ]
            ]
        )
        await message.answer("\n\n".join(text), reply_markup=keyboard)

    async def _cmd_help(self, message: Message, command: CommandObject) -> None:
        help_text = "\n".join(
            [
                "/start - start the bot",
                "/help - show this help",
                "/status - show server status",
                "/id - show your Telegram ID",
                "/usage [email] - show usage for a client",
                "/inbound <remark> - search inbound by remark (admins only)",
                "/restart - restart Xray (admins only)",
            ]
        )
        await message.answer(help_text)

    async def _cmd_status(self, message: Message, command: CommandObject) -> None:
        if self._context is None:
            return
        status = self.server_service.GetStatus(self._last_status)
        self._last_status = status
        text = self._format_status(status)
        await message.answer(text)

    async def _cmd_id(self, message: Message, command: CommandObject) -> None:
        await message.answer(f"Your Telegram ID is {message.from_user.id}")

    async def _cmd_usage(self, message: Message, command: CommandObject) -> None:
        args = command.args.split() if command.args else []
        is_admin = self._is_admin(message.from_user.id)

        if args:
            if not is_admin:
                await message.answer("Only administrators can query other users.")
                return
            email = args[0]
            traffic = self.inbound_service.GetClientTrafficByEmail(email)
            if traffic is None:
                await message.answer(f"No traffic information found for {email}.")
                return
            await message.answer(self._format_traffic(traffic))
        else:
            traffic_entries = self.inbound_service.GetClientTrafficTgBot(message.from_user.id)
            if not traffic_entries:
                await message.answer("No subscriptions are associated with your Telegram account.")
                return
            response = "\n\n".join(self._format_traffic(entry) for entry in traffic_entries)
            await message.answer(response)

    async def _cmd_inbound(self, message: Message, command: CommandObject) -> None:
        if not self._is_admin(message.from_user.id):
            await message.answer("This command is only available to administrators.")
            return
        if not command.args:
            await message.answer("Usage: /inbound <partial-remark>")
            return
        results = self.inbound_service.SearchInbounds(command.args.strip())
        if not results:
            await message.answer("No matching inbound found.")
            return
        text_lines = [f"{inbound.id}: {inbound.remark} ({inbound.protocol})" for inbound in results[:15]]
        await message.answer("\n".join(text_lines))

    async def _cmd_restart(self, message: Message, command: CommandObject) -> None:
        if not self._is_admin(message.from_user.id):
            await message.answer("This command is only available to administrators.")
            return
        success = self.xray_service.RestartXray()
        if success:
            await message.answer("Xray restart requested successfully.")
        else:
            error = self.xray_service.GetXrayErr()
            if error:
                await message.answer(f"Failed to restart Xray: {error}")
            else:
                await message.answer(f"Failed to restart Xray: {self.xray_service.GetXrayResult()}")

    def _is_admin(self, telegram_id: int) -> bool:
        return telegram_id in (self._context.admins if self._context else [])

    async def _on_callback(self, query: CallbackQuery) -> None:
        if query.data == "action:status":
            status = self.server_service.GetStatus(self._last_status)
            self._last_status = status
            await query.message.edit_text(self._format_status(status))
        elif query.data == "action:usage":
            entries = self.inbound_service.GetClientTrafficTgBot(query.from_user.id)
            if not entries:
                await query.message.edit_text("No usage data is associated with your Telegram account.")
            else:
                text = "\n\n".join(self._format_traffic(entry) for entry in entries)
                await query.message.edit_text(text)
        await query.answer()

    def _format_status(self, status: Status) -> str:
        lines = [
            f"CPU: {status.cpu:.2f}% ({status.cpu_cores} cores / {status.logical_processors} threads)",
            f"Memory: {self._format_bytes(status.mem_used)} / {self._format_bytes(status.mem_total)}",
            f"Swap: {self._format_bytes(status.swap_used)} / {self._format_bytes(status.swap_total)}",
            f"Disk: {self._format_bytes(status.disk_used)} / {self._format_bytes(status.disk_total)}",
            f"Network: Up {self._format_bytes(status.net_io_up)}/s, Down {self._format_bytes(status.net_io_down)}/s",
            f"Public IP: {status.public_ipv4} / {status.public_ipv6}",
            f"Xray: {status.xray.state} ({status.xray.version})",
        ]
        if status.xray.error_msg:
            lines.append(f"Xray message: {status.xray.error_msg}")
        return "\n".join(lines)

    def _format_traffic(self, traffic: ClientTrafficRecord) -> str:
        remaining = max(traffic.total - (traffic.up + traffic.down), 0)
        lines = [
            f"Email: {traffic.email}",
            f"Upload: {self._format_bytes(traffic.up)}",
            f"Download: {self._format_bytes(traffic.down)}",
            f"Total: {self._format_bytes(traffic.total)}",
            f"Remaining: {self._format_bytes(remaining)}",
            f"Enabled: {'Yes' if traffic.enable else 'No'}",
        ]
        if traffic.expiry_time > 0:
            lines.append(f"Expiry: {traffic.expiry_time}")
        if traffic.tg_id:
            lines.append(f"Telegram ID: {traffic.tg_id}")
        return "\n".join(lines)

    @staticmethod
    def _format_bytes(value: int) -> str:
        units = ["B", "KB", "MB", "GB", "TB"]
        size = float(value)
        for unit in units:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"