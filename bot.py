"""RenderのWeb Serviceで動作するランダム発言Discord Bot"""

import asyncio
import logging
import random
import re
from contextlib import suppress

import discord
from aiohttp import web
from discord.ext import commands, tasks

from config import (
    ALLOWED_BOT_ID,
    CHANNEL_ID,
    HISTORY_CHANNEL_ID,
    INTERVAL_SECONDS,
    PORT,
    RATE_LIMIT_COOLDOWN,
    TEST_CHANNEL_ID,
    TOKEN,
    LEAFY_GREEN_EMOJI_NAME,
)
from history import collect_words
from text_generator import MESSAGES, create_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    """Discordへの接続完了時にログを出力する"""
    logger.info("ログイン完了: %s", bot.user)
    if not random_speaker.is_running():
        random_speaker.start()


@tasks.loop(seconds=INTERVAL_SECONDS)
async def random_speaker():
    """ランダム発言"""
    if random.random() < 0.7:
        logger.info("今回は発言しない")
        return

    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        logger.warning("チャンネルを取得失敗")
        return

    if random.random() < 0.3:
        message = random.choice(MESSAGES)
    else:
        history_channel = bot.get_channel(HISTORY_CHANNEL_ID)
        if history_channel is None:
            logger.warning("履歴取得用チャンネルを取得失敗")
            return
        words = await collect_words([channel, history_channel])
        message = create_text(words)
    if await safe_send(channel, message):
        logger.info("ランダム発言済")


@random_speaker.before_loop
async def before_random_speaker():
    """ランダム発言処理をBot接続後まで待機する"""
    await bot.wait_until_ready()


@bot.event
async def on_raw_reaction_add(payload):
    """leafy_greenのリアクションに反応する"""
    if payload.member and payload.member.bot:
        return
    if bot.user is not None and payload.user_id == bot.user.id:
        return

    allowed_channel_ids = {CHANNEL_ID}
    if TEST_CHANNEL_ID is not None:
        allowed_channel_ids.add(TEST_CHANNEL_ID)
    if payload.channel_id not in allowed_channel_ids:
        return

    if payload.emoji.name != LEAFY_GREEN_EMOJI_NAME:
        return

    channel = bot.get_channel(payload.channel_id)
    if channel is not None:
        await asyncio.sleep(5)
        await safe_send(channel, "むしゃむしゃ")


