---
name: inventory-project-values
disable-model-invocation: true
description: 実行中 project の transcript の手入力プロンプトと、merge された CL の説明文の中で人が答えた件を観測し、再出現した規範を証拠 anchor 付きで候補化して、候補ごとの人間判定を経た承認分だけを cwd repo の CLAUDE.md / `.claude/rules/` / 索引行が指す文書へ反映する棚卸し。
---

# inventory-project-values

**実行中の project** でユーザーが出した**フィードバック性のプロンプト** (却下・訂正・方針指示) と、CL 上の人の答えから規範を拾い上げ、その project の `CLAUDE.md` / `.claude/rules/` / 索引行が指す文書へ反映する棚卸し skill。観測源は標準 transcript のうち**人間が手入力した prompt** と、cwd repo が宣言した CL 置き場で merge された **CL の説明文の中で人が判断する件** (読むだけ) で、観測範囲は**cwd の repo と、cwd repo が宣言した CL 置き場に限る**。

3 段階モデル (原則: **観測・集計は決定的に、判断は人間に、LLM は `open_predicates` の解釈と文章の具体化のみ**):

1. **決定的観測**: named query `scan-prompts` が transcript を走査し、手入力 prompt だけの mart を出す (手順 1)。`select-prompt-candidates` が手入力 prompt を長さ・repo・正規形の完全一致で絞り込み、読み順を確定した slice を出す (手順 2)。`cl-judgments.py` が CL の説明文から人が判断する件を取り出して数える (2-4)。どの観測も「どれがフィードバックか」「どれが規範か」を**知らない**
2. **LLM 具体化 (このメインコンテキスト)**: slice を読み、同一規範ごとに束ねた候補・反映 diff 案を証拠 anchor 付きで組み立てる。**判定はしない** (手順 3)
3. **人間判定**: 採否を選ぶのは常に人間。候補ごとに AskUserQuestion で提示し (手順 4)、**承認された候補だけ**を反映する (手順 5)

本 skill は他の inventory 系のような高確度 / 低確度の 2 層化を**しない**。規範の抽出は本質的に内容判断であり、閾値解釈の余地がない決定的シグナルが存在しないため、**mental models 層の候補と `設計 doc の決定` の候補は全件が AskUserQuestion を通る** (structures 層の候補は反映先が無いので問わず、既存の規範の行を添えてレポートに残す。3-4)。承認なしの write はゼロ。

## スコープ (改変不可の境界)

- **読み対象**: `~/.claude/projects/**/*.jsonl` (標準 transcript) と、CL 置き場の取得結果。走査・抽出は `transcript-query` の責務で、LLM が transcript を直接読むことはしない。**cwd の repo の prompt だけ**を候補にする (手順 2 の repo 既定解決)。加えて、cwd repo が宣言した CL 置き場で merge された CL の説明文を、tracker の CLI の取得結果で読む (2-4)。CL 置き場には書かない
- **書き対象**: **cwd repo の `CLAUDE.md` / `.claude/rules/` / 索引行が指す文書**と、cwd repo の issue 置き場への起票 (下の末尾)。rules の placement のうち、既存 rules への追記の先は `.claude/rules/**/*.md` (サブディレクトリを含む。3-5 で読む範囲と同じ)、新規に起こす rules の作成先は `.claude/rules/<topic>.md`。索引行が指す文書は、cwd repo の中の path 1 本と、その文書を指す索引行 (`CLAUDE.md` に足す) を持つ。どの placement に置くかは**手順 4 で人間が選ぶ** (skill が placement を決めるのは禁止。手順 5)。**AskUserQuestion での人間承認後にだけ**行う。変更の届け方 (作業ツリー / branch / PR) は実行 project の運用に従い、本 skill は決めない。ほかに、人が起票すると答えた `設計 doc の決定` の候補 (3-6) を cwd repo の issue 置き場へ起票する (手順 5)
- **除外**: `~/.claude/CLAUDE.md` (global) / cwd repo 以外のファイル
- **非依存**: claude-mem / dotfiles / herdr。すべて標準 transcript と cwd repo 内 file と、CL 置き場の取得結果のみ

## 引数

引数なし (`/inventory-project-values`)。観測窓・絞り込み条件は手順 1 / 2 の named query の引数で調整する (既定は直近 30 日 × 60 字以上 × cwd repo)。

## 手順

### 1. mart の観測 (決定的)

Skill tool で `swat-skills:transcript-query` を invoke し、named query `scan-prompts` を `--consumer inventory-project-values` で呼ぶ。

