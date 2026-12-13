# 軽微な不適合の残し方と集め方

**軽微な不適合**は、対象 repo の「follow-up issue の起票」節が issue にせず CL の説明文に残すとした欠陥。欠陥を伴わない改善は入れない — 束ねる軸になる「反した基準」を持たない。issue にも、issue の状態にも数えず、専用の label も付けない。

## 残す形

CL の説明文に見出し `## 軽微な不適合` の節を置き、1 件を 1 行で書く。

```markdown
## 軽微な不適合

- 基準: <反した基準の path と見出し> / 場所: <path か path:行> / 見たこと: <見たこと>
```

- 起票せず CL の説明文に残すとした欠陥 (軽微な不適合) は、説明文に見出し `## 軽微な不適合` の節を置き、1 件を 1 行 `- 基準: <反した基準の path と見出し> / 場所: <path か path:行> / 見たこと: <見たこと>` で書く。同じ不適合を前の CL が残していても書く。無ければ節ごと置かず、節の中にこの書式以外の行を置かず、欠陥を伴わない改善はこの節に書かない

同じ不適合を前の CL が残していても書くのは、重複が繰り返しの証拠だから。節は見出しから次の同レベル以上の見出しの直前までで、集める側は、その中の書式に合わない行を数えずに崩れた行として別に出す。崩れた行は、書式に合わない箇条の行と、箇条でない行 (導入文・箇条の間の段落・折り返し・`---`・HTML コメントなど) で、ほかの箇条は崩れた行に関わらず読む。ただし、最後の箇条の後に空行を挟んで続く段落 (attribution の trailer など) だけは節の外として読み、崩れた行に出さない。見出しの語が「軽微な不適合」で始まり、その直後が空白・括弧・記号なのに一致しない見出し (`## 軽微な不適合 (2 件)` など) も、見出しの行を崩れた行として出す。「軽微な不適合の集計の読み方を直す」のように語を含むだけの見出しは出さない。

## 上流の課題の issue で挙げる形

軽微な不適合を 2 件以上説明する原因から上流の課題の issue を作るときは、本文に見出し `## 説明する軽微な不適合` の節を置き、説明する軽微な不適合を、残した CL か issue の番号で 1 件 1 行に挙げる。CL は `<CL 置き場>#<N>` (GitLab の merge request は `<CL 置き場>!<N>`)、issue は `<issue 置き場>#<N>`。置き場の綴りは [placement](placement.md) の「置き場をまたぐ参照の書き方」に従う。素の `#<N>` は issue 置き場、素の `!<N>` は CL 置き場の番号として読む。

集める側は、この節に挙がった番号の軽微な不適合を除く。CL の番号を挙げると、その CL が節に残した行すべてを除く。上流の課題の issue が説明し済みの分を、同じ原因の候補として数え直さないため。

## 集める

窓は、CL の merge か issue の close から 8 週。取得は script の外で撃ち、出力を作業ツリーの外の file に受けて script に渡す (script の中の gh は sandbox の除外指定に当たらない)。置き場は [placement](placement.md) で決め、`-R` で明示する。`<始点>` は今日の 8 週前の日付 (`YYYY-MM-DD`)。

```bash
gh pr list -R <CL 置き場> --state merged --base <既定 branch> --search "merged:>=<始点>" --limit 1000 --json number,body,mergedAt,url
gh issue list -R <issue 置き場> --state closed --label wontfix --search "closed:>=<始点>" --limit 1000 --json number,title,closedAt,url
gh issue list -R <issue 置き場> --state all --search "\"説明する軽微な不適合\" in:body" --limit 1000 --json number,body
```

`wontfix` は対象 repo の `docs/agents/triage-labels.md` が持つ綴りで書く。GitLab は、対象 repo の `docs/agents/issue-tracker.md` の CLI 規約の取得コマンドで同じ 3 つを JSON に取る。script は要素の鍵で形を見分け、鍵の対応は [fetch-result-keys](fetch-result-keys.md) と同じ (merge request は `iid`・`description`・`merged_at`・`web_url`、issue は `iid`・`title`・`description`・`closed_at`・`web_url`)。

```bash
<この skill の dir>/scripts/minor-nonconformity.py collect --merged <file> --wontfix <file> --upstream <file> --issue-repo <issue 置き場> --cl-repo <CL 置き場> --limit 1000
```

終了コード 2 は、入力を判定に使えない。stderr の `引き直す: <理由>` に従って取得し直す。

## 出力の読み方

stdout は JSON 1 つ。

- `items`: 窓の中の CL の説明文の節の行。`criterion`・`location`・`observed` が行の 3 要素、`ref` が残した CL の番号
- `wontfix`: 窓の中で `wontfix` で閉じた issue。当てた基準と見たことは裁定のコメントにあるので、使う側がその issue を開いて読み、欠陥を起票しないとした裁定の issue だけを数える (欠陥を伴わない改善・重複として閉じた issue は数えない)
- `malformed`: 節の中で書式に合わない行 (箇条でない行を含む) と、一致しない見出しの行。使う側は数えに入れず、一覧として人に見せる
- `excluded`: 上流の課題の issue が挙げたので、`items` と `wontfix` から除いた番号

軽微な不適合は `items` の行と、上で数える `wontfix` の issue を 1 件ずつ数える。
