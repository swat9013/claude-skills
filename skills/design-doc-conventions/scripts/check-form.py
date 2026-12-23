#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""設計 doc の読みやすさの基準のうち、形で決まるもの (番号の有無・見直し条件の有無) を判定する。

基準の正本は同じ skill の references/common-form.md「読みやすさの基準」の基準 3・基準 5。本 script は、
様式 (同 file) が位置と欄の名前を決めた箇所だけを見る。どの行が規則かを読んで決める箇所
(system.md の規則・目的の優先順位と保証・記述規約が宣言した形) は見ない。

置き場の直下の .md をすべて読む (decision/・observations/ などの下の dir は読まない)。主題は、見出しの本文
(次の見出しまで) に `- 目的:`・`- 完了条件:`・`- 制約:` の欄のどれかを持つ見出しで、file を問わない。

UI の設計 doc の節と箇条の名前は、`ui-design` の references/artifacts.md が決めたもの。UI の file 名と節の名前の両方が一致した箇所だけを見るので、
ほかの種類の設計 doc には当たらない。

検査する invariant (1・2 の違反は exit 1、3 を欠けば exit 2):

1. **基準 3: 位置で決まる規則に番号がある** — 次の欄の直下の子の箇条は、行頭にその番号を振る:
   主題の `- 完了条件:` は `(K<n>)`、`- 制約:` は `(C<n>)`、usecases.md のユースケースの `- 成功保証:`
   (`**成功保証**` も同じ) は `(UC<n>-<m>)`。番号の後ろの英小文字 1 字 (枝番) は許す。子の箇条の記号は
   `-`・`*`・`+`・`1.`・`1)` のどれでもよい。行頭の欄の番号の後ろに番号の参照 (`(K1)`・`(UC1-M2)`・
   `(3)`・`G1` など。語の順は問わない) と「を引く」を両方含む箇条 (ほかの規則の番号を引く行) は数えない。
   README.md の `## 設計規則と検査` の節の表は、見出しの行と区切りの行を除くどの行も、1 列目を `(<n>)` にする。
   screens.md の `## 情報の構造` の節の、名前が `括り方`・`label の語彙`・`折りたたみ` (`折りたたみの深さ` も同じ) の
   箇条は、行頭に `(S<n>)` を振る (枝番も許す)
2. **基準 5: 主題と節が見直し条件を持つ** — 主題、README.md の `## 目的` と `## 設計規則と検査`、system.md のすべての `## ` の節、
   usecases.md の `## UC<n>` で始まる節と `## 共通の保証`・`## 共通の Extension` (`Extensions` も同じ) の節、
   README.md の `## 画面遷移`、screens.md の `## 情報の構造` と `## 画面一覧`、components.md の `## component 一覧`、
   tokens.md の `## 選定と理由` は、
   `見直し条件` の欄か見出しの行 (`見直し条件:`・`- 見直し条件:`・`### 見直し条件 (…)` など、語の直後がコロンか括弧か行末) を
   本文に持つ (主題は、下位の見出しの下も本文に数える。ただし主題の欄を持つ下位の見出しとその下位の見出しは、
   その下位の主題の本文なので数えない)。置かない理由を書いた行もこれに当たる
3. **前提が在る** — 置き場が dir で、直下に .md を 1 つ以上持ち、どれも UTF-8 で読める (でなければ判定せずに exit 2)

