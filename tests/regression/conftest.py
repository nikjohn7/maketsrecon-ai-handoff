"""Private regression gate; every test depends on verified in-place inputs."""
import os
from pathlib import Path
import tempfile

import pytest


from tests.qv3_support import REPO, ReferenceUnavailable, safe_scratch_base, verify_reference


@pytest.fixture(scope="session", autouse=True)
def qv3():
    try:
        return verify_reference(os.environ.get("MR_POC_ROOT"))
    except ReferenceUnavailable as exc:
        pytest.fail(str(exc), pytrace=False)


@pytest.fixture(autouse=True)
def no_models_or_network(qv3, monkeypatch):
    from marketsrecon import llm
    import requests

    def forbidden(*args, **kwargs):
        pytest.fail("regression checks must not call models or the network")

    monkeypatch.setattr(llm, "call", forbidden)
    monkeypatch.setattr(llm, "call_parsed", forbidden)
    monkeypatch.setattr(llm, "_default_runner", forbidden)
    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)


@pytest.fixture
def scratch(qv3):
    # Prefer /private/tmp; otherwise use the system temp directory, checked externally.
    # TemporaryDirectory removes even failed replay outputs at fixture teardown.
    with tempfile.TemporaryDirectory(prefix="mr-qv3-", dir=safe_scratch_base(qv3)) as name:
        path = Path(name).resolve()
        assert not path.is_relative_to(REPO) and not path.is_relative_to(qv3)
        yield path
