# 代码级审计基线与 MIT 公理设计映射报告（Issue #7）

- **主审计对象仓库**：`/Users/zhoujun/development/report_paper-`（`report-paper` **v0.4.1**）
- **主仓库远程 URL**：`https://github.com/netbaby7503/report_paper-`
- **主仓库基线分支与 SHA**：`main` @ `7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0`（短 SHA：`7d95c49`，`feat(studio): advance #1/#7/#9/#11 to full-run Report Paper Studio v0.4.0`）
- **审计更新日期**：2026-12-22
- **不可变 GitHub 锚定清单（机读权威源）**：[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json)
- **代码级 MIT 公理设计正式审计报告**：[docs/architecture/mit-code-audit-report.md](mit-code-audit-report.md)
- **自动化基线核验工具**：[tools/audit_code_baseline.py](../../tools/audit_code_baseline.py)（纯 Python 3 标准库、只读巡检、支持 `--json`、4 项 Issue #7 验收标准确定性判定与 CI 优雅降级）
- **方法论依据**：MIT 公理设计（Axiomatic Design：独立公理 Independence Axiom + 信息公理 Information Axiom）与本仓库 [mit-code-audit-report.md](mit-code-audit-report.md)、[github-benchmark.md](github-benchmark.md)、[progress-audit.md](progress-audit.md)、[v03-issue-roadmap.md](v03-issue-roadmap.md)、[cua-test-report-v03.md](../eval/cua-test-report-v03.md)；讲座文档级审计见 [MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md)（已加注「不得作为代码合并放行意见」隔离声明）
- **对应 GitHub Issue**：`#7`（`[P0] 补齐代码级审计的目标仓库、PR 与基线`）

> **严格审计边界声明（Audit Boundary）**：
> 1. **权威基线与本机工作区分离**：跨机器可定位的代码级基线以 [docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json) 中锚定的**不可变 GitHub 远程仓库 URL、精确提交 SHA / Tag 与 Compare / PR 链接**为唯一权威依据；本报告第 2.2 节记录的本机同级目录检出状态仅作为**本地工作站只读观测注记（Local Workstation Checkout Notes）**，不替代不可变 GitHub 基线。
> 2. **文档审计与代码放行严格隔离**：[outputs/ai-history-lecture/MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md) 仅针对讲座文档交付链，**不得作为代码合并放行意见**；代码级评审仅以 [docs/architecture/mit-code-audit-report.md](mit-code-audit-report.md)、[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json) 及可复现测试输出为准。
> 3. **严禁越界声明**：静态文档复核或基线元数据采集**绝不等同于**外部仓库的代码合并放行审批（Merge Approval）；任何处于 `dirty` 状态的本机工作副本（WIP），**绝不**被宣称为干净的 release tag 或不可变证据快照。

---

## 1. 主仓库 MIT 公理设计映射：CN → FR → DP

### 1.1 客户需求（Customer Needs, CN）

| CN ID | 需求描述（来自周老师教研写作工作流与 Issue #1 / #7 / #9 / #11 / #12–#15） |
|---|---|
| **CN-1** | 将 5 个专业写作角色与终审闸门固化为可机读、可发现、可扩展的声明式 SOP，并确保成稿与变体标签 100% 唯一可辨识。 |
| **CN-2** | 对 150 分钟等任意时长讲座执行确定性、可复现的时间预算核验与实时口播讲速估算，避免人工口算偏差。 |
| **CN-3** | 对内部个人语料与外部史料/代码证据执行结构化溯源审计，并提供无损核验叠层记录跟进线索，禁止篡改原始 `sources.yaml` 或静默升级。 |
| **CN-4** | 用确定性评分卡 + 不可抵消的硬红线阻断器（Hard Blockers）检验交付质量，并在工作台前端清晰呈现，绝不以高总分掩盖关键错误。 |
| **CN-5** | 通过 6 阶段流水线生成精确分钟预算的讲座蓝图小样，并支持原地编辑、保存、单项目导出、删除与演练日志持久化。 |
| **CN-6** | 一键导出零外部依赖、符合 Marp 规范的离线单文件演讲提词与降级交付包，保障现场断网可用。 |
| **CN-7** | 提供高并发不丢包、离线优先、零第三方运行时依赖的本地 REST API + Web 工作室（含全屏提词器、7 项自检 `doctor`、本地语料检索引擎、PM 推进报告与一键启动器）。 |
| **CN-8** | 提供可重复运行的跨仓库只读代码审计基线工具与机读锚定清单，确定性验证全部 4 项 Issue #7 验收标准，区分不可变 GitHub 锚定基线与本地工作站 WIP，并在 CI/干净克隆环境下优雅降级。 |

