#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py>=4,<5"]
# ///
"""merge 判定 (references/merge-check.md) の項目に当たるかを判定し、JSON で stdout へ出す。

入力は、手順が tracker の CLI の出力をそのまま保存した CL の file と、cwd の repo の git の履歴と、既定 branch の
`docs/agents/issue-tracker.md` の「auto-merge」の節 (以下、宣言) と、merge する側が渡す検査し直しの exit code・証拠・直前の状態と記録の ID。
tracker を読み書きせず、merge もしない。項目 3 の人の答えの出典を記録から引き直す確かめは、記録が入力に
無いので持たず、説明文に逐語で載るかの照合 (`listed_as_answered`) までを出す。

サブコマンド:

- `command --tracker gh|glab --number <N> --repo <CL の repo> --output <file>`: 標準出力だけを指定の file に保存する取得コマンドを 1 行で出す。標準エラーと終了コードは呼び出し元に返る
- `check --cl <file> --remote <remote> --purpose delegated|ready|auto-merge [--recorded-head <SHA>]
  [--explicit-request] [--pending-output <file>]... [--human-label <label>] [--recheck-exit <N>]
  [--request <id> <SHA>] [--permission <file>]... [--evidence <file>] [--record-id <id> --state <file>]`:
  CL の file (gh の `pr view --json` の形か glab の `mr view --comments --output json` の形。glab のコメントは `Notes` と `Discussions` の両方を読み、note の `id` で重ねを除く) と、これから投稿する
  保存したレビュー出力 (投稿の順に渡す) を読み、項目ごとの結果を出す。`--recorded-head` を渡したときだけ項目 6 を判定する
- `lint --cl <file> --remote <remote> [--pending-output <file>]... [--human-label <label>]`: merge の判定でなく、PR へ載せる
  記録の形を検査する。宣言を読まない。CL の file・巡・記録・Consider は check と同じ定義で読む。stdout に
  `{"errors": [{"kind", "message", "evidence"}]}` を出し、errors が 1 件以上なら exit 1、0 件なら exit 0。`message` は直す側への指示。kind は次のとおり:
  - `no-round`: 項目 2 に当たる
  - `unrecorded-commit`: 全差分の巡があればその巡の、無ければ最後の巡の `reviewed:` の右側から head までの CL 自身の commit
    のうち、target を取り込む merge commit でも、確かめる巡のどれかがレビューした範囲の commit でもないもの (項目 4 と同じ範囲) が、
    記録に挙がっていない (evidence は {sha, subject})
  - `stray-sha`: 記録の SHA (7 文字以上) が、`<remote>/<target>..<head>` のどの commit の接頭辞でもない
  - `consider-without-human-judgment`: 確かめる巡に `listed_as_answered` が false の Consider の行があるのに、CL の説明文に
    `## 人が判断すること` の見出し (段 2、fence の外) が無いか、CL に `--human-label` の label が無い (足りないものごとに 1 件)。
    このとき CL の file が label の鍵を持たなければ exit 2
  - `missing-judgment-classification`: `## 人が判断すること` の件 (`### 人が答えた件` を含む) が番号付きリストに
    なっていないか、件の分類行が 1 行でない。分類行は `設計・規範の変更: 該当` か `設計・規範の変更: 非該当` と書く。
    分類の妥当性はレビューで確かめる
  - `missing-judgment-sketch`: 該当の件に diff の fence が無い、閉じていない、または同じ fence に前 (-) と後 (+) の行がそろわない。
    ファイル名の行 (`--- `・`+++ `) は数えない

`--purpose` ごとに当てる項目と出すもの:

- `delegated` (人の依頼で代行する merge): 項目 1〜6。`verdict` と判定の行は出さない (項目 3 の人の答えの確かめと項目 11 は merge する側が持つ)
  `--recorded-head` を渡し `--explicit-request` を付けないときは、件への答えを受けた CL のレビュー照合用に
  `posted_review` も出す。現在の target の SHA (`target_sha`) と head との分岐点 (`merge_base`)、その分岐点からの
  全差分の巡 (`full_round`)、投稿の印と範囲がフェンス外にあるコメントの番号と範囲 (`rounds`) を載せる。
  `unreviewed` は、分岐点から端点の一致でつないだ巡で最も先まで確認できた時点より後の CL 自身の commit。
  説明文、投稿前の出力、停止した巡、現在の履歴に載らない巡は照合に使わない。
- `ready` (ready にするときの判定): 宣言の `auto-merge を入れるか` が `観測だけ` か `入れる` のときだけ、項目 2〜5・7・8・10 を当て、
  `verdict` (`pass` / `人へ返す`)・`hits` (当たった項目の名前)・`line` (レビュー出力に書き足す判定の行) を出す。
  宣言が無いか `入れない` なら項目を当てず、`verdict` と `line` を null で出す
- `auto-merge`: 宣言が `入れる` で、CL の target が既定 branch で、投稿の印を持つコメントの最後の判定の行が
  fence 外の `merge 判定: pass` であり、下の依頼と書き込み権限を確認できたときだけ、項目 1〜10 を当て (`--recorded-head` 必須)、
  `verdict`・`hits` と、merge してよいかの `merge` を出す。それ以外は項目を当てず、`merge` を false、
  `stop` に理由を出す
  証拠が通り、ほかの項目にも当たらなければ、投稿前は `record` にコメント本文を出す (merge は false)。
  投稿後はコメントの id と読み直した状態も要る。`stop_and_notify` が true なら監視の記録を確認できず、停止と知らせが要る。
  入力と記録の形は references/auto-merge-evidence.md を参照。

`ready` と `auto-merge` は `mode` (宣言の値。宣言が無ければ `入れない`) と `declaration` (宣言から読んだ値) も出す。宣言を読めない
(既定 branch を引けない・値が読めない) ときは、stderr の 1 行目を `宣言を読めない:` で始めて exit 2 で止まる — 手順はこの頭で、
宣言の値を知らないまま判定の行を書くかを分ける。
`ready` と `auto-merge` の `verdict` は、当てた項目のどれにも当たらなければ `pass`。
`auto-merge` では改名前の `merge の前の確かめの判定: 通す` も pass と読む。投稿前の出力は受け付けない。
毎回、受信した依頼のコメント id (gh の node id / glab の note id) と依頼時の完全な SHA を `--request` に渡す。
CL の番号と照合し、取り込みで控えを更新した後も元の依頼からの差分を項目 6 の基準で確かめる。
CL の作者、依頼者、投稿の印を持つ全コメントとその後の未レビューの記録の投稿者ごとに、対象 repo でその都度取得した
権限の JSON を 1 人 1 file で `--permission` に渡す。GitHub は user.login と permission (write / admin)、
GitLab は id と state (active) と access_level (30 / 40 / 50) を照合する。取得方法は references/merge-check.md。

CL の file の鍵 (gh / glab): draft は `isDraft` / `draft`、head は `headRefOid` / `sha`、target は
`baseRefName` / `target_branch`、コメントは `comments[]` / `Notes[]` と `Discussions[].notes[]` (glab は版によって
どちらかで返すので両方を読み、note の `id` で重ねを除く。`system` が false のものだけ) の `body` と `createdAt` / `created_at`、
説明文は `body` / `description`、label は `labels[].name` / `labels[]`。

投稿の印は、本 skill の SKILL.md の「観点が走った巡の印」の段落とその前後の template から実行のたびに読む
(写しを持たない)。段落か template を読めなければ exit 2 で止まる。

既定 branch は `refs/remotes/<remote>/HEAD` が指す branch。宣言は既定 branch の版 (`<remote>/<既定 branch>` の file) から読み、
CL の tree からは読まない。宣言の読み方: 見出しの語が `auto-merge` の見出し (大文字小文字と階層を問わない) から、次の同じ階層
以上の見出しの直前までを節とし、太字の見出し語で始まる箇条 (`- **<見出し語>**: <値>`) の値を読む。`auto-merge を入れるか` は
`入れない`・`観測だけ`・`入れる` のどれか (箇条が無ければ `入れない`)。`auto-merge の実行先` は同じ行の名前を
`declaration.executor` に返す (箇条が無いか空なら空文字列)。依頼に使い、判定には使わない。path を挙げる箇条 (`保護 path に足す path`・
`repo の外へ出る変更の path`) の値は、その箇条の子の箇条に 1 つずつ並ぶ path (backtick を除く)。`検査し直すコマンド` の値は
同じ行の code span の中身。読める形は次の 2 つの規則で決め、外れれば読めないとする。
見出し語の行の規則: 節の行 (fence の外) のうち、行頭の字下げと印 (見出しの `#`・引用の `>`・表の `|`・箇条の印・強調の `*` と `_`・
code span の backtick) を除くと見出し語が来て、次のどれかに当たる行は、見出し語の箇条 (`- **<見出し語>**: <値>`) でなければ読めない
(見出し語の後に文が続く散文と、文の途中で見出し語に触れる行は当たらない):
見出し語の直後 (強調・code span の印を除く) が `:`・`：`・表の `|` か、行頭に見出し・引用・表・箇条の印があるか見出し語が太字なら
行末 (印も太字も無い行末は、散文の折り返しとして読む) / 行頭の印に太字の印 (`**`・`__`) を含み、太字の中身 (code span の印を除く) が
見出し語で始まって見出し語そのものでない (太字の中に注記を足した行。`:` の後ろによらない) / 行頭の印に太字の印を含み、`:` か `：` で
終わる (太字の後に注記を足した行)。
同じ見出し語を 2 度書いても読めない。任意の `停止と merge の入れ違い` も同じ。値が `受け入れる` のときだけ入れ違いを許す。
path の並びの規則: path を挙げる見出し語の行の次から、次の見出し語の箇条か字下げの無い促しの箇条か節の終わりまでの行
(字下げの無い、見出し語でない太字の箇条 `- **<語>**: …` は読まずに飛ばし、範囲を切らない) は、空行のほかは、どれも字下げした箇条で code span 1 つの path を持つ行でなければ読めない
(code span が無いか 2 つ以上あるか、path が空白を含む行・段落・見出し・fence・字下げの無い箇条・印の無い字下げ行を含む。
字下げした促し風の箇条も path の行として読む)。path を挙げる見出し語の行に値を書いても読めない。
path の並びの外の fence の中の行は例示として読まない。path は repo root 相対で (先頭が `/`・`./`・`../` なら読めないとする)、末尾が `/` ならその下の path 全部に、`*` を含めば `*` が `/` をまたいで何文字にも当たる
(`*` のほかの文字は文字どおり。両方を持てば `*` を展開した先の下の全部)。それ以外は同じ path にだけ当たる。

語と項目の定義 (GitHub・GitLab のほかの tracker では、手順がこの定義を CL の状態と git の履歴に手で当てる):

- 巡: CL のコメント (投稿の古い順) と保存したレビュー出力 (渡した順) のうち、投稿の印を持つもの。
  最後の巡はその末尾。全差分の巡は、`reviewed:` の左側が `<remote>/<target>` に含まれる最も新しい巡。
  確かめる巡は全差分の巡から最後の巡まで (全差分の巡が無ければ全部の巡)
- CL 自身の commit: `<remote>/<target>` に含まれない commit。target を取り込む merge commit は、親が 2 つ以上で、
  どれかの親が `<remote>/<target>` に含まれる commit (conflict の解消の中身は読まない)
- CL 自身の変更の path: `git diff --name-only --no-renames <remote>/<target>...<head>` の path (改名元の path も数える)
- 記録: 最後の巡の、行頭 (見出し・箇条・引用の印を除いて読む) が「レビュー後に修正 (未レビュー)」の行
  (文言の前後の強調の印 `*`・`_` を除いて、その文言だけか、その後に `:` か `：` が続く行。文言の途中の印は除かない) から後ろと、最後の巡より後のコメントのうち同じ行を持つもののその行から後ろ。記録に挙がった commit は、記録の中の
  SHA (7 文字以上の短縮形を含む) で指したものか、記録の 1 行と件名が、どちらも箇条の印・backtick・SHA を除いて一致する (行は件名に「 — 」で説明を続けてもよい) もので、
  除いた後の件名を持つ commit が範囲の中に 1 本だけで、その行が指す件名も 1 つだけのもの
- 項目 1 (ready でない): CL が draft
- 項目 2 (レビュー出力が無いか読めない): 巡が無いか、最後の巡の `reviewed:` 行の 2 つの SHA が commit に解決しない
- 項目 3 (Consider がある): 確かめる巡のどれかの `### Consider` 節 (次の `#` が 3 個以下の見出しか記録の行の手前まで。fence の中の行は見出しにも記録の行にも数えず、fence は
  開いた記号と同じ記号で同じ長さ以上の行で閉じる。info string に backtick を含む backtick の行は fence を開かない) に
  「該当なし」以外の行がある。行ごとに、CL の説明文の `### 人が答えた件` 節のどれかの行 (箇条・番号の印を除く) が
  その行 (箇条の印を除く) と同じか、その行に空白で続けたものか (`listed_as_answered`) を添える。`ready` と `auto-merge` の
  判定では `listed_as_answered` の行も当たる (答えは Consider に答えただけで、merge すると人が決めたことを示さない)
- 項目 4 (レビューした範囲の外の commit): 全差分の巡の右側から head までの CL 自身の commit のうち、確かめる巡の範囲にも入らず、target を取り込む
  merge commit でもないものが、記録に挙がっていないか、挙がっていても変更 file に拡張子 `.md` でないものを含むか、
  `.md` の frontmatter (先頭の `---` から次の `---` まで。実行時に読まれる設定。閉じが無ければ file 全体、symlink なら
  向き先、submodule なら指す commit。byte のまま比べる) を変える。`delegated` に `--explicit-request` を付けたときは、記録に挙がった commit は
  変更 file によらず当たらない (人がその CL の merge を言葉で頼んでいる)。
  全差分の巡が無ければ判定しない (null)
- 項目 5 (target との分岐点がずれている): 全差分の巡が無い。`reviewed:` の SHA が commit に解決しない巡は、どの項目の範囲にも数えず `unresolved_rounds` に出し、
  項目 5 に当たるときはその根拠にも足す
- 項目 6 (依頼の後に増えた差分): 今の head が控えた head を含まないか、その間に target の取り込み以外の CL 自身の commit がある。
  どちらにも当たらなければ控えを今の head へ更新する
- 項目 7 (保護 path に触れる): CL 自身の変更の path が、宣言の `保護 path に足す path` の path か、宣言を持つ file
  (`docs/agents/issue-tracker.md`。宣言では外せない) に当たる
- 項目 8 (repo の外へ出る変更を含む): CL 自身の変更の path が、宣言の `repo の外へ出る変更の path` の path に当たる
- 項目 9 (検査し直しが通らない): 宣言の `検査し直すコマンド` が無いか `<root>` を含まないか、`--recheck-exit` が渡されないか 0 でない。
  または、下の invariant 8〜11 のどれかを確認できない
- 項目 10 (人が判断する件が残る): CL に `--human-label` (既定 `ready-for-human`) の label が付いている

invariant (破ると exit 非 0 にするか、項目に当てるか、stop を返す条件。項目の基準は上の定義が持つ):

1. 投稿の印を SKILL.md から読めなければ exit 2 (記憶の書式で判定しない)
2. CL の head か `<remote>/<target>` が cwd の repo で commit に解決しないか、記録に挙がった commit の親が commit object の
   parent の行と違えば (shallow clone の境界・info/grafts。記録に挙がった commit の変更 file を読む、`--explicit-request` の無い `delegated` と `ready` と `auto-merge` で) exit 2 (fetch の漏れを当たらないと読まない。本物の root commit は親なしと読む)
3. 項目 5 は上の定義の「項目 5」で当てる
4. 項目 4 は上の定義の「項目 4」で当て、`--explicit-request` を付けた `delegated` のほかでは、記録に挙がった commit も定義を満たさなければ当てる。
   `--explicit-request` を `delegated` のほかの `--purpose` に付けるか、`--recorded-head` なしで付けたら exit 2
   (依頼の後に増えた commit を項目 6 が当てられないまま、記録に挙がった commit を通さない)
5. 項目 4 と 6 は target を取り込む merge commit を数えない
6. `ready` と `auto-merge` で、`refs/remotes/<remote>/HEAD` が無いか指す先が commit に解決しないか、宣言の file を tree から読めないか、宣言の `auto-merge を入れるか` の値が
   3 つのどれでもないか、path の値が上の読み方で読めなければ exit 2 (読めない宣言を `入れない` と読まない)。判定を当てるときに CL の file が
   label の鍵を持たなくても exit 2
7. `auto-merge` で `--recorded-head` が無いか、`--state` に `--record-id` が伴わなければ exit 2
8. 証拠は既定 branch の先頭と head と全変更に一致し、有効期限内で、許可・検証・運用の各判定が真
9. 接続が順序を保証するか、順序を保証しない接続なら宣言が入れ違いを受け入れる
10. 停止しておらず、停止と解除を挟まず、直近の監視が正常で、正常な回の記録が時間内にある
11. merge の直前に未取り消しの記録は今回の証拠と一致する 1 件だけで、取り消し先の不明なコメントが無く、その記録について状態を読み直している
12. auto-merge では投稿済みの最後の判定を pass と確認できなければ停止する
13. auto-merge では依頼コメントを一意に特定できず、または CL 番号・SHA が一致しなければ停止する (依頼後の target の取り込みは項目 6 に従う)
14. auto-merge では上記の主体全員の書き込み権限を確認できなければ停止する
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from time import time

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

SKILL_MD = Path(__file__).resolve().parent.parent / "SKILL.md"
MARKER_PARAGRAPH = "**観点が走った巡の印**"
RECORD_HEADING = "レビュー後に修正 (未レビュー)"
CONSIDER_TITLE = "Consider"
ANSWERED_TITLE = "人が答えた件"
DOCS_SUFFIX = ".md"
NONE_LINE = "該当なし"
SHA_TOKEN = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
BULLET = re.compile(r"^(?:[-*+]|\d+\.)\s+")
LEAD_MARKS = re.compile(r"^[\s#>*+-]*")
# 行頭の印を除いた後、前後の強調の印 (*・_) を許して見出しの文言だけか、その後に : か ： が続く行
RECORD_LINE = re.compile(r"[*_]*\s*" + re.escape(RECORD_HEADING) + r"\s*[*_]*\s*(?:[:：]|$)")
COMMONMARK = MarkdownIt("commonmark", {"maxNesting": 100}).disable("inline")
HEADING = re.compile(r"^(#{1,6})\s+(\S.*)$")

DECLARATION_FILE = "docs/agents/issue-tracker.md"  # 宣言を持つ file。宣言では保護 path から外せない
DECLARATION_HEADING = "auto-merge"
KEY_MODE = "auto-merge を入れるか"
KEY_EXECUTOR = "auto-merge の実行先"
KEY_PROTECTED = "保護 path に足す path"
KEY_EXTERNAL = "repo の外へ出る変更の path"
KEY_RECHECK = "検査し直すコマンド"
KEY_RACE = "停止と merge の入れ違い"
DECL_KEYS = (KEY_MODE, KEY_EXECUTOR, KEY_PROTECTED, KEY_EXTERNAL, KEY_RECHECK, KEY_RACE)
PATH_KEYS = (KEY_PROTECTED, KEY_EXTERNAL)  # 値を子の箇条に挙げる見出し語
LIST_MARK = r"(?:[-*+]|\d+[.)])"  # 宣言の箇条の印 (記号か番号)
PROMPT_PREFIX = "`検査し直すコマンド` が読む path"  # plugin が文面を固定する促しの箇条の頭
MODES = ("入れない", "観測だけ", "入れる")
DEFAULT_MODE = "入れない"
DEFAULT_HUMAN_LABEL = "ready-for-human"
DECLARATION_UNREADABLE = "宣言を読めない:"  # 手順が stderr の頭で読む
ITEM_NAMES = {
    1: "ready でない",
    2: "レビュー出力が無いか読めない",
    3: "Consider がある",
    4: "レビューした範囲の外の commit",
    5: "target との分岐点がずれている",
    6: "依頼の後に増えた差分",
    7: "保護 path に触れる",
    8: "repo の外へ出る変更を含む",
    9: "検査し直しが通らない",
    10: "人が判断する件が残る",
}
VERDICT_PREFIX = "merge 判定: "
RETURN = "人へ返す"
# 改名の前に投稿された判定の行の綴り。改名の前に ready にした open の CL に残るので読む。
# 改名の CL の merge より前に ready にした open の CL が無くなったら外す。
# 外すときは references/merge-check.md の「判定の行の読み方」の旧い綴りと、本 script のテスト (scripts/tests/test_merge_check.py) の旧い綴りの場合も同じ変更で外す。
# 同じ綴りを scripts/merge-verdict-count.py も読む (外す条件は別で、同 script のコメントが持つ)
OLD_VERDICT_PREFIX = "merge の前の確かめの判定: "
OLD_RETURN = "問い直す"
READY_ITEMS = (2, 3, 4, 5, 7, 8, 10)
AUTO_MERGE_ITEMS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
DECL_KEY_LINE = re.compile(r"^[-*+]\s+\*\*(.+?)\*\*\s*[:：]\s*(.*)$")
DECL_CHILD_LINE = re.compile(rf"^\s+{LIST_MARK}\s+(.*)$")
CODE_SPAN = re.compile(r"`([^`]+)`")
DECL_LINE_MARKS = re.compile(r"^(?:[\s#>|*_`+-]|\d+[.)])+")  # 行頭の字下げと印 (見出し・引用・表・箇条・強調・code span)
DECL_KEY_END = re.compile(r"^[\s*_`]*(?:[:：|]|$)")  # 見出し語の直後 (強調・code span の印を除く) が行末か : ： | で終わる
DECL_KEY_SEP = re.compile(r"^[\s*_`]*[:：|]")  # 見出し語の直後 (強調・code span の印を除く) が : ： |
DECL_BLOCK_MARK = re.compile(rf"^\s*(?:[#>|]|{LIST_MARK}\s)")  # 行頭の見出し・引用・表・箇条の印


class Fatal(Exception):
    """判定を出せない入力。exit 2 で stderr に 1 行を出す。"""


# --- 投稿の印 -------------------------------------------------------------------


@dataclass(frozen=True)
class Marker:
    stage_prefix: str  # 例 "段階: "
    stages: tuple[str, ...]
    stage_sep: str  # 段階名の後に続く区切り
    stop_suffix: str  # 止まった巡の段階行の末尾
    reviewed_prefix: str
    reviewed_sep: str

    def is_round(self, text: str) -> bool:
        lines = [line for _, line in _unfenced(text.splitlines())]
        stage_ok = any(
            any(line.startswith(f"{self.stage_prefix}{s}{self.stage_sep}") for s in self.stages)
            and not line.rstrip().endswith(self.stop_suffix)
            for line in lines
        )
        return stage_ok and any(line.startswith(self.reviewed_prefix) for line in lines)

    def reviewed(self, text: str) -> tuple[str, str] | None:
        pat = re.compile(
            rf"{re.escape(self.reviewed_prefix)}([0-9a-f]{{7,40}}){re.escape(self.reviewed_sep)}([0-9a-f]{{7,40}})\s*",
        )
        for _, line in _unfenced(text.splitlines()):
            if m := pat.fullmatch(line):
                return m.group(1), m.group(2)
        return None


def _code_blocks(text: str) -> list[tuple[int, list[str]]]:
    """(開始位置, 行) の list。"""
    blocks = []
    for m in re.finditer(r"^```[^\n]*\n(.*?)^```", text, re.MULTILINE | re.DOTALL):
        blocks.append((m.start(), m.group(1).splitlines()))
    return blocks


def _template_line(lines: list[str], key: str) -> tuple[str, list[str], str]:
    """key で始まる template の行を、接頭辞・最初の <...> の選択肢・その後の区切りに分ける。"""
    for line in lines:
        if line.startswith(key):
            m = re.match(r"^([^<]*)<([^>]*)>([^<]*)", line)
            if m:
                return m.group(1), [s.strip() for s in m.group(2).split("|")], m.group(3)
    raise Fatal(f"{SKILL_MD}: template に {key!r} で始まる行が無い")


def read_marker(skill_md: Path) -> Marker:
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError as e:
        raise Fatal(f"{skill_md} を読めない: {e}") from e
    at = text.find(MARKER_PARAGRAPH)
    if at < 0:
        raise Fatal(f"{skill_md} に {MARKER_PARAGRAPH} の段落が無い")
    paragraph = text[at:].split("\n\n", 1)[0]
    codes = re.findall(r"`([^`]+)`", paragraph)
    keys = [c for c in codes if c.endswith(":")]
    stops = [c for c in codes if c.startswith("—")]
    if len(keys) < 2 or not stops:
        raise Fatal(f"{skill_md}: {MARKER_PARAGRAPH} の段落から段階の行・reviewed の行・停止の末尾を読めない")
    stage_key, reviewed_key, stop_suffix = keys[0], keys[1], stops[0]
    blocks = _code_blocks(text)
    after = [b for b in blocks if b[0] > at]
    if not after:
        raise Fatal(f"{skill_md}: {MARKER_PARAGRAPH} の後に template が無い")
    run = after[0][1]
    stage_prefix, stages, stage_sep = _template_line(run, stage_key)
    reviewed_prefix, _, reviewed_sep = _template_line(run, reviewed_key)
    reviewed_sep = reviewed_sep.strip() or reviewed_sep
    return Marker(stage_prefix, tuple(stages), stage_sep, stop_suffix, reviewed_prefix, reviewed_sep)


# --- CL の file -----------------------------------------------------------------


@dataclass
class Cl:
    draft: bool
    head: str
    target: str
    body: str
    comments: list[str]  # 投稿の古い順
    labels: list[str] | None = None  # CL の file が label の鍵を持たなければ None
    comment_ids: list[str] = field(default_factory=list)  # comments と同じ順。gh の id / glab の note id
    number: int | None = None
    tracker: str = ""
    author: str | int | None = None
    comment_authors: list[str | int | None] = field(default_factory=list)


def _author(note: dict, key: str) -> str | int | None:
    author = note.get("author")
    return author.get(key) if isinstance(author, dict) else None


def read_cl(path: str) -> Cl:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Fatal(f"CL の file {path} を JSON として読めない: {e}") from e
    if "headRefOid" in data:
        keys = ("isDraft", "headRefOid", "baseRefName", "body", "comments")
        missing = [k for k in keys if k not in data]
        if missing:
            raise Fatal(f"{path}: gh の形の鍵が無い: {', '.join(missing)} (command が出すコマンドで取り直す)")
        notes = sorted(data["comments"] or [], key=lambda c: c.get("createdAt") or "")
        labels = [lb.get("name") or "" for lb in data["labels"] or []] if "labels" in data else None
        return Cl(bool(data["isDraft"]), data["headRefOid"], data["baseRefName"], data["body"] or "",
                  [c.get("body") or "" for c in notes], labels, [str(c.get("id") or "") for c in notes],
                  data.get("number"), "gh", _author(data, "login"), [_author(c, "login") for c in notes])
    if "sha" in data and "iid" in data:
        keys = ("draft", "sha", "target_branch", "description")
        missing = [k for k in keys if k not in data]
        if "Notes" not in data and "Discussions" not in data:
            missing.append("Notes か Discussions")
        if missing:
            raise Fatal(f"{path}: glab の形の鍵が無い: {', '.join(missing)} (command が出すコマンドで取り直す)")
        # glab の版によってコメントを Notes か discussion ごとに包んだ Discussions で返すので、両方を集めて id で重ねを除く
        raw = list(data.get("Notes") or []) + [n for d in data.get("Discussions") or [] for n in d.get("notes") or []]
        seen: set = set()
        notes = []
        for n in raw:
            if n.get("system") or ("id" in n and n["id"] in seen):
                continue
            seen.add(n.get("id"))
            notes.append(n)
        notes.sort(key=lambda n: n.get("created_at") or "")
        labels = list(data["labels"] or []) if "labels" in data else None
        return Cl(bool(data["draft"]), data["sha"], data["target_branch"], data["description"] or "",
                  [n.get("body") or "" for n in notes], labels, [str(n.get("id") or "") for n in notes],
                  data["iid"], "glab", _author(data, "id"), [_author(n, "id") for n in notes])
    raise Fatal(f"{path}: gh (headRefOid) の形でも glab (iid と sha) の形でもない")


# --- git ------------------------------------------------------------------------


def _env() -> dict[str, str]:
    """git を replace ref を効かせずに起動する env (差し替えた object の中身で判定しない)。"""
    return {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    # UTF-8 でない byte (別の符号化の文書・path) で traceback に落ちないよう、置き換えて読む
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", env=_env())


def _git_out(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=True,
                          env=_env()).stdout.strip()


def _commit(ref: str) -> str | None:
    proc = _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return proc.stdout.strip() if proc.returncode == 0 else None


def _is_ancestor(a: str, b: str) -> bool:
    """exit 1 だけを偽と読む。それ以外の非 0 は git 自体の失敗で、当たる・当たらないに読まない。"""
    proc = _git("merge-base", "--is-ancestor", a, b)
    if proc.returncode not in (0, 1):
        raise subprocess.CalledProcessError(proc.returncode, proc.args, proc.stdout, proc.stderr)
    return proc.returncode == 0


def _rev_list(*args: str) -> list[str]:
    out = _git_out("rev-list", "--reverse", *args)
    return out.splitlines() if out else []


def _subject(sha: str) -> str:
    return _git_out("log", "-1", "--format=%s", sha)


def _files(sha: str, parent: str | None) -> list[str]:
    """NUL 区切りの byte で読む (非 ASCII の path を引用符で包む core.quotePath を避ける)。

    os.fsdecode で戻せる str にする (UTF-8 でない path も ls-tree へ同じ byte で渡る)。parent が None (root commit) なら
    --root で読む。
    """
    revs = [parent, sha] if parent else ["--root", sha]
    out = subprocess.run(["git", "diff-tree", "-z", "--no-commit-id", "--name-only", "-r", *revs],
                         capture_output=True, check=True, env=_env()).stdout
    return sorted({os.fsdecode(p) for p in out.split(b"\0") if p})


def _parents(sha: str) -> list[str]:
    return _git_out("rev-list", "--parents", "-n", "1", sha).split()[1:]


def _first_parent(sha: str) -> str | None:
    """sha の第 1 親。root commit なら None。

    git が引く親が commit object の parent の行と違う (shallow clone の境界か info/grafts が親を隠すか差し替える) なら
    Fatal (fetch の漏れや差し替えた親を、本物の親と読まない)。replace ref は _env で効かせない。
    """
    parents = _parents(sha)
    header = _git_out("cat-file", "commit", sha).split("\n\n", 1)[0]
    written = [line.split()[1] for line in header.splitlines() if line.startswith("parent ")]
    if parents != written:
        raise Fatal(f"{sha} の親が commit object の parent の行と違う (shallow clone の境界か info/grafts。"
                    "shallow なら git fetch --unshallow で取り直し、そうでなければ info/grafts を確かめる)")
    return parents[0] if parents else None


def _shown(path: str) -> str:
    """出力に載せる path。UTF-8 でない byte は置き換える。"""
    return os.fsencode(path).decode("utf-8", "replace")


def _frontmatter(rev: str | None, path: str) -> bytes | None:
    """rev の path の frontmatter (先頭の `---` から次の `---` まで) の byte 列。

    None を返すのは、rev が無い (root commit の親) か、path に file が無いか directory か、frontmatter が無いとき。
    byte のまま返す (改行コード・BOM・末尾の空白の変更も比べる)。
    閉じの `---` が無ければ file 全体を返す (どこを変えても frontmatter の変更に数える)。
    symlink は向き先を、submodule (gitlink) は指す commit を返す (張り替えを変更に数える)。
    git 自体の失敗 (blob を取り寄せられない等) は CalledProcessError。
    """
    if rev is None:
        return None
    # path は repo root 相対で、文字どおりに読む (`:` で始まる名前を pathspec の magic に読ませない)。無ければ空
    entry = _git_out("--literal-pathspecs", "ls-tree", "--full-tree", rev, "--", path)
    if not entry:
        return None
    mode, kind, obj = entry.split("\t", 1)[0].split(" ")
    if kind == "tree":  # file でなく directory
        return None
    if mode == "160000":
        return b"gitlink: " + obj.encode()
    data = subprocess.run(["git", "cat-file", "blob", obj], capture_output=True, check=True, env=_env()).stdout
    if mode == "120000":
        return b"symlink: " + data
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    lines = data[len(bom):].splitlines(keepends=True)
    if not lines or lines[0].strip() != b"---":
        return None
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == b"---"), None)
    return data if end is None else bom + b"".join(lines[: end + 1])


def _is_target_merge(sha: str, target: str) -> bool:
    parents = _parents(sha)
    return len(parents) >= 2 and any(_is_ancestor(p, target) for p in parents)


def _commit_ref(sha: str) -> dict:
    return {"sha": sha, "subject": _subject(sha)}


# --- 判定 -----------------------------------------------------------------------


@dataclass
class Round:
    source: str
    text: str
    reviewed: tuple[str, str] | None = None  # 解決した full SHA
    unresolved: str | None = None  # reviewed: 行はあるが commit に解決しない SHA


@dataclass
class Result:
    items: list[dict] = field(default_factory=list)

    def add(self, number: int, hit: bool | None, evidence: list, **extra) -> None:
        self.items.append({"number": number, "hit": hit, "evidence": evidence, **extra})


def _unfenced(lines: list[str]) -> list[tuple[int, str]]:
    """CommonMark の fence の範囲を除いた (行番号, 行) の list。"""
    hidden = set()
    for token in COMMONMARK.parse("\n".join(lines)):
        if token.type == "fence" and token.map is not None:
            hidden.update(range(*token.map))
    return [(i, line) for i, line in enumerate(lines) if i not in hidden]


def _headings(text: str) -> list[tuple[int, int, str]]:
    """(行番号, 段, 見出しの文) の list。fence の中の行は見出しに数えない。"""
    found = []
    for i, line in _unfenced(text.splitlines()):
        m = HEADING.match(line)
        if m:
            found.append((i, len(m.group(1)), m.group(2).strip()))
    return found


def _section_lines(text: str, title: str) -> list[tuple[str | None, str]]:
    """`### <title>` 節の行を (囲む ## 見出し, 行) で返す。節は次の `#` が 3 個以下の見出しか、fence の外の記録の行 (見出し・箇条・引用の印を除いて文言で始まる行) で閉じる (`####` 以下の小見出しの下の行も節に数え、当たる側に倒す)。"""
    lines = text.splitlines()
    heads = _headings(text)
    found = []
    for k, (i, level, name) in enumerate(heads):
        if level != 3 or name != title:
            continue
        parent = next((n for j, lv, n in reversed(heads[:k]) if lv <= 2), None)
        end = next((j for j, lv, _ in heads[k + 1:] if lv <= 3), len(lines))
        end = next((j for j, line in _unfenced(lines) if i < j < end and _is_record_line(line)), end)
        found += [(parent, line) for line in lines[i + 1:end]]
    return found


def _consider_lines(text: str, answered: list[str]) -> list[dict]:
    found = []
    for section, line in _section_lines(text, CONSIDER_TITLE):
        body = line.strip()
        item = BULLET.sub("", body)
        if body and item != NONE_LINE:
            found.append({"section": section, "line": body,
                          "listed_as_answered": any(a == item or a.startswith(item + " ") for a in answered)})
    return found


def _is_record_line(line: str) -> bool:
    """見出し・箇条・引用の印を除いて記録の文言で始まる行か。"""
    return bool(RECORD_LINE.match(LEAD_MARKS.sub("", line).rstrip()))


def _record_lines(text: str) -> list[str] | None:
    """行頭が記録の見出しの行から後ろの行。無ければ None。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if _is_record_line(line):
            return lines[i:]
    return None


def _record(rounds: list[Round], texts: list[tuple[str, str]]) -> list[str]:
    """最後の巡に書き足した記録と、その後に足したコメントの記録。"""
    last = rounds[-1]
    out = _record_lines(last.text) or []
    seen = False
    for source, text in texts:
        if source == last.source:
            seen = True
            continue
        if seen:
            out += _record_lines(text) or []
    return out


def _normalize(line: str) -> str:
    """箇条・番号の印、backtick、SHA を除く。記録の行と件名の両方に当てて比べる。"""
    body = SHA_TOKEN.sub("", BULLET.sub("", line.strip())).replace("`", "")
    return " ".join(body.split()).strip(" :—-")


def _named_in_record(shas: list[str], record: list[str]) -> set[str]:
    tokens = {t for line in record for t in SHA_TOKEN.findall(line)}
    named = {s for s in shas if any(s.startswith(t) for t in tokens)}
    by_key: dict[str, list[str]] = {}
    for s in shas:
        key = _normalize(_subject(s))
        if key:
            by_key.setdefault(key, []).append(s)
    for line in {_normalize(line) for line in record}:
        hit = [owners for key, owners in by_key.items() if line == key or line.startswith(key + " —")]
        # 件名が範囲の中で 1 本に決まり、行が指す件名も 1 つに決まるときだけ挙がったとする
        if len(hit) == 1 and len(hit[0]) == 1:
            named.add(hit[0][0])
    return named


@dataclass
class Rounds:
    """CL の file と保存した出力から読んだ巡と、その範囲 (語の定義は module docstring)。"""
    target: str  # `<remote>/<target>`
    head: str  # 解決した full SHA
    texts: list[tuple[str, str]]  # (出所, 本文)。CL のコメントの後に渡した出力
    rounds: list[Round]
    full: int | None  # 全差分の巡の添字
    checked: list[int]  # 確かめる巡の添字
    unresolved: list[str]

    def reviewed_shas(self) -> set[str]:
        """確かめる巡のどれかがレビューした範囲の commit。"""
        shas: set[str] = set()
        for i in self.checked:
            if self.rounds[i].reviewed:
                left, right = self.rounds[i].reviewed
                shas.update(_rev_list(f"{left}..{right}"))
        return shas

    def unreviewed_own(self, start: str) -> list[str]:
        """start から head までの、レビューしていない CL 自身の commit (target に含まれず、target を取り込む merge commit
        でなく、確かめる巡のどれかがレビューした範囲にも入らないもの)。"""
        reviewed = self.reviewed_shas()
        return [s for s in _rev_list(f"{start}..{self.head}", f"^{self.target}")
                if s not in reviewed and not _is_target_merge(s, self.target)]

    def considers(self, body: str) -> list[dict]:
        answered = [BULLET.sub("", line.strip()) for _, line in _section_lines(body, ANSWERED_TITLE)]
        return [{"round": self.rounds[i].source, **c} for i in self.checked
                for c in _consider_lines(self.rounds[i].text, answered)]


def read_rounds(cl: Cl, remote: str, pending: list[str], marker: Marker) -> Rounds:
    target = f"{remote}/{cl.target}"
    if _commit(target) is None:
        raise Fatal(f"{target} が commit に解決しない (remote を fetch したか確かめる)")
    head = _commit(cl.head)
    if head is None:
        raise Fatal(f"CL の head {cl.head} が cwd の repo に無い (remote を fetch したか確かめる)")

    texts = [(f"comment {i + 1}", body) for i, body in enumerate(cl.comments)]
    for path in pending:
        try:
            texts.append((f"pending {path}", Path(path).read_text(encoding="utf-8")))
        except OSError as e:
            raise Fatal(f"保存したレビュー出力 {path} を読めない: {e}") from e
    rounds = [Round(src, text) for src, text in texts if marker.is_round(text)]
    for r in rounds:
        pair = marker.reviewed(r.text)
        if pair:
            left, right = _commit(pair[0]), _commit(pair[1])
            if left and right:
                r.reviewed = (left, right)
            else:
                r.unresolved = "..".join(pair)
    unresolved = [f"{r.source} の reviewed: {r.unresolved} が commit に解決しない" for r in rounds if r.unresolved]

    full = None
    for i in range(len(rounds) - 1, -1, -1):
        if rounds[i].reviewed and _is_ancestor(rounds[i].reviewed[0], target):
            full = i
            break
    checked = list(range(full, len(rounds))) if full is not None else list(range(len(rounds)))
    return Rounds(target, head, texts, rounds, full, checked, unresolved)


def _no_round(rounds: list[Round]) -> list[str]:
    """項目 2 の根拠。当たらなければ空。"""
    if not rounds:
        return ["投稿の印を持つ巡が無い"]
    if rounds[-1].reviewed is None:
        return [f"最後の巡 ({rounds[-1].source}) の reviewed: 行から 2 つの commit を読めない"]
    return []


def posted_review(rs: Rounds) -> dict:
    """答えを反映した CL の、現在の target と head に対する投稿済みのレビュー範囲。"""
    target_sha = _git_out("rev-parse", rs.target)
    base = _git_out("merge-base", target_sha, rs.head)
    full = None
    rounds = []
    by_start: dict[str, set[str]] = {}
    for r in rs.rounds:
        if not r.source.startswith("comment ") or not r.reviewed:
            continue
        if any(line.startswith("再レビュー: 停止") for _, line in _unfenced(r.text.splitlines())):
            continue
        left, right = r.reviewed
        if not (_is_ancestor(left, right) and _is_ancestor(right, rs.head)):
            continue
        if left == base:
            full = r.source
        rounds.append({"source": r.source, "reviewed": f"{left}..{right}"})
        if left != right:
            by_start.setdefault(left, set()).add(right)

    # Git の端点どうしの差分には、範囲内で追加して元に戻した変更は現れない。
    reached = {base}
    remaining = [base]
    while remaining:
        next_ends = by_start.get(remaining.pop(), set()) - reached
        reached.update(next_ends)
        remaining.extend(next_ends)
    if rs.head in reached:
        missing = []
    else:
        missing = min(
            ([s for s in _rev_list(f"{end}..{rs.head}", f"^{target_sha}") if not _is_target_merge(s, target_sha)]
             for end in sorted(reached - by_start.keys())),
            key=len,
        )
    return {"target_sha": target_sha, "merge_base": base, "full_round": full,
            "rounds": rounds, "unreviewed": [_commit_ref(s) for s in missing]}


def check(cl: Cl, remote: str, recorded_head: str | None, pending: list[str], marker: Marker,
          *, recorded_passes: bool, include_posted_review: bool = False) -> dict:
    rs = read_rounds(cl, remote, pending, marker)
    target, head, texts, rounds, full, checked, unresolved = (
        rs.target, rs.head, rs.texts, rs.rounds, rs.full, rs.checked, rs.unresolved)

    res = Result()
    res.add(1, cl.draft, ["draft"] if cl.draft else [])

    no_round = _no_round(rounds)
    res.add(2, bool(no_round), no_round)

    considers = rs.considers(cl.body)
    res.add(3, bool(considers), considers)

    if full is None:
        res.add(4, None, ["全差分の巡が無いので判定しない (項目 5 に当たる)"])
        reason = "投稿の印を持つ巡が無い" if not rounds else f"reviewed: の左側が {target} に含まれる巡が無い"
        res.add(5, True, [reason, *unresolved])
    else:
        outside = rs.unreviewed_own(rounds[full].reviewed[1])
        named = _named_in_record(outside, _record(rounds, texts))
        hits = []
        for s in outside:
            if s not in named:
                hits.append({**_commit_ref(s), "reason": "記録に挙がっていない"})
                continue
            if recorded_passes:  # 人が merge を明示に頼んだ CL では、記録に挙がった修正の中身を問わない
                continue
            parent = _first_parent(s)  # 変更 file より先に引く (shallow の境界を tree 全体の変更と読まない)
            files = _files(s, parent)
            not_docs = [f for f in files if not f.endswith(DOCS_SUFFIX)]
            if not_docs:
                hits.append({**_commit_ref(s), "reason": "記録に挙がったが拡張子 .md でない file を変える",
                             "files": [_shown(f) for f in not_docs]})
                continue
            front = [f for f in files if _frontmatter(parent, f) != _frontmatter(s, f)]
            if front:
                hits.append({**_commit_ref(s), "reason": "記録に挙がったが .md の frontmatter を変える",
                             "files": [_shown(f) for f in front]})
        res.add(4, bool(hits), hits)
        res.add(5, False, [])

    out = {
        "head": head,
        "target": target,
        "rounds": [{"source": r.source, "reviewed": "..".join(r.reviewed) if r.reviewed else None} for r in rounds],
        "unresolved_rounds": unresolved,
        "full_round": rounds[full].source if full is not None else None,
        "checked_rounds": [rounds[i].source for i in checked],
    }

    if recorded_head is not None:
        recorded = _commit(recorded_head)
        if recorded is None:
            raise Fatal(f"控えた head {recorded_head} が cwd の repo に無い")
        if not _is_ancestor(recorded, head):
            evidence = [{"head": head, "reason": "今の head に控えた head が含まれない"}]
        else:
            grown = _rev_list(f"{recorded}..{head}", f"^{target}")
            evidence = [_commit_ref(s) for s in grown if not _is_target_merge(s, target)]
        res.add(6, bool(evidence), evidence, recorded_head=recorded if evidence else head)

    out["items"] = res.items
    if include_posted_review:
        out["posted_review"] = posted_review(rs)
    return out


# --- 記録の形の検査 (lint) ---------------------------------------------------------


JUDGMENT_HEADING = "人が判断すること"
JUDGMENT_NUMBER = re.compile(r"\*\*件\s*(\d+)\*\*")
JUDGMENT_TITLE = re.compile(rf"{JUDGMENT_HEADING}(?:\s*[(（]\s*\d+\s*件\s*[)）])?")
CLASSIFICATION = "設計・規範の変更:"


def _has_before_and_after(fence: SyntaxTreeNode) -> bool:
    lines = fence.content.splitlines()
    # CommonMark は閉じていない fence もブロックの末尾までを内容として返す。
    start, end = fence.map
    return end - start == len(lines) + 2 and all(
        any(line.startswith(sign) and not line.startswith(sign * 3 + " ") and line[1:].strip() for line in lines)
        for sign in "-+"
    )


def _judgment_error(item: SyntaxTreeNode) -> dict | None:
    evidence = {"number": int(item.info), "line": item.map[0] + 1}
    fields = [
        line.strip()
        for child in item.walk() if child.type == "paragraph"
        for line in child.children[0].content.splitlines() if line.strip().startswith(CLASSIFICATION)
    ]
    if fields == [f"{CLASSIFICATION} 非該当"]:
        return None
    if fields != [f"{CLASSIFICATION} 該当"]:
        return {"kind": "missing-judgment-classification", "evidence": evidence,
                "message": f"件の中に字下げして「{CLASSIFICATION} 該当」か「{CLASSIFICATION} 非該当」を 1 行書く"}
    sketches = [child for child in item.walk() if child.type == "fence" and child.info.strip() == "diff"]
    if not sketches or not all(_has_before_and_after(fence) for fence in sketches):
        return {"kind": "missing-judgment-sketch", "evidence": evidence,
                "message": "件の中に字下げして diff の fence を置き、各 fence を閉じる。"
                           "ファイル名を除き、変更前 (-) と変更後 (+) の行を書く。"
                           "新設なら「- (規定なし)」、削除なら「+ (規定なし)」を使う"}
    return None


def _defined_judgment_numbers(lists: list[SyntaxTreeNode]) -> set[str]:
    """回答済みの件も含め、リストの番号ではなく項目冒頭の件番号を使う。"""
    numbers = set()
    for block in lists:
        for item in block.children:
            if not item.children or item.children[0].type != "paragraph":
                continue
            if match := JUDGMENT_NUMBER.match(item.children[0].children[0].content):
                numbers.add(match[1])
    return numbers


def _misplaced_judgments(section: list[SyntaxTreeNode], defined_numbers: set[str]) -> list[SyntaxTreeNode]:
    """番号付きリストの外で件を始めた段落・箇条・見出しを返す。件内の選択肢は調べない。"""
    misplaced = []
    for block in section:
        if block.type not in ("paragraph", "bullet_list", "heading"):
            continue
        for node in block.walk():
            if node.type not in ("paragraph", "heading"):
                continue
            text = node.children[0].content
            if match := JUDGMENT_NUMBER.match(text):
                if match[1] not in defined_numbers:
                    misplaced.append(node)
            elif node.type == "heading" and re.match(r"(?:\d+[.)]|件\s*\d+)", text):
                misplaced.append(node)
    return misplaced


def _judgment_errors(body: str) -> list[dict]:
    errors = []
    blocks = SyntaxTreeNode(COMMONMARK.parse(body)).children
    boundaries = [i for i, b in enumerate(blocks) if b.type == "heading" and b.tag in ("h1", "h2")]
    for start, end in pairwise([*boundaries, len(blocks)]):
        heading = blocks[start]
        if heading.tag != "h2" or not JUDGMENT_TITLE.fullmatch(heading.children[0].content):
            continue
        section = blocks[start + 1:end]
        lists = [b for b in section if b.type == "ordered_list"]
        misplaced = _misplaced_judgments(section, _defined_judgment_numbers(lists))
        if not lists and not misplaced:
            prose = [b.children[0].content for b in section if b.type == "paragraph"]
            absent = r"(?:該当)?なし(?:[。 、]|$)|.*(?:判断|件|残り)[はが](?:ない|無い|残っていない)(?:。|$)"
            if not any(b.type == "bullet_list" for b in section) and any(re.match(absent, p) for p in prose):
                continue
            misplaced.append(heading)
        for block in misplaced:
            errors.append({"kind": "missing-judgment-classification", "evidence": {"line": block.map[0] + 1},
                           "message": f"「{JUDGMENT_HEADING}」の各件を番号付きリストにし、分類と素描を件の中に字下げする。"
                                      "件が無ければ「なし」と書く"})
        for block in lists:
            for item in block.children:
                if error := _judgment_error(item):
                    errors.append(error)
    return errors


def lint(cl_path: str, remote: str, pending: list[str], human_label: str) -> list[dict]:
    """PR へ載せる記録の形を検査し、直す側への指示を持つ error の list を返す。宣言は読まない。"""
    cl = read_cl(cl_path)
    rs = read_rounds(cl, remote, pending, read_marker(SKILL_MD))
    errors: list[dict] = []

    no_round = _no_round(rs.rounds)
    if no_round:
        errors.append({"kind": "no-round", "evidence": no_round, "message":
                       "投稿の印を持つレビュー出力が無いか、最後の巡の reviewed: 行が commit に解決しない。"
                       "review-stage の出力を注記行まで逐語で保存した file を --pending-output で渡す"})
    if rs.rounds:
        record = _record(rs.rounds, rs.texts)
        start = rs.rounds[rs.full if rs.full is not None else -1].reviewed
        if start:
            after = rs.unreviewed_own(start[1])
            named = _named_in_record(after, record)
            missing = [_commit_ref(s) for s in after if s not in named]
            if missing:
                errors.append({"kind": "unrecorded-commit", "evidence": missing, "message":
                               "どの巡もレビューしていない commit が記録に挙がっていない。最後の巡の file の末尾 (投稿済みなら新しいコメント) に"
                               f"「{RECORD_HEADING}」の行を置き、commit を 1 本ずつ SHA と件名で挙げる"})
        own = _rev_list(f"{rs.target}..{rs.head}")
        tokens = sorted({t for line in record for t in SHA_TOKEN.findall(line)})
        stray = [t for t in tokens if not any(s.startswith(t) for s in own)]
        if stray:
            errors.append({"kind": "stray-sha", "evidence": stray,
                           "message": "記録の SHA が CL の commit に無い。記録を CL の commit の SHA に直す"})

    open_considers = [c for c in rs.considers(cl.body) if not c["listed_as_answered"]]
    if open_considers:
        if not any(level == 2 and JUDGMENT_TITLE.fullmatch(name) for _, level, name in _headings(cl.body)):
            errors.append({"kind": "consider-without-human-judgment", "evidence": open_considers, "message":
                           f"答えのない Consider が残るのに、説明文の先頭に「## {JUDGMENT_HEADING}」の節が無い。"
                           "件を番号つきで挙げる (指摘・選択肢・推奨・人に委ねる理由)"})
        if cl.labels is None:
            raise Fatal("CL の file に label の鍵が無い (command が出すコマンドで取り直す)")
        if human_label not in cl.labels:
            errors.append({"kind": "consider-without-human-judgment", "evidence": open_considers, "message":
                           f"答えのない Consider が残るのに、CL に label {human_label} が無い。付けてから CL の file を取り直す"})
    errors.extend(_judgment_errors(cl.body))
    return errors


# --- 宣言と判定 -----------------------------------------------------------------


@dataclass
class Declaration:
    mode: str = DEFAULT_MODE
    protected: list[str] = field(default_factory=list)
    external: list[str] = field(default_factory=list)
    recheck_command: str = ""
    found: bool = False  # 節があったか
    accepts_race: bool = False
    executor: str = ""

    def as_dict(self) -> dict:
        return {"found": self.found, "mode": self.mode, "protected": self.protected, "external": self.external,
                "recheck_command": self.recheck_command, "executor": self.executor}


def default_branch(remote: str) -> str:
    """`refs/remotes/<remote>/HEAD` が指す branch の名前 (remote の接頭辞を除く)。"""
    proc = _git("symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD")
    ref = proc.stdout.strip()
    if proc.returncode != 0 or not ref.startswith(f"{remote}/") or _commit(ref) is None:
        raise Fatal(f"{DECLARATION_UNREADABLE} refs/remotes/{remote}/HEAD が既定 branch の commit を指さない"
                    f" (git remote set-head {remote} --auto で張り直す)")
    return ref[len(remote) + 1:]


def parse_declaration(text: str) -> Declaration:
    lines = text.splitlines()
    heads = _headings(text)
    start = next(((i, lv) for i, lv, name in heads if name.strip().lower() == DECLARATION_HEADING), None)
    if start is None:
        return Declaration()
    at, level = start
    end = next((i for i, lv, _ in heads if i > at and lv <= level), len(lines))
    decl = Declaration(found=True)
    values: dict[str, tuple[str, list[str]]] = {}
    key = None
    body = lines[at + 1:end]
    unfenced = dict(_unfenced(body))
    for i, line in enumerate(body):
        if i not in unfenced:
            if key in PATH_KEYS:  # path の並びの中の fence は読めない
                raise Fatal(f"{DECLARATION_UNREADABLE} {key} の下に fence を書いている (path は字下げした箇条に書く)")
            continue  # path の並びの外の fence は例示として読まない
        m = DECL_KEY_LINE.match(line)
        if m and m.group(1).strip() in DECL_KEYS:
            key = m.group(1).strip()
            if key in values:
                raise Fatal(f"{DECLARATION_UNREADABLE} 見出し語 {key} が節の中に 2 度ある")
            values[key] = (m.group(2).strip(), [])
            if key in PATH_KEYS and values[key][0]:
                raise Fatal(f"{DECLARATION_UNREADABLE} {key} の値を同じ行に書いている (子の箇条に 1 つずつ書く)")
            continue
        if re.match(rf"^{LIST_MARK}\s+{re.escape(PROMPT_PREFIX)}", line):
            key = None  # 字下げの無い促しの箇条で path の並びが切れる
            continue
        # 見出し語の行の規則 (見出し語の箇条の形でなければ読めない。見出し語の後に文が続く散文は当たらない):
        # 印を除くと見出し語が来て、直後が : ： | の行 (行頭に見出し・引用・表・箇条の印があるか見出し語が太字なら行末も)、
        # 太字の中身が見出し語で始まって見出し語そのものでない行、太字の見出し語で始まって : か ： で終わる行
        marks = DECL_LINE_MARKS.match(line)
        rest = line[marks.end():] if marks else line
        if rest.startswith(DECL_KEYS):
            word = next(k for k in DECL_KEYS if rest.startswith(k))
            after = rest[len(word):]
            bold = marks is not None and ("**" in marks.group(0) or "__" in marks.group(0))
            inner = re.split(r"\*\*|__", rest, maxsplit=1)[0].replace("`", "").rstrip() if bold else word
            end = DECL_KEY_END if bold or DECL_BLOCK_MARK.match(line) else DECL_KEY_SEP
            if end.match(after) or inner != word or (bold and line.rstrip().rstrip("*_").endswith((":", "："))):
                raise Fatal(f"{DECLARATION_UNREADABLE} 見出し語で始まる行 {line.strip()!r} を読めない"
                            " (`- **<見出し語>**: <値>` の形で書く)")
        if m:
            continue  # 見出し語でない太字の箇条は読まず、path の並びも切らない
        # path の並びの規則: path を挙げる見出し語の下は、空行のほかは字下げした箇条で code span 1 つの path を持つ行だけ
        if key not in PATH_KEYS or not line.strip():
            continue  # path を挙げない見出し語の下 (補足) と、見出し語でない太字の箇条は読まない
        child = DECL_CHILD_LINE.match(line)
        if not child:
            raise Fatal(f"{DECLARATION_UNREADABLE} {key} の下の行 {line.strip()!r} を path として読めない"
                        " (path は字下げした箇条に code span 1 つで書く)")
        spans = CODE_SPAN.findall(child.group(1))
        if len(spans) > 1:
            raise Fatal(f"{DECLARATION_UNREADABLE} {key} の字下げした箇条 {child.group(1).strip()!r} が path を 2 つ以上持つ")
        if not spans or any(c.isspace() for c in spans[0]):
            raise Fatal(f"{DECLARATION_UNREADABLE} {key} の字下げした箇条 {child.group(1).strip()!r} を path として読めない"
                        " (path は code span 1 つで書き、注記は同じ行に code span を使わずに添える)")
        path = spans[0].strip()
        if path.startswith(("/", "./", "../")):
            raise Fatal(f"{DECLARATION_UNREADABLE} {key} の path {path!r} が repo root 相対でない (先頭の / や ./ を外す)")
        values[key][1].append(path)
    if KEY_MODE in values:
        mode = values[KEY_MODE][0]
        if mode not in MODES:
            raise Fatal(f"{DECLARATION_UNREADABLE} {KEY_MODE} の値 {mode!r} が {'・'.join(MODES)} のどれでもない")
        decl.mode = mode
    if KEY_EXECUTOR in values:
        decl.executor = values[KEY_EXECUTOR][0]
    decl.protected = [p for p in values.get(KEY_PROTECTED, ("", []))[1] if p]
    decl.external = [p for p in values.get(KEY_EXTERNAL, ("", []))[1] if p]
    if KEY_RECHECK in values:
        span = CODE_SPAN.search(values[KEY_RECHECK][0])
        decl.recheck_command = span.group(1).strip() if span else ""
    decl.accepts_race = KEY_RACE in values and values[KEY_RACE][0] == "受け入れる"
    return decl


def read_declaration(ref: str) -> Declaration:
    listed = _git("ls-tree", "--full-tree", "--name-only", ref, "--", DECLARATION_FILE)
    if listed.returncode != 0:
        raise Fatal(f"{DECLARATION_UNREADABLE} {ref} の tree を読めない: {listed.stderr.strip()}")
    if not listed.stdout.strip():
        return Declaration()
    shown = _git("show", f"{ref}:{DECLARATION_FILE}")
    if shown.returncode != 0:
        raise Fatal(f"{DECLARATION_UNREADABLE} {ref}:{DECLARATION_FILE} を読めない: {shown.stderr.strip()}")
    return parse_declaration(shown.stdout)


def path_matches(path: str, pattern: str) -> bool:
    if "*" in pattern:
        body = ".*".join(re.escape(part) for part in pattern.split("*"))
        return re.fullmatch(body + (".*" if pattern.endswith("/") else ""), path, re.DOTALL) is not None
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return path == pattern


def _changed_paths(target: str, head: str) -> list[str]:
    out = subprocess.run(["git", "diff", "-z", "--name-only", "--no-renames", f"{target}...{head}"],
                         capture_output=True, check=True, env=_env()).stdout
    return sorted({os.fsdecode(p) for p in out.split(b"\0") if p})


def _touched(paths: list[str], patterns: list[str]) -> list[dict]:
    return [{"path": _shown(p), "pattern": pat} for p in paths for pat in patterns if path_matches(p, pat)]


REQUIRED_CHECKS = (
    "policy_unchanged", "allowed", "low_impact", "reversible", "verified",
    "health", "audit", "watchdog", "notification", "investigation", "recovery", "handoff", "resume", "abandoned",
)
RECORD_MARK = "auto-merge の記録"
CANCEL_MARK = "auto-merge の取り消し"
PUBLIC_FIELDS = frozenset({
    "head", "base", "scope", "expires_at", "ordered", "stopped", "generation",
    "latest_normal", "last_normal_at", "max_age_seconds", *REQUIRED_CHECKS,
})


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("JSON の鍵が重複している")
    return obj


def _read_object(path: str | None, option: str, errors: list[str]) -> dict:
    if path is None:
        errors.append(f"{option} が無い")
        return {}
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
        if not isinstance(obj, dict):
            raise ValueError("JSON object でない")
        return obj
    except (OSError, ValueError, RecursionError) as e:
        errors.append(f"{option} を読めない: {e}")
        return {}


def _check_state(state: dict, expected: dict, now: float, errors: list[str]) -> bool:
    """停止と監視の記録を照合し、時間内の正常な回を確認できたかを返す。"""
    mismatch = [key for key, value in expected.items() if state.get(key) != value]
    if mismatch:
        errors.append(f"対象が一致しない: {', '.join(mismatch)}")
    if state.get("stopped") is not False:
        errors.append("停止中か停止状態が不明 (stopped)")
    if state.get("latest_normal") is not True:
        errors.append("監視の直近の回が正常と確認できない (latest_normal)")
    last, limit = state.get("last_normal_at"), state.get("max_age_seconds")
    if not (type(last) is int and type(limit) is int and limit > 0 and last <= now <= last + limit):
        errors.append(f"監視の正常な回が時間内に無い (last_normal_at={last!r}, max_age_seconds={limit!r})")
        return False
    return True


def _check_record(cl: Cl, record_id: str, record: str, errors: list[str]) -> None:
    posted = []
    records: set[str] = set()
    cancelled: set[str] = set()
    for cid, body in zip(cl.comment_ids, cl.comments, strict=True):
        lines = body.splitlines()
        if cid == record_id:
            posted.append(lines)
        first = body.lstrip().partition("\n")[0].strip()
        if first == RECORD_MARK:
            records.add(cid)
        # 印を装飾したり同じ行に id を添えたりした取り消しは、他の記録を消す根拠にも使わない。
        if re.fullmatch(rf"[*_]*{CANCEL_MARK}[*_]*(?:\s*[:：].*)?", first):
            if len(lines) != 2 or lines[0].strip() != CANCEL_MARK or not lines[1].strip():
                errors.append("取り消し先の記録が不明")
            else:
                cancelled.add(lines[1].strip())
    if not record_id.strip() or posted != [record.splitlines()]:
        errors.append(f"投稿した記録 {record_id!r} を確認できない")
    if cancelled - records:
        errors.append(f"取り消し先の記録が不明: {sorted(cancelled - records)}")
    if record_id in cancelled:
        errors.append(f"記録 {record_id} に取り消しがある")
    for other in sorted(records - cancelled - {record_id}):
        errors.append(f"別の未取り消しの記録がある: {other!r}")


@dataclass(frozen=True)
class Recheck:
    exit_code: int | None
    evidence: str | None
    record_id: str | None
    state: str | None

    def assess(self, decl: Declaration, cl: Cl, target: str, head: str, paths: list[str]) -> tuple[list[str], bool, str]:
        errors = []
        if "<root>" not in decl.recheck_command:
            errors.append(f"宣言の {KEY_RECHECK} が無いか <root> を含まない: {decl.recheck_command!r}")
        if self.exit_code is None:
            return [*errors, "検査し直しの exit code が渡されていない (--recheck-exit)"], False, ""
        if self.exit_code != 0:
            errors.append(f"検査し直しが exit {self.exit_code}")

        proof = _read_object(self.evidence, "--evidence", errors)
        base = _commit(target)
        if base is None or not _is_ancestor(base, head):
            errors.append(f"検査した head が {target} の先頭を含まない")
        expected = {"head": head, "base": base, "scope": paths}
        now = time()
        expires = proof.get("expires_at")
        if type(expires) is not int or expires <= now:
            errors.append(f"証拠の有効期限が不明か期限切れ (expires_at={expires!r})")
        for key in REQUIRED_CHECKS:
            if proof.get(key) is not True:
                errors.append(f"証拠の {key} が true でない")
        ordered = proof.get("ordered")
        if type(ordered) is not bool or (not ordered and not decl.accepts_race):
            errors.append(f"順序の保証が不明か {KEY_RACE} の受け入れが無い (ordered={ordered!r})")
        generation = proof.get("generation")
        if not isinstance(generation, str) or not generation.strip():
            errors.append("停止の履歴の識別子 generation が無い")
        recent = _check_state(proof, expected, now, errors)
        payload = {"command": decl.recheck_command, "exit": self.exit_code,
                   "evidence": {k: v for k, v in proof.items() if k in PUBLIC_FIELDS}}
        record = RECORD_MARK + "\n" + json.dumps(payload, sort_keys=True, separators=(",", ":"))
        if self.record_id is not None:
            _check_record(cl, self.record_id, record, errors)
            state = _read_object(self.state, "--state", errors)
            recent = _check_state(state, {**expected, "record_id": self.record_id}, now, errors)
            # 別の記録の読み直しでは、今回の監視の時刻を確認できない。
            if state.get("record_id") != self.record_id:
                recent = False
            if state.get("generation") != generation:
                errors.append("停止の履歴が変わった (generation)")
            if state.get("max_age_seconds") != proof.get("max_age_seconds"):
                errors.append("監視の許容時間が変わった (max_age_seconds)")
        return errors, not recent, record


def _writer(tracker: str, response: dict) -> str | int | None:
    if tracker == "gh":
        user = response.get("user")
        if response.get("permission") in ("write", "admin") and isinstance(user, dict):
            login = user.get("login")
            if isinstance(login, str) and login and login == login.strip():
                return login
    elif tracker == "glab":
        uid, level = response.get("id"), response.get("access_level")
        if (type(uid) is int and uid > 0 and response.get("state") == "active"
                and type(level) is int and level in (30, 40, 50)):
            return uid
    return None


def _request_error(cl: Cl, marker: Marker, request: list[str] | None, permissions: list[str],
                   recorded_head: str, target: str) -> str | None:
    rounds = [i for i, body in enumerate(cl.comments) if marker.is_round(body)]
    verdict = None
    for i in rounds:
        lines = cl.comments[i].splitlines()
        visible = dict(_unfenced(lines))
        for j, line in enumerate(lines):
            if line.startswith((VERDICT_PREFIX.rstrip(), OLD_VERDICT_PREFIX.rstrip())):
                verdict = visible.get(j)
    if verdict not in (VERDICT_PREFIX + "pass", OLD_VERDICT_PREFIX + "通す"):
        return "ready にするときの判定が pass と読めないので人へ返す"

    if not request or not request[0] or cl.comment_ids.count(request[0]) != 1:
        return "依頼のコメントを一意に確認できない"
    index = cl.comment_ids.index(request[0])
    sha = request[1]
    if (type(cl.number) is not int or cl.number < 1 or not re.fullmatch("[0-9a-f]{40}", sha)
            or cl.comments[index].splitlines() != [f"/auto-merge {cl.number} {sha}"]):
        return "依頼の番号か SHA が一致しない"
    if sha != recorded_head and (not _is_ancestor(sha, recorded_head) or any(
            not _is_target_merge(s, target) for s in _rev_list(f"{sha}..{recorded_head}", f"^{target}"))):
        return "依頼の後に控えた head が取り込み以外で変わった"

    writers = set()
    errors = []
    for path in permissions:
        writer = _writer(cl.tracker, _read_object(path, "--permission", errors))
        if writer is None or writer in writers:
            return "書き込み権限を確認できない: " + ("、".join(errors) or path)
        writers.add(writer)
    actors = [("CL の作者", cl.author), ("依頼者", cl.comment_authors[index])]
    # 項目 4 は最後の巡の後の別コメントも記録に含める。
    records = [i for i in range(rounds[-1] + 1, len(cl.comments)) if _record_lines(cl.comments[i])]
    for i in rounds + records:
        actors.append((f"コメント {i + 1} の投稿者", cl.comment_authors[i]))
    actor_type = str if cl.tracker == "gh" else int
    for role, actor in actors:
        if type(actor) is not actor_type or actor not in writers:
            return f"{role}の書き込み権限を確認できない"
    return None


def evaluate(cl_path: str, remote: str, purpose: str, recorded_head: str | None, pending: list[str],
             human_label: str, recheck: Recheck, explicit_request: bool = False, *,
             request: list[str] | None, permissions: list[str]) -> dict:
    """宣言を先に読み、判定を当てないと決まったら CL の file と投稿の印を読まずに返す。"""
    if purpose == "delegated":
        if explicit_request and recorded_head is None:
            raise Fatal("--explicit-request には --recorded-head (依頼の時点で控えた head の SHA) が要る")
        return {"purpose": purpose, **check(read_cl(cl_path), remote, recorded_head, pending, read_marker(SKILL_MD),
                                            recorded_passes=explicit_request,
                                            include_posted_review=recorded_head is not None and not explicit_request)}
    if explicit_request:
        raise Fatal("--explicit-request は --purpose delegated にだけ付ける")
    if purpose == "auto-merge" and recheck.state is not None and recheck.record_id is None:
        raise Fatal("--state には --record-id が要る")
    default = default_branch(remote)
    decl = read_declaration(f"{remote}/{default}")
    out = {"purpose": purpose, "mode": decl.mode, "declaration": decl.as_dict(), "default_branch": default,
           "verdict": None, "hits": [], "items": []}
    if purpose == "ready":
        out["line"] = None
        if decl.mode == DEFAULT_MODE:
            return out
        cl = read_cl(cl_path)
        numbers = READY_ITEMS
    else:
        out["merge"] = False
        if decl.mode != "入れる":
            out["stop"] = f"宣言の {KEY_MODE} が 入れる でない ({decl.mode})"
            return out
        cl = read_cl(cl_path)
        if cl.target != default:
            out["stop"] = f"CL の target ({cl.target}) が既定 branch ({default}) でない"
            return out
        if recorded_head is None:
            raise Fatal("auto-merge には --recorded-head (控えた head の SHA) が要る")
        if pending:
            out["stop"] = "投稿前のレビュー出力は使えないので人へ返す"
            return out
        error = _request_error(cl, read_marker(SKILL_MD), request, permissions, recorded_head, f"{remote}/{default}")
        if error:
            out["stop"] = error
            return out
        numbers = AUTO_MERGE_ITEMS
    if cl.labels is None:
        raise Fatal("CL の file に label の鍵が無い (command が出すコマンドで取り直す)")
    marker = read_marker(SKILL_MD)

    base = check(cl, remote, recorded_head, pending, marker, recorded_passes=False)
    items = {i["number"]: i for i in base["items"]}
    paths = _changed_paths(base["target"], base["head"])
    protected = _touched(paths, [DECLARATION_FILE, *decl.protected])
    items[7] = {"number": 7, "hit": bool(protected), "evidence": protected}
    external = _touched(paths, decl.external)
    items[8] = {"number": 8, "hit": bool(external), "evidence": external}
    if purpose == "auto-merge":
        evidence, out["stop_and_notify"], record = recheck.assess(decl, cl, base["target"], base["head"], paths)
        items[9] = {"number": 9, "hit": bool(evidence), "evidence": evidence}
    labelled = human_label in cl.labels
    items[10] = {"number": 10, "hit": labelled, "evidence": [f"label {human_label}"] if labelled else []}

    chosen = [items[n] for n in numbers if n in items]
    hits = [ITEM_NAMES[i["number"]] for i in chosen if i["hit"]]
    out.update({k: v for k, v in base.items() if k != "items"})
    out["items"] = chosen
    out["hits"] = hits
    out["verdict"] = RETURN if hits else "pass"
    if purpose == "ready":
        out["line"] = VERDICT_PREFIX + (RETURN + " — " + "・".join(hits) if hits else "pass")
    elif not hits:
        if recheck.record_id is None:
            out["record"] = record
        else:
            out["merge"] = True
    return out


# --- CLI ------------------------------------------------------------------------


def fetch_command(tracker: str, number: str, repo: str, output: str) -> str:
    args = [tracker, "pr" if tracker == "gh" else "mr", "view", number, "-R", repo]
    if tracker == "gh":
        args += ["--json", "isDraft,headRefOid,baseRefName,body,comments,labels,number,author"]
    else:
        args += ["--comments", "--output", "json"]
    return f"{shlex.join(args)} > {shlex.quote(output)}"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # 呼び出し元は stderr の 1 行目を読むので、usage は出さず原因だけを出す
        print(message, file=sys.stderr)
        sys.exit(2)


def main(argv: list[str]) -> int:
    ap = _Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("command")
    c.add_argument("--tracker", required=True, choices=("gh", "glab"))
    c.add_argument("--number", required=True)
    c.add_argument("--repo", required=True)
    c.add_argument("--output", required=True, help="取得コマンドの標準出力を保存する file")
    k = sub.add_parser("check")
    k.add_argument("--cl", required=True, help="取得コマンドの出力をそのまま保存した file")
    k.add_argument("--remote", required=True)
    k.add_argument("--recorded-head", help="控えた head の SHA。渡したときだけ項目 6 を判定する")
    k.add_argument("--pending-output", action="append", default=[],
                   help="これから投稿する保存したレビュー出力 (投稿の順)。auto-merge では停止する")
    k.add_argument("--request", nargs=2, metavar=("ID", "SHA"), help="auto-merge の依頼コメントの id と依頼時の SHA")
    k.add_argument("--permission", action="append", default=[], help="auto-merge の主体ごとの権限の JSON file")
    k.add_argument("--purpose", choices=("delegated", "ready", "auto-merge"), required=True)
    k.add_argument("--explicit-request", action="store_true",
                   help="delegated で、人がその CL の merge を言葉で頼んだ依頼 (記録に挙がった commit を項目 4 に当てない)")
    k.add_argument("--human-label", default=DEFAULT_HUMAN_LABEL, help="ready-for-human の役の label の綴り")
    k.add_argument("--recheck-exit", type=int, help="auto-merge で、宣言のコマンドで検査し直した exit code")
    k.add_argument("--evidence", help="auto-merge の検査し直しの証拠 (JSON file)")
    k.add_argument("--record-id", help="今回投稿した auto-merge の記録のコメント id")
    k.add_argument("--state", help="記録の投稿後に読み直した停止と監視の状態 (JSON file、--record-id が必要)")
    li = sub.add_parser("lint")
    li.add_argument("--cl", required=True, help="取得コマンドの出力をそのまま保存した file")
    li.add_argument("--remote", required=True)
    li.add_argument("--pending-output", action="append", default=[], help="これから投稿する保存したレビュー出力 (投稿の順)")
    li.add_argument("--human-label", default=DEFAULT_HUMAN_LABEL, help="ready-for-human の役の label の綴り")
    args = ap.parse_args(argv)
    if args.cmd == "command":
        print(fetch_command(args.tracker, args.number, args.repo, args.output))
        return 0
    try:
        if args.cmd == "lint":
            errors = lint(args.cl, args.remote, args.pending_output, args.human_label)
            print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
            return 1 if errors else 0
        result = evaluate(args.cl, args.remote, args.purpose, args.recorded_head, args.pending_output,
                          args.human_label, Recheck(args.recheck_exit, args.evidence, args.record_id, args.state),
                          args.explicit_request, request=args.request, permissions=args.permission)
    except Fatal as e:
        print(str(e), file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        reason = err.strip().splitlines()
        print(f"{' '.join(_shown(os.fsdecode(a)) for a in e.cmd)} が失敗 (exit {e.returncode}): {reason[0] if reason else '出力なし'}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
