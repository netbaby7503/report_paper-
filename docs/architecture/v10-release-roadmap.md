# Report Paper Studio v1.0.0 发版路线图与全角色工程落地映射

- **编制日期**：2026-12-23
- **目标仓库**：`netbaby7503/report_paper-`（`/Users/zhoujun/development/report_paper-`）
- **基线 `main` SHA**：`d63791e3fc475d759b70946f66694931cc276cfa`（短 SHA：`d63791e`，v0.6.0）
- **基线质量状态（v0.6.0 实测）**：
  - 单元测试 `142/142 OK`（含 `tests/test_architecture_axioms.py` 永久 AST 0-cycle DAG 守卫，`17` 模块 / `0` 循环依赖）；
  - `sources.yaml` 结构 `0` 错误（`13/13` 原始已核、`0` 待核）；主讲稿时长预算 `PASS`（`150.0/150` 分钟，`10` 段）；
  - `offline-fallback` 离线降级演示包 `3/3` 就绪，`report_paper doctor` `0 FAIL`（空端口 `8/8 PASS`），U 盘 ZIP 交付包 `testzip() is None`；
  - 既有 Issues `#1`–`#10`、`#12`–`#18` 已全部关闭；当前除本次新建 v1.0.0 三项开发 Issues（`#19`–`#21`）外，全仓仅剩 **1** 项持续跟踪 Open Issue：**`#11`**（待目标教室真机投屏实录签收）。
- **前置参考**：
  - [v03-issue-roadmap.md](v03-issue-roadmap.md)（v0.3.0 可用性闭环路线图）
  - [v06-issue-roadmap.md](v06-issue-roadmap.md)（v0.6.0 会场生产就绪路线图）
  - [mit-code-audit-report.md](mit-code-audit-report.md)（MIT 公理设计代码级审计与 C-3 闭环记录）
  - [code-audit-baseline.md](code-audit-baseline.md)（FR/DP 架构契约与验收基线）

---

## 1. v1.0.0 总体目标：五角色全量工程落地与平台收官总控

自 v0.1.0 至 v0.6.0，Report Paper Studio 已打通总览流水线、内部语料检索、来源双向溯源、150 分钟可重复预算、多版本讲稿 Diff、双层级演讲提词器、A4 打印尾注讲义、U 盘离线 ZIP 交付包与演练分级验收单。但对照 `roles/manifest.json` 定义的 **5 位专家角色 + Stage 6 写作产品经理终审闸门**，距离 **v1.0.0 全面完成** 尚余 3 项正交且彼此解耦的收官切片：

1. **Role 4 故事与实证素材库工程落地（#19）**：将 `roles/story-evidence-curator` 从静态 Markdown 规范与示范文档（S1–S4）升级为可检索、可新建/删除、带来源溯源联动且支持「一键插入当前活跃讲稿」的运行时素材库子系统。
2. **Role 5 文本大师双语体实时体检器工程落地（#20）**：将 `roles/text-master` 升级为纯标准库确定性双语体规则诊断引擎（`lecture_spoken` 讲座口语 / `academic_paper` 学术论文），提供 AI 腔检测、口语长句呼吸感分析与可定位修订建议，贯通 API、CLI 与工作台编辑/阅读视图。
3. **平台全量验收总控、三案例自动化演练跑批与全局 `⌘K` 命令面板（#21）**：提供单命令/单接口 `verify-all` 全量发布闸门、面向 Issue #11 的三案例计时自动化赛前预演跑批脚本（`tools/run_rehearsal_drill.py`），以及模块化前端扩展 `web/modules/v10-workbench.js` 与全局 `⌘K` 命令面板，完成 v1.0.0 平台体验收官。

---

## 2. 六阶段编排全角色工程落地总览（5 Specialist Roles + Writing PM Gate）

