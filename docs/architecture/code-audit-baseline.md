# 代码级审计基线与 MIT 公理设计映射报告（Issue #7）

- **审计对象仓库**：`/Users/zhoujun/development/report_paper-`（`report-paper` **v0.3.0**）
- **基线 `main` SHA**：`2cb032a86fc8a8233a42ea795b9830fc131ea43c`（短 SHA：`2cb032a`）
- **审计更新日期**：2026-12-22
- **方法论依据**：MIT 公理设计（Axiomatic Design：独立公理 Independence Axiom + 信息公理 Information Axiom）与本仓库 [MIT公理设计审计报告.md](../../outputs/ai-history-lecture/MIT公理设计审计报告.md)、[github-benchmark.md](github-benchmark.md)、[v03-issue-roadmap.md](v03-issue-roadmap.md)、[cua-test-report-v03.md](../eval/cua-test-report-v03.md)
- **对应 GitHub Issue**：`#7`（`[P0] 补齐代码级审计的目标仓库、PR 与基线`）

> **边界声明**：本基线报告覆盖本仓库 `report_paper-` 的可运行应用代码（`src/report_paper/`、`scripts/start_studio.sh`、`web/`、`tools/`、`roles/manifest.json`、`tests/`）。讲稿中提及的三个外部产品仓库（`lesson-plan-web-2`、`Plug-ins/wps`、`doubao_plug-ins/issue-1`）仍处于外部工作树脏状态且缺少公开远程 URL 与指定评审 PR，其源码放行结论须由维护者另行固定干净 release/tag 后执行独立审计，不在本报告越界代签。

---

## 1. MIT 公理设计映射：CN → FR → DP

### 1.1 客户需求（Customer Needs, CN）

| CN ID | 需求描述（来自周老师教研写作工作流与 Issue #1/#7/#9/#11/#12–#15） |
|---|---|
| **CN-1** | 将 5 个专业写作角色与终审闸门固化为可机读、可发现、可扩展的声明式 SOP，并确保成稿与变体标签 100% 唯一可辨识。 |
| **CN-2** | 对 150 分钟等任意时长讲座执行确定性、可复现的时间预算核验与实时口播讲速估算，避免人工口算偏差。 |
| **CN-3** | 对内部个人语料与外部史料/代码证据执行结构化溯源审计，并提供无损核验叠层记录跟进线索，禁止篡改原始 `sources.yaml` 或静默升级。 |
| **CN-4** | 用确定性评分卡 + 不可抵消的硬红线阻断器（Hard Blockers）检验交付质量，并在工作台前端清晰呈现，绝不以高总分掩盖关键错误。 |
| **CN-5** | 通过 6 阶段流水线生成精确分钟预算的讲座蓝图小样，并支持原地编辑、保存、单项目导出、删除与演练日志持久化。 |
| **CN-6** | 一键导出零外部依赖、符合 Marp 规范的离线单文件演讲提词与降级交付包，保障现场断网可用。 |
| **CN-7** | 提供高并发不丢包、离线优先、零第三方运行时依赖的本地 REST API + Web 工作室（含全屏提词器、7 项自检 `doctor` 与一键启动器）。 |

### 1.2 功能需求（FR）→ 设计参数（DP）映射表

