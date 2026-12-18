#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""check-declared-principles.py: 申告した原則の leaf を、session が実際に Read したかを照らす。

    check-declared-principles.py --declared <申告の行の file> --reads <Read した file の成果物の file>

--declared は申告の行を持つ file。行ごとに見る。空行・見出し (`#`)・「確かめ:」で始まる行・先頭が「なし」の行
(list の印や強調の後を含む) は飛ばす。行頭の字下げと箇条書きの印 (`-` `*` `+` と空白) の後の
`principle-[a-z0-9-]+` を原則の名前として読む (`**` や backtick で囲んでもよい)。list の印 (数字付きを含む) で始まる行から
名前を読めなければ書式が違う申告として exit 2 にする。list の印で始まらない散文の行は読まず、飛ばさない行が
あるのに名前を 1 つも読めない申告も exit 2 にする。--reads は transcript-query の named query `session-reads` の成果物の JSON
で、`rows[].path` を Read した file として読む。

原則 leaf の path は、この file の dir からの相対 path 1 本 (LEAVES) で決める。stdout に
`{"unread": [名前...], "unknown": [名前...]}` を出す。unread は leaf の file はあるが Read した file に無い名前、
unknown は leaf の file が無い名前。照合する path は対象の leaf と読み取り時の絶対 path の実体。
symlink は解決し、同じ末尾を持つ別の配置は区別する。`--list-paths` は、申告した名前のうち実在する leaf の絶対 path の配列を返す。

invariant:

1. exit 0 は unread も unknown も無いとき、exit 1 はどちらかがあるとき
2. 入力の形が違う (JSON でない・鍵が無い・file が読めない・申告の行から名前を読めない) ときは exit 2 で理由を stderr に出し、stdout には何も出さない
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

# 原則 leaf は同じ skill の中にあるので、この file の dir からの相対 path 1 本で指す
HERE = Path(__file__).resolve().parent
LEAVES = (HERE / "../references/leaves").resolve()
LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
DECLARED_LINE = re.compile(r"^\s*[-*+]\s+[*`]*(principle-[a-z0-9-]+)")
LEADING_MARKS = re.compile(r"^\s*(?:(?:[-*+]|\d+\.)\s+)?[*`]*")
SKIPPED_PREFIXES = ("#", "確かめ:", "なし")


class InputError(Exception):
    pass


def declared_names(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise InputError(f"--declared を読めない: {error}") from error
    names: list[str] = []
    has_declaration_text = False
    for line in text.splitlines():
        if _is_skipped(line):
            continue
        has_declaration_text = True
        match = DECLARED_LINE.match(line)
        if match:
            if match.group(1) not in names:
                names.append(match.group(1))
        elif LIST_MARK.match(line):
            raise InputError(f"--declared の箇条書きの行から原則の名前を読めない (行頭は `- principle-<名前>` の形にする): {line.strip()}")
    if has_declaration_text and not names:
        raise InputError("--declared の行から原則の名前を読めない (行頭は `- principle-<名前>` の形にする)")
    return names


def _is_skipped(line: str) -> bool:
    """空行・見出し・確かめの行・先頭が「なし」の行 (list の印や強調の後を含む) は申告の行ではない。"""
    body = LEADING_MARKS.sub("", line).strip()
    return not body or body.startswith(SKIPPED_PREFIXES) or line.lstrip().startswith("#")


def read_paths(path: Path) -> set[str]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
        return {os.path.realpath(row["path"]) for row in rows if os.path.isabs(row["path"])}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise InputError(f"--reads が session-reads の成果物の形でない: {type(error).__name__}: {error}") from error


def was_read(name: str, reads: set[str]) -> bool:
    return os.path.realpath(LEAVES / f"{name}.md") in reads


def check(names: list[str], reads: set[str]) -> dict[str, list[str]]:
    exists = {name: (LEAVES / f"{name}.md").is_file() for name in names}
    return {
        "unread": [n for n in names if exists[n] and not was_read(n, reads)],
        "unknown": [n for n in names if not exists[n]],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--declared", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--reads", type=Path)
    mode.add_argument("--list-paths", action="store_true")
    args = parser.parse_args(argv)
    try:
        names = declared_names(args.declared)
        if args.list_paths:
            paths = [leaf.resolve().as_posix() for name in names
                     if (leaf := LEAVES / f"{name}.md").is_file()]
            print(json.dumps(paths, ensure_ascii=False))
            return 0
        result = check(names, read_paths(args.reads))
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["unread"] or result["unknown"] else 0


if __name__ == "__main__":
    sys.exit(main())
