#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""review-stage の巡の入力を一時ディレクトリへそろえ、path を JSON で stdout へ出す。

2 回に分けて呼ぶ。`start` は review-stage の args を読み分け、兄弟の resolve-range.py で範囲を決め、差分と commit 一覧を
取得し、決まっている段階・issue ref を返す。呼び出し元が段階を判定した後の `prompts` は、段階と巡から
走らせる観点を導き、issue の取得結果の見分け・設計規則の番号を引く行の一覧・rubric の読み込み・規約の収集
(CLAUDE.md・`paths` が当たる `.claude/rules/`・宣言された規約)・レビュー指示 (`REVIEW.md`) の読み込み・観点ごとの prompt の組み立てを行う。issue は呼び出し元が
取得して `--issue-result` (gh / glab の取得結果) か `--issue-file` (本文) で渡し、本 script は tracker を撃たない。
実行されるコードかと重要領域の判定 (段階の判定)・issue の置き場の解決・issue の取得・当たる設計 doc の決定・
指摘の区分・反証者の prompt は、読解か tracker の資格情報が要るので本 script は持たない。

invariant:

1. 書き出す先は `start` の呼び出しごとに一意のディレクトリで、並列の呼び出し元と file を共有しない
2. prompt file は差分・rubric・issue 本文の中身を持たず、それらの file の path だけを持つ
3. 重要領域の名前は攻撃役の prompt の `<critical-areas>` だけに書き、主張の出どころの file に混ぜない
4. Spec の入力は issue の body だけ。複数なら body ごとに `<issue ref="...">` で囲む
5. 取得できなかった issue は止めずに notes へ残す。本文が 1 件も無ければ Spec の prompt を作らない
6. 宣言の節を読めないときと宣言の file が無いときは止めずに notes へ残す。照合規則が既定の文
   (`paths` と同じ照合) でなければ、推測で照合せず宣言を読めないものとして扱う
7. `prompts` の git の失敗・入力の欠けは exit 非 0 で、stderr の 1 行目に要約を出す (番号を引く行の一覧だけは 13)
8. `.gitattributes` が生成物と宣言した file (`linguist-generated` / `gitlab-generated`) は diff の file
   から除き、除いた path を、この巡に走らせる観点のうち diff の file を読むもの (欠陥探しを除く) の notes と prompt に残す。
   `start` の `diff_notes` は同じ行で、`prompts` が失敗した巡に呼び出し元が積む。numstat と変更 file の一覧からは除かない
9. args に `issue=` があれば issue ref はその ref だけ。無ければ、作業 branch の merge でない commit (first-parent) の message と PR 本文の `#N` と `<置き場>#N` (置き場は `/` 区切り) だけを引き、
    MR の参照 (`!N`) は引かない。閉じる語の無い参照も Spec 源になりうるため、番号の指す種別は取得後に判定する
10. 段階と巡から観点の組が決まらない組み合わせ (docs 段階の再レビュー) は exit 非 0
11. issue は `--issue-result` と `--issue-file` で渡された file だけから読み、tracker の CLI を撃たない
12. Spec 源から除外した ref (`--issue-excluded` と、`--issue-result` が pull request を指した ref) は本文を持たず、欠落 (Spec 源欠落・出どころ欠落) に数えず、
    Spec を走らせる巡で Spec の notes に `Spec 源から除外: <ref>: <理由>` を 1 件 1 行で残す
13. 設計を走らせて `--design-doc` がある巡の `prompts` は、旧様式の設計規則の行 (番号か本文) が変わった置き場ごとに、変えた番号を引く head の tree の行を並べる。
    head の README.md でコードフェンスの外の行頭 `## ` に続く見出しが設計意図の 5 節と順に一致する置き場は、番号の所属の判定にだけ使う。
    行頭に空白がある見出しや Setext 形式などを拾えなくても、注記か一覧が余分に付くだけでレビューは続く。
    一覧を作るのに失敗しても止めず、設計の notes に `番号を引く行の一覧を作れず: <要約>` を残す。
    設計規則は置き場の `README.md` の設計規則の表 (見出しの行の 1 つ目の欄が `設計規則` で始まり、`検査` の欄を持つ表)
    の、1 つ目の欄が `(<数字>)` の行で、merge-base と head の表の `本文` の欄を番号ごとに比べて、本文が変わった・
    足された・消された番号を「変えた番号」にし、一覧の先頭に変える前と変えた後の本文を並べる。merge-base に
    `README.md` が無ければ、head の設計規則はすべて足された番号にする。差分が触れた置き場の head に `README.md` が
    無いときと、どちらかの側の設計規則の表に `本文` の欄が無いときは、一覧を作れない旨を設計の notes に返す
    (本文の欄の無い表を読む互換は持たない)。行を拾う規則は次のとおり
    (番号と中身の対応は推論でしか決まらないので、拾うのは字面だけで、突き合わせるのは設計の観点に任せる)。
    差分の外の古い参照も渡し、読み手が照合範囲を確かめられるよう一覧の行数を注記する
    - その置き場の中の file (`README.md` の設計規則の表の行を除く): 接頭辞の無い `(<数字>)` はどれも設計規則の番号として読む
      (設計 doc の中で接頭辞の無い番号は設計規則だけが使う。ほかの設計 doc の番号を引く行も拾い、見分けは設計の観点に任せる)
    - 置き場の外の file: `設計規則` か `domain.puml` の後ろ 40 字以内 (`|` を越えない) に続く `(<数字>)` の並び
      (`・` `、` `,` で並べたものと、`〜` の範囲) と、`設計規則 7` のような括弧の無い番号を読む。ほかの置き場の中の file では、行がその置き場の名前
      (置き場の path の末尾の名前) を含むときだけ拾う — 含まない行は、その file が属する設計 doc 自身の番号を引く。
      どの置き場にも属さない file でも、ほかの置き場を path・link・「<名前> の設計」の形で名指し、その置き場の
      名前を含まない行は拾わない
    - 書いた時点の記録として残す file (名前が `<4 桁の数字>-` で始まる file: 連番の決定記録と日付つきの記録) は拾わない
    - 読むのは head の tree だけで、並行する CL が後から足す行は拾わない (拾うには merge 時の再集計が要る)
14. `start` は、範囲で止まる巡と、resolve-range.py か差分の取得が失敗した巡では、render-output.py が組んだ停止の 4 行を
    `stop_output` だけの JSON で返して exit 0 で終える。それ以外の巡の `stop_output` は null
