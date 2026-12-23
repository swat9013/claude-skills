#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""人に頼まれた merge の代行で、CL 1 本に target を取り込み、対象 repo の検査を通して CL の branch へ push する。

- `take-in-target.py [--remote <名前>] --branch <CL の branch> --target <CL の target> --head <控えた SHA>`: CL の repo の中 (通常は main checkout) を cwd にして呼ぶ。
  --remote の既定は origin。次を順に行う。
  1. CL の branch と target を remote から fetch する。CL の head が --head と違えば何もせずに終わる
  2. CL の head が target の先頭を含んでいれば、取り込まずに終わる
  3. main checkout の `.claude/worktrees/` の下に、CL の head を detached で checkout した作業ツリーを作る
  4. `git merge --no-ff --no-commit` で target を取り込む
  5. `git commit --no-edit` で commit する (pre-commit の hook が走る)
  6. CL の branch へ push する (pre-push の hook が走る)。push は `--force-with-lease` で remote の head が --head のままのときだけ通す。
     push する commit は --head の子孫に限るので、履歴は書き換わらない
  7. 作業ツリーを消す (途中で失敗したときも、SIGTERM か SIGINT で止められたときも。止められたら、動いている git と hook を先に止める)

作業ツリーには、ignore 済みの file (`.env` や依存の install 先など) が無い。検査がそれを要る repo では、conflict が無くても failed になる。

stdout に JSON を 1 つ出す。hook の所要で長くかかるので、呼ぶ側の timeout は検査の所要より長くする。

- `result`:
  - `taken_in`: 取り込んで push した。`head` が push した commit
  - `not_needed`: 取り込みは要らなかった。`head` は --head と同じ
  - `head_moved`: CL の head が --head と違う (検査の間に動いたときを含む)。`head` は今の head (検査の間に branch が消えていれば null)
  - `conflict`: conflict した。`conflicts` がその path
  - `failed`: 取り込みを終えられなかった。根拠は、git の操作か検査の失敗なら `command`・`exit`・`output_tail` (出力の末尾)、
    script の判定 (検査の hook が無いなど) なら `reason`。push が失敗し、remote も読めずに届いたかが分からなければ、その旨の `reason` と push の根拠の両方
- `target_head`: fetch した target の先頭 (fetch に失敗したら無い)
- `started_at`: 開始時刻 (UTC)
- `seconds`: 終えた段ごとの所要の秒。`prepare` (fetch と作業ツリーの作成)・`merge`・`commit` (commit の検査を含む)・`push` (push の検査と転送を含む)・`total` (後片付けを含む全体)
- `kept_worktree`: 消せずに残った作業ツリーの path (残ったときだけ)

exit code: 0 = taken_in か not_needed / 1 = それ以外の result / 2 = 引数の誤り。

invariant:

1. 取り込み・commit・push のどれかが失敗したら、CL の branch は remote で動かない。push が失敗を返しても届いていれば taken_in にし、届いたかが分からなければ、分からないと書いて failed にする
2. 取り込んだ木に、実行できる pre-commit の hook も pre-push の hook も無ければ、push せず failed にする
3. conflict したら、解消も push もしない
4. remote の CL の head が --head と違えば、検査の間に巻き戻し・削除・前進のどれで動いたときも、CL の branch を動かさない。push する commit は --head の子孫に限る
5. どの result でも、呼んだ側の作業ツリーと HEAD を変えず、作った作業ツリーを残さない
6. CL の head が target の先頭を含んでいれば、commit も push もしない
7. 検査は、この script を動かす uv の環境 (VIRTUAL_ENV と PATH) を受け取らない
8. SIGTERM か SIGINT で止められたら、動いている hook と作業ツリーを残さない
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_TAIL_LINES = 40
# 止めた git と hook の終了を待つ秒数。過ぎたら SIGKILL で止める
STOP_GRACE_SECONDS = 5.0


class TakeInFailed(Exception):
    """script の判定で取り込みを終えられない。message が理由。"""

    def evidence(self) -> dict:
        return {"reason": str(self)}


