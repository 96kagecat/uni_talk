# coding: utf-8
import string
from chatterbot import languages
from chatterbot import utils
from nltk import pos_tag
from nltk.data import load as load_data
from nltk.corpus import wordnet, stopwords
from nltk.corpus.reader.wordnet import WordNetError
import MeCab
import ipadic

Japanese_Tag_Conversion = {
  "形容詞": "ADJ",
  "接尾詞": "ADP",
  "副詞": "ADV",
  "助動詞": "AUX",
  "接続詞": "CONJ",
  "等位接続詞": "CCONJ",
  "限定詞": "DET",
  "感動詞": "INTJ",
  "名詞": "NOUN",
  "数詞": "NUM",
  "助詞": "PART",
  "代名詞": "PRON",
  "固有名詞": "PROPN",
  "句読点": "PUNCT",
  "記号": "SYM",
  "動詞": "VERB",
  "不明な語": "UKW"
}

CHASEN_ARGS = r' -F "%m\t%f[7]\t%f[6]\t%F-[0,1,2,3]\t%f[4]\t%f[5]\n"'
CHASEN_ARGS += r' -U "%m\t%m\t%m\t%F-[0,1,2,3]\t\t\n"'


class PosHypernymTagger(object):
  """
    For each non-stopword in a string, return a string where each word is a
    hypernym preceded by the part of speech of the word before it.
    """

  def __init__(self, language=None):
    self.language = language or languages.ENG

    self.sentence_tokenizer = None
    self.stopwords = None

    # 2022/07/20
    # self.tagger = MeCab.Tagger("-Owakati")
    self.tagger = MeCab.Tagger(ipadic.MECAB_ARGS + CHASEN_ARGS)

  def initialize_nltk_stopwords(self):
    """
        Download required NLTK stopwords corpus if it has not already been downloaded.
        """
    utils.nltk_download_corpus('stopwords')

  def initialize_nltk_wordnet(self):
    """
        Download required NLTK corpora if they have not already been downloaded.
        """
    utils.nltk_download_corpus('corpora/wordnet')

  def initialize_nltk_punkt(self):
    """
        Download required NLTK punkt corpus if it has not already been downloaded.
        """
    utils.nltk_download_corpus('punkt')

  def initialize_nltk_averaged_perceptron_tagger(self):
    """
        Download the NLTK averaged perceptron tagger that is required for this algorithm
        to run only if the corpora has not already been downloaded.
        """
    utils.nltk_download_corpus('averaged_perceptron_tagger')

  def get_stopwords(self):
    """
        Get the list of stopwords from the NLTK corpus.
        """
    if self.stopwords is None:
      self.stopwords = stopwords.words(self.language.ENGLISH_NAME.lower())

    return self.stopwords

  def tokenize_sentence(self, sentence):
    """
        Tokenize the provided sentence.
        """
    if self.sentence_tokenizer is None:
      try:
        self.sentence_tokenizer = load_data(
          'tokenizers/punkt/{language}.pickle'.format(
            language=self.language.ENGLISH_NAME.lower()))
      except LookupError:
        # Fall back to English sentence splitting rules if a language is not supported
        self.sentence_tokenizer = load_data(
          'tokenizers/punkt/{language}.pickle'.format(
            language=languages.ENG.ENGLISH_NAME.lower()))

    return self.sentence_tokenizer.tokenize(sentence)

  def stem_words(self, words):
    """
        Return the first character of the word in place of a part-of-speech tag.
        """
    return [(
      word,
      word.lower()[0],
    ) for word in words]

  def get_pos_tags(self, words):
    try:
      # pos_tag supports eng and rus
      tags = pos_tag(words, lang=self.language.ISO_639)
    except NotImplementedError:
      tags = self.stem_words(words)
    except LookupError:
      tags = self.stem_words(words)

    return tags

  def get_hypernyms(self, pos_tags):
    """
        Return the hypernyms for each word in a list of POS tagged words.
        """
    results = []

    for word, pos in pos_tags:
      try:
        synsets = wordnet.synsets(word,
                                  utils.treebank_to_wordnet(pos),
                                  lang=self.language.ISO_639)
      except WordNetError:
        synsets = None
      except LookupError:
        # Don't return any synsets if the language is not supported
        synsets = None

      if synsets:
        synset = synsets[0]
        hypernyms = synset.hypernyms()

        if hypernyms:
          results.append(hypernyms[0].name().split('.')[0])
        else:
          results.append(word)
      else:
        results.append(word)

    return results

  def get_bigram_pair_string_old(self, text):
    """
        For example:
        What a beautiful swamp

        becomes:

        DT:beautiful JJ:wetland
        """
    WORD_INDEX = 0
    POS_INDEX = 1

    pos_tags = []

    for sentence in self.tokenize_sentence(text.strip()):

      # Remove punctuation
      if sentence and sentence[-1] in string.punctuation:
        sentence_with_punctuation_removed = sentence[:-1]

        if sentence_with_punctuation_removed:
          sentence = sentence_with_punctuation_removed

      words = sentence.split()

      pos_tags.extend(self.get_pos_tags(words))

    hypernyms = self.get_hypernyms(pos_tags)

    high_quality_bigrams = []
    all_bigrams = []

    word_count = len(pos_tags)

    if word_count == 1:
      all_bigrams.append(pos_tags[0][WORD_INDEX].lower())

    for index in range(1, word_count):
      word = pos_tags[index][WORD_INDEX].lower()
      previous_word_pos = pos_tags[index - 1][POS_INDEX]
      if word not in self.get_stopwords() and len(word) > 1:
        bigram = previous_word_pos + ':' + hypernyms[index].lower()
        high_quality_bigrams.append(bigram)
        all_bigrams.append(bigram)
      else:
        bigram = previous_word_pos + ':' + word
        all_bigrams.append(bigram)
      # print(">>bigrams : ",bigram)

    if high_quality_bigrams:
      all_bigrams = high_quality_bigrams

    return ' '.join(all_bigrams)

  # 2022/07/20
  def get_text_index_string(self, text):
    """
      bigramペアを作成するクラスメソッドです。
      この機能を使用使用するには、ChatterBot初期化時に
      tagger=MecabTagger
      のように渡します。
      bigramの要素は、「カナ文字：品詞」の形に作成されます。
      """
    bigram_pairs = []

    document = self.tagger.parseToNode(text).next

    # ストップワードの取得
    with open('stopwords.txt', "r", encoding="utf-8") as file:
      slothlib_stopwords = file.read().splitlines()

    if document:
      tokens = []
      while document.next:
        feature = document.feature.split(',')
        word = feature[-3]

        # リスト内の要素は除外
        if feature[0] in ['補助記号', '記号']:
          pass
        elif word in slothlib_stopwords:
          # ストップワードは除外
          pass
        elif len(word) == 1 and 12353 <= ord(word) <= 12542:
          # 一文字でひらがなカタカナは除外
          pass
        else:
          tag = "UKW"
          if feature[0] in Japanese_Tag_Conversion.keys():
            tag = Japanese_Tag_Conversion[feature[0]]

          # 品詞：テキストのペア
          tokens.append(tag)
          tokens.append(word)

        document = document.next

      for index in range(2, len(tokens), 2):
        bigram_pairs.append('{}:{}'.format(tokens[index], tokens[index - 3]))

    # 1形態素の場合
    if not bigram_pairs:
      document = self.tagger.parseToNode(text).next
      while document.next:
        feature = document.feature.split(',')
        word = feature[-3]

        if feature[0] in ['補助記号', '記号']:
          pass
        elif word in slothlib_stopwords:
          # ストップワードは除外
          pass
        elif len(word) == 1 and 12353 <= ord(word) <= 12542:
          # 一文字でひらがなカタカナは除外
          pass
        else:
          bigram_pairs.append(feature[-3])
        document = document.next

    if len(bigram_pairs) == 0:
      bigram_pairs = text

    return ' '.join(bigram_pairs)
