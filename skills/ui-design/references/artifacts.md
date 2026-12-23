# 成果物の様式

設計ディレクトリ 1 つ (`<置き場>/` — SKILL.md の「1. 置き場を決める」で決めたもの) が持つファイルと、それぞれの書式のうち、UI の設計に固有のもの。SKILL.md の手順から Read される。設計 doc の種類によらない書式は [共通の様式](../../design-doc-conventions/references/common-form.md) が持ち、本書が節を名指した箇所で使う。

**表の列と ID の書式は `scripts/check-ui-design.py` が機械検査する。** 列名・見出しを変えると検査が読めなくなるので、様式は本書に合わせる。

## 配置骨格

```
<置き場>/
├── README.md          # 索引 + 画面遷移図の貼付 + 操作シナリオ + 省略の宣言
├── screens.md         # 情報の構造 + 画面インベントリ (画面一覧表 + 画面ごとの領域構成)
├── navigation.puml    # 画面遷移図の正本 (状態遷移図の記法)
├── navigation.svg     # 描画結果 (生成物。navigation.puml と必ず対で更新する)
├── components.md      # component 一覧 (出現画面・state) + 画面との対応
├── tokens.md          # デザイントークン (front matter = 規範値、本文 = 適用文脈)
├── rationale.md       # 根拠と退けた案
├── observations/
│   └── YYYY-MM-DD-<slug>.md # 日付つきの観測の記録 (根拠に要る観測があるときだけ・不変)
└── decision/
    └── NNNN-<slug>.md # 設計局所の決定記録 (1 決定 1 file・不変)
```

`sud-design` の成果物 (`system.md` / `usecases.md` / `domain.puml`) が同じディレクトリにあってもよい。両 skill は置き場を共有する。種類固有の成果物のファイル名は重ならない。README.md・rationale.md・observations/・decision/ は両 skill が使う。本 skill は、在る file に、既存の索引・見出し・根拠を残して追記する。

## 画面 ID の書式

画面 ID は設計ディレクトリを通じて 1 つの名前空間。`screens.md` の表・`navigation.puml` の状態名・`components.md` の出現画面列が同じ ID を使う。

- 使える文字は英数字・`_`・`.` (PlantUML の状態名として使えるため)。日本語の表示名は別列に置く
- 画面でないもの (modal / drawer / toast) も、遷移の宛先になるなら ID を持たせて画面と同じ扱いにする。宛先にならないなら component 側に書く

## README.md

設計ディレクトリの入口。次の節を持つ:

1. **導入**: 何の UI 設計か 1〜2 段落。設計手法 (情報の構造 → 画面インベントリ → 画面遷移 → 領域 → component → トークン の順で作る) は名乗るだけでよい — 手法の説明は書かない
2. **索引**: file / 中身 の 2 列表。**この表が更新時の正本対応表を兼ねる** — 「何を変えるときどの file を先に直すか」が読めるよう、各行の「中身」に扱う構造 (情報の構造 / 画面 / 遷移 / component・state / トークン) を書く
3. **画面遷移図の貼付**: 見出しは `## 画面遷移` にする (`check-form.py` がこの名前で見直し条件を探す)。`[![<alt>](navigation.svg)](navigation.svg)` でクリック時に等倍で開く形。正本は `.puml` 側で `.svg` は生成物であること、直すのは source 側であることを 1 行添える。続けて、画面遷移の見直し条件か置かない理由と、rationale.md の「画面遷移」への参照を置く
4. **操作シナリオ**: [verification.md](verification.md) の様式
5. **省略の宣言** (成果物を省いた場合のみ): 下記の逐語の形で 1 行ずつ。**`check-ui-design.py` がこの行を探す** — 無い file について宣言が無ければ違反:

   ```markdown
   - 省略: components.md — 単一画面で再利用する部品が無いため
   ```

## screens.md — 情報の構造と画面インベントリ

**情報の構造**の節と、**画面一覧**の表と、画面ごとの領域構成を、この順に持つ。

情報の構造の節は、object の表と開示の段の表と、括り方・label の語彙・折りたたみの深さ・確かめ方の箇条を持つ:

```markdown
## 情報の構造

| object | 見せる属性 | 人の操作 | 関係 |
|---|---|---|---|
| 注文 | 注文番号 / 状態 / 合計金額 / 注文日 | 取り消す | 明細と支払いを持つ |
| 明細 | 商品名 / 数量 / 小計 | 無い | 注文に属する |
| 支払い | 方法 / 状態 / 支払日 | やり直す | 注文に属する |

| 開示の段 | 出すもの | 開く操作 |
|---|---|---|
| 概観 | 状態ごとの注文の数 | 0 回 |
| 一覧 | 注文ごとの注文番号・状態・合計金額 | 0 回 |
| 詳細 | 1 件の注文の明細と支払い | 1 回 |

- (S1) 括り方: 注文 (object) で括る
- (S2) label の語彙: 用語集の語を使う。「注文」を「オーダー」と呼ばない
- (S3) 折りたたみ: 入れ子は 2 階層まで
- 確かめ方: 設計 doc の承認で確かめる。利用者は設計を承認する人と同じ

見直し条件: 置かない (情報の構造の決め方で、実挙動の監査が測れる量が無い)

根拠と退けた案: [rationale.md](rationale.md)「情報の構造」
```