class GitFailed(TakeInFailed):
    """git の操作か検査の失敗。args は command・exit・output。"""

    def evidence(self) -> dict:
        command, code, output = self.args
        return {"command": command, "exit": code, "output_tail": "\n".join(output.splitlines()[-OUTPUT_TAIL_LINES:])}


def git_env() -> dict[str, str]:
    """この script を動かす uv の一時環境を除いた env。残すと、hook の python3 が別の interpreter になる。"""
    env = dict(os.environ)
    venv = env.get("VIRTUAL_ENV")
    if venv and os.path.realpath(venv) == os.path.realpath(sys.prefix):
        del env["VIRTUAL_ENV"]
        bin_dir = os.path.realpath(os.path.join(venv, "bin"))
        env["PATH"] = os.pathsep.join(d for d in env.get("PATH", "").split(os.pathsep) if os.path.realpath(d) != bin_dir)
    return env


def stop_group(leader: subprocess.Popen[str]) -> None:
    """leader の process group を止め、全部が終わるまで待つ。"""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        deadline = time.monotonic() + STOP_GRACE_SECONDS
        try:
            os.killpg(leader.pid, sig)
            while time.monotonic() < deadline:
                time.sleep(0.05)
                leader.poll()  # 回収しないと、Linux では終わった leader が group に残って見える
                os.killpg(leader.pid, 0)
        except (ProcessLookupError, PermissionError):  # macOS は、終わって回収を待つだけの group に EPERM を返す
            return


def run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    cmd = ["git", *args]
    # 中断したときに hook の子 process ごと止められるよう、別の process group で起こす
    with subprocess.Popen(cmd, cwd=cwd, env=git_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True) as p:
        try:
            output, _ = p.communicate()
        except BaseException:
            stop_group(p)
            raise
    return subprocess.CompletedProcess(cmd, p.returncode, output)


def git(cwd: Path, *args: str) -> str:
    r = run_git(cwd, *args)
    if r.returncode != 0:
        raise GitFailed(shlex.join(["git", *args]), r.returncode, r.stdout)
    return r.stdout.strip()


def is_ancestor(cwd: Path, ancestor: str, commit: str) -> bool:
    args = ("merge-base", "--is-ancestor", ancestor, commit)
    r = run_git(cwd, *args)
    if r.returncode not in (0, 1):
        raise GitFailed(shlex.join(["git", *args]), r.returncode, r.stdout)
    return r.returncode == 0


def has_check_hook(worktree: Path) -> bool:
    # core.hooksPath の相対 path は作業ツリーの root から解決される
    hooks = worktree / git(worktree, "rev-parse", "--git-path", "hooks")
    return any(os.access(hooks / name, os.X_OK) for name in ("pre-commit", "pre-push"))


def push(worktree: Path, args: argparse.Namespace, head: str) -> dict:
    branch_ref = f"refs/heads/{args.branch}"
    try:
        git(worktree, "push", f"--force-with-lease={branch_ref}:{args.head}", args.remote, f"{head}:{branch_ref}")
    except GitFailed as e:
        listed = run_git(worktree, "ls-remote", "--exit-code", args.remote, branch_ref)
        if listed.returncode not in (0, 2):  # 2 は、remote に branch が無い
            return {"result": "failed", "reason": "push が届いたか分からない (push が失敗し、remote も読めない)", **e.evidence()}
        now = next((line.split("\t")[0] for line in listed.stdout.splitlines() if line.endswith(f"\t{branch_ref}")), None)
        if now == args.head:
            raise
        if now != head:
            return {"result": "head_moved", "head": now}
    return {"result": "taken_in", "head": head}


