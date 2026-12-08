"""RenderのWeb Serviceで動作するランダム発言Discord Bot"""

import asyncio
import logging
import os
import random
import re
from collections import Counter
from contextlib import suppress
from pathlib import Path

import discord
from aiohttp import web
from discord.ext import commands, tasks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
STOPWORDS_FILE = BASE_DIR / "stopwords.txt"

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
# 動作確認用のチャンネル
TEST_CHANNEL_ID = 1183223236905943070
HISTORY_CHANNEL_ID = int(os.environ["HISTORY_CHANNEL_ID"])
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "100"))
MAX_WORD_LENGTH = int(os.getenv("MAX_WORD_LENGTH", "6"))
MIN_WORD_LENGTH = int(os.getenv("MIN_WORD_LENGTH", "2"))
MAX_WORD_FREQUENCY = int(os.getenv("MAX_WORD_FREQUENCY", "3"))
# エラー時にメッセージを停止する時間
RATE_LIMIT_COOLDOWN = 120
# 取得した過去メッセージの単語を何秒間再利用するか
HISTORY_CACHE_SECONDS = 300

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
CONNECTORS = ("", "は", "と", "の", "も", "が")
STOP_WORDS = {
    line.strip()
    for line in STOPWORDS_FILE.read_text(encoding="utf-8").splitlines()
    if line.strip()
}
INVALID_STARTS = (
    "っ", "ッ",
    "ゃ", "ゅ", "ょ",
    "ャ", "ュ", "ョ",
    "ぁ", "ぃ", "ぅ", "ぇ", "ぉ",
    "ァ", "ィ", "ゥ", "ェ", "ォ",
    "ゎ", "ヮ",
    "ゕ", "ゖ", "ヵ", "ヶ",
    "ー",
    "ん",
)
PARTICLE_ENDINGS = (
    "は",
    "が",
    "を",
    "に",
    "へ",
    "で",
    "と",
    "も",
    "の",
    "や",
    "ね",
    "よ",
    "てみ",
)
PREFIXES = (
    "おおきい",
    "ちいさい",
    "とげとげ",
    "ふわふわ",
    "たくさんの",
    "ちょっとの",
    "うにの",
)
SUFFIXES = [
    "",
    "",
    "",
    "！",
    "！",
    "？",
    "？",
    "？",
    "？",
    "ね",
    "だね",
    "だよ",
    "かも",
    "かな",
    "かもね",
    "なの",
    "みたい",
    "っぽい",
]

# デフォルトで発言候補になる言葉
FIXED_WORDS = ["うに", "きゃべつ", "とげとげ", "かわいい"]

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

    if channel.id != CHANNEL_ID and channel.id != TEST_CHANNEL_ID:
        return

    # 履歴を読み込むチャンネルの設定
    channels = [channel]
    history_channel = bot.get_channel(HISTORY_CHANNEL_ID)
    if history_channel:
        channels.append(history_channel)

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


async def collect_words(channels):
    """複数チャンネルの履歴から単語らしい文字列を収集する

    Args:
        channels (list): 履歴を取得するチャンネルのリスト

    Returns:
        list[str]: 履歴から抽出した単語のリスト
    """
    unique_channels = {
        channel.id: channel
        for channel in channels
    }
    cache_key = tuple(sorted(unique_channels))
    now = asyncio.get_running_loop().time()

    cached = _history_cache.get(cache_key)
    if cached and now - cached["updated_at"] < HISTORY_CACHE_SECONDS:
        logger.info("履歴キャッシュを使用: channels=%s", cache_key)
        return cached["words"].copy()

    async with _history_lock:
        now = asyncio.get_running_loop().time()
        cached = _history_cache.get(cache_key)
        if cached and now - cached["updated_at"] < HISTORY_CACHE_SECONDS:
            logger.info("履歴キャッシュを使用: channels=%s", cache_key)
            return cached["words"].copy()

        words = []
        failed = False
        for channel in unique_channels.values():
            try:
                async for history_message in channel.history(
                    limit=HISTORY_LIMIT,
                ):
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


