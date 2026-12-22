# 讲座报告书写助手 · Report Paper Studio (`v0.4.2`)

面向历史教研、学术讲座与赛课实战的**多角色写作产品经理编排引擎、溯源品控与离线演讲工作台**。

- **零第三方运行时依赖**：纯 Python 3.10+ 标准库后端（CLI + REST API）+ 原生 HTML/CSS/JS 前端工作室。
- **确定性品控优先**：150 分钟分段预算可重复核算、`sources.yaml` 证明边界校验（**11/13 官方、本库与 3/3 外部关联仓不可变快照/发布标签来源已核验，0 errors**）、**100 分 5 维度确定性质量评分（`95.7/100`，等级 A）+ 4 项不可抵消硬红线（Hard Blockers）**。
- **P1 溯源深化与演练证据升级（v0.4.2）**：在 v0.4.1 全流程工作台与 **Issue #7 多仓代码基线收官（4/4 READY）**之上，进一步推进 **Issue #9** 至 **11/13 已核验**（3/3 外部关联仓全部锁定不可变提交/发布标签），并为 **Issue #11** 补齐 **6/6 经 SHA-256 校验的脱敏演练/备用截图**（含 `https://lsflow.net` 公开入口实测）、`rehearsal-evidence.json` **4 项强制复验触发策略**（30 天有效期）、Web Studio 复验策略横幅与截图证据墙灯箱，以及 **100/100 自动化回归测试**。

---

## 系统架构与目录总览

```text
report_paper-/
├── roles/                          # 五大核心写作角色规范 + 声明式 SOP 流水线清单
│   ├── manifest.json               # 6 阶段声明式契约（输入/输出/人工闸门/降级规则）
│   ├── intent-auditor/             # Stage 1: 意图审计师（需求澄清与候选放行）
│   ├── corpus-curator/             # Stage 2: 本体知识库搜集整理师（先内后外检索）
│   ├── talk-lecture-architect/     # Stage 3: 演讲与讲座架构师（论证链与时间预算）
│   ├── story-evidence-curator/     # Stage 4: 故事与素材搜集大师（证据边界与降级卡）
│   └── text-master/                # Stage 5: 文本大师（讲台口语与学术语体精修）
├── scripts/
│   └── start_studio.sh             # 一键启动器（自动运行 doctor 预检 + 空闲端口自动探测）
├── src/report_paper/               # 核心引擎（零第三方依赖）
│   ├── roles_registry.py           # 角色/manifest 与 14+ 份成稿动态发现（100% 唯一区分徽标）
│   ├── audit_engine.py             # 预算、sources.yaml（11/13 已核 + 无损叠层）、多仓基线与演练/截图证据审计
│   ├── quality_scorer.py           # 100 分确定性质量评分 + 4 项硬红线阻断器
│   ├── pipeline.py                 # 6 阶段蓝图生成、项目 CRUD 与 6 阶段人工审校放行闸门
│   ├── corpus_search.py            # 「先内后外」内部语料优先检索（成稿/角色/来源/项目，支持片段高亮）
│   ├── pm_report.py                # 写作产品经理四段式汇报引擎（What / Gut / So What / Now What）
│   ├── storage.py                  # 原子写入持久化（演练日志、来源核验叠层）与实时讲速估算
│   ├── exporter.py                 # Marp 兼容离线演讲与提词交付包导出器
│   ├── doctor.py                   # 8 项开箱自检诊断引擎（含 offline_fallback_bundle 检查）
│   ├── server.py                   # 高并发本地 HTTP REST API（request_queue_size=128）与 /fallback/ 托管
│   └── cli.py                      # 统一 CLI（serve / audit / generate / export / doctor / pm-report）
├── web/                            # 离线优先 Web Studio（含全屏提词器、原地编辑器与 6 阶段闸门面板）
├── tools/                          # 独立 CLI 核验工具集
│   ├── audit_lecture_budget.py     # 150 分钟分段预算核算器
│   ├── check_sources.py            # sources.yaml 结构与权威溯源校验器（11/13 已核，0 errors）
│   ├── audit_code_baseline.py      # 主仓库 + 3 个外部关联仓代码基线与工作树状态审计器（Issue #7）
│   └── verify_rehearsal_bundle.py  # 零 CDN 离线备用演示包、6/6 SHA-256 截图与复验策略校验器（Issue #11）
├── outputs/ai-history-lecture/     # 首个 150 分钟完整讲座交付集、离线导出样本、演练证据与离线备用包
│   ├── rehearsal-evidence.json     # 机器可读演练环境快照、3 套案例状态与 4 项强制复验触发策略
│   └── offline-fallback/           # 3 套零 CDN 可交互离线演示页 + 6 张 SHA-256 脱敏证据截图（/fallback/*）
├── projects/                       # 持久化项目小样（JSON + blueprint.md）、演练日志与来源核验叠层
├── tests/                          # 100 项单元、并发压测、离线包、基线、Issue #7/#9/#11 UI 契约与实时 HTTP API 测试
├── sources.yaml                    # 结构化来源与证明边界台账（13 条记录：11 条已核验，0 errors）
└── docs/
    ├── architecture/               # 路线图、标杆研究、进度审计、多仓基线清单（audit-baseline-manifest.json）与 MIT 代码审计报告
    └── eval/                       # 真实浏览器（ego-lite + cua-driver）端到端验收报告（v0.3 / v0.4.0 / v0.4.1 / v0.4.2）
```

