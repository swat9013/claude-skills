# tracker の JSON 取得

取得するたびに、まず別の Bash 呼び出しで作業ツリーの外に `mktemp -d` で dir を作り、出力された絶対 path を控える。手順に既存の一時 dir があればその配下に作る。以下のコマンド例では `/tmp/tracker-fetch.a1B2c3` がその path。次の Bash 呼び出しの前に、例の置き場・番号・検索条件・保存先などを今回の値に置き換え、各引数と保存先を shell のリテラルとして書く。空白や記号を含む値は単一引用符で囲み、値に含まれる単一引用符は `'"'"'` でつなぐ。Bash の変数やコマンド置換は使わない。GraphQL の query の中の `$endCursor` などは単一引用符の中に残す。取得コマンドを 1 本ずつ Bash で実行し、標準出力は `>` で保存し、標準エラーは Bash の実行結果で読む。

終了コードが 0 のときだけ今回の file を読み、後続の判定に渡す。同じ Bash で後続を実行するなら `取得コマンド && 後続コマンド` でつなぐ。非ゼロなら標準エラーと終了コードを控え、その回の file も前回の file も判定に渡さない。再取得や停止の条件は呼び出し元の手順で決める。

## issue の取得

本 skill の dir の下の `scripts/issue-fetch.py command --tracker <gh|glab> --repo <issue 置き場> --output-dir <今回の取得用 dir> <N>...` が出す各コマンドをそのまま実行する。成功した file は `issue-<N>.json`。依存先も読むときは gh の生成に `--with-blocked-by` を付ける。

`--output-dir` と `--repo` に改行を含めると 1 行 1 件の出力を作れないため、生成に失敗する。

## CL の取得

- goal-drive の区分けは同 skill の `scripts/cl-state.py command --tracker <gh|glab> --repo <CL の repo> --output-dir <今回の取得用 dir> <N>...`。成功した file は `cl-<N>.json`。
- GitHub の自動削除設定は同 script の `command --auto-delete --repo <CL の repo> --output-dir <今回の取得用 dir>`。成功した file は `auto-delete.json`。
- review-stage の merge 判定は同 skill の `scripts/merge-check.py command --tracker <gh|glab> --number <N> --repo <CL の repo> --output <今回の取得用 dir 内の file>` が出すコマンドをそのまま実行する。呼び出し元で指定した file を使う。

## triage の一覧

```bash
gh issue list -R 'example/bugs' --state open --limit '1000' --json number,title,labels > '/tmp/tracker-fetch.a1B2c3/open-issues.json'
gh issue list -R 'example/bugs' --state open --label ready-for-human --limit '1000' --json number,comments > '/tmp/tracker-fetch.a1B2c3/norm-drafts.json'
```

## 本文と open CL

```bash
gh issue view '42' -R 'example/bugs' --json body --jq .body > '/tmp/tracker-fetch.a1B2c3/issue-body.txt'
gh issue view '42' -R 'example/bugs' --json closedByPullRequestsReferences > '/tmp/tracker-fetch.a1B2c3/closing-links.json'
gh pr view 'https://github.com/example/project/pull/42' --json url,state > '/tmp/tracker-fetch.a1B2c3/closing-cl.json'
gh pr list -R 'example/project' --state open --search '42 in:body' --limit '1000' --json number,body > '/tmp/tracker-fetch.a1B2c3/closing-keywords.json'
```

CL の URL ごとの照会は、その都度別の取得用 dir に置く。

## 軽微な不適合の集計

```bash
gh pr list -R 'example/project' --state merged --base 'main' --search 'merged:>=2026-10-01' --limit '1000' --json number,body,mergedAt,url > '/tmp/tracker-fetch.a1B2c3/merged-cls.json'
gh issue list -R 'example/bugs' --state closed --label 'wontfix' --search 'closed:>=2026-10-01' --limit '1000' --json number,title,closedAt,url > '/tmp/tracker-fetch.a1B2c3/wontfix-issues.json'
gh issue list -R 'example/bugs' --state all --search '"説明する軽微な不適合" in:body' --limit '1000' --json number,body > '/tmp/tracker-fetch.a1B2c3/explaining-issues.json'
```

## issue の再構成

```bash
gh issue list -R 'example/bugs' --state open --limit '1000' --json number,title,body,labels,comments > '/tmp/tracker-fetch.a1B2c3/open-issue-bodies.json'
gh issue view '42' -R 'example/bugs' --json comments > '/tmp/tracker-fetch.a1B2c3/issue-comments.json'
gh pr list -R 'example/project' --state open --limit '1000' --json number,title,body > '/tmp/tracker-fetch.a1B2c3/open-cls.json'
gh issue list -R 'example/bugs' --state closed --limit '1000' --json number,title,closedAt,stateReason,labels > '/tmp/tracker-fetch.a1B2c3/closed-issues.json'
gh api --hostname 'github.com' 'repos/example/bugs/issues/42/sub_issues' --paginate --jq '.[] | [.number, .state]' > '/tmp/tracker-fetch.a1B2c3/sub-issues.jsonl'
```

`--hostname` に issue 置き場の host、`repos/` に続けて host を除いた `owner/repo` を渡す。

## 古い gh の依存先

```bash
gh api --hostname 'github.com' 'repos/example/bugs/issues/42/dependencies/blocked_by' > '/tmp/tracker-fetch.a1B2c3/blocked-by.json'
gh api --hostname 'github.com' 'repos/example/bugs/issues/42' > '/tmp/tracker-fetch.a1B2c3/blocker-issue.json'
```

