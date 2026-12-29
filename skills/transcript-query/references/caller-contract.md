# 呼び出し口

transcript の観測を呼ぶ手順を書くときの約束。呼び出し元が持つのは次の 3 つだけで、内部の変更はこの 3 つに波及しない。

- **名前**: named query の名前
- **引数**: 入力元 (`--source`、既定は `claude`)・探索の起点 (`--lake`)・観測窓 (`--since` / `--until`)・問いが定める条件・出力 dir の名前 (`--consumer`)
- **返り値**: 成功時は成果物の path・行数・`degradation`・`absent_optional_paths` を返す。問いによっては `absent_counted_paths` と `meta` も返す。問いによっては、`--since` を渡すと `files_outside_window` も返す。止まったときの `stopped` と `next_action` には、理由に応じて `missing_paths`・`degradation`・`error_type`・`cause` が付く。`degradation` が付くときは、成功時と同じ条件で `files_outside_window` も付く。停止時は `transcripts`・`unreadable_dirs`・返答を取り出せなかった transcript の `path` が付くことがある。ad-hoc の問いは形式の照合で止まらず、`missing_paths` か `snapshot_not_checked` を返す

agent id が無い担当の完了済み報告は、同じ invoke の本文に従って `redact-reply` に原本を標準入力で渡す。`--consumer` を指定し、返った `path` の成果物を使う。観測の問いと違い lake は使わない。

named query・ad-hoc・`current-reads` は決定した探索先の絶対 path を `lake` で返す。該当 0 件や停止でも同じ欄を確認する。`path` は成果物の出力先。探索先が無いか開けない場合、または探索先のディレクトリが変わった場合は `lake_missing` または `lake_unreadable` で停止し、`next_action` に案内を返す。`read-mode` と `redact-reply` は `lake` を返さない。Claude Code の利用者設定の選択と `--lake` の優先順位は[本文の「入力元」](../SKILL.md#入力元)に従う。

`invocations` の分母に使う利用者の設定 file や設定ディレクトリ配下の `skills/` を読めない場合は `config_unreadable` で停止する。`permissions` でも利用者の `settings.json` や `plugins/installed_plugins.json` にアクセスできなければ同じ理由で停止する。`next_action` に読めない場所が入る。

現在のセッションで読む file を照合する手順では、[本文](../SKILL.md#現在のセッションでの読み取りの照合) の `read-mode` を読む前に使い、`current-reads` で照合する。入力元の選択と、証拠として扱う読み方は観測の呼び出し口が持つ。照合する file が決まっていれば絶対 path を `--path` で渡す。`runtime_unidentified` の `cause` が示す印の欠落・競合と、`incomplete_reads` が示す証拠不足は、理由を添えて未確認とする。対象セッションのディレクトリを読めない場合は `cause` の `unreadable_session_dirs` と件数 `unreadable_dirs` を返す。

手順からは `swat-skills:transcript-query` ([本文](../SKILL.md)) を開き、問いの名前と引数を渡す。本文の起動の形と[返り値の読み方](../SKILL.md#返り値の読み方)に従う。

同じ context で問いを繰り返すときは、最初に開いた本文の起動の形を再利用する。本文を開き直すのは、その本文を context で読めなくなったときだけにする。

手順の本文と `references/` には、問いの名前と返り値の列の名前を書く。script の path・view の名前・SQL・transcript の生の key 名は、書くと形式や view の組み替えのたびに全呼び出し元を直すことになるので、観測の skill の中に置く。

別の skill の script が問うときは、`scripts/transcript_query.py` を子 process で `--source <入力元> named <問いの名前> --consumer <呼び出し元> --param <条件>=<値>` の形で起こす。標準出力の JSON に `stopped` があれば答えは無い。無ければ、`path` の成果物の `rows` を読む。script が頼ってよいのは、この形と、上の 3 つだけにする。

出力 dir の名前は呼び出し元の skill の名前にする。別の呼び出し元の成果物と混ざらず、`/tmp/<consumer>/` が 0700 で作られる。

## 読み方の責務

- 観測は bucket (棚卸しの判定の区分) を確定しない。決定的ルール (機械で評価できる条件) の出力は候補・導出過程・未判定の条件 (`open_predicates`) までで、bucket を確定して採否を決めるのは呼び出し元の側
- 成果物の列の意味と読み方の注記は、成果物の `contract` key が持つ。手順はそこを参照し、読み方を本文へ書き直さない
- 道具の取得に失敗すると返り値の JSON が無いまま終わる。観測を使う分岐だけを止めて理由を報告へ載せ、観測を使わない分岐は続ける。transcript を自前で読む代わりは持たない — 読むと内部の形式に依存する
