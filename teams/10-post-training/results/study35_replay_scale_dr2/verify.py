"""Recalculate the decision from aggregate data. Intervals are supplied, not regenerated."""

import hashlib
import json
import math
from pathlib import Path

REPORT = Path(__file__).with_name("summary.json")
SHA = "82f614c38cb974feb4650fa82d04ecce0f94e4f7736ce2d667107147114d85f1"


def check(ok, key):
    if not ok:
        raise ValueError(key)


def audit(data):
    rows = data["metrics"]
    base = rows["base"]
    check(len(rows) == 7 and len(data["comparisons"]) == 6, "coverage")
    passes = []
    gates = []
    for key, row in rows.items():
        check(
            row["dev_targets"] == 168892 and row["held_bytes"] == 3775551,
            "denominators",
        )
        check(abs(row["dev_sum"] / 168892 - row["dev"]) < 1e-9, "dev")
        check(abs(row["held_nats"] / 3775551 / math.log(2) - row["bpb"]) < 1e-9, "BPB")
        check(
            abs(row["probe_means"][0] - base["probe_means"][0] - row["bos"]) < 1e-9,
            "BOS",
        )
        check(
            len(row["slices"]) == 15
            and sum(x > 0.05 for x in row["slices"].values()) == row["breaches"],
            "slices",
        )
        check(row["closed"] + row["budget"] + row["eos"] == 32, "coverage")
        if key != "base":
            check(
                row["steps"] == 48
                and row["checksums"] == rows["plain_4242"]["checksums"],
                "training",
            )
    for seed in ("4242", "8888"):
        for a, b in (("mixed", "plain"), ("mixed", "scaled"), ("scaled", "plain")):
            x, y = rows[a + "_" + seed], rows[b + "_" + seed]
            check(x["chat_targets"] == y["chat_targets"], "exposure")
            report = data["comparisons"][f"{a}_{seed}-{b}"]
            diff = x["bpb"] - y["bpb"]
            gap = x["dev"] - y["dev"]
            check(
                abs(diff - report["bpb"]) < 1e-9 and abs(gap - report["dev"]) < 1e-9,
                "difference",
            )
            passed = diff <= -0.005 and report["ci"][1] < 0 and gap <= 0.015
            guard = x["closed"] >= y["closed"] - 2 and not x["breaches"]
            check(report["screen"] == passed and report["guard"] == guard, "decision")
            if a == "mixed":
                passes.append(passed)
                gates.append(guard)
    check(data["advance"] == all(passes) and data["guards"] == all(gates), "verdict")
    return all(passes), all(gates)


if __name__ == "__main__":
    raw = REPORT.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == SHA, "checksum")
    print("STUDY_35_AUDIT_PASS screen, guards =", audit(json.loads(raw)))