- 観測窓は今の時刻までの直近 30 日を既定に `--since` / `--until` で渡す。手順 2 にも同じ値を渡す — 窓が割れると mart と slice の件数が食い違う
- 返り値の `path` に mart (`/tmp/inventory-project-values/` の下) が出る。**mart 本体は返らない**
- 読み方は成果物の `contract` が持つ。本書の `meta.<key>` は section `meta` の key を指す
- `contract` と `meta` は返り値に無いので、mart を Read の `limit` 100 で先頭から読み、届かなければ `offset` を 100 行ずつ進めて、`meta` を閉じ括弧まで読んだら止める — mart 全体は千 prompt 規模なので読まない
- **mart は生データ** — bucket も 3-1 の発話型も持たない。`meta.excluded` に除外理由別の内訳が出るので、`no_prompt_source` が急増していたら CLI schema 変更を疑う (観測の劣化が silent zero にならない設計)。**「急増」の判定には前回 mart が要る**。手元に無ければ `total_prompts` との比を劣化判定の代用にせず、レポートに「前回 mart が無く判定不能」と書く
- 返り値の `degradation` と `absent_optional_paths` を、invoke が返す本文の「返り値の読み方」で読む。`degradation` の劣化の件数のうち 0 でないものは**観測が劣化している**ので、手順 6 のレポートヘッダへ転記する。`absent_optional_paths` は形式の変化を区別できない path なので、値を同じヘッダへ転記する

`meta.total_prompts` が 0 なら「観測不能」を報告して終了する (推測での穴埋めをしない)。手順 1・2 の呼び出しが `stopped` を返したら本文の読み方に従い、呼び直しても答えが出ないとき (`empty_window` を含む) と道具の取得に失敗したときも、理由を添えて同じく終了する — transcript を自前で読むと内部の形式に依存する。

mart は**全 project 横断**で作られる (transcript の lake は project 単位に分かれていない)。project への絞り込みは手順 2 が行う。

### 2. 候補の絞り込み (決定的)

**読むのは named query が出す slice だけで、読み順も named query が決める。** mart は千 prompt / 数百 KB 規模になり、LLM に全件を読ませる前提は成立しない。

named query `select-prompt-candidates` を手順 1 と同じ `--since` / `--until` と `--consumer` で呼ぶ。

- 返り値の `path` に slice が出るので、それを Read する。読み方の注記は slice の `contract` が持つ。返り値の `degradation` と `absent_optional_paths` は手順 1 と同じく読み、手順 6 のレポートヘッダへ転記する
- 読み順は **`text_chars` 降順 → timestamp → session_id → uuid** の全順序。`rank` の昇順に読む
- `--param limit=<件数>` で件数を打ち切れる。打ち切りは text_chars 降順で当たり、削られた件数は `meta.truncated_by_limit` に出る (silent cap にしない)。`limit` の外に出た候補は slice に出ないので、優先帯で拾い直せない
- 各候補に `steering_pattern` (`correct` / `question` / `instruct` / `steer`) が付く。section `steering_patterns` の `priority_order` は `limit` で残った候補から作られ、**読了予算で足切りするときの読み順**に使う — `correct` (訂正) は規範とのずれが露出した瞬間で、長さ順に読んで落とすと最も惜しい帯。`rank` 自体は動かない (読み順と提示順の分離は手順 4 と同じ)
- `steering_pattern` は表層語だけの決定的分類で、**取りこぼす**。`correct` でない候補を訂正でないと読まない (優先帯は拾い上げの補助であって分類の正解ではない)

#### 2-1. project scope (既定)

条件 `repo` を渡さないと **cwd の git remote** に解決する (`meta.repo_scope: "cwd"`)。他 project で実行したときに無関係な repo の prompt が候補に載らないための既定であり、社内 repo での実行時に個人 repo の prompt を混ぜないのが目的。

- 解決できない cwd (git 管理外) では**全 repo に倒さず `bad_argument` で止まる**。`--param repo=<識別子>` (手順 1 の mart の section `repo` の値) か、人が選んだときだけ `--param repo=all` を渡す
- `repo=all` は「repo をまたいで再出現する規範」を見るための逃げ道。**本 skill の反映先は cwd repo なので、`repo=all` の結果をそのまま反映しない** (他 project の発話を根拠に cwd repo の規範を作ることになる)
- repo 別の内訳は slice の section `repo` に出る

#### 2-2. 観測帯 (60 字以上)

**既定の入口は 60 字以上の帯** (`--param min_chars=<字数>`、既定 60)。帯ごとの中身:

| 帯 | 中身 | 既定で候補か |
|---|---|---|
| 1-10 字 | `全部` / `OK` / `A` — 承認・選択肢応答 | 対象外 |
| 11-59 字 | 短い操作指示。単体では復元できない応答が混じる | 対象外 |
| 60-120 字 | 短い方針指示・FB。**単体で意味が通る** | 候補 |
| 121-300 字 | 設計方針・FB が現れる帯 | 候補 |
| 301 字以上 | 長文の要件・対話依頼 (エラーログ貼り付けも混在) | 候補 |

**短文帯 (59 字以下) は候補源に含めない。** 理由は復元不能性 — `OK` / `全部` / `A` は直前の AskUserQuestion や提案とセットでなければ規範を復元できず、mart は prompt 単位で直前の assistant turn を持たないため、単体では証拠にならない。60-120 字帯の発話は単体で意味が通るため、この境界を入口にする。**除外は silent にしない**: slice の `meta.excluded.below_min_chars` と `meta.band_histogram` を手順 6 のレポートにそのまま転記する。

**長さは絞り込みには使えるが判定には使えない。** 301 字以上の帯にはエラーログ・調査資料の貼り付けが相当数混じる。「どれがフィードバックか」の判定は観測に持たせず、手順 3 の具体化と手順 4 の人間判定に委ねる。

