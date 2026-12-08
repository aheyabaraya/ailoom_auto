#!/usr/bin/env python3
"""automation-name: one-line description.

Usage: python3 automation_name.py <input> --out <output>
"""
import argparse
import sys


def run(text: str) -> str:
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.input, encoding="utf-8") as f, open(a.out, "w", encoding="utf-8") as g:
        g.write(run(f.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
