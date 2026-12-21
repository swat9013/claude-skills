# close と reopen

issue を close / reopen する手順。理由のコメントの文面・付ける状態の label・止めたときの宛先は呼び出し元の手順が決め、本書は撃つ順だけを持つ。状態の label の定義と付け外しの綴りは `state-label.md` に従う。コマンドは対象 repo の `docs/agents/issue-tracker.md` の CLI 規約に従い、規約が無ければ GitHub (`gh`) の綴りの例を tracker の綴りへ読み替える。

## close

1. 理由やリンクのコメントを投稿するなら、閉じる前に `gh issue comment <N> -R <issue 置き場> --body-file <file>` で投稿する — 閉じた後に投稿が失敗すると、理由の無い closed issue が残る
2. `gh issue close <N> -R <issue 置き場>` で閉じる
3. [JSON 取得](json-fetch.md) の「issue の状態と label」に従い `issue-labels.json` を取得して、付いている状態の label を外す。取得に失敗したら、下の失敗時の手順に進む。`wontfix` で閉じるなら、`--add-label wontfix` と状態の label の `--remove-label` を 1 回の `gh issue edit <N> -R <issue 置き場>` にまとめる。閉じる前に外すと、間で止まったときに状態の無い open issue が残る。閉じた後なら、止まっても closed issue に古い label が残るだけで済む

`wontfix` を付ける edit が失敗したら、止めて呼び出し元の手順が決めた宛先へ渡す — `wontfix` の無い closed issue は、起票の前の重複探し (open の issue と `wontfix` の closed issue を探す) から漏れる。

## reopen

1. 付ける状態の label を決める (呼び出し元が決めていなければ `needs-triage`)。[JSON 取得](json-fetch.md) の「issue の状態と label」に従い `issue-labels.json` を取得する。取得に失敗したら、下の失敗時の手順に進む。`gh issue edit <N> -R <issue 置き場>` で状態の label を付ける。ほかの状態の label (close の途中で止まって残ったもの) や `wontfix` が付いていれば、同じ edit で外す — 残すと、開いた issue が状態を 2 つ持つ
2. `gh issue reopen <N> -R <issue 置き場>` で開く

この順にすると、間で止まっても closed issue に状態の label が残るだけで済む。開いてから付けると、間で止まったときに状態の無い open issue が残る。

## 失敗したとき

取得か操作が失敗したら、その issue の以降の変更操作を止める。[JSON 取得](json-fetch.md) の「issue の状態と label」に従い `issue-state-labels.json` を取り直し、現状と、まだ反映していない操作を、呼び出し元の手順が決めた宛先へ渡す。現状も取得できなければ、現状は不明とし、失敗したコマンド・終了コード・stderr を添える。
