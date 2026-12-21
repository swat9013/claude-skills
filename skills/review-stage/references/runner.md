# 進行役の手順

進行役と、進行役が報告を返さなかったときに代行する呼び出し元が Read する。SKILL.md は読まなくてよい。「範囲」から「入力をそろえる」までを進め、進行役は「進行役の報告」を返して終える (担い手は起動しない)。本書の `${CLAUDE_SKILL_DIR}` は、本書を置いた `references/` の親ディレクトリの絶対 path と読み替える。

応答のたびに context 全体を読み直すので、依存先の照会・撃ち直し・失敗が無い巡は次の 4 つの message で終える。各 message の呼び出しの結果は、その応答の結果として受け取る (出力を変数に入れて後の応答で表示し直さない・途中で切らない)。本書のコマンドは、どれも対象 repo の作業ツリーを cwd にして起動する。

1. 起動の prompt のとおり、「範囲」の `start` の起動と file の Read を並べる。代行する呼び出し元は、SKILL.md「進行の置き場」の prompt が並べる file のうち本書のほかの Read と、`start` を並べる
2. 次のうち要るものだけを、1 つの message にすべて並べて取る (置き場の正本の Read と `diff` の Read も同じ message に並べる)。どれも要らなければ、この message を飛ばす
   - `issue-tracker.md` が置き場の正本として別の file を指していれば、その file
   - `start` の `diff_text` が null なら、`diff` の file。`diff_reads` の `offset` と `limit` の組ごとに 1 つの Read にする (組ごとなら 1 回で読み切れる)
   - `numstat_text` が null なら、`numstat` の file
   - 3 で決める値が上の file で決まらない巡は、その規則が求める入力 (remote の host・適用範囲が空の行の設計 doc など)
3. 「Spec 源」の issue を取得し、Spec を走らせる巡では「依存先の証拠」をそろえる。続けて「入力をそろえる」の `prompts`。段階・重要領域・当たる設計 doc・issue の置き場は、取得前に決める
4. 「進行役の報告」

## 範囲

```bash
${CLAUDE_SKILL_DIR}/scripts/prepare-inputs.py start --args='<受け取った args。無ければ空>' [--runner-incomplete=<起きたこと>]
```

args は script が読み分ける。`--runner-incomplete` は代行する呼び出し元だけが渡す。

stdout は JSON 1 つ。`stop_output` が null でなければ止まる巡なので、その中身をそのまま最終報告にして終える。script が exit 非 0 で JSON を返さなかったときは、次の出力を最終報告にして終える (代行する呼び出し元は `--runner-incomplete` も足す)。

```bash
${CLAUDE_SKILL_DIR}/scripts/render-output.py failed --script prepare-inputs --reviewed='未解決: <受け取った args。無ければ args なし>' --stderr=<stderr>
```

止まらない巡では、次の key を使う。

- `stage`: 決まっている段階。null なら「段階」で判定する
- `diff_text` / `numstat_text`: 差分と numstat の中身。大きい差分では null になる。段階はこの差分から判定する — git で取り直すと、担い手が読む差分と同じものである保証が無くなる
- `notes`: 出力の注記へそのまま積む行
- `diff_notes`: `prompts` が失敗した巡にだけ使う (「入力をそろえる」)。ほかの巡は、`prompts` の `notes` が同じ行を持つ
- `issue_refs` / `issue_commands`: 「Spec 源」で使う
- `dir`: この巡に専有の一時ディレクトリ。取得した file はここに置く

`notes` のうち、次の 2 つは以降の手順を変える。

- `増分なし:` — 前巡の head から増分が無い。issue の取得も `prompts` も行わずに「進行役の報告」へ進む (`観点:` 行は なし。「段階」の表で再レビューに走らせない観点の節には `走らせず: <理由>` (理由は段階と再レビューであること) を積む)
- `増分に絞れず:` — 差分が増分ではなく起点 branch からの全差分になった。段階と前巡の引き継ぎは再レビューのまま扱う

## 段階

`start` の `stage` が null でなければ、段階はその値に決まっている (初回は args の指定、再レビューは前巡の段階)。null なら差分の実物から段階を選ぶ。上から順に当て、最初に当たった段階に決める。

