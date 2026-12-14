#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""人に問う設問・人に宛てた依頼 (work item) と人に宛てた知らせ (notification) を logbook に書き、人の答えと応えを出し手へ返す。

worklist は logbook の上に立つ。問いと依頼は worklist handler (人の画面) に宛てた依頼の行、知らせは handler に宛てた知らせの行、
人の答えと応えは work item に応える行で、worklist 独自の表を持たない。logbook の `ack`・`cancel`・`unread` は logbook.py の CLI で
同じ file に使える。使う側の仕組み (goal を進める仕組みなど) の script は、この script を module として読むか CLI で呼んで、
work item と notification を読み書きする。何を問い・頼み・知らせるかは使う側が決める。
`<db>` は logbook の file の path で、呼び出し元が決めて渡す。出し手の名前は logbook の書き手の名前の形 (英小文字で始まる
英小文字・数字・`_`)。worklist handler が行を書く書き込み先の名前は使う側が `--handler <名前>` で渡す (既定は `handler`。module の関数は
引数 `handler`)。出し手の名前に handler の名前は使えない。work item の番号は logbook の行の番号 `<出し手>:<n>`。
work item の今の行は、問い直しの行があれば最後の問い直しの行、無ければ最初の行。

使う側は、問い・依頼・知らせ・問い直しの header に自分の欄を足せる (`--header-file <JSON object の file>`。module では `extra`)。worklist が header に
置く鍵 (正本は WORKLIST_KEYS): `question`・`options`・`recommendation`・`raised_by`・`question_of`・`unresolved`・`request`・`request_of`・`option`。
重なる欄は exit 1 で拒む (知らせは worklist が header に鍵を置かないので、どの欄も足せる)。足した欄は `pending` が work item の `header` にそのまま添える。

- `create <db> --asker <出し手> [--handler <名前>]`: 出し手と handler を書き手にした logbook を作る。file が既にあれば exit 1
- `ask <db> --from <出し手> --file <本文の file> --question-file <JSON の file> [--header-file <JSON の file>] [--handler <名前>]`: 問いを handler に
  宛てた依頼として書き、番号を出す。本文は file の中身を逐語で行にする (markdown として読まれる)。JSON は
  `{"options": [{"label": str, "description": str}, ...], "recommendation": <options の label の 1 つと逐語で同じ str か null>,
  "raised_by": <問いを上げた作業を表す、空白だけでない str>}`。options は 0 個以上で、label は重ねない。形に反する・本文が空なら exit 1
- `request <db> --from <出し手> --file <本文の file> [--header-file <JSON の file>] [--handler <名前>]`: 人に宛てた依頼を handler に宛てた依頼として
  書き、番号を出す。header に依頼の印 (`request`) を置く。本文は file の中身を逐語で行にする。本文が空なら exit 1
- `notify <db> --from <出し手> --file <本文の file> [--header-file <JSON の file>] [--handler <名前>]`: 人に宛てた知らせを handler に宛てた知らせとして
  書き、番号を出す。知らせに応える行は書かない。本文が空なら exit 1
- `pending <db> [--handler <名前>]`: 答えの無い work item (今の行に応える行も取り消しの行も無い問いと依頼) を `{"items": [...]}` で出す。item の鍵は
  `kind` (`question` か `request`)・`ref` は今の行・`id` は最初の行の番号・`text` は最初の行の本文・`options`・`recommendation`・
  `raised_by` (依頼は `[]`・null・null)・`at`・`thread`・`header` (連なりの全行の header のうち、worklist の鍵でない欄。後の行の値を優先する)。
  `options` の要素は `{label, description}` の object。`thread` は最初の行より後の、行に応えた行 (`kind` は `human`。出し手が書いた行も含み、書き手は `from` で見分ける) と
  問い直しの行 (`kind` は `reply`) を、連なりの順に並べた列。同じ行に応えた行は、書き手の時刻を比べず、handler の行、ほかの書き手の行 (名前の順) の順に
  まとめ、書き手の中は行の番号の順に並べる。要素は `{kind, from, ref, at, text}`
