import unittest
from engineering_validation.geometry.structural_mechanics_screening import (
    mechanics_member_screen, tubular_member_diagnostics,
    tubular_joint_geometry_diagnostics, API_RP_2A_CLAUSE_TRACEABILITY,
    local_buckling_descriptors, tubular_joint_action_distribution,
    combined_load_interaction_screen, pipe_circumferential_stress_distribution,
    hydrostatic_external_pressure_pa,
)

class StructuralMechanicsScreeningTests(unittest.TestCase):
    def setUp(self):
        self.profile={"profile_id":"CHS","section_shape":"PIPE","outer_diameter_m":0.5,
          "wall_thickness_m":0.02,"elastic_modulus_mpa":200000,"fy_mpa":355,
          "fu_mpa":510}
        self.member={"member_id":"M1","length_m":4.0,
          "material_properties":{"elastic_modulus_mpa":200000,"fy_mpa":355,"fu_mpa":510}}

    def test_tension_compression_flexure_and_shear_are_reported_with_units(self):
        result=mechanics_member_screen(self.member,self.profile,
          {"tension_N":1e5,"compression_N":2e5,"My_Nm":1e4,"Mz_Nm":5e3,"shear_N":2e4})
        self.assertGreater(result["gross_tension_yield_capacity_N"],0)
        self.assertGreater(result["elastic_euler_buckling_load_governing_N"],0)
        self.assertGreater(result["elastic_yield_moment_about_y_Nm"],0)
        self.assertGreater(result["average_shear_stress_Pa"],0)
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")
        self.assertEqual(result["classification"],"GENERAL_MECHANICS_SCREEN_NOT_CODE_CHECK")
        self.assertIn("not an API RP 2A", " ".join(result["limitations"]))

    def test_net_rupture_only_when_net_area_and_fu_are_explicit(self):
        no_net=mechanics_member_screen(self.member,self.profile,{"tension_N":1000})
        self.assertIsNone(no_net["net_section_rupture"])
        with_net=mechanics_member_screen(self.member,self.profile,{"tension_N":1000,"net_area_m2":0.004})
        self.assertGreater(with_net["net_section_rupture"]["nominal_net_section_rupture_N"],0)

    def test_tubular_diagnostics_do_not_claim_collapse_capacity(self):
        result=tubular_member_diagnostics(self.profile,internal_pressure_pa=1e6,external_pressure_pa=2e6)
        self.assertAlmostEqual(result["diameter_to_thickness_D_over_t"],25.0)
        self.assertGreater(result["internal_pressure_hoop_stress_estimate_Pa"],0)
        self.assertEqual(result["external_pressure_collapse_check"],"NOT_IMPLEMENTED")
        self.assertEqual(result["api_rp_2a_status"],"BLOCKED_NOT_IMPLEMENTED")

    def test_tubular_joint_geometry_only(self):
        brace={"section_shape":"PIPE","outer_diameter_m":0.2,"wall_thickness_m":0.012}
        result=tubular_joint_geometry_diagnostics(self.profile,brace,45,gap_m=0.1)
        self.assertAlmostEqual(result["brace_to_chord_diameter_ratio_beta"],0.4)
        self.assertAlmostEqual(result["gap_over_chord_diameter"],0.2)
        self.assertEqual(result["joint_strength_check"],"NOT_IMPLEMENTED")

    def test_api_clause_matrix_has_no_invented_clause_numbers(self):
        self.assertGreaterEqual(len(API_RP_2A_CLAUSE_TRACEABILITY),8)
        self.assertTrue(all(row["clause_reference"] is None for row in API_RP_2A_CLAUSE_TRACEABILITY))
        self.assertTrue(all(row["status"]=="PENDING_LICENSED_CLAUSE_REVIEW" for row in API_RP_2A_CLAUSE_TRACEABILITY))

    def test_local_buckling_outputs_descriptors_not_code_classification(self):
        result=local_buckling_descriptors(self.profile)
        self.assertAlmostEqual(result["D_over_t"],25.0)
        self.assertGreater(result["ideal_long_cylinder_axial_elastic_buckling_stress_Pa"],0)
        self.assertEqual(result["code_section_classification"],"NOT_IMPLEMENTED")
        box=local_buckling_descriptors({"section_shape":"BOX","section_width_m":0.3,
          "section_depth_m":0.4,"wall_thickness_m":0.01})
        self.assertGreater(box["flat_width_over_t"],0)

    def test_tubular_joint_action_distribution_reports_local_end_actions(self):
        model={"joints":[{"joint_id":"C","x_m":0,"y_m":0,"z_m":0},
          {"joint_id":"B1","x_m":1,"y_m":0,"z_m":0},
          {"joint_id":"B2","x_m":0,"y_m":1,"z_m":0}],
          "members":[{"member_id":"CH","start_joint":"C","end_joint":"B1"},
            {"member_id":"BR1","start_joint":"C","end_joint":"B2"}]}
        assembly={}
        response={"member_responses":[
          {"member_id":"CH","end_actions_local_N_Nm":[1,2,3,4,5,6,7,8,9,10,11,12]},
          {"member_id":"BR1","end_actions_local_N_Nm":[13,14,15,16,17,18,19,20,21,22,23,24]}]}
        result=tubular_joint_action_distribution(model,assembly,response,"C",["CH"])
        self.assertEqual(result["candidate_topology"],"SINGLE_BRACE_TO_CHORD_CANDIDATE")
        self.assertEqual(result["brace_member_count"],1)
        self.assertEqual(result["connected_member_actions"][1]["local_end_actions_N_Nm"]["N"],13.0)

    def test_joint_actions_transform_to_global_and_report_geometry_and_failure_modes(self):
        model={"joints":[{"joint_id":"C","x_m":0,"y_m":0,"z_m":0},
          {"joint_id":"CH_END","x_m":2,"y_m":0,"z_m":0},
          {"joint_id":"BR_END","x_m":0,"y_m":1,"z_m":0}],
          "profile_catalog":[
            {"profile_id":"CH","section_shape":"PIPE","outer_diameter_m":0.5,"wall_thickness_m":0.02},
            {"profile_id":"BR","section_shape":"PIPE","outer_diameter_m":0.2,"wall_thickness_m":0.01}],
          "members":[{"member_id":"CH1","start_joint":"C","end_joint":"CH_END","profile_id":"CH"},
            {"member_id":"BR1","start_joint":"C","end_joint":"BR_END","profile_id":"BR"}]}
        assembly={"element_data":[
          {"member_id":"CH1","rotation_local_from_global":[[1,0,0],[0,1,0],[0,0,1]]},
          {"member_id":"BR1","rotation_local_from_global":[[1,0,0],[0,1,0],[0,0,1]]}]}
        response={"member_responses":[
          {"member_id":"CH1","end_actions_local_N_Nm":[10,20,30,40,50,60,0,0,0,0,0,0]},
          {"member_id":"BR1","end_actions_local_N_Nm":[100,200,300,400,500,600,0,0,0,0,0,0]}]}
        result=tubular_joint_action_distribution(model,assembly,response,"C",["CH1"])
        brace=result["connected_member_actions"][1]
        self.assertEqual(brace["global_end_force_N"],[100.0,200.0,300.0])
        self.assertAlmostEqual(brace["axial_action_along_joint_ray_N"],200.0)
        pair=result["chord_brace_geometry_pairs"][0]
        self.assertAlmostEqual(pair["beta_brace_to_chord_D_ratio"],0.4)
        self.assertAlmostEqual(pair["gamma_chord_D_over_2t"],12.5)
        self.assertGreaterEqual(len(result["potential_failure_mechanisms"]),5)
        self.assertEqual(result["api_rp_2a_strength_check"],"BLOCKED_NOT_IMPLEMENTED")
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")

    def test_combined_load_interaction_includes_pressure_and_shear(self):
        result=combined_load_interaction_screen(self.profile,self.member["material_properties"],{
          "axial_tension_N":1e5,"My_Nm":1e4,"Mz_Nm":5e3,"shear_N":2e4,
          "torque_Nm":1e3,"internal_pressure_pa":1e6,"external_pressure_pa":2e5})
        self.assertGreater(result["von_mises_estimate_Pa"],0)
        self.assertGreater(result["hoop_normal_stress_Pa"],0)
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")
        self.assertIn("NOT_CODE_CHECK",result["classification"])

    def test_invalid_geometry_and_actions_are_rejected(self):
        with self.assertRaises(ValueError):
            tubular_member_diagnostics({"section_shape":"BOX"})
        with self.assertRaises(ValueError):
            tubular_joint_geometry_diagnostics(self.profile,self.profile,0)
        with self.assertRaises(ValueError):
            mechanics_member_screen(self.member,self.profile,{"tension_N":-1})

    def test_euler_buckling_screen_scales_with_effective_length_factor_squared(self):
        import math
        from engineering_validation.geometry.fem_frame import section_properties
        props = section_properties(self.profile)
        E = self.member["material_properties"]["elastic_modulus_mpa"] * 1e6
        L = self.member["length_m"]
        expected_y = math.pi**2 * E * props["Iy_m4"] / L**2
        expected_z = math.pi**2 * E * props["Iz_m4"] / L**2

        base = mechanics_member_screen(
            self.member, self.profile, {"compression_N": 10000.0},
            effective_length_factor=1.0,
        )
        doubled = mechanics_member_screen(
            self.member, self.profile, {"compression_N": 10000.0},
            effective_length_factor=2.0,
        )
        self.assertAlmostEqual(
            base["elastic_euler_buckling_load_about_y_N"], expected_y,
            delta=abs(expected_y) * 1e-12,
        )
        self.assertAlmostEqual(
            base["elastic_euler_buckling_load_about_z_N"], expected_z,
            delta=abs(expected_z) * 1e-12,
        )
        self.assertAlmostEqual(
            doubled["elastic_euler_buckling_load_about_y_N"],
            base["elastic_euler_buckling_load_about_y_N"] / 4.0,
            delta=abs(expected_y) * 1e-12,
        )
        self.assertAlmostEqual(
            doubled["elastic_euler_buckling_load_about_z_N"],
            base["elastic_euler_buckling_load_about_z_N"] / 4.0,
            delta=abs(expected_z) * 1e-12,
        )
        self.assertAlmostEqual(
            doubled["slenderness_KL_over_r"],
            2.0 * base["slenderness_KL_over_r"],
            delta=1e-12,
        )
        self.assertEqual(doubled["engineering_status"], "REVIEW REQUIRED")

    def test_pipe_gross_yield_and_euler_screen_match_independent_closed_form(self):
        import math
        do = self.profile["outer_diameter_m"]
        di = do - 2.0 * self.profile["wall_thickness_m"]
        area = math.pi / 4.0 * (do**2 - di**2)
        inertia = math.pi / 64.0 * (do**4 - di**4)
        fy = self.profile["fy_mpa"] * 1e6
        E = self.profile["elastic_modulus_mpa"] * 1e6
        length = self.member["length_m"]
        tension = 125000.0
        compression = 80000.0
        result = mechanics_member_screen(
            self.member, self.profile,
            {"tension_N": tension, "compression_N": compression},
        )
        expected_yield = area * fy
        expected_euler = math.pi**2 * E * inertia / length**2
        self.assertAlmostEqual(
            result["gross_tension_yield_capacity_N"], expected_yield,
            delta=expected_yield * 1e-12,
        )
        self.assertAlmostEqual(
            result["elastic_euler_buckling_load_about_y_N"], expected_euler,
            delta=expected_euler * 1e-12,
        )
        self.assertAlmostEqual(
            result["elastic_euler_buckling_load_about_z_N"], expected_euler,
            delta=expected_euler * 1e-12,
        )
        self.assertAlmostEqual(
            result["gross_tension_yield_ratio"], tension / expected_yield,
            delta=1e-12,
        )
        self.assertAlmostEqual(
            result["compression_screening_ratio"],
            compression / min(expected_yield, expected_euler),
            delta=1e-12,
        )
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_pipe_combined_pressure_axial_bending_shear_and_torsion_matches_closed_form(self):
        import math
        do = self.profile["outer_diameter_m"]
        t = self.profile["wall_thickness_m"]
        di = do - 2.0 * t
        area = math.pi / 4.0 * (do**2 - di**2)
        inertia = math.pi / 64.0 * (do**4 - di**4)
        polar = 2.0 * inertia
        c = do / 2.0
        fy = self.profile["fy_mpa"] * 1e6
        axial = 90000.0
        my, mz = 11000.0, 6500.0
        shear, torque = 18000.0, 900.0
        p_int, p_ext = 1.2e6, 0.25e6
        mean_diameter = do - t
        pressure_net = p_int - p_ext
        hoop = pressure_net * mean_diameter / (2.0 * t)
        pressure_long = pressure_net * mean_diameter / (4.0 * t)
        sigma = (
            axial / area
            + my / (inertia / c)
            + mz / (inertia / c)
            + pressure_long
        )
        tau_torsion = torque * c / polar
        tau_transverse = shear / area
        tau = math.hypot(tau_torsion, tau_transverse)
        expected_vm = math.sqrt(
            sigma**2 + hoop**2 - sigma * hoop + 3.0 * tau**2
        )
        result = combined_load_interaction_screen(
            self.profile, self.member["material_properties"],
            {
                "axial_tension_N": axial,
                "My_Nm": my,
                "Mz_Nm": mz,
                "shear_N": shear,
                "torque_Nm": torque,
                "internal_pressure_pa": p_int,
                "external_pressure_pa": p_ext,
            },
        )
        self.assertAlmostEqual(
            result["longitudinal_normal_stress_Pa"], sigma,
            delta=abs(sigma) * 1e-12,
        )
        self.assertAlmostEqual(
            result["hoop_normal_stress_Pa"], hoop,
            delta=abs(hoop) * 1e-12,
        )
        self.assertAlmostEqual(
            result["torsional_shear_stress_Pa"], tau_torsion,
            delta=abs(tau_torsion) * 1e-12,
        )
        self.assertAlmostEqual(
            result["average_transverse_shear_stress_Pa"], tau_transverse,
            delta=abs(tau_transverse) * 1e-12,
        )
        self.assertAlmostEqual(
            result["von_mises_estimate_Pa"], expected_vm,
            delta=abs(expected_vm) * 1e-12,
        )
        self.assertAlmostEqual(
            result["von_mises_to_fy_ratio"], expected_vm / fy,
            delta=1e-12,
        )
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
        self.assertIn("NOT_CODE_CHECK", result["classification"])
        self.assertAlmostEqual(
            result["bending_normal_stress_envelope_sum_Pa"],
            result["bending_normal_stress_about_y_envelope_Pa"]
            + result["bending_normal_stress_about_z_envelope_Pa"],
            delta=1e-9,
        )
        self.assertEqual(
            result["bending_superposition_basis"],
            "SUM_OF_ABSOLUTE_EXTREME_FIBRE_CONTRIBUTIONS_NOT_SIGNED_POINTWISE_STRESS",
        )
        self.assertTrue(any(
            "signed pointwise stress" in item
            for item in result["limitations"]
        ))

    def test_hydrostatic_external_pressure_matches_water_column(self):
        pressure = hydrostatic_external_pressure_pa(
            elevation_m=-12.0, still_water_level_m=0.0,
            water_density_kg_m3=1025.0, gravity_m_s2=9.80665,
        )
        self.assertAlmostEqual(pressure, 1025.0 * 9.80665 * 12.0)

    def test_hydrostatic_external_pressure_is_zero_at_and_above_swl(self):
        self.assertEqual(hydrostatic_external_pressure_pa(0.0, 0.0), 0.0)
        self.assertEqual(hydrostatic_external_pressure_pa(3.0, 0.0), 0.0)

    def test_hydrostatic_external_pressure_caps_head_at_seabed_depth(self):
        pressure = hydrostatic_external_pressure_pa(
            elevation_m=-80.0, still_water_level_m=0.0,
            water_density_kg_m3=1025.0, water_depth_m=60.0,
        )
        self.assertAlmostEqual(pressure, 1025.0 * 9.80665 * 60.0)

    def test_hydrostatic_external_pressure_rejects_invalid_inputs(self):
        for rho in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(rho=rho), self.assertRaises(ValueError):
                hydrostatic_external_pressure_pa(-5.0, 0.0, rho)
        with self.assertRaises(ValueError):
            hydrostatic_external_pressure_pa(float("nan"), 0.0)

    def test_pipe_circumferential_stress_distribution_matches_signed_closed_form(self):
        import math
        do = self.profile["outer_diameter_m"]
        t = self.profile["wall_thickness_m"]
        di = do - 2.0 * t
        area = math.pi / 4.0 * (do**2 - di**2)
        inertia = math.pi / 64.0 * (do**4 - di**4)
        axial, my, mz = 42000.0, 85000.0, -63000.0
        p_int, p_ext = 1.1e6, 0.2e6
        count = 720
        result = pipe_circumferential_stress_distribution(
            self.profile, axial, my, mz, p_int, p_ext, count
        )
        self.assertEqual(len(result["stations"]), count)
        for row in result["stations"]:
            expected = (
                axial / area
                + my * row["z_m"] / inertia
                + mz * row["y_m"] / inertia
                + (p_int - p_ext) * (do - t) / (4.0 * t)
            )
            self.assertAlmostEqual(
                row["sigma_longitudinal_Pa"], expected,
                delta=max(1.0, abs(expected) * 1e-12),
            )
        self.assertGreater(result["max_tensile_longitudinal_stress_Pa"], 0.0)
        self.assertLess(result["max_compressive_longitudinal_stress_Pa"], 0.0)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
        self.assertIn("NOT_CODE_CHECK", result["classification"])

    def test_pipe_circumferential_normal_stress_only_von_mises_matches_closed_form(self):
        import math
        axial, my, mz = 42000.0, 85000.0, -63000.0
        p_int, p_ext = 1.1e6, 0.2e6
        result = pipe_circumferential_stress_distribution(
            self.profile, axial, my, mz, p_int, p_ext, station_count=360
        )
        do = self.profile["outer_diameter_m"]
        t = self.profile["wall_thickness_m"]
        di = do - 2.0 * t
        area = math.pi / 4.0 * (do**2 - di**2)
        inertia = math.pi / 64.0 * (do**4 - di**4)
        hoop = (p_int - p_ext) * (do - t) / (2.0 * t)
        values = []
        for row in result["stations"]:
            sigma_x = (
                axial / area
                + my * row["z_m"] / inertia
                + mz * row["y_m"] / inertia
                + (p_int - p_ext) * (do - t) / (4.0 * t)
            )
            expected = math.sqrt(sigma_x**2 + hoop**2 - sigma_x * hoop)
            self.assertAlmostEqual(
                row["von_mises_normal_stress_only_Pa"], expected,
                delta=max(1.0, expected * 1e-12),
            )
            values.append(expected)
        self.assertAlmostEqual(
            result["max_von_mises_normal_stress_only_Pa"], max(values),
            delta=1e-8,
        )
        self.assertIn(
            "local shear concentrations",
            " ".join(result["limitations"]),
        )
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_pipe_circumferential_shear_flow_closes_transverse_force_and_torque(self):
        import math
        vy, vz, torque = 12500.0, -8300.0, 47000.0
        count = 720
        result = pipe_circumferential_stress_distribution(
            self.profile, Vy_N=vy, Vz_N=vz, T_Nm=torque,
            station_count=count,
        )
        radius = (self.profile["outer_diameter_m"] - self.profile["wall_thickness_m"]) / 2.0
        thickness = self.profile["wall_thickness_m"]
        dtheta = 2.0 * math.pi / count
        force_y = sum(
            -row["tau_total_Pa"] * math.sin(row["theta_rad"])
            * thickness * radius * dtheta
            for row in result["stations"]
        )
        force_z = sum(
            row["tau_total_Pa"] * math.cos(row["theta_rad"])
            * thickness * radius * dtheta
            for row in result["stations"]
        )
        recovered_torque = sum(
            row["tau_total_Pa"] * thickness * radius**2 * dtheta
            for row in result["stations"]
        )
        self.assertAlmostEqual(force_y, vy, delta=abs(vy) * 1e-10)
        self.assertAlmostEqual(force_z, vz, delta=abs(vz) * 1e-10)
        self.assertAlmostEqual(recovered_torque, torque, delta=abs(torque) * 1e-10)
        self.assertGreater(result["max_von_mises_with_pipe_shear_Pa"], 0.0)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_pipe_circumferential_stress_extrema_converge_with_station_count(self):
        import math
        from engineering_validation.geometry.fem_frame import section_properties
        do = self.profile["outer_diameter_m"]
        area = section_properties(self.profile)["area_m2"]
        inertia = section_properties(self.profile)["Iy_m4"]
        axial, my, mz = 42000.0, 85000.0, -63000.0
        exact_center = axial / area
        exact_radius = math.hypot(my * (do / 2.0) / inertia,
                                 mz * (do / 2.0) / inertia)
        exact_max = exact_center + exact_radius
        exact_min = exact_center - exact_radius
        errors = []
        for count in (72, 144, 288, 576):
            result = pipe_circumferential_stress_distribution(
                self.profile, axial, my, mz, station_count=count
            )
            errors.append((
                abs(result["max_tensile_longitudinal_stress_Pa"] - exact_max),
                abs(result["max_compressive_longitudinal_stress_Pa"] - exact_min),
            ))
        for previous, current in zip(errors, errors[1:]):
            self.assertLessEqual(current[0], previous[0] + 1e-8)
            self.assertLessEqual(current[1], previous[1] + 1e-8)
        # Uniform angular sampling has a second-order extremum error. At 576
        # points the absolute error is about 0.4 kPa for this ~35 MPa stress
        # radius; use a scale-aware 2e-5 relative bound rather than an
        # arbitrary 1 Pa threshold that would require tens of thousands of
        # angular samples.
        relative_tolerance = 2e-5
        self.assertLess(errors[-1][0] / exact_radius, relative_tolerance)
        self.assertLess(errors[-1][1] / exact_radius, relative_tolerance)

    def test_pipe_circumferential_stress_is_uniform_without_bending(self):
        result = pipe_circumferential_stress_distribution(
            self.profile, axial_force_N=25000.0,
            internal_pressure_pa=0.8e6, external_pressure_pa=0.1e6,
            station_count=144,
        )
        values = [row["sigma_longitudinal_Pa"] for row in result["stations"]]
        self.assertLess(max(values) - min(values), 1e-8)
        self.assertEqual(result["max_tensile_station_index"], 0)
        self.assertEqual(result["max_compressive_station_index"], 0)

    def test_pipe_circumferential_stress_distribution_reverses_bending_when_moment_sign_reverses(self):
        positive = pipe_circumferential_stress_distribution(
            self.profile, My_Nm=5000.0, station_count=360
        )
        negative = pipe_circumferential_stress_distribution(
            self.profile, My_Nm=-5000.0, station_count=360
        )
        for a, b in zip(positive["stations"], negative["stations"]):
            self.assertAlmostEqual(
                a["sigma_longitudinal_Pa"], -b["sigma_longitudinal_Pa"],
                delta=1e-6,
            )

    def test_pipe_circumferential_stress_distribution_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            pipe_circumferential_stress_distribution(
                {"section_shape": "BOX"}, station_count=72
            )
        with self.assertRaises(ValueError):
            pipe_circumferential_stress_distribution(
                self.profile, station_count=7
            )
        with self.assertRaises(ValueError):
            pipe_circumferential_stress_distribution(
                self.profile, My_Nm=float("nan")
            )

    def test_pipe_combined_screen_reports_external_pressure_as_negative_net_pressure(self):
        # Pressures are entered as non-negative magnitudes; external pressure
        # is carried separately and subtracted from internal pressure.
        result = combined_load_interaction_screen(
            self.profile, self.member["material_properties"],
            {"external_pressure_pa": 2.0e6},
        )
        self.assertLess(result["net_internal_pressure_Pa"], 0.0)
        self.assertLess(result["hoop_normal_stress_Pa"], 0.0)
        self.assertLess(result["longitudinal_normal_stress_Pa"], 0.0)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_effective_length_factor_must_be_finite_and_positive(self):
        for factor in (0.0, -1.0, float("inf"), float("nan")):
            with self.subTest(factor=factor):
                with self.assertRaises(ValueError):
                    mechanics_member_screen(
                        self.member, self.profile, {},
                        effective_length_factor=factor,
                    )

    def test_mechanics_screening_flexure_sum_uses_both_elastic_section_moduli(self):
        from engineering_validation.geometry.fem_frame import section_properties
        props = section_properties(self.profile)
        fy = self.profile["fy_mpa"] * 1e6
        sy = props["Iy_m4"] / (self.profile["outer_diameter_m"] / 2.0)
        sz = props["Iz_m4"] / (self.profile["outer_diameter_m"] / 2.0)
        my, mz = 12000.0, 7000.0
        result = mechanics_member_screen(
            self.member, self.profile, {"My_Nm": my, "Mz_Nm": mz}
        )
        expected = my / (fy * sy) + mz / (fy * sz)
        self.assertAlmostEqual(
            result["flexure_elastic_yield_ratio_sum"], expected,
            delta=abs(expected) * 1e-12,
        )
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")



    def test_pipe_circumferential_shear_sign_reversal_preserves_vm_and_reverses_shear(self):
        base = pipe_circumferential_stress_distribution(
            self.profile, axial_force_N=25000.0, My_Nm=12000.0, Mz_Nm=-9000.0,
            internal_pressure_pa=0.8e6, external_pressure_pa=0.1e6,
            station_count=144, Vy_N=12345.0, Vz_N=-6789.0, T_Nm=4567.0,
        )
        reversed_result = pipe_circumferential_stress_distribution(
            self.profile, axial_force_N=25000.0, My_Nm=12000.0, Mz_Nm=-9000.0,
            internal_pressure_pa=0.8e6, external_pressure_pa=0.1e6,
            station_count=144, Vy_N=-12345.0, Vz_N=6789.0, T_Nm=-4567.0,
        )
        for original, reversed_row in zip(base["stations"], reversed_result["stations"]):
            self.assertAlmostEqual(
                reversed_row["tau_transverse_Pa"], -original["tau_transverse_Pa"],
                delta=max(1e-10, abs(original["tau_transverse_Pa"]) * 1e-12),
            )
            self.assertAlmostEqual(
                reversed_row["tau_torsion_Pa"], -original["tau_torsion_Pa"],
                delta=max(1e-10, abs(original["tau_torsion_Pa"]) * 1e-12),
            )
            self.assertAlmostEqual(
                reversed_row["tau_total_Pa"], -original["tau_total_Pa"],
                delta=max(1e-10, abs(original["tau_total_Pa"]) * 1e-12),
            )
            self.assertAlmostEqual(
                reversed_row["von_mises_with_pipe_shear_Pa"],
                original["von_mises_with_pipe_shear_Pa"],
                delta=max(1e-8, original["von_mises_with_pipe_shear_Pa"] * 1e-12),
            )
        self.assertAlmostEqual(
            reversed_result["max_von_mises_with_pipe_shear_Pa"],
            base["max_von_mises_with_pipe_shear_Pa"],
            delta=base["max_von_mises_with_pipe_shear_Pa"] * 1e-12,
        )
        self.assertEqual(base["engineering_status"], "REVIEW REQUIRED")

    def test_pipe_transverse_shear_angular_sampling_converges_to_closed_form(self):
        import math
        vy, vz = 12345.0, -6789.0
        mean_radius = (self.profile["outer_diameter_m"] - self.profile["wall_thickness_m"]) / 2.0
        thickness = self.profile["wall_thickness_m"]
        exact_peak = math.hypot(vy, vz) / (math.pi * mean_radius * thickness)
        errors = []
        for count in (16, 32, 64, 128, 256):
            result = pipe_circumferential_stress_distribution(
                self.profile, station_count=count, Vy_N=vy, Vz_N=vz,
            )
            sampled_peak = result["max_abs_transverse_shear_Pa"]
            errors.append(exact_peak - sampled_peak)
            self.assertLessEqual(sampled_peak, exact_peak * (1.0 + 1e-12))
            self.assertGreaterEqual(sampled_peak, 0.0)
        for previous, current in zip(errors, errors[1:]):
            self.assertLessEqual(current, previous + 1e-10)
        self.assertLess(errors[-1] / exact_peak, 1e-4)

    def test_pipe_combined_actions_match_independent_circumferential_benchmark(self):
        import math

        # Independent thin-wall/annulus reference calculation. Inputs exercise
        # axial force, biaxial bending, both transverse shears, torsion and
        # differential internal/external pressure simultaneously.
        do = self.profile["outer_diameter_m"]
        thickness = self.profile["wall_thickness_m"]
        di = do - 2.0 * thickness
        area = math.pi * (do**2 - di**2) / 4.0
        inertia = math.pi * (do**4 - di**4) / 64.0
        mean_radius = (do - thickness) / 2.0
        mean_diameter = 2.0 * mean_radius
        enclosed_area = math.pi * mean_radius**2

        axial = 35000.0
        my = 22000.0
        mz = -16000.0
        vy = 12000.0
        vz = -9000.0
        torque = 8000.0
        pressure_internal = 1.4e6
        pressure_external = 0.35e6
        net_pressure = pressure_internal - pressure_external
        count = 720

        result = pipe_circumferential_stress_distribution(
            self.profile,
            axial_force_N=axial,
            My_Nm=my,
            Mz_Nm=mz,
            Vy_N=vy,
            Vz_N=vz,
            T_Nm=torque,
            internal_pressure_pa=pressure_internal,
            external_pressure_pa=pressure_external,
            station_count=count,
        )

        pressure_longitudinal = net_pressure * mean_diameter / (4.0 * thickness)
        hoop = net_pressure * mean_diameter / (2.0 * thickness)
        torsion_shear = torque / (2.0 * enclosed_area * thickness)
        reference_vm = []
        reference_longitudinal = []
        for index in range(count):
            theta = 2.0 * math.pi * index / count
            y = do / 2.0 * math.cos(theta)
            z = do / 2.0 * math.sin(theta)
            sigma_x = (
                axial / area + my * z / inertia + mz * y / inertia
                + pressure_longitudinal
            )
            tau_v = (vz * math.cos(theta) - vy * math.sin(theta)) / (
                math.pi * mean_radius * thickness
            )
            tau = tau_v + torsion_shear
            vm = math.sqrt(
                sigma_x**2 + hoop**2 - sigma_x * hoop + 3.0 * tau**2
            )
            row = result["stations"][index]
            self.assertAlmostEqual(row["sigma_longitudinal_Pa"], sigma_x, delta=1e-7)
            self.assertAlmostEqual(row["sigma_hoop_Pa"], hoop, delta=1e-7)
            self.assertAlmostEqual(row["tau_transverse_Pa"], tau_v, delta=1e-7)
            self.assertAlmostEqual(row["tau_torsion_Pa"], torsion_shear, delta=1e-7)
            self.assertAlmostEqual(row["tau_total_Pa"], tau, delta=1e-7)
            self.assertAlmostEqual(
                row["von_mises_with_pipe_shear_Pa"], vm, delta=1e-6
            )
            reference_vm.append(vm)
            reference_longitudinal.append(sigma_x)

        self.assertAlmostEqual(
            result["max_von_mises_with_pipe_shear_Pa"],
            max(reference_vm),
            delta=1e-6,
        )
        self.assertAlmostEqual(
            result["max_tensile_longitudinal_stress_Pa"],
            max(reference_longitudinal),
            delta=1e-7,
        )
        self.assertAlmostEqual(
            result["max_compressive_longitudinal_stress_Pa"],
            min(reference_longitudinal),
            delta=1e-7,
        )

        # Dense angular reference independently bounds the discretized peak.
        dense_peak = 0.0
        dense_count = 20000
        for index in range(dense_count):
            theta = 2.0 * math.pi * (index + 0.5) / dense_count
            y = do / 2.0 * math.cos(theta)
            z = do / 2.0 * math.sin(theta)
            sigma_x = (
                axial / area + my * z / inertia + mz * y / inertia
                + pressure_longitudinal
            )
            tau = (
                (vz * math.cos(theta) - vy * math.sin(theta))
                / (math.pi * mean_radius * thickness)
                + torsion_shear
            )
            dense_vm = math.sqrt(
                sigma_x**2 + hoop**2 - sigma_x * hoop + 3.0 * tau**2
            )
            dense_peak = max(dense_peak, dense_vm)
        sampled_peak = result["max_von_mises_with_pipe_shear_Pa"]
        self.assertLessEqual(sampled_peak, dense_peak * (1.0 + 1e-12))
        self.assertLess((dense_peak - sampled_peak) / dense_peak, 2e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

if __name__ == "__main__":
    unittest.main()
