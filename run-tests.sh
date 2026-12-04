#!/usr/bin/env bash
# rng-crush checks:
#   1. zero-capability audit of src/rng.crush
#   2. the test suite, with crush-test v0.1.1 resolved by crush-pkg
#   3. the committed parity table against tools/reference.py
#   4. crush-pkg check
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
CRUSH_RUN="${CRUSH_RUN:-crush-run}"
CRUSH_PKG="${CRUSH_PKG:-crush-pkg}"
MAX_STEPS="${MAX_STEPS:-50000000}"

for tool in "$CRUSH_RUN" "$CRUSH_PKG"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "FAIL: $tool is not on PATH (override with CRUSH_RUN / CRUSH_PKG)" >&2
        exit 1
    fi
done

echo "=== 1. zero-capability audit: src/rng.crush ==="
CAPS="$("$CRUSH_RUN" caps "$ROOT/src/rng.crush")"
echo "$CAPS"
if ! echo "$CAPS" | grep -q "needs no grants"; then
    echo "FAIL: rng.crush must require zero capabilities" >&2
    exit 1
fi

echo ""
echo "=== 2. tests (crush-pkg run, crush-test v0.1.1) ==="
(cd "$ROOT/tests" && "$CRUSH_PKG" run --max-steps "$MAX_STEPS")

echo ""
echo "=== 3. the committed parity table is current ==="
if command -v python3 >/dev/null 2>&1; then
    python3 "$ROOT/tools/reference.py" --check
else
    echo "SKIP: python3 is not on PATH"
fi

echo ""
echo "=== 4. crush-pkg check ==="
(cd "$ROOT" && "$CRUSH_PKG" check)
(cd "$ROOT/tests" && "$CRUSH_PKG" check)

echo ""
echo "RNG-CRUSH CHECKS PASSED."
