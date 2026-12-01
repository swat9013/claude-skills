"""名指しした subagent の最後の返答を、既知の形の秘密を伏せたうえで、本文を整形せずに引く slice。

返答を写す呼び出し元は transcript の置き場を知らないので、agent id から adapter が transcript を引く。
返答の形 (返す tool の入力か、text の block の連結か) の判定は view が持つ。ここが持つのは、取り出せないときの止め方だけ。
"""

from __future__ import annotations

from named_query import RECOVERY, NamedQuery, QueryRun, Stopped

CONTRACT = {
    "rows": "名指しした subagent の transcript 1 つにつき 1 行",
    "columns": {
        "agent_id": "渡した agent id",
        "path": "subagent の transcript の絶対 path",
        "reply_form": "返答の形。handback は返す tool の呼出しの入力の本文、text は text の block の連結",
        "reply": "最後の返答の本文。改行と記号を含めて transcript のまま (引用・要約・整形をしない)。"
                 "成果物に写すほかの列と同じ伏せ方で、既知の秘密の形 (token の接頭辞・KEY=値 の値・JSON の key と値の組の文字列の値・"
                 "URL に埋めた認証情報・認証の header の値) に当たる文字列は、秘密でない値も *** に伏せてある。"
                 "text の形では、最後の message の text の block を区切りなしで連結する",
    },
    "notes": [
        "最後の返答は、最後の assistant の message だけから決める。それより前の返答は返さない",
        "返す tool の入力の本文の path は main の transcript に現れないので absent_optional_paths に載らず、"
        "名指しした transcript の最後の message の上で確かめる。形が変わっていれば schema_mismatch で止まる",
        "観測窓は形式の照合の範囲で、返答の絞り込みには使わない",
    ],
}


def _build(run: QueryRun) -> list[dict]:
    # 読む範囲は名指しした id の transcript 1 つに絞られ、1 つであることは lake を開くときに確かめてある
    (transcript,) = run.select("SELECT path FROM lake_file WHERE transcript_kind = 'subagent'")
    reply = run.select("SELECT * FROM lake_last_reply($path)", path=transcript["path"])[0]
    missing_path = reply.pop("missing_path")
    if missing_path is not None:
        raise Stopped("schema_mismatch", RECOVERY, missing_paths=[missing_path])
    if reply["reply_form"] == "empty":
        raise Stopped("reply_empty", "subagent の最後の返答の本文が空白だけです。呼び直しても変わらないので、"
                      "返り値をそのまま呼び出し元へ返してください", path=transcript["path"])
    if reply["reply_form"] is None:
        raise Stopped("reply_unfinished", "subagent の最後の assistant の message が返答の形 (返す tool の呼出しか、"
                      "tool を呼ばない text) ではありません。subagent が終わっていないか、transcript の形式が変わっています",
                      path=transcript["path"])
    return [{"agent_id": run.params["agent_id"], "path": transcript["path"], **reply}]


QUERY = NamedQuery(contract=CONTRACT, params={"agent_id": None}, population=lambda _params: ("subagent",),
                   build=_build, named_agent="agent_id")
