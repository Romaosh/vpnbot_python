"""
Python implementation of the service Telegram bot using aiogram.

This package mirrors the structure of the original Go service layer and exposes
equivalent entry points so the bot logic can reuse similar abstractions.
"""

from .bot import TelegramBotService

__all__ = ["TelegramBotService"]
