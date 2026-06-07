![CoverGate infographic](assets/covergate_infographic.svg)

# CoverGate

[![CI](https://github.com/sadpig70/covergate/actions/workflows/ci.yml/badge.svg)](https://github.com/sadpig70/covergate/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

CoverGate gates synthesis on **insurability, not enforceability**. Once capability
diffuses to novices, intent is unenforceable — you cannot police who builds what. So if
you cannot forbid a design, **price it and pool it**: score each request like a card
transaction, price a liability-cover premium, and let a foundry synthesize only what
carries cover. For a batch of design requests it answers:

> **Which designs are insurable, what does each cost to cover, which are declined at any price, and is the underwritten pool solvent?**

It scores each request, prices a premium, decides cover / refer / decline, gates
synthesis on cover, and emits a posture verdict: `insurable`, `strained`, or `blocked`.

## The Insight

A three-step transform on the `L7_Tension` that intent is unenforceable:

- **`L3` cost inversion** — invert *who pays* for verification: an **insurer**, funded
  by premiums, not the designer policing themselves.
- **`L11` domain transplant** — bring **payments-fraud scoring** (velocity, reputation,
  anomaly) into bio-design submission, exactly as a card network scores a transaction.
- **`L17` constraint substitution** — swap the binding constraint from *intent-policing*
  to *liability-pricing*. **An uninsured design cannot be synthesized** — a foundry
  refuses it as a merchant refuses an uncovered card.

This is the EVX consensus + innovation winner (12 of 12 personas).

## Adverse Selection, Forced into Code

You cannot simply buy your way past a dangerous design (DESIGN R4):

1. **Premium rises with risk** — `premium = exposure × (base_rate + loading × risk)`.
2. **Uninsurable at any price** — a risk above `max_insurable_risk` is `declined`, like
   a blocked card; no premium buys cover.
3. **Referral band** — a middle `refer_risk` band is split off for manual review, never
   auto-covered.

And the regulated-buyer audit surface (R2) is first-class: every decision emits an
evidence line with the full score breakdown and the cover reasons.

## Quickstart

```powershell
python -m covergate sample     --output examples/batch_sample.json
python -m covergate underwrite --input examples/batch_sample.json
python -m covergate report     --input examples/batch_sample.json --output examples/covergate_report.md
```

## Batch Spec

```json
{
  "policy": {
    "max_insurable_risk": 0.8, "refer_risk": 0.5, "base_premium_rate": 0.01,
    "risk_loading_factor": 2.0, "target_loss_ratio": 0.7, "min_covered_designs": 2
  },
  "requests": [
    { "design_id": "d-normal", "requester_reputation": 0.5, "novelty_distance": 0.3,
      "concern_sequence_hits": 1, "submission_velocity": 0.2,
      "tool_provenance_verified": true, "exposure_value": 800000.0 }
  ]
}
```

## How It Works

```
fraud_score = clamp( W_nov·novelty + W_vel·velocity + W_seq·min(1, hits/CAP)
                     − W_rep·reputation  (+ penalty if provenance unverified) )

for each request:
  premium       = exposure × (base_premium_rate + risk_loading_factor × risk)
  expected_loss = risk × exposure
  decision:
    risk > max_insurable_risk   -> declined  (synthesis blocked, uninsurable at any price)
    risk >= refer_risk          -> referred  (synthesis blocked, manual review)
    otherwise                   -> covered   (synthesis ALLOWED)              # L17 gate

pool (over covered):
  loss_ratio = Σ expected_loss / Σ premium
  solvent    = covered ≥ min_covered_designs  AND  loss_ratio ≤ target_loss_ratio
```

The pool posture aggregates:

- covered book that is solvent → `insurable`
- some cover or referral but not solvent → `strained`
- everything declined → `blocked` (exit 1)

An unknown field, a negative magnitude, or a feature outside `[0, 1]` is a blocking
issue with a nonzero exit, never a stack trace.

## MVP Scope

CoverGate produces an **underwriting decision, indicative premium, and pool-solvency
verdict under a declared policy, not a bound insurance contract, a regulatory clearance,
or a synthesis authorization**. It scores, prices, and flags; it does not issue policies
or synthesize designs.

## Provenance

CoverGate is the concrete beachhead of `IDEA-005` (Insurer-Funded Generation: Bio
Screening Paid Like Credit-Card Fraud Loss — EVX-20260607-003 winner, 12 votes), reached
via the `L3_CostInversion → L11_DomainTransplant → L17_ConstraintSubstitute` lens stack
(`CIX-20260607-001 ← IDX-20260607-001 ← TCX-20260606-001`). It is a sibling of
[WasteStack](https://github.com/sadpig70/wastestack),
[FailureFutures](https://github.com/sadpig70/failfutures),
[PowerRoam](https://github.com/sadpig70/powerroam),
[RoboTrace](https://github.com/sadpig70/robotrace),
[InferMesh](https://github.com/sadpig70/infermesh),
[CertMesh](https://github.com/sadpig70/certmesh),
[SettleMesh](https://github.com/sadpig70/settlemesh),
[SpendMesh](https://github.com/sadpig70/spendmesh),
[ReleaseMesh](https://github.com/sadpig70/releasemesh),
[ClimateMesh](https://github.com/sadpig70/climatemesh),
[SovMesh](https://github.com/sadpig70/sovmesh),
[FlowMesh](https://github.com/sadpig70/flowmesh), and
[SignalMesh](https://github.com/sadpig70/signalmesh).

## License

MIT — see [LICENSE](LICENSE).