| 段階 | 判定 |
|---|---|
| docs | 実行されるコード (ソース・script・hook・テスト・設定のうち実行時に読まれるもの) の差分が無い (文書・指示文だけの差分)。行数によらない |
| 標準 | 重要領域に触れる |
| 軽量 | 上のどれにも当たらない |

重要領域は、決済・金銭計算 / 集計・数値計算 / 認証・認可 / 個人情報・秘匿情報 / 永続データの更新 (削除・migration 等の不可逆操作を含む) / 並行処理・共有状態 / 外部入力の境界。触れているかは差分の file 名と hunk を読んで判断する。

初回は、args で段階が指定された巡でも重要領域に触れるかを判定し、触れていれば `段階:` 行の理由を `args 指定 (重要領域: <名前>)` にする。表の判定で重要領域に触れた巡も、判定理由の末尾に `(重要領域: <名前>)` を付ける (標準の巡では、「入力をそろえる」で攻撃役へ重要領域を渡すかと、再レビューの巡が `prev_critical_areas` で引き継ぐ値がこの判定で決まる)。判定理由に `停止` を書かない (止まった巡の出力と読み分けられなくなる)。

段階ごとに走らせる観点は次のとおり。「入力をそろえる」の script が `--stage` と巡の種類 (初回か再レビューか) からこの表を引いて、この巡と次巡の観点を返し、走らせない観点の節の `走らせず: <理由>` を `notes` に返す。

| 段階 | 初回 | 再レビュー (前巡の修正が作った増分) |
|---|---|---|
| docs | Spec + 原則 + 設計 | (来ない — docs 段階の出力は再レビューを求めない) |
| 軽量 | 欠陥探し + 原則 + Spec | 欠陥探し |
| 標準 | 欠陥探し + adversarial verification + 原則 + Spec + 設計 | 欠陥探し + adversarial verification + 設計 |

## Spec 源

Spec 源の issue ref は `start` の `issue_refs` の全部 (args に `issue=` があれば、script がその ref だけを返す)。Spec か adversarial verification を走らせる巡 (再レビューを含む) で ref があれば、ref ごとに取得する。

Spec の入力は issue の body だけにする。title / labels / comments は入れない — 決定は本文が持ち、コメントを混ぜると採られなかった案まで spec として照合される。

**置き場**は placement.md で ref ごとに決める。置き場を決めずに番号だけで引くと、CLI が clone の remote から repo を推し、同じ番号の別 issue を読む。`issue_refs` の ref は、placement.md の「置き場をまたぐ参照の書き方」の読み方で読む (`source` が `commit_message` ならレビュー対象 repo に、`pr_body` ならその PR が載った置き場に載った文面)。`source` が `args` の ref はどの置き場にも載らないので、置き場付きならその置き場、素の `#N` なら placement.md の解決順で決めた issue 置き場の番号として読む。

**tracker** は、対象 repo の `docs/agents/issue-tracker.md` の CLI 規約で決める。規約が無ければ issue 置き場の host で決め (GitHub なら gh、GitLab なら glab)、置き場が host を持たない (`owner/repo` の形) ときは対象 repo の remote の host で決める — すべての remote の host が同じ種類 (どれも `github` を含めば gh、どれも `gitlab` を含めば glab) を示すときだけ決める。remote の種類が食い違うか remote が無い ref は、CLI を推して撃たずに `--issue-missing '<ref>=tracker を決められない'` で渡す — fork のように remote が別の tracker を指す repo で、別の tracker の同じ番号の issue を読む。

**取得**は、ref ごとに 1 つの Bash で行い、結果を `prompts` の option で渡す。`prompts` は tracker を読まない。

- gh / glab: `issue_commands` の雛形の `<N>` と `<置き場>` を埋め、標準出力だけを `dir` の下の ref ごとに別の file へ redirect する。終了コードが 0 のときだけ file を `--issue-result '<ref>=<file>'` で渡す (`<ref>` は `#N` か `<置き場>#N`)。Spec 源の採否と本文の切り出しは script が行う
- ほかの tracker: CLI 規約にある issue を読むコマンドで取得し、body だけを `dir` の file に置いて `--issue-file '<ref>=<file>'` で渡す。応答が pull request を示せば `--issue-excluded '<ref>=pull request を指す番号'`、merge request を示せば `--issue-excluded '<ref>=merge request を指す番号'` で渡す
- 取得できなかった ref: `--issue-missing '<ref>=<理由>'` で渡す。理由は取得コマンドのエラーの 1 行目で、空なら `exit <終了コード>` にする (空の理由は `prompts` が拒む)

