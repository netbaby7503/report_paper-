# 讲座报告书写助手 · Report Paper Studio (`v0.3.0`)

面向历史教研、学术讲座与赛课实战的**多角色写作产品经理编排引擎、溯源品控与离线演讲工作台**。

- **零第三方运行时依赖**：纯 Python 3.10+ 标准库后端（CLI + REST API）+ 原生 HTML/CSS/JS 前端工作室。
- **确定性品控优先**：150 分钟分段预算可重复核算、`sources.yaml` 证明边界校验、**100 分 5 维度确定性质量评分 + 4 项不可抵消硬红线（Hard Blockers）**。
- **全生命周期写作闭环（v0.3）**：支持项目原地编辑与实时讲速/口播时长估算、无损来源核验叠层、持久化现场演练实测日志、一键 **Marp 离线演讲包**导出，以及开箱自检命令 `report_paper doctor` 与一键启动脚本 `./scripts/start_studio.sh`。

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
│   ├── roles_registry.py           # 角色/manifest 与 14 份成稿动态发现（100% 唯一区分徽标）
│   ├── audit_engine.py             # 预算、sources.yaml（合并无损核验叠层）与现场演练审计引擎
│   ├── quality_scorer.py           # 100 分确定性质量评分 + 4 项硬红线阻断器
│   ├── pipeline.py                 # 6 阶段蓝图生成 + 完整项目 CRUD（读取/修订/删除/单项目导出）
│   ├── storage.py                  # 原子写入持久化（演练日志、来源核验叠层）与实时讲速估算
│   ├── exporter.py                 # Marp 兼容离线演讲与提词交付包导出器
│   ├── doctor.py                   # 7 项开箱自检诊断引擎（runtime/roles/budget/sources/web/fs/socket）
│   ├── server.py                   # 高并发本地 HTTP REST API（request_queue_size=128）与静态托管
│   └── cli.py                      # 统一 CLI（serve / audit / generate / export / doctor）
├── web/                            # 离线优先 6 视图 Web Studio（含全屏提词器与原地编辑器）
├── tools/                          # 独立 CLI 校验工具（audit_lecture_budget.py / check_sources.py）
├── outputs/ai-history-lecture/     # 首个 150 分钟完整讲座交付集与离线导出样本
├── projects/                       # 持久化项目小样（JSON + blueprint.md）、演练日志与来源核验叠层
├── tests/                          # 44 项单元、并发压测与实时 HTTP API 集成测试
├── sources.yaml                    # 结构化来源与证明边界台账（JSON 兼容 YAML 1.2，只读不破坏）
└── docs/
    ├── architecture/               # v0.3 路线图、标杆研究、进度审计与 Issue #7 代码审计基线
    └── eval/                       # v0.2 / v0.3 真实浏览器（ego-lite + cua-driver）端到端验收报告
