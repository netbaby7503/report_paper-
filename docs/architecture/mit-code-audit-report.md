# 代码级 MIT 公理设计审计报告（Report Paper Studio v0.4.0 / Issue #7）

- **审计日期**：2026-12-22
- **审计类型**：**源码级 MIT 公理设计审计（Code-Level Axiomatic Design Audit）**
- **主审计仓库**：`https://github.com/netbaby7503/report_paper-`（分支 `main`）
- **主仓库代码差异区间**：`e29caa447b7e016fd06e3ac17fedf98ed788cdca` → `7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0`
- **GitHub 完整差异链接**：https://github.com/netbaby7503/report_paper-/compare/e29caa447b7e016fd06e3ac17fedf98ed788cdca...7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0
- **机读审计基线清单**：[audit-baseline-manifest.json](audit-baseline-manifest.json)
- **前置模块基线文档**：[code-audit-baseline.md](code-audit-baseline.md)
- **对应 GitHub Issue**：[#7 `[P0] 补齐代码级审计的目标仓库、PR 与基线`](https://github.com/netbaby7503/report_paper-/issues/7)

---

## 0. 审计范围与严格边界声明（与既有文档审计显式隔离）

> **核心隔离声明（满足 Issue #7 验收标准 #4）**：
> 1. 此前于 2026-11-30 发布的 [outputs/ai-history-lecture/MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md) 基于空代码基线 `e29caa4`，**仅针对讲座交付文档链**（来源审计 → 讲稿 → 演示手册 → 重庆配套包），**绝不构成任何仓库的代码合并放行意见**。
> 2. 本报告是面向 `report_paper-` 真实代码库（`e29caa4..7d95c49`，共 4 个提交、114 个变更文件、+27,746 / -2 行，涵盖 `src/report_paper/` 13 个模块 6,010 行、`tools/` 4 个审计脚本 1,695 行、`web/` 3 个静态资源文件 7,627 行、`tests/` 8 套 72 项自动化测试）的**源码级 MIT 公理设计审计**。
> 3. 对于讲座与 `sources.yaml` 引用的三个外部产品仓库（`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins`），本报告仅依据 GitHub 远端只读查询（`gh pr list`、`gh release list`、`gh run list`、`git ls-remote`）与只读测试复核锁定其不可变提交/标签与检查现状，**不代签任何外部仓库的 PR 代码合并放行意见**。

| 维度 | 历史文档审计（`MIT公理设计审计报告.md`） | 本报告（代码级 MIT 公理审计 `mit-code-audit-report.md`） |
|---|---|---|
| 审计基线 | `e29caa4`（2026-11-30，仅含 Markdown） | `e29caa4..7d95c49`（2026-12-22，完整源码 + 测试 + 工具） |
| 审计对象 | 讲座交付文档链（4 份核心文档） | `src/report_paper/`、`tools/`、`web/`、`tests/` 及外部 3 仓远端基线 |
| 分析深度 | 文档文件与段落级 | Python AST 导入图、模块职责边界、函数/类级耦合与实测验证 |
| 能否作为合并放行意见 | **不能**（纯文档审计，显式阻断） | **仅限主仓库 `report_paper-` 本范围的代码质量与公理评估**；不代签外部 3 仓合并 |

---

## 1. 目标仓库、差异范围与跨仓库不可变基线（满足验收标准 #1）

### 1.1 主仓库 `netbaby7503/report_paper-` 提交链路

本次差异覆盖 `main` 分支上自初始基线 `e29caa4` 至 `7d95c49` 的全部 4 个提交（仓库无独立 PR 记录，全部经 `main` 提交追踪）：

| 顺序 | Commit SHA（短） | 提交摘要 |
|---|---|---|
| Base | `e29caa4` | `Initialize repository with main branch` |
| 1 | `1db5bb2` | `docs: add talk and lecture architect role with blueprint and provenance audit` |
| 2 | `2cb032a` | `docs: record verified issue audit publication` |
| 3 | `aff77b0` | `feat(studio): consolidate 5 roles and ship Report Paper Studio v0.3.0 (#12, #13, #14, #15)` |
| 4 (Head) | `7d95c49` | `feat(studio): advance #1/#7/#9/#11 to full-run Report Paper Studio v0.4.0` |

### 1.2 外部三组件 GitHub 不可变基线与实时检查状态（2026-12-22 实测）

| 外部仓库 | 讲座角色 | GitHub 锁定引用与 Commit SHA | 关联 PR / Compare / Release URL | 关键源码文件（实测行数） | 远端 CI / 只读测试实测结果 | 本地工作区诚实说明 |
|---|---|---|---|---|---|---|
| `netbaby7503/lesson-plan-web` | `lsflow.net` 11 步备课工作流平台 | `origin/main` @ `09c6c407cfa8bef7646983a64073a574cb28aa54`（无 tag/release） | [PR #56](https://github.com/netbaby7503/lesson-plan-web/pull/56) (MERGED)、[PR #51](https://github.com/netbaby7503/lesson-plan-web/pull/51) (MERGED)、[PR #58](https://github.com/netbaby7503/lesson-plan-web/pull/58) (OPEN)、[Compare `f00a3d7...09c6c40`](https://github.com/netbaby7503/lesson-plan-web/compare/f00a3d7c80f845ce61a14fea3be6cbfb526c72e7...09c6c407cfa8bef7646983a64073a574cb28aa54) | `worker/lib/steps.ts` (47L)、`worker/services/state.ts` (52L)、`worker/routes/steps.ts` (2,315L)、`worker/services/repository.ts` (953L) | GitHub Actions `lesson-plan-web CI` [Run #49321628441](https://github.com/netbaby7503/lesson-plan-web/actions/runs/49321628441) (`09c6c40`) 结论为 **`failure`**（`webapp: failure`）；最近一次绿灯为 Run #46363865170 (`b0dfa34`, 2026-11-30) | 本地主目录停留在旧提交 `f00a3d7` 且有 4 处未提交前端改动；辅助 worktree (`lesson-plan-web-2`) 干净对齐远端 `09c6c40` |
| `netbaby7503/Plug-ins` | WPS 演示互动网页加载项 | 不可变 Tag `v0.3.28` @ `0723982ba5d9266be4d794935c6c709e84e88875`（与 `origin/main` 一致） | [Compare `v0.3.24...v0.3.28`](https://github.com/netbaby7503/Plug-ins/compare/v0.3.24...v0.3.28)、[PR #27](https://github.com/netbaby7503/Plug-ins/pull/27) (MERGED)、[PR #25](https://github.com/netbaby7503/Plug-ins/pull/25) (MERGED)、[PR #23](https://github.com/netbaby7503/Plug-ins/pull/23) (MERGED)、[Release `v0.3.24`](https://github.com/netbaby7503/Plug-ins/releases/tag/v0.3.24) | `addon/js/sync.js` (248L)、`addon/js/main.js` (369L)、`Cargo.toml` (14L)、`src-tauri/Cargo.toml` (21L) | 本地只读 `node --test test/*.test.js`：**204/204 PASS**（0 fail, 5.76s）；GitHub Actions [Run #50950936529](https://github.com/netbaby7503/Plug-ins/actions/runs/50950936529) (`v0.3.28`) 结论为 **`failure`**（`build-macos`/`build-windows` 失败，`release` 跳过，故 Release 页停留在 `v0.3.24`） | 本地主目录与辅助 worktree (`wps`) 均 **CLEAN（0 脏项）**，严格对齐 `v0.3.28` |
| `netbaby7503/doubao_plug-ins` | 豆包放映窗口 / SlideTalk 桌面助手 | 不可变 Tag & Latest Release `v2.0.20` @ `41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc`（与 `origin/main` 一致） | [Release `v2.0.20`](https://github.com/netbaby7503/doubao_plug-ins/releases/tag/v2.0.20)、[Compare `v2.0.19...v2.0.20`](https://github.com/netbaby7503/doubao_plug-ins/compare/v2.0.19...v2.0.20)、[PR #27](https://github.com/netbaby7503/doubao_plug-ins/pull/27) (MERGED)、[PR #6](https://github.com/netbaby7503/doubao_plug-ins/pull/6) (MERGED)、[PR #5](https://github.com/netbaby7503/doubao_plug-ins/pull/5) (MERGED) | `prototype/m1-mac-native/src/main.cjs` (1,221L)、`prototype/m1-mac-native/src/watcher.swift` (1,067L)、`prototype/m1-mac-native/package.json` (`v1.2.6`) | 本地只读 `node --test`（`prototype/m1-mac-native`）：**94/98 PASS，4 FAIL**（2.29s）；GitHub Actions [Run #50942752955](https://github.com/netbaby7503/doubao_plug-ins/actions/runs/50942752955) (`41bd9b0`) 结论为 **`failure`**（`mac-build`/`windows-build` 失败） | 本地主目录在 `v2.0.20` 上有 **0 处已跟踪源码修改**（仅 `release/` 下存在 20 个未跟踪本地安装包），因此 GitHub 不可变标签 `v2.0.20` 清晰可定位；辅助 worktree (`issue-1` @ `adea21e`) 存在 26 处已删除追踪文件，不得作为基线 |

---

## 2. CN → FR → DP 代码级映射（`report_paper-` v0.4.0，满足验收标准 #2）

### 2.1 业务目标与客户需求（CN）

**核心业务目标**：交付可全量运行的零依赖讲座报告写作工作台（Report Paper Studio v0.4），贯通五角色流水线、六阶段审校放行闸门、150 分钟预算与来源溯源审计及离线备用演练体系。

| CN ID | 客户需求描述 | 可量化验收约束 |
|---|---|---|
| **CN-1** | 固化 5 个专业写作角色与 14 份成稿资产，变体不可混淆 | `roles/manifest.json` 6 阶段契约有效；所有成稿 `(title, display_badge)` 100% 唯一 |
| **CN-2** | 确定性核算 150 分钟讲座预算、来源溯源与演练降级状态 | 预算区间 0–150 分钟连续无重叠；`sources.yaml` 0 结构错误；离线包 0 CDN 泄漏 |
| **CN-3** | 用硬红线阻断器防止“高总分掩盖致命缺陷” | 4 项不可抵消 `hard_blockers` 任一失败即强制 `BLOCKED` |
| **CN-4** | 生成可编辑、可分阶段审校放行的讲座蓝图项目 | Hamilton 精确分配分钟；支持 CRUD、6 阶段审校门禁与单项目导出 |
| **CN-5** | 落实“先内后外”原则，优先检索本地沉淀语料且防凭据泄漏 | 支持中英文分词检索 `roles`/`outputs`/`sources`/`projects`，自动脱敏疑似密钥行 |
| **CN-6** | 生成面向管理者的四段式写作 PM 汇报（What/Gut/So What/Now What） | 聚合角色、项目门禁、质量分、来源、演练、离线包与代码基线实时指标 |
| **CN-7** | 导出零外部依赖的 Marp 单文件演讲提词与降级交付包 | 纯标准库输出含 `<!-- notes -->` 注释净化的单文件 Markdown |
| **CN-8** | 原子化持久化演练日志与无损核验叠层，永不篡改 `sources.yaml` | 线程锁 + 临时文件 `fsync` + `os.replace`；保留文件名与 `/api/projects` 隔离 |
| **CN-9** | 零配置开箱自检、并发稳定的本地 REST API 与零构建 Web 工作台 | 8 项 `doctor` 探针全通；18 路并发启动突发零丢包；前端 0 第三方构建依赖 |
| **CN-10** | 提供独立、可复现的命令行审计工具链（预算/来源/离线包/代码基线） | `tools/` 全部纯 stdlib 运行，支持机读 JSON 输出与 CI 优雅降级 |

### 2.2 FR → DP 代码级模块映射表（基于 `7d95c49` 真实源码统计）

| FR ID | 功能需求（FR） | DP ID | 代码模块（DP） | 实测规模（LOC / 类 / 函数） | 核心公开契约 |
|---|---|---|---|---|---|
| **FR-1** | 角色规范与成稿发现、变体消歧与安全标识符校验 | **DP-1** | `src/report_paper/roles_registry.py` + `roles/manifest.json` | 449 行 / 0 类 / 18 函数 | `load_roles_manifest`, `discover_roles`, `discover_manuscripts`, `get_manuscript_by_id`, `is_safe_identifier`, `extract_title` |
| **FR-2** | 预算核算、来源溯源、演练解析、离线包巡检与代码基线桥接 | **DP-2** | `src/report_paper/audit_engine.py` | 1,364 行 / 0 类 / 26 函数 | `audit_budget`, `audit_sources`, `audit_rehearsal`, `inspect_offline_fallback`, `audit_code_baseline`, `build_overview`, `run_full_audit` |
| **FR-3** | 100 分 5 维度确定性评分与 4 项不可抵消硬红线 | **DP-3** | `src/report_paper/quality_scorer.py` | 418 行 / 0 类 / 3 函数 | `evaluate_quality`, `CANONICAL_ROLE_IDS`, `BANNED_TROPE_PHRASES` |
| **FR-4** | 6 阶段蓝图生成、项目 CRUD、分阶段审校放行闸门与单项目导出 | **DP-4** | `src/report_paper/pipeline.py` | 1,032 行 / 0 类 / 19 函数 | `generate_project`, `list_projects`, `get_project`, `update_project`, `delete_project`, `review_project_stage`, `export_project` |
| **FR-5** | “先内后外”全仓本地语料检索与密钥行脱敏 | **DP-5** | `src/report_paper/corpus_search.py` | 303 行 / 0 类 / 6 函数 | `search_internal_corpus`, `DEFAULT_SEARCH_LIMIT`, `MAX_SEARCH_LIMIT` |
| **FR-6** | 四段式（What/Gut/So What/Now What）PM 进度与风险总览合成 | **DP-6** | `src/report_paper/pm_report.py` | 398 行 / 0 类 / 2 函数 | `build_pm_report` |
| **FR-7** | 离线 Marp 演讲幻灯片、讲者备注与降级速查交付包导出 | **DP-7** | `src/report_paper/exporter.py` | 416 行 / 0 类 / 5 函数 | `build_presenter_bundle`, `export_presenter_bundle` |
| **FR-8** | 原子落盘、演练日志、无损来源核验叠层与口播讲速估算 | **DP-8** | `src/report_paper/storage.py` | 344 行 / 0 类 / 12 函数 | `atomic_write_text`, `atomic_write_json`, `load_rehearsal_logs`, `append_rehearsal_log`, `load_source_verifications`, `save_source_verification`, `estimate_speaking_time` |
| **FR-9** | 8 项开箱环境与交付物健康诊断（含离线包探针） | **DP-9** | `src/report_paper/doctor.py` | 379 行 / 0 类 / 10 函数 | `run_doctor`, `format_doctor_report` |
| **FR-10** | 并发 HTTP REST API、CORS/路径穿越安全护栏与统一 CLI | **DP-10** | `src/report_paper/server.py` + `cli.py` + `__main__.py` | 900 行 / 2 类 / 10 函数 | `StudioHTTPServer`, `StudioRequestHandler`, `create_server`, `build_parser`, `main`（25+ REST 路由） |
| **FR-11** | 零构建多视图离线交互工作台（总览/PM/角色/成稿/提词器/来源/演练/工作室） | **DP-11** | `web/index.html` + `web/styles.css` + `web/app.js` | 7,627 行（192 + 2,852 + 4,583） | 静态 SPA，经 HTTP JSON 消费 DP-10 |
| **FR-12** | 独立可复现的 CLI 审计脚本集（代码基线/预算/来源/离线包） | **DP-12** | `tools/audit_code_baseline.py`、`audit_lecture_budget.py`、`check_sources.py`、`verify_rehearsal_bundle.py` | 1,695 行（614 + 310 + 404 + 367） | 各自独立 CLI 入口，零三方依赖，支持 JSON/结构化退出码 |

> 合计：`src/report_paper/` 共 13 个 Python 文件（含 `__init__.py` 7 行）、**6,010 行**纯标准库代码；`tools/` 共 4 个脚本、**1,695 行**；`web/` 共 3 个静态文件、**7,627 行**；`tests/` 共 8 个测试套件、**3,137 行 / 72 个测试方法**。

---

## 3. MIT 公理一（独立公理）检验：实测设计矩阵与真实耦合发现

### 3.1 基于 Python AST 导入图的真实设计矩阵（`DP-1`..`DP-12`）

下表并非理想化假设，而是基于 2026-12-22 对 `src/report_paper/*.py` 执行 AST 导入扫描所得的**真实依赖矩阵**。`●` 表示主实现（对角项），`x` 表示正常下三角单向依赖，**`⚠`** 表示上三角反向/懒加载耦合：

| FR \ DP | DP-1 `roles` | DP-8 `storage` | DP-2 `audit` | DP-3 `quality` | DP-7 `exporter` | DP-5 `corpus` | DP-4 `pipeline` | DP-9 `doctor` | DP-6 `pm_report` | DP-10 `server/cli` | DP-11 `web` | DP-12 `tools` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **FR-1** `roles` | **●** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-8** `storage` | 0 | **●** | **⚠** (`L80`) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-2** `audit` | x | x | **●** | **⚠** (`L1104`) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | x (subproc/importlib) |
| **FR-3** `quality` | x | 0 | x | **●** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-7** `exporter` | x | 0 | x | 0 | **●** | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-5** `corpus` | x | x | 0 | 0 | 0 | **●** | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-4** `pipeline` | x | x | x | 0 | 0 | 0 | **●** | 0 | 0 | 0 | 0 | 0 |
| **FR-9** `doctor` | x | 0 | x | x | 0 | 0 | 0 | **●** | 0 | 0 | 0 | 0 |
| **FR-6** `pm_report` | x | x | x | x | 0 | 0 | x | 0 | **●** | 0 | 0 | 0 |
| **FR-10** `server/cli` | x | x | x | x | x | x | x | x | x | **●** | 0 | 0 |
| **FR-11** `web` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | x (HTTP) | **●** | 0 |
| **FR-12** `tools` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **●** |

### 3.2 诚实的源码级耦合缺陷清单（实测发现）

总体而言，系统主体呈**准下三角解耦架构**（`roles_registry.py` 与 `tools/*` 为严格零上游依赖叶子节点，`exporter`/`corpus_search`/`pipeline`/`doctor`/`pm_report`/`server`/`web` 均严格单向分层）。但代码级 AST 审计真实检出 **2 处弱双向懒导入耦合（P2）** 与 **1 处单文件聚合压力观察项（P2）**，须如实记录而非粉饰为“零耦合”：

| 缺陷 ID / 级别 | 违反公理 | 真实源码证据（文件与行号） | 耦合机理与影响 | 可执行解耦改法 |
|---|---|---|---|---|
| **C-1 / P2** | 独立公理（局部上三角反向引用） | `src/report_paper/audit_engine.py:15` 顶层导入 `storage`；同时 `src/report_paper/storage.py:80` 在 `estimate_speaking_time()` 内函数级懒导入 `from report_paper.audit_engine import count_readable_chars` | 文本可读字符计数原语留在 `audit_engine.py`，而口播时长估算函数放在 `storage.py`，造成 DP-2 与 DP-8 互相引用（当前靠延迟导入避开 `ImportError`） | 将 `count_readable_chars` 抽离到无依赖叶子模块 `text_metrics.py`（或将 `estimate_speaking_time` 迁回 `audit_engine.py`），使 `storage.py` 成为纯持久化叶子层 |
| **C-2 / P2** | 独立公理（局部上三角反向引用） | `src/report_paper/quality_scorer.py:14` 顶层导入 `audit_engine`；同时 `src/report_paper/audit_engine.py:1104` 在 `run_full_audit()` 内函数级懒导入 `from report_paper.quality_scorer import evaluate_quality` | `audit_engine.py` 同时承担底层单项审计（预算/来源/演练）与顶层汇总编排（`run_full_audit`），导致底层 DP-2 反向上调 DP-3 | 将 `run_full_audit()` 编排函数上移至独立编排模块或 `quality_scorer.py` / `pm_report.py`，恢复 DP-2 → DP-3 严格单向依赖 |
| **C-3 / P2（观察项）** | 独立/信息公理（模块内聚压力） | `web/app.js` 达 4,583 行单文件；`src/report_paper/audit_engine.py` 达 1,364 行（26 函数）；`src/report_paper/pipeline.py` 达 1,032 行（19 函数） | 未构成运行时功能耦合，但单文件承载多个视图/子域，长期迭代会增大认知信息量与修改波及面 | 在保持零构建前提下，后续版本可按领域拆分 ES Module（`web/modules/*.js`）及将 `audit_engine.py` 拆为 `budget_audit` / `source_audit` / `rehearsal_audit` |

---

## 4. MIT 公理二（信息公理）检验：复杂度、确定性与剩余信息缺口

1. **极低运行时信息复杂度（强项）**：
   - `pyproject.toml` 声明 `dependencies = []`（`requires-python = ">=3.10"`），全部 6,010 行核心引擎 + 1,695 行审计工具仅依赖 Python 标准库，彻底消除依赖树漂移与供应链故障概率。
   - `web/` 为 3 个零构建静态文件，离线备用演练包（`outputs/ai-history-lecture/offline-fallback/`）经 `verify_rehearsal_bundle.py` 核验 **4/4 文件 `cdn_leaks=0`**，可在无公网环境 100% 确定性运行。
   - 72 项自动化测试覆盖并发突发（18 路并发请求零丢包）、路径穿越阻断、保留文件名隔离、Hamilton 分钟精确分配、硬红线不可抵消性与跨仓降级容错。
2. **诚实的剩余信息缺口（不虚报完成）**：
   - **来源层**：`sources.yaml` 结构 0 错误，10/13 条已核，但仍有 3 条待核（`doubao-presentation-window-prototype` 受本地未跟踪安装包与脏 worktree 影响；`beijing-ai-education-conference-titles` 属作者行业研判；`tana-personal-notes` 缺少节点清单/指纹）。
   - **实机演练层**：离线备用演示包已 3/3 就绪，但三类软件的真机现场录制与硬件权限验证状态仍诚实标记为 `pending_live_hardware_recording`。
   - **外部组件 CI 层**：2026-12-22 实测显示三个外部仓库的最新 GitHub Actions 工作流均呈 `failure`（且 `doubao_plug-ins` 本地 `node --test` 有 4/98 失败）；这些客观缺陷属于外部组件仓库自身质量门禁，不因本仓 72/72 全绿而被掩盖。

---

## 5. 可复现验证记录与环境前置条件（满足验收标准 #3）

### 5.1 环境前置条件

- Python `>= 3.10`（本次实测：`Python 3.13.12`，零第三方依赖）
- Git CLI（用于只读基线 SHA 与工作树核验）
- Node.js `>= 18`（可选，用于前端 JS 语法校验 `node --check web/app.js`）

### 5.2 2026-12-22 实测命令与结果

| # | 验证命令 | 2026-12-22 实测结果 | 判定 |
|---|---|---|---|
| 1 | `PYTHONPATH=src python3 -B -m unittest discover -s tests -v` | `Ran 72 tests in 19.393s — OK`（8 套测试全过） | **PASS** |
| 2 | `PYTHONPATH=src python3 -m report_paper doctor --port 8779` | `Summary: 8/8 PASS, 0 WARN, 0 FAIL -> Overall: PASS`（注：默认端口 8765 若已被占用时返回 `7/8 PASS, 1 WARN`，`start_studio.sh` 自动顺延端口） | **PASS** |
| 3 | `python3 -B tools/audit_code_baseline.py --json` | `primary_baseline_status: PASS`；准确识别主仓库 `7d95c49` 及外部 3 仓/3 worktree 干净度 | **PASS** |
| 4 | `python3 -B tools/audit_lecture_budget.py` | 标准版 150/150 min（16,845 码点 / 估算 76.57 min）、重庆版 150/150 min（17,852 码点 / 估算 81.15 min），两版均连续无重叠 | **PASS** |
| 5 | `python3 -B tools/check_sources.py` | `Checked 13 sources: 10 verified (3 primary_web, 1 bibliographic, 2 repo_snapshot, 4 private_hash), 3 pending verification, 0 errors.` | **PASS** |
| 6 | `python3 -B tools/verify_rehearsal_bundle.py` | `PASS` — Hub + 3/3 离线备用演示页完好，全部 `cdn_leaks=0`，诚实保留 `pending_live_hardware_recording` 边界 | **PASS** |

---

## 6. 合并放行边界结论（Merge-Readiness Scope Statement）

1. **主仓库 `netbaby7503/report_paper-`（`e29caa4..7d95c49`）**：
   - 满足 Issue #7 全部 4 项验收标准（差异可定位、CN/FR/DP 显式、验证可复现、历史文档审计严格隔离）。
   - 代码级审计结论：**无 P0/P1 阻断缺陷，72/72 测试通过，满足主仓库工程基线要求**；建议在后续迭代中按第 3.2 节 `C-1`/`C-2` 消除两处函数级懒导入回环。
2. **外部三仓库（`lesson-plan-web`、`Plug-ins`、`doubao_plug-ins`）**：
   - 均已通过真实 GitHub 远端提交/标签/PR URL 锁定可复核基线（详见 [audit-baseline-manifest.json](audit-baseline-manifest.json)）。
   - **明确不予越权放行**：本报告不作为任何外部仓库的代码合并审批意见；外部仓库的 CI 失败修复（`lesson-plan-web` CI、`Plug-ins` 安装包构建、`doubao_plug-ins` 桌面构建及 4 项本地单测失败）与脏工作区清理须在各自仓库独立评审并闭环。

---

## 7. v0.5.0 解耦整改闭环记录（Axiom-1 零回环架构门禁）

针对第 3.2 节实测检出的两处 MIT 独立公理（Axiom-1）局部上三角反向/懒导入耦合（`C-1` 与 `C-2`），**Report Paper Studio v0.5.0** 已完成彻底解耦，并引入永久性 AST 导入图自动化架构守卫：

| 缺陷 ID | 原耦合状态（v0.4.x） | v0.5.0 整改措施 | 当前状态 |
|---|---|---|---|
| **C-1 / P2** | `audit_engine <-> storage` 双向回环（`storage.py:80` 在 `estimate_speaking_time()` 内懒导入 `audit_engine.count_readable_chars`） | 抽离零内部依赖纯叶子模块 `src/report_paper/text_utils.py` 承载 `count_readable_chars`；`storage.py` 与 `audit_engine.py` 单向依赖 `text_utils.py`，同时在 `audit_engine` 保留向后兼容重导出 | **RESOLVED**（`storage` 对 `audit_engine` 零引用） |
| **C-2 / P2** | `quality_scorer <-> audit_engine` 双向回环（`audit_engine.py:1104` 在 `run_full_audit()` 内懒导入 `quality_scorer.evaluate_quality`） | 抽离零内部依赖纯叶子模块 `src/report_paper/scoring_rules.py` 承载无状态 100 分 5 维度量规与 4 项不可抵消硬红线引擎（`score_audit_snapshots`）；`audit_engine.py` 与 `quality_scorer.py` 严格单向消费 `scoring_rules.py`，输出逐字段严格一致 | **RESOLVED**（`audit_engine` 对 `quality_scorer` 零引用） |

- **永久性自动化守卫**：新增 [tests/test_architecture_axioms.py](../../tests/test_architecture_axioms.py) 对 `src/report_paper/` 全部 **`15` 个 Python 模块** 执行全作用域（含函数内/条件分支）AST 导入图扫描与确定性 DFS 环路检测，实测 **`15 modules, 0 cycles`**（零回环严格下三角有向无环图 DAG），并持续校验 `text_utils` 与 `scoring_rules` 保持零内部依赖叶子属性，纳入 `129/129` 全量单元测试持续防回退。

---

## 8. v0.6.0 模块化瘦身记录（C-3 观察项闭环 · Issue #18）

针对第 3.2 节记录的 `C-3 / P2` 单文件内聚压力观察项（`audit_engine.py` 随迭代曾膨胀至 `2,193` 行），**Report Paper Studio v0.6.0** 完成定向模块化瘦身并新增纯标准库无环叶子组件：

| 变更模块 | 职责与架构分层 | 实测变化 / 架构约束 |
|---|---|---|
| `src/report_paper/rehearsal_service.py`（新增，`1,094` 行） | 承接离线备用演练包巡检、实时环境漂移监控、演练汇总与 Markdown/JSON 演练验收单生成（`build_rehearsal_certificate`） | 单向依赖 `storage` / `roles_registry` 等下层模块，`audit_engine.py` 保留向后兼容重导出，体积由 **`2,193` 行缩减至 `1,553` 行**（净减 `640` 行，降幅 `29.2%`） |
| `src/report_paper/manuscript_diff.py`（新增，`154` 行） | 纯标准库 `difflib` + `text_utils` 多版本讲稿结构与字数差异对比器（支持标准版 vs 重庆赛课版及任意变体） | 严格单向叶子层，对 `audit_engine` / `exporter` / `server` 零反向依赖 |

- **全包 AST 守卫持续全绿**：`src/report_paper/` 演进至 **`17` 个模块**，经 [tests/test_architecture_axioms.py](../../tests/test_architecture_axioms.py) 全作用域 AST 导入图扫描持续保持 **`17 modules, 0 cycles`** 严格无环 DAG，并纳入 **`142/142`** 全量单元测试永久防回退。

---

## 9. v1.0.0 全角色闭环记录（五角色全员运行时落地 · Issues #19, #20, #21）

在保持零第三方运行时依赖与 MIT 公理一（Axiom-1）严格无环分层的前提下，**Report Paper Studio v1.0.0** 补齐五角色体系中最后两个专职角色的运行时产品能力，并将全仓验证收敛至统一总控入口，同时将前端新增交互按模块化路径抽离：

| 变更模块 | 职责与架构分层 | 实测规模与公理约束 |
|---|---|---|
| `src/report_paper/story_bank.py`（新增，`463` 行） | **Role 4 故事与实证素材库（#19）**：4 张内置经典史料/课堂素材卡 + 自定义卡片 CRUD、原子落盘与 `sources.yaml` 双向溯源联动 | 单向依赖 `storage` / `roles_registry` 等下层模块，无反向导入 |
| `src/report_paper/text_master_linter.py`（新增，`376` 行） | **Role 5 文本大师双语体实时体检器（#20）**：讲台口语（`lecture_spoken`）与学术论文（`academic_paper`）双语体 AI 腔、长句呼吸感、数据空话检测与改写建议 | 纯标准库叶子分析引擎，仅依赖 `text_utils` |
| `src/report_paper/verify_all.py`（新增，`253` 行） | **平台全量验收总控（#21）**：聚合 `doctor`、五角色、预算、来源、代码基线、演练与离线兜底、质量分与故事库 8 大闸门（`verify-all` CLI 与 `/api/verify-all`） | 严格顶层单向汇聚模块，下游零反向引用 |
| `web/modules/v10-workbench.js`（新增，`1,509` 行） | 前端首次按模块拆分承载故事库 CRUD / 一键插入草稿、文本大师实时体检面板与全局命令面板（`⌘K`），缓解 `web/app.js` 持续膨胀（呼应 `C-3` 观察项） | 零构建原生 JS，零外部 `http(s)://` 依赖，通过 `node --check` 校验 |
| `tools/run_rehearsal_drill.py`（新增，`981` 行） | 三案例只读自动化演练跑批与计时记录（`lsflow.net` 线上可达性、`Plug-ins` 单测、`doubao_plug-ins` 单测 + TCC、`--check-drift`），持续推进 Issue #11 | 独立标准库 CLI 工具，零主包耦合 |

- **全包 AST 守卫与五角色闭环全绿**：`src/report_paper/` 演进至 **`20` 个 Python 模块**，经 [tests/test_architecture_axioms.py](../../tests/test_architecture_axioms.py) 全作用域 AST 扫描持续保持 **`20 modules, 0 cycles`** 严格无环 DAG；五大专职写作角色（`intent-auditor` / `corpus-curator` / `talk-lecture-architect` / `story-evidence-curator` / `text-master`）及 `writing-pm` 终审闸门全部进入可交互运行时闭环，全量测试跃升至 **`159/159 PASS`**，`doctor` `8/8 PASS`，`verify-all` `8/8 PASS`。
