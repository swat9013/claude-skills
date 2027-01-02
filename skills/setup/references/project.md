# プロジェクトの文書と secret 検査

## 5. CONTRIBUTING.md

無いときだけ、worker 向けの開発フローを調査と対話で決める。固定の雛形を丸写ししない。

1. lock ファイル・`package.json` の scripts・`Makefile`・CI 設定から build・test・lint コマンドを調べる。既定 branch と PR の有無から branch 運用を調べる。
2. セットアップ、branch・worktree 運用、gate（品質チェック）、commit・PR 規約の 4 節を立てる。節ごとに中身を対話で確定してから書く。
3. gate のコマンドは実行して通るか、少なくとも script や設定ファイルの実在を確かめてから載せる。確かめられないコマンドは載せず、対話で確定するか節ごと省く。

## 6. 隔離環境の記載

sandbox・microVM・コンテナなどの隔離環境かを人に尋ねる。隔離下でなければ file を作らない。隔離下なら次の形で事実と参照先だけを書く。規範や settings の中身は複製しない。

> この repo のセッションは隔離環境で動く。通信できる domain・失敗するコマンドの詳細は settings (sandbox 設定) を参照

既定は `CLAUDE.local.md` の新規作成。gitignore されていなければ、書く前に誤 commit のリスクを案内する。全環境で sandbox と明言された場合だけ project memory への記載を提案する。

## 7. secret 検査

swat-skills の hook は一括 stage を止めない。commit 時に staged の内容を検査する。既に gitleaks を呼んでいれば何もしない。不足なら導入するかを AskUserQuestion で尋ねる。見送りは「対象外」として完了報告へ進む。

**7-1. hook manager の検出。** 上から最初に当たるものへ足す。複数の manager を併用すると二重実行や上書きが起きる。`core.hooksPath` が設定されていると git は `.git/hooks` を見ない。

| 検出 | 足す形 |
|---|---|
| `git config core.hooksPath` が repo 内の追跡されたディレクトリを指す (husky が設定する `.husky/_` は husky 行へ回す) | そのディレクトリの `pre-commit` script に `gitleaks git --pre-commit --staged --redact` を追加 (失敗で exit 1) |
| `.pre-commit-config.yaml` | `repos` に `https://github.com/gitleaks/gitleaks` の hook `id: gitleaks` を追加。`rev` は [JSON 取得](../../issue-tracker-operations/references/json-fetch.md) の「release tag の照会」で得た `gitleaks-release.json` の最新 tag。取得できなければ tag をユーザーに尋ねる (推測した tag は書かない) |
| `lefthook.yml` / `lefthook.yaml` / `.lefthook.yml` | `pre-commit.commands` に同じコマンドを追加 |
| `.husky/pre-commit` | 同じコマンドを 1 行追加 |
| いずれも無い | `.pre-commit-config.yaml` を新規作成し、上の `.pre-commit-config.yaml` 行と同じ形で gitleaks だけを置く |

**7-2. 前提の確認。** 必要なコマンドを `command -v` で確かめる。pre-commit framework は `pre-commit`、lefthook は `lefthook` が要る。直接呼ぶ形（hooksPath・lefthook・husky）は `gitleaks` も要る。足りなければ導入するかを人に尋ねる。

**7-3. 承認と書き込み。** 承認された分だけ書き、clone ごとに有効化するよう `pre-commit install` か `lefthook install` の実行を人に提案する。husky と `core.hooksPath` は既に有効。
