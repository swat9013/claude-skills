"""Bash のコマンドと REPL のコードから、実行される `gh pr create` を読む。

shell も JavaScript も完全には再現しない。引用・comment・heredoc・コマンド置換を 1 回の走査で追い、
読み切れない形に作成の語が残るときは、宛先の分からない作成 (None) として返す。
"""

import re

SHELLS = {"bash", "sh", "zsh"}
RESERVED = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "time"}
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
HEREDOC_START = re.compile(r"""<<(-?)[ \t]*((?:\\.|'[^'\n]*'|"[^"\n]*"|[^\s;&|()<>'"\\])+)""")
WORDS = re.compile(r"\bgh\b[\s\S]*?\bpr\s+create\b")
# JavaScript の文字列の直前がこのどれかなら、その文字列は実行の API に渡っている
EXEC_CONTEXT = re.compile(r"""(?:\$\(?|\bBash\(\s*\{[^{}]*\bcommand["']?\s*:)$""")
JS_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}


def create_commands(script):
    """実行される `gh pr create` を、語の list で返す。"""
    commands = []
    try:
        _scan(script, 0, "", commands)
    except (ValueError, RecursionError):
        if WORDS.search(script):
            commands.append(None)
    return [argv for argv in commands if argv is None or _creates(argv)]


def _creates(argv):
    args = argv[1:]
    if args[:1] in (["-R"], ["--repo"]):
        args = args[2:]
    elif args[:1] and args[0].startswith(("-R=", "--repo=")):
        args = args[1:]
    return argv[0] == "gh" and args[:2] == ["pr", "create"]


def _scan(text, i, closer, commands):
    """i から closer (空なら末尾) までの単純コマンドを commands に足し、次の位置を返す。"""
    words, word, heredocs, depth, redirected = [], None, [], 0, False

    def end_word():
        nonlocal word, redirected
        if word is not None:
            if not redirected:
                words.append("".join(word))
            word, redirected = None, False

    def end_command():
        end_word()
        argv = words[:]
        words.clear()
        while argv and (argv[0] in RESERVED or ASSIGNMENT.match(argv[0])):
            del argv[0]
        if not argv:
            return
        commands.append(argv)
        script = _script_argument(argv)
        if script is not None:
            _scan(script, 0, "", commands)

    while i < len(text):
        c = text[i]
        if c == closer and not depth:
            end_command()
            return i + 1
        if text.startswith("\\\n", i):
            i += 2
        elif c == "#" and word is None:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif c in " \t":
            end_word()
            i += 1
        elif c == "\n":
            end_word()
            # heredoc の本文は、shell に渡せば script、区切り語が引用されていなければ置換だけが実行される
            shell = bool(words) and words[0].rsplit("/", 1)[-1] in SHELLS and _script_argument(words) is None
            end_command()
            i += 1
            for delimiter, quoted, tabs in heredocs:
                body, i = _heredoc_body(text, i, delimiter, tabs, closer)
                if shell:
                    _scan(body, 0, "", commands)
                elif not quoted:
                    _quoted(body, 0, [], commands, end="")
            heredocs.clear()
        elif text.startswith("<<<", i):
            end_word()
            redirected, i = True, i + 3
        elif (match := HEREDOC_START.match(text, i)) and not match[2].isdigit():  # 数字だけなら算術の shift
            end_word()
            delimiter = match[2]
            heredocs.append((re.sub(r"""\\(.)|['"]""", r"\1", delimiter), bool(re.search(r"""['"\\]""", delimiter)),
                             match[1] == "-"))
            i = match.end()
        elif c in "<>" or text.startswith("&>", i):
            if word is not None and "".join(word).isdigit():
                word = None
            end_word()
            redirected = True
            i += 1
            while i < len(text) and text[i] in "<>&|":
                i += 1
        elif c in ";&|()":
            end_command()
            depth += {"(": 1, ")": -1}.get(c, 0)
            i += 1
        else:
            if word is None:
                word = []
            if c == "\\":
                word.append(text[i + 1:i + 2])
                i += 2
            elif c == "'":
                end = text.index("'", i + 1)
                word.append(text[i + 1:end])
                i = end + 1
            elif text.startswith("$'", i):
                i = _string_end(text, i + 1, word)
            elif c == '"':
                i = _quoted(text, i + 1, word, commands)
            elif c == "`" or text.startswith("$(", i):
                i = _substitution(text, i, word, commands)
            else:
                word.append(c)
                i += 1
    if closer:
        raise ValueError("閉じていないコマンド置換")
    end_command()
    return i


