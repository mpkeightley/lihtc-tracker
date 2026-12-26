"""pytest configuration for pipeline/tests/.

pipeline/ isn't installed as a package (no setup.py / pyproject.toml) -- it's
just run as scripts. So `import clean` and `import fetch` from a test file
need pipeline/ on sys.path first. pytest automatically imports conftest.py
before collecting tests in this directory, which makes this the natural spot
for that one-time setup rather than repeating it at the top of every test
file.
"""

import sys
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))