- `answer <db> <問いの今の行の番号> (--option <label> | --file <答えの file>) [--handler <名前>]`: handler の書き込み先に、今の行に応える返答の行を
  問いの出し手に宛てて書き、番号を出す。`--option` は label を本文に逐語で置き、header に `{"option": <label>}` を置く。`--file` は file の中身を
  逐語で本文にし、header は空。同じ transaction で今の行に handler の acknowledgement を書く。取り消しの行だけがある今の行にも、応える行が既にある
  今の行にも書ける (後から来た人の答えは行として残る)。問いの最初の行の番号を、問い直した後に渡すと拒む (今の行の番号を理由に示す)。
  問いでない行 (依頼を含む)・形の崩れた行・選択肢に無い label・空の答えは exit 1
- `reply <db> <依頼の今の行の番号> --file <応えの file> [--handler <名前>]`: handler の書き込み先に、人の言葉を逐語で本文にした返答の行を依頼の今の
  行に、依頼の出し手に宛てて書き、番号を出す。同じ transaction で、acknowledgement が無ければ今の行に handler の acknowledgement も書く。
  取り消した依頼の今の行にも書ける (人の応えを logbook に残す)。依頼でない行 (問い・知らせを含む)・依頼の今の行でない行・応える行が既にある今の行・空の応えは exit 1
- `reask <db> --from <出し手> <答えか応えの行の番号> --file <返事の file> [--header-file <JSON の file>] [--handler <名前>]`: 問いか依頼の今の行に応えた
  handler の返答の行から決められないときに、出し手が同じ work item への問い直しを handler に宛てた依頼として書き、番号 (新しい今の行) を出す。
  header に、work item の印 (問いは `question`・依頼は `request`) と、最初の行 (`question_of`・`request_of`) と決まらなかった返答の行 (`unresolved`) を
  持つ。work item は答えを待つものに戻り、問いの選択肢と推奨は元の問いのまま。返答の行が今の行への返答でない・出し手の work item でない・取り消した
  work item・本文が空なら exit 1
- `wait <db> --reader <出し手> [--interval <秒>]`: 出し手に宛てた acknowledgement の無い行 (logbook の `unread` と同じ形) が 1 つでもあれば、
  1 行ずつ JSON で出して exit 0 で終わる (起動した時点で既にある行でも終わる)。無い間は何も出さずに待つ。`--interval` は正の有限の数。
  logbook が読めなくなったら理由を stderr に出して exit 1。書き込み先の名前は要らない (出し手に宛てた行を読む)

exit code: 0 = 成功 / 1 = 規則に反する操作か、読めない file・logbook (理由を stderr) / 2 = 引数の誤り。

invariant:

1. 問いは handler に宛てた依頼の行で、header に問いの印 (`question`)・`options`・`recommendation`・`raised_by` を持つ。これらが `ask` の
   検査に通らない行は問いとして扱わない。依頼は handler に宛てた依頼の行で、header に依頼の印 (`request`) を持つ。印の無い行は work item として
   扱わない (`pending` に出さず、`answer`・`reply`・`reask` は拒む)
2. 人の答えと応えは、work item の出し手に宛てた返答の行。選択肢の答えは label が、自由な文の答えと依頼への応えは file の中身が、逐語で本文になる
3. 答えを待つ work item は、今の行に応える行 (書き手によらない) も取り消しの行も無い work item。応える行がある今の行への人の答えは、2 つ目の
   答えの行として残す (出し手が採るかは出し手が決める)。依頼への応えは、今の行 1 つに 1 つまで。取り消した work item は答えを待つものとして
   出さない (取り消した work item に、取り消した後に来た人の答えと応えは行として残せる)
4. 問い直しは元の work item と同じ thread に並ぶ。問い直しより前の行に応えた返答は、work item への返答に数えない (出し手が今の行の番号で見分ける)
5. 知らせに応える行は書かない
6. logbook でない file・無い file は読みも書きもしない (logbook.py の規則に従う)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


logbook = _load("swat_logbook", (HERE / "../../logbook/scripts/logbook.py").resolve())

# CLI の `--handler` の既定 (module の関数は使う側が名前を渡す)
HANDLER = "handler"

