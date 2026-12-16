# The medicine replacement test checks the swap byte for byte (15 Dec)

`tests/audit/test_medicine_replacement_check.py::test_the_real_report_and_the_real_sheet` swaps the two code-go medicines
(`DA-A6-004` for `DA-A6-001`, `DA-E4-011` for `DA-E4-005`) into `spec_v1_1/sheets/specv1_1.md` with
`audit/medicine_replacement_check.py`. It then asserted that the diff of the sheet has exactly 3 hunks ("all inside the two
cards"). On main it fails with `assert 2 == 3`.

## Why it fails

The count of hunks depends on how far apart the changes inside a card are, not on whether they stay inside the cards.

| Commit | Sheet sha256 | Changed lines of the swap (old sheet) | Hunks | Test |
|---|---|---|---|---|
| `57557cc6`, the test's own commit (22 Nov, on #845's branch) | `fa5df1ce` | 884, 908 (card 1); 1940, 1946 (card 2) | 3 | 8 passed |
| `cbbd2664`, #845 merged (27 Nov) | `8b5835ef` | 921, 923 (card 1); 1981, 1987 (card 2) | 2 | `assert 2 == 3` |
| `e4eb028a`, main today | `0c70fd57` | 921, 923 (card 1); 1981, 1987 (card 2) | 2 | `assert 2 == 3` |

#767 (merged 24 Nov, into #845's branch on 25 Nov) put `DA-A6-004`'s code into the `DA-A6-001` card of the sheet. The swap
now only adds two comments to that card (three lines), two lines apart, so they fall in one hunk. Every changed line is still
inside the two cards (lines 906 to 960 and 1954 to 2020 on main), and both cards change. The checker, the code-go report and
the test file are the same on all three commits.

The count also passes a broken swap: with main's test, a changed heading outside the cards and an added newline at the end of
the sheet both pass, because each adds the third hunk it counts (`breaks.txt`).

## The fix (this test file only)

The hunk count is replaced by two checks, each with a message that says what went wrong:

- the sheet with the code of the two cards cut out is the same before and after the swap, byte for byte;
- each of the two cards holds the report's code, with the replaced rule's ID and STATUS and without the `REPLACES` line (a
  failure names the card). A check that the card only changed would pass a swap that adds a line to the report's code, and would
  fail once the sheet already holds a medicine in full.

`import re` is dropped (it was used only by the count). The sheet and the checker are not changed. A separate commit
(`31706fd6`) updates the text of the code-go report: `DA-A6-004` is marked as adopted through #767. Its code blocks, which
the tests read, are unchanged.

## Evidence

| File | What |
|---|---|
| `history.txt` | main's test and this branch's, on the files of `57557cc6`, `cbbd2664` and `e4eb028a` |
| `breaks.py`, `breaks.txt` | six deliberate breaks of the swap, each in a temporary copy, plus the unbroken copy; a break counts as caught only when pytest exits 1. This branch's test gives 7 of 7 as expected (checkout and export); the test as first proposed here (`32968cf0`) 6 of 7, as it passes a line added to the report's code. Main's test gives 4 of 7, but it fails the unbroken copy too, so its failures show nothing; it passes two breaks |
| `tests.txt` | `teams/01-data-a/tests/audit` and the medicine test alone (verbose): the fix in a checkout, then main and the fix in an export |
| `grep_audit.txt` | the speed rule's static grep on the changed file |

## Speed and tests

One laptop, CPU. Tests only; no pipeline code changes. Each run with an empty bytecode cache (a new `PYTHONPYCACHEPREFIX`
folder), its output saved to the logs here. Main and the fix are compared on an export of main `e4eb028a`, the fix being this
branch's test file and code-go report; the fix is also run in a checkout of this branch.

| Run | main (export) | with the fix (export) | with the fix (checkout) |
|---|---|---|---|
| `python3 -m pytest teams/01-data-a/tests/audit -q -rfE --tb=line -p no:cacheprovider` | 2 failed, 287 passed in 31.61 s | 1 failed, 288 passed in 26.50 s | 289 passed in 26.64 s |
| the medicine test alone | 1 failed, 7 passed in 0.52 s | 8 passed in 0.41 s | 8 passed in 3.33 s |
| `python3 teams/01-data-a/jobs/logs/2026-12-15-medicine-test-fix/breaks.py` | 4 of 7 as expected, exit 1, 9.21 s | 7 of 7 as expected, exit 0, 12.07 s | 7 of 7 as expected, exit 0, 9.66 s |

The differences in time are run-to-run noise. The checkout's medicine test alone took 3.33 s, but its user CPU time (1.22 s)
is the export's (1.17 s); the rest is system time (2.64 s). The change adds no measurable time.

The export's other failure, `test_check_shard.py::test_a_real_rollover_run_passes`, is the same on main and with the fix: its
manifest check reports `created_by is a full git commit hash` and `no empty or placeholder values`, as the export has no `.git`.
It passes in the checkout.

No Python loop over rows, documents or tokens: the new loops run over the report's two cards and over the sheet before and after
the swap, inside the test. No GPU code, so there is no CUDA sync check.
