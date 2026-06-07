# CoverGate Underwriting Report

- **Verdict: INSURABLE**
- Requests: 4 | covered: 2 | referred: 1 | declined: 1
- Pool: premium 122000 | expected loss 52000 | loss ratio 0.426 | **solvent True**

## Underwriting Decisions

| Design | Risk score | Premium | Expected loss | Decision | Synthesis | Reasons |
|---|---|---|---|---|---|---|
| d-trusted | 0 | 1e+04 | 0 | covered | allowed | - |
| d-normal | 0.065 | 1.12e+05 | 5.2e+04 | covered | allowed | - |
| d-refer | 0.665 | 6.7e+05 | 3.325e+05 | referred | blocked | manual_review |
| d-declined | 1 | 8.04e+05 | 4e+05 | declined | blocked | uninsurable_risk |

## Evidence Trail

- `d-trusted` — score 0 (nov 0.1 vel 0.1 seq 0 rep 0.9 prov ok) exposure 1e+06 -> covered; premium 1e+04 expected_loss 0 synth True
- `d-normal` — score 0.065 (nov 0.3 vel 0.2 seq 1 rep 0.5 prov ok) exposure 800000 -> covered; premium 1.12e+05 expected_loss 5.2e+04 synth True
- `d-refer` — score 0.665 (nov 0.7 vel 0.6 seq 3 rep 0.2 prov UNVERIFIED) exposure 500000 -> referred; premium 6.7e+05 expected_loss 3.325e+05 synth False [manual_review]
- `d-declined` — score 1 (nov 0.95 vel 0.9 seq 5 rep 0 prov UNVERIFIED) exposure 400000 -> declined; premium 8.04e+05 expected_loss 4e+05 synth False [uninsurable_risk]

---

> Underwriting appraisal only. CoverGate scores design requests, prices indicative liability-cover premiums under a declared policy, and judges pool solvency; it is not a bound insurance contract, a regulatory clearance, or a synthesis authorization, and it does not issue policies or synthesize designs.