QUESTION, REQUEST = "question", "request"
# work item の種類 → 最初の行を指す問い直しの行の鍵
OF_KEY = {QUESTION: "question_of", REQUEST: "request_of"}
# worklist が header に置く鍵。使う側が header に足す欄は、これと重ねない (知らせは worklist が鍵を置かない)
WORKLIST_KEYS = ("question", "options", "recommendation", "raised_by", "question_of", "unresolved", "request", "request_of", "option")
QUESTION_KEYS = ("options", "recommendation", "raised_by")


def _blank(text: object) -> bool:
    return not isinstance(text, str) or not text.strip()


def parse_question(raw: object) -> dict:
    """問いの JSON を検査し、header に置く欄 (問いの印を除く) を返す。"""
    if not isinstance(raw, dict) or set(raw) != set(QUESTION_KEYS):
        raise logbook.LogbookError("問いの JSON は options・recommendation・raised_by の 3 つの鍵だけを持つ object にする")
    options, recommendation, raised_by = raw["options"], raw["recommendation"], raw["raised_by"]
    if not isinstance(options, list) or not all(
        isinstance(o, dict) and set(o) == {"label", "description"} and not _blank(o["label"]) and not _blank(o["description"])
        for o in options
    ):
        raise logbook.LogbookError("options は {label, description} (どちらも空白だけでない str) の配列にする")
    labels = [o["label"] for o in options]
    if len(set(labels)) != len(labels):
        raise logbook.LogbookError("options の label を重ねない")
    if recommendation is not None and recommendation not in labels:
        raise logbook.LogbookError("recommendation は options の label の 1 つと逐語で同じにするか null にする")
    if _blank(raised_by):
        raise logbook.LogbookError("raised_by は空白だけでない str にする")
    return {"options": options, "recommendation": recommendation, "raised_by": raised_by}


def _extra(extra: object, reserved: tuple[str, ...] = WORKLIST_KEYS) -> dict:
    """使う側が header に足す欄を検査する。JSON の object で、worklist が置く鍵 (reserved) と重ならない。"""
    if extra is None:
        return {}
    if not isinstance(extra, dict):
        raise logbook.LogbookError("header に足す欄は JSON の object にする")
    clash = sorted(set(extra) & set(reserved))
    if clash:
        raise logbook.LogbookError(f"header に足す欄が worklist の鍵と重なる: {', '.join(clash)}")
    return extra


def _read_json(path: str) -> object:
    try:
        return json.loads(logbook._read_text(path))
    except (ValueError, RecursionError) as e:
        raise logbook.LogbookError(f"JSON の file として読めない ({path}: {e})") from e


def _ref_text(m: dict) -> str:
    return f"{m['writer']}:{m['id']}"


def _ref_tuple(m: dict) -> tuple[str, int]:
    return m["writer"], m["id"]


def _row_ref(value: object) -> tuple[str, int] | None:
    if not isinstance(value, str):
        return None
    try:
        return logbook.message_ref(value)
    except argparse.ArgumentTypeError:
        return None


def _first_form(header: object) -> str | None:
    """work item の最初の行の header か (問いか依頼か)。問いは印と options・recommendation・raised_by が `ask` の検査を通り、依頼は印を持つ。
    どちらも問い直しの印 (`question_of`・`request_of`) を持たない。"""
    if not isinstance(header, dict) or "question_of" in header or "request_of" in header:
        return None
    if header.get("question") is True:
        try:
            parse_question({k: header[k] for k in QUESTION_KEYS if k in header})
        except logbook.LogbookError:
            return None
        return QUESTION
    return REQUEST if header.get("request") is True else None


def _reask_form(header: object) -> str | None:
    if not isinstance(header, dict) or _row_ref(header.get("unresolved")) is None:
        return None
    for form in (QUESTION, REQUEST):
        if header.get(form) is True and _row_ref(header.get(OF_KEY[form])) is not None:
            return form
    return None


def create(db: Path, handler: str, asker: str) -> None:
    if asker == handler:
        raise logbook.LogbookError(f"出し手の名前に {handler} は使えない (worklist handler の書き手の名前)")
    logbook.create(db, [asker, handler])


