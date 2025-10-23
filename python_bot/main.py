"""CLI entry point for the aiogram Telegram bot."""

from __future__ import annotations

import asyncio
import logging

from .bot import TelegramBotService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)


async def main() -> None:
    bot_service = TelegramBotService()
    await bot_service.start()


if __name__ == "__main__":
    asyncio.run(main())
