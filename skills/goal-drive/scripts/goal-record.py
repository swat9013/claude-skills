#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の記録 (goal 1 つにつき 1 つの SQLite の file) を読み書きする。

goal を進めるセッション・対話用のセッション・dashboard (goal-dashboard.py が module として読む) が同じこの script を通す。
goal の状態の行 (契約・状態・issue・問い・証拠・起きたこと) は `driver_rows` に、goal を進めるセッションだけが書く。
依頼・知らせ・人の答えと acknowledgement は、同じ file の中の goal の mailbox に書く (読み書きは knowledge の mailbox の
`mailbox.py` を module として読んで行う)。mailbox の書き込み先は書き手ごとに分かれ、`driver` は goal を進めるセッション、
`dialog` は対話用のセッション、`dashboard` は dashboard だけが書く。subcommand の群 (`driver` / `dialog`) が書き手を決める。
依頼は種類が request、知らせは notice、dashboard が書く人の答えと Command Message (人が画面で送った合意・受け入れ・差し戻しの言葉。
どの言葉かを header の `command` に、画面に出した記録の版を header の `basis` に持つ) は reply の message にする。本文は文面だけで、goal が要る欄
(依頼の宛先の名前・問いの番号) は message の header に置く。知らせが応える依頼の行は、header ではなく message の応える先
(mailbox の `reply_to`) に置く。
どの行も追記だけで、書き換えも消しもしない。今の状態 (goal の状態・goal が引く issue・答えの無い判断待ち) は行から組み立てる。

`<db>` は記録の file の path。記録の形の版 (`meta` の `version`) が VERSION と違う file は、どの subcommand も読まない。

goal を進めるセッション (`driver`):

- `driver create <db> --issue-repo <置き場> --cl-repo <置き場> --tracker <gh|glab|other>`: 記録を作る (状態は 合意前)。file が既にあれば exit 1
- `driver contract <db> --file <JSON>`: goal 契約の案 (`result`・`acceptance`・`invariants`・`out_of_scope` の 4 欄) を書く。合意前の間だけ
- `driver state <db> <状態> [--words-file <file>] [--reason <文>]`: goal の状態を進める。人が決める遷移 (合意・受け入れ・
  差し戻し・取り下げ) は `--words-file` に人の言葉を逐語で渡し、差し戻しは `--reason` も渡す。遷移は TRANSITIONS の表に従う。
  人の言葉を渡したのに今の状態がその遷移の元の状態に無ければ、状態を変えず、当てなかったことと理由を起きたことに書いて exit 1
- `driver apply-command <db> dashboard:<行の番号>`: dashboard が書いた Command Message (合意・受け入れ・差し戻し) を読み、書かれた後に
  goal の状態も goal 契約の案も証拠も書き換わっていなければ、本文を人の言葉 (差し戻しなら理由も) として状態を進め、書き換わっていれば
  当てなかったことと理由を起きたことに書く。どちらも同じ transaction で、その行に acknowledgement を書く。stdout に、当てたか
  `applied`・今の状態 `state`・当てなかった理由 `reason` を JSON で出す。Command Message でない行と、acknowledgement の付いた行は exit 1
- `driver issue <db> <add|remove> <置き場>#<N> --reason <文>`: goal が引く issue を足し引きする
- `driver question <db> --file <JSON>`: 判断待ちに問いを積み (`question`・`options`・`recommendation`・`raised_by`)、番号 `Q<n>` を出す。
  CL の説明文の人が判断する件から積む問いは、任意の鍵 `item` に `{"cl": <CL の tracker の page の URL>, "number": <件の番号 (1 から)>}` を
  持つ。同じ `item` の問いが既にあれば、答えの有無によらず積まずに exit 1 (同じ件を重ねて積まない)
- `driver request <db> --to <対話セッションの名前> --file <依頼文の file>`: 対話用のセッションへの依頼の行を書き、行の番号を出す
- `driver human-request <db> [--issue <置き場>#<N>] --file <依頼文の file>`: 人に宛てた依頼の行 (人手でしか進まない作業) を書き、行の番号を出す。
  受け手は dashboard で、人が画面で確かめたと操作したときに acknowledgement が、応えたときに応える行 (このセッションに宛てた返答) が付く。
  `--issue` は依頼が指す issue で、同じ issue への依頼に応える行の無いものがあれば、書かずに exit 1。goal が受け入れ済みか取り下げなら、
  dashboard は終わった goal の対応待ちを出さず依頼が人に届かないので、書かずに exit 1 (人には `herdr notification show` で知らせる)
- `driver evidence <db> --file <JSON>`: 受け入れ条件の証拠 (`condition`・`target`・`checked_at`・`fact`) を書く
- `driver event <db> --text <文>`: 起きたことを追記する
- `driver open-human-requests <db>`: 人に宛てた依頼と人に宛てた知らせのうち、dashboard が対応待ちに出しているものを JSON の配列で出す
  (`ref`・`issue`・`at`・人が確かめたか `acknowledged`)。goal が受け入れ済みか取り下げなら、dashboard は終わった goal の対応待ちを
  出さないので、空の配列を出す
- `driver unread <db>`: goal を進めるセッションに宛てた行 (dashboard の答えと、対話用のセッションの知らせと、人に宛てた依頼への
  人の応えと、Command Message) のうち、acknowledgement の無いものを JSON の配列で出す。人の応えは `qid` も `qids` も持たず、`reply_to` に
  応える先の依頼 (`driver:<行の番号>`) を持つ。Command Message は `command` (`合意`・`受け入れ`・`差し戻し`) を持ち、`kind` が `command`
- `driver open-requests <db>`: 対話用のセッションへの依頼の行のうち、応える行 (知らせ) の無いものを、acknowledgement の有無に
  よらず JSON の配列で出す
- `driver close-request <db> <依頼の行の番号>`: 対話用のセッションが知らせの行を書けず、人が知らせの全文を goal を進めるセッションに
  伝えた依頼に、そのことを記す決まった文の知らせを応える行として書き、行の番号を出す。既に応える行のある依頼には書かない。人が伝えた全文は行に写さない (受け取った
  本文を agent が打ち直して行にしない)。goal を進めるセッションが自分で書いて読んだ行なので、同じ transaction で acknowledgement も
  書く (`unread` と `wait` に出さない)
- `driver close-request <db> <依頼の行の番号> --rehanded-to <渡し直した依頼の行の番号>`: 宛先の対話用のセッションが残っていない
  依頼を新しい依頼として渡し直したら、元の依頼に、渡し直した先の依頼の行の番号 (header の `rehanded_to` と本文) を持つ応える行を
  書く。渡し直した先が依頼の行でなければ exit 1
- `driver session-reply <db> --request <依頼の行の番号> --words-file <file>`: 人が goal を進めるセッションで言った、人に宛てた依頼への応えを、
  人の言葉の逐語で、その依頼に応える行として書き、行の番号を出す (dashboard を起こせないときと、人がセッションで応えたとき)。
  応える行が既にあれば exit 1
- `driver session-answer <db> --question Q<n>... --words-file <file>`: 人が goal を進めるセッションで言った判断待ちへの答えを、
  人の言葉の逐語で書き、行の番号を出す (session で受けた答え)。`--question` には、その言葉が答える問いの番号をすべて並べる。
  2 つ以上を並べた行は、問いごとに分けない一括の答えになる。mailbox には載せない
- `driver reading <db> <dashboard|session>:<行の番号> --question Q<n> (--option <n> | --unresolved) [--reason-file <file>]`: 一括の答えの行 (dashboard が
  「まとめて答える」で書いた行か、問いの番号を 2 つ以上持つ session で受けた答え) を問い 1 つに当てた読み (答えの当てはめ) を書き、行の番号を出す。
  `--option` は問いの選択肢の何番目 (1 から) かで、行には選択肢の文を逐語で写す。選択肢が 1 つに決まらなければ `--unresolved` に
  する。その問いだけへの人の答え (問い 1 つへの dashboard の答えの行・知らせ・session で受けた答えのうち、下の決まらなかった当てはめで
  数えなくなったものを除く) がある問いと、元の行が番号を持たない問いには書かずに exit 1。一括の答えの行に `--reason-file` を付けると exit 1。
  元が問い 1 つへの dashboard の答えの行 (header にその問いの番号を持つ行で、答えに数えるもの) なら、その行から答えが決まらなかったことを記す当てはめだけを書く:
  `--unresolved` と、決まらなかった理由の文の file `--reason-file` (空は exit 1) が要り、`--option` は exit 1。この当てはめが付いた答えの行と、
  それより前に書かれた同じ問いへの人の答えは、問い 1 つへの人の答えに数えないので、問いは答えの無い問いに戻る。知らせと session で
  受けた答えは元にしない。同じ元と問いの当てはめが既にあれば、同じ読み (選択肢と理由) なら書かずにその行の番号を出し、違う読みなら exit 1