15. `start` が JSON に載せる差分と numstat の中身には上限があり、超えたら null にして file の path だけで渡す
    (途中で切ると、呼び出し元が切れた差分で段階を決める)
16. `--issue-result` の file が取得結果として使えない ref は、欠落に数えて `refetch` に返す (取り直すかは呼び出し元が決める)
17. args の読めない語 (知らない語・値の無い語・STAGES に無い `stage=`・2 つ目の値) は止めずに notes へ残す (人は args に自由文を渡す)。
    `..` を含む語は、解決しなくても範囲として resolve-range.py へ渡す (読み飛ばすと、頼まれた範囲と違う差分をレビューする)
18. 段階は、再レビューなら前巡の段階、初回なら args の `stage=` に決まる。決まった段階と違う `--stage` の `prompts` は exit 非 0
19. 巡の種類・決まった段階・PR 本文の path は `start` が dir に書き残し、`prompts` はそこから読む (呼び出し元に写させない)
20. 対象 repo のレビュー指示 (root の `REVIEW.md`) は `origin` の既定ブランチ (`refs/remotes/origin/HEAD`) の版だけを読み、作業ツリーと
    head の版は読まない。渡すのは欠陥探し (依頼の本文 `defect.prompt.md` に中身を貼る)・攻撃役・原則 (dir に書いた file の path) で、
    Spec と設計には渡さない (要件と設計の出典にレビュー指示が混ざるのを防ぐ)。版を引けない・無いときは止めず、注記は渡す観点のうちその巡に走らせる節へ積む
21. Spec の依存先の証拠は、採用した本文と同じ ref にひもづく file だけを集め、巡の証拠 file として渡す
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import traceback
from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path, PurePosixPath

SKILL_DIR = Path(__file__).resolve().parents[1]
PROMPTS_DIR = SKILL_DIR / "references" / "prompts"
RUBRIC = SKILL_DIR / "references" / "rubric.md"
# 他の skill の file は、この file の dir からの相対 path 1 本で指す (skill の置き場の段数は配り方で変わり、この形の path だけがそれに合わせて書き換わる)
SCRIPTS_DIR = Path(__file__).resolve().parent
CONFORMANCE_LEAF = (
    SCRIPTS_DIR / "../../principle-index/references/leaves/principle-design-conformance.md"
).resolve()
# .claude/rules/ の照合は ready-for-agent-review と共有する (同じ関数を使う)
RULES_MATCHER = (SCRIPTS_DIR / "../../claude-config-reference/scripts/list-matching-rules.py").resolve()
# 取得コマンドの形と、取得結果の検査・正規化は issue-tracker-operations と共有する
ISSUE_FETCH = (SCRIPTS_DIR / "../../issue-tracker-operations/scripts/issue-fetch.py").resolve()
# 子 process で起動する: 読み込めない巡 (構文の誤りなど) でも停止の 4 行を返すため
RESOLVE_RANGE = SCRIPTS_DIR / "resolve-range.py"
RENDER_OUTPUT = SCRIPTS_DIR / "render-output.py"
# start がそのまま返す resolve-range.py の key (log_base / log_exclude は差分の取得にだけ使う)
RANGE_KEYS = ("mode", "round", "rereview_round", "prev_critical_areas", "reviewed", "base", "head")
# start の JSON に載せる中身の、JSON にした後の字数の上限。全体を Claude Code の Bash の出力の上限 (30,000 字) に収める
DIFF_TEXT_LIMIT = 20_000
NUMSTAT_TEXT_LIMIT = 4_000
# 載らない差分を分けて読む 1 回ぶんの字数。Claude Code の Read の上限 (25,000 token) に、日本語の字 (1 字 1 token を超えうる) と
# Read が行ごとに付ける行番号を見込んで収める
DIFF_READ_LIMIT = 12_000
STAGES = ("docs", "軽量", "標準")
# review-stage の args の `<key>=<値>` の key (書式の正本は SKILL.md「args」)
ARG_KEYS = ("base", "stage", "issue", "prev", "pr-body")
# 段階 → (初回に走らせる観点, 再レビューに走らせる観点)。"defect" は欠陥探し (prompt を組まない観点)。
# docs 段階の再レビューは来ない (docs 段階の出力は再レビューを要さない)
PERSPECTIVE_TABLE: dict[str, tuple[tuple[str, ...], tuple[str, ...] | None]] = {
    "docs": (("principle", "spec", "design"), None),
    "軽量": (("defect", "principle", "spec"), ("defect",)),
    "標準": (("defect", "adversarial", "principle", "spec", "design"), ("defect", "adversarial", "design")),
}
# 出力の節の順と名前
SECTION_NAMES = {
    "defect": "欠陥探し", "adversarial": "adversarial verification", "principle": "原則", "spec": "Spec", "design": "設計",
}
# commit message と PR 本文の issue ref。前が英数字・`/`・`!`・`#` の `#N` (URL の断片・MR の `!N`) と、
# 後ろに英数字が続くもの (色の `#123abc`) は引かない
# \w は ASCII に絞る: 日本語の助詞が続く `#12を閉じる` や前に付く `対応#3` も引く
TEXT_ISSUE_REF = re.compile(r"(?<![\w/!#.-])((?:[\w.-]+/)+[\w.-]+)?#(\d+)(?!\w)", re.ASCII)
RE_REVIEW_ITEM_HEAD = (
    "- この差分は前巡のレビューへの修正で、読む範囲は <diff> に写っているものだけです。base より前の commit や、"
    "増分に写っていないコード・文書の file を追加で読まないでください (それ以前は前巡が読み終えています)。"
)
RE_REVIEW_ITEM_TAIL = "<design-docs> の設計 doc は読んでかまいません"
# GitHub と GitLab が PR・MR の差分で生成物として畳む属性
GENERATED_ATTRIBUTES = ("linguist-generated", "gitlab-generated")
EXCLUDED_FILE = "excluded-generated.txt"
REVIEW_MD = "REVIEW.md"
ORIGIN_HEAD = "refs/remotes/origin/HEAD"
REVIEW_INSTRUCTIONS_FILE = "review-instructions.md"
# REVIEW.md を渡す観点。Spec と設計は issue 本文・設計 doc という名指した源に照らすので、レビュー指示を混ぜない
REVIEW_INSTRUCTED = ("defect", "adversarial", "principle")
# 欠陥探しの依頼の本文には中身を貼る (別の提供元の coding agent は file を Read できるとは限らない)
DEFECT_REVIEW_INSTRUCTIONS = (
    "<review-instructions>\n{body}\n</review-instructions>\n"
    "上の <review-instructions> は対象 repo のレビュー指示です。出さないとした指摘は出さず、必ず見るとした観点は見てください。"
)
ROUND_FILE = "round.json"
RE_REVIEW_LINE = "この差分は前巡のレビューへの修正です。修正が既存の主張を壊していないかを攻めてください"
RULE_REFS_FILE = "rule-refs.txt"
RULE_TABLE_DOC = "README.md"
# check-form.py の SECTIONS と同じ順。移行のテストで照合する。
DESIGN_SECTIONS = ["目的", "Tenets (価値の優先順位)", "Conceptual Model (概念モデル)", "構造", "Design Rationale (設計根拠)"]
RULE_TABLE_HEAD = "設計規則"
RULE_CHECK_COLUMN = "検査"
RULE_BODY_COLUMN = "本文"
RULE_NUMBER_CELL = re.compile(r"^\((\d+)\)$")
CELL_SEPARATOR = re.compile(r"(?<!\\)\|")
REF_ANCHOR = re.compile(r"設計規則|domain\.puml")
BARE_AFTER_ANCHOR = re.compile(r"\s*(\d+)(?![\d)]|\s*[つ件本個])")
NEXT_BARE = re.compile(r"\s*([・、,〜～])\s*(\d+)(?![\d)]|\s*[つ件本個])")
CANDIDATE_PATTERN = r"\([0-9]+\)|設計規則 *[0-9]"
LISTED_LINE = re.compile(r"^(?![#-] ).+?:\d+: ")
FIRST_REF = re.compile(r"[^|]{0,40}?\((\d+)\)")
NEXT_REF = re.compile(r"\s*([・、,〜～]?)\s*\((\d+)\)")
BARE_REF = re.compile(r"\((\d+)\)(?:\s*[〜～]\s*\((\d+)\))?")
RECORD_NAME = re.compile(r"^\d{4}-")
RULE_REFS_ITEM = (
    "- 差分は設計規則の行を変えています。次の file は、変えた番号を引く対象 repo の行の一覧です (差分の外の行を含む)。"
    "置き場ごとに、変えた番号の規則の変える前と変えた後の文を先に並べています: {path}\n"
    "  各行が引く番号を変えた後の文と照らし、行の中身と食い違う行を conformance として挙げてください。"
    "行がこの置き場ではない設計 doc の番号を引いていると読めるときと、変える前の文とも食い違っていたとき (差分の前から在る問題) は挙げません。"
    "挙げた行は差分の外にあっても、番号を変えたこの差分が持ち込んだ問題に数えます。"
    "Location はその行の file:line、Evidence はその行と、一覧の変えた後の文の逐語にします"
)


