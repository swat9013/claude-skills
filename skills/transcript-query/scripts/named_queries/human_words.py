"""名指しした main の session で、人が手入力した発話と AskUserQuestion への答えと Inbox からの返信の本文を、読み順に引く slice。

人の言葉を写すか照らす呼び出し元は session の transcript の置き場を知らないので、session id から adapter が transcript を引く。
手入力の発話の採否は手入力 prompt の mart と同じ判定を使い、答えの位置は view が持つ。ここが持つのは行の並べ方と、
Plannotator Inbox の plugin が送った文 (turn で届くものと、turn の途中に届くもの) から人の返信を切り出す規則。
"""

from __future__ import annotations

import re

from named_queries import _prompts
from named_query import NamedQuery, QueryRun, Stopped

CONTRACT = {
    "rows": "人の言葉 1 つにつき 1 行。transcript の読み順に並び、同じ答えの record の中は問いの順",
    "columns": {
        "ref": "行を一意に指す値。手入力の発話は record の uuid、答えと Inbox の返信は <record の uuid>:<record の中の 1 始まりの番号>",
        "kind": "prompt は手入力の発話、answer は AskUserQuestion への答え (選んだ選択肢か人が書いた答え)、"
                "inbox は人が Plannotator Inbox の画面から送った返信",
        "timestamp": "record の時刻",
        "question": "answer の行では問いの文、prompt と inbox の行では null",
        "text": "本文。改行と前後の空白と記号を含めて transcript のまま (引用・要約・整形・切り詰めをしない)。秘密の形も伏せない",
        "shown": "条件 shown に 1 を渡したときだけ載る。直前の人の言葉より後、この行より前に、agent が人に向けて書いた本文を"
                 "改行でつないだもの。無ければ空文字。既知の秘密の形は伏せてある",
    },
    "meta": {
        "excluded_notices": "自動の通知として行から除いた発話の件数 (count) と、元の record を指す ref の並び (refs。読み順。prompt の行の "
                            "ref と同じ形)。本文は返さない。人が通知を引用した発話や貼った通知もここに入る。元の record に uuid が無いか重複すると、ref から 1 つに決まらない",
    },
    "notes": [
        "手入力の発話は作業中の割り込みも含め、手入力 prompt の mart (scan-prompts) と同じ基準で採る。"
        "Claude Code で同じ入力が通常の発話にも残れば、通常の発話の位置と ref を使う。"
        "tool の結果・hook などの注入・slash command の展開・会話の要約・端末の multiplexer (hc) が打ち込んだ文 (`<hc>` か "
        "`<hc from=…>` を含む文) と、全体が logbook の到着の通知 (`logbook <相手>:<番号>`。相手は英小文字で始まる英小文字・数字・`_`) の形の発話は行にならない。"
        "この 2 つは meta の excluded_notices に載る。端末へ直接打ち込まれた文と、対話の session の起動の引数の prompt は、"
        "別の agent が渡したものでも行になる",
        "印の無い自動の依頼は人の文と見分けられないので行になる。送り手を記録しない入力元の行を人の承認や答えに使うときは、"
        "人が入力したと確認できた発話だけを使う",
        "inbox の text は、Inbox が session に渡した本文から、先頭の案内と末尾の案内の行を除いたもの。人の文のほかに、"
        "Inbox が付ける回答数・`Answers to your questions` の節 (問いと答え)・agent への注意の文が残る",
        "inbox の行になるのは、Inbox が人の文だと示して渡した文だけ。turn の途中に届いた返信も含む。agent の message・Inbox からの通知・絵文字だけの反応は行にならない。"
        "Claude Code の session だけが持つ",
        "答えの無い問いは行にならない。答えに人が添えた notes は行にしない",
        "母集団は名指しした session の main の transcript だけ",
        "観測窓は形式の照合の範囲で、行の絞り込みには使わない。窓を渡さなければ、名指しした session の最初の発話から最後の発話までを窓にして、lake の main の record で照合する。"
        "間の外の record と時刻の無い record は照合に入らないので、lake 全体を照らすときと比べて、"
        "止まるはずの問いが返ることも、返るはずの問いが schema_mismatch で止まることもある",
    ],
}