def _post_item(conn, handler: str, asker: str, what: str, kind: str, body: str, header: dict) -> int:
    """handler に宛てた行 (kind は request か notice) を書く。書き手は handler 以外で、本文は空でない。"""
    if asker == handler:
        raise logbook.LogbookError(f"{what}は worklist handler 以外が書く: {asker}")
    if not body.strip():
        raise logbook.LogbookError(f"{what}の本文が空")
    return logbook.post(conn, asker, handler, kind, body, header)


def ask(conn, handler: str, asker: str, body: str, question: object, extra: dict | None = None) -> int:
    """問いを書く。question は問いの JSON (`parse_question` が検査する)。extra は使う側が header に足す欄。"""
    extra = _extra(extra)
    return _post_item(conn, handler, asker, "問い", "request", body, {"question": True, **parse_question(question), **extra})


def request(conn, handler: str, asker: str, body: str, extra: dict | None = None) -> int:
    """人に宛てた依頼を書く。extra は使う側が header に足す欄。"""
    extra = _extra(extra)
    return _post_item(conn, handler, asker, "依頼", "request", body, {"request": True, **extra})


def notify(conn, handler: str, asker: str, body: str, extra: dict | None = None) -> int:
    """人に宛てた知らせを書く。知らせに応える行は書かない。worklist が header に鍵を置かないので、extra はどの欄も足せる。"""
    return _post_item(conn, handler, asker, "知らせ", "notice", body, _extra(extra, reserved=()))


def _thread_row(kind: str, m: dict) -> dict:
    return {"kind": kind, "from": m["writer"], "ref": _ref_text(m), "at": m["at"], "text": m["body"]}


def _items(conn, handler: str) -> list[dict]:
    """work item (問いと依頼) ごとに、種類 `form`・最初の行 `first`・今の行 `current`・最初の行から今の行までの連なり `chain`・thread・
    今の行に応えた handler の返答の行 `answers` (問いは 2 つ目の答えで複数になる)・今の行に応える行 (書き手によらない) があるか `answered`・取り消されたか。

    今の行は、最初の行から、handler の返答が問い直しに続く限り辿った先。問い直しは、出し手が今の行に応えた handler の返答の行を
    `unresolved` に持つ行。thread は、連なりの行ごとに、その行に応えた行 (書き手によらず全部。書き手ごとにまとめ、handler の行、ほかの書き手の行 (名前の順) の順で、
    書き手の中は行の番号の順) と、続く問い直しの行を並べた列。"""
    to_handler = [m for m in logbook.messages(conn, recipient=handler) if m["kind"] == "request"]
    replies: dict[str, list[dict]] = {}
    for m in logbook.messages(conn, writer=handler):
        if m["kind"] == "reply" and m["reply_to"]:
            replies.setdefault(m["reply_to"], []).append(m)
    responses: dict[str, list[dict]] = {}
    for m in logbook.messages(conn):
        if m["reply_to"]:
            responses.setdefault(m["reply_to"], []).append(m)
    reasks: dict[tuple[str, str], list[dict]] = {}
    for m in to_handler:
        if (form := _reask_form(m["header"])) is not None:
            reasks.setdefault((form, m["header"]["unresolved"]), []).append(m)
    answered, canceled = logbook.replied(conn), logbook.canceled(conn)
    out = []
    for first in to_handler:
        if (form := _first_form(first["header"])) is None:
            continue
        current, chain = first, [first]
        while _ref_tuple(current) not in canceled:
            # 同じ unresolved を持つ行が複数ありうる (手で書かれた行)。この work item の出し手が、この work item の問い直しとして書いた行だけを採る
            reask = next(
                (c for r in replies.get(_ref_text(current), []) for c in reasks.get((form, _ref_text(r)), [])
                 if c["writer"] == first["writer"] and c["header"][OF_KEY[form]] == _ref_text(first)),
                None,
            )
            if reask is None:
                break
            current = reask
            chain.append(current)
        thread = []
        for n, row in enumerate(chain):
            # 書き手をまたぐ時刻は比べない: handler の行、ほかの書き手 (名前の順) の順に、書き手の中は行の番号の順
            thread += [_thread_row("human", m) for m in sorted(responses.get(_ref_text(row), []), key=lambda m: (m["writer"] != handler, m["writer"], m["id"]))]
            if n + 1 < len(chain):
                thread.append(_thread_row("reply", chain[n + 1]))
        out.append({
            "form": form, "first": first, "current": current, "chain": chain, "thread": thread, "answers": replies.get(_ref_text(current), []),
            "answered": _ref_tuple(current) in answered, "canceled": _ref_tuple(current) in canceled,
        })
    return out