```

---

## v0.3.0 核心工作台能力一览

1. **开箱自检与一键启动**：
   - `PYTHONPATH=src python3 -m report_paper doctor` 执行 7 项环境与资产自检（Python ≥ 3.10、五角色与 `manifest.json`、150 分钟预算、`sources.yaml` 结构、`web/` 静态资源、`projects/` 可写探针、本地回环端口检查），支持 `--json` 机器可读输出。
   - `./scripts/start_studio.sh [port]` 自动定位仓库根目录、先跑 `doctor` 预检、端口被占时在 `8765–8780` 自动顺延空闲端口并启动服务。
2. **总览质量评分卡与 4 项不可抵消硬红线**：
   - 在总览视图实时渲染 `GET /api/audit/quality` 的 **100 分 5 维度评分条** 与 **4 项硬红线（Hard Blockers）** 状态；任一硬红线不通过将强制标记 `BLOCKED`，绝不以高总分掩盖结构缺陷。
3. **成稿全量区分徽标与一键 Marp 导出**：
   - `outputs/` 下全部 14 份成稿/变体（含标准版、重庆赛课版、Marp 导出、审计报告、演示与现场、`AGY · 标准版` / `AGY · 重庆赛课版` / `AGY · 重庆配套` 与 Codex 变体）均具备 100% 唯一的 `(title, display_badge)` 标签，支持一键下载 Marp 离线演讲包（含 `<!-- speaker notes -->`）。
4. **完整项目 CRUD 编辑器与实时口播时长估算**：
   - 在「写作与小样工作室」完成 **生成 → 原地编辑标题/受众/立意/开场口语稿/完整蓝图 → 实时讲速估算（`POST /api/tools/estimate-time`，自动剥离舞台提示并返回 `ON_TARGET` / `UNDER` / `OVER`）→ 保存更新（同步更新 `.json` 与 `blueprint.md`）→ 导出 Markdown 或 Marp → 两步内联确认删除（零原生 `alert`/`confirm`）** 全闭环。
5. **无损来源核验叠层（桥接 Issue #9）**：
   - 在「来源溯源审计」视图对任意来源记录展开内联核验表单，保存状态（`verified` / `needs_verification` / `restricted`）、核验定位与备注至 `projects/source_verifications.json`，**绝不改写原始 `sources.yaml`**，刷新后完整保留。
6. **持久化现场演练实测日志（桥接 Issue #11）**：
   - 在「现场演练与降级」视图提交三类现场演示（`lsflow.net` / `WPS 网页课件加载项` / `豆包放映窗口`）的真机环境、结果（`PASS` / `FAIL` / `FALLBACK_TESTED`）与断网降级验证记录，原子追加至 `projects/rehearsal_logs.json`（与写作项目严格隔离）。

---

## 五大写作角色与 Stage 6 终审闸门

由 [roles/manifest.json](roles/manifest.json) 统一编排：

| 阶段 | 角色 ID | 角色名称 | 核心职责与门禁 |
|---:|---|---|---|
| 1 | `intent-auditor` | **意图审计师** | 分离【明确】【推断】【待确认】，核心立意或受众分叉时阻塞等待主理人裁定 |
| 2 | `corpus-curator` | **本体知识库搜集整理师** | 坚持先内后外检索，准确归属 `netbaby7503` 第一人称原声，维护 `sources.yaml` |
| 3 | `talk-lecture-architect` | **演讲与讲座架构师** | 构建逐段论证链、认知变化与精确分钟预算（总和零误差、无空档重叠） |
| 4 | `story-evidence-curator` | **故事与素材搜集大师** | 绑定每条主张的证据边界（能证明 / 不能证明）与现场演示离线降级预案 |
| 5 | `text-master` | **文本大师** | 打磨可朗读、有锚点句的讲台口语稿（默认 220 字/分估算），禁止编造引文或焦虑话术 |
| 6 | `writing-pm` | **写作产品经理终审闸门** | 运行 4 项不可抵消硬红线 + 100 分质量量规，导出 Marp 离线包并保持下游论文/课题模块隔离 |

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
# 7 项开箱自检（支持 --json 输出）
PYTHONPATH=src python3 -m report_paper doctor
PYTHONPATH=src python3 -m report_paper doctor --json

# 启动本地 REST API 与 6 视图 Web Studio
PYTHONPATH=src python3 -m report_paper serve --host 127.0.0.1 --port 8765
```

打开浏览器访问 `http://127.0.0.1:8765` 即可使用 6 大工作室视图（总览与流水线、五角色技能库、成稿阅读与预算、来源溯源审计、现场演练与降级、写作与小样工作室）以及全屏演讲提词器。

### 2. 运行综合审计（预算 + 来源 + 演练 + 100 分质量评分）

```bash
PYTHONPATH=src python3 -m report_paper audit --format summary
# 或输出完整 JSON
PYTHONPATH=src python3 -m report_paper audit --format json
```

### 3. 生成新的讲座蓝图成品小样

```bash
PYTHONPATH=src python3 -m report_paper generate \
  --title "AI 重构中学历史课堂：从备课到赛课实战" \
  --audience "中学历史骨干教师与教研员" \
  --duration 90 \
  --tone "讲台口语+学术思辨"
```

生成的蓝图会自动持久化至 `projects/<slug>.json` 与 `projects/<slug>/blueprint.md`，并可在 Web Studio「写作与小样工作室」中直接打开编辑、实时估算讲速、导出 Marp 或删除。

### 4. 导出离线 Marp 演讲与提词交付包

```bash
PYTHONPATH=src python3 -m report_paper export \
  --manuscript outputs/ai-history-lecture/讲座成稿.md \
  --out outputs/ai-history-lecture/exports/marp-presenter-sample.md
```

---

## 本地 REST API 速览

### 核心查询与品控审计
- `GET /api/health` — 服务状态、版本号（`0.3.0`）与当前 Git SHA
- `GET /api/overview` — 工作室汇总指标、Open Issues 进度与 6 阶段流水线
- `GET /api/roles` — 角色规范、资产清单与 `roles/manifest.json` 阶段契约
- `GET /api/manuscripts` / `GET /api/manuscripts/<id>` — `outputs/` 成稿列表（含唯一 `display_badge`）与全文目录
- `GET /api/audit/budget` — 分段时长预算核算
- `GET /api/audit/sources` — `sources.yaml` 溯源台账、证明边界与合并后的无损核验叠层
- `GET /api/audit/quality` — 100 分确定性质量评分与 4 项不可抵消硬红线
- `POST /api/audit/run` — 实时全量品控审计（含 `quality_score` 汇总）
- `GET /api/export/bundle` — 离线 Marp 演讲交付包（支持 `?manuscript=<id>&format=json|markdown`）

