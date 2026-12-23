# 讲座报告书写助手 · Report Paper Studio (`v1.0.1`)

面向历史教研、学术讲座与赛课实战的**多角色写作产品经理编排引擎、溯源品控与离线演讲工作台**（**21/21 GitHub Issues 全部 CLOSED**）。

- **零第三方运行时依赖 & MIT 公理一零回环架构（v1.0.1）**：纯 Python 3.10+ 标准库后端（**20 个核心模块，AST 全作用域扫描 `0 cycles` 严格无环 DAG**，由 `tests/test_architecture_axioms.py` 永久守卫）+ 零构建原生 HTML/CSS/JS 模块化前端工作台（`web/app.js` + `web/modules/v10-workbench.js`）。
- **确定性品控优先**：150 分钟分段预算可重复核算、`sources.yaml` 双向溯源与证明边界校验（**13/13 来源 100% 已核验、`check_sources.py --strict` 退出码 `0`、49 处双向 `<!-- source_id: ... -->` 锚点、0 errors、0 dangling、0 `/Users/` 泄露**）、**100 分 5 维度确定性质量评分（`99.0/100`，等级 A）+ 4 项不可抵消硬红线（Hard Blockers）+ `run_full_audit() == PASS`**。
- **v1.0.1 Issue #11 闭环与三案例真机+降级双核验（21/21 Issues CLOSED）**：
  - **三案例真机宿主 + 离线降级双核验（#11 CLOSED）**：完成 `macOS 27.2.1` 宿主机实测与离线降级双闭环——Case 1 `lsflow.net`（`https://lsflow.net/api/health` HTTP 200 + `50/50` vitest 步进闸门全绿）、Case 2 `WPS 互动网页加载项`（`wpsoffice.app 12.1.30324` + `127.0.0.1:17532/api/ping` HTTP 200 + `204/204` Plug-ins 同步单测全绿 + 实测翻页截图 `case2-wps-live-steps-demo.png`）、Case 3 `豆包放映窗口`（`SlideTalk.app 2.0.20` + `mac-watcher` + TCC 辅助功能/录屏全开 + **arm64 原生 Swift 守护测试 `21/21 PASS`** + `94/94` 核心 Node 逻辑全绿）；同步固化 **7/7 SHA-256 脱敏截图**、**3/3 `live_hardware` 真机持久化演练日志**（`projects/rehearsal_logs.json`）与 `build_rehearsal_certificate().issue_11_sign_off_ready == true`；
  - **Role 4 故事与实证素材库（#19）**：`story_bank.py` 与 `/api/stories` CRUD 接口，内置 4 张经典教研与史料素材卡，支持自定义新建/检索/删除、关联 `sources.yaml` 证明边界并一键插入写作草稿；
  - **Role 5 文本大师双语体实时体检器（#20）**：`text_master_linter.py`、`report_paper lint` CLI 与 `POST /api/tools/lint-text`，支持讲台口语（`lecture_spoken`）与学术论文（`academic_paper`）双语体 AI 腔扫描、长句呼吸感检测与结构化改写建议，直连「成稿阅读」与「写作工作室」；
  - **平台全量验收总控（`verify-all`）、三案例演练跑批与全局 `⌘K` 命令面板（#21）**：`verify_all.py`（`report_paper verify-all` & `GET /api/verify-all`，8/8 闸门全绿）、`tools/run_rehearsal_drill.py`（三案例 4/4 自动化演练跑批）及原生 `⌘K / Ctrl+K` 全局命令面板；
  - **U 盘离线全量打包、自动尾注打印讲义、双版本差异对比与演练验收单（v0.6.0 继承强化）**：纯标准库 `zipfile` 打包全量讲稿/Marp/离线放映器/打印讲义/验收单/`offline-fallback/`、多版本 `difflib` 对比及演练日志 v2 分级留痕；
  - 全量自动化回归测试跃升至 **165/165 PASS**（20 模块 · 0 AST Cycles · `doctor 8/8 PASS` · `verify-all 8/8 PASS` · `run_full_audit() == PASS` · Quality `99.0/100` Grade A）。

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
├── src/report_paper/               # 核心引擎（零第三方依赖 · 20 模块 AST 零循环依赖 DAG）
│   ├── text_utils.py               # 纯叶子模块：中英文可读字符计数（消除 C-1 循环依赖）
│   ├── scoring_rules.py            # 纯叶子模块：100 分 5 维度量规与 4 项不可抵消硬红线（消除 C-2 循环依赖）
│   ├── manuscript_diff.py          # 纯叶子模块：stdlib difflib 多版本讲稿相似度、字数/时长差值与着色 Hunks 对比
│   ├── text_master_linter.py       # 纯叶子模块：Role 5 文本大师双语体（讲台口语/学术论文）实时体检引擎（v1.0.0）
│   ├── story_bank.py               # Role 4 故事与实证素材库（4 张内置卡 + 自定义 CRUD + 来源溯源联动，v1.0.0）
│   ├── rehearsal_service.py        # 独立演练服务：离线包巡检、实时漂移检测与 Markdown/JSON 演练验收单生成（C-3 拆分）
│   ├── roles_registry.py           # 角色/manifest 与 14+ 份成稿动态发现（100% 唯一区分徽标）
│   ├── audit_engine.py             # 预算、sources.yaml（13/13 已核 + 双向引用校验 + 无损叠层）与多仓基线审计（1,553 行）
│   ├── quality_scorer.py           # 确定性质量评分门面（99.0/100，等级 A）
│   ├── pipeline.py                 # 6 阶段蓝图生成、项目 CRUD 与 6 阶段人工审校放行闸门
│   ├── corpus_search.py            # 「先内后外」内部语料优先检索（成稿/角色/来源/项目，支持片段高亮）
│   ├── pm_report.py                # 写作产品经理四段式汇报引擎（What / Gut / So What / Now What）
│   ├── storage.py                  # 原子写入持久化（演练日志 v2、故事卡、来源核验叠层）与实时讲速估算
│   ├── exporter.py                 # Marp、单文件离线 HTML 放映器、STORM 自动尾注打印讲义与 U 盘全量 ZIP 交付包导出器
│   ├── doctor.py                   # 8 项开箱自检诊断引擎（含 offline_fallback_bundle 检查）
│   ├── verify_all.py               # 平台 8 闸门全量验收总控聚合器（v1.0.0）
│   ├── server.py                   # 高并发本地 HTTP REST API（request_queue_size=128）与 /fallback/ 托管
│   └── cli.py                      # 统一 CLI（serve / audit / generate / export / lint / verify-all / doctor / pm-report）
├── web/                            # 离线优先 Web Studio（含 web/modules/v10-workbench.js：故事库、双语体体检与 ⌘K 命令面板）
├── tools/                          # 独立 CLI 核验工具集
│   ├── audit_lecture_budget.py     # 150 分钟分段预算核算器
│   ├── check_sources.py            # sources.yaml 结构与双向溯源校验器（支持 --strict；13/13 已核，49 处锚点，0 errors）
│   ├── audit_code_baseline.py      # 主仓库 + 3 个外部关联仓代码基线与工作树状态审计器（Issue #7）
│   ├── verify_rehearsal_bundle.py  # 零 CDN 离线备用演示包、7/7 SHA-256 截图、flow-cards 与 --check-drift 环境漂移巡检器（Issue #11）
│   └── run_rehearsal_drill.py      # 三案例只读自动化演练计时跑批脚本（4/4 自动化指标，服务 Issue #11，v1.0.1）
├── outputs/ai-history-lecture/     # 首个 150 分钟完整讲座交付集、离线导出样本（放映器/打印讲义）、演练证据与离线备用包
│   ├── exports/presenter-offline-sample.html  # 单文件零 CDN 离线演讲放映器样本
│   ├── exports/handout-print-sample.html      # STORM 自动尾注 A4 打印版讲义样本
│   ├── rehearsal-evidence.json     # 机器可读演练环境快照、3 套案例真机+降级双核验状态与 4 项强制复验触发策略
│   └── offline-fallback/           # 3 套零 CDN 可交互离线演示页 + 可打印 flow-cards.html + 7 张 SHA-256 脱敏证据截图（/fallback/*）
├── projects/                       # 持久化项目小样（JSON + blueprint.md）、3/3 真机演练日志、故事卡与来源核验叠层
├── tests/                          # 165 项单元测试（含 20 模块 AST 零循环依赖守卫、Issue #11 闭环、v1.0 故事库/体检器/总检/演练跑批与前端契约）
├── sources.yaml                    # 结构化来源与证明边界台账（13 条记录：13/13 已核验，49 处双向锚点，0 errors）
└── docs/
    ├── architecture/               # 路线图（v0.3/v0.6/v1.0）、标杆研究、进度审计、多仓基线清单与 MIT 代码审计报告（含 v0.5/v0.6/v1.0 记录）
    └── eval/                       # 真实浏览器（ego-lite + cua-driver）端到端验收报告（v0.3 / v0.4.x / v0.5.0 / v0.6.0 / v1.0.0）