#### 2-3. 定型文の除外 (決定的)

正規化 (URL → path → 数値 → 空白畳み) した**正規形が完全一致する群が 3 件以上**なら定型文として除外する。観測はハードコードした文面パターンを持たず、類似度計算もしない — 定型文は正規化後にバイト一致するのに対し、規範の再出現は表層語をほぼ共有しないため、両者は構造的に衝突しない。閾値 3〜5 で結果が変わらない (分布が二峰性) ため引数にも出さない。

**section `boilerplate_form` は第 2 の候補源として必ず読む。** 除外は silent にせず、検出した正規形が件数・repo 数・実例 anchor 付きで slice に出る。**逐語反復された規範が定型判定される経路は実在する** (同じ FB を何度もコピペした場合)。「同じ文を n 回コピペしている」は未ルール化の強いシグナルでもあるため、一覧を読んで拾い戻す。拾い戻した候補は通常の候補と同じ形 (3-3) にし、3-4 の層の振り分けを通して、mental models 層の候補だけを手順 4 に載せる。

#### 2-4. CL の説明文の件 (決定的)

人が CL の上で下した判断は、手入力 prompt には短い答え (「推奨で OK」など) でしか残らず 2-2 の帯で落ちるので、merge された CL の説明文から取り出す。件の取り出しと数え方は `${CLAUDE_SKILL_DIR}/scripts/cl-judgments.py` が持ち、出力の鍵の読み方は同 script の docstring が持つ。

1. CL 置き場を `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md` の解決順で決める (対象 repo は cwd repo)。
   tracker は同じ dir の `fetch-result-keys.md` の決め方 (CLI 規約 → 置き場の host。host は CL 置き場の host を見る) で決める
2. `${CLAUDE_SKILL_DIR}/scripts/cl-judgments.py command --tracker <gh|glab> --repo <CL 置き場> --since <手順 1 の since> --until <手順 1 の until> --limit 200` が出すコマンドを撃つ。
   出力はそのまま `/tmp/inventory-project-values/cl-list-<timestamp>.json` に保存する (glab は page ごとに `cl-list-<timestamp>-p<page>.json`)。取得の範囲は、観測窓と直前の同じ長さの窓を合わせたもの
3. `${CLAUDE_SKILL_DIR}/scripts/cl-judgments.py count <保存した file>... --since <同じ値> --until <同じ値> --limit <項目 2 の command と同じ値>` を撃つ。glab の file は page の順にすべて渡す。exit 2 で stderr が次の page を求めたら、項目 2 の `command` に `--page <求められた page>` を足して取得・保存する。その file を足して count し直す (page 送りは取り直しに数えない)。それ以外の exit 2 は stderr の `取り直す:` の理由に従い (--limit に届いたなら --limit を上げて)、項目 2 の `command` から取り直す (glab は stderr が名指した file の page だけを同じ `--page` で取り直して差し替える)。取り直しは 2 回までで、超えたら下の劣化として扱う
4. `meta.observed` と `meta.previous` (窓ごとの期間・CL の本数・件の数・CL 1 本あたりの件の数) と `meta.unread_subsections` を手順 6 のヘッダへ転記する。`meta.missing_merged_at` (merge の時刻が無く窓に入れなかった CL) も同じヘッダへ転記する。`items` は 3-6 の材料にする。件の数は実行のたびにこの取得から数え直し、前回の値を持ち越さない

置き場か tracker を決められない (2 つの tracker の外を含む)・取得コマンドが失敗する・取り直しても読めない・`cl-judgments.py` が exit 1 (引数の誤り) を返すときは、CL の件の観測を劣化とする。exit 1 は取り直さない。理由 (exit 1 なら stderr) を逐語で手順 6 のヘッダに残し、件の数を「取れず」として、手順 1・2 の観測だけで手順 3 へ進む。「0 件」と書かない — CL に件が無かったと読まれる。

### 3. 候補の具体化 (LLM)

slice の section `candidate` を `rank` 順に読み、**同一規範ごとに束ねた**候補を組み立てる。**判定はしない** — 出すのは候補・証拠・反映 diff 案まで。

**読了予算の規律**: slice も全件全文読みできるとは限らない。プレビュー等で足切りする場合:

- 全文を読んだ件数と足切りした件数を **手順 6 のレポート §5 に provenance として明記する** (何件をどう読んだかが復元できる形)
- **全文を読んでいない record に個別の断定理由を書かない**。「プレビューのみで候補化しなかった」以上のことを書けば、読んでいない内容を読んだことにする

#### 3-1. 探索観点 — 規範が乗る 4 つの発話型

長文を要約するだけでは規範は出てこない。以下の型を**探すあて**として読む。型そのものは決定的に判定できないため観測には持たせておらず、ここが唯一の適用箇所:

| 型 | 見分け方 | 実例 |
|---|---|---|
| **前提の突き返し** | 提案そのものではなく、提案が立つ前提を疑う | 「なぜこの話が出てくる？ どこにこれに誘導する悪い記述がある？」 |
| **方針の明文化** | 選択と、選んだ理由がセットで書かれる | 「独自の仕組みで作ろうとしたが、作り込みすぎて柔軟性にかけていて…シンプルで安定して高品質な今のしくみのほうがよい」 |
| **成果物への FB** | `FB` / `フィードバック` で始まる箇条書き | 「README.md がこちらの事情を書きすぎている。経緯や背景は不要」 |
| **撤退の決定** | やめる判断と、代わりに残すものが併記される | 「tm 削除でよい。ただ、herdr から戻れるように歴史は残しておきたい」 |

どの型にも当てはまらない候補は**捨てずに** informational に落とし、理由を書く (手順 6 のレポート §5)。

**貼り付け境界チェック**: mart の `text` は「人間が手入力した prompt」だが、その中にユーザーが**貼り戻した assistant の応答**が含まれうる。規範文らしき文章を証拠に採る前に、貼り付け境界より前の人間記述だけで規範が復元できるかを確認する。できないものは informational へ落とす。**assistant の文章をユーザーの規範として帰属させない** — 長文帯ほど混入しやすく、エラーログの混在 (手順 2) より見分けにくい。

#### 3-2. 同一規範の束ね (頻度シグナル)

候補は 1 発話 = 1 候補ではなく、**同一規範の束ね**単位で作る。束ねるのは LLM の役割 — 観測は長さと repo でしか並べられない (定型文は正規化後にバイト一致するが、規範の再出現は表層語をほぼ共有しないため、観測の定型判定とは別物)。

**再出現回数が判定材料の中心**になる。同じ規範が繰り返し指示されているのは「まだ harness に定着していない」ことの直接の証拠であり、昇格すれば再出現は自然に止む。

**束ね漏れは許容する設計である。** 別々の発話が同一規範だと気づけずに候補が分散することはあるし、逆に束ね損ねて 1 回の発話として埋もれることもある。それを欠陥として扱わない — 拾い漏れた規範は再指示されて出現回数が上がり、次回の棚卸しで拾われる。**束ね漏れは恒久的欠落ではなく遅延**であり、本 skill は「網羅」ではなく「反復の検出」を約束する。後から読んだ人が「網羅していない」を欠陥と誤読しないよう、レポートにもこの前提を書く。

#### 3-3. 候補 1 件の形

候補は以下を揃えて初めて人間が判定できる。欠けたまま手順 4 に進まない:

- **再出現**: 出現回数 / 期間 (最初と最後の timestamp) / repo 数 / **各出現の証拠 anchor**。1 回しか出ていない候補は「1 回」と書く (書かないと束ねたのか単発なのか区別できない)
- **証拠 anchor**: slice の `session_id` / `timestamp` / `repo` + 原文引用 (200 字超は truncate)。束ねた候補では代表 1 件の全文 + 残りの anchor 一覧。CL の説明文の件の anchor は 3-6
- **前提**: 発話の言い換えではなく、発話が立つ前提 (何を正しいとみなし、何を優先するか) を 1-2 行。優先するものと退けるものを書く。**原文の意味を拡張しない**
- **前提の出所**: 発話に理由が逐語で書かれていれば `表明`、書かれていなければ `推測`。`推測` の前提は手順 4 で人に確かめる — 前提は人しか持たない入力で、確かめずに書くと証拠に無い事実が規範に入る
- **層**: 3-4 の振り分けの結果 (mental models / structures)
- **要る場面**: 規範が判断を変える工程と、file を触る場面か、compaction の後も要るか (mental models 層の候補だけ。3-4 はこの項から placement を選ぶ)
- **placement**: 3-4 の 4 種のいずれか (mental models 層の候補だけ)
- **反映 diff 案**: 反映先ファイルの**どの節に何を足すか**を具体化する。rules の選択肢を載せる候補では、既存 rules への追記なら追記先の path を、新しい rules なら作成先 `.claude/rules/<topic>.md` と `paths:` の glob を逐語で書く (手順 5 はここに無い作成先・glob を補わない)。索引行が指す文書の選択肢を載せる候補では、文書の path (既存文書への追記なら追記先の節も) と `CLAUDE.md` に足す索引行 (読む場面と path) を逐語で書く (手順 5 はここに無い path・索引行を補わない)。既存記述と矛盾する場合はその行を引用して指摘する
- **推測の分離**: 観測 (slice の値・原文引用) を超える解釈には `推測:` prefix を必ず付ける

#### 3-4. placement の分類 (4 種)

CL の説明文の件を 1 件でも含む候補には、まず 3-6 の「設計 doc の決定」を当て、当たった候補は層も placement も分類しない。残りの候補は、**placement より先に層を振り分ける。** 候補ごとに、3-5 で探す cwd repo の既存の規範と照らす。同じ前提を述べる規範が無ければ mental models 層とし、下の表で placement を分類する。同じ前提を述べる規範が既にあり、その規範が足された後 (`git log -S` で引いた規範の行の追加日より後) にも発話が出ていれば、出現回数によらず structures 層とし、placement を分類せず手順 4 にも載せない — 規範があるのに追記すると、同じ規範が 2 か所に増えるだけで繰り返しは止まらない。structures 層の候補は、既存の規範の行 (`file:line` と引用) と再出現を添え、番号を振ってレポート §5 に載せる。レポートに残すだけで、次の実行で発話が再び出れば候補に挙がる。規範が足された後に発話が出ていない候補は、層を付けずに informational に「規範あり・追加後の再出現なし」と書く。規範の行の追加日を引けない候補は、追加後に出たかを観測できないので、層を付けずに「規範あり・追加日不明」と付け、structures 層の候補と同じ項目 (既存の規範の行と再出現) を添えてレポート §5 に載せる。

