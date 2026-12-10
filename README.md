# DiscordおしゃべりBot

GitHub Actionsで定期的に起動するおしゃべりDiscord Bot。個人用。

## 構成

- `bot.py`: Discordイベント、定期発言、起動処理
- `config.py`: 環境変数と定数
- `history.py`: Discord履歴の取得、キャッシュ、429対策
- `text_generator.py`: 単語抽出と発言生成
- `stopwords.txt`: 発言候補から除外する単語
- `requirements.txt`: Python依存ライブラリ

## GitHub Actionsでの起動

Workflowファイルはリポジトリルートの次の場所に置く。

```text
.github/workflows/keep-bot-alive.yml
```

Workflowの実行環境は毎回新しく作られるため、Pythonと依存ライブラリは起動ごとに準備される。

### 実行タイミング

```yaml
on:
  schedule:
    - cron: '0 */5 * * *'
  workflow_dispatch:
```

- `schedule`: UTC基準で5時間ごとに自動起動
- `workflow_dispatch`: GitHub Actions画面から手動起動

`timeout-minutes: 298` を指定すると、1回の実行は最大4時間58分で終了する。5時間ごとの起動と組み合わせ、次の起動まで約2分空ける構成になる。

GitHub Actionsの実行遅延や無料枠の制限があるため、完全な常駐サービスではない。手動起動と自動起動が重なるとBotが複数起動するため、Workflowには次の重複実行防止設定を追加している。

```yaml
concurrency:
  group: discord-random-bot
  cancel-in-progress: true
```

### 起動コマンド

```yaml
- name: Install dependencies
  working-directory: tool/discord_random_bot
  run: |
    python -m pip install --upgrade pip
    pip install -r requirements.txt

- name: Run Bot
  working-directory: tool/discord_random_bot
  env:
    ALLOWED_BOT_ID: ${{ secrets.ALLOWED_BOT_ID }}
    DISCORD_BOT_TOKEN: ${{ secrets.DISCORD_BOT_TOKEN }}
    DISCORD_CHANNEL_ID: ${{ secrets.DISCORD_CHANNEL_ID }}
    HISTORY_CHANNEL_ID: ${{ secrets.HISTORY_CHANNEL_ID }}
    TEST_CHANNEL_ID: ${{ secrets.TEST_CHANNEL_ID }}
    INTERVAL_SECONDS: ${{ secrets.INTERVAL_SECONDS }}
  run: python bot.py
```

## GitHub Secrets

GitHubリポジトリの `Settings > Secrets and variables > Actions` から登録する。

| Secret名 | 内容 | 必須 |
| --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Discord Developer PortalのBot Token | 必須 |
| `DISCORD_CHANNEL_ID` | 発言先チャンネルのID | 必須 |
| `HISTORY_CHANNEL_ID` | 履歴を読み取るチャンネルのID | 必須 |
| `TEST_CHANNEL_ID` | 動作確認用チャンネルのID。未設定時は無効 | 任意 |
| `INTERVAL_SECONDS` | 定期発言処理の間隔（例: `14400`） | 任意 |
| `MAX_WORD_FREQUENCY` | 頻度を反映する最大回数 | 任意 |
| `HISTORY_LIMIT` | 取得する履歴件数 | 任意 |
| `ALLOWED_BOT_ID` | 反応を許可するBotのID | 任意 |

Workflowで渡していない任意の値は、`config.py` のデフォルト値が使われる。TokenやチャンネルIDをソースコードへ直接書き込まないこと。

## ローカル実行

PowerShellでは、Botのディレクトリをカレントディレクトリにして実行する。

```powershell
Set-Location tool/discord_random_bot
python -m pip install -r requirements.txt
$env:DISCORD_BOT_TOKEN = "Botのトークン"
$env:DISCORD_CHANNEL_ID = "123456789012345678"
$env:HISTORY_CHANNEL_ID = "234567890123456789"
$env:INTERVAL_SECONDS = "14400"
python bot.py
```

## Discordの権限

Botをサーバーへ招待し、発言先チャンネルに次の権限を付与する。

- View Channel
- Send Messages
- Read Message History

履歴取得専用チャンネルには、次の権限を付与する。

- View Channel
- Read Message History

メッセージ本文の取得には、Discord Developer Portalの `Message Content Intent` も必要。`ALLOWED_BOT_ID`を設定すると、そのIDのBotだけに反応する。未設定の場合はBotのメッセージを無視する。

## leafy_greenへの反応

通常チャンネル（`DISCORD_CHANNEL_ID`）と、`TEST_CHANNEL_ID`を設定した場合のテストチャンネルで、次の操作に反応する。

- チャット本文にカスタム絵文字 `leafy_green` が含まれる
- メッセージに `leafy_green` のリアクションが追加される

反応した場合は、`むしゃむしゃ` と送信する。`TEST_CHANNEL_ID`を設定しない場合、テストチャンネルへの反応は無効になる。Bot自身によるリアクションには反応しない。

## 発言生成

履歴を助詞・句読点などで分割し、2桁未満または10桁を超える候補を除外する。除外語、助詞で終わる候補、URL・数字・記号だけの候補も除外する。

履歴由来の単語に固定辞書を混ぜ、候補の長さ・文字種・出現回数に応じた重みでランダムに選んで発言する。履歴取得結果はキャッシュし、Discord APIの429発生時は一定時間再取得を停止してキャッシュを利用する。