- `driver relay <db> <dashboard|dialog|session|reading>:<行の番号> --out <file> --question-out <file> [--ack]`: 問い 1 つへの人の答え
  (dashboard の答えの行・知らせ・session で受けた答え) か、選択肢を持つ答えの当てはめの本文 (当てはめなら選択肢の文) を、`--out` の
  file へ逐語で写し、答えた問いの選択肢と推奨を `--question-out` の file へ JSON (`options` と `recommendation` は記録にある問いの
  値の逐語) で写す (答えを運ぶ役が本文を打ち直さないため)。file が既にあれば上書きする。stdout には、写した答えの file の絶対 path
  `file` と、答えの出典 `source` (`goal` は記録の file の名前から拡張子を除いた goal の識別子・`question` は問いの番号・`row` は
  写した行・`question_file` は選択肢と推奨を写した file の絶対 path。当てはめなら `bulk` に元の一括の答えの行) を JSON で出す。
  写せる行でないとき (決まらなかったことを記した当てはめが付いた答えの行と、それより前の同じ問いへの答えを含む) と、どちらかの
  file に書けないときは exit 1。`--ack` を付けると、2 つの file を写し終えた後に同じ操作で
  写した行に acknowledgement を書く (どちらかの file に書けなければ書かず、行は `unread` に残る)。`--ack` が無ければ記録は読むだけで、行は `unread` に残る。
  acknowledgement を受けない行 (session で受けた答え・答えの当てはめ) と、acknowledgement の付いた行に `--ack` を付けると、写さずに exit 1
- `driver ack <db> <dashboard|dialog>:<行の番号>...`: 読んだ行に acknowledgement を書く。宛てた行でない・既に付いている行と、
  Command Message (`driver apply-command` で扱う) は exit 1
- `driver wait <db> [--held <dashboard|dialog>:<行の番号>...] [--interval <秒>]`: goal を進めるセッションに宛てた行のうち、
  acknowledgement が無く `--held` に無いものが 1 つでもあれば、それを 1 行ずつ出して exit 0 で終わる。無い間は何も出さずに待つ
  (起動した時点で既にある行でも終わるので、待っていない間に書かれた行を落とさない)。`--held` は、読んだが扱い終えずに
  acknowledgement を書かないでいる行で、それでは終わらない。記録が読めなくなったら exit 1
- `driver wait-ack <db> <依頼の行の番号> --timeout <秒>`: 依頼の行に対話用のセッションの acknowledgement が付けば exit 0、
  付かないまま時間が切れたら exit 3
- `driver show <db> [--question Q<n>]`: 行から組み立てた記録の全体を JSON で出す。`--question` を付けると、その問い 1 件
  (問い・選択肢と推奨・問いを上げた作業・問い 1 つへの人の答え `answers`・決まらなかった当てはめで数えなくなった人の答え `set_aside`・
  その問いを含む一括の答え `bulk`・答えの当てはめ `readings` (決まらなかった理由の文 `reason` と、元の行の種類 `kind` を含む。`kind` は
  一括の答えの行を元にしたものが `bulk`、問い 1 つへの答えから決まらなかったものが `answer-unresolved`)・答えの無い問いか `open`) だけを出す。
  無い問いは exit 1
- `driver list <置き場の root>`: root の下の database file (`.db`) の記録を 1 件 1 行の JSON で出す (`path`・`state`、読めない file は
  `unreadable` に理由)

対話用のセッション (`dialog`):

- `dialog read <db> <依頼の行の番号>`: 依頼の宛先と依頼文を出す
- `dialog ack <db> <依頼の行の番号>`: 依頼を読んだ acknowledgement を書く。既に付いていれば exit 1
- `dialog notice <db> --request <依頼の行の番号> [--question Q<n>] --file <知らせの file>`: 知らせを書く。人の答えを運ぶ知らせは
  `--question` に問いの番号を付け、file に人の言葉を逐語で書く
- `dialog human-notice <db> --request <依頼の行の番号> --file <知らせの file>`: 人に宛てた知らせの行 (人がこのセッションに打つ 1 行) を書き、
  行の番号を出す。受け手は dashboard で、人が確かめたと操作したときに acknowledgement が付く。応える行は付かない。
  `--request` は、このセッションが受けた依頼の行 (画面に出す書き手の名前を、その宛先の名前から引く。その依頼に応える行が付くと、dashboard は知らせを出さなくなる)。
  その依頼に応える行が既にあるか、その依頼についての知らせが既にあれば、書かずに exit 1

exit code: 0 = 成功 / 1 = 記録の規則に反する操作か、読めない記録 (理由を stderr) / 2 = 引数の誤り /
3 = `wait-ack` の時間切れ。

invariant:

1. 版の違う記録・記録でない file は、読みも書きもせず exit 1 (読めたものとして扱わない)
2. 合意前でない goal の契約は書かない (合意の後は契約を書き換えない)
3. 状態の遷移は TRANSITIONS の表にあるものだけで、人が決める遷移は人の言葉が無ければ書かない
4. acknowledgement は読み手に宛てた行にだけ、1 つの行に 1 つまで書く
5. dashboard の答えと問いの番号を付けた知らせは、ある問いにだけ書く。答えの付いた問いにも書き、その問いの 2 つ目の答えの行になる
   (人が答え直すことと、別の経路で付いた答えの後に人が送ることがあるので、1 つの問いに複数を許す)。「推奨で答える」の答えの行は、
   記録にある推奨の文の逐語にし、推奨の無い問いには書かない。「全部を推奨で答える」は、渡された問いのうち答えの無い問いにだけ書く
6. `unread` と `wait` が挙げるのは goal を進めるセッションに宛てた行 (答えと知らせ) のうち acknowledgement の無いものだけで、
   `wait` は起動した時点で既にある行でも終わる (起こし直す前後に書かれた行を落とさない)
7. 既にある file に `create` しない (前の goal の記録を消さない)。作りかけの file を置き場に残さない
8. 知らせが応える依頼の行は message の応える先に置き、header に置かない
9. 一括の答えは問いごとに分けず 1 行で持ち、それだけでは問いを答えの無い問いから外さない。答えの無い問いは、問い 1 つへの人の答えも
   選択肢を持つ答えの当てはめも無い問い。答えの当てはめは人の答えの行と別の行 (`driver_rows`) にし、選択肢の文は問いの選択肢の逐語に
   する。問い 1 つへの人の答えがある問いには、一括の答えの当てはめを書かない。問い 1 つへの dashboard の答えの行を元にした当てはめは、
   答えが決まらなかったことと理由の文だけを持ち、付いた答えの行とそれより前の同じ問いへの人の答えを、問い 1 つへの人の答えに数えなくする
   (数えない答えは問いを上げた作業へ写さない)
10. 人に宛てた依頼と知らせの acknowledgement と、依頼に応える行は、dashboard の書き込み先に、人が画面で操作したときにだけ書く。
    例外は、人が goal を進めるセッションで言った応えで、そのセッションが人の言葉の逐語で自分の書き込み先に応える行を書く
    (`driver session-reply`)。応える行は、どちらの書き手のものも合わせて依頼 1 つに 1 つまで。dashboard は、応える行を書くときに
    acknowledgement が無ければ一緒に書く。知らせには応える行を書かない。対話用のセッションへの依頼を読む操作は、人に宛てた依頼を受け取らない
11. Command Message は、dashboard が、今の状態がその言葉の指す遷移の元の状態にあり (合意は goal 契約の案があるときだけ)、画面に出した後に状態も契約の案も証拠も書き換わって
    いず、その goal に acknowledgement の無い Command Message が無いときにだけ書く。本文は、合意と受け入れでは決まった文、差し戻しでは
    人が入力した文 (空なら書かない) にする。goal を進めるセッションは、書かれた後に状態も契約の案も証拠も書き換わっていない Command Message
    だけを当て、当てるか当てなかったことを残すのと同じ transaction で acknowledgement を書く
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mailbox = _load("swat_mailbox", (HERE / "../../mailbox/scripts/mailbox.py").resolve())

