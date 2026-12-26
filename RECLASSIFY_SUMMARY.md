# 宏勳老師的物流天地 — 344 篇文章重分類說明（7 大主分類）

## 新舊分類篇數對照

| 新主分類 | 篇數 | 佔比 | 來源原分類 |
| :--- | :---: | :---: | :--- |
| 智慧物流與 AI | 28 | 8.1% | AI 與智慧物流 (28) |
| 倉儲配送與供應鏈 | 108 | 31.4% | 倉儲與配送實務 (102) + 供應鏈與採購 (6) |
| 電商與零售流通 | 66 | 19.2% | 電商與零售流通 (66) |
| 產業趨勢與永續 | 90 | 26.2% | 趨勢與產業觀察 (90) |
| 就業與職涯 | 17 | 4.9% | 就業與職涯 (17) |
| 教學與證照資源 | 7 | 2.0% | 教學與證照資源 (7) |
| 生活隨筆與投資 | 28 | 8.1% | 生活隨筆與投資 (28) |

- **總計**：`344` 篇文章（異動分類名稱：`226` 篇）

## 如何套用到本機專案（`_build.py` + `articles/*.md`）

1. **先用 Excel 檢視** `sanmu007-reclassified-344.csv`（UTF-8 with BOM，不亂碼），可自由調整個別文章的新主分類。
2. **預覽批次更新 Markdown frontmatter**：
   ```bash
   python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles --dry-run
   ```
3. **確認後正式寫入**：
   ```bash
   python3 reclassify_344.py --mode md --articles-dir ../backup-339/articles
   ```
4. **同步更新 `_build.py` 中的 `NAV_CATEGORIES`**：
   ```python
   NAV_CATEGORIES = [
       "智慧物流與 AI",
       "倉儲配送與供應鏈",
       "電商與零售流通",
       "產業趨勢與永續",
       "就業與職涯",
       "教學與證照資源",
       "生活隨筆與投資",
   ]
   ```
5. 重新執行 `python3 _build.py`，再推送至 GitHub 觸發 Cloudflare Pages 自動部署。
