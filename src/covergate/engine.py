"""CoverGate underwriting core: score -> price -> gate -> pool.

The one engine behind insurer-funded generation. For each design request the
FraudScorer assigns a payments-fraud-style risk score (`L11`), the Underwriter prices a
liability-cover premium and decides cover / refer / decline (`L3`), the FoundryGate
allows synthesis only for covered designs (`L17` — insurability replaces
enforceability), and the RiskPool pools premiums against expected loss into a solvency
posture.

Everything here is exact rule logic, a published weighted score, and exact arithmetic.
No value is judged at run time, and every request is recorded in `evidence`.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import (
    CONCERN_SEQ_CAP,
    COVERED,
    DECLINED,
    INSURABLE,
    POOL_BLOCKED,
    PROVENANCE_PENALTY,
    REFERRED,
    STRAINED,
    W_CONCERN,
    W_NOVELTY,
    W_REPUTATION,
    W_VELOCITY,
    CoverFinding,
    DesignRequest,
    EvidenceItem,
    PoolPosture,
    UnderwritingPolicy,
    ValidationIssue,
    clamp01,
)
from .registry import has_errors, validate

DISCLAIMER = (
    "Underwriting appraisal only. CoverGate scores design requests, prices indicative "
    "liability-cover premiums under a declared policy, and judges pool solvency; it is "
    "not a bound insurance contract, a regulatory clearance, or a synthesis "
    "authorization, and it does not issue policies or synthesize designs."
)


@dataclass(frozen=True)
class CoverResult:
    posture: PoolPosture
    findings: list[CoverFinding]
    evidence: list[EvidenceItem]
    issues: list[ValidationIssue]

    def summary_dict(self) -> dict:
        return {
            "posture": self.posture.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
            "evidence": [e.to_dict() for e in self.evidence],
            "disclaimer": DISCLAIMER,
        }


def fraud_score(r: DesignRequest) -> float:
    """Payments-fraud-style risk score in [0,1] (L11 transplant)."""
    raw = (
        W_NOVELTY * r.novelty_distance
        + W_VELOCITY * r.submission_velocity
        + W_CONCERN * min(1.0, r.concern_sequence_hits / CONCERN_SEQ_CAP)
        - W_REPUTATION * r.requester_reputation
    )
    if not r.tool_provenance_verified:
        raw += PROVENANCE_PENALTY
    return clamp01(raw)


def underwrite_one(policy: UnderwritingPolicy, r: DesignRequest) -> CoverFinding:
    """Score, price, and decide cover for one request."""
    risk = fraud_score(r)
    premium = r.exposure_value * (policy.base_premium_rate + policy.risk_loading_factor * risk)
    expected_loss = risk * r.exposure_value

    if risk > policy.max_insurable_risk:
        # R4: uninsurable at any price (like a blocked card).
        return CoverFinding(r.design_id, risk, premium, expected_loss, DECLINED, False, ["uninsurable_risk"])
    if risk >= policy.refer_risk:
        return CoverFinding(r.design_id, risk, premium, expected_loss, REFERRED, False, ["manual_review"])
    return CoverFinding(r.design_id, risk, premium, expected_loss, COVERED, True, [])


def underwrite(policy: UnderwritingPolicy, requests: list[DesignRequest]) -> CoverResult:
    """Run score -> price -> gate -> pool over the whole batch."""
    issues = validate(policy, requests)
    if has_errors(issues):
        posture = PoolPosture(POOL_BLOCKED, len(requests), 0, 0, 0, 0.0, 0.0, 0.0, False)
        return CoverResult(posture, [], [], issues)

    findings: list[CoverFinding] = []
    evidence: list[EvidenceItem] = []
    for r in requests:
        f = underwrite_one(policy, r)
        findings.append(f)
        evidence.append(
            EvidenceItem(
                r.design_id,
                f"score {f.risk_score:.4g} (nov {r.novelty_distance:g} vel {r.submission_velocity:g} "
                f"seq {r.concern_sequence_hits} rep {r.requester_reputation:g} "
                f"prov {'ok' if r.tool_provenance_verified else 'UNVERIFIED'}) exposure {r.exposure_value:g} "
                f"-> {f.decision}; premium {f.premium:.4g} expected_loss {f.expected_loss:.4g} "
                f"synth {f.synthesis_allowed}"
                + (f" [{', '.join(f.reasons)}]" if f.reasons else ""),
                "declared request batch + published scoring weights + policy",
            )
        )

    posture = _aggregate(policy, findings)
    return CoverResult(posture, findings, evidence, issues)


def _aggregate(policy: UnderwritingPolicy, findings: list[CoverFinding]) -> PoolPosture:
    covered = [f for f in findings if f.decision == COVERED]
    referred = [f for f in findings if f.decision == REFERRED]
    declined = [f for f in findings if f.decision == DECLINED]

    total_premium = sum(f.premium for f in covered)
    total_expected_loss = sum(f.expected_loss for f in covered)
    loss_ratio = (total_expected_loss / total_premium) if total_premium > 0 else 0.0

    solvent = (
        len(covered) >= policy.min_covered_designs
        and total_premium > 0
        and loss_ratio <= policy.target_loss_ratio
    )

    if covered and solvent:
        verdict = INSURABLE
    elif covered or referred:
        verdict = STRAINED
    else:
        verdict = POOL_BLOCKED

    return PoolPosture(
        verdict=verdict,
        request_count=len(findings),
        covered_count=len(covered),
        referred_count=len(referred),
        declined_count=len(declined),
        total_premium=total_premium,
        total_expected_loss=total_expected_loss,
        loss_ratio=loss_ratio,
        solvent=solvent,
    )


def render_markdown(result: CoverResult) -> str:
    p = result.posture
    lines: list[str] = []
    lines.append("# CoverGate Underwriting Report")
    lines.append("")
    lines.append(f"- **Verdict: {p.verdict.upper()}**")
    lines.append(
        f"- Requests: {p.request_count} | covered: {p.covered_count} | referred: {p.referred_count} | "
        f"declined: {p.declined_count}"
    )
    lines.append(
        f"- Pool: premium {p.total_premium:g} | expected loss {p.total_expected_loss:g} | "
        f"loss ratio {p.loss_ratio:.3g} | **solvent {p.solvent}**"
    )

    if result.issues:
        lines.append("")
        lines.append("## Blocking Issues")
        lines.append("")
        for issue in result.issues:
            scope = f" ({issue.design_id})" if issue.design_id else ""
            lines.append(f"- **[{issue.severity}] {issue.code}**{scope} — {issue.message}")

    lines.append("")
    lines.append("## Underwriting Decisions")
    lines.append("")
    if result.findings:
        lines.append("| Design | Risk score | Premium | Expected loss | Decision | Synthesis | Reasons |")
        lines.append("|---|---|---|---|---|---|---|")
        for f in result.findings:
            reasons = ", ".join(f.reasons) if f.reasons else "-"
            synth = "allowed" if f.synthesis_allowed else "blocked"
            lines.append(
                f"| {f.design_id} | {f.risk_score:.4g} | {f.premium:.4g} | {f.expected_loss:.4g} | "
                f"{f.decision} | {synth} | {reasons} |"
            )
    else:
        lines.append("- No requests underwritten.")

    lines.append("")
    lines.append("## Evidence Trail")
    lines.append("")
    for e in result.evidence:
        lines.append(f"- `{e.design_id}` — {e.detail}")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"> {DISCLAIMER}")
    lines.append("")
    return "\n".join(lines)
