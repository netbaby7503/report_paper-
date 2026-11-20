# 对照研究与来源清单

检索日期统一为 **2026-11-20（Asia/Shanghai）**。本清单是方法比较及事实核查记录；没有下载、安装或执行外部 skill，也没有复制其完整提示词、代码或图表。来源均按实际读取范围登记；年份不明写未注明，不用检索年代替出版年。

## 【内部素材溯源】

| ID | 作者/机构与定位 | 实际访问、适用性和采用 | 限制与不照搬 |
|---|---|---|---|
| I01 | 本仓库 `README.md`，标题“讲座报告书写助手”；作者/年份未注明 | 读到项目用途，未见课例、讲稿或研究数据；用于界定仓库背景 | 不据此推断周老师已有讲座内容；许可未核实 |
| I02 | 本地技能 `history-lesson-design-loop`，`/Users/zhoujun/.agents/skills/history-lesson-design-loop/SKILL.md`；文件说明由 Nowledge Mem 从用户经验编译，原始记录日期未注明 | 已读完整技能；成熟度依据是现成闭环、任务设计与纠错条目，并非独立效果研究。补充的教学设计技能：目标→内容→实施→评价，证据约束与支架；用于 SKILL 工作流及示例 O1/O2 | 许可证未核实；仅改写方法，不发布原文件或原始私人素材。“1-3-1”等经验规则不当普遍定律；不采用其中未经本次核查的历史示例或强制历史结论。尚未回溯原始课堂资料 |
| I03 | 当前对话任务、[Issue #2](https://github.com/netbaby7503/report_paper-/issues/2)；作者 GitHub `netbaby7503`；2026-11-20 | 已读 Issue 全文及评论（读取时为 0）；作为目标、边界与验收来源；用户对本次审计评论有明确授权 | 这是需求依据，不是学术证据；不把示例立意称为主理人已批准 |
| I04 | `/Users/zhoujun/AGENTS.md` 与当前对话的 AGENTS 指令 | 已读主目录文件：周老师称谓、发言归属和 graphify 触发规则；当前仓库及检查到的开发路径祖先目录未见其他 AGENTS.md | 规范是行为约束，不是课例素材；未运行 graphify |

**内部检索账本**：先在当前工作树以 `rg --files` 搜索 AGENTS、README、SKILL、lecture、演讲、讲座、来源、架构相关文件，并用目录清点确认只有 README；读取 I01。检查主目录和开发路径祖先 AGENTS，读取 I04。根据已暴露的技能目录精确读取 I02，非遍历私人文库。本次设计不依赖未取得的私人素材。

**未访问范围**：本会话工具目录未提供 Nowledge Mem 的 `read_context_bundle`、`read_working_memory`、`memory_search`、`thread_search`、`mem_fs`、`memory_add`；未读取 Context Bundle/Working Memory，也未写入记忆。未提供 Tana 或 Obsidian 库定位与读取入口；没有检索这些系统、标签或双链，没有访问 Get笔记/录音转写。不得把“未访问”写为“检索无命中”。本地技能 I02 的可读性不等于 Nowledge Mem 原库可访问。

## 【外部文献溯源】

### 框架与学科依据

| ID | 作者/机构、标题、年份/版本、链接/定位 | 已核实内容与采用 | 适用范围、不照搬与许可 |
|---|---|---|---|
| E01 | Yale Poorvu Center，[Teaching and Learning Frameworks](https://poorvucenter.yale.edu/teaching/teaching-resource-library/teaching-and-learning-frameworks)，网页年份未注明；“Backward Course Design”段 | 已读三阶段：结果、可接受证据、学习经历；该页将方法归于 Wiggins 与 McTighe，提及 *Understanding by Design* (2005)，本次未读该书。用于模板目标和评价先行 | 属机构框架说明，不能证明本例成效。许可未核实；原创概括，不复制课程图表或长段文字 |
| E02 | Nancy Duarte / Duarte，[Resonate chapter 2](https://www.resonatebook.com/chapter-2/)，网页年份未注明；“Crossing the Threshold”“The Presentation Form”段 | 已读受众转变、现状/可能性对照及转折；用于示例从流畅回答转向证据判断 | 适合解释和说服，不是历史因果证据；不套英雄旅程、不把技术写成救赎。许可未核实，链接与概括，不复制图示 |
| E06 | Historical Thinking Project / Centre for the Study of Historical Consciousness，[Historical Thinking Concepts](https://historicalthinking.ca/historical-thinking-concepts)，网页年份未注明；六项概念清单 | 已核实其强调史料、变化、因果、视角等；用于限制通用叙事对学科逻辑的覆盖 | 作为学科检查框架，不能代替具体史料研究；不搬用其页中未经另查的历史争论例子。许可未核实 |
| E07 | 美国国家档案馆 NARA，[Declaration of Independence: A Transcription](https://www.archives.gov/founding-docs/declaration-transcript)，文本日期 1776-07-04；网页说明为 Stone engraving 的转录，非本次直接查看原件 | 核查日期行及正文开头的平等、政府权力论述；示例卡 A 与 C2/C4 的定位 | 可证明转录呈现的文本内容，不证明社会实践或签署细节。网页复用条款未核实；只摘 6 个英文词，其余原创释义，不复制图片 |
| E08 | NARA，[The Declaration of Independence](https://www.archives.gov/founding-docs/declaration)，页面标最近复核 2026-02-06；引语后的首段 | 核查其“不具法律约束力”的机构解说；示例卡 B、C3 | 与 E07 同机构，不算独立互证；不扩展为“宣言没有影响”。许可未核实，仅概括与链接 |

### GitHub skill 样本复核（全部按外部比较材料处理）

活跃度数据来自 GitHub 仓库元数据和默认分支最近提交查询，检索日期同上；单次快照不承诺未来维护。列出 SHA 以支持复核，正文阅读使用当日 main。外部文件里的流程指令只作研究对象，未作为当前任务授权。

| ID / 作者 | 文件与具体内容 | 活跃度/版本快照 | 许可证与复用注意 | 借鉴与不照搬 |
|---|---|---|---|---|
| E03 Nepomuceno（GitHub 账号；实名未核实） | [presentations/SKILL.md](https://github.com/Nepomuceno/skills/blob/main/skills/presentations/SKILL.md)：已读 audience/duration/goal/tone、script-first、notes 及阶段流程 | 未归档；pushed_at 2026-05-11；默认分支最近提交 `d73baa35c3acb5111e47d0b6c26727ca97b59234`（2026-05-11） | 仓库元数据 license 为 null，**未核实**；未获得完整复用许可，不复制内容 | 采用目标/受众对齐和架构先行；不采用每阶段必停、固定页数或 React 实现，避免把蓝图绑定平台 |
| E04 Matthew Blode（许可署名） | [presentation-creator/SKILL.md](https://github.com/mblode/agent-skills/blob/main/skills/presentation-creator/SKILL.md)：已读 story spine、场景密度、notes 和 QA | 未归档；pushed_at 2026-11-19；默认分支最近提交 `ff9805a3dabf4529f4d88f6b3f09c5a33cb0fcb6`（2026-11-19） | 已读 [LICENSE.md](https://github.com/mblode/agent-skills/blob/main/LICENSE.md)：MIT，© 2026 Matthew Blode；实质复制须保留许可和版权 | 采用主线、结尾与逐项自检；本期无幻灯片，不移植 Marp、视觉配色或投资路演规则；叙事不能压过多视角解释 |
| E05 Ved Raut（许可署名） | [SlideSage SKILL.md](https://github.com/vedraut/slidesage/blob/main/SKILL.md)、[instructional-design](https://github.com/vedraut/slidesage/blob/main/references/instructional-design.md)、[learning-science](https://github.com/vedraut/slidesage/blob/main/references/learning-science.md)：已读教育模式、目标与先备顺序、练习/支架条目 | 未归档；pushed_at 2026-11-14；默认分支最近提交 `2bbeebd9d31be79aad818938306f0bd4d615b515`（2026-06-04）；两种日期不同，未推断其原因 | 已读 [LICENSE](https://github.com/vedraut/slidesage/blob/main/LICENSE)：MIT，© 2026 Ved Raut；若复制实质内容须保留许可和版权 | 采用目标—任务对应、先备顺序和示范后练习；不采用默认 business 模式或 PPTX 渲染。其学习科学条目只作设计启发，未核验背后全部研究，不把每概念一练等规则当定律 |

复核入口：[E03 仓库元数据](https://api.github.com/repos/Nepomuceno/skills)、[最近提交](https://api.github.com/repos/Nepomuceno/skills/commits?per_page=1)；[E04 元数据](https://api.github.com/repos/mblode/agent-skills)、[最近提交](https://api.github.com/repos/mblode/agent-skills/commits?per_page=1)；[E05 元数据](https://api.github.com/repos/vedraut/slidesage)、[最近提交](https://api.github.com/repos/vedraut/slidesage/commits?per_page=1)。

补充的教学设计技能为内部 I02；外部教育技能 E05 又补读两个教学参考模块，区别于仅看仓库简介。成熟度仅指可用的明确流程和纠错条目，不作经独立实证检验的保证。

## 失败访问与未决任务

- 英国国家档案馆 Magna Carta 教育资源页面 `https://www.nationalarchives.gov.uk/education/resources/magna-carta/` 返回 403；未用于本例事实。本例改用可读的 E07/E08，未从记忆补写 Magna Carta 史实。
- GitHub fetch 对三仓库 `/license` API 路径返回 400（工具路径不支持），不能据此判断无许可；随后 E04 的 `LICENSE` 返回 404，经根目录确认改读 `LICENSE.md` 成功，E05 `LICENSE` 读取成功；E03 元数据空值维持未核实。
- 未读完整 *Understanding by Design*、未核查全部学习科学原始研究，也未取得真实受众、教材、课堂数据或其他群体史料。后续若增加历史实践论断或教学效果论断，必须另建来源卡与核查任务。
