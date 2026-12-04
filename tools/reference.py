#!/usr/bin/env python3
"""Reference implementation of rng-crush, and the generator for its parity table.

    python3 tools/reference.py --write    # regenerate tests/data/parity_cases.crush
    python3 tools/reference.py --check    # fail if the committed table is stale
    python3 tools/reference.py --json     # print the table

The generator is Numerical Recipes' 32-bit LCG, `state = state * 1664525 +
1013904223 mod 2^32`. Range reduction uses the top sixteen bits and rejection
sampling, exactly as src/rng.crush does, so the sequences match draw for draw.
"""

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "parity_cases.crush"

MOD = 4294967296
HALF = 65536
SEEDS = [1, 7, 42, 4294967295, 0, -5]


def step(state):
    return (state * 1664525 + 1013904223) % MOD


def new(seed):
    return {"state": seed % MOD}


def next_u32(r):
    state = step(r["state"])
    return {"r": {"state": state}, "value": state}


def integer(r, lo, hi):
    bound = hi - lo + 1
    if bound <= 1:
        return {"r": r, "value": lo}
    if bound <= HALF:
        limit = HALF - (HALF % bound)
        state = r["state"]
        while True:
            state = step(state)
            top = state // HALF
            if top < limit:
                return {"r": {"state": state}, "value": lo + (top % bound)}
    limit = MOD - (MOD % bound)
    state = r["state"]
    while True:
        state = step(state)
        if state < limit:
            return {"r": {"state": state}, "value": lo + (state % bound)}


def real(r):
    draw = next_u32(r)
    return {"r": draw["r"], "value": (draw["value"] // HALF) / HALF}


def chance(r, p):
    draw = real(r)
    return {"r": draw["r"], "value": draw["value"] < p}


def choice(r, items):
    if not items:
        return {"r": r, "value": None}
    draw = integer(r, 0, len(items) - 1)
    return {"r": draw["r"], "value": items[draw["value"]]}


def shuffle(r, items):
    out = list(items)
    state = r
    i = len(out) - 1
    while i > 0:
        draw = integer(state, 0, i)
        state = draw["r"]
        out[i], out[draw["value"]] = out[draw["value"]], out[i]
        i -= 1
    return {"r": state, "items": out}


def weighted(r, items, weights):
    total = sum(w for w in weights if w > 0)
    if total <= 0 or not items:
        return {"r": r, "value": None}
    draw = integer(r, 0, total - 1)
    target = draw["value"]
    seen = 0
    for i, item in enumerate(items):
        weight = weights[i] if i < len(weights) else 0
        if weight > 0:
            if target < seen + weight:
                return {"r": draw["r"], "value": item}
            seen += weight
    return {"r": draw["r"], "value": items[0]}


def fork(r):
    first = next_u32(r)
    child = (first["value"] * 69069 + 1) % MOD
    return {"r": first["r"], "fork": {"state": child}}


# --- the table -------------------------------------------------------------


def repeat(seed, count, fn):
    """`count` values from a fresh stream at `seed`; fn(r) -> (r, value)."""
    r = new(seed)
    out = []
    for _ in range(count):
        r, value = fn(r)
        out.append(value)
    return r, out


def pair(got):
    return got["r"], got["value"]


def row(seed):
    r, draws = repeat(seed, 5, pair_fn(next_u32))
    _, dice = repeat(seed, 6, lambda x: pair(integer(x, 1, 6)))
    _, digits = repeat(seed, 6, lambda x: pair(integer(x, 0, 9)))
    _, chances = repeat(seed, 6, lambda x: pair(chance(x, 0.5)))
    _, choices = repeat(seed, 3, lambda x: pair(choice(x, ["n", "e", "s", "w"])))
    _, picks = repeat(seed, 6, lambda x: pair(weighted(x, ["a", "b", "c"], [1, 3, 6])))

    floats = []
    rf = new(seed)
    for _ in range(3):
        rf, value = pair(real(rf))
        floats.append(math.floor(value * 1000))

    shuffled = shuffle(new(seed), list(range(1, 9)))["items"]
    big = integer(new(seed), 0, 1000000000)["value"]

    forked = fork(new(seed))
    after_fork = next_u32(forked["fork"])["value"]

    return {
        "seed": seed,
        "draws": draws,
        "dice": dice,
        "digits": digits,
        "chance": chances,
        "choices": choices,
        "weighted": picks,
        "floats_milli": floats,
        "shuffle": shuffled,
        "wide": big,
        "fork": forked["fork"]["state"],
        "fork_draw": after_fork,
        "after": r["state"],
    }


def pair_fn(fn):
    def run(r):
        return pair(fn(r))
    return run


def crush_literal(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, list):
        return "[" + ", ".join(crush_literal(v) for v in value) + "]"
    return "{" + ", ".join(crush_literal(k) + ": " + crush_literal(value[k]) for k in value) + "}"


def emit():
    rows = [row(seed) for seed in SEEDS]
    out = [
        "// Generated by tools/reference.py — do not edit by hand.",
        "//",
        "// The Python twin of the capsule (same LCG, same rejection sampling)",
        "// produced this table; tests/test_rng.crush replays it against",
        "// src/rng.crush. Regenerate with  python3 tools/reference.py --write",
        "//",
        "// Every list in a row starts from a fresh stream at that row's seed.",
        "",
        "pub fn count() {",
        "    return " + str(len(rows)),
        "}",
        "",
        "pub fn cases() {",
        "    let rows = []",
    ]
    for r in rows:
        out.append("    rows.push(" + crush_literal(r) + ")")
    out += ["    return rows", "}"]
    return "\n".join(out) + "\n"


def check():
    fresh = emit()
    committed = DATA.read_text() if DATA.exists() else ""
    if committed.strip() != fresh.strip():
        print("MISMATCH: tests/data/parity_cases.crush is stale; run --write", file=sys.stderr)
        return 1
    print("parity_cases.crush is up to date (%d rows)" % len(SEEDS))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.write:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(emit())
        print("wrote", DATA.relative_to(ROOT))
        return 0
    if args.json:
        print(json.dumps([row(seed) for seed in SEEDS]))
        return 0
    return check()


if __name__ == "__main__":
    sys.exit(main())
