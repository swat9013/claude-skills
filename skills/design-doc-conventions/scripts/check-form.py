#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py>=4,<5"]
# ///
"""check-form.py [--root REPO] FILE — 設計意図の 1 枚を検査する。

1. UTF-8 で復号した全文を Unicode code point で数える。見出し・空白・図・末尾の改行も
   含め、正規化しない (CRLF は 2 字)。上限ちょうどまで通す。既定は 2,000 字。
2. 本文直下の H2 は雛形の 5 節を順に 1 回ずつ置く。図の中の文字列は見出しに数えない。
   各節には見出し以外の本文を置き、Conceptual Model (概念モデル) には空でない文字の図 (言語なし、または text の code fence) を置く。
3. REPO (既定 cwd) の docs/agents/domain.md に H2「設計 doc の字数上限」があれば
   次の本文直下の H1 または H2 までの本文を上限とする。重複と、正の十進整数だけの本文になっていない宣言は検査不能。
4. 入力を読めなければ検査不能。宣言の file が無いときは既定の上限を使う。

正常は exit 0、違反は exit 1、検査不能は exit 2。エラーは stderr に出す。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

DEFAULT_LIMIT = 2000

SECTIONS = ["目的", "Tenets (価値の優先順位)", "Conceptual Model (概念モデル)", "構造", "Design Rationale (設計根拠)"]
LIMIT_HEADING = "設計 doc の字数上限"


def sections(text: str) -> list[tuple[str, str, list[Token]]]:
    """本文直下の H2 ごとに節名、元の本文、本文のトークンを返す。"""
    tokens = MarkdownIt().parse(text)
    lines = text.split("\n")
    headings = [
        i for i, t in enumerate(tokens)
        if t.type == "heading_open" and t.tag in {"h1", "h2"} and t.level == 0
    ]
    result = []
    for i, end in zip(headings, headings[1:] + [len(tokens)]):
        if tokens[i].tag == "h2":
            stop = tokens[end].map[0] if end < len(tokens) else len(lines)
            body = "\n".join(lines[tokens[i].map[1]:stop]).strip()
            # heading_open, inline, heading_close の次からが本文
            result.append((tokens[i + 1].content, body, tokens[i + 3:end]))
    return result


def read_limit(root: Path) -> int:
    path = root / "docs/agents/domain.md"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return DEFAULT_LIMIT
    values = [body for name, body, _ in sections(text) if name == LIMIT_HEADING]
    if not values:
        return DEFAULT_LIMIT
    if len(values) != 1 or not re.fullmatch(r"[1-9][0-9]*", values[0]):
        raise ValueError(f"{path}: 「{LIMIT_HEADING}」は 1 節に正の整数だけを書く")
    return int(values[0])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        limit = read_limit(args.root)
        text = args.file.read_bytes().decode("utf-8")
    except (OSError, ValueError) as exc:
        print(f"{args.file}: 検査不能: {exc}", file=sys.stderr)
        return 2
    failed = False
    if len(text) > limit:
        print(f"{args.file}: {len(text)} 字 (上限 {limit} 字)。図と文を描き直す", file=sys.stderr)
        failed = True
    parts = sections(text)
    actual = [name for name, _, _ in parts]
    if actual != SECTIONS:
        print(f"{args.file}: 必須の節 (H2) は {SECTIONS} の順。実際は {actual}", file=sys.stderr)
        failed = True
    for name, _, tokens in parts:
        if not any(
            t.type in {"inline", "fence", "code_block"}
            and t.content.strip()
            and not (i > 0 and tokens[i - 1].type == "heading_open")
            for i, t in enumerate(tokens)
        ):
            print(f"{args.file}: 「{name}」に本文が無い", file=sys.stderr)
            failed = True
        if name == "Conceptual Model (概念モデル)" and not any(
            t.type == "fence" and t.info.strip() in {"", "text"} and t.content.strip() for t in tokens
        ):
            print(f"{args.file}: 「{name}」に文字の図が無い。code fence の言語指定は text か無しにする", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
