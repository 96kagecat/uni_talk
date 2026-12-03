# Discordランダム発言Bot

Renderの無料Web Serviceで動かすための最小構成。

## 環境変数

- `DISCORD_BOT_TOKEN`: Discord Developer Portalで取得したBot Token
- `DISCORD_CHANNEL_ID`: 発言先チャンネルのID
- `INTERVAL_SECONDS`: 乱数判定の間隔（省略時は60秒）
- `SPEAK_PROBABILITY`: 発言確率（0.0〜1.0、省略時は0.2）
- `HISTORY_LIMIT`: 形態素解析する履歴件数（省略時は100件）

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

履歴の単語分割にはPython製の`Janome`を使用している。名詞・助詞・動詞・助動詞を履歴から収集し、それらを組み合わせてランダムな文を生成する。

スリープ中はBotとランダム発言処理も停止する。
