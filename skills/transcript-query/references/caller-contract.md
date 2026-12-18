# 呼び出し口

transcript の観測を呼ぶ手順を書くときの約束。呼び出し元が持つのは次の 3 つだけで、内部の変更はこの 3 つに波及しない。

- **名前**: named query の名前
- **引数**: 入力元 (`--source`、既定は `claude`)・探索の起点 (`--lake`)・観測窓 (`--since` / `--until`)・問いが定める条件・出力 dir の名前 (`--consumer`)
- **返り値**: 成果物の path・行数・`degradation`・`absent_optional_paths`・問いが持つときの `absent_counted_paths` と `meta`、止まったときの `stopped`・`next_action`・`missing_paths`・`error_type`・`cause` と `cause` が添える `transcripts`・`unreadable_dirs`・返答を取り出せなかった transcript の `path`。ad-hoc の問いは止まらずに `missing_paths` か `snapshot_not_checked` を返す

agent id が無い担当の完了済み報告は、同じ invoke の本文に従って `redact-reply` に原本を標準入力で渡す。`--consumer` を指定し、返った `path` の成果物を使う。観測の問いと違い lake は使わない。

現在のセッションで読む file を照合する手順では、[本文](../SKILL.md#現在のセッションでの読み取りの照合) の `read-mode` を読む前に使い、`current-reads` で照合する。入力元の選択と、証拠として扱う読み方は観測の呼び出し口が持つ。照合する file が決まっていれば絶対 path を `--path` で渡す。`runtime_unidentified` の `cause` が示す印の欠落・競合と、`incomplete_reads` が示す証拠不足は、理由を添えて未確認とする。対象セッションのディレクトリを読めない場合は `cause` の `unreadable_session_dirs` と件数 `unreadable_dirs` を返す。

手順からは `swat-skills:transcript-query` ([本文](../SKILL.md)) を開き、問いの名前と引数を渡す。本文の起動の形と「返り値の読み方」に従う。

同じ context で問いを繰り返すときは、最初に開いた本文の起動の形を再利用する。本文を開き直すのは、その本文を context で読めなくなったときだけにする。

手順の本文と `references/` には、問いの名前と返り値の列の名前を書く。script の path・view の名前・SQL・transcript の生の key 名は、書くと形式や view の組み替えのたびに全呼び出し元を直すことになるので、観測の skill の中に置く。

出力 dir の名前は呼び出し元の skill の名前にする。別の呼び出し元の成果物と混ざらず、`/tmp/<consumer>/` が 0700 で作られる。

## 読み方の責務

- 観測は bucket (棚卸しの判定の区分) を確定しない。決定的ルール (機械で評価できる条件) の出力は候補・導出過程・未判定の条件 (`open_predicates`) までで、bucket を確定して採否を決めるのは呼び出し元の側
- 成果物の列の意味と読み方の注記は、成果物の `contract` key が持つ。手順はそこを参照し、読み方を本文へ書き直さない
- 道具の取得に失敗すると返り値の JSON が無いまま終わる。観測を使う分岐だけを止めて理由を報告へ載せ、観測を使わない分岐は続ける。transcript を自前で読む代わりは持たない — 読むと内部の形式に依存する
