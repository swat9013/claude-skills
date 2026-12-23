---
name: ui-design
user-invocable: true
argument-hint: "[設計名または設計したい画面群の説明]"
description: >-
  UI 設計ドキュメント一式を 情報の構造 → 画面インベントリ → 画面遷移 → 領域/レイアウト →
  component 分解 → デザイントークン の順の対話的セッションで作成・更新する。
  実装とその検査は対象外。
  Use when「UI 設計 (画面設計) のドキュメントを作る・更新する」「画面遷移を設計する」
  「情報設計 (画面に出す object と開示の段) を決める」「component を洗い出す」「デザイントークンを決める」.
---

# ui-design

設計対象について、情報の構造 (information architecture。人に見せる object と、progressive disclosure の段である開示の段) → 画面インベントリ (何の画面があるか) → 画面遷移 (どう移るか) → 領域/レイアウト (画面の中の構造) → component 分解 + state 網羅 (再利用の単位) → デザイントークン (見た目の規範値) の順に質問して決定を固め、UI 設計ドキュメント一式を書く。順序が漏れを炙り出す。object を決めずに分けた画面は、同じ object を画面ごとに別の語と別の属性で見せる。画面を決めずに切った component はどの画面にも現れず、画面の要求を見ずに決めたトークンは実装で上書きされる。

成果物の書式と検証の手順は、次の file が持つ。書く段階になったら該当ファイルを Read する。

- 設計 doc の種類によらない書式 (以下、共通の様式): `${CLAUDE_SKILL_DIR}/../design-doc-conventions/references/common-form.md`
- UI の設計に固有の書式: [references/artifacts.md](references/artifacts.md)
- 検証の手順: [references/verification.md](references/verification.md)
- 検証の段 4 の番号付きの手順 (段 4 手順 1 など): `${CLAUDE_SKILL_DIR}/../design-doc-conventions/references/reader-check.md`

既にある UI 設計 doc を書き換えずに、経緯を知らない読み手が引けるかだけを確かめる依頼は、ユーザーが名指した設計 doc の置き場を使い (名指しが無ければ「1.」の引き方で引き、引けなければユーザーに尋ねる)、[references/verification.md](references/verification.md) 段 4 だけを通して終える。

## 1. 置き場を決める