fenced code block (``` で囲んだ行) の中は数えない。

用法:
    check-form.py <設計 doc の置き場>

Exit 0 = 違反なし / 1 = 違反あり / 2 = 判定できない (置き場が dir でない・直下に .md が無い・読めない file がある)。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HEADING = re.compile(r"^(#+)\s+(.*?)\s*$")
FIELD = re.compile(r"^- (?:\*\*)?(目的|完了条件|制約|見直し条件|成功保証)(?:\*\*)?\s*(?:[:：]|$)")
SUBJECT_FIELDS = ("目的", "完了条件", "制約")
CHILD_MARK = r"(?:[-*+]|\d+[.)])\s+"
TOP_BULLET = re.compile(rf"^{CHILD_MARK}")
CHILD_BULLET = re.compile(rf"^(\s+){CHILD_MARK}")
REVIEW_LINE = re.compile(r"^\s*(?:#+\s+|[-*]\s+)?(?:\*\*)?見直し条件(?:\*\*)?\s*(?:[:：(（]|$)")
FENCE = "```"
NUMBER_OF_FIELD = {
    "完了条件": re.compile(rf"^\s+{CHILD_MARK}\(K\d+[a-z]?\)"),
    "制約": re.compile(rf"^\s+{CHILD_MARK}\(C\d+[a-z]?\)"),
    "成功保証": re.compile(rf"^\s+{CHILD_MARK}\(UC\d+-\d+[a-z]?\)"),
}
LABEL_OF_FIELD = {"完了条件": "(K<n>)", "制約": "(C<n>)", "成功保証": "(UC<n>-<m>)"}
REFERENCE = re.compile(r"[(（](?:[A-Z]+\d+(?:-[A-Z]*\d+)?[a-z]?|\d+)[)）]|\b[A-Z]+\d+(?:-[A-Z]*\d+)?[a-z]?\b")
CITES = "を引く"
COMMON_SECTION = re.compile(r"^共通の\s*(?:保証|Extensions?)$")
RULE_TABLE_SECTION = "設計規則と検査"
STRUCTURE_SECTION = "情報の構造"
# 様式が見直し条件を置くと決めた、見出しの文が固定の節
REVIEWED_SECTIONS = {
    "README.md": ("目的", RULE_TABLE_SECTION, "画面遷移"),
    "screens.md": (STRUCTURE_SECTION, "画面一覧"),
    "components.md": ("component 一覧",),
    "tokens.md": ("選定と理由",),
}
STRUCTURE_RULE = re.compile(
    rf"^{CHILD_MARK}(?P<number>\(S\d+[a-z]?\)\s*)?(?:\*\*)?(?:括り方|label の語彙|折りたたみ(?:の深さ)?)(?:\*\*)?\s*[:：]"
)
TABLE_ROW = re.compile(r"^\s*\|")
TABLE_SEPARATOR = re.compile(r"^\s*\|(?:\s*:?-+:?\s*\|)+\s*$")
RULE_NUMBER_CELL = re.compile(r"^\s*\|\s*\(\d+\)\s*\|")

Lines = list[tuple[int, str]]


def visible_lines(path: Path) -> Lines:
    """fenced code block の外の行を (行番号, 行) で返す。"""
    lines: Lines = []
    fenced = False
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith(FENCE):
            fenced = not fenced
            continue
        if not fenced:
            lines.append((lineno, line))
    return lines


Heading = tuple[int, int, str, int]  # (lines の中の位置, 深さ, 見出しの文, 行番号)


def headings(lines: Lines) -> list[Heading]:
    found: list[Heading] = []
    for index, (lineno, line) in enumerate(lines):
        if match := HEADING.match(line):
            found.append((index, len(match.group(1)), match.group(2), lineno))
    return found


def body_until(lines: Lines, heads: list[Heading], k: int, stops) -> Lines:
    """heads[k] の見出しの次の行から、stops(j) が真になる後の見出し heads[j] の手前までの行を返す。"""
    end = next((heads[j][0] for j in range(k + 1, len(heads)) if stops(j)), len(lines))
    return lines[heads[k][0] + 1 : end]


def sections(lines: Lines) -> list[tuple[str, int, Lines]]:
    """`## ` の節ごとに (見出しの文, 見出しの行番号, 本文の行) を返す。本文は次の `# ` か `## ` の見出しまで。"""
    heads = headings(lines)
    return [
        (title, lineno, body_until(lines, heads, k, lambda j: heads[j][1] <= 2))
        for k, (_, depth, title, lineno) in enumerate(heads)
        if depth == 2
    ]


def subject_fields(body: Lines) -> set[str]:
    return {match.group(1) for _, line in body if (match := FIELD.match(line))} & set(SUBJECT_FIELDS)


def subjects(lines: Lines) -> list[tuple[str, int, Lines, Lines]]:
    """主題ごとに (見出しの文, 行番号, 直下の本文, 見直し条件を探す本文) を返す。

    主題は直下の本文 (次の見出しまで) の欄で見分ける。見直し条件は下位の見出し (`#### 見直し条件` など) の下に
    あってもよいが、主題の欄を持つ下位の見出しから先はその下位の主題の本文なので含めない。
    """
    heads = headings(lines)
    direct = [body_until(lines, heads, k, lambda j: True) for k in range(len(heads))]
    subtree = [body_until(lines, heads, k, lambda j, d=heads[k][1]: heads[j][1] <= d) for k in range(len(heads))]
    is_subject = [bool(subject_fields(body)) for body in direct]
    found = []
    for k, (index, _, title, lineno) in enumerate(heads):
        if not is_subject[k]:
            continue
        end = index + 1 + len(subtree[k])
        # 下位の主題の見出しとその部分木 (lines の中の位置の範囲) を除く
        lower = [range(heads[j][0], heads[j][0] + 1 + len(subtree[j]))
                 for j in range(k + 1, len(heads)) if heads[j][0] < end and is_subject[j]]
        own = [lines[i] for i in range(index + 1, end) if not any(i in span for span in lower)]
        found.append((title, lineno, direct[k], own))
    return found


def unnumbered_children(path: Path, body: Lines, fields: tuple[str, ...]) -> list[str]:
    """fields の欄の直下の子の箇条のうち、欄の番号を振っていない行を返す (基準 3)。"""
    violations: list[str] = []
    field: str | None = None
    indent: str | None = None
    for lineno, line in body:
        if HEADING.match(line) or TOP_BULLET.match(line):
            match = FIELD.match(line)
            field = match.group(1) if match and match.group(1) in fields else None
            indent = None
            continue
        child = CHILD_BULLET.match(line)
        if field is None or not child:
            continue
        indent = indent if indent is not None else child.group(1)
        if child.group(1) != indent or cites(line, field):
            continue
        if not NUMBER_OF_FIELD[field].match(line):
            violations.append(
                f"{path}:{lineno}: [基準 3] {field}の箇条の行頭に {LABEL_OF_FIELD[field]} の番号が無い: {line.strip()}"
            )
    return violations


def cites(line: str, field: str) -> bool:
    """行頭の欄の番号の後ろに、番号の参照と「を引く」を両方持つ (ほかの規則の番号を引く行) か。語の順は問わない。

    行頭の別の種類の番号 (完了条件の `(UC1-2) を引く` など) は参照に数える。
    """
    own = NUMBER_OF_FIELD[field].match(line)
    rest = line[own.end() :] if own else line
    return CITES in rest and REFERENCE.search(rest) is not None


def unnumbered_rule_rows(path: Path, body: Lines) -> list[str]:
    """設計規則の表の行のうち、1 列目に (<n>) の番号を振っていない行を返す (基準 3)。見出しの行と区切りの行は除く。"""
    rows = [(lineno, line) for lineno, line in body if TABLE_ROW.match(line)]
    headers = {rows[i - 1][0] for i, (_, line) in enumerate(rows) if i and TABLE_SEPARATOR.match(line)}
    return [
        f"{path}:{lineno}: [基準 3] 設計規則の表の行の 1 列目に (<n>) の番号が無い: {line.strip()}"
        for lineno, line in rows
        if lineno not in headers and not TABLE_SEPARATOR.match(line) and not RULE_NUMBER_CELL.match(line)
    ]


def unnumbered_structure_rules(path: Path, body: Lines) -> list[str]:
    """情報の構造の規則の箇条のうち、行頭に (S<n>) の番号を振っていない行を返す (基準 3)。"""
    return [
        f"{path}:{lineno}: [基準 3] 情報の構造の規則の行頭に (S<n>) の番号が無い: {line.strip()}"
        for lineno, line in body
        if (match := STRUCTURE_RULE.match(line)) and not match["number"]
    ]


def has_review(body: Lines) -> bool:
    return any(REVIEW_LINE.match(line) for _, line in body)


def missing_review(path: Path, kind: str, title: str, lineno: int) -> str:
    return f"{path}:{lineno}: [基準 5] {kind}「{title}」に見直し条件 (か置かない理由) が無い"


def is_usecase(name: str, title: str) -> bool:
    return name == "usecases.md" and re.match(r"UC\d", title) is not None


def needs_review(name: str, title: str) -> bool:
    """様式が見直し条件を置くと決めた節か。"""
    if name == "usecases.md":
        return is_usecase(name, title) or COMMON_SECTION.match(title) is not None
    return name == "system.md" or title in REVIEWED_SECTIONS.get(name, ())


def file_violations(path: Path) -> list[str]:
    lines = visible_lines(path)
    violations: list[str] = []
    for title, lineno, body in sections(lines):
        if needs_review(path.name, title) and not has_review(body):
            violations.append(missing_review(path, "節", title, lineno))
        if is_usecase(path.name, title):
            violations += unnumbered_children(path, body, ("成功保証",))
        if path.name == "README.md" and title == RULE_TABLE_SECTION:
            violations += unnumbered_rule_rows(path, body)
        if path.name == "screens.md" and title == STRUCTURE_SECTION:
            violations += unnumbered_structure_rules(path, body)
    for title, lineno, body, own in subjects(lines):
        if not has_review(own):
            violations.append(missing_review(path, "主題", title, lineno))
        violations += unnumbered_children(path, body, ("完了条件", "制約"))
    return violations


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="設計 doc の形で決まる読みやすさの基準 (番号・見直し条件) を判定する")
    parser.add_argument("design_dir", type=Path, help="設計 doc の置き場 (直下の .md を読む)")
    args = parser.parse_args(argv)
    files = sorted(args.design_dir.glob("*.md")) if args.design_dir.is_dir() else []
    if not files:
        print(f"{args.design_dir}: 設計 doc の置き場でない (dir でないか、直下に .md が無い)", file=sys.stderr)
        return 2
    try:
        violations = [line for path in files for line in file_violations(path)]
    except (OSError, UnicodeDecodeError) as exc:
        print(f"{args.design_dir}: 読めない file がある: {exc}", file=sys.stderr)
        return 2
    for line in violations:
        print(line)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
