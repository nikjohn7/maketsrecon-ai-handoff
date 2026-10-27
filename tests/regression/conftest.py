"""Private regression gate; every test depends on verified in-place inputs."""
import os
from pathlib import Path
import tempfile

import pytest


from tests.qv3_support import REPO, ReferenceUnavailable, verify_reference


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
    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)


@pytest.fixture
def scratch(qv3):
    # Explicit external base, independent of TMPDIR and pytest --basetemp.
    # TemporaryDirectory removes even failed replay outputs at fixture teardown.
    with tempfile.TemporaryDirectory(prefix="mr-qv3-", dir="/private/tmp") as name:
        path = Path(name).resolve()
        assert not path.is_relative_to(REPO) and not path.is_relative_to(qv3)
        yield path
