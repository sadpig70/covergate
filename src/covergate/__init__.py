"""CoverGate: gate synthesis on insurability, not enforceability (IDEA-005).

Once capability diffuses to novices, intent is unenforceable. CoverGate's answer: if
you cannot forbid a design, price it and pool it. Three lens moves turn that tension
into a market (`L3_CostInversion → L11_DomainTransplant → L17_ConstraintSubstitute`):
invert who pays for verification to an insurer; transplant payments-fraud scoring into
bio-design submission; and swap the binding constraint from intent-policing to
liability-pricing — an uninsured design cannot be synthesized, exactly as a merchant
refuses an uncovered card.

Given a batch of design synthesis requests (each with fraud-style risk features) and an
underwriting policy, CoverGate deterministically scores each request, prices a
liability-cover premium, decides cover / refer / decline, gates synthesis on cover, and
pools premiums against expected loss into a solvency posture (insurable / strained /
blocked), with an auditable evidence trail.

It produces an underwriting decision, indicative premium, and pool-solvency verdict
under a declared policy, not a bound insurance contract, a regulatory clearance, or a
synthesis authorization. It scores, prices, and flags; it does not issue policies or
synthesize designs.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
