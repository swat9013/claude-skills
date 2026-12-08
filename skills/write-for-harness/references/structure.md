# 構造レビューの判断規則

## いつこの doc を Read するか

write-for-harness の俯瞰 (構造) reviewer として dispatch されたときに Read する。採否は起動した側が「impact / migration_cost の 2 軸」の目安で付けるので、reviewer は目安で絞らずに全件返す。単一 component の文面レビュー (検証 subagent) では読まない。

## 課題領域

構造レビューが扱うのは cross-component の 3 領域のみ:

- **配置**: その規制・知識がいまの層 (skill / hook / CLAUDE.md / settings / rules / agent) にあるべきか、別の層へ移すべきか
- **統廃合**: skill / rules / agent 定義の分割・統合。重複した正本の一本化
- **統治構造**: その規制を guide (事前) と sensor (事後)、Inferential (散文規範) と Computational (hook / settings / agent の tools / linter) のどちらで強制すべきか

ファイル**内**の文面品質 (節構成・冗長・frontmatter の妥当性) は検証 subagent の領域なので扱わない。同じ事象でも「この節をこのファイル内で直す」は検証 subagent、「この節を別 component へ移す」は構造レビューに属する。

## 配置の判断枠

- 規制がどの slot (Computational / Inferential × Guide / Sensor) に属するかは [architecture](./architecture.md) の 4 slot 表と Slot 選択フローで決める
- 常時ロード層 (CLAUDE.md) と条件ロード層 (rules / docs 索引 / skill) の振り分けは [claude-md](./components/claude-md.md) の「載せる基準と段階開示」の表で決める — 載せる基準は「無いと判断が変わるか」、逃がし先は「誰がロードを起動するか」
- skill の本文に書いた subagent の手順 (inline subagent) と agent 定義の振り分けは [agent](./components/agent.md) の「切り出す条件」で決める
- rules の分割と統合は [rules](./components/rules.md) のチェックリストで決め、下の「分割・統合の判断規則」は rules に当てない — rules は `paths:` で自動ロードされて呼び出し入口を持たないので、同節の分割の軸 (課題領域の独立性) も対価 (trigger 語彙の競合・選択の誤り) も rules では成り立たない
- 現在地と判断枠上の正位置が食い違うファイル・節が、配置提案の候補になる

## 分割・統合の判断規則

分割してよい軸は**課題領域の独立性**のみ。次のいずれかを満たすときだけ分割を提案する:

- **観測範囲・入力が異なる**: 2 つの用途が別の分母・別の入力を観測しており、同居させると分母の取り違え (一方の文脈でしか成立しない規範をもう一方へ持ち込む事故) が起きる
- **正本の分担を宣言できる**: 「A は X の正本、B は Y の正本」と境界を明文化でき、利用者がどちらを引くか迷わない。宣言は利用者が最初に開く側 (呼び出す側) の本文にあれば足りる — 呼ばれる側からの逆参照は要求しない (skill 間の参照可否は [skill](./components/skill.md) の自己完結性節に従い、手順の実行に不要な参照は足さない)

分割には固定費がある。提案時は必ず対価を勘定に入れる:

- 呼び出し入口が二重になる (trigger 語彙の競合、利用者がどちらを起動するか選ぶ認知コスト)
- 選択を誤ったときのコスト (誤った側の規則だけ読んで作業が進む)

「内容が 2 種に分類できる」という事後の分類だけを理由に分割しない — 分類できることと、別実体である必要があることは別。逆に、trigger 語彙が重複する・正本の分担を宣言できないまま併存している 2 実体は統合の候補になる。

## 偽陽性抑制

- **移動・統合の提案は、移動先の実態を Read で確認してから出す**。「移動先にはこういう節があるはず」という推測のままの提案は、移動先に同名の別内容があったり移動先自体が肥大していたりする現実を見落とす
- 確認できなかった (Read しなかった・path が実在しなかった) 提案は出さない。件数を確保するために未確認の提案を混ぜない
- diff 対象と無関係な構造課題は、一覧と Read で実態確認できた場合のみ出す

## impact / migration_cost の 2 軸

構造提案には severity を使わない。壊れているかではなく「割に合うか」を判断させる 2 軸で評価する:

| 軸 | high | medium | low |
|---|---|---|---|
| **impact** (提案が生む効果) | 誤動作・分母の取り違え・二重管理 drift を構造的に断つ | 重複ロード・保守コストが目に見えて減る | 整理としては正しいが挙動は変わらない |
| **migration_cost** (移行の費用) | 狙った変化の外で振る舞いが変わるか、利用者に見える起動名・配置が変わる | 狙った振る舞いの変化か追随の一部を、人が読んで確かめる | 振る舞いも利用者に見える起動名・配置も変えず、追随の漏れを gate と検索で確かめ切れる |

- **impact** は、その構造変更が防ぐ誤動作・削る重複・下げる保守コストの大きさで測る
- **migration_cost** は、次の 3 つで測る
  - 振る舞いを変えるか。提案が impact に挙げた効果を生むための変化 (狙った変化) は、人が読んで確かめる分を数える。その外へ及ぶ変化は high にする
  - 追随が必要な参照 (link / permission entry / gate / 索引) の漏れを、gate と検索で確かめ切れるか
  - 利用者に見える起動名・配置が変わるか。利用者が実在するときだけ数える
- 変更する file の数と参照の数は数えない。取り消せるかも数えない — harness の構造の変更は version control で戻せる
- 3 つの当て方に迷ったら、原則 leaf `principle-change-cost-by-verification-and-reach` (`../../principle-index/references/leaves/principle-change-cost-by-verification-and-reach.md`) を Read する
- 採否の目安: impact が migration_cost を上回る提案が採用候補。構造 reviewer を起動した側では、返ってきた提案ごとに `../scripts/classify-review-reply.py` が当てる

## 参照

- 共通: [architecture](./architecture.md) (4 slot 表と選択フロー — 配置判断の枠) / [claude-md](./components/claude-md.md) (常時ロード層の載せる基準と段階開示 — 層間振り分けの枠) / [models](./models.md) (context 肥大と分割の判断材料)
- 文面品質の領域境界: [skill](./components/skill.md) / [rules](./components/rules.md) / [hook-inject](./components/hook-inject.md) / [agent](./components/agent.md) / [settings](../../claude-config-reference/references/settings.md) / [hook](../../claude-config-reference/references/hook.md) (ファイル内の観点はこれら component 別 reference の領域)
