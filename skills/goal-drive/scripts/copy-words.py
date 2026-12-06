#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""人の言葉 1 つを、transcript の観測 (named query `human-words`) の成果物から file へ逐語で写す。

    copy-words.py <human-words の成果物の file> --ref <行の ref> --out <写す先の file>

親が人の依頼の文や AskUserQuestion への答えを起動の入力へ渡すとき、本文を打ち直さずに済むよう、この script が
成果物の行の本文を file にする。行は成果物の `ref` で選ぶ。
写す先の file が既にあれば上書きする (同じ成果物から写し直しても同じ中身になる)。出力は写した file の絶対 path の 1 行。

exit code: 0 = 写した / 1 = `ref` の一致する行がちょうど 1 つでないか、その `text` が文字列でないか、写す先に書けない
(理由を stderr。file は書かない) / 2 = 引数の誤り。

invariant:

1. 写した file の中身は、`ref` の一致する行の `text` と逐語で同じ (整形・切り詰めをしない)
2. 一致する行が 1 つでない・`text` が文字列でないときは、file を書かずに exit 1 (人の言葉の代わりを作らない)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class ArtifactError(Exception):
    pass


def read_words(artifact: Path, ref: str) -> str:
    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArtifactError(f"成果物を読めない ({artifact}: {e})") from e
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ArtifactError(f"成果物が rows の list を持たない ({artifact})")
    matched = [row for row in rows if isinstance(row, dict) and row.get("ref") == ref]
    if len(matched) != 1:
        raise ArtifactError(f"ref {ref} の行が {len(matched)} 個ある ({artifact})")
    text = matched[0].get("text")
    if not isinstance(text, str):
        raise ArtifactError(f"ref {ref} の行の text が文字列でない ({artifact})")
    return text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("artifact", type=Path)
    p.add_argument("--ref", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        words = read_words(args.artifact, args.ref)
        args.out.write_text(words, encoding="utf-8")
    except (ArtifactError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(args.out.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
