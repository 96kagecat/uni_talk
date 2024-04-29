import re
import os
import discord
import sqlite3
import random
import pandas as pd
import numpy as np
import MeCab
import ipadic
import emoji
import wikipedia
import datetime
from chatterbot import ChatBot
from chatterbot.trainers import ListTrainer
import my_tagging as tg
from my_tagging import PosHypernymTagger  # 自作Taggerをインポート
from server import keep_alive
from numeron import numeron_main

NOUN = 'NOUN'
PART = 'PART'
VERB = 'VERB'
AUX = 'AUX'

# アクセストークン
TOKEN = os.getenv("TOKEN")
TALK_ID= os.getenv("TALK_ID")

# 接続に必要なオブジェクトを生成
client = discord.Client(intents=discord.Intents.all())

# カラム内の文字数。
pd.set_option("display.max_colwidth", 255)
# 使用言語の設定
wikipedia.set_lang("jp")

bot = ChatBot(name="TalkBot", tagger=PosHypernymTagger)

# 学習用（最初だけ実行）
# trainer = ListTrainer(bot)
# training_ = open('chat.txt', 'r').readlines()
# trainer.train(training_)

# ヌメロンモード
numeron_flg = False

# 絵文字除外リスト
noem_list = [0x1F595]

def get_emoji():
  """
            ランダムに絵文字を取得する
            """
  emoji_list = []
  for i in range(0x1F300, 0x1FA95):
    ch = chr(i)
    if emoji.is_emoji(ch) and not ch in noem_list:
      emoji_list.append(ch)
  return np.random.choice(emoji_list)


def add_emoji(txt):
  '''確率で絵文字を付ける'''
  if random.random() < 0.6:
    txt += get_emoji() * random.randint(1, 3)
  return txt


def get_word(word):
  '''
            DBから言葉を取得する
            '''
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select search_text from statement where search_text like '%{}%'".format(
    word)
  data = pd.read_sql_query(sql, conn)
  txt = data.loc[random.randint(0, data.size - 1)].to_string()
  if random.random() < 0.5:
    i = txt.find(word)
  else:
    i = txt.rfind(word)
  st_part = i + (len(word) + 1)
  en_part = txt.find(' ', st_part)
  en_part = en_part if en_part > -1 else len(txt)
  if 'ch_text' in txt[st_part:en_part]:
    return ""
  else:
    return txt[st_part:en_part]


def get_word_single():
  '''
            DBから言葉を取得する(品詞記載なし)
            '''
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select search_text from statement where search_text not like '%:%' and LENGTH(search_text)>1"
  data = pd.read_sql_query(sql, conn)
  txt = data.loc[random.randint(0, data.size - 1)].to_string()
  if 'ch_text' in txt:
    return ""
  else:
    if random.random() < 0.5:
      txt = "# " + txt
    k_list = ["！", "？"]
    return txt + random.choice(k_list)


def delete_word():
  """
    会話ログ優先で一番古いデータを削除する
    """
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select count(*) as count from statement"
  data = pd.read_sql_query(sql, conn)
  if int(data.iloc[0].values) > 100:
    cur = conn.cursor()
    del_sql = """DELETE from statement where id IN 
                    (SELECT id FROM statement ORDER BY conversation ASC, created_at ASC LIMIT 2)"""
    cur.execute(del_sql)
    conn.commit()
    print('[Log:', datetime.datetime.now(), ']', '2件削除しました。')


def learn_QAtext(txt):
  """
    入力されたQAを覚える(○○は××だよ)
    """
  ha_indx = txt.find("は")
  dayo_index = txt.find("だよ", ha_indx)
  if ha_indx < 0 or dayo_index < 0:
    return
  q_txt = txt[0:ha_indx]
  a_txt = txt[ha_indx + 1:dayo_index]

  # DBに登録
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select MAX(id) as max from statement"
  data = pd.read_sql_query(sql, conn)
  id_1 = int(data.iloc[0].values) + 1
  insert_text(id_1, q_txt, "", conn)
  id_2 = int(data.iloc[0].values) + 2
  insert_text(id_2, a_txt, q_txt, conn)
  conn.commit()
  print('[Log:', datetime.datetime.now(), ']', '登録しました。id:', id_1, ",", id_2)
  return "わかった！"


def insert_text(id, txt, in_response_to, conn):
  cur = conn.cursor()
  dt_now = datetime.datetime.now()
  search_in_response_to = ""
  search_text = PosHypernymTagger.get_text_index_string(
    PosHypernymTagger(), txt)
  if len(in_response_to) > 0:
    search_in_response_to = PosHypernymTagger.get_text_index_string(
      PosHypernymTagger(), in_response_to)
  sql = """INSERT INTO statement VALUES({id},"{text}","{search_text}","training","{dt_now}","{in_response_to}","{search_in_response_to}","")""".format(
    id=id,
    text=txt,
    search_text=search_text,
    dt_now=dt_now,
    in_response_to=in_response_to,
    search_in_response_to=search_in_response_to)
  cur.execute(sql)


def learn_BANtext(txt):
  """
    入力された言葉を削除する(○○は言わないよ)
    """
  end_txt = "は言わないよ"
  if not txt.endswith(end_txt):
    return
  index = txt.rfind(end_txt)
  src_txt = txt[0:index]

  # DBから削除
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select count(*) as count from statement where text='{}'".format(
    src_txt)
  data = pd.read_sql_query(sql, conn)
  cnt = int(data.iloc[0].values)
  if cnt > 0:
    cur = conn.cursor()
    del_sql = "DELETE from statement where text='{}'".format(src_txt)
    cur.execute(del_sql)
    conn.commit()
    print('[Log:', datetime.datetime.now(), ']', cnt, '件削除しました。')
    return "わかった！"
  else:
    return "？"


