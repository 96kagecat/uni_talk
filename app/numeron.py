import random
import asyncio

eat = 0
bite = 0

max_eat = 0  # 最大eat数
max_bite = 0  # 最大bite数
last_eat_num = []  # eatのあった予想数字
last_bite_num = []  # 最大biteのあった予想数字
predict_list = []  # 答えの候補
last_num = []  # 前回予想数字
last_eat_bite = ""  # 前回予想結果
num_history = []  # 予想履歴


def duplication_check(num):
  if len(num) == len(set(num)) and len(num) == 3:
    return True


def eat_bite_check(self_number, enemy_number):
  """
          EAT-BITE判定
          """
  global eat
  global bite
  eat = 0
  bite = 0
  if self_number[0] == enemy_number[0]:
    eat += 1
  elif self_number[0] in enemy_number:
    bite += 1
  else:
    pass

  if self_number[1] == enemy_number[1]:
    eat += 1
  elif self_number[1] in enemy_number:
    bite += 1
  else:
    pass

  if self_number[2] == enemy_number[2]:
    eat += 1
  elif self_number[2] in enemy_number:
    bite += 1
  else:
    pass

  return (str(eat) + 'EAT-' + str(bite) + 'BITE')


async def wait_messe(client, message):
  """
          入力待機
          """
  channel = message.channel

  def check(m):
    return not m.author.bot and m.channel == channel

  while True:
    try:
      messe = await client.wait_for('message', check=check, timeout=180)
    except asyncio.TimeoutError:
      await channel.send('時間切れです。ゲームを終了します。')
      return
    except:
      pass
    given_number = messe.content
    if str.isdecimal(given_number) and duplication_check(given_number):
      return list(given_number)
    elif '終わり' == given_number:
      return
    else:
      await channel.send('3桁の数値を重複無しで再入力してください。')


def create_number():
  """
          適当な数字を生成（重複なし）
          """
  global predict_list
  predict_list = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
  # 1桁目
  num_1 = str(random.randint(0, 9))
  # 2桁目
  while True:
    num_2 = str(random.randint(0, 9))
    if num_1 != num_2:
      break
  # 3桁目
  while True:
    num_3 = str(random.randint(0, 9))
    if num_1 != num_3 and num_2 != num_3:
      break
  return [num_1, num_2, num_3]


