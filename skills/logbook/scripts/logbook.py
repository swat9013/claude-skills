#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""logbook (1 回の仕事の message と acknowledgement を持つ SQLite の file) を読み書きする。

logbook は書き手ごとに書き込み先 (表 `logbook_<書き手>`) を持つ。message は送り手の書き込み先に、acknowledgement は
読んだ受け手の書き込み先に書く。行は追記だけで、書き換えも消しもしない。message の番号は `<書き手>:<書き込み先の中の番号>`。
`<db>` は logbook の file の path で、呼び出し元が決めて渡す。この script は渡された file だけを読み書きする。
別の script が module として読み、自分の記録の file の中に logbook を置いてもよい (`create` の `extra`)。

- `create <db> --writer <書き手>...`: logbook を作る。書き手の名前は英小文字で始まる英小文字・数字・`_`。file が既にあれば exit 1
- `add-writer <db> --writer <書き手>...`: 作った後の logbook に書き手を足す (作業の途中で加わる送り手・受け手)。どれかが既に
  書き込み先を持てば、どれも足さずに exit 1
- `post <db> --from <書き手> --to <宛先> --kind <request|notice|reply> --file <本文の file> [--header-file <JSON の file>]
  [--reply-to <書き手>:<番号>]`: message を書き、番号を出す。本文は file の中身を逐語で行にする。`request` は依頼、`notice` は知らせ、
  `reply` は返答。header は呼び出し元が決める欄で、この script は欄の意味を読まない。JSON の object (NaN・Infinity を含まない) で
  なければ exit 1。`--reply-to` は応える先の message で、header ではなく message の属性に置く。応える先が無い・宛先が応える先の
  書き手でなければ exit 1
- `unread <db> --reader <受け手>`: 受け手に宛てた message のうち、acknowledgement の無いものを JSON の配列で出す
  (`writer`・`id`・`at`・`kind`・`to`・`body`・`header`・`reply_to` (応える先の `<書き手>:<番号>` か null)・`replied`
  (その message に応える行が既にあるか)・`canceled` (その message に取り消しの行が既にあるか))。取り消しの行も、依頼の宛先に宛てた
  message (`kind` が `cancel`、`cancels` が取り消す依頼の `<書き手>:<番号>`、`reply_to` は null) として出る
- `cancel <db> --from <書き手> <書き手>:<番号> --file <理由の file>`: 送り手が、待つ理由の無くなった自分の依頼を取り消しの行で閉じ、
  番号を出す。取り消しの行は依頼の宛先に宛て、理由を逐語で本文にする。自分の依頼でない・依頼でない・応える行か取り消しの行が既にある・
  理由が空なら exit 1
- `open-requests <db> --to <宛先>`: 宛先に宛てた依頼 (`request`) のうち、応える行も取り消しの行も無いものを、acknowledgement の有無によらず
  `unread` から `replied`・`canceled` を除いた形で出す (起動し直した受け手が、前の実行で読んだまま果たしていない依頼を読む)
- `unhandled <db> --to <宛先>`: 宛先に宛てた message のうち、acknowledgement も応える行も無いものと、応える行の無い依頼を
  `unread` から `replied`・`canceled` を除いた形で出す。取り消しの行が付いた依頼は出さない。取り消しの行そのものは、ほかの行と同じに出す (扱い手が、扱っている依頼の取り消しを知る) (宛先が退いた行を、扱い手が acknowledgement を書かずに読む)
- `ack <db> --reader <受け手> <書き手>:<番号>...`: 読んだ message に acknowledgement を書く。受け手に宛てた行でない・
  既に付いている行は exit 1
- `wait-ack <db> <書き手>:<番号> --timeout <秒>`: message に宛先の acknowledgement か、その message に応える行か取り消しの行が付けば exit 0、
  どれも付かないまま時間が切れたら exit 3 (`--timeout 0` は今の有無を確かめる)。exit 0 は合図を送り直さなくてよいことを表し、
  宛先が読んだかは acknowledgement だけで決まる (応える行は、宛先が退いたときに扱い手も書く)
