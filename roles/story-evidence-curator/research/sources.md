# 研究来源与检索账本

检索日统一为2026-11-20（Asia/Shanghai）；发布日期不明则明示，不用检索日代替。基线 main `2cb032a86fc8a8233a42ea795b9830fc131ea43c`；只改本任务角色及讲座蓝图必要接口。下列是来源研究，不安装、运行或复制外部skill；所有方法文本为本次原创表述。

## 【个人库素材溯源】

| ID | 实际工具/检索式/定位 | 已读与可用范围 | 未核/公开边界 |
|---|---|---|---|
| I01 | Readwise `readwise_search_highlights`，vector_search_term“历史叙事为什么 怎么做 课堂如何落地”；命中1063817465，王德金《历史叙事为什么、怎么做、课堂如何落地》；[私人定位](https://readwise.io/open/1063817465) | 读到长摘录，六条原则及二手引文作为方法/检索线索；Reader `reader_search_documents` query“历史叙事为什么”及`reader_get_document_details`，取得文档01m4kcs4bf4mxn52xtyrdar0gj，页面自署“结构化教学研究”，显示2026-10-10 | Reader返回无原公众号URL，故不伪称已核外部首发；二手学者引文、课标引文、帝王数字未采用为事实。库内容只留必要书目、状态与线索，无全文复制 |
| I02 | 同工具“好课三要素 故事学法灵”；600406651、600405631；[定位](https://readwise.io/open/600406651) | 读到摘录，库作者字段CNKI，标题含戴加平；正确区分平台与作者。可作教学意见候选 | 原刊全文未取得，卷期页码未从原文核实。外部嘉兴学院人文社科处2015-11-07名单第37条可核完整题名《好课三要素：故事、学法、灵魂——“一节好的历史课”标准之我见》、作者戴加平、刊物《历史教学》；[机构名单](https://skc.zjxu.edu.cn/info/1013/2526.htm)。名单不是原文或效果证据，不引用二手页码 |
| I03 | 同工具“基于多元文献史料的史料研习教学”；716114367；[定位](https://readwise.io/open/716114367) | 库作者刘金鹏，题名《教学·历史 \|基于多元文献史料的史料研习教学》；只读到教学目的、材料选择、问题和活动相关摘录 | 搜索同名/作者未取得可核原刊全文、刊期/页码/首发日；不把摘要意见当原始效果研究，不转贴摘录 |
| I04 | CUA原生Tana应用 inc.tana.tana，home.tana.inc 当前账号Home；Search分别输入“郑和”“福琼”“高品质课堂” | 前两次显示No results；第三次No exact matches并列相关文档标题。未打开无关文档，未发送AI消息、改写笔记或导出库 | 未取得指定节点正文和来源；“郑和下西洋的史料缺失严重”“1849年英国园艺师福琼盗取茶苗”“我把高品质课堂开发成一个应用”来自任务转述的先前可见界面，本次未复核；不是证明无素材。此Tana入口不能等同全部旧库。本人经验待周老师裁定，未写第一人称 |
| I05 | 本会话ALL_TOOLS定向查context_bundle/working_memory/mem_fs/memory_search/thread_search/tana | 未暴露Nowledge Mem/Tana专用工具；Nowledge Mem Context Bundle、Working Memory、其他个人笔记库未访问；未写memory_add | 工具不可用不是库中无材料；仓库文档暂作可追溯工作记忆，不声称写入知识库 |

工具纠错：首次`list_highlights`误传单条id，服务忽略该筛选而返回默认首页100条；未导出/遍历全库，未落盘全文，发现后停止列表并改用定向搜索。首次搜索误用query被schema拒绝后改用vector_search_term；不把拒绝当零命中。Reader仅查指定条目。Tana搜索限当前可访问范围；无需重启更新，未更改其库数据。

## 【外部来源：档案与事实】

| ID/类型 | 作者/机构、标题/日期、定位 | 核查状态与限度/引用权利 |
|---|---|---|
| A01 / C＋原件图像入口 | NARA，[Declaration of Independence](https://www.archives.gov/historical-docs/declaration)，图注及首段；最后复核2016-09-26；原文物1776；RG360，Miscellaneous Papers of the Continental Congress, 1774–1789 | 已读馆藏说明与原图链接；不是亲眼查验实体。S1只取通过/开始签署与物件。可展示[机构提供的签署本图像](https://www.archives.gov/files/historical-docs/doc-content/images/declaration-of-independence-m.jpg)，清晰版入口[高分辨率页](https://www.archives.gov/founding-docs/downloads)。未以AI增强原图；讲座可用图注释义定位 |
| A02 / C | NARA，[Creating the Declaration: A Timeline](https://www.archives.gov/founding-docs/timeline)，July 4 / July 19 / August 2三条，最后复核2021-10-07 | 已读；S1日期步骤依据。个别成员晚签日期未继续回到原始记录，排除；不是以一个数字证明全部签署情况 |
| A03 / C | LOC，[Declaring Independence: Drafting the Documents—Timeline](https://loc.gov/exhibits/declara/declara2.html)，1776-07-19及08-02条，网页年份未注明 | 已读，对照步骤；无独立史料链承诺。不采用页面天气、存世份数、战争细节；本卡不需这些细节 |
| A04 / P（现代编辑转录） | Abigail Adams，致John Adams，1776-03-31至04-05；MHS，[Adams Family Papers: An Electronic Archive](https://www.masshist.org/digitaladams/archive/doc?id=L17760331aa)，文档ID L17760331aa，手稿第2页转录“Remember the Ladies”段；4页原信 | web抓取502后以urllib读取机构HTML转录成功；原稿收藏、页数及转录来源在尾注；Butterfield编 *Adams Family Correspondence* vol.1，Belknap Press/Harvard UP，1963。只摘3词，其余释义；没有目验放大手稿。电子编辑与图像许可未核全，不整信/原图再分发 |
| A05 / A04衍生副本 | GMU CHNM保存[电子版打印PDF](https://chnm.gmu.edu/mcpstah/wordpress/wp-content/themes/tah/files/adams_remember-the-ladies_1776.pdf)，PDF第2页诉求段，第4页来源说明 | 已读可定位副本，说明与A04同源；PDF页码与手稿页码不可混称。此处不拿副本作独立互证，不全文拷贝 |
| A06 / C | English Heritage，[Robert Fortune](https://www.english-heritage.org.uk/visit/blue-plaques/robert-fortune/)，Gardener to Plant Collector及The ‘Tea Thief’；个人作者/发布日期未注明 | 已读机构介绍，S3候选线索；未读Fortune原书及公司原档，不采1849日期、数量、经济单因果结论。页内图片有English Heritage及Getty标识，不复制；1853地图原图源未核 |
| A07 / 机构工具边界 | 香港天文台，[Gregorian-Lunar Calendar Conversion Table](https://www.weather.gov.hk/en/gts/time/conversion.htm)，年份选择说明 | 确认仅1901–2100，不能支持雍正七年；试探1729e.pdf失败。S4不核准数字、不声称证伪；需清代官方历书及原始活动记录，不能用无记录推休息 |
| A08 / 使用政策 | NARA，[Privacy and Use Policies](https://www.archives.gov/global-pages/privacy.html)，Copyright段 | 政策说明网站材料一般可复用但可能含受保护内容，用户须判断具体限制；本次不再分发图片，提供原链接、馆藏标识、短引和原创释义。不是对所有第三方材料做无限许可保证 |

外部补证检索：`site.archives.gov declaration July 19 August 2 signed`；`Abigail Adams March 31 1776 remember ladies`；`Robert Fortune site.kew.org tea`（未取得Kew可用材料，转A06）；`雍正七年 384 8`、`雍正七年 休息`（未取得可用原出处）；戴加平/刘金鹏完整题名。搜索出现的新闻、论坛、小说和无出处数字未作为历史事实。Founders Online试探URL不可读/空，未使用其文档编号为证据。

## 【外部来源：框架比较】

以下额外比较OHA与DIG两个成熟框架，另复核三个指定起点；成熟指机构持续使用、流程清楚，不等于实证有效。版本/检索日及许可按实际可见范围登记；只原创概括，不复制图表/问卷/完整skill。

| ID | 来源与读取范围/版本 | 用途与不照搬 | 许可状态 |
|---|---|---|---|
| M01 | LOC [Teacher's Guides and Analysis Tool](https://www.loc.gov/programs/teachers/getting-started-with-primary-sources/guides/)；主网页首次403，后由搜索索引读取；[Analyzing Primary Sources PDF](https://memory.loc.gov/static/programs/teachers/getting-started-with-primary-sources/documents/Analyzing_Primary_Sources.pdf)索引可读；检索日如上 | 观察、反思、提问可往返，用于卡中区分观察与推断；不是僵硬三步，也不保证细节真伪或教学效果 | 具体PDF再分发许可未核；不复制表格 |
| M02 | Smithsonian Institution Archives，[How to Do Oral History](https://siarchives.si.edu/history/how-do-oral-history)首次正文受阻，搜索索引及[2020指南PDF](https://siarchives.si.edu/sites/default/files/pdfs/How_to_Do_Oral_History_Guide_2020.pdf)可读；重点印刷页1–6（PDF页2–7）与目录 | 借鉴访前准备、开放提问、完整保留与亲历定位；不能把记忆当完整现场，也不照搬固定访谈时长/删除录音等操作 | 具体指南复用许可未核；链接与原创概括；无新采访 |
| M03 | Yihan Zhao，[storytelling-skill](https://github.com/yihanz/storytelling-skill)，README、SKILL.md及LICENSE；SHA `cf640b5c038eaf2cfd9d0ae9c1f6849db1a3bbec`，2026-08-13；正文读取有输出截断，仅评已读truth rules/边界 | 明确真值边界、轶事不代表基率；其本身不承担搜集核查，本角色补证流程是独立原创。不是学生效果证据；未采用其架构、模板或提示词 | PolyForm Internal Use License 1.0.0及额外个人使用/个人间分享许可；组织部署、产品捆绑须另获许可，非MIT。只比较不移植，未安装执行 |
| M04（额外1） | Oral History Association，[Principles and Best Practices](https://oralhistory.org/principles-and-best-practices-revised-2018/)（2018通过，档案部分2019、补充2022）；另读[Core Principles](https://oralhistory.org/oha-core-principles/)及[Best Practices](https://oralhistory.org/best-practices/) | 将访谈视作协作与记忆材料，权限与语境贯穿使用；用于口述卡双日期/原录音/授权字段。不是要求把所有书信当访谈，也不据此认证回忆细节 | 网站©OHA，未查得本次复用授权；仅概括链接，不复制文本/表单 |
| M05（额外2） | Digital Inquiry Group，[Historical Thinking Chart](https://www.inquirygroup.org/history-lessons/historical-thinking-chart)，网页读到sourcing/contextualization/corroboration/close reading说明；年份未注明，页中仅西语版标2020-06-23更新 | 用于溯源、语境、互证、细读；图表下载需登录，本次未下载、不冒称已读全部图表。适合把故事变成判断任务，不能替代特定档案核查 | 尝试/terms路径不可读，本次未核完整条款；不复制其课件/图表或给开放许可保证 |

## 经验性主张的单独核查

R01：Avishag Reisman (2012), “Reading Like a Historian: A Document-Based History Curriculum Intervention in Urban High Schools,” *Cognition and Instruction* 30(1), 86–112，[DOI/出版者摘要](https://www.tandfonline.com/doi/abs/10.1080/07370008.2011.634081)。已读作者原研究摘要：236名11年级学生、旧金山5所高中、6个月准实验，报告四项测量的处理效应；本次未读完整统计与附录，不给效应量。它研究文献研读课程，未分离“故事”因素，更未研究生成式AI；只能说明相关方向有研究，不能证明本讲座、故事卡或AI提高学习效果。现代论文版权保留，仅书目与原创摘要。未找到本次设计的直接效果证据，因此蓝图全部教学活动继续标设计建议。

## 【推断/重构】与【未决事项】

解释与推断均逐卡标记；讲述版为原创中文释义，不声称原话。无戏剧性重构、合成人物、虚构对白或第一人称个人案例。未决：Tana指定正文/旧库、两篇教学文章原文、帝王历法与原始统计、Fortune原档与中印视角、受众/立意裁定、实际教学效果、若再分发图像的逐项权利。上述缺口分别限制对应候选或成效主张，不妨碍S1及S2的限定使用。
