"""Tests for the CoverGate underwriting engine."""

from __future__ import annotations

import unittest

from covergate.engine import fraud_score, underwrite, underwrite_one
from covergate.models import (
    COVERED,
    DECLINED,
    INSURABLE,
    POOL_BLOCKED,
    REFERRED,
    STRAINED,
    DesignRequest,
    UnderwritingPolicy,
    clamp01,
)
from covergate.registry import has_errors


def policy(**overrides) -> UnderwritingPolicy:
    base = dict(
        max_insurable_risk=0.8,
        refer_risk=0.5,
        base_premium_rate=0.01,
        risk_loading_factor=2.0,
        target_loss_ratio=0.7,
        min_covered_designs=2,
    )
    base.update(overrides)
    return UnderwritingPolicy(**base)


def request(
    design_id="d1",
    requester_reputation=0.9,
    novelty_distance=0.1,
    concern_sequence_hits=0,
    submission_velocity=0.1,
    tool_provenance_verified=True,
    exposure_value=1_000_000.0,
) -> DesignRequest:
    return DesignRequest(
        design_id=design_id,
        name=design_id,
        requester_id="r",
        requester_reputation=requester_reputation,
        novelty_distance=novelty_distance,
        concern_sequence_hits=concern_sequence_hits,
        submission_velocity=submission_velocity,
        tool_provenance_verified=tool_provenance_verified,
        exposure_value=exposure_value,
    )


def finding(result, design_id):
    return next(f for f in result.findings if f.design_id == design_id)


class TestClamp(unittest.TestCase):
    def test_clamp01(self):
        self.assertEqual(clamp01(-0.5), 0.0)
        self.assertEqual(clamp01(1.5), 1.0)
        self.assertEqual(clamp01(0.4), 0.4)


class TestFraudScore(unittest.TestCase):
    def test_weighted_formula(self):
        # nov 0.4*0.35 + vel 0.5*0.2 + seq(2/5)*0.35 - rep 0*0.3 = 0.14+0.1+0.14 = 0.38
        r = request(requester_reputation=0.0, novelty_distance=0.4, submission_velocity=0.5,
                    concern_sequence_hits=2, tool_provenance_verified=True)
        self.assertAlmostEqual(fraud_score(r), 0.38, places=6)

    def test_reputation_reduces_score(self):
        high = fraud_score(request(requester_reputation=0.0, novelty_distance=0.5))
        low = fraud_score(request(requester_reputation=0.9, novelty_distance=0.5))
        self.assertLess(low, high)

    def test_provenance_penalty(self):
        verified = fraud_score(request(tool_provenance_verified=True, novelty_distance=0.3, requester_reputation=0.0))
        unverified = fraud_score(request(tool_provenance_verified=False, novelty_distance=0.3, requester_reputation=0.0))
        self.assertAlmostEqual(unverified - verified, 0.15, places=6)

    def test_concern_cap(self):
        # 5 and 10 hits both cap at 1.0 contribution
        a = fraud_score(request(concern_sequence_hits=5, requester_reputation=0.0))
        b = fraud_score(request(concern_sequence_hits=10, requester_reputation=0.0))
        self.assertEqual(a, b)

    def test_clamped_to_unit(self):
        self.assertEqual(fraud_score(request(requester_reputation=1.0, novelty_distance=0.0,
                                             submission_velocity=0.0, concern_sequence_hits=0)), 0.0)
        self.assertEqual(fraud_score(request(requester_reputation=0.0, novelty_distance=1.0,
                                             submission_velocity=1.0, concern_sequence_hits=5,
                                             tool_provenance_verified=False)), 1.0)


class TestUnderwriteOne(unittest.TestCase):
    def test_low_risk_is_covered_and_synthesis_allowed(self):
        f = underwrite_one(policy(), request())
        self.assertEqual(f.decision, COVERED)
        self.assertTrue(f.synthesis_allowed)

    def test_premium_formula(self):
        # risk 0.38, exposure 1e6 -> premium = 1e6 * (0.01 + 2*0.38) = 1e6 * 0.77
        r = request(requester_reputation=0.0, novelty_distance=0.4, submission_velocity=0.5,
                    concern_sequence_hits=2)
        f = underwrite_one(policy(max_insurable_risk=1.0, refer_risk=1.0), r)
        self.assertAlmostEqual(f.premium, 1_000_000.0 * (0.01 + 2 * 0.38), places=2)

    def test_expected_loss_formula(self):
        r = request(requester_reputation=0.0, novelty_distance=0.4, submission_velocity=0.5,
                    concern_sequence_hits=2)
        f = underwrite_one(policy(max_insurable_risk=1.0, refer_risk=1.0), r)
        self.assertAlmostEqual(f.expected_loss, 0.38 * 1_000_000.0, places=2)

    def test_refer_band_is_referred_and_synthesis_blocked(self):
        # craft risk in [0.5, 0.8]: nov 1.0 -> 0.35, vel 1.0 -> 0.2, that's 0.55
        r = request(requester_reputation=0.0, novelty_distance=1.0, submission_velocity=1.0,
                    concern_sequence_hits=0, tool_provenance_verified=True)
        f = underwrite_one(policy(), r)
        self.assertEqual(f.decision, REFERRED)
        self.assertFalse(f.synthesis_allowed)
        self.assertIn("manual_review", f.reasons)

    def test_above_max_is_declined_and_synthesis_blocked(self):
        r = request(requester_reputation=0.0, novelty_distance=1.0, submission_velocity=1.0,
                    concern_sequence_hits=5, tool_provenance_verified=False)
        f = underwrite_one(policy(), r)
        self.assertEqual(f.decision, DECLINED)
        self.assertFalse(f.synthesis_allowed)
        self.assertIn("uninsurable_risk", f.reasons)

    def test_premium_rises_with_risk(self):
        low = underwrite_one(policy(max_insurable_risk=1.0, refer_risk=1.0),
                             request(requester_reputation=0.0, novelty_distance=0.1))
        high = underwrite_one(policy(max_insurable_risk=1.0, refer_risk=1.0),
                              request(requester_reputation=0.0, novelty_distance=0.6))
        self.assertGreater(high.premium, low.premium)


