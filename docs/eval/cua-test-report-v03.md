# PASS (Post-Fix Regression Verified) — Report Paper Studio v0.3.0 E2E Verification Report (`cua-driver` + `ego-lite`)

**Verdict**: `PASS (Post-Fix Regression Verified)` — All v0.3.0 features, CRUD persistence, Marp exports, quality rubric/blockers, toast cap/close controls, and all 3 v0.2 UI fixes pass 100%. The 2 defects originally caught during Round 1 live browser E2E testing (P1 intermittent reload drop under `request_queue_size = 5` and P3 residual AGY variant badge collision) were fixed in Wave-2b and re-verified in Wave-2c with **10/10 consecutive reload PASS** and **14/14 unique manuscript tab labels**.

---

## 1. Test Metadata & Execution Environment

| Field | Value |
|---|---|
| **Date** | 2026-12-22 |
| **Repository** | `/Users/zhoujun/development/report_paper-` |
| **Baseline `main` SHA** | `2cb032a` (`2cb032a86fc8a8233a42ea795b9830fc131ea43c`) |
| **App Version** | `0.3.0` (`GET /api/health` -> `200 OK`, `"version": "0.3.0"`) |
| **Python Runtime** | `Python 3.13.12` |
| **`ego-lite` (`ego-browser`) Version** | `ego-browser 0.6.5.39` (`chromium 158.0.8127.89`, `node v26.13.0`) |
| **`cua-driver` Version** | `cua-driver 0.69.0` (daemon PID `3100`, Accessibility ✅, Screen Recording ✅) |
| **Viewport & Isolation** | Isolated `ego-lite` TaskSpace `"rp-v03-e2e"` (`1440×900`, `deviceScaleFactor: 2`), strictly background (`is_on_screen: false`) |
| **Zero-Interference Compliance** | 100% compliant — zero foreground focus steals, zero desktop cursor moves, read-only `cua-driver` observation only (`start_session` → `list_apps` → `list_windows` → `get_window_state` → `end_session`; shared daemon untouched) |

---

## 2. Per-Journey E2E Verification Matrix (8 Steps)