### 1.2 功能需求（FR）→ 设计参数（DP）映射表（基线 `7d95c49` 实测代码规模）

| FR ID | 功能需求（Functional Requirement） | DP ID | 设计参数 / 代码模块（Design Parameter） | 对应源码路径与实测行数 |
|---|---|---|---|---|
| **FR-1** | 声明式注册与动态发现 5 角色协议、阶段契约与 14 份成稿（100% 唯一 `display_badge`） | **DP-1** | `roles/manifest.json` + `roles_registry` 动态发现、变体区分徽标与路径安全校验 | [roles/manifest.json](../../roles/manifest.json)、[roles_registry.py](../../src/report_paper/roles_registry.py)（449 行） |
| **FR-2** | 确定性核算分段时长、来源结构校验（合并无损核验叠层）、演练证据包校验与 PM 推进报告汇总 | **DP-2** | `audit_engine` + `pm_report` 纯标准库解析引擎 + CLI 工具桥接（`audit_lecture_budget.py` / `check_sources.py` / `verify_rehearsal_bundle.py`） | [audit_engine.py](../../src/report_paper/audit_engine.py)（1,364 行）、[pm_report.py](../../src/report_paper/pm_report.py)（398 行）、[audit_lecture_budget.py](../../tools/audit_lecture_budget.py)（310 行）、[check_sources.py](../../tools/check_sources.py)（404 行）、[verify_rehearsal_bundle.py](../../tools/verify_rehearsal_bundle.py)（367 行） |
| **FR-3** | 执行 100 分 5 维度确定性评分与 4 项不可抵消硬红线阻断 | **DP-3** | `quality_scorer.evaluate_quality`（4 项 `hard_blockers` + 5 维度 100 分量规 + `BLOCKED` 等级覆写） | [quality_scorer.py](../../src/report_paper/quality_scorer.py)（418 行） |
| **FR-4** | 执行 6 阶段蓝图生成 + 完整项目 CRUD + 本地语料结构化检索 | **DP-4** | `pipeline`（Hamilton 最大余数法精确分配 + 原子更新 `projects/<slug>.json` & `blueprint.md` + 单项目 Markdown/Marp 导出）+ `corpus_search` | [pipeline.py](../../src/report_paper/pipeline.py)（1,032 行）、[corpus_search.py](../../src/report_paper/corpus_search.py)（303 行） |
| **FR-5** | 生成单文件 Marp 兼容离线演讲幻灯片、讲者备注与溯源/降级摘要 | **DP-5** | `exporter.build_presenter_bundle` / `export_presenter_bundle`（Marp frontmatter + `<!-- notes -->` 注释净化） | [exporter.py](../../src/report_paper/exporter.py)（416 行） |
| **FR-6** | 持久化演练实测日志、无损来源核验叠层与实时口播讲速估算 | **DP-6** | `storage`（线程锁 + 临时文件 `fsync` + `os.replace` 原子写盘、保留文件名与 `/api/projects` 强隔离、同源可读字数估算） | [storage.py](../../src/report_paper/storage.py)（344 行） |
| **FR-7** | 7 项开箱自检诊断与零配置一键启动（端口冲突自动顺延） | **DP-7** | `doctor.run_doctor`（7 项探针）+ `scripts/start_studio.sh`（自动预检 + `8765–8780` 端口探测） | [doctor.py](../../src/report_paper/doctor.py)（379 行）、[start_studio.sh](../../scripts/start_studio.sh) |
| **FR-8** | 提供高并发本地 HTTP REST API、静态资源托管与统一 CLI 入口 | **DP-8** | `server.StudioHTTPServer`（`ThreadingHTTPServer`、`request_queue_size = 128`、`allow_reuse_address = True`、全量 CORS + 路径穿越拦截）与 `cli.main`（`serve/audit/generate/export/doctor`） | [server.py](../../src/report_paper/server.py)（653 行）、[cli.py](../../src/report_paper/cli.py)（239 行）、[__main__.py](../../src/report_paper/__main__.py)（8 行）、[__init__.py](../../src/report_paper/__init__.py)（7 行） |
| **FR-9** | 提供 6 视图离线交互工作台（质量评分、CRUD 编辑、讲速估算、日志/叠层、提词器、PM 全量状态） | **DP-9** | 原生 HTML/CSS/Vanilla JS SPA（幂等 `GET` 网络错误 1 次 `120ms` 自动重试、XSS 安全渲染、零原生 `alert`/`confirm`、Toast 上限 ≤ 3） | [web/index.html](../../web/index.html)（192 行）、[web/styles.css](../../web/styles.css)（2,852 行）、[web/app.js](../../web/app.js)（4,583 行） |
| **FR-10** | 自动化核验主仓库 FR→DP 代码基线、校验 `audit-baseline-manifest.json` 全部 4 项 Issue #7 验收标准并只读盘点本机外部检出（含 CI 优雅降级） | **DP-10** | `tools/audit_code_baseline.py`（`audit_baseline(repo_root)` + `--json` CLI + 4 项 `issue_7_criteria` 判定 + 凭据脱敏）+ `docs/architecture/audit-baseline-manifest.json` | [audit_code_baseline.py](../../tools/audit_code_baseline.py)、[audit-baseline-manifest.json](audit-baseline-manifest.json)、[mit-code-audit-report.md](mit-code-audit-report.md)、[test_code_baseline.py](../../tests/test_code_baseline.py) |

