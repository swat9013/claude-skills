"""Plannotator Inbox の記録から message 1 件を読む。単体では動かさない。

人の返信を author と打った文つきで引く公開の CLI が無いので、Inbox が書く local の file を読み取り専用で読む。CLI ができたら、そちらへ替える。
置き場は `<PLANNOTATOR_DATA_DIR、無ければ ~/.plannotator>/inbox/projects/<project>/messages.jsonl`。同じ message の行は
重なり、最後の行が今の値。読める形の版は 1 だけで、違えば止まる。
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

FORMAT_VERSION = 1
ANSWERS_HEADING = "## Answers to your questions"  # 問いの card への答えを並べる節
ACTIONS_HEADING = "## Action items you asked for"  # 依頼の card への応えを並べる節。答えの節の後に続く
# 答えの節で、答えた card の message を示す見出し。答えたのが返信の相手の message 1 つだけなら、見出しは無い
ANSWERED_MESSAGE = re.compile(r"### Your (?:message|file .+, attached to message) (msg_\w+)")
# 文だけの返信と引用つきの返信に、Inbox が足す行 (引用の前置き・引用した文・答えの無い問いの案内)
ADDED_TO_WORDS = re.compile(r">|Replying to |No (?:questions? answered yet|new answers in this reply);")
# 書き手が人でも、人が打った返信ではないと示す欄 (coordinator の代行・画面が書く note・予定の実行・受領の印・取り消した返信)
NOT_TYPED_BY_PERSON = ("coordinator_note", "run_note", "scheduled_run", "ack_of", "action_report", "ghost_of", "taken_back_at")


class InboxError(Exception):
    pass


def _data_dir() -> Path:
    return Path(os.environ.get("PLANNOTATOR_DATA_DIR") or "~/.plannotator").expanduser()


def _records(needle: str, wanted) -> list[dict]:
    """needle を含む行のうち、record が wanted に当たる message の record を、file の並び順に返す。"""
    found = []
    for path in sorted((_data_dir() / "inbox" / "projects").glob("*/messages.jsonl")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise InboxError(f"Inbox の記録を読めない ({path}: {e})") from e
        # splitlines は使わない。JSON の文字列に素のまま入る U+2028 などでも切れる
        for line in text.split("\n"):
            if needle not in line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise InboxError(f"Inbox の記録に読めない行がある ({path}: {e})") from e
            record = row.get("record")
            if row.get("kind") != "message" or not isinstance(record, dict) or not wanted(record):
                continue
            if row.get("v") != FORMAT_VERSION:
                raise InboxError(f"Inbox の記録の版 {row.get('v')} は読めない (読める版: {FORMAT_VERSION})")
            found.append(record)
    return found


def read_message(message_id: str) -> dict:
    """message の今の record。無いか、読める版でなければ InboxError。"""
    found = _records(message_id, lambda record: record.get("id") == message_id)
    if not found:
        raise InboxError(f"message {message_id} が Inbox の記録に無い ({_data_dir()})")
    if not isinstance(found[-1].get("body"), str):
        raise InboxError(f"message {message_id} が本文を持たない")
    return found[-1]


def _author_kind(record: dict) -> str | None:
    author = record.get("author")
    return author.get("kind") if isinstance(author, dict) else None


def read_person_reply(message_id: str) -> dict:
    """人が Inbox の画面から送った返信の record。agent が書いた message などなら InboxError。"""
    record = read_message(message_id)
    # own_words は画面の返信だけが持つ、人が打った文。選択肢を選んだだけの返信では空文字になる
    if _author_kind(record) != "person" or not isinstance(record.get("own_words"), str):
        raise InboxError(f"message {message_id} は、人が Inbox の画面から送った返信でない")
    marks = [key for key in NOT_TYPED_BY_PERSON if record.get(key)]
    if marks:
        raise InboxError(f"message {message_id} は、人が送った今も有効な返信でない ({', '.join(marks)})")
    return record


def _added_lines(record: dict) -> list[str]:
    """返信の本文のうち、Inbox が足した行。人が打った文 (own_words) を、行の境目でそろう最後の 1 か所だけ除く。

    打った文は前置きの引用より後にあるので、同じ文を引用していても、除くのは打ったほうになる。"""
    own = record["own_words"]
    before, typed, after = f"\n{record['body']}\n".rpartition(f"\n{own}\n") if own.strip() else (record["body"], "", "")
    return f"{before}\n{after}".split("\n") if typed else record["body"].split("\n")


def person_words(record: dict) -> str:
    """read_person_reply の返信のうち、人の言葉として残す文。

    文だけの返信と引用つきの返信では、打った文だけを返す。ほかの返信では、選択肢への答え・依頼への応え・message への注釈を
    落とさないように、本文の全部を返す。"""
    own = record["own_words"]
    only_words = own.strip() and all(not line.strip() or ADDED_TO_WORDS.match(line) for line in _added_lines(record))
    return own if only_words else record["body"]


def refuse_transcript_row(row: dict) -> None:
    """会話の記録から引いた行が Inbox の返信なら InboxError。その行の本文は Inbox が足した文を分けられない。"""
    if row.get("kind") == "inbox":
        raise InboxError(f"{row.get('ref')} は Inbox の返信なので、--inbox-reply に返信の message の id を渡す")


def _thread_until(reply: dict, target: str | None) -> list[dict]:
    """返信の thread の、target までの message。古い順。"""
    thread = reply.get("thread_id")
    if not target or not thread:
        raise InboxError(f"返信 {reply.get('id')} が、どの message への返信かを持たない")
    messages = {}  # 同じ message の行は重なる。並びは最初の行、中身は最後の行で決まる
    for record in _records(thread, lambda record: record.get("thread_id") == thread):
        messages[record["id"]] = record
    if target not in messages:
        raise InboxError(f"返信の相手の message {target} が Inbox の記録に無い")
    return list(messages.values())[:list(messages).index(target) + 1]


def messages_answered_on_cards(reply: dict) -> list[dict] | None:
    """返信が問いの card で答えた message。card への答えを持たない返信なら None。"""
    lines = _added_lines(reply)
    if ANSWERS_HEADING not in lines:
        return None
    section = lines[lines.index(ANSWERS_HEADING):]
    if ACTIONS_HEADING in section:
        section = section[:section.index(ACTIONS_HEADING)]
    named = [found.group(1) for found in map(ANSWERED_MESSAGE.fullmatch, section) if found]
    return [_thread_until(reply, target)[-1] for target in named or [reply.get("reply_to")]]


def messages_answered_in_words(reply: dict) -> list[dict]:
    """card への答えを持たない返信が応えたとみる、agent の message。確からしい順。

    人が引用した message、返信の相手の message、同じ thread でそれより前の message の順。文だけの返信の相手は、thread の最新の
    message になるので、それより前も見る。"""
    quote = reply.get("quote")
    quoted = _thread_until(reply, quote.get("of"))[-1:] if isinstance(quote, dict) else []
    return [m for m in [*quoted, *reversed(_thread_until(reply, reply.get("reply_to")))] if _author_kind(m) == "agent"]


def question_before_reply(reply: dict, target: str) -> dict:
    """返信が届いた時点の問い。返信後に更新された本文は使わない。"""
    thread = reply.get("thread_id")
    if not thread or not target:
        raise InboxError("返信先を特定できない")
    question = None
    for record in _records(thread, lambda item: item.get("thread_id") == thread):
        if record["id"] == reply["id"]:
            if question and _author_kind(question) == "agent":
                return question
            break
        if record["id"] == target:
            question = record
    raise InboxError("返信より前に示された問いが無い")


def read_agent_message(message_id: str) -> dict:
    """agent が出した message の record。人の message なら InboxError。"""
    record = read_message(message_id)
    if _author_kind(record) != "agent":
        raise InboxError(f"message {message_id} は、agent が出した message でない")
    return record
