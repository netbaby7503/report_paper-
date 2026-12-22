# GitHub 标杆开源项目基准研究与架构借鉴报告

> **检索与核验日期**：2026-12-22（UTC / Asia/Shanghai）  
> **仓库基线**：`/Users/zhoujun/development/report_paper-`（`main` SHA `2cb032a86fc8a8233a42ea795b9830fc131ea43c`）  
> **适用范围**：为 `report_paper-`（「讲座报告书写助手」）Wave 2 工程集成（`src/report_paper/` 与 `web/`）提供经过源码级核验的开源标杆参考、架构映射与 P0/P1 落地规格。  
> **溯源声明**：遵循本仓库 [`roles/talk-lecture-architect/provenance.md`](../../roles/talk-lecture-architect/provenance.md) 规范，所有仓库元数据与源码路径均于 2026-12-22 通过 `gh api` 实时核验；记录默认分支最新提交 SHA 与提交日期，并与仓库 `pushed_at` 区分；**星标与活跃度不等于质量，所有方法仅提炼架构模式，不直接复制外部提示词或大段源码**。

---

## 1. 标杆开源仓库核验总表（截至 2026-12-22）

本次覆盖三类与「AI 多角色讲座/报告研究与写作工作台」高度同构的权威开源项目：
1. **基于检索与引用的深度研究与长文生成**（`stanford-oval/storm`、`assafelovic/gpt-researcher`）
2. **声明式多智能体角色/任务与 SOP 状态机编排**（`crewAIInc/crewAI`、`FoundationAgents/MetaGPT`）
3. **演讲者模式、讲稿提示词与多格式静态演示工作台**（`slidevjs/slidev`、`marp-team/marp` 及其核心 CLI 实现 `marp-team/marp-cli`）

| # | 仓库（Owner/Repo） | URL | Stars / Forks | 主语言 | 许可证（SPDX） | Archived | `pushed_at`（UTC） | 默认分支最新 Commit SHA & 提交日期 | 核心架构模式 |
|---|---|---|---:|---|---|---|---|---|---|
| 1 | `stanford-oval/storm` | https://github.com/stanford-oval/storm | 32,080 / 3,036 | Python | `MIT` | `false` | `2025-09-30T18:07:21Z` | `main` · `fb951af7744d` (`2025-09-30T18:07:17Z`) | DSPy 驱动的两阶段预写研究（多视角提问→检索归档→大纲生成→分节写作→统一引用重排与剪枝） |
| 2 | `assafelovic/gpt-researcher` | https://github.com/assafelovic/gpt-researcher | 31,280 / 4,352 | Python | `Apache-2.0` | `false` | `2026-12-19T09:31:54Z` | `main` · `972de01cdb27` (`2026-12-19T09:31:53Z`) | Planner-Executor-Publisher 并行检索 + LangGraph `StateGraph` 多角色有界修订闭环（Human Plan Gate + FactChecker Gate） |
| 3 | `crewAIInc/crewAI` | https://github.com/crewAIInc/crewAI | 62,125 / 9,616 | Python | `MIT` | `false` | `2026-12-22T06:08:35Z` | `main` · `b018de01882d` (`2026-12-22T05:41:50Z`) | 声明式 YAML 角色/任务契约（`agents.yaml`/`tasks.yaml`）+ Pydantic 结构化输出 + Guardrails 重试门禁 + Flow 状态机 |
| 4 | `FoundationAgents/MetaGPT` | https://github.com/FoundationAgents/MetaGPT | 71,837 / 9,176 | Python | `MIT` | `false` | `2026-01-21T10:12:33Z` | `main` · `11cdf466d042` (`2026-01-21T10:12:32Z`) | `Code = SOP(Team)` 标准化流程编排；`Role` 订阅特定 `Action` 产出的强类型 `Message(cause_by, instruct_content)` 驱动流水线 |
| 5 | `slidevjs/slidev` | https://github.com/slidevjs/slidev | 49,901 / 2,340 | TypeScript | `MIT` | `false` | `2026-12-21T04:17:01Z` | `main` · `d6246eaf5087` (`2026-12-21T04:08:38Z`) | Markdown 驱动的 Vue/Vite 演讲工作台；双屏 Presenter View、节拍级 Clicks、Stopwatch/Countdown 计时器与逐页耗时账本 |
| 6 | `marp-team/marp`（实现：`marp-team/marp-cli`） | https://github.com/marp-team/marp （CLI: https://github.com/marp-team/marp-cli ） | 12,853 / 311 （CLI: 3,976 / 208） | TypeScript | `MIT` （CLI: `MIT`） | `false` （CLI: `false`） | `2026-11-07T09:29:51Z` （CLI: `2026-09-08T14:24:15Z`） | `main` · `95263d5a0df5` (`2026-11-07T09:29:46Z`)；CLI `main` · `ffc4128626cb` (`2026-09-08T14:23:33Z`) | 纯文本 Markdown + HTML 注释内嵌讲者备注（`<!-- note -->`）；零后端静态 HTML Presenter View（`iframe` + `postMessage`）与 `--notes`/PDF/PPTX 导出 |

