"""Discordの履歴取得と単語キャッシュを管理する処理"""

import asyncio
import logging
import os

import discord

from text_generator import extract_words


logger = logging.getLogger(__name__)
ALLOWED_BOT_ID_VALUE = os.getenv("ALLOWED_BOT_ID")
ALLOWED_BOT_ID = int(ALLOWED_BOT_ID_VALUE) if ALLOWED_BOT_ID_VALUE else None
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "100"))
# 取得した過去メッセージの単語を何秒間再利用するか
HISTORY_CACHE_SECONDS = 300
# 履歴取得で429が発生した場合の既定の再試行待機時間
HISTORY_RATE_LIMIT_COOLDOWN = 300
_history_lock = asyncio.Lock()
_history_cache = {}
_history_rate_limit_until = {}


async def collect_words(channels):
    """複数チャンネルの履歴から単語らしい文字列を収集する

    Args:
        channels (list): 履歴を取得するチャンネルのリスト

    Returns:
        list[str]: 履歴から抽出した単語のリスト
    """
    unique_channels = {channel.id: channel for channel in channels}
    cache_key = tuple(sorted(unique_channels))
    now = asyncio.get_running_loop().time()
    cached = _history_cache.get(cache_key)
    if cached and now - cached["updated_at"] < HISTORY_CACHE_SECONDS:
        logger.info("履歴キャッシュを使用: channels=%s", cache_key)
        return cached["words"].copy()
    if now < _history_rate_limit_until.get(cache_key, 0.0):
        logger.warning("履歴取得の429クールダウン中: channels=%s", cache_key)
        return cached["words"].copy() if cached else []

    async with _history_lock:
        now = asyncio.get_running_loop().time()
        cached = _history_cache.get(cache_key)
        if cached and now - cached["updated_at"] < HISTORY_CACHE_SECONDS:
            logger.info("履歴キャッシュを使用: channels=%s", cache_key)
            return cached["words"].copy()
        if now < _history_rate_limit_until.get(cache_key, 0.0):
            logger.warning("履歴取得の429クールダウン中: channels=%s", cache_key)
            return cached["words"].copy() if cached else []

        words = []
        failed = False
        for channel in unique_channels.values():
            try:
                async for history_message in channel.history(limit=HISTORY_LIMIT):  # noqa
                    if (
                        history_message.author.bot
                        and history_message.author.id != ALLOWED_BOT_ID
                    ):
                        continue
                    words.extend(extract_words(history_message.content))
            except discord.Forbidden:
                failed = True
                logger.warning(
                    "メッセージ履歴を取得する権限がない: channel=%s",
                    channel.id,
                )
            except discord.HTTPException as error:
                failed = True
                if error.status == 429:
                    retry_after = getattr(
                        error,
                        "retry_after",
                        HISTORY_RATE_LIMIT_COOLDOWN,
                    )
                    retry_after = max(float(retry_after), 1.0)
                    _history_rate_limit_until[cache_key] = (
                        asyncio.get_running_loop().time() + retry_after
                    )
                    logger.warning(
                        "履歴取得で429。%.1f秒間再取得を停止: channels=%s",
                        retry_after,
                        cache_key,
                    )
                    break
                else:
                    logger.warning(
                        "メッセージ履歴の取得に失敗: channel=%s error=%s",
                        channel.id,
                        error,
                    )

        if failed and cached:
            logger.info(
                "履歴取得失敗のため古いキャッシュを使用: channels=%s",
                cache_key,
            )
            return cached["words"].copy()

        _history_cache[cache_key] = {
            "updated_at": asyncio.get_running_loop().time(),
            "words": words.copy(),
        }
        return words