对照 `roles/manifest.json`（`report-paper-studio-sop`），v1.0.0 完成后全部 5 个专家角色与第 6 阶段写作产品经理闸门均实现 **规范契约 + 后端执行引擎 + API/CLI + Web 工作台** 全链路落地：

| 阶段 / 角色 | 角色标识与规范文件 | 落地版本与状态 | 核心后端 / 工具模块 | API / CLI 入口 | Web 工作台落点与核心守卫 |
|---|---|---|---|---|---|
| **S1 · Role 1**<br>意图审计师<br>*(Intent Auditor)* | `intent-auditor`<br>[SKILL.md](../../roles/intent-auditor/SKILL.md) | **v0.2–v0.3 已落地**<br>（基线完备） | `src/report_paper/pipeline.py`<br>`src/report_paper/roles_registry.py` | `POST /api/projects/generate`<br>`GET /api/roles`<br>`report_paper generate` | `view-roles` / `view-studio`：分离【明确】【推断】【待确认】，保留 `GATE_1_INTENT_CONFIRMATION` 人工放行与立意边界。 |
| **S2 · Role 2**<br>本体知识库搜集整理师<br>*(Corpus Curator)* | `corpus-curator`<br>[SKILL.md](../../roles/corpus-curator/SKILL.md) | **v0.3–v0.4 已落地**<br>（基线完备） | `src/report_paper/corpus_search.py`<br>`src/report_paper/audit_engine.py`<br>`tools/check_sources.py` | `GET /api/corpus/search`<br>`GET /api/audit/sources`<br>`POST /api/audit/sources/note` | `view-sources`：先内后外检索引擎、双向 `sources.yaml` 溯源台账（`13/13` 已核）与核验备注持久化，禁止自动篡改核验等级。 |
| **S3 · Role 3**<br>演讲与讲座架构师<br>*(Lecture Architect)* | `talk-lecture-architect`<br>[SKILL.md](../../roles/talk-lecture-architect/SKILL.md) | **v0.2–v0.6 已落地**<br>（基线完备） | `tools/audit_lecture_budget.py`<br>`src/report_paper/audit_engine.py`<br>`src/report_paper/manuscript_diff.py` | `GET /api/audit/budget`<br>`GET /api/manuscripts`<br>`GET /api/manuscripts/compare` | `view-manuscripts` + 全屏双层级演讲提词器：精确 150 分钟分段预算审计、多版本讲稿结构/字数 Diff 与实时语速/偏离监控。 |
| **S4 · Role 4**<br>故事与素材搜集大师<br>*(Story Evidence Curator)* | `story-evidence-curator`<br>[SKILL.md](../../roles/story-evidence-curator/SKILL.md)<br>[ai-history-stories.md](../../roles/story-evidence-curator/examples/ai-history-stories.md) | **v1.0.0 新建落地**<br>（**Issue #19**） | `src/report_paper/story_bank.py`<br>`projects/story_cards.json` | `GET /api/stories`<br>`POST /api/stories`<br>`DELETE /api/stories/<id>` | **`view-stories`（新增独立视图）**：解析内置 S1–S4 示范卡（只读保护）+ 自定义故事卡 CRUD、关联 `sources.yaml` 核验状态、支持「一键插入活跃项目草稿」并拦截 `pending`/`rejected` 误用。 |
| **S5 · Role 5**<br>文本大师<br>*(Text Master)* | `text-master`<br>[SKILL.md](../../roles/text-master/SKILL.md) | **v1.0.0 新建落地**<br>（**Issue #20**） | `src/report_paper/text_master_linter.py` | `POST /api/tools/lint-text`<br>`report_paper lint` | **`view-manuscripts` & `view-studio` 实时体检面板**：支持 `lecture_spoken`（AI 腔/长句呼吸感/锚点句）与 `academic_paper`（学术语体隔离）双模式体检与修订建议，不篡改作者立意与事实边界。 |
| **S6 · Gate**<br>写作产品经理终审闸门<br>*(Writing PM)* | `writing-pm`<br>[manifest.json](../../roles/manifest.json) | **v0.4–v0.6 核心就绪**<br>+ **v1.0.0 总控收官**<br>（**Issue #21**） | `src/report_paper/quality_scorer.py`<br>`src/report_paper/scoring_rules.py`<br>`src/report_paper/pm_report.py`<br>`src/report_paper/exporter.py`<br>`src/report_paper/doctor.py`<br>`src/report_paper/rehearsal_service.py`<br>`tools/run_rehearsal_drill.py`<br>`web/modules/v10-workbench.js` | `GET /api/verify-all` *(新)*<br>`report_paper verify-all` *(新)*<br>`GET /api/audit/quality`<br>`GET /api/pm/report`<br>`GET /api/export/{bundle,presenter-html,handout-html,zip}`<br>`GET /api/rehearsal/certificate`<br>`report_paper doctor` | `view-overview` / `view-rehearsal` + **全局 `⌘K` 命令面板**：硬红线零容忍终审、全量验收总控面板、三案例计时自动化预演跑批、A4 尾注打印讲义与 U 盘离线 ZIP 一键交付，并维持下游论文/课题隔离边界。 |

