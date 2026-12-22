# 仓库进度审计与多 Worktree 整合报告

- **审计日期**：2026-12-22
- **主仓库路径**：`/Users/zhoujun/development/report_paper-`
- **基线 `main` SHA**：`2cb032a86fc8a8233a42ea795b9830fc131ea43c`（`docs: record verified issue audit publication`）
- **外部 Worktree 根目录**：`/Users/zhoujun/development/workspaces/report_paper-/`（全程只读检查，未做任何修改或删除）

---

## 1. 源 Worktree 与基线 SHA 总表

| 来源目录 / 仓库 | 分支名 | 完整 Commit SHA | 短 SHA | 最后提交时间 | 工作区脏状态 | 对应 Issue / 交付职责 |
|---|---|---|---|---|---|---|
| 主仓库（baseline `main`） | `main` | `2cb032a86fc8a8233a42ea795b9830fc131ea43c` | `2cb032a` | 2026-11-20 11:37:01 +0800 | `?? .DS_Store` | Issue #2（`roles/talk-lecture-architect/`） |
| `intent-auditor` | `netbaby7503/intent-auditor` | `dea1b989661087dbadf23d284e34f7e82b5d7fd8` | `dea1b98` | 2026-11-20 | clean | Issue #5（`roles/intent-auditor/`） |
| `issue-3-evidence` | `netbaby7503/issue-3-evidence` | `0fec64185b5cfc3280843d333137430a5530189f` | `0fec641` | 2026-11-20 | clean | Issue #3（`roles/story-evidence-curator/` + `talk-lecture-architect` v2 故事接入） |
| `text-master-main` | `netbaby7503/issue-4-text-master` | `730577af5779f6cb0d3c072b0770fbd6c2ddbe23` | `730577a` | 2026-11-20 | clean | Issue #4（`roles/text-master/`） |
| `issue-6-corpus-curator` | `issue-6-corpus-curator` | `e734a9af22fa35a10ca70915ba5193a93b32d55f` | `e734a9a` | 2026-11-20 | `?? .DS_Store` | Issue #6（`docs/roles/personal-knowledge-corpus-curator.md`） |
| `issue-1` | `netbaby7503/issue-1` | `6379eba47806a4342b0c5072cc51fe77a5c9ebbe` | `6379eba` | 2026-11-30 11:26:07 +0800 | `?? .DS_Store` | Issues #8/#9/#10/#11 MIT 审计修复交付集（权威版讲座产出、脚本、`sources.yaml`、测试） |
| `ai-history-agy-manuscript` | `netbaby7503/ai-history-agy-manuscript` | `9a93cd999072efbb1511544f2a3e50ee29ad7bc3` | `9a93cd9` | 2026-11-20 17:01:45 +0800 | `M 讲座成稿_重庆赛课优化版.md`、`?? 演示与现场任务_重庆赛课配套版.md`（Nov 22 未提交修改） | Antigravity 早期成稿与重庆赛课 7 模块初稿 |
| `ai-history-codex-manuscript` | `netbaby7503/ai-history-codex-manuscript` | `7fbaaed61450fc975cb722c3243ceb7cb86e7a38` | `7fbaaed` | 2026-11-20 14:58:38 +0800 | `?? .DS_Store`、`?? outputs/.DS_Store` | Codex 独立撰写的 3 份讲座成稿变体 |

---

## 2. 文件整合与对账汇总

### 2.1 五大角色规范统一布局（`roles/<role-id>/SKILL.md`）