| FR ID | 功能需求（Functional Requirement） | DP ID | 设计参数 / 代码模块（Design Parameter） | 对应源码路径 |
|---|---|---|---|---|
| **FR-1** | 声明式注册与动态发现 5 角色协议、阶段契约与 14 份成稿（100% 唯一 `display_badge`） | **DP-1** | `roles/manifest.json` + `roles_registry` 动态发现、变体区分徽标与路径安全校验 | [roles/manifest.json](../../roles/manifest.json)、[roles_registry.py](../../src/report_paper/roles_registry.py) |
| **FR-2** | 确定性核算分段时长、来源结构校验（合并无损核验叠层）与三类演练解析 | **DP-2** | `audit_engine` 纯标准库解析引擎 + CLI 工具桥接（`audit_lecture_budget.py` / `check_sources.py`） | [audit_engine.py](../../src/report_paper/audit_engine.py)、[tools/audit_lecture_budget.py](../../tools/audit_lecture_budget.py)、[tools/check_sources.py](../../tools/check_sources.py) |
| **FR-3** | 执行 100 分 5 维度确定性评分与 4 项不可抵消硬红线阻断 | **DP-3** | `quality_scorer.evaluate_quality`（4 项 `hard_blockers` + 5 维度 100 分量规 + `BLOCKED` 等级覆写） | [quality_scorer.py](../../src/report_paper/quality_scorer.py) |
| **FR-4** | 执行 6 阶段蓝图生成 + 完整项目 CRUD（读取/修订/删除/单项目导出） | **DP-4** | `pipeline`（Hamilton 最大余数法精确分配 + 原子更新 `projects/<slug>.json` & `blueprint.md` + 单项目 Markdown/Marp 导出） | [pipeline.py](../../src/report_paper/pipeline.py) |
| **FR-5** | 生成单文件 Marp 兼容离线演讲幻灯片、讲者备注与溯源/降级摘要 | **DP-5** | `exporter.build_presenter_bundle` / `export_presenter_bundle`（Marp frontmatter + `<!-- notes -->` 注释净化） | [exporter.py](../../src/report_paper/exporter.py) |
| **FR-6** | 持久化演练实测日志、无损来源核验叠层与实时口播讲速估算 | **DP-6** | `storage`（线程锁 + 临时文件 `fsync` + `os.replace` 原子写盘、保留文件名与 `/api/projects` 强隔离、同源可读字数估算） | [storage.py](../../src/report_paper/storage.py) |
| **FR-7** | 7 项开箱自检诊断与零配置一键启动（端口冲突自动顺延） | **DP-7** | `doctor.run_doctor`（7 项探针）+ `scripts/start_studio.sh`（自动预检 + `8765–8780` 端口探测） | [doctor.py](../../src/report_paper/doctor.py)、[scripts/start_studio.sh](../../scripts/start_studio.sh) |
| **FR-8** | 提供高并发本地 HTTP REST API、静态资源托管与统一 CLI 入口 | **DP-8** | `server.StudioHTTPServer`（`ThreadingHTTPServer`、`request_queue_size = 128`、`allow_reuse_address = True`、全量 CORS + 路径穿越拦截）与 `cli.main`（`serve/audit/generate/export/doctor`） | [server.py](../../src/report_paper/server.py)、[cli.py](../../src/report_paper/cli.py)、[__main__.py](../../src/report_paper/__main__.py) |
| **FR-9** | 提供 6 视图离线交互工作台（质量评分、CRUD 编辑、讲速估算、日志/叠层、提词器） | **DP-9** | 原生 HTML/CSS/Vanilla JS SPA（幂等 `GET` 网络错误 1 次 `120ms` 自动重试、XSS 安全渲染、零原生 `alert`/`confirm`、Toast 上限 ≤ 3） | [web/index.html](../../web/index.html)、[web/styles.css](../../web/styles.css)、[web/app.js](../../web/app.js) |

### 1.3 设计矩阵与独立公理检查（Design Matrix）

模块依赖保持**下三角解耦结构（Decoupled / Triangular）**，无循环依赖（局部延迟导入仅用于避免初始化期环路）：

