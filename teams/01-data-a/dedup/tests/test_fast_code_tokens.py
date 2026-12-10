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


LITERALS = {
    "code-python": ['"hi {name} %s and %(k)d\\x0b end"', "'it\\'s'", "'c'", "b'\\x00\\x01ab'"],
    "code-cpp": ['"line \\t tab \\x41 hex"', "'c'", "'\\n'", '"plain"'],
    "code-java": ['"plain text"', '"a \\t b \\x41 c"', "'c'"],
    "code-go": ['"plain text"', '"a \\t b"', "`raw ${x}`", "'c'"],
    "code-rust": ['"plain text"', '"a \\t b \\x41 c"', '"multi\nline"', "'c'", 'r"raw\\d"', 'r#"a "q" b"#'],
    "code-js-ts": ['"plain text"', "'single'", "`tpl ${x} end`", "`two ${a} and ${b}`"],
}


@pytest.mark.parametrize("pack,literal", [(p, lit) for p, lits in LITERALS.items() for lit in lits])
def test_strings_are_cut_as_pygments_cuts_them(pack, literal):
    from pygments import lex
    from fast_code_tokens import language, string_tokens
    from overlap_rules import lexer
    pyg = [v for _, v in lex(f"x = {literal};\n", lexer(pack)) if v.strip()][2:-1]
    assert string_tokens(language(pack), literal) == pyg


def test_a_python_docstring_is_one_token_and_rust_doc_comments_are_code():
    doc = 'def f():\n    """Return the thing.\n\n    More text.\n    """\n    return 1\n'
    assert code_shingles_fast(doc, "code-python")[0] != code_shingles_fast(doc.replace("More", "Other"), "code-python")[0]
    rust = "//! Crate docs\n/// Item docs\n//// not doc\n/** block\n doc */\n/* plain */\nfn main() {}\n"
    assert code_shingles_fast(rust, "code-rust")[1] == code_shingles(rust, "code-rust")[1] == 5
    assert grams(rust, "code-rust") != grams(rust.replace("Item docs", "Other docs"), "code-rust")
    assert grams(rust, "code-rust") == grams(rust.replace("not doc", "other"), "code-rust")


def test_every_configured_code_pack_has_a_family_and_short_text_gives_no_grams():
    assert {family(p) for p in CODE_LEXERS} <= {"python", "cpp", "java", "go", "rust", "typescript"}
    assert code_shingles_fast("x = 1", "code-python") == (b"", 1)


def test_the_signer_uses_the_fast_tokeniser_only_when_asked_and_records_it(tmp_path):
    import part_signature as ps
    assert ps.check_settings({}) == ps.check_settings({"code_tokens": "pygments"}) == ps.DEFAULT_SETTINGS
    assert ps.check_settings({"code_tokens": "fast"})["code_tokens"] == "fast"
    with pytest.raises(ValueError):
        ps.check_settings({"code_tokens": "other"})
    code = "\n".join(f"def f{i}(a):\n    return a + {i}  # c" for i in range(15))
    recs = {}
    for name, settings in (("pyg", {}), ("fast", {"code_tokens": "fast"})):
        s = ps.PartSigner(settings, spool_dir=tmp_path / name / "spool")
        s.add(0, "code-python", "d0", code)
        recs[name] = s.write(tmp_path / name, "train/code-python/part-00000.parquet", "train", "code-python", "0" * 64)
    assert "code_tokens" not in recs["pyg"]["settings"] and recs["fast"]["settings"]["code_tokens"] == "fast"
    assert recs["pyg"]["files"][".sig.npy"] == recs["fast"]["files"][".sig.npy"]      # word signatures are the same
    assert ps.PartSigner({"code_tokens": "fast"}, spool_dir=tmp_path / "x").code_shingles is code_shingles_fast
    assert ps.PartSigner({}, spool_dir=tmp_path / "y").code_shingles is code_shingles
