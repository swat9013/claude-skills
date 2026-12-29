"""named query の登録の形。`named_queries/<名前>.py` が `QUERY` にこの型の値を置く。

問いは `transcript_query.py` が file 名から集めるので、問いを足す差分は 1 file に閉じる。
"""

from __future__ import annotations

import dataclasses
import functools
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, NamedTuple

RECOVERY = ("transcript の形式が変わっています。この skill の sql/ と schemas/ の修正が要るので、"
            "plugin の保守者へ missing_paths を報告してください")
MAIN_POPULATION = ("main",)
ALL_POPULATION = ("main", "subagent")
GIT_TIMEOUT_SEC = 5


# 注入字数を返す問いの contract が載せる、meta.reinvocation_notice_unverified の読み方
REINVOCATION_NOTICE_READING = (
    "真なら、同じ transcript で同じ skill を 2 回以上呼んだ呼出しが観測窓にあるのに、窓の呼出しを指す既知の文言の呼び直しの"
    "通知が 1 件も無く、通知の文言が変わって本文に数えられた見込みがある。そのときは injected_chars を、呼び直しの通知の分"
    "だけ多い見込みの値として読む。通知を伴わない呼び直しもあるので推定で、答えは止めない")


def bare_skill_name(skill: str) -> str:
    """plugin の接頭辞を外した skill の名前。"""
    return skill.split(":")[-1].strip()


def _same_skill(a: SkillCall, b: SkillCall) -> bool:
    """接頭辞の違う同名の skill は別の skill。接頭辞の無い名前 (素の名前と同じ) は同じ素の名前のどの呼出しとも同じ skill。"""
    if a.skill == b.skill:
        return True
    return a.bare == b.bare and (a.skill == a.bare or b.skill == b.bare)


class SkillCall(NamedTuple):
    """呼び直しの判定に渡す skill の呼出し 1 件。窓の前の呼出しは body_key を空にする (本文を数えない)。"""

    path: str
    skill: str
    bare: str  # 接頭辞を外した名前 (view の lake_bare_skill の値)
    body_key: str
    in_window: bool


def reinvocation_notice_unverified(calls: Iterable[SkillCall], bodies: Iterable[Mapping[str, Any]]) -> bool:
    """meta.reinvocation_notice_unverified の値 (読み方は REINVOCATION_NOTICE_READING)。

    `calls` は transcript の中の順の呼出し。接頭辞の違う同名の skill は別の skill とし、接頭辞の無い名前は同じ名前のどの
    接頭辞の呼出しとも同じ skill とみる (slash で呼んだ接頭辞の無い名前と、Skill tool で呼んだ接頭辞つきの名前)。窓の前の呼出しを
    渡せる問いは渡す — 2 回目以降かは transcript の呼出しの順で決まる。`bodies` は `lake_skill_injection_by_call` の行。
    通知は窓の呼出しを指す行だけを数える — 窓の外の通知を数えると、文言が変わった直後の窓で旧い文言の通知が判定を
    打ち消す。
    """
    seen: dict[str, dict[str, SkillCall]] = {}
    keys: set[tuple[str, str]] = set()
    repeated = False
    for call in calls:
        call = call._replace(skill=call.skill.strip())
        earlier = seen.setdefault(call.path, {})
        if call.in_window:
            repeated = repeated or any(_same_skill(other, call) for other in earlier.values())
            if call.body_key:
                keys.add((call.path, call.body_key))
        earlier.setdefault(call.skill, call)
    notices = sum(row["notice_records"] for row in bodies if (row["path"], row["body_key"]) in keys)
    return repeated and notices == 0


class Stopped(Exception):
    """答えを返さずに止まる。`kind` は失敗の種類、`next_action` は次にやること。"""

    def __init__(self, kind: str, next_action: str, **detail: Any) -> None:
        super().__init__(kind)
        self.kind = kind
        self.next_action = next_action
        self.detail = detail

    def as_output(self) -> dict:
        return {"stopped": self.kind, "next_action": self.next_action, **self.detail}


