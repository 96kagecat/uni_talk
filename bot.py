"""RenderのWeb Serviceで動作するランダム発言Discord Bot"""

import asyncio
import logging
import os
import random
from contextlib import suppress
import re

from aiohttp import web
import discord
from discord.ext import commands, tasks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))
SPEAK_PROBABILITY = float(os.getenv("SPEAK_PROBABILITY", "0.2"))
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "100"))
MESSAGES = [
    "きゃべつおいしい",
    "いいことありそう",
    "げんきだよ",
    "ごろん",
    "ねてる",
    "とげとげ",
    "ごはん？",
]

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    """Discordへの接続完了時にログを出力する"""
    logger.info("ログイン完了: %s (%s)", bot.user, bot.user.id)
    if not random_speaker.is_running():
        random_speaker.start()


@tasks.loop(seconds=60)
async def random_speaker():
    """一定間隔で乱数判定し、条件成立時に発言する"""
    if random.random() >= SPEAK_PROBABILITY:
        logger.info("今回は発言しない")
        return

    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        logger.warning("チャンネルを取得できない: %s", CHANNEL_ID)
        return

    if random.random() < 0.5:
        message = random.choice(MESSAGES)
    else:
        message = await choose_random_word(channel)
    await channel.send(message)
    logger.info("発言しました: channel=%s message=%s", CHANNEL_ID, message)


async def choose_random_word(channel):
    """チャンネル履歴からランダムな単語を選ぶ

    Args:
        channel (discord.abc.Messageable): 履歴を取得するチャンネル

    Returns:
        str: 選択した単語、または履歴に単語がない場合の固定メッセージ
    """
    words = []

    try:
        async for history_message in channel.history(limit=HISTORY_LIMIT):
            if history_message.author.bot:
                continue

            words.extend(
                re.findall(
                    r"[ぁ-んァ-ン一-龥A-Za-z0-9]+",
                    history_message.content,
                )
            )
    except discord.Forbidden:
        logger.warning("メッセージ履歴を取得する権限がない")
    except discord.HTTPException as error:
        logger.warning("メッセージ履歴の取得に失敗: %s", error)

    if not words:
        return random.choice(MESSAGES)

    selected_word = random.choice(words)
    logger.info("履歴から単語を選択しました: %s", selected_word)
    return selected_word


@random_speaker.before_loop
async def before_random_speaker():
    """ランダム発言処理をBot接続後まで待機する"""
    await bot.wait_until_ready()


@bot.event
async def on_message(message):
    """メッセージ受信時に内容に応じて返答する"""
    if message.author.bot:
        return

    content = message.content
    logger.info("メッセージ受信: channel=%s author=%s", message.channel.id,
                message.author)

    if re.search(r"かわいい|カワイイ|可愛い|えらい|エライ|偉い|すごい|スゴイ|凄い", content):
        await message.channel.send("えへへ")
        return

    if "キャベツ" in content:
        await message.channel.send("きゃべつおいしい")
        return

    if "かしこさ" in content:
        await message.channel.send("かしこさはひみつ")
        return

    if re.search(r"あなた|貴方|きみ|君|お前|おまえ|うに|ウニ|雲丹", content):
        await message.channel.send("うにだよ")
        if random.random() < 0.5:
            return

    if re.search(r"ごめん|ゴメン", content):
        await message.channel.send("ゆるすよ")
        return

    if re.search(r"おめでとう|おいわい|祝|勝", content):
        await message.channel.send("おめでとう")
        return

    if re.search(r"なに|何|なんで|なんだ", content):
        await message.channel.send("なんだろね")
        return

    if re.search(r"わからん|わかる|わからない|分からん|分かる|分からない", content):
        await message.channel.send("わかんない")
        return

    if "www" in content:
        await message.channel.send("くさ！")
        return

    await bot.process_commands(message)


async def health_check(request):
    """Renderのヘルスチェックに応答する"""
    return web.Response(text="OK")


async def start_http_server():
    """Render向けのHTTPサーバーを起動する"""
    port = int(os.getenv("PORT", "10000"))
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
