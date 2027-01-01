#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の記録 (Markdown) に、人の合意と受け入れを書く。記録のほかの項目は、goal を進める役が直接書く。

    goal-agreement.py present <記録の file>
    goal-agreement.py write <記録の file> --inbox-reply <人の返信の message の id>
    goal-agreement.py write <記録の file> --session <session id> --ref <human-words の行の ref>

- `present`: 今の記録の版を表す印を 1 行出す。合意か受け入れを求める文 (Inbox の message と会話) に、この行をそのまま載せる。
  合意と受け入れのどちらを求めるかは、記録の「状態」で決まる (合意前なら合意、受け入れ待ちなら受け入れ)
- `write`: 人の言葉を出典から読み、人に示した印と今の記録を照らして、「合意と受け入れ」の節に、契約の hash・提示した版の hash・
  出典・人の言葉の逐語を足す。同じ書き込みで「状態」を、合意なら進行中、受け入れなら受け入れ済みにする
  - `--inbox-reply`: 人が Inbox の画面から送った返信。問いの card への答えを持つ返信では、答えた card の message の印だけを読み、
    版が 2 つ以上に分かれれば書かない。持たない返信では、人が引用した message の印を、無ければ返信の相手の message から
    thread を前へさかのぼって最初の印を読む
  - `--session` と `--ref`: 人が Claude Code の session で言った言葉。印は、その言葉より前に agent が会話に示した最後のものを読む

言葉が合意や受け入れを述べているかは、この script は判定しない。呼び出し側が、言葉を読んでから渡す。
印を引数で受けると、agent が提示後の版を渡せてしまう。出典の再利用も、同じ版への差し戻しを受け入れに転用できるため防ぐ。
host の記録では、agent が hc の包みを通さずに端末に打ち込んだ文や、起動引数で渡した prompt は人の手入力と区別できない。

契約の hash は「契約」の節、版の hash は「契約」「対象の作業」「証拠」の 3 節から計算する。行末の空白と節の前後の空行は数えない。

exit code: 0 = 出したか書いた / 1 = 書かずに止まった (理由を stderr。記録は変えない) / 2 = 引数の誤り。

invariant:

1. 人に示した印の版が今の版と違えば書かない
2. 受け入れは、最後の合意の時の契約の hash が今の契約の hash と違えば書かない (present も印を出さない)
3. agent が書いた文は人の言葉として書かない。Inbox では人が画面から送った返信、会話では人が手入力した発話と問いへの答えだけを読む
4. 合意・受け入れ・差し戻し・取り下げの出典として書いてある言葉を、もう一度は適用しない (個別の許可の出典は数えない)
5. 読める形の版でない記録・節が 1 つずつそろわない記録・雛形に無い「## 」の節がある記録 (契約の一部が hash の外に出る)・状態が合意前でも受け入れ待ちでもない記録には書かない
6. 書き込みは一時 file からの置き換えで行い、途中で止まっても記録は前のままか、書き終えた形のどちらかになる
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent / "../../worklist/scripts"))
import inbox_messages  # noqa: E402

FORMAT_VERSION = "1"
CONTRACT, WORK, EVIDENCE, CONSENT = "契約", "対象の作業", "証拠", "合意と受け入れ"
# 雛形が持つ「## 」の節。契約を別の節に割ると hash の外に出るので、ほかの節があれば止まる
SECTIONS = (CONTRACT, WORK, EVIDENCE, "今の状態と次の一手", CONSENT, "goal の終わり", "進めた session")
# 求める決定: 今の状態 -> (決定の名前, 決めた後の状態)
DECISIONS = {"合意前": ("合意", "進行中"), "受け入れ待ち": ("受け入れ", "受け入れ済み")}
AGREED = "合意"
PERMISSION = "個別の許可"
HASH_LABEL = "契約の hash"
SOURCE_LABEL = "出典"
# 人の入力だけを返すと確かめてある入力元。ほかの入力元の human-words には、自動で送った依頼も入りうる
SOURCE = "claude"
TRANSCRIPT_QUERY = Path(__file__).absolute().parent / "../../transcript-query/scripts/transcript_query.py"
MARK_RE = re.compile(r"goal-drive (?P<decision>合意|受け入れ): (?P<goal>\S+) 契約=(?P<contract>[0-9a-f]{16}) 版=(?P<version>[0-9a-f]{16})")
FENCE_RE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})")


class Refused(Exception):
    """書かずに止まる理由。"""


@dataclasses.dataclass(frozen=True)
class Mark:
    decision: str
    goal: str
    contract: str
    version: str

    def __str__(self) -> str:
        return f"goal-drive {self.decision}: {self.goal} 契約={self.contract} 版={self.version}"


@dataclasses.dataclass(frozen=True)
class Words:
    text: str
    source: str
    shown: str  # 人の言葉より前に、agent が人に示した文


