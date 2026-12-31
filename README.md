# claude-skills

Claude Code で使う skill 集。skill・guard hook・subagent を 1 つの plugin として配る。

## インストール

Claude Code のセッション内で 2 手順:

```
/plugin marketplace add swat9013/claude-skills
/plugin install swat-skills@swat9013
```

インストール後、`/` 補完に skill が並ぶ。

### Claude Code 以外の client

Agent Plugins 仕様の plugin の形にしてあるので、同仕様を読む client からも skill を読み込める。

Codex CLI:

```
codex plugin marketplace add swat9013/claude-skills
codex plugin add swat-skills@swat9013
```

Antigravity (agy):

```
agy plugin install https://github.com/swat9013/claude-skills
```

これらの client で使えるのは skill の読み込みと起動まで。hook と subagent は Claude Code 向けに書いてある。Codex CLI は plugin の hook を一覧に載せ、利用者が信頼するまで走らせない。信頼すると Claude Code 向けの guard が Codex の操作を誤って止めるので、信頼しない。skill の本文は Claude Code の道具の名前 (Agent tool での subagent の指名など) で書いてあるので、別の client で使うときは、その client の設定で読み替える。

## 同梱している skill

<!-- generated:skills -->
「起動」列の **コマンド** は `/swat-skills:<skill 名>` で呼び出せること、**自動** は Claude が場面に応じて自ら参照することを指す。

### steering

Claude Code 自身の設定 (CLAUDE.md / permission / skill / MCP) を実際の利用実績と突き合わせて棚卸しし、見直し候補を出す。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `write-for-harness` | コマンド / 自動 | CLAUDE.md / .claude/rules/ / SKILL.md 指示文 / hook 注入文 / agent 定義 (Inferential harness) を規範に照らして書き、検証 subagent と構造 reviewer の指摘まで反映する手順。 |
| `retro` | コマンド | 作業の経験から失敗と再利用できる成功を拾い、原因を分析・反証して、再発防止と持続的な学びを人が承認した方針の範囲で反映し、効果を次の機会で確かめる振り返り。 |

### knowledge

実装・レビュー・調査に着手する前に、判断基準と書き方の規約を引き当てる。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `agent-routing` | 自動 | 工程ごとの委譲の要否・担当・提供元・model・effort・起動方法を決める共通手順。 |
| `claude-config-reference` | 自動 | Claude Code の Computational harness (settings / permission / hook script) の仕様・レビュー観点と、仕様を一次情報で確かめるときの情報源の順を持つ参照知識。 |
| `dev-env-best-practices` | 自動 | 開発環境構築時に言語/FW 別のベストプラクティス reference と構築観点を引き出す。 |
| `joint-cognitive-system` | 自動 | 人・AI・書かれたものを 1 つの系 (joint cognitive system) と捉え、AI と人の特徴ごとの書き方と渡し方を定める。 |
| `design-doc-conventions` | 自動 | 設計意図を 1 枚で書く様式と予測の手順、設計を検査する script を持つ。 |
| `issue-tracker-operations` | 自動 | issue tracker への操作 (本文の書き換え・状態の label の付け替え・close / reopen・親子の関係の記録・依存先の記録・人が決めた内容の書き写し) の手順と、issue 置き場・CL 置き場の解決順と、issue 本文の要素と、tracker ごとの issue の取得結果の鍵の正本と、起票しないとした欠陥 (軽微な不適合) を CL の説明文に残す形と集め方。 |
| `opinion-material` | 自動 | 別の AI に相談する資料に含める判断材料、確かさの印、外へ出さない情報を決める。 |
| `worklist` | 自動 | 人に宛てた問い・依頼・知らせを、会話の画面が流れた後も人が見つけて答えられるよう、会話に加えて Plannotator Inbox に出し、人の答えと応えを受ける呼び出し口と、人に見せる本文の書き方。 |
| `principle-index` | コマンド / 自動 | 原則 leaf 全件の適用条件を 1 行ずつ並べた索引。 |
| `transcript-query` | コマンド / 自動 | 実行環境の transcript を読み取り専用で問い、出力先の path と件数と劣化の meta を返す観測の呼び出し口。 |
| `python-single-file-script` | 自動 | PEP 723 インラインメタデータ + uv run で単一ファイル Python スクリプトを新規作成・編集する場面に参照する。 |
| `shell-script` | 自動 | bash で .sh single-file script を新規作成・編集する場面に参照する。 |

### procedure

