"""Exercise compiled launcher copies from an isolated workspace root."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


TEMPLATE = Path(__file__).resolve().parents[1] / "artifacts/runtime/launch.py"
HOST = """
import json
from time import time_ns
from uuid import uuid4

def verify_binding(crew):
    if not (crew / 'registered').exists():
        raise SystemExit('unregistered crew')
    if (crew / 'missing-result').exists():
        return None
    return [] if (crew / 'ready').exists() else ['runner unavailable']

def open_primary(crew, action, goal):
    receipt = crew / 'receipt'
    if not receipt.exists():
        if action == 'resume':
            raise SystemExit('no primary to resume')
        receipt.write_text(json.dumps([str(uuid4()), time_ns()]))
    print(json.dumps([json.loads(receipt.read_text()), goal]))
    return 0
"""


class LauncherTest(unittest.TestCase):
    def test_compiled_crews(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            identities = []
            for session, version in [('alpha', 'v_01'), ('beta', 'v_02')]:
                crew = root / 'campaigns' / session / 'agents' / version
                host = crew / 'host'
                host.mkdir(parents=True)
                script = shutil.copy(TEMPLATE, host)
                (host / 'campaign_host.py').write_text(HOST)
                goal = f'Launch Main for {session} {version}.'
                (crew / 'main-start.md').write_text(goal + '\n')

                def run(action, error=None, status=0):
                    result = subprocess.run(
                        [sys.executable, '-B', Path(script).relative_to(root), action],
                        cwd=root, capture_output=True, text=True,
                    )
                    if error:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(error, result.stderr)
                    else:
                        self.assertEqual(result.returncode, status, result.stderr)
                    return result.stdout

                run('start', 'unregistered crew')
                (crew / 'registered').touch()
                self.assertEqual(json.loads(run('check', status=1)),
                                 {'ready': False, 'blockers': ['runner unavailable']})
                run('start', 'runner unavailable')
                run('resume', 'runner unavailable')
                self.assertFalse((crew / 'receipt').exists())
                (crew / 'missing-result').touch()
                run('check', 'must return a list')
                (crew / 'missing-result').unlink()
                (crew / 'ready').touch()
                self.assertEqual(json.loads(run('check')), {'ready': True, 'blockers': []})
                run('resume', 'no primary to resume')
                self.assertFalse((crew / 'receipt').exists())
                first = json.loads(run('start'))
                self.assertEqual(first[1], goal)
                self.assertEqual(json.loads(run('start')), first)
                self.assertEqual(json.loads(run('resume')), first)
                identities.append(first[0][0])
            self.assertNotEqual(*identities)
