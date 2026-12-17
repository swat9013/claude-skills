# 欠陥探しを委ねる別の提供元の coding agent の adapter

## Codex (OpenAI の codex CLI)

計測: OpenAI の model の reviewer は、Anthropic の model が書いた差分の bug を、Anthropic の model の reviewer よりよく拾う (Greptile が、提供元ごとに 500 本の PR を LLM で判定した 2026 年初めの計測)。model は自分が書きがちな bug を見落とす。この計測は提供元の組の傾向なので、host が Anthropic の model のときだけ委ねる。

- 使えるかの確かめ: 対象 repo の作業ツリーで `command -v codex >/dev/null && codex login status` が exit 0
- 範囲を渡せる条件: `reviewed:` の head SHA が HEAD と一致し、作業ツリーの `git status --porcelain` が空。依頼の本文が示す `git diff <base SHA>` は、HEAD までと未 commit の変更を見る。どちらかが外れる巡では範囲を渡せない
- base に対する差分のレビュー: 依頼の本文 (`prompts:` 行の `defect` の file。base の SHA と変更の見方と、あれば対象 repo のレビュー指示を示す) を stdin (`-`) で渡して、次を起動する。`--base` は依頼の本文と同時に受けられないので使わない。stdin は file の redirect で閉じる。閉じないと、入力を待って止まる。最後の message は `-o` の file に入る

  ```bash
  cd '<対象 repo の作業ツリーの絶対 path>' && codex exec review --ephemeral -o '<進行役の報告の dir>/coding-agent-review.md' - < '<`prompts:` 行の defect の file>'
  ```

- 出力の読み替え: `-o` の file には、指摘が `- [P<n>] <題> — <path>:<行>-<行>` の行と、続く説明の段落の形で入る。`[P<n>]` の優先度は区分に使わず写さない。指摘 1 件ごとに、題を Finding、説明の段落を impact scenario、path と行を Location に写す。Evidence には Location の hunk の該当行を写し、hunk の外なら file の該当行に差分の外である旨を添える。file が空か指摘なしの旨だけなら、指摘なしの報告として受ける。文があるのに指摘の行の形が 1 つも無ければ、出力の形を読めない失敗として扱う
- 使わない入口: plugin の `/codex:review` と `/codex:adversarial-review` は model から起動できない
