"""Pinned provider transports for the Task 21 mixed-provider control."""

from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import time

import pypdfium2
from PIL import Image, ImageDraw, ImageFont

from scripts import compare_task21_extraction as task21

prior, sizing, task20 = task21.prior, task21.sizing, task21.task20
require, digest = task21.require, task21.digest
CODEX_VERSION = "0.172.0"
CODEX_BINARY = Path("/opt/homebrew/lib/node_modules/@openai/codex/node_modules/@openai/"
                    "codex-darwin-arm64/vendor/aarch64-apple-darwin/bin/codex")
CODEX_CONTEXT = 475_000
CODEX_OUTPUT_RESERVE = 128_000
CODEX_IMAGE_MAX_PIXELS = 2_048
CODEX_IMAGE_MAX_BYTES = 30_000_000
CODEX_IMAGE_MAX_PAGES = 5
CODEX_VISUAL_INPUT = "the attached rendered physical pages"
CODEX_DISABLED = (
    "apps", "apps_mcp_path_override", "browser_annotation_api", "browser_use", "browser_use_external",
    "browser_use_full_cdp_access", "code_mode", "code_mode_host", "computer_use", "goals", "hooks",
    "image_generation", "incremental_tools", "incremental_tools_legacy", "js_repl", "mcp_lazy_stdio_startup",
    "memories", "multi_agent", "multi_agent_v2", "plugins", "remote_plugin", "shell_snapshot", "shell_tool",
    "skill_search", "sleep_tool", "tool_suggest", "unbounded_connection_retries", "unified_exec",
    "unified_exec_tty", "view_image",
)
CODEX_CONFIG = (
    'model_provider="openai"', 'forced_login_method="chatgpt"', 'web_search="disabled"',
    'mcp_servers={}', 'model_context_window=500000', 'model_auto_compact_token_limit=475000',
    'project_doc_max_bytes=0', 'check_for_update_on_startup=false',
)


def codex_command(binary, model, effort, images=()):
    command = [str(binary), "-a", "never", "exec", "--strict-config", "--ignore-user-config", "--ignore-rules",
               "--ephemeral", "--json", "--skip-git-repo-check", "--sandbox", "read-only", "-m", model,
               "-c", f'model_reasoning_effort="{effort}"', "--enable", "skip_host_skill_discovery"]
    for feature in CODEX_DISABLED:
        command.extend(("--disable", feature))
    for setting in CODEX_CONFIG:
        command.extend(("-c", setting))
    for image in images:
        command.extend(("--image", str(image)))
    return [*command, "--", "-"]


def codex_env():
    env = prior.checker_control.process_env()
    # API keys, endpoint overrides and proxy settings are absent. The native
    # signed-in account remains in its existing credential store.
    require("HOME" in env and "PATH" in env, "Codex could not use the native account context")
    codex_home = Path(env["HOME"]) / ".codex"
    for name in ("AGENTS.md", "AGENTS.override.md"):
        instructions = codex_home / name
        require(not instructions.is_symlink() and (not instructions.exists() or (
            instructions.is_file() and instructions.stat().st_size == 0)), "Codex global instructions changed")
    return env


def codex_account(binary, env, cwd):
    """Query model availability and credits through native account RPC, without an inference turn."""
    command = [str(binary), "app-server", "--stdio", "--strict-config", "-c", 'model_provider="openai"',
               "-c", 'forced_login_method="chatgpt"', "-c", 'web_search="disabled"', "-c", 'mcp_servers={}',
               "-c", "check_for_update_on_startup=false"]
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process, selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        pending = bytearray()
        deadline = time.monotonic() + 35

        def send(message):
            process.stdin.write(json.dumps(message).encode() + b"\n")
            process.stdin.flush()

        def response(number):
            while time.monotonic() < deadline:
                while b"\n" in pending:
                    line, _, remainder = pending.partition(b"\n")
                    pending[:] = remainder
                    event = json.loads(line)
                    if event.get("id") == number:
                        require("result" in event, "Codex account preflight RPC was rejected")
                        return event["result"]
                if selector.select(max(0, deadline - time.monotonic())):
                    data = os.read(process.stdout.fileno(), 65_536)
                    require(bool(data), "Codex account preflight RPC ended before its response")
                    pending.extend(data)
                    require(len(pending) <= 8_000_000, "Codex account status exceeded its frozen diagnostic allowance")
            raise prior.ComparisonError("Codex account preflight RPC timed out")

        try:
            send({"id": 1, "method": "initialize", "params": {
                "clientInfo": {"name": "markets_recon_preflight", "version": "0.1"}}})
            response(1)
            send({"method": "initialized"})
            send({"id": 2, "method": "account/read", "params": {"refreshToken": False}})
            account = response(2)
            send({"id": 3, "method": "model/list", "params": {"includeHidden": True, "limit": 100}})
            models = response(3)
            send({"id": 4, "method": "account/rateLimits/read"})
            limits = response(4)
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
    return account, models, limits


