# 対象の選び方と執筆の手順

以下の `scripts/` は SKILL.md のあるディレクトリを基点に、実行時に絶対 path で書く。

## 対象

| 引数 | 候補 |
|---|---|
| path | 相対・絶対ともその file。`~/` は `$HOME` に展開する |
| `新規: <component> <目的>` | 下表の component で新規作成。承認済みの候補を渡す側は [渡す args](caller-contract.md#渡す-args) に従って作成先を宣言する |
| なし | `scripts/list-changed-files.py` が 1 行に 1 件出す絶対 path。作業ツリーの変更と branch で commit 済みの変更を含む |

列挙が成功して出力が空なら分類前に「対象なし」で終える。引数なしで分類すると、変更のない追跡 file まで候補に入る。path の分類は `scripts/list-harness-inventory.py` を正本とする。候補を引数に並べ、stdout の `<path> - <component>` と stderr の `分類外: <path>` を読む。

- `skill`・`claude-md`・`rules`・`agent` はそのまま対象にする。
- `hook` と、分類外でも hook 設定 (`hooks.json`・settings の `hooks`) の command が指す script は、中身を読む。Claude に届く注入文を持てば `hook-inject` とする。
- `settings` と注入文を持たない hook script は除外し、「Computational は対象外」と告げる。書く規範は呼び出し元のフロー、レビューは `claude-config-review` と添え、残りを進める。
- ほかの分類外は自動検出なら外す。指定 path の扱いと列挙失敗時の停止は [手順 1](../SKILL.md#1-対象を決める) に従う。

## 規範

1. 新規作成で載せる機構から決めるときは [4 slot 表](architecture.md#4-slot-表) を引く。
2. 次の表で component の責務を読む。subagent を起こす skill は新規作成でも agent の行も読む。

   | component | 責務 |
   |---|---|
   | skill | [skill](components/skill.md) |
   | claude-md | [CLAUDE.md](components/claude-md.md) |
   | rules | [rules](components/rules.md) |
   | hook-inject | [hook 注入文](components/hook-inject.md) |
   | agent | [agent](components/agent.md) |

3. [文面規則](writing.md) と [人と AI の捉え方](../../joint-cognitive-system/SKILL.md) を読む。書く文面を後者の 2 表に照らす。文面の規則が食い違えば前者に従う。
4. `scripts/resolve-target-model.py <対象 file>` の `reference` 行の file を読む。`判断` 行が出た場合、非 0 終了、新規で file が無い場合は [文面の基準モデル](models.md#文面の基準モデル) で決める。[モデル別の差分](writing.md#モデル別の差分) の表から読む file を引く。能力帯・単価比・モデル ID も [models.md](models.md) を正本とする。
5. skill 本文を見直すときは、先に当てた lint の行を語・字数・理由節の文面とともに候補に加える。矛盾・意味の反転・既定どおりかは文脈で判断する。経験を反映するときは [設計に照らす原則](../../principle-index/references/leaves/principle-design-conformance.md#実働の経験は考え方が変わるときに設計へ戻す) を読み、直す先を決める。

## 控えと計測

検証に渡す diff の起点を、最初のパッチの前に取る。起動前の未 commit の差分を混ぜない。`省く` ときは呼び出し元が一組の検証用に取った控えを上書きしないよう、この操作を飛ばす。

```bash
scripts/snapshot-changes.py take <作業ツリー外の控え file> --keep <対象 file>... [--repo <対象 repo root>]
```

対象が git repo 内なら `--repo` も渡す。`--keep` に無い外出し先の起点は、控えた HEAD の中身 (無ければ空)。

計測は `省く` ときも行う。複数の Edit を同じメッセージや 1 回の script にまとめず、パッチごとに file 全体の前後差を取る。新規作成の前は 0 字とする。