VERSION = "3"
# goal の mailbox の書き手 (書き込み先は書き手ごと)
WRITERS = ("driver", "dialog", "dashboard")
SCHEMA = [
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE driver_rows (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL)",
]
STATES = ("合意前", "進行中", "受け入れ待ち", "受け入れ済み", "取り下げ")
# (今の状態, 次の状態) → 遷移の名前と、人の言葉が要るか
TRANSITIONS = {
    ("合意前", "進行中"): ("合意", True),
    ("進行中", "受け入れ待ち"): ("証拠がそろった", False),
    ("受け入れ待ち", "受け入れ済み"): ("受け入れ", True),
    ("受け入れ待ち", "進行中"): ("差し戻し", True),
    ("合意前", "取り下げ"): ("取り下げ", True),
    ("進行中", "取り下げ"): ("取り下げ", True),
    ("受け入れ待ち", "取り下げ"): ("取り下げ", True),
}
# 進んでいる goal の状態 (遷移の元になる状態)。受け入れ済みと取り下げは終わった goal で、対応待ちを持たない
ACTIVE_STATES = tuple(s for s in STATES if any(src == s for src, _ in TRANSITIONS))
TRACKERS = ("gh", "glab", "other")
CONTRACT_KEYS = ("result", "acceptance", "invariants", "out_of_scope")
QUESTION_KEYS = ("question", "options", "recommendation", "raised_by")
# 問いの任意の鍵 item (CL の人が判断する件から積んだ問いの、CL の URL と件の番号) の鍵
ITEM_KEYS = ("cl", "number")
CL_URL_RE = re.compile(r"https?://\S+")
EVIDENCE_KEYS = ("condition", "target", "checked_at", "fact")
# mailbox の message の種類 → この script の出力での行の kind (dashboard が書く人の答えは返答の message)
ROW_KIND = {"reply": "answer"}
# Command Message の言葉 → (遷移の元の状態, 先の状態, 本文の決まった文。差し戻しは人が入力した文なので None)
COMMANDS = {
    "合意": ("合意前", "進行中", "goal 契約に合意する"),
    "受け入れ": ("受け入れ待ち", "受け入れ済み", "goal を受け入れる"),
    "差し戻し": ("受け入れ待ち", "進行中", None),
}
assert all((src, dst) in TRANSITIONS for src, dst, _ in COMMANDS.values()), "Command Message の言葉は TRANSITIONS の遷移を指す"
# 人の合意と受け入れを待つ状態 → dashboard が出す待ちの種類 (差し戻しは受け入れの待ちの操作)
DECISION_WAITS = {"合意前": "合意", "受け入れ待ち": "受け入れ"}
assert all(COMMANDS[word][0] == src for src, word in DECISION_WAITS.items()), "待ちの種類は、その状態から送れる言葉"
# 記録の版に数える行: 人が合意か受け入れを決める材料 (状態・goal 契約の案・証拠)
BASIS_KINDS = ("state", "contract", "evidence")
# 版が変わったことを人に示す句 (拒否の理由と、当てなかった理由が使う)
CHANGED = "、goal の状態・契約の案・証拠のどれかが書き換わった"
ISSUE_REF_RE = re.compile(r"[^\s#]+#[0-9]+")
QUESTION_ID_RE = re.compile(r"Q([0-9]+)")
# goal を進めるセッションが driver_rows に書く、人の言葉の行とシステムの読みの行の kind
SESSION_ANSWER = "session_answer"
READING = "reading"
# 答えの当てはめの種類 (元の行で決まる): 一括の答えの行を問い 1 つに当てたもの / 問い 1 つへの答えから決まらなかったことを記したもの
READING_BULK = "bulk"
READING_ANSWER_UNRESOLVED = "answer-unresolved"


# 記録の規則に反する操作か、読めない記録。message が理由。mailbox の拒否も同じ型で受ける
RecordError = mailbox.MailboxError
now = mailbox.now
_write = mailbox.transaction


def connect(db: Path) -> sqlite3.Connection:
    """版を確かめた記録を開く。記録でない・版が違う file は RecordError。"""
    if not db.is_file():
        raise RecordError(f"記録の file が無い: {db}")
    conn = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
        if row is not None and row[0] == VERSION:
            conn.execute("SELECT 1 FROM driver_rows LIMIT 1")
            missing = set(WRITERS) - set(mailbox.writers(conn))
            if missing:
                raise sqlite3.DatabaseError(f"mailbox の書き込み先が無い: {', '.join(sorted(missing))}")
    except sqlite3.Error as e:
        conn.close()
        raise RecordError(f"goal の記録として読めない ({db}: {e})") from e
    if row is None or row[0] != VERSION:
        conn.close()
        raise RecordError(f"記録の形の版が違う ({db}: {row[0] if row else '版なし'}。読める版は {VERSION})")
    return conn


def create(db: Path, issue_repo: str, cl_repo: str, tracker: str) -> None:
    """goal の mailbox と goal の状態の表を、1 つの file に作る (作りかけの file を置き場に残さないのは mailbox の create が持つ)。"""
    def goal_tables(conn: sqlite3.Connection) -> None:
        for stmt in SCHEMA:
            conn.execute(stmt)
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [("version", VERSION), ("issue_repo", issue_repo), ("cl_repo", cl_repo), ("tracker", tracker)],
        )
        _append(conn, "state", {"state": "合意前"})

    mailbox.create(db, WRITERS, extra=goal_tables)


def _append(conn: sqlite3.Connection, kind: str, body: dict) -> int:
    cur = conn.execute(
        "INSERT INTO driver_rows (at, kind, body) VALUES (?, ?, ?)", (now(), kind, json.dumps(body, ensure_ascii=False))
    )
    return cur.lastrowid


def append(conn: sqlite3.Connection, kind: str, body: dict) -> int:
    """goal の状態の行を書く (goal を進めるセッションだけ)。"""
    with _write(conn):
        return _append(conn, kind, body)


def rows(conn: sqlite3.Connection, kind: str | None = None) -> list[dict]:
    sql = "SELECT id, at, kind, body FROM driver_rows"
    args: list = []
    if kind is not None:
        sql += " WHERE kind = ?"
        args.append(kind)
    return [{"id": i, "at": at, "kind": k, **json.loads(b)} for i, at, k, b in conn.execute(sql + " ORDER BY id", args)]


def _row(m: dict) -> dict:
    """mailbox の message を、この script が出す行の形 (書き手・番号・header の欄・文面の `text`) にする。

    header の `qid`・`to` が文字列でない行は、header を捨てて `malformed` に理由を付けて返す (行は残り、読み手が扱いを決める)。"""
    header = m["header"]
    qids = header.get("qids", [])
    if not all(isinstance(header.get(k, ""), str) for k in ("qid", "to")) or not (
            isinstance(qids, list) and all(isinstance(q, str) for q in qids)) or (
            "command" in header and not _is_command(m)):
        header = {"malformed": "header が goal の記録の形でない"}
    kind = "command" if _is_command(m) else ROW_KIND.get(m["kind"], m["kind"])
    return {
        **header, "text": m["body"],
        "table": m["writer"], "id": m["id"], "at": m["at"], "kind": kind, "reply_to": m["reply_to"],
    }


def _is_command(m: dict) -> bool:
    """dashboard が goal を進めるセッションに宛てて書いた Command Message か (header の言葉と記録の版が形どおりか)。"""
    h = m["header"]
    return (m["writer"] == "dashboard" and m["to"] == "driver" and m["kind"] == "reply" and h.get("command") in COMMANDS
            and isinstance(h.get("basis"), int) and not isinstance(h.get("basis"), bool))


def current_state(conn: sqlite3.Connection) -> str:
    return rows(conn, "state")[-1]["state"]


def _require_keys(body: object, keys: tuple[str, ...], what: str) -> dict:
    if not isinstance(body, dict) or any(k not in body for k in keys):
        raise RecordError(f"{what} の JSON は鍵 {', '.join(keys)} を持つ object にする")
    return {k: body[k] for k in keys}


def set_contract(conn: sqlite3.Connection, contract: object) -> None:
    body = _require_keys(contract, CONTRACT_KEYS, "goal 契約")
    with _write(conn):
        state = current_state(conn)
        if state != "合意前":
            raise RecordError(f"goal 契約は合意前の間だけ書ける (今の状態: {state})。欄を変えるなら取り下げて新しい goal にする")
        _append(conn, "contract", body)


def set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None) -> None:
    """goal の状態を進める。人の言葉を渡したのに今の状態がその遷移の元の状態に無ければ、当てなかったことを起きたことに書いて RecordError。"""
    with _write(conn):
        old = current_state(conn)
        if (old, new) in TRANSITIONS or not (words and words.strip()):
            _set_state(conn, new, words, reason)
            return
        refused = f"人の言葉を当てなかった: {old} から {new} へは進めない (今の状態は、言葉の指す遷移の元の状態に無い)"
        _append(conn, "event", {"text": refused})
    raise RecordError(refused)


