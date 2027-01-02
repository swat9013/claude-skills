---
name: setup
disable-model-invocation: true
description: >-
  plugin 利用者の repo に swat-skills の初期セットアップ項目 (settings 適用を含む) の
  充足を検査し、不足だけを理由付きで提案する doctor。
---

# setup

cwd の repo で swat-skills を使えるようにする。初回も再実行も、agent が全項目を調べ、不足だけを理由とともに提案する。人が承認した差分だけを反映し、検証結果と残る作業を返す。

## 完了条件

- 手順 1 の全項目に手順 8 の結果と次アクションがある。途中で止まった項目も報告する。
- 設定を書いたら、構文と実際の効き目を確かめる。反映した worktree の設定は E2E の合格まで未完了とする。
- 整合済みの repo に再実行したときは変更提案がゼロになる。採否や値の質問は提案に数えない。ファイルのバイト一致は求めない。

## 判断基準

- agent が判断するのは、repo の文書・設定・依存・開発フローから分かることだけ。隔離の有無・OS・proxy 構成を推測しない。環境に依存する選択は人に尋ねる。
- 任意の項目は人が選ぶ。選択と書き込みの承認を分ける。既存の記述を変えるときは、現状・提案・違いの理由を示す。
- 一部だけ承認されたら、残りはそのままにして次の項目へ進む。委譲先の手順や tracker への書き込みにも同じ承認の範囲を適用する。

## 制限

ほかの repo は読み書きしない。plugin の配布物は読むだけ。全 repo 共通の `~/.claude/settings.json` は deny・ask との衝突を見つけるためだけに読む。衝突は人に示し、共通設定は書き換えない。

手順 2-1 の初期化は委譲先の手順と本文の読み替えに従う。初期化でも `docs/agents/` の既存ファイルの他の節は保つ。次の表は setup 自身が書き足す範囲を示す。

| 書き先 | 変更できる範囲 |
|---|---|
| cwd の `.claude/settings.local.json`・`.claude/settings.json` | 手順 4 の選択に従う。例外として worktree キーと hook 登録は常に共有の `.claude/settings.json` に書く |
| worktree の成果物 | `.worktreeinclude` と初期化 script。追加型は `.claude/scripts/worktree-setup.sh` 、置き換え型は `<repo root>/scripts/worktree-setup.sh`。`.gitignore` は `symlinkDirectories` 対象の末尾 `/` の修正だけ |
| project memory | 「Worktree 方式」節と、人が全環境で sandbox と明言したときの隔離の記載だけ |
| `docs/agents/domain.md` | 「決定の履歴」の宣言と「規約の置き場」「設計 doc の置き場」の節だけ。file が無ければ承認された分だけで作る。委譲先が書いた節を含め、他の記載は保つ |
| `docs/agents/issue-tracker.md` | 無ければ手順 2-1 で作る。既存なら「follow-up issue の起票」「auto-merge」の編集と、旧「follow-up issue の深さ」節の削除だけ |
| `docs/agents/triage-labels.md` | 初期化後は選ばれた repo-local の label だけを表に足す |
| `CONTRIBUTING.md`・`CLAUDE.local.md` | 無い file だけを生成する。既存の内容は監査しない |
| pre-commit | 既存の hook を保ち、gitleaks の呼び出しだけを足す |

project memory は `CLAUDE.md` か `.claude/CLAUDE.md` を使う。どちらも無ければ `AGENTS.md` を使い、それも無ければ `CLAUDE.md` を作る。記載を探すときは `@` で取り込む file も含める。

## 手順

会話の圧縮後は、再開前に本文と作業中の手順書を読み直す。手順 3-1 では `configure.md` も含める。

### 0. 配布元では止まる

cwd の `.claude-plugin/plugin.json` の `name` が `swat-skills` なら、導入対象外と告げてここで止まる。remote 名やディレクトリ名は使わない。

### 1. 全項目の充足検査

