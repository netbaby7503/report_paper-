# Report Paper Studio v0.3 Issue 路线图与“确保程序可用”映射

- **编制日期**：2026-12-22
- **目标仓库**：`netbaby7503/report_paper-`（`/Users/zhoujun/development/report_paper-`）
- **基线 `main` SHA**：`2cb032a86fc8a8233a42ea795b9830fc131ea43c`（短 SHA：`2cb032a`）
- **前置参考**：
  - [progress-audit.md](progress-audit.md)（多 Worktree 整合与既有 Issue #1–#11 审计）
  - [code-audit-baseline.md](code-audit-baseline.md)（v0.2.0 MIT 公理设计 FR/DP 与 API 契约基线）
  - [cua-test-report.md](../eval/cua-test-report.md)（v0.2.0 6/6 端到端 GUI 验收测试与 3 项视觉缺陷记录）

---

## 1. v0.3 总体目标：从“可演示原型”走向“每日可用工作台”

v0.2.0 已完成 5 角色规范统一、本地零依赖 Web Studio、6 阶段小样生成、质量红线评分引擎、Marp 导出引擎及 6/6 端到端 GUI 验证。但对照周老师日常备课/讲座写作的真实使用链路，仍存在 4 类决定“**确保程序可用**”的关键工程缺口：

1. **后端能力未闭环到前端 + 实测视觉瑕疵**（#12）：质量红线评分与 Marp 导出已在 API 就绪但工作台不可见；1440px 截图存在演练卡片裁切、同名成稿难分辨、Toast 遮挡。
2. **项目管理仅有单向生成，缺乏完整写作编辑闭环**（#13，**P0**）：生成蓝图后无法原地编辑、实时估算口播速度、保存更新、单项目导出或删除清理，无法承载高频日常写作。
3. **演练与来源核验无法服务端落盘**（#14）：桥接开放审计项 #9 与 #11，将浏览器内临时状态升级为持久化演练日志与无损来源备注覆盖层。
4. **缺少开箱自检与一键启动保障**（#15）：防止因 Python 版本、目录完整性、`PYTHONPATH` 或端口占用导致“在他人或现场电脑上跑不起来”。

---

## 2. 全量开放与新建 Issues 总览表（Open #1/#7/#9/#11 + v0.3 #12–#15）

### 2.1 新建 v0.3 开发范围 Issues（MECE 四切片）

| Issue | 优先级 / 状态 | 标题与链接 | 归属开发切片（Owner Slice） | 核心交付与验收标准 | 对“确保程序可用”的贡献 |
|---|---|---|---|---|---|
| **#12** | **P1** / OPEN | [[P1] 工作台 UI 实测缺陷修复与质量红线/Marp导出可视化](https://github.com/netbaby7503/report_paper-/issues/12) | **Frontend UI Polish & v0.2 Capability Exposure**<br>（`web/index.html`, `web/styles.css`, `web/app.js`） | 1. 修复 1440px 演练卡片版本 pill/核验行水平裁切（`min-width: 0` + 折行）；<br>2. 成稿标签增加文件名/子目录区分徽标；<br>3. Toast 并发上限 1–2 条且可手动关闭；<br>4. 渲染 `GET /api/audit/quality` 100 分 5 维度 + 4 项硬红线与 `BLOCKED` 警示；<br>5. 提供一键调用 `GET /api/export/bundle` 下载 Marp 离线 `.md`。 | 消除实测界面遮挡与误选风险，把已有硬红线品控与一键离线演讲包导出真正交到用户手边。 |
| **#13** | **P0** / OPEN | [[P0] 补齐写作项目全生命周期编辑、实时讲速估算与导出闭环](https://github.com/netbaby7503/report_paper-/issues/13) | **Project Lifecycle & Authoring Workbench**<br>（`src/report_paper/pipeline.py`, `server.py`, `web/`, `tests/`） | 1. 新增 `GET/PUT/DELETE /api/projects/<id>`（路径安全校验、JSON + `blueprint.md` 同步持久化）；<br>2. 新增 `POST /api/tools/estimate-time`（与 `audit_lecture_budget` 同源可读码点与可配置讲速估算）；<br>3. 新增 `GET /api/projects/<id>/export`（支持 Markdown 蓝图与 Marp 幻灯片导出）；<br>4. Web 端跑通「生成 → 打开编辑 → 实时讲速 → 保存 → 导出 → 删除」全闭环并补齐单测。 | **核心 P0 可用性跃升**：把应用从一次性“演示生成器”升级为可反复打磨、即时控时、随时交付的日常写作工作台。 |
| **#14** | **P1** / OPEN | [[P1] 演练实测日志与来源核验备注持久化工作流](https://github.com/netbaby7503/report_paper-/issues/14) | **Persistence Workflow Bridging #9 & #11**<br>（`src/report_paper/audit_engine.py`, `server.py`, `web/`, `projects/*.json`, `tests/`） | 1. `GET/POST /api/rehearsal/logs` 持久化至 `projects/rehearsal_logs.json`，演练页支持提交与回看实测日志；<br>2. `GET/POST /api/audit/sources/note` 持久化至 `projects/source_verifications.json`，来源页支持保存候选链接/页码/跟进备注；<br>3. **无损与审计诚实约束**：绝不改写 `sources.yaml`，不静默将 `needs_verification` 升级为 `verified`；<br>4. 刷新/重启后记录完整保留，单测全过。 | 消除“勾选即忘、核验无处记”的断点，让用户直接在工作台持续沉淀真机演练证据（#11）与来源核验线索（#9）。 |
| **#15** | **P1** / OPEN | [[P1] 新增程序自检诊断命令 (doctor) 与一键启动脚本确保开箱可用](https://github.com/netbaby7503/report_paper-/issues/15) | **Runtime Diagnostics & Out-of-Box Launcher**<br>（`src/report_paper/cli.py`, `scripts/start_studio.sh`, `tests/`） | 1. `python3 -m report_paper doctor` 检查 Python >= 3.10、核心资产完整性、`projects/` 可写性、端口空闲状态及核心引擎冒烟（支持 `--format summary\|json`）；<br>2. 可执行 `scripts/start_studio.sh`（自动定位根目录、设置 `PYTHONPATH=src`、执行预检、检测端口冲突并打印本地访问地址）；<br>3. `bash -n` 语法校验与 `doctor` 单元测试全部通过。 | 保证在全新终端、教研机或离线演讲现场一键诊断并稳定拉起服务，真正落实“确保程序可用”。 |

