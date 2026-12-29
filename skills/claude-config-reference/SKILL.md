---
name: claude-config-reference
description: Claude Code の Computational harness (settings / permission / hook script) の仕様・レビュー観点と、仕様を一次情報で確かめるときの情報源の順を持つ参照知識。Use when「permission pattern の広さや allow / deny の置き場を判断する」「hook の event・matcher・fail-posture を決める」「settings / hook の仕様の鮮度を一次情報で確かめる」.
user-invocable: false
---

# claude-config-reference

Claude Code の Computational harness (settings / permission / hook script) を編集・新設・レビューするときに引く参照知識。中身は Claude Code の仕様と汎用ベストプラクティス。

Inferential 側 (CLAUDE.md / rules / SKILL.md 指示文 / hook 注入文 / agent 定義) の文面規範は対象外で、呼び出し元のフローに委ねる。ただし一次情報源の引き先 ([sources](references/sources.md)) と、Claude Code が rules を読み込む `paths` の照合 ([list-matching-rules](scripts/list-matching-rules.py)) は Inferential 側の作業でも共用する。工程の担当と要求性能は [共通手順](../agent-routing/SKILL.md) で確かめる。後から届く報告の待ち方 ([wait-for-report](references/wait-for-report.md)) は harness の編集に限らず、subagent などを起動する手順が path を指して Read させる。

## 索引

| 種別 | ファイル | いつ Read するか |
|---|---|---|
| コンポーネント | [settings](references/settings.md) | settings.json / settings.local.json を編集する前、`permissions` / `hooks` の宣言場所に迷ったとき |
| コンポーネント | [hook](references/hook.md) | hook の登録・script を新設 / 変更する前、hook をどの event に置くか判断するとき |
| 共通 | [list-matching-rules](scripts/list-matching-rules.py) | Read せず実行する。repo root と path の列から、`paths` が当たる `.claude/rules/**/*.md` を列挙するとき (`${CLAUDE_SKILL_DIR}/scripts/list-matching-rules.py --root <repo root> <repo root 相対の path>...` の stdout の `rules`。`paths` を持たない rules は全 path に当たる) |
| 共通 | [sources](references/sources.md) | 仕様が不明・古い・矛盾しているとき、公式のベストプラクティスと照らすとき (一次情報源とエスカレーション順) |
| 共通 | [wait-for-report](references/wait-for-report.md) | 報告が後から届く subagent などを起動する前と、4 分を超えうるコマンドを走らせる前 (使える tool ごとの起動の引数と待ち方) |

プロジェクト固有の価値観文書 (CLAUDE.md と、対象 repo の `docs/agents/domain.md` が案内する用語集・ADR) があれば併用し、食い違ったらプロジェクト側を優先する。
