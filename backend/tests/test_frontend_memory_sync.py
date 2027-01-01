import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("node"), "Node.js is required for frontend behavior tests")
class FrontendMemorySyncTests(unittest.TestCase):
    def test_memory_sync_regressions(self):
        result = subprocess.run(
            ["node", "--test", str(ROOT / "web" / "tests" / "memory-sync.test.js")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=(result.stdout + "\n" + result.stderr)[-6000:],
        )


if __name__ == "__main__":
    unittest.main()
