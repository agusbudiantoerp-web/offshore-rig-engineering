"""Real Chromium browser smoke for local Streamlit 3D CAD click events.

The test observes iframe creation/load/detach lifecycle, scrolls the CAD component
into view (Streamlit may defer off-screen component loading), then emits Plotly
click events and verifies canonical geometry publication.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
import unittest

from playwright.sync_api import expect, sync_playwright


APP = "ocean_intella/quacking_dolphin/app.py"
BASE = "http://127.0.0.1:8501"


class ManualCadBrowserInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.process = subprocess.Popen(
            [
                sys.executable, "-m", "streamlit", "run", APP,
                "--server.headless", "true",
                "--server.port", "8501",
                "--browser.gatherUsageStats", "false",
            ],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        deadline = time.time() + 120
        while time.time() < deadline:
            if cls.process.poll() is not None:
                output = cls.process.stdout.read() if cls.process.stdout else ""
                raise RuntimeError(f"Streamlit exited early:\n{output}")
            try:
                with urllib.request.urlopen(BASE + "/_stcore/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(1)
        else:
            raise RuntimeError("Streamlit did not become healthy within 120 seconds.")

        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)
        cls.page = cls.browser.new_page(viewport={"width": 1600, "height": 1200})
        cls.browser_diagnostics = {
            "console": [], "page_errors": [], "failed_requests": [],
            "frame_events": [], "iframe_lifecycle": [],
        }
        cls.page.add_init_script("""(() => {
            window.__cadIframeLifecycle = [];
            const record = (kind, iframe) => {
                const item = {
                    kind, time: performance.now(),
                    title: iframe?.title || "",
                    src: iframe?.getAttribute("src") || "",
                    connected: Boolean(iframe?.isConnected)
                };
                window.__cadIframeLifecycle.push(item);
            };
            const observe = () => {
                if (!document.documentElement || window.__cadIframeObserver) return;
                window.__cadIframeObserver = new MutationObserver((records) => {
                    for (const mutation of records) {
                        for (const node of mutation.addedNodes) {
                            if (node.nodeType !== 1) continue;
                            if (node.tagName === "IFRAME") record("added", node);
                            node.querySelectorAll?.("iframe").forEach((frame) => record("added", frame));
                        }
                        for (const node of mutation.removedNodes) {
                            if (node.nodeType !== 1) continue;
                            if (node.tagName === "IFRAME") record("removed", node);
                            node.querySelectorAll?.("iframe").forEach((frame) => record("removed", frame));
                        }
                    }
                });
                window.__cadIframeObserver.observe(document.documentElement, {
                    childList: true, subtree: true
                });
                document.addEventListener("load", (event) => {
                    if (event.target?.tagName === "IFRAME") record("loaded", event.target);
                }, true);
            };
            observe();
            document.addEventListener("DOMContentLoaded", observe, {once:true});
        })()""")
        cls.page.on("console", lambda msg: cls.browser_diagnostics["console"].append(
            {"type": msg.type, "text": msg.text}
        ) if msg.type == "error" else None)
        cls.page.on("pageerror", lambda error: cls.browser_diagnostics["page_errors"].append(str(error)))
        cls.page.on("requestfailed", lambda request: cls.browser_diagnostics["failed_requests"].append(
            {"url": request.url, "failure": request.failure}
        ))
        cls.page.on("frameattached", lambda frame: cls.browser_diagnostics["frame_events"].append(
            {"event": "attached", "url": frame.url}
        ))
        cls.page.on("framedetached", lambda frame: cls.browser_diagnostics["frame_events"].append(
            {"event": "detached", "url": frame.url}
        ))
        cls.page.on("framenavigated", lambda frame: cls.browser_diagnostics["frame_events"].append(
            {"event": "navigated", "url": frame.url}
        ))
        cls.page.add_init_script("""
            (() => {
              const state = window.__cadLifecycleDiagnostics = {
                messages: [], iframeEvents: [], mutations: []
              };
              window.addEventListener("message", (event) => {
                const data = event.data || {};
                if (typeof data.type === "string" && data.type.startsWith("streamlit:")) {
                  state.messages.push({type: data.type, at: Date.now(), origin: event.origin});
                }
              }, true);
              const describe = (node) => ({
                tag: node.tagName, title: node.getAttribute("title"),
                src: node.getAttribute("src"), className: String(node.className || ""),
                connected: node.isConnected
              });
              const observe = () => {
                const root = document.documentElement;
                if (!root) return;
                new MutationObserver((records) => {
                  for (const record of records) {
                    for (const node of record.addedNodes) {
                      if (node.nodeType === 1) {
                        if (node.tagName === "IFRAME") state.iframeEvents.push({kind:"added", ...describe(node), at:Date.now()});
                        node.querySelectorAll?.("iframe").forEach(frame => state.iframeEvents.push({kind:"added-descendant", ...describe(frame), at:Date.now()}));
                      }
                    }
                    for (const node of record.removedNodes) {
                      if (node.nodeType === 1 && node.tagName === "IFRAME") state.iframeEvents.push({kind:"removed", ...describe(node), at:Date.now()});
                    }
                  }
                }).observe(root, {childList:true, subtree:true});
              };
              if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", observe, {once:true});
              else observe();
            })();
        """)
        cls.page.goto(BASE, wait_until="domcontentloaded", timeout=90000)
        cls.page.get_by_role("link", name="Open Main Structure Model Builder").click(timeout=90000)
        cls.page.get_by_text("3D CAD Workspace", exact=False).wait_for(timeout=90000)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "browser"):
            cls.browser.close()
        if hasattr(cls, "playwright"):
            cls.playwright.stop()
        if hasattr(cls, "process"):
            cls.process.terminate()
            try:
                cls.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                cls.process.kill()
                cls.process.wait(timeout=5)

    def _iframe_dom_snapshot(self):
        return self.page.locator("iframe").evaluate_all("""frames => frames.map((frame) => {
            const rect = frame.getBoundingClientRect();
            return {
                title: frame.title,
                src: frame.getAttribute("src") || "",
                loading: frame.loading || "",
                connected: frame.isConnected,
                width: Math.round(rect.width),
                height: Math.round(rect.height),
                top: Math.round(rect.top),
                bottom: Math.round(rect.bottom),
                parent: frame.parentElement?.tagName || ""
            };
        })""")

    def _plotly_component_frame(self, expected_mode):
        deadline = time.time() + 60
        diagnostics = []
        while time.time() < deadline:
            # Force off-screen Streamlit component iframes into the viewport.
            # This triggers loading when the browser defers iframe navigation.
            iframe_locator = self.page.locator("iframe")
            try:
                iframe_count = iframe_locator.count()
                for index in range(iframe_count):
                    iframe_locator.nth(index).evaluate(
                        "(frame) => frame.scrollIntoView({block:'center', inline:'nearest'})"
                    )
            except Exception as exc:
                diagnostics.append({"dom_scroll_error": str(exc)})

            for frame in self.page.frames:
                if frame == self.page.main_frame:
                    continue
                try:
                    count = frame.locator(".js-plotly-plot").count()
                    state = frame.evaluate(
                        "() => ({ready:window.__cadPlotReady === true, mode:window.__cadPlotMode || '', body:document.body.innerText.slice(0,180)})"
                    )
                    diagnostics.append({"url": frame.url, "graphs": count, **state})
                    if count and state["ready"] and state["mode"] == expected_mode:
                        return frame
                except Exception as exc:
                    diagnostics.append({"url": frame.url, "frame_error": str(exc)})
            time.sleep(0.25)

        try:
            self.browser_diagnostics["iframe_lifecycle"] = self.page.evaluate(
                "() => window.__cadIframeLifecycle || []"
            )
        except Exception as exc:
            self.browser_diagnostics["iframe_lifecycle"] = [{"snapshot_error": str(exc)}]
        dom_snapshot = self._iframe_dom_snapshot()
        if not dom_snapshot:
            lifecycle_state = "IFRAME_NOT_CREATED"
        elif not any(item.get("connected") for item in dom_snapshot):
            lifecycle_state = "IFRAME_DETACHED"
        elif not self.browser_diagnostics["frame_events"]:
            lifecycle_state = "IFRAME_CREATED_BUT_NOT_ATTACHED_TO_BROWSING_CONTEXT"
        else:
            lifecycle_state = "IFRAME_PRESENT_BUT_COMPONENT_NOT_READY"
        self.fail(
            f"{lifecycle_state}: CAD Plotly chart did not render mode {expected_mode!r}. "
            f"Frame diagnostics: {diagnostics[-10:]}; iframe DOM: {dom_snapshot}; "
            f"lifecycle events: {self.browser_diagnostics['iframe_lifecycle'][-20:]}; "
            f"frame events: {self.browser_diagnostics['frame_events'][-20:]}; "
            f"main page text: {self.page.locator('body').inner_text()[:1200]}; "
            f"browser diagnostics: {self.browser_diagnostics}"
        )

    def _emit_plotly_click(self, curve_number, point_number, x, y, z, mode):
        frame = self._plotly_component_frame(mode)
        result = frame.evaluate(
            """({curveNumber, pointNumber, x, y, z}) => {
                const gd = document.querySelector('.js-plotly-plot');
                if (!gd || typeof gd.emit !== 'function') {
                    return {ok:false, reason:'CAD Plotly click event emitter unavailable'};
                }
                gd.emit('plotly_click', {points:[{
                    curveNumber, pointNumber, pointIndex:pointNumber, x, y, z
                }]});
                return {ok:true};
            }""",
            {
                "curveNumber": curve_number, "pointNumber": point_number,
                "x": x, "y": y, "z": z,
            },
        )
        self.assertTrue(result["ok"], result.get("reason"))

    def test_place_two_nodes_connect_element_and_publish(self):
        # Default CAD tool is Place node; the first snap point is (0,0,0).
        self._emit_plotly_click(0, 0, 0.0, 0.0, 0.0, "Place node")
        self.page.get_by_text("CAD state: 1 nodes · 0 elements", exact=True).wait_for(timeout=30000)

        # With the default 2 m snap spacing, snap point #1 is (0,0,2).
        self._emit_plotly_click(0, 1, 0.0, 0.0, 2.0, "Place node")
        self.page.get_by_text("CAD state: 2 nodes · 0 elements", exact=True).wait_for(timeout=30000)

        cad_menu = self.page.get_by_role("combobox", name="CAD menu")
        cad_menu.click()
        cad_menu.fill("Element")
        cad_menu.press("Enter")
        self.assertEqual(cad_menu.input_value(), "Element · Connect nodes")
        self._emit_plotly_click(0, 0, 0.0, 0.0, 0.0, "Connect elements")
        self.page.get_by_text("Selected connection nodes: N_MAN_001", exact=True).wait_for(timeout=30000)
        self._emit_plotly_click(0, 1, 0.0, 0.0, 2.0, "Connect elements")
        self.page.get_by_role("button", name="Create element between selected nodes").click()
        self.page.get_by_text("CAD state: 2 nodes · 1 elements", exact=True).wait_for(timeout=30000)
        self.page.get_by_text("Selected connection nodes: Click the first node, then the second node.", exact=True).wait_for(timeout=30000)

        # Confirm the CAD page exposes topology diagnostics for the manually
        # created model. This two-node/one-member case has no shared junction.
        diagnostics = self.page.locator("details").filter(
            has_text="Member junction topology diagnostics"
        ).locator("summary")
        diagnostics.wait_for(state="visible", timeout=15000)
        diagnostics.click()
        self.page.get_by_text("Shared joints", exact=True).wait_for(timeout=15000)
        self.page.get_by_text("Near-coincident pairs", exact=True).wait_for(timeout=15000)
        self.page.get_by_text("Isolated joints", exact=True).wait_for(timeout=15000)
        self.page.get_by_text("Topology diagnostics only.", exact=False).wait_for(timeout=15000)

        publish = self.page.get_by_role("button", name="Publish assigned model to shared geometry register")
        publish.wait_for(timeout=30000)
        # Streamlit may briefly disable controls while the preceding rerun settles.
        expect(publish).to_be_enabled(timeout=30000)
        publish.click()
        self.page.get_by_text("Assigned model published", exact=False).wait_for(timeout=30000)

        # Export the published model, then import that exact file into the active
        # session and verify that geometry can be read back without identity loss.
        with self.page.expect_download(timeout=30000) as download_info:
            self.page.get_by_role("button", name="Export canonical assigned model JSON").click()
        download = download_info.value
        exported_path = download.path()
        self.assertIsNotNone(exported_path)
        import json
        with open(exported_path, "r", encoding="utf-8") as stream:
            exported = json.load(stream)
        self.assertEqual(exported["record_type"], "main_structure_model")
        self.assertEqual(len(exported["joints"]), 2)
        self.assertEqual(len(exported["members"]), 1)
        self.assertEqual(exported["members"][0]["member_id"], "E_MAN_001")

        # Target the canonical-model uploader by its Streamlit container rather
        # than the first file input on the page (other widgets may add inputs).
        uploader = self.page.locator('div[data-testid="stFileUploader"] input[type="file"]').first
        with open(exported_path, "rb") as stream:
            exported_bytes = stream.read()
        uploader.set_input_files({
            "name": "canonical-roundtrip.json",
            "mimeType": "application/json",
            "buffer": exported_bytes,
        })
        import_button = self.page.get_by_role("button", name="Validate and load imported model")
        expect(import_button).to_be_enabled(timeout=15000)
        import_button.click()
        import_success = self.page.get_by_text("Canonical model JSON passed validation", exact=False)
        import_blocked = self.page.get_by_text("Canonical model import blocked", exact=False)
        try:
            import_success.or_(import_blocked).wait_for(timeout=30000)
        except Exception as exc:
            self.fail(
                "Canonical JSON import produced neither success nor validation error. "
                f"Page text: {self.page.locator('body').inner_text()[:6000]}; "
                f"browser diagnostics: {self.browser_diagnostics}; "
                f"wait error: {exc}"
            )
        if import_blocked.is_visible():
            self.fail(
                "Canonical JSON import was explicitly blocked. "
                f"Page text: {self.page.locator('body').inner_text()[:6000]}"
            )
        self.page.get_by_text("CAD state: 2 nodes · 1 elements", exact=True).wait_for(timeout=30000)
        self.page.get_by_text("E_MAN_001", exact=False).first.wait_for(timeout=30000)

        # A second publish after import must reproduce the shared geometry handoff.
        republish = self.page.get_by_role("button", name="Publish assigned model to shared geometry register")
        expect(republish).to_be_enabled(timeout=30000)
        republish.click()
        self.page.get_by_text("Assigned model published", exact=False).wait_for(timeout=30000)

        # Continue in the same Streamlit session to exercise FEM restraints and
        # equivalent-static seismic nodal-load generation through the browser.
        self.page.get_by_role("link", name="Load Cases & Response").click(timeout=30000)
        # The page renders numbered subheaders, not bare section labels.
        # Assert the visible heading text as authored by the FEM page.
        self.page.get_by_text("1 · Support restraints", exact=True).wait_for(timeout=30000)
        self.page.get_by_text("2 · Load case definition", exact=True).wait_for(timeout=30000)

        # The first row is the fixed base joint. Select all six explicitly
        # labelled translational/rotational restraint controls; leave the top
        # joint completely free and verify the accessible checkbox state.
        restraint_names = [
            f"N_MAN_001 · {dof}" for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")
        ]
        expect(self.page.get_by_role("checkbox")).to_have_count(12, timeout=15000)
        for name in restraint_names:
            checkbox = self.page.get_by_role("checkbox", name=name)
            # Streamlit's React-Aria checkbox wraps the input with a label and
            # horizontal layout overlay. Focus + Space uses the accessible
            # keyboard interaction without a pointer hit-test on that overlay.
            checkbox.focus()
            checkbox.press("Space")
            expect(checkbox).to_be_checked()
        for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ"):
            expect(self.page.get_by_role("checkbox", name=f"N_MAN_002 · {dof}")).not_to_be_checked()

        # Add an equivalent-static seismic case; this creates lumped nodal
        # forces at both member ends before the FEM solve.
        kind = self.page.get_by_role("combobox", name="Type")
        kind.click()
        kind.fill("SEISMIC")
        kind.press("Enter")
        self.page.get_by_label("Load case ID").fill("SEISMIC_BROWSER_01")
        self.page.get_by_label("Ground acceleration m/s²").fill("2")
        self.page.get_by_label("Seismic X").fill("1")
        self.page.get_by_label("Seismic Y").fill("0")
        self.page.get_by_label("Seismic Z").fill("0")
        self.page.get_by_role("button", name="Add / replace load case").click()
        self.page.get_by_text("Load case added.", exact=True).wait_for(timeout=30000)

        # Add a second load case using the new six-component manual nodal
        # action interface. Apply a global X force at the free upper joint.
        self.page.get_by_label("Load case ID").fill("MANUAL_NODAL_BROWSER_01")
        self.page.get_by_text(
            "Manual nodal actions · FX/FY/FZ (N), MX/MY/MZ (N·m)", exact=True
        ).click()
        self.page.get_by_role("spinbutton", name="N_MAN_002 FX (N)").fill("12500")
        self.page.get_by_role("button", name="Add / replace load case").click()
        self.page.get_by_text("Load case added.", exact=True).wait_for(timeout=30000)

        self.page.get_by_role("button", name="Assemble FEM and solve all load cases").click()
        self.page.get_by_text("Load cases solved.", exact=True).wait_for(timeout=30000)
        # Assert the explicit accessible solved-case status, rather than
        # relying on virtualized dataframe/gridcell text in the DOM.
        solved_summary = self.page.get_by_text("Solved load cases:", exact=False)
        solved_summary.wait_for(timeout=30000)
        expect(solved_summary).to_contain_text("SEISMIC_BROWSER_01")
        expect(solved_summary).to_contain_text("MANUAL_NODAL_BROWSER_01")

    def test_z_generate_tapered_jacket_and_publish_to_fem(self):
        # Return to the builder after the preceding manual-CAD/FEM browser test.
        self.page.goto(BASE, wait_until="domcontentloaded", timeout=90000)
        self.page.get_by_role("link", name="Open Main Structure Model Builder").click(timeout=90000)
        self.page.get_by_text("Canonical model JSON import", exact=True).wait_for(timeout=30000)

        self.page.locator('label').filter(has_text="Template structure").click(force=True)
        template = self.page.get_by_role("combobox", name="Structure template")
        template.click()
        template.fill("Fixed jacket (4-leg, tapered)")
        template.press("Enter")
        expect(self.page.get_by_role("spinbutton", name="Top leg spacing X (m)")).to_be_visible()
        self.page.get_by_role("spinbutton", name="Top leg spacing X (m)").fill("8")
        self.page.get_by_role("spinbutton", name="Top leg spacing Y (m)").fill("6")
        self.page.get_by_role("spinbutton", name="Bay spacing X (m)").fill("12")
        self.page.get_by_role("spinbutton", name="Bay spacing Y (m)").fill("10")
        self.page.get_by_role("spinbutton", name="Total height (m)").fill("24")
        self.page.get_by_role("spinbutton", name="Vertical bays").fill("3")
        self.page.get_by_role("button", name="Generate template model").click()

        self.page.get_by_text("Geometry and member assignment input checks passed. This is not design acceptance.", exact=True).wait_for(timeout=30000)
        # Exercise the actual solid-display selector on the generated tapered jacket.
        display = self.page.get_by_role("combobox", name="Display mode")
        # Streamlit's BaseWeb selectbox is a searchable combobox; filling the
        # visible input selects the exact label reliably without depending on
        # popup-only ARIA option nodes that are not exposed in headless Chromium.
        display.click()
        display.fill("Section Solid")
        display.press("ArrowDown")
        display.press("Enter")
        expect(display).to_have_value("Section Solid · PIPE / BOX dimensions")
        self.page.get_by_text(
            "Section-solid preview: 40/40 members rendered as meshes.", exact=True
        ).wait_for(timeout=30000)
        # The page can contain more than one Plotly graph. Inspect every graph
        # and wait for the generated structure preview, not an unrelated first
        # graph that may still be showing an earlier wireframe.
        self.page.wait_for_function(
            """() => Array.from(document.querySelectorAll('.js-plotly-plot')).some(graph => {
                const traces = graph._fullData || graph.data || [];
                return traces.filter(trace => trace.type === 'mesh3d').length === 40;
            })""",
            timeout=30000,
        )
        mesh_counts = self.page.locator(".js-plotly-plot").evaluate_all(
            """graphs => graphs.map(graph =>
                (graph._fullData || graph.data || []).filter(trace => trace.type === 'mesh3d').length
            )"""
        )
        self.assertIn(
            40, mesh_counts,
            f"Section Solid must render one mesh for every tapered-jacket member; graph mesh counts: {mesh_counts}",
        )

        publish = self.page.get_by_role("button", name="Publish assigned model to shared geometry register")
        expect(publish).to_be_enabled(timeout=30000)
        publish.click()
        self.page.get_by_text(
            "Assigned model published to shared Geometry Builder session and canonical FEM handoff record.",
            exact=True,
        ).wait_for(timeout=30000)

        with self.page.expect_download(timeout=30000) as download_info:
            self.page.get_by_role("button", name="Export canonical assigned model JSON").click()
        exported_path = download_info.value.path()
        self.assertIsNotNone(exported_path)
        import json
        with open(exported_path, "r", encoding="utf-8") as stream:
            exported = json.load(stream)
        self.assertEqual(exported["record_type"], "main_structure_model")
        self.assertEqual(exported["model_source"], "TEMPLATE: Fixed jacket (4-leg, tapered)")
        self.assertEqual(len(exported["joints"]), 16)
        self.assertEqual(len(exported["members"]), 40)
        by_id = {row["joint_id"]: row for row in exported["joints"]}
        self.assertAlmostEqual(by_id["N_0_0_0"]["x_m"], 0.0)
        self.assertAlmostEqual(by_id["N_0_0_1"]["x_m"], 12.0)
        self.assertAlmostEqual(by_id["N_3_0_0"]["x_m"], 2.0)
        self.assertAlmostEqual(by_id["N_3_0_1"]["x_m"], 10.0)
        self.assertAlmostEqual(by_id["N_0_1_0"]["y_m"], 10.0)
        self.assertAlmostEqual(by_id["N_3_1_0"]["y_m"], 8.0)
        self.assertEqual(exported["fem_handoff"]["status"], "INPUTS_ASSIGNED_NOT_SOLVED")
        self.assertEqual(exported["engineering_status"], "REVIEW REQUIRED")

        # Verify the same published canonical geometry is visible to the FEM page.
        self.page.get_by_role("link", name="Load Cases & Response").click(timeout=30000)
        self.page.get_by_text("1 · Support restraints", exact=True).wait_for(timeout=30000)
        self.page.get_by_role("checkbox", name="N_0_0_0 · UX").wait_for(timeout=30000)
        self.page.get_by_role("checkbox", name="N_3_1_1 · RZ").wait_for(timeout=30000)


    def test_zz_fabrication_page_suggests_breakdown_and_generates_preliminary_boq(self):
        fabrication_link = self.page.get_by_role("link", name="Sub-Assembly & Fabrication BOQ")
        fabrication_link.wait_for(state="visible", timeout=30000)
        fabrication_link.click()
        self.page.get_by_text("Sub-Assembly & Fabrication BOQ", exact=True).wait_for(timeout=30000)

        suggestion_button = self.page.get_by_role("button", name="Generate automatic breakdown suggestion")
        try:
            suggestion_button.wait_for(state="visible", timeout=15000)
        except Exception as exc:
            self.fail(
                "Fabrication workspace did not render its assembly suggestion control. "
                f"Visible page text: {self.page.locator('body').inner_text()[:8000]}; "
                f"browser diagnostics: {self.browser_diagnostics}; wait error: {exc}"
            )
        suggestion_button.click()
        self.page.get_by_text("source members assigned by suggestion", exact=False).wait_for(timeout=30000)
        self.page.get_by_role(
            "button", name="Apply suggested breakdown (replace current assignments)"
        ).click()

        # Select a concrete suggested assembly so the dimensioned SVG drawing
        # action is exercised rather than only the all-members preview.
        assembly_selector = self.page.get_by_role("combobox", name="Assembly to isolate")
        # Suggested assembly IDs have a stable AUTO- prefix. Use the
        # searchable Streamlit combobox input instead of relying on popup
        # role=option nodes, which are not exposed consistently in Chromium.
        assembly_selector.click()
        assembly_selector.fill("AUTO-")
        # Filling a BaseWeb combobox sets its search query; it does not by
        # itself commit a selectbox value. Move onto the first filtered option
        # and commit it, then reject the uncommitted query string.
        assembly_selector.press("ArrowDown")
        assembly_selector.press("Enter")
        selected_assembly = assembly_selector.input_value()
        self.assertTrue(
            selected_assembly.startswith("AUTO-") and selected_assembly != "AUTO-",
            f"Expected a committed concrete suggested assembly, got {selected_assembly!r}",
        )
        expect(assembly_selector).to_have_value(selected_assembly)
        svg_button = self.page.get_by_role(
            "button", name="Download 3-view sub-assembly arrangement (SVG)"
        )
        svg_button.wait_for(state="visible", timeout=30000)
        with self.page.expect_download(timeout=30000) as svg_download_info:
            svg_button.click()
        svg_path = svg_download_info.value.path()
        self.assertIsNotNone(svg_path)
        with open(svg_path, "r", encoding="utf-8") as stream:
            svg_text = stream.read()
        self.assertIn("<svg", svg_text)
        self.assertIn("FRONT ELEVATION", svg_text)
        self.assertIn("SIDE ELEVATION", svg_text)
        self.assertIn("MEMBER / MATERIAL SCHEDULE", svg_text)
        self.assertIn("NOT FOR FABRICATION", svg_text)
        self.assertIn("REVIEW REQUIRED", svg_text)

        self.page.get_by_role("button", name="Generate assembly schedule & BOQ").click()
        self.page.get_by_text("PRELIMINARY · REVIEW REQUIRED", exact=False).wait_for(timeout=30000)
        self.page.get_by_role("button", name="Download BOQ CSV").wait_for(state="visible", timeout=30000)
        self.page.get_by_role("button", name="Download member schedule CSV").wait_for(state="visible", timeout=30000)

        # Verify the actual XLSX payload, not merely that a download button exists.
        xlsx_button = self.page.get_by_role(
            "button", name="Download four-sheet preliminary BOQ (Excel)"
        )
        xlsx_button.wait_for(state="visible", timeout=30000)
        with self.page.expect_download(timeout=30000) as xlsx_download_info:
            xlsx_button.click()
        xlsx_path = xlsx_download_info.value.path()
        self.assertIsNotNone(xlsx_path)
        from io import BytesIO
        from openpyxl import load_workbook
        with open(xlsx_path, "rb") as stream:
            xlsx_payload = stream.read()
        self.assertEqual(xlsx_payload[:4], bytes.fromhex("504b0304"), "XLSX download must be a ZIP/OOXML payload.")
        workbook = load_workbook(BytesIO(xlsx_payload), read_only=True, data_only=True)
        self.assertEqual(workbook.sheetnames, [
            "Assembly Register", "Member Schedule", "Material BOQ", "Calculation Basis"
        ])
        basis_rows = list(workbook["Calculation Basis"].iter_rows(values_only=True))
        basis = {row[0]: row[1] for row in basis_rows[1:] if row and row[0] is not None}
        self.assertEqual(basis.get("Status"), "REVIEW REQUIRED")
        self.assertEqual(len(basis.get("Source model SHA-256", "")), 64)
        self.assertTrue(all(ch in "0123456789abcdef" for ch in basis["Source model SHA-256"]))
        self.assertIn("bevel", basis.get("Excluded quantities", ""))
        workbook.close()


if __name__ == "__main__":
    unittest.main()