def _git(*args: str, input: bytes | None = None) -> bytes:
    # bytes のまま扱う: text にすると非 UTF-8 の差分で落ち、CRLF が変わる
    return subprocess.run(
        ["git", "-c", "core.quotePath=false", *args], input=input, check=True, capture_output=True
    ).stdout


def _generated_paths(base: str, head: str) -> list[str]:
    # rename の移動元も数える: 移動先だけを除くと、移動元の削除 hunk に生成物の行が残る
    names = _git("diff", "--name-only", "--no-renames", "-z", f"{base}...{head}")
    # diff の path は repo root 相対で、check-attr は cwd 相対に読む
    top = _git("rev-parse", "--show-toplevel").decode().strip()
    out = _git("-C", top, "check-attr", "-z", "--stdin", *GENERATED_ATTRIBUTES, input=names).split(b"\0")
    triples = zip(out[0::3], out[1::3], out[2::3])
    return sorted({path.decode() for path, _, value in triples if value in (b"set", b"true")})


def issue_refs(text: str) -> list[str]:
    """本文から issue ref (`#N` / `<置き場>#N`) を出現順に重複なく引く。"""
    return list(dict.fromkeys(f"{placement or ''}#{number}" for placement, number in TEXT_ISSUE_REF.findall(text)))


def _generated_notes(generated: list[str]) -> list[str]:
    return [f"生成物を除外: {', '.join(generated)} (.gitattributes の {' / '.join(GENERATED_ATTRIBUTES)})"] if generated else []


def collect(base: str, head: str, log_base: str | None, pr_body: str | None = None, log_exclude: str | None = None) -> dict:
    out = Path(tempfile.mkdtemp(prefix="review-stage-"))
    log_range = f"{log_base or base}..{head}"
    # 起点 branch から取り込んだ commit (log_exclude から届く commit) は他の CL のもので、この差分の主張ではない
    log_excluded = (f"^{log_exclude}",) if log_exclude else ()
    generated = _generated_paths(base, head)
    files = {
        "diff": ("diff.txt", ("diff", f"{base}...{head}", "--", ":/", *(f":(top,exclude,literal){p}" for p in generated))),
        "commits": ("commits.txt", ("log", f"{base}..{head}", "--oneline")),
        "commit_messages": ("commit-messages.txt", ("log", log_range, *log_excluded, "--format=medium")),
        "numstat": ("numstat.txt", ("diff", "--numstat", f"{base}...{head}")),
        "changed_files": ("changed-files.txt", ("diff", "--name-only", f"{base}...{head}")),
    }
    for name, git_args in files.values():
        (out / name).write_bytes(_git(*git_args))
    (out / EXCLUDED_FILE).write_text("".join(f"{p}\n" for p in generated))
    # commit message はレビュー対象 repo に、PR 本文はその PR が載った置き場に載った文面 (置き場の読み方が違う)。
    # 作業 branch の commit だけから引く (first-parent の merge でない commit): 取り込んだ branch の commit と
    # `Merge pull request #N` の番号は別の PR のもので、この差分の issue ではない
    messages = _git("log", "--first-parent", "--no-merges", "--format=%B", log_range).decode(errors="replace")
    sources = [("commit_message", messages)]
    if pr_body is not None:
        sources.append(("pr_body", Path(pr_body).read_text()))
    return {
        "diff_notes": _generated_notes(generated),
        "issue_refs": [{"ref": ref, "source": source} for source, text in sources for ref in issue_refs(text)],
        "dir": str(out),
        **{key: str(out / name) for key, (name, _) in files.items()},
    }


def _failure_summary(e: Exception) -> str:
    if isinstance(e, subprocess.CalledProcessError):
        lines = (e.stderr or b"").decode(errors="replace").strip().splitlines()
        return f"{' '.join(e.cmd)} が失敗 (exit {e.returncode}): {lines[0] if lines else '出力なし'}"
    return f"{type(e).__name__}: {e}"


def _run_sibling(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, errors="replace")