def pending(conn, handler: str) -> list[dict]:
    return [
        {
            "kind": i["form"], "ref": _ref_text(i["current"]), "id": _ref_text(i["first"]), "text": i["first"]["body"],
            "options": i["first"]["header"]["options"] if i["form"] == QUESTION else [],
            "recommendation": i["first"]["header"]["recommendation"] if i["form"] == QUESTION else None,
            "raised_by": i["first"]["header"]["raised_by"] if i["form"] == QUESTION else None,
            "at": i["first"]["at"], "thread": i["thread"],
            "header": {k: v for row in i["chain"] for k, v in row["header"].items() if k not in WORKLIST_KEYS},
        }
        for i in _items(conn, handler) if not i["answered"] and not i["canceled"]
    ]


def _current_item(items: list[dict], form: str, target: tuple[str, int]) -> dict:
    """target を今の行に持つ、form の work item。前の行を指したら今の行を名指して、どれでもなければ LogbookError。"""
    ref = f"{target[0]}:{target[1]}"
    of_form = [i for i in items if i["form"] == form]
    found = next((i for i in of_form if _ref_tuple(i["current"]) == target), None)
    if found is not None:
        return found
    moved = next((i for i in of_form if target in map(_ref_tuple, i["chain"])), None)
    hint = f" (今の行は {_ref_text(moved['current'])})" if moved else ""
    raise logbook.LogbookError(f"{ref} は返答を受ける{'問い' if form == QUESTION else '依頼'}の今の行でない{hint}")


def _post_reply(conn, handler: str, target: tuple[str, int], body: str, header: dict) -> int:
    number = logbook.post(conn, handler, target[0], "reply", body, header, reply_to=target)
    if target not in logbook.acknowledged(conn, handler):
        logbook.ack(conn, handler, [target])
    return number


def answer(conn, handler: str, target: tuple[str, int], option: str | None, text: str | None) -> int:
    """`option` か `text` のどちらか 1 つで、問いの今の行に答える。応える行が既にある今の行にも書く (2 つ目の答えは行として残る)。"""
    ref = f"{target[0]}:{target[1]}"
    with logbook.transaction(conn):
        question = _current_item(_items(conn, handler), QUESTION, target)
        if option is not None:
            if option not in [o["label"] for o in question["first"]["header"]["options"]]:
                raise logbook.LogbookError(f"{ref} の選択肢に無い label: {option}")
            body, header = option, {"option": option}
        else:
            if _blank(text):
                raise logbook.LogbookError("答えが空")
            body, header = text, {}
        return _post_reply(conn, handler, target, body, header)


def reply(conn, handler: str, target: tuple[str, int], text: str) -> int:
    """人の言葉 text を逐語で本文にした返答の行を、依頼の今の行に書く。取り消した依頼にも書ける (人の応えを logbook に残す)。"""
    ref = f"{target[0]}:{target[1]}"
    if _blank(text):
        raise logbook.LogbookError("応えが空")
    with logbook.transaction(conn):
        item = _current_item(_items(conn, handler), REQUEST, target)
        if item["answered"]:
            raise logbook.LogbookError(f"{ref} には応える行が既にある")
        return _post_reply(conn, handler, target, text, {})