def extract_words(text):
    """メッセージから条件に合う短い単語候補を抽出する

    Args:
        text (str): 解析対象のメッセージ本文

    Returns:
        list[str]: 抽出した文字列のリスト
    """
    text = re.sub(r"https?://\S+", " ", text)
    chunks = re.split(
        r"[\s、。！？!?.,，．:：;；「」『』（）()]+|"
        r"は|が|を|に|へ|で|と|も|の|や|ね|よ|から|まで|より|って",
        text,
    )

    words = []
    for chunk in chunks:
        word = re.sub(r"[^ぁ-んァ-ン一-龥ーA-Za-z0-9]", "", chunk)
        if not is_valid_word(word):
            continue
        words.append(word)

    return words


def is_valid_word(word):
    """単語候補が発言に適しているか判定する"""
    if word in STOP_WORDS:
        return False
    if word.startswith(INVALID_STARTS):
        return False
    if word.endswith(PARTICLE_ENDINGS):
        return False
    if re.match(r"^[はがをにへでともなのやねよ](?=[ァ-ン一-龥])", word):
        return False
    if not MIN_WORD_LENGTH <= len(word) <= MAX_WORD_LENGTH:
        return False
    if word.isdigit():
        return False
    if not re.search(r"[ぁ-んァ-ン一-龥A-Za-z]", word):
        return False
    return True


def append_suffix(word):
    """単語と語尾を重複なく結合する

    Args:
        word (str): 語尾を付ける単語または発言

    Returns:
        str: 重複部分を除いて結合した発言
    """
    suffix = random.choice(SUFFIXES)
    max_overlap = min(len(word), len(suffix))

    for overlap in range(max_overlap, 0, -1):
        if word[-overlap:] == suffix[:overlap]:
            return word + suffix[overlap:]

    return word + suffix


def create_text(words):
    """履歴の単語と固定辞書から発言を作る

    Args:
        words (list[str]): 履歴から抽出した単語のリスト

    Returns:
        str: 生成した発言
    """
    word_counts = Counter(words)
    candidates = {}

    for word, count in word_counts.items():
        if is_valid_word(word):
            candidates[word] = min(count, MAX_WORD_FREQUENCY)

    for word in FIXED_WORDS:
        if is_valid_word(word):
            candidates.setdefault(word, 1)

    if not candidates:
        return random.choice(MESSAGES)

    candidate_words = list(candidates)
    weights = [score_word(word, candidates[word]) for word in candidate_words]

    # 複数回出現した単語または固定語だけを組み合わせる
    combination_words = [
        word for word in candidate_words
        if candidates[word] >= 2 or word in FIXED_WORDS
    ]
    combination_weights = [
        score_combination_word(word, candidates[word])
        for word in combination_words
    ]

    if len(combination_words) >= 2 and random.random() < 0.4:
        # 単語を2つ組み合わせて発言
        first_word = random.choices(
            combination_words,
            weights=combination_weights,
            k=1,
        )[0]
        remaining_words = [
            word for word in combination_words if word != first_word
        ]
        remaining_weights = [
            score_combination_word(word, candidates[word])
            for word in remaining_words
        ]
        second_word = random.choices(
            remaining_words,
            weights=remaining_weights,
            k=1,
        )[0]
        connector = random.choice(CONNECTORS)
        msg = f"{first_word}{connector}{second_word}"
    else:
        # 一つで発言
        msg = random.choices(candidate_words, weights=weights, k=1)[0]

    if random.random() < 0.1:
        prefix = random.choice(PREFIXES)
        msg = f"{prefix}{msg}"

    return append_suffix(msg)


def score_combination_word(word, frequency):
    """組み合わせ発言用の単語選択重みを計算する

    Args:
        word (str): 重みを計算する単語
        frequency (int): 単語の出現回数

    Returns:
        float: 組み合わせ発言用の選択重み
    """
    score = score_word(word, frequency)
    if re.fullmatch(r"[ぁ-ん]+", word):
        score *= 0.3
    return score


def score_word(word, frequency):
    """単語候補の選択重みを計算する"""
    score = 1.0 + min(frequency, MAX_WORD_FREQUENCY)
    if 2 <= len(word) <= 4:
        score += 2.0
    if re.search(r"[一-龥]", word):
        score += 2.0
    if re.search(r"[ァ-ン]", word):
        score += 1.0
    if re.fullmatch(r"[ぁ-ん]+", word):
        score *= 0.7
    if word in FIXED_WORDS:
        score += 1.0
    return score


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
