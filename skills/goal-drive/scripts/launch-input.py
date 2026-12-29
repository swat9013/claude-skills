#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""CL エージェントの起動の入力を組み立てる。agent 定義が求める項目が 1 つでも欠けていれば、何も書かずに止まる。

    launch-input.py cl-author --plan <計画の記録> --row <行の名前> --request <issue 参照>=<file>... --out <file>
        [--parent <親の宛先>] [--prev-report <file>] [--task-file <file>] [--attach <file> <出典>]...
    launch-input.py cl-babysitter --plan <計画の記録> --row <行の名前> --request <issue 参照>=<file>... --out <file>
        --cl-url <URL> [--cl-number <番号>] (--prev-report <file> | --no-prev-report)
        --task <用件の種類> <human|parent> <file>...
        [--merge-branch <branch>... --check-command <コマンド>...] [--attach <file> <出典>]...

呼び出し元が渡すのは、script が導けないものだけにする。共通の規則の path・CL 計画の全行・branch・分岐元と target・issue 参照の
書き方・最終報告の 1 行目の表・conflict の解消の playbook の path は、計画の記録とこの skill の file から引く。

- `--request`: 依頼の原文の file (issue の取得結果か本文)。行の issue ごとに 1 つ。issue の無い行と、計画の行に
  `own_request: true` (issue でない元の依頼も持つ印) がある行では、参照の代わりに行の名前を書いて元の依頼も渡す
- `--parent`: 後続の前提の合図を送る宛先 (既定は main)。Agent tool を使わない担当には、その担当から届く宛先を渡す
- `--prev-report`: その行の前の最終報告の写し。cl-author に渡すと、止まった行の続きとして既存の branch も入力に載せる
- `--no-prev-report`: CL エージェントが出していない CL で、前の最終報告が存在しないとき。無いことを入力に書く
- `--cl-number`: CL の番号。URL の末尾の数字から読めるなら省ける。番号の無い tracker では「無い」と書く。
  URL から読める番号と違えば止まる
- `--task`: 出た CL への用件の種類・出どころ (人の依頼の中継は human、親の指示は parent)・本文の file。1 回の起動に渡す
  用件の数だけ繰り返す
- `--task-file`: cl-author だけの引数。`--attach` の本文を何に使うかを書いて添える
- `--merge-branch` / `--check-command`: 取り込む branch と、取り込んだ後に通す検査のコマンド (commit と push の hook が
  検査を担うなら、そう書く)。複数あれば引数を繰り返す。用件の種類が「前段 branch か target の取り込み」の用件があれば両方が必須
- `--attach`: 用件が使う本文の file (人の答え・ほかの行から返った依頼など) と、その出典

起動の入力を `--out` の file に書き (既にあれば上書きする)、起動の prompt にする文を stdout に出す。

exit code: 0 = そろった / 1 = 欠けているか読めない項目がある (全件を stderr に 1 行ずつ。stdout と `--out` には何も書かない) /
2 = 引数の誤り (必須の引数の欠けを含む。同じく何も書かない)。exit 0 以外では起動しない。

invariant:

1. 渡された file が読めないか空なら exit 1
2. 計画に行が無いか、行が branch・base_branch・target・issues・issue_refs・merge_in を欠くか、issues と issue_refs の指す issue が
   食い違うか、`own_request` が真偽値でなければ exit 1
3. 行の issue のどれかか、`own_request` の印がある行の元の依頼に原文が無いか、行に無い issue の原文を渡されたら exit 1。同じ file を 2 つの issue の原文にしたときと、
   原文が JSON で、その `number` が参照の番号と違うときも同じ
4. 共通の規則の file か、最終報告の 1 行目の表を引けなければ exit 1
5. cl-babysitter の必須の引数 (CL の URL・前の最終報告かその不在・用件) が欠けるか、値が空か、用件の種類か出どころが定まった語でなければ exit 2
6. CL の番号を URL から読めず `--cl-number` も無いか、両方あって食い違うか、取り込みの用件に取り込む branch か検査のコマンドが無いか、cl-author で `--attach` があるのに
   `--task-file` が無ければ exit 1
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

# symlink を解決しない (呼び出し元が起動した path の形のまま CL エージェントへ渡す)
SCRIPT_DIR = Path(__file__).absolute().parent
COMMON_RULES = SCRIPT_DIR.parent / "references" / "cl-agent-common.md"
CL_AGENTS_DOC = SCRIPT_DIR.parent / "references" / "cl-agents.md"
CONFLICT_PLAYBOOK = Path(os.path.normpath(SCRIPT_DIR / "../../playbook-conflict-resolution/SKILL.md"))
REPORT_HEADING = "## 最終報告の 1 行目"
CONFLICT = "conflict の解消"
MERGE = "前段 branch か target の取り込み"
TASK_KINDS = (
    "担当範囲への依頼",
    CONFLICT,
    "レビューの通し直し",
    "CL 計画の更新に合わせた変更",
    MERGE,
)
ORIGINS = {"human": "人の依頼の中継", "parent": "親の指示"}


