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
HISTORY_CHANNEL_ID = int(os.environ["HISTORY_CHANNEL_ID"])
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))
SPEAK_PROBABILITY = float(os.getenv("SPEAK_PROBABILITY", "0.2"))
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "100"))
MAX_WORD_LENGTH = int(os.getenv("MAX_WORD_LENGTH", "6"))
_allowed_bot_id = os.getenv("ALLOWED_BOT_ID")
ALLOWED_BOT_ID = int(_allowed_bot_id) if _allowed_bot_id else None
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
    """ランダム発言"""
    if random.random() >= SPEAK_PROBABILITY:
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
        words = await collect_words(channel, history_channel)
        message = create_text(words)
    await channel.send(message)
    logger.info("ランダム発言済")


@random_speaker.before_loop
async def before_random_speaker():
    """ランダム発言処理をBot接続後まで待機する"""
    await bot.wait_until_ready()


@bot.event
async def on_message(message):
    """メッセージ受信時に内容に応じて返答する"""
    if message.author.bot:
        if ALLOWED_BOT_ID is None or message.author.id != ALLOWED_BOT_ID:
            return

    logger.info("メッセージ受信")
    content = message.content
    channel = message.channel

    if channel.id != CHANNEL_ID:
        return

    if random.random() < 0.3:
        return

    if re.search(r"かわいい|カワイイ|可愛い|えらい|エライ|偉い|すごい|スゴイ|凄い", content):
        await channel.send("えへへ")
        if random.random() < 0.5:
            return

    if re.search(r"キャベツ|きゃべつ", content):
        await channel.send("きゃべつおいしい")
        return

    if re.search(r"レタス|れたす", content):
        await channel.send("きゃべつがいい")
        return

    if re.search(r"ほめ|褒め", content):
        await channel.send("えらい")
        return

    if re.search(r"あなた|貴方|きみ|君|お前|おまえ|うに|ウニ|雲丹", content):
        await channel.send("うにだよ")
        if random.random() < 0.5:
            return

    if re.search(r"ごめん|ゴメン", content):
        await channel.send("ゆるすよ")
        return

    if re.search(r"おめでとう|おいわい|祝|勝", content):
        await channel.send("おめでとう")
        return

    if re.search(r"なに|何|なんで|なんだ", content):
        await channel.send("なんだろね")
        return

    if re.search(r"わからん|わかる|わからない|分からん|分かる|分からない", content):
        await channel.send("わかんない")
        return

    if "www" in content:
        await channel.send("そうげん？")
        return

    if re.search(r"色|カラー", content):
        await channel.send("ﾍﾟｯ")
        color_code = create_random_color_code()
        embed = discord.Embed(
            title=color_code,
            color=int(color_code.lstrip("#"), 16),
        )
        await channel.send(embed=embed)

    if random.random() < 0.5:
        history_channel = bot.get_channel(HISTORY_CHANNEL_ID)
        if history_channel is not None:
            words = await collect_words(channel, history_channel)
            await channel.send(create_text(words))
    return

    # コマンド処理したいときは記載
    # await bot.process_commands(message)


async def collect_words(*channels):
    """複数チャンネルの履歴から単語らしい文字列を収集する

    Args:
        *channels (discord.abc.Messageable): 履歴を取得するチャンネル

    Returns:
        list[str]: 履歴から抽出した単語のリスト
    """
    words = []

    for channel in channels:
        try:
            async for history_message in channel.history(limit=HISTORY_LIMIT):
                if history_message.author.bot:
                    continue
                words.extend(extract_words(history_message.content))
        except discord.Forbidden:
            logger.warning(
                "メッセージ履歴を取得する権限がない: channel=%s",
                channel.id,
            )
        except discord.HTTPException as error:
            logger.warning(
                "メッセージ履歴の取得に失敗: channel=%s error=%s",
                channel.id,
                error,
            )

    return words


def extract_words(text):
    """メッセージから短い単語候補を抽出する

    Args:
        text (str): 解析対象のメッセージ本文

    Returns:
        list[str]: 抽出した短い文字列のリスト
    """
    text = re.sub(r"https?://\S+", "", text)
    chunks = re.split(
        r"[\s、。！？!?.,，．:：;；「」『』（）()]+|"
        r"は|が|を|に|へ|で|と|も|の|や|ね|よ|から|まで|より|って",
        text,
    )

    words = []
    for chunk in chunks:
        chunk = re.sub(r"[^ぁ-んァ-ン一-龥A-Za-z0-9]", "", chunk)
        if not chunk:
            continue

        for start in range(0, len(chunk), MAX_WORD_LENGTH):
            word = chunk[start:start + MAX_WORD_LENGTH]
            if word:
                words.append(word)

    return words


def create_text(words):
    """履歴の単語からランダムな発言を作る

    Args:
        words (list[str]): 履歴から抽出した単語のリスト

    Returns:
        str: 生成した発言
    """
    if not words:
        return random.choice(MESSAGES)

    word = random.choice(words)
    suffix = random.choice(["", "！", "？", "だね", "かも", "なの"])
    return word + suffix


def create_random_color_code():
    """ランダムなカラーコードを生成する

    Returns:
        str: #RRGGBB形式のカラーコード
    """
    color_value = random.randint(0, 0xFFFFFF)
    return f"#{color_value:06X}"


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
