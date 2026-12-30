"""Optional Telegram front-end.

Send the bot a statement CSV document and it replies with the monthly
summary and alerts. The file is processed in memory/temp storage and
deleted right after; nothing is stored. The bot token comes only from
the TELEGRAM_BOT_TOKEN environment variable (see .env.example) and is
never committed to the repository.

Requires the optional dependency:  pip install python-telegram-bot
Run:  TELEGRAM_BOT_TOKEN=... python -m analyzer.telegram_bot
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from .parser import parse_statement_text
from .report import build_report, render_text

MAX_REPLY_CHARS = 3900  # Telegram message limit is 4096


def summarize_csv_text(text: str) -> str:
    """Pure helper (no Telegram needed): CSV text -> report text."""
    transactions = parse_statement_text(text)
    if not transactions:
        return "No transactions found in that file."
    return render_text(build_report(transactions))[:MAX_REPLY_CHARS]


def main() -> int:  # pragma: no cover - needs a live bot token
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Set TELEGRAM_BOT_TOKEN in your environment first "
              "(see .env.example).")
        return 1
    try:
        from telegram import Update
        from telegram.ext import (Application, CommandHandler,
                                  ContextTypes, MessageHandler, filters)
    except ImportError:
        print("Optional dependency missing: "
              "pip install python-telegram-bot")
        return 1

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "Send me a bank statement CSV and I will reply with a "
            "monthly summary and alerts. Processing is local and the "
            "file is deleted after analysis. Demo project — not "
            "financial advice.")

    async def handle_document(update: Update,
                              context: ContextTypes.DEFAULT_TYPE):
        document = update.message.document
        if not document.file_name.lower().endswith(".csv"):
            await update.message.reply_text("Please send a .csv file.")
            return
        tg_file = await document.get_file()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "statement.csv"
            await tg_file.download_to_drive(path)
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            reply = summarize_csv_text(text)
        except ValueError as exc:
            reply = f"Could not read that statement: {exc}"
        await update.message.reply_text(reply)

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