@bot.event
async def on_message(message):
    """メッセージ受信時に内容に応じて返答する"""
    if message.author.bot:
        if ALLOWED_BOT_ID is None or message.author.id != ALLOWED_BOT_ID:
            return

    logger.info("メッセージ受信")
    content = message.content
    channel = message.channel
    # 基本発言確率
    probability = 0.6

    allowed_channel_ids = {CHANNEL_ID}
    if TEST_CHANNEL_ID is not None:
        allowed_channel_ids.add(TEST_CHANNEL_ID)
    if channel.id not in allowed_channel_ids:
        return

    # 履歴を読み込むチャンネルの設定
    channels = [channel]
    history_channel = bot.get_channel(HISTORY_CHANNEL_ID)
    if history_channel:
        channels.append(history_channel)

    # leafy_greenのカスタム絵文字に反応する
    if re.search(
        rf"<a?:{re.escape(LEAFY_GREEN_EMOJI_NAME)}:\d+>",
        content,
    ):
        await safe_send(channel, "むしゃむしゃ")
        return

    # 確定で反応させるもの
    if re.search(r"色|カラー", content):
        if not await safe_send(channel, "ﾍﾟｯ"):
            return
        color_code = create_random_color_code()
        embed = discord.Embed(
            title=color_code,
            color=int(color_code.lstrip("#"), 16),
        )
        await safe_send(channel, embed=embed)
        return

    if re.search(r"キャベツ|きゃべつ", content):
        await safe_send(channel, "きゃべつおいしい")
        return

    if re.search(r"レタス|れたす", content):
        await safe_send(channel, "きゃべつがいい")
        return

    if re.search(r"おめでとう|おいわい|祝|勝", content):
        await safe_send(channel, "おめでとう")
        return

    if re.search(r"ありがと|アリガト|感謝|たすかる", content):
        await safe_send(channel, "えっへん")
        return

    # 全体的な反応率を下げる
    if random.random() < 0.2:
        return

    if content.endswith(("よね", "ようね", "たね")):
        await safe_send(
            channel,
            random.choice(["ね", "ねー", "うん", "うーん"]),
        )

    if content.endswith(("?", "？")):
        await safe_send(channel, random.choice(["うん", "うーん"]))
        probability = 0.8

    if re.search(r"喋って|しゃべって|話して|話す|はなして|会話|返事|教えて|言って", content):
        words = await collect_words(channels)
        await safe_send(channel, create_text(words))
        return

    if re.search(r"かわいい|カワイイ|可愛い|えらい|エライ|偉い|すごい|スゴイ|凄い", content):
        await safe_send(channel, "えへへ")
        if random.random() < 0.5:
            return

    if re.search(r"褒め|ほめ|慰め|なぐさめ|励まし|はげまし", content):
        await safe_send(channel, "えらい")
        return

    if re.search(r"よしよし|なでなで|撫で", content):
        await safe_send(channel, "ちくちく")
        return

    if content in "✹":
        await safe_send(channel, "なかま")
        return

    if re.search(r"あなた|貴方|きみ|君|お前|おまえ|うに|ウニ|雲丹", content):
        if random.random() < 0.4:
            await safe_send(channel, "✹")
            return
        else:
            await safe_send(
                channel,
                random.choice(["うにだよ", "うに"]),
            )
            if random.random() < 0.5:
                return

    if re.search(r"ごめん|ゴメン", content):
        await safe_send(channel, "ゆるす")
        return

    if re.search(r"こら|コラ|だめ|ダメ|聞いて|きいて", content):
        await safe_send(channel, "？")

    if re.search(r"なに|何|なんで|なんだ", content):
        if random.random() < 0.4:
            await safe_send(channel, "なんだろね")
        probability = 0.8

    if re.search(r"わからん|わかる|わからない|分からん|分かる|分からない", content):
        if random.random() < 0.6:
            await safe_send(
                channel,
                random.choice(["わかる", "わかんない"]),
            )
            probability = 0.8

    if random.random() < probability:
        words = await collect_words(channels)
        if not await safe_send(channel, create_text(words)):
            return

        if random.random() < 0.1:
            # 発言後に低確率で追加送信する
            await asyncio.sleep(2)
            correction = create_text(words) if words else message
            prefix = random.choice(["やっぱり", "ちがう"])
            await safe_send(channel, f"{prefix}\n{correction}")
        return

    # コマンド処理したいときは記載
    # await bot.process_commands(message)


_rate_limit_until = 0.0
_send_lock = asyncio.Lock()
_history_lock = asyncio.Lock()
_history_cache = {}


async def safe_send(channel, content=None, **kwargs):
    """レート制限中の送信を抑制する

    Args:
        channel (discord.abc.Messageable): 送信先チャンネル
        content (str | None): 送信する本文
        **kwargs: Discordの送信オプション

    Returns:
        bool: 送信できた場合はTrue、抑制または失敗した場合はFalse
    """
    global _rate_limit_until

    loop = asyncio.get_running_loop()
    async with _send_lock:
        now = loop.time()
        if now < _rate_limit_until:
            logger.warning("レート制限中のため送信をスキップする")
            return False

        try:
            await channel.send(content, **kwargs)
        except discord.HTTPException as error:
            if error.status == 429:
                retry_after = getattr(error, "retry_after", None)
                if retry_after is None:
                    retry_after = RATE_LIMIT_COOLDOWN
                _rate_limit_until = loop.time() + retry_after
                logger.warning(
                    "429発生。%.1f秒間、メッセージ送信を停止する",
                    retry_after,
                )
            else:
                logger.warning("メッセージ送信に失敗: %s", error)
            return False

    return True


def create_random_color_code():
    """ランダムなカラーコードを生成する

    Returns:
        str: #RRGGBB形式のカラーコード
    """
    color_value = random.randint(0, 0xFFFFFF)
    return f"{color_value:06X}"


async def health_check(request):
    """Renderのヘルスチェックに応答する"""
    return web.Response(text="OK")


async def start_http_server():
    """Render向けのHTTPサーバーを起動する"""
    port = PORT
    app = web.Application()
    app.router.add_get("/", health_check)
    app.router.add_get("/health", health_check)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info("HTTPサーバー起動: port=%s", port)
    return runner


async def main():
    """HTTPサーバーとDiscord Botを起動する"""
    random_speaker.change_interval(seconds=INTERVAL_SECONDS)
    http_runner = await start_http_server()

    try:
        await bot.start(TOKEN)
    finally:
        random_speaker.cancel()
        with suppress(asyncio.CancelledError):
            await random_speaker
        await http_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