| FR \ DP | DP-1 (`roles_registry`) | DP-2 (`audit_engine`) | DP-3 (`quality_scorer`) | DP-4 (`pipeline`) | DP-5 (`exporter`) | DP-6 (`storage`) | DP-7 (`doctor`/`start`) | DP-8 (`server`/`cli`) | DP-9 (`web`) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **FR-1** | **X** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-2** | x | **X** | 0 | 0 | 0 | x | 0 | 0 | 0 |
| **FR-3** | x | x | **X** | 0 | 0 | 0 | 0 | 0 | 0 |
| **FR-4** | 0 | x | 0 | **X** | x | x | 0 | 0 | 0 |
| **FR-5** | x | x | 0 | 0 | **X** | 0 | 0 | 0 | 0 |
| **FR-6** | 0 | x | 0 | 0 | 0 | **X** | 0 | 0 | 0 |
| **FR-7** | x | x | x | 0 | 0 | 0 | **X** | 0 | 0 |
| **FR-8** | x | x | x | x | x | x | x | **X** | 0 |
| **FR-9** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | x (HTTP API) | **X** |

- **独立公理结论**：新增的 `storage.py`（状态持久化与讲速计算）与 `doctor.py`（只读/探针式运行诊断）分别承担独立职责，未污染既有审计引擎与评分器契约；`projects/rehearsal_logs.json` 与 `projects/source_verifications.json` 通过保留字集合与项目 CRUD 严格隔离。
- **信息公理结论**：后端 `pyproject.toml` 继续保持 `dependencies = []`（纯 Python 3.10+ 标准库），前端零构建依赖，配合 `scripts/start_studio.sh` 与 `doctor` 进一步降低首次运行与离线教室部署熵值。

---

## 2. 模块边界与契约清单

| 模块 | 职责边界（负责） | 显式排除（不负责） | 公开接口 |
|---|---|---|---|
| `roles_registry.py` | 读取 `roles/manifest.json`、发现 `roles/*/SKILL.md` 及模板/清单/样例、索引 `outputs/**/*.md` 并生成 100% 唯一 `display_badge`（区分 AGY/Codex 变体）、校验标识符防穿越 | 不执行网络检索、不修改角色 Markdown、不执行评分 | `load_roles_manifest`, `discover_roles`, `discover_manuscripts`, `get_manuscript_by_id`, `is_safe_identifier` |
| `audit_engine.py` | 核算分段分钟预算、解析 JSON/YAML `sources.yaml` 并无损合并核验叠层、解析演练证据表、汇总 `overview` 与全量审计 | 不改写 `sources.yaml`、不虚构原始核验状态 | `audit_budget_markdown`, `audit_budget`, `audit_sources`, `audit_rehearsal`, `run_full_audit`, `build_overview`, `get_git_commit_sha` |
| `quality_scorer.py` | 执行 4 项不可抵消硬红线（预算精确闭环、来源零结构错误、演示降级预案非空、五角色全覆盖）与 100 分 5 维度量规 | 不调用非确定性 LLM 兜底、不用总分覆盖 `BLOCKED` | `evaluate_quality` |
| `pipeline.py` | 运行 6 阶段确定性生成流水线（Hamilton 精确分钟分配），并提供单项目读取、原地修订、安全删除与 Markdown/Marp 导出 | 不覆盖 `outputs/` 权威成稿、不暴露保留存储文件（`rehearsal_logs` / `source_verifications`） | `generate_project`, `list_projects`, `get_project`, `update_project`, `delete_project`, `export_project` |
| `storage.py` *(v0.3 新增)* | 线程安全原子写入（`fsync` + `os.replace`）、持久化演练日志（`rehearsal_logs.json`）、无损来源核验叠层（`source_verifications.json`）与实时讲速估算 | 不修改原始 `sources.yaml`、不处理 HTTP 协议细节 | `estimate_speaking_time`, `load_rehearsal_logs`, `append_rehearsal_log`, `load_source_verifications`, `save_source_verification`, `atomic_write_text`, `atomic_write_json` |
| `exporter.py` | 将带时长标记的讲稿转为单文件 Marp Markdown 幻灯片 + `<!-- speaker notes -->` + 溯源边界与离线降级速查页 | 不依赖 `marp-cli` 或 Node 进程、不伪造已核验状态 | `build_presenter_bundle`, `export_presenter_bundle` |
| `doctor.py` *(v0.3 新增)* | 执行 7 项开箱自检（Python 版本、五角色与 manifest、讲稿与预算、`sources.yaml`、`web/` 静态资源、`projects/` 可写探针、本地回环端口） | 不修改业务数据、不在 `projects/` 遗留探针临时文件 | `run_doctor`, `format_doctor_report` |
| `scripts/start_studio.sh` *(v0.3 新增)* | 自动定位仓库根目录、先执行 `report_paper doctor` 预检、检测目标端口占用并在 `8765–8780` 自动顺延空闲端口后启动服务 | 不安装外部包、不修改仓库源码 | 可执行 Bash 启动脚本 `./scripts/start_studio.sh [port]` |
| `server.py` | 托管 `web/` 静态资源与 `/api/*` REST JSON 接口（`GET`/`POST`/`PUT`/`DELETE`/`OPTIONS`），设置 `request_queue_size = 128` 承载高并发页面加载，强制 1 MiB 请求体上限与路径穿越阻断 | 不承载业务逻辑计算（纯委托至引擎层） | `create_server`, `StudioHTTPServer`, `StudioRequestHandler` |
| `cli.py` | 提供 `serve` / `audit` / `generate` / `export` / `doctor` 五个子命令及仓库根目录自动探测 | 不绕过引擎层校验 | `build_parser`, `main`, `detect_repo_root` |
| `web/` | 6 视图工作室界面（质量评分+4红线、唯一成稿标签+Marp导出、来源内联叠层、演练日志+不裁切卡片、项目完整 CRUD+实时讲速、全屏提词器）；幂等 `GET` 网络异常 1 次 `120ms` 重试 | 不信任未转义文本（所有动态渲染均经 `escapeHtml`/`safeUrl`）、零原生 `alert`/`confirm` | 静态资源 `/`, `/styles.css`, `/app.js` |

