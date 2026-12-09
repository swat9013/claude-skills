#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""issue の取得結果から、振り分けと反映の条件に使う label とコメントの事実を抜き出す。

usage: triage-facts.py <正規化した取得結果の file> [--root <対象 repo の root>] [--open-issues <open issue の一覧の file>]
       triage-facts.py --record <着けた状態> <本文の file>

入力は `issue-tracker-operations` の `scripts/issue-fetch.py read` の出力 (共通の鍵の JSON) を保存した file。
label の綴りは `<root>/docs/agents/triage-labels.md` の表の行 (1 列目に名前 (backtick は任意)、2 列目に backtick で囲んだ綴り) から引く
(`--root` の既定は cwd)。file が無いか表の行が 1 つも無ければ、どの label も名前をそのまま綴りにする。表があるときは、
表に行の無い既定の label (5 つの状態の label と `wontfix`) を名前どおりの綴りで読み、行の無い repo が足す label
(`needs-grilling`・`tracking-issue`) は無いものとする。

`--open-issues` は open issue の一覧 (gh の `number` か glab の `iid` を持つ object の配列) を保存した file。裁定が待つとした
依存先が close したかを、番号がこの一覧に無いことで決める。`--record` は、着けた状態 (状態の label の名前か `closed`) と
本文の file から裁定の記録の 2 行を出して終える (裁定のコメントの末尾にそのまま付けるため)。

裁定のコメントは、1 行目が `VERDICT_FIRST_LINES` のどれかで始まるコメント。裁定の記録は、そのコメントの中で行頭が
`裁定が着けた状態:` と `裁定の時の本文:` の 2 行。最後の裁定は、記録の 2 行を両方持つ裁定のコメントのうち最も新しいもの。

## 出力 (stdout に JSON)

- `labels_declaration`: `読めた` / `読めず (既定の名前)`
- `tracking_issue`: `tracking-issue` に当たる label が付いているか
- `state_labels`: 付いている状態の label の名前 (`needs-triage`・`needs-info`・`needs-grilling`・`ready-for-agent`・
  `ready-for-human` の順)
- `only_ready_for_agent`: 状態の label が `ready-for-agent` だけか
- `overturned_comments`: 1 行目が `覆した判断:` で始まるコメントの位置 (`index` は入力の comments の 0 始まり、
  `author`・`created_at` を添える)
- `grilling_handoff_comment`: 1 行目が深掘りの手順コメントの固定の文字列と同じコメントがあるか
- `needs_grilling_label`: `needs-grilling` に当たる label の綴り。表があって行が無ければ null
- `waiting_comments`: 1 行目が `前提待ち:` で始まるコメント (古い順)。`index`・`author`・`created_at` と、1 行目
  (`first_line`) と、2 行目が `裁定の前の label:` で始まればその後ろの値 (`label_before`。無いか値が空なら null) を添える
- `body_hash`: 今の本文の要約値 (`sha256:<16 桁>`。改行を LF に揃え、前後の空白を除いてから取る)
- `last_verdict`: 最後の裁定。無ければ null。`index`・`created_at`・着けた状態 (`state`)・`body_hash` と、裁定が待つとした
  依存先 (`waiting_for`。そのコメントの 1 行目が `前提待ち:` ならその後ろの参照の配列、でなければ空)
- `changes`: 最後の裁定の後の変化。`裁定のコメントなし` (最後の裁定が無い)・`コメント` (後に裁定のコメントでないコメントか、
  1 行目が `覆した判断:` のコメントがある)・
  `本文` (要約値が違う)・`label` (`state_labels` が着けた状態だけでない)・`依存先の close` (待つとした `#<N>` が一覧に無い)・
  `判定できない` (待つとした依存先があるのに一覧が渡されないか、置き場をまたぐ参照で一覧から決まらない)
- `judge_unnamed`: `changes` が空でないか (番号を名指さない triage が裁くか)

## 終了コード

- 0: 出力した
- 2: `--record` の着けた状態が状態の label の名前か `closed` でないか、入力の file を読めないか、`number`・`body`・`labels`・`comments` の鍵を欠くか、1 列目が既知の名前の表の行を読めないか、
  open issue の一覧の file を読めないか番号の無い要素を持つ。stdout に何も出さない

invariant:

1. 状態の label は宣言の綴りで照らし、名前で出す
2. 宣言が無いときは、どの label も名前をそのまま綴りにする
3. 入力が `number`・`body`・`labels`・`comments` の鍵を欠けば exit 2 で終える
4. 1 列目が既知の名前なのに読めない表の行があれば exit 2 で終える (その label が黙って抜けるため)
5. `waiting_comments` の `label_before` は 2 行目の `裁定の前の label:` の後ろだけから読み、無いか値が空なら null にする
6. `STATE_LABELS` は `issue-tracker-operations` の `references/state-label.md` の状態の label の写し
7. 変化を決められないとき (`判定できない`) は裁く側へ倒し、`judge_unnamed` を false にしない
8. `--record` の `裁定の時の本文:` の値と `body_hash` は、同じ本文なら改行の綴り (CRLF / LF) と前後の空白によらず一致する
9. `--record` は着けた状態が状態の label の名前か `closed` でなければ exit 2 で終える (綴りの崩れた記録は最後の裁定に読まれない)
10. 記録の行は、コメントの中で鍵で始まる最後の行から読む (本文の途中に引用された行を読まない)
11. 最後の裁定より後にある 1 行目が `覆した判断:` のコメントは、`コメント` の変化に数える (人が裁定を覆したので、裁き直す)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

STATE_LABELS = ("needs-triage", "needs-info", "needs-grilling", "ready-for-agent", "ready-for-human")
DEFAULT_NAMES = ("needs-triage", "needs-info", "ready-for-agent", "ready-for-human", "wontfix")
REPO_LOCAL_NAMES = ("needs-grilling", "tracking-issue")
OVERTURNED = "覆した判断:"
WAITING = "前提待ち:"
LABEL_BEFORE = "裁定の前の label:"
VERDICT = "裁定:"
NORM_DRAFT = "規範の文案:"
# references/grilling-handoff.md の雛形の 1 行目
GRILLING_HANDOFF = "深掘りのセッションへの手順 (issue の仕様ではない)"
VERDICT_FIRST_LINES = (VERDICT, WAITING, OVERTURNED, NORM_DRAFT, GRILLING_HANDOFF)
RECORDED_STATE = "裁定が着けた状態:"
RECORDED_BODY = "裁定の時の本文:"
ROW = re.compile(
    r"^\|\s*`?(" + "|".join(re.escape(n) for n in (*DEFAULT_NAMES, *REPO_LOCAL_NAMES)) + r")`?\s*\|\s*`([^`]+)`\s*\|"
)
KNOWN_ROW = re.compile(r"^\|\s*`?(" + "|".join(re.escape(n) for n in (*DEFAULT_NAMES, *REPO_LOCAL_NAMES)) + r")`?\s*\|")


class Unusable(Exception):
    """入力か宣言が使えない。exit 2 で返す。"""


def declared_labels(root: Path) -> dict[str, str] | None:
    path = root / "docs" / "agents" / "triage-labels.md"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    rows = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            rows[m[1]] = m[2]
        elif KNOWN_ROW.match(line):
            raise Unusable(f"{path} の表の行を読めない: {line}")
    return rows or None


def first_line(body: str) -> str:
    return (body or "").lstrip().splitlines()[0].strip() if (body or "").strip() else ""


def label_before(body: str) -> str | None:
    lines = (body or "").lstrip().splitlines()
    second = lines[1].strip() if len(lines) > 1 else ""
    value = second.removeprefix(LABEL_BEFORE).strip() if second.startswith(LABEL_BEFORE) else ""
    return value or None


def body_hash(body: str) -> str:
    text = (body or "").replace("\r\n", "\n").strip()
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def record(body: str, key: str) -> str | None:
    for line in reversed((body or "").splitlines()):
        if line.strip().startswith(key):
            return line.strip().removeprefix(key).strip() or None
    return None


def is_verdict(body: str) -> bool:
    return first_line(body).startswith(VERDICT_FIRST_LINES)


def last_verdict(comments: list[dict]) -> dict | None:
    for i in range(len(comments) - 1, -1, -1):
        body = comments[i].get("body", "")
        state, recorded_body = record(body, RECORDED_STATE), record(body, RECORDED_BODY)
        if is_verdict(body) and state and recorded_body:
            head = first_line(body)
            refs = head.removeprefix(WAITING).split(",") if head.startswith(WAITING) else []
            return {
                "index": i, "created_at": comments[i].get("created_at"), "state": state, "body_hash": recorded_body,
                "waiting_for": [r.strip() for r in refs if r.strip()],
            }
    return None


