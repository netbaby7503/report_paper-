#!/usr/bin/env python3
"""Automated 3-case pre-show rehearsal drill & cross-repo read-only verifier (Issue #11).

Pure Python 3 standard-library runner executing 4 real timed stages:
  Stage 1 (case-1-lsflow-gate):
    - Verify offline fallback HTML + 2 PNG screenshots exist and are non-empty.
    - Check live public HTTP reachability of https://lsflow.net (5s timeout, no login).
    - Read-only inspect sibling lesson-plan-web-2 gate files (worker/lib/steps.ts,
      worker/services/state.ts) and pinned commit SHA if present on host.
  Stage 2 (case-2-wps-addon-handoff):
    - Verify offline fallback HTML + 2 PNG screenshots exist and are non-empty.
    - Read-only run `node --test test/*.test.js` in sibling ../Plug-ins (25s timeout) if present.
    - Check /Applications/wpsoffice.app presence on macOS (sanitized boolean).
  Stage 3 (case-3-doubao-window-fallback):
    - Verify offline fallback HTML + 2 PNG screenshots exist and are non-empty.
    - Check live macOS TCC permissions via `cua-driver permissions status` (read-only).
    - Read-only run `node --test` in sibling ../doubao_plug-ins/prototype/m1-mac-native
      (20s timeout), recording exact core pass counts and honest jsdom devDep note if present.
  Stage 4 (offline_bundle_and_drift):
    - Run tools/verify_rehearsal_bundle.py --check-drift --json confirming PASS,
      3/3 decks, 6/6 screenshots, flow-cards.html, and drift_status == CLEAN.

Strict honesty & isolation guarantees:
  - Strictly READ-ONLY against all external sibling repositories.
  - Never fabricates live classroom WPS/Doubao fullscreen projection video
    (`classroom_live_hardware_video_recorded` is always False).
  - Degrades gracefully on CI or hosts without sibling repositories or macOS tools.
  - Zero /Users/ path leaks in JSON or text outputs.

Usage:
  python3 -B tools/run_rehearsal_drill.py
  python3 -B tools/run_rehearsal_drill.py --json
  python3 -B tools/run_rehearsal_drill.py --write-evidence
  python3 -B tools/run_rehearsal_drill.py --repo-root /path/to/repo --json
"""

from __future__ import annotations

import argparse
import datetime
import json
import platform
import plistlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parent.parent
BUNDLE_REL_DIR = Path("outputs") / "ai-history-lecture" / "offline-fallback"
EVIDENCE_REL_PATH = Path("outputs") / "ai-history-lecture" / "rehearsal-evidence.json"
WPS_APP_PATH = Path("/Applications/wpsoffice.app")
SLIDETALK_APP_PATH = Path("/Applications/SlideTalk.app")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
LSFLOW_PUBLIC_URL = "https://lsflow.net"
LSFLOW_HEALTH_URL = "https://lsflow.net/api/health"
INTERACTIVEWEB_PING_URL = "http://127.0.0.1:17532/api/ping"

PINNED_LSFLOW_SHA = "09c6c407cfa8bef7646983a64073a574cb28aa54"
PINNED_PLUGINS_SHA = "0723982ba5d9266be4d794935c6c709e84e88875"
PINNED_DOUBAO_SHA = "41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc"

USER_PATH_RE = re.compile(r"/Users/[^/\s'\"`,;)\]}]+")
TAP_STAT_RE = re.compile(r"^#\s+(tests|pass|fail|cancelled|skipped|todo|duration_ms)\s+([0-9.]+)\s*$")
TAP_NOT_OK_RE = re.compile(r"^not ok\s+\d+\s+-\s+(.+?)\s*$")


def _sanitize_str(text: str) -> str:
    return USER_PATH_RE.sub("<HOME>", text)


