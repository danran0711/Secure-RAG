# -*- coding: utf-8 -*-
"""把 logs/qa_log.jsonl 转成给人看的 Word 文档。

用法：
    python export_qa_docx.py                    # 全量导出到 logs/问答日志.docx
    python export_qa_docx.py --days 7           # 只导最近 7 天
    python export_qa_docx.py --out 别的名字.docx
    python export_qa_docx.py --with-snippets 0  # 不附带检索原文片段
"""
import argparse
import datetime
import json
import os
import sys

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Pt, Cm

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(SCRIPT_DIR, "logs")
DEFAULT_LOG = os.path.join(LOG_DIR, "qa_log.jsonl")
DEFAULT_OUT = os.path.join(LOG_DIR, "问答日志.docx")

MISS_LABEL = {
    "recorded": "是",
    "skipped": "否（寒暄/无实义）",
    "failed": "否（写入失败）",
    "hit": "否（命中知识库）",
}
FEEDBACK_LABEL = {True: "👍 有用", False: "👎 没用", None: "—"}


def load_records(path, days=None):
    if not os.path.exists(path):
        return []
    cutoff = None
    if days:
        cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception:
                continue
            if cutoff:
                try:
                    ts = datetime.datetime.strptime(item.get("timestamp", ""), "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue
                if ts < cutoff:
                    continue
            out.append(item)
    return out


def cell_text(text, limit):
    s = " ".join((text or "").split())
    return s if len(s) <= limit else s[:limit] + "…"


def build_docx(records, out_path, with_snippets=2):
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    sec.left_margin = sec.right_margin = Cm(1.5)

    doc.add_heading("问答日志", level=1)
    total = len(records)
    useful = sum(1 for r in records if r.get("useful") is True)
    useless = sum(1 for r in records if r.get("useful") is False)
    missed = sum(1 for r in records if r.get("counted_as_miss"))

    def _total(r):
        # 兼容老记录（只有 seconds 字段）
        return r.get("total_seconds", r.get("seconds", 0)) or 0

    firsts = [r["first_token_seconds"] for r in records
              if isinstance(r.get("first_token_seconds"), (int, float))]
    avg_total = sum(_total(r) for r in records) / total if total else 0
    avg_first = sum(firsts) / len(firsts) if firsts else 0
    tokens_out = sum(int(r.get("output_tokens") or 0) for r in records)
    tokens_in = sum(int(r.get("prompt_tokens") or 0) for r in records)
    eval_secs = sum((r.get("eval_ms") or 0) / 1000 for r in records)
    speed = (tokens_out / eval_secs) if eval_secs else 0
    doc.add_paragraph(
        f"共 {total} 条　未命中 {missed} 条　有用 {useful} / 没用 {useless}　"
        f"平均首字 {avg_first:.2f} 秒　平均总耗时 {avg_total:.2f} 秒　"
        f"输出 {tokens_out} / 输入 {tokens_in} tokens（约 {speed:.1f} tok/s）　"
        f"导出时间 {datetime.datetime.now():%Y-%m-%d %H:%M}"
    )

    cols = ["时间", "问题", "回答", "首字(秒)", "总耗时(秒)", "输出token", "输入token",
            "计入未命中", "反馈"]
    if with_snippets:
        cols.append("检索原文片段")
    table = doc.add_table(rows=1, cols=len(cols))
    table.style = "Table Grid"
    for i, title in enumerate(cols):
        cell = table.rows[0].cells[i]
        cell.text = title
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)

    for rec in records:
        row = table.add_row().cells
        first = rec.get("first_token_seconds")
        values = [
            rec.get("timestamp", ""),
            cell_text(rec.get("question"), 300),
            cell_text(rec.get("answer"), 1200),
            "—" if not isinstance(first, (int, float)) else f"{first:.2f}",
            f"{_total(rec):.2f}",
            str(int(rec.get("output_tokens") or 0)),
            str(int(rec.get("prompt_tokens") or 0)),
            MISS_LABEL.get(rec.get("miss_status"), rec.get("miss_status", "")),
            FEEDBACK_LABEL.get(rec.get("useful"), "—"),
        ]
        if with_snippets:
            parts = []
            for d in (rec.get("retrieved") or [])[:with_snippets]:
                parts.append(f"[{d.get('source', '?')} {d.get('similarity', 0):.2f}] "
                             + cell_text(d.get("text"), 120))
            values.append("\n".join(parts) if parts else "—")
        for i, v in enumerate(values):
            row[i].text = v
            for p in row[i].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    doc.save(out_path)
    return total, missed, useful, useless


def main():
    ap = argparse.ArgumentParser(description="qa_log.jsonl → Word 问答日志")
    ap.add_argument("--log", default=DEFAULT_LOG, help="jsonl 路径")
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出 docx 路径")
    ap.add_argument("--days", type=int, default=0, help="只看最近 N 天（0=全部）")
    ap.add_argument("--with-snippets", type=int, default=2, help="每条附带几段检索原文（0=不要）")
    args = ap.parse_args()

    records = load_records(args.log, args.days or None)
    if not records:
        print(f"没有记录可导出：{args.log}")
        print("先问几个问题，日志会自动生成。")
        return 1

    total, missed, useful, useless = build_docx(records, args.out, args.with_snippets)
    print(f"已导出 {total} 条 → {args.out}")
    print(f"  未命中 {missed} 条；反馈：有用 {useful} / 没用 {useless}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
