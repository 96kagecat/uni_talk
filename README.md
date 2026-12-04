# Discordランダム発言Bot

Renderの無料Web Serviceで動かすための最小構成。

## 環境変数

- `DISCORD_BOT_TOKEN`: Discord Developer Portalで取得したBot Token
- `DISCORD_CHANNEL_ID`: 発言先チャンネルのID
- `HISTORY_CHANNEL_ID`: 履歴を読み取るチャンネルのID
- `INTERVAL_SECONDS`: 乱数判定の間隔（省略時は60秒）
- `SPEAK_PROBABILITY`: 発言確率（0.0〜1.0、省略時は0.2）
- `HISTORY_LIMIT`: 単語抽出する履歴件数（省略時は100件）
- `MAX_WORD_LENGTH`: 抽出候補の最大文字数（省略時は6文字）
- `MIN_WORD_LENGTH`: 抽出候補の最小文字数（省略時は2文字）
- `MAX_WORD_FREQUENCY`: 同じ単語を選択確率へ反映する最大回数（省略時は3回）
- `ALLOWED_BOT_ID`: 反応を許可するBotのID（任意）

`PORT`はRenderが自動設定するため、通常は設定不要。

## ローカル実行

```powershell
pip install -r requirements.txt
$env:DISCORD_BOT_TOKEN="Botのトークン"
$env:DISCORD_CHANNEL_ID="123456789012345678"
$env:HISTORY_CHANNEL_ID="234567890123456789"
python bot.py
```

## Render設定

- Service Type: Web Service
- Build Command: `pip install -r requirements.txt`
- Start Command: `python bot.py`

Discord Developer Portalでは、Botをサーバーへ招待する。発言先チャンネルには次の権限を付与する。

- View Channel
- Send Messages
- Read Message History

履歴取得専用チャンネルにも、次の権限を付与する。

- View Channel
- Read Message History

履歴取得専用チャンネルからは読み取りだけを行い、Botは発言しない。メッセージ本文の取得には、Discord Developer Portalの`Message Content Intent`も必要。

`ALLOWED_BOT_ID`を設定すると、そのIDのBotだけに反応する。未設定の場合は、すべてのBotのメッセージを無視する。

履歴を助詞・句読点などで分割し、`MIN_WORD_LENGTH`未満または`MAX_WORD_LENGTH`を超える候補を除外する。「です」「ます」などの除外語、助詞で終わる候補、URL・数字・記号だけの候補も除外する。履歴由来の単語に固定辞書を混ぜ、候補の長さ・文字種・出現回数に応じた重みでランダムに選んで発言する。
形態素解析ライブラリは使用しないため、メモリ使用量を抑えられる。

スリープ中はBotとランダム発言処理も停止する。
