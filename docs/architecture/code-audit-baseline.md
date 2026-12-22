# 代码级审计基线与 MIT 公理设计映射报告（Issue #7）

- **主审计对象仓库**：`/Users/zhoujun/development/report_paper-`（`report-paper` **v0.3.0**）
- **主仓库远程 URL**：`https://github.com/netbaby7503/report_paper-`
- **主仓库基线分支与 SHA**：`main` @ `aff77b0174d6e49b2cd8741fadd0d99f2c9359bc`（短 SHA：`aff77b0`，`feat(studio): consolidate 5 roles and ship Report Paper Studio v0.3.0 (#12, #13, #14, #15)`）
- **审计更新日期**：2026-12-22
- **自动化基线核验工具**：[tools/audit_code_baseline.py](../../tools/audit_code_baseline.py)（纯 Python 3 标准库、只读巡检、支持 `--json` 与 CI 优雅降级）
- **方法论依据**：MIT 公理设计（Axiomatic Design：独立公理 Independence Axiom + 信息公理 Information Axiom）与本仓库 [MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md)、[github-benchmark.md](github-benchmark.md)、[progress-audit.md](progress-audit.md)、[v03-issue-roadmap.md](v03-issue-roadmap.md)、[cua-test-report-v03.md](../eval/cua-test-report-v03.md)
- **对应 GitHub Issue**：`#7`（`[P0] 补齐代码级审计的目标仓库、PR 与基线`）

> **严格审计边界声明（Audit Boundary）**：
> 1. 本报告对**主仓库 `report_paper-`**（`src/report_paper/`、`scripts/start_studio.sh`、`web/`、`tools/`、`roles/manifest.json`、`tests/`）建立完整、可复现的模块级与自动化基线审计。
> 2. 对讲稿及 `sources.yaml` 引用的**三个外部候选产品仓库**（`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins` 及其关联 worktree），本报告仅执行**只读基线盘点（`git -C ...`）**，如实记录远程 URL、分支、精确 `HEAD` SHA、工作区干净/脏状态、核心 FR→DP 源码文件与本地可复现测试命令。
> 3. **严禁越界声明**：静态文档复核或基线元数据采集**绝不等同于**外部仓库的代码合并放行审批（Merge Approval）；任何处于 `dirty` 状态（含未提交源码修改、删除追踪文件或未跟踪安装包）的外部工作副本，**绝不**被宣称为干净的 release tag 或不可变证据快照。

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
| **CN-7** | 提供高并发不丢包、离线优先、零第三方运行时依赖的本地 REST API + Web 工作室（含全屏提词器、7 项自检 `doctor` 与一键启动器）。 |
| **CN-8** | 提供可重复运行的跨仓库只读代码审计基线工具，准确记录主仓库与外部候选仓库的 `HEAD` SHA、远程 URL、脏状态与 FR→DP 模块清单，并在 CI/干净克隆环境下优雅降级。 |

### 1.2 功能需求（FR）→ 设计参数（DP）映射表（基线 `aff77b0` 实测代码规模）