> **许可与合规边界**：上述 6 组项目均为 `MIT` 或 `Apache-2.0` 宽松许可，可自由学习并独立实现等价架构模式；若未来发生实质性代码复用，须严格保留原版权声明与许可文件（`Apache-2.0` 另须保留 `NOTICE` 与修改说明）。

---

## 2. 深度架构模式提炼与 `report_paper-` 映射

当前仓库仅包含文本协议层（`roles/talk-lecture-architect/` 下的 `SKILL.md`、`provenance.md`、`checklists.md`、`module-interfaces.md`、`templates/lecture-blueprint.md` 及完整示例 `examples/ai-history-teaching.md`），尚未具备可执行流水线、机器可检核的溯源门禁以及交互式演练工作台。以下围绕三大核心维度，将标杆仓库经源码核验的机制精确映射到本项目的 5 角色与目标工程目录。

### 2.1 角色清单与流水线状态机（Role Manifest & Pipeline State Machine）

#### 标杆源码核验事实
- **CrewAI（`crewAIInc/crewAI`）**：
  - 通过 `lib/crewai/src/crewai/project/`（`crew_base.py`、`crew_loader.py`、`json_loader.py`）将角色定义（`role`/`goal`/`backstory`）与任务契约（`description`/`expected_output`/`context`）外置为声明式配置。
  - 在 `lib/crewai/src/crewai/task.py` 中，每个 `Task` 支持强类型输出（`output_pydantic`、`output_json`）、人工审批中断（`human_input: bool`）、以及可执行门禁列表（`guardrail` / `guardrails` + `guardrail_max_retries: int = 3`），在进入下一阶段前拦截不合格产物。
  - 在 `lib/crewai/src/crewai/flow/`（`flow.py`、`human_feedback.py`、`persistence/`、`visualization/`）中，将确定性控制流（路由、状态持久化、人工反馈恢复）与非确定性 Agent 推理分离，避免把业务状态机全部塞进提示词。
  - **关键避坑核验**：源码核查 `lib/crewai/src/crewai/tasks/hallucination_guardrail.py` 显示，开源版本中的 `HallucinationGuardrail` 实际标注为 *"a no-op version ... placeholder"*，不可误以为直接依赖即可获得幻觉校验能力；真正可用的是确定性函数型 `guardrail`（Python 校验函数返回 `(bool, feedback)`）与 `output_pydantic`。
- **MetaGPT（`FoundationAgents/MetaGPT`）**：
  - 在 `metagpt/roles/role.py` 中定义了 `Role`、`RoleContext` 及 `RoleReactMode`（`REACT` / `BY_ORDER` / `PLAN_AND_ACT`），角色通过 `_watch(actions)` 声明「只监听哪些上游 `Action` 产出的消息」，在 `_observe → _think → _act` 循环中按 SOP 消费与生产标准化文档（`Document` / `Documents`）。
  - 在 `metagpt/schema.py` 中，跨角色传递的不是自由文本，而是带血缘与路由元数据的强类型 `Message`（`instruct_content: Optional[BaseModel]`、`cause_by`、`sent_from`、`send_to`、`metadata`），天然支持阶段回溯与职责隔离。
- **GPT-Researcher（`assafelovic/gpt-researcher`）**：
  - 在 `multi_agents/agents/orchestrator.py` 的 `ChiefEditorAgent` 中，采用 LangGraph `StateGraph(ResearchState)` 显式建模 8 个节点（`browser → planner → human → researcher → writer → fact_checker → visualizer → publisher`），并在两处关键风险点配置**有界条件回边**：
    1. `human` 节点经 `plan_review.route_human_feedback` 路由回 `planner`（受 `max_plan_revisions` 上限保护，防止死循环）；
    2. `fact_checker` 节点经 `fact_review.route_fact_check` 路由回 `writer`（默认 `DEFAULT_MAX_FACT_CHECK_REVISIONS = 3`，超限抛 `MaxFactCheckRevisionsExceededError`）。