def _outside_fences(lines: list[str]) -> list[tuple[int, str]]:
    """code fence の外の行と、その位置。人の言葉の中の見出しの形の行を、記録の見出しと読まないために使う。"""
    kept, fence = [], None
    for index, line in enumerate(lines):
        opened = FENCE_RE.match(line)
        if fence is None and opened:
            fence = opened.group(1)
        elif fence is None:
            kept.append((index, line))
        elif opened and opened.group(1).startswith(fence) and not line.strip().strip(fence[0]):
            fence = None
    if fence is not None:
        raise Refused("記録の code fence が閉じていない")
    return kept


class Record:
    def __init__(self, path: Path) -> None:
        try:
            self.lines = path.read_text(encoding="utf-8").split("\n")
        except (OSError, UnicodeDecodeError) as e:
            raise Refused(f"記録を読めない ({path}: {e})") from e
        self.goal = path.stem
        self._plain = _outside_fences(self.lines)
        self._headings = [(index, line[3:].strip()) for index, line in self._plain if line.startswith("## ")]
        unknown = [heading for _index, heading in self._headings if heading not in SECTIONS]
        if unknown:
            raise Refused(f"記録に雛形に無い節がある ({'・'.join(unknown)})。契約と証拠の中の見出しは「### 」にする")
        version = self._head_value("形の版")[1]
        if version != FORMAT_VERSION:
            raise Refused(f"記録の形の版が {version} で、読める版 {FORMAT_VERSION} でない")
        self._state_at, self.state = self._head_value("状態")

    def _head_value(self, label: str) -> tuple[int, str]:
        end = self._headings[0][0] if self._headings else len(self.lines)
        prefix = f"- {label}:"
        found = [(index, line.removeprefix(prefix).strip()) for index, line in self._plain if index < end and line.startswith(prefix)]
        if len(found) != 1:
            raise Refused(f"記録の先頭に「{prefix}」の行が {len(found)} 個ある (1 個にする)")
        return found[0]

    def _span(self, name: str) -> tuple[int, int]:
        at = [n for n, (_index, heading) in enumerate(self._headings) if heading == name]
        if len(at) != 1:
            raise Refused(f"記録に「## {name}」の節が {len(at)} 個ある (1 個にする)")
        following = self._headings[at[0] + 1:]
        return self._headings[at[0]][0] + 1, following[0][0] if following else len(self.lines)

    def _digest(self, *names: str) -> str:
        parts = []
        for name in names:
            start, end = self._span(name)
            body = "\n".join(line.rstrip() for line in self.lines[start:end]).strip("\n")
            if not body:
                raise Refused(f"記録の「## {name}」の節が空")
            parts.append(f"## {name}\n{body}")
        return hashlib.sha256("\n\n".join(parts).encode("utf-8")).hexdigest()[:16]

    def _consent_values(self, label: str) -> list[tuple[str | None, str]]:
        """「合意と受け入れ」の `- <label>:` の行の、項の種類 (「### 」の最初の語) と値。"""
        start, end = self._span(CONSENT)
        block, values = None, []
        for index, line in self._plain:
            if not start <= index < end:
                continue
            if line.startswith("### "):
                block = line[4:].split()[0] if line[4:].split() else None
            elif line.startswith(f"- {label}:"):
                values.append((block, line.partition(":")[2].strip()))
        return values

    def _agreed_contract(self) -> str:
        digests = [value for block, value in self._consent_values(HASH_LABEL) if block == AGREED]
        if not digests:
            raise Refused("記録に合意が無いので、受け入れを扱えない")
        return digests[-1]

    def refuse_if_applied(self, word_id: str) -> None:
        """個別の許可のほかの項に、出典として書いてある言葉なら Refused。"""
        # id の一部だけの一致 (u3:1 と u3:12) を同じ言葉と読まない
        used = re.compile(rf"(?<![\w:-]){re.escape(word_id)}(?![\w:-])")
        for block, source in self._consent_values(SOURCE_LABEL):
            if block != PERMISSION and used.search(source):
                raise Refused(f"{word_id} は、もう{block}の出典として書いてある")

    def mark(self) -> Mark:
        """今の記録の版を表す印。合意も受け入れも求められない記録なら Refused。"""
        if self.state not in DECISIONS:
            raise Refused(f"goal の状態が「{self.state}」で、合意も受け入れも求められない ({' か '.join(DECISIONS)} のときだけ)")
        decision = DECISIONS[self.state][0]
        mark = Mark(decision, self.goal, self._digest(CONTRACT), self._digest(CONTRACT, WORK, EVIDENCE))
        if decision != AGREED:
            agreed = self._agreed_contract()
            if agreed != mark.contract:
                raise Refused(f"合意の後に契約が変わっている (合意の時 {agreed}、今 {mark.contract})")
        return mark

    def with_consent(self, mark: Mark, words: Words, at: str) -> str:
        """人の言葉を足し、状態を進めた記録の全文。"""
        longest = max((len(run) for run in re.findall(r"`+", words.text)), default=0)
        fence = "`" * max(3, longest + 1)
        block = [f"### {mark.decision} {at}", "", f"- {HASH_LABEL}: {mark.contract}", f"- 提示した版の hash: {mark.version}",
                 f"- {SOURCE_LABEL}: {words.source}", "- 人の言葉 (逐語):", "", f"{fence}text", *words.text.split("\n"), fence]
        lines = list(self.lines)
        lines[self._state_at] = f"- 状態: {DECISIONS[self.state][1]}"
        start, end = self._span(CONSENT)
        while end > start and not lines[end - 1].strip():
            end -= 1
        return "\n".join([*lines[:end], "", *block, *lines[end:]]).rstrip("\n") + "\n"