host と `owner/repo` は照会する issue の置き場から取る。database id を照会するときは依存先の置き場と番号を渡す。

## Spec 源の依存先

```bash
gh api --hostname 'github.com' 'repos/example/bugs/issues/42' > '/tmp/tracker-fetch.a1B2c3/referenced-issue.json'
gh pr view '42' -R 'example/project' --json state,baseRefName,mergedAt > '/tmp/tracker-fetch.a1B2c3/referenced-cl.json'
```

host と `owner/repo` は依存先の置き場から取る。PR の照会にも host 込みの置き場を渡す。

## 個別 CL の照会

```bash
gh pr view '42' -R 'example/project' --json comments > '/tmp/tracker-fetch.a1B2c3/cl-comments.json'
gh pr view '42' -R 'example/project' --json headRefOid > '/tmp/tracker-fetch.a1B2c3/cl-head.json'
gh pr view '42' -R 'example/project' --json state,baseRefName > '/tmp/tracker-fetch.a1B2c3/cl-metadata.json'
```

## issue の状態と label

```bash
gh issue view '42' -R 'example/bugs' --json labels > '/tmp/tracker-fetch.a1B2c3/issue-labels.json'
gh issue view '42' -R 'example/bugs' --json state,labels > '/tmp/tracker-fetch.a1B2c3/issue-state-labels.json'
```

## CI の照会

```bash
gh pr view '42' -R 'example/project' --json statusCheckRollup > '/tmp/tracker-fetch.a1B2c3/cl-checks.json'
gh run view '1234' -R 'example/project' --json workflowName > '/tmp/tracker-fetch.a1B2c3/run-workflow.json'
gh run list -R 'example/project' --workflow 'CI workflow' --status failure --json headBranch,displayTitle > '/tmp/tracker-fetch.a1B2c3/failed-runs.json'
```

`gh run view` に失敗した Actions run の ID、`--workflow` に取得した `workflowName` を渡す。check の結果は `statusCheckRollup` の各要素から読む。CheckRun は `conclusion`・`name`・`detailsUrl`、StatusContext は `state`・`context`・`targetUrl` を使う。取得の終了コードと check の成否は別に扱う。

## レビュー thread の照会

```bash
gh api graphql --hostname 'github.com' --paginate --slurp \
  -f owner='example' -f repo='project' -F number='42' \
  -f query='query($owner: String!, $repo: String!, $number: Int!, $endCursor: String) {
    repository(owner: $owner, name: $repo) {
      pullRequest(number: $number) {
        reviewThreads(first: 50, after: $endCursor) {
          pageInfo { hasNextPage endCursor }
          nodes { id isResolved isOutdated path line originalLine }
        }
      }
    }
  }' > '/tmp/tracker-fetch.a1B2c3/review-threads.json'
```

ここで `$endCursor` が送るのは `reviewThreads` のページ。成功時は JSON 配列の各ページの `data.repository.pullRequest.reviewThreads.nodes` から未解決 thread を選ぶ。

対象 thread ごとに新しい取得用 dir を作り、`id` を `-f threadId=` に渡してコメントを先頭から全件取得する。この照会の `$endCursor` は対象 thread の `comments` のページを送る。

```bash
gh api graphql --hostname 'github.com' --paginate --slurp \
  -f threadId='PRRT_example' \
  -f query='query($threadId: ID!, $endCursor: String) {
    node(id: $threadId) {
      ... on PullRequestReviewThread {
        id
        comments(first: 100, after: $endCursor) {
          totalCount
          pageInfo { hasNextPage endCursor }
          nodes { id body authorAssociation }
        }
      }
    }
  }' > '/tmp/tracker-fetch.thread1/thread-comment-pages.json'
```

取得が exit 0 のときだけ、同じ thread ID と同じ取得用 dir を指定して次を実行する。ページ順の連結は、応答がすべて指定の thread に属し、最終ページまで届き、コメント ID に重複がなく、各ページの総数と連結後の件数が一致する場合に限る。

```bash
jq -e --arg thread_id 'PRRT_example' '
  if length == 0 or any(.[]; (.errors // []) != [] or .data.node.id != $thread_id)
  then error("missing or unexpected review thread")
  else
    map(.data.node.comments) as $pages
    | [$pages[].nodes[]] as $comments
    | ($comments | length) as $count
    | if ($pages[-1].pageInfo.hasNextPage == false)
         and all($pages[:-1][]; .pageInfo.hasNextPage == true)
         and all($pages[]; .totalCount == $count)
         and all($comments[]; (.id | type) == "string")
         and ([$comments[].id] | unique | length) == $count
      then $comments
      else error("incomplete or duplicate review comments")
      end
  end
' '/tmp/tracker-fetch.thread1/thread-comment-pages.json' > '/tmp/tracker-fetch.thread1/thread-comments.json'
```

両方が成功したときだけ `thread-comments.json` を使う。どちらかが失敗したらコマンド・終了コード・標準エラーを控え、その thread の対応を保留する。再取得では新しい dir でコメントを先頭から取り直す。

## release tag の照会

```bash
gh release view --repo gitleaks/gitleaks --json tagName > '/tmp/tracker-fetch.a1B2c3/gitleaks-release.json'
```