| 角色 ID | 规范入口 | 来源 Worktree | 整合内容与说明 |
|---|---|---|---|
| `talk-lecture-architect` | `roles/talk-lecture-architect/SKILL.md` | `main` (`2cb032a`) + `issue-3-evidence` (`0fec641`) | 保留主干基线全部 8 个文件，并合入 `issue-3-evidence` 对 `SKILL.md` 新增的 `## 故事素材接口` 以及 `examples/ai-history-teaching.md` 的 v2 故事调度更新（S1–S4 接入）。 |
| `intent-auditor` | `roles/intent-auditor/SKILL.md` | `intent-auditor` (`dea1b98`) | 完整复制 8 个文件（`SKILL.md`、`checklists.md`、`handoff.md`、`examples/drills.md`、`templates/clarification-record.md`、`research/{audit,dry-run,sources}.md`）。 |
| `story-evidence-curator` | `roles/story-evidence-curator/SKILL.md` | `issue-3-evidence` (`0fec641`) | 完整复制 6 个文件（`SKILL.md`、`checklists.md`、`examples/ai-history-stories.md`、`templates/story-card.md`、`research/{audit,sources}.md`）。 |
| `text-master` | `roles/text-master/SKILL.md` | `text-master-main` (`730577a`) | 完整复制 7 个文件（`SKILL.md`、`module-interfaces.md`、`examples/paired-edit.md`、`templates/{academic-edit,lecture-edit}.md`、`research/{audit,sources}.md`）。 |
| `corpus-curator` | `roles/corpus-curator/SKILL.md` | `issue-6-corpus-curator` (`e734a9a`) | 保留原始文档至 `docs/roles/personal-knowledge-corpus-curator.md`，并新建标准 YAML frontmatter 的 `roles/corpus-curator/SKILL.md` 入口，与其余 4 个角色保持一致的 `roles/<role-id>/SKILL.md` 目录契约。 |

### 2.2 工具、清单、测试与仓库配置

| 目标路径 | 来源 Worktree | 说明 |
|---|---|---|
| `tools/audit_lecture_budget.py` | `issue-1` (`6379eba`) | 150 分钟预算可重复计算脚本（支持 `standard` / `chongqing` / `all`）。 |
| `tools/check_sources.py` | `issue-1` (`6379eba`) | 零第三方依赖 JSON 兼容 YAML 来源清单校验器（非严格模式与 `--strict` 模式）。 |
| `sources.yaml` | `issue-1` (`6379eba`) | 13 条结构化来源记录（1 条公开可定位，12 条待核）。 |
| `tests/test_audit_lecture_budget.py` | `issue-1` (`6379eba`) | 12 项预算统计与时段连续性单元测试。 |
| `.gitignore` | 新建 | 忽略 `.DS_Store`、`__pycache__/`、`*.pyc`、`.pytest_cache/`、`projects/*.tmp`。 |

### 2.3 `outputs/ai-history-lecture/` 三方比对与无损保留

对比 `issue-1`（2026-11-30）、`ai-history-agy-manuscript`（2026-11-20 提交 + 11-22 未提交修改）、`ai-history-codex-manuscript`（2026-11-20 14:58）三份 worktree 的讲座产出：