class Missing(Exception):
    """起動の入力がそろわない。args が欠けた項目の列。"""


def _read(path: Path, label: str, problems: list[str]) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        problems.append(f"{label}: 読めない ({path}: {e})")
        return ""
    if not text.strip():
        problems.append(f"{label}: 空の file ({path})")
    return text


def _plan_and_row(path: Path, name: str) -> tuple[dict, dict]:
    problems: list[str] = []
    text = _read(path, "CL 計画", problems)
    if problems:
        raise Missing(*problems)
    try:
        plan = json.loads(text)
        row = next((r for r in plan["rows"] if r["name"] == name), None)
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise Missing(f"CL 計画: 計画の記録の形でない ({path}: {e!r})") from e
    if row is None:
        raise Missing(f"行の名前: 計画に {name} が無い ({path})")
    problems = [f"CL 計画の行 {name}: {key} が無い" for key in ("branch", "base_branch", "target") if not row.get(key)]
    problems += [f"CL 計画の行 {name}: {key} が無い" for key in ("issues", "issue_refs", "merge_in") if not isinstance(row.get(key), list)]
    if not isinstance(row.get("own_request", False), bool):
        problems.append(f"CL 計画の行 {name}: own_request が真偽値でない")
    if problems:
        raise Missing(*problems)
    issues = {ref.casefold() for ref in row["issues"]}
    refs = {line.split()[-1].casefold() for line in row["issue_refs"]}  # `Closes <置き場>#<N>` の参照の部分
    if issues != refs:
        raise Missing(f"CL 計画の行 {name}: issues と issue_refs が食い違う (片方にだけある: {', '.join(sorted(issues ^ refs))})")
    return plan, row


def _json_number(text: str) -> object:
    """issue の取得結果の JSON なら番号。本文だけの file なら None。"""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data.get("number") if isinstance(data, dict) else None


def _requests(pairs: list[tuple[str, Path]], row: dict, problems: list[str]) -> list[str]:
    own = [row["name"]] if row.get("own_request") or not row["issues"] else []
    wanted = {ref.casefold(): ref for ref in [*row["issues"], *own]}
    given = {ref.casefold(): path for ref, path in pairs}
    problems += [f"依頼の原文: {ref} の file が渡されていない" for key, ref in wanted.items() if key not in given]
    problems += [f"依頼の原文: {ref} は行 {row['name']} の issue でない" for ref, _ in pairs if ref.casefold() not in {*wanted, row["name"].casefold()}]
    used: dict[Path, str] = {}
    for ref, path in pairs:
        text = _read(path, f"依頼の原文 {ref}", problems)
        first = used.setdefault(path.resolve(), ref)
        if first != ref:
            problems.append(f"依頼の原文: {first} と {ref} に同じ file を渡している ({path})")
        number, wanted_number = _json_number(text), re.search(r"#([0-9]+)$", ref)
        if number is not None and wanted_number and str(number) != wanted_number.group(1):
            problems.append(f"依頼の原文: {ref} の file は番号 {number} の取得結果 ({path})")
    return [f"- {ref}: {path.absolute()}" for ref, path in pairs]


def _report_table(problems: list[str]) -> str:
    _, _, rest = _read(CL_AGENTS_DOC, "最終報告の 1 行目の表", problems).partition(f"\n{REPORT_HEADING}\n")
    section = rest.partition("\n## ")[0].strip()
    if "\n|" not in section:
        problems.append(f"最終報告の 1 行目の表: {CL_AGENTS_DOC} の「{REPORT_HEADING}」に表が無い")
    return section