mental models 層の候補ごとに placement の候補を分類する。**決めるのは人間** (手順 4) で、ここで出すのは選択肢と含意まで。選ぶ軸は、規範が要る場面を先に書き、その場面で漏れる届き方を外すこと。届き方ごとの漏れる条件は表の対象の列が持つ:

| 分類 | 対象 (漏れる条件) | 反映経路 |
|---|---|---|
| **CLAUDE.md 常時ルール** | 触る file も作業の種類も問わず判断を変える規則 (作業方式 / 前提確認 / 禁止事項)。漏れないが、行が増えた分だけ全セッションの費用になる | cwd repo の `CLAUDE.md` の該当節に追記 |
| **`.claude/rules/`** | その path の file を tool で触る場面でしか要らず、compaction の後に次に file を触るまで消えていても困らない細則 (`paths:` で絞れるもの)。file を触らない工程 (設計・計画・レビューの議論) と Bash による書き込みには載らない | 既存 rules への追記、または `paths:` を宣言した新規 rules |
| **索引行が指す文書** | 上 2 つの条件に収まらない場面別の規範 (file を触らない工程でも要る・compaction の後も要る)。モデルが Read しなければ届かないので、索引行が読む場面を言い当てていることが条件 | 文書の path と、`CLAUDE.md` に足す索引行 (読む場面と path)。どちらかが決まらなければ `placement が決まらない` |
| **placement が決まらない** | 上 3 つのどれでもない / 判断材料 (文書の path・索引行を含む) が足りない (例: 応答規範・skill 化した方がよいもの) | 手順 4 で人間が placement を選び材料がそろえば、その placement へ反映する。選ばなければ**反映しない** — レポートに placement の候補と含意を残し、issue 起票を提案するところで止まる (保留) か見送る |

場面別の規範を CLAUDE.md 直書きにすると全セッションで毎回ロードされて high-signal が薄まり、CLAUDE.md・rules の棚卸しが文書へ移した行を、この棚卸しが常時ルールへ戻すことになる。`paths:` の無い rules は CLAUDE.md と等価で、`paths:` の rules は上の条件を満たす規範だけの置き場になる。どちらにも収まらない場面別の規範は文書の選択肢にする。届き方に強さの順は付けない — 漏れる条件が場面ごとに違う。

`placement が決まらない` は消化しきれなかった残りではなく、**正規の分類**として AskUserQuestion に載せる。

#### 3-5. 具体化の前に必ず Read する reference

反映先が harness ファイルなので、diff 案を書く前に同一 plugin 内の以下を Read する。**3-4 の層の振り分けより前に読み終える** — placement の選択肢に載せた後で読むと、既存 checklist との衝突が反映後に発覚して事後裁定になる:

- 常に**両方**: `${CLAUDE_SKILL_DIR}/../write-for-harness/references/components/claude-md.md` と同 `rules.md` (常時ルールと rules の 2 つの placement と、文書の索引行の足し先がこの 2 つに関わるので、片方だけ読んで選択肢を並べない)
- `placement が決まらない` の候補で**新規 skill を選択肢に挙げるなら、挙げる前に**同 `skill.md` も読む
- 既存の規範 (照らして層を振り分け (3-4)、矛盾を diff 案で指摘するため): cwd repo の `CLAUDE.md` と `.claude/rules/**/*.md` は Read する。cwd repo の skill の `references/` (`skills/**/references/**` と `.claude/skills/**/references/**`) は、量が多く全部を Read すると context を使い切るので、候補の前提を表す語で Grep して当たった箇所を Read する

**`${CLAUDE_SKILL_DIR}` 展開後の構造** (相対 path の暗算ミスで File not found を誘発しないよう明示。plugin root の実 path は install 形態で変わるので、ここでは書かない):

- `${CLAUDE_SKILL_DIR}` = `<plugin root>/skills/inventory-project-values`
- 展開後 = `<plugin root>/skills/write-for-harness/references/components/<name>.md`
- **`..` は 1 回**で `skills/` に戻る (参照先が同じ category なので category 階層は抜けない)

reference の checklist を提案文面に**引用しない**。用語と判断軸を借りるのみ。

#### 3-6. CL の説明文の件から挙げる候補

2-4 の `items` のうち、`kind` が `answered` の件を全部材料にする。人の答えは `answer` から読み、`answer` が null なら件の `text` (逐語) から読む。説明文が人の答えを箇条でなく件の行の中に書くと、`answer` は null になる。`text` からも人の答えを読めない件だけを材料から外し、その件数を手順 6 のヘッダに残す — 黙って外すと、人が答えた件が材料から欠けたことが誰にも見えない。`pending` の件は 2-4 で数えるだけで材料にしない — 人の答えが無く、規範の証拠にならない。