def reask(conn, handler: str, asker: str, answer_ref: tuple[str, int], body: str, extra: dict | None = None) -> int:
    ref = f"{answer_ref[0]}:{answer_ref[1]}"
    extra = _extra(extra)
    with logbook.transaction(conn):
        item = next((i for i in _items(conn, handler) if answer_ref in map(_ref_tuple, i["answers"])), None)
        if item is None:
            raise logbook.LogbookError(f"{ref} は問いか依頼の今の行に応えた返答の行でない (問い直しは今の行への返答にだけ書ける)")
        if item["first"]["writer"] != asker:
            raise logbook.LogbookError(f"{ref} が応えた work item は {asker} の work item でない")
        if item["canceled"]:
            raise logbook.LogbookError(f"{ref} が応えた work item は取り消されている")
        form = item["form"]
        header = {**extra, form: True, OF_KEY[form]: _ref_text(item["first"]), "unresolved": ref}
        return _post_item(conn, handler, asker, "問い直し", "request", body, header)


def wait(db: Path, reader: str, interval: float) -> int:
    while True:
        conn = logbook.connect_standalone(db)
        try:
            rows = logbook.unread(conn, reader)
        finally:
            conn.close()
        if rows:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), flush=True)
            return 0
        time.sleep(interval)


def _positive_seconds(s: str) -> float:
    try:
        seconds = float(s)
    except ValueError:
        seconds = math.nan
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError(f"正の有限の秒数にする: {s}")
    return seconds


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmds = p.add_subparsers(dest="cmd", required=True)

    def command(name: str, *, asker: bool = False) -> argparse.ArgumentParser:
        s = cmds.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--handler", default=HANDLER)
        if asker:
            s.add_argument("--from", dest="asker", required=True)
        return s

    def add_body(s: argparse.ArgumentParser) -> None:
        s.add_argument("--file", required=True)
        s.add_argument("--header-file")

    s = command("create")
    s.add_argument("--asker", required=True)
    s = command("ask", asker=True)
    add_body(s)
    s.add_argument("--question-file", required=True)
    add_body(command("request", asker=True))
    add_body(command("notify", asker=True))
    command("pending")
    s = command("answer")
    s.add_argument("target", type=logbook.message_ref)
    what = s.add_mutually_exclusive_group(required=True)
    what.add_argument("--option")
    what.add_argument("--file")
    s = command("reply")
    s.add_argument("target", type=logbook.message_ref)
    s.add_argument("--file", required=True)
    s = command("reask", asker=True)
    s.add_argument("target", type=logbook.message_ref)
    add_body(s)
    s = cmds.add_parser("wait")
    s.add_argument("db", type=Path)
    s.add_argument("--reader", required=True)
    s.add_argument("--interval", type=_positive_seconds, default=2.0)
    return p.parse_args(argv)


def run(a: argparse.Namespace) -> int:
    if a.cmd == "create":
        create(a.db, a.handler, a.asker)
        return 0
    if a.cmd == "wait":
        return wait(a.db, a.reader, a.interval)
    conn = logbook.connect_standalone(a.db)
    try:
        extra = _read_json(a.header_file) if getattr(a, "header_file", None) else None
        if a.cmd == "ask":
            print(f"{a.asker}:{ask(conn, a.handler, a.asker, logbook._read_text(a.file), _read_json(a.question_file), extra)}")
        elif a.cmd == "request":
            print(f"{a.asker}:{request(conn, a.handler, a.asker, logbook._read_text(a.file), extra)}")
        elif a.cmd == "notify":
            print(f"{a.asker}:{notify(conn, a.handler, a.asker, logbook._read_text(a.file), extra)}")
        elif a.cmd == "pending":
            print(json.dumps({"items": pending(conn, a.handler)}, ensure_ascii=False, indent=2))
        elif a.cmd == "reask":
            print(f"{a.asker}:{reask(conn, a.handler, a.asker, a.target, logbook._read_text(a.file), extra)}")
        elif a.cmd == "reply":
            print(f"{a.handler}:{reply(conn, a.handler, a.target, logbook._read_text(a.file))}")
        elif a.cmd == "answer":
            text = logbook._read_text(a.file) if a.file is not None else None
            print(f"{a.handler}:{answer(conn, a.handler, a.target, a.option, text)}")
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except (logbook.LogbookError, sqlite3.Error) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
