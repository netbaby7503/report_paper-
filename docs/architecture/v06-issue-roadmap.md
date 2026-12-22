# Report Paper Studio v0.6.0 Issue 路线图与会场生产就绪映射

- **编制日期**：2026-12-22
- **目标仓库**：`netbaby7503/report_paper-`（`/Users/zhoujun/development/report_paper-`）
- **基线 `main` SHA**：`c6cbb24c4f80292a66400154d613e4d12e5ea69f`（短 SHA：`c6cbb24`，v0.5.0）
- **基线质量状态**：
  - 单元测试 `129/129` 全绿（含 `tests/test_architecture_axioms.py` 永久 AST 0-cycle DAG 守卫）；
  - `report_paper doctor` `8/8 PASS`；`verify_rehearsal_bundle.py --check-drift` `PASS + CLEAN`；质量评分 `A (96.5/100)`；
  - 既有 Issues `#1`–`#10`、`#12`–`#15` 已全部关闭，当前全仓仅剩 **1** 项持续跟踪 Open Issue：**`#11`**（待真机教室硬件实录签收）。
- **前置参考**：
  - [v03-issue-roadmap.md](v03-issue-roadmap.md)（v0.3.0 可用性闭环路线图参考）
  - [mit-code-audit-report.md](mit-code-audit-report.md)（MIT 公理设计代码级审计与 C-3 模块内聚观察项）
  - [code-audit-baseline.md](code-audit-baseline.md)（FR/DP 架构契约与验收基线）

---

## 1. v0.6.0 总体目标：迈向“U 盘带走即讲、版本有据可比、演练分级可签”的会场生产级交付

v0.5.0 已完成零依赖单文件离线 HTML 演讲器、A4 4 合 1 离线故障切换纸卡（`flow-cards.html`）以及实时环境漂移巡检，但在真正进入教室/赛课/公开讲座的生产交付场景前，仍有 3 项正交且高杠杆的工程缺口：

1. **离线全量打包与打印讲义最后一公里（#16）**：将分散在多目录的成稿、Marp 提词、离线 HTML 演讲器、自动尾注打印讲义、演练验收单、审计 JSON 及全量 `offline-fallback` 降级素材一键封装为标准库 `zipfile` 交付包，确保插上 U 盘即可在断网教室零风险开讲。
2. **多版本讲稿结构与字数对比能力（#17）**：围绕标准版（`讲座成稿.md`）、重庆赛课优化版（`讲座成稿_重庆赛课优化版.md`）与 `variants/` 变体，提供纯标准库 `difflib` 对比引擎与工作台交互视图，直观呈现相似度、字数/时长差值、标题树演变与着色 Diff Hunks。
3. **演练分级留痕、验收单导出与 `audit_engine` 架构减重（#18）**：清偿 MIT 审计观察项 C-3（`src/report_paper/audit_engine.py` 已膨胀至 `2,193` 行），抽离独立 `src/report_paper/rehearsal_service.py`，并为 `rehearsal_logs.json` 补齐真机/离线分级（`live_hardware` / `offline_fallback`）、证据路径（`artifact_path`）、单条删除及一键导出验收单，直接服务 **Issue #11** 的真机教室签收闭环。

---

## 2. v0.6.0 全量开放 Issues 映射表（新建 #16–#18 + 唯一遗留 Open #11）

### 2.1 新建 v0.6.0 开发范围 Issues（MECE 三切片）

