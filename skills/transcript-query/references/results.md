# 結果を確かめる

## 劣化の集計範囲

- `files_outside_window` があれば、更新時刻が `--since` より 1 秒を超えて前の `.jsonl` を探索から外している。値は lake 全体で外した通常の file 数。母集団外の file や読めない file も含む。外した file は劣化に数えず、その record は時刻の欠けたものも答えに入らない。時計のずれや古い更新時刻での復元で更新時刻が実際の書き込みより古ければ、窓内の record も外れうる。
- 劣化はその除外後に数える。`files_outside_window` が無ければ、期間で絞らない。ad-hoc は常に期間を問わない。`unreadable_dirs` も常に期間を問わない。
- named query は成果物と同じ母集団で数える。ad-hoc は SQL の絞り込みにかかわらず main と subagent 全体で数える。`unrecognized_nested_files` は母集団を問わない。
- Claude Code の `unread_records` は種類や本文の形を読めなかった記録の件数。ほかの入力元は返さない。
- `undecodable_files` は読めない行を含む file の数。その file の行番号は読めない行の分だけずれる。

## 形式の照合と meta

- `absent_optional_paths` は、親の record が窓に無くて照合できなかった path と、機能の使用時だけ現れる任意の path のうち窓に無かったもの。subagent の meta の path は窓を問わず全 meta で照らす。窓外の meta にあればここに並ばない。
- `absent_counted_paths` は、数え方を宣言した問いだけが返す。窓で形式を確かめられなかった path のうち、その数え方が読むものが並ぶ。
- ad-hoc の `snapshot_not_checked` は形式の照合を止めた種類。この場合は `missing_paths` の key 自体が無い。
- `meta` は行に載らない値。持つ問いだけが返し、成果物にも同じ値が入る。

## 設定と読み取りの停止理由

- `invocations` か `permissions` が `config_unreadable` で止まることがある。`next_action` に読めなかった利用者の設定 file やディレクトリが出る。
- `runtime_unidentified` の `cause` が `missing_marker` なら実行環境の印が無い。`conflicting_markers` なら複数の印が競合している。
- `incomplete_reads` は読み取りの証拠不足。`cause` が `unreadable_session_dirs` なら対象セッションの証拠が残りうるディレクトリを読めなかった。

## 最後の返答の照合

`last-reply` で扱う最後の返答は、subagent が返答を渡す tool の呼び出しの入力か、tool を呼ばない text。返す tool の入力の形が変われば `schema_mismatch` で止まる。

`agent_transcript_unavailable` は `cause` で分ける。

- `transcript_missing` は該当する transcript が無い。渡した id を確かめる。
- `transcript_ambiguous` は該当する transcript が `transcripts` 個ある。
- `transcript_unreadable` に `unreadable_dirs` が付けば、読めない dir の下にあるかを確かめられなかった。停止時のこの欄と `degradation` の同名の欄は別。付かなければ権限か symlink のため該当する transcript を読めない。

`reply_unfinished` は最後の message が返答の形でない。tool の結果待ちや、返答後に続きを頼まれた場合もある。`reply_empty` は返答の本文が空白だけ。再取得や再依頼は [停止後の判断](../SKILL.md#停止後の判断) に従う。

## 原本からの伏せ字

`redact-reply` は原本が空白だけか読めなければ停止する。成功時は `path` と `rows` (1) を返す。成果物は 1 行で、`reply` が本文、`contract.source` は `report-file`。
