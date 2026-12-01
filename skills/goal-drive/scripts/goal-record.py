#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の記録 (goal 1 つにつき 1 つの SQLite の file) を読み書きする。

goal を進めるセッション・対話用のセッション・dashboard (goal-dashboard.py が module として読む) が同じこの script を通す。
goal の状態の行 (契約・状態・issue・問い・証拠・起きたこと) は `driver_rows` に、goal を進めるセッションだけが書く。
依頼・知らせ・人の答えと acknowledgement は、同じ file の中の goal の mailbox に書く (読み書きは knowledge の mailbox の
`mailbox.py` を module として読んで行う)。mailbox の書き込み先は書き手ごとに分かれ、`driver` は goal を進めるセッション、
`dialog` は対話用のセッション、`dashboard` は dashboard だけが書く。subcommand の群 (`driver` / `dialog`) が書き手を決める。
依頼は種類が request、知らせは notice、dashboard が書く人の答えは reply の message にする。本文は文面だけで、goal が要る欄
(依頼の宛先の名前・問いの番号・依頼の行の番号) は message の header に置く。
どの行も追記だけで、書き換えも消しもしない。今の状態 (goal の状態・goal が引く issue・答えの無い判断待ち) は行から組み立てる。

`<db>` は記録の file の path。記録の形の版 (`meta` の `version`) が VERSION と違う file は、どの subcommand も読まない。

goal を進めるセッション (`driver`):

- `driver create <db> --issue-repo <置き場> --cl-repo <置き場> --tracker <gh|glab|other>`: 記録を作る (状態は 合意前)。file が既にあれば exit 1
- `driver contract <db> --file <JSON>`: goal 契約の案 (`result`・`acceptance`・`invariants`・`out_of_scope` の 4 欄) を書く。合意前の間だけ
- `driver state <db> <状態> [--words-file <file>] [--reason <文>]`: goal の状態を進める。人が決める遷移 (合意・受け入れ・
  差し戻し・取り下げ) は `--words-file` に人の言葉を逐語で渡し、差し戻しは `--reason` も渡す。遷移は TRANSITIONS の表に従う
- `driver issue <db> <add|remove> <置き場>#<N> --reason <文>`: goal が引く issue を足し引きする
- `driver question <db> --file <JSON>`: 判断待ちに問いを積み (`question`・`options`・`recommendation`・`raised_by`)、番号 `Q<n>` を出す
- `driver request <db> --to <対話セッションの名前> --file <依頼文の file>`: 対話用のセッションへの依頼の行を書き、行の番号を出す
- `driver evidence <db> --file <JSON>`: 受け入れ条件の証拠 (`condition`・`target`・`checked_at`・`fact`) を書く
- `driver event <db> --text <文>`: 起きたことを追記する
- `driver unread <db>`: goal を進めるセッションに宛てた行 (dashboard の答えと、対話用のセッションの知らせ) のうち、
  acknowledgement の無いものを JSON の配列で出す
- `driver relay <db> <dashboard|dialog>:<行の番号> --mailbox <mailbox の file> --from <書き手> --to <宛先> --kind <notice|reply>
  [--reply-to <書き手>:<番号>] [--header-file <JSON の file>]`: goal を進めるセッションに宛てた人の答えの行 (問いの番号を持つ行) の
  本文を、別の mailbox (knowledge の mailbox の `mailbox.py` が作った file) の `--from` の書き込み先へ逐語で写し、写した行の番号を
  出す (答えを運ぶ役が本文を打ち直さないため)。写した行の header には、`--header-file` の欄に加えて、答えの出典 `source`
  (`goal` は記録の file の名前から拡張子を除いた goal の識別子・`question` は問いの番号・`row` は答えの行) を置く。人の答えの行で
  ない・`--header-file` が `source` を持つ・写す先の mailbox の規則に反するときは、写さずに exit 1。同じ答えの行を `--from` の書き手が
  同じ宛先・種類・応える先へ既に写していれば (同じ `source` の行がある)、書かずにその行の番号を出す (写した後に acknowledgement を書く前に止まっても、2 行にしない)
- `driver ack <db> <dashboard|dialog>:<行の番号>...`: 読んだ行に acknowledgement を書く。宛てた行でない・既に付いている行は exit 1
- `driver watch <db> [--interval <秒>]`: 起動したときに acknowledgement の無い宛てた行を 1 行ずつ出し、その後は宛てた行が
  書かれるたびに 1 行出し続ける (Monitor tool に渡す)。記録が読めなくなったら理由を 1 行出して exit 1