def _stopped(*args: str) -> dict:
    proc = _run_sibling(RENDER_OUTPUT, *args)
    if proc.returncode != 0:
        raise ValueError(f"{RENDER_OUTPUT.name} が失敗 (exit {proc.returncode}): {proc.stderr.strip()}")
    return {"stop_output": proc.stdout}


def _inline_text(path: str, limit: int) -> str | None:
    text = Path(path).read_text(errors="replace")
    return text if len(json.dumps(text, ensure_ascii=False)) <= limit else None


def _diff_reads(path: str) -> list[dict[str, int]]:
    """diff の file を、どれも 1 回の Read で読み切れる行の範囲 (Read の offset と limit) に分ける。"""
    reads: list[dict[str, int]] = []
    size = 0
    with Path(path).open(errors="replace", newline="\n") as lines:
        for lineno, line in enumerate(lines, 1):
            if not reads or size + len(line) > DIFF_READ_LIMIT:
                reads.append({"offset": lineno, "limit": 0})
                size = 0
            reads[-1]["limit"] += 1
            size += len(line)
    return reads


def _read_args(text: str) -> tuple[dict[str, str], list[str]]:
    """review-stage の args の key (範囲は `range`) → 値と、読めなかった語。"""
    try:
        words = shlex.split(text)
    except ValueError:  # 自由文の `'` など、引用が閉じない
        words = text.split()
    given: dict[str, str] = {}
    unread: list[str] = []
    last = None
    for word in words:
        # `issue=#12, #13` の `,` で続く語は issue の値の続き
        if last == "issue" and (given["issue"].endswith(",") or word.startswith(",")) and re.fullmatch(r",?[^\s=]*#\d+,?", word):
            given["issue"] += word
            continue
        last = None
        key, _, value = word.partition("=")
        if key not in ARG_KEYS:
            key, value = "range", word if ".." in word else ""
        if not value or key in given or (key == "stage" and value not in STAGES):
            unread.append(word)
        else:
            given[key] = value
            last = key
    return given, unread


def start(args: argparse.Namespace) -> dict:
    given, unread = _read_args(args.args)
    # 値が `-` で始まっても option と読まれないよう `=` でつなぐ
    range_args = [
        f"{option}={given[key]}" for option, key in (("--range", "range"), ("--base-branch", "base"), ("--prev", "prev")) if key in given
    ]
    incomplete = [f"--runner-incomplete={args.runner_incomplete}"] if args.runner_incomplete else []
    proc = _run_sibling(RESOLVE_RANGE, *range_args)
    if proc.returncode != 0:
        return _stopped("failed", "--script=resolve-range", f"--stderr={proc.stderr}", *range_args, *incomplete)
    resolved = json.loads(proc.stdout)
    reviewed = f"--reviewed={resolved['reviewed']}"
    if stop := resolved["stop"]:
        return _stopped("stop", reviewed, f"--reason={stop['reason']}", f"--detail={stop['detail']}", *incomplete)
    stage = resolved["prev_stage"] or given.get("stage")
    pr_body = given.get("pr-body")
    try:
        collected = collect(resolved["base"], resolved["head"], resolved["log_base"], pr_body, resolved["log_exclude"])
        (Path(collected["dir"]) / ROUND_FILE).write_text(json.dumps({
            "base": resolved["base"], "head": resolved["head"], "round": resolved["round"], "stage": stage,
            "pr_body": str(Path(pr_body).resolve()) if pr_body else None,
        }))
    except Exception as e:  # noqa: BLE001 — どの失敗も停止の 4 行にして返す (呼び出し元が PR へ残す)
        return _stopped("failed", "--script=prepare-inputs", reviewed, f"--stderr={_failure_summary(e)}", *incomplete)
    if "issue" in given:
        collected["issue_refs"] = [{"ref": ref, "source": "args"} for ref in dict.fromkeys(r.strip() for r in given["issue"].split(",")) if ref]
    diff_text = _inline_text(collected["diff"], DIFF_TEXT_LIMIT)
    # 出力が途中で切れても判断に使う値が残るよう、短い値を先、差分を最後に置く
    return {
        "stop_output": None,
        "stage": stage,
        **{key: resolved[key] for key in RANGE_KEYS},
        "notes": resolved["notes"] + ([f"args を読めず: {' '.join(unread)}"] if unread else []),
        **collected,
        "diff_reads": _diff_reads(collected["diff"]) if diff_text is None else [],
        "numstat_text": _inline_text(collected["numstat"], NUMSTAT_TEXT_LIMIT),
        "diff_text": diff_text,
    }


@dataclass
class Issue:
    ref: str
    body: str | None
    failure: str | None = None


def _read_issue_file(spec: str) -> Issue:
    ref, sep, path = spec.partition("=")
    if not sep:
        raise ValueError(f"--issue-file の形が違う: {spec} (<ref>=<file>)")
    try:
        body = Path(path).read_text()
    except (OSError, UnicodeDecodeError) as e:
        return Issue(ref, None, f"{type(e).__name__}: {e}")
    return _issue_of_body(ref, body)


def _issue_of_body(ref: str, body: str) -> Issue:
    return Issue(ref, body) if body.strip() else Issue(ref, None, "本文が空")


@dataclass
class FetchedIssues:
    """`--issue-result` の取得結果を見分けた結果。"""

    issues: list[Issue]
    excluded: list[tuple[str, str]]
    refetch: list[str]


def _read_issue_results(specs: list[str]) -> FetchedIssues:
    fetched = FetchedIssues([], [], [])
    for spec in specs:
        ref, sep, path = spec.partition("=")
        number = re.search(r"#(\d+)$", ref)
        if not sep or number is None:
            raise ValueError(f"--issue-result の形が違う: {spec} (<#N か 置き場#N>=<取得結果の file>)")
        issue_fetch = _load_script(ISSUE_FETCH)
        try:
            result = issue_fetch.read_result(Path(path), int(number[1]))
        except issue_fetch.Refetch as e:
            fetched.issues.append(Issue(ref, None, f"取り直す: {e}".splitlines()[0]))
            fetched.refetch.append(ref)
            continue
        if result["kind"] == "issue":
            # tracker の本文は CRLF のことがある。file から読む --issue-file と同じ改行にそろえる
            fetched.issues.append(_issue_of_body(ref, result["body"].replace("\r\n", "\n").replace("\r", "\n")))
        elif result["kind"] == "pull_request":
            fetched.excluded.append((ref, "pull request を指す番号"))
        else:
            fetched.issues.append(Issue(ref, None, "番号が issue か pull request かを判別できない"))
    return fetched