def verify_codex_account(account, models, limits, expected_models):
    identity = account.get("account") or {}
    require(identity.get("type") == "chatgpt" and identity.get("planType") == "prolite"
            and account.get("requiresOpenaiAuth") is True, "Codex is not using the verified ChatGPT Pro subscription")
    available = {item["id"]: item for item in models["data"]}
    attestations = {}
    for model, efforts in expected_models.items():
        entry = available.get(model, {})
        available_efforts = {item["reasoningEffort"] for item in entry.get("supportedReasoningEfforts", [])}
        require(entry.get("model") == model and entry.get("hidden") is False and set(efforts) <= available_efforts
                and {"text", "image"} <= set(entry.get("inputModalities", [])),
                "an approved Codex model or reasoning effort is not available to the subscription")
        attestations[model] = sorted(efforts)
    quota = limits["rateLimitsByLimitId"]["codex"]
    credits = quota.get("credits") or limits["rateLimits"].get("credits") or {}
    require(credits.get("hasCredits") is False and credits.get("unlimited") is False and credits.get("balance") == "0",
            "Codex did not attest a zero paid-credit balance")
    used = [quota[key]["usedPercent"] for key in ("primary", "secondary") if quota.get(key) is not None]
    require(bool(used) and all(type(item) in (int, float) and 0 <= item < 100 for item in used)
            and quota.get("rateLimitReachedType") is None and limits.get("ordinaryUsageAllowed") is True,
            "Codex subscription usage is limited")
    return {"subscription": "ChatGPT Pro", "models": attestations, "paid_credit_balance": "0",
            "usage_windows_percent_used": used, "ordinary_usage_available": True}


def codex_size(prompt_bytes, pages, image_bytes):
    context = prompt_bytes + sizing.WRAPPER_HEADROOM_TOKENS + CODEX_OUTPUT_RESERVE
    context += len(pages) * sizing.VISUAL_TOKENS_PER_PAGE
    return {"stdin_bytes": prompt_bytes, "attachment_bytes": image_bytes,
            "estimated_context_upper": context, "output_reserve_tokens": CODEX_OUTPUT_RESERVE,
            "fits": (len(pages) <= CODEX_IMAGE_MAX_PAGES and image_bytes <= CODEX_IMAGE_MAX_BYTES
                     and prompt_bytes <= sizing.STDIN_BYTES and context <= CODEX_CONTEXT)}


def image_prompt(prompt, pdf, pages):
    # The recorded request and source prompt remain exact. The transport
    # replaces the local path and states the physical-page attachment mapping.
    cleaned = prior.prompt_with_scoped_pdf(prompt, pdf, Path(CODEX_VISUAL_INPUT))
    ordered_pages = ", ".join(str(page) for page in pages)
    return (f"The only PDF material available is the attached page images, in order. "
            f"Physical PDF page numbers are {ordered_pages}. Each image is labelled at the top. "
            "Use these physical page numbers as locators. Read the attachments directly.\n\n" + cleaned)


def render_pages(pdf, pages, output):
    require(list(pages) == sorted(set(pages)) and all(type(page) is int and page > 0 for page in pages),
            "noncanonical image page scope")
    output.mkdir(mode=0o700)
    pinned = {}
    with pypdfium2.PdfDocument(pdf) as document:
        require(all(number <= len(document) for number in pages), "image page is outside physical PDF")
        for number in pages:
            with closing(document[number - 1]) as page:
                label_height = 46
                scale = min((CODEX_IMAGE_MAX_PIXELS - label_height - 1) / page.get_height(),
                            (CODEX_IMAGE_MAX_PIXELS - 1) / page.get_width())
                require(scale > 0, "cannot render the scoped PDF page")
                with closing(page.render(scale=scale)) as surface:
                    raster = surface.to_pil().convert("RGB")
                width, height = raster.size
                require(max(width, height + label_height) <= CODEX_IMAGE_MAX_PIXELS,
                        "rendered PDF page exceeds the frozen image dimensions")
                image = Image.new("RGB", (width, height + label_height), "white")
                image.paste(raster, (0, label_height))
                ImageDraw.Draw(image).text((12, 10), f"Physical PDF page {number}", fill="black",
                                           font=ImageFont.load_default(size=24))
                path = output / f"physical-page-{number:04d}.png"
                with path.open("xb") as file:
                    image.save(file, "PNG")
                pinned[str(number)] = {"path": str(path), "sha256": digest(path), "width": image.width,
                                       "height": image.height, "bytes": path.stat().st_size}
    return pinned


