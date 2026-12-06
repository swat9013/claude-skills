---
name: inventory-skill-mcp
disable-model-invocation: true
description: install 済みの skill / MCP を直近 30 日の transcript invocation と突合し、単位別 (skill / MCP tool / MCP server / plugin) の削除・見直し・保持候補を証拠付きで提示する棚卸し (判定は人間)。
---

# inventory-skill-mcp

install 済みの skill / MCP を **transcript の tool_use 実績**と突合し、単位別に削除候補 / 見直し候補 / 保持を LLM に**候補提示までさせて**、判定は人間の判断に残す棚卸し skill。

3 段階モデル (原則: **観測・集計は決定的に、判断は人間に、LLM は `open_predicates` の解釈と文章の具体化のみ**):

1. **決定的観測 + 決定的ルール**: named query `invocations` が分母列挙 + 抜粋 sampling + 提示分母 + token 経済を出し、機械判定可能な条件を評価して `rule_candidates` (`bucket_candidate` / `rule_fired` / `rule_inputs` / `open_predicates` / `near_misses`) を mart に書く。**観測は bucket を確定しない**
2. **LLM 具体化 (このメインコンテキスト)**: `open_predicates` に挙がった条件だけを判断して bucket を確定し、証拠 anchor 付き Markdown レポートを組み立てる。**採否は決めない**
3. **人間判定**: 削除/見直し/保持を選ぶのは常に人間。**高確度候補** (手順 3) はセッション内で AskUserQuestion 提案し、承認されたら同セッション内で適用に進む。**低確度候補**はレポート提示で止まる (承認と適用は本 skill の外で人間が行う)

無人 commit は行わない (本 skill が行う適用は必ず AskUserQuestion での人間承認を経る)。

汎用スキル制約: 参照するのは Claude Code 標準ファイルのみ (`~/.claude/projects/` / `~/.claude/plugins/installed_plugins.json` / 各 plugin の `.claude-plugin/plugin.json` / `~/.claude/skills/` / 現 repo `.claude/skills/` / `~/.claude.json` / 現 repo `.mcp.json`)。swat-skills 固有 hook 資産 (tool-signatures.jsonl 等) には触らない。

## 手順

### 1. 観測を呼ぶ (決定的)

`swat-skills:transcript-query` を Skill tool で invoke し、named query `invocations` を次の引数で呼ぶ。

- 観測窓: `--since` に 30 日前の時刻、`--until` に今の時刻を ISO 8601 で渡す
- `--consumer inventory-skill-mcp`
- 分母源 project を切り替えるときだけ `--param repo_root=<path>` を足す (省略時は呼び出しの cwd)
- 想定所要時間: 呼ぶたびに transcript 全体を読むので、分の単位でかかる

返り値は invoke した本文の「返り値の読み方」に従って読み、呼び直しても答えが無ければ理由を報告して終了する。窓に record が無くて止まったときは、既定の窓なら報告して終了し、手順 2 で狭めた窓ならその coverage を判定不能と併記して続ける。

返り値の `path` の成果物を Read する (**mart 本体は返らない**)。mart は `rows` の 1 行で、以下の節の名前はその行の列を指す。同じ本文が観測の劣化と定める件数 (手順 2〜4 で使う) と `absent_optional_paths` (手順 4 で使う)・`absent_counted_paths` (手順 3・4 で使う) は返り値に載るので控えておく。

mart の `meta.total_invocations` が 0 なら「観測不能」を報告して終了。

### 2. mart を読んで bucket を確定する (LLM)

mart の読み方の注記と **rule カタログ**は成果物の `contract` が正本 (schema と規則を本書に再記述しない)。

