"""The examples directory is first on sys.path for direct script runs."""

import os
import subprocess
import sys
from pathlib import Path


def test_quick_start_imports_as_script():
    examples = Path(__file__).resolve().parents[1] / "examples"
    # Load the example without calling main, so CI needs no server or token.
    env = os.environ.copy()
    env.pop("PYTHONSAFEPATH", None)
    subprocess.run(
        [sys.executable, "-B", "-c", "import basic, api_collections"],
        cwd=examples,
        env=env,
        check=True,
        timeout=30,
    )
