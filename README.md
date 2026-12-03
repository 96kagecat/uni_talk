# Discordランダム発言Bot

Renderの無料Web Serviceで動かすための最小構成。

## 環境変数

- `DISCORD_BOT_TOKEN`: Discord Developer Portalで取得したBot Token
- `DISCORD_CHANNEL_ID`: 発言先チャンネルのID
- `INTERVAL_SECONDS`: 乱数判定の間隔（省略時は60秒）
- `SPEAK_PROBABILITY`: 発言確率（0.0〜1.0、省略時は0.2）
- `HISTORY_LIMIT`: 単語抽出する履歴件数（省略時は100件）
- `MAX_WORD_LENGTH`: 抽出候補の最大文字数（省略時は6文字）

`PORT`はRenderが自動設定するため、通常は設定不要。

## ローカル実行

```powershell
pip install -r requirements.txt
$env:DISCORD_BOT_TOKEN="Botのトークン"
$env:DISCORD_CHANNEL_ID="123456789012345678"
python bot.py
```

## Render設定

- Service Type: Web Service
- Build Command: `pip install -r requirements.txt`
- Start Command: `python bot.py`

Discord Developer Portalでは、Botをサーバーへ招待し、発言先チャンネルに次の権限を付与する。

- View Channel
- Send Messages
- Read Message History

メッセージ本文の取得には、Discord Developer Portalの`Message Content Intent`も必要。

履歴を助詞・句読点などで分割し、長すぎる候補は`MAX_WORD_LENGTH`文字ごとに分割して、短い候補からランダムに選んで発言する。形態素解析ライブラリは使用しないため、メモリ使用量を抑えられる。

スリープ中はBotとランダム発言処理も停止する。