---

## 3. v1.0.0 全量开放 Issues 映射表（新建 #19–#21 + 持续跟踪 Open #11）

### 3.1 新建 v1.0.0 开发范围 Issues（MECE 三切片）

| Issue | 优先级 / 状态 | 标题与链接 | 归属开发切片（Owner Slice） | 核心接口与代码落点 | 验收标准 |
|---|---|---|---|---|---|
| **#19** | **P1** / OPEN | [[P1] 落地 Role 4 故事与实证素材库（CRUD、来源溯源联动与一键插入讲稿）](https://github.com/netbaby7503/report_paper-/issues/19) | **Role 4 Story & Evidence Bank**<br>（`src/report_paper/story_bank.py`, `server.py`, `projects/story_cards.json`, `web/` `view-stories`, `tests/`） | • 纯标准库 `src/report_paper/story_bank.py`（解析 `roles/story-evidence-curator/examples/ai-history-stories.md` S1–S4 + 自定义卡原子读写）<br>• `GET /api/stories`（支持状态/关键词筛选）<br>• `POST /api/stories`（写入 `projects/story_cards.json`）<br>• `DELETE /api/stories/<id>`（保护内置示范卡不被误删）<br>• 独立视图 `view-stories` + 一键插入当前活跃项目草稿 | 1. 完整加载 S1–S4 内置卡（含使用状态、证据等级、讲述边界、来源联动）且内置卡受只读保护；<br>2. 自定义卡增删持久化原子安全，字段校验完善；<br>3. `view-stories` 支持筛选、新建、删除与一键插入讲稿（对 `pending`/`rejected` 卡片显式预警/阻断），无 XSS；<br>4. 单测与 AST 0-cycle 守卫全绿。 |
| **#20** | **P1** / OPEN | [[P1] 落地 Role 5 文本大师双语体实时体检器（AI腔检测、口语长句呼吸感与修订建议）](https://github.com/netbaby7503/report_paper-/issues/20) | **Role 5 Text-Master Dual-Register Linter**<br>（`src/report_paper/text_master_linter.py`, `server.py`, `cli.py`, `web/` `view-manuscripts` & `view-studio`, `tests/`） | • 纯标准库 `src/report_paper/text_master_linter.py`（`lecture_spoken` & `academic_paper` 双模式规则诊断）<br>• `POST /api/tools/lint-text`<br>• CLI `python3 -m report_paper lint <file> [--register ...] [--json]`<br>• `view-manuscripts` 与 `view-studio` 实时体检 UI 面板 | 1. 准确检出 AI 腔模板套话、超长口语句与呼吸感断层、学术模式口语/舞台词混入，输出确定性评分与逐条可定位修订建议；<br>2. 严格遵守 Role 5 边界：仅提表达修订建议，不补造事实/引文或改写证据等级；<br>3. API、CLI 与 Web 双视图交互验证通过，单测与 AST 0-cycle 守卫全绿。 |
| **#21** | **P1** / OPEN | [[P1] 平台全量验收总控 (verify-all)、三案例自动化演练跑批与全局命令面板 (⌘K)](https://github.com/netbaby7503/report_paper-/issues/21) | **Platform Verify-All, Automated Drill & `⌘K` Workbench**<br>（`tools/run_rehearsal_drill.py`, `src/report_paper/audit_engine.py` / `cli.py` / `server.py`, `web/modules/v10-workbench.js`, `web/index.html`, `tests/`） | • `tools/run_rehearsal_drill.py`（三案例计时自动化赛前预演巡检，支持 `--json` 与 `--record-log`）<br>• `GET /api/verify-all` 与 CLI `report_paper verify-all [--json]`<br>• 模块化前端 `web/modules/v10-workbench.js` + 全局 `⌘K`/`Ctrl+K` 命令面板 | 1. `run_rehearsal_drill.py` 完成 3 案例计时巡检，写入日志严格限定为 `offline_fallback`，绝不伪造 #11 真机硬件实录；<br>2. `verify-all` 聚合全平台门禁并返回统一 `PASS`/`WARN`/`FAIL` 及退出码；<br>3. `web/modules/v10-workbench.js` 通过 `node --check`，`⌘K` 命令面板全键盘可用、无 XSS、无控制台报错；<br>4. 全量测试、AST 守卫、`doctor` 与 `verify-all` 全绿。 |