- `driver wait-ack <db> <依頼の行の番号> --timeout <秒>`: 依頼の行に対話用のセッションの acknowledgement が付けば exit 0、
  付かないまま時間が切れたら exit 3
- `driver show <db>`: 行から組み立てた記録の全体を JSON で出す
- `driver list <置き場の root>`: root の下の database file (`.db`) の記録を 1 件 1 行の JSON で出す (`path`・`state`、読めない file は
  `unreadable` に理由)

対話用のセッション (`dialog`):

- `dialog read <db> <依頼の行の番号>`: 依頼の宛先と依頼文を出す
- `dialog ack <db> <依頼の行の番号>`: 依頼を読んだ acknowledgement を書く。既に付いていれば exit 1
- `dialog notice <db> --request <依頼の行の番号> [--question Q<n>] --file <知らせの file>`: 知らせを書く。人の答えを運ぶ知らせは
  `--question` に問いの番号を付け、file に人の言葉を逐語で書く

exit code: 0 = 成功 / 1 = 記録の規則に反する操作か、読めない記録 (理由を stderr) / 2 = 引数の誤り /
3 = `wait-ack` の時間切れ。

invariant:

1. 版の違う記録・記録でない file は、読みも書きもせず exit 1 (読めたものとして扱わない)
2. 合意前でない goal の契約は書かない (合意の後は契約を書き換えない)
3. 状態の遷移は TRANSITIONS の表にあるものだけで、人が決める遷移は人の言葉が無ければ書かない
4. acknowledgement は読み手に宛てた行にだけ、1 つの行に 1 つまで書く
5. dashboard の答えと問いの番号を付けた知らせは、ある問いにだけ書く。答えの付いた問いにも書き、その問いの 2 つ目の答えの行になる
   (人が答え直すことと、別の経路で付いた答えの後に人が送ることがあるので、1 つの問いに複数を許す)。「推奨で答える」の答えの行は、
   記録にある推奨の文の逐語にし、推奨の無い問いには書かない
6. `unread` と `watch` が挙げるのは goal を進めるセッションに宛てた行 (答えと知らせ) だけで、acknowledgement の付いた行は `unread` に出さない。
   `watch` は起動したときに acknowledgement の無い行も出す (張り直す前後に書かれた行を落とさない)
7. 既にある file に `create` しない (前の goal の記録を消さない)。作りかけの file を置き場に残さない
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mailbox = _load("swat_mailbox", (HERE / "../../mailbox/scripts/mailbox.py").resolve())

VERSION = "2"
# goal の mailbox の書き手 (書き込み先は書き手ごと)
WRITERS = ("driver", "dialog", "dashboard")
SCHEMA = [
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE driver_rows (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL)",
]
STATES = ("合意前", "進行中", "受け入れ待ち", "受け入れ済み", "取り下げ")
# (今の状態, 次の状態) → 遷移の名前と、人の言葉が要るか
TRANSITIONS = {
    ("合意前", "進行中"): ("合意", True),
    ("進行中", "受け入れ待ち"): ("証拠がそろった", False),
    ("受け入れ待ち", "受け入れ済み"): ("受け入れ", True),
    ("受け入れ待ち", "進行中"): ("差し戻し", True),
    ("合意前", "取り下げ"): ("取り下げ", True),
    ("進行中", "取り下げ"): ("取り下げ", True),
    ("受け入れ待ち", "取り下げ"): ("取り下げ", True),
}
TRACKERS = ("gh", "glab", "other")
CONTRACT_KEYS = ("result", "acceptance", "invariants", "out_of_scope")
QUESTION_KEYS = ("question", "options", "recommendation", "raised_by")
EVIDENCE_KEYS = ("condition", "target", "checked_at", "fact")
# mailbox の message の種類 → この script の出力での行の kind (dashboard が書く人の答えは返答の message)
ROW_KIND = {"reply": "answer"}
ISSUE_REF_RE = re.compile(r"[^\s#]+#[0-9]+")
QUESTION_ID_RE = re.compile(r"Q([0-9]+)")


# 記録の規則に反する操作か、読めない記録。message が理由。mailbox の拒否も同じ型で受ける
RecordError = mailbox.MailboxError
now = mailbox.now
_write = mailbox.transaction


