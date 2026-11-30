"""Check compiler setup from a workspace containing a nested Search Loop checkout."""

import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BindingTest(unittest.TestCase):
    def test_pinned_settings_and_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            checkout = workspace / "search loop"
            shutil.copytree(ROOT / "artifacts", checkout / "artifacts")
            shutil.copytree(ROOT / "docs", checkout / "docs")
            settings = workspace / "local.toml"
            settings.write_text("""\
[roots]
SEARCH_LOOP_ROOT = "search loop"
EXP_ROOT = "experiments"
RAW_ROOT = "raw_logs"
TOOL_ROOT = "tools"
PROMPT_ROOT = "prompts"

[models]
Arch-Analyzer = { model = "planner-fixture", effort = "high" }
Analyzer = { model = "analysis-fixture", effort = "high" }
Power-Implementer = { model = "build-fixture", effort = "high" }
Implementer = { model = "build-fixture", effort = "medium" }
Monitor = { model = "monitor-fixture", effort = "medium" }
""")
            cmd = [sys.executable, "-B", "search loop/artifacts/compile/bind_roles.py",
                   "local.toml", "experiments/demo/agents/v_01"]
            misplaced = "campaigns/demo/agents/v_01"
            result = subprocess.run([*cmd[:-1], misplaced], cwd=workspace, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("EXP_ROOT", result.stderr)
            self.assertFalse((workspace / misplaced).exists())
            crew = workspace / cmd[-1]
            digest = hashlib.sha256(settings.read_bytes()).hexdigest()
            for attempt in range(2):
                result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout.strip(), digest)
            bundle = crew / "bindings"
            self.assertEqual((bundle / "settings.toml").read_bytes(), settings.read_bytes())
            expected = {
                "Compile-Planner": ("planner-fixture", "high"),
                "Compile-Implementer": ("build-fixture", "high"),
                "Main": ("monitor-fixture", "medium"),
                "search-scheduler": ("analysis-fixture", "high"),
                "solution-planner": ("analysis-fixture", "high"),
                "solution-implementer": ("build-fixture", "medium"),
                "solution-executor": ("monitor-fixture", "medium"),
            }
            for name, pair in expected.items():
                spec = tomllib.loads((bundle / f"{name}.toml").read_text())
                self.assertEqual((spec["model"], spec["model_reasoning_effort"]), pair)
                instructions = spec["developer_instructions"]
                self.assertNotRegex(instructions, r"<[A-Z_]+_ROOT>")
                for path in re.findall(r"\]\(<([^>]+)>\)", instructions):
                    self.assertTrue(Path(path.partition("#")[0]).exists(), path)
            self.assertIn("experiments/<session_id>/runner/",
                          (bundle / "Compile-Planner.toml").read_text())
            before = {p.name: p.read_bytes() for p in bundle.iterdir()}
            settings.write_text(settings.read_text().replace('planner-fixture', 'revised'))
            result = subprocess.run(cmd, cwd=workspace, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(before, {p.name: p.read_bytes() for p in bundle.iterdir()})