| Issue | 优先级 / 状态 | 标题与链接 | 归属开发切片（Owner Slice） | 核心接口与代码落点 | 验收标准 |
|---|---|---|---|---|---|
| **#16** | **P1** / OPEN | [[P1] 一键打包 U 盘离线全量交付包 (ZIP) 与带自动尾注的打印版讲义导出](https://github.com/netbaby7503/report_paper-/issues/16) | **Stage Delivery & Citation-Compiled Export**<br>（`src/report_paper/exporter.py`, `cli.py`, `server.py`, `web/`, `tests/`） | • `GET /api/export/handout-html`<br>• `GET /api/export/zip`<br>• `python3 -m report_paper export --format handout\|zip`<br>• 纯标准库 `zipfile` 打包全量讲稿、Marp、离线 HTML 演讲器、打印讲义、演练验收单、审计 JSON 与 `offline-fallback/` 全资产 | 1. 打印版讲义具备自动编号尾注（关联 `sources.yaml` 且诚实保留核验状态）、A4 `@media print` 分页与 `cdn_leaks == 0`；<br>2. ZIP 交付包通过 `zipfile.ZipFile.testzip()` 无损校验、无路径穿越、内含全量 `offline-fallback` 与截图；<br>3. API / CLI / Web 导出入口均可用且单测全绿。 |
| **#17** | **P1** / OPEN | [[P1] 多版本讲稿差异对比器（标准版 vs 重庆赛课版 / 变体结构与字数 Diff）](https://github.com/netbaby7503/report_paper-/issues/17) | **Multi-Version Manuscript Comparator**<br>（`src/report_paper/manuscript_diff.py`, `server.py`, `web/` `view-manuscripts`, `tests/`） | • 新增独立模块 `src/report_paper/manuscript_diff.py`（纯 stdlib `difflib` + `text_utils`）<br>• `GET /api/manuscripts/compare?left=<id>&right=<id>`<br>• `view-manuscripts` 交互式多版本对比面板 | 1. 准确计算相似度（`similarity_ratio`）、字数/可读字符/时长 Delta、双栏标题树差异与结构化 Diff Hunks；<br>2. API 具备路径穿越防护与清晰 `400`/`404` 错误返回；<br>3. Web 端默认支持标准版 vs 重庆赛课版及任意变体互换对比，安全防 XSS，单测与 AST 0-cycle 守卫全绿。 |
| **#18** | **P1** / OPEN | [[P1] 演练分级实测日志、验收单导出与 audit_engine 模块化拆分 (C-3)](https://github.com/netbaby7503/report_paper-/issues/18) | **Rehearsal Service Modularization & Sign-off Workflow**<br>（`src/report_paper/rehearsal_service.py`, `audit_engine.py`, `storage.py`, `server.py`, `web/` `view-rehearsal`, `tests/`） | • 抽离 `src/report_paper/rehearsal_service.py`（接管巡检、漂移检测、演练汇总与验收单生成）<br>• `POST /api/rehearsal/logs` 增 `rehearsal_mode` (`live_hardware`\|`offline_fallback`) 与 `artifact_path`<br>• `DELETE /api/rehearsal/logs/<id>`<br>• `GET /api/rehearsal/certificate`（Markdown / JSON） | 1. `audit_engine.py` 显著减重并保持兼容 re-export，`tests/test_architecture_axioms.py` 校验 0 cycles；<br>2. 分级日志校验、历史兼容与原子删除全通过；<br>3. 验收单诚实区分真机实测与离线降级，绝不以离线测试替代真机签收；<br>4. Web `view-rehearsal` 完整接入并补齐单元测试。 |

### 2.2 既有唯一开放 Issue（保留 OPEN，待教室真机实录闭环）

| Issue | 优先级 / 状态 | 标题与链接 | 当前状态与诚实边界 | 关闭前置条件 | 与 v0.6.0 新建 Issues 的联动 |
|---|---|---|---|---|---|
| **#11** | **P1** / OPEN | [[P1] 为三类现场演示补齐版本化演练与降级证据](https://github.com/netbaby7503/report_paper-/issues/11) | **软件基线与离线降级完备 / 真机实录待主理人执行**<br>截至 `c6cbb24`，3 套离线降级页、`flow-cards.html` 纸卡及 `--check-drift`（5/5 `CLEAN`）已就绪；但三类现场产品（`lsflow.net`、WPS 互动网页加载项、豆包历史语境放映窗）的教室投屏设备真机操作录屏与断网切回实测仍诚实保持 `OPEN`。 | 在目标教室投屏设备上完成 3 案例真机在线演示与断网降级实测，登记脱敏录屏/截图定位，确认前置权限与版本基线一致并完成最终签收。 | • **#18** 直接提供 `live_hardware` 真机登记、`artifact_path` 证据挂载、误录删除与一键生成 Markdown/JSON 演练验收单（可直接回贴至 #11 闭环）；<br>• **#16** 将演练验收单与全量离线降级资产打包进 U 盘 ZIP，确保真机验收产物可直接带进现场。 |