def attest_codex(completed, model):
    events = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
    require(all(isinstance(event, dict) for event in events), "invalid Codex event stream")
    kinds = [event.get("type") for event in events]
    require(completed.returncode == 0 and kinds[:2] == ["thread.started", "turn.started"]
            and kinds[-1:] == ["turn.completed"] and kinds.count("turn.started") == kinds.count("turn.completed") == 1,
            "Codex did not complete exactly one turn")
    output_count = 0
    for event in events[2:-1]:
        require(event["type"] in {"item.started", "item.updated", "item.completed"},
                "unexpected Codex event or model routing in the frozen turn")
        item = event.get("item")
        require(isinstance(item, dict) and item.get("type") in {"agent_message", "reasoning"},
                "Codex emitted a tool or another unapproved item")
        if item["type"] == "agent_message" and event["type"] == "item.completed":
            require(isinstance(item.get("text"), str) and bool(item["text"].strip()), "Codex returned an empty answer")
            output_count += 1
    require(output_count > 0, "Codex did not return a terminal answer")
    for event in events:
        require(event.get("model", model) == model, "Codex reported a different model")
    require(not re.search(r"fallback|falling back|rerout|truncat|compact|transport retry|reconnect|(?:context|output)[- _](?:window|limit|exceed)",
                          completed.stderr, re.IGNORECASE), "Codex reported a fallback, compaction or output problem")
    usage = events[-1].get("usage")
    output = usage.get("output_tokens") if isinstance(usage, dict) and any(usage.values()) else None
    require(output is None or type(output) is int and 0 <= output < CODEX_OUTPUT_RESERVE,
            "Codex reached or exceeded the frozen output reserve")
    return 1, None, output


def transport_profile(binaries, stages):
    commands = {}
    placeholder = Path("/task21-approved-scope.pdf")
    for stage, (engine, model, effort, _prompt) in stages.items():
        if engine == "claude":
            logical = prior.base_command("", model, effort)
            commands[stage] = {route: sizing.transport_command(binaries[engine], logical, scope, model)
                               for route, scope in (("text", None), ("scoped_pdf", placeholder))}
        else:
            commands[stage] = {str(page_count): codex_command(
                binaries[engine], model, effort, [f"/task21-approved-image-{i}.png" for i in range(page_count)],
            ) for page_count in range(CODEX_IMAGE_MAX_PAGES + 1)}
    return {
        "commands": commands, "claude_scope_placeholder": str(placeholder),
        "claude_version": task20.CLAUDE_CLI_VERSION, "codex_version": CODEX_VERSION,
        "watchdog_seconds": {engine: list(limits) for engine, limits in task20.WATCHDOG_LIMITS.items()},
        "claude_env": task20.CLAUDE_ENV,
        "claude_output_tokens": {"text": sizing.TEXT_OUTPUT_TOKENS, "scoped_pdf": sizing.VISUAL_OUTPUT_TOKENS},
        "codex_context_screen": CODEX_CONTEXT, "codex_output_token_reserve": CODEX_OUTPUT_RESERVE,
        "codex_image_max": {"pages": CODEX_IMAGE_MAX_PAGES, "axis_pixels": CODEX_IMAGE_MAX_PIXELS,
                            "total_png_bytes": CODEX_IMAGE_MAX_BYTES},
        "codex_visual_mapping": "Direct locally rendered full-page RGB PNGs, labelled by original physical page",
        "codex_retry_scope": "CLI attempts are reserved; unbounded connection retries disabled; native finite transport retries remain",
        "host_arg_max_bytes": os.sysconf("SC_ARG_MAX"),
    }