| Step | Journey / Check | Verdict | Evidence & Key Observations | Screenshot (Path & Size) |
|---|---|---|---|---|
| **1** | **Preflight & One-Click Launcher** | **PASS** | `PYTHONPATH=src python3 -m report_paper doctor` exited `0` with `7/7 PASS, 0 WARN, 0 FAIL`. Launched via `scripts/start_studio.sh 8765` (PID `79986`). `GET /api/health` returned `HTTP 200 OK` with `{"status": "ok", "version": "0.3.0", "commit_sha": "2cb032a86fc8a8233a42ea795b9830fc131ea43c"}`. | — |
| **2** | **Overview + Quality Score + 4 Hard Blockers + Toast Controls** | **PASS** | `quality-score-card` rendered `等级 B`, `88.4 / 100` (`v1.0`), 5 colored dimension bars (`20.38/25`, `20/20`, `14/20`, `19/20`, `15/15`). `quality-hard-blockers` rendered all 4 green `通过` blockers. `btn-run-audit` showed toast with `toast-close` (`×`); 5 rapid triggers capped visible toasts at `3` (`maxObservedToasts: 3`); clicking `toast-close` dismissed toast immediately (`3 -> 2`). | [01-overview-quality.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/01-overview-quality.png) (`277,281 B`) |
| **3** | **Manuscript Disambiguation & One-Click Marp Export** | **PASS** *(fixed in Wave-2b; Round 1 had minor AGY badge collision)* | 14 manuscripts rendered with **14/14 unique** disambiguating badges (`标准版`, `重庆赛课版`, `Marp 导出`, `审计报告`, `演示与现场`, `重庆赛课配套`, `演练证据`, `AGY · 标准版`, `AGY · 重庆赛课版`, `AGY · 重庆配套`, `Codex · 标准版`, `Codex · 审计报告`, `Codex · 演示与现场`). `btn-export-marp` triggered download (`应用为王：AI-如何走进历史教学-重庆赛课版.md`) and `GET /api/export/bundle?format=markdown` returned `200 OK` with `marp: true` (`10,197 B`). Wave-2c re-verified `count === 14`, `uniqueCount === 14`, `duplicates: []`, and re-captured & visually audited `02-manuscripts-disambiguated.png`. | [02-manuscripts-disambiguated.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/02-manuscripts-disambiguated.png) (`247,531 B`) |
| **4** | **Sources Inline Verification Overlay + Reload Persistence** | **PASS** *(Round 1 reload side-effect fixed & verified 10/10 in Wave-2c)* | `sources.yaml` uses slug IDs (no `S02`); clicked first pending source `btn-verify-source-training-pain-reflection-20260521` → `source-verify-panel` opened → saved `verified`, locator `"v0.3 E2E 验证定位 #p42"`, note `"ego-lite + cua-driver 实测核验持久化"`. Verified `projects/source_verifications.json` written on disk (`schema_version: 1`). After full reload, verified badge (`已核验` / `叠层: verified`), locator, and note persisted in UI (verified count `1 -> 2`, `15%`). | [03-sources-verified-overlay.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/03-sources-verified-overlay.png) (`297,334 B`) |
| **5** | **Rehearsal Wrapping Fix + Persistent Rehearsal Logger + Reload Persistence** | **PASS** *(fixed in Wave-2b; verified 10/10 reloads in Wave-2c)* | All 3 rehearsal cards wrapped cleanly with **0 clipped elements** (`clippedCount: 0`). Submitted `lsflow.net` / `"macOS + ego-lite v0.3"` / `FALLBACK_TESTED` / `fallback_verified: true` / `"断网降级预案实测验证通过"`. Verified `projects/rehearsal_logs.json` written on disk (`reh-20261222-074803-c0e1a885`). On reload, log persisted in `rehearsal-log-list` (captured in `04-rehearsal-logs-and-wrap.png`). After Wave-2b fix, Wave-2c verified **10/10 consecutive reloads** render 3 rehearsal cards, zero `"暂无演练场景数据"`, `clippedCount === 0`, and `badge-projects === "1"`. | [04-rehearsal-logs-and-wrap.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/04-rehearsal-logs-and-wrap.png) (`574,755 B`) |
| **6** | **Full Writing Studio CRUD + Live Speaking-Time Estimator** | **PASS** | Created `"v0.3 E2E：历史课堂史料实证工作坊"` (`v0-3-e2e-20261222-075010-1e102012`), verified `project-editor-panel` & `project-editor-textarea`. Appended 271 Chinese chars → `live-time-estimator` updated live (local preview `4,138` chars / `18.8 min`, then debounced `POST /api/tools/estimate-time` settled at `3,299` chars / `15 分钟 (220 字/分)`, `pacing-status-badge`: `UNDER · 留白偏多`). Clicked `btn-save-project` → `PUT /api/projects/<id>` succeeded; both `.json` and `blueprint.md` on disk reflected the edit. `btn-export-project-marp` downloaded `v0.3-E2E：历史课堂史料实证工作坊-marp.md` and `/api/projects/<id>/export?format=marp` returned `200 OK` with `marp: true` (`4,878 B`). 2-step inline delete (`btn-delete-project` → `btn-confirm-delete-project` `"确认删除？"`) fired **zero native alert/confirm dialogs** (`nativeDialogSeen: false`) and removed the project from both UI and `projects/` on disk. | [05-studio-editor-live.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/05-studio-editor-live.png) (`344,932 B`), [06-studio-after-delete.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/06-studio-after-delete.png) (`311,638 B`) |
| **7** | **`cua-driver` Non-Interfering Desktop/Window Verification** | **PASS** | `cua-driver start_session '{"session":"rp-v03-e2e-cua"}'` → `list_apps` & `list_windows` located live `ego lite` window (`pid: 1698`, `window_id: 5965`, `title: "rp-v03-e2e"`, `is_on_screen: false`, bounds `960×1050` at `(22, 30)`). Read-only `get_window_state` (`include_screenshot: false`) confirmed window identity (`window_title: "rp-v03-e2e"`, `ui_tree_revision: 1797925843947316`) while correctly refusing background AX injection (`degraded_reason: "ax_window_unresolved"`) without foreground escalation. Cleanly closed with `cua-driver end_session` (`active: false`). | — |
| **8** | **Visual Screenshot Audit & Clean Teardown** | **PASS** | Inspected all 6 high-res PNGs (`01`–`06`) directly via `read_file`. Removed temporary `projects/rehearsal_logs.json` and `projects/source_verifications.json` (leaving only seeded `ai-20261222-065908-17e42168`). Closed `ego-lite` TaskSpace (`keep: []`), stopped server task, verified `PORT_8765_CLOSED`. | All 6 PNGs verified |

