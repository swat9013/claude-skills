"""名指しした main の session で、人が手入力した発話と AskUserQuestion への答えの本文を、読み順に引く slice。

人の言葉を逐語で写す呼び出し元は session の transcript の置き場を知らないので、session id から adapter が transcript を引く。
手入力の発話の採否は手入力 prompt の mart と同じ判定を使い、答えの位置は view が持つ。ここが持つのは行の並べ方だけ。
"""

from __future__ import annotations

from named_queries import _prompts
from named_query import NamedQuery, QueryRun

CONTRACT = {
    "rows": "人の言葉 1 つにつき 1 行。transcript の読み順に並び、同じ答えの record の中は問いの順",
    "columns": {
        "ref": "行を一意に指す値。手入力の発話は record の uuid、答えは <record の uuid>:<問いの 1 始まりの番号>",
        "kind": "prompt は手入力の発話、answer は AskUserQuestion への答え (選んだ選択肢か人が書いた答え)",
        "timestamp": "record の時刻",
        "question": "answer の行では問いの文、prompt の行では null",
        "text": "本文。改行と前後の空白と記号を含めて transcript のまま (引用・要約・整形・切り詰めをしない)。秘密の形も伏せない",
    },
    "notes": [
        "手入力の発話は、手入力 prompt の mart (scan-prompts) が採る user record と同じものだけを行にする。"
        "tool の結果・hook などの注入・slash command の展開・会話の要約は行にならない",
        "答えの無い問いは行にならない。答えに人が添えた notes は行にしない",
        "母集団は名指しした session の main の transcript だけ",
        "観測窓は形式の照合の範囲で、行の絞り込みには使わない",
    ],
}

PROMPT_SQL = f"SELECT line_seq, record_uuid, ts, text_blocks, {_prompts.VERDICT_COLUMNS} FROM lake_user_prompt"
ANSWER_SQL = "SELECT line_seq, record_uuid, ts, question_no, question, answer FROM lake_question_answer"


def _build(run: QueryRun) -> list[dict]:
    ordered: list[tuple[tuple[int, int], dict]] = []
    for row in run.select(PROMPT_SQL):
        if _prompts.verdict(row) == _prompts.ACCEPTED:
            # 採否は前後の空白を落とした本文で決め、行には落とす前の本文を載せる
            ordered.append(((row["line_seq"], 0), {"ref": row["record_uuid"], "kind": "prompt", "timestamp": row["ts"],
                                                    "question": None, "text": "\n".join(row["text_blocks"])}))
    for row in run.select(ANSWER_SQL):
        ordered.append(((row["line_seq"], row["question_no"]),
                        {"ref": f"{row['record_uuid']}:{row['question_no']}", "kind": "answer", "timestamp": row["ts"],
                         "question": row["question"], "text": row["answer"]}))
    return [row for _key, row in sorted(ordered, key=lambda item: item[0])]


QUERY = NamedQuery(contract=CONTRACT, params={"session_id": None}, build=_build, named_session_id="session_id")