| 文件名 | `issue-1` (`6379eba`, Nov 30) | `ai-history-agy-manuscript` (`9a93cd9` + dirty Nov 22) | `ai-history-codex-manuscript` (`7fbaaed`, Nov 20 14:58) | 整合决策 |
|---|---|---|---|---|
| `讲座成稿.md` | 55,027 B（16,845 码点 / 76.57 分，10 段）；与 `sources.yaml` 及 MIT 审计对齐 | 53,997 B（16,668 码点 / 75.76 分）；`9a93cd9` 中存在周老师手工改写（如“我观摩了一堂”、删去北京会议引子并引入一处笔误“当前的这引起报告中”） | 57,246 B（17,382 码点 / 79.01 分，10 段）；Codex 独立撰写稿 | **主目录采用 `issue-1` 版**（与 `sources.yaml` 及预算审计严格一致）；`agy` 与 `codex` 版本完整归档至 `variants/`。 |
| `讲座成稿_重庆赛课优化版.md` | 62,893 B（17,852 码点 / 81.15 分，8 段含独立 `## 中场休息（60–65 分钟）`）；Nov 30 MIT 审计通过版 | 53,924 B（16,301 码点 / 74.10 分，7 模块，含吕森《新历史知识理论》与“四重错位”，含 Nov 22 未提交修改） | 缺失 | **主目录采用 `issue-1` 版**（最新且与配套版和 MIT 审计报告同步）；`agy` Nov 22 工作副本完整归档至 `variants/agy-20261122/` 避免未提交修改丢失。 |
| `演示与现场任务.md` | 12,990 B（Nov 30）；在 `agy` 基础上新增顶部演练核验状态提示并链接 `演示演练证据.md` | 12,697 B（Nov 20）；除顶部提示外与 `issue-1` 一致 | 12,244 B（Nov 20）；Codex 独立版 | **主目录采用 `issue-1` 版**（严格超集）；`codex` 版归档至 `variants/codex-7fbaaed/`。 |
| `演示与现场任务_重庆赛课配套版.md` | 10,741 B（Nov 30）；与 `issue-1` 重庆版讲稿 8 段严格咬合 | 8,947 B（Nov 22 未跟踪文件）；对应 `agy` 7 模块版 | 缺失 | **主目录采用 `issue-1` 版**；`agy` 未跟踪版归档至 `variants/agy-20261122/`。 |
| `来源与成稿审计.md` | 8,207 B（Nov 30）；已挂接全部 13 个 `来源记录 ID` 并通过 `check_sources.py` | 6,390 B（Nov 20）；旧版含本机绝对路径 | 4,940 B（Nov 20）；Codex 独立审计 | **主目录采用 `issue-1` 版**；`codex` 版归档至 `variants/codex-7fbaaed/`。 |
| `演示演练证据.md` | 4,956 B（Nov 30）；Issue #11 静态快照与待补运行证据清单 | 缺失 | 缺失 | **主目录采用 `issue-1` 版**。 |
| `MIT公理设计审计报告.md` | 15,461 B（Nov 30）；含 #7/#8/#9/#10/#11 执行回填 | 缺失 | 缺失 | **主目录采用 `issue-1` 版**。 |

**归档保留路径（零内容丢失）**：
- `outputs/ai-history-lecture/variants/agy-20261122/`：保留 `ai-history-agy-manuscript` 的 `讲座成稿.md`、`讲座成稿_重庆赛课优化版.md`、`演示与现场任务_重庆赛课配套版.md`。
- `outputs/ai-history-lecture/variants/codex-7fbaaed/`：保留 `ai-history-codex-manuscript` 的 `讲座成稿.md`、`演示与现场任务.md`、`来源与成稿审计.md`。

---

## 3. GitHub Issues 进展与剩余缺口审计

### 3.1 已关闭 Issues 速览

| Issue | 状态 | 标题 | 当前仓库落地状态 |
|---|---|---|---|
| #2 | CLOSED | 构建可扩展的演讲与讲座架构师角色 | 已在 `roles/talk-lecture-architect/` 落地，并已合入 Issue #3 故事接口更新 |
| #3 | CLOSED | 构建故事与素材搜集大师并为历史教学讲座补充实证故事 | 已在 `roles/story-evidence-curator/` 落地，并完成 S1–S4 与蓝图 v2 对接 |
| #4 | CLOSED | 构建兼顾讲座口语与学术语体的文本大师 | 已在 `roles/text-master/` 落地 |
| #5 | CLOSED | 构建需求前置澄清与放行的意图审计师 | 已在 `roles/intent-auditor/` 落地 |
| #6 | CLOSED | 构建内部资料优先的本体知识库搜集整理师 | 原稿在 `docs/roles/personal-knowledge-corpus-curator.md`，并已补齐 `roles/corpus-curator/SKILL.md` |
| #8 | CLOSED | [P1] 补齐重庆赛课讲稿并修复配套材料断链 | `讲座成稿_重庆赛课优化版.md` 与配套包已在 `outputs/ai-history-lecture/` 对齐 |
| #10 | CLOSED | [P1] 将 150 分钟预算统计改为可重复计算 | `tools/audit_lecture_budget.py` 与 12 项测试已落地并通过验证 |

### 3.2 开放 Issues（#1, #7, #9, #11）详细进展与剩余缺口

