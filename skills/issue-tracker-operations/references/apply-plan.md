# 再構成の計画を反映する

GitHub と GitLab が対象。ほかの tracker は対象 repo の宣言に従う。承認された版を照合できなければ書かずに止める。調査と計画は読み取りだけで行う。書き込みにはこの skill の `scripts/apply-plan.py` を対象 repo で使う。CLI を直接呼んで補わない。

`write` は `gh`・`glab` の認証にアクセスできるよう、許可を得て sandbox の外で起動する。配布先で path が異なるため、共通の除外設定は前提にしない。`sandbox.excludedCommands` に `~/…/apply-plan.py:*` を登録した環境では、登録どおりの `~/` から始める単独のコマンドで呼ぶ。

## 調査

[置き場](placement.md)と [label](state-label.md) を確かめる。[JSON 取得](json-fetch.md)の「issue の再構成」で open issue と open CL を全件取る。上限に届いたら増やして取り直す。コメントが 100 件の issue は個別に補う。子は[親子の関係](parent-child.md)から引く。取得に失敗したら止める。調査の本文を反映まで保存する。

上流の課題には close 済みの issue と[軽微な不適合](minor-nonconformity.md)も使う。重複・束ねたメンバー・既に数えた報告は除く。取得範囲と壊れた行を示す。

- 本書から絶対 path に直して実行する。

  ```bash
  ../scripts/follow-up-criteria.py --defaults filing-criteria-defaults.md
  ```

  「単位の外」と repo の補足で起票しない種類は見送る。窓内の軽微な不適合を 2 件以上説明する場合は種類を問わない。基準が取れなければ理由を示し見送る。
- 同じ課題が `wontfix` なら見送る。open ならそこへ番号を追記する。軽微な不適合の番号は本文の所定の節に書き、元の CL・issue は触らない。ほかの open メンバーにはリンクをコメントする。

## 計画

作業ツリー外に 1 問 1 file の JSON を作る。置き場と label は実際の綴りで書く。open CL があるメンバーを閉じるか書き換えるときは、CL の差し戻しを選択肢に入れる。

```json
{"tracker":"gh","repo":"team/issues","cl_repo":"team/code","ops":[
  {"id":"root","kind":"create","title":"原因","body":"課題と受け入れ条件","add":["needs-triage"]},
  {"id":"member","kind":"close","number":8,"body":["#",{"number":"root"}," に統合"],"remove":["needs-triage"]}
]}
```

`tracker` は `gh` か `glab`。各操作に一意の `id` を付ける。作成以外の `number` と関連先の `other` は整数か作成の id。文面は文字列。番号を埋める箇所だけ例のように分ける。

作成、CL、残り、手順コメントの順。各組は配列順。参照されるものから並べる。同じ対象の先行操作、id で指す作成、文面が `#7` の形で指す issue の編集には自動で依存する。作成と編集では、番号で指す編集のうち先に並ぶものだけに依存する。CL の close など、ほかの前提は `"after":["id"]` に列挙する。

| kind | 計画に書くもの |
|---|---|
| create | `title`、`body`、付ける label 1 件の配列 `add` |
| cl | 差し戻すコメント `body`。編集前の issue は `team/issues#7` の形で指す。閉じるときだけ `"close":true` |
| edit | [書き戻し](body-rewrite.md)の基準 `before`、全文 `body`、旧本文の記録の理由 `reason`、外す label の配列 `remove`。変えるなら `title`、`add` も |
| label | `add` か `remove`、または両方 |
| child / blocked_by | GitHub の子 / 依存先 `other`。本文で表す場合は create か edit に含める |
| comment | 投稿する `body` |
| close | リンクか閉じた子の番号を含む `body`、閉じた後に外す状態の `remove` |
| handoff | メンバー全件の close 後に投稿する手順コメント `body` |

親は直接実装しない旨を本文に書く。子を結んでから `tracking-issue` を付ける。編集では確定事項を本文に統合し、`発端:` を残す。状態は「書き換えた後の状態」に従う。上流の課題への番号の追記では状態の label を変えない。ただし追記・深掘り待ち・親でも `ready-for-agent` は編集前に外す。待ちのコメントは編集後に置く。

## 提示と反映

1. `apply-plan.py present PLAN` の出力を囲みと版の印ごと問いに貼る。Inbox では選択肢の前の `Details: 計画` の次の行から貼り、閉じる issue など答えを変えうる事実は折りたたみの外に書く。文面の `〈id〉` は作成後の番号。返信で文面か操作が変われば別 file に直し、`present NEW --previous PLAN` の出力を貼って再承認を求める。`--previous` には人に見せた版だけを渡す。変更と影響先は全文、残りは種類と番号で示す。取り消しがあれば残りも全文を示し、取り消す操作は種類と番号（未採番なら題名）を添える。
2. まとめた返信でも、どの束を承認したかは agent が読む。不明なら聞き直す。承認された束ごとに、その版の file で `apply-plan.py write PLAN --inbox-reply <返信 id>` を実行する。script は計画の隣に保存した提示文 `PLAN.<版>.txt` の全文が[Inbox の記録](../../worklist/scripts/inbox_messages.py)か会話の返信時点の問いにあるかを照らす。改行コードと行末の空白だけの差は許す。保存がないか伏せ字などで一致しなければ止まる。
   Claude Code の会話なら `swat-skills:transcript-query` の本文を開く。`human-words` の `session_id` に `printenv CLAUDE_CODE_SESSION_ID` の値を渡す。併せて `shown=1`、`--consumer issue-restructure` を渡す。人が入力したと確認できた返信の行だけを使い、`write PLAN --session <session id> --ref <行の ref>` で照らす。出典を確かめられなければ止める。
3. 停止・失敗時は理由、現在の label、基準の path、未反映の操作と文面を人に渡す。計画の隣の `PLAN.<版>.json` を残し、同じ版なら同じ file と返信でやり直す。成功済みの操作は飛ばす。途中まで反映した計画を直すときは、成功済みの操作を外し、作成した番号を整数で書いた計画を `--previous` なしで全文示して再承認を求める。作成した番号の記録がなければ、同じ題名の 1 件が open で本文も一致するときだけ再利用する。
4. 反映先と[書き写し後の知らせ](decision-transcription.md)、据え置き、深掘りの残件、merge 待ちを報告する。該当する label が無ければその旨を添え、投稿できない手順コメントは逐語で渡す。
