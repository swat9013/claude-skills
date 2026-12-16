# 実装で委ねる別の提供元の coding agent の adapter

## Codex (OpenAI の codex CLI)

委ねる工程と計測 (host が Opus 5.5 の世代のときの計測。host の model がこの世代と違えば、計測が無いので委ねない):

- 修正の計画: 修正の計画の段で 88.5 対 81.2 で上回る
- 書く役のうち、変更の主が次のどれかに当たるもの: 移行 (多数の file にわたる機械的な変更。Vals Code Migration)・shell や terminal が主の作業 (script・CI・build の設定。Terminal-Bench)・数値や科学の計算のコード (TB-Science)

委ねない工程: 普通の機能の実装 (実装の段で 65.0 対 83.2 で下回る)・失敗の分析 (76.5 対 81.5 で下回る)。

- 使えるかの確かめと、版で変わる CLI の振る舞い (stdin・`-o`): `${CLAUDE_SKILL_DIR}/../review-stage/references/coding-agents.md` の同じ見出しの節に従う
- 読み取りだけの実行 (修正の計画): 次を起動する。依頼の file は stdin から渡す

  ```bash
  codex exec -C '<作業ツリーの絶対 path>' -s read-only --ephemeral -o '<作業ツリーの外の結果 file>' - < '<依頼の file>'
  ```

- 作業ツリーに限った書き込みの実行 (書く役): 上と同じ形で `-s workspace-write` を渡す
- 使わない入口: plugin の `codex:codex-rescue` の agent は host の subagent として動き、host の token も使う