#### 映射到 `report_paper-` 的 5 角色 SOP 状态机

结合本项目已有 `roles/talk-lecture-architect/` 的「先对齐边界→先内后外检索→结构方案比较→可讲论证链→复核与裁定→独立下游制作」方法论，建议在 `src/report_paper/` 中用**声明式清单（`manifest.yaml`）+ 强类型阶段工件（Pydantic/JSON）+ 确定性门禁状态机**统管 5 个核心角色：

| 阶段 | 角色（Role） | 核心职责（对齐本仓库规范） | 监听上游（`cause_by`） | 结构化产出工件（JSON + MD） | 确定性门禁（Guardrail / Human Gate） |
|---|---|---|---|---|---|
| S1 | **Intent Auditor**（意图审计师） | 识别主题、受众先备知识、场景与总时长（如 150 分钟）、认知转变（起点→转折→新理解→退出任务与判据）；显式分离「已知／假设／待裁定」与最强反对意见 | `UserBrief` | `01_intent_contract.json` + `intent-audit.md` | **Gate 1（主理人裁定门）**：若核心立意/受众处于 `pending_decision` 状态，强制暂停等待周老师确认，禁止静默标为 `approved`（对齐 `SKILL.md` 输入契约） |
| S2 | **Corpus Curator**（语料策展师） | 执行「先内后外」检索账本（区分 `未访问` / `已检索无命中` / `权限失败`）；将 `netbaby7503` 发言标记为周老师第一人称；构建 `I`/`E` 来源卡与许可字段 | `IntentContract` | `02_corpus_manifest.json` + `sources.yaml` | **Gate 2（溯源完整性校验）**：`check_sources.py` 验证每条来源含 ID、检索日期、定位、许可（缺失必须显式为 `未核实`）、内部公开边界 |
| S3 | **Lecture Architect**（讲座架构师） | 对应现有 `talk-lecture-architect`；输出 2–3 套备选结构及代价、逐段论证链（功能/目标/主张/证据/推理限度/转场/认知变化/纳入与暂缓视角）及精确分钟预算 | `CorpusManifest` | `03_lecture_blueprint.json` + `lecture-blueprint.md` | **Gate 3（预算与结构权力门禁）**：分段分钟求和 === 总时长；无重复计入问答/缓冲；每段非空主张 ID 与视角/缺席声音说明；**Human Gate** 供主理人选定结构方案 |
| S4 | **Story Evidence Curator**（故事与证据策展师） | 为每个主张挂载精确史料/机构解说/实践案例卡片与现场 Demo 剧本，同步准备**离线/纸面/超时降级卡（Fallback Deck）**；防叙事张力替代因果证明 | `LectureBlueprint` | `04_evidence_story_pack.json` + `evidence-cards.md` | **Gate 4（主张-证据映射校验）**：所有 `fact` 主张必须绑定 `verified` 来源且不含同源伪互证；人工模拟示例必须带 `simulated: true` 标签；Demo 必配降级方案 |
| S5 | **Text Master**（文本大师） | 仅在主理人授权后运行；将批准蓝图与证据卡转化为口播讲稿、转场提示、幻灯片脚本（含 `<!-- speaker notes -->`）与演练提词包 | `EvidenceStoryPack`（+ 显式授权令牌） | `05_delivery_bundle.json` + `script.md` + `slides.marp.md` | **Gate 5（终审质量评分与红线门）**：检查无禁用焦虑措辞、所有正文中 `C*`/`E*`/`I*` ID 均在 `sources.yaml` 可解析、时间朗读字速（如 220–260 字/分钟）与预算一致 |

**下游隔离门禁（对齐 `roles/talk-lecture-architect/module-interfaces.md`）**：
借鉴 MetaGPT 的显式 `send_to` 路由与 CrewAI Flow 的显式触发条件，`S5` 结束**不得自动流转**至 `paper-writing` 或 `research-proposal`；仅当收到显式授权事件时，才打包序列化只读 `HandoffPackage`（保留原 `claim_id`、`source_id`、`verification_status`，禁止将 `pending` 升级为 `verified`）。

---

### 2.2 溯源引用与主张核查闭环（Grounded Citation & Claim Provenance Loop）