PROMPT_SQL = f"SELECT line_seq, record_uuid, ts, text_blocks, origin_name, {_prompts.VERDICT_COLUMNS} FROM lake_user_prompt"
SHOWN_SQL = "SELECT line_seq, list_transform(text_blocks, lambda text: lake_redact_secrets(text)) AS text_blocks FROM lake_agent_text ORDER BY line_seq"
ANSWER_SQL = "SELECT line_seq, record_uuid, ts, question_no, question, answer FROM lake_question_answer"


INBOX_ORIGIN = ("plugin", "plannotator")
# Inbox は 1 つの文に複数の返信をまとめることがある。どの返信も「Plannotator Inbox: <題> (<message id>)」の行で始まる
INBOX_REPLY_START = re.compile(r"(?:^|\n)(?=Plannotator Inbox: [^\n]*\(msg_\w+\)\n)")
# 2 行目の案内のうち、続く本文が人の文だと述べるものだけが持つ句
INBOX_PERSON_WORDS = "as they wrote it"
INBOX_CLOSING = "\n\n[for context: read_thread"


def _inbox_replies(row: dict) -> list[str]:
    """Inbox の plugin が送った文から、人の返信の本文を並び順に切り出す。Inbox の文でなければ空。"""
    if (row["origin_kind"], row["origin_name"]) != INBOX_ORIGIN or row["is_meta"] or row["is_sidechain"]:
        return []
    replies = []
    for part in INBOX_REPLY_START.split("\n".join(row["text_blocks"]))[1:]:
        head, _, body = part.partition("\n\n")
        if INBOX_PERSON_WORDS in head.split("\n")[1]:
            replies.append(body.rsplit(INBOX_CLOSING, 1)[0].removesuffix("\n\n---\n"))
    return replies


def _build(run: QueryRun) -> list[dict]:
    if run.params["shown"] not in ("", "1"):
        raise Stopped("bad_argument", "--param shown は 1 を渡すか省いてください")
    ordered: list[tuple[tuple[int, int], dict]] = []
    notices: list[tuple[int, str]] = []
    for row in run.select(PROMPT_SQL):
        reason = _prompts.verdict(row)
        if reason in _prompts.NOTICE_REASONS:
            notices.append((row["line_seq"], row["record_uuid"]))
        if reason == _prompts.ACCEPTED:
            # 採否は前後の空白を落とした本文で決め、行には落とす前の本文を載せる
            ordered.append(((row["line_seq"], 0), {"ref": row["record_uuid"], "kind": "prompt", "timestamp": row["ts"],
                                                    "question": None, "text": "\n".join(row["text_blocks"])}))
        for number, reply in enumerate(_inbox_replies(row), start=1):
            ordered.append(((row["line_seq"], number),
                            {"ref": f"{row['record_uuid']}:{number}", "kind": "inbox", "timestamp": row["ts"],
                             "question": None, "text": reply}))
    for row in run.select(ANSWER_SQL):
        ordered.append(((row["line_seq"], row["question_no"]),
                        {"ref": f"{row['record_uuid']}:{row['question_no']}", "kind": "answer", "timestamp": row["ts"],
                         "question": row["question"], "text": row["answer"]}))
    ordered.sort(key=lambda item: item[0])
    run.meta["excluded_notices"] = {"count": len(notices), "refs": [ref for _line, ref in sorted(notices)]}
    if run.params["shown"]:
        _add_shown(run, ordered)
    return [row for _key, row in ordered]


def _add_shown(run: QueryRun, ordered: list[tuple[tuple[int, int], dict]]) -> None:
    said = run.select(SHOWN_SQL)
    after = 0
    for (line_seq, _no), row in ordered:
        row["shown"] = "\n".join(text for message in said if after < message["line_seq"] < line_seq
                                 for text in message["text_blocks"])
        after = line_seq


QUERY = NamedQuery(contract=CONTRACT, params={"session_id": None, "shown": ""}, build=_build, named_session_id="session_id",
                   check_window_from_session=True)