def inbox_words(message_id: str) -> Words:
    reply = inbox_messages.read_person_reply(message_id)
    on_cards = inbox_messages.messages_answered_on_cards(reply)
    answered = inbox_messages.messages_answered_in_words(reply) if on_cards is None else on_cards
    marked = [m for m in answered if MARK_RE.search(m["body"])]
    if on_cards is not None and len({list(MARK_RE.finditer(m["body"]))[-1].group() for m in marked}) > 1:
        raise Refused(f"返信 {message_id} は、版の違う印を持つ message 2 つ以上に答えているので、どの版への言葉か決まらない")
    shown = marked[0] if marked else None
    source = f"Inbox の返信 {message_id}" + (f" (示した message {shown['id']})" if shown else "")
    return Words(inbox_messages.person_words(reply), source, shown["body"] if shown else "")


def query_human_words(session_id: str) -> list[dict]:
    """観測の呼び出し口から、session の人の言葉を、その前に agent が示した文つきで引く。"""
    argv = [str(TRANSCRIPT_QUERY), "--source", SOURCE, "named", "human-words", "--consumer", "goal-drive",
            "--param", f"session_id={session_id}", "--param", "shown=1"]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, check=False)
        result = json.loads(done.stdout)
        if "stopped" in result:
            raise Refused(f"会話の記録を引けない: {done.stdout.strip()}")
        return json.loads(Path(result["path"]).read_text(encoding="utf-8"))["rows"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        stderr = done.stderr.strip() if "done" in locals() else ""
        raise Refused(f"会話の記録を引けない ({e}) {stderr}") from e


def session_words(session_id: str, ref: str) -> Words:
    shown = []
    for row in query_human_words(session_id):
        shown += [row["shown"], row["question"] or ""]
        if row["ref"] == ref:
            inbox_messages.refuse_transcript_row(row)
            return Words(row["text"], f"{SOURCE} の session {session_id} の発話 {ref}", "\n".join(shown))
    raise Refused(f"session {session_id} に、人の言葉 {ref} が無い")


def check_shown(shown: str, now: Mark) -> None:
    """人に示した最後の印が、今の記録と同じかを確かめる。"""
    marks = [Mark(**found.groupdict()) for found in MARK_RE.finditer(shown)]
    if not marks:
        raise Refused("人に示した文に印 (present の出力) が無いので、どの版への言葉か決まらない")
    last = marks[-1]
    if (last.decision, last.goal) != (now.decision, now.goal):
        raise Refused(f"人に示したのは「{last}」で、今求めている {now.goal} の{now.decision}でない")
    if last != now:
        raise Refused(f"人に示した版と今の記録が違う (示した印: {last} / 今: {now})。今の内容を示し直す")


def replace_file(path: Path, text: str) -> None:
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temp, path)
    except OSError:
        Path(temp).unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("present").add_argument("record", type=Path)
    w = commands.add_parser("write")
    w.add_argument("record", type=Path)
    origin = w.add_mutually_exclusive_group(required=True)
    origin.add_argument("--inbox-reply", metavar="MESSAGE_ID")
    origin.add_argument("--session", metavar="SESSION_ID")
    w.add_argument("--ref")
    args = p.parse_args(argv)
    if args.command == "write" and bool(args.session) != bool(args.ref):
        p.error("--session と --ref は一緒に渡す")
    try:
        record = Record(args.record)
        if args.command == "write":
            record.refuse_if_applied(args.inbox_reply or args.ref)
        mark = record.mark()
        if args.command == "present":
            print(mark)
            return 0
        words = inbox_words(args.inbox_reply) if args.inbox_reply else session_words(args.session, args.ref)
        check_shown(words.shown, mark)
        at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        replace_file(args.record, record.with_consent(mark, words, at))
    except (Refused, inbox_messages.InboxError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{mark.decision}を書いた: {args.record.resolve()} (状態: {DECISIONS[record.state][1]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