def connect(db: Path) -> sqlite3.Connection:
    """版を確かめた記録を開く。記録でない・版が違う file は RecordError。"""
    if not db.is_file():
        raise RecordError(f"記録の file が無い: {db}")
    conn = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
        if row is not None and row[0] == VERSION:
            conn.execute("SELECT 1 FROM driver_rows LIMIT 1")
            missing = set(WRITERS) - set(mailbox.writers(conn))
            if missing:
                raise sqlite3.DatabaseError(f"mailbox の書き込み先が無い: {', '.join(sorted(missing))}")
    except sqlite3.Error as e:
        conn.close()
        raise RecordError(f"goal の記録として読めない ({db}: {e})") from e
    if row is None or row[0] != VERSION:
        conn.close()
        raise RecordError(f"記録の形の版が違う ({db}: {row[0] if row else '版なし'}。読める版は {VERSION})")
    return conn


def create(db: Path, issue_repo: str, cl_repo: str, tracker: str) -> None:
    """goal の mailbox と goal の状態の表を、1 つの file に作る (作りかけの file を置き場に残さないのは mailbox の create が持つ)。"""
    def goal_tables(conn: sqlite3.Connection) -> None:
        for stmt in SCHEMA:
            conn.execute(stmt)
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [("version", VERSION), ("issue_repo", issue_repo), ("cl_repo", cl_repo), ("tracker", tracker)],
        )
        _append(conn, "state", {"state": "合意前"})

    mailbox.create(db, WRITERS, extra=goal_tables)


def _append(conn: sqlite3.Connection, kind: str, body: dict) -> int:
    cur = conn.execute(
        "INSERT INTO driver_rows (at, kind, body) VALUES (?, ?, ?)", (now(), kind, json.dumps(body, ensure_ascii=False))
    )
    return cur.lastrowid


def append(conn: sqlite3.Connection, kind: str, body: dict) -> int:
    """goal の状態の行を書く (goal を進めるセッションだけ)。"""
    with _write(conn):
        return _append(conn, kind, body)


def rows(conn: sqlite3.Connection, kind: str | None = None) -> list[dict]:
    sql = "SELECT id, at, kind, body FROM driver_rows"
    args: list = []
    if kind is not None:
        sql += " WHERE kind = ?"
        args.append(kind)
    return [{"id": i, "at": at, "kind": k, **json.loads(b)} for i, at, k, b in conn.execute(sql + " ORDER BY id", args)]


def _row(m: dict) -> dict:
    """mailbox の message を、この script が出す行の形 (書き手・番号・header の欄・文面の `text`) にする。

    header の `qid`・`to` が文字列でない行は、header を捨てて `malformed` に理由を付けて返す (行は残り、読み手が扱いを決める)。"""
    header = m["header"]
    if not all(isinstance(header.get(k, ""), str) for k in ("qid", "to")):
        header = {"malformed": "header が goal の記録の形でない"}
    return {
        **header, "text": m["body"],
        "table": m["writer"], "id": m["id"], "at": m["at"], "kind": ROW_KIND.get(m["kind"], m["kind"]),
    }


def current_state(conn: sqlite3.Connection) -> str:
    return rows(conn, "state")[-1]["state"]


def _require_keys(body: object, keys: tuple[str, ...], what: str) -> dict:
    if not isinstance(body, dict) or any(k not in body for k in keys):
        raise RecordError(f"{what} の JSON は鍵 {', '.join(keys)} を持つ object にする")
    return {k: body[k] for k in keys}


def set_contract(conn: sqlite3.Connection, contract: object) -> None:
    body = _require_keys(contract, CONTRACT_KEYS, "goal 契約")
    with _write(conn):
        state = current_state(conn)
        if state != "合意前":
            raise RecordError(f"goal 契約は合意前の間だけ書ける (今の状態: {state})。欄を変えるなら取り下げて新しい goal にする")
        _append(conn, "contract", body)


def set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None) -> None:
    with _write(conn):
        _set_state(conn, new, words, reason)


def _set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None) -> None:
    words = words if words and words.strip() else None
    reason = reason if reason and reason.strip() else None
    old = current_state(conn)
    step = TRANSITIONS.get((old, new))
    if step is None:
        raise RecordError(f"{old} から {new} へは進めない")
    name, needs_words = step
    if needs_words and not words:
        raise RecordError(f"{name} には人の言葉 (--words-file) が要る")
    if name == "差し戻し" and not reason:
        raise RecordError("差し戻しには理由 (--reason) が要る")
    if name == "合意" and not rows(conn, "contract"):
        raise RecordError("goal 契約の案が無いまま合意にできない")
    body: dict = {"state": new, "transition": name}
    if words:
        body["words"] = words
    if reason:
        body["reason"] = reason
    _append(conn, "state", body)


