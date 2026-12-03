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
NOUN = "名詞"
PART = "助詞"
VERB = "動詞"
AUX = "助動詞"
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
        logger.warning("チャンネルを取得できない: %s", CHANNEL_ID)
        return

    word_groups = await collect_word_groups(channel)
    if not word_groups[NOUN]:
        message = random.choice(MESSAGES)
    elif random.random() < 0.5:
        message = random.choice(word_groups[NOUN])
    else:
        message = create_text(word_groups)

    await channel.send(message)
    logger.info("発言しました: channel=%s message=%s", CHANNEL_ID, message)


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
    channel = message.channel

    if re.search(r"かわいい|カワイイ|可愛い|えらい|エライ|偉い|すごい|スゴイ|凄い", content):
        await channel.send("えへへ")
        return

    if "キャベツ" in content:
        await channel.send("きゃべつおいしい")
        return

    if "かしこさ" in content:
        await channel.send("かしこさはひみつ")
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
        await channel.send("くさ！")
        return

    if random.random() < 0.2:
        word_groups = await collect_word_groups(channel)
        message = create_text(word_groups)
        await channel.send(message)
    return

    # コマンド処理したいときは記載
    # await bot.process_commands(message)


async def collect_word_groups(channel):
    """チャンネル履歴を品詞別に分類する

    Args:
        channel (discord.abc.Messageable): 履歴を取得するチャンネル

    Returns:
        dict[str, list[str]]: 品詞ごとの単語リスト
    """
    from janome.tokenizer import Tokenizer

    groups = {NOUN: [], PART: [], VERB: [], AUX: []}
    tokenizer = Tokenizer()

    try:
        async for history_message in channel.history(limit=HISTORY_LIMIT):
            if history_message.author.bot:
                continue

            for token in tokenizer.tokenize(history_message.content):
                part_of_speech = token.part_of_speech.split(",")[0]
                if part_of_speech in groups and token.surface.strip():
                    groups[part_of_speech].append(token.surface)
    except discord.Forbidden:
        logger.warning("メッセージ履歴を取得する権限がない")
    except discord.HTTPException as error:
        logger.warning("メッセージ履歴の取得に失敗: %s", error)

    return groups


def get_word(word_type, word_groups):
    """指定した品詞から単語を1つ選ぶ"""
    if not word_groups.get(word_type):
        return ""
    return random.choice(word_groups[word_type])


def create_text(word_groups):
    """履歴の単語からランダムな文を作る

    Args:
        word_groups (dict[str, list[str]]): 品詞ごとの単語リスト

    Returns:
        str: 生成した文
    """
    joiners = ["は", "が", ""]
    noun = get_word(NOUN, word_groups)
    if not noun:
        return random.choice(MESSAGES)

    if random.random() < 0.5:
        text = noun
    else:
        text = get_word(PART, word_groups) + noun

    if text and random.random() < 0.5:
        verb = get_word(VERB, word_groups)
        if verb:
            text += random.choice(joiners) + verb

    if text and random.random() < 0.3:
        auxiliary = get_word(AUX, word_groups)
        if auxiliary:
            text += random.choice(joiners) + auxiliary

    if random.random() < 0.5:
        suffix = "！"
    else:
        suffix = "？"
    return text + suffix


def create_res_text(text, word_groups):
    """文中の名詞を履歴由来の名詞に置き換える

    Args:
        text (str): 置き換え対象の文
        word_groups (dict[str, list[str]]): 品詞ごとの単語リスト

    Returns:
        str: 名詞を置き換えた文
    """
    from janome.tokenizer import Tokenizer

    tokenizer = Tokenizer()
    result = []
    for token in tokenizer.tokenize(str(text)):
        if token.part_of_speech.startswith(NOUN) and word_groups[NOUN]:
            result.append(get_word(NOUN, word_groups))
        else:
            result.append(token.surface)
    return "".join(result)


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