def get_datacnt():
  """
    現在のデータ数を取得
    """
  conn = sqlite3.connect('./db.sqlite3')
  sql = "select count(*) as count from statement"
  data = pd.read_sql_query(sql, conn)
  cnt = int(data.iloc[0].values)
  return "かしこさは" + str(cnt) + "！"


def create_text():
  """
    ランダムで言葉を作る
    """
  list = ["は", "が", ""]

  if random.random() < 0.5:
    txt = get_word(NOUN)
  else:
    noun = get_word(NOUN)
    part = get_word(PART)
    txt = part + noun

  if len(txt) > 0 and random.random() < 0.5:
    verb = get_word(VERB)
    if len(verb) > 0:
      txt += random.choice(list)
      txt += verb

  if len(txt) > 0 and random.random() < 0.3:
    aux = get_word(AUX)
    if len(aux) > 0:
      txt += random.choice(list)
      txt += aux
  txt += '！'
  return txt


def create_res_text(text):
  text = str(text)
  tagger = MeCab.Tagger(ipadic.MECAB_ARGS + tg.CHASEN_ARGS)
  result = tagger.parse(text)
  result = [re.split('[,\t]', x) for x in result.splitlines()]
  for feature in result:
    if result.index(feature) + 1 == len(result):
      break
    if feature[-3] == "名詞-一般":
      word = feature[0]
      text = text.replace(word, get_word(NOUN))
  return text


def create_user_text(name):
  """
                ユーザー名を使ってランダムで言葉を作る
                """
  list = ["は", "が"]
  k_list = ["！", "？"]
  if random.random() < 0.3:
    word = get_word(NOUN)
  elif random.random() < 0.3:
    word = get_word(PART)
  else:
    word = get_word(VERB)
  txt = name + random.choice(list) + word + random.choice(k_list)
  return txt


def search_wiki(txt):
  """
    wiki検索
    """
  index = txt.rfind("って")
  if index < 0:
    return
  src_txt = txt[0:index]
  try:
    return wikipedia.page(src_txt).url
  except:
    return


@client.event
async def on_ready():
  # 起動したらターミナルにログイン通知が表示される
  print('[Log:', datetime.datetime.now(), ']', 'UniBotが動き出しました。')


@client.event
async def on_message(message):
  global numeron_flg
  """
      メッセージ受信時に動作する処理
    """
  # メッセージ送信者がBotだった場合無視する
  if (message.author.bot or numeron_flg): # and not message.author.id == int(TALK_ID):
    return

  if re.compile(r'ウニロン|ヌメロン').search(
      message.content):
    print('[Log:', datetime.datetime.now(), ']', 'ヌメロンSTART')
    numeron_flg = True
    await message.channel.send("ヌメロンやろ！")
    await numeron_main(client, message)
    numeron_flg = False
    print('[Log:', datetime.datetime.now(), ']', 'ヌメロンEND')
    return

  re_txt = learn_QAtext(message.content)
  if not re_txt:
    re_txt = learn_BANtext(message.content)
  if not re_txt:
    re_txt = search_wiki(message.content)
  if re_txt:
    await message.channel.send(re_txt)
    if random.random() < 0.5:
      return

  if re.compile(r'かわいい|カワイイ|可愛い|えらい|エライ|偉い|すごい|スゴイ|凄い').search(
      message.content):
    await message.channel.send(add_emoji("えへへ"))

  if 'キャベツ' in message.content:
    await message.channel.send(add_emoji("キャベツおいしい"))
    return
    
  if '絵' in message.content:
    await message.channel.send(add_emoji(""))
    return
    
  if 'かしこさ' in message.content:
    await message.channel.send(get_datacnt())
    return

  if re.compile(r'あなた|貴方|きみ|君|お前|おまえ|うに|ウニ|雲丹').search(message.content):
    await message.channel.send(add_emoji("うにだよ"))
    if random.random() < 0.5:
      return

  if re.compile(r'ごめん|ゴメン').search(message.content):
    await message.channel.send(add_emoji("ゆるすよ"))
    return

  if re.compile(r'おめでとう|おいわい|祝|勝').search(message.content):
    await message.channel.send(add_emoji("おめでとう"))
    return
    
  if re.compile(r'なに|何|なんで|なんだ').search(message.content):
    text = get_word(NOUN)
    if text != "" and len(text) > 0:
      if random.random() < 0.3:
          text = "# " + text
      await message.channel.send(text+"！")
      return

  if re.compile(r'わからん|わかる|わからない|分からん|分かる|分からない').search(message.content):
    text = get_word_single()
    if text != "" and len(text) > 0:
      await message.channel.send(text)
      return

  if 'www' in message.content:
    await message.channel.send(add_emoji("除草剤！"))

  if random.random() < 0.5:
    await message.channel.send(bot.get_response(message.content))

  if random.random() < 0.2:
    response = create_text()
  elif random.random() < 0.3:
    response = create_res_text(bot.get_response(message.content))
  elif random.random() < 0.1:
    name = str(message.author)
    response = create_user_text(name)
  else:
    response = ""
  if len(response) > 0:
    await message.channel.send(add_emoji(response))

  if random.random() < 0.1:
    text = get_word_single()
    if len(text) > 0:
      await message.channel.send(text)

  if random.random() < 0.05:
    await message.channel.send(
      add_emoji(random.choice(["なんで？", "すごい", "そうなの？"])))

  delete_word()


# ウェブサーバーを起動する
keep_alive()

# Botの起動とDiscordサーバーへの接続
client.run(TOKEN)