- 件ごとに、件の `text` が示す推奨と人の答えの逐語を比べ、`追認` (推奨を採った) か `覆した` (推奨と違う選択をした・推奨を退けた) かを読む。`text` に推奨が無いか、比べて決められなければ `判別できず` とする
- 候補は 3-2 で束ね、3-3 の形にする。手入力 prompt の候補と同じ規範を表す件は、同じ候補に束ねてよい。証拠 anchor は件ごとに CL の参照 (番号と url)・件の番号・人の答えの逐語 (`answer` か `text` から読んだもの)・出典 (`source`。null なら `text` から読み、読めなければ「無し」)。再出現の欄に、束ねた件の `追認`・`覆した`・`判別できず` の数を足す。期間は件の `merged_at` で数え、repo 数は CL 置き場を 1 と数え、発話型の欄には `CL の件` と書く
- **設計 doc の決定**: 反映すると設計 doc の決定 (保証・設計規則・境界・状態) を足すか変えることになる候補には、placement を分類せず `設計 doc の決定` と付ける。判定の前に `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-design-conformance.md` の節「設計 doc の置き場の引き方」を Read し、その引き方で cwd repo の当たる設計 doc を引いて、候補の前提に照らして判定する。3-3 の層・placement・反映 diff 案の代わりに起票の依頼文 (前提と出所・説明する件 (CL の参照と件の番号)・`追認` と `覆した` の数) を書く — 設計 doc の決定は人が設計として決め直すもので、棚卸しが規範として書くと、決め直しを経ずに設計がずれる

### 4. 人間判定 (候補ごとの AskUserQuestion)

**候補 1 件 = 1 問**で提示する。選択肢は、`設計 doc の決定` の候補 (3-6) なら「起票する / 見送る」、placement が決まった候補なら「CLAUDE.md 常時ルール / `.claude/rules/` / 索引行が指す文書 / 見送る」、`placement が決まらない` の候補なら「CLAUDE.md 常時ルール / `.claude/rules/` / 索引行が指す文書」に「issue 起票の提案で止める」を足して並べる (選択肢は 4 つまでなので、下の条件で絞った後の選択肢が 4 つに満たなければ「見送る」も載せ、4 つ埋まるときだけ見送りを選択肢の外の回答で受ける。分類は LLM の提案にとどまり、placement を選ぶのは人間)。placement が決まった候補と `placement が決まらない` の候補では、各選択肢は 3-4 の表の対象に当たるときだけ載せ、索引行が指す文書の選択肢は、文書の path と索引行がそろい、path が cwd repo の version 管理下にある (新規なら作成先が gitignore されていない) ときだけ載せる — 承認の後に書けないと分かる順にしない。人が回答 (問い直しの前の自由記述を含む) の中で文書の path や索引行を逐語で示したら、その候補が採用されたときに path に上の判定を当て、当たれば承認した反映 diff 案に含め、当たらなければ含めずに no-placement としてレポートと報告に残す。選択肢の外の回答は、見送ると答えたものを見送りとし、提示の打ち切りを告げるものを下の打ち切りとして扱い、それ以外の自由記述は逐語をレポートに残して同じ問を選択肢から選ぶ形でもう一度示す (問い直し) — 自由記述を placement へ読み替えると、placement の裁定が LLM へ移る。問い直しにも選択肢か見送りで答えが出なければ `undecided` とする。

**提示順は、覆した件を含む候補を先、含まない候補を後にし、それぞれの中で出現回数の降順** (覆した件は、agent の推奨と人の判断がずれた件)。同数なら `steering_pattern: correct` を含む束を先に出し (訂正はずれが露出した瞬間で、規範圧が最も高い出方)、それでも同点なら最終出現が新しい順。slice の `rank` (文字数降順) は**読み順**であって提示順ではない — 長さは規範圧の強さを表さないが、再出現は表す。

**バッチ規約**: AskUserQuestion は 1 回あたり 4 問までなので、候補は **4 件ずつ**提示し、全候補を問い終えるまで繰り返す — 候補の多さを理由に本 skill が打ち切ると、問わなかった候補の採否を LLM が決めたことになる。人が提示を打ち切ったら、答えの出ていない候補 (示して答えが無い候補と、まだ示していない候補) を `undecided` とし、件数と一覧をレポートに残して、採用された候補だけで手順 5 へ進む。

- 各問には手順 3-3 の再出現欄・証拠 anchor・前提・反映 diff 案 (`設計 doc の決定` の候補では起票の依頼文) を添える。原文引用のない候補を提示しない
- 出所が `推測` の候補は、採否と一緒に前提が合っているかを問う。人が直した前提があれば、それを手順 5 の反映に使う
- 採用された候補だけが手順 5 に進む。見送り・保留はレポートに残す
- **判定を LLM が代行しない**。mental models 層の候補と `設計 doc の決定` の候補は、「明らかに採用でしょう」と読めるものも必ず問う (3 段階モデルの設計規則)

### 5. 承認分の反映