---

## v0.4.2 全流程核心能力一览

1. **6 阶段审校放行闸门（Editorial Stage Review Gate）**：
   - 在「写作与小样工作室」与 `POST /api/projects/<id>/stage-review` 支持按 6 个角色阶段逐级记录审校裁定（`approved` / `needs_revision` / `pending`）、审校人与放行意见，持久化写入项目状态并驱动阶段放行进度。
2. **「先内后外」内部语料检索（Internal-First Corpus Search）**：
   - `GET /api/corpus/search?q=<关键词>` 优先检索本地知识库与成稿资产（`outputs/`、`roles/`、`sources.yaml`、`projects/`），返回带分类标签、匹配计数与上下文摘录的结构化证据，践行 `corpus-curator` 角色约束。
3. **写作产品经理四段式高管汇报（`What / Gut / So What / Now What`）**：
   - `GET /api/pm/report` 与 CLI 命令 `PYTHONPATH=src python3 -m report_paper pm-report`（支持 `--json`），自动聚合质量评分（`A / 95.7`）、预算、11/13 来源溯源、多仓代码基线、3/3 离线演示包与 6/6 演练截图就绪度，生成面向主理人的决策汇报。
4. **多仓库代码级审计基线与 MIT 公理源码审计（Issue #7 已完成 · 4/4 READY）**：
   - [docs/architecture/audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json) 锁定主仓库 `report_paper-` 及 3 个外部关联仓（`lesson-plan-web` `09c6c40`、`Plug-ins` `v0.3.28` `0723982`、`doubao_plug-ins` `v2.0.20` `41bd9b0`）的不可变 GitHub 基线 SHA、Compare/PR 链接、CN-FR-DP 映射与可复现校验命令。
   - [docs/architecture/mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md) 落地基于真实源码与 AST 验证的 MIT 公理设计代码级审计，并明确隔离文档审计（`outputs/ai-history-lecture/MIT公理设计审计报告.md`）与代码合并放行边界。
   - `python3 -B tools/audit_code_baseline.py --json` 与 `GET /api/audit/baseline` 实时校验 **4/4 Issue #7 验收标准（`issue_7_ready: true`）**，并在 Web Studio 总览展示可追踪的多仓代码基线验收卡片。
5. **11/13 权威来源溯源核验（Issue #9 · 85%）**：
   - `sources.yaml` 已将 **11/13** 条核心来源推进至已核验状态（官方一手网页 + 本库规范/实测产物 + **3/3 外部关联仓不可变提交/发布标签**，含 `doubao_plug-ins` `v2.0.20` `41bd9b0`），0 errors、0 `/Users/` 路径泄露；剩余 2 条（会议专题实证与个人笔记）保持明确证明边界，配合无损核验叠层（`projects/source_verifications.json`）持续追踪。