def create_predict_number():
  """
          数字を生成し予想する
          """
  global max_eat, max_bite, last_eat_num, last_bite_num, predict_list, last_num
  while True:
    num_1 = ""
    num_2 = ""
    num_3 = ""

    def random_set_eat(max, num):
      nonlocal num_1, num_2, num_3
      """
        ランダムで絞った数を設定(eat)
        """
      list = [0, 1, 2]
      for i in range(max):
        num_i = random.choice(list)
        list.remove(num_i)
        if num_i == 0:
          num_1 = num[num_i]
        elif num_i == 1:
          num_2 = num[num_i]
        else:
          num_3 = num[num_i]

    def random_set_bite(max, num):
      nonlocal num_1, num_2, num_3
      """
            ランダムで絞った数を設定(bite)
            """
      i = 1
      list = [0, 1, 2]
      for val in num:
        num_i = random.choice(list)
        list.remove(num_i)
        if num_i == 0:
          num_1 = str(val)
        elif num_i == 1:
          num_2 = str(val)
        else:
          num_3 = str(val)
        if i == max:
          break
        i += 1

    def set_common_val():
      nonlocal num_1, num_2, num_3
      """
            共通する値を設定
            """
      if last_num == last_eat_num:
        return

      for num in last_num:
        i = last_num.index(num)
        if num in last_eat_num and last_eat_num.index(num) == i:
          last_eat_num[i] = num
          if i == 0:
            num_1 = num
          elif i == 1:
            num_2 = num
          else:
            num_3 = num

    # 前回の結果を取得
    if len(last_eat_bite) > 0:
      last_eat = int(last_eat_bite[0])
      last_bite = int(last_eat_bite[5])

      # 一致しない数字を候補から削除
      if last_eat == 0 and last_bite == 0:
        for i in last_num:
          val = int(i)
          if val in predict_list:
            predict_list.remove(val)

      # 合計が３の場合はその数字の中から絞る
      if last_eat + last_bite == 3:
        last_eat_num = ["", "", ""]
        if max_eat <= last_eat:
          set_common_val()
        predict_list = list(last_num)
        if last_eat == 0:
          while True:
            num_1 = str(random.choice(predict_list))
            while True:
              num_2 = str(random.choice(predict_list))
              if num_1 != num_2:
                break
            while True:
              num_3 = str(random.choice(predict_list))
              if num_1 != num_3 and num_2 != num_3:
                break
            last_eat_num = [num_1, num_2, num_3]
            if last_eat_num[0] != last_num[0] and last_eat_num[1] != last_num[
                1] and last_eat_num[2] != last_num[2]:
              break
        else:
          i = 0
          for num in last_eat_num:
            if len(num) == 0:
              while True:
                val = str(random.choice(predict_list))
                if not val in last_eat_num:
                  break
              last_eat_num[i] = val
              if i == 0:
                num_1 = val
              elif i == 1:
                num_2 = val
              else:
                num_3 = val
            i += 1
      else:
        # eat"があったとき、ランダムでeatがあった予想数字を設定
        if max_eat == 0 and last_eat > 0:
          max_eat = last_eat
          last_eat_num = last_num
          random_set_eat(max_eat, last_eat_num)
        elif max_eat > 0:
          if last_num == last_eat_num:
            random_set_eat(max_eat, last_eat_num)
          elif max_eat <= last_eat:
            set_common_val()
          if max_eat < last_eat or (max_eat <= last_eat
                                    and max_bite < last_bite):
            max_eat = last_eat
            max_bite = last_bite
            last_eat_num = last_num
        elif last_bite > 0:
          # biteがあったとき
          if max_bite < last_bite:
            max_bite = last_bite
            last_bite_num = last_num
          random_set_bite(last_bite, last_bite_num)

    if len(num_1) == 0:
      # 1桁目
      while True:
        num_1 = str(random.choice(predict_list))
        if num_1 != num_2 and num_1 != num_3:
          break
    if len(num_2) == 0:
      # 2桁目
      while True:
        num_2 = str(random.choice(predict_list))
        if num_1 != num_2 and num_3 != num_2:
          break
    if len(num_3) == 0:
      # 3桁目
      while True:
        num_3 = str(random.choice(predict_list))
        if num_1 != num_3 and num_2 != num_3:
          break
    re_num = [num_1, num_2, num_3]
    if not re_num in num_history:
      break
  num_history.append(re_num)
  last_num = re_num
  return re_num


async def numeron_main(client, message):
  """
          ヌメロン　メイン処理
          """
  global last_eat_bite
  user_name = str(message.author)
  await message.channel.send('---------------------')
  # 当てる数字の設定
  await message.channel.send('まず始めに' + user_name +
                             'さんの番号を決めます。\n3桁の数字を入力してください。')
  pl_number = await wait_messe(client, message)  # プレイヤー
  if not pl_number:
    await message.channel.send('---------------------\nゲームを終了します。')
    return
  cp_number = create_number()  # コンピューター
  await message.channel.send('うにが3桁の数字を決めました。')

  await message.channel.send('---------------------\nゲームを開始します。')
  # 予想する
  while True:
    await message.channel.send('うにが決めた数字を予想してください。\n3桁の数字を入力してください。')
    pl_answer = await wait_messe(client, message)
    if not pl_answer:
      await message.channel.send('---------------------\nゲームを終了します。')
      return
    await message.channel.send('結果は[ **' +
                               eat_bite_check(pl_answer, cp_number) +
                               '** ]でした。')
    if eat == 3:
      await message.channel.send(user_name + 'さんの勝ちです。')
      await message.channel.send('---------------------\nゲームを終了します。')
      return

    await message.channel.send('うにがあなたの番号を予想します。')
    async with message.channel.typing():
      await asyncio.sleep(2)
      cp_expectation = create_predict_number()

      await message.channel.send('うには' + cp_expectation[0] +
                                 cp_expectation[1] + cp_expectation[2] +
                                 'と予想しました。')
      last_eat_bite = eat_bite_check(cp_expectation, pl_number)
      await message.channel.send('結果は[ **' + last_eat_bite + '** ]でした。')
    if eat == 3:
      await message.channel.send('うにの勝ちです。正解は' + cp_number[0] + cp_number[1] +
                                 cp_number[2] + 'でした。')
      await message.channel.send('---------------------\nゲームを終了します。')
      return
    await message.channel.send('---------------------')