### 3.2 持续跟踪开放 Issue（#11：自动化预演推进 + 诚实真机教室录屏边界）

| Issue | 优先级 / 状态 | 标题与链接 | 自动化演练跑批进展（#21 交付） | 不可逾越的诚实真机边界（保留 OPEN 原因） | 最终关闭条件 |
|---|---|---|---|---|---|
| **#11** | **P1** / OPEN | [[P1] 为三类现场演示补齐版本化演练与降级证据](https://github.com/netbaby7503/report_paper-/issues/11) | `tools/run_rehearsal_drill.py` 对全部三类现场案例（`lsflow.net` 11 步确认闸门、WPS 互动网页加载项、豆包历史语境放映窗）执行计时自动化预演巡检，自动校验离线 HTML 资产完整性、零 CDN 泄露、截图清单、A4 切换纸卡与环境漂移状态，并可将结果以 `rehearsal_mode: offline_fallback` 写入标准演练日志，供 `GET /api/verify-all` 与 `GET /api/rehearsal/certificate` 实时汇总。 | **软件自动化演练 ≠ 教室真机硬件录屏签收**：任何本机自动化脚本或离线降级页检查（`offline_fallback`）都**不得**被标记或升级为 `live_hardware`，也不得关闭 Issue #11。目标教室投屏硬件上的在线全屏实操、断网 10 秒切回体验与脱敏实录视频/截图定位，必须由主理人现场真机执行并核验。 | 周老师在目标教室投屏设备上完成 3 类现场案例的真机全屏演示与断网切回实测，登记脱敏录屏/截图 `artifact_path` 并以 `rehearsal_mode: live_hardware` 写入演练日志，确认漂移为 `CLEAN` 后导出最终 `rehearsal-certificate.md` 回贴至 #11 正式关闭。 |

---

## 4. 执行波次与模块依赖 DAG（MECE 零写冲突编排）

```mermaid
flowchart LR
    I19["#19 Role 4 故事与实证素材库 (story_bank.py)"] --> I21["#21 verify-all 总控 + 自动化预演跑批 + ⌘K 面板"]
    I20["#20 Role 5 文本大师双语体体检器 (text_master_linter.py)"] --> I21
    I21 --> REL["v1.0.0 全量回归 + AST 零环守卫 + CUA 验收 + 发版"]
    I21 -. "推进自动化离线预演 (offline_fallback)" .-> I11["#11 目标教室真机投屏录屏与最终签收 (OPEN)"]
```