def _split_ref_reason(option: str, spec: str) -> tuple[str, str]:
    ref, sep, reason = spec.partition("=")
    if not sep or not ref or not reason:
        raise ValueError(f"{option} の形が違う: {spec} (<ref>=<理由>)")
    return ref, reason


def _spec_text(issues: list[Issue]) -> str:
    bodies = [(i.ref, i.body.rstrip("\n") + "\n") for i in issues if i.body]
    if len(bodies) == 1:
        return bodies[0][1]
    return "".join(f'<issue ref="{ref}">\n{body}</issue>\n' for ref, body in bodies)


def _dependency_evidence(specs: list[str], spec_refs: set[str], outputs: tuple[Path, ...]) -> list[str]:
    sections = []
    for spec in specs:
        ref, sep, filename = spec.partition("=")
        if not sep or not ref or not filename:
            raise ValueError(f"--dependency-evidence の形が違う: {spec} (<ref>=<file>)")
        if ref not in spec_refs:
            continue
        evidence = Path(filename)
        if not evidence.is_file():
            raise ValueError(f"Spec の依存先の証拠 file が無い: {evidence}")
        for path in outputs:
            if path.exists() and path.samefile(evidence):
                raise ValueError(f"Spec の依存先の証拠 file {evidence} が生成先 {path} と重なる")
        sections.append(f"## {ref}\n\n{evidence.read_text()}\n")
    return sections


@functools.cache
def _load_script(path: Path):
    spec = spec_from_file_location(path.stem.replace("-", "_"), path)
    if spec is None or spec.loader is None:
        raise ValueError(f"{path} を読めない")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _table_rows(section: str) -> list[list[str]]:
    rows = [line for line in section.splitlines() if line.lstrip().startswith("|")]
    # 両端の `|` は 1 本ずつだけ外す: `||` の空欄を列の欠けにしない
    cells = [[c.strip().strip("`") for c in row.strip().removeprefix("|").removesuffix("|").split("|")] for row in rows]
    return [row for row in cells if not all(set(c) <= set("-: ") for c in row) or not any(row)]


