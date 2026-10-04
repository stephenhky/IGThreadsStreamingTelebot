"""Telegram update parsing and link extraction."""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

# Patterns for Instagram and Threads URLs.
# An optional query string is captured so tracing params (?xmt=..., ?img_index=...)
# are preserved for later rectification.
_IG_PATTERN = re.compile(
    r"https?://(?:www\.)?instagram\.com/(?:p|reel|tv)/[\w-]+(?:\?[^?\s]*)?",
    re.IGNORECASE,
)
_THREADS_POST_PATTERN = re.compile(
    r"https?://(?:www\.)?threads\.(?:net|com)/@[\w.]+/post/[\w-]+(?:\?[^?\s]*)?",
    re.IGNORECASE,
)
_THREADS_SHARE_PATTERN = re.compile(
    r"https?://(?:www\.)?threads\.com/share/[\w-]+(?:\?[^?\s]*)?",
    re.IGNORECASE,
)


def validate_update(update: dict[str, Any]) -> bool:
    """Return ``True`` if the update contains a usable text message."""
    message = update.get("message") or update.get("channel_post")
    if not message:
        return False
    # Must have text (or a caption on media)
    return bool(message.get("text") or message.get("caption"))


def parse_links(update: dict[str, Any]) -> list[str]:
    """Extract Instagram and Threads URLs from a Telegram update.

    Looks at both ``message.text`` and ``message.caption``.

    Returns
    -------
    list[str]
        De-duplicated list of matched URLs, preserving first-seen order.
    """
    message = update.get("message") or update.get("channel_post") or {}
    text = message.get("text", "") or message.get("caption", "")

    seen: set[str] = set()
    links: list[str] = []

    for match in _IG_PATTERN.finditer(text):
        url = match.group().rstrip("/")
        if url not in seen:
            seen.add(url)
            links.append(url)

    for pattern in (_THREADS_POST_PATTERN, _THREADS_SHARE_PATTERN):
        for match in pattern.finditer(text):
            url = match.group().rstrip("/")
            if url not in seen:
                seen.add(url)
                links.append(url)

    return links


def extract_chat_id(update: dict[str, Any]) -> int | str | None:
    """Extract the chat identifier from a Telegram update."""
    message = update.get("message") or update.get("channel_post") or {}
    chat = message.get("chat") or {}
    return chat.get("id")


def send_telegram_message(
    chat_id: int | str,
    text: str,
    token: str | None = None,
) -> bool:
    """Send a text message to a Telegram chat using the Bot API sendMessage method.

    Parameters
    ----------
    chat_id : int | str
        Unique identifier for the target chat or username of the target channel.
    text : str
        Text of the message to be sent.
    token : str | None
        Bot token to use. Falls back to ``TELEGRAM_BOT_TOKEN`` environment variable.

    Returns
    -------
    bool
        ``True`` if message was sent successfully, ``False`` otherwise.
    """
    bot_token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not bot_token:
        logger.warning("TELEGRAM_BOT_TOKEN is not configured; cannot send message.")
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            if response.status == 200:
                logger.info("Message sent successfully to chat_id=%s", chat_id)
                return True
            logger.error("Failed to send message: HTTP status %d", response.status)
            return False
    except urllib.error.HTTPError as exc:
        logger.error("HTTP error sending Telegram message to chat_id=%s: %d %s", chat_id, exc.code, exc.reason)
        return False
    except urllib.error.URLError as exc:
        logger.error("Network error sending Telegram message to chat_id=%s: %s", chat_id, exc.reason)
        return False
    except Exception:
        logger.exception("Unexpected error sending Telegram message to chat_id=%s", chat_id)
        return False