def _set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None, command_ref: str | None = None) -> None:
    words = words if words and words.strip() else None
    reason = reason if reason and reason.strip() else None
    old = current_state(conn)
    step = TRANSITIONS.get((old, new))
    if step is None:
        raise RecordError(f"{old} から {new} へは進めない")
    name, needs_words = step
    if needs_words and not words:
        raise RecordError(f"{name} には人の言葉 (--words-file) が要る")
    if name == "差し戻し" and not reason:
        raise RecordError("差し戻しには理由 (--reason) が要る")
    if name == "合意" and not rows(conn, "contract"):
        raise RecordError("goal 契約の案が無いまま合意にできない")
    body: dict = {"state": new, "transition": name}
    if command_ref:
        body["command_ref"] = command_ref
    if words:
        body["words"] = words
    if reason:
        body["reason"] = reason
    _append(conn, "state", body)


def basis(conn: sqlite3.Connection) -> int:
    """記録の版: 人が決める材料 (BASIS_KINDS の行) を書くたびに大きくなる (材料が書き換わったかを、この値の違いで見る)。"""
    return basis_of(rows(conn))


def basis_of(read: list[dict]) -> int:
    """読んだ行から記録の版を出す (同じ読みから材料と版を出し、読む間に書かれた行の版を古い材料に付けない)。"""
    return max((r["id"] for r in read if r["kind"] in BASIS_KINDS), default=0)


def _commands(conn: sqlite3.Connection) -> list[dict]:
    return [m for m in mailbox.messages(conn, writer="dashboard", recipient="driver") if _is_command(m)]


def command(conn: sqlite3.Connection, word: str, seen: int, text: str | None = None) -> int:
    """dashboard が、人が画面で送った合意・受け入れ・差し戻しを Command Message として goal を進めるセッションに宛てて書く。

    seen は画面に出した記録の版 (basis)。今の状態が言葉の指す遷移の元の状態に無い・画面に出した後に状態か契約の案か証拠が書き換わった・
    その goal に acknowledgement の無い Command Message がある・差し戻しの理由が空なら、書かずに RecordError。"""
    if word not in COMMANDS:
        raise RecordError(f"Command Message の言葉が、{'・'.join(COMMANDS)} のどれでもない")
    src, _, fixed = COMMANDS[word]
    body = fixed if fixed is not None else (text or "")
    if not body.strip():
        raise RecordError("差し戻しの理由が空")
    with _write(conn):
        state = current_state(conn)
        if state != src:
            raise RecordError(f"今の状態 ({state}) では {word} を送れない")
        if word == "合意" and not rows(conn, "contract"):
            raise RecordError("goal 契約の案が無いまま合意を送れない")
        if basis(conn) != seen:
            raise RecordError(f"画面に出した後に{CHANGED}。読み直してから送る")
        acks = mailbox.acknowledged(conn, "driver")
        for m in _commands(conn):
            if ("dashboard", m["id"]) not in acks:
                raise RecordError(f"届くのを待っている Command Message がある (dashboard:{m['id']})")
        return mailbox.post(conn, "dashboard", "driver", "reply", body, {"command": word, "basis": seen})


def apply_command(conn: sqlite3.Connection, mid: int) -> dict:
    """goal を進めるセッションが Command Message を読み、当てるか当てなかったことを残して、同じ transaction で acknowledgement を書く。"""
    with _write(conn):
        found = [m for m in _commands(conn) if m["id"] == mid]
        if not found:
            raise RecordError(f"dashboard:{mid} は Command Message の行でない")
        m = found[0]
        if ("dashboard", mid) in mailbox.acknowledged(conn, "driver"):
            raise RecordError(f"dashboard:{mid} は扱い終えている (acknowledgement が既にある)")
        word = m["header"]["command"]
        _, dst, _ = COMMANDS[word]
        reason = None
        if m["header"]["basis"] != basis(conn):
            reason = f"送った後に{CHANGED}"
            _append(conn, "event", {"text": f"dashboard:{mid} の {word} の Command Message を当てなかった: {reason}"})
        else:
            _set_state(conn, dst, m["body"], m["body"] if word == "差し戻し" else None, f"dashboard:{mid}")
        mailbox.ack(conn, "driver", [("dashboard", mid)])
        return {"applied": reason is None, "state": current_state(conn), "reason": reason}


def _item(item: object) -> dict:
    """問いの item を確かめる。鍵が cl と number だけで、cl が http(s) の URL、number が 1 以上の整数でなければ RecordError。"""
    if not (isinstance(item, dict) and set(item) == set(ITEM_KEYS) and isinstance(item["cl"], str)
            and CL_URL_RE.fullmatch(item["cl"]) and isinstance(item["number"], int)
            and not isinstance(item["number"], bool) and item["number"] >= 1):
        raise RecordError('問いの item は {"cl": <CL の http(s) の URL>, "number": <1 以上の整数>} の object にする')
    return {k: item[k] for k in ITEM_KEYS}


def add_question(conn: sqlite3.Connection, question: object) -> str:
    """問いを積む。item のある問いは、同じ item の問いが答えの有無によらず既にあれば RecordError (同じ件を重ねて積まない)。"""
    body = _require_keys(question, QUESTION_KEYS, "問い")
    if "item" in question:
        body["item"] = _item(question["item"])
    with _write(conn):
        for q in rows(conn, "question"):
            if "item" in body and q.get("item") == body["item"]:
                raise RecordError(f"CL {body['item']['cl']} の件 {body['item']['number']} の問いは既にある ({q['qid']})")
        qid = f"Q{len(rows(conn, 'question')) + 1}"
        _append(conn, "question", {"qid": qid, **body})
    return qid


def answer(conn: sqlite3.Connection, qid: str, text: str) -> int:
    """dashboard が人の答えを書く。答えの付いた問いへの答えは、その問いの 2 つ目の答えの行になる。"""
    if not text.strip():
        raise RecordError("答えが空")
    with _write(conn):
        _question(conn, qid)
        return _post_answer(conn, qid, text)


def answer_with_recommendation(conn: sqlite3.Connection, qid: str) -> int:
    """dashboard が、人が「推奨で答える」を押した問いに、推奨の文を逐語で答えの行として書く。"""
    with _write(conn):
        question = _question(conn, qid)
        if not has_recommendation(question):
            raise RecordError(f"問い {qid} には推奨が無い")
        return _post_answer(conn, qid, question["recommendation"])


def has_recommendation(question: dict) -> bool:
    """問いが「推奨で答える」で答えられるか (推奨が空白でない文字列か)。dashboard の画面もこの判定でボタンを出す。"""
    recommendation = question.get("recommendation")
    return isinstance(recommendation, str) and bool(recommendation.strip())


def _post_answer(conn: sqlite3.Connection, qid: str, text: str) -> int:
    return mailbox.post(conn, "dashboard", "driver", "reply", text, {"qid": qid})


def answer_all_with_recommendation(conn: sqlite3.Connection, qids: list[str]) -> list[str]:
    """dashboard が「全部を推奨で答える」を受け、渡された問いのうち答えが無く推奨のある問いごとに、推奨の文を逐語で答えの行として書く。

    書いた問いの番号を返す。渡す問いは、人が押した時点で画面に出ていた問い (人が読んでいない問いに答えを付けない)。"""
    with _write(conn):
        questions = {q["qid"]: q for q in _questions(conn)}
        for qid in qids:
            if qid not in questions:
                raise RecordError(f"問い {qid} が無い")
        written = [qid for qid in dict.fromkeys(qids) if questions[qid]["open"] and has_recommendation(questions[qid])]
        for qid in written:
            _post_answer(conn, qid, questions[qid]["recommendation"])
        return written


def bulk_answer(conn: sqlite3.Connection, qids: list[str], text: str) -> int:
    """dashboard が、人が答えの無い判断待ちの全体へ入力した文を、逐語で一括の答えの行として 1 行書く。

    行は、渡された問い (送った時点で画面に出ていた、その goal の答えの無い問い) の番号をすべて持つ。同じ問いの組と同じ文の
    一括の答えの行がまだ goal を進めるセッションに読まれていなければ、書かずにその行の番号を返す (一部の goal だけ書けて
    送り直したときに 2 行にしない。読まれた後に送り直した文は、新しい行として届ける)。"""
    if not text.strip():
        raise RecordError("答えが空")
    if not qids:
        raise RecordError("一括の答えを向ける問いが無い")
    numbers = list(dict.fromkeys(qids))
    with _write(conn):
        for qid in numbers:
            _question(conn, qid)
        acks = mailbox.acknowledged(conn, "driver")
        for m in mailbox.messages(conn, writer="dashboard"):
            if m["header"].get("qids") == numbers and m["body"] == text and ("dashboard", m["id"]) not in acks:
                return m["id"]
        return mailbox.post(conn, "dashboard", "driver", "reply", text, {"qids": numbers})