def add_question(conn: sqlite3.Connection, question: object) -> str:
    body = _require_keys(question, QUESTION_KEYS, "問い")
    with _write(conn):
        qid = f"Q{len(rows(conn, 'question')) + 1}"
        _append(conn, "question", {"qid": qid, **body})
    return qid


def answer(conn: sqlite3.Connection, qid: str, text: str) -> int:
    """dashboard が人の答えを書く。答えの付いた問いへの答えは、その問いの 2 つ目の答えの行になる。"""
    if not text.strip():
        raise RecordError("答えが空")
    with _write(conn):
        _question(conn, qid)
        return _post_answer(conn, qid, text)


def answer_with_recommendation(conn: sqlite3.Connection, qid: str) -> int:
    """dashboard が、人が「推奨で答える」を押した問いに、推奨の文を逐語で答えの行として書く。"""
    with _write(conn):
        question = _question(conn, qid)
        if not has_recommendation(question):
            raise RecordError(f"問い {qid} には推奨が無い")
        return _post_answer(conn, qid, question["recommendation"])


def has_recommendation(question: dict) -> bool:
    """問いが「推奨で答える」で答えられるか (推奨が空白でない文字列か)。dashboard の画面もこの判定でボタンを出す。"""
    recommendation = question.get("recommendation")
    return isinstance(recommendation, str) and bool(recommendation.strip())


def _post_answer(conn: sqlite3.Connection, qid: str, text: str) -> int:
    return mailbox.post(conn, "dashboard", "driver", "reply", text, {"qid": qid})


def _question(conn: sqlite3.Connection, qid: str) -> dict:
    found = [q for q in rows(conn, "question") if q["qid"] == qid]
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return found[0]


def addressed_to_driver(conn: sqlite3.Connection) -> list[dict]:
    return [_row(m) for m in mailbox.messages(conn, recipient="driver")]


def unread(conn: sqlite3.Connection) -> list[dict]:
    return [_row(m) for m in mailbox.unread(conn, "driver")]


def relay(
    conn: sqlite3.Connection, goal: str, target: tuple[str, int], dest: Path, writer: str, recipient: str, kind: str,
    reply_to: tuple[str, int] | None, header: dict,
) -> str:
    """人の答えの行の本文を別の mailbox へ逐語で写し、出典を header の `source` に置く。写した行の番号を返す。"""
    found = [m for m in mailbox.messages(conn, writer=target[0], recipient="driver") if m["id"] == target[1]]
    qid = _row(found[0]).get("qid") if found else None
    if not qid:
        raise RecordError(f"{target[0]}:{target[1]} は goal を進めるセッションに宛てた人の答えの行でない")
    if "source" in header:
        raise RecordError("header の source は、この操作が答えの出典を置く欄なので渡さない")
    source = {"goal": goal, "question": qid, "row": f"{target[0]}:{target[1]}"}
    reply_ref = f"{reply_to[0]}:{reply_to[1]}" if reply_to is not None else None
    out = mailbox.connect_standalone(dest)
    try:
        with mailbox.transaction(out):
            if writer in mailbox.writers(out):
                for m in mailbox.messages(out, writer=writer):
                    if (m["header"].get("source"), m["to"], m["kind"], m["reply_to"]) == (source, recipient, kind, reply_ref):
                        return f"{writer}:{m['id']}"
            return f"{writer}:{mailbox.post(out, writer, recipient, kind, found[0]['body'], {**header, 'source': source}, reply_to)}"
    finally:
        out.close()


def driver_ack(conn: sqlite3.Connection, targets: list[tuple[str, int]]) -> None:
    mailbox.ack(conn, "driver", targets)


def request_row(conn: sqlite3.Connection, rid: int) -> dict:
    found = [m for m in mailbox.messages(conn, writer="driver") if m["id"] == rid]
    if not found:
        raise RecordError(f"依頼の行 {rid} が無い")
    return _row(found[0])


def readable_request(conn: sqlite3.Connection, rid: int) -> dict:
    """対話用のセッションが受け取れる依頼の行。header の形が違う依頼は RecordError (読んだことにも、応えたことにもしない)。"""
    r = request_row(conn, rid)
    if "malformed" in r:
        raise RecordError(f"依頼の行 {rid} は受け取れない ({r['malformed']})")
    return r