### v0.3 写作工作流与持久化接口
- `GET /api/projects` / `POST /api/projects/generate` — 成品小样历史列表与 6 阶段蓝图生成
- `GET /api/projects/<id>` / `PUT /api/projects/<id>` / `DELETE /api/projects/<id>` — 单项目读取、原地修订（同步写盘 `.json` + `blueprint.md`）与安全删除
- `GET /api/projects/<id>/export?format=markdown|marp` — 单项目 Markdown 蓝图或 Marp 幻灯片附件导出
- `POST /api/tools/estimate-time` — 实时口播字数、预计时长、偏差分钟与节奏状态（`ON_TARGET` / `UNDER` / `OVER`）估算
- `GET /api/rehearsal` / `GET /api/rehearsal/logs` / `POST /api/rehearsal/logs` — 三类演示预案与真机演练实测日志持久化（`projects/rehearsal_logs.json`）
- `GET /api/audit/sources/notes` / `POST /api/audit/sources/note` — 无损来源核验叠层读写（`projects/source_verifications.json`）

---

## 测试与核验命令

```bash
# 1. 全量单元测试、并发突发压测与实时 HTTP API 集成测试（44 项）
PYTHONPATH=src python3 -B -m unittest discover -s tests -v

# 2. 开箱 7 项自检诊断
PYTHONPATH=src python3 -m report_paper doctor

# 3. 独立工具核验（150 分钟预算 & sources.yaml）
python3 -B tools/audit_lecture_budget.py
python3 -B tools/check_sources.py

# 4. 前端 JS 与启动脚本语法校验
node --check web/app.js
bash -n scripts/start_studio.sh
```

---

## 路线图、审计与实测报告

- **v0.3 Issue 路线图与可用性映射**：[docs/architecture/v03-issue-roadmap.md](docs/architecture/v03-issue-roadmap.md)
- **v0.3 端到端实测验收报告（`ego-lite` + `cua-driver`）**：[docs/eval/cua-test-report-v03.md](docs/eval/cua-test-report-v03.md)
- **代码级审计基线与 MIT 公理设计映射（Issue #7）**：[docs/architecture/code-audit-baseline.md](docs/architecture/code-audit-baseline.md)
- **多 Worktree 进度审计与标杆研究**：[docs/architecture/progress-audit.md](docs/architecture/progress-audit.md)、[docs/architecture/github-benchmark.md](docs/architecture/github-benchmark.md)

| Issue | 优先级 / 状态 | 当前进展与说明 |
|---|---|---|
| **#1** `我的写作产品经理` | 总体愿景 / **进行中** | 已交付 v0.3.0 全链路本地工作台（5 角色编排、完整项目 CRUD + 讲速估算、持久化演练日志与来源核验叠层、质量硬红线、Marp 导出、doctor 自检）。 |
| **#7** `[P0] 补齐代码级审计的目标仓库、PR 与基线` | **P0** / **本库基线已更新至 v0.3.0** | 本仓库应用源码已完成 CN→FR→DP 映射、模块边界与高并发修复审计，见 [code-audit-baseline.md](docs/architecture/code-audit-baseline.md)；3 个外部产品仓仍待维护者固定干净 release/PR。 |
| **#9** `[P1] 建立可复核的来源清单并校验关键主张` | **P1** / **持续核验（已接入无损叠层）** | `sources.yaml`（13 条记录）结构校验 **0 errors**；工作台新增无损核验备注叠层支持逐条沉淀链接与页码定位。 |
| **#11** `[P1] 为三类现场演示补齐版本化演练与降级证据` | **P1** / **待真机实测（已接入持久化日志）** | 三类演示预案已接入工作台与 Marp 导出包，新增服务端持久化演练日志流便于沉淀真机实测记录。 |
| **#12–#15** `v0.3 可用性四切片` | **P0/P1** / **代码与回归就绪** | UI 修复与质量/Marp 可视化（#12）、项目 CRUD + 实时讲速（#13）、演练日志 + 来源叠层（#14）、`doctor` + `start_studio.sh`（#15）及 E2E 发现的并发队列与变体徽标修复均已落地。 |
