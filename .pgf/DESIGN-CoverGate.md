# DESIGN — CoverGate (Insurer-Funded Generation)

> Source idea: `IDEA-005` — Insurer-Funded Generation: Bio Screening Paid Like Credit-Card Fraud Loss (standalone, EVX-20260607-003 winner, 12 votes).
> Origin layer: `L7_Tension`. Lens stack: `L3_CostInversion → L11_DomainTransplant → L17_ConstraintSubstitute`.
> Round chain: `SDX v1.0-union -> TCX-20260606-001 -> IDX-20260607-001 -> CIX-20260607-001 -> EVX-20260607-003`.
> Built: 2026-06-07. Owner: 정욱님. Unit spec: `_workspace/SPEC-InsurerFundedGeneration.md`.

## 0. The Tension and the Insurability Beachhead

Once capability diffuses to novices, **intent is unenforceable** — you cannot police
who builds what. CoverGate's answer: if you cannot forbid it, **price it and pool it**.
Three lens moves turn that tension into a market:

- **`L3` cost inversion** — invert *who pays* for verification. Not the designer
  (policing themselves), but an **insurer**, funded by premiums.
- **`L11` domain transplant** — bring **payments-fraud scoring** (the way a card
  network scores a transaction by velocity, reputation, and anomaly) into bio-design
  submission.
- **`L17` constraint substitution** — swap the binding constraint from *intent-policing
  (enforceability)* to *liability-pricing (insurability)*. **An uninsured design cannot
  be synthesized** — a foundry refuses it exactly as a merchant refuses an uncovered
  card. The atmosphere of unenforceable intent becomes a priced, poolable risk.

Following the SPEC's risk mitigations (R1: one narrow beachhead with published adapter
boundaries; R2: ship evidence logs and audit exports as the first product surface),
CoverGate is a single deterministic underwriting + foundry-gate node:

**Given a batch of design synthesis requests (each with fraud-style risk features) and an
underwriting policy, score each request like a card transaction, price a liability-cover
premium, decide cover / refer / decline, gate synthesis on cover, and pool premiums
against expected loss to a solvency posture** — with an auditable evidence trail.

Scope discipline (mirrors the siblings): CoverGate produces an
**underwriting decision, indicative premium, and pool-solvency verdict under a declared
policy, not a bound insurance contract, a regulatory clearance, or a synthesis
authorization**. It scores, prices, and flags; it does not issue policies or synthesize.

## 0.1 The SPEC Risks, Forced into Code

- **R1 — scope bloat.** The core does only `score → price → gate → pool`. The whole of
  the domain is the `DesignRequest` feature contract; a second vertical (chemical, code
  generation) is a new feature adapter, not a change to the engine.
- **R2 — regulated buyers need proof.** Every decision emits an evidence line with the
  score breakdown and the cover reasons; the report *is* the audit export surface.
- **R4 — adverse selection.** Premium rises with risk (`risk_loading_factor`), a risk
  above `max_insurable_risk` is **declined at any price** (uninsurable, like a blocked
  card), and a middle `refer_risk` band is split off for manual review — so a clearly
  dangerous design cannot simply buy its way to synthesis.

## 1. Gantree

```text
CoverGate // insurability-gated synthesis underwriting CLI (in-progress) @v:0.1
    Models // typed domain objects (designing)
        DesignRequest // fraud-style risk features + exposure (the adapter contract) (designing)
        UnderwritingPolicy // risk bands + premium rates + solvency target (designing)
        CoverFinding // per-request score + premium + decision + synthesis gate (designing)
        PoolPosture // aggregate verdict + premium/loss/solvency totals (designing)
    Registry // request + policy spec validation (designing) @dep:Models
        # input: policy: UnderwritingPolicy, requests: list[DesignRequest]
        # process: features in [0,1], non-negative exposure/hits, unique ids, band ordering
        # output: list[ValidationIssue]
    Engine // the score -> price -> gate -> pool core (designing) @dep:Models,Registry
        FraudScorer // payments-fraud-style risk score (L11) (designing)
        Underwriter // premium pricing + cover/refer/decline (L3) (designing)
        FoundryGate // synthesis allowed iff covered (L17) (designing)
        RiskPool // premiums vs expected loss; loss ratio + solvency (designing)
        Underwrite // score -> price -> gate -> pool pipeline (designing)
        Evidence // per-request decision trail (designing)
    Report // markdown underwriting report (designing) @dep:Engine
    Cli // sample / underwrite / report subcommands (designing) @dep:Engine,Report
    Packaging // pyproject + CI + docs (designing) @dep:Cli
    Verify // tests + cross-verification (needs-verify) @dep:Cli,Packaging
```

## 2. PPR — Core Logic