---

## 3. HTTP API 契约总表（21 个端点）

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
| 14 | `GET /api/projects/<id>` | **v0.3 新增** | 读取单个持久化项目完整详情 |
| 15 | `PUT /api/projects/<id>` | **v0.3 新增** | 原地修订项目元数据、开场口语稿与完整蓝图，同步原子落盘 `.json` 与 `blueprint.md` |
| 16 | `DELETE /api/projects/<id>` | **v0.3 新增** | 安全删除项目 JSON 与对应子目录（拒绝删除保留存储文件） |
| 17 | `GET /api/projects/<id>/export` | **v0.3 新增** | 导出单项目为 `markdown` 蓝图或 `marp` 离线幻灯片附件（`?format=markdown\|marp`） |
| 18 | `POST /api/tools/estimate-time` | **v0.3 新增** | 实时口播字数与讲速估算（与 `audit_lecture_budget` 同源剥离舞台提示，返回 `ON_TARGET`/`UNDER`/`OVER`） |
| 19 | `GET /api/rehearsal/logs` | **v0.3 新增** | 读取持久化演练实测日志列表（按时间倒序） |
| 20 | `POST /api/rehearsal/logs` | **v0.3 新增** | 校验并原子追加演练实测记录至 `projects/rehearsal_logs.json` |
| 21 | `GET /api/audit/sources/notes` & `POST /api/audit/sources/note` | **v0.3 新增** | 读取/保存无损来源核验叠层至 `projects/source_verifications.json`（永不修改 `sources.yaml`） |

---

## 4. 安全、并发与工程不变量清单