| FR ID | 功能需求（Functional Requirement） | DP ID | 设计参数 / 代码模块（Design Parameter） | 对应源码路径与实测行数 |
|---|---|---|---|---|
| **FR-1** | 声明式注册与动态发现 5 角色协议、阶段契约与 14 份成稿（100% 唯一 `display_badge`） | **DP-1** | `roles/manifest.json` + `roles_registry` 动态发现、变体区分徽标与路径安全校验 | [roles/manifest.json](../../roles/manifest.json)、[roles_registry.py](../../src/report_paper/roles_registry.py)（449 行） |
| **FR-2** | 确定性核算分段时长、来源结构校验（合并无损核验叠层）与三类演练解析 | **DP-2** | `audit_engine` 纯标准库解析引擎 + CLI 工具桥接（`audit_lecture_budget.py` / `check_sources.py`） | [audit_engine.py](../../src/report_paper/audit_engine.py)（1,048 行）、[audit_lecture_budget.py](../../tools/audit_lecture_budget.py)（310 行）、[check_sources.py](../../tools/check_sources.py)（232 行） |
| **FR-3** | 执行 100 分 5 维度确定性评分与 4 项不可抵消硬红线阻断 | **DP-3** | `quality_scorer.evaluate_quality`（4 项 `hard_blockers` + 5 维度 100 分量规 + `BLOCKED` 等级覆写） | [quality_scorer.py](../../src/report_paper/quality_scorer.py)（418 行） |
| **FR-4** | 执行 6 阶段蓝图生成 + 完整项目 CRUD（读取/修订/删除/单项目导出） | **DP-4** | `pipeline`（Hamilton 最大余数法精确分配 + 原子更新 `projects/<slug>.json` & `blueprint.md` + 单项目 Markdown/Marp 导出） | [pipeline.py](../../src/report_paper/pipeline.py)（876 行） |
| **FR-5** | 生成单文件 Marp 兼容离线演讲幻灯片、讲者备注与溯源/降级摘要 | **DP-5** | `exporter.build_presenter_bundle` / `export_presenter_bundle`（Marp frontmatter + `<!-- notes -->` 注释净化） | [exporter.py](../../src/report_paper/exporter.py)（416 行） |
| **FR-6** | 持久化演练实测日志、无损来源核验叠层与实时口播讲速估算 | **DP-6** | `storage`（线程锁 + 临时文件 `fsync` + `os.replace` 原子写盘、保留文件名与 `/api/projects` 强隔离、同源可读字数估算） | [storage.py](../../src/report_paper/storage.py)（344 行） |
| **FR-7** | 7 项开箱自检诊断与零配置一键启动（端口冲突自动顺延） | **DP-7** | `doctor.run_doctor`（7 项探针）+ `scripts/start_studio.sh`（自动预检 + `8765–8780` 端口探测） | [doctor.py](../../src/report_paper/doctor.py)（333 行）、[start_studio.sh](../../scripts/start_studio.sh) |
| **FR-8** | 提供高并发本地 HTTP REST API、静态资源托管与统一 CLI 入口 | **DP-8** | `server.StudioHTTPServer`（`ThreadingHTTPServer`、`request_queue_size = 128`、`allow_reuse_address = True`、全量 CORS + 路径穿越拦截）与 `cli.main`（`serve/audit/generate/export/doctor`） | [server.py](../../src/report_paper/server.py)（545 行）、[cli.py](../../src/report_paper/cli.py)（233 行）、[__main__.py](../../src/report_paper/__main__.py)（8 行） |
| **FR-9** | 提供 6 视图离线交互工作台（质量评分、CRUD 编辑、讲速估算、日志/叠层、提词器） | **DP-9** | 原生 HTML/CSS/Vanilla JS SPA（幂等 `GET` 网络错误 1 次 `120ms` 自动重试、XSS 安全渲染、零原生 `alert`/`confirm`、Toast 上限 ≤ 3） | [web/index.html](../../web/index.html)（192 行）、[web/styles.css](../../web/styles.css)（2,604 行）、[web/app.js](../../web/app.js)（4,127 行） |
| **FR-10** | 自动化核验主仓库 FR→DP 代码基线并只读盘点外部候选仓库（含 CI 优雅降级） | **DP-10** | `tools/audit_code_baseline.py`（`audit_baseline(repo_root)` + `--json` CLI + 凭据脱敏 + 兄弟仓库可选探测） | [audit_code_baseline.py](../../tools/audit_code_baseline.py)、[test_code_baseline.py](../../tests/test_code_baseline.py) |

> 主仓库 `src/report_paper/` 共 11 个 Python 模块、**4,669 行**纯标准库代码；`web/` 共 3 个静态资源文件、**6,923 行**零构建前端代码；`tests/` 共 5 个测试模块（含新增 `test_code_baseline.py`）。

### 1.3 设计矩阵与公理检验（Design Matrix）

模块依赖严格保持**下三角解耦结构（Decoupled / Lower-Triangular）**，无循环依赖（`DP-10` 独立于运行时服务，仅以只读方式观测仓库文件系统与 Git 元数据）：

| FR \ DP | DP-1 (`roles`) | DP-2 (`audit`) | DP-3 (`quality`) | DP-4 (`pipeline`) | DP-5 (`exporter`) | DP-6 (`storage`) | DP-7 (`doctor`) | DP-8 (`server`/`cli`) | DP-9 (`web`) | DP-10 (`baseline`) |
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

