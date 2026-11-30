#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""書き始める前の版と今の版を比べ、file ごとに変えた行 (書いた行と直した行) の範囲を返す。

設計 doc の検証で、書いた経緯を知らない読み手に返させる範囲 (同じ skill の references/verification.md 段 4 の
changed) を、同じ 2 つの版から実行のたびに同じ範囲に決めるための script。版は git で比べる。

2 つの subcommand を持つ:

- `base`: 書き始める前に走らせ、今の作業ツリーの版 (commit していない変更と untracked の file を含む。
  ignore した file は含まない) を tree として書き、その hash を 1 行で出す。index は一時 file に写して使うので、
  作業ツリーの index も stash の一覧も変えない。書き始める前から作業ツリーにあった変更を、この回に変えた行に
  数えないため
- `ranges --base <base の出力> <file>...`: 今の作業ツリーの版を base と同じ形で tree に書き、--base の tree と
  比べて、1 行に 1 範囲で `<絶対 path>:<開始行>-<終了行>` を出す (どちらも tree なので、実の index に載って
  いるかで結果が変わらない)

範囲は `git diff -U0` の hunk の新しい側で、次の 4 つを決まりとする:

1. **新しく作った file は全行** — --base に無い file は `1-<行数>` の 1 範囲
2. **git が版を持たない file は全行** — 作業ツリーの外の file と ignore した file は、どちらの版にも入らず比べられない
   ので、`1-<行数>` の 1 範囲 (変えていなくても全行になる)
3. **行を消しただけの hunk は範囲にしない** — 今の版に変えた行が無い
4. **変えていない file は出力しない** — 2 の file を除く

Exit 0 = 出力した (範囲が 0 件でも 0) / 1 = 決められない (--base が版でない・file が無い・読めない・git が失敗した)
/ 2 = 引数エラー / 3 = cwd が git の作業ツリーの外 (版で比べられない)。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")
OUTSIDE = 3


def git(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, env=env)


def checked(*args: str, env: dict[str, str] | None = None) -> str:
    result = git(*args, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} が失敗した: {result.stderr.strip()}")
    return result.stdout


def current_version() -> str:
    """今の作業ツリーの版を tree として書き、その hash を返す。"""
    index = Path(checked("rev-parse", "--path-format=absolute", "--git-path", "index").strip())
    root = checked("rev-parse", "--show-toplevel").strip()
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "index"
        if index.is_file():
            shutil.copyfile(index, scratch)  # stat の控えを引き継ぎ、変わっていない file を読み直さない
        env = {**os.environ, "GIT_INDEX_FILE": str(scratch)}
        checked("-C", root, "add", "-A", env=env)
        return checked("write-tree", env=env).strip()


def whole(path: Path) -> list[tuple[int, int]]:
    try:
        count = len(path.read_text(encoding="utf-8").splitlines())
    except (OSError, UnicodeDecodeError) as exc:
        raise RuntimeError(f"{path}: 読めない: {exc}") from exc
    return [(1, count)] if count else []


def ranges(base: str, current: str, root: Path, path: Path) -> list[tuple[int, int]]:
    """path の変えた行の範囲を (開始行, 終了行) で返す。"""
    if not path.resolve().is_relative_to(root):
        return whole(path)
    relative = os.path.relpath(path)  # ls-tree と diff の path は cwd からの相対で引く
    ignored = git("check-ignore", "-q", "--", relative)
    if ignored.returncode not in (0, 1):
        raise RuntimeError(f"git check-ignore が失敗した: {ignored.stderr.strip()}")
    if ignored.returncode == 0:
        return whole(path)
    if not checked("ls-tree", "--name-only", base, "--", relative).strip():
        return whole(path)
    found: list[tuple[int, int]] = []
    for line in checked("diff", "-U0", "--no-color", "--no-ext-diff", base, current, "--", relative).splitlines():
        match = HUNK.match(line)
        if not match:
            continue
        start, length = int(match.group(1)), int(match.group(2) or "1")
        if length:
            found.append((start, start + length - 1))
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="書き始める前の版と今の版を比べ、変えた行の範囲を返す")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("base", help="今の作業ツリーの版を指す tree-ish を出す (書き始める前に走らせる)")
    ranges_parser = commands.add_parser("ranges", help="--base と今の作業ツリーを比べ、変えた行の範囲を出す")
    ranges_parser.add_argument("--base", required=True, help="書き始める前に base が出した値")
    ranges_parser.add_argument("files", nargs="+", type=Path, help="範囲を決める file")
    args = parser.parse_args(argv)
    if git("rev-parse", "--is-inside-work-tree").stdout.strip() != "true":
        print("cwd が git の作業ツリーの外: 版で比べられない", file=sys.stderr)
        return OUTSIDE
    try:
        if args.command == "base":
            print(current_version())
            return 0
        if git("rev-parse", "--verify", "--quiet", f"{args.base}^{{tree}}").returncode != 0:
            print(f"{args.base}: 版として解決できない (base の出力を写し違えたか、無い版)", file=sys.stderr)
            return 1
        missing = [path for path in args.files if not path.is_file()]
        if missing:
            print(f"{missing[0]}: file が無い", file=sys.stderr)
            return 1
        current = current_version()
        root = Path(checked("rev-parse", "--show-toplevel").strip()).resolve()
        output = [
            f"{path.resolve()}:{start}-{end}"
            for path in args.files
            for start, end in ranges(args.base, current, root, path)
        ]
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    for line in output:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