実装・レビュー・診断を、名指しで起動する番号付きの手順で進める。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `claude-config-review` | コマンド / 自動 | Claude Code の Computational harness (settings / permission / hook script) を component 別の subagent に分散してレビューする。 |
| `fitness-function-audit` | コマンド | 対象 repo を scan し、導入・改善すべきアーキテクチャ適応度関数 (fitness function) を HTML report で提案し、選んだ候補の閾値と運用を対話で確定する。 |
| `playbook-diagnosis` | コマンド | bug の診断を、原則の索引 Read から根本原因の記録・返却までの番号付き step で通す playbook。 |
| `playbook-implementation` | コマンド / 自動 | コード・設定・docs の変更で受け入れ条件が閉じる実装作業を、原則の索引 Read から PR を ready にするまでの番号付き step で通す. |
| `playbook-plan-verification` | コマンド | 計画・spec の検証を、原則の索引 Read から判定の差し戻しまでの番号付き step で通す playbook。 |
| `playbook-ci-fix` | コマンド | 既存 CL の CI 失敗修正を、原則の索引 Read から既存 branch への push までの番号付き step で通す playbook。 |
| `playbook-conflict-resolution` | コマンド | 既存 CL の merge conflict 解消を、原則の索引 Read から既存 branch への push までの番号付き step で通す playbook。 |
| `playbook-dev-ops-env-audit` | コマンド | 既にある repo の開発・運用環境を観点ごとに実物で点検し、不足を人の承認の後に issue へ落とす playbook。 |
| `playbook-research` | コマンド | 調査作業を、原則の索引 Read から成果物の受け渡しまでの番号付き step で通す playbook。 |
| `playbook-question` | コマンド | 返答で足りる問いに、作業中の repo へ書き込まずに、主張ごとの出典を付けて答える playbook。 |
| `playbook-review-response` | コマンド | 既存 CL の未解決 review thread への対応を、原則の索引 Read から push と thread の resolve までの番号付き step で通す playbook。 |
| `playbook-skill-creation` | コマンド | 新規 skill 作成を、skill 化の要否判定からレビュー工程の通過までの番号付き step で通す playbook。 |
| `playbook-test-optimization` | コマンド | テストスイートの軸ごとの診断を、原則の索引 Read から適用判断の返却までの番号付き step で通す playbook。 |
| `playbook-test-perf-tuning` | コマンド | テスト実行時間の短縮を、原則の索引 Read からレビュー工程の通過までの番号付き step で通す playbook。 |
| `create-verification-skill` | コマンド | Generate a project-local verification skill that drives your app the way a user does — any language, framework, or platform. |
| `maintain-verification-skill` | コマンド | Bring a project's verification skill and feature map back in line with the app after it changes. |
| `create-formal-verification-skill` | コマンド | Generate a project-local skill that formally verifies the code where a bug costs the most and tests reach the least, in any language, with whichever verification tool fits. |
| `maintain-formal-verification-skill` | コマンド | Bring a project's formal verification back in line with the code after the code changes. |
| `review-stage` | コマンド / 自動 | CL を出す前の差分を、差分の重さに応じた複数の観点で並列にレビューし、PR へ貼れる 1 枚で返す。 |
| `frontend-review` | コマンド / 自動 | 実装済みの HTML/CSS を デザインシステムの規範 (Refactoring UI tactics / WCAG AA / Rams・Nielsen heuristics) に照らして検査する。 |

### design

設計ドキュメント (システム関連図・ユースケース・画面設計) を対話で作る。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `ideal-state` | コマンド | 目的と制約から対象全体の理想を描き、現状との差と、その差を生む構造を示す。 |
| `ui-design` | コマンド / 自動 | UI の設計意図を対話で 1 枚にまとめ、実装に渡す仕様を決める。 |
| `sud-design` | コマンド / 自動 | ドメインの設計意図を対話で 1 枚にまとめ、挙動の予測で確かめる。 |
| `grill-with-docs` | コマンド / 自動 | 計画・設計を共有理解に至るまで問い詰め、決まった用語を用語集に、戻しにくい決定を ADR に、同じ種類の判断で再び使える決定を規範に、設計を変える決定を設計 doc に、issue の深掘りで決めた本文を issue に書き残す。 |
| `design-grilling` | コマンド / 自動 | 計画・設計を、人が変更を受け入れるときに判断する単位の設問だけで問い詰め、そこから導ける判断は agent が閉じて示し、決定を文書に書き残す。 |

### util