#### 标杆源码核验事实
- **STORM（`stanford-oval/storm`）**：
  - `knowledge_storm/storm_wiki/modules/storm_dataclass.py` 提供了极为扎实的结构化证据数据结构：
    - `DialogueTurn.log()` 将每次提问、检索词（`search_queries`）与检索结果（`search_results`）序列化为 JSON 检索账本；
    - `StormInformationTable.construct_url_to_info()` 按 URL 归并多轮检索片段并去重（`snippets = list(set(...))`），支持 `dump_url_to_info()` 落盘；
    - `StormArticle._merge_new_info_to_references()` 与 `insert_or_create_section()` 在写作落盘时执行**确定性引用净化**：删除越界编号（`max_ref_num` 之外的幻觉引用）、裁剪未在正文被引用的冗余来源（`index_to_keep`），并在全篇完成后通过 `reorder_reference_index()` 按前序遍历重排全局唯一引用编号。
  - `knowledge_storm/storm_wiki/engine.py` 中的 `STORMWikiLMConfigs` 为不同阶段分配不同成本/能力梯度的模型（检索对话用轻量模型、大纲与润色用强模型），兼顾质量与成本。
- **GPT-Researcher（`assafelovic/gpt-researcher`）**：
  - `multi_agents/agents/fact_checker.py` + `fact_review.py` + `reviewer.py` 构成了「生成 → 事实核查 → 有界修订（`max_fact_check_revisions = 3`）→ 规范复核」双检闭环，且通过 `utils/none_sentinels.py` 解析明确通过哨兵避免误判。
  - **局限与补强**：GPT-Researcher 的 `FactCheckerAgent` 仅将整段文本交给 LLM 自检，缺少结构化主张级拆分、许可合规字段、同源转引检测以及离线确定性验证。

#### 映射到 `report_paper-` 的 `sources.yaml` + `check_sources.py`

将 STORM 的**确定性引用账本与自动净化**、GPT-Researcher 的**有界事实修订循环**与本项目 `provenance.md` 的**主张级核查规范**融合，形成三层防线：

1. **规范化 `sources.yaml` 单一事实源（SSOT）**：
   - 分区存储 `internal_sources`（`I01..In`）与 `external_sources`（`E01..En`），并附带 `retrieval_ledger`（显式区分 `status: accessed | no_hit | unaccessed | permission_error`，杜绝三者混用）。
   - 内部来源显式记录 `speaker_id`（遇到 `netbaby7503` 自动归属 `周老师（第一人称）`）、`disclosure_scope`（`private | summary_only | public`）；外部来源显式记录 `license`（缺失强制填 `未核实`）、`canonical_origin`（用于同源检测，如 `E07` 与 `E08` 同属 NARA 不算独立互证）、`supports` 与 `does_not_support`。
   - GitHub 来源自动补全 `default_branch`、`commit_sha`、`commit_date`、`pushed_at`、`archived`。
2. **主张-来源交叉矩阵（`claims.json` / `claims` 段）**：
   - 每条主张 `C*` 强制标注 `claim_type: fact | interpretation | recommendation | simulated_ai` 与 `verification_status: verified | disputed | pending`。
   - 借鉴 STORM 的 `insert_or_create_section` 越界引用清除逻辑：任何 `fact` 类型主张若引用了 `pending` 来源或未登记 ID，`check_sources.py` 直接阻断交付。
3. **确定性校验器 `check_sources.py`（CI + Pipeline Gate）**：
   - **静态结构检查**：YAML/JSON Schema 校验、重复 ID 检查、必填许可与检索日期检查。
   - **双向交叉引用检查**（借鉴 STORM `reorder_reference_index` + 孤儿裁剪）：
     - 正向：正文/蓝图/讲稿中出现的全部 `[I\d+] / [E\d+] / [C\d+]` 必须在 `sources.yaml` 与 `claims` 中存在；
     - 反向：报告已登记但未使用的来源（标记 `unused_warning`），避免「文末堆砌未出场参考书」（对齐 `lecture-blueprint.md` 第 5 节）。
   - **同源伪互证检测**：若某条高风险主张声称「多源互证」，但所引多个 `E*` 的 `canonical_origin`（域名/原稿 ID）相同，输出 `SAME_ORIGIN_WARNING`（如 `E07` 与 `E08` 同属 NARA）。
   - **AI 模拟文本防污染检查**：凡标记 `simulated_ai` 的示例卡片，必须包含显式免责标记且禁止出现在 `verified` 事实栏。
   - **有界 LLM 复核回路**（借鉴 GPT-Researcher `fact_review.py`）：在确定性 `check_sources.py` 通过后，可选运行最多 3 轮主张级语义核查（检查「文本宣示→社会落实」滑坡、先后当因果、绝对化全称代言），超限则标为 `needs_human_review` 并挂起主张而非强行通过。