def _declared_rules(repo_root: Path, changed: list[str]) -> tuple[list[str], list[str]]:
    domain = repo_root / "docs" / "agents" / "domain.md"
    if not domain.is_file():
        return [], []
    try:
        text = domain.read_text()
    except (OSError, UnicodeDecodeError) as e:
        return [], [f"宣言を読めず: {type(e).__name__}: {e}"]
    m = re.search(r"^## 規約の置き場\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if m is None:
        return [], []
    section = m[1]
    rows = _table_rows(section)
    if not rows or rows[0][:2] != ["file", "当たる path"]:
        return [], ["宣言を読めず: 表に file / 当たる path の列が無い"]
    if "`paths` と同じ照合" not in section:
        return [], ["宣言を読めず: 照合規則の文が無いか、既定の文 (`paths` と同じ照合) と違う"]
    if any(len(row) < 2 or not row[0] for row in rows[1:]):
        return [], ["宣言を読めず: 表に列の足りない行がある"]
    declared, notes = [], []
    for file, globs in (row[:2] for row in rows[1:]):
        # `{a,b}` の中のカンマでは切らない
        matcher = _load_script(RULES_MATCHER)
        patterns = [matcher.glob_regex(g) for g in matcher.split_globs(globs)]
        if patterns and not any(p.fullmatch(path) for p in patterns for path in changed):
            continue
        if PurePosixPath(file) == PurePosixPath(REVIEW_MD):
            continue  # root の REVIEW.md は origin/HEAD の版だけを渡す (_review_instructions)。作業ツリーの版を規約に並べない
        if (repo_root / file).is_file():
            declared.append(file)
        else:
            notes.append(f"宣言の file 不在: {file}")
    return declared, notes


def _review_instructions(repo_root: Path, changed: list[str], out: Path) -> tuple[Path | None, list[str]]:
    """origin の既定ブランチの root の REVIEW.md を out へ書いた file (渡さなければ None) と、渡す観点の節へ積む注記。"""
    try:
        origin = _git("rev-parse", "--verify", "--quiet", f"{ORIGIN_HEAD}^{{commit}}").decode().strip()
    except subprocess.CalledProcessError:
        origin = None
    text = _show(origin, REVIEW_MD) if origin else None
    given, notes = None, []
    if text is not None:
        given = out / REVIEW_INSTRUCTIONS_FILE
        given.write_text(text)
        notes.append(f"REVIEW.md: origin/HEAD ({origin[:12]}) の版を渡した")
    elif origin is None and (repo_root / REVIEW_MD).is_file():
        notes.append("REVIEW.md を渡さず: origin の既定ブランチ (origin/HEAD) を引けない")
    if REVIEW_MD in changed:
        notes.append("REVIEW.md の変更はこの巡に効かない (origin/HEAD の版を読む)")
    return given, notes


def _rule_files(repo_root: Path, changed: list[str]) -> tuple[list[str], list[str]]:
    """差分の file に当たる規約: repo root と祖先 dir の CLAUDE.md と、`paths` が当たる `.claude/rules/`。"""
    dirs = {""} | {parent.as_posix() for path in changed for parent in PurePosixPath(path).parents if parent.as_posix() != "."}
    claude_md = [f"{d}/CLAUDE.md" if d else "CLAUDE.md" for d in sorted(dirs)]
    rules, notes = _load_script(RULES_MATCHER).matching_rules(repo_root, changed)
    return [f for f in claude_md if (repo_root / f).is_file()] + rules, notes


def _perspectives(stage: str, round_: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """段階と巡から、この巡に走らせる観点と、次巡 (再レビュー) に走らせる観点。再レビューの次巡も再レビューで、同じ観点を走らせる。"""
    first, again = PERSPECTIVE_TABLE[stage]
    if round_ == "first":
        return first, again or ()
    if again is None:
        raise ValueError(f"{stage} 段階に再レビューの巡は無い")
    return again, again


def _section_line(names: tuple[str, ...]) -> str:
    return ", ".join(SECTION_NAMES[k] for k in SECTION_NAMES if k in names) or "なし"


def _render(name: str, values: dict[str, str]) -> str:
    text = (PROMPTS_DIR / f"{name}.md").read_text()
    for key, value in values.items():
        # 空の欄は行ごと落とす
        text = text.replace("{{" + key + "}}", value) if value else text.replace("{{" + key + "}}\n", "")
    return text


def _claim_sources(commit_messages: str, spec: str, pr_body: str | None) -> str:
    sections = [("commit message", commit_messages), ("issue の body", spec), ("PR・MR 本文", pr_body)]
    return "\n".join(f"## {title}\n\n{text.rstrip()}\n" for title, text in sections if text)


def prompts(args: argparse.Namespace) -> dict:
    out = Path(args.dir)
    diff, commits, commit_messages = out / "diff.txt", out / "commits.txt", out / "commit-messages.txt"
    if not diff.is_file() or not commits.is_file():
        raise ValueError(f"{out} に start の出力が無い")
    round_state = json.loads((out / ROUND_FILE).read_text())
    if round_state["stage"] not in (None, args.stage):
        raise ValueError(f"この巡の段階は {round_state['stage']} に決まっている (--stage {args.stage} は使えない)")
    round_ = round_state["round"]
    run, next_round = _perspectives(args.stage, round_)
    if "design" in run and bool(args.design_doc) == bool(args.design_skip):
        raise ValueError("設計を走らせる巡は --design-doc か --design-skip のどちらか一方が要る")

    fetched = _read_issue_results(args.issue_result)
    issues = fetched.issues + [_read_issue_file(s) for s in args.issue_file]
    issues += [Issue(ref, None, reason) for ref, reason in (_split_ref_reason("--issue-missing", s) for s in args.issue_missing)]
    missing = "; ".join(f"{i.ref}: {i.failure}" for i in issues if i.body is None)
    excluded_refs = fetched.excluded + [_split_ref_reason("--issue-excluded", s) for s in args.issue_excluded]
    spec = _spec_text(issues)
    spec_file = out / "spec.md"
    rubric = out / "rubric.md"
    claim_sources = out / "claim-sources.md"
    prompt_paths = {name: out / f"{name}.prompt.md" for name in run}
    evidence_sections = []
    if "spec" in run and spec:
        outputs = (
            spec_file, rubric, claim_sources, out / REVIEW_INSTRUCTIONS_FILE, out / RULE_REFS_FILE,
            *prompt_paths.values(),
        )
        evidence_sections = _dependency_evidence(args.dependency_evidence, {i.ref for i in issues if i.body}, outputs)

    notes: dict[str, list[str]] = {name: [] for name in SECTION_NAMES}
    result: dict = {
        "perspectives_line": _section_line(run), "next_round_line": _section_line(next_round),
        "prompts": {}, "spec": None, "dependency_evidence": None, "claim_sources": None,
        "refetch": fetched.refetch, "notes": notes,
    }
    excluded = (out / EXCLUDED_FILE).read_text().splitlines()
    timing = "初回" if round_ == "first" else "再レビュー"
    for name in SECTION_NAMES:
        if name not in run:
            notes[name].append(f"走らせず: {args.stage} 段階の{timing}では走らせない")
        elif name != "defect":  # 欠陥探しは diff の file を読まず、範囲を受け取る
            notes[name] += _generated_notes(excluded)

    if spec:
        spec_file.write_text(spec)
        result["spec"] = str(spec_file)
    if missing and "adversarial" in run:
        notes["adversarial"].append(f"出どころ欠落: {missing}")
    if "spec" in run:
        notes["spec"] += [f"Spec 源から除外: {ref}: {reason}" for ref, reason in excluded_refs]
        if not issues and excluded_refs:
            notes["spec"].append("Spec skip: Spec 源の ref をすべて除外した")
        elif not issues:
            notes["spec"].append("Spec skip: issue ref が無い")
        elif not spec:
            notes["spec"].append(f"Spec skip: 本文を取得できなかった: {missing}")
        elif missing:
            notes["spec"].append(f"Spec 源欠落: {missing}")

    # 除いた path はタグで囲まない: 担い手はタグの中の path を入力の file として Read する
    excluded_line = (
        "対象 repo が生成物と宣言した次の file は <diff> から除いてあります。入力の file ではないので Read しないでください。"
        f"差分に無いことを指摘の根拠にしないでください: {', '.join(excluded)}"
    ) if excluded else ""
    common = {"DIFF": str(diff), "COMMITS": str(commits), "EXCLUDED_LINE": excluded_line}
    adoption = (PROMPTS_DIR / "adoption-rules.md").read_text().rstrip("\n")
    re_review_item = RE_REVIEW_ITEM_HEAD + RE_REVIEW_ITEM_TAIL if round_ == "re-review" else ""

    repo_root = Path(_git("rev-parse", "--show-toplevel").decode().strip())
    changed = (out / "changed-files.txt").read_text(errors="replace").splitlines()
    review_md, review_notes = _review_instructions(repo_root, changed, out)
    for name in REVIEW_INSTRUCTED:
        if name in run:
            notes[name] += review_notes
    review_ref = str(review_md) if review_md else "なし"

    texts: dict[str, str] = {}
    if "defect" in run:
        texts["defect"] = _render("defect", {
            "BASE": round_state["base"],
            "HEAD": round_state["head"],
            "REVIEW_INSTRUCTIONS": DEFECT_REVIEW_INSTRUCTIONS.format(body=review_md.read_text().rstrip("\n")) if review_md else "",
        })
    if "principle" in run:
        # 観点や巡による読み落としを防ぐため、rubric は全文、規約の一覧は差分の path から機械的に選んで渡す。
        shutil.copyfile(RUBRIC, rubric)
        rule_files, rule_notes = _rule_files(repo_root, changed)
        declared, declared_notes = _declared_rules(repo_root, changed)
        notes["principle"] += rule_notes + declared_notes
        texts["principle"] = _render("principle", {
            "DIFF": str(diff), "EXCLUDED_LINE": excluded_line, "COMMIT_MESSAGES": str(commit_messages),
            "RUBRIC": str(rubric), "RULE_FILES": "\n".join(rule_files) or "なし",
            "DECLARED_RULES": "\n".join(declared) or "なし", "REVIEW_INSTRUCTIONS": review_ref,
            "ADOPTION_RULES": adoption,
        })
    if "spec" in run and spec:
        evidence = None
        if evidence_sections:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", prefix="dependency-evidence-", suffix=".md", dir=out, delete=False,
            ) as combined:
                combined.write("\n".join(evidence_sections))
                evidence = combined.name
        result["dependency_evidence"] = evidence
        texts["spec"] = _render("spec", {
            **common, "SPEC": result["spec"], "ADOPTION_RULES": adoption,
            "DEPENDENCY_EVIDENCE": f"<dependency-evidence>\n{evidence}\n</dependency-evidence>\n" if evidence else "",
        })
    if args.design_skip and "design" in run:
        notes["design"].append(f"設計 skip: {args.design_skip}")
    if "design" in run and args.design_doc:
        if not CONFORMANCE_LEAF.is_file():
            raise ValueError(f"{CONFORMANCE_LEAF} が無い")
        refs, refs_notes = _rule_refs_or_note(
            round_state["base"], round_state["head"], [*args.design_place, *args.design_doc], out
        )
        notes["design"] += refs_notes
        texts["design"] = _render("design", {
            **common, "DESIGN_DOCS": "\n".join(args.design_doc), "CONFORMANCE_LEAF": str(CONFORMANCE_LEAF),
            "ADOPTION_RULES": adoption, "RE_REVIEW_ITEM": re_review_item,
            "RULE_REFS_ITEM": RULE_REFS_ITEM.format(path=refs) if refs else "",
        })
    if "adversarial" in run:
        pr_body = Path(round_state["pr_body"]).read_text() if round_state["pr_body"] else None
        claim_sources.write_text(_claim_sources(commit_messages.read_text(errors="replace"), spec, pr_body))
        result["claim_sources"] = str(claim_sources)
        critical = f"<critical-areas>\n{args.critical_areas}\n</critical-areas>" if args.critical_areas else ""
        texts["adversarial"] = _render("adversarial", {
            "DIFF": str(diff), "EXCLUDED_LINE": excluded_line, "CLAIM_SOURCES": str(claim_sources), "CRITICAL_AREAS_BLOCK": critical,
            "REVIEW_INSTRUCTIONS": review_ref, "RE_REVIEW_LINE": RE_REVIEW_LINE if round_ != "first" else "",
        })

    for name, text in texts.items():
        path = prompt_paths[name]
        path.write_text(text)
        result["prompts"][name] = str(path)
    return result


def _cells(line: str) -> list[str] | None:
    """Markdown の表の行の欄 (`\\|` は欄の区切りに数えない)。表の行でなければ None。"""
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    return [cell.strip() for cell in CELL_SEPARATOR.split(stripped.strip("|"))]


def _design_rules(text: str) -> tuple[dict[int, str], set[int]] | None:
    """README の設計規則の表の、番号 → 本文と、表の行の行番号。設計規則の表に本文の欄が無ければ None。"""
    rules: dict[int, str] = {}
    rows: set[int] = set()
    in_table, body = False, None
    for lineno, line in enumerate(text.splitlines(), 1):
        cells = _cells(line)
        if cells is None:
            in_table = False
            continue
        if not in_table:  # 表の 1 行目は見出し
            in_table, body = True, None
            if cells[0].startswith(RULE_TABLE_HEAD) and RULE_CHECK_COLUMN in cells:
                if RULE_BODY_COLUMN not in cells:
                    return None
                body = cells.index(RULE_BODY_COLUMN)
            continue
        if body is not None and (m := RULE_NUMBER_CELL.match(cells[0])):
            rules[int(m[1])] = cells[body] if body < len(cells) else ""
            rows.add(lineno)
    return rules, rows


def _show(rev: str, path: str) -> str | None:
    proc = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True)
    return proc.stdout.decode(errors="replace") if proc.returncode == 0 else None