- **独立公理（Independence Axiom）结论**：主仓库各核心 DP 职责正交，无双向耦合；`DP-10`（`tools/audit_code_baseline.py`）仅做只读文件与 Git 元数据探查，不向运行时业务模块注入反向依赖。
- **信息公理（Information Axiom）结论**：`pyproject.toml` 保持 `dependencies = []`（纯 Python 3.10+ 标准库），前端零构建依赖，基线核验脚本同样零第三方依赖，在无外部兄弟仓库的 CI / 干净克隆中可 100% 确定性通过，信息复杂度维持最低。

---

## 2. 外部三仓库只读代码基线盘点（2026-12-22 实测）

以下数据全部于 **2026-12-22** 通过严格只读命令（`git -C ...` 与只读文件检查）直接采集自本工作站同级目录与 `workspaces/` 目录，**未对任何外部仓库做过写操作**。相比 2026-11-30 初审快照，三个外部仓库均已具备明确的 GitHub `origin` 远程 URL 且持续演进，但各工作副本干净度存在显著差异，必须逐一精确区分：

| 仓库别名 / 检出目录 | 对应讲稿案例 | 远程 `origin` URL（已脱敏） | 当前分支 | 精确 `HEAD` SHA（短 SHA / Tag） | 工作区状态与脏项统计 | 磁盘已核验关键 FR→DP 文件 | 本地可复现测试 / 构建命令 | 审计边界结论 |
|---|---|---|---|---|---|---|---|---|
| **`lesson-plan-web`** (`../lesson-plan-web`) | `lsflow.net` 备课工作流（主检出） | `https://github.com/netbaby7503/lesson-plan-web` | `main` | `f00a3d7c80f845ce61a14fea3be6cbfb526c72e7` (`f00a3d7`, 无 tag) | **`dirty`**（4 个已追踪文件有未提交改动：`src/App.css`, `src/components/AuthBar.tsx`, `src/components/Icon.tsx`, `src/pages/AuthGate.tsx`） | `worker/lib/steps.ts` (47L)、`worker/services/state.ts` (52L)、`worker/routes/steps.ts` (2,315L)、`worker/services/repository.ts` (953L)、`package.json` (`v0.1.0`) | `npm test`、`npm run lint`、`npm run build` | **不可视作干净基线**：主工作树含 4 处未提交前端改动，须提交/清理并指定 PR 后方可代码级放行。 |
| **`lesson-plan-web/lesson-plan-web-2`** (`../workspaces/lesson-plan-web/lesson-plan-web-2`) | `lsflow.net` 备课工作流（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/lesson-plan-web` | `netbaby7503/issue-59-pbt-invariants` | `09c6c407cfa8bef7646983a64073a574cb28aa54` (`09c6c40`, 无 tag) | **`clean`**（0 脏项；相比 11-30 的 `8130931` 已前进且清除了未跟踪审计文档） | `worker/lib/steps.ts` (47L)、`worker/services/state.ts` (55L)、`worker/routes/steps.ts` (2,315L)、`worker/services/repository.ts` (953L) | `npm test`、`npm run test:ci`、`npm run build` | **分支干净但未锁 release tag**：可用于隔离代码阅读与测试复现，尚缺维护者指定的评审 PR/release tag 及线上一致证明。 |
| **`Plug-ins`** (`../Plug-ins`) | WPS 互动网页加载项（主检出） | `https://github.com/netbaby7503/Plug-ins` | `main` | `0723982ba5d9266be4d794935c6c709e84e88875` (`0723982`, tag **`v0.3.28`**) | **`clean`**（0 脏项） | `addon/js/sync.js` (248L)、`addon/js/main.js` (369L)、`Cargo.toml` (14L)、`src-tauri/Cargo.toml` (21L)、`crates/` (17 files)、`package.json` (`v0.3.28`) | `npm test`、`npm run check`（含 `cargo test` + `clippy`）、`npm run build` | **具备干净 tag 基线（`v0.3.28`）**：已满足只读代码审计的不可变快照前提；仍需独立执行 PR 范围审查与 WPS 真机演练（Issue #11），本报告不代签合并放行。 |
| **`Plug-ins/wps`** (`../workspaces/Plug-ins/wps`) | WPS 互动网页加载项（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/Plug-ins` | `netbaby7503/payment-verification` | `0723982ba5d9266be4d794935c6c709e84e88875` (`0723982`, tag **`v0.3.28`**) | **`clean`**（0 脏项；相比 11-30 的脏状态 `b3a266e` 已同步至干净 `v0.3.28`） | `addon/js/sync.js` (248L)、`addon/js/main.js` (369L)、`Cargo.toml`、`src-tauri/Cargo.toml`、`crates/` | `npm test`、`npm run check`、`npm run build` | **与主检出 `v0.3.28` 一致且干净**：可作为不可变源码基线；源码合并审批与真机实测仍属独立门禁。 |
| **`doubao_plug-ins`** (`../doubao_plug-ins`) | 豆包放映窗口 / SlideTalk（主检出） | `https://github.com/netbaby7503/doubao_plug-ins` | `feat/alipay-payment-verification` | `41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc` (`41bd9b0`, tag **`v2.0.20`**) | **`dirty`**（20 个未跟踪构建产物：`release/SlideTalk-*.dmg` 与 `*.exe`；0 处已追踪源码修改） | `prototype/m1-mac-native/src/main.cjs` (1,221L)、`prototype/m1-mac-native/src/watcher.swift` (1,067L)、`prototype/m1-mac-native/package.json` (`v1.2.6`) | `npm --prefix prototype/m1-mac-native test`、`npm --prefix prototype/m1-mac-native run test:swift` | **工作区非干净（虽带 `v2.0.20` tag，但当前检出为 `dirty`）**：绝不可把脏检出宣称为干净发布副本；审计须基于干净 clone `v2.0.20` 或清理未跟踪安装包后进行。 |
| **`doubao_plug-ins/issue-1`** (`../workspaces/doubao_plug-ins/issue-1`) | 豆包放映窗口 / SlideTalk（`sources.yaml` 引用 worktree） | `https://github.com/netbaby7503/doubao_plug-ins` | `codex/fix-windows-slideshow` | `adea21ebef6302778e99dec99bd7da6542db252f` (`adea21e`, 无 tag) | **`dirty`**（29 项脏状态：26 个已追踪 `release/SHA256SUMS-*` 与 `release/Testing-*` 被本地删除 + 3 个未跟踪安装包） | `prototype/m1-mac-native/src/main.cjs` (1,221L)、`prototype/m1-mac-native/src/watcher.swift` (959L)、`prototype/m1-mac-native/package.json` (`v1.2.6`) | `npm --prefix prototype/m1-mac-native test`、`npm --prefix prototype/m1-mac-native run test:swift` | **严格阻断作为不可变基线**：存在 26 处已追踪删除与 3 处未跟踪产物，不能代表讲稿所述最新或发布态。 |