> 基线 `7d95c49` 实测规模：主仓库 `src/report_paper/` 共 13 个 Python 模块、**6,010 行**纯标准库代码；`web/` 共 3 个静态资源文件、**7,627 行**零构建前端代码；`tools/` 共 4 个零依赖 CLI 审计工具；`tests/` 共 8 个自动化测试模块。

### 1.3 设计矩阵与公理检验（Design Matrix）

模块依赖严格保持**下三角解耦结构（Decoupled / Lower-Triangular）**，无循环依赖（`DP-10` 独立于运行时服务，仅以只读方式观测仓库文件系统、锚定清单与 Git 元数据）：

| FR \ DP | DP-1 (`roles`) | DP-2 (`audit`/`pm`) | DP-3 (`quality`) | DP-4 (`pipeline`/`corpus`) | DP-5 (`exporter`) | DP-6 (`storage`) | DP-7 (`doctor`) | DP-8 (`server`/`cli`) | DP-9 (`web`) | DP-10 (`baseline`) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **FR-1** | **X** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-2** | x | **X** | 0 | 0 | 0 | x | 0 | 0 | 0 | 0 |
| **FR-3** | x | x | **X** | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-4** | 0 | x | 0 | **X** | x | x | 0 | 0 | 0 | 0 |
| **FR-5** | x | x | 0 | 0 | **X** | 0 | 0 | 0 | 0 | 0 |
| **FR-6** | 0 | x | 0 | 0 | 0 | **X** | 0 | 0 | 0 | 0 |
| **FR-7** | x | x | x | 0 | 0 | 0 | **X** | 0 | 0 | 0 |
| **FR-8** | x | x | x | x | x | x | x | **X** | 0 | 0 |
| **FR-9** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | x (HTTP) | **X** | 0 |
| **FR-10** | x (fs) | x (fs) | x (fs) | x (fs) | x (fs) | x (fs) | x (fs) | x (fs) | x (fs) | **X** |

- **独立公理（Independence Axiom）结论**：主仓库各核心 DP 职责正交，无双向耦合；`DP-10`（`tools/audit_code_baseline.py`）仅做只读文件、清单与 Git 元数据探查，不向运行时业务模块注入反向依赖；详细模块级公理诊断与风险审查见 [docs/architecture/mit-code-audit-report.md](mit-code-audit-report.md)。
- **信息公理（Information Axiom）结论**：`pyproject.toml` 保持 `dependencies = []`（纯 Python 3.10+ 标准库），前端零构建依赖，基线核验脚本同样零第三方依赖，在无外部兄弟仓库的 CI / 干净克隆中可 100% 确定性验证主仓库基线与不可变清单。