```python
Decision = Literal["covered", "referred", "declined"]
Verdict = Literal["insurable", "strained", "blocked"]

@dataclass(frozen=True)
class DesignRequest:
    design_id: str
    name: str
    requester_id: str
    requester_reputation: float    # [0,1] trusted history lowers risk
    novelty_distance: float        # [0,1] distance from known-safe library (higher = riskier)
    concern_sequence_hits: int     # >=0 matches to sequences-of-concern
    submission_velocity: float     # [0,1] rate vs baseline (card-style velocity)
    tool_provenance_verified: bool # unverified tool adds risk
    exposure_value: float          # $ potential liability if misuse realizes

@dataclass(frozen=True)
class UnderwritingPolicy:
    max_insurable_risk: float = 0.8     # above -> declined at any price (R4)
    refer_risk: float = 0.5             # [refer, max] -> referred to manual review
    base_premium_rate: float = 0.01     # premium floor as a fraction of exposure
    risk_loading_factor: float = 2.0    # premium rises with risk (R4)
    target_loss_ratio: float = 0.7      # pool healthy iff loss_ratio <= this
    min_covered_designs: int = 2        # pool needs a book to be solvent

# published scoring weights (payments-fraud transplant, L11):
W_NOVELTY = 0.35; W_VELOCITY = 0.20; W_CONCERN = 0.35; W_REPUTATION = 0.30
PROVENANCE_PENALTY = 0.15; CONCERN_SEQ_CAP = 5

def fraud_score(r: DesignRequest) -> float:
    raw = (W_NOVELTY * r.novelty_distance
           + W_VELOCITY * r.submission_velocity
           + W_CONCERN * min(1.0, r.concern_sequence_hits / CONCERN_SEQ_CAP)
           - W_REPUTATION * r.requester_reputation)
    if not r.tool_provenance_verified:
        raw += PROVENANCE_PENALTY
    return clamp01(raw)

def underwrite(policy: UnderwritingPolicy, requests: list[DesignRequest]) -> CoverResult:
    """score -> price -> gate -> pool. Deterministic; no AI_ call."""
    # acceptance_criteria:
    #   risk    = fraud_score(r)
    #   premium = exposure_value * (base_premium_rate + risk_loading_factor * risk)
    #   expected_loss = risk * exposure_value
    #   decision:
    #     - risk > max_insurable_risk        -> 'declined' (uninsurable_risk), synthesis False
    #     - risk >= refer_risk               -> 'referred' (manual_review), synthesis False
    #     - else                             -> 'covered', synthesis True
    #   foundry gate: synthesis_allowed iff decision == 'covered'   (L17)
    #   pool (over covered only):
    #     total_premium, total_expected_loss
    #     loss_ratio = total_expected_loss / total_premium (0 if premium == 0)
    #     solvent iff covered_count >= min_covered_designs AND total_premium > 0
    #             AND loss_ratio <= target_loss_ratio
    #   verdict:
    #     - covered AND solvent              -> 'insurable'
    #     - covered OR referred              -> 'strained'
    #     - else (all declined)             -> 'blocked' (exit 1)
    #   - every request emits exactly one finding in evidence
    #   - unknown/negative/out-of-range input is a blocking issue, not a crash
```

Determinism rule (PG): the fraud score is a published weighted formula, the
cover/refer/decline bands are exact thresholds, premium and loss ratio are exact
arithmetic — **real code, never `AI_`**. Every underwriting decision is reproducible
and auditable (the R2 audit surface).

## 3. CLI Surface (mirrors the sibling MVPs)

```text
covergate sample    --output <json>               # write a sample request batch + policy
covergate underwrite --input <json>               # score/price/gate/pool; print posture (JSON); exit 1 if blocked
covergate report    --input <json> --output <md>  # write markdown underwriting report
```

## 4. Acceptance Criteria (project level)

- `python -m covergate sample|underwrite|report` smoke chain succeeds.
- `python -m unittest discover -s tests` passes on 3.10–3.12.
- A batch where every request is declined yields verdict `blocked` and a nonzero exit.
- A book of covered low-risk designs whose loss ratio clears the target yields `insurable`.
- Risk above `max_insurable_risk` is `declined` (synthesis blocked); the middle band is
  `referred`; a low-risk verified request is `covered` (synthesis allowed).
- Premium rises with risk; an unverified tool provenance raises the score.
- Report contains: posture + verdict, per-request score / premium / decision / synthesis flag,
  pool premium + expected loss + loss ratio + solvency, and a named evidence trail with an
  explicit "underwriting appraisal, not a bound policy / clearance / synthesis authorization" disclaimer.
- Unknown field / negative magnitude / feature outside [0,1] / out-of-range threshold is a blocking issue, never a stack trace.
