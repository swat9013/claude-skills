---
name: task-router
description: 依頼を分類し、作業種別が当たる playbook か、設計の相談なら設計を詰める skill を 1 本選んで通す入口。
argument-hint: "[<依頼>]"
disable-model-invocation: true
---

# task-router

人が渡した依頼の作業種別を決め、その種別の playbook か設計を詰める skill を通す入口。

## 進め方

選んだ skill を通すときも、合う候補が無く候補を開かずに進めるときも、依頼を終えるまで次に従う。

- 差分が出る作業を始める前に、依頼の目的と、目的を満たす最小の変更を人に示し、そのまま作業に入る
- 人に問うかは、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-ai-delegation-boundary.md` を Read して、その AFK 境界で決める。境界の内側の判断は、人がその場にいても問わずに進め、下した判断と進めた結果を返答で人に示す

## 手順

1. 依頼を決める。起動の引数を依頼とし、引数が無ければ、起動の直前の人の発話を依頼とする。どちらからも依頼が決まらなければ、人に依頼を尋ねて止まる
2. 候補を集める。候補は、`${CLAUDE_SKILL_DIR}/..` の下で名前が `playbook-` で始まる dir の `SKILL.md` のすべて。設計を詰める skill の `${CLAUDE_SKILL_DIR}/../design-grilling/SKILL.md` も候補に入れる。各 file から、Grep で pattern `^description:|^\s+dispatch-when:` に当たる行を集める
3. 依頼を分類し、作業種別が依頼に当たる skill を 1 本選ぶ。設計・計画・方針を詰めたい依頼 (設計の相談) なら `design-grilling` を選ぶ。作業種別は `description` で判断し、`dispatch-when` があればそれを作業種別の境界として `description` より優先する。`dispatch-when` の「issue」は依頼と読み替える
4. 選んだ skill の名前を 1 行で人に示してから、その skill の `SKILL.md` を Read で開く。開いた本文に残る `${CLAUDE_SKILL_DIR}` は、その `SKILL.md` のディレクトリと読み替える。本文を読んで依頼に合わないと分かったら、依頼を進めずに、合わなかったことと次の候補 (あれば) を人に示して止まる。合えば本文に従って依頼を通す。候補から Read で開く `SKILL.md` は、この 1 本だけにし、ほかの候補の `SKILL.md` は開かない。開いた skill の本文が名指す file は Read してよい。最終の返答に、通した skill の名前を書く
5. 当たる skill が無ければ、候補を開かずに依頼を進め、当てはまる playbook が無かったことを返答に書く。近い候補に当てはめない