---

## 2. 不可变 GitHub 锚定基线 vs 本地工作站检出注记

### 2.1 权威基线：不可变 GitHub 锚定清单（Pinned Immutable GitHub Baselines）

所有可跨机器定位的目标仓库、基线提交（`base_commit` / `head_commit` / `pinned_commit`）、Compare / PR 链接、可复现校验命令与实测结果均集中固化在机读权威清单 **[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json)**，并由 `tools/audit_code_baseline.py` 自动加载校验（输出于 JSON 字段 `pinned_manifest_summary` 与 `issue_7_criteria`）：

- **主仓库 `report_paper-`**：`https://github.com/netbaby7503/report_paper-`，锚定 `main` 基线提交 `7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0`（`v0.4.1` 审计交付对象），配套 Compare URL、完整 `reproducible_commands` 与 `verified_results`。
- **外部关联组件（3 仓库）**：`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins` 均在 [audit-baseline-manifest.json](audit-baseline-manifest.json) 中登记各自的不可变 `remote_url`、`pinned_ref`、40 位 `pinned_commit`、`compare_or_pr_urls` 与 `reproducible_commands`。
- **审计隔离属性**：清单顶层显式声明 `"doc_audit_is_not_merge_approval": true`，与 [outputs/ai-history-lecture/MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md) 顶部「不得作为代码合并放行意见」横幅双向校验。

> 审阅者无需访问维护者本机磁盘，仅凭 [audit-baseline-manifest.json](audit-baseline-manifest.json) 中的 GitHub Compare / PR 链接与 40 位 SHA 即可在任意机器复现全部基线差异定位。

### 2.2 本机观测注记：本地工作站同级检出快照（Local Workstation Checkout Notes，2026-12-22 实测）

以下为 2026-12-22 在维护者本地工作站通过严格只读 `git -C ...` 采集的兄弟目录状态，**仅作本机 WIP 风险提示，绝不替代第 2.1 节的不可变 GitHub 锚定基线**；在 CI 或干净克隆环境中，`tools/audit_code_baseline.py` 会将缺失的兄弟目录优雅降级为 `not_present_on_host`：

