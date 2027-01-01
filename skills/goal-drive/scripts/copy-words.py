#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""人の言葉 1 つか、人に示した問い 1 つを、file へ逐語で写す。

    copy-words.py <human-words の成果物の file> --ref <行の ref> --out <写す先の file>
    copy-words.py --inbox-reply <人の返信の message の id> --out <写す先の file>
    copy-words.py --inbox-question <問いを載せた message の id> --out <写す先の file>

親が人の依頼の文や答えを起動の入力へ渡すとき、本文を打ち直さずに済むよう、この script が本文を file にする。
会話で言われた言葉は、transcript の観測 (named query `human-words`) の成果物から `ref` で選ぶ。Plannotator Inbox の返信と問いは、
Inbox の記録から message の id で引く。文だけの返信と引用つきの返信は打った文を、選択肢への答え・依頼への応え・注釈を持つ
返信は、それと打った文の両方が入る本文の全部を写す。
写す先の file が既にあれば上書きする (同じ元から写し直しても同じ中身になる)。出力は写した file の絶対 path の 1 行。

exit code: 0 = 写した / 1 = 言葉か問いを 1 つに決められないか、写す先に書けない (理由を stderr。file は書かない) / 2 = 引数の誤り。

invariant:

1. 写した file の中身は、元の本文と逐語で同じ (整形・切り詰めをしない)。文だけの返信に Inbox が足した引用と案内は写さない
2. 成果物に `ref` の一致する行が 1 つでない・`text` が文字列でない・行が Inbox の返信 (`kind` が `inbox`。本文に Inbox が
   付けた文が混ざる) のときは、file を書かずに exit 1 (人の言葉の代わりを作らない)
3. `--inbox-reply` が指すのが、人が Inbox の画面から送った返信でなければ、file を書かずに exit 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent / "../../worklist/scripts"))
import inbox_messages  # noqa: E402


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
    inbox_messages.refuse_transcript_row(matched[0])
    text = matched[0].get("text")
    if not isinstance(text, str):
        raise ArtifactError(f"ref {ref} の行の text が文字列でない ({artifact})")
    return text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    origin = p.add_mutually_exclusive_group(required=True)
    origin.add_argument("artifact", type=Path, nargs="?")
    origin.add_argument("--inbox-reply", metavar="MESSAGE_ID")
    origin.add_argument("--inbox-question", metavar="MESSAGE_ID")
    p.add_argument("--ref")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    if bool(args.artifact) != bool(args.ref):
        p.error("成果物の file と --ref は一緒に渡す")
    try:
        if args.inbox_reply:
            words = inbox_messages.person_words(inbox_messages.read_person_reply(args.inbox_reply))
        elif args.inbox_question:
            words = inbox_messages.read_agent_message(args.inbox_question)["body"]
        else:
            words = read_words(args.artifact, args.ref)
        args.out.write_text(words, encoding="utf-8")
    except (ArtifactError, inbox_messages.InboxError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(args.out.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