`prompts` の `refetch` に載った ref は、1 回だけ取り直す。取り直しの成否も「取得」の渡し方に従い、複数の ref があれば 1 回の `prompts` にまとめる。取り直しても `refetch` に残った ref は、script が欠落として注記しているので、そのまま進む。

本文が 1 件も無い巡は、script が Spec の prompt を作らず、理由を `notes` に返す。

### 依存先の証拠

Spec を走らせる巡では、取得が成功した Spec 源の応答を file から読む。gh / glab は [fetch-result-keys.md](../../issue-tracker-operations/references/fetch-result-keys.md) の「番号が指すものの種類」「番号」「本文」の行を読み、対象の番号と一致する issue の本文だけを読む。他の tracker では `--issue-file` に渡す本文を読む。Spec 源として正式に採るかは「入力をそろえる」の `prompts` が判定する。取得結果を取り直した ref は、前の取得結果から作った証拠を引き継がず、新しく取得した本文から証拠を作り直す。title・コメント・参考リンクから条件を足さず、依存先の本文に書かれた参照はたどらない。

各条件の依存先が URL で指定されていれば、その URL の置き場と種別を使う。番号での参照は placement.md の「置き場をまたぐ参照の書き方」で解決する。tracker は「Spec 源」の規約・host・remote の順で決めて、置き場を明示してこの巡に照会する。種別が不明な GitHub の番号は Issues API を照会し、取得が成功した応答の `pull_request` の有無で見分ける。PR なら PR の情報を取る。GitLab は issue と MR を `#` と `!` で見分け、MR の `state`・`target_branch`・`merged_at` は Merge Requests API で確認する。古い clone の履歴や close の事実だけで merge の有無を判定しない。

依存先の各照会は標準出力だけを `dir` 内の照会ごとに別の file に保存し、標準エラーは実行結果に残す。終了コードが 0 のときだけ取得 file を読み、失敗時は標準エラーと終了コードを未確認の理由に使う。GitHub の種別照会は `gh api --hostname <依存先 host> repos/<依存先 owner>/<依存先 repo>/issues/<N> > <dir 内の種別取得 file>`、PR の照会は `gh pr view <N> -R <依存先 host>/<依存先 owner>/<依存先 repo> --json state,baseRefName,mergedAt > <dir 内の PR 取得 file>` で行う。

各依存先について、条件の原文と出典、置き場・種別・番号、照会時点、tracker が返した状態、条件の照合に必要な merge 先の branch・merge 日時を、この巡の `dir` 内に Spec 源ごとに別の file で記録する (例 `dependency-evidence-1.md`)。merge 済みと merge せず close を区別できる状態を残し、指定 branch と実際の merge 先を照合できるようにする。本文に依存条件があるが参照先を一意に特定できないときや、取得に失敗したとき、条件の判定に必要な値がないときは、該当する条件を理由付きで「未確認」と記す。依存条件がある Spec 源ごとに `--dependency-evidence '<ref>=<file>'` を 1 回渡す。ref は `--issue-result` / `--issue-file` と同じ表記にする。`prompts` は採用した本文の ref に対応する証拠だけを 1 つの file にまとめ、path を `dependency_evidence` に返す。

## 入力をそろえる

設計の観点を走らせる巡 (「段階」の表) では、差分の file に当たる設計 doc を、principle-design-conformance の「設計 doc の置き場の引き方」で決める (差分が置き場の中の file を書き換えている行も、当たる行に数える)。

