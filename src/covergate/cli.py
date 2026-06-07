"""CoverGate command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import POOL_BLOCKED, render_markdown, underwrite
from .models import DesignRequest, UnderwritingPolicy


def load_batch(path: Path) -> tuple[UnderwritingPolicy, list[DesignRequest]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return (
        UnderwritingPolicy.from_dict(data.get("policy", {})),
        [DesignRequest.from_dict(r) for r in data.get("requests", [])],
    )


def sample_batch() -> dict:
    return {
        "policy": {
            "max_insurable_risk": 0.8, "refer_risk": 0.5, "base_premium_rate": 0.01,
            "risk_loading_factor": 2.0, "target_loss_ratio": 0.7, "min_covered_designs": 2,
        },
        "requests": [
            {"design_id": "d-trusted", "name": "Established lab, known-safe variant", "requester_id": "lab-a",
             "requester_reputation": 0.9, "novelty_distance": 0.1, "concern_sequence_hits": 0,
             "submission_velocity": 0.1, "tool_provenance_verified": True, "exposure_value": 1_000_000.0},
            {"design_id": "d-normal", "name": "Routine assay redesign", "requester_id": "lab-b",
             "requester_reputation": 0.5, "novelty_distance": 0.3, "concern_sequence_hits": 1,
             "submission_velocity": 0.2, "tool_provenance_verified": True, "exposure_value": 800_000.0},
            {"design_id": "d-refer", "name": "Novel sequence, thin history", "requester_id": "lab-c",
             "requester_reputation": 0.2, "novelty_distance": 0.7, "concern_sequence_hits": 3,
             "submission_velocity": 0.6, "tool_provenance_verified": False, "exposure_value": 500_000.0},
            {"design_id": "d-declined", "name": "High-concern burst submission", "requester_id": "lab-d",
             "requester_reputation": 0.0, "novelty_distance": 0.95, "concern_sequence_hits": 5,
             "submission_velocity": 0.9, "tool_provenance_verified": False, "exposure_value": 400_000.0},
        ],
        "metadata": {"schema_version": "covergate.batch.v0.1"},
    }


def cmd_sample(args: argparse.Namespace) -> int:
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sample_batch(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    return 0


def cmd_underwrite(args: argparse.Namespace) -> int:
    policy, requests = load_batch(Path(args.input))
    result = underwrite(policy, requests)
    print(json.dumps(result.summary_dict(), ensure_ascii=False, indent=2))
    return 1 if result.posture.verdict == POOL_BLOCKED else 0


def cmd_report(args: argparse.Namespace) -> int:
    policy, requests = load_batch(Path(args.input))
    result = underwrite(policy, requests)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_markdown(result), encoding="utf-8")
    print(f"wrote {output}")
    return 1 if result.posture.verdict == POOL_BLOCKED else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="covergate")
    sub = parser.add_subparsers(dest="command", required=True)

    sample = sub.add_parser("sample", help="write a sample request batch + policy JSON")
    sample.add_argument("--output", required=True)
    sample.set_defaults(func=cmd_sample)

    u = sub.add_parser("underwrite", help="score/price/gate/pool the batch and print posture (JSON)")
    u.add_argument("--input", required=True)
    u.set_defaults(func=cmd_underwrite)

    report = sub.add_parser("report", help="write a markdown underwriting report")
    report.add_argument("--input", required=True)
    report.add_argument("--output", required=True)
    report.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - concise CLI failure.
        print(f"covergate error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
