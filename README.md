# rng

A seeded, portable pseudo-random number generator for Crush, with **zero
capabilities**. Same seed, same stream, on every host — which is what
`math.random` does not promise and what a replayable game or a simulation
needs.

```crush
import rng { stream, int, choice, shuffle }

fn main() {
    let r = stream(42)
    let roll = int(r, 1, 6)          // {"r": {...}, "value": 4}
    let r2 = roll.r
    let pick = choice(r2, ["rock", "paper", "scissors"])
    let r3 = pick.r
    let deck = shuffle(r3, ["AS", "KD", "7H", "2C"])
    print(roll.value)
    print(pick.value)
    print(deck.items)
}
```

The state is a plain map, `{"state": <0..2^32-1>}`, threaded through every
answer: the functions return `{"r": new_state, "value": ...}` (and `"items"`
for `shuffle`). Nothing is hidden in a closure and nothing is global.

## The generator

```
state = (state * 1664525 + 1013904223) mod 2^32
```

Numerical Recipes' 32-bit LCG. Every product stays below 2^53, so Crush's
checked integer arithmetic never trips, and the period is 2^32.

Why an LCG and not xorshift or PCG? Crush 0.13 has **no bitwise operators** —
`^`, `&`, `|`, `<<` are parse errors — so a generator built on xor and masks is
not expressible in the language today. A multiplicative congruential generator
is, and it is well understood.

The low bits of an LCG are weak, so range reduction never uses a raw modulo:
`int()` takes the **top sixteen bits** of a draw and rejects the short tail
that would wrap unevenly. Ranges wider than 65,536 use the whole draw with the
same rejection. There is no modulo bias.

It is for games and simulations. **It is not a cryptographic generator**: do
not use it for keys, tokens, passwords, or anything security-related.

## API

| function | answer |
| --- | --- |
| `stream(seed)` | a fresh stream (any integer seed; negatives wrap) |
| `next_u32(r)` | one draw, uniform over `0..2^32-1` |
| `int(r, lo, hi)` | a uniform integer, both ends included, no modulo bias |
| `float(r)` | a float in `[0, 1)` from the top sixteen bits |
| `chance(r, p)` | `true` with probability `p` |
| `choice(r, list)` | one element uniformly; `null` for an empty list |
| `shuffle(r, list)` | `{"r", "items"}`: Fisher-Yates on a copy |
| `weighted(r, items, weights)` | one item, in proportion to positive integer weights |
| `fork(r)` | `{"r", "fork"}`: an independent stream plus the parent's next state |
| `show(r)` | `"rng(<state>)"`, for logs and fixtures |

Degenerate ranges (`hi <= lo`, an empty list, zero total weight) answer the
obvious value and consume no state, so a caller can test them without
disturbing a replay.

`fork` advances the parent once and scrambles that draw with a different
multiplier (69069) for the child, so the two streams do not walk the same
orbit.

## Reproducing it elsewhere

`tools/reference.py` is the Python twin: the same LCG, the same top-sixteen-bit
rejection, the same fork scramble. It generates
`tests/data/parity_cases.crush`, a committed table of six seeds (including `0`,
`-5` and `2^32-1`) covering every function. `python3 tools/reference.py --check`
fails if the table is stale.

The suite also checks the distribution: a chi-square over `int(r, 0, 9)` and
over shuffle positions, with the threshold documented (df = 9 at p = 0.001,
27.88) and the sample sizes kept small enough that the whole suite runs under
the default one-million-step quota.

## What this is not

- Not a source of randomness: pass a seed from `time.now_ms` or `sys.args()` if
  you want a different game every run.
- Not cryptographic (see above).
- Ranges are integer and fit in 32 bits; there is no 64-bit draw.
- No jump-ahead: `fork` is a practical split, not a mathematically disjoint
  stream.

## Tests

```sh
./run-tests.sh
```

Capability audit, the 11-case suite with crush-test v0.1.1, the parity table
check, and `crush-pkg check` for the capsule and its tests.

MIT or Apache-2.0, at your option.