6. **3 套零 CDN 离线备用演示包 + 6/6 脱敏截图证据墙与强制复验策略（Issue #11）**：
   - `outputs/ai-history-lecture/offline-fallback/` 由内置服务挂载至 `/fallback/`：
     - 总览入口：`/fallback/index.html`
     - 备课工作流：`lsflow.net` 离线交互演示页（`/fallback/lsflow-fallback.html`）
     - 课件加载项：WPS 网页课件加载项离线演示页（`/fallback/wps-addon-fallback.html`）
     - 对话放映窗：豆包历史语境窗口离线演示页（`/fallback/doubao-window-fallback.html`）
     - 脱敏演练截图：`/fallback/screenshots/*.png`（**6/6 SHA-256 校验通过**，覆盖 `https://lsflow.net` 线上公开入口及三套离线降级关键状态）
   - [outputs/ai-history-lecture/rehearsal-evidence.json](outputs/ai-history-lecture/rehearsal-evidence.json) 固化宿主机环境快照与 **4 项强制复验触发策略**（源码 Commit 变更 / 系统升级 / WPS 更新 / TCC 权限撤销，30 天复验周期），通过 `python3 -B tools/verify_rehearsal_bundle.py` 自动验证并在 Web Studio「演练与降级预案」视图中呈现复验横幅与截图证据墙灯箱。
7. **8 项开箱自检与一键启动（`doctor` + `start_studio.sh`）**：
   - `PYTHONPATH=src python3 -m report_paper doctor` 执行 **8 项**完整诊断（Python ≥ 3.10、五角色与 `manifest.json`、150 分钟预算、`sources.yaml`、`web/` 静态资源、`projects/` 可写探针、本地回环端口、`offline_fallback_bundle` 离线演示包）。
8. **全生命周期写作工作室与 Marp 离线导出（v0.3 能力继承增强）**：
   - 总览质量评分卡 + 4 项不可抵消硬红线、14+ 成稿唯一区分徽标、项目生成/原地修订/实时讲速估算（`POST /api/tools/estimate-time`）/Markdown & Marp 导出/安全删除、全屏演讲提词器。

---

## 五大写作角色与 Stage 6 终审闸门

由 [roles/manifest.json](roles/manifest.json) 统一编排：

| 阶段 | 角色 ID | 角色名称 | 核心职责与门禁 |
|---:|---|---|---|
| 1 | `intent-auditor` | **意图审计师** | 分离【明确】【推断】【待确认】，核心立意或受众分叉时阻塞等待主理人裁定 |
| 2 | `corpus-curator` | **本体知识库搜集整理师** | 坚持先内后外检索（`/api/corpus/search`），准确归属 `netbaby7503` 第一人称原声，维护 `sources.yaml` |
| 3 | `talk-lecture-architect` | **演讲与讲座架构师** | 构建逐段论证链、认知变化与精确分钟预算（总和零误差、无空档重叠） |
| 4 | `story-evidence-curator` | **故事与素材搜集大师** | 绑定每条主张的证据边界（能证明 / 不能证明）与 3 套离线备用演示降级包（`/fallback/`） |
| 5 | `text-master` | **文本大师** | 打磨可朗读、有锚点句的讲台口语稿（默认 220 字/分估算），禁止编造引文或焦虑话术 |
| 6 | `writing-pm` | **写作产品经理终审闸门** | 运行 4 项不可抵消硬红线 + 100 分质量量规，执行 6 阶段审校放行、输出 `pm-report` 并导出 Marp 离线包 |

---

## 快速开始（Quickstart）

### 1. 一键预检并启动本地 Web Studio（推荐）

```bash
./scripts/start_studio.sh
# 或指定起始端口（被占用时自动顺延 8765–8780）
./scripts/start_studio.sh 8765
```

也可分步执行自检与服务启动：

```bash
# 8 项开箱自检（支持 --json 输出）
PYTHONPATH=src python3 -m report_paper doctor
PYTHONPATH=src python3 -m report_paper doctor --json

# 启动本地 REST API 与 Web Studio
PYTHONPATH=src python3 -m report_paper serve --host 127.0.0.1 --port 8765
```

打开浏览器访问 `http://127.0.0.1:8765` 即可使用工作室全部视图、全屏演讲提词器与 `/fallback/index.html` 离线备用演示总览页。

### 2. 输出写作产品经理四段式汇报（`What / Gut / So What / Now What`）

```bash
PYTHONPATH=src python3 -m report_paper pm-report
# 或输出结构化 JSON
PYTHONPATH=src python3 -m report_paper pm-report --json
```

### 3. 运行综合审计（预算 + 来源 + 演练 + 100 分质量评分）