---

## 3. Defects Caught in Round 1 & Verified Fixed in Wave-2b / Wave-2c

### Issue #1 (P1 · Reliability Bug — RESOLVED & VERIFIED 10/10): Intermittent Partial Bootstrap Failure on Page Reload (`request_queue_size = 5`)

- **Round 1 Symptom**:
  - Immediately after `page.reload()` in Step 5, `view-rehearsal` rendered `"暂无演练场景数据"` and `rehearsal-log-list` rendered `"暂无持久化演练实测记录"`, even though `projects/rehearsal_logs.json` existed on disk and `curl http://127.0.0.1:8765/api/rehearsal` + `curl http://127.0.0.1:8765/api/rehearsal/logs` both returned `HTTP 200 OK` with full payloads.
  - Visually captured in [03-sources-verified-overlay.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/03-sources-verified-overlay.png): after the Step 4 reload, the left sidebar `写作与小样工作室` badge dropped to **`0`** instead of **`1`** while `roles=5`, `manuscripts=14`, `sources=2/13` succeeded.
  - **Round 1 Reproduction Stress Test (3 consecutive reloads)**: Run 1 `projects: "1"` (PASS), Run 2 `projects: "0"` (**FAIL**), Run 3 `projects: "1"` (PASS).
- **Root Cause**:
  1. `StudioHTTPServer(ThreadingHTTPServer)` in [server.py](file:///Users/zhoujun/development/report_paper-/src/report_paper/server.py#L93-L101) inherited Python `socketserver.TCPServer.request_queue_size = 5`.
  2. `bootstrapData()` in [app.js](file:///Users/zhoujun/development/report_paper-/web/app.js#L1065-L1135) fired 9 concurrent `fetch()` calls via `Promise.allSettled([...])`, overflowing macOS loopback `listen(5)` and silently dropping 1–3 trailing requests.
- **Wave-2b Fix & Wave-2c Regression Proof**:
  - Increased `StudioHTTPServer.request_queue_size` and added resilient fetch/retry handling in `web/app.js`.
  - **Wave-2c 10-Reload Stress Test (`ego-lite`, `1440×900`, TaskSpace `"rp-v03-reg"`)**: **10/10 PASS** (`runs 1..10` all passed every check: `badge-projects === "1"`, `badge-roles === "5"`, `badge-manuscripts === "14"`, `quality-score-card` contains `"88.4"`, `rehearsal` renders `3` cards with zero `"暂无演练场景数据"`).

### Issue #2 (P3 · Minor Visual/UX Defect — RESOLVED & VERIFIED 14/14): Two AGY Variant Manuscript Tabs Shared Identical Display Text & Badge

- **Round 1 Symptom**:
  - In Round 1, both `manuscript-item-ai-history-lecture--variants--agy-20261122--lecture-manuscript` and `manuscript-item-ai-history-lecture--variants--agy-20261122--lecture-manuscript-chongqing` rendered **`应用为王：AI 如何走进历史教学 [AGY 变体]`**.
- **Root Cause**:
  - Backend `/api/manuscripts` emitted `display_badge: "AGY 变体"` for both files, short-circuiting `deriveManuscriptBadge()` in `web/app.js`.
- **Wave-2b Fix & Wave-2c Regression Proof**:
  - Updated backend manuscript indexer to emit distinct `display_badge` values (`AGY · 标准版`, `AGY · 重庆赛课版`, `AGY · 重庆配套`, `Codex · 标准版`, `Codex · 审计报告`, `Codex · 演示与现场`).
  - **Wave-2c Verification (`ego-lite`)**: **14/14 unique tab labels** (`count === 14`, `uniqueCount === 14`, `duplicates: []`), explicitly confirming `应用为王：AI 如何走进历史教学 AGY · 标准版` and `应用为王：AI 如何走进历史教学 AGY · 重庆赛课版` are distinct. Re-captured and visually verified in [02-manuscripts-disambiguated.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/02-manuscripts-disambiguated.png) (`247,531 B`).

### Cosmetic Note (Non-Blocking)
- In the left sidebar colophon across screenshots `01`–`06`, `周老师教研写作编排系统` wraps its final character (`统`) onto a second line next to `v0.3.0 · Local`. Tightening the font size by `0.5px` or stacking the two lines vertically will keep it on one crisp line in a future polish pass.

---

## 4. Explicit Verdict on All 3 v0.2 UI Fixes

| v0.2 UI Issue | v0.3.0 Final Verdict | Visual & Programmatic Evidence |
|---|---|---|
| **Fix #1: Rehearsal card version-pill clipping / overflow** | **CONFIRMED FIXED** | Inspected [04-rehearsal-logs-and-wrap.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/04-rehearsal-logs-and-wrap.png) and re-verified DOM geometry in Wave-2c (`cardCount: 3`, `clippedCount: 0`, `badge-projects: "1"`): all 3 long version strings (`lsflow.net`, `WPS 网页课件加载项`, `豆包放映窗口`) wrap cleanly inside their pills with zero clipping or horizontal overflow. |
| **Fix #2: Manuscript tab disambiguation badges** | **CONFIRMED FIXED (14/14 distinct)** | Re-captured and visually inspected [02-manuscripts-disambiguated.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/02-manuscripts-disambiguated.png) (`247,531 B`): all 14 manuscript tabs have unique label+badge combinations (`uniqueCount: 14/14`), including distinct `AGY · 标准版` and `AGY · 重庆赛课版` pills. |
| **Fix #3: Toast stacking cap (≤ 3) & manual close buttons** | **CONFIRMED FIXED** | Verified programmatically (5 rapid `btn-run-audit` triggers capped at `maxObservedToasts: 3`, `toast-close` reduced `3 → 2`) and visually in [01-overview-quality.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/01-overview-quality.png), [05-studio-editor-live.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/05-studio-editor-live.png), and [06-studio-after-delete.png](file:///Users/zhoujun/development/report_paper-/docs/eval/screenshots-v03/06-studio-after-delete.png) (max 3 clean dark toasts, each with crisp `×` button). |

---

## 5. Wave-2c Post-Fix Regression & `cua-driver` Observation Log

- **10-Reload Stress Test (`ego-lite`, TaskSpace `"rp-v03-reg"`, `1440×900`, `deviceScaleFactor: 2`)**:
  - Runs `1` through `10`: **10/10 PASS** (`badge-projects: "1"`, `badge-roles: "5"`, `badge-manuscripts: "14"`, `quality-score-card` contains `"88.4"`, `rehearsal` cards `3`, zero `"暂无演练场景数据"`).
- **14/14 Manuscript Tab Uniqueness (`ego-lite`)**:
  - `count: 14`, `uniqueCount: 14`, `duplicates: []`, `hasAgyStandard: true`, `hasAgyChongqing: true`.
- **Rehearsal Clean Verification (`ego-lite`)**:
  - `cardCount: 3`, `clippedCount: 0`, `badgeProjects: "1"`.
- **Read-Only `cua-driver` Observation**:
  - `cua-driver start_session '{"session":"rp-v03-reg-cua"}'` → `list_windows` located live `ego lite` window (`pid: 1698`, `window_id: 6171`, `title: "rp-v03-reg"`, `is_on_screen: false`, bounds `960×1050` at `(22, 30)`).
  - `get_window_state` (`include_screenshot: false`) confirmed exact window identity (`window_title: "rp-v03-reg"`, `ui_tree_revision: 1797926441345659`) with zero foreground escalation (`degraded_reason: "ax_window_unresolved"`).
  - Cleanly closed with `cua-driver end_session` (`active: false`), closed `ego-lite` TaskSpace (`keep: []`), terminated local studio server, and verified `PORT_8765_CLOSED` and `projects/` contains only the curated seeded sample (`ai-20261222-065908-17e42168`).
