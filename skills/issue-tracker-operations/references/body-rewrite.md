# issue 本文の書き換え

issue 本文を書き換え、旧本文を逐語で記録する手順。同じ issue を他の書き手 (別の triage セッション・無人の worker・人) が同時に触りうるので、書き戻す前と後に本文を確かめて競合を検知する。一時 file は作業ツリーの外に置く (置き場は呼び出し元が決め、決めていなければ `mktemp` で作る)。本書の手順の tracker 操作と file の比較は、1 コマンドずつ別の呼出で撃つ (1 コマンドに flag を併せるのは構わない) — `&&`・`;`・pipe でつないだコマンドは、書き込み先が作業ツリーの内側かを判定できない session に拒否され、拒否された呼出の分だけ確かめ直しが増える。コマンドは対象 repo の `docs/agents/issue-tracker.md` の CLI 規約に従い、規約が無ければ GitHub (`gh`) の綴りの例を tracker の綴りへ読み替える。`<issue 置き場>` と `<CL 置き場>` は `placement.md` で決める。

## 基準の保存

基準は、書き換え案の元にした取得の本文にする。呼び出し元が本文を先に保存していなければ、書き換え案を作る前に [JSON 取得](json-fetch.md) の「本文と open CL」の `issue-body.txt` を取得し、成功した file の本文を元に案を作る。取得できなければ案の作成を止める。呼び出し元が先に保存した本文 (複数の issue を 1 回で取得した JSON の file など) から書き換え案を作ったときは、その issue の本文を file に切り出す — context から書き起こすと逐語が崩れ、比較で偽の競合が出る。1 件の issue を gh / glab で取得した file なら、この skill の `scripts/issue-fetch.py body <file> --number <N> --out <file>` で切り出す。それ以外 (複数の issue を 1 回で取得した JSON など) は、`fetch-result-keys.md` の表で取得した形の本文の鍵を `jq -r` などのコマンドで切り出す。この file が書き戻す直前の比較の基準になる。別の取得で読んだ本文を書き換え案の元にしない — 二つの取得の間に入った他の書き手の編集を、比較で検知できなくなる。

同じ issue を続けて書き換えるときは、前回の書き戻しの読み直しで一致を確かめた本文 (前回書いた file) を次の基準にする。読み直しより後に他の書き手が入れば、次の比較で検知される。

## 書き換え案に残す行

元の本文に `発端:` で始まる行があれば、書き換え案にもその行をそのまま 1 行で本文の末尾に残し、`発端:` の行を 2 本にしない — この行は follow-up issue がどの作業から起票されたかを辿る記録で、`ready-for-agent` の判定には使わないので、消えてもどの検査も気づかない。書き換え案は検査と承認の前に組むので、この形も組むときに満たす。「書き戻し」の手順 1 に入る前に書き換え案がこの形かを確かめ、違えば tracker を何も変えずに止め、案を組み直すよう呼び出し元の手順が決めた宛先へ返す — 書き戻す側で行を足すと、検査か承認を通った文面と書く文面が食い違う。

## open CL の確かめ

書き戻しの手順 1 に入る前に、issue を閉じる open CL が無いことを確かめる。issue を閉じる CL とは、closing keyword か tracker の閉じる関連で、その issue を閉じると宣言した CL を指す。そうした CL が open の間に本文を書き換えると、実装中の CL が拠った仕様と本文が食い違い、CL を読む人もどちらが正か決められない。issue を参照するだけの CL (閉じると宣言せずに番号を書いた CL。本文が前提とする規範を足す CL など) は数えない — 数えると、その CL が merge を待つ間、本文を書き換えられない。

次のどちらかに当たる CL を、issue を閉じる open CL とする。gh では、本 skill (`issue-tracker-operations`) の dir の下の `scripts/open-cl.py` が、gh の出力を保存した file から本節の規則で判定する (gh は script の外で撃つ)。