- `watch <db> --reader <受け手> [--interval <秒>]`: 起動したときに acknowledgement の無い宛てた message を 1 行ずつ出し、
  その後は宛てた message が書かれるたびに 1 行出し続ける。logbook が読めなくなったら理由を 1 行出して exit 1

exit code: 0 = 成功 / 1 = logbook の規則に反する操作か、読めない logbook (理由を stderr) / 2 = 引数の誤り /
3 = `wait-ack` の時間切れ。

invariant:

1. logbook でない file・無い file は、読みも書きもせず exit 1 (読めたものとして扱わない)
2. 既にある file に `create` しない。作りかけの file を置き場に残さない
3. message の宛先は、logbook に書き込み先を持つ受け手 1 つ。書き手か宛先が書き込み先を持たなければ書かない
4. message は送り手の書き込み先に、acknowledgement は読んだ受け手の書き込み先に書く (1 つの書き込み先に書く役は 1 つ)
5. 書いた行は書き換えも消しもできない (file の中の trigger が拒む)
6. acknowledgement は読み手に宛てた message にだけ、1 つの message に 1 つまで書く
7. `post` で書く応える行は、ある message に応え、その message の書き手に宛てる
8. `unread` は acknowledgement の付いた message を出さない。`watch` は起動したときに acknowledgement の無い message も出す
   (張り直す前後に書かれた message を落とさない)
9. logbook のほかの表を持つ file (別の script が自分の記録の中に置いた logbook) は、この script の subcommand では読みも書きもしない
   (その script の規則を通らない書き込みを入れない)
10. 取り消しの行は、依頼の送り手が、応える行も取り消しの行も無い自分の依頼にだけ書く
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

KINDS = ("request", "notice", "reply")
TABLE_PREFIX = "logbook_"
WRITER_RE = re.compile(r"[a-z][a-z0-9_]*")
ROW_COLUMNS = (
    "id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, "
    "recipient TEXT, body TEXT, header TEXT, of_writer TEXT, of_id INTEGER"
)


