# Report Paper Studio — End-to-End GUI Acceptance Test Report

- **Verdict**: `PASS` (All 6 core end-to-end GUI journeys passed with verified live postconditions, real screenshots, and disk persistence verification; 3 minor non-blocking visual/UX polish observations recorded below.)
- **Date**: 2026-12-22
- **Repository**: `/Users/zhoujun/development/report_paper-`
- **Baseline `main` SHA**: `2cb032a86fc8a8233a42ea795b9830fc131ea43c` (`2cb032a`)
- **Server Under Test**: `PYTHONPATH=src python3 -m report_paper serve --host 127.0.0.1 --port 8765` (`Report Paper Studio v0.2.0`, `/api/health` returned `200 OK` with `commit_sha: 2cb032a86fc8a8233a42ea795b9830fc131ea43c`, stopped cleanly after test completion)

## Test Environment & Execution Method

- **`cua-driver` Preflight**:
  - Version: `cua-driver 0.69.0` (`aarch64-macos`, `/Applications/CuaDriver.app/Contents/MacOS/cua-driver`)
  - Daemon status: running (`pid: 3100`, `permission mode: standard`), TCC permissions verified read-only via `cua-driver permissions status --json` (`accessibility: true`, `screen_recording: true`).
  - Note on `cua-driver` isolated Chromium launch: `browser_prepare` (`profile.mode: "isolated_new"`) refused with `browser_route_unavailable` ("no vendor-signed system Chromium executable is available for isolated launch") because Google Chrome / Edge are not installed in `/Applications`; initial background AX verification ran against `Safari.app` (`com.apple.Safari`, session `rp-eval-1`, cleanly closed via `cua-driver end_session`).
- **Final Full-Suite Execution (Per User Override — Non-Interfering `ego-lite`)**:
  - Following 周老师's explicit instruction ("操作ego-lite测试，不影响我的其它操作"), all 6 end-to-end GUI journeys and all 7 final screenshots were executed end-to-end inside **`ego-lite` (`ego-browser` Chromium v2.3.1)** in an isolated `TaskSpace` (`"report-paper-studio-eval"`, tab `p2`, virtual viewport `1440×900` @2x via tab-scoped CDP `Emulation.setDeviceMetricsOverride`).
  - **Zero desktop interference**: Never stole foreground focus, never hijacked the physical cursor, never interacted with user tabs or other apps, and cleanly closed the `TaskSpace` via `task.finish({ keep: [] })`.

---

## Per-Journey Acceptance Results (6/6 PASS)

| # | Journey | Status | Observed Live UI Postconditions | Screenshot Artifact |
|---|---|---|---|---|
| 1 | **Overview & Live Audit** (`总览与流水线`) | **PASS** | Loaded `http://127.0.0.1:8765/` (`讲座报告书写助手 · Report Paper Studio`). Verified KPI cards (`5 角色`, `14 篇`, `1/13` = `8%`, `150/150m` `预算达标`, `3 场景`) and 6-stage pipeline (`STAGE 01`–`STAGE 06`). Clicked `[data-testid="btn-run-audit"]` (`运行全量审计`): status pill updated live from `待核验来源 12 条` → `审计发现待核项 · 2026-12-22 15:07` with audit completion toast (`全量品控审计完成：时长 150/150 分钟，来源核验 1/13。`). | [01-overview.png](screenshots/01-overview.png) (`269,444` bytes, `1440×900` PNG) |
| 2 | **5-Role Skill Library** (`五角色技能库`) | **PASS** | Navigated via `[data-testid="nav-roles"]`. Verified all 5 role cards rendered (`intent-auditor`, `corpus-curator`, `talk-lecture-architect`, `story-evidence-curator`, `text-master`). Clicked `意图审计师` (`role-card-intent-auditor`) → rendered `roles/intent-auditor/SKILL.md`. Clicked `文本大师` (`role-card-text-master`) → SKILL detail panel updated live to `STAGE 05 · TEXT-MASTER` (`roles/text-master/SKILL.md`, 模板 2 / 清单 0 / 示例 1, `角色与触发` & `不可越过的边界`). | [02-roles.png](screenshots/02-roles.png) (`262,282` bytes, `1440×900` PNG) |
| 3 | **Manuscript Reader, 150-Min Budget & Teleprompter** (`成稿阅读与预算`) | **PASS** | Navigated via `[data-testid="nav-manuscripts"]`. Verified 14 manuscript tabs, `150-MINUTE TIME BUDGET MONITOR` (`目标 150 分钟`, `核算 150 分钟 · 预算达标`), visual segmented module duration bar & breakdown, outline sidebar, and manuscript reader. Clicked `[data-testid="btn-teleprompter"]` → dark full-screen `[data-testid="teleprompter-overlay"]` (`LIVE TELEPROMPTER · 提词器模式`) opened with chapter jump, `A-`/`A+`, `开始滚动`, speed slider, timer, and `退出提词器 (ESC)`. Clicked `[data-testid="btn-exit-teleprompter"]` → overlay closed cleanly. | [03-manuscript-budget.png](screenshots/03-manuscript-budget.png) (`294,270` bytes, `1440×900` PNG)<br>[03b-teleprompter.png](screenshots/03b-teleprompter.png) (`183,314` bytes, `1440×900` PNG) |
| 4 | **Source Provenance Audit** (`来源溯源审计`) | **PASS** | Navigated via `[data-testid="nav-sources"]`. Verified initial table rendered all **13** rows (`全部 (13)`, `已核验 (1)`, `待核验 (12)`, `8%`). Clicked `[data-testid="filter-sources-pending"]` (`待核验 (12)`) → table filtered live to **12** rows (`0` verified rows), with all **12/12** rows displaying explicit `能证明` (green) and `不能证明` (amber) evidence boundary blocks. | [04-sources.png](screenshots/04-sources.png) (`292,949` bytes, `1440×900` PNG) |
| 5 | **Rehearsal & Offline Fallback** (`现场演练与降级`) | **PASS** | Navigated via `[data-testid="nav-rehearsal"]`. Verified 3 demo rehearsal cards (`lsflow.net`, `WPS 网页课件加载项`, `豆包放映窗口`) with 7 total checklist checkboxes. Clicked `[data-testid="toggle-offline-drill"]` → button toggled `模拟断网：高亮离线降级预案` → `退出断网降级高亮`, toast confirmed `已开启断网模拟视角：请逐一确认 3 张卡片底部的离线降级动作。`, and offline fallback containers highlighted. Checked first prerequisite checkbox (`指定演示账号、可访问环境、目标课题、缓存状态`) → progress updated live to `1 / 7 项前置检查已完成（14%）`. | [05-rehearsal.png](screenshots/05-rehearsal.png) (`390,101` bytes, `1440×900` PNG) |
| 6 | **Interactive Sample Generator** (`成品小样生成器`) | **PASS** | Navigated via `[data-testid="nav-studio"]`. Verified seeded 90-min sample project (`AI 重构中学历史课堂：从备课到赛课实战`, `90 分钟`) appeared in `已保存项目历史 (1)`. Filled `[data-testid="input-title"]` with `"CUA实测：史料实证教学工作坊"` and clicked `[data-testid="btn-generate-blueprint"]`. Verified all 6 blueprint stages (`01 意图审计闸门` through `06 品控与溯源自检报告`) rendered live with `自动品控通过 · AUTO-AUDIT PASS` badge and archive count incremented to `已保存项目历史 (2)`. Verified on-disk persistence before cleanup (see below). | [06-studio-generated.png](screenshots/06-studio-generated.png) (`356,065` bytes, `1440×900` PNG) |

