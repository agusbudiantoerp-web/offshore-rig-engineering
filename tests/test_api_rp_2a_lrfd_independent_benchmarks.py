"""Independent analytical benchmarks for API RP 2A-LRFD tubular axial workflow.

Reference equations below are deliberately evaluated independently from production
functions. These tests validate numerical consistency, not code approval.
"""
import math
import unittest

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import solve_load_case
from engineering_validation.api_rp_2a_lrfd_fem import build_api_rp_2a_lrfd_fem_combination
from engineering_validation.api_rp_2a_lrfd_tubular_members import (
    api_rp_2a_lrfd_tubular_axial_check,
    axial_demands_from_fem_end_actions,
)


D = 0.600
T = 0.020
DI = D - 2*T
A = math.pi/4 * (D**2 - DI**2)
I = math.pi/64 * (D**4 - DI**4)
FY = 355e6
E = 200e9
GAMMA_T = 1.05
GAMMA_C = 1.18


def analytical_member(**kw):
    """Independent scalar implementation of the documented Section 13.2 equations."""
    length_y = kw.get("unbraced_length_y_m", 8.0)
    length_z = kw.get("unbraced_length_z_m", 8.0)
    ky = kw.get("effective_length_factor_y", 1.0)
    kz = kw.get("effective_length_factor_z", 1.0)
    area = kw.get("area_m2", A)
    iy = kw.get("iy_m4", I)
    iz = kw.get("iz_m4", I)
    fy = kw.get("yield_strength_pa", FY)
    elastic = kw.get("elastic_modulus_pa", E)
    tension = kw.get("axial_tension_n", 0.0)
    compression = kw.get("axial_compression_n", 0.0)

    tension_util = tension / area / (fy / GAMMA_T)
    result = {"tension_utilization": tension_util}
    if compression:
        slender_y = ky * length_y / math.sqrt(iy/area)
        slender_z = kz * length_z / math.sqrt(iz/area)
        euler_y = math.pi**2 * elastic / slender_y**2
        euler_z = math.pi**2 * elastic / slender_z**2
        euler = min(euler_y, euler_z)
        fxe = 2.0 * 0.3 * elastic * T / D
        ratio = fy/fxe
        fyc = fy if ratio <= 0.170 else (1.047 - 0.274*ratio)*fy
        lam = math.sqrt(fyc/euler)
        fc = (1.0 - 0.278*lam**2)*fyc if lam <= 1.34 else 0.9/(lam**2)*fyc
        result.update({
            "compression_utilization": compression/area/(fc/GAMMA_C),
            "slender_y": slender_y, "slender_z": slender_z,
            "euler_y": euler_y, "euler_z": euler_z,
            "fyc": fyc, "lambda": lam, "fc": fc,
        })
    return result


def production_check(**kw):
    return api_rp_2a_lrfd_tubular_axial_check(
        outer_diameter_m=D, wall_thickness_m=T, area_m2=A, iy_m4=I, iz_m4=I,
        yield_strength_pa=FY, elastic_modulus_pa=E, **kw)


def one_member_model():
    profile = {"profile_id":"P","section_shape":"PIPE","outer_diameter_m":D,
        "wall_thickness_m":T,"elastic_modulus_mpa":200000.0}
    model = {
        "joints":[{"joint_id":"A","x_m":0.0,"y_m":0.0,"z_m":0.0},
                  {"joint_id":"B","x_m":0.0,"y_m":0.0,"z_m":4.0}],
        "members":[{"member_id":"M","start_joint":"A","end_joint":"B",
            "profile_id":"P","local_y_reference":"GLOBAL_X",
            "material_properties":{"elastic_modulus_mpa":200000.0}}],
        "profile_catalog":[profile],
    }
    return model, assemble_global_stiffness(model)


def solve_axial_case(assembly, case_id, force_n):
    load = {"case_id":case_id,
        "nodal_loads":{"A":[0,0,0,0,0,0],"B":[0,0,float(force_n),0,0,0]},
        "element_loads_local":{}}
    return solve_load_case(assembly, load, {"A":[True]*6})