worktree 環境や並列セッションの起動など、作業の進め方そのものを補助する。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `setup` | コマンド | plugin 利用者の repo に swat-skills の初期セットアップ項目 (settings 適用を含む) の 充足を検査し、不足だけを理由付きで提案する doctor。 |
| `dialogue` | コマンド | 安易な解決に走らない・sycophancy 禁止の対話モード。 |
| `explainer` | コマンド | 会話の話題を、読み手の疑問に答える HTML にまとめて開く。 |
| `second-opinion-brief` | コマンド / 自動 | 会話の論点を、web 検索はできるが会話・repo・社内情報を参照できない外部 AI に相談するための、自己完結した markdown 資料 1 枚にまとめる。 |
| `usage-analysis` | コマンド / 自動 | Claude Code などの coding agent の週の利用枠を何が消費しているかを応答の記録と重い session のログから分析し、根拠つきの改善案を出して、承認された案を起票する。 |
| `task-router` | コマンド | 依頼を分類し、作業種別が当たる playbook か、設計の相談なら設計を詰める skill を 1 本選んで通す入口。 |
| `worktree-setup` | コマンド | 対象リポジトリに Claude Code の worktree 並列セッション環境 (settings の worktree キー / .worktreeinclude / 初期化 hook) をセットアップする。 |
| `isolated-env-setup` | コマンド | AI coding agent に作業させる隔離環境 (Docker Sandboxes の microVM。 |
| `issue-restructure` | コマンド | open issue を根本課題ごとのクラスタに束ねて課題型の issue へまとめ直す案を、人間の承認を通して tracker へ反映し、続けて backlog-triage の手順へ進む対話。 |
| `backlog-triage` | コマンド | 番号指定の 1 件以上、または backlog の open issue を triage に通し、AFK 境界の内側は反映して、外側の判定を人と決める。 |
| `issue-triage` | 自動 | 収集済みの情報で 1 件以上の issue を AFK 境界に照らし、issue ごとに判定か追加情報要求を返す。 |
| `ready-for-agent-review` | コマンド / 自動 | issue 本文と triage コメントを対象 repo の規範と照らし、規範違反の指定・本文の要素の未閉鎖・規範同士の衝突を反証済みの修正提案として issue ごとに返す (issue を N 件まとめて受け、tracker へは書き込まない). |
| `goal-drive` | コマンド | 人と合意した goal 契約に向けて複数の issue を実装役へ割り当て、判断待ちを会話と Plannotator Inbox で人に答えてもらい、受け入れ条件ごとの証拠をそろえて人の受け入れまで進める。 |

### third

この plugin の skill が呼ぶ、または一緒に使う前提の、外部 repo の skill の同梱版。別の plugin を入れなくても動く。license は上流ごとの LICENSE を skills/ に同梱している。

| skill | 起動 | 用途 |
| --- | --- | --- |
| `domain-modeling` | コマンド / 自動 | Build and sharpen a project's domain model. |
| `grilling` | コマンド / 自動 | Grill the user relentlessly about a plan, decision, or idea. |
| `pr` | コマンド / 自動 | Use when writing a PR body. |
| `handoff` | コマンド | Compact the current conversation into a handoff document for another agent to pick up. |
| `prototype` | コマンド / 自動 | Build a throwaway prototype to answer a design question. |
| `research` | コマンド / 自動 | Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. |
| `setup-matt-pocock-skills` | コマンド | Configure this repo for the engineering skills: set up its issue tracker, triage label vocabulary, and domain doc layout. |
| `to-tickets` | コマンド | Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring its blocking edges, published to the configured tracker (edges as text in one file per ticket locally, or native blocking links on a real tracker). |
| `wayfinder` | コマンド | Plan a huge chunk of work (more than one agent session can hold) as a shared map of decision tickets on your issue tracker, and resolve them one at a time until the way to the destination is clear. |
| `writing-for-agents` | コマンド / 自動 | Writing documents for agents. |
| `improve-codebase-architecture` | コマンド | Scan a codebase for deepening opportunities, present them as a visual HTML report, then grill through whichever one you pick. |
| `codebase-design` | コマンド / 自動 | Shared vocabulary for designing deep modules. |
| `statechart` | コマンド | Check a TLA+ model with TLC or a Lean 4 proof and draw it as Mermaid. |
<!-- /generated:skills -->

## 同梱している subagent

Agent tool 経由で skill やメインの Claude から委譲される、専用ツールだけを持つ agent。

<!-- generated:agents -->
| subagent | 用途 |
| --- | --- |
| `web-research` | WebSearch / WebFetch だけを持つ読み込み専用の Web 調査 subagent。 |
| `adversarial-verifier` | 差分が宣言する主張 (仕様・要件・docstring・既存の契約・暗黙の主張) を、主張ごとに先に定めたオラクルに照らして壊しにいき、破れた主張を欠陥として返す攻撃役の subagent。 |
| `design-judge` | 設計の相談で進行役から資料を受け取り、選択肢と前提の欠けを指摘してから、枝ごとに人に問うか閉じるかと、推奨か判断を返す。 |
| `ideal-drafter` | 設計の相談で進行役から対象・目的・使う人・制約を受け取り、対象全体の理想と現状との差を描いて返す読み取り専用 subagent。 |
| `refuter` | レビュー指摘・欠陥候補を 1 件受け取り、実コードの読解で反証が成立するかを判定する読み取り専用 subagent。 |
| `reviewer` | 対象を読み、指摘を返す読み取り専用 subagent。 |
| `harness-component-reviewer` | Claude Code harness の component 1 種 (skill / CLAUDE.md / rules / hook / settings / agent 定義など) の file を、呼び出し元が渡す reference に照らして読み、違反と改善余地を findings の JSON で返す読み取り専用 subagent。 |
| `harness-structure-reviewer` | Claude Code harness に書いた file の配置・統廃合・統治構造を、呼び出し元が渡す reference と harness 全体の一覧に照らして読み、構造提案を JSON で返す読み取り専用 subagent。 |
| `cl-author` | 並列 CL 実装の CL 計画の 1 行を受け、その行の CL を出し、レビューの出力を CL へ投稿するまでを受け持つ subagent。 |
| `cl-babysitter` | 並列 CL 実装で既に出た CL への用件をまとめて受け、CL に反映するまでを受け持つ subagent。 |
| `implementer` | 渡された担当範囲の変更を委ねる側の作業ツリーに書いて commit し、受け入れ条件ごとの判定と証拠を返す subagent。 |
| `transcript-auditor` | skill の実呼出 transcript 1 件を読み、渡された監査基準 checklist に照らした逸脱と、工程ごとの境界 (最初と最後の record の uuid) と手戻りを決まった形式で報告する subagent。 |
<!-- /generated:agents -->

## 同梱している hook

Bash / Write の危険操作を実行前に deny する PreToolUse guard 群 (`hooks/` に配置、登録は `hooks/hooks.json`)。deny 条件に当たらない入力はすべて素通しし、Claude Code 標準の permission フローに委ねる。**入力そのものを読めなかったときは素通しせず deny する** (fail-closed。下記の前提を参照)。

hook は install した環境でそのまま動くが、以下を前提にしている。

- guard は **原則 fail-closed** で、payload を読めない (JSON が不正) ときは判定不能として **deny 側に倒れる**。例外は `guard-worktree-escape.py` の 1 本だけ (素通しの損害が git で回復可能なため fail-open)
- **Python 3.9 以上の `python3` が PATH にあること**。hook の多くは python で書かれており、`#!/usr/bin/env python3` で起動する (macOS の Command Line Tools が入れる `/usr/bin/python3` で動く)。`python3` が無い環境では hook が起動に失敗し、Claude Code はその失敗を判断なしとして扱うので、**その guard は効かないまま tool が実行される**
- **guard の方針は作者の運用に合わせて固定されている**。例: `git push --force` (`--force-with-lease` を除く) を deny、`git reset --hard` を deny。合わない場合は該当 script を編集する
- **protected branch の防御は hook では持たない**。main/master への直接 push の禁止は GitHub / GitLab の branch protection 側で設定する前提 (hook はローカルにしか効かないため)
- **plugin は WebFetch の外向き通信を判定しない**。auto mode では、`permissions` の allow / ask / deny に当たらない WebFetch は classifier の判定に回る (2026-11-04 に Claude Code v2.1.318 の headless 実行で、classifier の拒否を 1 回確認した)。classifier は secret を載せた URL を通すこともある。Manual (`default`) mode では、対話 session なら未許可のドメインに prompt が出て人が決め、headless なら拒否される。`bypassPermissions` のように classifier が走らない mode や、広い `WebFetch(domain:...)` allow を置いた環境では判定する層が無い
- **`guard-worktree-escape.py` は `~/.claude/state/worktree-guard/` に session ごとの作業 root を書く** (7 日で自動削除)。書けない環境では guard が無効化されるだけで、tool 実行は妨げない

## 更新

```
/plugin marketplace update swat9013
/plugin update swat-skills@swat9013
```

バージョンは commit を固定しない。marketplace を更新すれば最新の内容が入る。更新の適用には Claude Code の再起動が要る。

## ライセンス

MIT ([LICENSE](LICENSE))

「同梱している skill」の third の表に載る skill はそれぞれの上流 repo のもので、上流の license に従う。上流ごとの LICENSE を `skills/LICENSE.<owner>-<repo>` として同梱している。

[`skills/principle-index/`](skills/principle-index/) の原則 leaf のうち上流の文書を翻案したものは、上流の MIT license に従う。許諾文を [`LICENSE.cursor-plugins-pstack`](skills/principle-index/LICENSE.cursor-plugins-pstack) として同梱している。

`create-verification-skill` / `maintain-verification-skill` / `create-formal-verification-skill` / `maintain-formal-verification-skill` は上流の skill を改変したもので、上流の MIT license に従う。許諾文を各 skill の dir に `LICENSE.cursor-plugins-pstack` として同梱している。