```bash
PYTHONPATH=src python3 -m report_paper audit --format summary
# 或输出完整 JSON
PYTHONPATH=src python3 -m report_paper audit --format json
```

### 4. 生成新的讲座蓝图成品小样

```bash
PYTHONPATH=src python3 -m report_paper generate \
  --title "AI 重构中学历史课堂：从备课到赛课实战" \
  --audience "中学历史骨干教师与教研员" \
  --duration 90 \
  --tone "讲台口语+学术思辨"
```

生成的蓝图会自动持久化至 `projects/<slug>.json` 与 `projects/<slug>/blueprint.md`，并可在 Web Studio「写作与小样工作室」中进行 6 阶段审校放行、原地编辑、实时估算讲速、导出 Marp 或删除。

### 5. 导出离线 Marp 演讲与提词交付包

```bash
PYTHONPATH=src python3 -m report_paper export \
  --manuscript outputs/ai-history-lecture/讲座成稿.md \
  --out outputs/ai-history-lecture/exports/marp-presenter-sample.md
```

---

## 本地 REST API 与离线演示路由速览

### 核心查询、品控与 PM 汇报
- `GET /api/health` — 服务状态、版本号（`0.4.2`）与当前 Git SHA
- `GET /api/overview` — 工作室汇总指标、Open Issues 进度（`#1` / `#7` / `#9` / `#11`）与 6 阶段流水线
- `GET /api/pm/report` — 写作产品经理四段式汇报（`What / Gut / So What / Now What`）
- `GET /api/corpus/search?q=<keyword>` — 「先内后外」内部语料优先检索（支持 `scope` / `limit` 参数）
- `GET /api/roles` — 角色规范、资产清单与 `roles/manifest.json` 阶段契约
- `GET /api/manuscripts` / `GET /api/manuscripts/<id>` — `outputs/` 成稿列表（含唯一 `display_badge`）与全文目录
- `GET /api/audit/budget` — 分段时长预算核算
- `GET /api/audit/sources` — `sources.yaml` 溯源台账（11/13 已核）、证明边界与合并后的无损核验叠层
- `GET /api/audit/quality` — 100 分确定性质量评分（`A` / `95.7`）与 4 项不可抵消硬红线
- `GET /api/audit/baseline` — 主仓库与外部 3 仓不可变基线清单、Issue #7 4/4 验收标准实时审计
- `POST /api/audit/run` — 实时全量品控审计（含 `quality_score` 汇总）
- `GET /api/export/bundle` — 离线 Marp 演讲交付包（支持 `?manuscript=<id>&format=json|markdown`）

### 写作工作流、阶段审校与持久化接口
- `GET /api/projects` / `POST /api/projects/generate` — 成品小样历史列表与 6 阶段蓝图生成
- `GET /api/projects/<id>` / `PUT /api/projects/<id>` / `DELETE /api/projects/<id>` — 单项目读取、原地修订（同步写盘 `.json` + `blueprint.md`）与安全删除
- `POST /api/projects/<id>/stage-review` — 6 阶段审校放行闸门提交与状态持久化
- `GET /api/projects/<id>/export?format=markdown|marp` — 单项目 Markdown 蓝图或 Marp 幻灯片附件导出
- `POST /api/tools/estimate-time` — 实时口播字数、预计时长、偏差分钟与节奏状态（`ON_TARGET` / `UNDER` / `OVER`）估算
- `GET /api/rehearsal` / `GET /api/rehearsal/logs` / `POST /api/rehearsal/logs` — 三类演示预案、离线包就绪度与真机演练实测日志持久化（`projects/rehearsal_logs.json`）
- `GET /api/audit/sources/notes` / `POST /api/audit/sources/note` — 无损来源核验叠层读写（`projects/source_verifications.json`）

### 零 CDN 离线备用演示路由
- `GET /fallback/index.html` — 现场三类离线备用演示总览门户
- `GET /fallback/lsflow-fallback.html` — `lsflow.net` 11 步备课工作流交互式离线降级页
- `GET /fallback/wps-addon-fallback.html` — WPS 网页课件加载项交互式离线降级页
- `GET /fallback/doubao-window-fallback.html` — 豆包历史语境窗口交互式离线降级页
- `GET /fallback/screenshots/<file>.png` — 6 张经 SHA-256 校验的脱敏演练与备用状态截图