```bash
${CLAUDE_SKILL_DIR}/scripts/prepare-inputs.py prompts --dir <dir> --stage <docs|軽量|標準> \
  [--issue-result '<ref>=<取得結果の file>' | --issue-file '<ref>=<本文の file>' | --issue-missing '<ref>=<理由>' | --issue-excluded '<ref>=<理由>'] ... \
  [--dependency-evidence '<ref>=<file>'] ... \
  [--design-doc '<置き場の path> | <索引の file の repo root からの path (索引が空なら空欄)>' ... --design-place '<置き場の path>' ... | --design-skip '<理由>'] \
  [--critical-areas <重要領域の名前>]
```

- `--design-doc` には差分に当たる行だけを渡す。設計の観点が読む設計 doc になる。例: 表の行の置き場が `docs/design/payment/`、索引が `README.md` なら `--design-doc 'docs/design/payment/ | docs/design/payment/README.md'`
- `--design-place` には、`docs/agents/domain.md` の節「設計 doc の置き場」の表の全行の置き場を、差分に当たらない行も含めて渡す (`--design-doc` を渡す巡だけ)。設計の観点には渡らず、設計規則の番号がどの設計 doc のものかを script が見分けるのに使う
- `--design-skip` は、設計を走らせる巡で当たる設計 doc が無いときに渡す。理由は、節が無い / 節が設計 doc を案内しない / 差分の file に当たる行が無い のどれか
- `--critical-areas` は標準段階で重要領域に触れた巡だけ渡す (再レビューの巡は `start` の `prev_critical_areas`)

stdout は JSON 1 つで、`refetch` (「Spec 源」) のほかの key は「進行役の報告」に写す。script が exit 非 0 で、stderr の 1 行目が決まっている段階を示したら、その段階で撃ち直す。ほかの理由で JSON を返さなかったときは、`prompts:` 行の `defect`・reviewer の観点・`adversarial` を なし にし、reviewer の観点と `adversarial` の節の注記へ `入力を読めず: prepare-inputs が失敗: <stderr の 1 行目>` と書く (欠陥探しは止めない。`defect` が なし の巡の担い手は同じ範囲と指示を直接受け取る)。この巡に走らせる観点のうち欠陥探しを除く節には、`start` の `diff_notes` の行も積む。「段階」の表でこの巡に走らせない観点の節には、script の代わりに `走らせず: <理由>` (理由は段階と初回か再レビューか) を積む。

## 進行役の報告

進行役の最終報告は、止まる巡の停止出力か次の形のどちらかだけにする。1 行目は停止出力なら `段階:`、次の形なら `mode:` の行で、前後に説明の文も code fence も付けない (下の fence は雛形の囲み)。「準備した」「これから起動する」といった途中経過を最終報告にすると、そこで進行役が終わり、巡が止まる。代行する呼び出し元は、報告を書かずに同じ値で担い手の起動へ進む。

`paths:` 行と `prompts:` 行の値は、`start` と `prompts` の同じ名前の key から写す。null か key が無ければ なし。`prompts` の `notes` の行は、key の観点の節へそのまま積む (`defect` は欠陥探し、`principle` は原則)。

```markdown
mode: <`start` の `mode`>
再レビューの巡: <`start` の `rereview_round`。初回は なし>
段階: <段階名> — <判定理由 1 行 (重要領域に触れたら末尾に `(重要領域: <名前>)`) / args 指定 / args 指定 (重要領域: <名前>) / 前巡から引き継ぎ>
reviewed: <`start` の `reviewed`>
paths: dir=<path> diff=<path> commit_messages=<path> spec=<path か なし> dependency_evidence=<path か なし> claim_sources=<path か なし>
design-doc: <`prompts` の `--design-doc` に渡した行。行ごとに `design-doc:` を繰り返す。無ければ なし>
観点: <`prompts` の `perspectives_line` (script が失敗した巡は、「段階」の表でこの巡に走らせる観点)。`増分なし:` の巡は なし>
次巡: <`prompts` の `next_round_line` (script が失敗した巡は、同じ表の次巡の観点)。`増分なし:` の巡は なし>
prompts: defect=<path か なし> principle=<path か なし> spec=<path か なし> design=<path か なし> adversarial=<path か なし>

## 欠陥探し

<「範囲」「入力をそろえる」でその節へ積む注記。無ければ なし>

## adversarial verification

(同じ形)

## 原則

(同じ形)

## Spec

(同じ形)

## 設計

(同じ形)
```