def build(a: argparse.Namespace) -> tuple[str, str]:
    """(起動の入力, 起動の prompt) を返す。欠けがあれば全件を持つ Missing。"""
    plan, row = _plan_and_row(a.plan, a.row)
    problems: list[str] = []
    _read(COMMON_RULES, "共通の規則", problems)
    table = _report_table(problems)
    requests = _requests(a.request, row, problems)
    if a.prev_report:
        _read(a.prev_report, "前の最終報告", problems)
    task = _read(a.task_file, "用件", problems) if a.task_file else ""
    for i, (_, _, path) in enumerate(a.task, 1):
        _read(Path(path), f"用件 {i} の本文", problems)
    for path, _ in a.attach:
        _read(Path(path), "用件が使う本文", problems)
    if a.attach and not (a.task_file or a.task):
        problems.append("用件: --attach の本文を何に使うかを書いた --task-file が渡されていない")

    facts = [f"- 共通の規則の file: {COMMON_RULES}", f"- 行の名前: {row['name']}"]
    branch_line = f"CL の branch: {row['branch']}"
    if a.role == "cl-author":
        facts += [f"- 親の宛先: {a.parent}", f"- 自分の branch: {row['branch']}", f"- 分岐元: {row['base_branch']}", f"- target: {row['target']}"]
        facts += [f"- merge で取り込む前段 branch: {b}" for b in row["merge_in"]]
        if a.prev_report:
            facts.append(f"- 既存の branch (この branch から続ける): {row['branch']}")
    else:
        in_url = re.search(r"/([0-9]+)/?$", a.cl_url)
        number = a.cl_number or (in_url.group(1) if in_url else None)
        if number is None:
            problems.append(f"CL の番号: URL の末尾から読めないので --cl-number で渡す ({a.cl_url})")
        elif in_url and number != in_url.group(1):
            problems.append(f"CL の番号: --cl-number {number} が URL の番号と違う ({a.cl_url})")
        facts += [f"- CL の番号: {number}", f"- CL の URL: {a.cl_url}", f"- {branch_line}"]
        kinds = {kind for kind, _, _ in a.task}
        if CONFLICT in kinds:
            _read(CONFLICT_PLAYBOOK, "conflict の解消の playbook", problems)
            facts.append(f"- playbook: {CONFLICT_PLAYBOOK}")
        for option, label, values in (("--merge-branch", "取り込む branch", a.merge_branch), ("--check-command", "検査のコマンド", a.check_command)):
            facts += [f"- {label}: {value}" for value in values]
            if not values and MERGE in kinds:
                problems.append(f"{label}: 用件の種類「{MERGE}」には {option} が要る")
        if a.no_prev_report:
            facts.append("- 前の最終報告: 無い (CL エージェントが出していない CL)")
    if a.prev_report:
        facts.append(f"- 前の最終報告: {a.prev_report.absolute()}")
    if row["issue_refs"]:
        facts.append(f"- issue 参照 (CL の説明文に逐語で書く): {' / '.join(row['issue_refs'])}")
    else:
        facts.append("- issue 参照: 無い (CL の説明文に書かない)")
    if problems:
        raise Missing(*problems)

    sections = ["# 起動の入力", "\n".join(facts), "## 依頼の原文 (全部 Read する)", "\n".join(requests)]
    if task:
        sections += ["## 用件", task.strip()]
    if a.task:
        listed = [f"{i}. {kind} / 出どころ: {ORIGINS[origin]} / 本文: {Path(path).absolute()}" for i, (kind, origin, path) in enumerate(a.task, 1)]
        sections += ["## 用件 (本文の file を全部 Read する)", "\n".join(listed)]
    if a.attach:
        sections += ["## 用件が使う本文 (逐語で使う)", "\n".join(f"- {Path(p).absolute()} (出典: {source})" for p, source in a.attach)]
    sections += ["## CL 計画の全行", f"```json\n{json.dumps(plan, ensure_ascii=False, indent=2)}\n```", table]

    prompt = [f"共通の規則の file: {COMMON_RULES}", f"起動の入力の file: {a.out.absolute()}"]
    if a.role == "cl-babysitter":
        prompt.append(branch_line)
    prompt.append("共通の規則の file、起動の入力の file の順に全部 Read してから、役の手順を始める。")
    return "\n\n".join(sections) + "\n", "\n".join(prompt)


def _request(value: str) -> tuple[str, Path]:
    ref, sep, path = value.partition("=")
    if not (ref and sep and path):
        raise argparse.ArgumentTypeError(f"<issue 参照>=<file> の形でない: {value}")
    return ref, Path(path)


def _text(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("値が空")
    return value


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    roles = p.add_subparsers(dest="role", required=True)
    for role in ("cl-author", "cl-babysitter"):
        r = roles.add_parser(role)
        responds = role == "cl-babysitter"
        r.add_argument("--plan", type=Path, required=True)
        r.add_argument("--row", required=True)
        r.add_argument("--request", type=_request, action="append", required=True)
        r.add_argument("--out", type=Path, required=True)
        prev = r.add_mutually_exclusive_group(required=responds)
        prev.add_argument("--prev-report", type=Path)
        r.add_argument("--attach", type=_text, nargs=2, metavar=("FILE", "出典"), action="append", default=[])
        if not responds:
            r.add_argument("--task-file", type=Path)
            r.add_argument("--parent", type=_text, default="main")
            r.set_defaults(task=[])
        else:
            r.set_defaults(task_file=None)
            prev.add_argument("--no-prev-report", action="store_true")
            r.add_argument("--cl-url", type=_text, required=True)
            r.add_argument("--cl-number", type=_text)
            r.add_argument("--merge-branch", type=_text, action="append", default=[])
            r.add_argument("--check-command", type=_text, action="append", default=[])
            r.add_argument("--task", type=_text, nargs=3, metavar=("種類", "出どころ", "FILE"), action="append", required=True)
    args = p.parse_args(argv)
    for kind, origin, _ in args.task:
        if kind not in TASK_KINDS or origin not in ORIGINS:
            p.error(f"--task の種類は {' / '.join(TASK_KINDS)}、出どころは {' / '.join(ORIGINS)}: {kind} {origin}")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        text, prompt = build(args)
        args.out.write_text(text, encoding="utf-8")
    except Missing as e:
        print("起動の入力がそろわないので起動しない:", *(f"- {p}" for p in e.args), sep="\n", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"起動の入力の file に書けないので起動しない: {e}", file=sys.stderr)
        return 1
    print(prompt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
