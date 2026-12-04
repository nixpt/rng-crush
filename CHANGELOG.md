# Changelog

## [0.1.0] — 2026-12-03

First release: a seeded, portable PRNG with threaded state, zero capabilities.

- 32-bit LCG (Numerical Recipes constants, period 2^32), chosen because Crush
  has no bitwise operators for an xorshift/PCG implementation.
- Range reduction from the top sixteen bits with rejection sampling: no modulo
  bias for any bound up to 65,536, and the full draw with the same rejection
  above that.
- `stream`, `next_u32`, `int`, `float`, `chance`, `choice`, `shuffle`,
  `weighted`, `fork`, `show`. State threads through as `{"state": n}`.
- Degenerate ranges consume no state, so replays stay aligned.
- Python twin (`tools/reference.py`) generates a committed parity table for six
  seeds covering every function; the suite replays it.
- Distribution tests: chi-square over ten int buckets and over shuffle
  positions, with documented thresholds; the whole suite runs under the default
  step quota.