### 2.2 既有持续跟踪开放 Issues（保留 OPEN，暂不关闭）

| Issue | 优先级 / 状态 | 标题与链接 | 当前进展与阻塞归属 | 验收标准 / 关闭前置条件 | 对“确保程序可用”的贡献 |
|---|---|---|---|---|---|
| **#1** | 总体愿景 / OPEN | [我的写作产品经理](https://github.com/netbaby7503/report_paper-/issues/1) | **总控统筹（PM / Architecture）**<br>v0.2.0 Web Studio 与 5 角色集结已完成并同步评论；v0.3 拆解为 #12–#15。 | 完成 v0.3 四项可用性闭环（#12–#15），并推动外部依赖项（#7/#9/#11）达到交付放行口径。 | 锚定产品顶层北极星：确保 5 角色编排、素材溯源、质量闸门与最终交付构成端到端可用产品。 |
| **#7** | **P0** / OPEN | [[P0] 补齐代码级审计的目标仓库、PR 与基线](https://github.com/netbaby7503/report_paper-/issues/7) | **本仓库基线已完成 / 外部仓库待维护者指定**<br>`docs/architecture/code-audit-baseline.md` 已覆盖本仓库 v0.2.0（`2cb032a`）FR/DP 与验证命令；3 个外部仓库仍待干净 release/PR。 | 维护者补充 `lesson-plan-web-2`、`Plug-ins/wps`、`doubao_plug-ins/issue-1` 的远程 URL、干净基线 SHA/PR 与测试命令后复审。 | 确保程序架构经得起公理级代码审查，且不混淆本仓库与外部未洁净仓库的放行边界。 |
| **#9** | **P1** / OPEN | [[P1] 建立可复核的来源清单并校验关键主张](https://github.com/netbaby7503/report_paper-/issues/9) | **内容与证据核验（人工/主理人 + #14 工具辅助）**<br>13 条来源均已挂接且非严格模式 0 errors；12/13 仍为 `needs_verification`。 | 逐条补齐公开史料版次/URL、外部代码库干净基线、私人语料脱敏定位，使 `tools/check_sources.py --strict` 达标。 | 守住内容真实性与溯源底线；#14 提供工作台内无损备注流，大幅降低逐条核验的摩擦成本。 |
| **#11** | **P1** / OPEN | [[P1] 为三类现场演示补齐版本化演练与降级证据](https://github.com/netbaby7503/report_paper-/issues/11) | **真机现场演练（主理人/演讲者 + #14 日志工具辅助）**<br>`outputs/ai-history-lecture/演示演练证据.md` 框架已就绪；3 类真机实测与离线录屏待补。 | 固定 3 个演示产品干净版本，完成真机在线+断网降级实测，回填执行记录与脱敏证据。 | 确保现场演讲“有网顺畅、断网不崩”；#14 提供服务端持久化演练日志支撑实测回溯。 |

---

## 3. 建议执行顺序与依赖关系（Wave 规划）

```mermaid
flowchart LR
    D["#15 doctor 与一键启动脚本"] --> V["v0.3 全量回归 & CUA 实测验收"]
    B["#13 P0 项目CRUD/讲速估算/导出闭环"] --> A["#12 UI 缺陷修复 & 质量红线/Marp 可视化"]
    C["#14 演练日志 & 来源备注持久化"] --> A
    A --> V
    V --> M1["更新 #1 总控验收 & 支撑 #9/#11 日常推进"]
```

- **并行后端引擎切片**（无文件写冲突或低冲突）：
  - **切片 1（#13，P0）**：项目生命周期 CRUD + 实时讲速估算 + 单项目导出 API。
  - **切片 2（#14，P1）**：`rehearsal_logs.json` 与 `source_verifications.json` 无损持久化 API。
  - **切片 3（#15，P1）**：`report_paper doctor` 自检命令与 `scripts/start_studio.sh` 启动器。
- **前端集成与视觉修复切片**（#12 + 接入 #13/#14 UI）：
  - 一次性修复 3 项 CUA 视觉缺陷，接入质量评分/硬红线面板、Marp 导出按钮、项目原地编辑/实时讲速/导出删除、以及演练日志与来源备注持久化表单。
- **最终验收门槛（“确保程序可用”定义）**：
  1. 新终端运行 `./scripts/start_studio.sh --check` 与 `PYTHONPATH=src python3 -m report_paper doctor` 返回退出码 `0`；
  2. 全量 `unittest` + `tools/audit_lecture_budget.py` + `tools/check_sources.py` + `node --check web/app.js` 全绿；
  3. 真实浏览器端到端回归覆盖新增编辑/讲速/导出、日志/备注刷新持久化、质量硬红线可视化及 3 项视觉修复截图核验。