def _sanitize_obj(value: Any) -> Any:
    if isinstance(value, str):
        return _sanitize_str(value)
    if isinstance(value, list):
        return [_sanitize_obj(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _sanitize_obj(v) for k, v in value.items()}
    return value


def _elapsed_ms(start_perf: float) -> int:
    return max(0, int(round((time.perf_counter() - start_perf) * 1000)))


def _git_head_sha(repo_dir: Path) -> str | None:
    if not (repo_dir / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            sha = proc.stdout.strip()
            if re.fullmatch(r"[0-9a-fA-F]{40}", sha):
                return sha.lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _check_offline_assets(
    bundle_dir: Path,
    html_rel: str,
    screenshot_rels: list[str],
) -> tuple[dict[str, Any], bool]:
    t0 = time.perf_counter()
    details: dict[str, Any] = {}
    missing: list[str] = []
    invalid: list[str] = []

    html_path = bundle_dir / html_rel
    if html_path.is_file():
        size = html_path.stat().st_size
        details[html_rel] = {"exists": True, "bytes": size}
        if size <= 0:
            invalid.append(f"{html_rel}: empty file")
    else:
        details[html_rel] = {"exists": False, "bytes": 0}
        missing.append(html_rel)

    for shot_rel in screenshot_rels:
        shot_path = bundle_dir / shot_rel
        if shot_path.is_file():
            raw = shot_path.read_bytes()
            valid_png = len(raw) >= len(PNG_SIGNATURE) and raw.startswith(PNG_SIGNATURE)
            details[shot_rel] = {"exists": True, "bytes": len(raw), "valid_png": valid_png}
            if len(raw) <= 0 or not valid_png:
                invalid.append(f"{shot_rel}: invalid or empty PNG")
        else:
            details[shot_rel] = {"exists": False, "bytes": 0, "valid_png": False}
            missing.append(shot_rel)

    ok = not missing and not invalid
    if ok:
        summary = f"HTML deck and {len(screenshot_rels)}/{len(screenshot_rels)} PNG screenshots present and non-empty"
    else:
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if invalid:
            parts.append(f"invalid={invalid}")
        summary = "; ".join(parts)

    return (
        {
            "id": "offline_assets_check",
            "status": "PASS" if ok else "FAIL",
            "elapsed_ms": _elapsed_ms(t0),
            "detail": summary,
            "files": details,
        },
        ok,
    )


def _read_macos_app_version(app_path: Path) -> str | None:
    plist_path = app_path / "Contents" / "Info.plist"
    if not plist_path.is_file():
        return None
    try:
        with plist_path.open("rb") as fh:
            data = plistlib.load(fh)
        if isinstance(data, dict):
            ver = data.get("CFBundleShortVersionString") or data.get("CFBundleVersion")
            if isinstance(ver, str) and ver.strip():
                return ver.strip()
    except (OSError, plistlib.InvalidFileException, ValueError):
        return None
    return None


def _default_http_probe(url: str, timeout: float = 5.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    headers = {"User-Agent": "ai-history-rehearsal-drill/1.0"}
    last_error: str | None = None
    methods = ("GET",) if url.rstrip("/").endswith(("/api/health", "/api/ping")) else ("HEAD", "GET")
    for method in methods:
        req = urllib.request.Request(url, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = getattr(resp, "status", None) or resp.getcode()
                json_body: Any = None
                if method == "GET":
                    raw_body = resp.read(4096)
                    try:
                        json_body = json.loads(raw_body.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        json_body = None
                return {
                    "reachable": 200 <= int(status_code) < 400,
                    "http_status": int(status_code),
                    "method": method,
                    "json_body": json_body,
                    "elapsed_ms": _elapsed_ms(t0),
                    "error": None,
                }
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code == 405:
                continue
            return {
                "reachable": False,
                "http_status": int(exc.code),
                "method": method,
                "json_body": None,
                "elapsed_ms": _elapsed_ms(t0),
                "error": f"HTTP {exc.code}",
            }
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            break

    return {
        "reachable": False,
        "http_status": None,
        "method": methods[0],
        "json_body": None,
        "elapsed_ms": _elapsed_ms(t0),
        "error": _sanitize_str(last_error or "unreachable"),
    }


def _parse_cua_permissions_output(output: str) -> tuple[bool | None, bool | None]:
    accessibility: bool | None = None
    screen_recording: bool | None = None
    for line in output.splitlines():
        lower = line.lower()
        if ":" not in line:
            continue
        rhs = line.split(":", 1)[1].strip().lower()
        granted: bool | None = None
        if re.search(r"\b(on|granted|true|enabled)\b", rhs) or "✅" in rhs:
            granted = True
        elif re.search(r"\b(off|denied|false|disabled)\b", rhs) or "❌" in rhs:
            granted = False
        if "accessibility" in lower:
            accessibility = granted
        elif "screen recording" in lower:
            screen_recording = granted
    return accessibility, screen_recording


def _default_tcc_probe() -> dict[str, Any]:
    t0 = time.perf_counter()
    if platform.system() != "Darwin":
        return {
            "available": False,
            "accessibility_granted": None,
            "screen_recording_granted": None,
            "elapsed_ms": _elapsed_ms(t0),
            "detail": f"Non-macOS host ({platform.system()}); TCC check skipped",
        }
    try:
        proc = subprocess.run(
            ["cua-driver", "permissions", "status"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
        acc, scr = _parse_cua_permissions_output(combined)
        if acc is None and scr is None:
            return {
                "available": False,
                "accessibility_granted": None,
                "screen_recording_granted": None,
                "elapsed_ms": _elapsed_ms(t0),
                "detail": "cua-driver output did not contain recognizable TCC fields",
            }
        return {
            "available": True,
            "accessibility_granted": acc,
            "screen_recording_granted": scr,
            "elapsed_ms": _elapsed_ms(t0),
            "detail": f"Accessibility={acc}, Screen Recording={scr}",
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {
            "available": False,
            "accessibility_granted": None,
            "screen_recording_granted": None,
            "elapsed_ms": _elapsed_ms(t0),
            "detail": f"cua-driver unavailable ({type(exc).__name__}); TCC check skipped",
        }


def _parse_node_tap_output(output: str) -> dict[str, Any]:
    stats: dict[str, float] = {}
    failed_suites: list[str] = []
    jsdom_missing_suites: list[str] = []

    saw_jsdom_error = False
    for raw_line in output.splitlines():
        line = raw_line.strip()
        m_stat = TAP_STAT_RE.match(line)
        if m_stat:
            stats[m_stat.group(1)] = float(m_stat.group(2))
            continue
        if "Cannot find module 'jsdom'" in line or 'Cannot find module "jsdom"' in line:
            saw_jsdom_error = True
            continue
        m_fail = TAP_NOT_OK_RE.match(line)
        if m_fail:
            suite_name = _sanitize_str(m_fail.group(1).strip())
            failed_suites.append(suite_name)
            if saw_jsdom_error:
                jsdom_missing_suites.append(suite_name)
                saw_jsdom_error = False

    return {
        "tests_total": int(stats.get("tests", 0)),
        "tests_passed": int(stats.get("pass", 0)),
        "tests_failed": int(stats.get("fail", 0)),
        "tests_skipped": int(stats.get("skipped", 0)),
        "duration_ms": round(stats["duration_ms"], 1) if "duration_ms" in stats else None,
        "failed_suites": failed_suites,
        "jsdom_missing_suites": jsdom_missing_suites,
    }


def _run_stage_1_lsflow(
    repo_root: Path,
    bundle_dir: Path,
    http_probe: Callable[[str, float], dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    asset_check, offline_ok = _check_offline_assets(
        bundle_dir,
        "lsflow-fallback.html",
        [
            "screenshots/case1-lsflow-live.png",
            "screenshots/case1-lsflow-fallback-gate.png",
        ],
    )
    checks.append(asset_check)

    # Live HTTP health & reachability check (lightweight, sanitized, no login)
    http_res = http_probe(LSFLOW_HEALTH_URL, 5.0)
    health_body = http_res.get("json_body") if isinstance(http_res.get("json_body"), dict) else None
    health_ok = bool(http_res.get("reachable")) and (
        health_body is None or health_body.get("ok") is True
    )
    if health_ok:
        http_status = "PASS"
        bindings_note = ""
        if isinstance(health_body, dict) and isinstance(health_body.get("bindings"), dict):
            b = health_body["bindings"]
            bindings_note = f", ok=true, bindings={b}"
        http_detail = (
            f"Live health endpoint {LSFLOW_HEALTH_URL} reachable "
            f"(HTTP {http_res.get('http_status')} via {http_res.get('method')}, "
            f"{http_res.get('elapsed_ms')} ms{bindings_note}, no login)"
        )
    else:
        http_status = "WARN"
        http_detail = (
            f"Live health endpoint {LSFLOW_HEALTH_URL} unavailable "
            f"(error={http_res.get('error')}, http_status={http_res.get('http_status')}); "
            "offline fallback ready for instant failover"
        )
    checks.append(
        {
            "id": "live_http_reachability",
            "status": http_status,
            "elapsed_ms": int(http_res.get("elapsed_ms", 0)),
            "target_url": LSFLOW_HEALTH_URL,
            "http_status": http_res.get("http_status"),
            "reachable": bool(http_res.get("reachable")),
            "health_ok": health_body.get("ok") if isinstance(health_body, dict) else None,
            "health_bindings": health_body.get("bindings") if isinstance(health_body, dict) else None,
            "detail": http_detail,
        }
    )

    # Read-only sibling repo gate file verification (lesson-plan-web-2 @ 09c6c40)
    t_sib = time.perf_counter()
    lpw2_dir = repo_root.parent / "workspaces" / "lesson-plan-web" / "lesson-plan-web-2"
    if not lpw2_dir.is_dir():
        checks.append(
            {
                "id": "sibling_repo_gate_files",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_sib),
                "repo_label": "lesson-plan-web-2",
                "present": False,
                "detail": "Sibling repository lesson-plan-web-2 not present on host (graceful degradation)",
            }
        )
    else:
        head_sha = _git_head_sha(lpw2_dir)
        steps_file = lpw2_dir / "worker" / "lib" / "steps.ts"
        state_file = lpw2_dir / "worker" / "services" / "state.ts"
        file_issues: list[str] = []
        verified_symbols: list[str] = []

        if steps_file.is_file():
            steps_text = steps_file.read_text(encoding="utf-8", errors="replace")
            if "export const STEPS" in steps_text and "Session_Init" in steps_text:
                verified_symbols.append("worker/lib/steps.ts:STEPS")
            else:
                file_issues.append("worker/lib/steps.ts missing expected STEPS definition")
        else:
            file_issues.append("worker/lib/steps.ts not found")

        if state_file.is_file():
            state_text = state_file.read_text(encoding="utf-8", errors="replace")
            for sym in ("isApproved", "arePrerequisitesApproved", "canConfirmStep"):
                if f"function {sym}" in state_text:
                    verified_symbols.append(f"worker/services/state.ts:{sym}")
                else:
                    file_issues.append(f"worker/services/state.ts missing {sym}")
        else:
            file_issues.append("worker/services/state.ts not found")

        sha_matches = head_sha == PINNED_LSFLOW_SHA
        if file_issues:
            sib_status = "FAIL"
            sib_detail = "; ".join(file_issues)
        elif not sha_matches:
            sib_status = "WARN"
            sib_detail = (
                f"Gate files verified ({len(verified_symbols)} symbols), "
                f"but HEAD={str(head_sha)[:7]} differs from pinned {PINNED_LSFLOW_SHA[:7]}"
            )
        else:
            sib_status = "PASS"
            sib_detail = (
                f"Read-only verified lesson-plan-web-2 @ {PINNED_LSFLOW_SHA[:7]} "
                f"(worker/lib/steps.ts + worker/services/state.ts, {len(verified_symbols)} gate symbols)"
            )

        checks.append(
            {
                "id": "sibling_repo_gate_files",
                "status": sib_status,
                "elapsed_ms": _elapsed_ms(t_sib),
                "repo_label": "lesson-plan-web-2",
                "present": True,
                "commit_sha": head_sha,
                "pinned_sha": PINNED_LSFLOW_SHA,
                "sha_matches_pinned": sha_matches,
                "verified_files": [
                    "worker/lib/steps.ts",
                    "worker/services/state.ts",
                ],
                "verified_symbols": verified_symbols,
                "detail": sib_detail,
            }
        )

    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        case_status = "FAIL"
    elif "WARN" in statuses:
        case_status = "WARN"
    else:
        case_status = "PASS"

    return {
        "id": "case-1-lsflow-gate",
        "name": "lsflow.net 备课流程",
        "status": case_status,
        "elapsed_ms": _elapsed_ms(t0),
        "offline_fallback_ready": offline_ok,
        "hardware_video_status": "pending_live_classroom_recording",
        "checks": checks,
    }


def _run_stage_2_wps(
    repo_root: Path,
    bundle_dir: Path,
    wps_present_override: bool | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    case2_shots = [
        "screenshots/case2-wps-fallback-handoff.png",
        "screenshots/case2-wps-static-backup.png",
    ]
    if (bundle_dir / "screenshots/case2-wps-live-steps-demo.png").is_file():
        case2_shots.insert(0, "screenshots/case2-wps-live-steps-demo.png")

    asset_check, offline_ok = _check_offline_assets(
        bundle_dir,
        "wps-addon-fallback.html",
        case2_shots,
    )
    checks.append(asset_check)

    # WPS app presence check (sanitized boolean + version)
    t_wps = time.perf_counter()
    wps_version: str | None = None
    if wps_present_override is not None:
        wps_detected: bool | None = wps_present_override
    elif platform.system() == "Darwin":
        wps_detected = WPS_APP_PATH.exists()
        if wps_detected:
            wps_version = _read_macos_app_version(WPS_APP_PATH)
    else:
        wps_detected = None

    if wps_detected is None:
        wps_status = "SKIP"
        wps_detail = f"Non-macOS host ({platform.system()}); WPS app bundle check skipped"
    elif wps_detected:
        wps_status = "PASS"
        ver_note = f" (version {wps_version})" if wps_version else ""
        wps_detail = f"WPS Office application bundle detected on macOS host{ver_note}"
    else:
        wps_status = "WARN"
        wps_detail = "WPS Office application bundle not detected on macOS host"

    checks.append(
        {
            "id": "wps_app_presence",
            "status": wps_status,
            "elapsed_ms": _elapsed_ms(t_wps),
            "wps_office_detected": wps_detected,
            "wps_office_version": wps_version,
            "detail": wps_detail,
        }
    )

    # Live local interactiveweb sync bridge probe (gracefully degrades to SKIP if absent)
    t_bridge = time.perf_counter()
    if platform.system() != "Darwin":
        checks.append(
            {
                "id": "interactiveweb_local_bridge",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_bridge),
                "target_url": INTERACTIVEWEB_PING_URL,
                "reachable": False,
                "bridge_version": None,
                "detail": f"Non-macOS host ({platform.system()}); local interactiveweb bridge check skipped",
            }
        )
    else:
        ping_res = _default_http_probe(INTERACTIVEWEB_PING_URL, timeout=2.0)
        ping_body = ping_res.get("json_body") if isinstance(ping_res.get("json_body"), dict) else None
        if ping_res.get("reachable") and isinstance(ping_body, dict) and ping_body.get("app") == "interactiveweb":
            bridge_ver = str(ping_body.get("version") or "").strip() or None
            checks.append(
                {
                    "id": "interactiveweb_local_bridge",
                    "status": "PASS",
                    "elapsed_ms": int(ping_res.get("elapsed_ms", 0)),
                    "target_url": INTERACTIVEWEB_PING_URL,
                    "http_status": ping_res.get("http_status"),
                    "reachable": True,
                    "bridge_version": bridge_ver,
                    "detail": (
                        f"Local interactiveweb sync bridge reachable on {INTERACTIVEWEB_PING_URL} "
                        f"(HTTP {ping_res.get('http_status')}, interactiveweb {bridge_ver or 'unknown'})"
                    ),
                }
            )
        else:
            checks.append(
                {
                    "id": "interactiveweb_local_bridge",
                    "status": "SKIP",
                    "elapsed_ms": int(ping_res.get("elapsed_ms", 0)),
                    "target_url": INTERACTIVEWEB_PING_URL,
                    "http_status": ping_res.get("http_status"),
                    "reachable": False,
                    "bridge_version": None,
                    "detail": "Local interactiveweb bridge not active on 127.0.0.1:17532 (graceful degradation)",
                }
            )

    # Read-only node --test test/*.test.js in ../Plug-ins
    t_test = time.perf_counter()
    plugins_dir = repo_root.parent / "Plug-ins"
    if not plugins_dir.is_dir():
        checks.append(
            {
                "id": "sibling_repo_node_tests",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_test),
                "repo_label": "Plug-ins",
                "present": False,
                "detail": "Sibling repository Plug-ins not present on host (graceful degradation)",
            }
        )
    else:
        head_sha = _git_head_sha(plugins_dir)
        test_files = sorted(
            str(p.relative_to(plugins_dir))
            for p in (plugins_dir / "test").glob("*.test.js")
        )
        if not test_files:
            checks.append(
                {
                    "id": "sibling_repo_node_tests",
                    "status": "FAIL",
                    "elapsed_ms": _elapsed_ms(t_test),
                    "repo_label": "Plug-ins",
                    "present": True,
                    "commit_sha": head_sha,
                    "detail": "No test/*.test.js files found in Plug-ins",
                }
            )
        else:
            try:
                proc = subprocess.run(
                    ["node", "--test", *test_files],
                    cwd=str(plugins_dir),
                    capture_output=True,
                    text=True,
                    timeout=25,
                    check=False,
                )
                combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
                tap = _parse_node_tap_output(combined)
                sha_matches = head_sha == PINNED_PLUGINS_SHA
                passed_all = proc.returncode == 0 and tap["tests_failed"] == 0 and tap["tests_passed"] > 0
                if not passed_all:
                    test_status = "FAIL"
                    test_detail = (
                        f"Plug-ins node --test failed: {tap['tests_passed']}/{tap['tests_total']} passed, "
                        f"{tap['tests_failed']} failed (rc={proc.returncode})"
                    )
                elif not sha_matches:
                    test_status = "WARN"
                    test_detail = (
                        f"Plug-ins node --test {tap['tests_passed']}/{tap['tests_total']} PASS "
                        f"({tap['duration_ms']} ms), but HEAD={str(head_sha)[:7]} != pinned {PINNED_PLUGINS_SHA[:7]}"
                    )
                else:
                    test_status = "PASS"
                    test_detail = (
                        f"Read-only Plug-ins @ {PINNED_PLUGINS_SHA[:7]}: "
                        f"{tap['tests_passed']}/{tap['tests_total']} PASS (0 fail, {tap['duration_ms']} ms)"
                    )
                checks.append(
                    {
                        "id": "sibling_repo_node_tests",
                        "status": test_status,
                        "elapsed_ms": _elapsed_ms(t_test),
                        "repo_label": "Plug-ins",
                        "present": True,
                        "commit_sha": head_sha,
                        "pinned_sha": PINNED_PLUGINS_SHA,
                        "sha_matches_pinned": sha_matches,
                        "tests_total": tap["tests_total"],
                        "tests_passed": tap["tests_passed"],
                        "tests_failed": tap["tests_failed"],
                        "test_duration_ms": tap["duration_ms"],
                        "detail": test_detail,
                    }
                )
            except (OSError, subprocess.TimeoutExpired, subprocess.SubprocessError) as exc:
                checks.append(
                    {
                        "id": "sibling_repo_node_tests",
                        "status": "WARN" if isinstance(exc, FileNotFoundError) else "FAIL",
                        "elapsed_ms": _elapsed_ms(t_test),
                        "repo_label": "Plug-ins",
                        "present": True,
                        "commit_sha": head_sha,
                        "detail": _sanitize_str(f"Plug-ins node --test execution error: {type(exc).__name__}: {exc}"),
                    }
                )

    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        case_status = "FAIL"
    elif "WARN" in statuses:
        case_status = "WARN"
    else:
        case_status = "PASS"

    return {
        "id": "case-2-wps-addon-handoff",
        "name": "WPS 互动网页课件加载项",
        "status": case_status,
        "elapsed_ms": _elapsed_ms(t0),
        "offline_fallback_ready": offline_ok,
        "hardware_video_status": "pending_live_classroom_recording",
        "checks": checks,
    }


def _run_stage_3_doubao(
    repo_root: Path,
    bundle_dir: Path,
    tcc_probe: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    asset_check, offline_ok = _check_offline_assets(
        bundle_dir,
        "doubao-window-fallback.html",
        [
            "screenshots/case3-doubao-positioned.png",
            "screenshots/case3-doubao-heartbeat-fallback.png",
        ],
    )
    checks.append(asset_check)

    # Live macOS TCC permissions check (read-only, never stops daemon)
    tcc_res = tcc_probe()
    if not tcc_res.get("available"):
        tcc_status = "SKIP"
    elif tcc_res.get("accessibility_granted") is True and tcc_res.get("screen_recording_granted") is True:
        tcc_status = "PASS"
    else:
        tcc_status = "FAIL"

    checks.append(
        {
            "id": "tcc_permissions_check",
            "status": tcc_status,
            "elapsed_ms": int(tcc_res.get("elapsed_ms", 0)),
            "accessibility_granted": tcc_res.get("accessibility_granted"),
            "screen_recording_granted": tcc_res.get("screen_recording_granted"),
            "detail": str(tcc_res.get("detail", "")),
        }
    )

    # Live /Applications/SlideTalk.app detection (gracefully degrades to SKIP if absent)
    t_st = time.perf_counter()
    if platform.system() != "Darwin":
        checks.append(
            {
                "id": "slidetalk_app_presence",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_st),
                "slidetalk_app_detected": None,
                "slidetalk_app_version": None,
                "detail": f"Non-macOS host ({platform.system()}); SlideTalk.app check skipped",
            }
        )
    elif SLIDETALK_APP_PATH.exists():
        st_ver = _read_macos_app_version(SLIDETALK_APP_PATH)
        ver_note = f" (version {st_ver})" if st_ver else ""
        checks.append(
            {
                "id": "slidetalk_app_presence",
                "status": "PASS",
                "elapsed_ms": _elapsed_ms(t_st),
                "slidetalk_app_detected": True,
                "slidetalk_app_version": st_ver,
                "detail": f"SlideTalk.app detected at /Applications/SlideTalk.app{ver_note}",
            }
        )
    else:
        checks.append(
            {
                "id": "slidetalk_app_presence",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_st),
                "slidetalk_app_detected": False,
                "slidetalk_app_version": None,
                "detail": "SlideTalk.app not installed on current host (graceful degradation)",
            }
        )

    # Read-only node --test in ../doubao_plug-ins/prototype/m1-mac-native
    t_test = time.perf_counter()
    doubao_repo = repo_root.parent / "doubao_plug-ins"
    doubao_native = doubao_repo / "prototype" / "m1-mac-native"
    if not doubao_native.is_dir():
        checks.append(
            {
                "id": "sibling_repo_node_tests",
                "status": "SKIP",
                "elapsed_ms": _elapsed_ms(t_test),
                "repo_label": "doubao_plug-ins/prototype/m1-mac-native",
                "present": False,
                "detail": "Sibling repository doubao_plug-ins not present on host (graceful degradation)",
            }
        )
    else:
        head_sha = _git_head_sha(doubao_repo)
        try:
            proc = subprocess.run(
                ["node", "--test"],
                cwd=str(doubao_native),
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
            tap = _parse_node_tap_output(combined)
            sha_matches = head_sha == PINNED_DOUBAO_SHA
            jsdom_missing_count = len(tap["jsdom_missing_suites"])
            non_jsdom_failures = max(0, tap["tests_failed"] - jsdom_missing_count)
            core_logic_verified = tap["tests_passed"] > 0 and non_jsdom_failures == 0

            if not core_logic_verified:
                test_status = "FAIL"
                test_detail = (
                    f"doubao_plug-ins node --test had {non_jsdom_failures} non-jsdom failure(s) "
                    f"({tap['tests_passed']}/{tap['tests_total']} passed)"
                )
            elif tap["tests_failed"] > 0:
                test_status = "WARN"
                test_detail = (
                    f"Read-only doubao_plug-ins @ {str(head_sha)[:7]}: "
                    f"{tap['tests_passed']}/{tap['tests_total']} core logic tests PASS "
                    f"({tap['duration_ms']} ms); {jsdom_missing_count} failure(s) strictly due to "
                    "uninstalled optional devDependency 'jsdom' (MODULE_NOT_FOUND)"
                )
            elif not sha_matches:
                test_status = "WARN"
                test_detail = (
                    f"doubao_plug-ins {tap['tests_passed']}/{tap['tests_total']} PASS, "
                    f"but HEAD={str(head_sha)[:7]} != pinned {PINNED_DOUBAO_SHA[:7]}"
                )
            else:
                test_status = "PASS"
                test_detail = (
                    f"Read-only doubao_plug-ins @ {PINNED_DOUBAO_SHA[:7]}: "
                    f"{tap['tests_passed']}/{tap['tests_total']} PASS ({tap['duration_ms']} ms)"
                )

            checks.append(
                {
                    "id": "sibling_repo_node_tests",
                    "status": test_status,
                    "elapsed_ms": _elapsed_ms(t_test),
                    "repo_label": "doubao_plug-ins/prototype/m1-mac-native",
                    "present": True,
                    "commit_sha": head_sha,
                    "pinned_sha": PINNED_DOUBAO_SHA,
                    "sha_matches_pinned": sha_matches,
                    "tests_total": tap["tests_total"],
                    "tests_passed": tap["tests_passed"],
                    "tests_failed": tap["tests_failed"],
                    "jsdom_missing_failures": jsdom_missing_count,
                    "non_jsdom_failures": non_jsdom_failures,
                    "jsdom_missing_suites": tap["jsdom_missing_suites"],
                    "core_logic_verified": core_logic_verified,
                    "test_duration_ms": tap["duration_ms"],
                    "detail": test_detail,
                }
            )
        except (OSError, subprocess.TimeoutExpired, subprocess.SubprocessError) as exc:
            checks.append(
                {
                    "id": "sibling_repo_node_tests",
                    "status": "WARN" if isinstance(exc, FileNotFoundError) else "FAIL",
                    "elapsed_ms": _elapsed_ms(t_test),
                    "repo_label": "doubao_plug-ins/prototype/m1-mac-native",
                    "present": True,
                    "commit_sha": head_sha,
                    "detail": _sanitize_str(f"doubao_plug-ins node --test execution error: {type(exc).__name__}: {exc}"),
                }
            )

    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        case_status = "FAIL"
    elif "WARN" in statuses:
        case_status = "WARN"
    else:
        case_status = "PASS"

    return {
        "id": "case-3-doubao-window-fallback",
        "name": "豆包放映窗口",
        "status": case_status,
        "elapsed_ms": _elapsed_ms(t0),
        "offline_fallback_ready": offline_ok,
        "hardware_video_status": "pending_live_classroom_recording",
        "checks": checks,
    }


def _run_stage_4_bundle_and_drift(repo_root: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    verifier_script = Path(__file__).resolve().parent / "verify_rehearsal_bundle.py"
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(verifier_script),
                "--repo-root",
                str(repo_root),
                "--check-drift",
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        parsed = json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        return {
            "status": "FAIL",
            "elapsed_ms": _elapsed_ms(t0),
            "bundle_status": "FAIL",
            "offline_fallback_ready": 0,
            "total_cases": 0,
            "screenshots_verified": 0,
            "screenshots_total": 0,
            "flow_cards_status": "FAIL",
            "revalidation_policy_present": False,
            "drift_status": "REVALIDATION_REQUIRED",
            "drift_checks": [],
            "errors": [_sanitize_str(f"verify_rehearsal_bundle.py execution error: {exc}")],
        }

    flow_cards = parsed.get("flow_cards") if isinstance(parsed.get("flow_cards"), dict) else {}
    flow_cards_status = str(flow_cards.get("status") or "FAIL")
    drift_checks = parsed.get("drift_checks") if isinstance(parsed.get("drift_checks"), list) else []
    bundle_ok = (
        parsed.get("status") == "PASS"
        and parsed.get("offline_fallback_ready") == 3
        and parsed.get("total_cases") == 3
        and int(parsed.get("screenshots_total", 0)) >= 6
        and parsed.get("screenshots_verified") == parsed.get("screenshots_total")
        and flow_cards_status == "PASS"
    )
    drift_clean = parsed.get("drift_status") == "CLEAN"
    stage_ok = proc.returncode == 0 and bundle_ok and drift_clean

    return {
        "status": "PASS" if stage_ok else "FAIL",
        "elapsed_ms": _elapsed_ms(t0),
        "bundle_status": str(parsed.get("status") or "FAIL"),
        "offline_fallback_ready": int(parsed.get("offline_fallback_ready", 0)),
        "total_cases": int(parsed.get("total_cases", 0)),
        "screenshots_verified": int(parsed.get("screenshots_verified", 0)),
        "screenshots_total": int(parsed.get("screenshots_total", 0)),
        "flow_cards_status": flow_cards_status,
        "revalidation_policy_present": bool(parsed.get("revalidation_policy_present", False)),
        "drift_status": str(parsed.get("drift_status") or "UNKNOWN"),
        "drift_checks": drift_checks,
        "errors": list(parsed.get("errors") or []),
    }


def run_drill(
    repo_root: Path,
    *,
    http_probe: Callable[[str, float], dict[str, Any]] | None = None,
    tcc_probe: Callable[[], dict[str, Any]] | None = None,
    wps_present_override: bool | None = None,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """Execute the 4-stage timed pre-show rehearsal drill against repo_root."""
    t_total = time.perf_counter()
    root = Path(repo_root).resolve()
    bundle_dir = root / BUNDLE_REL_DIR
    drill_date = (today or datetime.date.today()).isoformat()
    baseline_sha = _git_head_sha(root)

    case1 = _run_stage_1_lsflow(root, bundle_dir, http_probe or _default_http_probe)
    case2 = _run_stage_2_wps(root, bundle_dir, wps_present_override=wps_present_override)
    case3 = _run_stage_3_doubao(root, bundle_dir, tcc_probe or _default_tcc_probe)
    stage4 = _run_stage_4_bundle_and_drift(root)

    cases = [case1, case2, case3]

    drift_checks_by_id = {
        str(chk.get("id")): chk
        for chk in stage4.get("drift_checks", [])
        if isinstance(chk, dict)
    }
    pinned_check = drift_checks_by_id.get("pinned_commit_check", {})
    versioned_baselines_pinned = pinned_check.get("status") == "PASS"

    automated_logic_and_fallback_verified = all(
        c["offline_fallback_ready"] and c["status"] != "FAIL" for c in cases
    )
    offline_assets_and_flow_cards_verified = (
        stage4["bundle_status"] == "PASS"
        and stage4["offline_fallback_ready"] == 3
        and stage4["total_cases"] == 3
        and stage4["screenshots_total"] >= 6
        and stage4["screenshots_verified"] == stage4["screenshots_total"]
        and stage4["flow_cards_status"] == "PASS"
    )
    drift_revalidation_enforced = (
        stage4["revalidation_policy_present"] is True
        and stage4["drift_status"] == "CLEAN"
    )

    automated_criteria = [
        versioned_baselines_pinned,
        automated_logic_and_fallback_verified,
        offline_assets_and_flow_cards_verified,
        drift_revalidation_enforced,
    ]
    automated_criteria_passed = sum(1 for flag in automated_criteria if flag)

    all_statuses = [c["status"] for c in cases] + [stage4["status"]]
    if "FAIL" in all_statuses:
        overall_status = "FAIL"
    elif "WARN" in all_statuses:
        overall_status = "WARN"
    else:
        overall_status = "PASS"

    result = {
        "drill_schema_version": 1,
        "drill_date": drill_date,
        "baseline_commit": baseline_sha,
        "overall_automated_status": overall_status,
        "total_elapsed_ms": _elapsed_ms(t_total),
        "cases": cases,
        "offline_bundle_and_drift": stage4,
        "issue_11_readiness": {
            "versioned_baselines_pinned": versioned_baselines_pinned,
            "automated_logic_and_fallback_verified": automated_logic_and_fallback_verified,
            "offline_assets_and_flow_cards_verified": offline_assets_and_flow_cards_verified,
            "drift_revalidation_enforced": drift_revalidation_enforced,
            "classroom_live_hardware_video_recorded": False,
            "automated_criteria_passed": automated_criteria_passed,
            "automated_criteria_total": 4,
        },
    }
    return _sanitize_obj(result)


def write_evidence_drill_block(repo_root: Path, drill_result: dict[str, Any]) -> Path:
    """Additively write latest_automated_drill into rehearsal-evidence.json, preserving all existing fields."""
    evidence_path = Path(repo_root).resolve() / EVIDENCE_REL_PATH
    if not evidence_path.is_file():
        raise FileNotFoundError(f"rehearsal-evidence.json not found at {evidence_path}")
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    if not isinstance(evidence, dict):
        raise ValueError("rehearsal-evidence.json root must be a JSON object")
    evidence["latest_automated_drill"] = _sanitize_obj(drill_result)
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return evidence_path


def _format_human_report(result: dict[str, Any]) -> str:
    readiness = result["issue_11_readiness"]
    stage4 = result["offline_bundle_and_drift"]
    lines = [
        f"3-Case Automated Pre-Show Rehearsal Drill: {result['overall_automated_status']}",
        f"Drill Date: {result['drill_date']} | Total Elapsed: {result['total_elapsed_ms']} ms | Baseline: {str(result.get('baseline_commit') or 'n/a')[:7]}",
        f"Issue #11 Automated Criteria: {readiness['automated_criteria_passed']}/{readiness['automated_criteria_total']} | "
        f"Classroom Live Hardware Video: {'RECORDED' if readiness['classroom_live_hardware_video_recorded'] else 'PENDING (honest boundary)'}",
        "",
    ]
    for case in result["cases"]:
        lines.append(
            f"[CASE] {case['status']:4s} | {case['id']} | {case['elapsed_ms']} ms | "
            f"offline_ready={case['offline_fallback_ready']} | video={case['hardware_video_status']}"
        )
        for chk in case["checks"]:
            lines.append(
                f"       - {chk['status']:4s} | {chk['id']} ({chk['elapsed_ms']} ms): {chk['detail']}"
            )
    lines.append("")
    lines.append(
        f"[STAGE 4] {stage4['status']:4s} | offline_bundle_and_drift | {stage4['elapsed_ms']} ms | "
        f"decks={stage4['offline_fallback_ready']}/{stage4['total_cases']} | "
        f"shots={stage4['screenshots_verified']}/{stage4['screenshots_total']} | "
        f"flow_cards={stage4['flow_cards_status']} | drift={stage4['drift_status']}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the automated 3-case pre-show rehearsal drill & cross-repo read-only verifier."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=ROOT,
        help="Repository root directory (defaults to parent of tools/).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON drill summary.",
    )
    parser.add_argument(
        "--write-evidence",
        action="store_true",
        help="Additively record latest_automated_drill into outputs/ai-history-lecture/rehearsal-evidence.json.",
    )
    args = parser.parse_args(argv)

    result = run_drill(args.repo_root)
    if args.write_evidence:
        write_evidence_drill_block(args.repo_root, result)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_format_human_report(result))

    return 0 if result["overall_automated_status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
