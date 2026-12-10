"""A fast stand-in for overlap_rules.code_shingles (PROTOTYPE, Team 1 fork; not used by any stage).

overlap_rules.code_shingles lexes every code document with a Pygments lexer, a pure-Python regex state machine; on
sample parts it is three quarters of the signing time of a code pack (code-js-ts: 8 to 11x the clean stage). This
module gives the same kind of result with one compiled regular expression per language family:

  - comments are left out (line and block comments; Python's #), and so is a licence docstring at the start of a
    Python document (copyright, licence, SPDX), as code_shingles does; preprocessor lines are code, as there;
  - strings are kept and cut into tokens as Pygments cuts them: the opening and closing quotes, each escape, and the
    text between cut at line breaks (Python also at %, { and }); in the C-like family a string may run over lines, raw
    strings (Rust r"..", r#".."#, br".."; C++ R"d(..)d") end at their own delimiter, and a single quote opens only a
    character literal ('x', '\n'), so a Rust lifetime ('a) is an operator and a name;
  - identifiers and keywords, numbers, and operators (the common two- and three-character ones as one token, any other
    character alone) are tokens; whitespace is not;
  - the token 5-grams are hashed with jaccard_matrix.gram_hashes, as code_shingles does, and the line count is the
    number of nonblank lines after the comments are taken out.

The token boundaries differ from Pygments', so the 5-gram sets and the code Jaccard differ. Whether the code H2 rule
(code Jaccard >= 0.85, at least 20 lines) keeps the same pairs must be measured on real code before this is used:
code_tokens_eval.py does that on a cleaned sample.
"""
import re
from functools import lru_cache

from jaccard_matrix import gram_hashes
from overlap_rules import CODE_LEXERS

_IDENT = r"[^\W\d]\w*"
_NUMBER = r"0[xXbBoO][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[a-zA-Z]*|\.\d[\d_]*(?:[eE][+-]?\d+)?"
_OPS = (r"\.\.\.|>>>=|<<=|>>=|\*\*=|//=|===|!==|\?\?=|"
        r"==|!=|<=|>=|&&|\|\||<<|>>|->|=>|::|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|\*\*|//|:=|\?\?|\?\.|\.\.")
_DQ = r'"(?:\\[\s\S]|[^"\\\n])*"'                    # one line; a backslash may escape the line break
_SQ = r"'(?:\\[\s\S]|[^'\\\n])*'"
_DQ_MULTI = r'"(?:\\[\s\S]|[^"\\])*"'                  # Rust, Go, C++ and Java strings may run over lines
_CHAR = r"'(?:\\[^'\n]{1,10}|[^'\\\n])'"              # a character literal, so a Rust lifetime 'a is not a string

_FAMILIES = {
    "python": {
        "comment": r"#[^\n]*",
        "string": r"[rRbBuUfF]{0,2}(?:'''[\s\S]*?'''|\"\"\"[\s\S]*?\"\"\"|" + _DQ + "|" + _SQ + ")",
    },
    "c": {                                   # cpp, java, go, rust, typescript
        "comment": r"//[^\n]*|/\*[\s\S]*?\*/",
        # raw strings first: Rust r"..", r#".."#, br".." and C++ R"d(..)d" end at their own delimiter, not at \"
        "string": (r'b?r(?P<hashes>#*)"[\s\S]*?"(?P=hashes)|R"(?P<delim>[^()\\\s]{0,16})\([\s\S]*?\)(?P=delim)"|'
                   r"`(?:\\[\s\S]|[^`\\])*`|" + _DQ_MULTI + "|" + _CHAR),
    },
}
_FAMILY_OF = {"python": "python", "cpp": "c", "java": "c", "go": "c", "rust": "c", "typescript": "c"}
_LICENCE = re.compile(r"copyright|licen[cs]e|SPDX", re.I)
# A string literal's parts, cut as Pygments' string states cut them: the opening and closing quotes (with any prefix),
# each escape, and the text between, cut at line breaks (Python also at % and {).
_PY_QUOTE = r"(?:'''|\"\"\"|'|\")"
_STRING_PARTS = {
    "python": re.compile(r"^[rRbBuUfF]*" + _PY_QUOTE + "|" + _PY_QUOTE + r"$|\\[\s\S]|[%{}]|[^\\%{}\n'\"]+|['\"]"),
    "c": re.compile(r"^(?:b?r#*\"|R\"[^(]*\(|[`\"'])|(?:\)[^)\"]*\"|\"#*|[`\"'])$|\\[\s\S]|[^\\\n\"'`]+|[\"'`]"),
}


@lru_cache(maxsize=None)
def _pattern(family):
    f = _FAMILIES[family]
    return re.compile(f"(?P<comment>{f['comment']})|(?P<string>{f['string']})|"
                      f"(?P<tok>{_IDENT}|{_NUMBER}|{_OPS}|\\S)")


def family(pack):
    return _FAMILY_OF[CODE_LEXERS[pack]]


def code_shingles_fast(text, pack):
    """(token 5-gram hashes as joined 8-byte values, nonblank lines after comment removal), like code_shingles."""
    fam = family(pack)
    rx = _pattern(fam)
    tokens, pieces, last = [], [], 0
    for m in rx.finditer(text):
        kind, value = m.lastgroup, m.group()
        pieces.append(text[last:m.start()])                    # the whitespace between tokens, for the line count
        last = m.end()
        if kind == "comment" or (kind == "string" and fam == "python" and not tokens
                                 and value.lstrip("rRbBuUfF")[:3] in ("'''", '"""') and _LICENCE.search(value)):
            pieces.append("\n" * value.count("\n"))
            continue
        pieces.append(value)
        if kind == "string":
            tokens.extend(t for t in _STRING_PARTS[fam].findall(value) if t.strip())
        else:
            tokens.append(value)
    pieces.append(text[last:])
    lines = sum(bool(line.strip()) for line in "".join(pieces).splitlines())
    return gram_hashes(tokens, 5), lines
