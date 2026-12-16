# 原則の申告

判断に当てた原則を成果物に申告し、申告した原則の leaf をこの session で読んだかを確かめる手順。本書を Read させた手順が、この session の id を渡す。渡された id が、変数の literal のまま (`$` で始まる) なら、本書を Read させた playbook を開いた側が渡した id と読み替え、渡されていなければ空として扱う。本書の `${CLAUDE_SKILL_DIR}` は、本書を置いた `references/` の親ディレクトリと読み替える。

## 申告

- 原則 leaf がどちらを選ぶかを変えた判断ごとに、`- <leaf の名前> — <その原則が変えた選択>` の 1 行を書く。選択は、原則が無ければ取っていた側と、取った側を 1 文で書く
- 読んだが判断を変えなかった原則は載せない。当たる判断が無ければ「なし」と書く
- 載せる先は最終返答の「原則の申告」の節。CL を出すか CL へ push するなら、CL の説明文の `## 原則の申告` の節にも同じ行を置く (既にあれば節を丸ごと今回の行で置き換える)。どちらへも、下の「確かめ」を先に走らせ、その結果の「確かめ:」を、最後の申告の行の直後に独立した 1 行で置く (「なし」なら確かめず、行も付けない)。CL を ready にするか CL へ push するのは、両方に書いたあと

## 確かめ

1. 申告の行を、最終返答にも CL の説明文にも書く前に、作業ツリーの外の file に書く。「なし」なら 2 以降を通さない
2. この context で `swat-skills:transcript-query` をまだ invoke していなければ Skill tool で invoke し、その本文の起動の形で named query `session-reads` を問う。条件 `session_id` に渡された session の id を、`--consumer` に `declared-principles` を渡す
3. `${CLAUDE_SKILL_DIR}/scripts/check-declared-principles.py --declared <1 の file> --reads <2 の成果物の path>` を走らせ、exit code で分ける
   - 0: 結果の行を「確かめ: 申告した原則はこの session で読んだ」とする
   - 1 で、stdout が `unread` と `unknown` を持つ JSON として読める: 出力の `unread` の leaf を Read し、その leaf が変えたとした判断を leaf に照らし直す。判断が変われば変更と申告を直す。`unknown` の名前は索引にある名前に直すか行を消す。直したら 1 から通し直す。変更を直したなら、直した変更を、本書を Read させた手順の検証とレビューの step に通し直す
   - それ以外 (exit 1 でも stdout が JSON として読めない・exit 2 で申告の行から名前を読めない・渡された id が `$` で始まるか空・named query が `stopped` で止まった・起動に失敗した): 止めずに、結果の行を「確かめ: 未確認 — <原因 1 行>」とする