- 閉じる関連で閉じると宣言した CL のうち、状態が open のもの。gh では、同書の「本文と open CL」の `closing-links.json` (この鍵を含む取得結果の file でもよい) の各 CL の URL について `closing-cl.json` を取得し、`open-cl.py closed-by <閉じる関連の file> --number <N> --views <受けた file>...` で open の CL を出す。GitLab では、CLI 規約に閉じる関連の引き方が無ければ `glab api --paginate projects/<issue 置き場の / を %2F にしたもの>/issues/<N>/closed_by` が返す、merge で issue を閉じる MR のうち `state` が `opened` のもの — 取得結果にこの関連の鍵が無い tracker (`fetch-result-keys.md` の表) では、gh の綴りの読み替えでは引けないので、別に引く
- 本文が closing keyword の直後にこの issue を書いた open の CL。gh では同書の「本文と open CL」の `closing-keywords.json` を取得し (`limit=1000`)、`open-cl.py body <受けた file> --issue <N> --issue-repo <issue 置き場> --cl-repo <CL 置き場> --limit 1000` で CL を出す (exit 2 で件数が `--limit` に届いたと出たら、上げて引き直す — 超えた分は黙って打ち切られる)。closing keyword は tracker の語 (GitHub なら `close`・`closes`・`closed`・`fix`・`fixes`・`fixed`・`resolve`・`resolves`・`resolved`。大文字小文字と直後の `:` は問わない) で、issue の書き方は `<owner>/<repo>#<N>` か issue の URL で、CL 置き場と issue 置き場が同じなら `#<N>` も含む (どれも番号の直後が数字でないもの)。gh 以外の tracker では、この規則で CL の本文を照らす。GitHub は既定 branch 以外へ向かう CL の closing keyword を閉じる関連として張らないので、積み重ねた CL はこちらでしか見つからない

当たる CL があるか、上の open CL の取得が失敗したとき (`open-cl.py` の exit 2 で、stderr の `引き直す:` の理由が件数でないものを、同じ取得で取り直してもまた返したときを含む) は、書き戻さずに止める (「停止の扱い」) — 引けないまま進むと、閉じる関連だけを張った open CL を見落とす。CLI 規約にも上の項にも閉じる関連の引き方が無い tracker では、CL の本文を探す項だけで確かめる。

## 書き戻し

本文で新しく引く規範がまだ無ければ、本文を書き戻す前に規範の file に書く。上の「open CL の確かめ」を通してから、次の順で書き戻す。

1. **外す label を先に外す。** 状態の label のうち、呼び出し元の手順か「書き換えた後の状態」が外すとしたものは、比較より先に `state-label.md` の付け替え方で外す (外す label が無い呼び出し元もある。保証を持たない状態の label (`needs-triage` など) を付けるなら同じ 1 回の操作で付ける)。`ready-for-agent` は、手順 5 の読み直しが済んでから付ける — この順にすると、手順 2 か 5 で止めたときに検査を通っていない本文へ `ready-for-agent` が付いたまま残らない
2. **比べる。** 書き戻す直前に 同書の「本文と open CL」の `issue-body.txt` を新しい取得用 dir に取得して比べる。本文を取得できなければ書き戻さずに止める。行末の CR と本文の末尾の改行・空行 (空白だけの行を含む) の差だけを一致とする — 取得のコマンドと tracker が本文の末尾の改行を増減する。gh / glab では本 skill の dir の下の `scripts/body-compare.py <基準の file> <保存した file>` で比べ、`一致` (exit 0) のときだけ進む。`競合` (exit 1) は他の書き手との競合なので書き戻さずに止め、exit 2 (file を読めない) は本文を保存し直して比べ直し、また exit 2 なら書き戻さずに止める。ほかの tracker では script を通さずに同じ規則で 2 つの file を比べ、一致のときだけ進む
3. **書き戻す。** 書き換え後の本文を file に書き、`gh issue edit <N> -R <issue 置き場> --body-file <file>` で書き戻す (題名も変えるなら同じコマンドに `--title <題名>` を足す)
4. **旧本文を記録する。** 次の形のコメントを file に書き、`gh issue comment <N> -R <issue 置き場> --body-file <file>` で投稿する。旧本文は基準の file から写す — context から書き起こすと逐語が崩れる。投稿が失敗したら、基準の file の path を添えて人へ報告し (宛先は呼び出し元の手順が決める)、手順 5 へ進む。親子の関係の記録で親の本文に子の行を足すだけのときは、この手順を飛ばす — 旧本文は書き換えた本文の中に残る

   ```
   旧本文の記録 (現行の仕様ではない)

   <書き換えた理由>

   <details><summary>旧本文</summary>

   <基準の file の中身を逐語で>

   </details>
   ```

