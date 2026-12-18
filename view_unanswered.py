# -*- coding: utf-8 -*-
"""统计未命中问题：打印出现频次最高的前 20 个。

用法：
    python view_unanswered.py            # 看前 20
    python view_unanswered.py -n 50      # 看前 50
    python view_unanswered.py --status pending
    python view_unanswered.py --file 其他路径.jsonl
"""
import argparse
import json
import os
import re
from collections import Counter, defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_FILE = os.path.join(SCRIPT_DIR, "unanswered_questions.jsonl")

# 归一化时去掉标点和空白，避免"军训怎么请假？"和"军训怎么请假"被算成两个
NOISE_RE = re.compile(r"[\s，。！？、,.!?;；:：\"'“”‘’()（）\[\]【】]+")


def norm(text):
    return NOISE_RE.sub("", (text or "").strip()).lower()


def main():
    ap = argparse.ArgumentParser(description="统计未命中问题")
    ap.add_argument("-n", "--top", type=int, default=20, help="显示前 N 个（默认 20）")
    ap.add_argument("--file", default=DEFAULT_FILE, help="jsonl 文件路径")
    ap.add_argument("--status", default="", help="只看某个状态，例如 pending")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print(f"还没有记录文件：{args.file}")
        print("先问几个知识库里没有的问题，文件会自动生成。")
        return

    counter = Counter()
    info = defaultdict(lambda: {"times": [], "sims": [], "docs": Counter(), "raw": Counter()})
    total = skipped = 0

    with open(args.file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception:
                skipped += 1
                continue
            if args.status and item.get("status") != args.status:
                continue

            question = (item.get("question") or "").strip()
            key = norm(question)
            if not key:
                skipped += 1
                continue

            total += 1
            counter[key] += 1
            rec = info[key]
            rec["raw"][question] += 1
            if item.get("timestamp"):
                rec["times"].append(item["timestamp"])
            sim = item.get("max_similarity")
            if isinstance(sim, (int, float)):
                rec["sims"].append(float(sim))
            for doc in item.get("retrieved_docs") or []:
                src = doc.get("source") if isinstance(doc, dict) else doc
                if src:
                    rec["docs"][src] += 1

    if not counter:
        print("没有可统计的记录。")
        return

    print(f"文件：{args.file}")
    print(f"共 {total} 条记录（跳过 {skipped} 行），去重后 {len(counter)} 个问题\n")
    print(f"{'#':>3}  {'次数':>4}  {'平均相似度':>10}  问题")
    print("-" * 80)

    for i, (key, cnt) in enumerate(counter.most_common(args.top), 1):
        rec = info[key]
        sims = rec["sims"]
        avg = f"{sum(sims) / len(sims):.3f}" if sims else "-"
        question = rec["raw"].most_common(1)[0][0]
        print(f"{i:>3}  {cnt:>4}  {avg:>10}  {question[:56]}")

        if rec["docs"]:
            docs = "、".join(f"{d}×{c}" for d, c in rec["docs"].most_common(3))
            print(f"       最接近的文档：{docs}")
        times = sorted(rec["times"])
        if times:
            print(f"       时间：{times[0]} ~ {times[-1]}")

    print("\n提示：补充完资料后，可以把 JSONL 里对应记录的 status 改成 done。")


if __name__ == "__main__":
    main()