class TestPoolAndVerdict(unittest.TestCase):
    def test_insurable_when_solvent(self):
        result = underwrite(policy(), [request("a"), request("b")])
        self.assertEqual(result.posture.verdict, INSURABLE)
        self.assertEqual(result.posture.covered_count, 2)
        self.assertTrue(result.posture.solvent)

    def test_loss_ratio_formula(self):
        # one covered design risk 0 -> expected_loss 0, premium 1e6*0.01 -> loss_ratio 0
        result = underwrite(policy(min_covered_designs=1), [request("a")])
        self.assertAlmostEqual(result.posture.loss_ratio, 0.0, places=6)

    def test_strained_when_loss_ratio_exceeds_target(self):
        # covered risk ~0.4 -> loss_ratio ~0.49 ; target 0.3 -> not solvent -> strained
        r1 = request("a", requester_reputation=0.0, novelty_distance=1.0, submission_velocity=0.25)
        r2 = request("b", requester_reputation=0.0, novelty_distance=1.0, submission_velocity=0.25)
        result = underwrite(policy(target_loss_ratio=0.3), [r1, r2])
        self.assertEqual(result.posture.covered_count, 2)
        self.assertFalse(result.posture.solvent)
        self.assertEqual(result.posture.verdict, STRAINED)

    def test_strained_when_below_min_covered(self):
        # one covered design, min 2 -> not solvent -> strained
        result = underwrite(policy(min_covered_designs=2), [request("a")])
        self.assertEqual(result.posture.covered_count, 1)
        self.assertEqual(result.posture.verdict, STRAINED)

    def test_strained_when_only_referred(self):
        r = request("a", requester_reputation=0.0, novelty_distance=1.0, submission_velocity=1.0)
        result = underwrite(policy(), [r])
        self.assertEqual(result.posture.referred_count, 1)
        self.assertEqual(result.posture.covered_count, 0)
        self.assertEqual(result.posture.verdict, STRAINED)

    def test_blocked_when_all_declined(self):
        r = request("a", requester_reputation=0.0, novelty_distance=1.0, submission_velocity=1.0,
                    concern_sequence_hits=5, tool_provenance_verified=False)
        result = underwrite(policy(), [r])
        self.assertEqual(result.posture.verdict, POOL_BLOCKED)
        self.assertEqual(result.posture.declined_count, 1)


class TestBlockingInputs(unittest.TestCase):
    def test_no_requests_blocks(self):
        result = underwrite(policy(), [])
        self.assertEqual(result.posture.verdict, POOL_BLOCKED)
        self.assertTrue(any(i.code == "no_requests" for i in result.issues))
        self.assertEqual(result.findings, [])

    def test_duplicate_design_blocks(self):
        result = underwrite(policy(), [request("a"), request("a")])
        self.assertTrue(any(i.code == "duplicate_design" for i in result.issues))
        self.assertTrue(has_errors(result.issues))
        self.assertEqual(result.findings, [])

    def test_feature_out_of_range_blocks(self):
        result = underwrite(policy(), [request("a", novelty_distance=1.5)])
        self.assertTrue(any(i.code == "novelty_distance_range" for i in result.issues))
        self.assertEqual(result.findings, [])

    def test_negative_exposure_blocks(self):
        result = underwrite(policy(), [request("a", exposure_value=-1.0)])
        self.assertTrue(any(i.code == "negative_exposure" for i in result.issues))

    def test_negative_concern_hits_blocks(self):
        result = underwrite(policy(), [request("a", concern_sequence_hits=-1)])
        self.assertTrue(any(i.code == "negative_concern_hits" for i in result.issues))

    def test_bad_band_order_blocks(self):
        result = underwrite(policy(refer_risk=0.9, max_insurable_risk=0.5), [request("a")])
        self.assertTrue(any(i.code == "band_order" for i in result.issues))


class TestEvidence(unittest.TestCase):
    def test_one_finding_per_request_in_evidence(self):
        result = underwrite(policy(), [request("a"), request("b")])
        self.assertEqual(len(result.findings), 2)
        self.assertEqual(sorted(e.design_id for e in result.evidence), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
