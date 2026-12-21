# 起票された follow-up issue の扱い

`cl-agents.md` の「起動と振り分け」で、CL エージェントの最終報告が起票した follow-up issue を `<issue 置き場>#<N>` で挙げたときと、`merge-follow.md` の「merge に追従する」で triage にかけ直すときの手順。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

## goal の triage

`${CLAUDE_SKILL_DIR}/../issue-triage/references/triage-run.md` を Read し、同書の収集・判定・反映・全件照合を、このセッションが取りまとめる。issue を置き場ごとにまとめ、元の依頼が明示した番号だけを名指しとして渡す。人手の作業結果を受けて再判定にかける場合は、その issue を名指しした新しい依頼を出す。人の報告と対象・条件を逐語で渡し、対応する依頼の版と、goal と応えの行の id で一意に決まる報告の参照を添える。前提 CL の merge などの情報を添えただけでは番号指定なしの判定条件を変えない。共通手順が返した全 issue の結果と未完了理由を残し、返答が無い issue も独立に進める。

goal 本体の issue で深掘りが要る判定は手順 3 の `needs-grilling` の扱いへ、それ以外の外側の判定のうち人に選んでもらうものは手順 4 へ渡す。判定に要る情報が取れない停止は理由を示し、その情報に依存する issue だけを待たせる。

## follow-up issue の行き先

届いた follow-up issue をまとめて「goal の triage」に通す。`ready-for-agent` になった issue は、goal が受け入れ済みなら、SKILL.md の手順「人の受け入れを受ける。続きから進める。」の扱いに従い、以下の手順は通さない。受け入れ済みでなければ、goal の結果に関わる issue は SKILL.md の「goal が引く issue の登録」に従って goal に足して「経過」にも書く (契約は書き換えない)。結果に関わるかによらず、`cl-agents.md` の「どの担当範囲にも載らない変更」の項と同じ判定で既存の行に含めるか、`cl-plan.md` の手順で新しい行にして計画に足し、どちらも `cl-agents.md` の「計画の修正」として扱う — goal に足すのは goal の結果を追うためで、計画に足すのは goal の CL から起票された issue をこの計画で直すため。含める先から、CL が merged か closed の行は除く (含めても issue は閉じない)。既存の行に含めたときは、その行の issue 参照に `Closes <issue 置き場>#<N>` を 1 行足し、含めた先へ issue 本文を、`Closes <issue 置き場>#<N>` と並べて渡す。CL が出ていれば担当範囲への依頼を用件にした応える役を起動し、まだ起動していない行なら CL を出す役の起動の入力に足す (`cl-agents.md` の「ほかの行への依頼」の項と同じ渡し方)。issue 本文は、`cl-plan.md` の「入力を読む」と同じ引き方で `read` の stdout を保存した file の path で渡す — 説明文の issue 参照は起動した側が渡したものを書くので、含めると決めた親が渡す。応える役の最終報告が届いたら、`cl-agents.md` の「最終報告」の項のとおり、依頼を渡した後に投稿された、投稿の印を持つコメントがあるかを確かめる。それ以外の結果は label を動かさず、返ったブロックを逐語で応答テキストに写す。停止理由が計画の CL を前提に挙げた issue は、issue と CL の名前を対にして応答テキストに書く (`merge-follow.md` の「merge に追従する」で使う。会話の圧縮や再開の後も読めるように残す)