| Issue | 优先级 / 状态 | 当前进展 | 剩余缺口（阻断验收项） | 下一步建议 |
|---|---|---|---|---|
| **#1** `我的写作产品经理` | 总体愿景 / **OPEN** | 1. 5 大核心专业角色（`intent-auditor`、`corpus-curator`、`talk-lecture-architect`、`story-evidence-curator`、`text-master`）已全部以统一 `roles/<role-id>/SKILL.md` 契约集结入主库。<br>2. 首个端到端讲座交付集（`outputs/ai-history-lecture/`）及预算/来源自动化审计工具已成型。 | 1. 尚无可执行的产品经理编排引擎/Web Studio（多角色调度、工单流转、Tana/Obsidian/CNKI 连接器编排与自检门禁）。<br>2. 缺少统一的“主编/写作产品经理”主控编排协议与持久化项目状态模型。<br>3. 各阶段审校（Editorial Review）与溯源审计报告仍靠手工 Markdown 触发，尚未与 CI/应用状态机绑定。 | 将 5 个角色接入统一编排内核与本地工作台（`src/` + `web/`），落地阶段门禁、素材溯源校验与一键交付流水线。 |
| **#7** `[P0] 补齐代码级审计的目标仓库、PR 与基线` | **P0 / OPEN** | `MIT公理设计审计报告.md` 已明确当前审计仅覆盖文档交付链、不作为源码合并放行意见；三个外部产品仓库本地 HEAD 快照已在 `演示演练证据.md` 与 `sources.yaml` 中初步记录。 | 1. 本仓库在基线 `2cb032a` 上尚无应用源码目录与 PR diff（待本轮平台化源码合入后方可启动代码级审计）。<br>2. 三个外部产品仓库（`lesson-plan-web-2`、`Plug-ins/wps`、`doubao_plug-ins/issue-1`）缺少公开/受控远程 URL、明确评审 PR/提交范围、干净工作树基线以及可复现测试命令。 | 本仓库源码合入后固定新基线 SHA，针对 `src/`、`web/`、`tools/` 开展真正的 FR→模块→类/函数级公理审计；外部产品则由维护者指定干净 release/tag 与 PR 范围。 |
| **#9** `[P1] 建立可复核的来源清单并校验关键主张` | **P1 / OPEN** | `sources.yaml`（13 条记录）与 `tools/check_sources.py` 已集成；`来源与成稿审计.md` 中所有 13 个 `来源记录 ID` 均已挂接，非严格校验 **0 errors**。 | **12 / 13 条来源仍为 `needs_verification`**（导致 `check_sources.py --strict` 仍会非零退出）：<br>- 4 条本地私人笔记缺不可变版本或仓库内受控引用；<br>- 3 条外部代码库（`lsflow.net`、WPS、豆包）工作树处于 `dirty` / `dirty_untracked` 且缺远程 URL；<br>- 5 条史料/会议/Tana 条目（杰斐逊晚年引文、国会图书馆条目、《李鸿章传》版本页码、北京会议议程链接、Tana 节点 ID）仍缺可定位书目或节点定位。 | 逐条补齐 5 条公开史料与会议的权威 URL/版次页码；为 3 个外部代码库固定干净 release/commit；为私人笔记与 Tana 语料建立脱敏哈希或受控定位元数据。 |
| **#11** `[P1] 为三类现场演示补齐版本化演练与降级证据` | **P1 / OPEN** | `outputs/ai-history-lecture/演示演练证据.md` 已建立三类演示（`lsflow.net`、WPS 网页课件加载项、豆包放映窗口）的静态代码快照、前置条件、预期结果与降级清单框架。 | 1. **三类演示均处于“未运行”状态**，无真机执行日期、执行人及通过记录。<br>2. WPS 与豆包本地代码库有未提交改动，尚无指定干净发布快照。<br>3. 缺少脱敏操作录屏、关键界面静态截图、离线流程纸卡以及非主讲人实操离线切换的实测证据。 | 维护者指定三案例干净版本/环境，完成一次真机全流程 + 断网降级实测，将脱敏录屏/截图位置与运行结果回填至 `演示演练证据.md`。 |

---

## 4. 整合后验证命令与原始输出

### 4.1 预算统计校验：`python3 -B tools/audit_lecture_budget.py`