---

## Journey 6 Disk Persistence Proof & Cleanup

Generating `"CUA实测：史料实证教学工作坊"` via the live UI persisted both JSON and Markdown artifacts under `/Users/zhoujun/development/report_paper-/projects/`:

- `/Users/zhoujun/development/report_paper-/projects/cua-20261222-070717-63cb809f.json` — **`24,312` bytes**
- `/Users/zhoujun/development/report_paper-/projects/cua-20261222-070717-63cb809f/blueprint.md` — **`10,228` bytes**

After verifying both files on disk and capturing `06-studio-generated.png`, the temporary test project (`cua-20261222-070717-63cb809f` and `cua-20261222-070717-63cb809f.json`) was removed so `projects/` retains only the curated baseline sample (`ai-20261222-065908-17e42168`).

---

## Minor Visual / UX Observations (Non-Blocking)

Visual inspection of all 7 captured `1440×900` PNG screenshots confirmed zero blank screens, zero broken charts, and clean typography throughout. Three minor non-blocking polish opportunities were observed for future iterations:

1. **Rehearsal card header pill horizontal clipping (`05-rehearsal.png`)**: In the 3-column rehearsal grid at `1440px` width, the monospace version metadata pill (e.g., `package.json 为 0.1.0 | HEAD 813093146e89 | 有未跟踪审计文档`) and the `核验记录` line clip slightly at the right edge of each card (likely missing `min-width: 0` on grid children or `white-space: normal; overflow-wrap: anywhere` on the pill).
2. **Duplicate manuscript tab titles (`03-manuscript-budget.png`)**: Several of the 14 manuscript pills display identical H1 titles (`应用为王：AI 如何走进历史教学` appears 5 times, and the Chongqing companion pack appears twice) without showing the distinguishing filename or subfolder badge.
3. **Toast stack accumulation on rapid transitions (`06-studio-generated.png`)**: Rapid back-to-back actions across views accumulate multiple dark toast banners in the bottom-right corner (`#toast-container`), briefly overlapping the bottom-right text of the active card before auto-dismissal; capping visible toasts (e.g. max 1–2) or adding a dismiss button would keep the reading pane unobstructed.

*(Note: The small floating purple/blue icon on the far right edge of the `ego-lite` screenshots is a user browser extension overlay injected by `ego-lite`, not part of Report Paper Studio.)*

---

## Cleanup Verification

- `cua-driver` session `rp-eval-1`: closed via `cua-driver end_session` (daemon left untouched).
- `ego-browser` TaskSpace `report-paper-studio-eval`: closed via `task.finish({ keep: [] })`.
- Local Report Paper Studio server (`127.0.0.1:8765`): terminated cleanly.
- Temporary CUA project under `projects/`: cleaned up after disk proof.
- Scope check: Only `docs/eval/cua-test-report.md` and `docs/eval/screenshots/*.png` were written.
