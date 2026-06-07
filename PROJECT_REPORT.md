# CoverGate Project Report

## Summary

CoverGate was created from one IdeaFirst idea (per `_workspace/SPEC-InsurerFundedGeneration.md`):
`IDEA-005 Insurer-Funded Generation: Bio Screening Paid Like Credit-Card Fraud Loss`
(EVX-20260607-003 consensus + innovation winner, 12 of 12 personas), reached via the
`L3_CostInversion → L11_DomainTransplant → L17_ConstraintSubstitute` lens stack from the
`L7_Tension` insight INS-L7-002 (intent is unenforceable once capability diffuses).

It is a local CLI MVP that gates synthesis on insurability. It consumes a JSON batch (an
underwriting policy plus design requests carrying payments-fraud-style risk features),
scores each request, prices a liability-cover premium, decides cover / refer / decline,
gates synthesis on cover, pools premiums against expected loss, aggregates to a verdict
(`insurable` / `strained` / `blocked`), and emits an auditor-readable Markdown
underwriting report.

## Why This Mechanism

If you cannot forbid a design, price it and pool it. The three lens moves make a market
out of an unenforceable tension: invert *who pays* to an insurer (`L3`), transplant
payments-fraud scoring into bio-design (`L11`), and replace enforceability with
insurability so an uninsured design cannot be synthesized (`L17`). The EVX judges scored
it the unanimous winner precisely because gating synthesis by insurability — funded by a
reinsurer and scored like card fraud — is unlike any policing/screening baseline
(jaccard 0.091, closest baseline none).

## The SPEC Risks, Carried by Code

- **R1 — scope bloat.** The core does only `score → price → gate → pool`; the whole
  domain is the `DesignRequest` feature contract. A second vertical (chemical, code
  generation) is a new feature adapter, never an engine change.
- **R2 — regulated buyers need proof.** Every decision emits an evidence line with the
  score breakdown and cover reasons; the report is the audit-export surface.
- **R4 — adverse selection.** Premium rises with risk; a risk above `max_insurable_risk`
  is declined at any price (the sample's `d-declined`); a middle band is referred for
  manual review (the sample's `d-refer`). A dangerous design cannot buy its way to
  synthesis.

## Implemented

- Python package under `src/covergate`.
- CLI commands: `sample`, `underwrite`, `report`.
- Typed domain models (DesignRequest, UnderwritingPolicy, CoverFinding, PoolPosture).
- Deterministic registry validator and the underwriting engine (FraudScorer /
  Underwriter / FoundryGate / RiskPool); no run-time `AI_` calls.
- Payments-fraud score, premium pricing, cover/refer/decline bands, foundry gate, and
  pool loss-ratio / solvency.
- Verdict logic: `insurable` / `strained` / `blocked` (all declined → blocked).
- Markdown report with per-request decisions, pool premium / expected loss / loss ratio /
  solvency, and an evidence trail.
- Example batch and report under `examples/`.
- Unit tests under `tests/` (30 tests).
- PGF artifacts under `.pgf/` (DESIGN, status, VERIFY).

## Verification

`passed` — see `.pgf/VERIFY-CoverGate.md`.

- `python -m unittest discover -s tests -v` → 30 tests, OK
- `python -m covergate sample --output examples/batch_sample.json`
- `python -m covergate underwrite --input examples/batch_sample.json` (rc 0)
- `python -m covergate report --input examples/batch_sample.json --output examples/covergate_report.md`
- all-declined batch → rc 1

Fraud scoring, premium pricing, the cover/refer/decline bands, the foundry gate, pool
solvency, verdict aggregation, and blocking-input cases were all checked.

## GitHub Preparation

- Repository target: `https://github.com/sadpig70/covergate`
- README top image at `assets/covergate_infographic.svg`.
- GitHub Actions CI at `.github/workflows/ci.yml` (matrix 3.10–3.12).
- MIT `LICENSE` and aligned package metadata.

## MVP Scope Boundary

CoverGate produces an underwriting decision, indicative premium, and pool-solvency
verdict under a declared policy, not a bound insurance contract, a regulatory clearance,
or a synthesis authorization. It scores, prices, and flags; it does not issue policies or
synthesize designs.

## Next Milestone

- Add a second feature adapter (chemical synthesis / code generation) to exercise the
  domain boundary (X1 vertical specialization).
- Add a governance-module marketplace so auditors/insurers publish acceptance modules
  (X2).
- Add per-requester history accumulation so reputation and velocity update over time.
- Add reinsurance tranching of the pool (attachment/detachment) and a capital-adequacy
  check beyond the loss-ratio gate.
- Add audit export formats (CSV / signed JSON) and a batch diff mode.