@dataclasses.dataclass(frozen=True)
class Window:
    """観測窓 (unix 秒)。None は片側を開く。"""

    since: float | None = None
    until: float | None = None


@dataclasses.dataclass(frozen=True)
class QueryRun:
    """`build` が受け取る 1 回の実行。

    `select` は `NamedQuery.sql` と同じ束縛で SELECT を走らせる。`resolve_repo` は実在する dir 1 つの
    `repo` と、解決できないときの `cause` を返す。
    `meta` は行に載らない件数の置き場で、`build` が書くと成果物と返り値に同じ値が載る。
    """

    con: Any
    window: Window
    params: Mapping[str, str]
    _execute: Callable[[str, Mapping[str, Any]], tuple[list[str], list[tuple]]]
    resolve_repo: Callable[[str], Mapping[str, str | None]]
    meta: dict[str, Any] = dataclasses.field(default_factory=dict)
    degradation: Mapping[str, int] = dataclasses.field(default_factory=dict)

    def select(self, sql: str, **binds: Any) -> list[dict]:
        columns, rows = self._execute(sql, binds)
        return [dict(zip(columns, row)) for row in rows]


def _git(cwd: str, *argv: str) -> tuple[str, str | None]:
    """cwd で git を走らせ、stdout と、失敗したときの cause を返す。"""
    try:
        proc = subprocess.run(["git", "-C", cwd, *argv], capture_output=True, text=True,
                              timeout=GIT_TIMEOUT_SEC, check=False)
    except (OSError, subprocess.SubprocessError):
        return "", "git_unavailable"
    return (proc.stdout.strip(), None) if proc.returncode == 0 else ("", "not_a_repo")


@functools.cache
def resolve_repo(cwd: str) -> dict[str, str | None]:
    """cwd から repo の表現を引く。実在しない cwd は祖先の repo に寄せない。"""
    if not os.path.isdir(cwd):
        return {"repo": None, "cause": "cwd_missing"}
    url, cause = _git(cwd, "remote", "get-url", "origin")
    if cause == "git_unavailable":
        # path の形へ倒すと、origin の URL で解決した同じ repo の cwd と別の repo に読まれる
        return {"repo": None, "cause": cause}
    if url:
        # URL に埋めた認証情報を成果物へ出さない。password は `@` や `/` を含みうるので、最後の `@` まで落とす
        return {"repo": re.sub(r"://.*@", "://", url.splitlines()[0].strip()), "cause": None}
    common_dir, cause = _git(cwd, "rev-parse", "--git-common-dir")
    if not common_dir:
        # 成功して空を返したときも cause を空にしない。cause の無い未解決は数える側で鍵を失う
        return {"repo": None, "cause": cause or "not_a_repo"}
    return {"repo": str((Path(cwd) / common_dir).resolve().parent), "cause": None}


def checkout_root(cwd: str) -> dict[str, str | None]:
    """cwd の repo の main checkout の root (git の common dir の親) と、git が答えられなかったときの cause。

    worktree の追加と削除では変わらない。common dir が `.git` でないか bare の構成 (bare の repo に並べた worktree・
    submodule・分けた git dir) は親が作業ツリーでないので root を None にする。呼んだ worktree の root を代わりにすると、
    呼んだ dir で同じ lake と窓の答えが変わる。git が答えられなければ root を None にして cause を返す — bare と同じ None に
    倒すと、main checkout の下の file が黙って絶対 path になる。
    """
    common_dir, cause = _git(cwd, "rev-parse", "--git-common-dir")
    if not common_dir:
        return {"root": None, "cause": cause or "not_a_repo"}
    # git は common dir を物理の cwd からの path で返すので、cwd は symlink を解いてから足す (overhead は os.getcwd() の
    # 物理 path を渡すが、論理 path の cwd を渡す呼び出し元でも root を外さない)。`.git` 自身は解かずに名前を
    # 見る — `.git` が別名の dir への symlink でも、作業ツリーの直下の `.git` の親が root
    common = Path(os.path.abspath(Path(os.path.realpath(cwd)) / common_dir))
    if common.name != ".git":
        return {"root": None, "cause": None}
    # core.bare は extensions.worktreeConfig の repo では config.worktree にあるので、file を直接読まず git に聞く
    bare, cause = _git(cwd, "--git-dir", str(common), "rev-parse", "--is-bare-repository")
    if bare not in ("true", "false"):
        return {"root": None, "cause": cause or "not_a_repo"}
    return {"root": str(common.parent) if bare == "false" else None, "cause": None}


