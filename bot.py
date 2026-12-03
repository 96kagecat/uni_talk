"""RenderのWeb Serviceで動作するランダム発言Discord Bot"""

import asyncio
import logging
import os
import random
from contextlib import suppress

from aiohttp import web
import discord
from discord.ext import commands, tasks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))
SPEAK_PROBABILITY = float(os.getenv("SPEAK_PROBABILITY", "0.2"))
MESSAGES = [
    "ふと思いついたことをつぶやいてみる。",
    "今日は何かいいことがありそう。",
    "みんな元気かな。",
]

intents = discord.Intents.default()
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

    message = random.choice(MESSAGES)
    await channel.send(message)
    logger.info("発言しました: channel=%s message=%s", CHANNEL_ID, message)


@random_speaker.before_loop
async def before_random_speaker():
    """ランダム発言処理をBot接続後まで待機する"""
    await bot.wait_until_ready()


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