def changes(issue: dict, states: list[str], last: dict | None, open_numbers: set[int] | None) -> list[str]:
    if last is None:
        return ["裁定のコメントなし"]
    found = []
    after = [first_line(c.get("body", "")) for c in issue["comments"][last["index"] + 1 :]]
    if any(not head.startswith(VERDICT_FIRST_LINES) or head.startswith(OVERTURNED) for head in after):
        found.append("コメント")
    if body_hash(issue["body"]) != last["body_hash"]:
        found.append("本文")
    if states != [last["state"]]:
        found.append("label")
    local = [r for r in last["waiting_for"] if re.fullmatch(r"#\d+", r)]
    if open_numbers is not None and any(int(r[1:]) not in open_numbers for r in local):
        found.append("依存先の close")
    if last["waiting_for"] and (open_numbers is None or len(local) < len(last["waiting_for"])):
        found.append("判定できない")
    return found


def facts(issue: dict, declared: dict[str, str] | None, open_numbers: set[int] | None) -> dict:
    if declared is None:
        names = {n: n for n in (*DEFAULT_NAMES, *REPO_LOCAL_NAMES)}
    else:
        names = {**{n: n for n in DEFAULT_NAMES}, **declared}
    attached = set(issue["labels"])
    states = [n for n in STATE_LABELS if n in names and names[n] in attached]
    comments = issue["comments"]
    last = last_verdict(comments)
    found = changes(issue, states, last, open_numbers)
    return {
        "labels_declaration": "読めた" if declared is not None else "読めず (既定の名前)",
        "tracking_issue": "tracking-issue" in names and names["tracking-issue"] in attached,
        "state_labels": states,
        "only_ready_for_agent": states == ["ready-for-agent"],
        "overturned_comments": [
            {"index": i, "author": c.get("author"), "created_at": c.get("created_at")}
            for i, c in enumerate(comments)
            if first_line(c.get("body", "")).startswith(OVERTURNED)
        ],
        "grilling_handoff_comment": any(first_line(c.get("body", "")) == GRILLING_HANDOFF for c in comments),
        "needs_grilling_label": names.get("needs-grilling"),
        "waiting_comments": [
            {
                "index": i, "author": c.get("author"), "created_at": c.get("created_at"),
                "first_line": first_line(c.get("body", "")), "label_before": label_before(c.get("body", "")),
            }
            for i, c in enumerate(comments)
            if first_line(c.get("body", "")).startswith(WAITING)
        ],
        "body_hash": body_hash(issue["body"]),
        "last_verdict": last,
        "changes": found,
        "judge_unnamed": bool(found),
    }


def open_issue_numbers(path: Path) -> set[int]:
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise Unusable(f"{path} ({e})") from e
    numbers = [i.get("number", i.get("iid")) if isinstance(i, dict) else None for i in items] if isinstance(items, list) else [None]
    if any(not isinstance(n, int) for n in numbers):
        raise Unusable(f"{path} は number か iid を持つ object の配列でない")
    return set(numbers)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", type=Path, nargs="?", help="issue-fetch.py read の出力を保存した file")
    p.add_argument("--root", type=Path, default=None, help="対象 repo の root (既定は cwd)")
    p.add_argument("--open-issues", type=Path, default=None, help="open issue の一覧 (number か iid の配列) の file")
    p.add_argument("--record", nargs=2, metavar=("STATE", "BODY_FILE"), default=None,
                   help="着けた状態と本文の file から裁定の記録の 2 行を出して終える")
    args = p.parse_args(argv)
    if (args.file is None) == (args.record is None):
        p.error("取得結果の file か --record のどちらか 1 つを渡す")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.record is not None:
        state, path = args.record
        if state not in (*STATE_LABELS, "closed"):
            print(f"着けた状態が状態の label の名前か closed でない: {state}", file=sys.stderr)
            return 2
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(f"読めない: {path} ({e})", file=sys.stderr)
            return 2
        print(f"{RECORDED_STATE} {state}\n{RECORDED_BODY} {body_hash(text)}")
        return 0
    try:
        issue = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"読めない: {args.file} ({e})", file=sys.stderr)
        return 2
    if not isinstance(issue, dict) or any(k not in issue for k in ("number", "body", "labels", "comments")):
        print(f"読めない: {args.file} は number・body・labels・comments の鍵を持つ object でない", file=sys.stderr)
        return 2
    try:
        declared = declared_labels(args.root or Path.cwd())
        open_numbers = open_issue_numbers(args.open_issues) if args.open_issues is not None else None
    except Unusable as e:
        print(f"読めない: {e}", file=sys.stderr)
        return 2
    print(json.dumps(facts(issue, declared, open_numbers), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
