"""小狗去AI味 puppy-humanizer 核心：本地规则引擎。

诚实定位：这是确定性规则法（词库+句式+节奏统计），不是大模型，
不联网、不调用任何 API。检测给可解释的命中清单；改写只做无歧义的
替换/删除/拆句，不编造事实、不补来源。分数是风格指标，不是
「是不是 AI 写的」鉴定结论。

思路借鉴（只学思路，词库与代码自写）：blader/humanizer 等技能的
「模式目录+先检测后改写+前后评分」流程、中文去AI味工具的
套话/黑话分类与节奏统计（句长波动、连接词密度）。
"""
import difflib, math, re
from collections import Counter

VERSION = "1.0.0"
STYLES = ("通用", "口语", "正式", "小红书", "学术")

# ---- 词库：(类别, 权重/次, [词], 建议) ----
_RULES = [
    ("套话开头结尾", 6, ["众所周知", "值得注意的是", "不难发现", "综上所述",
        "总而言之", "总的来说", "未来可期", "让我们一起", "接下来让我们",
        "在当今社会", "在当今时代", "随着科技的不断发展", "随着社会的不断发展",
        "随着时代的发展", "希望对你有所帮助", "希望这篇文章对你有所帮助",
        "如有任何问题", "随时告诉我", "如果你有任何疑问"],
     "删掉套话，直接说事"),
    ("AI黑话", 5, ["赋能", "抓手", "颗粒度", "底层逻辑", "心智", "打法",
        "链路", "闭环", "沉淀", "痛点", "生态位", "护城河", "组合拳",
        "新质生产力", "降本增效", "提质增效", "全方位", "多维度", "深层次"],
     "换成大白话（赋能→支持、抓手→切入点）"),
    ("空泛升华", 5, ["标志着", "彰显了", "彰显", "里程碑", "新篇章", "谱写",
        "见证了", "深刻诠释", "生动诠释", "深远影响", "重大意义",
        "至关重要", "不可或缺", "举足轻重", "熠熠生辉", "波澜壮阔"],
     "删升华词，留具体事实"),
    ("模糊归因", 4, ["专家指出", "业内人士表示", "据统计", "有研究表明",
        "相关数据显示", "普遍认为", "大家都知道"],
     "补真实来源，或删掉归因前缀"),
    ("万能形容", 2, ["显著提升", "有效提升", "大幅提升", "全面提升",
        "进一步优化", "不断完善", "持续推进", "积极探索", "深入探讨",
        "深度融合", "有机结合", "相辅相成", "息息相关"],
     "给具体数字/动作，少用万能搭配"),
    ("英文AI词", 4, ["delve", "leverage", "robust", "crucial", "pivotal",
        "furthermore", "moreover", "tapestry", "underscore", "foster",
        "showcase", "vibrant", "intricate", "testament", "landscape",
        "in today's world", "it's worth noting", "in conclusion"],
     "换普通词（delve→look into、leverage→use）"),
]
_CONNECTORS = ["此外", "然而", "因此", "从而", "进而", "与此同时", "与此同时",
               "一方面", "另一方面", "首先", "其次", "再次", "最后",
               "不仅如此", "换句话说", "也就是说", "总之", "由此可见"]
_PATTERNS = [
    ("不仅…而且句式", 4, re.compile(r"不仅[^。！？\n]{1,40}而且"),
     "拆成两句，或删掉一层递进"),
    ("通过…实现句式", 3, re.compile(r"通过[^。！？\n]{1,30}(实现|达到|完成)"),
     "改成主语+动词的直述句"),
    ("在…过程中", 3, re.compile(r"在[^。！？\n]{1,20}的过程中"),
     "直接说动作，删框架"),
    ("对于…而言", 2, re.compile(r"对于[^。！？\n]{1,15}而言"),
     "删掉，直接说"),
    ("既…又…", 2, re.compile(r"既[^。！？\n]{1,20}又"),
     "排比三连/双连用多了显模板"),
    ("三段排比", 3, re.compile(r"([^，。！？\n]{2,12})、([^，。！？\n]{2,12})、([^，。！？\n]{2,12})"),
     "三连排比偶尔用，别段段都有"),
]