```

---

## v1.0.1 全角色闭环与 21/21 Issues 全绿核心能力一览

1. **Role 4 故事与实证素材库（#19）**：
   - 新增 `src/report_paper/story_bank.py` 与 `/api/stories`（`GET`/`POST`/`DELETE`）完整 CRUD 闭环，内置 4 张高复用史料与教学案例卡，支持按场景/来源检索、核验关联 `sources.yaml` 证明边界并一键插入写作工作室草稿。
2. **Role 5 文本大师双语体实时体检器（#20）**：
   - 新增纯叶子模块 `src/report_paper/text_master_linter.py`、`PYTHONPATH=src python3 -m report_paper lint` CLI 与 `POST /api/tools/lint-text`，同时支持 `lecture_spoken`（讲台口语）与 `academic_paper`（学术论文）双语体体检，实时输出评分、AI 腔命中、超长句呼吸感告警与可执行改写建议。
3. **平台全量验收总控（`verify-all`）、三案例演练跑批与全局 `⌘K` 命令面板（#21）**：
   - `PYTHONPATH=src python3 -m report_paper verify-all` 与 `GET /api/verify-all` 一键聚合 `doctor`、五角色、预算、来源、代码基线、演练、质量 Rubric 与故事库 8 大闸门（**`8/8 PASS`**）；
   - `python3 -B tools/run_rehearsal_drill.py --json` 自动化执行三案例只读计时演练跑批（`4/4` 自动化指标全过）；
   - Web Studio 全局支持 `⌘K / Ctrl+K` 命令面板（快速跳转 7 大视图、运行品控审计、执行 `verify-all` 总检与一键打包 ZIP）。
4. **一键 U 盘离线全量交付包（ZIP）& STORM 自动尾注打印讲义（#16）**：
   - `report_paper export --format zip` 与 `GET /api/export/zip` 纯标准库打包全量成稿、Marp 提词、离线 HTML 放映器、打印讲义、演练验收单、审计 JSON 与全套 `offline-fallback/` 素材，确保插上 U 盘即可在断网教室零风险开讲；
   - `report_paper export --format handout` 与 `GET /api/export/handout-html` 生成零 CDN、A4 `@media print` 友好打印讲义（样本：[handout-print-sample.html](outputs/ai-history-lecture/exports/handout-print-sample.html)），含目录、时长徽标及自动编译的 `sources.yaml` 编号尾注。
2. **多版本讲稿结构与字数差异对比器（#17）**：
   - 独立叶子模块 `src/report_paper/manuscript_diff.py` 与 `GET /api/manuscripts/compare?left=<id>&right=<id>` 计算相似度百分比、字数/可读字符/时长 Delta、增删行统计与结构化 Diff Hunks，并在 Web Studio「成稿浏览 → 双版本对比」面板支持标准版 vs 重庆赛课版及任意变体互换对比。
3. **演练日志 v2 分级留痕、验收单导出与 `audit_engine` 瘦身（#18 / C-3）**：
   - 抽离独立 `src/report_paper/rehearsal_service.py`（`audit_engine.py` 由 `2,193` 行缩减至 `1,553` 行），保持 **`17` 模块 · `0` AST Cycles** 严格无环 DAG；
   - `POST /api/rehearsal/logs` 支持 `rehearsal_mode`（`live_hardware` / `offline_fallback`）与 `artifact_path`，新增 `DELETE /api/rehearsal/logs/<id>` 原子删除及 `GET /api/rehearsal/certificate?format=markdown|json` 一键导出演练验收单，诚实区分真机实测与离线降级。
4. **MIT 公理一零回环架构门禁（`20` 模块 · `0` AST Cycles）**：
   - 抽离纯叶子模块 `text_utils.py`、`scoring_rules.py`、`manuscript_diff.py`、`text_master_linter.py` 与独立服务 `rehearsal_service.py`、`story_bank.py`、`verify_all.py`，关闭 `C-1`/`C-2`/`C-3`，由 [tests/test_architecture_axioms.py](tests/test_architecture_axioms.py) 执行全作用域 AST 环路检测永久防回退。
5. **零 CDN 单文件离线 HTML 演讲放映器（`export --format html` & `/api/export/presenter-html`）**：
   - 一键将任意讲座成稿导出为可双击离线运行的单文件 HTML 放映器（样本：[presenter-offline-sample.html](outputs/ai-history-lecture/exports/presenter-offline-sample.html)），内建双层计时器、讲者提词备注、键盘翻页（`ArrowLeft`/`ArrowRight`/`Space`）、13/13 溯源页与离线降级速查页，严格 XSS 转义且经 HTMLParser 验证 `0` 外部 CDN 泄露。
6. **Slidev 级双层计时全屏提词器 & `rehearsal_timing.json` 节奏复盘导出**：
   - Web Studio「成稿浏览 → 全屏演讲提词器」支持**全局计时 + 当前分段倒计时 + 实时节奏漂移徽标（领先/同步/超时）**，支持逐段推进并一键导出结构化 `rehearsal_timing.json` 演练复盘记录。
7. **可打印离线故障切换速查卡（`flow-cards.html`）+ 实时环境漂移监控（`--check-drift`）**：
   - 新增 `/fallback/flow-cards.html`（4 张 A4 可打印操作员应急降级速查卡：`lsflow.net` / WPS 网页加载项 / 豆包放映窗 / 现场急救总则）；
   - `python3 -B tools/verify_rehearsal_bundle.py --check-drift` 实时比对宿主机 macOS / TCC 权限 / 证据基线漂移（**`CLEAN`，5/5 检查通过**），并在 `/api/rehearsal` 与 Web Studio「演练与降级预案」渲染实时 `rehearsal-drift-badge`。
8. **6 阶段审校放行闸门（Editorial Stage Review Gate）**：
   - 在「写作与小样工作室」与 `POST /api/projects/<id>/stage-review` 支持按 6 个角色阶段逐级记录审校裁定（`approved` / `needs_revision` / `pending`）、审校人与放行意见，持久化写入项目状态并驱动阶段放行进度。
2. **「先内后外」内部语料检索（Internal-First Corpus Search）**：
   - `GET /api/corpus/search?q=<关键词>` 优先检索本地知识库与成稿资产（`outputs/`、`roles/`、`sources.yaml`、`projects/`），返回带分类标签、匹配计数与上下文摘录的结构化证据，践行 `corpus-curator` 角色约束。
3. **写作产品经理四段式高管汇报（`What / Gut / So What / Now What`）**：
   - `GET /api/pm/report` 与 CLI 命令 `PYTHONPATH=src python3 -m report_paper pm-report`（支持 `--json`），自动聚合质量评分（`A / 99.0`）、预算、13/13 双向来源溯源、多仓代码基线、3/3 真机+离线演示双核验与 7/7 演练截图就绪度，零 P0/P1 阻断项，生成面向主理人的决策汇报。
4. **多仓库代码级审计基线与 MIT 公理源码审计（Issue #7 已完成 · 4/4 READY）**：
   - [docs/architecture/audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json) 锁定主仓库 `report_paper-` 及 3 个外部关联仓（`lesson-plan-web` `09c6c40`、`Plug-ins` `v0.3.28` `0723982`、`doubao_plug-ins` `v2.0.20` `41bd9b0`）的不可变 GitHub 基线 SHA、Compare/PR 链接、CN-FR-DP 映射与可复现校验命令。
   - [docs/architecture/mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md) 落地基于真实源码与 AST 验证的 MIT 公理设计代码级审计，并明确隔离文档审计（`outputs/ai-history-lecture/MIT公理设计审计报告.md`）与代码合并放行边界。
   - `python3 -B tools/audit_code_baseline.py --json` 与 `GET /api/audit/baseline` 实时校验 **4/4 Issue #7 验收标准（`issue_7_ready: true`）**，并在 Web Studio 总览展示可追踪的多仓代码基线验收卡片。
5. **13/13 双向来源溯源核验闭环（Issue #9 已完成 · 4/4 READY）**：
   - `sources.yaml` 全部 **13/13** 条活跃来源完成核验（`3 primary_web` + `2 bibliographic` 含吴永《庚子西狩丛谈》中华书局 ISBN `978-7-101-06078-2` 文献核正 + `3 repo_snapshot` + `4 private_hash` + `1 verified_author_framing` 编辑去归因口径；已被替代的 `tana-personal-notes` 已规范退场），每条来源均显式声明结构化 `can_prove` / `cannot_prove` 证明边界。
   - 在 5 份核心讲座/审计文稿中植入 **49 处** 双向 `<!-- source_id: ... -->` 锚点，并通过 `python3 -B tools/check_sources.py --strict --json` 严格模式验证（退出码 `0`、`issue_9_ready: true`、`4/4` 验收项全过、`0` 悬空引用、`0` `/Users/` 路径泄露），同时在 Web Studio「来源核验台账」展示双向溯源完整性栏与 4 项验收芯片。
6. **3 套零 CDN 离线备用演示包 + 7/7 脱敏截图证据墙 + 3/3 真机宿主双核验（Issue #11 已完成 · CLOSED）**：
   - `outputs/ai-history-lecture/offline-fallback/` 由内置服务挂载至 `/fallback/`：
     - 总览入口：`/fallback/index.html`
     - 备课工作流：`lsflow.net` 离线交互演示页（`/fallback/lsflow-fallback.html`）
     - 课件加载项：WPS 网页课件加载项离线演示页（`/fallback/wps-addon-fallback.html`）
     - 对话放映窗：豆包历史语境窗口离线演示页（`/fallback/doubao-window-fallback.html`）
     - 脱敏演练截图：`/fallback/screenshots/*.png`（**7/7 SHA-256 校验通过**，覆盖 `https://lsflow.net` 线上公开入口、WPS 实测步进课件 `case2-wps-live-steps-demo.png` 及三套离线降级关键状态）
   - [outputs/ai-history-lecture/rehearsal-evidence.json](outputs/ai-history-lecture/rehearsal-evidence.json) 与 [projects/rehearsal_logs.json](projects/rehearsal_logs.json) 固化宿主机环境快照（`macOS 27.2.1`）、3/3 `live_hardware` 真机演练日志（`50/50` vitest + `204/204` Plug-ins 同步测试 + `21/21` arm64 Swift 守护测试）与 **4 项强制复验触发策略**（30 天复验周期），通过 `python3 -B tools/verify_rehearsal_bundle.py --check-drift` 自动验证并在 Web Studio「演练与降级预案」视图中呈现复验横幅、演练日志与 7/7 截图证据墙灯箱。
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

### 5. 导出离线 Marp、单文件 HTML 放映器、打印版讲义或 U 盘全量 ZIP 包

```bash
# 导出 Marp Markdown 演讲与提词交付包
PYTHONPATH=src python3 -m report_paper export \
  --manuscript outputs/ai-history-lecture/讲座成稿.md \
  --out outputs/ai-history-lecture/exports/marp-presenter-sample.md

# 导出单文件零 CDN 离线 HTML 演讲放映器（内置双层计时器与讲者备注）
PYTHONPATH=src python3 -m report_paper export \
  --format html \
  --out outputs/ai-history-lecture/exports/presenter-offline-sample.html

# 导出 STORM 自动尾注 A4 打印版讲义 HTML（零 CDN）
PYTHONPATH=src python3 -m report_paper export \
  --format handout \
  --out outputs/ai-history-lecture/exports/handout-print-sample.html

# 一键打包 U 盘离线全量交付包（ZIP，含全量成稿/放映器/打印讲义/验收单/offline-fallback）
PYTHONPATH=src python3 -m report_paper export \
  --format zip \
  --out /tmp/report-paper-delivery-bundle.zip
```

### 6. 平台全量验收总控（`verify-all`）与文本大师双语体体检（`lint`）

```bash
# 8 大闸门全量平台验收总检（支持 --json）
PYTHONPATH=src python3 -m report_paper verify-all
PYTHONPATH=src python3 -m report_paper verify-all --json

# 文本大师双语体实时体检（mode: lecture_spoken | academic_paper）
PYTHONPATH=src python3 -m report_paper lint \
  --file outputs/ai-history-lecture/讲座成稿.md \
  --mode lecture_spoken --json
```

---

## 本地 REST API 与离线演示路由速览

### 核心查询、品控与 PM 汇报
- `GET /api/health` — 服务状态、版本号（`1.0.1`）与当前 Git SHA
- `GET /api/verify-all` — 平台 8 闸门全量验收总控（`doctor` / 五角色 / 预算 / 来源 / 代码基线 / 演练 / 质量 / 故事库，v1.0.0）
- `GET /api/stories` / `POST /api/stories` / `DELETE /api/stories/<id>` — Role 4 故事与实证素材库检索、新建与删除（v1.0.0）
- `POST /api/tools/lint-text` — Role 5 文本大师双语体实时体检（`lecture_spoken` / `academic_paper`，v1.0.0）
- `GET /api/overview` — 工作室汇总指标、Open Issues 进度与 6 阶段流水线
- `GET /api/pm/report` — 写作产品经理四段式汇报（`What / Gut / So What / Now What`）
- `GET /api/corpus/search?q=<keyword>` — 「先内后外」内部语料优先检索（支持 `scope` / `limit` 参数）
- `GET /api/roles` — 角色规范、资产清单与 `roles/manifest.json` 阶段契约
- `GET /api/manuscripts` / `GET /api/manuscripts/<id>` — `outputs/` 成稿列表（含唯一 `display_badge`）与全文目录
- `GET /api/manuscripts/compare?left=<id>&right=<id>` — 多版本讲稿相似度、字数/时长 Delta 与着色 Diff Hunks 对比（v0.6.0）
- `GET /api/audit/budget` — 分段时长预算核算
- `GET /api/audit/sources` — `sources.yaml` 双向溯源台账（13/13 已核、49 处锚点、4/4 Issue #9 验收项）、证明边界与合并后的无损核验叠层
- `GET /api/audit/quality` — 100 分确定性质量评分（`A` / `99.0`）与 4 项不可抵消硬红线
- `GET /api/audit/baseline` — 主仓库与外部 3 仓不可变基线清单、Issue #7 4/4 验收标准实时审计
- `POST /api/audit/run` — 实时全量品控审计（含 `quality_score` 汇总）
- `GET /api/export/bundle` — 离线 Marp 演讲交付包（支持 `?manuscript=<id>&format=json|markdown`）
- `GET /api/export/presenter-html` — 零 CDN 单文件离线 HTML 演讲放映器导出（支持 `?manuscript=<id>&format=html|json&target_minutes=150`）
- `GET /api/export/handout-html` — 零 CDN 自动尾注 A4 打印版讲义导出（支持 `?manuscript=<id>&format=html|json`）（v0.6.0）
- `GET /api/export/zip` — 一键打包 U 盘离线全量交付包（`application/zip`，含全量成稿、放映器、讲义、验收单与 `offline-fallback/`）（v0.6.0）

### 写作工作流、阶段审校与持久化接口
- `GET /api/projects` / `POST /api/projects/generate` — 成品小样历史列表与 6 阶段蓝图生成
- `GET /api/projects/<id>` / `PUT /api/projects/<id>` / `DELETE /api/projects/<id>` — 单项目读取、原地修订（同步写盘 `.json` + `blueprint.md`）与安全删除
- `POST /api/projects/<id>/stage-review` — 6 阶段审校放行闸门提交与状态持久化
- `GET /api/projects/<id>/export?format=markdown|marp` — 单项目 Markdown 蓝图或 Marp 幻灯片附件导出
- `POST /api/tools/estimate-time` — 实时口播字数、预计时长、偏差分钟与节奏状态（`ON_TARGET` / `UNDER` / `OVER`）估算
- `GET /api/rehearsal` / `GET /api/rehearsal/logs` / `POST /api/rehearsal/logs` / `DELETE /api/rehearsal/logs/<id>` — 三类演示预案、离线包与 `flow-cards.html` 就绪度、实时 `drift_status` / `drift_checks` 漂移巡检及演练日志 v2（支持 `rehearsal_mode: live_hardware|offline_fallback`、`artifact_path` 与单条删除）（v0.6.0）
- `GET /api/rehearsal/certificate?format=markdown|json` — 一键导出演练验收单（诚实区分真机实测与离线降级，服务 Issue #11 签收）（v0.6.0）
- `GET /api/audit/sources/notes` / `POST /api/audit/sources/note` — 无损来源核验叠层读写（`projects/source_verifications.json`）

### 零 CDN 离线备用演示路由
- `GET /fallback/index.html` — 现场三类离线备用演示总览门户
- `GET /fallback/flow-cards.html` — A4 可打印操作员 4 合 1 现场故障切换速查卡
- `GET /fallback/lsflow-fallback.html` — `lsflow.net` 11 步备课工作流交互式离线降级页
- `GET /fallback/wps-addon-fallback.html` — WPS 网页课件加载项交互式离线降级页
- `GET /fallback/doubao-window-fallback.html` — 豆包历史语境窗口交互式离线降级页
- `GET /fallback/screenshots/<file>.png` — 7 张经 SHA-256 校验的脱敏演练与备用状态截图

---

## 测试与核验命令

```bash
# 1. 全量单元测试、20 模块 AST 零循环依赖守卫、Issue #11 闭环、v0.5/v0.6/v1.0 后端与前端契约测试（165 项）
PYTHONPATH=src python3 -B -m unittest discover -s tests -v

# 2. 开箱 8 项自检诊断 & 8 闸门全量验收总控
PYTHONPATH=src python3 -m report_paper doctor
PYTHONPATH=src python3 -m report_paper verify-all

# 3. 独立核验工具（预算 / 来源严格模式 4/4 READY / 多仓基线 4/4 READY / 离线包与实时漂移巡检 / 三案例自动演练跑批）
python3 -B tools/audit_lecture_budget.py
python3 -B tools/check_sources.py --strict --json
python3 -B tools/audit_code_baseline.py --json
python3 -B tools/verify_rehearsal_bundle.py --check-drift
python3 -B tools/run_rehearsal_drill.py --json

# 4. 写作产品经理四段式汇报 & 文本大师双语体体检
PYTHONPATH=src python3 -m report_paper pm-report
PYTHONPATH=src python3 -m report_paper lint --file outputs/ai-history-lecture/讲座成稿.md --mode lecture_spoken

# 5. 前端 JS 与启动脚本语法校验
node --check web/app.js && node --check web/modules/v10-workbench.js
bash -n scripts/start_studio.sh
```

---

## 路线图、审计与实测报告

- **Issue 路线图与版本演进映射**：[docs/architecture/v10-release-roadmap.md](docs/architecture/v10-release-roadmap.md)（v1.0.0）、[docs/architecture/v06-issue-roadmap.md](docs/architecture/v06-issue-roadmap.md)（v0.6.0）、[docs/architecture/v03-issue-roadmap.md](docs/architecture/v03-issue-roadmap.md)（v0.3/v0.4）
- **端到端实测验收报告（`ego-lite` + `cua-driver`）**：[docs/eval/cua-test-report-v10.md](docs/eval/cua-test-report-v10.md)（v1.0.0）、[docs/eval/cua-test-report-v06.md](docs/eval/cua-test-report-v06.md)（v0.6.0）、[docs/eval/cua-test-report-v05.md](docs/eval/cua-test-report-v05.md)（v0.5.0）、[docs/eval/cua-test-report-v04.md](docs/eval/cua-test-report-v04.md)（v0.4.x）、[docs/eval/cua-test-report-v03.md](docs/eval/cua-test-report-v03.md)
- **代码级审计基线清单、说明与 MIT 源码审计（Issue #7 + v0.5/v0.6/v1.0 演进记录）**：[docs/architecture/audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json)、[docs/architecture/mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md)、[docs/architecture/code-audit-baseline.md](docs/architecture/code-audit-baseline.md)
- **多 Worktree 进度审计与标杆研究**：[docs/architecture/progress-audit.md](docs/architecture/progress-audit.md)、[docs/architecture/github-benchmark.md](docs/architecture/github-benchmark.md)

| Issue | 优先级 / 状态 | 当前进展与说明 |
|---|---|---|
| **#1** `我的写作产品经理` | 总体愿景 / **已完成（CLOSED）** | 已演进至 `v1.0.1` 全角色闭环交付：Axiom-1 20 模块零回环 DAG、5 大专职写作角色全员运行时落地、6 阶段审校放行闸门、「先内后外」内部语料检索、四段式 `pm-report`、项目 CRUD + 实时讲速、质量评分（`99.0/100`，Grade A）与硬红线、Marp/放映器/打印讲义/U 盘 ZIP 全量打包、多版本对比、`verify-all` 与 `⌘K` 全局命令面板。 |
| **#7** `[P0] 补齐代码级审计的目标仓库、PR 与基线` | **P0** / **已完成（CLOSED · 4/4 READY + Axiom-1 零回环）** | 落地 [audit-baseline-manifest.json](docs/architecture/audit-baseline-manifest.json)、[mit-code-audit-report.md](docs/architecture/mit-code-audit-report.md)（AST 源码审计 + v0.5/v0.6/v1.0 零回环演进记录）、`tests/test_architecture_axioms.py` 永久架构守卫，以及 `tools/audit_code_baseline.py`（4/4 验收标准 READY）。 |
| **#9** `[P1] 建立可复核的来源清单并校验关键主张` | **P1** / **已完成（CLOSED · 13/13 · 4/4 READY）** | `sources.yaml` 全部 13/13 条活跃来源核验闭环，49 处双向 `<!-- source_id: ... -->` 锚点覆盖 5 份核心文稿，`tools/check_sources.py --strict` 退出码 `0`（`issue_9_ready: true`，0 悬空引用、0 `/Users/` 泄露），并与 Role 4 故事库及打印讲义尾注联动。 |
| **#11** `[P1] 为三类现场演示补齐版本化演练与降级证据` | **P1** / **已完成（CLOSED · 21/21 全绿 · v1.0.1）** | 完成三案例真机宿主（`macOS 27.2.1`）+ 离线降级双核验：`lsflow.net`（HTTP 200 + `50/50` vitest）、WPS 加载项（`127.0.0.1:17532` HTTP 200 + `wpsoffice.app 12.1.30324` + `204/204` 同步测试 + 实测步进截图）、豆包放映窗（`SlideTalk.app 2.0.20` + TCC ON/ON + `21/21` arm64 Swift 守护测试 + `94/94` 核心逻辑）；交付 3/3 零 CDN 离线包、A4 速查卡、**7/7 SHA-256 脱敏截图**、**3/3 `live_hardware` 演练日志**、`--check-drift` (`CLEAN` 5/5) 与 `run_full_audit() == PASS`。 |
| **#12–#15** `v0.3 可用性四切片` | **P0/P1** / **已完成（CLOSED）** | UI 修复与质量/Marp 可视化（#12）、项目 CRUD + 实时讲速（#13）、演练日志 + 来源叠层（#14）、`doctor` + `start_studio.sh`（#15）持续通过 165/165 回归。 |
| **#16–#18** `v0.6 会场生产三切片` | **P1** / **已完成（CLOSED · v0.6.0）** | U 盘离线 ZIP 全量包与自动尾注打印讲义（#16）、多版本讲稿差异对比器（#17）、演练日志 v2 / 验收单导出与 `rehearsal_service.py` 模块化瘦身（#18）。 |
| **#19** `[P1] 落地 Role 4 故事与实证素材库` | **P1** / **已完成（CLOSED · v1.0.0）** | 交付 `story_bank.py`、`/api/stories` CRUD、4 张内置史料/教学素材卡、来源溯源联动及 Web 端一键插入写作草稿。 |
| **#20** `[P1] 落地 Role 5 文本大师双语体实时体检器` | **P1** / **已完成（CLOSED · v1.0.0）** | 交付 `text_master_linter.py`、`report_paper lint` CLI 与 `POST /api/tools/lint-text`，覆盖讲台口语与学术论文双语体 AI 腔、长句呼吸感与改写建议。 |
| **#21** `[P1] 平台全量验收总控 (verify-all)、三案例自动化演练跑批与全局命令面板 (⌘K)` | **P1** / **已完成（CLOSED · v1.0.0）** | 交付 `verify_all.py`（8/8 闸门 PASS）、`tools/run_rehearsal_drill.py`（4/4 自动化演练 PASS）与 `web/modules/v10-workbench.js` 全局 `⌘K` 命令面板。 |