def _h2_names(text: str) -> list[str]:
    """コードフェンスの外の、行頭の `## ` の見出し名。"""
    fence, names = None, []
    for line in text.splitlines():
        if m := re.match(r" {0,3}(`{3,}|~{3,})(.*)", line):
            if fence is None:
                fence = m[1]
            elif m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
                fence = None
        elif fence is None and line.startswith("## "):
            names.append(line[3:].strip())
    return names


def _changed_rules(
    merge_base: str, head: str, places: list[str]
) -> tuple[dict[str, dict[int, tuple[str, str]]], dict[str, set[int]], list[str]]:
    """置き場 → 変えた番号 → (変える前の本文, 変えた後の本文) と、置き場 → head の設計規則の表の行番号と、
    差分が触れたのに設計規則を読めない置き場の注記。"""
    diffed = _git("diff", "--name-only", "--no-renames", "-z", f"{merge_base}...{head}").decode().split("\0")
    changed, table_rows, notes = {}, {}, []
    for place in places:
        if not any(path == place or path.startswith(place + "/") for path in diffed if path):
            continue
        doc = f"{place}/{RULE_TABLE_DOC}"
        new_text = _show(head, doc)
        if new_text is None:
            notes.append(f"番号を引く行の一覧を作れず: {place} に {RULE_TABLE_DOC} が無く、設計規則の表を読めない")
            continue
        if _h2_names(new_text) == DESIGN_SECTIONS:
            continue
        old_text = _show(merge_base, doc)
        new, old = _design_rules(new_text), ({}, set()) if old_text is None else _design_rules(old_text)
        unread = [side for side, parsed in (("merge-base", old), ("head", new)) if parsed is None]
        if unread:
            notes.append(f"番号を引く行の一覧を作れず: {doc} の設計規則の表に{RULE_BODY_COLUMN}の欄が無い ({'・'.join(unread)})")
            continue
        (old_rules, _), (new_rules, rows) = old, new
        table_rows[place] = rows
        if rules := {
            n: (old_rules.get(n, "なし"), new_rules.get(n, "なし"))
            for n in sorted(old_rules.keys() | new_rules.keys()) if old_rules.get(n) != new_rules.get(n)
        }:
            changed[place] = rules
    return changed, table_rows, notes


def _candidate_lines(head: str) -> list[tuple[str, int, str]]:
    """番号らしい字面を含む head の tree の行。拾う規則は呼び出し側が当てる (exit 1 は一致なし)。"""
    top = _git("rev-parse", "--show-toplevel").decode().strip()
    proc = subprocess.run(
        ["git", "-C", top, "-c", "core.quotePath=false", "grep", "-n", "-I", "--null", "-E", CANDIDATE_PATTERN, head, "--"],
        capture_output=True,
    )
    if proc.returncode not in (0, 1):
        raise subprocess.CalledProcessError(proc.returncode, proc.args, proc.stdout, proc.stderr)
    hits = []
    # 行の区切りは \n だけ: splitlines は改ページなどの文字でも割り、NUL で区切った 1 件を壊す
    for record in proc.stdout.decode(errors="replace").split("\n"):
        if record:
            path, lineno, text = record.split("\0", 2)
            hits.append((path.removeprefix(f"{head}:"), int(lineno), text))
    return hits


def _expand(first: int, last: int | None) -> set[int]:
    return set(range(first, last + 1)) if last is not None and last >= first else {first}