- `rule_candidates` が機械判定済みの候補。**`open_predicates` に挙がった条件だけを判断し**、満たすと判断したものだけ `bucket_candidate` を bucket として確定する。delete 系 bucket の根拠は `rule_fired` に置く — `sessions_presented == 0` の unit は「提示されていない」だけなので rule が発火せず `near_misses` に落ちる
- `near_misses` は「あと 1 条件」で外れた unit と落選理由。**閾値・分母・巻き込みの当否を疑う証拠はここにしか出ない** — レポートの informational に転記する
- `units` は invocation を 1 件以上持つ unit だけ。count 0 の unit は `denominators` と `rule_candidates` にしか現れない。count は呼び出しの累計で、session 内の複数回呼び出しもそのまま積んである
- outcome breakdown は参考値として読み、**bucket 判定は count と success / error の実数で行う**。user-reject の判定は best-effort で Claude Code の [#29499](https://github.com/anthropics/claude-code/issues/29499) の false positive を除ききれず、`unknown` は「観測できなかった」であって失敗ではない

**単位別 bucket vocabulary** (観測は候補ラベル `*-pending` までしか出さない。確定はここ):

| 単位 | bucket |
|---|---|
| skill | `delete-candidate` / `review-candidate` / `keep` / `insufficient-data` |
| MCP server | `disconnect-candidate` / `keep` / `insufficient-data` |
| MCP tool | informational のみ (個別 on/off は Claude Code に無い、server 判断の材料) |
| plugin | `uninstall-candidate` / `keep` / `insufficient-data` |

`review-candidate` の見直し方向 (広げる/狭める) はここでは決めない — SKILL.md 本文の診断は本 skill の観測範囲外。

**open_predicates の判断方法** (述語文そのものは contract の rule カタログが正本。ここは判断の**手順**だけ):

- `rename_or_removal_in_window`: rename / 削除の commit 日 (`git log --diff-filter=D`) と invocation の timestamp を突き合わせる。invocation が rename 前なら参照元の修正は不要 (ADR / plan / 変更履歴の旧名は記録であり書き換えない)
- `denominator_completeness`: **実行中セッションの available skill / MCP 一覧を思い出し**、mart の分母に無いが存在するものを `session-observed` タグ付きで report に載せる (claude.ai connectors / built-in skill が典型)。**判断ではなく転記**なので原則と矛盾しない。現 project 以外の `.claude/skills` / `.mcp.json` は観測が読まないので、他 project scoped の unit は `denominator-unknown` として報告し、棚卸しを project ごとに回してカバーする
- `removable_independently`: 第三者 plugin 同梱の skill は `/plugin` 操作でしか触れない。単体で外せるかを手順 4 の分岐表と突き合わせて判断する

**「推測:」prefix 分離の義務**: mart の証拠 (count / share / rank / 抜粋の user_prompt / tool_input / outcome) に紐づく記述には prefix を付けない。証拠に紐づかない一般論には `推測: ` prefix を付ける。証拠ゼロで根拠を書かない選択肢もある — 埋めるために推測で埋めない。

**channels 内訳と coverage の使い方** (思想系 skill の判定を歪めないための補正):

- 「session 開始で 1 度 load → 以降 session 全体で暗黙適用」型の skill (`principle-index` 等) は count 単独では実適用回数を過小評価する。`units[skill][].channels.command + .read > 0` の unit は「1 session 1 load 型」の可能性が高いと解釈する
- coverage を評価するときは `sessions[]` を絞り込む: コード編集の思想系なら `has_code_edit == true` を分母、その中で loaded_skills に対象 skill を含む session を分子とする。設計議論系なら `has_plan_mode == true` の session を分母とする
- **「編集前に呼んだか」を問うときは `first_skill_invoke_ts < first_code_edit_ts` の session だけを分子に取る** (session 中いつでも呼べば分子に入る coverage とは別の指標)。`first_skill_invoke_ts` は session 内の最初の skill invoke なので、`loaded_skills` が 2 件以上ある session では対象 skill 自身の順序が確定しない — その session は transcript-query の ad-hoc の問いで確かめるか、確定不能として分子から外したことを併記する
- **どの skill を「思想系」とするかは LLM 判断**。観測は語彙を持たない (skill 名の一覧を観測に持たせると新設 skill を取りこぼす)
- **coverage を出す前に「invoke を促す機構の稼働期間」と観測窓を突き合わせる**。機構 (SessionStart 注入 hook 等) の導入日 / 撤去日が観測窓の内側にあると、既定の 30 日窓は稼働前後を混ぜて coverage を歪める。導入日・撤去日は repo の `git log` で確認し、ずれていれば `--since` / `--until` を稼働期間に合わせて呼び直してから判定する。狭めた窓は母数が落ちるので、割合ではなく **分子/分母を n 付きで併記**する

**token 経済 (`usage`) の使い方**: `usage.by_skill` は「呼ばれているが重い skill」を count と独立に見るための軸。count が低くても `output_tokens` / `cache_creation_input_tokens` が突出する unit は `review-candidate` の根拠になる (削除ではなく**縮小**の候補)。`by_skill` が帰属 turn だけの下限である点は成果物の `contract.notes` が正本。

標準フロー外の追加検査が要るときは transcript-query の ad-hoc の問いへ進む (単発に留める)。

### 3. 高確度候補の抽出とセッション内提案

bucket 確定後、以下をすべて満たす unit だけを高確度候補として抽出する:

1. `rule_fired` に `unused_skill` / `unused_mcp_server` / `unused_plugin` のいずれかが入っている (機械判定可能な条件は観測が確認済み)
2. `open_predicates` の全条件を**決定的観測だけで**満たすと判断できた (`推測:` prefix を要しない)
3. 適用手順が手順 4 の単位別分岐表の 1 行だけで完結する。cwd の repo の skill の行に当たる unit は、AskUserQuestion より前に `git ls-files --error-unmatch <SKILL.md の path>` で追跡を確かめ、exit 非 0 なら高確度候補から外して、実 path を添えて手順 4 のレポートへ回す — 承認を得てから適用できないと分かると、人間に無駄な判断をさせる
4. 手順 1 で控えた観測の劣化の件数がすべて 0 で、`absent_counted_paths` が返り値にあって空 (0 件の unit を不使用の証拠に使えるのは、観測が劣化しておらず、数え方が読む path の形式を窓で確かめられたときだけ)

高確度候補は候補ごとに証拠 1-2 行 (`rule_inputs` の count / sessions_presented / 分母 source) + 適用手順 (手順 4 の単位別分岐表) を添えて **AskUserQuestion で選択肢を提示する** (例:「obsidian plugin は 30 日 0 invocation (skill 3/3 未使用・同梱 MCP も 0)。uninstall しますか?」。選択肢は「適用する / 見送る (レポート記載のみ) / 保留」相当)。答えが選択肢の外の自由記述なら、提示の打ち切りを告げる記述は下の打ち切りとして扱い、それ以外は記述を逐語で手順 4 の summary 表の結果に付記し、同じ問を選択肢から選ぶ形でもう一度示す (問い直し) — 自由記述を選択肢へ読み替えると、採否の裁定が LLM へ移る。問い直しにも選択肢で答えが出なければ `undecided` とする。

- **承認されたらそのまま同セッション内で適用に進む**。適用は単位別分岐に従う: cwd の repo が追跡している skill はその repo の運用に従って反映、それ以外の plugin の `/plugin` 操作・MCP config 編集・claude.ai connectors disconnect 等の人間側操作は具体的手順を提示して受け渡す
- 却下・保留された候補、および 4 条件を満たさない候補はすべて手順 4 のレポートへ回す。「保留」と答えた候補は、打ち切りの有無によらず `undecided (保留)` とする。「count 1 だしほぼ確実」のように基準を緩めたくなったものもレポート側に落とし、緩和は rule 実装か本 SKILL.md の改訂として行う
- 人が提示を打ち切ったら、答えの出ていない候補 (示して答えが無い候補と、まだ示していない候補) を `undecided` とし (対象は本手順で提示する高確度候補だけで、提示せずレポートへ回した候補は含めない)、承認された候補だけで適用へ進む — `undecided` は見送りと分けて手順 4 のレポートに件数と一覧を残す

### 4. Markdown レポート組み立て

`/tmp/inventory-skill-mcp/report-<timestamp>.md` に mart と並置で書く。以下の**固定 schema**:

1. **ヘッダ**: 観測窓 / 総 invocation 数 / distinct sessions / 判定可能性 (`sufficient_for_relative_judgment`) / 手順 1 で控えた観測の劣化の件数のうち 0 でないもの (あれば 0 件の unit を不使用の証拠に使わず、その unit を `insufficient-data` にする) / `absent_optional_paths` / `absent_counted_paths`。総 invocation が閾値未満のとき (新規 install / 長期休止後の初回等) は全 unit を `insufficient-data` としてヘッダで宣言し、informational 提示に留める (`relative_judgment_available` が外れて rule も発火しない)
2. **候補 section** (bucket 別に列挙):
    - 対象 (unit id) / 単位 (skill / MCP server / plugin)
    - count / share / rank / percentile
    - bucket (上表の語彙) と、`rule_fired` / `open_predicates` の判断結果
    - 証拠 max 3 件 (mart から転記。session_id + timestamp anchor 付き)。抜粋の `user_prompt` は空文字のことがある (tool_use が assistant turn 開始直後で、先行 user turn が meta tag のみ) — 空のまま転記し、中身が要るなら anchor から生 transcript を読む
    - 提案 (1-2 行、証拠に紐づく)
    - 適用手順 (単位別分岐、下表参照)
3. **informational**: MCP tool 表 (server 判断の材料)、`near_misses` (落選理由つき)、`open_predicates` を満たさないと判断した候補
4. **summary 表**: 番号 × bucket × 対象。「3 と 7 だけ採用」と言える形。**高確度候補 (手順 3) も本表に載せ**、セッション内提案の結果 (承認 / 見送り / `undecided (保留)` / `undecided`。`undecided (保留)` は「保留」と答えた候補、`undecided` は打ち切りか問い直しで答えの出なかった候補で、打ち切りでまだ示していなかった高確度候補を含む) を付記し (自由記述の回答があった候補はその逐語も付記する)、どちらかがあれば表の下に `undecided (保留)` と `undecided` を合わせた件数と番号の一覧を 1 行書く — レポートは監査証跡として単体で完結させる

schema を埋めた形の記入例が要るときは [references/report-example.md](references/report-example.md) を Read する (bucket 別 section / informational / summary 表の書き方)。

**適用手順の単位別分岐** (レポートに埋め込む):

| 対象 | 適用手順 |
|---|---|
| cwd の repo が version control で追跡している skill (plugin の skill か `.claude/skills/` かを問わない。**下の行より優先する**) | その repo の運用に従って反映 |
| cwd の repo の中にあり、その repo が追跡していない skill (**下の行より優先する**) | 本 skill は書き込まない。該当ディレクトリの実 path を示し、人間が直接削除する |
| 上の行に当たらない plugin の skill | `/plugin` 操作 (uninstall / disable) — 人間が該当 marketplace 設定で実施 |
| `~/.claude/skills/` の skill | 本 skill は書き込まない。該当ディレクトリの実 path を示し、人間が直接削除する |
| MCP server (ローカル config) | `~/.claude.json` の `mcpServers` 該当 entry を削除、または `.mcp.json` を編集 |
| claude.ai connectors | claude.ai 側の設定画面で disconnect — 人間が実施 |

## 返却 (統合の棚卸しから開かれたとき)

`inventory-harness` の subagent として Read で開かれたときは、人に問わず、repo の file・MCP の config・plugin の設定を書き換えない。次の段落のとおり手順 1 の呼出しの条件を決めてから手順 1・2 を進め、手順 3 は高確度候補の抽出と追跡の確認までで止め (AskUserQuestion と適用は行わない)、手順 4 のレポートは file に書かず (書き出しは `inventory-harness` が持つ)、同じ形でセッション内提案の結果を空けたまま組み立ててから、最終報告で下の項目を返す。

「観測窓の中で本文が変わった skill」は、手順 1 の呼出しの前に cwd の repo の履歴から決め、呼出しの条件に足す — 問いの側は履歴を読まないので、注入字数の合計と変更の後の呼出数はこの条件を渡したときだけ返る。

1. `git log --first-parent --diff-filter=AMR --since=<手順 1 の --since に渡す時刻> --format= --name-only -- ':/*SKILL.md'` の出力から重複を除き、今も在る file を並べる。file ごとに `git log --follow --first-parent --since=<同じ時刻> --format=%cI --name-status -- ':/<path>'` を取り、状態が `R100` (中身を変えずに移しただけ) の commit を除いた最も古い commit の時刻 (窓の中で最初に中身が変わった時刻) を取る。残る commit が無い file は外す。`--follow` は、窓の中で移した file の移す前の変更を追い、移した commit を追加と読ませない。`--first-parent` は、merge commit で入れる運用では branch の commit の時刻ではなく merge の時刻を取らせる。最初の変更から数えるので、変更の後の呼出数と、次に書く差分が同じ範囲を指す
   - 先に `mkdir -p /tmp/inventory-skill-mcp` を行い、`date +%Y%m%dT%H%M%S` で時刻を 1 回取る。file ごとに `git log -p --follow --first-parent --since=<同じ時刻> -- ':/<path>'` の出力を `/tmp/inventory-skill-mcp/diff-<SKILL.md の repo root 相対の path の / を _ にしたもの>-<取った時刻>.patch` に書く
2. skill の id は、`.claude/skills/<名前>/SKILL.md` なら `<名前>`、それ以外は SKILL.md のディレクトリ名にする。後者は、cwd の repo に `.claude-plugin/plugin.json` があれば、その `name` と `:` を前に付ける — mart の `units` の id と同じ形にしないと、変更の後の呼出数が数えられない
3. id から時刻への JSON object を、手順 1 の呼出しに `--param 'body_changed_at=<JSON>'` で足す。1 件も無ければ `{}` を渡す (渡さないと注入字数の合計も返らない)

返す項目:

- レポートの本文と、ヘッダの観測の劣化
- 高確度候補の一覧。1 件ごとに: レポートの番号 / 単位 / bucket / 対象 / 証拠の要旨 1 行 / 反映 (手順 4 の単位別分岐表の当たる行)
- 手順 3 の追跡の確認だけで外れた候補は「編集できない」と付け、実 path と反映 (手順 4 の単位別分岐表の当たる行) を添えて返す
- それ以外の高確度でない候補は「反映しない」と付け、レポートの番号・単位・bucket・対象・証拠の要旨 1 行を返す
- cwd の repo が追跡している skill の呼出数: `units` の skill のうち、SKILL.md を cwd の repo が追跡している (`git ls-files --error-unmatch <path>` が exit 0) ものを、skill 名・SKILL.md の絶対 path・count・本文の注入字数の合計 (`injected_chars`。`injected_chars_unmeasured` が 0 でなければその数を添える) の組で count の降順に並べる。mart の meta の `reinvocation_notice_unverified` が真なら、その読み方を contract の注記のまま、呼び直しの通知の注記として一覧に 1 回だけ添える。SKILL.md の path は mart の分母が持つものを使い、持たないか cwd の repo の外を指すときは、名前で cwd の repo の中を探す。名前で探すのは、plugin prefix が cwd の repo の `.claude-plugin/plugin.json` の `name` と一致する skill (prefix を除いた名前で探す) と、prefix の無い skill だけにする — ほかの plugin の同名の skill の呼出数を、cwd の skill のものに数えない
- 観測窓の中で本文が変わった skill: 上で決めた skill ごとに、skill 名・SKILL.md の絶対 path・変わった時刻・差分の file の path と、mart の `body_changes` の同じ id の行の変更の後の呼出数 (`count_after_change`) を組にして返す。上で 1 件も決まらなければ「窓の中の変更なし」と返す
- 手順 1 で終了したときは、理由を言い換えずに返す