def _script_argument(argv):
    """`bash -c`・`sh -c`・`eval` が実行する文字列。"""
    name = argv[0].rsplit("/", 1)[-1]
    if name == "eval":
        return " ".join(argv[1:])
    if name in SHELLS:
        for i, arg in enumerate(argv[1:-1], 1):
            if re.fullmatch(r"-[a-z]*c[a-z]*", arg):
                return argv[i + 1]
    return None


def _substitution(text, i, word, commands):
    word.append("$()")
    if text[i] == "$":
        return _scan(text, i + 2, ")", commands)
    inner = []
    end = _string_end(text, i, inner)
    _scan("".join(inner), 0, "", commands)
    return end


def _string_end(text, i, word):
    """i の引用符から同じ引用符までを、escape を解いて word に足す。"""
    quote, i = text[i], i + 1
    while i < len(text):
        if text[i] == quote:
            return i + 1
        if text[i] == "\\":
            i += 1
            word.append(JS_ESCAPES.get(text[i:i + 1], text[i:i + 1]))
        else:
            word.append(text[i])
        i += 1
    raise ValueError("閉じていない引用")


def _quoted(text, i, word, commands, end='"'):
    """二重引用符の中 (end が空なら heredoc の本文) を読む。実行されるのは置換の中だけ。"""
    while i < len(text):
        c = text[i]
        if c == end:
            return i + 1
        if c == "\\" and text[i + 1:i + 2] in ("$", "`", '"', "\\", "\n"):
            word.append(text[i + 1].strip("\n"))
            i += 2
        elif c == "`" or text.startswith("$(", i):
            i = _substitution(text, i, word, commands)
        else:
            word.append(c)
            i += 1
    if end:
        raise ValueError("閉じていない引用")
    return i


def _heredoc_body(text, i, delimiter, tabs, closer):
    """本文と、区切り語の次の位置。区切り語が無ければ末尾まで本文になる。"""
    lines = []
    while i < len(text):
        end = text.find("\n", i)
        end = len(text) if end < 0 else end
        line = text[i:end].lstrip("\t") if tabs else text[i:end]
        if line == delimiter:
            return "\n".join(lines), end + 1
        if closer == ")" and line.startswith(delimiter + ")"):
            return "\n".join(lines), text.index(")", i)
        lines.append(line)
        i = end + 1
    return "\n".join(lines), i


def repl_creates(code):
    """REPL のコードが、実行の API に渡す文字列で `gh pr create` を実行するか。"""
    literals, names = [], {}
    _js_strings(code, literals)
    executed = []
    for before, value in literals:
        if EXEC_CONTEXT.search(before):
            executed.append(value)
        elif assigned := re.search(r"\b(\w+)\s*=$", before):
            names[assigned[1]] = value
    for name, value in names.items():
        # `Bash({command})` の省略記法は、名前が command のときだけ
        argument = r"command(?=\s*[,}])" if name == "command" else rf"command\s*:\s*{name}\b"
        if re.search(rf"\$\(\s*{name}\b|\bBash\(\s*\{{[^{{}}]*\b{argument}", code):
            executed.append(value)
    return any(create_commands(value) for value in executed)


def _js_strings(code, literals):
    """comment を除き、文字列を (直前の code, 値) で集める。template の `${}` の中も同じように読む。"""
    i = 0
    while i < len(code):
        if code.startswith("//", i):
            end = code.find("\n", i)
            i = len(code) if end < 0 else end
        elif code.startswith("/*", i):
            end = code.find("*/", i + 2)
            i = len(code) if end < 0 else end + 2
        elif code[i] in "\"'`":
            quote, value, j = code[i], [], i + 1
            while j < len(code) and code[j] != quote and (quote == "`" or code[j] != "\n"):
                if code[j] == "\\":
                    value.append(JS_ESCAPES.get(code[j + 1:j + 2], code[j + 1:j + 2].strip("\n")))
                    j += 2
                elif quote == "`" and code.startswith("${", j):
                    depth, start = 1, j + 2
                    j = start
                    while j < len(code) and depth:
                        depth += {"{": 1, "}": -1}.get(code[j], 0)
                        j += 1
                    _js_strings(code[start:j - 1], literals)
                    value.append("$_")
                else:
                    value.append(code[j])
                    j += 1
            # 閉じない引用符は正規表現 literal などの 1 文字として読み飛ばす
            if code[j:j + 1] == quote:
                literals.append((code[max(0, i - 300):i].rstrip(), "".join(value)))
                i = j + 1
            else:
                i += 1
        else:
            i += 1
