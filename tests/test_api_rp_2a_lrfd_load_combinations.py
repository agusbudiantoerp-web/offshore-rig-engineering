import unittest
import numpy as np
from engineering_validation.api_rp_2a_lrfd_load_combinations import api_rp_2a_lrfd_inplace_combination


class APILRFDLoadCombinationTests(unittest.TestCase):
    def setUp(self):
        self.actions = {k: np.array([v, -v], dtype=float) for k, v in
                        {"G1":10,"G2":20,"Q1":30,"Q2":40,"Eo":5,"Do":2,"Ee":8,"De":3}.items()}

    def run_case(self, situation, exposure="L-1", actions=None):
        return api_rp_2a_lrfd_inplace_combination(actions or self.actions,
            exposure_level=exposure, design_situation=situation, combination_id="TEST")

    def test_permanent_variable_only_factors(self):
        r=self.run_case("PERMANENT_VARIABLE_ONLY")
        self.assertEqual(r["partial_load_action_factors"]["G1"],1.3)
        self.assertEqual(r["partial_load_action_factors"]["Q1"],1.5)
        self.assertEqual(r["partial_load_action_factors"]["Eo"],0.0)
        np.testing.assert_allclose(r["design_action_effect"],[144.0,-144.0])

    def test_operating_environmental_factor_and_dynamic_multiplier(self):
        r=self.run_case("OPERATING"); f=r["partial_load_action_factors"]
        self.assertAlmostEqual(f["Eo"],1.215); self.assertAlmostEqual(f["Do"],1.215*1.25)
        expected=1.3*10+1.3*20+1.5*30+1.5*40+1.215*(5+1.25*2)
        self.assertAlmostEqual(r["design_action_effect"][0],expected)
        self.assertEqual(f["Ee"],0.0)

    def test_extreme_additive_and_opposing_are_separate(self):
        a=self.run_case("EXTREME_ADDITIVE"); o=self.run_case("EXTREME_OPPOSING")
        self.assertEqual(a["partial_load_action_factors"]["G1"],1.1)
        self.assertEqual(a["partial_load_action_factors"]["Q1"],1.1)
        self.assertEqual(o["partial_load_action_factors"]["G1"],0.9)
        self.assertEqual(o["partial_load_action_factors"]["Q1"],0.8)
        self.assertEqual(a["partial_load_action_factors"]["Q2"],0.0)
        self.assertEqual(o["partial_load_action_factors"]["Q2"],0.0)
        self.assertNotEqual(a["design_action_effect"],o["design_action_effect"])

    def test_l2_and_l3_blocked(self):
        for level in ("L-2","L-3"):
            with self.assertRaises(NotImplementedError): self.run_case("EXTREME_ADDITIVE",exposure=level)

    def test_missing_or_unconfirmed_exposure_rejected(self):
        with self.assertRaises(ValueError): self.run_case("OPERATING",exposure="NOT CONFIRMED")
        with self.assertRaises(ValueError):
            api_rp_2a_lrfd_inplace_combination(self.actions,exposure_level="",design_situation="OPERATING")

    def test_missing_action_shape_mismatch_and_nonfinite_rejected(self):
        with self.assertRaises(ValueError): self.run_case("OPERATING",actions={"G1":1})
        bad=dict(self.actions); bad["De"]=np.array([1.,2.,3.])
        with self.assertRaises(ValueError): self.run_case("EXTREME_ADDITIVE",actions=bad)
        bad=dict(self.actions); bad["Ee"]=np.array([np.nan,1.])
        with self.assertRaises(ValueError): self.run_case("EXTREME_ADDITIVE",actions=bad)

    def test_scalar_effect_supported(self):
        scalar={k:1.0 for k in self.actions}
        r=self.run_case("EXTREME_ADDITIVE",actions=scalar)
        self.assertIsInstance(r["design_action_effect"],float)
        self.assertAlmostEqual(r["design_action_effect"],3*1.1+1.35+1.35*1.25)


if __name__=="__main__": unittest.main()