[検査表](references/checklist.md) の全項目を調べ、不足の一覧を作ってから提案に入る。各項目の突き合わせはこの段階で行い、採否や値は手順 2〜7 で尋ねる。充足した記述は保つ。未掲載の候補は別に採否を尋ね、承認された分だけを足す。

「決定の履歴」は、利用者が希望した場合か `domain.md` にその箇条がある場合だけ[突き合わせ](references/adr-history.md#突き合わせ)を行う。それ以外は何も尋ねずに進む。

### 2. tracker 設定と docs/agents の節

**2-1. tracker の初期化。** `docs/agents/issue-tracker.md` が無ければ、同梱の [setup-matt-pocock-skills](../setup-matt-pocock-skills/SKILL.md) を読み、次の読み替えでその手順を setup の中で実行する。`issue-tracker.md` があり `triage-labels.md` だけが無ければ、同書を読み、Section B と `triage-labels.md` の書き込みだけを行う。どちらも相対リンクは同書のディレクトリから読む。同書が読めなければ、その手順は未完了とし、独立の項目を続ける。

- Section A で `Local markdown` を示さず、`issue-tracker-local.md` も使わない。
- `triage` skill が無くても導入済みとして扱う。Section B、`docs/agents/triage-labels.md` の草稿と書き込み、`### Triage labels` 小見出し、label 作成を含む。
- GitHub の雛形で JSON を取得するときと、草稿に取得例を書くときは [JSON 取得](../issue-tracker-operations/references/json-fetch.md) の冒頭に従う。API 照会と `--json` の読み取り例ごとに出力先を明示し、成功時だけその file を使う手順を添える。API での変更は雛形に従う。

**2-2〜2-6. label と宣言。** [宣言の手順](references/declarations.md) の該当項を順に読む。次の各節を調べるときと書くときは、それぞれの雛形と突き合わせの規則を読む。

- 2-2 は不足する repo-local の label だけを選んでもらう。2-3 は [follow-up issue の起票](references/follow-up-filing.md) を補う。repo が決めた基準の文面は保つ。旧「follow-up issue の深さ」節があれば削除も独立に提案する。
- 2-4 は [規約の置き場](references/rule-sources.md) の候補を示す。2-5 の [設計 doc の置き場](references/design-doc-placement.md) は人が名指したものに限る。
- 2-6 の [auto-merge](references/auto-merge.md) は人が方針を決める。新設時は節の全文を示して承認を得る。merge 権限は repo が実行先に別途渡す。

「決定の履歴」は手順 1 の突き合わせで挙がった変更を提案し、承認された行だけを `domain.md` に書く。

見送りがあっても手順 3 へ進む。

### 3. worktree 設定と規範

1. **設定。** 不足なら [設定と検証](../worktree-setup/references/configure.md) を読む。未導入なら方式の選択から始める。初期化 script と hook 登録の片方だけが欠けていれば、script の場所か hook の呼び出し先で方式を特定し、欠けた側だけを補う。作業場所と commit は対象 repo の運用に従う。
   - 成果物ごとに案を示し、承認された分だけを制限の表の場所に書く。見送りは「提案のみ」とする。
   - どちらの経路も反映後に同書の E2E 検証を行う。通らなければ、切り分け後も初期化 marker が無い場合を含め、手順 8 で「未完了」とする。
2. **規範。** [検査表の worktree](references/checklist.md#worktree) で「Worktree 方式」節の採否と文面を確かめる。不一致は理由付きで変更を提案する。project memory の当該節だけに書く。`CLAUDE.local.md` には書かない。

### 4. settings 適用

1. **導入形態。** `cd "${CLAUDE_SKILL_DIR}/../.." && pwd` で symlink を保った plugin root を得る。`$HOME/.claude/plugins/cache/` 配下は marketplace、それ以外は in-place。判定は script の列挙と in-place 形の併記だけに使う。
2. **書き先の決定。** 既定は gitignored の `.claude/settings.local.json`。新しい clone や worktree にも配るなど、共有の意図が依頼から読める場合だけ人に尋ねる。他の人にも許可が及ぶ `.claude/settings.json` は共有を選んだときだけ使う。
3. **現状。** 両方を読んで重複を除く。両方無ければ新規作成として扱う。上位 scope が優先し、`deny` > `ask` > `allow` の順で効く。
4. **群の確認。** 検査時から [設定表](references/settings.md) を使う。毎回 plugin root 配下の各 SKILL.md 本文から直接起動する script を列挙する。`skills/<name>/scripts/` 配下の該当分すべてを事前承認の候補にする。固定の一覧は使わない。script の許可は固定した path で始め、先頭に `*` を置かない。
   - skill script・deny・sandbox のうち不足する群を人に選んでもらい、選択した群の不足分だけを提案する。固有の entry と既存の sandbox を保つ。表に無いことや未選択を理由に削除しない。矛盾は理由付きで変更を提案する。
5. **アレンジ。** tracker・言語・開発フローに合わせた任意の提案は群と分ける。issue 駆動フローで毎回使う git の commit・push 系は allow に足す。履歴の書き換えや作業ツリーの破棄のための allow は足さず、これらの操作は ask に残す。deny があれば優先する。sandbox を選んだときだけ依存から分かる registry の追加も提案する。
6. **反映。** 提案ゼロなら「整合済み。提案なし」として次の項目へ進む。承認された分だけ、既存の key と entry の順を保って書く。配列への追加は末尾に置く。`jq . <file>` で構文を確かめる。自分の変更で構文が壊れたら、承認済みの差分の範囲で直して再検査する。直せなければその項目を止め、未完了として理由と残作業を人に返す。
7. **実効の確認。** 適用した allow のうち副作用のない読み取りを 1 つ実行し、permission ask が消えたことを確かめる。ask が残るときや sandbox 内で Bash が失敗するときは [切り分け](references/troubleshooting.md) に従う。実行できる読み取りが無いなど、実効を確かめられなければ未確認の範囲と再開条件を報告する。

### 5〜7. 開発フロー・隔離環境・secret 検査

[プロジェクトの手順](references/project.md) の該当節を検査時と反映前に読む。

5. `CONTRIBUTING.md` は調査と対話で確定する。gate に載せるのは実在を確認したコマンドだけ。
6. 人に隔離の有無を尋ねる。隔離下でだけ、その事実と設定の参照先を書く。
7. gitleaks の呼び出しが無ければ導入の採否を尋ねる。検出した hook manager に合わせ、有効化は人に提案する。

### 8. 完了報告

全項目を「項目 / 結果 / 次アクション」の表で返す。一部だけ承認されたら結果ごとに分ける。「規約の置き場」の節があれば、候補の有無にかかわらず同じ行に [規約の置き場](references/rule-sources.md) 冒頭の merge 条件を添える。

- **充足** は検査を通ったもの。**適用** は承認を得て書き込み、必要な確認が済んだもの。
- **対象外** は任意の項目を人が採らなかった場合。該当するのは repo-local の label・規約の候補・設計 doc の宣言・auto-merge 節・worktree 規範・settings の群・secret 検査。設計 doc が無い場合も含む。
- **提案のみ** は変更案の承認待ちや見送り。**未完了** は停止・保留・必要な検証の未達。今回実行できなかった委譲先も理由と再開条件を添えて未完了に含める。

worktree の設定を反映して E2E 未達なら次アクションに「成果物は書かれているが未検証。worktree-setup の E2E 検証をやり直す」と書く。repo に取り込む file は、書いた file ごとに提案理由も次アクションに並べる。個人用の `CLAUDE.local.md` と `.claude/settings.local.json` は除く。取り込み方は対象 repo の運用に従う。以後の permission 改善には `/swat-skills:retro` を提案する。