- **退出码**：`0`
- **摘要**：
  - `standard`（`outputs/ai-history-lecture/讲座成稿.md`，SHA-256 `cd36258b...9b90c6`）：0–150 分钟连续 10 段，16,845 码点，按 220 码点/分估算 76.57 分钟，其余 73.43 分钟为互动/演示/休息空间。
  - `chongqing`（`outputs/ai-history-lecture/讲座成稿_重庆赛课优化版.md`，SHA-256 `d4c5aa27...13690a`）：0–150 分钟连续 8 段（含独立 60–65 分钟中场休息），17,852 码点，估算 81.15 分钟，其余 68.85 分钟为互动/演示/休息空间。

```json
{
  "chars_per_minute_assumption": 220.0,
  "expected_minutes": 150,
  "reading_time_is_estimate": true,
  "variants": {
    "standard": {
      "input_file": "/Users/zhoujun/development/report_paper-/outputs/ai-history-lecture/讲座成稿.md",
      "input_sha256": "cd36258b1a7fc51809fd5f8e29be6db7be71456851bbdb9fca970eb0999b90c6",
      "expected_minutes": 150,
      "chars_per_minute_assumption": 220.0,
      "schedule_start_minute": 0,
      "schedule_end_minute": 150,
      "scheduled_minutes": 150,
      "readable_codepoints": 16845,
      "estimated_reading_minutes": 76.57,
      "schedule_minutes_not_estimated_as_reading": 73.43
    },
    "chongqing": {
      "input_file": "/Users/zhoujun/development/report_paper-/outputs/ai-history-lecture/讲座成稿_重庆赛课优化版.md",
      "input_sha256": "d4c5aa27a608938e197dcdf7c06f6ff7f30ee43cad825ecb18a36a74cd13690a",
      "expected_minutes": 150,
      "chars_per_minute_assumption": 220.0,
      "schedule_start_minute": 0,
      "schedule_end_minute": 150,
      "scheduled_minutes": 150,
      "readable_codepoints": 17852,
      "estimated_reading_minutes": 81.15,
      "schedule_minutes_not_estimated_as_reading": 68.85
    }
  }
}
```

### 4.2 来源清单校验（非严格模式）：`python3 -B tools/check_sources.py`

- **退出码**：`0`

```text
PENDING: training-pain-reflection-20260521: needs verification — 作者个人经验与判断，不是大样本实证结论。文件在当前工作站可读，但未纳入本仓库且没有不可变版本。
PENDING: training-practice-smoke-20260426: needs verification — 作者个人反思；不据此推出行业总体比例。文件在当前工作站可读，但未纳入本仓库且没有不可变版本。
PENDING: student-dialogue-case-20261018: needs verification — 单一课堂观察个案，不代表所有学生的普遍态度。未提供稳定版本或原文页段。
PENDING: teacher-student-ai-principle-20261020: needs verification — 产品设计价值规范，不是经实证验证的普遍效果主张。未纳入本仓库且没有不可变版本。
PENDING: lesson-plan-workflow-steps: needs verification — 这些文件按可用本机外部检出的 HEAD 基线检查；工作树并非 clean，存在未跟踪文件 docs/audits/2026-11-26-security-inspection.md，因此整份检出状态标为待核。清单未记录远程 URL，读者不能仅凭本清单直接访问该仓库；也不证明线上部署版本、性能或所有讲稿中的产品描述。
PENDING: wps-interactive-web-addon: needs verification — 列出的同步文件未显示本地修改，但外部仓库当前工作树有未提交改动（包括 server/main.go、package 与安装文件）；全屏、打包、现场可用行为不能由基线提交单独确认。
PENDING: doubao-presentation-window-prototype: needs verification — 窗口定位相关源码和 README 在外部工作树中有未提交修改；当前基线 SHA 只是已提交基线，不代表讲稿描述的最新运行状态。手机输入等分支仍未核验。
PENDING: jefferson-late-recollection: needs verification — 当前材料未给出原始手稿、权威转录、版本或页码；引文归属与措辞均未独立确认。不得作为已核实的一手引文引用。
PENDING: loc-history-primary-materials: needs verification — 来源审计只写机构名，没有馆藏条目、稳定链接或页码。确认具体馆藏前不能支撑特定史实断言。
PENDING: li-hongzhang-quote-edition: needs verification — 目前没有版本、出版信息、页码或可定位原文；需核对文本、断句和引用范围。
PENDING: beijing-ai-education-conference-titles: needs verification — 未给出活动全名、日期、公开议程/网页或报告题目原文；在补充材料前应标作作者的研判依据，不称为会议官方共识。
PENDING: tana-personal-notes: needs verification — 当前仓库没有节点 ID、标题清单或上下文定位；不把未定位的语料视为已复核证据。
Checked 13 sources: 1 publicly locatable, 0 fixed local checkout only, 12 pending verification, 0 errors.
```