---

## 测试与核验命令

```bash
# 1. 全量单元测试、并发突发压测、离线包、基线、Issue #7/#9/#11 UI 契约与实时 HTTP API 测试（100 项）
PYTHONPATH=src python3 -B -m unittest discover -s tests -v

# 2. 开箱 8 项自检诊断
PYTHONPATH=src python3 -m report_paper doctor

# 3. 独立核验工具（预算 / 来源 / 多仓基线 4/4 READY / 离线备用演示包）
python3 -B tools/audit_lecture_budget.py
python3 -B tools/check_sources.py
python3 -B tools/audit_code_baseline.py --json
python3 -B tools/verify_rehearsal_bundle.py

# 4. 写作产品经理四段式汇报
PYTHONPATH=src python3 -m report_paper pm-report

# 5. 前端 JS 与启动脚本语法校验
node --check web/app.js
bash -n scripts/start_studio.sh
```

---

## 路线图、审计与实测报告

- **v0.3/v0.4 Issue 路线图与可用性映射**：[docs/architecture/v03-issue-roadmap.md](docs/architecture/v03-issue-roadmap.md)
- **端到端实测验收报告（`ego-lite` + `cua-driver`）**：[docs/eval/cua-test-report-v04.md](docs/eval/cua-test-report-v04.md)（v0.4.0 / v0.4.1 / v0.4.2）、[docs/eval/cua-test-report-v03.md](docs/eval/cua-test-report-v03.md)
- **代码级审计基线清单、说明与 MIT 源码审计（Issue #7）**：[docs/architecture/audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json)、[docs/architecture/mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md)、[docs/architecture/code-audit-baseline.md](docs/architecture/code-audit-baseline.md)
- **多 Worktree 进度审计与标杆研究**：[docs/architecture/progress-audit.md](docs/architecture/progress-audit.md)、[docs/architecture/github-benchmark.md](docs/architecture/github-benchmark.md)

| Issue | 优先级 / 状态 | 当前进展与说明 |
|---|---|---|
| **#1** `我的写作产品经理` | 总体愿景 / **已完成（done）** | 已交付 `v0.4.2` 全流程跑通工作台：5 角色 + 6 阶段审校放行闸门、「先内后外」内部语料检索、四段式 `pm-report`、项目 CRUD + 实时讲速、质量评分（`95.7/100`）与硬红线、Marp 导出及 8 项 `doctor` 自检。 |
| **#7** `[P0] 补齐代码级审计的目标仓库、PR 与基线` | **P0** / **已完成（done · 4/4 READY）** | 落地 [audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json)（锁定 4 仓不可变 SHA/Compare/PR）、[mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md)（AST 级源码审计）、文档审计隔离横幅，以及 `tools/audit_code_baseline.py`（4/4 验收标准 READY）与 Web Studio 基线验收卡片。 |
| **#9** `[P1] 建立可复核的来源清单并校验关键主张` | **P1** / **11/13 已核验（85% · 0 errors）** | `sources.yaml` 共 13 条来源记录结构校验 0 errors、0 `/Users/` 泄露；其中 11 条（含 3/3 外部关联仓不可变快照/发布标签）已完成核验，仅剩 2 条（会议实证、个人笔记摘录）待作者确认，支持无损核验叠层持续记录。 |
| **#11** `[P1] 为三类现场演示补齐版本化演练与降级证据` | **P1** / **3/3 离线包 + 6/6 截图 + 复验策略就绪** | 三类演示已交付零 CDN 可交互离线备用页（`/fallback/*`）、6/6 SHA-256 脱敏证据截图（含 `lsflow.net` 线上公开页）及 `rehearsal-evidence.json` 4 项强制复验策略，并通过 `verify_rehearsal_bundle.py` 与 Web Studio 证据墙/灯箱验证；仅余真机教室 WPS/豆包全屏投屏录屏待现场补录。 |
| **#12–#15** `v0.3 可用性四切片` | **P0/P1** / **代码与回归就绪** | UI 修复与质量/Marp 可视化（#12）、项目 CRUD + 实时讲速（#13）、演练日志 + 来源叠层（#14）、`doctor` + `start_studio.sh`（#15）及 E2E 并发与变体徽标修复均已合入 `v0.4.0`。 |