def session_answer(conn: sqlite3.Connection, qids: list[str], text: str) -> int:
    """goal を進めるセッションが、人がそのセッションで言った答えを逐語で書く (問いの番号が 2 つ以上なら一括の答え)。"""
    if not text.strip():
        raise RecordError("答えが空")
    with _write(conn):
        for qid in qids:
            _question(conn, qid)
        return _append(conn, SESSION_ANSWER, {"qids": list(dict.fromkeys(qids)), "text": text})


def _answer_rows(conn: sqlite3.Connection) -> list[tuple[dict, list[str], bool]]:
    """人の答えの行と、その行が答える問いの番号の列と、一括の答えか。

    一括の答えは、dashboard が `qids` に番号を持たせて書いた行 (番号の数によらない) と、問いの番号を 2 つ以上持つ session で
    受けた答え。それ以外 (dashboard の答え・問いの番号を持つ知らせ・問い 1 つの session で受けた答え) は問い 1 つへの答え。"""
    acks = mailbox.acknowledged(conn, "driver")
    out = []
    for r in addressed_to_driver(conn):
        entry = {"via": r["table"], "row": r["id"], "ref": f"{r['table']}:{r['id']}", "at": r["at"], "text": r["text"],
                 "acknowledged": (r["table"], r["id"]) in acks}
        if r.get("qid"):
            out.append((entry, [r["qid"]], False))
        elif r["table"] == "dashboard" and r.get("qids"):
            out.append((entry, r["qids"], True))
    for s in rows(conn, SESSION_ANSWER):
        entry = {"via": "session", "row": s["id"], "ref": f"session:{s['id']}", "at": s["at"], "text": s["text"]}
        out.append((entry, s["qids"], len(s["qids"]) > 1))
    return out


def _written_no_later(a: dict, b: dict) -> bool:
    """人の答えの行 a が、行 b より前か同じときに書かれたか。

    表 (dashboard・dialog・session) をまたいで比べられる値は書いた時刻 (秒まで) だけなので、時刻で決める。同じ時刻なら、同じ表では
    行の番号で決め、表が違えば前後を決められないので前に書かれたものとする (当てはめを書いた役は、そのときまでの行を読んで、
    答えが決まらないとしている)。"""
    if a["at"] != b["at"]:
        return a["at"] < b["at"]
    return a["via"] != b["via"] or a["row"] <= b["row"]


def _questions(conn: sqlite3.Connection) -> list[dict]:
    """問いごとに、問い 1 つへの人の答え・その問いを含む一括の答え・答えの当てはめと、答えの無い問いかを組み立てる。

    問い 1 つへの dashboard の答えの行を元にした、決まらなかったことと理由を記した答えの当てはめが付いた行と、その行より前に
    書かれた同じ問いへの人の答えは、問い 1 つへの人の答えに数えない。数える答えを `answers` に、数えない答えを `set_aside` に置く。"""
    answers: dict[str, list[dict]] = {}
    bulk: dict[str, list[dict]] = {}
    for entry, numbers, is_bulk in _answer_rows(conn):
        for qid in numbers:
            if is_bulk:
                bulk.setdefault(qid, []).append({**entry, "qids": numbers})
            else:
                answers.setdefault(qid, []).append(entry)
    readings: dict[str, list[dict]] = {}
    for r in rows(conn, READING):
        # 元の行の種類: 一括の答えの行なら bulk、問い 1 つへの dashboard の答えの行なら answer-unresolved (理由を持つ決まらなかった当てはめ)
        kind = READING_BULK if any(b["ref"] == r["source"] for b in bulk.get(r["qid"], [])) else READING_ANSWER_UNRESOLVED
        readings.setdefault(r["qid"], []).append(
            {"row": r["id"], "at": r["at"], "option": r["option"], "source": r["source"], "reason": r.get("reason"), "kind": kind})
    out = []
    for q in rows(conn, "question"):
        given, rd = answers.get(q["qid"], []), readings.get(q["qid"], [])
        unresolved = [a for a in given if any(r["kind"] == READING_ANSWER_UNRESOLVED and r["source"] == a["ref"] for r in rd)]
        set_aside = [a for a in given if any(_written_no_later(a, u) for u in unresolved)]
        counted = [a for a in given if a not in set_aside]
        out.append({**q, "answers": counted, "set_aside": set_aside, "bulk": bulk.get(q["qid"], []), "readings": rd,
                    "open": not counted and not any(r["option"] is not None for r in rd)})
    return out


def add_reading(conn: sqlite3.Connection, source: tuple[str, int], qid: str, option: int | None, reason: str | None = None) -> int:
    """人の答えの行を問い 1 つに当てた読み (答えの当てはめ) を書く。option は選択肢の何番目 (1 から) か、決まらなければ None。

    元は、一括の答えの行 (理由を持たない) か、問い 1 つへの答えに数える dashboard の答えの行。後者は答えが決まらなかったときだけ書き、
    reason に決まらなかった理由の文が要る。"""
    ref = f"{source[0]}:{source[1]}"
    with _write(conn):
        question = next((q for q in _questions(conn) if q["qid"] == qid), None)
        if question is None:
            raise RecordError(f"問い {qid} が無い")
        if any(b["ref"] == ref for b in question["bulk"]):
            if reason is not None:
                raise RecordError(f"{ref} は一括の答えの行で、一括の答えの当てはめは理由を持たない。--reason-file を付けずに書く")
            if question["answers"]:
                raise RecordError(f"問い {qid} には問い 1 つへの人の答えがあるので、答えの当てはめを書かない")
        # 元にできるのは数える答え。数えない答え (set_aside) は、その行から既に書いた当てはめを書き直すときだけ通す
        elif source[0] == "dashboard" and (any(a["ref"] == ref for a in question["answers"])
                                           or any(r["kind"] == READING_ANSWER_UNRESOLVED and r["source"] == ref for r in question["readings"])):
            if option is not None:
                raise RecordError(f"{ref} は問い {qid} への dashboard の答えの行で、選択肢を当てずにそのまま渡す。"
                                  "答えが決まらないときだけ --unresolved と --reason-file で書く")
            if reason is None or not reason.strip():
                raise RecordError(f"{ref} から答えが決まらなかった理由の文 (--reason-file) が要る。人が何を答え直せばよいかが分かる文にする")
        else:
            raise RecordError(f"{ref} は問い {qid} を含む一括の答えの行でも、問い {qid} への答えに数える dashboard の答えの行でもない")
        text = None
        if option is not None:
            options = question.get("options")
            if not isinstance(options, list) or not 1 <= option <= len(options) or not isinstance(options[option - 1], str):
                raise RecordError(f"問い {qid} に {option} 番目の選択肢の文が無い")
            text = options[option - 1]
        for r in question["readings"]:
            if r["source"] == ref:
                if (r["option"], r["reason"]) != (text, reason):
                    raise RecordError(f"{ref} を問い {qid} に当てた読みは既にあり、違う読みになっている (行 {r['row']})")
                return r["row"]
        body = {"qid": qid, "source": ref, "option": text}
        if reason is not None:
            body["reason"] = reason
        return _append(conn, READING, body)


def _question(conn: sqlite3.Connection, qid: str) -> dict:
    found = [q for q in rows(conn, "question") if q["qid"] == qid]
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return found[0]


def addressed_to_driver(conn: sqlite3.Connection) -> list[dict]:
    return [_row(m) for m in mailbox.messages(conn, recipient="driver")]


def unread(conn: sqlite3.Connection) -> list[dict]:
    return [_row(m) for m in mailbox.unread(conn, "driver")]


def open_requests(conn: sqlite3.Connection) -> list[dict]:
    return [_row(m) for m in mailbox.open_requests(conn, "dialog")]


def _takes_driver_acknowledgement(target: tuple[str, int]) -> bool:
    """goal を進めるセッションに宛てた mailbox の行 (dashboard か dialog の行) か。session で受けた答えと答えの当てはめは
    mailbox に載らないので、acknowledgement を受けない。"""
    return target[0] in ("dashboard", "dialog")