def merge_check_push(worktree: Path, args: argparse.Namespace, target_ref: str, seconds: dict) -> dict:
    t = time.monotonic()
    merge = ("merge", "--no-ff", "--no-commit", target_ref)
    merged = run_git(worktree, *merge)
    if merged.returncode != 0:
        conflicts = git(worktree, "-c", "core.quotePath=false", "diff", "--name-only", "--diff-filter=U").splitlines()
        if conflicts:
            return {"result": "conflict", "conflicts": conflicts}
        raise GitFailed(shlex.join(["git", *merge]), merged.returncode, merged.stdout)
    seconds["merge"] = time.monotonic() - t
    if not has_check_hook(worktree):
        raise TakeInFailed("実行できる pre-commit の hook も pre-push の hook も無い")

    t = time.monotonic()
    git(worktree, "commit", "--no-edit")
    seconds["commit"] = time.monotonic() - t
    head = git(worktree, "rev-parse", "HEAD")
    if not is_ancestor(worktree, args.head, head):
        raise TakeInFailed(f"commit の hook が履歴を書き換えた: {head} は {args.head} の子孫でない")

    t = time.monotonic()
    result = push(worktree, args, head)
    seconds["push"] = time.monotonic() - t
    return result


def ignore_signals() -> None:
    """後片付けの途中で (もう一度) 止められて、hook や作業ツリーが残らないようにする。"""
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, signal.SIG_IGN)


def remove_worktree(cwd: Path, worktree: Path, out: dict) -> None:
    ignore_signals()
    removed = run_git(cwd, "worktree", "remove", "--force", str(worktree))
    if removed.returncode != 0:
        with contextlib.suppress(OSError):  # `git worktree add` の失敗で残る空の dir
            worktree.rmdir()
        if worktree.exists():
            out["kept_worktree"] = str(worktree)
            print(f"作業ツリーを消せなかった: {worktree}\n{removed.stdout}", file=sys.stderr)


def take_in(args: argparse.Namespace, out: dict, seconds: dict) -> dict:
    cwd = Path.cwd()
    t = time.monotonic()
    cl_ref, target_ref = (f"refs/remotes/{args.remote}/{b}" for b in (args.branch, args.target))
    git(cwd, "fetch", args.remote, f"+refs/heads/{args.branch}:{cl_ref}", f"+refs/heads/{args.target}:{target_ref}")
    head = git(cwd, "rev-parse", cl_ref)
    out["target_head"] = git(cwd, "rev-parse", target_ref)
    if head != args.head:
        return {"result": "head_moved", "head": head}
    if is_ancestor(cwd, target_ref, head):
        return {"result": "not_needed", "head": head}

    # 対象 repo の道具の設定 (mise の trust など) が main checkout の下で効くので、その下に作る
    root = Path(git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent / ".claude" / "worktrees"
    root.mkdir(parents=True, exist_ok=True)
    worktree = Path(tempfile.mkdtemp(prefix="take-in-target-", dir=root))
    try:
        git(cwd, "worktree", "add", "--detach", str(worktree), head)
        seconds["prepare"] = time.monotonic() - t
        return merge_check_push(worktree, args, target_ref, seconds)
    finally:
        remove_worktree(cwd, worktree, out)


def interrupt(signum: int, _frame: object) -> None:
    ignore_signals()
    sys.exit(128 + signum)  # finally の後片付けを通す


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--remote", default="origin", help="CL の repo の remote")
    p.add_argument("--branch", required=True, help="CL の branch")
    p.add_argument("--target", required=True, help="CL の今の target")
    p.add_argument("--head", required=True, help="控えた CL の head の SHA (省略しない形)")
    args = p.parse_args(argv)

    start = time.monotonic()
    out: dict = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    seconds: dict = {}
    handlers = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        out |= take_in(args, out, seconds)
    except TakeInFailed as e:
        out |= {"result": "failed", **e.evidence()}
    except OSError as e:
        out |= {"result": "failed", "reason": str(e)}
    # 止められて抜けるときは、終わるまで signal を無視したままにするので、finally では戻さない
    for sig, handler in handlers.items():
        signal.signal(sig, handler)
    seconds["total"] = time.monotonic() - start
    out["seconds"] = {k: round(v, 1) for k, v in seconds.items()}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["result"] in ("taken_in", "not_needed") else 1


if __name__ == "__main__":
    sys.exit(main())
