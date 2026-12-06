#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""merge された CL の説明文から、人が判断する件を取り出して数える。

tracker の CLI (gh / glab) はこの script の外で撃つ。この script が出すのは取得コマンドまでで、
`count` は呼び出し元が取得の JSON 出力をそのまま保存した file を入力にする。窓は 2 つで、観測窓
[since, until) と、直前の同じ長さの窓 [since - (until - since), since)。

- `command --tracker <gh|glab> --repo <CL 置き場> --since <ISO 8601> --until <ISO 8601> --limit <L> [--page <P>]`:
  2 つの窓を合わせた範囲で merge された CL を本文つきで一覧する取得コマンドを 1 行出す。gh は merge の日付で
  絞り込み、`--limit` 件まで取る。glab は絞り込まず、merge の新しい順の 1 page (100 件。GitLab の API の上限) を
  取り、`--page` (既定 1) で page を選ぶ (窓の判定は `count` が merge の時刻で行う)。`--limit` は gh だけに効く
- `count <取得結果の file>... --since <ISO 8601> --until <ISO 8601> --limit <L>`: file (glab は page 1 から順に
  並べる) を検査し、CL を merge の時刻 (gh `mergedAt` / glab `merged_at`) で窓に分け、説明文 (gh `body` /
  glab `description`。null は空) から件を取り出して JSON を stdout へ出す。同じ url の CL は 1 本に数える
  (page 送りの間に merge された CL で page がずれると、同じ CL が 2 つの page に出る)。
  `meta.observed` と `meta.previous` は窓ごとの `since`・`until`・`cls` (CL の本数)・`items` (件の数)・
  `items_per_cl` (CL 1 本あたりの件の数。CL が 0 本なら null)。`meta.unread_subsections` は数えなかった
  見出しの一覧 (`window`・`cl`・`heading`)。`meta.missing_merged_at` は merge の時刻が無いか読めず、どちらの
  窓にも入れなかった CL の参照 (`number` と `url`) の一覧。`items` は観測窓の CL の件だけで、1 件ごとに `cl`
  (`number` と `url`)・`merged_at`・`kind` (`pending` / `answered`)・`number`・`text`・`answer`・`source`

件の取り出しの規則: 説明文の `## 人が判断すること` だけの行か、その直後が空白・括弧 (`(` / `（`) の行から
次の `## ` 見出しの前までを節とする。節の中の行頭 (字下げ無し) の `<数字>. ` で始まる行を件の始まりとし、件の本文は次の件か見出し
(`#` 1〜6 個と空白で始まる行) の前までの逐語 (末尾の空行は除く)。`### 人が答えた件` で始まる `### ` 見出し
(後ろに語が続くものを含む) より前の件は `pending`、その下の件は `answered`。`##`・`###` でない見出しの下の件は、
次の `### ` 見出しまで数えない。`answer` と `source` は件の中の `- 人の答え` / `- 出典`
で始まる箇条の、最初の `:` か `：` の後ろの逐語。箇条で書かれていないときと、`:` の後ろが空のときは null で、
人の答えと出典は件の `text` の中 (件の行の中・次の行など) に書かれていることがある。

終了コード: 0 は出力し終えた。2 は取り直す — stdout に何も出さず、stderr に `取り直す: <理由>` を 1 行出す。
1 は引数の誤り (stderr に `error: <理由>`。取り直さない)。

invariant:

1. 人が判断する件を持たない CL も窓の CL の本数に数える (0 件の CL を分母から落とさない)
2. code fence (```) の中の行は見出しにも件にも、人の答え・出典の箇条にも数えない
3. `### 人が答えた件` で始まらない `### ` 見出しの下の件は数えず、その見出しを `meta.unread_subsections` に出す。
   節の中の `##`・`###` でない見出しも同じ一覧に出し、その下の件も数えない
4. `count` は、file が読めない・JSON の配列でない・要素が gh の形 (number,url,mergedAt,body) か glab の形
   (iid,web_url,merged_at,description) の鍵を欠く (file の形は最初の要素で決め、残りの要素もその形を持つ)・
   gh の file の件数が --limit に届いた (gh は超えた分を黙って
   打ち切る) ときは exit 2 で終え、何も出力しない。glab で最後の file が 100 件ちょうどで、その中の最古の
   merge の時刻が直前の窓の始まり以降 (次の page に窓の CL が残りうる) のときも exit 2 で、stderr に
   `取り直す: 次の page (--page <file の数 + 1>) を取り、file を足して count し直す` を出す
5. merge の時刻が無いか読めない CL は取り直しにせず、窓に入れずに `meta.missing_merged_at` に出す (黙って落とさない)
6. 追認か覆したかは判定しない (人の答えは逐語で渡す)
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

SECTION = re.compile(r"^## 人が判断すること(?:$|[\s(（])")
ANSWERED = "### 人が答えた件"
FORMS = {
    "gh": ("number", "url", "mergedAt", "body"),
    "glab": ("iid", "web_url", "merged_at", "description"),
}
GLAB_PAGE = 100
ITEM = re.compile(r"^(\d+)\. ")
HEADING = re.compile(r"^#{1,6} ")
ANSWER = re.compile(r"^\s*- 人の答え[^:：]*[:：]\s*(.*?)\s*$")
SOURCE = re.compile(r"^\s*- 出典[^:：]*[:：]\s*(.*?)\s*$")


class Refetch(Exception):
    """取得結果の file が使えない。message が取り直す理由。"""


def _time(value: str) -> datetime:
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError(f"時差の無い時刻 {value}")
    return t


def windows(since: str, until: str) -> dict[str, tuple[datetime, datetime]]:
    s, u = _time(since), _time(until)
    if u <= s:
        raise ValueError("--until が --since より後でない")
    return {"observed": (s, u), "previous": (s - (u - s), s)}


def command(tracker: str, repo: str, since: str, until: str, limit: int, page: int) -> str:
    start, end = windows(since, until)["previous"][0], _time(until)
    if tracker == "gh":
        search = f"merged:{start.astimezone(UTC).date()}..{end.astimezone(UTC).date()}"
        return (f"gh pr list -R {shlex.quote(repo)} --state merged --search {shlex.quote(search)}"
                f" --limit {limit} --json number,url,mergedAt,body")
    return (f"glab mr list -R {shlex.quote(repo)} --merged --order merged_at --sort desc"
            f" --per-page {GLAB_PAGE} --page {page} --output json")


def _field(line: str, pattern: re.Pattern[str]) -> str | None:
    m = pattern.match(line)
    return (m[1] or None) if m else None


def extract(body: str) -> tuple[list[dict], list[str]]:
    """説明文から件と、数えなかった小見出しを取り出す。"""
    items: list[dict] = []
    unread: list[str] = []
    in_section = in_fence = False
    kind: str | None = None
    current: dict | None = None
    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            if current is not None:
                current["lines"].append(line)
            continue
        if not in_fence:
            if line.startswith("## "):
                current = None
                in_section = bool(SECTION.match(line))
                kind = "pending" if in_section else None
                continue
            if not in_section:
                continue
            if line.startswith("### "):
                current = None
                kind = "answered" if line.startswith(ANSWERED) else None
                if kind is None:
                    unread.append(line.rstrip())
                continue
            if HEADING.match(line):
                current = None
                kind = None
                unread.append(line.rstrip())
                continue
            m = ITEM.match(line)
            if m:
                current = None
                if kind is not None:
                    current = {"kind": kind, "number": int(m[1]), "lines": [], "answer": None, "source": None}
                    items.append(current)
            if current is not None:
                for key, pattern in (("answer", ANSWER), ("source", SOURCE)):
                    if current[key] is None:
                        current[key] = _field(line, pattern)
        if current is not None:
            current["lines"].append(line)
    for item in items:
        item["text"] = "\n".join(item.pop("lines")).rstrip("\n").rstrip()
    return items, unread


def _load(paths: list[Path], limit: int, start: datetime) -> tuple[list[tuple[dict, datetime, str, str]], list[dict]]:
    """file を読み、窓に分ける CL と、merge の時刻を読めない CL の参照を返す。start は直前の窓の始まり。"""
    cls: dict[str, tuple[dict, datetime, str, str]] = {}
    missing: dict[str, dict] = {}
    for n, path in enumerate(paths, 1):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            raise Refetch(f"JSON として読めない ({path}: {e})") from e
        if not isinstance(data, list):
            raise Refetch(f"CL の配列でない ({path})")
        times: list[datetime] = []
        tracker: str | None = None
        for c in data:
            name = next((t for t, k in FORMS.items() if isinstance(c, dict) and all(x in c for x in k)), None)
            tracker = tracker or name
            if name is None or name != tracker:
                raise Refetch(f"gh の形 ({','.join(FORMS['gh'])}) か glab の形 ({','.join(FORMS['glab'])}) の鍵を欠く要素がある ({path})")
            number, url, merged, body = (c[k] for k in FORMS[tracker])
            ref = {"number": number, "url": url}
            try:
                merged_at = _time(merged)
            except (TypeError, ValueError):
                missing[url] = ref
                continue
            times.append(merged_at)
            cls[url] = (ref, merged_at, merged, body or "")
        if tracker == "gh" and len(data) >= limit:
            raise Refetch(f"件数 {len(data)} が --limit {limit} に届いた — --limit を上げて取り直す ({path})")
        if tracker == "glab" and n == len(paths) and len(data) == GLAB_PAGE and (not times or min(times) >= start):
            raise Refetch(f"次の page (--page {n + 1}) を取り、file を足して count し直す ({path})")
    return list(cls.values()), list(missing.values())


def count(paths: list[Path], since: str, until: str, limit: int) -> dict:
    wins = windows(since, until)
    loaded, missing = _load(paths, limit, wins["previous"][0])
    meta = {name: {"since": s.isoformat(), "until": u.isoformat(), "cls": 0, "items": 0} for name, (s, u) in wins.items()}
    unread_all: list[dict] = []
    items_out: list[dict] = []
    for ref, merged_at, merged_raw, body in loaded:
        name = next((n for n, (s, u) in wins.items() if s <= merged_at < u), None)
        if name is None:
            continue
        items, unread = extract(body)
        meta[name]["cls"] += 1
        meta[name]["items"] += len(items)
        unread_all += [{"window": name, "cl": ref, "heading": h} for h in unread]
        if name == "observed":
            items_out += [{"cl": ref, "merged_at": merged_raw, **i} for i in items]
    for m in meta.values():
        m["items_per_cl"] = round(m["items"] / m["cls"], 2) if m["cls"] else None
    return {"meta": {**meta, "unread_subsections": unread_all, "missing_merged_at": missing}, "items": items_out}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.exit(1, f"error: {message}\n")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = _Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("command", help="2 つの窓に merge された CL を一覧する取得コマンドを出す")
    c.add_argument("--tracker", choices=sorted(FORMS), required=True)
    c.add_argument("--repo", required=True)
    c.add_argument("--page", type=int, default=1, help="glab で取る page (1 から)")
    n = sub.add_parser("count", help="取得結果の file から人が判断する件を取り出して数える")
    n.add_argument("file", type=Path, nargs="+")
    for s in (c, n):
        s.add_argument("--since", required=True)
        s.add_argument("--until", required=True)
        s.add_argument("--limit", type=int, required=True)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        windows(args.since, args.until)
    except ValueError as e:
        print(f"error: 観測窓が読めない: {e}", file=sys.stderr)
        return 1
    if args.cmd == "command":
        print(command(args.tracker, args.repo, args.since, args.until, args.limit, args.page))
        return 0
    try:
        result = count(args.file, args.since, args.until, args.limit)
    except Refetch as e:
        print(f"取り直す: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
