"""Explicit private-reference guard; task 02 supplies the regression checks."""
import os
from pathlib import Path

import pytest


def pytest_configure(config):
    root = os.environ.get("MR_POC_ROOT")
    if not root or not Path(root).is_dir():
        raise pytest.UsageError(
            "qv3 reference unavailable: set MR_POC_ROOT to the unchanged POC checkout"
        )
