---
name: playbook-dev-ops-env-audit
description: 既にある repo の開発・運用環境を観点ごとに実物で点検し、不足を人の承認の後に issue へ落とす playbook。
disable-model-invocation: true
metadata:
  deliverable: reply
  dispatch-when: 既にある repo の開発・運用環境 (CI・自動テスト・型・linter・監視・log・障害調査など) が揃っているかを調べ、足りなければ提案する依頼だけ (新しく環境を作る依頼、アーキテクチャ特性の検査だけを提案する依頼、repo の設定や code を変える依頼は対象外)。
---

# 開発・運用環境の点検の playbook

既にある repo の開発・運用環境を観点ごとに実物で判定し、判定を返答の表で返して、不足を人の承認の後に tracker の issue へ落とすまでの手順。書き込み先は tracker だけで、設定・code・決定の記録の変更は、起票した issue の実装が担う。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-dev-ops-env-audit` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 対象 repo と範囲を決める。点検する repo (既定は cwd の repo) と、範囲 (開発・運用・横断のうち点検するもの。指定が無ければ全部) を 1 文で書く。書かないと、人の想定とずれた repo や範囲を点検する。対象 repo の作業ツリーには書き込まない — 計測 (gate・lint・依存の入れ直しを含む) は、必ず作業ツリーの外の一時 dir へ複製して動かす。

3. 対象 repo が決めていることを読む。読まないと、入れないと決めた仕組みを不足として提案し直す。次を Read し、決定済みの事項・検知しないと宣言された障害・issue にする種類を書き留める。
   - 規範と宣言 (`CLAUDE.md` など)、repo が決定を置く場所 (ADR・設計 doc・運用の文書)、repo が書いた「検知しない障害」の一覧、入れないと決めた仕組みとその理由。決定ごとに、見直し条件 (例: 「service が 3 つ以上になれば tracing を入れる」) も書き留める
   - 既存の issue。`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/SKILL.md` を Read し、表の placement で issue 置き場を決める。fetch-result-keys に従って、open と close 済み (不採用で閉じたものを含む) の issue の題名・本文・コメントを取得する
   - 起票の基準。対象 repo の `docs/agents/issue-tracker.md`「follow-up issue の起票」節の「単位の外」の箇条が、不足のうち issue にする種類を決める (対象 repo 全体が単位の外に当たる)。基準の箇条 (「変更した単位」「直す」「単位の外」) のどれかが節に欠ければ、欠けた箇条の既定の値を当てる。既定の値は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/filing-criteria-defaults.md` を Read して得る

4. 検査を入れる目的を先に定める。飛ばすと、検査を入れるかを違反の今の数で決める。既定の目的は、品質の下限を上げ、読み手 (人と LLM) の判断を減らすこと。対象 repo が別の目的を宣言していればそれに従う。違反の今の数は、検査を入れるかを決める材料にしない。違反を直す費用は、入れる順序 (新規の違反だけ落とす・領域ごとに有効にする・既存の違反を段階的に減らす) で扱う。

5. 観点と道具の候補を読む。飛ばすと、観点が抜け、道具の有無を記憶で判定する。`${CLAUDE_SKILL_DIR}/references/viewpoints.md` を Read し、範囲に入る観点を並べる。続けて道具の候補を引く。
   - 言語・FW 別の道具: `${CLAUDE_SKILL_DIR}/../dev-env-best-practices/SKILL.md` の Reference index から、対象 repo の言語の reference を Read する。同 skill の調査の提案と書き込みは通さない。index に無い言語は reference なしで判定し、表にそう書く
   - 設計の規則 (依存の向き・循環・境界・大きさ) の道具: `${CLAUDE_SKILL_DIR}/../fitness-function-audit/references/tools.md` を Read する

