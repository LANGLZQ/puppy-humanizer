# 小狗去AI味 puppy-humanizer v1.0.0

本地规则引擎：检测中文（兼英文）文案的 AI 腔并一键润色。
**诚实定位：规则法，不是大模型**——不联网、不调 API、不要账号，
无广告无会员。分数是风格指标，不是「是不是 AI 写的」鉴定。

## 功能
- **AI腔检测**：套话开头结尾（众所周知/综上所述/未来可期…）、AI黑话
  （赋能/抓手/闭环/颗粒度/底层逻辑…）、空泛升华、模糊归因、万能形容、
  英文 AI 词（delve/leverage/robust…）、不仅…而且/通过…实现等句式、
  连接词密度、句长波动（过于均匀）、一逗到底、句首重复、破折号/感叹号密度
- **可解释评分**：0-100 分 + 档位 + 逐条命中清单（类别/次数/样例/建议）
- **一键改写**：删套话与聊天残渣、黑话换大白话、拆「在…的过程中」框架、
  长句拆分、破折号/感叹号收敛；输出修复清单与改写前后评分对比
- **风格预设**：通用/口语/正式/小红书（短句分段）/学术
- **前后对比 diff**、**批量处理**（目录下 .txt/.md，单条失败不拖垮整批）
- **CI 拦稿**：`check --threshold 45` 评分超阈值退出码 2
- GUI：左原文右改写、评分、命中清单、diff 窗口、复制/保存

## 用法
```bash
python puppy_humanizer.py                 # 图形界面
python puppy_humanizer.py demo            # 内置AI腔示例跑一遍
python puppy_humanizer.py check 文章.txt
python puppy_humanizer.py check 文章.txt --json --threshold 45
python puppy_humanizer.py rewrite 文章.txt --style 口语 --diff
python puppy_humanizer.py rewrite 文章.txt --style 小红书 --out 改好.txt
python puppy_humanizer.py batch ./稿件 --out-dir ./改好 --style 通用
echo "众所周知，赋能闭环至关重要。" | python puppy_humanizer.py check -
python -m unittest discover -s tests -v
```

## 诚实短板
规则法天花板：只能查已知套路，新造的 AI 腔查不出；改写是替换/删除/拆句，
不会像大模型那样重组语序、补具体细节，个别替换可能生硬，**改完请人工通读**；
不补来源（模糊归因只删前缀）；分数低≠一定是人写的，高≠一定是 AI 写的。
