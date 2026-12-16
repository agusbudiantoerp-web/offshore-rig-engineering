import unittest
from engineering_validation.api_rp_2a_lrfd_fem import combine_api_rp_2a_lrfd_fem_results


class APILRFDToFEMIntegrationTests(unittest.TestCase):
    def test_combination_factors_superpose_only_active_fem_results(self):
        def result(scale):
            return {"joint_displacements":{"A":[scale,0,0,0,0,0]},
                "member_responses":[{"member_id":"M1",
                    "end_actions_local_N_Nm":[-scale,0,0,0,0,0,scale,0,0,0,0,0]}]}
        combination={"design_format":"LRFD","exposure_level":"L-1",
            "combination_id":"TEST","api_reference":"API RP 2A-LRFD 2019",
            "clause_reference":"9.10.3.2","design_situation":"OPERATING",
            "partial_load_action_factors":{"G1":1.3,"G2":1.3,"Q1":1.5,"Q2":1.5,
                "Eo":1.215,"Do":1.51875,"Ee":0.0,"De":0.0}}
        results={"G1":result(10),"G2":result(20),"Q1":result(30),
            "Q2":result(40),"Eo":result(5),"Do":result(2)}
        r=combine_api_rp_2a_lrfd_fem_results(results,combination)
        expected=1.3*10+1.3*20+1.5*30+1.5*40+1.215*5+1.51875*2
        self.assertAlmostEqual(r["joint_displacements"]["A"][0],expected)
        self.assertEqual(r["source_action_keys"],["G1","G2","Q1","Q2","Eo","Do"])
        self.assertEqual(r["engineering_status"],"REVIEW REQUIRED")

    def test_missing_active_fem_action_is_rejected(self):
        c={"design_format":"LRFD","exposure_level":"L-1",
            "partial_load_action_factors":{"G1":1.3,"G2":0,"Q1":0,"Q2":0,
                "Eo":0,"Do":0,"Ee":0,"De":0}}
        with self.assertRaises(ValueError):
            combine_api_rp_2a_lrfd_fem_results({},c)


if __name__ == "__main__":
    unittest.main()
