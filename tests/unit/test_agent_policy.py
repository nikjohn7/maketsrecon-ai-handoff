"""The two required local hook rules, exercised without invoking shell commands."""
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "agent_policy.py"
SPEC = importlib.util.spec_from_file_location("agent_policy", SCRIPT)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


@pytest.mark.parametrize("command", [
    "python -m pytest", "env python -m pytest", "env -u X python3 script.py",
    "command python -m pytest", "exec python -m pytest",
    ".venv/bin/python -m pytest; python script.py",
    "source .venv/bin/activate; deactivate; python -m pytest",
    "if python -m pytest; then echo ok; fi", "bash -c 'python -m pytest'",
    "echo $(python -m pytest)",
])
def test_unqualified_python_is_blocked(command):
    assert policy.reason_for_command(command)


@pytest.mark.parametrize("command", [
    ".venv/bin/python -m pytest", "env .venv/bin/python -m pytest",
    "source .venv/bin/activate && python -m pytest",
    "echo python", "git status --short",
])
def test_project_python_and_non_python_commands_pass(command):
    assert policy.reason_for_command(command) is None


def test_file_commit_message_cannot_bypass_attribution_check(tmp_path):
    message = tmp_path / "message.txt"
    message.write_text("feat(engine): seed package\n\nCo-Authored-By: Codex <noreply@openai.com>\n")
    result = subprocess.run([sys.executable, str(SCRIPT), str(message)], capture_output=True)
    assert result.returncode == 1
    message.write_text("feat(engine): seed package\n\nChecks: unit suite and asset hashes pass.\n")
    result = subprocess.run([sys.executable, str(SCRIPT), str(message)], capture_output=True)
    assert result.returncode == 0
