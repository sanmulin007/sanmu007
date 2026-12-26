#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
宏勳老師的物流天地 — 344 篇文章 7 大主分類重分類腳本

調整原則（從原 8 類精簡為 7 大主分類）：
- 倉儲與配送實務 (102) + 供應鏈與採購 (6) → 倉儲配送與供應鏈 (108)
- 趨勢與產業觀察 (90) → 產業趨勢與永續 (90)
- AI 與智慧物流 (28) → 智慧物流與 AI (28)
- 電商與零售流通 (66) → 電商與零售流通 (66)
- 生活隨筆與投資 (28) → 生活隨筆與投資 (28)
- 就業與職涯 (17) → 就業與職涯 (17)
- 教學與證照資源 (7) → 教學與證照資源 (7)

支援模式：
- python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles --dry-run
- python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles
"""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

CATEGORY_MAP = {
    "倉儲與配送實務": "倉儲配送與供應鏈",
    "供應鏈與採購": "倉儲配送與供應鏈",
    "趨勢與產業觀察": "產業趨勢與永續",
    "AI 與智慧物流": "智慧物流與 AI",
    "電商與零售流通": "電商與零售流通",
    "生活隨筆與投資": "生活隨筆與投資",
    "就業與職涯": "就業與職涯",
    "教學與證照資源": "教學與證照資源",
}

NEW_NAV_CATEGORIES = [
    "智慧物流與 AI",
    "倉儲配送與供應鏈",
    "電商與零售流通",
    "產業趨勢與永續",
    "就業與職涯",
    "教學與證照資源",
    "生活隨筆與投資",
]


def map_category(old_cat: str) -> str:
    return CATEGORY_MAP.get(old_cat.strip(), old_cat.strip())


def run_index_mode(input_path: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    posts = json.loads(input_path.read_text(encoding="utf-8"))

    old_counts = Counter()
    new_counts = Counter()
    changed_rows = []
    csv_rows = []
    updated_posts = []

    for p in posts:
        old_cat = p.get("category", "").strip()
        new_cat = map_category(old_cat)
        tags = p.get("tags", [])
        changed = "是" if old_cat != new_cat else "否"

        old_counts[old_cat] += 1
        new_counts[new_cat] += 1

        if old_cat != new_cat:
            changed_rows.append((p.get("date", ""), p.get("title", ""), old_cat, new_cat))

        item = dict(p)
        item["category"] = new_cat
        item["old_category"] = old_cat
        updated_posts.append(item)

        csv_rows.append({
            "日期": p.get("date", ""),
            "標題": p.get("title", ""),
            "原分類": old_cat,
            "新主分類": new_cat,
            "是否異動": changed,
            "標籤1": tags[0] if len(tags) > 0 else "",
            "標籤2": tags[1] if len(tags) > 1 else "",
            "標籤3": tags[2] if len(tags) > 2 else "",
            "文章網址": p.get("url", ""),
        })

    (out_dir / "search-index-reclassified.json").write_text(
        json.dumps(updated_posts, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    csv_path = out_dir / "sanmu007-reclassified-344.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["日期", "標題", "原分類", "新主分類", "是否異動", "標籤1", "標籤2", "標籤3", "文章網址"],
        )
        writer.writeheader()
        writer.writerows(csv_rows)

    # Write summary markdown
    lines = [
        "# 宏勳老師的物流天地 — 344 篇文章重分類說明（7 大主分類）",
        "",
        "## 新舊分類篇數對照",
        "",
        "| 新主分類 | 篇數 | 佔比 | 來源原分類 |",
        "| :--- | :---: | :---: | :--- |",
    ]
    source_map = {
        "智慧物流與 AI": "AI 與智慧物流 (28)",
        "倉儲配送與供應鏈": "倉儲與配送實務 (102) + 供應鏈與採購 (6)",
        "電商與零售流通": "電商與零售流通 (66)",
        "產業趨勢與永續": "趨勢與產業觀察 (90)",
        "就業與職涯": "就業與職涯 (17)",
        "教學與證照資源": "教學與證照資源 (7)",
        "生活隨筆與投資": "生活隨筆與投資 (28)",
    }
    total = len(posts)
    for cat in NEW_NAV_CATEGORIES:
        cnt = new_counts[cat]
        lines.append(f"| {cat} | {cnt} | {cnt/total*100:.1f}% | {source_map.get(cat, '')} |")

    lines += [
        "",
        f"- **總計**：`{total}` 篇文章（異動分類名稱：`{len(changed_rows)}` 篇）",
        "",
        "## 如何套用到本機專案（`_build.py` + `articles/*.md`）",
        "",
        "1. **先用 Excel 檢視** `sanmu007-reclassified-344.csv`（UTF-8 with BOM，不亂碼），可自由調整個別文章的新主分類。",
        "2. **預覽批次更新 Markdown frontmatter**：",
        "   ```bash",
        "   python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles --dry-run",
        "   ```",
        "3. **確認後正式寫入**：",
        "   ```bash",
        "   python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles",
        "   ```",
        "4. **同步更新 `_build.py` 中的 `NAV_CATEGORIES`**：",
        "   ```python",
        "   NAV_CATEGORIES = [",
        *[f'       "{c}",' for c in NEW_NAV_CATEGORIES],
        "   ]",
        "   ```",
        "5. 重新執行 `python3 _build.py`，再推送至 GitHub 觸發 Cloudflare Pages 自動部署。",
    ]
    (out_dir / "RECLASSIFY_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Total posts: {total}, changed category label: {len(changed_rows)}")
    print("New distribution:")
    for cat in NEW_NAV_CATEGORIES:
        print(f"  {cat}: {new_counts[cat]} ({new_counts[cat]/total*100:.1f}%)")


def run_md_mode(articles_dir: Path, dry_run: bool) -> None:
    files = sorted(articles_dir.glob("*.md"))
    updated = 0
    for fp in files:
        text = fp.read_text(encoding="utf-8")
        m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, flags=re.S)
        if not m:
            continue
        fm, body = m.group(1), m.group(2)
        cat_m = re.search(r"^個人分類:\s*(.+)$", fm, flags=re.M)
        if not cat_m:
            continue
        old_cat = cat_m.group(1).strip()
        new_cat = map_category(old_cat)
        if old_cat == new_cat:
            continue
        new_fm = re.sub(r"^個人分類:\s*.+$", f"個人分類: {new_cat}", fm, flags=re.M)
        if not dry_run:
            fp.write_text(f"---\n{new_fm}\n---\n{body}", encoding="utf-8")
        updated += 1
        if updated <= 10:
            print(f"[{'DRY' if dry_run else 'OK'}] {fp.name}: {old_cat} -> {new_cat}")
    print(f"Updated {updated} / {len(files)} markdown files.")


def main():
    parser = argparse.ArgumentParser(description="宏勳老師的物流天地 344 篇文章重分類腳本")
    parser.add_argument("--mode", choices=["index", "md"], default="index")
    parser.add_argument("--input", type=Path, default=Path("search-index-tagged.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("."))
    parser.add_argument("--articles-dir", type=Path, default=Path("../backup-339/articles"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.mode == "index":
        run_index_mode(args.input, args.out_dir)
    else:
        run_md_mode(args.articles_dir, args.dry_run)


if __name__ == "__main__":
    main()
