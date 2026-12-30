# 调研 RESEARCH（2026-12-23，browser.search 实查，只学思路不抄代码/词库自写）

## 搜了谁、抽什么、落地什么
| 对象 | 抽的优点 | 落地 |
|---|---|---|
| blader/humanizer（MIT，33 种 AI 写作模式，源自 Wikipedia 识别AI文本指南） | 模式目录化、先识别再改写、改写不删内容保原意、不编造事实、风格匹配（正式/口语） | 词库+句式分类检测、保事实只替换删除、风格预设 |
| judetelan/ai-humanizer | 确定性检测器（词法+文体统计双引擎）、0-100 评分档位、check 只读/audit 批量、退出码接 CI | 评分档位、check/batch 分工、--threshold 退出码 2 |
| codingrajan/humanizer-skills / kandaiiskandar/humanizer | 破折号滥用、AI 词汇表、三段排比、改写前后评分循环 | 破折号收敛、三段排比检测（≥2 次才报）、前后评分对比 |
| 中文去AI味：YottaMeta/yotta-humanize（元真，MIT，纯 Python 标准库） | 中文套话/黑话/聊天残渣分类、句长波动系数、连接词/逗号密度、确定性替换表、短文本不参与统计 | 中文词库自写同类、节奏统计、短文本豁免、修复清单 |
| libai-skill（中文去AI味） | 检测→改写→自检闭环、强度分档、连接词密度量化 | 检测-改写-再评分闭环、风格分档 |

## 没做什么及理由
- 大模型改写/语义重组：违离线纯标准库定位，且要 API 费用；规则法诚实标注。
- 抄各家完整词库/模式表：只学分类思路，词条按中文常见 AI 腔自写，
  未复制任何仓库文件。英文词表只收最常见的 delve/leverage 等通用词。
- AI 生成鉴定：分数是风格指标，README 明示不作鉴定结论，避免误伤。
- 语音校准（学作者文风）：需样本建模，v1 先做风格预设。
许可证：思路借鉴，代码与词库全部自写。

## 2026-12-23 本轮竞品搜索（助手五）
搜了：blader/humanizer v3.1(26模式/声音样本匹配/不编造事实/改写后复查残留)、Wikipedia Signs of AI writing、GPTZero(perplexity/burstiness)、Undetectable AI/StealthWriter/HIX(风格迁移订阅制，不学收费与绕检测定位)、中文去AI味工具。抽优点落地：voice_profile 从作者样本提取句长/逗号/破折号/连接词习惯（CLI voice）；check_facts 核对改写前后数字/日期/英文专名保全、新增即编造红旗（CLI facts，rewrite 自动打印核对）。没做：大模型语义重写、绕检测承诺。