### 4.1 推荐波次与文件隔离策略
- **Wave 2（核心纯标准库后端与演练脚本并行开发，零写冲突）**：
  - **Worker A（#19 后端）**：独占新建 `src/report_paper/story_bank.py` 与对应单元测试，定义清晰的数据契约与只读保护规则。
  - **Worker B（#20 后端）**：独占新建 `src/report_paper/text_master_linter.py` 与对应单元测试，实现 `lecture_spoken` / `academic_paper` 确定性诊断引擎。
  - **Worker C（#21 演练工具）**：独占新建 `tools/run_rehearsal_drill.py` 与对应测试，对接现有 `rehearsal_service.py` / `storage.py` 输出计时三案例自动化预演报告（严格 `offline_fallback` 模式）。
- **Wave 3（路由、CLI 与模块化前端统一集成）**：
  - 统一在 `src/report_paper/server.py` 与 `src/report_paper/cli.py` 挂载 `/api/stories`、`/api/tools/lint-text`、`/api/verify-all` 及 `lint` / `verify-all` 子命令，并更新 `src/report_paper/__init__.py` 版本号至 `1.0.0`。
  - 前端扩展统一收敛于新增模块 `web/modules/v10-workbench.js`（及 `web/index.html` / `web/styles.css` 最小增量挂载），承载 `view-stories`、双语体实时体检交互、`verify-all` 总控弹窗/面板与全局 `⌘K` 命令面板，避免继续膨胀 `web/app.js`。
- **Wave 4（v1.0.0 发版门槛验收与端到端实测）**：
  - 运行全量单测、AST 架构公理守卫、`report_paper doctor`、`report_paper verify-all`、`tools/run_rehearsal_drill.py` 与真实浏览器端到端验收。

---

## 5. v1.0.0 发版质量门禁与架构不变量

| 序号 | 质量门禁项 | 验证命令 / 检查方式 | v1.0.0 放行标准 |
|---|---|---|---|
| 1 | **零第三方运行时依赖** | 核查 `pyproject.toml` `dependencies = []` 与新增模块全部 `import` | 100% Python >= 3.10 标准库（`story_bank.py`、`text_master_linter.py`、`run_rehearsal_drill.py` 零外部包依赖） |
| 2 | **AST 零循环依赖 DAG** | `PYTHONPATH=src python3 -B -m unittest tests/test_architecture_axioms.py -v` | 全包模块导入图 `0 cycles`，新增模块严格遵循单向分层，不引入回环 |
| 3 | **前端模块化与语法守卫** | `node --check web/app.js && node --check web/modules/v10-workbench.js` | 双脚本均零语法错误，新增 UI 交互全部做 XSS 安全转义 |
| 4 | **全量验收总控与自检** | `PYTHONPATH=src python3 -B -m report_paper verify-all` + `python3 -m report_paper doctor` | `verify-all` 核心检查项 `0 FAIL`，`doctor` 除已占端口提示外全绿 |
| 5 | **三案例自动化预演跑批** | `python3 tools/run_rehearsal_drill.py --json` | 3/3 案例离线降级资产、零 CDN 泄露与漂移基线 `PASS`，日志严格标注 `offline_fallback` |
| 6 | **全量单测与真实 E2E 实测** | `PYTHONPATH=src python3 -B -m unittest discover -s tests -v` + 浏览器实测 `view-stories` / 双语体体检 / `⌘K` / `verify-all` | 单元测试 100% PASS，E2E 实测全绿且无控制台报错 |
| 7 | **五角色与 #11 诚实边界** | 核查故事卡状态、文本体检提示、演练验收单与 Issue #11 状态 | 不自动升级 `pending`/`rejected` 故事卡或来源；文本体检不补造事实；绝不以自动化预演关闭 #11 真机硬件实录签收 |
