"""Read trial records from JSON and emit a deterministic comparison."""
import argparse
import json
import sys
from pathlib import Path
from . import Trial, compare, verify_evidence

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--evidence-dir", type=Path, help="trusted local directory of SHA256-named artifacts")
    parser.add_argument("--plan", type=Path, help="JSON object with agents and cases arrays")
    args = parser.parse_args(argv)
    try:
        with args.input.open(encoding="utf-8") as handle:
            rows = json.load(handle)
        if not isinstance(rows, list):
            raise ValueError("expected a list of trial objects")
        trials = [Trial(**row) for row in rows]
        plan = {}
        if args.plan is not None:
            with args.plan.open(encoding="utf-8") as handle:
                plan = json.load(handle)
            if not isinstance(plan, dict) or set(plan) != {"agents", "cases"}:
                raise ValueError("plan must contain exactly agents and cases")
            if not isinstance(plan["agents"], list) or not isinstance(plan["cases"], list):
                raise ValueError("plan agents and cases must be arrays")
        if args.evidence_dir is not None:
            verify_evidence(trials, args.evidence_dir)
        result = compare(trials, expected_agents=plan.get("agents"), expected_cases=plan.get("cases"))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print(f"invalid benchmark input: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