def relay(conn: sqlite3.Connection, goal: str, target: tuple[str, int], out: Path, question_out: Path, acknowledge: bool) -> dict:
    """問い 1 つへの人の答えか選択肢を持つ答えの当てはめの本文を out へ逐語で写し、答えた問いの選択肢と推奨を question_out へ
    JSON で写して、答えの file の path と出典 (選択肢と推奨を写した file の path を含む) を返す。

    acknowledge なら、2 つの file を写し終えた後に同じ transaction で写した行に acknowledgement を書く。acknowledgement を
    受けない行 (session で受けた答え・答えの当てはめ) と acknowledgement の付いた行は file を写す前に RecordError、どちらかの
    file に書けなければ acknowledgement を書かない。acknowledge でなければ記録を読むだけにする。"""
    ref = f"{target[0]}:{target[1]}"
    if acknowledge and not _takes_driver_acknowledgement(target):
        raise RecordError(f"{ref} は acknowledgement を受けない行 (session で受けた答え・答えの当てはめ)。--ack を付けずに写す")
    with _write(conn) if acknowledge else contextlib.nullcontext():
        found = None
        for q in _questions(conn):
            asked = {"options": q["options"], "recommendation": q["recommendation"]}
            for a in q["answers"]:
                if a["ref"] == ref:
                    found = (q["qid"], a["text"], (asked, {}))
            if any(a["ref"] == ref for a in q["set_aside"]):
                unresolved = "・".join(f"reading:{r['row']}" for r in q["readings"] if r["kind"] == READING_ANSWER_UNRESOLVED)
                raise RecordError(f"{ref} は問い {q['qid']} への答えに数えない行 (決まらなかったことを記した答えの当てはめ {unresolved} が"
                                  "付いた答えの行か、それより前の答え) なので写さない。人が答え直した行を渡す")
            for r in q["readings"]:
                if target[0] == "reading" and r["row"] == target[1] and r["option"] is not None:
                    if q["answers"]:
                        raise RecordError(f"{ref} の問い {q['qid']} には問い 1 つへの人の答えがあり、人の答えが答えの当てはめに勝つので写さない")
                    found = (q["qid"], r["option"], (asked, {"bulk": r["source"]}))
        if found is None:
            raise RecordError(f"{ref} は問い 1 つへの人の答えの行でも、選択肢を持つ答えの当てはめでもない")
        qid, body, (asked, extra) = found
        if acknowledge and target in mailbox.acknowledged(conn, "driver"):
            raise RecordError(f"{ref} には acknowledgement が既にある。--ack を付けずに写す")
        for path, text in ((out, body), (question_out, json.dumps(asked, ensure_ascii=False))):
            try:
                path.write_text(text, encoding="utf-8")
            except OSError as e:
                raise RecordError(f"写す先に書けない ({path}: {e})") from e
        if acknowledge:
            mailbox.ack(conn, "driver", [target])
    return {"file": str(out.resolve()),
            "source": {"goal": goal, "question": qid, "row": ref, **extra, "question_file": str(question_out.resolve())}}


HUMAN_DONE = "済んだ"


def human_request(conn: sqlite3.Connection, text: str, header: dict) -> int:
    """goal を進めるセッションが、人に宛てた依頼の行を書く (受け手は dashboard)。"""
    if not text.strip():
        raise RecordError("依頼が空")
    return mailbox.post(conn, "driver", "dashboard", "request", text, header)


def human_notice(conn: sqlite3.Connection, text: str, header: dict) -> int:
    """対話用のセッションが、人に宛てた知らせの行を書く (受け手は dashboard)。応える行は付かない。"""
    if not text.strip():
        raise RecordError("知らせが空")
    return mailbox.post(conn, "dialog", "dashboard", "notice", text, header)


def dialog_human_notice(conn: sqlite3.Connection, rid: int, text: str) -> int:
    """依頼 rid を受けた対話用のセッションが、人に宛てた知らせを書く。

    rid に応える行が既にあるか、rid についての知らせが既にあれば RecordError (書いても対応待ちに出ないか、同じ用件で重なる)。"""
    with _write(conn):
        to = readable_request(conn, rid).get("to")
        if ("driver", rid) in mailbox.replied(conn):
            raise RecordError(f"依頼 {rid} には応える行が既にあり、人に宛てた知らせは対応待ちに出ない")
        for m in mailbox.messages(conn, writer="dialog", recipient="dashboard"):
            if m["kind"] == "notice" and m["header"].get("request") == rid:
                raise RecordError(f"依頼 {rid} についての人に宛てた知らせが既にある (dialog:{m['id']})")
        return human_notice(conn, text, {"session": to, "request": rid})


def driver_human_request(conn: sqlite3.Connection, text: str, issue: str | None = None) -> int:
    """goal を進めるセッションが人に宛てた依頼を書く。同じ issue への依頼に応える行の無いものがあれば RecordError (依頼を重ねない)。
    goal が終わっていれば RecordError (dashboard は終わった goal の対応待ちを出さないので、書いた依頼は人に届かない)。"""
    with _write(conn):
        state = current_state(conn)
        if state not in ACTIVE_STATES:
            raise RecordError(f"goal は {state} で、受け入れ済み・取り下げの goal には人に宛てた依頼を書かない (dashboard が対応待ちに出さず、"
                              "人に届かない)。同じ中身を herdr notification show で人に知らせる")
        if issue is not None:
            for r in human_requests(conn):
                if r["kind"] == "request" and r["issue"] == issue and r["open"]:
                    raise RecordError(f"issue {issue} には、応える行の無い人に宛てた依頼が既にある ({r['ref']})")
        return human_request(conn, text, {"issue": issue} if issue is not None else {})


HUMAN_REQUEST_REF_RE = re.compile(r"(driver|dialog):([0-9]+)")


def human_request_target(ref: str) -> tuple[str, int]:
    """人に宛てた依頼か知らせの参照 (`<書き手>:<行の番号>`) を、書き手と番号にする。形が違えば RecordError。"""
    m = HUMAN_REQUEST_REF_RE.fullmatch(ref)
    if not m:
        raise RecordError(f"人に宛てた行の参照として読めない: {ref}")
    return m.group(1), int(m.group(2))


HUMAN_KINDS = ("request", "notice")


def _human_row(conn: sqlite3.Connection, target: tuple[str, int], kinds: tuple[str, ...]) -> dict:
    found = [m for m in mailbox.messages(conn, recipient="dashboard")
             if (m["writer"], m["id"]) == target and m["kind"] in kinds]
    if not found:
        what = "人に宛てた依頼" if kinds == ("request",) else "人に宛てた依頼か知らせ"
        raise RecordError(f"{target[0]}:{target[1]} は{what}の行でない")
    return found[0]


def human_ack(conn: sqlite3.Connection, target: tuple[str, int]) -> None:
    """dashboard が、人が確かめたと操作した依頼か知らせに acknowledgement を書く。"""
    with _write(conn):
        _human_row(conn, target, HUMAN_KINDS)
        mailbox.ack(conn, "dashboard", [target])


def _unanswered_human_request(conn: sqlite3.Connection, target: tuple[str, int], text: str) -> None:
    """応える行を書ける依頼かを確かめる: 文が空でなく、人に宛てた依頼の行で、応える行がまだ無い。違えば RecordError。"""
    if not text.strip():
        raise RecordError("応えが空")
    _human_row(conn, target, ("request",))
    if target in mailbox.replied(conn):
        raise RecordError(f"人に宛てた依頼 {target[0]}:{target[1]} には応える行が既にある")


def human_reply(conn: sqlite3.Connection, target: tuple[str, int], text: str) -> int:
    """dashboard が、人が応えた依頼に、人の言葉を逐語で本文にした応える行を依頼の書き手に宛てて書く。知らせには書かない。

    応えた人は依頼を読んでいるので、acknowledgement が無ければ同じ transaction で書く。"""
    with _write(conn):
        _unanswered_human_request(conn, target, text)
        if target not in mailbox.acknowledged(conn, "dashboard"):
            mailbox.ack(conn, "dashboard", [target])
        return mailbox.post(conn, "dashboard", target[0], "reply", text, {}, target)


def session_human_reply(conn: sqlite3.Connection, rid: int, text: str) -> int:
    """goal を進めるセッションが、人がこのセッションで言った応えを、人に宛てた依頼に応える行として書く。

    自分で書いて読んだ行なので acknowledgement も書く (close_request の応える行と同じ形)。"""
    with _write(conn):
        target = ("driver", rid)
        _unanswered_human_request(conn, target, text)
        nid = mailbox.post(conn, "driver", "driver", "notice", text, {}, target)
        mailbox.ack(conn, "driver", [("driver", nid)])
        return nid


