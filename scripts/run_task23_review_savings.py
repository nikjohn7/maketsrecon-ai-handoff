"""Operate the approved, one-use Task 23 live comparison."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import run_task22_evidence as task22

frozen, mixed, prior, sizing, transport = task22.frozen, task22.mixed, task22.prior, task22.sizing, task22.transport
digest, require, atomic_json = task22.digest, task22.require, task22.atomic_json
REPO = frozen.task21.REPO
ROOT = REPO.parent / "private-controls/task23/20261202-30k-review-savings-v1"
BRIEF = REPO / "tasks/23-30k-review-savings-trial.md"
SCOPE_SHA = "dddd811b1b535074a475a7d738de43577c082124fc8be2fd668a33d8cc079eab"
SOURCES_SHA = "64b78cb139a2f3525efaf2274400a71faea8a1de3a9c0dc066f40d1ce4f35539"
PACKET_SHA = "62e8d769b0ae3fa0e2b8f494857f4b2b632a577df98e4f9abe032b39017949ec"
TASK22_SCOPE_SHA = task22.PLAN_SHA
INHERITED_SCRIPTS = {
    "run_task22_evidence.py": "91008909e66ef23182c8162d2d5a3e7e1dd2b7481ae4a516709393a763a4b71d",
    "continue_task21_mixed.py": "069d88d6fec28dfbbd15f94a9b1e6cdf081740c7d670fb81078579e9903adad0",
    "task21_mixed_adjudication.py": "f0d16a4078fca92601f22333b014385f0306dc2521edc1f92ba6282e8cd6aa9e",
}
APPROVAL = "user-authorization.json"
USER_APPROVAL = "approved"
CREDITS_CONFIRMATION = mixed.CREDITS_CONFIRMATION
LAYOUT, ARMS = frozen.LAYOUT, frozen.ARMS
RUNTIME = "runtime.json"
OUTCOME = "outcome.json"


def private_pin(path, expected):
    require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
            and stat.S_IMODE(path.stat().st_mode) == 0o600 and digest(path) == expected,
            "owner-only comparison file is missing, changed, or has invalid permissions")
    return str(path), expected


def verified_scope(root):
    require(prior.private_root(root) == ROOT, "the destination differs from the approved Task 23 scope")
    pins = dict(private_pin(root / name, expected) for name, expected in (
        ("scope.json", SCOPE_SHA), ("sources.csv", SOURCES_SHA), ("approval-packet.md", PACKET_SHA),
    ))
    scope = task22.read_private_file(root / "scope.json", SCOPE_SHA)
    require(scope["schema_version"] == 1 and scope["private_destination"] == str(root)
            and scope["sources_csv_sha256"] == SOURCES_SHA and scope["arm_order"] == list(ARMS)
            and scope["text_layout"] == LAYOUT and (scope["target_chars"], scope["maximum_chars"]) == (30000, 40000),
            "frozen Task 23 identity or text layout differs")
    inherited_plan = frozen.ROOT / frozen.PLAN
    require(scope["pinned_archive"].get(str(inherited_plan)) == TASK22_SCOPE_SHA,
            "historical Task 22 scope pin differs")
    inherited = mixed.read_pinned(inherited_plan, TASK22_SCOPE_SHA)
    keys = ("stage_settings", "transport", "tool_paths", "tool_sha256", "render_library_versions",
            "policy", "conventions_sha256", "billing")
    require(all(scope[key] == inherited[key] for key in keys)
            and scope["production_files"] == inherited["product_files"] and scope["billing"] == mixed.BILLING
            and scope["stage_settings"]["control"] == mixed.stage_settings()
            and scope["transport"] == transport.transport_profile(
                {name: Path(path) for name, path in scope["tool_paths"].items()}, mixed.STAGES,
            )
            and scope["render_library_versions"] == {name: version(name) for name in ("pypdfium2", "Pillow")},
            "inherited model, prompt, transport, render library or billing policy differs")
    require(scope["analyze_prompt_files"] == {
        arm: {"path": inherited["baseline_prompt" if arm == "control" else "treatment_prompt"],
              "sha256": scope["stage_settings"][arm]["analyze"]["prompt_sha256"]} for arm in ARMS
    }, "analyze prompt bindings differ")
    selected = scope["selected_sources"]
    planned = [row["archived_analyze_geometry"] for row in selected]
    expected = {"sources": 6, "text_analyses": 9, "pdf_analyses": 21,
                "selected_pdf_pages": 46, "physical_pdf_pages": 99}
    require(frozen.coverage(planned) == expected
            and scope["budget"] == frozen.budget({arm: planned for arm in ARMS}),
            "archived geometry or launch ceilings differ")
    sources = mixed.ingest.load_sources(root / "sources.csv")
    require(len(sources) == len(selected) == 6, "the frozen count is not six documents")
    for source, row in zip(sources, selected, strict=True):
        require((source.source_id, source.firm, source.source, source.url, source.source_type)
                == (row["source_id"], row["firm"], row["title"], row["url"], "md")
                and str(source.local_path.resolve(strict=True)) == row["markdown"]["path"]
                and str(source.pdf_path.resolve(strict=True)) == row["pdf"]["path"],
                "ordered Markdown and PDF source identity differs")
    pins.update(scope["pinned_archive"])
    pins.update(inherited["comparison_files"])
    pins.update({str(REPO / "scripts" / name): sha for name, sha in INHERITED_SCRIPTS.items()})
    pins.update({str(mixed.provenance.PROJECT_ROOT / path): sha for path, sha in scope["production_files"].items()})
    pins.update(scope["tool_sha256"])
    pins.update({item["path"]: item["sha256"] for item in scope["analyze_prompt_files"].values()})
    pins.update({row[key]["path"]: row[key]["sha256"] for row in selected for key in ("markdown", "pdf")})
    mixed.verify_files(pins)
    return scope, sources, pins


def approval_line(approval_sha):
    return f"Task 23 live approval SHA-256 `{approval_sha}`."


def approval_scope(root, scope, launcher_sha):
    launcher = Path(__file__).resolve()
    require(digest(launcher) == launcher_sha, "the reviewed launcher digest differs")
    return {
        "schema_version": 1, "user_authorization": USER_APPROVAL, "private_root": str(root),
        "credits_disabled_confirmation": CREDITS_CONFIRMATION,
        "scope_sha256": SCOPE_SHA, "sources_csv_sha256": SOURCES_SHA, "approval_packet_sha256": PACKET_SHA,
        "budget": scope["budget"], "billing": scope["billing"], "stage_settings": scope["stage_settings"],
        "code_sha256": {str(launcher): launcher_sha, str(Path(sys.executable).resolve()): digest(Path(sys.executable))},
    }


def require_unused(root):
    require(all(not path.exists() and not path.is_symlink() for path in (root / "live", root / "runs")),
            "this one-use trial already has a live marker or run directory")


def record_approval(root, launcher_sha, user_text, credits_text):
    require(user_text == USER_APPROVAL and credits_text == CREDITS_CONFIRMATION,
            "record the user's exact scope approval and disabled usage-credit confirmation")
    require_unused(root)
    scope, _, _ = verified_scope(root)
    receipt = approval_scope(root, scope, launcher_sha)
    path = root / APPROVAL
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    prior.sync_directory(root)
    return digest(path)


def approved_inputs(root, approval_sha, launcher_sha):
    scope, sources, pins = verified_scope(root)
    path = root / APPROVAL
    receipt = task22.read_private_file(path, approval_sha)
    require(receipt == approval_scope(root, scope, launcher_sha), "user approval does not bind this exact runtime scope")
    committed = subprocess.run(
        ["git", "-C", str(REPO), "show", f"HEAD:{BRIEF.relative_to(REPO)}"],
        capture_output=True, text=True, check=True, timeout=10,
    ).stdout
    line = approval_line(approval_sha)
    working = BRIEF.read_text(encoding="utf-8")
    require(all(line in text.splitlines() and CREDITS_CONFIRMATION in text for text in (committed, working)),
            "the exact approval receipt is not recorded in the committed Task 23 brief")
    pins.update(receipt["code_sha256"])
    pins.update({str(path): approval_sha, str(BRIEF): digest(BRIEF)})
    mixed.verify_files(pins)
    return scope, sources, pins


def routing(root):
    return {"root_by_arm": {
        arm: str(root / "runs" / sha256(f"{SCOPE_SHA}:task23-arm:{index}".encode()).hexdigest()[:16])
        for index, arm in enumerate(ARMS)
    }}


def verify_geometry(description, row):
    archived = row["archived_analyze_geometry"]
    require(description["pdf_work_path"] == row["pdf"]["path"]
            and frozen.input_geometry(description) == frozen.input_geometry(archived)
            and all(actual["chunk_content_sha256"] == expected["chunk_content_sha256"]
                    for actual, expected in zip(description["chunks"], archived["chunks"], strict=True)
                    if not actual["physical_pages"]),
            "live text payload, ranges or physical PDF geometry differ from the sealed archive")


def materialize(marker, scope, sources):
    frames, descriptions, images = {}, [], {}
    image_root = marker / "page-images"
    image_root.mkdir(mode=0o700)
    with frozen.task21.experiment_profile(), sizing.offline():
        for source, row in zip(sources, scope["selected_sources"], strict=True):
            local = mixed.ingest.create_snapshot(source, marker / "work", text_layout=LAYOUT)
            # The ingest copies preserve the original files' modes.
            local.native_source_path.chmod(0o600)
            local.pdf_native_path.chmod(0o600)
            frame = frozen.shared_pdf_input(local)
            description = frozen.describe_inputs(frame)
            verify_geometry(description, row)
            sid = source.source_id
            frames[sid] = frame
            descriptions.append(description)
            images[sid] = transport.render_pages(
                frame.pdf_native_path, description["selected_physical_pages"], image_root / sid,
            )
    return frames, descriptions, images


def derived_pins(marker, scope, descriptions, images):
    require(set(images) == {row["source_id"] for row in scope["selected_sources"]}, "image source scope differs")
    pins = {}
    for row, description in zip(scope["selected_sources"], descriptions, strict=True):
        verify_geometry(description, row)
        sid = row["source_id"]
        work = marker / "work" / sid
        pins.update(dict(private_pin(path, sha) for path, sha in (
            (work / Path(row["markdown"]["path"]).name, row["markdown"]["sha256"]),
            (work / Path(row["pdf"]["path"]).name, row["pdf"]["sha256"]),
            (work / "snapshot.txt", description["text_snapshot_sha256"]),
            (work / "pdf_snapshot.txt", description["pdf_snapshot_sha256"]),
        )))
        page_images = images[sid]
        require(set(page_images) == {str(page) for page in description["selected_physical_pages"]},
                "derived image scope differs from the frozen physical pages")
        for page, item in page_images.items():
            image = marker / "page-images" / sid / f"physical-page-{int(page):04d}.png"
            require(str(image) == item["path"] and image.stat().st_size == item["bytes"]
                    and 0 < min(item["width"], item["height"]) <= max(item["width"], item["height"])
                    <= scope["transport"]["codex_image_max"]["axis_pixels"],
                    "derived image location or dimensions differ")
            pins.update([private_pin(image, item["sha256"])])
    return pins


def dispatch_plan(scope, descriptions, images):
    return {**scope, "arm_sources": {arm: descriptions for arm in ARMS}, "image_pins": images,
            "baseline_prompt": scope["analyze_prompt_files"]["control"]["path"],
            "treatment_prompt": scope["analyze_prompt_files"]["treatment"]["path"]}


def artifact_pins(arm_root, receipt):
    output = arm_root / "live" / LAYOUT
    records = output / "model-records"
    files = {
        arm_root / "live" / "launches.json": receipt["journal_sha256"],
        records / "index.json": receipt["recorder_index_sha256"],
        output / "reconciled" / "results.json": receipt["results_sha256"],
    }
    for name, sha in receipt["attempt_record_sha256"].items():
        require(Path(name).name == name, "invalid recorded attempt filename")
        files[records / name] = sha
    return dict(private_pin(path, sha) for path, sha in files.items())


def run_live(root, approval_sha, launcher_sha):
    require_unused(root)
    with prior.dispatch_lock(root.parent):
        require_unused(root)
        scope, sources, pins = approved_inputs(root, approval_sha, launcher_sha)
        env = task22.provider_environment()
        billing, identity = task22.preflight(root, scope, SCOPE_SHA, approval_sha, env)
        for path, sha in billing.items():
            private_pin(Path(path), sha)
        pins.update(billing)
        mixed.verify_files(pins)
        task22.local_provider_check(scope, env, identity)
        marker = root / "live"
        marker.mkdir(mode=0o700)
        prior.sync_directory(root)
        manifest, outcome = marker / RUNTIME, marker / OUTCOME
        receipts, dispatchers = {}, {}
        state = {"status": "started", "scope_sha256": SCOPE_SHA, "approval_sha256": approval_sha,
                 "arms": receipts, "launch_reservations": 0}
        atomic_json(outcome, state)

        def before_attempt():
            require(sum(len(item.entries) for item in dispatchers.values()) < scope["budget"]["combined_launch_limit"],
                    "the paired comparison launch ceiling is exhausted")
            for item in dispatchers.values():
                item.verify_journal()
            mixed.verify_files(pins)
            task22.local_provider_check(scope, env, identity)

        try:
            frames, descriptions, images = materialize(marker, scope, sources)
            pins.update(derived_pins(marker, scope, descriptions, images))
            route = routing(root)
            plan = dispatch_plan(scope, descriptions, images)
            atomic_json(manifest, {
                "scope_sha256": SCOPE_SHA, "approval_sha256": approval_sha, "budget": scope["budget"],
                "fixed_and_derived_pins": pins, "billing_pins": billing, "routing": route,
                "source_geometry": descriptions, "image_pins": images, "derived_before_launch": True,
                "sealed_at": datetime.now(timezone.utc).isoformat(),
            })
            pins[str(manifest)] = state["runtime_sha256"] = digest(manifest)
            prior.sync_directory(marker)
            atomic_json(outcome, state)
            for arm in ARMS:
                arm_root, prompt, config = frozen.dispatcher_input(plan, route, arm)
                (arm_root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
                # Normal ingest would create these writable per-arm directories.
                work = arm_root / "live" / LAYOUT / "work" / LAYOUT
                for source_id in frames:
                    (work / source_id).mkdir(mode=0o700, parents=True)
                dispatcher = dispatchers[arm] = mixed.Dispatcher(arm_root, config, before_attempt, env)
                receipts[arm] = task22.publish_arm(plan, sources, frames, prompt, dispatcher)
                pins.update(artifact_pins(arm_root, receipts[arm]))
            total = sum(len(item.entries) for item in dispatchers.values())
            require(total == sum(receipt["launches"] for receipt in receipts.values())
                    <= scope["budget"]["combined_launch_limit"], "terminal launches differ from the reservation journals")
            mixed.verify_files(pins)
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["launch_reservations"] = sum(len(item.entries) for item in dispatchers.values())
            atomic_json(outcome, state)
            prior.sync_directory(marker)
        return {**state, "outcome_sha256": digest(outcome)}


def verify_completed(root, approval_sha, launcher_sha, outcome_sha):
    scope, sources, pins = approved_inputs(root, approval_sha, launcher_sha)
    marker = prior.private_root(root / "live")
    state = task22.read_private_file(marker / OUTCOME, outcome_sha)
    require(state["status"] == "complete" and set(state["arms"]) == set(ARMS)
            and state["scope_sha256"] == SCOPE_SHA and state["approval_sha256"] == approval_sha,
            "both complete terminal arms must be tied to the approved scope")
    manifest = task22.read_private_file(marker / RUNTIME, state["runtime_sha256"])
    route = routing(root)
    require(manifest["scope_sha256"] == SCOPE_SHA and manifest["approval_sha256"] == approval_sha
            and manifest["budget"] == scope["budget"] and manifest["routing"] == route
            and manifest["derived_before_launch"] is True, "runtime manifest differs")
    billing = manifest["billing_pins"]
    require(set(billing) == {str(root / name) for name in task22.BILLING_RECEIPTS},
            "fresh live billing receipts are missing")
    for path, sha in billing.items():
        private_pin(Path(path), sha)
    mixed_receipt = task22.read_private_file(root / task22.BILLING_RECEIPTS[1],
                                             billing[str(root / task22.BILLING_RECEIPTS[1])])
    require(mixed_receipt["plan_sha256"] == SCOPE_SHA and mixed_receipt["approval_sha256"] == approval_sha
            and mixed_receipt["billing"] == scope["billing"] and mixed_receipt["model_launches"] == 0
            and mixed_receipt["claude_subreceipt_sha256"] == billing[str(root / task22.BILLING_RECEIPTS[0])],
            "live billing evidence differs from the approved scope")
    pins.update(billing)
    descriptions, images = manifest["source_geometry"], manifest["image_pins"]
    pins.update(derived_pins(marker, scope, descriptions, images))
    # Later completion notes may change the brief while retaining its approval line.
    sealed = manifest["fixed_and_derived_pins"]
    require({path: sha for path, sha in sealed.items() if path != str(BRIEF)}
            == {path: sha for path, sha in pins.items() if path != str(BRIEF)}, "sealed live input pins differ")
    plan = dispatch_plan(scope, descriptions, images)
    total = 0
    for arm in ARMS:
        receipt = state["arms"][arm]
        arm_root, _, config = frozen.dispatcher_input(plan, route, arm)
        artifact_pins(arm_root, receipt)
        dispatcher = mixed.Dispatcher(arm_root, config, prior.checker_control.forbidden_runner, {})
        dispatcher.entries = task22.read_private_file(dispatcher.journal, receipt["journal_sha256"])
        for row in dispatcher.entries:
            key = (LAYOUT, row["stage"])
            dispatcher.requests[key] = max(dispatcher.requests[key], row["logical_request"])
        output = arm_root / "live" / LAYOUT
        context = mixed.task20.RecordingContext(LAYOUT, output / "model-records", "run")
        checked = task22.verified_arm(plan, dispatcher, context)
        result_path = output / "reconciled" / "results.json"
        result = mixed.rc.load_results(result_path.read_text(encoding="utf-8"))
        require(receipt == {**checked, "results_sha256": digest(result_path)}
                and {document.source_id for document in result.documents} == {source.source_id for source in sources},
                "authoritative result or recorded arm attempt digest differs")
        total += receipt["launches"]
    require(total == state["launch_reservations"] <= scope["budget"]["combined_launch_limit"],
            "terminal launch count differs or exceeds the approved paired cap")
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("verify-scope")
    for action in ("record-approval", "live", "verify-result"):
        command = sub.add_parser(action)
        command.add_argument("--launcher-sha256", required=True, type=task22.prior_review.sha256_arg)
        if action == "record-approval":
            command.add_argument("--user-approval", required=True)
            command.add_argument("--credits-confirmation", required=True)
        else:
            command.add_argument("--approval-sha256", required=True, type=task22.prior_review.sha256_arg)
        if action == "verify-result":
            command.add_argument("--outcome-sha256", required=True, type=task22.prior_review.sha256_arg)
    args = parser.parse_args(argv)
    try:
        if args.action == "verify-scope":
            verified_scope(ROOT)
            result = {"verified": True, "scope_sha256": SCOPE_SHA}
        elif args.action == "record-approval":
            result = {"approval_sha256": record_approval(
                ROOT, args.launcher_sha256, args.user_approval, args.credits_confirmation,
            )}
        elif args.action == "live":
            state = run_live(ROOT, args.approval_sha256, args.launcher_sha256)
            result = {key: state[key] for key in ("status", "launch_reservations", "runtime_sha256", "outcome_sha256")}
        else:
            state = verify_completed(ROOT, args.approval_sha256, args.launcher_sha256, args.outcome_sha256)
            result = {"verified": True, "status": state["status"], "launch_reservations": state["launch_reservations"]}
        print(json.dumps(result))
    except (prior.RecordingError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"Task 23 {args.action} stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