def dialog_ack(conn: sqlite3.Connection, rid: int) -> None:
    with _write(conn):
        readable_request(conn, rid)
        mailbox.ack(conn, "dialog", [("driver", rid)])


def notice(conn: sqlite3.Connection, rid: int, qid: str | None, text: str) -> int:
    if not text.strip():
        raise RecordError("知らせが空")
    header: dict = {"request": rid}
    with _write(conn):
        readable_request(conn, rid)
        if qid:
            _question(conn, qid)
            header["qid"] = qid
        return mailbox.post(conn, "dialog", "driver", "notice", text, header)


def summarize(conn: sqlite3.Connection) -> dict:
    """行から記録の今の姿を組み立てる (dashboard と `driver show` が使う)。"""
    meta = dict(conn.execute("SELECT key, value FROM meta"))
    driver_acks = mailbox.acknowledged(conn, "driver")
    dialog_acks = mailbox.acknowledged(conn, "dialog")
    answers: dict[str, list[dict]] = {}
    for r in addressed_to_driver(conn):
        if r.get("qid"):
            answers.setdefault(r["qid"], []).append({
                "via": r["table"], "row": r["id"], "at": r["at"], "text": r["text"],
                "acknowledged": (r["table"], r["id"]) in driver_acks,
            })
    issues: dict[str, bool] = {}
    for r in rows(conn, "issue"):
        issues[r["ref"]] = r["op"] == "add"
    states = rows(conn, "state")
    contracts = rows(conn, "contract")
    return {
        "version": meta["version"],
        "issue_repo": meta["issue_repo"],
        "cl_repo": meta["cl_repo"],
        "tracker": meta["tracker"],
        "state": states[-1]["state"],
        "state_history": states,
        "contract": contracts[-1] if contracts else None,
        "issues": [ref for ref, on in issues.items() if on],
        "issue_changes": rows(conn, "issue"),
        "questions": [{**q, "answers": answers.get(q["qid"], [])} for q in rows(conn, "question")],
        "requests": [
            {**_row(m), "acknowledged": ("driver", m["id"]) in dialog_acks} for m in mailbox.messages(conn, writer="driver")
        ],
        "notices": [
            {**_row(m), "acknowledged": ("dialog", m["id"]) in driver_acks} for m in mailbox.messages(conn, writer="dialog")
        ],
        "evidence": rows(conn, "evidence"),
        "events": rows(conn, "event"),
    }


def list_records(root: Path) -> list[dict]:
    out = []
    for path in sorted(root.glob("*/*.db")):
        try:
            conn = connect(path)
        except RecordError as e:
            out.append({"path": str(path), "unreadable": str(e)})
            continue
        try:
            out.append({"path": str(path), "state": current_state(conn)})
        except (sqlite3.Error, IndexError) as e:
            out.append({"path": str(path), "unreadable": f"goal の記録として読めない ({path}: {e})"})
        finally:
            conn.close()
    return out


def _signal_text(m: dict) -> str:
    qid = _row(m).get("qid")
    return f"{qid} への答え" if qid else "知らせ"


def watch(db: Path, interval: float) -> int:
    return mailbox.watch(db, "driver", interval, connect=connect, describe=_signal_text)


def wait_ack(db: Path, rid: int, timeout: float, interval: float = 1.0) -> bool:
    return mailbox.wait_ack(db, "driver", rid, timeout, interval, connect=connect)


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RecordError(f"JSON の file を読めない ({path}: {e})") from e


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise RecordError(f"file を読めない ({path}: {e})") from e


def _ack_target(s: str) -> tuple[str, int]:
    m = re.fullmatch(r"(dashboard|dialog):([0-9]+)", s)
    if not m:
        raise argparse.ArgumentTypeError(f"<dashboard|dialog>:<行の番号> の形にする: {s}")
    return m.group(1), int(m.group(2))


def _issue_ref(s: str) -> str:
    if not ISSUE_REF_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"<置き場>#<N> の形にする: {s}")
    return s