---

### 2.3 讲者时间预算与演练降级工作台（Presenter Time-Budget & Rehearsal Fallback Studio）

#### 标杆源码核验事实
- **Slidev（`slidevjs/slidev`）**：
  - `packages/client/composables/useTimer.ts`：实现了 100ms 精度的双模式计时器（`stopwatch` / `countdown`），支持总时长解析（`parseTimeString(configs.duration)`）、进度百分比（`percentage`）、暂停补偿（`Date.now() - (pausedAt - startedAt)`）、**超时负值警示**（`remaining <= -1000 ? '-' : ''`），以及 `sharedState.timer.slides` 逐页耗时记录结构。
  - `packages/client/pages/presenter.vue` 与 `composables/useClicks.ts`：实现了**节拍级下一帧预览**（`nextFrame` 计算当前页下一个 click 还是下一页首帧，而非只预览下一页），配套可拖拽调整宽高并持久化至 `localStorage` 的备注区、`rendered / source` 双视图切换、演讲备注字号缩放（`increasePresenterFontSize` / `decreasePresenterFontSize`）、同步共享光标及 `notes-edit.vue`、`clicker.vue`（移动端遥控）、`overview.vue`、`print.vue`。
- **Marp / Marp-CLI（`marp-team/marp` & `marp-team/marp-cli`）**：
  - 采用纯 Markdown + HTML 注释 `<!-- ... -->` 内嵌讲者备注，使单一源文件同时是「可阅读文档」「幻灯片源码」「提词备注」。
  - `src/templates/bespoke/presenter/presenter-view.tsx` 实现零后端依赖的静态 HTML 演讲者控制台：通过 `<iframe src="?view=next">` + `window.postMessage` 同步当前页/下一页、内置计时器（`infoTimer`）与备注字号调节按钮（`noteButtonsBigger` / `noteButtonsSmaller`）。
  - `marp --notes` 支持独立导出讲者备注文本，并支持 PDF（含注释备注）与 PPTX 导出，天然适配现场断网/无 Node 环境的离线容灾。

#### 映射到 `report_paper-` 的 150 分钟讲座预算与 Demo 降级工作台

本项目面向的典型实战场景为 **150 分钟深度讲座/工作坊**（含多个模块、现场互动、实时 AI/工具演示、问答与缓冲），且 `checklists.md` 与 `templates/lecture-blueprint.md` 明确要求：
- 分段分钟总数精确等于总时长，互动、问答、缓冲不重复计算；
- 明确标注**超时先删项**与**必须保留项**（核心推理与退出评价不可被压缩）；
- 对「技术中断/断网」「无人回应」「超时」提供**可执行降级方案**。

将 Slidev 的动态节拍控制台与 Marp 的零后端离线导出结合，设计 `web/` 演练与授课工作台：

1. **150 分钟分段预算与实时漂移仪表盘**（超越 Slidev 的全局单一计时器）：
   - 借鉴 `useTimer.ts` 的 `stopwatch / countdown` + 超时负值机制，升级为**两级计时器**：
     - **全局 150 分钟总进度条**（含规划中的互动/问答/缓冲区间可视化色带）；
     - **当前段落预算倒计时** + **累计时间漂移值（`drift_sec`）**（如 `+3m20s` 提前 / `-4m10s` 落后）。
   - 当 `drift_sec < -180`（落后超 3 分钟）时，工作台自动高亮本模块或后续模块标记为 `cut_priority: 1` 的「可删减段落/公开分享」，并锁定标记为 `must_keep: true` 的核心推理与退出任务，实时重新计算剩余预算。
2. **三栏提词与节拍提示模式（Speaker Cue / Teleprompter Mode）**：
   - 借鉴 Slidev `presenter.vue`：左栏当前展示/证据卡 + 下一节拍预览（`nextBeat`）；右栏为讲者提词区（支持字体一键缩放、`rendered / cue-cards` 模式切换），展示：
     - **口播转场句**、**停顿与安静阅读提示**、**概念密度标签**；
     - 当前段落关联的 **`C*` 主张边界提示**（如醒目标注「可讲范围 / 禁止外推」）与 **`E*`/`I*` 来源速查气泡**。
