---
name: worktree-setup
disable-model-invocation: true
description: >-
  対象リポジトリに Claude Code の worktree 並列セッション環境
  (settings の worktree キー / .worktreeinclude / 初期化 hook) をセットアップする。
---

# worktree 環境セットアップ

`EnterWorktree`・`claude --worktree`・Agent `isolation: "worktree"` の環境を整備する。

対象 repo の規約（worktree・branch 運用）に従って先に作業場所を確保する。開始時と会話の圧縮後に `${CLAUDE_SKILL_DIR}/references/configure.md` を Read する。方式を選び、必要な成果物を作成して E2E 検証まで進める。成果物ごとの承認手順は設けない。

| 成果物 | 役割 |
|---|---|
| `.claude/settings.json` の `worktree` | `sparsePaths` (checkout 範囲の絞り込み) / `symlinkDirectories` (大容量ディレクトリの共有) |
| `.worktreeinclude` | gitignored なローカル設定の worktree 作成時コピー |
| 初期化 script（追加型か置き換え型） + `.claude/settings.json` の hook 登録 | repo 固有の初期化を worktree 内で 1 回だけ実行 (初期化コマンドがある場合のみ) |

E2E の確認をすべて通すことが完了条件。通してから成果物をまとめて commit して完了を報告する。commit message にチーム共有資産である旨と選んだ方式を書く。
