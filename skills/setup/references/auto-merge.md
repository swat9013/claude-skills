# auto-merge の節

対象 repo の `docs/agents/issue-tracker.md` に置く「auto-merge」節の正本。merge する側は、この節が auto-merge を入れているときだけ、条件を満たした CL を人がその都度頼まなくても merge する。節が無い repo では auto-merge せず、merge するのは人が頼んだ CL だけになる。

雛形の箇条は 2 種に分かれる。太字の見出し語 (**auto-merge を入れるか**・**保護 path に足す path**・**repo の外へ出る変更の path**・**検査し直すコマンド**) で始まる 4 つは、見出し語を plugin が固定し、見出し語の下の値を repo が決める。merge する側は見出し語で値を引くので、見出し語は読む鍵と再実行の照合の鍵を兼ねる。残りの 1 つは促しの箇条で、文面を plugin が固定する。plugin が固定する保護 path (`CLAUDE.md`・`.claude/`・`docs/agents/` など) は宣言が足すだけで外せないので、外す箇条は置かない。

## 雛形

文書の末尾に、次の節を置く。見出し語の下の値は、雛形の既定の値 (`入れない` と、空の 3 つ) を手順で得た答えで置き換える。

```markdown
## auto-merge

agent が出した CL を、人がその都度頼まなくても merge するかを宣言する。

- **auto-merge を入れるか**: 入れない
- **保護 path に足す path**:
- **repo の外へ出る変更の path**:
- **検査し直すコマンド**:
- `検査し直すコマンド` が読む path (検査の定義・git hook・CI の定義) を `保護 path に足す path` に挙げる。挙げないと、CL が検査そのものを緩めて auto-merge されうる
```

- `auto-merge を入れるか` の値は `入れる` か `入れない`
- `repo の外へ出る変更の path` は、merge すると repo の外へ配布・公開・反映される成果物の定義の path (公開する package の定義・deploy の設定など)
- path は repo root 相対で、見出し語の箇条の下に子の箇条で 1 つずつ並べる。ディレクトリは末尾を `/` にする
- `検査し直すコマンド` は、merge の前に CL の tree を検査し直すコマンドを code span で書く。CL の head の checkout の絶対 path を `<root>`、head の SHA を `<head>` と書く。merge する側はこの 2 語を置き換え、既定 branch の checkout を cwd にして実行する (例: `scripts/check.sh --root <root> --head <head>`)

## 保護 path の候補の探し方

対象 repo に実在するものだけを候補にする。

- git hook の置き場: SKILL.md 手順 7-1 の表で検出する hook manager の設定 (`core.hooksPath` が指すディレクトリ・`.pre-commit-config.yaml`・lefthook の設定・`.husky/`)
- CI の定義: `.github/workflows/`・`.gitlab-ci.yml`・`.circleci/`・`azure-pipelines.yml`・`bitbucket-pipelines.yml`・`Jenkinsfile`

検査の定義 (`検査し直すコマンド` が呼ぶ script・設定) は候補に入れない。置き場は repo ごとに違い、path の規約で探すと当たらない path を候補に出すので、利用者に尋ねる。

## 突き合わせ (節が既にあるとき)

節は、見出しの語が `auto-merge` の見出し (大文字小文字と見出しの階層を問わない) で探す。照らすのは、節の見出しと、4 つの見出し語の箇条の有無と、促しの箇条の文面だけにする。節は見出しから次の同レベル以上の見出しの直前まで。空行は照合せず、折り返しは連結して比べる。

- 見出しが `## auto-merge` と違う: 揃える提案を、現状 / 提案 / なぜ違うか の 3 点で示す。merge する側は見出しで節を探す
- 見出し語の箇条が欠けている: 雛形のその箇条 (既定の値つき) を足すことを変更提案として示す
- 促しの箇条が欠けているか文面が違う: 雛形の文面へ揃える提案を示す

見出し語の下の値は照らさない — 照らすと、repo が決めた値を雛形の既定の値へ戻す提案を毎回出す。節の冒頭の段落と、雛形に無い箇条・段落 (repo が足した補足) も差分に数えない。断られた差分は書き換えず、再実行のたびに同じ提案として示す。