3. **一键演练/现场 Demo 降级切换（Demo Fallback Deck）**：
   - 每个包含实时工具演示或互动的段落，在 JSON 工件中强制绑定 `fallback_mode`（`offline_screenshots` / `paper_cards` / `anonymous_slips` / `fast_skip`）。
   - 在 `web/` 控制台顶部提供 **一键降级开关（快捷键 `F`）**：当现场断网、API 超时或听众零举手时，瞬时切换至预置静态截图/纸面模拟卡（如 `examples/ai-history-teaching.md` 中的卡 A/B/C/D），并在备注栏同步切出降级口播衔接词，无需临时翻找文件。
4. **Marp 风格零后端离线单文件打包**：
   - 借鉴 `marp-cli` 的自包含静态 HTML 导出，确保即使演讲电脑完全离线、无 Python/Node 运行时，双击单个 HTML 或打开 PDF+纸质提词卡也能完整保留计时器、讲者提示与 Demo 降级卡片。

---

## 3. 面向 Wave 2 集成的具体 P0 / P1 功能建议

以下建议直接对齐目标仓库目录 `src/report_paper/`（Python 后端/CLI 引擎）与 `web/`（前端交互工作台），按优先级分为 **P0（必须随 Wave 2 落地的基础闭环）** 与 **P1（高价值体验与多端交付增强）**。

### 推荐目录蓝图

```text
src/report_paper/
  manifest.yaml                # 5 角色声明式定义（借鉴 CrewAI YAML + MetaGPT watch/cause_by）
  schemas.py                   # Pydantic v2 阶段工件模型（Intent, Corpus, Blueprint, EvidencePack, Bundle）
  pipeline/
    state_machine.py           # 有界状态机 + Human Gate + Guardrail 重试路由（借鉴 LangGraph/Flow）
  provenance/
    sources_schema.py          # sources.yaml 内部(I)/外部(E)来源卡与检索账本模型
    check_sources.py           # 确定性引用净化、双向 ID 校验、同源检测、许可门禁（借鉴 STORM）
  quality/
    scorer.py                  # checklists.md 确定性质量评分与红线阻断器
  export/
    markdown_bundle.py         # 干净 Markdown 交付包 + Marp 幻灯片(含 <!-- notes -->) + 静态 HTML 降级包
web/
  src/
    components/
      PipelineBoard.tsx        # 5 角色阶段进度、人工裁定门、修订回溯视图
      ClaimSourceMatrix.tsx    # 主张(C*) ↔ 来源(I*/E*) 可视化溯源矩阵与缺口过滤
      PresenterStudio.tsx      # 150 分钟双计时器、漂移告警、提词器与一键 Demo 降级台
```

### P0 优先级（Wave 2 核心底座）

#### P0-1：结构化 JSON 阶段工件与声明式 5 角色状态机（`src/report_paper/schemas.py` & `pipeline/`）
- **借鉴来源**：CrewAI `Task.output_pydantic` + `guardrails`；MetaGPT `Message(cause_by, instruct_content)`；GPT-Researcher `StateGraph` 有界回边。
- **核心设计**：
  - 将 5 角色输入/输出固化为版本化 JSON Schema（`schema_version: "1.0"`），每个工件自带 `stage_id`、`role`、`cause_by`、`approval_status`（`draft | pending_decision | approved`）、`revision_count`（上限默认 `3`）。
  - 每次运行自动落盘至 `outputs/<run_id>/stages/01..05_*.json`，支持断点续跑、diff 审阅与 `web/` 实时加载。
- **最小示例数据结构（`03_lecture_blueprint.json` 片段）**：
  ```json
  {
    "schema_version": "1.0",
    "stage_id": "S3_LECTURE_ARCHITECT",
    "approval_status": "pending_decision",
    "total_duration_min": 150,
    "qa_included_min": 15,
    "buffer_included_min": 10,
    "segments": [
      {
        "id": "SEG-01",
        "title": "开场诊断：流畅回答不等于历史证据",
        "start_min": 0,
        "duration_min": 15,
        "goal_ids": ["O1"],
        "claim_ids": ["C1", "C4"],
        "source_ids": ["E07", "E08"],
        "must_keep": true,
        "cut_priority": null,
        "included_perspectives": ["全员纸面独立判断"],
        "deferred_perspectives": ["非官方档案群体经验（待补 G2）"],
        "fallback": {
          "trigger": "no_response_or_offline",
          "mode": "paper_cards",
          "asset_ref": "cards/card_c_simulated.md",
          "cue": "直接发放纸质卡 C，1 分钟匿名圈出推理跳步后收 3 张朗读。"
        }
      }
    ]
  }
  ```

