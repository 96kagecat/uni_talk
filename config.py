"""Discord Botの環境設定と運用定数"""

import os
from pathlib import Path


TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
HISTORY_CHANNEL_ID = int(os.environ["HISTORY_CHANNEL_ID"])

# 動作確認用のチャンネル（未設定時は無効）
_test_channel_id = os.getenv("TEST_CHANNEL_ID")
TEST_CHANNEL_ID = int(_test_channel_id) if _test_channel_id else None
LEAFY_GREEN_EMOJI_NAME = "leafy_green"

# 定期発言と履歴取得の設定
INTERVAL_SECONDS = int(os.getenv("INTERVAL_SECONDS", "60"))
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "100"))
HISTORY_CACHE_SECONDS = 300
HISTORY_RATE_LIMIT_COOLDOWN = 300

# 単語抽出の設定
MAX_WORD_LENGTH = 10  # 最大文字数
MIN_WORD_LENGTH = 2  # 最小文字数
MAX_WORD_FREQUENCY = int(os.getenv("MAX_WORD_FREQUENCY", "3"))

# Botの履歴読み込みを許可するBot ID
_allowed_bot_id = os.getenv("ALLOWED_BOT_ID")
ALLOWED_BOT_ID = int(_allowed_bot_id) if _allowed_bot_id else None

# 429発生時の送信停止時間
RATE_LIMIT_COOLDOWN = 120

# RenderのHTTPサーバー設定
PORT = int(os.getenv("PORT", "10000"))

# 文章生成の設定
BASE_DIR = Path(__file__).resolve().parent
STOPWORDS_FILE = BASE_DIR / "stopwords.txt"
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
INVALID_STARTS = (
    "っ", "ッ", "ゃ", "ゅ", "ょ", "ャ", "ュ", "ョ",
    "ぁ", "ぃ", "ぅ", "ぇ", "ぉ", "ァ", "ィ", "ゥ", "ェ", "ォ",
    "ゎ", "ヮ", "ゕ", "ゖ", "ヵ", "ヶ", "ー", "ん",
)
PARTICLE_ENDINGS = (
    "は", "が", "を", "に", "へ", "で", "と", "も", "の", "や",
    "ね", "よ", "てみ",
)
PREFIXES = (
    "おおきい", "ちいさい", "とげとげ", "ふわふわ", "たくさんの",
    "ちょっとの", "うにの",
)
SUFFIXES = [
    "", "", "", "！", "！", "？", "？", "？", "？", "ね", "だね",
    "だよ", "かも", "かな", "かもね", "なの", "みたい", "っぽい",
]
FIXED_WORDS = ["うに", "きゃべつ", "とげとげ", "かわいい"]
