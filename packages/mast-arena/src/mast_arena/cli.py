"""Read trial records from JSON and emit a deterministic comparison."""
import argparse
import json
import sys
from pathlib import Path
from . import Trial, compare

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.input.open(encoding="utf-8") as handle:
            rows = json.load(handle)
        if not isinstance(rows, list):
            raise ValueError("expected a list of trial objects")
        result = compare(Trial(**row) for row in rows)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print(f"invalid benchmark input: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
