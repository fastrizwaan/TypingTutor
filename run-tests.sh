#!/bin/sh
# Runs every test, a few at a time in separate processes. Prints a line for each.
cd "$(dirname "$0")/tests" || exit 1
python3 - <<'P' | xargs -P 4 -I{} sh -c 'if out=$(python3 -W ignore -m unittest {} 2>&1); then echo "ok   {} $(echo "$out" | grep -o "in [0-9.]*s")"; echo "$out" | grep "whole course"; else echo "FAIL {}"; echo "$out"; exit 1; fi; true'
import unittest
def names(s):
    for t in s:
        yield from names(t) if isinstance(t, unittest.TestSuite) else [t.id()]
print("\n".join(names(unittest.defaultTestLoader.discover("."))))
P
