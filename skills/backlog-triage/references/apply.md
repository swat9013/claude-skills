# 承認後の反映と報告

## 反映の順序

[反映の制限](../SKILL.md#反映の制限) と [共通手順の照合](../../issue-triage/references/triage-run.md#取りまとめ役が反映し途切れた応答を照合する) を各操作に適用する。以下の「承認された」には [答えの書き写し](../../issue-tracker-operations/references/decision-transcription.md#承認のラウンドの答えを反映する) で書くとした操作を含む。CL の close は書き写しに含まれない。文面は `mktemp` で作業ツリー外に作った file に書き、`--body-file` で渡す。各手順が停止時に渡すとしたものは人へ返す。

- **CL**。差し戻しは承認された文面を `gh pr comment <N> -R <CL 置き場> --body-file <file>` で投稿する。close が承認されたときだけ `gh pr close <N> -R <CL 置き場>` を実行する。close を確認するまでその issue の本文・label・close の操作を保留する。
- **覆した判断**。承認された `覆した判断:` のコメントを先に投稿する。戻す操作が途中で止まっても人の決定を残す。
- **規範**。[規範への書き起こし](../../grill-with-docs/references/dialogue.md#決まった判断を規範へ-codify-する) に従って承認された方針で書き、それを引く本文より先に反映する。区分 2 も同じ手順で、判定役が返した文案を基に書く。反映できないときも同手順に従う。

## 裁定のコメント

設問を作るときと投稿時に [共通手順](../../issue-triage/references/triage-run.md) §5 の先頭行と記録の 2 行の規則を使う。書き戻して `ready-for-human` にするときのコメントも含める。投稿は `gh issue comment <N> -R <issue 置き場> --body-file <file>` で行う。

- `needs-grilling` では論点とは別に承認された手順コメントを投稿する。対応する label がなければ手順コメントを投稿せず、最後に逐語で報告する。
- 区分 4 (人手) では返った人手の作業のコメントを逐語で投稿する。
- 区分 2 を待たせるときは、返った `規範の文案: <path>` の行を先頭に置く。次の triage が同じ文案を待つ issue を探す目印になる。

最後に投稿する裁定のコメントの末尾に [反映の制限](../SKILL.md#反映の制限) の `triage-facts.py --record` の出力を逐語で付ける。覆した判断では、戻す label を「着けた状態」とする。ただし `needs-triage` に戻すときはどのコメントにも記録の 2 行を付けない。付けると変化なしと読まれて裁定されない。本文の file は次の順で選ぶ。

1. 書き戻すときは、書き戻す本文の file。
2. 書き戻さない覆しでは、[基準の保存](../../issue-tracker-operations/references/body-rewrite.md#基準の保存) で今の本文を保存し直す。自律反映で書き戻した場合、返った基準はその前の本文を指す。
3. ほかは判定役が返した基準の file。裁定後の編集を裁定済みと記録しないよう、取り直さない。

## 状態と依存先

- label は [状態の付け替え](../../issue-tracker-operations/references/state-label.md) に従い、付いている状態の label を外す。本文と一緒に変えるときと CL を閉じて再判定するときは [書き戻しと再判定](#書き戻しと再判定) に従う。
- 覆した判断では [戻す label](questions.md#覆した判断と本文案) を使う。区分 2 の待ち・区分 4 (人手)・原因が issue の中の停止は `ready-for-human` にする。区分 4 (判断) は `needs-grilling`、`needs-info` は同名とする。`needs-grilling` に当たる label がないときは報告で返す。
- close・`wontfix`・reopen は [close と reopen](../../issue-tracker-operations/references/close-reopen.md) の順で行う。reopen では覆しなら戻す label、それ以外なら `needs-triage` を付ける。
- 前提待ちの取り消しは [依存先の消し方](../../issue-tracker-operations/references/dependency.md#消し方) に従う。

## 書き戻しと再判定

承認された案があれば [本文の書き換え](../../issue-tracker-operations/references/body-rewrite.md) を読み、「書き戻し」の順で取りまとめ役が書く。基準は判定役が返した file。覆しでは、戻す案を作る時点で自律反映後の本文を「基準の保存」に従って保存し直す。自律反映で書き戻していれば、読み直して一致を確かめた file を使う。承認後の取得で基準を差し替えない。付ける label は覆しなら [戻す label](questions.md#覆した判断と本文案)、それ以外は本文の書き換え手順の「書き換えた後の状態」で決める。

「open CL の確かめ」を含め、書き戻しを止めたらその issue の後続操作はしない。同書の「停止の扱い」が指定する内容を人に渡す。

再判定するときは [調査と自律反映](../SKILL.md#調査と自律反映) に戻る。返った問いは次のラウンドに出す。

- 覆しの書き戻しは再判定に渡さない。`ready-for-human` で書き戻したものも、本文が引く規範が既定 branch にないので渡さない。
- open CL で見送った区分 1・3 と前提待ちで、CL を閉じて反映すると承認されたら、直接 label を付けない。CL の close を確認し、承認された本文案があれば上の書き戻しを済ませる。上の除外に当たらなければ、案の有無を問わず、承認された番号を名指しした新しい再判定依頼にする。元の一括依頼の名指しの有無は変えない。
- 覆し以外で `needs-triage` に書き戻したら、本文が変わったことを添えてまとめて再判定に渡す。

## 最終報告

[完了条件](../SKILL.md#完了条件) の照合を済ませ、次を人に返す。

- issue ごとの自律反映、承認を受けて反映した操作、起票した follow-up issue と発端の issue の対応。
- 書き写した操作ごとに、[書き写しの手順 4](../../issue-tracker-operations/references/decision-transcription.md#書き写す) が指定する知らせを添える。
- 据え置いた issue と理由。待ち継続で投稿したコメントと、承認されずに据え置いた issue も示す。
- 今回 `needs-grilling` を付けた一覧と既存の残数。対応する label がない場合は区分 4 (判断) と手順コメントの逐語。
- [規範への書き起こし](../../grill-with-docs/references/dialogue.md#決まった判断を規範へ-codify-する) が終わりに伝えるとしたもの。規範と issue の対応、人が判断する件の一覧に規範の文面を添える。
- 環境・道具で止まった理由と人が次にやること。未完了の issue ごとに理由と反映済み・未反映・結果不明の操作を分け、人に残る作業を示す。