| 本地检出别名 / 目录 | 对应讲稿案例 | 远程 `origin` URL（已脱敏） | 当前分支 | 精确 `HEAD` SHA（短 SHA / Tag） | 工作区状态与脏项统计 | 磁盘已核验关键 FR→DP 文件 | 本地可复现测试 / 构建命令 | 本机 WIP 隔离结论 |
|---|---|---|---|---|---|---|---|---|
| **`lesson-plan-web`** (`../lesson-plan-web`) | `lsflow.net` 备课工作流（本机主检出） | `https://github.com/netbaby7503/lesson-plan-web` | `main` | `f00a3d7c80f845ce61a14fea3be6cbfb526c72e7` (`f00a3d7`, 无 tag) | **`dirty`**（4 个已追踪前端文件未提交：`src/App.css`, `src/components/AuthBar.tsx`, `src/components/Icon.tsx`, `src/pages/AuthGate.tsx`） | `worker/lib/steps.ts` (47L)、`worker/services/state.ts` (52L)、`worker/routes/steps.ts` (2,315L)、`worker/services/repository.ts` (953L)、`package.json` (`v0.1.0`) | `npm test`、`npm run lint`、`npm run build` | **本机 WIP（非干净副本）**：审计定位须以 [audit-baseline-manifest.json](audit-baseline-manifest.json) 中的不可变 GitHub 锚定提交/Compare URL 为准，禁止把本地脏目录视作干净基线。 |
| **`lesson-plan-web/lesson-plan-web-2`** (`../workspaces/lesson-plan-web/lesson-plan-web-2`) | `lsflow.net` 备课工作流（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/lesson-plan-web` | `netbaby7503/issue-59-pbt-invariants` | `09c6c407cfa8bef7646983a64073a574cb28aa54` (`09c6c40`, 无 tag) | **`clean`**（0 脏项） | `worker/lib/steps.ts` (47L)、`worker/services/state.ts` (55L)、`worker/routes/steps.ts` (2,315L)、`worker/services/repository.ts` (953L) | `npm test`、`npm run test:ci`、`npm run build` | **分支干净但未锁 release tag**：仅作隔离复现参考，以 GitHub 锚定清单为准。 |
| **`Plug-ins`** (`../Plug-ins`) | WPS 互动网页加载项（本机主检出） | `https://github.com/netbaby7503/Plug-ins` | `main` | `0723982ba5d9266be4d794935c6c709e84e88875` (`0723982`, tag **`v0.3.28`**) | **`clean`**（0 脏项） | `addon/js/sync.js` (248L)、`addon/js/main.js` (369L)、`Cargo.toml` (14L)、`src-tauri/Cargo.toml` (21L)、`crates/` (17 files)、`package.json` (`v0.3.28`) | `npm test`、`npm run check`（含 `cargo test` + `clippy`）、`npm run build` | **与不可变 tag `v0.3.28` 一致且干净**：源码合并审批与 WPS 真机演练（Issue #11）仍属独立门禁。 |
| **`Plug-ins/wps`** (`../workspaces/Plug-ins/wps`) | WPS 互动网页加载项（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/Plug-ins` | `netbaby7503/payment-verification` | `0723982ba5d9266be4d794935c6c709e84e88875` (`0723982`, tag **`v0.3.28`**) | **`clean`**（0 脏项） | `addon/js/sync.js` (248L)、`addon/js/main.js` (369L)、`Cargo.toml`、`src-tauri/Cargo.toml`、`crates/` | `npm test`、`npm run check`、`npm run build` | **与主检出 `v0.3.28` 一致且干净**。 |
| **`doubao_plug-ins`** (`../doubao_plug-ins`) | 豆包放映窗口 / SlideTalk（本机主检出） | `https://github.com/netbaby7503/doubao_plug-ins` | `feat/alipay-payment-verification` | `41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc` (`41bd9b0`, tag **`v2.0.20`**) | **`dirty`**（20 个未跟踪构建产物：`release/SlideTalk-*.dmg` 与 `*.exe`；0 处已追踪源码修改） | `prototype/m1-mac-native/src/main.cjs` (1,221L)、`prototype/m1-mac-native/src/watcher.swift` (1,067L)、`prototype/m1-mac-native/package.json` (`v1.2.6`) | `npm --prefix prototype/m1-mac-native test`、`npm --prefix prototype/m1-mac-native run test:swift` | **本机工作区含未跟踪构建产物（`dirty`）**：绝不可把脏目录宣称为干净发布副本；跨机复现以 GitHub 锚定 `v2.0.20` 干净克隆为准。 |
| **`doubao_plug-ins/issue-1`** (`../workspaces/doubao_plug-ins/issue-1`) | 豆包放映窗口 / SlideTalk（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/doubao_plug-ins` | `codex/fix-windows-slideshow` | `adea21ebef6302778e99dec99bd7da6542db252f` (`adea21e`, 无 tag) | **`dirty`**（29 项脏状态：26 个已追踪 `release/SHA256SUMS-*` 与 `release/Testing-*` 被本地删除 + 3 个未跟踪安装包） | `prototype/m1-mac-native/src/main.cjs` (1,221L)、`prototype/m1-mac-native/src/watcher.swift` (959L)、`prototype/m1-mac-native/package.json` (`v1.2.6`) | `npm --prefix prototype/m1-mac-native test`、`npm --prefix prototype/m1-mac-native run test:swift` | **严格阻断作为不可变基线**：本地工作树存在大量删除与未跟踪产物，仅作历史观测注记。 |

---

## 3. 主仓库模块边界与契约清单

| 模块 | 职责边界（负责） | 显式排除（不负责） | 公开接口 |
|---|---|---|---|
| `roles_registry.py` | 读取 `roles/manifest.json`、发现 `roles/*/SKILL.md` 及模板/清单/样例、索引 `outputs/**/*.md` 并生成 100% 唯一 `display_badge`（区分 AGY/Codex 变体）、校验标识符防穿越 | 不执行网络检索、不修改角色 Markdown、不执行评分 | `load_roles_manifest`, `discover_roles`, `discover_manuscripts`, `get_manuscript_by_id`, `is_safe_identifier` |
| `audit_engine.py` | 核算分段分钟预算、解析 JSON/YAML `sources.yaml` 并无损合并核验叠层、解析演练证据表、桥接 `audit_code_baseline.py`、汇总 `overview` 与全量审计 | 不改写 `sources.yaml`、不虚构原始核验状态 | `audit_budget_markdown`, `audit_budget`, `audit_sources`, `audit_rehearsal`, `audit_code_baseline`, `run_full_audit`, `build_overview`, `get_git_commit_sha` |
| `pm_report.py` | 汇总 #1 / #7 / #9 / #11 四大议题的实时闭环推进报告与交付就绪度摘要 | 不篡改底层审计结果、不直接写盘业务数据源 | `build_pm_progress_report` |
| `quality_scorer.py` | 执行 4 项不可抵消硬红线（预算精确闭环、来源零结构错误、演示降级预案非空、五角色全覆盖）与 100 分 5 维度量规 | 不调用非确定性 LLM 兜底、不用总分覆盖 `BLOCKED` | `evaluate_quality` |
| `pipeline.py` | 运行 6 阶段确定性生成流水线（Hamilton 精确分钟分配），并提供单项目读取、原地修订、安全删除与 Markdown/Marp 导出 | 不覆盖 `outputs/` 权威成稿、不暴露保留存储文件（`rehearsal_logs` / `source_verifications`） | `generate_project`, `list_projects`, `get_project`, `update_project`, `delete_project`, `export_project` |
| `corpus_search.py` | 对本地个人语料库执行只读结构化检索、片段摘要与来源归属标注 | 不执行外部网络爬取、不修改原始语料文件 | 本地语料检索公开 API |
| `storage.py` | 线程安全原子写入（`fsync` + `os.replace`）、持久化演练日志（`rehearsal_logs.json`）、无损来源核验叠层（`source_verifications.json`）与实时讲速估算 | 不修改原始 `sources.yaml`、不处理 HTTP 协议细节 | `estimate_speaking_time`, `load_rehearsal_logs`, `append_rehearsal_log`, `load_source_verifications`, `save_source_verification`, `atomic_write_text`, `atomic_write_json` |
| `exporter.py` | 将带时长标记的讲稿转为单文件 Marp Markdown 幻灯片 + `<!-- speaker notes -->` + 溯源边界与离线降级速查页 | 不依赖 `marp-cli` 或 Node 进程、不伪造已核验状态 | `build_presenter_bundle`, `export_presenter_bundle` |
| `doctor.py` | 执行 7 项开箱自检（Python 版本、五角色与 manifest、讲稿与预算、`sources.yaml`、`web/` 静态资源、`projects/` 可写探针、本地回环端口） | 不修改业务数据、不在 `projects/` 遗留探针临时文件 | `run_doctor`, `format_doctor_report` |
| `scripts/start_studio.sh` | 自动定位仓库根目录、先执行 `report_paper doctor` 预检、检测目标端口占用并在 `8765–8780` 自动顺延空闲端口后启动服务 | 不安装外部包、不修改仓库源码 | 可执行 Bash 启动脚本 `./scripts/start_studio.sh [port]` |
| `server.py` | 托管 `web/` 静态资源与 `/api/*` REST JSON 接口（`GET`/`POST`/`PUT`/`DELETE`/`OPTIONS`），设置 `request_queue_size = 128` 承载高并发页面加载，强制 1 MiB 请求体上限与路径穿越阻断 | 不承载业务逻辑计算（纯委托至引擎层） | `create_server`, `StudioHTTPServer`, `StudioRequestHandler` |
| `cli.py` | 提供 `serve` / `audit` / `generate` / `export` / `doctor` 子命令及仓库根目录自动探测 | 不绕过引擎层校验 | `build_parser`, `main`, `detect_repo_root` |
| `web/` | 6 视图工作室界面（质量评分+4红线、唯一成稿标签+Marp导出、来源内联叠层、演练日志+不裁切卡片、项目完整 CRUD+实时讲速、全屏提词器）；幂等 `GET` 网络异常 1 次 `120ms` 重试 | 不信任未转义文本（所有动态渲染均经 `escapeHtml`/`safeUrl`）、零原生 `alert`/`confirm` | 静态资源 `/`, `/styles.css`, `/app.js` |
| `tools/audit_code_baseline.py` | 校验主仓库 Git 基线、核心 FR→DP 模块、MIT 文档与测试集；加载并校验 `docs/architecture/audit-baseline-manifest.json` 全部 4 项 `issue_7_criteria`；只读巡检本机外部检出（缺失时降级为 `not_present_on_host`） | 不修改任何主/外部仓库、不替代外部仓库 PR 代码评审或合并批准 | `audit_baseline`, `sanitize_remote_url`, `format_human_report`, `main` |

---

## 4. 安全、并发与工程不变量清单

1. **高并发 Reload 可靠性保障**：`StudioHTTPServer` 显式设置 `request_queue_size = 128` 与 `allow_reuse_address = True`，由并发压测守护；前端 `apiRequest()` 仅对幂等 `GET` 网络异常执行 1 次 `120ms` 退避重试。
2. **成稿变体标签唯一性不变量**：`roles_registry._derive_display_badge` 确保 `outputs/` 下全部 14 份成稿 `(title, display_badge)` 100% 唯一。
3. **路径穿越与保留存储隔离防护**：API 标识符经 `is_safe_identifier` 拦截 `..`/`/`/`\`/`\x00`，所有读写路径经 `Path.resolve().is_relative_to(...)` 二次锁死；`RESERVED_PROJECT_FILENAMES` 禁止 `/api/projects*` 访问或删除 `rehearsal_logs.json` 与 `source_verifications.json`。
4. **原子写入与无损溯源原则**：`storage.atomic_write_text` / `atomic_write_json` 采用同目录临时文件 + `fsync` + `os.replace` + 线程锁；原始 `sources.yaml` 字节级不可变。
5. **跨仓库只读、凭据脱敏与基线隔离原则**：`tools/audit_code_baseline.py` 仅执行只读 `git -C` 查询，远程 URL 经 `sanitize_remote_url()` 剥离任何潜在 `userinfo:token@` 凭据；缺少外部兄弟目录时优雅降级为 `not_present_on_host`；不可变 GitHub 锚定基线与本地工作站 WIP 在人类可读与 JSON 输出中严格分栏。

---

## 5. 可复现 CLI 审计与验证命令

在仓库根目录 `/Users/zhoujun/development/report_paper-`（基线 `main` SHA `7d95c49`）下执行：

```bash
# 1. 多仓库代码审计基线巡检与 Issue #7 四项验收判定（人类可读报告）
python3 -B tools/audit_code_baseline.py

# 2. 多仓库代码审计基线巡检（机读 JSON 输出，含 issue_7_criteria / issue_7_ready / pinned_manifest_summary）
python3 -B tools/audit_code_baseline.py --json

# 3. 代码基线工具与 Issue #7 四项验收标准单元测试（11 项用例，含正例、缺失隔离横幅与缺失外部 Compare URL 负例）
python3 -B -m unittest tests/test_code_baseline.py -v

# 4. 全量 Python 单元、并发压测与实时 HTTP API 集成测试
PYTHONPATH=src python3 -B -m unittest discover -s tests -v

# 5. 7 项开箱自检诊断（应返回 7/7 PASS，退出码 0）
PYTHONPATH=src python3 -m report_paper doctor

# 6. 150 分钟主讲稿（标准版 + 重庆赛课优化版）预算可重复核验
python3 -B tools/audit_lecture_budget.py

# 7. sources.yaml 来源清单校验（非严格模式应返回 0 errors）
python3 -B tools/check_sources.py

# 8. 前端 JS 与启动脚本静态语法检查
node --check web/app.js && bash -n scripts/start_studio.sh
```

---

## 6. Issue #7 四项验收标准与精确核验路径（Deterministic Verification Matrix）

下表逐条对应 GitHub Issue #7 的 4 项验收标准，每一项均由 [tools/audit_code_baseline.py](../../tools/audit_code_baseline.py) 确定性计算并在 `--json` 的 `issue_7_criteria` 与 `issue_7_ready` 中输出：

| # | 验收标准（`issue_7_criteria` 键） | 验收判定规则（确定性代码逻辑） | 精确核验文件与自动化路径 |
|---|---|---|---|
| **1** | **改动范围可定位（`diff_locatable`）** | [docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json) 存在且为合法 JSON；主仓库 `remote_url`、`base_commit`、`head_commit`、`compare_url` 均非空；3 个外部关联组件（`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins`）均具备非空 `remote_url`、`pinned_commit` 与 `compare_or_pr_urls`（与本机 WIP 严格隔离）。 | 清单：[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json)<br>核验：`python3 -B tools/audit_code_baseline.py --json` → `issue_7_criteria.diff_locatable` & `pinned_manifest_summary`<br>单测：`tests/test_code_baseline.py::SyntheticFixtureBaselineTests::test_issue_7_criteria_fails_when_external_compare_url_missing` |
| **2** | **CN / FR / DP 映射显式完备（`cn_fr_explicit`）** | [docs/architecture/code-audit-baseline.md](code-audit-baseline.md) 与 [docs/architecture/mit-code-audit-report.md](mit-code-audit-report.md) 均存在、非空且包含明确的 Markdown 标题及 `CN` / `FR` / `DP` 映射章节（若清单中显式声明了 `cn_fr_dp_doc` / `code_audit_report` 路径，亦同步校验）。 | 基线文档：[docs/architecture/code-audit-baseline.md](code-audit-baseline.md)<br>代码审计报告：[docs/architecture/mit-code-audit-report.md](mit-code-audit-report.md)<br>核验：`issue_7_criteria.cn_fr_explicit` |
| **3** | **核验命令与实测结果可复现（`checks_reproducible`）** | 主仓库 `primary_baseline_status == "PASS"`；清单中主仓库及全部 3 个外部组件均提供非空 `reproducible_commands`；且清单记录非空 `verified_results` 实测结果。 | 工具：[tools/audit_code_baseline.py](../../tools/audit_code_baseline.py)<br>清单：[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json)<br>单测：`python3 -B -m unittest tests/test_code_baseline.py -v`（全部通过）<br>核验：`issue_7_criteria.checks_reproducible` |
| **4** | **文档审计与代码合并放行严格隔离（`doc_audit_isolated`）** | 清单显式声明 `"doc_audit_is_not_merge_approval": true`（严格布尔值）；且 [outputs/ai-history-lecture/MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md) 顶部隔离横幅包含精确边界声明 `不得作为代码合并放行意见`。 | 隔离清单：[docs/architecture/audit-baseline-manifest.json](audit-baseline-manifest.json)<br>文档横幅：[outputs/ai-history-lecture/MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md)<br>单测：`tests/test_code_baseline.py::SyntheticFixtureBaselineTests::test_issue_7_criteria_fails_when_doc_guardrail_missing`<br>核验：`issue_7_criteria.doc_audit_isolated` |

> **总闸门公式**：`issue_7_ready = (primary_baseline_status == "PASS") and (issue_7_criteria_passed == 4)`。当全部 4 项为 `true` 时，CLI 人类可读报告输出 `Issue #7 Acceptance : 4/4 (READY)`；任一前置条件缺失（例如隔离测试夹具未提供 manifest 或缺失隔离横幅）时，主仓库基线校验仍按事实优雅运行，同时 `issue_7_ready` 精确报告为 `false`（`PENDING`），绝不静默误放行。

---

## 7. 外部仓库后续独立门禁提醒（不阻塞主仓 Issue #7 基线闭环）

- **不可变 GitHub 锚定基线已与本机 WIP 彻底解耦**：主仓库的 Issue #7 基线可定位性、CN/FR/DP 代码审计、可复现命令与文档隔离门禁均已通过机读清单与自动化校验闭环。
- **外部仓库的独立代码合并评审（非本仓职责）**：三个外部仓库（`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins`）若需推进各自仓库的 PR 合并放行或讲稿现场真机验收（联动 Issue #9 / #11），仍须在对应外部仓库内基于干净克隆/Tag 独立执行代码评审与实机验证，本报告绝不代签外部仓库合并放行意见。
