# 宏勳老師的物流天地（GitHub → Cloudflare Pages 自動部署包）

此資料夾為已整理完成的純靜態網站根目錄（共 **353 篇文章**，更新至 **2026-12-26**，採用全新 **8 大分類**）。

## 內容架構

- `index.html`、`archive.html`、`about.html`：首頁、全部文章列表、關於本站
- `posts/`：353 篇文章頁面（保留痞客邦文章 ID）
- `categories/`：8 大分類頁面（倉儲與配送實務、趨勢與產業觀察、電商與零售流通、AI 與智慧物流、生活隨筆與投資、就業與職涯、供應鏈與採購、教學與證照資源）
- `years/`：歷年歸檔頁面
- `images/`、`assets/`：本地圖片、CSS 與搜尋 JS
- `search-index.json`、`sitemap.xml`、`robots.txt`：站內搜尋索引與 SEO 設定

*(已移除本機建置用 `_build.py` 與 `image-map.json`；請將它們連同你的 `backup-339/articles/` Markdown 原始檔留在電腦中妥善備份。)*

## 步驟一：推送到 GitHub（建議用 Git 指令或 GitHub Desktop）

### 方法 A：使用 GitHub Desktop（最簡單）
1. 在 GitHub 網頁新增一個空白儲存庫（例如 `sanmu007-blog`，設為 Private 或 Public 皆可）。
2. 打開 GitHub Desktop，選擇 **File → Add Local Repository**（或 Clone 剛建立的空白 Repo）。
3. 把本壓縮檔解壓縮後的**所有檔案與資料夾**放進該 Repo 根目錄（確認 `index.html` 在最外層）。
4. 填寫 Commit message（例如 `Initial blog deploy 2026-12-26`），點擊 **Commit to main → Push origin**。

### 方法 B：使用終端機（PowerShell / macOS / Linux）
在本資料夾內執行（請把 `<你的GitHub帳號>` 換成實際帳號）：

```bash
git init
git branch -M main
git add .
git commit -m "Initial blog deploy 2026-12-26 (353 posts)"
git remote add origin https://github.com/<你的GitHub帳號>/sanmu007-blog.git
git push -u origin main
```

## 步驟二：Cloudflare Pages 連結 GitHub 自動部署

1. 登入 Cloudflare 後台 → **Workers & Pages → Create → Pages → Connect to Git**。
2. 授權並選擇剛建立的 `sanmu007-blog` 儲存庫。
3. 填寫 Build 設定：
   - **Framework preset**：`None`
   - **Build command**：留空
   - **Build output directory**：`/`（或留空）
4. 點擊 **Save and Deploy**，等待部署完成。

## 步驟三：保留原本的 `https://sanmu007.pages.dev/` 網址

因為 Cloudflare Pages 的 Direct Upload 專案無法直接原地轉成 Git 連結：
1. 先用暫時專案名稱（如 `sanmu007-blog`）部署成功，確認頁面、圖片與搜尋功能都正常。
2. 確認本機與 GitHub 皆有完整備份後，刪除舊的手動上傳專案（`sanmu007`）。
3. 再以 **`sanmu007`** 為專案名稱重新 **Connect to Git** 連到同一個 GitHub Repo，部署完成後就會恢復使用 `https://sanmu007.pages.dev/`，之後每次 `git push` 即自動更新。

## 日後更新方式

未來在本機重新執行 `_build.py` 產生新版靜態檔後，只要把新檔覆蓋到這個 GitHub 資料夾，再執行一次 `git push`（或用 GitHub Desktop 按 Commit & Push），Cloudflare Pages 就會在數十秒內自動更新。