---

## 3. 执行波次与模块依赖 DAG（MECE 零写冲突编排）

```mermaid
flowchart LR
    I18["#18 rehearsal_service 拆分与演练验收单"] --> I16["#16 打印版讲义 HTML 与 U 盘离线 ZIP 包"]
    I17["#17 多版本讲稿差异对比器 (manuscript_diff)"] --> REG["v0.6.0 全量回归 + AST 零环守卫 + CUA 验收"]
    I16 --> REG
    I18 --> I11["#11 教室真机演练实录与最终签收 (OPEN)"]
    I16 --> I11
```

### 3.1 波次建议
- **Wave A（后端独立核心引擎，可并行推进）**：
  - **切片 C（#18）**：先完成 `rehearsal_service.py` 抽离、`storage.py` 分级日志与删除逻辑、以及 `build_rehearsal_certificate()` 生成函数，为 #16 提供稳定的验收单产物接口。
  - **切片 B（#17）**：完全独立开发 `src/report_paper/manuscript_diff.py` 与 `/api/manuscripts/compare` 路由，与 `audit_engine` / `exporter` 零文件冲突。
  - **切片 A（#16）**：在 `src/report_paper/exporter.py` 中并行开发 STORM 风格尾注打印讲义（`export_handout_html`）及 `zipfile` 交付包组装骨架，合入 #18 验收单产物接口后完成全量 ZIP 联调。
- **Wave B（CLI & Web Studio 统一接线）**：
  - 统一更新 `cli.py`（`export --format handout|zip`）、`server.py` 路由汇总及 `web/` 三个视图增量（导出区、`view-manuscripts` 对比面板、`view-rehearsal` 分级日志与验收单按钮），避免多分支改写 `web/app.js` 产生合并冲突。
- **Wave C（发布门槛与端到端实测）**：
  - 全量测试、架构公理守卫、`doctor` 自检与浏览器交互验证。

---

## 4. v0.6.0 架构不变量与发版验收门槛

| 序号 | 质量门禁项 | 验证命令 / 检查方式 | 放行标准 |
|---|---|---|---|
| 1 | **零第三方运行时依赖** | 检查 `pyproject.toml` `dependencies = []` 与全量 `import` | 仅使用 Python >= 3.10 标准库（`zipfile`, `difflib`, `html`, `json` 等） |
| 2 | **AST 零循环依赖 DAG** | `PYTHONPATH=src python3 -B -m unittest tests/test_architecture_axioms.py -v` | 全包模块导入图 `0 cycles`，`rehearsal_service.py` 与 `manuscript_diff.py` 严格单向分层 |
| 3 | **离线零 CDN 泄露保证** | `_CdnLeakInspector` 校验 `handout-html` 与 ZIP 内全部 HTML 资产 | 所有离线 HTML 产物 `cdn_leaks == 0` |
| 4 | **ZIP 完整性与路径安全** | `zipfile.ZipFile.testzip()` + 条目路径遍历断言 | `testzip() is None`，无绝对路径、`..` 穿越或空文件损坏 |
| 5 | **全量回归与自检** | `PYTHONPATH=src python3 -B -m unittest discover -s tests -v` + `python3 -m report_paper doctor` + `node --check web/app.js` | 测试 100% PASS，`doctor` 全绿，前端语法零错误 |
| 6 | **审计与演练诚实边界** | 核查打印尾注与演练验收单输出语义 | 不篡改 `sources.yaml` 核验状态；不以 `offline_fallback` 冒充 #11 真机硬件签收 |