def human_requests(conn: sqlite3.Connection) -> list[dict]:
    """人に宛てた依頼と知らせごとに、種類・書き手・文・人が確かめたか・人の応えを組み立てる。"""
    acks = mailbox.acknowledged(conn, "dashboard")
    answered = mailbox.replied(conn)
    # 応える行は、dashboard が書く人の応えか、goal を進めるセッションが書く session で受けた応え
    replies = {m["reply_to"]: m for w in ("dashboard", "driver") for m in mailbox.messages(conn, writer=w) if m["reply_to"]}
    out = []
    for m in mailbox.messages(conn, recipient="dashboard"):
        if m["kind"] not in HUMAN_KINDS:
            continue
        ref = f"{m['writer']}:{m['id']}"
        session, issue, reply = m["header"].get("session"), m["header"].get("issue"), replies.get(ref)
        out.append({
            "ref": ref, "kind": m["kind"], "from": m["writer"], "session": session if isinstance(session, str) else None,
            "issue": issue if isinstance(issue, str) else None, "at": m["at"],
            "text": m["body"], "acknowledged": (m["writer"], m["id"]) in acks,
            "reply": {"at": reply["at"], "text": reply["body"]} if reply else None,
            # 知らせは、書いたセッションが受けた依頼に応える行が付いたら、用が済んでいる
            "settled": m["kind"] == "notice" and isinstance(m["header"].get("request"), int)
            and ("driver", m["header"]["request"]) in answered,
        })
        # dashboard が対応待ちに出すのは、人の応えの無い依頼と、用の済んでいない知らせ
        out[-1]["open"] = not out[-1]["settled"] if m["kind"] == "notice" else out[-1]["reply"] is None
    return out


def open_human_requests(conn: sqlite3.Connection) -> list[dict]:
    """dashboard が対応待ちに出している人に宛てた依頼と知らせ。終わった goal は対応待ちを持たないので、空にする。"""
    if current_state(conn) not in ACTIVE_STATES:
        return []
    return [r for r in human_requests(conn) if r["open"]]


def driver_ack(conn: sqlite3.Connection, targets: list[tuple[str, int]]) -> None:
    """読んだ行に acknowledgement を書く。Command Message は当てるか当てなかったことを残してから書くので、apply_command だけが書く。"""
    with _write(conn):
        commands = {("dashboard", m["id"]) for m in _commands(conn)}
        for t in targets:
            if t in commands:
                raise RecordError(f"{t[0]}:{t[1]} は Command Message なので、driver apply-command で扱う")
        mailbox.ack(conn, "driver", targets)


def request_row(conn: sqlite3.Connection, rid: int) -> dict:
    found = [m for m in mailbox.messages(conn, writer="driver") if m["id"] == rid]
    if not found:
        raise RecordError(f"依頼の行 {rid} が無い")
    if found[0]["kind"] != "request" or found[0]["to"] != "dialog":
        raise RecordError(f"行 {rid} は依頼の行でない")
    return _row(found[0])


def readable_request(conn: sqlite3.Connection, rid: int) -> dict:
    """対話用のセッションが受け取れる依頼の行。header の形が違う依頼は RecordError (読んだことにも、応えたことにもしない)。"""
    r = request_row(conn, rid)
    if "malformed" in r:
        raise RecordError(f"依頼の行 {rid} は受け取れない ({r['malformed']})")
    return r


def dialog_ack(conn: sqlite3.Connection, rid: int) -> None:
    with _write(conn):
        readable_request(conn, rid)
        mailbox.ack(conn, "dialog", [("driver", rid)])


def notice(conn: sqlite3.Connection, rid: int, qid: str | None, text: str) -> int:
    if not text.strip():
        raise RecordError("知らせが空")
    header: dict = {}
    with _write(conn):
        readable_request(conn, rid)
        if qid:
            _question(conn, qid)
            header["qid"] = qid
        return mailbox.post(conn, "dialog", "driver", "notice", text, header, ("driver", rid))


CLOSED_BY_RELAYED_NOTICE = "対話用のセッションが知らせの行を書けず、人が知らせの全文を goal を進めるセッションに伝えた"
REHANDED = "宛先の対話用のセッションが残っていないので、依頼の行 {} へ渡し直した"


def close_request(conn: sqlite3.Connection, rid: int, rehanded_to: int | None = None) -> int:
    """goal を進めるセッションが依頼に応える行を書く (自分で書いて読んだ行なので acknowledgement も書く)。

    rehanded_to が無ければ、人が知らせの全文を伝えた依頼を閉じる行。あれば、宛先が残っていない依頼を渡し直した先を記す行。"""
    with _write(conn):
        readable_request(conn, rid)
        if ("driver", rid) in mailbox.replied(conn):
            raise RecordError(f"依頼の行 {rid} には応える行が既にある")
        if rehanded_to is None:
            text, header = CLOSED_BY_RELAYED_NOTICE, {}
        else:
            if rehanded_to == rid:
                raise RecordError(f"依頼の行 {rid} を自分自身へ渡し直したとは書けない")
            readable_request(conn, rehanded_to)
            text, header = REHANDED.format(rehanded_to), {"rehanded_to": rehanded_to}
        nid = mailbox.post(conn, "driver", "driver", "notice", text, header, ("driver", rid))
        mailbox.ack(conn, "driver", [("driver", nid)])
        return nid


def summarize(conn: sqlite3.Connection) -> dict:
    """行から記録の今の姿を組み立てる (dashboard と `driver show` が使う)。"""
    meta = dict(conn.execute("SELECT key, value FROM meta"))
    driver_acks = mailbox.acknowledged(conn, "driver")
    dialog_acks = mailbox.acknowledged(conn, "dialog")
    answered = mailbox.replied(conn)
    issues: dict[str, bool] = {}
    for r in rows(conn, "issue"):
        issues[r["ref"]] = r["op"] == "add"
    read = rows(conn)
    states = [r for r in read if r["kind"] == "state"]
    contracts = [r for r in read if r["kind"] == "contract"]
    return {
        "version": meta["version"],
        "issue_repo": meta["issue_repo"],
        "cl_repo": meta["cl_repo"],
        "tracker": meta["tracker"],
        "state": states[-1]["state"],
        "state_history": states,
        "contract": contracts[-1] if contracts else None,
        "issues": [ref for ref, on in issues.items() if on],
        "issue_changes": rows(conn, "issue"),
        "questions": _questions(conn),
        "requests": [
            {**_row(m), "acknowledged": ("driver", m["id"]) in dialog_acks, "replied": ("driver", m["id"]) in answered}
            for m in mailbox.messages(conn, writer="driver", recipient="dialog") if m["kind"] == "request"
        ],
        "human_requests": human_requests(conn),
        "notices": [
            {**_row(m), "acknowledged": (m["writer"], m["id"]) in driver_acks}
            for m in mailbox.messages(conn, recipient="driver") if m["kind"] == "notice"
        ],
        "evidence": [r for r in read if r["kind"] == "evidence"],
        "events": rows(conn, "event"),
        "basis": basis_of(read),
        "commands": [
            {"ref": f"dashboard:{m['id']}", "at": m["at"], "command": m["header"]["command"], "basis": m["header"]["basis"],
             "text": m["body"], "acknowledged": ("dashboard", m["id"]) in driver_acks,
             "applied": any(s.get("command_ref") == f"dashboard:{m['id']}" for s in states)}
            for m in _commands(conn)
        ],
    }


def list_records(root: Path) -> list[dict]:
    out = []
    for path in sorted(root.glob("*/*.db")):
        try:
            conn = connect(path)
        except RecordError as e:
            out.append({"path": str(path), "unreadable": str(e)})
            continue
        try:
            out.append({"path": str(path), "state": current_state(conn)})
        except (sqlite3.Error, IndexError) as e:
            out.append({"path": str(path), "unreadable": f"goal の記録として読めない ({path}: {e})"})
        finally:
            conn.close()
    return out


def _signal_text(m: dict) -> str:
    r = _row(m)
    if r.get("qid"):
        return f"{r['qid']} への答え"
    if r.get("qids"):
        return f"{'・'.join(r['qids'])} への一括の答え"
    if r["kind"] == "command":
        return f"{r['command']} の Command Message"
    if m["writer"] == "dashboard" and m["reply_to"]:
        return f"人に宛てた依頼 {m['reply_to']} への応え"
    return "知らせ"


