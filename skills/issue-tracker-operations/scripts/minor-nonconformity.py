#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""窓の中の軽微な不適合を、gh か glab の出力を保存した file から集める。

gh と glab はこの script の外で撃つ。script の中の gh は sandbox の除外指定に当たらないので、呼び出し元が
出力を file に保存し、この script はその file を入力にする。取得のコマンドと出力の読み方は
`references/minor-nonconformity.md`。

usage: minor-nonconformity.py collect --merged <file> --wontfix <file> --upstream <file>
           --issue-repo <issue 置き場> --cl-repo <CL 置き場> --limit <L> [--until <ISO 8601>]

- `--merged`: 既定 branch へ merge された CL の一覧 (gh: number,body,mergedAt,url / glab: iid,description,merged_at,web_url)
- `--wontfix`: `wontfix` で閉じた issue の一覧 (gh: number,title,closedAt,url / glab: iid,title,closed_at,web_url)
- `--upstream`: 上流の課題の issue の一覧。open と close 済みの両方 (gh: number,body / glab: iid,description)
- 窓は `--until` (既定は今の UTC) の 8 週前 (`WINDOW_WEEKS`)から `--until` まで。CL は merge、issue は close の日時で数える

## 出力

stdout に JSON 1 つ。

- `window`: `since` と `until`
- `items`: CL の説明文の節 (見出し `軽微な不適合`) の行 1 件。`ref` `url` `at` `criterion` `location` `observed`
- `wontfix`: 窓の中で `wontfix` で閉じた issue。`ref` `url` `at` `title`。当てた基準は裁定のコメントにあるので、使う側が読む
- `malformed`: 節の中で書式に合わない箇条の行と、見出しの語が `軽微な不適合` を含むのに一致しない見出しの行。`ref` `url` `line`。items に数えない
- `excluded`: 上流の課題の issue が節 `説明する軽微な不適合` で挙げたため、items と wontfix から除いた ref

`ref` は置き場付きの番号。CL は `<CL 置き場>#<N>` (glab の merge request は `<CL 置き場>!<N>`)、issue は `<issue 置き場>#<N>`。

## 終了コード

0 は出力した。2 は引き直す — stdout に何も出さず、stderr に `引き直す: <理由>` を 1 行出す。

invariant:

1. どの file も、件数が --limit に届いたら判定せずに exit 2 で終える (超えた分は gh が黙って打ち切る)
2. JSON として読めない・必要な鍵が無い file は exit 2 で終える
3. 見出しの語が `軽微な不適合` の節は、その見出しから次の同レベル以上の見出しの直前まで。fenced block の中は見出しにも行にも数えない。
   節の中で、最後の箇条の行 (行頭が `- ` `* ` `+ ` `<数字>. `) より後に空行を挟んで続く段落の行 (attribution の trailer など) だけが
   節の外で、それ以外の空行でない行は節の行
4. 節の行のうち書式に合わないもの (書式に合わない箇条の行、導入文・箇条の間の段落・折り返し・`---`・HTML コメントなど箇条でない行) は
   malformed に出し、items に数えない。箇条の行が 1 つも無い節は、空行でない行すべてが malformed。見出しの語が `軽微な不適合` で始まり、
   その直後が語の続きでない (空白・括弧・記号) のに一致しない見出し (`## 軽微な不適合 (2 件)` など) は、その見出しの行を malformed に出す。
   `## 軽微な不適合の集計の読み方を直す` のように語を含むだけの見出しは出さない
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

WINDOW_WEEKS = 8
SECTION = "軽微な不適合"
UPSTREAM_SECTION = "説明する軽微な不適合"
LINE = re.compile(r"^- 基準: (?P<criterion>.+?) / 場所: (?P<location>.+?) / 見たこと: (?P<observed>.+)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BROKEN_HEADING = re.compile(rf"^{SECTION}(?!\w)")  # 語の直後が空白・括弧・記号。語の続きなら別の見出し
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+\.)\s")
REF = re.compile(r"(?<![\w/.-])(?P<repo>[\w.-]+(?:/[\w.-]+)+)?(?P<sep>[#!])(?P<n>\d+)(?!\d)")

# gh と glab で鍵が違う。番号の鍵で形を見分ける
KEYS = {
    "gh": {"num": "number", "title": "title", "body": "body", "merged": "mergedAt", "closed": "closedAt", "url": "url"},
    "glab": {"num": "iid", "title": "title", "body": "description", "merged": "merged_at", "closed": "closed_at", "url": "web_url"},
}
CL_SEP = {"gh": "#", "glab": "!"}  # glab の merge request は `!<番号>`


class Refetch(Exception):
    """入力の file が判定に使えない。message が引き直す理由。"""


