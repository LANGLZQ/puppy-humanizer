"""小狗去AI味 GUI：左原文右改写，检测评分+命中清单，中文界面。"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from .core import VERSION, STYLES, DEMO_TEXT, analyze, rewrite, diff_text

BG, PANEL, ACCENT = "#f7f5f0", "#ffffff", "#b45309"

class App:
    def __init__(self, root):
        self.root = root
        root.title(f"小狗去AI味 puppy-humanizer v{VERSION}（本地规则，非大模型）")
        root.geometry("1080x720"); root.configure(bg=BG)
        bar = tk.Frame(root, bg=PANEL, pady=8); bar.pack(fill="x")
        tk.Label(bar, text="风格：", bg=PANEL).pack(side="left", padx=(10, 2))
        self.style_var = tk.StringVar(value="通用")
        ttk.Combobox(bar, textvariable=self.style_var, values=STYLES,
                     width=8, state="readonly").pack(side="left")
        for label, fn in [("检测AI腔", self.check), ("一键改写", self.do_rewrite),
                          ("前后对比", self.show_diff), ("载入示例", self.load_demo),
                          ("打开文件", self.open_file), ("保存结果", self.save_result),
                          ("复制结果", self.copy_result)]:
            tk.Button(bar, text=label, command=fn, relief="flat", padx=10,
                      bg=ACCENT if label == "一键改写" else "#e7e5e4",
                      fg="white" if label == "一键改写" else "#1c1917").pack(side="left", padx=3)
        self.score_label = tk.Label(bar, text="评分：未检测", bg=PANEL,
                                    font=("", 12, "bold"), fg=ACCENT)
        self.score_label.pack(side="right", padx=12)
        panes = tk.Frame(root, bg=BG); panes.pack(fill="both", expand=True, padx=10, pady=8)
        left = tk.Frame(panes, bg=BG); left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(panes, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        tk.Label(left, text="原文（粘贴AI写的稿子）", bg=BG, anchor="w").pack(fill="x")
        tk.Label(right, text="改写后", bg=BG, anchor="w").pack(fill="x")
        self.input = tk.Text(left, wrap="word", font=("", 12), relief="flat",
                             highlightthickness=1, highlightbackground="#d6d3d1")
        self.input.pack(fill="both", expand=True)
        self.output = tk.Text(right, wrap="word", font=("", 12), relief="flat",
                              highlightthickness=1, highlightbackground="#d6d3d1",
                              bg="#fffbeb")
        self.output.pack(fill="both", expand=True)
        tk.Label(root, text="检测命中清单（逐条可查）", bg=BG, anchor="w").pack(
            fill="x", padx=10)
        self.report = tk.Text(root, height=8, wrap="word", font=("", 11),
                              relief="flat", highlightthickness=1,
                              highlightbackground="#d6d3d1", bg=PANEL)
        self.report.pack(fill="x", padx=10, pady=(0, 6))
        self.status = tk.Label(root, anchor="w", bg="#e7e5e4",
            text="就绪：规则法只删套话/换黑话/拆长句，不编造事实；改完请人工通读")
        self.status.pack(fill="x")
        self.input.insert("1.0", DEMO_TEXT)

    def _text(self):
        return self.input.get("1.0", "end").strip()

    def _show_report(self, report):
        lines = [f"评分 {report['score']}/100（{report['verdict']}） "
                 f"字数{report['stats']['chars']} 句数{report['stats']['sentences']} "
                 f"平均句长{report['stats']['avg_sentence_len']} "
                 f"句长波动{report['stats']['sentence_cv']}"]
        for f in report["findings"]:
            lines.append(f"[{f['rule']}] ×{f['count']} "
                         f"{'；'.join(f['samples'])} -> {f['suggestion']}")
        if not report["findings"]:
            lines.append("没命中规则（只查已知套路，不保证没AI味）")
        self.report.delete("1.0", "end"); self.report.insert("1.0", "\n".join(lines))
        self.score_label.configure(
            text=f"评分：{report['score']}/100 {report['verdict']}")

    def check(self):
        try:
            self._show_report(analyze(self._text()))
            self.status.configure(text="检测完成，看下方命中清单")
        except ValueError as e:
            messagebox.showwarning("没法检测", str(e))

    def do_rewrite(self):
        try:
            r = rewrite(self._text(), self.style_var.get())
        except ValueError as e:
            messagebox.showwarning("没法改写", str(e)); return
        self.output.delete("1.0", "end"); self.output.insert("1.0", r["text"])
        self._show_report(analyze(self._text()))
        fixes = "；".join(f"{f['action']}×{f['count']}" for f in r["fixes"]) or "无"
        self.score_label.configure(
            text=f"评分：{r['before']['score']}->{r['after']['score']}")
        self.status.configure(text=f"改写完成（{self.style_var.get()}）：{fixes}")

    def show_diff(self):
        before, after = self._text(), self.output.get("1.0", "end").strip()
        if not after:
            messagebox.showinfo("前后对比", "先点「一键改写」再看对比"); return
        win = tk.Toplevel(self.root); win.title("前后对比 diff")
        win.geometry("760x520")
        box = tk.Text(win, wrap="word", font=("Consolas", 11))
        box.pack(fill="both", expand=True)
        box.insert("1.0", diff_text(before, after) or "（无变化）")
        box.configure(state="disabled")

    def load_demo(self):
        self.input.delete("1.0", "end"); self.input.insert("1.0", DEMO_TEXT)
        self.check()

    def open_file(self):
        p = filedialog.askopenfilename(filetypes=[("文本", "*.txt *.md")])
        if p:
            with open(p, encoding="utf-8") as f:
                self.input.delete("1.0", "end"); self.input.insert("1.0", f.read())
            self.check()

    def save_result(self):
        text = self.output.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("保存结果", "还没有改写结果"); return
        p = filedialog.asksaveasfilename(defaultextension=".txt",
                                         filetypes=[("文本", "*.txt *.md")])
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            self.status.configure(text=f"已保存 {p}")

    def copy_result(self):
        text = self.output.get("1.0", "end").strip()
        if text:
            self.root.clipboard_clear(); self.root.clipboard_append(text)
            self.status.configure(text="改写结果已复制")

def run_gui():
    root = tk.Tk(); App(root); root.mainloop(); return 0