> **关键发现汇总**：本机实测外部 3 个主检出中仅 **`1/3` 干净**（`Plug-ins` 干净；`lesson-plan-web` 与 `doubao_plug-ins` 均为 `dirty`）；`sources.yaml` 引用的 3 个关联 worktree 中 **`2/3` 干净**（`lesson-plan-web/lesson-plan-web-2` 与 `Plug-ins/wps` 干净；`doubao_plug-ins/issue-1` 严重 `dirty`）。这进一步印证 `tools/audit_code_baseline.py` 自动化实时核验的必要性——绝不依赖过时的手工文本声称。

---

## 3. 主仓库模块边界与契约清单

| 模块 | 职责边界（负责） | 显式排除（不负责） | 公开接口 |
|---|---|---|---|
| `roles_registry.py` | 读取 `roles/manifest.json`、发现 `roles/*/SKILL.md` 及模板/清单/样例、索引 `outputs/**/*.md` 并生成 100% 唯一 `display_badge`（区分 AGY/Codex 变体）、校验标识符防穿越 | 不执行网络检索、不修改角色 Markdown、不执行评分 | `load_roles_manifest`, `discover_roles`, `discover_manuscripts`, `get_manuscript_by_id`, `is_safe_identifier` |
| `audit_engine.py` | 核算分段分钟预算、解析 JSON/YAML `sources.yaml` 并无损合并核验叠层、解析演练证据表、汇总 `overview` 与全量审计 | 不改写 `sources.yaml`、不虚构原始核验状态 | `audit_budget_markdown`, `audit_budget`, `audit_sources`, `audit_rehearsal`, `run_full_audit`, `build_overview`, `get_git_commit_sha` |
| `quality_scorer.py` | 执行 4 项不可抵消硬红线（预算精确闭环、来源零结构错误、演示降级预案非空、五角色全覆盖）与 100 分 5 维度量规 | 不调用非确定性 LLM 兜底、不用总分覆盖 `BLOCKED` | `evaluate_quality` |
| `pipeline.py` | 运行 6 阶段确定性生成流水线（Hamilton 精确分钟分配），并提供单项目读取、原地修订、安全删除与 Markdown/Marp 导出 | 不覆盖 `outputs/` 权威成稿、不暴露保留存储文件（`rehearsal_logs` / `source_verifications`） | `generate_project`, `list_projects`, `get_project`, `update_project`, `delete_project`, `export_project` |
| `storage.py` | 线程安全原子写入（`fsync` + `os.replace`）、持久化演练日志（`rehearsal_logs.json`）、无损来源核验叠层（`source_verifications.json`）与实时讲速估算 | 不修改原始 `sources.yaml`、不处理 HTTP 协议细节 | `estimate_speaking_time`, `load_rehearsal_logs`, `append_rehearsal_log`, `load_source_verifications`, `save_source_verification`, `atomic_write_text`, `atomic_write_json` |
| `exporter.py` | 将带时长标记的讲稿转为单文件 Marp Markdown 幻灯片 + `<!-- speaker notes -->` + 溯源边界与离线降级速查页 | 不依赖 `marp-cli` 或 Node 进程、不伪造已核验状态 | `build_presenter_bundle`, `export_presenter_bundle` |
| `doctor.py` | 执行 7 项开箱自检（Python 版本、五角色与 manifest、讲稿与预算、`sources.yaml`、`web/` 静态资源、`projects/` 可写探针、本地回环端口） | 不修改业务数据、不在 `projects/` 遗留探针临时文件 | `run_doctor`, `format_doctor_report` |
| `scripts/start_studio.sh` | 自动定位仓库根目录、先执行 `report_paper doctor` 预检、检测目标端口占用并在 `8765–8780` 自动顺延空闲端口后启动服务 | 不安装外部包、不修改仓库源码 | 可执行 Bash 启动脚本 `./scripts/start_studio.sh [port]` |
| `server.py` | 托管 `web/` 静态资源与 `/api/*` REST JSON 接口（`GET`/`POST`/`PUT`/`DELETE`/`OPTIONS`），设置 `request_queue_size = 128` 承载高并发页面加载，强制 1 MiB 请求体上限与路径穿越阻断 | 不承载业务逻辑计算（纯委托至引擎层） | `create_server`, `StudioHTTPServer`, `StudioRequestHandler` |
| `cli.py` | 提供 `serve` / `audit` / `generate` / `export` / `doctor` 五个子命令及仓库根目录自动探测 | 不绕过引擎层校验 | `build_parser`, `main`, `detect_repo_root` |
| `web/` | 6 视图工作室界面（质量评分+4红线、唯一成稿标签+Marp导出、来源内联叠层、演练日志+不裁切卡片、项目完整 CRUD+实时讲速、全屏提词器）；幂等 `GET` 网络异常 1 次 `120ms` 重试 | 不信任未转义文本（所有动态渲染均经 `escapeHtml`/`safeUrl`）、零原生 `alert`/`confirm` | 静态资源 `/`, `/styles.css`, `/app.js` |
| `tools/audit_code_baseline.py` | 校验主仓库 Git 基线、核心 FR→DP 模块、MIT 文档与测试集，并只读巡检外部 3 仓库及 worktree（缺失时降级为 `not_present_on_host`） | 不修改任何主/外部仓库、不替代外部仓库 PR 代码评审或合并批准 | `audit_baseline`, `sanitize_remote_url`, `format_human_report`, `main` |