#### P0-2：主张-来源双向溯源矩阵与确定性 `check_sources.py`（`src/report_paper/provenance/`）
- **借鉴来源**：STORM `StormInformationTable` + `StormArticle` 越界引用清除/重排；GPT-Researcher `FactCheckerAgent` 回路；本仓库 `provenance.md`。
- **核心能力**：
  1. 解析 `sources.yaml` 与任意阶段 Markdown/JSON 工件，自动生成 `claim_source_matrix.json`（行 = `C*` 主张，列 = `I*`/`E*` 来源、核查状态、同源簇、许可状态、缺口 ID）。
  2. CLI 命令 `python -m report_paper.provenance.check_sources <run_dir> --strict`：
     - 退出码 `0`：全部门禁通过；
     - 退出码 `2`（硬阻断）：存在未登记来源 ID、`fact` 主张引用 `pending` 来源、未标注 `simulated_ai` 的模拟材料、将 `unaccessed` 混写为 `no_hit`、或将 `netbaby7503` 错误归属为外部发言人；
     - 退出码 `1`（警告）：存在未使用来源、同源多引（`canonical_origin` 重复）或外部网页 `license: 未核实`。
  3. 在 `web/` 渲染交互式 `ClaimSourceMatrix`，支持按「待查 / 有争议 / 未核实许可 / 缺席视角」一键筛选。

#### P0-3：确定性质量评分与红线检查器（`src/report_paper/quality/scorer.py`）
- **借鉴来源**：本仓库 `roles/talk-lecture-architect/checklists.md` 与 `examples/ai-history-teaching.md` 退出评价原则（「**不用一项总分掩盖事实错误**」）；CrewAI 确定性函数型 `guardrails`。
- **核心设计**：
  - 将 `checklists.md` 五大维度拆解为**机器可判定的确定性指标（100 分参考分）+ 零容忍硬红线（Hard Blockers）**：
    - **硬红线（任一失败直接 `grade = BLOCKED`，禁止交付）**：
      1. `time_budget_exact_match`：`sum(seg.duration_min) == total_duration_min` 且无问答/缓冲重复计入；
      2. `fact_claim_grounded`：所有 `claim_type == "fact"` 主张均有至少 1 条 `verified` 来源且定位非空；
      3. `no_unmarked_simulation`：无未标明模拟标签的虚构案例/课堂成效数据；
      4. `approval_gate_honored`：未获主理人裁定的立意不得标为 `approved`；
      5. `fallback_present_for_demos`：所有标记 `has_live_demo: true` 或 `interactive: true` 的段落必须存在非空 `fallback`。
    - **维度得分（0–100，用于迭代对比，不可抵消红线）**：
      - 溯源完整性（25 分）：来源卡字段完备率、内外部检索账本覆盖率、引用出场率；
      - 时间与节奏合规（20 分）：分段预算精确度、超时删减次序完整性、口播字速匹配度（讲稿阶段）；
      - 受众与互动闭环（20 分）：每个目标 `O*` 均绑定可观察产物与判据、无设备/沉默者参与路径覆盖率；
      - 结构权力与视角透明（20 分）：逐段纳入/暂缓视角、反证入口、补回条件完备率；
      - 风格与边界合规（15 分）：禁用焦虑话术黑名单零命中、未擅自越界生成论文/课题结论。
  - 输出 `quality_report.json` 与 Markdown 摘要，直接嵌入终端 CI 与 `web/` 顶部状态条。

---

### P1 优先级（Wave 2 演练与交付体验升级）