6. 実物で測る。飛ばすと、判定が読んだだけの根拠になる。観点ごとの判定に要る値を、step 2 の複製で、次の方法で取る。
   - gate: 対象 repo が宣言した gate の実行コマンドを走らせ、件数・時間・失敗を記録する
   - 候補の lint 規則: 設定を変えずに当て、規則ごと・本体と test ごとに違反を数える
   - 運用の突き合わせ: 監視・deploy 後の確認の検索式と alert の条件が引く項目を、アプリが実際に出す log の項目と突き合わせる
   - 計測値は、何がそれを縛り、何を測ったかを説明できてから使う (`principle-measurement-validity`)。次の副作用を見分ける
     - 規則を CLI で渡すと、設定 file の規則の option が外れて偽の違反が出る道具がある。設定だけで同じ規則を走らせた基準の実行と件数を比べ、差があれば CLI の件数を採らない
     - 手元の依存が lockfile より古いと、検査が手元だけで落ちる。lockfile と手元の依存の版を突き合わせ、ずれていれば複製で依存を入れ直して再実行する。落ちる場所が変わるかで、系の欠陥か手元の欠けかを分ける

7. 観点ごとに判定する。飛ばすと、判定の無い観点が表から落ちて不足が見えない。範囲に入る観点のすべてに「揃っている」「不足」「意図して入れていない」のどれかを付け、判定ごとに実物の根拠 (`path:line` か、実行したコマンドと出力) を添える。道具の有無と規則の数だけでは判定せず、道具が守る中身を見る。「意図して入れていない」は、入れない理由が step 3 で読んだ文書にあるものだけで、出典の無い未導入は不足にする。根拠が読んだだけなら、動かして確かめていないと書く (`principle-verify-the-real-artifact`)。

8. 既存の決定に照らす。飛ばすと、決定や検知しない障害の一覧に反する提案と、前提が変わった決定が、人に届かないまま通る。不足と判定した件ごとに、提案 (入れる検査・足す記録) を step 3 で書き留めた決定・検知しない障害の一覧と照らす。決定に反する提案は出さず、判定を「意図して入れていない」に直して出典を添える。決定の見直し条件が今の事実で満たされていれば、判定を「不足」にし、満たす事実を根拠に決定の見直しを提案する。既存の issue と重なる提案の扱いは、対象 repo の issue の規範 (「follow-up issue の起票」節) に従って落とし先の案を決める。

9. 返答の表で返し、承認を待つ。飛ばすと、人の承認の前に tracker へ書く。表の列は観点・判定・根拠・落とし先の案で、HTML report は作らない。落とし先は、次のどれかにする。既存の issue へのコメント / 新規の issue / 入れない理由と見直し条件を対象 repo の文書に書く issue / 起票しない (step 3 の issue にする種類に当たらないもの)。step 8 の決定の見直しの提案は、step 3 の種類の判定とは別に issue にする種類として扱う。置き場は、決定を記録した既存の issue があればそこへのコメント、無ければ新規の issue (決定の見直しを提案する issue)。issue にする種類の不足は 1 件も残さず、前の 3 つのどれかに置く。人が決める判断 (`principle-ai-delegation-boundary`。CI に資格情報を渡す・課金の伴う検査・構造の方針など) は、選択肢・推奨・根拠つきの問いにして確定しない。問いに人が入れないと答えた不足は、理由と見直し条件がまだ文書に無ければ 3 つ目に落とす。表と問いを返したら止まり、tracker への書き込みは承認の後に行う。人が応答できない起動では、この返答で終え、step 10 は、承認した表を運ぶ次の依頼で再開する。

10. 承認された案を起票する。飛ばすと、承認された不足が tracker に残らない。起票の前に、step 3 の手順で既存の issue を取り直し、承認された案を決定と既存の issue に照らし直す。重なる issue が出た案は書かずに、重なりを添えて返答に残す。承認された案だけを、step 3 で決めた issue 置き場へ書く。書き方は対象 repo の issue の規範 (`docs/agents/issue-tracker.md`「follow-up issue の起票」節) に従い、節に無い基準の箇条は step 3 で読んだ `filing-criteria-defaults.md` の既定の値で補う。入れない記録の issue の本文には、文書に書く理由・見直し条件・書く先の文書を載せる。書いた issue とコメントの URL を返答に添え、承認されなかった案は書かずに返答に残す。完了条件は、範囲に入る全観点の判定が根拠つきで返答の表にあり、承認された案の URL が返答にあること。対象 repo の設定や code を書き換え始めたら、本 playbook の外に出ている。