class IndependentAxialBenchmarks(unittest.TestCase):
    def test_axial_tension_matches_closed_form_yielding(self):
        force = 2.4e6
        actual = production_check(axial_tension_n=force, axial_compression_n=0.0)
        expected = force/A/(FY/GAMMA_T)
        self.assertAlmostEqual(actual["tension"]["utilization"], expected, places=12)
        self.assertAlmostEqual(actual["tension"]["design_tensile_strength_Pa"], FY/GAMMA_T, places=6)

    def test_axial_compression_matches_independent_local_and_column_equations(self):
        force = 3.2e6
        args = dict(axial_tension_n=0.0, axial_compression_n=force,
            unbraced_length_y_m=7.0, unbraced_length_z_m=9.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        actual = production_check(**args)["compression"]
        expected = analytical_member(**args)
        self.assertAlmostEqual(actual["representative_local_buckling_strength_fyc_Pa"], expected["fyc"], places=5)
        self.assertAlmostEqual(actual["representative_compressive_strength_fc_Pa"], expected["fc"], places=5)
        self.assertAlmostEqual(actual["utilization"], expected["compression_utilization"], places=12)

    def test_low_and_high_slenderness_branches_match_independent_solution(self):
        low = dict(axial_tension_n=0.0, axial_compression_n=1.0e6,
            unbraced_length_y_m=2.0, unbraced_length_z_m=2.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        high = dict(axial_tension_n=0.0, axial_compression_n=1.0e6,
            unbraced_length_y_m=80.0, unbraced_length_z_m=80.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        r_low = production_check(**low)["compression"]
        r_high = production_check(**high)["compression"]
        self.assertEqual(r_low["column_buckling_branch"], "EQUATION_13.2-5")
        self.assertEqual(r_high["column_buckling_branch"], "EQUATION_13.2-6")
        self.assertAlmostEqual(r_low["utilization"], analytical_member(**low)["compression_utilization"], places=12)
        self.assertAlmostEqual(r_high["utilization"], analytical_member(**high)["compression_utilization"], places=12)
        self.assertGreater(r_high["utilization"], r_low["utilization"])

    def test_ky_kz_and_unbraced_length_sensitivity(self):
        # Each sensitivity perturbation is applied to the governing axis, so a
        # non-governing-axis change cannot accidentally produce a false pass.
        base = dict(axial_tension_n=0.0, axial_compression_n=1.0e6,
            unbraced_length_y_m=8.0, unbraced_length_z_m=12.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        base_result = production_check(**base)["compression"]
        ky_base = dict(base, unbraced_length_y_m=12.0, unbraced_length_z_m=8.0)
        ky_ref = production_check(**ky_base)["compression"]
        ky_up = production_check(**{**ky_base,"effective_length_factor_y":1.5})["compression"]
        kz_base = dict(base, unbraced_length_y_m=8.0, unbraced_length_z_m=12.0)
        kz_ref = production_check(**kz_base)["compression"]
        kz_up = production_check(**{**kz_base,"effective_length_factor_z":1.5})["compression"]
        length_up = production_check(**{**base,"unbraced_length_z_m":16.0})["compression"]
        self.assertGreater(ky_up["utilization"], ky_ref["utilization"])
        self.assertGreater(kz_up["utilization"], kz_ref["utilization"])
        self.assertGreater(length_up["utilization"], base_result["utilization"])
        self.assertAlmostEqual(ky_up["utilization"],
            analytical_member(**{**ky_base,"effective_length_factor_y":1.5})["compression_utilization"], places=12)
        self.assertAlmostEqual(kz_up["utilization"],
            analytical_member(**{**kz_base,"effective_length_factor_z":1.5})["compression_utilization"], places=12)
        self.assertAlmostEqual(length_up["utilization"],
            analytical_member(**{**base,"unbraced_length_z_m":16.0})["compression_utilization"], places=12)

    def test_fem_tension_and_compression_signs_against_equilibrium(self):
        model, assembly = one_member_model()
        tension = solve_axial_case(assembly, "TENSION", 1.0e6)
        compression = solve_axial_case(assembly, "COMPRESSION", -1.0e6)
        tens = tension["member_responses"][0]["end_actions_local_N_Nm"]
        comp = compression["member_responses"][0]["end_actions_local_N_Nm"]
        # Independent equilibrium: a single axial member must carry the applied end load.
        self.assertAlmostEqual(abs(tens[0]), 1.0e6, places=5)
        self.assertAlmostEqual(abs(tens[6]), 1.0e6, places=5)
        self.assertAlmostEqual(abs(comp[0]), 1.0e6, places=5)
        self.assertAlmostEqual(abs(comp[6]), 1.0e6, places=5)
        td = axial_demands_from_fem_end_actions(tens)
        cd = axial_demands_from_fem_end_actions(comp)
        self.assertAlmostEqual(td["axial_tension_N"],1.0e6,places=5)
        self.assertEqual(td["axial_compression_N"],0.0)
        self.assertAlmostEqual(cd["axial_compression_N"],1.0e6,places=5)
        self.assertEqual(cd["axial_tension_N"],0.0)
        self.assertAlmostEqual(tension["free_equilibrium_residual_ratio"],0.0,places=10)
        self.assertAlmostEqual(compression["free_equilibrium_residual_ratio"],0.0,places=10)

    def test_end_to_end_fem_load_cases_to_api_combination_to_member_utilization(self):
        model, assembly = one_member_model()
        forces = {"G1":0.30e6,"G2":0.20e6,"Q1":0.40e6,"Q2":0.10e6,"Eo":0.15e6,"Do":0.05e6}
        solved = {key:solve_axial_case(assembly,key,value) for key,value in forces.items()}
        combination = build_api_rp_2a_lrfd_fem_combination(
            solved, exposure_level="L-1", design_situation="OPERATING",
            combination_id="INDEPENDENT_END_TO_END")
        factors = combination["partial_load_action_factors"]
        # Independent Table 9.10-1 operating-factor calculation (not read back from engine output).
        expected_force = (1.3*forces["G1"] + 1.3*forces["G2"] +
            1.5*forces["Q1"] + 1.5*forces["Q2"] +
            0.9*1.35*forces["Eo"] + 0.9*1.35*1.25*forces["Do"])
        self.assertAlmostEqual(combination["partial_load_action_factors"]["Eo"],1.215,places=12)
        self.assertAlmostEqual(combination["partial_load_action_factors"]["Do"],1.51875,places=12)
        response = combination["member_responses"][0]
        demands = axial_demands_from_fem_end_actions(response["end_actions_local_N_Nm"])
        self.assertAlmostEqual(demands["axial_tension_N"],expected_force,places=5)
        # Independent closed-form axial-bar displacement: delta = P L / (A E).
        expected_tip_displacement = expected_force*4.0/(A*E)
        self.assertAlmostEqual(combination["joint_displacements"]["B"][2],expected_tip_displacement,places=12)
        check = production_check(member_id="M", axial_tension_n=demands["axial_tension_N"],
            axial_compression_n=0.0)
        expected_util = expected_force/A/(FY/GAMMA_T)
        self.assertAlmostEqual(check["tension"]["utilization"],expected_util,places=12)
        self.assertEqual(combination["engineering_status"],"REVIEW REQUIRED")
        self.assertEqual(check["api_compliance_status"],"PARTIAL_IMPLEMENTATION_NOT_APPROVAL")


    def test_axial_end_section_envelope_selects_larger_demand_at_either_end(self):
        # FEM vector layout: [end-i six components, end-j six components].
        # Internal axial convention is -Fxi at i and +Fxj at j.
        end_i_governs_tension = [ -1.20e6, 0, 0, 0, 0, 0,
                                    0.80e6, 0, 0, 0, 0, 0 ]
        tension = axial_demands_from_fem_end_actions(end_i_governs_tension)
        self.assertAlmostEqual(tension["end_i_internal_axial_N"], 1.20e6, places=5)
        self.assertAlmostEqual(tension["end_j_internal_axial_N"], 0.80e6, places=5)
        self.assertAlmostEqual(tension["axial_tension_N"], 1.20e6, places=5)
        self.assertEqual(tension["axial_compression_N"], 0.0)

        end_j_governs_compression = [ 0.70e6, 0, 0, 0, 0, 0,
                                     -1.10e6, 0, 0, 0, 0, 0 ]
        compression = axial_demands_from_fem_end_actions(end_j_governs_compression)
        self.assertAlmostEqual(compression["end_i_internal_axial_N"], -0.70e6, places=5)
        self.assertAlmostEqual(compression["end_j_internal_axial_N"], -1.10e6, places=5)
        self.assertAlmostEqual(compression["axial_compression_N"], 1.10e6, places=5)
        self.assertEqual(compression["axial_tension_N"], 0.0)

    def test_end_to_end_compressive_combination_reaches_section_13_2_utilization(self):
        model, assembly = one_member_model()
        magnitudes = {"G1":0.30e6,"G2":0.20e6,"Q1":0.40e6,"Q2":0.10e6,"Eo":0.15e6,"Do":0.05e6}
        forces = {key:-value for key,value in magnitudes.items()}
        solved = {key:solve_axial_case(assembly,key,value) for key,value in forces.items()}
        combination = build_api_rp_2a_lrfd_fem_combination(
            solved, exposure_level="L-1", design_situation="OPERATING",
            combination_id="INDEPENDENT_COMPRESSION_END_TO_END")
        expected_signed_force = (1.3*forces["G1"] + 1.3*forces["G2"] +
            1.5*forces["Q1"] + 1.5*forces["Q2"] +
            0.9*1.35*forces["Eo"] + 0.9*1.35*1.25*forces["Do"])
        response = combination["member_responses"][0]
        demands = axial_demands_from_fem_end_actions(response["end_actions_local_N_Nm"])
        self.assertAlmostEqual(demands["axial_compression_N"],abs(expected_signed_force),places=5)
        self.assertEqual(demands["axial_tension_N"],0.0)

        args = dict(axial_tension_n=0.0, axial_compression_n=demands["axial_compression_N"],
            unbraced_length_y_m=8.0, unbraced_length_z_m=8.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        check = production_check(member_id="M", **args)
        expected = analytical_member(**args)
        self.assertAlmostEqual(check["compression"]["utilization"],
            expected["compression_utilization"],places=12)
        self.assertEqual(check["engineering_status"],"REVIEW REQUIRED")
        self.assertEqual(check["api_compliance_status"],"PARTIAL_IMPLEMENTATION_NOT_APPROVAL")


if __name__ == "__main__":
    unittest.main()
