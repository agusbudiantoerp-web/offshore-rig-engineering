import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "engineering_validation" / "reviewed_notebooks"


def notebook_code(path):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    return "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook.get("cells", [])
        if cell.get("cell_type") == "code"
    ), notebook


class ReviewedNotebookPatchTests(unittest.TestCase):
    def test_all_reviewed_notebook_code_cells_parse_as_python(self):
        for path in sorted(REVIEWED.glob("*.ipynb")):
            notebook = json.loads(path.read_text(encoding="utf-8"))
            for index, cell in enumerate(notebook.get("cells", [])):
                if cell.get("cell_type") == "code":
                    source = "".join(cell.get("source", []))
                    # Ignore IPython line magics; they are notebook directives, not Python syntax.
                    source = "\n".join(
                        line for line in source.splitlines()
                        if not line.lstrip().startswith(("%", "!"))
                    )
                    with self.subTest(notebook=path.name, cell=index):
                        ast.parse(source, filename=f"{path.name}:cell-{index}")

    def test_fixed_leg_reviewed_copy_uses_current_time_and_derived_modal_frequencies(self):
        code, notebook = notebook_code(REVIEWED / "fixed_leg_platform_reviewed.ipynb")
        self.assertIn("w*q_(-(d-l2), t_, Nc, Dc", code)
        self.assertIn("omega_d1 = omega1_n * np.sqrt(1 - zeta1**2)", code)
        self.assertIn("omega_d2 = omega2_n * np.sqrt(1 - zeta2**2)", code)
        self.assertIn("X=x1.hstack(x2)", code)
        self.assertNotIn("2.7026, 2.7060", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))


    def test_fixed_leg_reviewed_copy_uses_bracketed_dispersion_solver(self):
        code, notebook = notebook_code(REVIEWED / "fixed_leg_platform_reviewed.ipynb")
        self.assertIn("solve_wave_number(T, d, g)", code)
        self.assertIn("_dispersion_residual", code)
        self.assertNotIn("fsolve( wavelength, 100)", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_davit_reviewed_copy_has_static_preflight_without_execution_outputs(self):
        code, notebook = notebook_code(REVIEWED / "davit_lift_v2_reviewed.ipynb")
        self.assertIn("Final davit load shares must sum to one.", code)
        self.assertIn("Clamp spacings must be positive", code)
        self.assertIn("touchdown restraint capacity must be finite and positive", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))



    def test_nonlinear_pipelay_reviewed_models_guard_mesh_and_pipe_domains(self):
        for name in ("malahy_pipelay_v3_reviewed.ipynb", "malahy_pipelay_3D_v2_reviewed.ipynb"):
            with self.subTest(notebook=name):
                code, notebook = notebook_code(REVIEWED / name)
                self.assertIn("nodes_xyb must contain at least two", code)
                self.assertIn("Stress-free finite-element lengths must be finite and positive.", code)
                self.assertIn("Pipe geometry, stiffness, mass and drag coefficient", code)
                self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
                self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))






    def test_single_vessel_tandem_reviewed_copy_checks_integrators_and_passivity_screen(self):
        code, notebook = notebook_code(REVIEWED / "tandem_lift_single_vessel_reviewed.ipynb")
        self.assertIn("if not sol.success", code)
        self.assertIn("if (not sol2.success", code)
        self.assertIn("if best is None:", code)
        self.assertIn("passive_on_grid", code)
        self.assertNotIn("Bhat(A,B,C,w).min()/Bhat(A,B,C,w).max()", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_robotic_pipelay_reviewed_copies_check_solvers_and_use_nonuniform_dt(self):
        for name in ("robotic_pipe_v8a_reviewed.ipynb", "robotic_pipe_v8b_stinger_reviewed.ipynb"):
            with self.subTest(notebook=name):
                code, notebook = notebook_code(REVIEWED / name)
                self.assertIn("root_ier != 1", code)
                self.assertIn("if not us.success:", code)
                self.assertIn("dt_steps = np.diff(t_)", code)
                self.assertIn("dt_steps[:, None, None]", code)
                self.assertNotIn("dt=max_t/us_.shape[0]", code)
                self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
                self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_pde_reviewed_copy_requires_static_and_dynamic_solver_completion(self):
        code, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        self.assertIn("if not root_.success", code)
        self.assertIn("if not us_.success", code)
        self.assertIn("did not reach the requested final time", code)
        self.assertIn("# + f7", code)
        self.assertIn("# g_eta", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_otec_reviewed_copy_uses_exact_final_step_and_preserves_top_boundary_term(self):
        code, notebook = notebook_code(REVIEWED / "otec_cold_water_pipe_reviewed.ipynb")
        self.assertIn("t = np.r_[t, T]", code)
        self.assertIn("dt_j = t[j+1]-t[j]", code)
        self.assertIn("K[:, 0]*u0[0]", code)
        self.assertIn("m < 3", code)
        self.assertIn("this is not a stability proof", code)
        self.assertNotIn("Stable: bounded response", code)
        self.assertNotIn("n = int(round(T/dt))", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_ar_reviewed_copy_caps_continuation_step_and_validates_mesh(self):
        code, notebook = notebook_code(REVIEWED / "pipelay_initiation_AR_2d_reviewed.ipynb")
        self.assertIn("direction*min(dp_max, abs(dp)*1.5)", code)
        self.assertIn("dp_max <= 0 or tol <= 0", code)
        self.assertIn("Each line element must have one finite positive stress-free length.", code)
        self.assertIn("Pipe pay-out scale must be finite and positive.", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_nonlinear_pipelay_2d_integrator_reports_failure_and_hits_exact_end_time(self):
        code, notebook = notebook_code(REVIEWED / "malahy_pipelay_v3_reviewed.ipynb")
        self.assertIn("dt = min(h, t_end-t)", code)
        self.assertIn("hist['completed'] = False", code)
        self.assertIn("hist['failure_time'] = t_next", code)
        self.assertNotIn("nsteps = int(round(t_end/h))", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_nonlinear_pipelay_3d_integrator_reports_failure_and_hits_exact_end_time(self):
        code, notebook = notebook_code(REVIEWED / "malahy_pipelay_3D_v2_reviewed.ipynb")
        self.assertIn("dt = min(h, t_end-t)", code)
        self.assertIn("hist['completed'] = False", code)
        self.assertIn("hist['failure_time'] = t_next", code)
        self.assertNotIn("nsteps = int(round(t_end/h))", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_two_vessel_reviewed_copy_rejects_singular_share_and_rope_angle(self):
        code, notebook = notebook_code(REVIEWED / "tandem_lift_two_vessels_reviewed.ipynb")
        self.assertIn("if not 0.0 < share < 1.0:", code)
        self.assertIn("if abs(theta) >= np.pi/2:", code)
        self.assertIn("must be a finite three-component vector", code)
        self.assertIn("if not sol.success", code)
        self.assertIn("if (not sol2.success", code)
        self.assertIn("passive_on_grid", code)
        self.assertIn("No radiation state-space fit converged", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_jackup_reviewed_copy_uses_explicit_height_basis_and_mass_density(self):
        code, notebook = notebook_code(REVIEWED / "three_legged_jackup_rig_reviewed.ipynb")
        self.assertIn("Hs_m = 15", code)
        self.assertIn("B = 3.11/Hs_m**2", code)
        self.assertIn("(rho_g/g)*D**2", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))


    def test_davit_reviewed_copy_rejects_non_finite_nonlinear_solver_outputs(self):
        code, notebook = notebook_code(REVIEWED / "davit_lift_v2_reviewed.ipynb")
        self.assertIn("not np.isfinite(z).all() or not np.isfinite(resid(z)).all()", code)
        self.assertIn("np.isfinite(sol.x).all()", code)
        self.assertIn("np.isfinite(sol.y).all()", code)
        self.assertIn("np.isfinite(sol.p).all()", code)
        self.assertIn("np.isfinite(sol.rms_residuals).all()", code)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))



    def test_pde_reviewed_copy_documents_exact_contact_and_restoring_load_paths(self):
        code, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        static = next(
            "".join(c.get("source", [])) for c in notebook["cells"]
            if c.get("cell_type") == "code" and "def static_solution(" in "".join(c.get("source", []))
        )
        dynamic = next(
            "".join(c.get("source", [])) for c in notebook["cells"]
            if c.get("cell_type") == "code" and "def dynamic_func(" in "".join(c.get("source", []))
        )
        self.assertIn("res_f7 = integrate.fixed_quad", static)
        self.assertIn("f7.append(np.zeros(6))", static)
        self.assertIn("# + f7", static)
        self.assertIn("res_f7 = integrate.fixed_quad", dynamic)
        self.assertIn("f7.append(np.zeros(6))", dynamic)
        self.assertIn("# + f7", dynamic)
        self.assertIn("g_eta = T.G@eta", static)
        self.assertIn("# g_eta", static)
        self.assertIn("g_eta = T.G @ eta", dynamic)
        self.assertIn("F_body = (\n                    g_eta", dynamic)
        warning = next(
            "".join(c.get("source", [])) for c in notebook["cells"]
            if c.get("cell_type") == "markdown" and c.get("id") == "pde-audit-warning"
        )
        self.assertIn("only at node `j == 0`", warning)
        self.assertIn("This does not add distributed contact", warning)
        self.assertIn("not a coupled static vessel-plus-pipe hydrostatic equilibrium", warning)
        self.assertIn("dynamic vessel `eta` is zero at the initial dynamic state", warning)
        self.assertIn("negative of the static equilibrium residual", warning)
        self.assertIn("Do not describe the static/dynamic `eta` reference shift alone as a defect", warning)
        self.assertTrue(all(c.get("execution_count") is None for c in notebook["cells"] if c["cell_type"] == "code"))
        self.assertTrue(all(not c.get("outputs") for c in notebook["cells"] if c["cell_type"] == "code"))

    def test_pde_seabed_sign_audit_is_grounded_in_coordinate_and_gravity_sources(self):
        _, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        code_cells = [
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        ]
        gravity = next(source for source in code_cells if "fe_g = np.array" in source)
        contact = next(source for source in code_cells if "def sigma(" in source)
        catenary = next(source for source in code_cells if "def catenary_z(" in source)
        self.assertIn("[0,0, -mp*9.81]", gravity)
        self.assertIn("result = - k0 * e3", contact)
        self.assertIn("return a * (np.cosh(x / a) - 1.0)", catenary)
        self.assertIn("z0 = catenary_z(x0, w, Tx)", catenary)

    def test_pde_dynamic_lower_endpoint_enforces_source_clamped_boundary(self):
        _, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        code_cells = [
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        ]
        imports = next(source for source in code_cells if "from engineering_validation.pde_boundary_conditions" in source)
        dynamic = next(source for source in code_cells if "def dynamic_func(" in source)
        self.assertIn("enforce_fixed_node_derivative", imports)
        self.assertIn("return enforce_fixed_node_derivative(ans, N, node_index=0)", dynamic)
        self.assertIn("u(0,t)=0", " ".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "markdown"
        ))


    def test_pde_pipe_mass_parameter_is_shared_by_inertia_and_gravity(self):
        _, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        code_cells = [
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        ]
        inputs = next(source for source in code_cells if "mp = 125.90" in source)
        gravity = next(source for source in code_cells if "fe_g = np.array" in source)
        translational_mass = next(source for source in code_cells if "def fun1(" in source)
        inertia_1 = next(source for source in code_cells if "I1=(1/2)*mp" in source)
        inertia_2 = next(source for source in code_cells if "I2 = (1/12)*mp" in source)
        self.assertIn("submerged pipe weight", inputs)
        self.assertIn("[0,0, -mp*9.81]", gravity)
        self.assertIn("A=mp*1/2*(1-x_int)*1/2*(1+x_int)*np.identity(3)", translational_mass)
        self.assertIn("I1=(1/2)*mp", inertia_1)
        self.assertIn("I2 = (1/12)*mp", inertia_2)
        self.assertIn("I3 = I2", inertia_2)
        self.assertTrue(all(
            cell.get("execution_count") is None and not cell.get("outputs")
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        ))

    def test_pde_static_vessel_boundary_is_labeled_as_prescribed_surge_wrench(self):
        _, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        static = next(
            "".join(c.get("source", [])) for c in notebook["cells"]
            if c.get("cell_type") == "code" and "def static_solution(" in "".join(c.get("source", []))
        )
        self.assertIn("F_body = (\n                # g_eta", static)
        self.assertIn("np.array([Fx_0, 0, 0, 0, 0, 0])", static)


    def test_pde_dynamic_seabed_contact_is_assembled_but_excluded_from_acceleration_residual(self):
        _, notebook = notebook_code(REVIEWED / "pde_pipe_v33c_reviewed.ipynb")
        dynamic = next(
            "".join(c.get("source", [])) for c in notebook["cells"]
            if c.get("cell_type") == "code" and "def dynamic_func(" in "".join(c.get("source", []))
        )
        contact_assembly = dynamic.index("res_f7 = integrate.fixed_quad")
        contact_storage = dynamic.index("f7.append(res_f7)", contact_assembly)
        residual = dynamic.index("f_sum = -(")
        self.assertLess(contact_assembly, contact_storage)
        self.assertLess(contact_storage, residual)
        residual_expression = dynamic[residual:dynamic.index("X_raw =", residual)]
        active_residual_expression = "\n".join(
            line.split("#", 1)[0] for line in residual_expression.splitlines()
        )
        self.assertNotIn("f7", active_residual_expression)
        self.assertIn("# + f7", residual_expression)
        self.assertTrue(all(
            cell.get("execution_count") is None and not cell.get("outputs")
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        ))

if __name__ == "__main__":
    unittest.main()