def split_sentences(text):
    parts = re.split(r"(?<=[。！？!?…])\s*", text.strip())
    return [p.strip() for p in parts if p and p.strip()]

def _stats(text, sentences):
    chars = len(re.sub(r"\s", "", text))
    lengths = [len(re.sub(r"\s", "", s)) for s in sentences]
    avg = sum(lengths) / len(lengths) if lengths else 0
    var = (sum((x - avg) ** 2 for x in lengths) / len(lengths)) if lengths else 0
    cv = (math.sqrt(var) / avg) if avg else 0
    commas = text.count("，") + text.count(",")
    connectors = sum(text.count(c) for c in set(_CONNECTORS))
    bigrams = [text[i:i + 2] for i in range(len(text) - 1)
               if not text[i].isspace() and not text[i + 1].isspace()]
    ttr = (len(set(bigrams)) / len(bigrams)) if bigrams else 1.0
    starts = Counter(s[:2] for s in sentences if len(s) >= 2)
    repeated_start = max(starts.values()) if starts else 0
    return {"chars": chars, "sentences": len(sentences),
            "avg_sentence_len": round(avg, 1), "sentence_cv": round(cv, 3),
            "comma_per_100": round(commas * 100 / chars, 2) if chars else 0,
            "connector_per_1000": round(connectors * 1000 / chars, 1) if chars else 0,
            "dash_count": text.count("—") + text.count("--"),
            "exclaim_count": text.count("！") + text.count("!"),
            "bigram_ttr": round(ttr, 3), "repeated_sentence_start": repeated_start}