def main_checkout_root(cwd: str) -> str | None:
    """`checkout_root` の root。repo が main checkout を持たなければ None で、git が答えられなければ止まる。

    root で main checkout の下の file を名指す問いはどれもこれを呼び、止まり方を問いごとに分けない (root で分母に
    層を足すだけの問いは、止めずに `checkout_root` の cause を meta に出す)。root 無しで続けると、main checkout の下の
    file を名指せなかった答えを、名指せた答えと見分けられない。
    """
    checkout = checkout_root(cwd)
    if checkout["cause"]:
        raise Stopped("bad_argument", f"{cwd} の repo の main checkout を git から引けません ({checkout['cause']})。"
                                      "git が動く環境で、repo の中から呼び直してください")
    return checkout["root"]


def main_population(_params: Mapping[str, str]) -> tuple[str, ...]:
    return MAIN_POPULATION


@dataclasses.dataclass(frozen=True)
class NamedQuery:
    """呼び出し元が名前で呼ぶ観測の問い。

    `sql` は view への SELECT で、`$since`・`$until`・`params` の名前を `$<名前>` で取れる。
    declared state を読むなど SELECT 1 本で答えが出ない問いは、`sql` の代わりに `build` を持つ。
    `build` は行の dict の list を返し、全行が同じ key を持つ。
    `contract` は成果物の読み方の注記 (data contract) で、成果物と一緒に書く。
    `params` は問いが定める条件の名前と既定値で、既定値が None の条件は必須にする。
    `population` の既定は main。subagent を含める選択肢は、それを使う呼び出し元がいる問いだけに公開する。
    `named_transcript` は transcript の path を受ける条件の名前で、読む範囲をその main の file と
    subagent の file に絞る。劣化の件数も同じ範囲で数え、schema snapshot の照合だけは lake 全体で行う。
    `named_agent` は subagent の agent id を受ける条件の名前で、読む範囲をその id の subagent の transcript 1 つに
    絞る。当たる transcript が 1 つに決まらなければ答えずに止まる。劣化の件数と照合の範囲は `named_transcript` と同じ。
    `named_session_id` は session id を受ける条件の名前。Claude Code はその id の main と配下の transcript を、
    Codex は問いの母集団に含まれるその id の rollout だけを読む。当たる transcript が 1 つに決まらなければ答えずに止まる。
    `prunes_by_window` は行を record の時刻で観測窓に絞る問いに立てる。窓の始まりより前に更新を終えた transcript を
    読まず、劣化の件数も残りで数える。窓の外の record を答えに使う問い (窓で絞る前に file をまたいで 1 件を選ぶ
    `lake_assistant_usage` を読む問いを含む) と、`lake_subagent_origin` を読む問い (読まない transcript の meta が残り、
    meta だけの体に見える) には立てない。
    `check_window_from_session` は session を名指し、行を窓で絞らない問いに立てる。窓が渡されなければ、形式の照合を
    名指した session の最初と最後の発話の間の record で行う。
    """

    sql: str = ""
    contract: dict[str, Any] = dataclasses.field(default_factory=dict)
    params: Mapping[str, str | None] = dataclasses.field(default_factory=dict)
    population: Callable[[Mapping[str, str]], tuple[str, ...]] = main_population
    build: Callable[[QueryRun], list[dict]] | None = None
    named_transcript: str | None = None
    named_agent: str | None = None
    named_session_id: str | None = None
    prunes_by_window: bool = False
    check_window_from_session: bool = False