- **人の操作が無い object は「無い」と書く** — 空欄は書き忘れと区別できない
- 括り方・label の語彙・折りたたみの深さは規則なので、共通の様式の「番号」に従って (S) の番号を振る
- `domain.puml` の entity を object にしなかったら、理由を rationale.md の「情報の構造」に 1 行残す
- label の語彙は用語の正本の語にする。正本の置き場と、正本が無いときの扱いは共通の様式の「用語集」に従う

```markdown
## 画面一覧

| ID | 画面名 | 目的 | 主な情報要素 |
|---|---|---|---|
| OrderList | 注文一覧 | 購入者が過去の注文を探し、状態を確かめる | 注文 (注文番号 / 状態 / 合計金額 / 注文日) |
| OrderDetail | 注文の詳細 | 購入者が 1 件の注文の明細と支払いを確かめ、取り消す | 注文 / 明細 / 支払い |

見直し条件: 置かない (画面の分け方の決定で、実挙動の監査が測れる量が無い)

根拠と退けた案: [rationale.md](rationale.md)「画面一覧」
```

- **目的は「誰が何をしに来るか」**で書く。画面名の言い換え (「詳細を見る画面」) は目的ではない
- `usecases.md` があるなら、目的列にユースケース名を織り込んで対応を読めるようにする
- **主な情報要素**は、情報の構造の表の object と属性の語で書く。どの画面の主な情報要素にも出ない object は、情報の構造の表から落とす

画面ごとに節を 1 つ持ち、領域構成と breakpoint の畳み方を書く:

```markdown
### OrderList

| 領域 | 中身 | 640px 未満 |
|---|---|---|
| header | logo / nav | nav を drawer へ畳む |
| main | 状態ごとの注文の数 / 注文の表 | 表を 1 件 1 card の縦積みに替える |
```

- 領域は役割名 (header / nav / main / aside / footer) で書く。ピクセル値のレイアウトは書かない — それは実装の判断
- **ASCII の wireframe は置かない** (桁揃えが壊れやすく、更新されずに腐る)。領域の構造は表で足りる

トークンを名指しするときは `` `--token-name` `` の形で書く (この表記だけが検査対象)。

## navigation.puml — 画面遷移図

**状態遷移図の記法で書く** — 画面 = 状態、操作 = イベント。これにより `design-doc-conventions` の `check-statechart.py` が遷移の網羅と到達不能画面を検査できる。対応記法と `uncovered` 宣言の形は同 script の `--help` が正本。

```plantuml
@startuml <name>-navigation
' 記述規約: 状態 = 画面 ID (screens.md の ID 一覧と一致させる)
'           遷移ラベル = 操作名。[guard] で条件、/ action で副作用
'           未定義にする 画面×操作 は ' uncovered: <画面> x <操作> — <理由> を書く
[*] --> OrderList
OrderList --> OrderDetail : 注文を選ぶ
OrderDetail --> OrderList : 戻る
OrderDetail --> [*] : 離脱
' uncovered: OrderList x 戻る — 入口画面なので戻り先が無い
' uncovered: OrderList x 離脱 — 離脱は詳細を見終えた後の操作で、入口画面には置かない
' uncovered: OrderDetail x 注文を選ぶ — 詳細画面は注文の一覧を持たない
@enduml
```

- **状態名は画面 ID そのもの**。表示名を出したいときは `state "注文の詳細" as OrderDetail` を使う
- modal / drawer を状態として持つか component 側に置くかは、遷移の宛先になるかで決める (artifacts の「画面 ID の書式」)

## components.md — component 分解

**component 一覧**の表 1 つが中心成果物。

```markdown
## component 一覧

| component | 種別 | 出現画面 | state |
|---|---|---|---|
| PrimaryButton | Button | OrderList, OrderDetail | default, hover, focus-visible, active, disabled, loading |
| SearchInput | Input | OrderList | default, hover, focus, error, disabled, read-only |
| Breadcrumb | - | OrderDetail | default |

見直し条件: 置かない (component の分け方の決定で、実挙動の監査が測れる量が無い)

根拠と退けた案: [rationale.md](rationale.md)「component 一覧」
```

- **種別**は必須 state 表 (SKILL.md) の名前 (`Button` / `Input` / `Link` / `Checkbox` / `Radio` / `Modal` / `Alert`) か、当てはまらなければ `-`。種別を名乗った component は**その必須 state を全部列挙する** (`check-ui-design.py` が検査する)
- **出現画面**は画面 ID をカンマ区切り (`/` 区切りでも読む — SKILL.md の必須 state 表を写すと `/` になるため、state 列・種別列と同じ扱いにしてある)。`screens.md` に無い ID は違反。**どの画面にも現れない component は書かない** — 書くなら画面側に現れるべきで、現れないなら設計から落とす
- state は種別の必須分に加えて、その component 固有の state を足してよい