class LogbookError(Exception):
    """logbook の規則に反する操作か、読めない logbook。message が理由。"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _table(writer: str) -> str:
    if not WRITER_RE.fullmatch(writer):
        raise LogbookError(f"書き手の名前は英小文字で始まる英小文字・数字・_ にする: {writer}")
    return TABLE_PREFIX + writer


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """確かめと書き込みを 1 つの書き込みの transaction にまとめる (並行する書き手は順に待つ)。既に中に居れば、その続きにする。"""
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def _check_writers(writers: list[str] | tuple[str, ...]) -> None:
    """並びだけを検査する (1 つ以上・重ならない・名前の形)。logbook を読まないので、既にある書き手との重なりは呼び出し元が transaction の中で確かめる。"""
    if not writers or len(set(writers)) != len(writers):
        raise LogbookError("書き手を 1 つ以上、重ねずに挙げる")
    for writer in writers:
        _table(writer)


def install(conn: sqlite3.Connection, writers: list[str] | tuple[str, ...]) -> None:
    """書き手ごとの書き込み先を、開いている database の中に作る。"""
    for writer in writers:
        table = _table(writer)
        conn.execute(f"CREATE TABLE {table} ({ROW_COLUMNS})")
        for op in ("UPDATE", "DELETE"):
            conn.execute(
                f"CREATE TRIGGER {table}_no_{op.lower()} BEFORE {op} ON {table} "
                "BEGIN SELECT RAISE(ABORT, 'logbook の行は書き換えも消しもしない'); END"
            )


def create(db: Path, writers: list[str] | tuple[str, ...], extra: Callable[[sqlite3.Connection], None] | None = None) -> None:
    """一時 file に作り終えてから、既に無いときだけ db の名前を付ける (作りかけの file を置き場に残さない)。

    `extra` は、logbook を自分の記録の file の中に置く呼び出し元が、同じ transaction で自分の表を足すのに使う。"""
    _check_writers(writers)
    if db.exists():
        raise LogbookError(f"file が既にある: {db}")
    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_name(f".{db.name}.{os.getpid()}.tmp")
    try:
        conn = sqlite3.connect(tmp, isolation_level=None)
        try:
            with transaction(conn):
                install(conn, writers)
                if extra is not None:
                    extra(conn)
            conn.execute("PRAGMA journal_mode=WAL")
        finally:
            conn.close()
        try:
            os.link(tmp, db)
        except FileExistsError as e:
            raise LogbookError(f"file が既にある: {db}") from e
        except OSError as e:
            raise LogbookError(f"file を置けない ({db}: {e})") from e
    finally:
        tmp.unlink(missing_ok=True)


def add_writers(conn: sqlite3.Connection, new: list[str] | tuple[str, ...]) -> None:
    """作った後の logbook に書き手を足す。既に書き込み先を持つ書き手があれば、どれも足さない。"""
    _check_writers(new)
    with transaction(conn):
        present = set(writers(conn))
        for writer in new:
            if writer in present:
                raise LogbookError(f"書き手 {writer} の書き込み先が既にある")
        install(conn, new)


def writers(conn: sqlite3.Connection) -> list[str]:
    found = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND substr(name, 1, ?) = ? ORDER BY name",
        (len(TABLE_PREFIX), TABLE_PREFIX),
    )
    return [name[len(TABLE_PREFIX):] for (name,) in found]


def connect(db: Path) -> sqlite3.Connection:
    """logbook を開く。無い file・書き込み先を持たない file は LogbookError。"""
    if not db.is_file():
        raise LogbookError(f"logbook の file が無い: {db}")
    conn = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        found = writers(conn)
    except sqlite3.Error as e:
        conn.close()
        raise LogbookError(f"logbook として読めない ({db}: {e})") from e
    if not found:
        conn.close()
        raise LogbookError(f"logbook として読めない ({db}: 書き込み先が無い)")
    return conn


def connect_standalone(db: Path) -> sqlite3.Connection:
    """subcommand が開く logbook。ほかの表を持つ file は、その file を作った script を通させる。"""
    conn = connect(db)
    names = [name for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    if any(not name.startswith((TABLE_PREFIX, "sqlite_")) for name in names):
        conn.close()
        raise LogbookError(f"logbook のほかの表を持つ file は、その file を作った script で読み書きする: {db}")
    return conn


def _require_slot(conn: sqlite3.Connection, name: str, role: str) -> None:
    if name not in writers(conn):
        raise LogbookError(f"{role} {name} の書き込み先が logbook に無い")


def post(
    conn: sqlite3.Connection, writer: str, recipient: str, kind: str, body: str, header: dict | None = None,
    reply_to: tuple[str, int] | None = None,
) -> int:
    """`header` は呼び出し元が決める欄。本文には文面だけを渡す。`reply_to` は応える先の message (message の属性に置く)。"""
    if kind not in KINDS:
        raise LogbookError(f"message の種類は {' / '.join(KINDS)} のどれかにする: {kind}")
    if header is None:
        header = {}
    if not isinstance(header, dict):
        raise LogbookError("header は JSON の object にする")
    try:
        encoded = json.dumps(header, ensure_ascii=False, allow_nan=False)
        encoded.encode("utf-8")
    except ValueError as e:  # NaN・Infinity と、UTF-8 にできない文字 (UnicodeError は ValueError)
        raise LogbookError(f"header を JSON として書けない ({e})") from e
    with transaction(conn):
        _require_slot(conn, writer, "書き手")
        _require_slot(conn, recipient, "宛先")
        if reply_to is not None:
            _message(conn, *reply_to)
            if recipient != reply_to[0]:
                raise LogbookError(f"応える行は、応える先 {reply_to[0]}:{reply_to[1]} の書き手 {reply_to[0]} に宛てる")
        of_writer, of_id = reply_to if reply_to is not None else (None, None)
        cur = conn.execute(
            f"INSERT INTO {_table(writer)} (at, kind, recipient, body, header, of_writer, of_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (now(), kind, recipient, body, encoded, of_writer, of_id),
        )
        return cur.lastrowid


def messages(
    conn: sqlite3.Connection, writer: str | None = None, recipient: str | None = None, after: dict[str, int] | None = None
) -> list[dict]:
    """message を書き手の名前の順、書き込み先の中の番号の順で返す。`after` は書き手ごとに、その番号より後だけに絞る。"""
    after = after or {}
    out = []
    for w in [writer] if writer is not None else writers(conn):
        sql = f"SELECT id, at, kind, recipient, body, header, of_writer, of_id FROM {_table(w)} WHERE kind != 'ack' AND id > ?"
        args: list = [after.get(w, 0)]
        if recipient is not None:
            sql += " AND recipient = ?"
            args.append(recipient)
        out += [
            {
                "writer": w, "id": i, "at": at, "kind": kind, "to": to, "body": body, "header": json.loads(header),
                "reply_to": f"{ow}:{oi}" if ow is not None and kind != "cancel" else None,
                "cancels": f"{ow}:{oi}" if kind == "cancel" else None,
            }
            for i, at, kind, to, body, header, ow, oi in conn.execute(sql + " ORDER BY id", args)
        ]
    return out


def _message(conn: sqlite3.Connection, writer: str, message_id: int) -> dict:
    _require_slot(conn, writer, "書き手")
    found = [m for m in messages(conn, writer=writer) if m["id"] == message_id]
    if not found:
        raise LogbookError(f"{writer}:{message_id} の行が無い")
    return found[0]


def replied(conn: sqlite3.Connection) -> set[tuple[str, int]]:
    """応える行を持つ message の番号。"""
    out = set()
    for w in writers(conn):
        out |= set(conn.execute(
            f"SELECT of_writer, of_id FROM {_table(w)} WHERE kind NOT IN ('ack', 'cancel') AND of_writer IS NOT NULL"
        ))
    return out


def canceled(conn: sqlite3.Connection) -> set[tuple[str, int]]:
    """取り消しの行を持つ依頼の番号。"""
    out = set()
    for w in writers(conn):
        out |= set(conn.execute(f"SELECT of_writer, of_id FROM {_table(w)} WHERE kind = 'cancel'"))
    return out


def closed(conn: sqlite3.Connection) -> set[tuple[str, int]]:
    """応える行か取り消しの行を持つ message の番号 (依頼が閉じたかは、この集合で決まる)。"""
    return replied(conn) | canceled(conn)


def cancel(conn: sqlite3.Connection, writer: str, target: tuple[str, int], reason: str) -> int:
    """送り手が、自分の依頼を取り消しの行で閉じる。取り消しの行は依頼の宛先に宛て、理由を本文にする。"""
    if not reason.strip():
        raise LogbookError("取り消す理由が空")
    ref = f"{target[0]}:{target[1]}"
    with transaction(conn):
        _require_slot(conn, writer, "書き手")
        found = _message(conn, *target)
        if target[0] != writer or found["kind"] != "request":
            raise LogbookError(f"{ref} は {writer} が書いた依頼でない")
        if target in replied(conn):
            raise LogbookError(f"{ref} には応える行が既にある")
        if target in canceled(conn):
            raise LogbookError(f"{ref} には取り消しの行が既にある")
        cur = conn.execute(
            f"INSERT INTO {_table(writer)} (at, kind, recipient, body, header, of_writer, of_id) VALUES (?, 'cancel', ?, ?, '{{}}', ?, ?)",
            (now(), found["to"], reason, *target),
        )
        return cur.lastrowid


def open_requests(conn: sqlite3.Connection, recipient: str) -> list[dict]:
    """宛先に宛てた依頼のうち、応える行も取り消しの行も無いもの (acknowledgement の有無によらない)。"""
    _require_slot(conn, recipient, "宛先")
    answered = closed(conn)
    return [m for m in messages(conn, recipient=recipient) if m["kind"] == "request" and (m["writer"], m["id"]) not in answered]


def unhandled(conn: sqlite3.Connection, recipient: str) -> list[dict]:
    """宛先に宛てた message のうち、acknowledgement も応える行も無いものと、応える行の無い依頼。取り消した依頼は出さず、取り消しの行は出す。"""
    _require_slot(conn, recipient, "宛先")
    answered = closed(conn)
    done = acknowledged(conn, recipient)
    return [
        m for m in messages(conn, recipient=recipient)
        if (m["writer"], m["id"]) not in answered and (m["kind"] == "request" or (m["writer"], m["id"]) not in done)
    ]


def acknowledged(conn: sqlite3.Connection, reader: str) -> set[tuple[str, int]]:
    """reader が acknowledgement を書いた message の番号。"""
    return set(conn.execute(f"SELECT of_writer, of_id FROM {_table(reader)} WHERE kind = 'ack'"))


def unread(conn: sqlite3.Connection, reader: str) -> list[dict]:
    """`replied` は、その message に応える行が既にあるか (宛先が退いた間に扱い手が扱った行を、宛先が見分ける)。"""
    _require_slot(conn, reader, "受け手")
    done = acknowledged(conn, reader)
    answered, withdrawn = replied(conn), canceled(conn)
    return [
        {**m, "replied": (m["writer"], m["id"]) in answered, "canceled": (m["writer"], m["id"]) in withdrawn}
        for m in messages(conn, recipient=reader) if (m["writer"], m["id"]) not in done
    ]


def ack(conn: sqlite3.Connection, reader: str, targets: list[tuple[str, int]]) -> None:
    if len(set(targets)) != len(targets):
        raise LogbookError("同じ行が 2 度挙がっている")
    with transaction(conn):
        _require_slot(conn, reader, "受け手")
        addressed = {(m["writer"], m["id"]) for m in messages(conn, recipient=reader)}
        done = acknowledged(conn, reader)
        for t in targets:
            if t not in addressed:
                raise LogbookError(f"{t[0]}:{t[1]} は {reader} に宛てた行でない")
            if t in done:
                raise LogbookError(f"{t[0]}:{t[1]} には acknowledgement が既にある")
        conn.executemany(
            f"INSERT INTO {_table(reader)} (at, kind, of_writer, of_id) VALUES (?, 'ack', ?, ?)",
            [(now(), w, i) for w, i in targets],
        )


def is_settled(conn: sqlite3.Connection, writer: str, message_id: int) -> bool:
    """宛先の acknowledgement か、応える行か、取り消しの行があるか (送り手が合図を送り直さなくてよいか)。届いたかは acknowledgement だけで決まる。"""
    found = _message(conn, writer, message_id)
    return (writer, message_id) in acknowledged(conn, found["to"]) | closed(conn)


def wait_ack(
    db: Path, writer: str, message_id: int, timeout: float, interval: float = 1.0,
    connect: Callable[[Path], sqlite3.Connection] = connect,
) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        conn = connect(db)
        try:
            got = is_settled(conn, writer, message_id)
        finally:
            conn.close()
        if got or time.monotonic() >= deadline:
            return got
        time.sleep(interval)


def watch(
    db: Path, reader: str, interval: float,
    connect: Callable[[Path], sqlite3.Connection] = connect,
    describe: Callable[[dict], str] = lambda m: m["kind"],
) -> int:
    """`describe` は message を、合図の 1 行の括弧の中に出す語にする。"""
    def signal(m: dict, label: str) -> None:
        print(f"{label} {m['writer']}:{m['id']} ({describe(m)})", flush=True)

    conn = connect(db)
    try:
        conn.execute("BEGIN")  # 未読と cursor を同じ時点の logbook から取る
        pending = unread(conn, reader)
        cursor = {w: max((m["id"] for m in messages(conn, writer=w)), default=0) for w in writers(conn)}
        conn.execute("COMMIT")
    finally:
        conn.close()
    print(f"見張りを始めた: {db}", flush=True)
    for m in pending:
        signal(m, "未読の行")
    while True:
        time.sleep(interval)
        try:
            conn = connect(db)
            try:
                new = messages(conn, recipient=reader, after=cursor)
            finally:
                conn.close()
        except (LogbookError, sqlite3.Error) as e:
            print(f"見張りを止めた (読めない): {e}", flush=True)
            return 1
        for m in new:
            cursor[m["writer"]] = max(cursor.get(m["writer"], 0), m["id"])
            signal(m, "新しい行")


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as e:
        raise LogbookError(f"file を読めない ({path}: {e})") from e


def message_ref(s: str) -> tuple[str, int]:
    m = re.fullmatch(rf"({WRITER_RE.pattern}):([0-9]+)", s)
    if not m:
        raise argparse.ArgumentTypeError(f"<書き手>:<番号> の形にする: {s}")
    return m.group(1), int(m.group(2))


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmds = p.add_subparsers(dest="cmd", required=True)
    s = cmds.add_parser("create")
    s.add_argument("db", type=Path)
    s.add_argument("--writer", action="append", required=True)
    s = cmds.add_parser("add-writer")
    s.add_argument("db", type=Path)
    s.add_argument("--writer", action="append", required=True)
    s = cmds.add_parser("post")
    s.add_argument("db", type=Path)
    s.add_argument("--from", dest="writer", required=True)
    s.add_argument("--to", required=True)
    s.add_argument("--kind", required=True, choices=KINDS)
    s.add_argument("--file", required=True)
    s.add_argument("--header-file")
    s.add_argument("--reply-to", type=message_ref)
    s = cmds.add_parser("cancel")
    s.add_argument("db", type=Path)
    s.add_argument("--from", dest="writer", required=True)
    s.add_argument("target", type=message_ref)
    s.add_argument("--file", required=True)
    s = cmds.add_parser("unread")
    s.add_argument("db", type=Path)
    s.add_argument("--reader", required=True)
    for name in ("open-requests", "unhandled"):
        s = cmds.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--to", required=True)
    s = cmds.add_parser("ack")
    s.add_argument("db", type=Path)
    s.add_argument("--reader", required=True)
    s.add_argument("targets", nargs="+", type=message_ref)
    s = cmds.add_parser("wait-ack")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=message_ref)
    s.add_argument("--timeout", type=float, required=True)
    s = cmds.add_parser("watch")
    s.add_argument("db", type=Path)
    s.add_argument("--reader", required=True)
    s.add_argument("--interval", type=float, default=2.0)
    return p.parse_args(argv)


def run(a: argparse.Namespace) -> int:
    if a.cmd == "create":
        create(a.db, a.writer)
        return 0
    if a.cmd == "wait-ack":
        return 0 if wait_ack(a.db, *a.target, a.timeout, connect=connect_standalone) else 3
    if a.cmd == "watch":
        return watch(a.db, a.reader, a.interval, connect=connect_standalone)
    conn = connect_standalone(a.db)
    try:
        if a.cmd == "add-writer":
            add_writers(conn, a.writer)
        elif a.cmd == "post":
            body = _read_text(a.file)
            header = None
            if a.header_file is not None:
                try:
                    header = json.loads(_read_text(a.header_file))
                except (ValueError, RecursionError) as e:
                    raise LogbookError(f"header の file が JSON でない ({a.header_file}: {e})") from e
                if not isinstance(header, dict):
                    raise LogbookError(f"header は JSON の object にする ({a.header_file})")
            print(f"{a.writer}:{post(conn, a.writer, a.to, a.kind, body, header, a.reply_to)}")
        elif a.cmd == "cancel":
            print(f"{a.writer}:{cancel(conn, a.writer, a.target, _read_text(a.file))}")
        elif a.cmd == "unread":
            print(json.dumps(unread(conn, a.reader), ensure_ascii=False, indent=2))
        elif a.cmd == "open-requests":
            print(json.dumps(open_requests(conn, a.to), ensure_ascii=False, indent=2))
        elif a.cmd == "unhandled":
            print(json.dumps(unhandled(conn, a.to), ensure_ascii=False, indent=2))
        elif a.cmd == "ack":
            ack(conn, a.reader, a.targets)
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except LogbookError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
