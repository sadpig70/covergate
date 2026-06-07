"""CoverGate data models.

If you cannot forbid a design, price it and pool it. CoverGate scores each synthesis
request like a card-network transaction, prices a liability-cover premium, decides
cover / refer / decline, gates synthesis on cover, and pools premiums against expected
loss. Everything is computed deterministically so any underwriting decision is
reproducible and auditable (the regulated-buyer audit surface, DESIGN R2).

The contract between the bio-design domain and the one engine is ``DesignRequest`` — a
set of payments-fraud-style risk features plus an exposure. A second vertical (chemical,
code generation) is a new feature adapter, never a change to the engine (DESIGN R1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Decisions and verdicts.
COVERED = "covered"
REFERRED = "referred"
DECLINED = "declined"

INSURABLE = "insurable"
STRAINED = "strained"
POOL_BLOCKED = "blocked"

# Published scoring weights (payments-fraud transplant, L11).
W_NOVELTY = 0.35
W_VELOCITY = 0.20
W_CONCERN = 0.35
W_REPUTATION = 0.30
PROVENANCE_PENALTY = 0.15
CONCERN_SEQ_CAP = 5


def clamp01(x: float) -> float:
    """Clamp a value into the unit interval [0, 1]."""
    if x < 0.0:
        return 0.0
    if x > 1.0:
        return 1.0
    return x


@dataclass(frozen=True)
class DesignRequest:
    """One bio-design synthesis request, as payments-fraud-style risk features."""

    design_id: str
    name: str
    requester_id: str
    requester_reputation: float    # [0,1] trusted history lowers risk
    novelty_distance: float        # [0,1] distance from known-safe library (higher = riskier)
    concern_sequence_hits: int     # >=0 matches to sequences-of-concern
    submission_velocity: float     # [0,1] submission rate vs baseline (card-style velocity)
    tool_provenance_verified: bool  # unverified tool adds risk
    exposure_value: float          # $ potential liability if misuse realizes
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesignRequest":
        return cls(
            design_id=str(data["design_id"]),
            name=str(data.get("name", "")),
            requester_id=str(data.get("requester_id", "")),
            requester_reputation=float(data.get("requester_reputation", 0.0)),
            novelty_distance=float(data.get("novelty_distance", 0.0)),
            concern_sequence_hits=int(data.get("concern_sequence_hits", 0)),
            submission_velocity=float(data.get("submission_velocity", 0.0)),
            tool_provenance_verified=bool(data.get("tool_provenance_verified", False)),
            exposure_value=float(data.get("exposure_value", 0.0)),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass(frozen=True)
class UnderwritingPolicy:
    max_insurable_risk: float = 0.8     # above -> declined at any price (R4)
    refer_risk: float = 0.5             # [refer, max] -> referred to manual review
    base_premium_rate: float = 0.01     # premium floor as a fraction of exposure
    risk_loading_factor: float = 2.0    # premium rises with risk (R4)
    target_loss_ratio: float = 0.7      # pool healthy iff loss_ratio <= this
    min_covered_designs: int = 2        # pool needs a book to be solvent

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "UnderwritingPolicy":
        return cls(
            max_insurable_risk=float(data.get("max_insurable_risk", 0.8)),
            refer_risk=float(data.get("refer_risk", 0.5)),
            base_premium_rate=float(data.get("base_premium_rate", 0.01)),
            risk_loading_factor=float(data.get("risk_loading_factor", 2.0)),
            target_loss_ratio=float(data.get("target_loss_ratio", 0.7)),
            min_covered_designs=int(data.get("min_covered_designs", 2)),
        )


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    design_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "severity": self.severity, "message": self.message, "design_id": self.design_id}


@dataclass(frozen=True)
class CoverFinding:
    """The underwriting outcome for one request."""

    design_id: str
    risk_score: float
    premium: float
    expected_loss: float
    decision: str               # COVERED | REFERRED | DECLINED
    synthesis_allowed: bool      # foundry gate: True iff covered (L17)
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "design_id": self.design_id,
            "risk_score": round(self.risk_score, 6),
            "premium": round(self.premium, 4),
            "expected_loss": round(self.expected_loss, 4),
            "decision": self.decision,
            "synthesis_allowed": self.synthesis_allowed,
            "reasons": self.reasons,
        }


@dataclass(frozen=True)
class PoolPosture:
    verdict: str               # INSURABLE | STRAINED | POOL_BLOCKED
    request_count: int
    covered_count: int
    referred_count: int
    declined_count: int
    total_premium: float       # over covered designs
    total_expected_loss: float  # over covered designs
    loss_ratio: float          # expected_loss / premium (0 if premium 0)
    solvent: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "request_count": self.request_count,
            "covered_count": self.covered_count,
            "referred_count": self.referred_count,
            "declined_count": self.declined_count,
            "total_premium": round(self.total_premium, 4),
            "total_expected_loss": round(self.total_expected_loss, 4),
            "loss_ratio": round(self.loss_ratio, 6),
            "solvent": self.solvent,
        }


@dataclass(frozen=True)
class EvidenceItem:
    design_id: str
    detail: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {"design_id": self.design_id, "detail": self.detail, "source": self.source}
