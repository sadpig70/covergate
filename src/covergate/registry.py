"""CoverGate request registry validation.

The registry vets each ``DesignRequest`` and the underwriting policy before the engine
scores anything. Validation is deterministic and never raises on bad domain data — it
returns a list of severity-coded issues so the CLI can exit cleanly with evidence
rather than a stack trace.
"""

from __future__ import annotations

from .models import DesignRequest, UnderwritingPolicy, ValidationIssue


def _unit_interval(name: str, value: float, issues: list[ValidationIssue], design_id: str | None = None) -> None:
    if not 0.0 <= value <= 1.0:
        issues.append(ValidationIssue(f"{name}_range", "error", f"{name} {value} must be in [0, 1]", design_id))


def validate(policy: UnderwritingPolicy, requests: list[DesignRequest]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    # Policy thresholds.
    _unit_interval("max_insurable_risk", policy.max_insurable_risk, issues)
    _unit_interval("refer_risk", policy.refer_risk, issues)
    _unit_interval("target_loss_ratio", policy.target_loss_ratio, issues)
    if policy.refer_risk > policy.max_insurable_risk:
        issues.append(ValidationIssue("band_order", "error",
                                      f"refer_risk {policy.refer_risk} must be <= max_insurable_risk {policy.max_insurable_risk}", None))
    if policy.base_premium_rate < 0:
        issues.append(ValidationIssue("base_premium_rate_negative", "error",
                                      f"base_premium_rate {policy.base_premium_rate} must be >= 0", None))
    if policy.risk_loading_factor < 0:
        issues.append(ValidationIssue("risk_loading_factor_negative", "error",
                                      f"risk_loading_factor {policy.risk_loading_factor} must be >= 0", None))

    if not requests:
        issues.append(ValidationIssue("no_requests", "error", "no requests provided", None))

    seen: set[str] = set()
    for r in requests:
        if r.design_id in seen:
            issues.append(ValidationIssue("duplicate_design", "error", f"duplicate design_id '{r.design_id}'", r.design_id))
        seen.add(r.design_id)

        _unit_interval("requester_reputation", r.requester_reputation, issues, r.design_id)
        _unit_interval("novelty_distance", r.novelty_distance, issues, r.design_id)
        _unit_interval("submission_velocity", r.submission_velocity, issues, r.design_id)
        if r.concern_sequence_hits < 0:
            issues.append(ValidationIssue("negative_concern_hits", "error", f"concern_sequence_hits {r.concern_sequence_hits} must be >= 0", r.design_id))
        if r.exposure_value < 0:
            issues.append(ValidationIssue("negative_exposure", "error", f"exposure_value {r.exposure_value} must be >= 0", r.design_id))

    return issues


def has_errors(issues: list[ValidationIssue]) -> bool:
    return any(issue.severity == "error" for issue in issues)
