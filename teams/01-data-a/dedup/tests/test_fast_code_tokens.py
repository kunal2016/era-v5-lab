"""fast_code_tokens.code_shingles_fast (prototype): what it leaves out and keeps, and its line count, against
overlap_rules.code_shingles on the same text.

  python3 -B -m pytest teams/01-data-a/dedup/tests/test_fast_code_tokens.py -q
"""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("pygments")
pytest.importorskip("pandas")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fast_code_tokens import code_shingles_fast, family  # noqa: E402
from overlap_rules import CODE_LEXERS, code_shingles, gram_set  # noqa: E402

PY = '''"""Copyright 2024 Example. Licensed under MIT."""
import os  # a comment
def f(a, b=2):
    """not a licence"""
    s = "x # not a comment" + 'y'
    return a ** b >= 10 and s != "z"  # trailing
'''
C = '''// header
/* block
   comment */
#include <stdio.h>
int main(void) { const char *s = "a // b"; return x >= 10 ? 1 : 0; } // end
'''

RUST = """fn longest<'a, 'b>(x: &'a str, y: &'b str) -> &'a str {
    let s = "line one
    // not a comment
    line three";
    let c = '\\n'; let q = '"';
    x
}
"""


def grams(text, pack, fn=code_shingles_fast):
    return gram_set(fn(text, pack)[0])


@pytest.mark.parametrize("pack,text", [("code-python", PY), ("code-cpp", C), ("code-js-ts", C), ("code-go", C),
                                       ("code-rust", RUST)])
def test_the_line_count_is_that_of_pygments(pack, text):
    assert code_shingles_fast(text, pack)[1] == code_shingles(text, pack)[1]


def test_comments_and_a_python_licence_docstring_are_left_out():
    assert grams(PY, "code-python") == grams(PY.replace("# a comment", "# other").replace("# trailing", ""), "code-python")
    assert grams(PY, "code-python") == grams(PY.replace("Copyright 2024 Example", "Copyright 1999 Other"), "code-python")
    assert grams(C, "code-cpp") == grams(C.replace("// header", "// changed").replace("// end", ""), "code-cpp")


def test_strings_preprocessor_lines_and_code_are_kept():
    assert grams(PY, "code-python") != grams(PY.replace("x # not a comment", "x"), "code-python")
    assert grams(PY, "code-python") != grams(PY.replace('"""not a licence"""', '"""other"""'), "code-python")
    assert grams(C, "code-cpp") != grams(C.replace("#include <stdio.h>", "#include <math.h>"), "code-cpp")
    assert grams(C, "code-cpp") != grams(C.replace(">= 10", "> 10"), "code-cpp")


def test_a_rust_lifetime_is_not_a_string_and_a_string_may_run_over_lines():
    assert grams(RUST, "code-rust") != grams(RUST.replace("// not a comment", "// other"), "code-rust")   # inside a string
    assert grams(RUST, "code-rust") != grams(RUST.replace("(x: &'a str", "(x: &'c str"), "code-rust")


def test_a_raw_string_ends_at_its_own_delimiter_so_a_comment_after_it_is_still_a_comment():
    rust = 'fn f() {\n    let p = r"C:\\dir\\";\n    let g = "src/*.rs";\n    /* gone */\n    let y = 2;\n}\n'
    assert code_shingles_fast(rust, "code-rust")[1] == code_shingles(rust, "code-rust")[1] == 5
    assert grams(rust, "code-rust") == grams(rust.replace("/* gone */", "/* other */"), "code-rust")


def test_strings_are_cut_as_pygments_cuts_them():
    from fast_code_tokens import _STRING_PARTS
    assert _STRING_PARTS["c"].findall('"line1\nline2 \\t end"') == ['"', "line1", "line2 ", "\\t", " end", '"']
    assert _STRING_PARTS["c"].findall('r#"a "q" b"#') == ['r#"', "a ", '"', "q", '"', " b", '"#']
    assert _STRING_PARTS["python"].findall('f"hi {name} %s"') == ['f"', "hi ", "{", "name", "}", " ", "%", "s", '"']


def test_every_configured_code_pack_has_a_family_and_short_text_gives_no_grams():
    assert {family(p) for p in CODE_LEXERS} <= {"python", "c"}
    assert code_shingles_fast("x = 1", "code-python") == (b"", 1)