def load(path: Path, needs: tuple[str, ...], limit: int) -> list[dict]:
    """file を読み、gh と glab の鍵を共通の鍵 (num title body merged closed url cl_sep) に直して返す。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise Refetch(f"JSON として読めない ({path}: {e})") from e
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise Refetch(f"オブジェクトの配列でない ({path})")
    if len(data) >= limit:
        raise Refetch(f"件数 {len(data)} が --limit {limit} に届いた — --limit を上げて引き直す ({path})")
    records = []
    for r in data:
        shape = "gh" if "number" in r else "glab" if "iid" in r else None
        if shape is None:
            raise Refetch(f"number も iid も無い要素がある ({path})")
        keys = KEYS[shape]
        missing = [keys[k] for k in needs if keys[k] not in r]
        if missing:
            raise Refetch(f"鍵 {', '.join(missing)} が無い要素がある — 取得の --json か出力の指定に足して取り直す ({path})")
        records.append({k: r.get(v) for k, v in keys.items()} | {"cl_sep": CL_SEP[shape]})
    return records


def parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as e:
        raise Refetch(f"日時として読めない: {value!r}") from e
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _outside_fences(body: str | None):
    """fenced block の外の行を、見出しなら (見出しの match, 行)、そうでなければ (None, 行) で返す。"""
    fenced = None
    for raw in (body or "").splitlines():
        fence = FENCE.match(raw)
        if fenced:
            if fence and fence[1][0] == fenced[0] and len(fence[1]) >= len(fenced):
                fenced = None
            continue
        if fence:
            fenced = fence[1]
            continue
        yield HEADING.match(raw), raw


def section_lines(body: str | None, heading: str, *, trailer_outside: bool = True) -> list[str]:
    """見出しの語が heading の節の、空行でも fenced block の中でもない行を返す。

    trailer_outside なら、最後の箇条の行より後に空行を挟んで続く段落の行を節の外とする (箇条の行が無い節は全行が節の行)。
    """
    sections, current, level = [], None, 0
    for m, raw in _outside_fences(body):
        if m:
            if current is not None and len(m[1]) <= level:
                current = None
            if current is None and m[2] == heading:
                current, level = [], len(m[1])
                sections.append(current)
            continue
        if current is not None:
            current.append(raw.strip())
    lines = []
    for section in sections:
        if trailer_outside:
            last = max((i for i, line in enumerate(section) if BULLET.match(line)), default=None)
            if last is not None:
                tail = section[last + 1:]
                section = section[:last + 1] + (tail[:tail.index("")] if "" in tail else tail)
        lines.extend(line for line in section if line)
    return lines


def broken_headings(body: str | None) -> list[str]:
    """見出しの語が SECTION で始まり直後が語の続きでないのに、SECTION と一致しない見出しの行を返す。"""
    return [raw.strip() for m, raw in _outside_fences(body) if m and BROKEN_HEADING.match(m[2]) and m[2] != SECTION]


def upstream_refs(records: list[dict], issue_repo: str, cl_repo: str) -> set[str]:
    refs = set()
    for r in records:
        for line in section_lines(r["body"], UPSTREAM_SECTION, trailer_outside=False):
            for m in REF.finditer(line):
                repo = m["repo"] or (issue_repo if m["sep"] == "#" else cl_repo)
                refs.add(f"{repo}{m['sep']}{m['n']}".lower())
    return refs


def collect(args: argparse.Namespace) -> dict:
    until = parse_time(args.until) if args.until else datetime.now(timezone.utc)
    since = until - timedelta(weeks=WINDOW_WEEKS)
    merged = load(args.merged, ("num", "body", "merged", "url"), args.limit)
    wontfix = load(args.wontfix, ("num", "title", "closed", "url"), args.limit)
    upstream = load(args.upstream, ("num", "body"), args.limit)
    named = upstream_refs(upstream, args.issue_repo, args.cl_repo)

    items, malformed, issues = [], [], []
    for cl in merged:
        if not since <= parse_time(cl["merged"]) <= until:
            continue
        ref = f"{args.cl_repo}{cl['cl_sep']}{cl['num']}"
        for line in section_lines(cl["body"], SECTION):
            m = LINE.match(line)
            if m:
                items.append({"ref": ref, "url": cl["url"], "at": cl["merged"], **m.groupdict()})
            else:
                malformed.append({"ref": ref, "url": cl["url"], "line": line})
        malformed.extend({"ref": ref, "url": cl["url"], "line": line} for line in broken_headings(cl["body"]))
    for issue in wontfix:
        if since <= parse_time(issue["closed"]) <= until:
            issues.append({"ref": f"{args.issue_repo}#{issue['num']}", "url": issue["url"], "at": issue["closed"], "title": issue["title"]})

    excluded = []
    for ref in [*(i["ref"] for i in items), *(i["ref"] for i in issues)]:
        if ref.lower() in named and ref not in excluded:
            excluded.append(ref)
    return {
        "window": {"since": since.isoformat(), "until": until.isoformat()},
        "items": [i for i in items if i["ref"] not in excluded],
        "wontfix": [i for i in issues if i["ref"] not in excluded],
        "malformed": malformed,
        "excluded": excluded,
    }


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="窓の中の軽微な不適合を集める")
    for name in ("merged", "wontfix", "upstream"):
        c.add_argument(f"--{name}", type=Path, required=True)
    c.add_argument("--issue-repo", required=True)
    c.add_argument("--cl-repo", required=True)
    c.add_argument("--limit", type=int, required=True)
    c.add_argument("--until")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = collect(args)
    except Refetch as e:
        print(f"引き直す: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