採用された候補のみ、**cwd repo の**反映先ファイルへ書く。**人間承認を得ていない write はゼロ**で、書き終えたら diff を提示する。

変更の届け方はスコープの節のとおり。

**規範文を書く工程は `write-for-harness` に委ねる。** 本 skill の責務は観測・候補化・人間判定と反映先の指定までで、harness ファイルの文面規範を本 skill は持たない。invoke の前に `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` (呼び出し元向けの契約) を Read し、契約が定める事項は契約に従う。順序は次の 3 段で固定する:

1. **採用された候補ごとに `Skill(swat-skills:write-for-harness)` を invoke する。** invoke の直前に 5-2 の控えを取る。候補の反映先 (新規 `.claude/rules/<topic>.md` を含む) を契約の args の形で渡し、5-1 の制約を添える。新規 rules の候補では、作成先 `.claude/rules/<topic>.md` と `paths:` の glob を、承認した反映 diff 案に逐語で載っているものから契約の「渡す args」のとおりに渡す。どちらかが載っていなければ、契約のとおり invoke せずに no-placement とし、欠けたもの (作成先 / glob) を手順 6 のレポートと報告に残す。索引行が指す文書の候補は、文書の path を 1 回 (索引行から Read される本文なので、既存でも新規でも component `claude-md` を同じ turn の文面で宣言する。新規なら `新規: claude-md <目的>` と作成先 path も宣言する。宣言は 5-2 の許可 path を変えない)、`CLAUDE.md` を args に索引行を足す 1 回の、file ごとに invoke する。承認した反映 diff 案に文書の path か索引行が逐語で載っていなければ、契約のとおり invoke せずに no-placement とし、欠けたもの (path / 索引行) を手順 6 のレポートと報告に残す
2. **invoke から戻るたびに、変更された path を 5-2 で照合する**
3. **全候補の反映を終えるか 5-2 で止めたら、ここまでに書いた diff を提示する。** 続けて別立てで、invoke ごとの委譲先の返答のうち契約の「返答を呼び出し元の報告へ運ぶ」節が載せさせるものを提示し、手順 6 のレポートにも残す

- **反映するのは手順 4 で人間が placement を選んだ候補だけ。** issue 起票の提案で止めた候補はレポートに placement の候補と含意を残すところで止める (「近いから CLAUDE.md に入れておく」は規範の所在を歪める)
- `設計 doc の決定` の候補で「起票する」と答えたものは反映せず (`write-for-harness` に渡さない)、cwd repo の issue の規範に従って、3-6 の依頼文で 1 件ずつ起票する。issue 置き場は 2-4 と同じ `placement.md` の解決順で決め、コマンドに `-R` で明示する。起票が終わらなければ承認済み・未反映とし、止まった操作 (起票) と tracker が返した文の逐語 (文が無ければ「文を返さずに終わった」) をレポートと報告に残す。承認済み・未反映は起票済みに数えない
- 採否の説明が要るときは手順 6 のレポート summary 表を使う (再出現回数と証拠 anchor はそこに揃っている)
- 契約の「反映を終えられなかったとき」の承認済み・未反映に当たった候補は、同節が載せさせるものと一緒にレポートと報告に残す (承認が黙って消えないようにする)

#### 5-1. invoke 時に文面で添える制約

`write-for-harness` は棚卸し側の制約を知らないので、invoke のたびに渡す:

- **反映先ファイルには規範文だけを書き、証拠 anchor (session_id / timestamp / repo) は書かない。** anchor は手順 6 のレポートに置く — transcript は消えるため、session ID を証拠に据えると規範が単独で完結しなくなる
- **原文から読み取れる範囲で書く。** 手順 3-3 の「原文の意味を拡張しない」は反映時にも効き続ける。補足が要るなら `推測:` を付ける。手順 4 で人が確かめた前提は、確かめた文面のとおりに使う

#### 5-2. 委譲後の変更 path の照合

invoke ごとに、契約の「委譲後の変更 path の照合」節の手順で照合する。この skill での値は次のとおり:

- **許可 path**: args が既存 file の path ならその 1 本 (契約に従って rules か文書の索引行を足す invoke の `CLAUDE.md` を含む)、`新規: rules` か `新規: claude-md` で起こす候補なら手順 5 の 1 で渡した作成先の 1 本だけ
- **止めたときの記録先**: 契約が残させるものを、手順 6 のレポートと報告に残す

### 6. Markdown レポート組み立て

`/tmp/inventory-project-values/report-<timestamp>.md` に mart / slice と並置で書く。以下の**固定 schema**:

