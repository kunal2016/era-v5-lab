"""The compiled signer (dedup/sigkernel + sig_kernel.py, PROTOTYPE) gives byte for byte what the Python path gives.

  python3 -B -m pytest teams/01-data-a/dedup/tests/test_sig_kernel.py -q

Needs cargo to build the kernel (standard library only, no network), or DEDUP_SIGKERNEL naming a built binary;
skipped otherwise.
"""
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("pandas")
pytest.importorskip("pygments")
DEDUP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DEDUP))
import part_signature as ps  # noqa: E402
from jaccard_matrix import gram_hashes, shingles  # noqa: E402
from minhash_overlap import hash_params, signature  # noqa: E402


@pytest.fixture(scope="module")
def kernel(tmp_path_factory):
    given = os.environ.get("DEDUP_SIGKERNEL")
    if given:
        return given
    if not shutil.which("cargo"):
        pytest.skip("cargo is not installed and DEDUP_SIGKERNEL is not set")
    target = tmp_path_factory.mktemp("sigkernel-target")
    subprocess.run(["cargo", "build", "--release", "--offline", "--quiet"], cwd=DEDUP / "sigkernel", check=True,
                   env={**os.environ, "CARGO_TARGET_DIR": str(target)})
    return str(target / "release" / "sigkernel")


WORDS = ["alpha", "beta", "gamma", "delta", "12", "3.5", "नमस्ते", "भारत", "😀", "é", "ß", "中文", "the", "of", "2024"]


def text(rng, pack):
    if pack.startswith("code"):
        return "\n".join(f"def f{rng.randint(0, 9)}_{j}(a, b):\n    return a + b * {j}  # c" for j in range(rng.randint(0, 30)))
    return " ".join(rng.choice(WORDS) for _ in range(rng.choice([0, 1, 3, 4, 5, 6, 40, 400])))


def test_the_kernel_hashes_and_signs_exactly_as_python(kernel):
    from sig_kernel import SigKernel
    a, b = hash_params(128, 20261122)
    rng = random.Random(5)
    alphabet = WORDS + ["", "  ", "(", ")"]
    docs = []
    for _ in range(1500):
        key = " ".join(rng.choice(alphabet) for _ in range(rng.choice([0, 1, 4, 5, 6, 30, 300])))
        docs.append(("w", key.replace(" ", "  ") if rng.random() < 0.05 else key))
        docs.append(("c", [rng.choice(alphabet) for _ in range(rng.choice([0, 4, 5, 9, 200]))]))
    k = SigKernel(kernel, a, b, 5)
    try:
        out = k.run(docs)
    finally:
        k.close()
    for (kind, value), (n_words, grams, sig) in zip(docs, out):
        blob, words = shingles(value, 5) if kind == "w" else (gram_hashes(value, 5), 0)
        assert (grams, n_words) == (blob, words)
        assert np.array_equal(sig, signature(np.frombuffer(blob, dtype=np.uint64), a, b))


@pytest.mark.parametrize("pack,n", [("en-a", 1300), ("code-go", 300), ("code-python", 40), ("math-x", 7), ("en-a", 0)])
@pytest.mark.parametrize("settings", [{}, {"code_tokens": "fast"}])
def test_the_compiled_signer_writes_the_same_files(kernel, tmp_path, monkeypatch, pack, n, settings):
    rng = random.Random(9)
    docs = [(2 * r + 1, pack, f"id{r}", text(rng, pack), rng.choice(["", "http://u", None])) for r in range(n)]
    monkeypatch.setattr(ps, "KERNEL_BATCH", 64)                       # many batches, and a short last one
    files = {}
    for name, binary in (("python", ""), ("kernel", kernel)):
        signer = ps.PartSigner(settings, spool_dir=tmp_path / name / "spool", kernel=binary)
        assert (signer.kernel is not None) == bool(binary)
        for d in docs:
            signer.add(*d)
        files[name] = signer.write(tmp_path / name, f"train/{pack}/part-00000.parquet", "train", pack, "0" * 64)["files"]
    assert files["kernel"] == files["python"]
