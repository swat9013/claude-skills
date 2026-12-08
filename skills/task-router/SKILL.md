---
name: task-router
description: 依頼を分類し、作業種別が当たる playbook を 1 本選んで通す入口。
argument-hint: "[<依頼>]"
disable-model-invocation: true
---

# task-router

人が渡した依頼の作業種別を決め、その種別の playbook を通す入口。

## 手順

1. 依頼を決める。起動の引数を依頼とし、引数が無ければ、起動の直前の人の発話を依頼とする。どちらからも依頼が決まらなければ、人に依頼を尋ねて止まる
2. playbook の候補を集める。候補は `${CLAUDE_SKILL_DIR}/..` の下で、名前が `playbook-` で始まる dir の `SKILL.md` のすべて。各 file から、Grep で pattern `^description:|^\s+dispatch-when:` に当たる行を集める
3. 依頼を分類し、作業種別が依頼に当たる playbook を 1 本選ぶ。作業種別は `description` で判断し、`dispatch-when` があればそれを作業種別の境界として `description` より優先する。`dispatch-when` の「issue」は依頼と読み替える
4. 選んだ playbook の名前を 1 行で人に示してから、その playbook の `SKILL.md` を Read で開く。本文を読んで依頼に合わないと分かったら、依頼を進めずに、合わなかったことと次の候補 (あれば) を人に示して止まる。合えば本文に従って依頼を通す。Read で開く playbook の `SKILL.md` は、この 1 本だけにする。最終の返答に、通した playbook の名前を書く
5. 当たる playbook が無ければ、playbook を開かずに依頼を進め、当てはまる playbook が無かったことを返答に書く。近い playbook に当てはめない
