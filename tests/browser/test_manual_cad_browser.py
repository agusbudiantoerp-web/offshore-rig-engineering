"""Real Chromium browser smoke for local Streamlit 3D CAD click events.

The test emits Plotly click events inside the local component iframe and verifies
the Streamlit app updates the CAD model and publishes its canonical handoff.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
import unittest

from playwright.sync_api import sync_playwright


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

    def _plotly_component_frame(self, expected_mode):
        deadline = time.time() + 45
        while time.time() < deadline:
            for frame in self.page.frames:
                if frame == self.page.main_frame:
                    continue
                try:
                    state = frame.evaluate(
                        """() => {
                            const gd = document.querySelector('.js-plotly-plot');
                            return {
                                ready: window.__cadPlotReady === true,
                                traceNames: gd ? gd.data.map(trace => trace.name) : []
                            };
                        }"""
                    )
                    names = state["traceNames"]
                    mode_ready = (
                        "Snap points" in names if expected_mode == "Place node"
                        else "Nodes" in names and "Snap points" not in names
                    )
                    if frame.locator(".js-plotly-plot").count() and state["ready"] and mode_ready:
                        return frame
                except Exception:
                    continue
            time.sleep(0.25)
        self.fail(f"CAD Plotly chart did not render the expected {expected_mode!r} trace state.")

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

        self.page.get_by_text("Connect elements", exact=True).click()
        self._emit_plotly_click(0, 0, 0.0, 0.0, 0.0, "Connect elements")
        self.page.get_by_text("Selected connection nodes: N_MAN_001", exact=True).wait_for(timeout=30000)
        self._emit_plotly_click(0, 1, 0.0, 0.0, 2.0, "Connect elements")
        self.page.get_by_role("button", name="Create element between selected nodes").click()
        self.page.get_by_text("CAD state: 2 nodes · 1 elements", exact=True).wait_for(timeout=30000)
        self.page.get_by_text("Selected connection nodes: Click the first node, then the second node.", exact=True).wait_for(timeout=30000)

        # The canonical publish control is enabled only after geometry and
        # per-member assignment validation both pass.
        publish = self.page.get_by_role("button", name="Publish assigned model to shared geometry register")
        publish.wait_for(timeout=30000)
        self.assertTrue(publish.is_enabled(), "CAD model did not pass publish preflight.")
        publish.click()
        self.page.get_by_text("Assigned model published", exact=False).wait_for(timeout=30000)


if __name__ == "__main__":
    unittest.main()