- 既存の設計の置き場は、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-design-conformance.md` の「設計 doc の置き場の引き方」を Read し、その引き方で引く。新しく作る設計は、既存の設計の置き場と同じ並び (案内が無ければ `docs/design/<name>/`) に作る。以降の手順と `references/` の `<置き場>` は、ここで決めた置き場を指す
- 「2.」「5.」のどちらへ進む前にも、共通の様式の「様式の重ね方」を Read し、規約をその順に重ねる。重ねるのは、設計 doc を束ねるディレクトリ (決めた置き場の親) の README の規約と、決めた置き場に README があればその記述規約 (UI の設計を初めて足す置き場でも同じ)。規約に合わせた点はユーザーに示す
- `<name>` は設計対象の名前 (kebab-case)。既存ディレクトリと重複したら、それが同じ対象の旧設計か別対象かをユーザーに確かめる — 同じ対象で UI の成果物 (`screens.md` など) が既にあれば「5. 既存設計を更新する」の側、`sud-design` の成果物だけなら「2.」の側
- 同じ対象の `sud-design` 成果物 (`usecases.md` / `domain.puml`) が既にあれば Read して入力にする。**無くても進める** — 人に見せる object は本 skill が情報の構造の段で、ユースケースは画面インベントリの段で聞き出す

置き場が決まったら、「2.」「5.」のどちらへ進む場合も先に `${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の設計に当たる leaf を読む。以降の手順が `principle-*` を名指ししたときも、索引の読み方に従う。以降の本文は leaf を名前でしか指さないので、索引を経由しないと path が解決しない。

## 2. 設計セッションを進める

各段は、下記の確定項目が埋まるまで質問を続けてから次の段へ進む。質問はまとめて出し、ユーザーの回答が要らない事実 (既存コード・既存 doc・stack の実態) は自分で調べて埋める。決定するのはユーザー、事実を集めるのは自分。段の順序は固定で、後の段で前の段の確定項目の漏れが見つかったら、その段に戻って直してから進む。確定項目に条件の羅列が出たら、条件を減らして 1 本にできないか、残る条件を直交する規則へ畳めないかを `principle-orthogonal-rules` で、手段 (実装形式・既製品) を画面の要求より先に決めていないかを `principle-design-derivation-order` で見る。

設計 doc に書く決定に添えるものと、添える範囲・形は共通の様式の「決定の見直し条件」が持つので、最初の決定を問う前にその節を Read する。添えるものもユーザーに決めてもらう。

**情報の構造** — 確定項目:

- 人に見せる object (人が画面で名前を呼んで読むか操作する対象) と、object ごとの見せる属性・人の操作・object どうしの関係。`domain.puml` があればその entity を入力にし、人が画面で扱わない entity (記録の仕組みなど実装の側の概念) は object にしない。object は少なく保つ — 1 つ足すごとに、人が覚える概念が増える
- 括り方: 画面と領域を、人の用事 (task) で括るか、object で括るか。用事が 1 つの object の中で閉じるなら object で括り、複数の object をまたぐなら task で括る
- label の語彙: object・属性・操作の呼び名。用語の正本 (引き方は共通の様式の「用語集」) の語を使い、同じ object を 2 つの語で呼ばない — 語が違えば、人は別のものだと読む
- 開示の段: 概観・一覧・詳細のどの段に何を出すかと、各段まで開く操作の回数。折りたたみの入れ子は 2 階層までにする — 3 階層目に置いた情報は、どこにあるかを人が見失う

**画面インベントリ** — 確定項目:

- 画面の一覧と、画面ごとの目的 (誰が何をしに来るか)。`usecases.md` があるならユースケースと画面の対応。画面名は `principle-intention-revealing-names` に従って付ける
- 画面ごとに扱う情報要素 (表示するもの・入力するもの)。表示する情報要素は情報の構造の object の属性から選ぶ。どの属性にも当たらない表示が出たら、情報の構造の段に戻って object の表を直す
- 画面に見えて画面でないもの (modal / drawer / toast) の区別。これらは遷移の宛先になるかで決まる

**画面遷移** — 確定項目:

- 遷移の起点・宛先・きっかけ (操作名)。きっかけの無い自動遷移はその条件
- 入口 (初期画面) と出口。認証・権限で入口が分岐するならその分岐
- 遷移しない組合せのうち、意図して未定義にしたもの (理由つき)

**領域/レイアウト** — 確定項目:

- 画面ごとの領域構成 (header / nav / main / aside 等) と、領域をまたいで共有される領域
- breakpoint ごとの領域の畳み方 (どの領域が消えるか・積み替わるか)

**component 分解 + state 網羅** — 確定項目:

- component の一覧と、どの画面のどの領域に現れるか。**どの画面からも参照されない component は理由を確かめる** (根拠が無ければ落とす — `principle-deletability` の「導入は価値の立つ項目だけに絞る」)。component 名は `principle-intention-revealing-names` に従って付ける。似た component を共通化して 1 つにするか画面ごとに分けるかは `principle-structure-simplicity` と `principle-state-coupling-complexity-code` で案を比べ、結果を一覧に反映する (後者の「状態」は component が保持する可変データを指し、下表の表示 state ではない)
- component ごとの必須 state (下表)。表に無い component は必要な state を列挙する
- component が受け取る情報 (props 相当) の概要。実装の型は書かない

| component | 必須 state |
|-----------|-----------|
| Button | default / hover / focus-visible / active / disabled / loading |
| Input | default / hover / focus / error / disabled / read-only |
| Link | default / hover / focus-visible / visited |
| Checkbox / Radio | default / hover / focus-visible / checked / indeterminate / disabled |
| Modal | closed / opening / open / closing |
| Alert | info / success / warning / error |

**デザイントークン** — 確定項目:

- 3 層 (primitive / semantic / component) のうち、primitive と semantic の確定値
- palette / type scale / spacing / radius の選定と**その理由** (画面インベントリで出た要求に紐づける)
- 対象 stack で実装する形式 (CSS custom properties / Tailwind `@theme` / shadcn の semantic tokens)

**既定値** — ユーザーが名指ししない限りこれを提案し、確定した理由を `tokens.md` に書く。既定の既製品を外して palette や icon を自前で定義する案が出たら、`principle-build-vs-buy` で比べてから決める:

| 項目 | 既定 | 備考 |
|---|---|---|
| palette | Radix Colors | hue は画面の目的から選ぶ (calm / trustworthy → Blue、warm → Amber、fresh → Green、bold → Red)。迷ったら Blue |
| type scale | 1.25 (Major Third) | 見出しが 4 階層以上なら 1.20、hero を強く見せるなら 1.333 |
| base font | 16px | 下げない (WCAG の可読性) |
| font stack | System font | 外部フォント load 無しで FOUT を回避できる |
| spacing | 8pt grid | `references/scale-templates/spacing-8pt.css` |
| icon | Heroicons (vanilla) / Lucide (React 系) | |
| semantic token | shadcn の 8 種 (`--background` / `--foreground` / `--primary` / `--muted` / `--accent` / `--destructive` / `--border` / `--ring`) | 足りなければ足す。減らさない |

実装形式は対象リポジトリの stack から決める — `package.json` に `tailwindcss` v4 があれば `@theme`、`components.json` (shadcn) があればその semantic token を流用、いずれも無ければ CSS custom properties。

**既定から外れるとき** (ユーザーが Material 3 / Open Props / 別 icon set / 用途別 font stack を名指し、依頼が特定デザイン言語に寄る等) のみ [references/presets.md](references/presets.md) を Read し、URL / License / install 手順をそこから引く。既定のままなら Read 不要。骨格の CSS は `references/scale-templates/` にある。

README / screens.md / navigation.puml / components.md / tokens.md の 5 成果物は既定で全部作る。設計の規模に対して不要な成果物は省いてよいが、**何を省きなぜ不要かを README に 1 行残す** (省略の判断も設計判断として読める形にする)。

## 3. 書く・検証する・描く

1. 書き始める前に、段 4 手順 1 の「書き始める前の版」を控える (`uv run ${CLAUDE_SKILL_DIR}/../design-doc-conventions/scripts/changed-lines.py base`)。続けて共通の様式と [references/artifacts.md](references/artifacts.md) を Read し、確定した内容を各成果物へ書く。どの規則を書くかと、書かない規則をユーザーに問うかは、共通の様式の「設計 doc が持つ規則の範囲」に従う
2. [references/verification.md](references/verification.md) を Read し、検証する:
   - 操作シナリオ 2〜3 本 (必須)。表現できない点が出たらモデル側を直す
   - 成果物間の相互参照を検査する:

     ```bash
     uv run ${CLAUDE_SKILL_DIR}/scripts/check-ui-design.py <置き場>/
     ```

   - 画面遷移の網羅を検査する (`navigation.puml` を持つ設計のみ)。exit 0 になるまで、[verification.md](references/verification.md) 段 3 (画面遷移の網羅検査) の直し方で直す:

     ```bash
     uv run ${CLAUDE_SKILL_DIR}/../design-doc-conventions/scripts/check-statechart.py <置き場>/navigation.puml
     ```

3. `<置き場>/` の `.puml` を描画する。対象リポジトリに PlantUML の描画 gate (再描画コマンド) があればその生成側を使う。無ければ `${CLAUDE_SKILL_DIR}/../design-doc-conventions/SKILL.md` を Read する。その表の `render-puml.py` の行の形で起動して描画する。`.svg` は `.puml` と必ず対で更新する (source だけ直すと README が古い図を貼り続ける)
4. 決定の根拠と退けた案を `rationale.md` に、根拠に要る日付つきの観測を `observations/` に書く。様式は artifacts.md の「rationale.md」と、共通の様式の「observations/」に従う。決定のうち記録として残す価値があるものは `decision/NNNN-<slug>.md` に記録する (基準と様式は共通の様式の「decision/」)
5. 書き終えた設計 doc を、[verification.md](references/verification.md) 段 4 (書いた経緯を知らない読み手に読ませる) に通す

## 4. 実装する agent へ届ける

**agent が自動でロードする UI 設計ドキュメントの形式は存在しない** (2026-09 時点。Figma / Storybook / shadcn / DESIGN.md を含む first-party 成果物のいずれも「読ませるのは利用者の仕事」と一次資料が明言する)。したがって届ける経路は明示的に作る:

1. `<置き場>/README.md` を索引として置く (「3.」で作る)
2. 新しく作った置き場を、対象 repo の `docs/agents/domain.md` の節「設計 doc の置き場」の entry (置き場・適用範囲・索引。列の読まれ方は「1.」で読んだ leaf の「設計 doc の置き場の引き方」に従う) に足す。適用範囲 (画面を実装する path) はユーザーに確かめ、節が無ければ節ごと足す — 節に載らない設計 doc は、実装とレビューの読み手に届かない

## 5. 既存設計を更新する

設計済みの対象に構造変更 (情報の構造の確定項目・画面の増減・遷移・component・state・トークンの変更) が入るときは、**設計ドキュメントを先に直してから実装する**。実装が先に着地すると、設計 doc は実装の後追い要約に落ちて正本でなくなる。

- どの file を直すよりも前に、段 4 手順 1 の「書き始める前の版」を控える (「3.」の手順 1 と同じ)
- どの変更がどの file の正本かは README の索引表で引く。同じ内容を複数 file へ書き足さず、正本 1 つに書いて他からは参照する — `principle-artifact-register`
- `navigation.puml` を直したら再描画と網羅検査を回す (手順は「3.」と同じ)
- 根拠・退けた案・観測・決定記録は「3.」の手順 4 で書く。過去の決定を覆すときの decision/ の扱いは、共通の様式の「decision/」に従う
- 更新で入る決定にも、共通の様式の「決定の見直し条件」が定めるものを添え、ユーザーに決めてもらう
- 規則を足す・直す前に、共通の様式の「設計 doc が持つ規則の範囲」を Read し、残す規則・外した後の直し・ユーザーに問うかをそれに従って決める
- 退けた案を成果物の節に「却下: 〜」で書いた設計 doc を更新するときは、その更新で新しい形に直す。すべての「却下: 〜」と、規則の行に混ざった根拠を rationale.md へ移し、情報の構造の規則に番号を振る。節の見出しを artifacts.md の名前に揃える。README の索引に rationale.md を載せ、根拠を移した各節から rationale.md の見出しを引く。決定の中身は変えない
- 直し終えたら、直した設計 doc を [verification.md](references/verification.md) 段 4 に通す

## 何をしない skill か

- **実装しない**: 設計ドキュメントの完成が終点。実装は呼び出し元のフローに委ねる
- **実装物を検査しない**: 実装済み HTML/CSS への static 検査と 51 項目のチェックリストは `frontend-review` skill が持つ
- **描画の検証をしない**: HTML/CSS の syntax verify や browser 表示検証は呼び出し元のフローに委ねる
- **ドメインの構造を扱わない**: 境界・ユースケース・entity は `sud-design` skill の対象。本 skill は、人に見せる object (entity があればそこから選ぶ) から先
- **リポジトリ全体の ADR を起票しない**: decision/ からの昇格基準 (共通の様式の「decision/」) に当たる決定は、対象リポジトリの ADR 運用に従うようユーザーに提案する
