"""Local development hooks: project Python and commit-message hygiene."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shlex
import sys


ATTRIBUTION = re.compile(
    r"co-authored-by:.*(?:claude|codex|openai|anthropic|chatgpt|\bai\b)"
    r"|generated (?:with|by).*(?:claude|codex|openai|anthropic|chatgpt|\bai\b)"
    r"|noreply@(?:anthropic|openai)\.com|claude\.ai/code"
    r"|\bgpt-\d|\bclaude-(?:opus|haiku|sonnet)-\d",
    re.IGNORECASE,
)
PYTHON_TOOLS = {"pip", "pip3", "pytest", "py.test", "alembic", "uvicorn", "fastapi"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}


def _has_shell_construct(command: str) -> bool:
    quote = ""
    escaped = False
    for index, char in enumerate(command):
        if escaped:
            escaped = False
            continue
        if char == "\\" and quote != "'":
            escaped = True
            continue
        if char == "'" and quote != '"':
            quote = "" if quote else "'"
            continue
        if char == '"' and quote != "'":
            quote = "" if quote else '"'
            continue
        if quote != "'" and (char == "`" or command[index:index + 2] == "$("):
            return True
        if not quote and char in "()":
            return True
    return False


def reason_for_command(command: str) -> str | None:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return "Cannot check shell command; use a directly quoted command."
    # Shell compound commands and substitutions contain nested command starts
    # that the simple lexer cannot reliably identify. Fail closed for them.
    if any(token in {"if", "then", "elif", "else", "fi", "for", "while", "until", "do", "done", "case", "esac", "{", "}"} for token in tokens) or _has_shell_construct(command):
        return "Cannot check shell compound commands or substitutions; use separate simple commands."
    if any(Path(token).name in {"sh", "bash", "zsh", "dash"} for token in tokens):
        return "Cannot check commands passed through a shell; use separate simple commands."
    active = False
    at_start = True
    skip_next = False
    for index, token in enumerate(tokens):
        if skip_next:
            skip_next = False
            continue
        if token in SEPARATORS:
            at_start = True
            continue
        if at_start and "=" in token:
            continue
        if not at_start:
            continue
        if token in {"env", "command", "exec"}:
            continue
        if token in {"-u", "--unset"}:
            skip_next = True
            continue
        if token.startswith("-"):
            continue
        at_start = False
        if token == "deactivate":
            active = False
        if token in {"source", "."} and index + 1 < len(tokens):
            active = tokens[index + 1].endswith(".venv/bin/activate")
        base = Path(token).name
        if base in PYTHON_TOOLS or re.fullmatch(r"python(?:3(?:\.\d+)?)?", base):
            if not active and not (token.startswith(".venv/bin/") or "/.venv/bin/" in token):
                return "Python commands must use .venv/bin/<tool> or activate the project venv."
    if re.search(r"\bgit\b.*\bcommit\b", command) and ATTRIBUTION.search(command):
        return "Remove model identifiers and AI self-attribution from the commit message."
    return None


def main() -> int:
    if len(sys.argv) == 2:
        if ATTRIBUTION.search(Path(sys.argv[1]).read_text()):
            print("Commit blocked: remove model identifiers and AI self-attribution.", file=sys.stderr)
            return 1
        return 0
    payload = json.load(sys.stdin)
    inputs = payload.get("tool_input", {})
    command = inputs.get("command") or inputs.get("cmd") or payload.get("command") or ""
    reason = reason_for_command(command)
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