5. **読み直す。** 本文をもう一度保存し、手順 3 で書いた file と手順 2 と同じ比べ方で比べる。一致でなければ、書き戻しの後に他の書き手が入ったので、以降の操作を止める

## 書き換えた後の状態

呼び出し元が行き先の label を決めるとき、本文が引く規範が既定 branch に無ければ `ready-for-agent` を付けない。規範を足す open issue が前提なら、依存先に記録して `needs-triage` にする。規範を足す open CL だけを待つなら `ready-for-human` にする。その CL が未 merge で閉じたら、次の triage の裁定前に届かなかった規範への参照を外す。

呼び出し元が行き先の label を決めずに本文を書き換えるときは、次で決める。付け替えは「書き戻し」の手順 1 で 1 回にまとめる。親子の関係の記録で親の本文に子の行を足すだけのときは、本節を当てない。

- **付ける label**: 本文が引く対象 repo の規範と設計 doc が、`git fetch` 後の `origin/<既定 branch>` にすべてあれば `needs-triage`、1 つでも無ければ `ready-for-human`。有無は `git show` で見て、cwd の HEAD は動かさない。`ready-for-agent` は付けない
- **外す label**: 付いている状態の label のうち、付ける label 以外のすべて
- `tracking-issue` に当たる label の付いた issue は本文だけを書き換え、状態の label は変えない — 親は直接実装されない
- **`ready-for-human` のコメント**: 手順 5 の後に投稿する。merge を待つ CL の URL と、人が次に行う手順の checklist で書き、最後の行を「merge したら `ready-for-human` を外して `needs-triage` を付ける」にする (label は対象 repo の綴りで書く) — 待つ相手が書かれていないと、人が triage へ戻す時機を読み取れない。CL がまだ無ければ、呼び出し元の手順が決めた宛先へ問う

## 停止の扱い

「open CL の確かめ」か「書き換え案に残す行」の確かめで止めたら、まだ tracker を何も変えていないので、label もそのまま残す。止めた原因 (当たった CL の番号か、失敗した閉じる関連のコマンドとその出力か、`発端:` の行の食い違い) と、まだ反映していない操作 (書き換え案と基準の file の path を含む) を、呼び出し元の手順が決めた宛先へ渡す。

手順 2 か 5 で止めたら、以降の操作 (書き換え・label の変更) を行わず、人へ渡す。渡し方は呼び出し元の手順が決め、label を動かしてよいのはその渡し方が決めた付け替え (`needs-info` や `ready-for-human` を付ける等) だけにする。それ以外の label は止めた時点のまま残す (外した label を戻さない・状態の label を付け直さない) — 競合した本文がどの状態に当たるかは、人が本文を読むまで決まらない。渡す内容は次の 4 つ。

- 停止理由 (比較か読み直しのどちらで食い違ったか)
- label の現状 (手順 1 で外した label と付けた label の一覧)
- まだ反映していない操作
- 次に人がやること (本文と label を確かめ、状態を付け直すか triage をやり直す)