def question_summary(conn: sqlite3.Connection, qid: str) -> dict:
    found = [q for q in summarize(conn)["questions"] if q["qid"] == qid]
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return found[0]


def wait(db: Path, held: list[tuple[str, int]], interval: float) -> int:
    """宛てた行のうち acknowledgement が無く held に無いものが出るまで、何も出さずに待つ。出たらそれを 1 行ずつ出して終わる。"""
    while True:
        conn = connect(db)
        try:
            conn.execute("BEGIN")  # 未読と acknowledgement を同じ時点の記録から読む
            pending = [m for m in mailbox.unread(conn, "driver") if (m["writer"], m["id"]) not in held]
            conn.execute("COMMIT")
        except sqlite3.Error as e:
            raise RecordError(f"goal の記録を読めない ({db}: {e})") from e
        finally:
            conn.close()
        if pending:
            for m in pending:
                print(f"未読の行 {m['writer']}:{m['id']} ({_signal_text(m)})", flush=True)
            return 0
        time.sleep(interval)


def wait_ack(db: Path, rid: int, timeout: float, interval: float = 1.0) -> bool:
    return mailbox.wait_ack(db, "driver", rid, timeout, interval, connect=connect)


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RecordError(f"JSON の file を読めない ({path}: {e})") from e


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise RecordError(f"file を読めない ({path}: {e})") from e


def _row_ref(kinds: str):
    def parse(s: str) -> tuple[str, int]:
        m = re.fullmatch(rf"({kinds}):([0-9]+)", s)
        if not m:
            raise argparse.ArgumentTypeError(f"<{kinds}>:<行の番号> の形にする: {s}")
        return m.group(1), int(m.group(2))
    return parse


def _issue_ref(s: str) -> str:
    if not ISSUE_REF_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"<置き場>#<N> の形にする: {s}")
    return s


def _qid(s: str) -> str:
    if not QUESTION_ID_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"Q<n> の形にする: {s}")
    return s


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    roles = p.add_subparsers(dest="role", required=True)

    d = roles.add_parser("driver").add_subparsers(dest="cmd", required=True)
    c = d.add_parser("create")
    c.add_argument("db", type=Path)
    c.add_argument("--issue-repo", required=True)
    c.add_argument("--cl-repo", required=True)
    c.add_argument("--tracker", required=True, choices=TRACKERS)
    for name in ("contract", "question", "evidence"):
        s = d.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--file", required=True)
    s = d.add_parser("state")
    s.add_argument("db", type=Path)
    s.add_argument("state", choices=STATES)
    s.add_argument("--words-file")
    s.add_argument("--reason")
    s = d.add_parser("issue")
    s.add_argument("db", type=Path)
    s.add_argument("op", choices=("add", "remove"))
    s.add_argument("ref", type=_issue_ref)
    s.add_argument("--reason", required=True)
    s = d.add_parser("request")
    s.add_argument("db", type=Path)
    s.add_argument("--to", required=True)
    s.add_argument("--file", required=True)
    s = d.add_parser("human-request")
    s.add_argument("db", type=Path)
    s.add_argument("--issue", type=_issue_ref)
    s.add_argument("--file", required=True)
    s = d.add_parser("event")
    s.add_argument("db", type=Path)
    s.add_argument("--text", required=True)
    for name in ("unread", "open-requests", "open-human-requests"):
        d.add_parser(name).add_argument("db", type=Path)
    s = d.add_parser("show")
    s.add_argument("db", type=Path)
    s.add_argument("--question", type=_qid)
    s = d.add_parser("close-request")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    s.add_argument("--rehanded-to", type=int)
    s = d.add_parser("ack")
    s.add_argument("db", type=Path)
    s.add_argument("targets", nargs="+", type=_row_ref("dashboard|dialog"))
    s = d.add_parser("session-reply")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--words-file", required=True)
    s = d.add_parser("session-answer")
    s.add_argument("db", type=Path)
    s.add_argument("--question", nargs="+", required=True, type=_qid)
    s.add_argument("--words-file", required=True)
    s = d.add_parser("reading")
    s.add_argument("db", type=Path)
    s.add_argument("source", type=_row_ref("dashboard|session"))
    s.add_argument("--question", required=True, type=_qid)
    how = s.add_mutually_exclusive_group(required=True)
    how.add_argument("--option", type=int)
    how.add_argument("--unresolved", action="store_true")
    s.add_argument("--reason-file")
    s = d.add_parser("relay")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_row_ref("dashboard|dialog|session|reading"))
    s.add_argument("--out", required=True, type=Path)
    s.add_argument("--question-out", required=True, type=Path)
    s.add_argument("--ack", action="store_true")
    s = d.add_parser("apply-command")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_row_ref("dashboard"))
    s = d.add_parser("wait")
    s.add_argument("db", type=Path)
    s.add_argument("--held", nargs="+", default=[], type=_row_ref("dashboard|dialog"))
    s.add_argument("--interval", type=float, default=2.0)
    s = d.add_parser("wait-ack")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    s.add_argument("--timeout", type=float, required=True)
    d.add_parser("list").add_argument("root", type=Path)

    g = roles.add_parser("dialog").add_subparsers(dest="cmd", required=True)
    for name in ("read", "ack"):
        s = g.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("request", type=int)
    s = g.add_parser("human-notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--file", required=True)
    s = g.add_parser("notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--question", type=_qid)
    s.add_argument("--file", required=True)
    return p.parse_args(argv)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run(a: argparse.Namespace) -> int:
    if a.role == "driver" and a.cmd == "create":
        create(a.db, a.issue_repo, a.cl_repo, a.tracker)
        return 0
    if a.role == "driver" and a.cmd == "list":
        for r in list_records(a.root):
            print(json.dumps(r, ensure_ascii=False))
        return 0
    if a.role == "driver" and a.cmd == "wait":
        return wait(a.db, a.held, a.interval)
    if a.role == "driver" and a.cmd == "wait-ack":
        return 0 if wait_ack(a.db, a.request, a.timeout) else 3
    conn = connect(a.db)
    try:
        if a.role == "dialog":
            if a.cmd == "read":
                r = readable_request(conn, a.request)
                _print_json({"to": r.get("to"), "text": r["text"]})
            elif a.cmd == "ack":
                dialog_ack(conn, a.request)
            elif a.cmd == "human-notice":
                print(dialog_human_notice(conn, a.request, _read_text(a.file)))
            else:
                print(notice(conn, a.request, a.question, _read_text(a.file)))
            return 0
        if a.cmd == "contract":
            set_contract(conn, _read_json(a.file))
        elif a.cmd == "state":
            words = _read_text(a.words_file) if a.words_file else None
            set_state(conn, a.state, words, a.reason)
        elif a.cmd == "issue":
            append(conn, "issue", {"op": a.op, "ref": a.ref, "reason": a.reason})
        elif a.cmd == "question":
            print(add_question(conn, _read_json(a.file)))
        elif a.cmd == "request":
            print(mailbox.post(conn, "driver", "dialog", "request", _read_text(a.file), {"to": a.to}))
        elif a.cmd == "human-request":
            print(driver_human_request(conn, _read_text(a.file), a.issue))
        elif a.cmd == "evidence":
            append(conn, "evidence", _require_keys(_read_json(a.file), EVIDENCE_KEYS, "証拠"))
        elif a.cmd == "event":
            append(conn, "event", {"text": a.text})
        elif a.cmd == "unread":
            _print_json(unread(conn))
        elif a.cmd == "open-human-requests":
            _print_json([{k: r[k] for k in ("ref", "issue", "at", "acknowledged")} for r in open_human_requests(conn)])
        elif a.cmd == "open-requests":
            _print_json(open_requests(conn))
        elif a.cmd == "close-request":
            print(close_request(conn, a.request, a.rehanded_to))
        elif a.cmd == "ack":
            driver_ack(conn, a.targets)
        elif a.cmd == "apply-command":
            _print_json(apply_command(conn, a.target[1]))
        elif a.cmd == "session-reply":
            print(session_human_reply(conn, a.request, _read_text(a.words_file)))
        elif a.cmd == "session-answer":
            print(session_answer(conn, a.question, _read_text(a.words_file)))
        elif a.cmd == "reading":
            reason = _read_text(a.reason_file) if a.reason_file else None
            print(add_reading(conn, a.source, a.question, None if a.unresolved else a.option, reason))
        elif a.cmd == "relay":
            _print_json(relay(conn, a.db.stem, a.target, a.out, a.question_out, a.ack))
        elif a.cmd == "show":
            _print_json(question_summary(conn, a.question) if a.question else summarize(conn))
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except RecordError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
