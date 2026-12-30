"""小狗去AI味命令行：check 检测 / rewrite 改写 / batch 批量 / demo。"""
import argparse, json, os, sys
from .core import VERSION, STYLES, DEMO_TEXT, analyze, rewrite, diff_text, batch_rewrite, voice_profile, check_facts

def _read(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as f:
        return f.read()

def _print_report(r):
    print(f"AI腔评分 {r['score']}/100（{r['verdict']}）"
          f"  字数 {r['stats']['chars']} 句数 {r['stats']['sentences']} "
          f"平均句长 {r['stats']['avg_sentence_len']} "
          f"句长波动 {r['stats']['sentence_cv']}")
    for f in r["findings"]:
        print(f"  [{f['rule']}] ×{f['count']} {'；'.join(f['samples'])}"
              f" -> {f['suggestion']}")
    if not r["findings"]:
        print("  没命中规则（规则法只能查已知套路，不保证没AI味）")

def main(argv=None):
    p = argparse.ArgumentParser(prog="puppy-humanizer",
        description="小狗去AI味：本地规则引擎检测+润色（非大模型，不联网）")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="打开图形界面")
    sub.add_parser("version", help="版本号")
    sub.add_parser("demo", help="用内置AI腔示例跑一遍检测+改写")
    c = sub.add_parser("check", help="检测AI腔（文件或 - 读标准输入）")
    c.add_argument("file"); c.add_argument("--json", action="store_true")
    c.add_argument("--threshold", type=int, default=None,
                   help="评分≥阈值时退出码=2（可接CI拦稿）")
    r = sub.add_parser("rewrite", help="一键改写")
    r.add_argument("file"); r.add_argument("--style", default="通用", choices=STYLES)
    r.add_argument("--out", help="改写结果写到文件（默认打印）")
    r.add_argument("--diff", action="store_true", help="同时打印前后对比diff")
    b = sub.add_parser("batch", help="批量改写目录下 .txt/.md")
    b.add_argument("dir"); b.add_argument("--style", default="通用", choices=STYLES)
    b.add_argument("--out-dir", required=True)
    v = sub.add_parser("voice", help="从作者样本提取声音习惯（学 blader 声音匹配）"); v.add_argument("file")
    f = sub.add_parser("facts", help="核对改写前后数字/专名保全（防编造）"); f.add_argument("before"); f.add_argument("after")
    a = p.parse_args(argv)
    try:
        if a.cmd in (None, "gui"):
            from .gui import run_gui; return run_gui()
        if a.cmd == "version":
            print(f"puppy-humanizer {VERSION}")
        elif a.cmd == "demo":
            print("示例原文：", DEMO_TEXT, "\n")
            _print_report(analyze(DEMO_TEXT))
            r = rewrite(DEMO_TEXT, "口语")
            print(f"\n改写后（{r['before']['score']}->{r['after']['score']}分）：")
            print(r["text"])
            print("修复清单：", "；".join(f"{f['action']}×{f['count']}" for f in r["fixes"]))
        elif a.cmd == "voice":
            print(json.dumps(voice_profile(_read(a.file)), ensure_ascii=False, indent=2))
        elif a.cmd == "facts":
            r = check_facts(_read(a.before), _read(a.after))
            print(json.dumps(r, ensure_ascii=False, indent=2))
            if not r["ok"]:
                return 2
        elif a.cmd == "check":
            report = analyze(_read(a.file))
            if a.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                _print_report(report)
            if a.threshold is not None and report["score"] >= a.threshold:
                return 2
        elif a.cmd == "rewrite":
            text = _read(a.file)
            r = rewrite(text, a.style)
            print(f"评分 {r['before']['score']}（{r['before']['verdict']}）"
                  f" -> {r['after']['score']}（{r['after']['verdict']}）"
                  f"  风格：{a.style}", file=sys.stderr)
            print("修复清单：" + ("；".join(f"{f['action']}×{f['count']}"
                  for f in r["fixes"]) or "无"), file=sys.stderr)
            fc = check_facts(text, r["text"])
            print("事实核对：" + ("数字/专名保全" if fc["ok"] else f"丢失{fc['lost']} 新增{fc['added']}"), file=sys.stderr)
            if a.diff:
                print(diff_text(text, r["text"]))
            if a.out:
                with open(a.out, "w", encoding="utf-8") as f:
                    f.write(r["text"] + "\n")
                print("已写出：", a.out, file=sys.stderr)
            elif not a.diff:
                print(r["text"])
        elif a.cmd == "batch":
            names = sorted(n for n in os.listdir(a.dir)
                           if n.lower().endswith((".txt", ".md")))
            if not names:
                print(f"{a.dir} 里没有 .txt/.md 文件", file=sys.stderr); return 1
            items = []
            for n in names:
                with open(os.path.join(a.dir, n), encoding="utf-8") as f:
                    items.append((n, f.read()))
            os.makedirs(a.out_dir, exist_ok=True)
            failed = 0
            for res in batch_rewrite(items, a.style):
                if res["ok"]:
                    stem, ext = os.path.splitext(res["name"])
                    out = os.path.join(a.out_dir, stem + "_去AI味" + ext)
                    with open(out, "w", encoding="utf-8") as f:
                        f.write(res["text"] + "\n")
                    print(f"✓ {res['name']} {res['before']['score']}"
                          f"->{res['after']['score']}分 -> {out}")
                else:
                    failed += 1
                    print(f"✗ {res['name']}：{res['error']}", file=sys.stderr)
            print(f"批量完成：{len(items) - failed}/{len(items)} 成功")
            if failed:
                return 1
    except (ValueError, OSError) as e:
        print("错误：", e, file=sys.stderr); return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