def _qid(s: str) -> str:
    if not QUESTION_ID_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"Q<n> の形にする: {s}")
    return s


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    roles = p.add_subparsers(dest="role", required=True)

    d = roles.add_parser("driver").add_subparsers(dest="cmd", required=True)
    c = d.add_parser("create")
    c.add_argument("db", type=Path)
    c.add_argument("--issue-repo", required=True)
    c.add_argument("--cl-repo", required=True)
    c.add_argument("--tracker", required=True, choices=TRACKERS)
    for name in ("contract", "question", "evidence"):
        s = d.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--file", required=True)
    s = d.add_parser("state")
    s.add_argument("db", type=Path)
    s.add_argument("state", choices=STATES)
    s.add_argument("--words-file")
    s.add_argument("--reason")
    s = d.add_parser("issue")
    s.add_argument("db", type=Path)
    s.add_argument("op", choices=("add", "remove"))
    s.add_argument("ref", type=_issue_ref)
    s.add_argument("--reason", required=True)
    s = d.add_parser("request")
    s.add_argument("db", type=Path)
    s.add_argument("--to", required=True)
    s.add_argument("--file", required=True)
    s = d.add_parser("event")
    s.add_argument("db", type=Path)
    s.add_argument("--text", required=True)
    for name in ("unread", "show"):
        d.add_parser(name).add_argument("db", type=Path)
    s = d.add_parser("ack")
    s.add_argument("db", type=Path)
    s.add_argument("targets", nargs="+", type=_ack_target)
    s = d.add_parser("relay")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_ack_target)
    s.add_argument("--mailbox", required=True, type=Path)
    s.add_argument("--from", dest="writer", required=True)
    s.add_argument("--to", required=True)
    s.add_argument("--kind", required=True, choices=("notice", "reply"))
    s.add_argument("--reply-to", type=mailbox.message_ref)
    s.add_argument("--header-file")
    s = d.add_parser("watch")
    s.add_argument("db", type=Path)
    s.add_argument("--interval", type=float, default=2.0)
    s = d.add_parser("wait-ack")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    s.add_argument("--timeout", type=float, required=True)
    d.add_parser("list").add_argument("root", type=Path)

    g = roles.add_parser("dialog").add_subparsers(dest="cmd", required=True)
    for name in ("read", "ack"):
        s = g.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("request", type=int)
    s = g.add_parser("notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--question", type=_qid)
    s.add_argument("--file", required=True)
    return p.parse_args(argv)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run(a: argparse.Namespace) -> int:
    if a.role == "driver" and a.cmd == "create":
        create(a.db, a.issue_repo, a.cl_repo, a.tracker)
        return 0
    if a.role == "driver" and a.cmd == "list":
        for r in list_records(a.root):
            print(json.dumps(r, ensure_ascii=False))
        return 0
    if a.role == "driver" and a.cmd == "watch":
        return watch(a.db, a.interval)
    if a.role == "driver" and a.cmd == "wait-ack":
        return 0 if wait_ack(a.db, a.request, a.timeout) else 3
    conn = connect(a.db)
    try:
        if a.role == "dialog":
            if a.cmd == "read":
                r = readable_request(conn, a.request)
                _print_json({"to": r.get("to"), "text": r["text"]})
            elif a.cmd == "ack":
                dialog_ack(conn, a.request)
            else:
                print(notice(conn, a.request, a.question, _read_text(a.file)))
            return 0
        if a.cmd == "contract":
            set_contract(conn, _read_json(a.file))
        elif a.cmd == "state":
            words = _read_text(a.words_file) if a.words_file else None
            set_state(conn, a.state, words, a.reason)
        elif a.cmd == "issue":
            append(conn, "issue", {"op": a.op, "ref": a.ref, "reason": a.reason})
        elif a.cmd == "question":
            print(add_question(conn, _read_json(a.file)))
        elif a.cmd == "request":
            print(mailbox.post(conn, "driver", "dialog", "request", _read_text(a.file), {"to": a.to}))
        elif a.cmd == "evidence":
            append(conn, "evidence", _require_keys(_read_json(a.file), EVIDENCE_KEYS, "証拠"))
        elif a.cmd == "event":
            append(conn, "event", {"text": a.text})
        elif a.cmd == "unread":
            _print_json(unread(conn))
        elif a.cmd == "ack":
            driver_ack(conn, a.targets)
        elif a.cmd == "relay":
            header = _read_json(a.header_file) if a.header_file else {}
            if not isinstance(header, dict):
                raise RecordError(f"header は JSON の object にする ({a.header_file})")
            print(relay(conn, a.db.stem, a.target, a.mailbox, a.writer, a.to, a.kind, a.reply_to, header))
        elif a.cmd == "show":
            _print_json(summarize(conn))
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except RecordError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
