# PASS — Report Paper Studio v0.6.0 E2E Verification Report (`ego-lite` + `cua-driver`)

**Verdict**: `PASS` — All 3 end-to-end verification journeys for **Report Paper Studio v0.6.0** passed 100% against the live persistent local studio server (`http://127.0.0.1:8765`, PID `58627`) with **zero desktop interference**, **zero regressions (`142/142` unit tests OK)**, **Axiom-1 zero circular imports (`17` modules, `0` AST cycles, `audit_engine.py` shrunk from `2,193` to `1,553` lines)**, **8/8 `doctor` PASS**, **A-grade quality (`96.5/100`, 4/4 hard blockers PASS)**, **13/13 verified source provenance (`check_sources.py --strict` exit `0`, `4/4` Issue #9 criteria)**, **Issue #7 `4/4` READY**, **live rehearsal drift check `CLEAN` (`5/5` checks)**, and **USB ZIP delivery bundle lossless integrity (`19` entries, `1,618,598 B`, `testzip() is None`)**.

---

## 1. Test Metadata & Execution Environment

| Field | Value |
|---|---|
| **Date** | 2026-12-22 |
| **Repository** | `/Users/zhoujun/development/report_paper-` |
| **Baseline `main` SHA** | `c6cbb24` (`c6cbb24c4f80292a66400154d613e4d12e5ea69f`, v0.5.0) |
| **App Version** | `0.6.0` (`GET http://127.0.0.1:8765/api/health` → `HTTP 200 OK`, `"version": "0.6.0"`) |
| **Persistent Server PID** | `58627` (`/tmp/report-paper-studio.pid`, logs at `/tmp/report-paper-studio.log`, kept running uninterrupted) |
| **Unit Test Suite** | `PYTHONPATH=src python3 -B -m unittest discover -s tests -v` → **142/142 OK** |
| **Architecture Axiom-1 Guard** | `tests/test_architecture_axioms.py` → **`17` modules, `0` AST cycles** (`rehearsal_service.py` extracted shrinking `audit_engine.py` from `2,193` → `1,553` lines; `manuscript_diff.py` pure leaf) |
| **Doctor Self-Check** | `PYTHONPATH=src python3 -m report_paper doctor --json` (port `8765` free) → **`8/8 PASS` (`0 warn`, `0 fail`)** |
| **Rehearsal Drift Check** | `python3 -B tools/verify_rehearsal_bundle.py --check-drift` → **`PASS` + `CLEAN` (`5/5` checks)** |
| **Print Handout Sample** | `outputs/ai-history-lecture/exports/handout-print-sample.html` (`92,594 B`, `25` sections, `13` compiled endnotes / `14` inline refs, `0` CDN leaks) |
| **USB ZIP Delivery Bundle** | `export --format zip` & `GET /api/export/zip` → `1,618,598 B` (`19` entries, `testzip() is None`, zero traversal, full `offline-fallback/` included) |
| **`cua-driver` Version** | `cua-driver 0.69.0` (read-only background observation; shared daemon untouched, never called `cua-driver stop`) |
| **Viewport & Isolation** | Isolated background `ego-lite` TaskSpace `"rp-v060-e2e"` (`1440×900`, `deviceScaleFactor: 2`, `is_on_screen: false`) |
| **Zero-Interference Compliance** | 100% compliant — `FRONTMOST_BEFORE == FRONTMOST_AFTER` (`Orca` → `Orca`, `FOCUS_PRESERVED=True`), zero cursor hijacks |

---

## 2. Automated Verification Gate Summary

| # | Command / Check | Verified Result | Verdict |
|---|---|---|---|
| 1 | `PYTHONPATH=src python3 -B -m unittest discover -s tests -v` | `Ran 142 tests — OK` | **PASS** |
| 2 | AST circular import scan (`src/report_paper/`) | `17` modules, `0` cycles (`rehearsal_service.py` + `manuscript_diff.py` cleanly layered) | **PASS** |
| 3 | `python3 -B tools/check_sources.py --strict --json` | exit `0`, `13/13` verified, `0` pending, `0` errors, `issue_9_ready: true` (`4/4`) | **PASS** |
| 4 | `python3 -B tools/audit_code_baseline.py --json` | `primary_baseline_status: PASS`, `issue_7_ready: true` (`4/4`) | **PASS** |
| 5 | `python3 -B tools/verify_rehearsal_bundle.py --check-drift` | `PASS`, `3/3` decks, `6/6` SHA-256 screenshots, `flow-cards.html` (`28,634 B`, `cdn_leaks=0`), **`CLEAN` (`5/5` drift checks)** | **PASS** |
| 6 | `python3 -B tools/audit_lecture_budget.py` | `PASS` (`150/150 min` for both `standard` and `chongqing` variants) | **PASS** |
| 7 | `PYTHONPATH=src python3 -m report_paper pm-report` | `v0.6.0`, Quality Grade **`A (96.5/100)`**, `4/4` hard blockers PASS | **PASS** |
| 8 | `PYTHONPATH=src python3 -m report_paper doctor --json` | **`8/8 PASS` (`0 warn`, `0 fail`)** on clean port `8765` | **PASS** |
| 9 | `node --check web/app.js && bash -n scripts/start_studio.sh` | Zero syntax errors | **PASS** |
| 10 | Live HTTP API probes (`127.0.0.1:8765`) | `/api/health` (`200`, `0.6.0`), `/api/export/handout-html` (`200`, `92,594 B`), `/api/export/zip` (`200`, `application/zip`, `19` entries, `testzip() is None`), `/api/rehearsal/certificate?format=markdown` (`200`, `5,480 B`), `/api/manuscripts/compare` (`200`) | **PASS** |

---

## 3. E2E Bug Fixes Caught & Resolved During Verification

Live real-browser E2E testing caught and resolved two genuine UI bugs in `web/app.js` prior to release sign-off:
1. **Default Compare Pair Matching (`ensureCompareDefaults`)**: Previously matched `variants/agy-20261122/讲座成稿.md` vs `variants/agy-20261122/演示与现场任务_重庆赛课配套版.md` because variant files appeared earlier in discovery order. Fixed to prioritize canonical `ai-history-lecture--lecture-manuscript` (`标准版`) vs `ai-history-lecture--lecture-manuscript-chongqing` (`重庆赛课版`).
2. **Initial Bootstrap Race Condition (`rehearsalLogsMutated`)**: Submitting a rehearsal log immediately before slow initial `bootstrapData()` settled could have its newly persisted log temporarily overwritten in UI state by the stale initial empty `GET /api/rehearsal/logs` response. Fixed with a `state.rehearsalLogsMutated` guard so mutations are never clobbered by in-flight bootstrap responses.

---

## 4. Per-Journey E2E Verification Matrix (Journeys 1–3 + `cua-driver`)

| Journey | Scope / Scenario | Verdict | Verified Evidence & Programmatic Assertions | Screenshot (Path & Byte Size) |
|---|---|---|---|---|
| **1** | **Manuscripts: Multi-Version Diff Comparator + Export Buttons** | **PASS** | Loaded `http://127.0.0.1:8765/`, confirmed `health-status` displays **`ok · v0.6.0`** and sidebar colophon `v0.6.0 · Local`. Opened `nav-manuscripts`, verified `btn-export-handout` (`"导出打印讲义 (.html)"`), `btn-export-zip` (`"一键全量打包 (.zip)"`), and `btn-toggle-compare` (`"双版本对比"`). Clicked `btn-toggle-compare` → `manuscript-compare-panel` opened preselected to canonical `标准版` (`ai-history-lecture--lecture-manuscript`) vs `重庆赛课版` (`ai-history-lecture--lecture-manuscript-chongqing`). Clicked `btn-run-compare` → `compare-result-summary` rendered **`相似度 0.6%` / `字数变化 +2128` / `新增 +448 行` / `删减 -488 行`** alongside 400 colored lines in `compare-diff-view` (`overflowX: false`). | [01-manuscript-compare-diff.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v06/01-manuscript-compare-diff.png) (`231,717 B`) |
| **2** | **Standalone Print Handout Sample Render (`file://` Offline)** | **PASS** | Opened `file:///Users/zhoujun/development/report_paper-/outputs/ai-history-lecture/exports/handout-print-sample.html` (`92,594 B`, `0` CDN leaks). Verified document title (`应用为王：AI 如何走进历史教学 · 打印版讲义与尾注 (Report Paper Studio v0.6.0)`), `25` TOC links, `10` timing badges (`0-10 min (10m)` .. `135-150 min (15m)`), `13` compiled STORM endnotes (`14` inline refs), and zero horizontal overflow (`overflowX: false`). | [02-handout-print-sample.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v06/02-handout-print-sample.png) (`192,682 B`) |
| **3** | **Rehearsal v2: Mode/Artifact Log + Certificate Export + In-DOM Delete** | **PASS** | Opened `nav-rehearsal`, filled `select-rehearsal-mode=offline_fallback`, `input-rehearsal-env="macOS v0.6 E2E"`, `input-rehearsal-artifact="offline-fallback/screenshots/case1-lsflow-live.png"`, `input-rehearsal-notes="v0.6 演练分级与验收单联调"`, submitted `btn-submit-rehearsal-log`. Confirmed `rehearsal-log-list` rendered entry with amber **`离线演练`** badge, emerald `PASS · 实测通过` & `降级已验` badges, artifact path, notes, and `btn-delete-rehearsal-log-*` button. Clicked `btn-export-rehearsal-cert` → confirmed toast **`已导出演练验收单「rehearsal-certificate.md」。`** (`overflowX: false`). Clicked `btn-delete-rehearsal-log-*` → verified entry vanished cleanly from UI (`stillContainsE2E: false`, `remainingDelBtns: 0`) and persisted empty `{"logs": []}` on disk (subsequently cleaned up to keep `projects/` spotless). | [03-rehearsal-v2-cert-and-log.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v06/03-rehearsal-v2-cert-and-log.png) (`261,244 B`) |
| **4** | **Read-Only Background `cua-driver` Window Observation** | **PASS** | `cua-driver call start_session '{"session":"rp-v060-e2e-cua"}'` (`effective_scope: "window"`, `desktop_unlocked: false`) → `list_windows` located live background `ego lite` window (`pid: 1698`, `window_id: 8457`, `title: "rp-v060-e2e"`, `is_on_screen: false`) alongside `"Report Paper Studio"` (`window_id: 7971`, `7631`). Read-only `get_window_state` (`include_screenshot: false`) verified exact window identity (`window_title: "rp-v060-e2e"`, `ui_tree_revision: 1797949181153629`) with zero foreground escalation (`FRONTMOST_BEFORE=Orca` → `FRONTMOST_AFTER=Orca`, `FOCUS_PRESERVED=True`). Closed session cleanly via `end_session` (`active: false`). | — |
| **5** | **Visual Screenshot Audit & User Tab Handoff** | **PASS** | Visually audited all 3 high-DPI screenshots (`01`–`03`) directly via `read_file` — confirmed crisp editorial typography, canonical standard-vs-Chongqing diff, clean print handout TOC & timing badges, `离线演练` badge + artifact path + certificate export toast, zero clipping, zero PII/path leaks. Closed test TaskSpace `"rp-v060-e2e"` (`keep: []`) and reloaded 周老师's kept `"Report Paper Studio"` tab in `ego-lite` onto live `v0.6.0` (`http://127.0.0.1:8765/`). | All 3 PNGs visually verified |

---

## 5. Post-E2E Cleanliness & Live Service Confirmation

- **Workspace Cleanliness**: Zero temp/backup/`.DS_Store` files; `projects/` contains ONLY the curated seeded sample `ai-20261222-065908-17e42168`.
- **Persistent Server Preserved**: `http://127.0.0.1:8765/api/health` remains live (`HTTP 200 OK`, `version: "0.6.0"`, PID `58627`).
- **Live Browser Ready for 周老师**: `ego-lite` TaskSpace `"Report Paper Studio"` is reloaded onto `v0.6.0` and kept open for immediate use.