### 4.3 预算单元测试

- **环境差异发现**：本机 Python 3.13 的全局 `site-packages` 中存在第三方包 `/Library/Frameworks/Python.framework/Versions/3.13/lib/python3.13/site-packages/tests/__init__.py`（触发 Ultralytics 导入），当仓库 `tests/` 目录无 `__init__.py` 时，直接运行 `python3 -m unittest tests/test_audit_lecture_budget.py` 会被全局 `tests` 包遮蔽而报 `ModuleNotFoundError: No module named 'tests.test_audit_lecture_budget'`。
- **推荐运行命令**：`python3 -B -m unittest discover -s tests -p "test_audit_lecture_budget.py" -v`（或直接 `python3 -B tests/test_audit_lecture_budget.py -v`；后续 Wave 2 可考虑在 `tests/` 补建 `__init__.py` 或通过 `pytest` 运行以彻底避免命名空间遮蔽）。
- **退出码**：`0`（12 项全部通过）

```text
test_accepts_contiguous_lower_and_upper_style_time_ranges (test_audit_lecture_budget.AnalyzeMarkdownTests.test_accepts_contiguous_lower_and_upper_style_time_ranges) ... ok
test_nested_absolute_subheadings_do_not_split_schedule (test_audit_lecture_budget.AnalyzeMarkdownTests.test_nested_absolute_subheadings_do_not_split_schedule) ... ok
test_nonspoken_appendix_at_peer_or_ancestor_level_is_excluded (test_audit_lecture_budget.AnalyzeMarkdownTests.test_nonspoken_appendix_at_peer_or_ancestor_level_is_excluded) ... ok
test_rejects_nonpositive_reading_rate (test_audit_lecture_budget.AnalyzeMarkdownTests.test_rejects_nonpositive_reading_rate) ... ok
test_rejects_schedule_gap (test_audit_lecture_budget.AnalyzeMarkdownTests.test_rejects_schedule_gap) ... ok
test_rejects_schedule_overlap (test_audit_lecture_budget.AnalyzeMarkdownTests.test_rejects_schedule_overlap) ... ok
test_rejects_wrong_start_or_end (test_audit_lecture_budget.AnalyzeMarkdownTests.test_rejects_wrong_start_or_end) ... ok
test_keeps_markdown_link_label_not_url (test_audit_lecture_budget.CountReadableCodepointsTests.test_keeps_markdown_link_label_not_url) ... ok
test_removes_headings_formatting_code_and_stage_cues (test_audit_lecture_budget.CountReadableCodepointsTests.test_removes_headings_formatting_code_and_stage_cues) ... ok
test_file_report_contains_sha_and_rate_assumption (test_audit_lecture_budget.ResolveVariantTests.test_file_report_contains_sha_and_rate_assumption) ... ok
test_missing_variant_prints_actionable_error (test_audit_lecture_budget.ResolveVariantTests.test_missing_variant_prints_actionable_error) ... ok
test_variants_are_separate_inputs (test_audit_lecture_budget.ResolveVariantTests.test_variants_are_separate_inputs) ... ok

----------------------------------------------------------------------
Ran 12 tests in 0.002s

OK
```

### 4.4 五大角色入口验证

```text
roles/corpus-curator/SKILL.md
roles/intent-auditor/SKILL.md
roles/story-evidence-curator/SKILL.md
roles/talk-lecture-architect/SKILL.md
roles/text-master/SKILL.md
COUNT=5
```
