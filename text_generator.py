"""履歴の単語からBotの発言を生成する処理"""

import os
import random
import re
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
STOPWORDS_FILE = BASE_DIR / "stopwords.txt"
MIN_WORD_LENGTH = int(os.getenv("MIN_WORD_LENGTH", "2"))
MAX_WORD_LENGTH = int(os.getenv("MAX_WORD_LENGTH", "6"))
MAX_WORD_FREQUENCY = int(os.getenv("MAX_WORD_FREQUENCY", "3"))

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
        if is_valid_word(word):
            words.append(word)
    return words


def is_valid_word(word):
    """単語候補が発言に適しているか判定する"""
    if word in STOP_WORDS or word.startswith(INVALID_STARTS):
        return False
    if word.endswith(PARTICLE_ENDINGS):
        return False
    if re.match(r"^[はがをにへでともなのやねよ](?=[ァ-ン一-龥])", word):
        return False
    if not MIN_WORD_LENGTH <= len(word) <= MAX_WORD_LENGTH:
        return False
    if word.isdigit():
        return False
    return bool(re.search(r"[ぁ-んァ-ン一-龥A-Za-z]", word))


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
    candidates = {
        word: min(count, MAX_WORD_FREQUENCY)
        for word, count in word_counts.items()
        if is_valid_word(word)
    }
    for word in FIXED_WORDS:
        if is_valid_word(word):
            candidates.setdefault(word, 1)

    if not candidates:
        return random.choice(MESSAGES)

    candidate_words = list(candidates)
    weights = [score_word(word, candidates[word]) for word in candidate_words]
    combination_words = [
        word for word in candidate_words
        if candidates[word] >= 2 or word in FIXED_WORDS
    ]
    combination_weights = [
        score_combination_word(word, candidates[word])
        for word in combination_words
    ]

    if len(combination_words) >= 2 and random.random() < 0.4:
        first_word = random.choices(
            combination_words, weights=combination_weights, k=1,
        )[0]
        remaining_words = [
            word for word in combination_words if word != first_word
        ]
        remaining_weights = [
            score_combination_word(word, candidates[word])
            for word in remaining_words
        ]
        second_word = random.choices(
            remaining_words, weights=remaining_weights, k=1,
        )[0]
        msg = f"{first_word}{random.choice(CONNECTORS)}{second_word}"
    else:
        msg = random.choices(candidate_words, weights=weights, k=1)[0]

    if random.random() < 0.1:
        msg = f"{random.choice(PREFIXES)}{msg}"
    return append_suffix(msg)


def score_combination_word(word, frequency):
    """組み合わせ発言用の単語選択重みを計算する"""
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