#### P1-1：150 分钟演讲者提词与降级演练工作台（`web/` Presenter Studio）
- **借鉴来源**：Slidev `useTimer.ts` + `presenter.vue` + `useClicks.ts`；Marp `presenter-view.tsx`。
- **核心功能**：
  - **双层计时器**：总时长 150 分钟倒计时 + 当前分段倒计时 + 累计漂移值（超支自动转负并标红）；
  - **动态瘦身建议**：落后超过阈值时，自动置顶本场剩余 `cut_priority` 列表，并加锁 `must_keep` 段落；
  - **提词与证据速查栏**：快捷键 `Space/→` 推进节拍、`+/-` 缩放提词字号、`C` 展开当前主张的「允许讲述 / 禁止外推」卡片；
  - **一键 Demo 降级台（快捷键 `F`）**：切换离线截图/纸面卡视图并同步替换口播衔接语；
  - **演练回放日志**：借鉴 Slidev `sharedState.timer.slides`，试讲结束后自动导出各段实际耗时 vs 预算耗时对比表（`rehearsal_timing.json`），反哺下一轮蓝图调优。

#### P1-2：多格式纯净交付包导出器（`src/report_paper/export/`）
- **借鉴来源**：Marp CLI（`--notes` / 静态 HTML / PDF / PPTX）；STORM 统一引用重排导出。
- **单命令导出 `report-paper export <run_dir> --out dist/`**：
  1. `lecture-bundle.md`：无内部调试元数据的干净 Markdown 总稿（含重排后的内联引用与文末 `I/E` 来源表）；
  2. `slides.marp.md`：标准 Marp Frontmatter（`marp: true`）+ `---` 分页 + `<!-- presenter notes: 时间预算 / 证据边界 / 降级提示 -->`，可直接由 `marp-cli` 渲染为 HTML/PDF/PPTX；
  3. `presenter-offline.html`：单文件离线静态演讲提词与 Demo 降级包（零外部 CDN/后端依赖，断网可直接浏览器打开）；
  4. `provenance-audit.json` + `sources.yaml`：可供后续复核或按 `module-interfaces.md` 交接给论文/课题模块的只读溯源快照。

---

## 4. 关键避坑与「不照搬」清单

为保持本项目在学术严谨性与学科教学深度上的差异化，以下外部仓库特征明确**不予照搬**：

1. **不照搬 CrewAI 开源版 `HallucinationGuardrail`**：源码（`crewai/tasks/hallucination_guardrail.py`）已证实其为 OSS no-op 占位实现；本项目必须以确定性 `check_sources.py` + 结构化主张校验为核心。
2. **不照搬 STORM 的「全自动百科生成」定位**：STORM 默认面向维基百科式中立综述，缺少「可争辩的核心主张」「受众先备知识诊断」「结构权力与缺席视角」；本项目的架构师与意图审计师必须保留强教学与论证导向。
3. **不照搬 GPT-Researcher 的纯 LLM 事实自检**：无外部确定性规则约束的 LLM 互审容易出现「流畅但同源转引」或「漏检未核实许可」；必须实行「确定性校验先行 + 有界语义复核在后」。
4. **不照搬 Slidev 的重型前端运行时作为唯一现场依赖**：现场讲座常遇断网、投影切换或非开发者讲者环境；必须同时保留 Marp 风格的纯 Markdown + 单文件静态离线导出与纸面卡降级路径。

---

## 5. 核验证据索引

所有元数据与源码路径均于 2026-12-22 经 GitHub REST API（`gh api`）检索确认：
- `stanford-oval/storm` (`fb951af7744d`): `knowledge_storm/storm_wiki/engine.py`, `knowledge_storm/storm_wiki/modules/storm_dataclass.py`, `knowledge_storm/storm_wiki/modules/article_generation.py`
- `assafelovic/gpt-researcher` (`972de01cdb27`): `multi_agents/agents/orchestrator.py`, `multi_agents/agents/fact_checker.py`, `multi_agents/agents/fact_review.py`, `multi_agents/agents/reviewer.py`, `gpt_researcher/skills/`
- `crewAIInc/crewAI` (`b018de01882d`): `lib/crewai/src/crewai/task.py`, `lib/crewai/src/crewai/tasks/hallucination_guardrail.py`, `lib/crewai/src/crewai/project/`, `lib/crewai/src/crewai/flow/`
- `FoundationAgents/MetaGPT` (`11cdf466d042`): `metagpt/roles/role.py`, `metagpt/schema.py`
- `slidevjs/slidev` (`d6246eaf5087`): `packages/client/composables/useTimer.ts`, `packages/client/pages/presenter.vue`, `packages/client/composables/useClicks.ts`
- `marp-team/marp` (`95263d5a0df5`) & `marp-team/marp-cli` (`ffc4128626cb`): `src/templates/bespoke/presenter/presenter-view.tsx`, `src/cli.ts`, `src/converter.ts`