---

## 4. HTTP API 契约总表（21 个端点）

| # | Method & Path | 引入版本 | 说明 |
|---|---|---|---|
| 1 | `GET /api/health` | v0.1 | 健康检查、版本号（`0.3.0`）、`repo_root` 与 `commit_sha` |
| 2 | `GET /api/overview` | v0.1 | 工作室汇总指标、Open Issues (#1/#7/#9/#11) 与 6 阶段状态 |
| 3 | `GET /api/roles` | v0.1 | 5+ 角色规范、资产路径与 `roles/manifest.json` 阶段契约 |
| 4 | `GET /api/manuscripts` | v0.1（v0.3 增强） | `outputs/**/*.md` 索引、分类与 100% 唯一 `display_badge` / `filename` |
| 5 | `GET /api/manuscripts/<id>` | v0.1（v0.3 增强） | 单份成稿全文、字数、结构化标题目录及 `display_badge` / `filename` |
| 6 | `GET /api/audit/budget` | v0.1 | 主讲稿时间预算核算与 `tools/audit_lecture_budget.py` 原始输出 |
| 7 | `GET /api/audit/sources` | v0.1（v0.3 增强） | `sources.yaml` 溯源台账、证明边界与合并后的 `overlay_*` 及 `overlay_verified_count` |
| 8 | `GET /api/rehearsal` | v0.1 | 三类现场演示版本快照、前置条件、步骤与降级预案 |
| 9 | `GET /api/projects` | v0.1 | `projects/*.json` 已生成项目小样历史（自动排除保留存储文件） |
| 10 | `POST /api/projects/generate` | v0.1 | 执行 6 阶段流水线并落盘 `projects/<slug>.json` 与 `blueprint.md` |
| 11 | `POST /api/audit/run` | v0.1（v0.2 增强） | 实时执行全量审计；保留全部原有字段，并附带 `quality_score` 汇总对象 |
| 12 | `GET /api/audit/quality` | v0.2 | 100 分确定性质量评分 + 4 项不可抵消硬红线（Hard Blockers）报告 |
| 13 | `GET /api/export/bundle` | v0.2 | 离线 Marp 演讲与提词交付包（支持 `?manuscript=<id>&format=json\|markdown&target_minutes=150`） |
| 14 | `GET /api/projects/<id>` | v0.3 | 读取单个持久化项目完整详情 |
| 15 | `PUT /api/projects/<id>` | v0.3 | 原地修订项目元数据、开场口语稿与完整蓝图，同步原子落盘 `.json` 与 `blueprint.md` |
| 16 | `DELETE /api/projects/<id>` | v0.3 | 安全删除项目 JSON 与对应子目录（拒绝删除保留存储文件） |
| 17 | `GET /api/projects/<id>/export` | v0.3 | 导出单项目为 `markdown` 蓝图或 `marp` 离线幻灯片附件（`?format=markdown\|marp`） |
| 18 | `POST /api/tools/estimate-time` | v0.3 | 实时口播字数与讲速估算（与 `audit_lecture_budget` 同源剥离舞台提示，返回 `ON_TARGET`/`UNDER`/`OVER`） |
| 19 | `GET /api/rehearsal/logs` | v0.3 | 读取持久化演练实测日志列表（按时间倒序） |
| 20 | `POST /api/rehearsal/logs` | v0.3 | 校验并原子追加演练实测记录至 `projects/rehearsal_logs.json` |
| 21 | `GET /api/audit/sources/notes` & `POST /api/audit/sources/note` | v0.3 | 读取/保存无损来源核验叠层至 `projects/source_verifications.json`（永不修改 `sources.yaml`） |

---

## 5. 安全、并发与工程不变量清单

1. **高并发 Reload 可靠性保障**：`StudioHTTPServer` 显式设置 `request_queue_size = 128` 与 `allow_reuse_address = True`，由 18 路并发压测 `test_concurrent_bootstrap_burst_no_drops` 守护；前端 `apiRequest()` 仅对幂等 `GET` 网络异常执行 1 次 `120ms` 退避重试。
2. **成稿变体标签唯一性不变量**：`roles_registry._derive_display_badge` 确保 `outputs/` 下全部 14 份成稿 `(title, display_badge)` 100% 唯一。
3. **路径穿越与保留存储隔离防护**：API 标识符经 `is_safe_identifier` 拦截 `..`/`/`/`\`/`\x00`，所有读写路径经 `Path.resolve().is_relative_to(...)` 二次锁死；`RESERVED_PROJECT_FILENAMES` 禁止 `/api/projects*` 访问或删除 `rehearsal_logs.json` 与 `source_verifications.json`。
4. **原子写入与无损溯源原则**：`storage.atomic_write_text` / `atomic_write_json` 采用同目录临时文件 + `fsync` + `os.replace` + 线程锁；原始 `sources.yaml` 字节级不可变。
5. **跨仓库只读与凭据脱敏原则**：`tools/audit_code_baseline.py` 仅执行只读 `git -C` 查询，远程 URL 经 `sanitize_remote_url()` 剥离任何潜在 `userinfo:token@` 凭据；缺少外部兄弟目录时优雅降级为 `not_present_on_host`，保证 CI/其他机器零误报失败。

---

## 6. 可复现 CLI 审计与验证命令

在仓库根目录 `/Users/zhoujun/development/report_paper-`（基线 `main` SHA `aff77b0`）下执行：

```bash
# 1. 多仓库代码审计基线巡检（人类可读报告）
python3 -B tools/audit_code_baseline.py

# 2. 多仓库代码审计基线巡检（机读 JSON 输出，供 CI / 上游编排消费）
python3 -B tools/audit_code_baseline.py --json

# 3. 代码基线工具单元测试（含合成隔离夹具降级测试、缺失模块负例、实仓与 CLI 验证）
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

## 7. Issue #7 验收清单（已完成项 vs 外部维护者待办项）

### 7.1 已 100% 满足的验收项（主仓库代码级可审计性闭环）

- [x] **主仓库基线已锁定且可复现**：`report_paper-` `main` @ `aff77b0174d6e49b2cd8741fadd0d99f2c9359bc`，远程 URL `https://github.com/netbaby7503/report_paper-`。
- [x] **完整 CN → FR → DP 公理映射与模块边界落地**：覆盖 `src/report_paper/`（11 模块、4,669 行）、`web/`（3 文件、6,923 行）、`tools/`（3 工具）与 21 个 REST API 端点，依赖矩阵呈下三角解耦。
- [x] **自动化只读代码基线工具已交付**：`tools/audit_code_baseline.py`（纯 stdlib，支持 `--json`、凭据脱敏、CI 优雅降级）及配套单元测试 `tests/test_code_baseline.py` 全部通过。
- [x] **三个外部候选仓库元数据已只读盘点**：精确记录了 `lesson-plan-web`、`Plug-ins`、`doubao_plug-ins` 及其 3 个引用 worktree 的脱敏远程 URL、分支、40 位 `HEAD` SHA、干净/脏状态、核心源码文件与本地可复现测试命令。
- [x] **严格审计边界已显式固化**：文档与工具输出均明确声明不将静态/基线检查等同于外部代码合并放行，绝不把脏检出伪称为干净 release tag。

### 7.2 仍需外部仓库维护者补齐的阻断项（决定外部代码合并评审何时可关闭）

- [ ] **`lesson-plan-web` 主工作树清理与 PR/Tag 锁定**：当前 `../lesson-plan-web`（`main` @ `f00a3d7`）存在 4 个已追踪前端文件未提交修改；维护者需提交或清理改动，并指定明确的评审 PR 或不可变 release tag（若以 `lesson-plan-web-2` @ `09c6c40` 为准，亦需正式确认其与线上 `lsflow.net` 演示版本的一致性）。
- [ ] **`Plug-ins` 独立 PR 评审与真机门禁**：`../Plug-ins` 与 `../workspaces/Plug-ins/wps` 现均处于干净的 `v0.3.28`（`0723982`），已具备代码审计的干净基线条件；后续须由维护者指定目标评审范围并运行 `npm run check` + 真机 WPS 演示验证（联动 Issue #11），方可给出外部代码放行意见。
- [ ] **`doubao_plug-ins` 脏工作树隔离与干净发布副本指定**：当前 `../doubao_plug-ins`（`41bd9b0` / `v2.0.20`）含有 20 个未跟踪安装包，且 `../workspaces/doubao_plug-ins/issue-1`（`adea21e`）存在 26 处已追踪删除与 3 个未跟踪安装包；维护者须先清理或使用独立干净克隆，指定明确评审提交/PR 范围后再开展独立源码评审。
- [ ] **同步更新 `sources.yaml`（联动 Issue #9）**：当上述三个外部仓库均由维护者锁定干净 release/tag 与对应 `origin` URL 后，再按 `tools/check_sources.py --strict` 规则升级对应外部来源记录状态。