def _anchored_refs(text: str) -> set[int]:
    """`設計規則` / `domain.puml` の後ろに続く番号の並び (`設計規則 7` の括弧の無い番号を含む)。"""
    numbers: set[int] = set()
    for anchor in REF_ANCHOR.finditer(text):
        bare = BARE_AFTER_ANCHOR.match(text, anchor.end()) if anchor[0] == "設計規則" else None
        m = bare or FIRST_REF.match(text, anchor.end())
        if m is None:
            continue
        numbers.add(prev := int(m[1]))
        pos, follow = m.end(), NEXT_BARE if bare else NEXT_REF
        while step := follow.match(text, pos):
            current = int(step[2])
            numbers |= _expand(prev, current) if step[1] in "〜～" else {current}
            prev, pos = current, step.end()
    return numbers


def _bare_refs(text: str) -> set[int]:
    return {n for m in BARE_REF.finditer(text) for n in _expand(int(m[1]), int(m[2]) if m[2] else None)}


def _mentions(place: str, text: str, *, as_path: bool = False) -> bool:
    """行が置き場の名前を含むか。as_path は path・link・「<名前> の設計」の形で名指すときだけに絞る。"""
    tail = r"(?:/|\]|\s*の設計)" if as_path else r"(?![\w-])"
    return re.search(rf"(?<![\w-]){re.escape(PurePosixPath(place).name)}{tail}", text, re.ASCII) is not None


def _cited(place: str, path: str, lineno: int, text: str, places: list[str], rows: set[int]) -> set[int]:
    """行が place の設計規則として引く番号。rows は place の設計規則の表の行番号で、規則そのものの行なので拾わない。"""
    if RECORD_NAME.match(PurePosixPath(path).name) or (path == f"{place}/{RULE_TABLE_DOC}" and lineno in rows):
        return set()
    inside = [p for p in places if path.startswith(p + "/")]
    home = max(inside, key=len) if inside else None
    if home == place:
        return _bare_refs(text) | _anchored_refs(text)
    others_named = any(_mentions(p, text, as_path=True) for p in places if p != place)
    if _mentions(place, text) or (home is None and not others_named):
        return _anchored_refs(text)
    return set()


def _listed_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if LISTED_LINE.match(line)]


def _design_place(row: str) -> str:
    return row.split("|")[0].strip().strip("`").rstrip("/")


def rule_refs(
    base: str, head: str, design_docs: list[str], out: Path
) -> tuple[Path | None, list[str]]:
    """差分が変えた設計規則の番号を引く行の一覧の file (変えていなければ None) と、設計の注記。"""
    places = list(dict.fromkeys(map(_design_place, design_docs)))
    head_sha = _git("rev-parse", "--verify", f"{head}^{{commit}}").decode().strip()
    merge_base = _git("merge-base", base, head_sha).decode().strip()
    changed, table_rows, notes = _changed_rules(merge_base, head_sha, places)
    if not changed:
        return None, notes
    hits = _candidate_lines(head_sha)
    sections = []
    for place, rules in changed.items():
        header = [f"# {place} の設計規則"] + [f"- ({n}) 変える前: {old} / 変えた後: {new}" for n, (old, new) in rules.items()]
        listed = [
            f"{path}:{lineno}: {text.strip()}" for path, lineno, text in hits
            if _cited(place, path, lineno, text, places, table_rows[place]) & rules.keys()
        ]
        sections.append("\n".join(header + listed) + "\n")
    text = "\n".join(sections)
    refs = out / RULE_REFS_FILE
    refs.write_text(text)
    return refs, [*notes, f"設計規則の番号を引く行を照らす: {len(_listed_lines(text))} 行 ({refs})"]


def _rule_refs_or_note(
    base: str, head: str, places: list[str], out: Path
) -> tuple[Path | None, list[str]]:
    """一覧が無くても設計の観点は差分と設計 doc で走れるので、失敗は止めずに注記にする。"""
    try:
        return rule_refs(base, head, places, out)
    except Exception as e:  # noqa: BLE001 — どの失敗も設計の注記に残す
        return None, [f"番号を引く行の一覧を作れず: {_failure_summary(e).splitlines()[0]}"]


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # 呼び出し元は stderr の 1 行目を読むので、usage は出さず原因だけを出す
        self.exit(2, f"{self.prog}: {message}\n")


def main(argv: list[str]) -> int:
    ap = _Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("start", help="範囲を決め、差分と commit 一覧を一時ディレクトリへ書く")
    s.add_argument("--args", required=True, help="review-stage が受け取った args をそのまま 1 つの文字列で。無ければ空文字列")
    s.add_argument("--runner-incomplete", help="進行役が報告を返さず、呼び出し元が代行する巡の起きたこと。止まったときの停止理由に載る")
    p = sub.add_parser("prompts", help="観点ごとの prompt file を組み立てる")
    p.add_argument("--dir", required=True, help="start が返した dir")
    p.add_argument("--stage", choices=STAGES, required=True, help="この巡の段階。走らせる観点はこれと巡の種類から決まる")
    p.add_argument("--issue-result", action="append", default=[], help="<ref>=<取得結果の file>。issue-fetch.py command で取得した gh / glab の出力")
    p.add_argument("--issue-file", action="append", default=[], help="<ref>=<本文の file>。gh / glab でない tracker から取得した issue の body")
    p.add_argument("--issue-missing", action="append", default=[], help="<ref>=<理由>。呼び出し元が本文を取得できなかった ref")
    p.add_argument("--issue-excluded", action="append", default=[], help="<ref>=<理由>。Spec 源から外した ref (pull request を指す番号など)")
    p.add_argument("--dependency-evidence", action="append", default=[], help="<ref>=<file>。指定した Spec 源の依存先の証拠")
    p.add_argument("--design-doc", action="append", default=[], help="<置き場> | <索引>。宣言の表のうち差分に当たる行だけを渡す")
    p.add_argument("--design-place", action="append", default=[], help="<置き場>。宣言の表の全行を渡す (ほかの設計 doc 自身の番号を引く行を一覧から外すのに使う)")
    p.add_argument("--design-skip", help="設計を走らせる巡で、当たる設計 doc が無い理由")
    p.add_argument("--critical-areas", help="攻撃役へ渡す重要領域の名前")
    args = ap.parse_args(argv)
    try:
        result = start(args) if args.command == "start" else prompts(args)
    except Exception as e:  # noqa: BLE001 — 呼び出し元は stderr の 1 行目を注記に載せる
        print(_failure_summary(e), file=sys.stderr)
        if not isinstance(e, subprocess.CalledProcessError):
            traceback.print_exc()
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