component が受け取る情報 (props 相当) が設計判断として要るものは、component ごとの節に箇条書きで足す。**型は書かない** — 実装の判断。

## tokens.md — デザイントークン

front matter (機械可読な規範値) と本文 (適用文脈) の 2 層。front matter の schema は [DESIGN.md format](https://github.com/google-labs-code/design.md) の token schema に合わせる — `@google/design.md` CLI の `export` (Tailwind / DTCG) 経路が開く。

```markdown
---
name: <設計対象の名前>
colors:
  primary: "#0B6BCB"
  background: "#FFFFFF"
  foreground: "#101418"
typography:
  fontFamily: "system-ui, sans-serif"
  scale: 1.25
spacing:
  base: 8
rounded:
  md: 6
---

## トークンの層

| 層 | 例 | 決め方 |
|---|---|---|
| primitive | `--blue-9` | palette から機械的に生成する。画面からは直接参照しない |
| semantic | `--primary` / `--background` | primitive を役割へ束ねる。画面・component が参照するのはこの層 |
| component | `--button-bg` | semantic で足りないときだけ作る |

## 選定と理由

| 項目 | 選定 | 理由 (どの画面要求に由来するか) |
|---|---|---|
| palette | Radix Blue | 画面一覧の目的が「信頼して申し込む」で、trustworthy 側の hue を採る |
| type scale | 1.25 (Major Third) | 注文一覧と注文の詳細が使う見出しは 3 階層で、この比で段の差を見分けられる |

見直し条件: 置かない (見た目の値の決定で、実挙動の監査が測れる量が無い)

根拠と退けた案: [rationale.md](rationale.md)「選定と理由」
```

- **semantic 層の名前が、他の成果物から参照される唯一の語彙**。`screens.md` / `components.md` が `` `--foo` `` で名指しした token は、この file に現れなければ違反
- **`check-ui-design.py` は front matter を読まない** — 本文中の `--name` 表記だけを定義済みとみなす。front matter は DESIGN.md 形式の機械可読な値 (`colors.primary`) で、CSS 変数名 (`--primary`) との対応は自動では取れないため。**他の成果物から名指しする token は、本文の「トークンの層」表にも `--name` で載せる**
- 実装形式 (CSS custom properties / Tailwind `@theme` / shadcn) ごとの骨格は `references/scale-templates/` にある。必要なら CSS を同ディレクトリへ書き出してよいが、**正本は tokens.md 側**

## rationale.md — 根拠と退けた案

書式は共通の様式の「rationale.md」に従う。UI の設計に固有の決まりは次のとおり。

- 規則に加えて、object・画面・遷移・component・トークンの選択で退けた案も置く
- 番号の無い選択は、番号の代わりに名前を括弧に書く。名前は、object の名前・画面 ID・component の名前・トークンの項目の名前にする。遷移は navigation.puml の行と同じ `<遷移元> --> <遷移先> : <操作> [<guard>]` で書き、操作と guard は、その遷移が持つときだけ付ける。遷移元と遷移先は画面 ID か `[*]` にする。図に無い遷移を退けたときは、退けた案での操作と guard を書く
- 見出しは「情報の構造」「画面一覧」「画面遷移」「component 一覧」「選定と理由」にする。画面ごとの領域構成の決定は「画面一覧」に置く
- 見直し条件か置かない理由 (形は共通の様式の「決定の見直し条件」) と、rationale.md の見出しへの参照は、決定を述べた表か箇条の直後に置く。画面ごとの領域構成の分は、画面一覧の表の直後にまとめる
- 書式が理由の欄を持つ箇所は、採った理由をその欄に書き、rationale.md に写さない。退けた案はその欄に書かず、rationale.md に置く。当たるのは、tokens.md の「選定と理由」の表、navigation.puml の `uncovered` の宣言、README の省略の宣言

```markdown
# 根拠と退けた案

決定を変えるときに読む。括弧の中は、同じ名前の節の規則の番号か、object・画面・遷移・component・トークンの名前を指す。

## 情報の構造

- 根拠 (S1): 購入者は注文を探して読みに来る
- 却下 (在庫引当): object にする。理由: 購入者は画面で扱わない

## 画面一覧

- 却下 (OrderDetail): 明細と支払いを別の画面に分ける。理由: 1 件の注文を確かめるのに 2 画面を行き来する

## 画面遷移

- 却下 ([*] --> OrderDetail): 詳細を入口にする。理由: 購入者はどの注文を見るかを一覧で決める
- 却下 (OrderList --> OrderList : 取り消す): 一覧から取り消す。理由: 明細を確かめずに取り消せてしまう

## 選定と理由

- 却下 (type scale): 1.333 を使う。理由: 見出しが場所を取り、注文の表の先頭の行が下がる
```

## decision/ — 決定記録

置く基準・file 名・書式・リポジトリ全体の ADR へ昇格する基準は、共通の様式の「decision/」に従う。
