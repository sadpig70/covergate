# VERIFY — CoverGate

> 3-perspective cross-verification of the CoverGate MVP against `DESIGN-CoverGate.md`.
> Verdict: **passed**. Date: 2026-06-07.

## 1. Acceptance Criteria

From the DESIGN project-level criteria:

| Criterion | Result |
|---|---|
| `sample` / `underwrite` / `report` smoke chain succeeds | pass — all three exit 0 on the sample batch |
| `unittest discover -s tests` passes | pass — 30 tests, `OK` |
| batch where every request is declined → `blocked` + nonzero exit | pass — `test_blocked_when_all_declined`, CLI `test_underwrite_blocked_exits_one` (rc=1) |
| solvent covered book → `insurable` | pass — `test_insurable_when_solvent`, sample renders `INSURABLE` |
| risk above max → declined (synth blocked); middle band → referred; low-risk verified → covered (synth allowed) | pass — `test_above_max_is_declined_and_synthesis_blocked`, `test_refer_band_is_referred_and_synthesis_blocked`, `test_low_risk_is_covered_and_synthesis_allowed` |
| premium rises with risk; unverified provenance raises score | pass — `test_premium_rises_with_risk`, `test_provenance_penalty` |
| report has posture + per-request score/premium/decision/synth + pool premium/loss/ratio/solvency + named evidence + disclaimer | pass — verified in `examples/covergate_report.md` |
| unknown field / negative magnitude / feature outside [0,1] / out-of-range threshold → blocking issue, no stack trace | pass — `novelty_distance_range`, `negative_exposure`, `band_order` return blocking, no traceback |

From the `underwrite()` PPR acceptance_criteria:

| Criterion | Result |
|---|---|
| risk = fraud_score(r) (published weighted formula) | pass — `test_weighted_formula`, `test_concern_cap`, `test_clamped_to_unit` |
| premium = exposure × (base_rate + loading × risk); expected_loss = risk × exposure | pass — `test_premium_formula`, `test_expected_loss_formula` |
| decision bands: >max → declined; ≥refer → referred; else covered; synthesis iff covered | pass — underwrite-one tests |
| pool loss_ratio = Σloss/Σpremium; solvent iff covered ≥ min AND premium>0 AND ratio ≤ target | pass — `test_loss_ratio_formula`, `test_strained_when_loss_ratio_exceeds_target`, `test_strained_when_below_min_covered` |
| verdict: covered+solvent → insurable; covered/referred → strained; else blocked | pass — pool/verdict tests |
| every request emits exactly one finding in evidence | pass — `test_one_finding_per_request_in_evidence` |
| unknown/negative/out-of-range input is a blocking issue, not a crash | pass |

## 2. Code Quality

- Deterministic core: no `AI_` call at run time; the fraud score is a published weighted
  formula, the cover/refer/decline bands are exact thresholds, premium and loss ratio are
  exact arithmetic (PG rule honored). Every underwriting decision is reproducible — the
  R2 audit surface.
- **R4 adverse selection is carried by code**: premium scales with risk
  (`test_premium_rises_with_risk`), a risk above `max_insurable_risk` is declined at any
  price (`d-declined` in the sample), and the `refer_risk` band is split off for manual
  review (`d-refer`). A dangerous design cannot buy its way to synthesis.
- **R1 scope is contained**: the engine operates only on `DesignRequest` features; the
  whole bio-design domain is that contract. A second vertical is a feature adapter, not
  an engine change.
- The foundry gate (`synthesis_allowed`) is conjunctive with the covered decision (`L17`),
  so referred and declined designs are never synthesizable in the plan.
- The pool aggregates over covered designs only; referred/declined exposure never enters
  premium or expected loss, so a declined high-risk design cannot inflate the book.
- Frozen dataclasses, typed `from_dict`, mirrors the sibling MVP package idiom.
- The registry never raises on bad domain data; only I/O errors surface as exit 2.

## 3. Architecture

DESIGN Gantree ↔ implementation:

| DESIGN node | Implementation |
|---|---|
| Models | `models.py` (DesignRequest, UnderwritingPolicy, CoverFinding, PoolPosture, scoring weights) |
| Registry | `registry.py` (validate / has_errors) |
| Engine (FraudScorer / Underwriter / FoundryGate / RiskPool / Underwrite / Evidence) | `engine.py::fraud_score`, `underwrite_one`, `underwrite`, `_aggregate` |
| Report | `engine.py::render_markdown` |
| Cli | `cli.py` (sample/underwrite/report) |
| Packaging | `pyproject.toml`, `.github/workflows/ci.yml`, `LICENSE`, `.gitignore` |

Structure matches the design; `L3_CostInversion` shows up as the insurer-priced premium
(not designer policing), `L11_DomainTransplant` as the payments-fraud score, and
`L17_ConstraintSubstitute` as the foundry gate where insurability replaces enforceability.

## Verification Commands

```powershell
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m covergate sample --output examples/batch_sample.json
PYTHONPATH=src python -m covergate underwrite --input examples/batch_sample.json
PYTHONPATH=src python -m covergate report --input examples/batch_sample.json --output examples/covergate_report.md
```
