"""ACE acceptance tests for `031-paint` (`D:/autostack/auto-paint`).

Exercises the real `auto-ui-tool --internal-vm-exec-ace` package lane:
- painting tools, undo/redo, fill, eraser, clear/new
- save/load roundtrip via storage + corrupt ApplySnap recovery
- empty export_path guard + real async `.await` SVG export to disk
- multi-instance state isolation and negative `AUTO_UI_ENGINE=vm` refusal
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_ENTRY = REPO_ROOT / "src" / "front" / "app.at"
DEFAULT_TOOL = pathlib.Path(
    r"D:\autostack\plan-artifacts\plan-064\auto-os\build\debug\auto-ui-tool.exe"
)


def resolve_tool_bin() -> pathlib.Path:
    env_bin = os.environ.get("AUTO_UI_ACE_BIN") or os.environ.get("AUTO_UI_TOOL_BIN")
    if env_bin:
        p = pathlib.Path(env_bin)
        if not p.is_file():
            raise FileNotFoundError(f"AUTO_UI_TOOL_BIN not found: {p}")
        return p
    if DEFAULT_TOOL.is_file():
        return DEFAULT_TOOL
    raise FileNotFoundError(
        f"auto-ui-tool.exe not found at {DEFAULT_TOOL}; set AUTO_UI_TOOL_BIN"
    )


def package_states(ev: dict, instance: int = 0) -> dict:
    sessions = ev.get("sessions") or []
    if not sessions:
        raise AssertionError("evidence missing sessions")
    pkg = sessions[0].get("package_states") or []
    if instance >= len(pkg):
        raise AssertionError(f"missing package_states[{instance}] (len={len(pkg)})")
    return dict(pkg[instance])


def run_ace_paint(
    *,
    script: str = "",
    hold_ms: int = 15000,
    min_frames: int = 4,
    tick_ms: int = 50,
    instances: int = 1,
    engine: str = "ace",
    expect_ok: bool = True,
) -> tuple[subprocess.CompletedProcess[str], dict | None]:
    tool = resolve_tool_bin()
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-paint-ace-"))
    ev_path = tmp_dir / "evidence.json"
    try:
        env = os.environ.copy()
        env["AUTO_UI_ENGINE"] = engine
        env["AUTO_UI_EVIDENCE_PATH"] = str(ev_path)
        env["AUTO_UI_HOLD_MS"] = str(hold_ms)
        env["AUTO_UI_MIN_FRAMES"] = str(min_frames)
        env["AUTO_UI_TICK_INTERVAL_MS"] = str(tick_ms)
        env["AUTO_UI_INSTANCES"] = str(instances)
        if script:
            env["AUTO_UI_SCRIPT"] = script
        else:
            env.pop("AUTO_UI_SCRIPT", None)

        res = subprocess.run(
            [str(tool), "--internal-vm-exec-ace", str(APP_ENTRY)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        ev = (
            json.loads(ev_path.read_text(encoding="utf-8"))
            if ev_path.is_file()
            else None
        )
        if expect_ok:
            if res.returncode != 0:
                raise AssertionError(
                    f"auto-ui-tool exited {res.returncode}\nstderr:\n{res.stderr}"
                )
            if ev is None:
                raise AssertionError(f"evidence file missing\nstderr:\n{res.stderr}")
            if ev.get("engine") != "package":
                raise AssertionError(
                    f"expected engine=='package', got {ev.get('engine')!r}"
                )
            if ev.get("errors"):
                raise AssertionError(f"unexpected ACE errors: {ev['errors']!r}")
        return res, ev
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


class PaintAceAcceptanceTests(unittest.TestCase):
    def test_durable_pixels_undo_bad_load_and_legacy_restore(self) -> None:
        from unittest.mock import patch
        from xml.etree import ElementTree

        def run(*actions: str) -> dict:
            _, ev = run_ace_paint(
                script=",".join(f"{4*i}:send:0:{op}" for i, op in enumerate(actions, 1)),
                min_frames=4 * len(actions) + 8,
            )
            return package_states(ev)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = root / "paint.json"
            svg = root / "画布 1.svg"
            expected = ["#ef4444"] + ["#ffffff"] * 255
            with patch.dict(os.environ, {"AUTO_VM_STORAGE_FILE": str(path)}):
                self.assertEqual(
                    run("SetCur:#ef4444", "Paint:0", "Paint:255", "Undo", "Save")["status"],
                    "saved",
                )
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(
                    data["paint.project.v2"].split("|"), ["PAINT-V2", "16", "16", *expected]
                )
                reopened = run("Load", f"SetPath:{svg}", "Export")
                self.assertEqual(reopened["status"], "exported")
                cells = list(ElementTree.parse(svg).getroot())
                self.assertEqual(len(cells), 2)
                self.assertEqual(cells[0].get("fill"), "#ffffff")
                self.assertEqual(cells[1].attrib, dict(x="0", y="0", width="1", height="1", fill="#ef4444"))
                self.assertEqual(run("Load", f"SetPath:{root}", "Export")["status"], "export failed")
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["paint.project.v2"], data["paint.project.v2"])

                data["paint.project.v2"] = data["paint.project.v2"][:-7] + "#invalid"
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(run("Paint:17", "Load")["status"], "bad save data")
                run("Paint:17", "Load", f"SetPath:{svg}", "Export")
                cells = list(ElementTree.parse(svg).getroot())
                self.assertEqual(len(cells), 2)
                self.assertEqual(cells[1].attrib, dict(x="1", y="1", width="1", height="1", fill="#111827"))

                legacy = "|".join(f" bg-[{c}] " for c in expected)
                path.write_text(json.dumps({"paint.canvas.v1": legacy}), encoding="utf-8")
                self.assertEqual(run("Load")["status"], "loaded v1")
                run("Load", "Save")
                migrated = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(migrated["paint.project.v2"].split("|")[3:], expected)
                self.assertEqual(migrated["paint.canvas.v1"], legacy)

    def test_01_paint_tools_undo_redo_and_clear(self) -> None:
        """Paint pixels, undo/redo, switch tools (fill/eraser), and clear/new."""
        _, ev_paint = run_ace_paint(
            script=(
                "4:send:0:SetCur:#ef4444,"
                "8:send:0:Paint:0,"
                "12:send:0:Paint:1,"
                "16:send:0:Undo,"
                "20:send:0:Redo,"
                "24:send:0:SetTool:fill"
            ),
            hold_ms=15000,
            min_frames=26,
            tick_ms=50,
        )
        assert ev_paint is not None
        st = package_states(ev_paint)
        self.assertEqual(st["cur"], "#ef4444")
        self.assertEqual(st["tool"], "fill")
        self.assertEqual(st["saved"], "0")

        _, ev_clear = run_ace_paint(
            script=(
                "4:send:0:SetCur:#22c55e,"
                "8:send:0:SetTool:eraser,"
                "12:send:0:Paint:0,"
                "16:send:0:Clear,"
                "20:send:0:New"
            ),
            hold_ms=15000,
            min_frames=22,
            tick_ms=50,
        )
        assert ev_clear is not None
        st_c = package_states(ev_clear)
        self.assertEqual(st_c["tool"], "eraser")
        self.assertEqual(st_c["status"], "new canvas")

    def test_02_save_load_and_bad_snap_recovery(self) -> None:
        """Save/Load roundtrip via storage and bad ApplySnap rejection."""
        _, ev = run_ace_paint(
            script=(
                "4:send:0:SetCur:#ef4444,"
                "8:send:0:Paint:0,"
                "12:send:0:Save,"
                "16:send:0:Clear,"
                "20:send:0:Load"
            ),
            hold_ms=15000,
            min_frames=22,
            tick_ms=50,
        )
        assert ev is not None
        st = package_states(ev)
        self.assertEqual(st["saved"], "1")
        self.assertEqual(st["status"], "loaded")

        _, ev_bad = run_ace_paint(
            script="4:send:0:ApplySnap:CORRUPT_DATA",
            hold_ms=15000,
            min_frames=8,
            tick_ms=50,
        )
        assert ev_bad is not None
        st_bad = package_states(ev_bad)
        self.assertNotEqual(st_bad["status"], "loaded")

    def test_03_export_svg_and_empty_path_recovery(self) -> None:
        """Empty export_path guard and real async `.await` SVG file export."""
        _, ev_empty = run_ace_paint(
            script="4:send:0:Export",
            hold_ms=15000,
            min_frames=8,
            tick_ms=50,
        )
        assert ev_empty is not None
        self.assertEqual(package_states(ev_empty)["status"], "export: path required")

        out_dir = pathlib.Path(tempfile.mkdtemp(prefix="auto-paint-svg-"))
        self.addCleanup(lambda: shutil.rmtree(out_dir, ignore_errors=True))
        svg_path = out_dir / "out.svg"
        _, ev_ok = run_ace_paint(
            script=(
                "4:send:0:SetCur:#ef4444,"
                "8:send:0:Paint:0,"
                f"12:send:0:SetPath:{svg_path},"
                "18:send:0:Export"
            ),
            hold_ms=15000,
            min_frames=24,
            tick_ms=80,
        )
        assert ev_ok is not None
        st_ok = package_states(ev_ok)
        self.assertEqual(st_ok["status"], "exported")
        self.assertTrue(svg_path.is_file(), f"missing exported SVG at {svg_path}")
        content = svg_path.read_text(encoding="utf-8")
        self.assertIn("<svg", content)
        self.assertIn("#ef4444", content)

    def test_04_multi_instance_isolation_and_negative_vm_rejected(self) -> None:
        """Two instances isolate tool/cur/saved, and AUTO_UI_ENGINE=vm is rejected."""
        _, ev = run_ace_paint(
            instances=2,
            script=(
                "4:send:0:SetCur:#ef4444,"
                "8:send:0:SetTool:fill,"
                "12:send:0:Paint:0"
            ),
            hold_ms=15000,
            min_frames=16,
            tick_ms=50,
        )
        assert ev is not None
        st0 = package_states(ev, 0)
        st1 = package_states(ev, 1)
        self.assertEqual(st0["cur"], "#ef4444")
        self.assertEqual(st0["tool"], "fill")
        self.assertEqual(st0["saved"], "0")
        self.assertEqual(st1["cur"], "#111827")
        self.assertEqual(st1["tool"], "pencil")
        self.assertEqual(st1["saved"], "1")

        res_vm, _ = run_ace_paint(
            engine="vm",
            hold_ms=5000,
            min_frames=2,
            expect_ok=False,
        )
        self.assertNotEqual(res_vm.returncode, 0)


if __name__ == "__main__":
    unittest.main()