def analyze(text):
    """AI腔检测：返回 {score, verdict, findings, stats, suggestions}。
    findings 每条含类别/命中次数/样例/建议，可逐条核对。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("文本为空，没法检测")
    sentences = split_sentences(text)
    stats = _stats(text, sentences)
    findings, raw = [], 0.0
    for category, weight, words, suggestion in _RULES:
        hits, masked = [], text
        for w in sorted(words, key=len, reverse=True):  # 长词优先，避免彰显了/彰显重复计
            n = len(re.findall(re.escape(w), masked, flags=re.I))
            if n:
                hits.append((w, n))
                masked = re.sub(re.escape(w), "〇" * len(w), masked, flags=re.I)
        count = sum(n for _, n in hits)
        if count:
            findings.append({"rule": category, "count": count,
                             "samples": [f"{w}×{n}" for w, n in hits[:6]],
                             "suggestion": suggestion})
            raw += weight * count
    for name, weight, pattern, suggestion in _PATTERNS:
        found = pattern.findall(text)
        count = len(found)
        if name == "三段排比" and count < 2:
            continue  # 一次三连是正常修辞，成串才算模板味
        if count:
            findings.append({"rule": name, "count": count,
                             "samples": [str(f)[:24] for f in found[:3]],
                             "suggestion": suggestion})
            raw += weight * count
    # 密度与节奏（短文本不参与统计，避免小样本误判）
    if stats["chars"] >= 40 and stats["sentences"] >= 3:
        if stats["connector_per_1000"] > 12:
            findings.append({"rule": "连接词过密", "count": 1,
                "samples": [f"每千字 {stats['connector_per_1000']} 个连接词"],
                "suggestion": "删一半连接词，靠语序衔接"})
            raw += min(12, (stats["connector_per_1000"] - 12) * 0.8)
        if stats["sentence_cv"] < 0.25:
            findings.append({"rule": "句长过于均匀", "count": 1,
                "samples": [f"句长波动系数 {stats['sentence_cv']}"],
                "suggestion": "长短句交错，偶尔来一句短的"})
            raw += 10
        if stats["avg_sentence_len"] > 55:
            findings.append({"rule": "长句过多", "count": 1,
                "samples": [f"平均句长 {stats['avg_sentence_len']} 字"],
                "suggestion": "长句拆开，一句一个意思"})
            raw += 8
        if stats["comma_per_100"] > 12:
            findings.append({"rule": "一逗到底", "count": 1,
                "samples": [f"每百字 {stats['comma_per_100']} 个逗号"],
                "suggestion": "该断句就断句"})
            raw += 6
        if stats["repeated_sentence_start"] >= 3:
            findings.append({"rule": "句首重复", "count": stats["repeated_sentence_start"],
                "samples": [f"{stats['repeated_sentence_start']} 句同开头"],
                "suggestion": "换句首，别每句一个套路"})
            raw += 6
    if stats["dash_count"] > 2:
        findings.append({"rule": "破折号过多", "count": stats["dash_count"],
            "samples": [f"全文 {stats['dash_count']} 处"],
            "suggestion": "破折号留 1-2 处，其余换逗号/句号"})
        raw += (stats["dash_count"] - 2) * 3
    if stats["exclaim_count"] > 3:
        findings.append({"rule": "感叹号过多", "count": stats["exclaim_count"],
            "samples": [f"全文 {stats['exclaim_count']} 个"],
            "suggestion": "感叹号省着用"})
        raw += (stats["exclaim_count"] - 3) * 2
    # 归一化：命中按每百字密度折算，避免长文天然高分
    density = raw * 100 / max(stats["chars"], 100)
    score = int(round(min(100, density * 2.2 + (12 if raw >= 30 else 0))))
    verdict = ("明显AI腔" if score >= 70 else "中度AI腔" if score >= 45
               else "轻度AI腔" if score >= 20 else "基本像人写的")
    return {"score": score, "verdict": verdict, "findings": findings,
            "stats": stats,
            "suggestions": [f["suggestion"] for f in findings]}

# ---- 改写 ----
_REMOVE = ["众所周知，", "众所周知", "值得注意的是，", "值得注意的是",
           "不难发现，", "不难发现", "综上所述，", "综上所述", "总而言之，",
           "总而言之", "总的来说，", "，未来可期。", "未来可期。", "未来可期", "让我们一起",
           "接下来让我们", "希望对你有所帮助。", "希望对你有所帮助",
           "如有任何问题，随时告诉我。", "随时告诉我。",
           "在当今社会，", "在当今时代，", "随着科技的不断发展，",
           "随着社会的不断发展，", "随着时代的发展，",
           "专家指出，", "业内人士表示，", "据统计，", "有研究表明，",
           "相关数据显示，", "普遍认为，"]
_REPLACE = [
    ("赋能", "支持"), ("抓手", "切入点"), ("颗粒度", "细致程度"),
    ("底层逻辑", "内在逻辑"), ("闭环", "完整流程"), ("痛点", "难点"),
    ("沉淀", "积累"), ("心智", "印象"), ("链路", "流程"), ("打法", "做法"),
    ("护城河", "优势"), ("降本增效", "降成本、提效率"),
    ("至关重要", "很重要"), ("不可或缺", "少不了"), ("举足轻重", "分量很重"),
    ("彰显了", "显示出"), ("标志着", "意味着"), ("里程碑", "重要一步"),
    ("新篇章", "新阶段"), ("深远影响", "很大影响"),
    ("显著提升", "明显提高"), ("有效提升", "提高"), ("全面提升", "整体提高"),
    ("进一步优化", "再优化"), ("深度融合", "融合"), ("具有", "有"), ("有机结合", "结合"),
    ("息息相关", "关系很大"), ("相辅相成", "互相配合"),
    ("全方位", "全面"), ("多维度", "多个角度"), ("深层次", "深层"),
    ("delve into", "look into"), ("delve", "dig"), ("leverage", "use"),
    ("robust", "solid"), ("crucial", "important"), ("pivotal", "key"),
    ("furthermore,", "also,"), ("moreover,", "also,"),
    ("it's worth noting that", ""), ("in conclusion,", ""),
    ("in today's world,", ""),
]
_STYLE_REPLACE = {
    "口语": [("因此", "所以"), ("然而", "不过"), ("此外", "还有"),
             ("进行", "做"), ("购买", "买"), ("非常", "挺"),
             ("我们可以看到", "你看"), ("需要注意", "得注意")],
    "小红书": [("因此", "所以"), ("然而", "但是"), ("此外", "还有"),
               ("非常", "真的很"), ("购买", "入手"), ("推荐", "安利")],
    "正式": [("搞定", "完成"), ("挺好的", "较好"), ("没问题", "无问题"),
             ("看看", "查看"), ("弄", "处理")],
    "学术": [("搞定", "完成"), ("挺", "较"), ("我们觉得", "本文认为"),
             ("看看", "考察"), ("很多", "诸多")],
    "通用": [],
}

def _split_long(sentence, limit):
    """把超长句在合适的逗号处拆成两句（优先转折/递进词前）。"""
    if len(sentence) <= limit or not sentence.endswith(("。", "！", "？")):
        return sentence
    body, end = sentence[:-1], sentence[-1]
    best = None
    for m in re.finditer("，(?=(但是|不过|而|同时|这也|这样|所以|因此|其中|尤其是))", body):
        if 12 <= m.start() <= len(body) - 8:
            best = m.start()
    if best is None:
        commas = [m.start() for m in re.finditer("，", body)
                  if limit * 0.4 <= m.start() <= len(body) - 8]
        if commas:
            best = min(commas, key=lambda p: abs(p - len(body) / 2))
    if best is None:
        return sentence
    return body[:best] + "。" + body[best + 1:] + end

def rewrite(text, style="通用"):
    """一键改写：返回 {text, fixes:[{action,count}], before, after}。
    只做删除/替换/拆句/标点收敛，不编造内容。"""
    if style not in STYLES:
        raise ValueError(f"风格可选 {STYLES}，收到 {style!r}")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("文本为空，没法改写")
    before = analyze(text)
    out, fixes = text, []

    def apply(pairs, action):
        nonlocal out
        total = 0
        for old, new in pairs:
            n = len(re.findall(re.escape(old), out, flags=re.I))
            if n:
                out = re.sub(re.escape(old), new, out, flags=re.I)
                total += n
        if total:
            fixes.append({"action": action, "count": total})

    apply([(w, "") for w in _REMOVE], "删除套话/聊天残渣/模糊归因前缀")
    apply(_REPLACE, "黑话与升华词换大白话")
    apply(_STYLE_REPLACE[style], f"{style}风格用词")
    # 句式框架
    n = len(re.findall(r"在([^，。！？\n]{1,20})的过程中", out))
    if n:
        out = re.sub(r"在([^，。！？\n]{1,20})的过程中", r"\1时", out)
        fixes.append({"action": "拆「在…的过程中」框架", "count": n})
    n = len(re.findall(r"对于([^，。！？\n]{1,15})而言，?", out))
    if n:
        out = re.sub(r"对于([^，。！？\n]{1,15})而言，?", r"对\1来说，", out)
        fixes.append({"action": "简化「对于…而言」", "count": n})
    # 破折号/感叹号收敛：第 3 处起换掉
    for ch, repl, label in [("—", "，", "破折号收敛"), ("！", "。", "感叹号收敛")]:
        parts = out.split(ch)
        if len(parts) > 3:
            out = ch.join(parts[:3]) + repl.join([""] + parts[3:])[len(repl):] \
                if False else ch.join(parts[:3]) + repl + repl.join(parts[3:])
            fixes.append({"action": label, "count": len(parts) - 3})
    # 长句拆分（小红书拆得更碎）
    limit = 38 if style == "小红书" else 55
    pieces, split_count = [], 0
    for para in out.split("\n"):
        sents = split_sentences(para) if para.strip() else []
        new_sents = []
        for s in sents:
            s2 = _split_long(s, limit)
            if s2 != s:
                split_count += 1
            new_sents.append(s2)
        pieces.append(("\n" if style == "小红书" else "").join(new_sents)
                      if new_sents else para)
    if split_count:
        out = "\n".join(pieces)
        fixes.append({"action": "长句拆分", "count": split_count})
    out = re.sub(r"[，、]{2,}", "，", out)
    out = re.sub(r"。{2,}", "。", out)
    out = re.sub(r"^[，。、\s]+", "", out, flags=re.M)
    out = re.sub(r"，(?=。)", "", out)
    out = re.sub(r"[，、]\s*$", "。", out)
    out = out.strip()
    if out and text.rstrip().endswith(("。", "！", "？")) and not out.endswith(("。", "！", "？", "…")):
        out += "。"
    after = analyze(out) if out else {"score": 0, "verdict": "基本像人写的"}
    return {"text": out, "fixes": fixes, "style": style,
            "before": {"score": before["score"], "verdict": before["verdict"]},
            "after": {"score": after["score"], "verdict": after["verdict"]}}

def diff_text(before, after):
    """前后对比 unified diff（按句分行，便于看改了哪句）。"""
    a = [s + "\n" for s in split_sentences(before)]
    b = [s + "\n" for s in split_sentences(after)]
    return "".join(difflib.unified_diff(a, b, fromfile="原文",
                                        tofile="改写后", lineterm="\n"))

def batch_rewrite(items, style="通用"):
    """批量处理 [(名称, 文本)]，单条失败不拖垮整批。"""
    results = []
    for name, text in items:
        try:
            r = rewrite(text, style)
            results.append({"name": name, "ok": True, "text": r["text"],
                            "before": r["before"], "after": r["after"],
                            "fixes": r["fixes"]})
        except (ValueError, TypeError) as e:
            results.append({"name": name, "ok": False, "error": str(e)})
    return results

DEMO_TEXT = ("众所周知，随着科技的不断发展，人工智能正在深刻改变我们的生活。"
             "值得注意的是，该产品通过深度融合底层逻辑，全面提升了用户体验，"
             "不仅赋能了整个生态链路，而且彰显了团队的创新能力，标志着行业"
             "迈入了新篇章。此外，它还具有至关重要的意义，未来可期。"
             "希望对你有所帮助。")


def voice_profile(sample):
    """学 blader/humanizer 声音匹配：从作者样本提取句长/标点/连接词习惯，
    改写后可对照，避免把作者本人习惯误判成AI腔。只统计不生成。"""
    if not isinstance(sample, str) or len(sample.strip()) < 50:
        raise ValueError("样本太短（至少50字）提取不了声音习惯")
    st = _stats(sample, split_sentences(sample))
    return {"avg_sentence_len": st["avg_sentence_len"], "sentence_cv": st["sentence_cv"],
            "comma_per_100": st["comma_per_100"], "dash_per_1000": round(st["dash_count"]*1000/max(st["chars"],1),2),
            "connector_per_1000": st["connector_per_1000"], "chars": st["chars"],
            "note": "样本里高频的习惯（如爱用破折号）不应在改写时一刀切删掉"}

def check_facts(before, after):
    """学 blader「不编造/不丢事实」：核对数字、百分比、日期、英文专名是否保全。
    返回丢失/新增清单，新增数字是编造红旗。"""
    pat = re.compile(r"\d+(?:\.\d+)?%?|\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?|[A-Z][A-Za-z0-9]{2,}")
    b, a = Counter(pat.findall(before)), Counter(pat.findall(after))
    lost = sorted((b - a).elements()); added = sorted((a - b).elements())
    return {"ok": not lost and not added, "lost": lost, "added": added,
            "note": "added 非空=改写可能编了新数字/专名，请人工核对" if added else "数字与专名保全"}