1. **高并发 Reload 可靠性修复（v0.3.0 E2E 回归修复）**：
   - Python 标准库 `socketserver.TCPServer.request_queue_size` 默认仅为 `5`，在浏览器刷新并发发起 9 路 `/api/*` 请求时，macOS 回环队列偶发溢出丢包（见 [cua-test-report-v03.md](../eval/cua-test-report-v03.md) Issue #1）。
   - `StudioHTTPServer` 显式设置 `request_queue_size = 128` 与 `allow_reuse_address = True`，彻底消除并发突发连接丢弃；`tests/test_studio_v03.py::test_concurrent_bootstrap_burst_no_drops` 以 18 路并发 `ThreadPoolExecutor` + `Barrier` 压测强制守护（要求 `18/18` 返回 `200 OK`）。
   - 前端 `web/app.js:apiRequest()` 仅对幂等 `GET` 请求在遇到瞬时网络错误时执行 1 次 `120ms` 退避重试，进一步兜底页面刷新健壮性，同时不影响非幂等写请求与 HTTP 4xx/5xx 错误透传。
2. **成稿变体标签唯一性不变量**：
   - `roles_registry._derive_display_badge` 对 `variants/` 目录精细区分 `AGY · 标准版`、`AGY · 重庆赛课版`、`AGY · 重庆配套` 与 Codex 变体，确保 `outputs/` 下全部 14 份成稿的 `(title, display_badge)` 100% 唯一（由 `test_all_real_manuscripts_have_unique_display_labels` 回归守护）。
3. **路径穿越与保留存储隔离防护**：
   - API 标识符经 `is_safe_identifier` 拦截 `..`、`/`、`\`、`\x00`；静态资源、成稿与项目读写均经 `Path.resolve().is_relative_to(...)` 二次锁死；
   - `RESERVED_PROJECT_FILENAMES` / `RESERVED_PROJECT_IDS` 严格禁止 `/api/projects*` 读取、列出或删除 `rehearsal_logs.json` 与 `source_verifications.json`。
4. **原子写入与无损溯源原则**：
   - `storage.atomic_write_text` / `atomic_write_json` 采用同目录临时文件 + `fsync` + `os.replace` 配合模块级 `threading.Lock` 防止并发写撕裂；
   - 来源核验叠层独立存于 `projects/source_verifications.json`，原始 `sources.yaml` 字节级不可变。
5. **输入边界、时间预算精确性与硬红线不可抵消**：
   - 写请求体上限 `1 MiB`；`duration_minutes` 限定 `[15, 480]`；Hamilton 最大余数法保证任意合法时长分段整数之和零误差；
   - `quality_scorer.evaluate_quality` 在任一硬红线失败时强制返回 `blocked: true`、`grade: "BLOCKED"`；`exporter._sanitize_html_comment` 防止 Marp 讲者备注注释注入。

---

## 5. 可复现验证与运行命令

在仓库根目录 `/Users/zhoujun/development/report_paper-`（基线 `main` SHA `2cb032a`）下执行：

```bash
# 1. 全量 Python 单元、并发压测与实时 HTTP API 集成测试（44 项，含 v0.3 回归用例）
PYTHONPATH=src python3 -B -m unittest discover -s tests -v

# 2. 按文件显式执行全部 4 个测试模块
PYTHONPATH=src python3 -B -m unittest \
  tests/test_audit_lecture_budget.py \
  tests/test_studio_api.py \
  tests/test_quality_and_export.py \
  tests/test_studio_v03.py -v

# 3. 7 项开箱自检诊断（应返回 7/7 PASS，退出码 0）
PYTHONPATH=src python3 -m report_paper doctor

# 4. 150 分钟主讲稿（标准版 + 重庆赛课优化版）预算可重复核验
python3 -B tools/audit_lecture_budget.py

# 5. sources.yaml 来源清单校验（非严格模式应返回 0 errors）
python3 -B tools/check_sources.py

# 6. 前端 JS 与启动脚本静态语法检查
node --check web/app.js && bash -n scripts/start_studio.sh

# 7. 一键预检并启动本地 Web Studio（默认 8765，冲突自动顺延至 8780）
./scripts/start_studio.sh 8765
```