1. **ヘッダ**: 観測時刻 / 観測窓 / mart の総 prompt 数 / slice の `min_chars` / `repo_scope` と対象 repo / 候補件数 / 観測の劣化 (手順 1 の mart と手順 2 の slice の `degradation` の劣化の件数のうち 0 でないものを、どちらの呼び出しの値かを添えて書く。2-4 の CL の件の観測が劣化したら、その旨と理由の逐語も書く。手順 1・2 の劣化の件数がすべて 0 で、かつ CL の件の観測が取れたときだけ「劣化なし」と明記) / 手順 1・2 の `absent_optional_paths` の値 (呼び出しごと) / CL の件の観測 (2-4 の CL 置き場 (宣言でなく既定で決めたときはその旨)・tracker、2 つの窓それぞれの期間・CL の本数・件の数・CL 1 本あたりの件の数、`meta.unread_subsections` と `meta.missing_merged_at` があればその一覧、3-6 で人の答えを読めずに材料から外した件の数。劣化したら件の数を「取れず」)
2. **除外の明示**: slice の `meta.excluded` (`below_min_chars` / `other_repo` / `boilerplate`) と `meta.band_histogram` を転記し、「短文帯 N 件・他 repo N 件・定型 N 件を意図的に対象外にした」ことを明記する。`meta.truncated_by_limit` が非 0 ならその件数も出す
3. **定型一覧**: section `boilerplate_form` を件数付きで転記し、拾い戻した候補があればどれかを書く (拾い戻しゼロならその旨を書く。読んだことが復元できる形にする)
4. **候補 section** (placement 別): 候補ごとに 再出現 (回数 / 期間 / repo 数) / 発話型 / 証拠 anchor / 原文引用 / 前提と出所 (`表明` / `推測`。人が直したら直した後の文面も) / 反映 diff 案 / AskUserQuestion の結果 (採用 / 見送り / `undecided (保留)` / `undecided`。保留は `placement が決まらない` の候補を人間が issue 起票の提案で止めたもので、承認も却下も出ていないので `undecided` に当たる。自由記述の回答はその逐語も書く)。承認済み・未反映と no-placement の候補には、手順 5 がレポートに残すとしたものを書く。`設計 doc の決定` の候補は別の section に置き、起票の依頼文と結果 (起票済みなら issue / 承認済み・未反映 / 見送り) を書く。write-for-harness に渡した候補には「write-for-harness の報告」の行を足し、契約の「返答を呼び出し元の報告へ運ぶ」節が載せさせるものを逐語で書く
5. **informational**: structures 層の候補 (3-4。既存の規範の行と再出現を添える) と、次の 3 種の slice record を、それぞれ理由付きで載せる + 読了 provenance — 4 発話型のどれにも当てはまらず候補にしなかったもの / 貼り付け境界で規範を復元できなかったもの / 読了予算で足切りしたもの
6. **summary 表**: 番号 × 出現回数 × placement × 発話型 × 判定結果 × 反映先ファイル。「3 と 7 だけ採用」と言える形。採用した候補の判定結果列には、手順 5 の結果 (反映済み / 起票済み / 承認済み・未反映 / no-placement) を書く。保留の候補は `undecided (保留)`、打ち切りか問い直しで答えの出なかった候補は `undecided` と書き、どちらかがあれば表の下に `undecided (保留)` と `undecided` を合わせた件数と番号の一覧を 1 行書く

冒頭に**束ね漏れ許容の前提** (3-2) を 1 行入れる。「網羅した一覧」と誤読させない。

**観測由来の事実と LLM 推測の分離**: 証拠欄には slice の値と原文をそのまま転記する。解釈には `推測:` prefix を付けて 1 行に留める。

## 返却 (統合の棚卸しから開かれたとき)

`inventory-harness` の subagent として Read で開かれたときは、人に問わず、cwd repo の file を書き換えない。手順 1〜3 を進め、手順 6 のレポートは file に書かず (書き出しは `inventory-harness` が持つ)、同じ形で AskUserQuestion の結果の欄を空けたまま組み立て、手順 4・5 は行わずに、最終報告で次を返す。

- レポートの本文と、ヘッダの観測の劣化
- CL 1 本あたりの件の数: 観測窓と直前の窓の値 (2-4 の `meta.observed`・`meta.previous`)。取れなかったときは劣化の理由の逐語
- mental models 層の候補の一覧 (手順 4 の提示順)。1 件ごとに: レポートの番号 / 前提と出所 / 覆した件を含むか / 再出現の回数と証拠 anchor の件数 / 原文引用 (代表 1 件。200 字超は truncate) / 人に並べる選択肢 (手順 4 の並べ方) / 反映 (placement ごとの反映先 file。新しい rules は作成先と `paths:` の glob、索引行が指す文書は文書の path (component `claude-md`) と索引行を足す `CLAUDE.md`) / 添える制約 (5-1 の 2 項)
- `設計 doc の決定` の候補の一覧 (手順 4 の提示順)。1 件ごとに: 印 `設計 doc の決定` / レポートの番号 / 前提と出所 / 説明する件 (CL の参照と件の番号) / 覆した件を含むか / 起票の依頼文
- structures 層の候補と「規範あり・追加日不明」の候補の一覧。「反映しない」と付け、レポートの番号・前提・既存の規範の行・再出現を添える。人が直した前提の記録は `inventory-harness` の報告が持つ
- 手順 1・2 の観測が止まって終了したときは、止まった理由と案内を言い換えずに返す

## 参照

- 関連 skill: `inventory-claude-md` (別軸: CLAUDE.md / `.claude/rules/` の静的観測) / `inventory-permissions` (別軸: permission) / `inventory-skill-mcp` (別軸: skill / MCP 実績)
