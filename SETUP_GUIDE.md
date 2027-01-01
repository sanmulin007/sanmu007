# 宏勳老師物流天地 — 部落格自動化工具包說明

此工具包包含你要的 **1（本機一鍵腳本）＋ 2（GitHub Actions 自動建置）**。

## 檔案內容

- `publish_blog.bat`：Windows 桌面一鍵建置與推送腳本
- `.github/workflows/build-and-deploy.yml`：GitHub Actions 自動建置設定檔
- `SETUP_GUIDE.md`：本說明

## 資料夾建議放法

如果你的 GitHub 儲存庫（`sanmulin007/sanmu007`）包含**完整原始碼與靜態頁**，建議放法如下：

```text
sanmu007/
├── .github/workflows/build-and-deploy.yml
├── publish_blog.bat
├── backup-339/
│   └── articles/          ← 放你的 Markdown 文章原始檔
└── free-site/
    ├── _build.py
    ├── image-map.json
    ├── index.html
    └── ...（自動產生的靜態頁面）
```

> 若你的 Repo **根目錄**就是靜態網站本身（沒有多一層 `free-site/`），兩個檔案也都能自動偵測 `_build.py` 位置，直接放進 Repo 根目錄即可。

## 重要提醒（關於 `[skip ci]` 與 Cloudflare Pages）

- `.yml` 中最後的 `git commit` 寫了 `[skip ci]`，這是為了防止 GitHub Actions **自己觸發自己造成無限迴圈**。
- **注意**：Cloudflare Pages 也會偵測 `[skip ci]` 而跳過該次自動部署！如果你的 Cloudflare Pages **直接連到這個 Repo**，建議把 `.yml` 裡的 `git commit -m "chore: auto-rebuild static site [skip ci]"` 改成：
  - 若使用 **Cloudflare Pages 連動 Git 並想讓 Actions 改完自動上線**：直接把 `[skip ci]` **移除**，並依 `paths:` 限制（本檔已限制只在 `articles/`、`_build.py`、`image-map.json` 變動時觸發 Actions，所以不會無限迴圈！）。
  - 本機用 `publish_blog.bat` 推送時，不會加上 `[skip ci]`，因此 Cloudflare Pages 每次都會自動重新部署。

## 步驟一：啟用本機一鍵發布（`publish_blog.bat`）

1. 把 `publish_blog.bat` 放到你的 GitHub 本機資料夾根目錄（可右鍵建立捷徑到桌面）。
2. 每次在 `articles/` 新增好 `.md` 文章後，點兩下 `publish_blog.bat`。
3. 腳本會自動：跑 `_build.py` → `git add .` → `git commit` → `git push`，約 30–60 秒後 `sanmu007.pages.dev` 就會更新。

## 步驟二：啟用 GitHub Actions 雲端自動建置

1. 把 `.github/workflows/build-and-deploy.yml` 放進儲存庫對應的 `.github/workflows/` 路徑並推送到 GitHub。
2. 到 GitHub 儲存庫頁面 → **Settings → Actions → General → Workflow permissions**，確認選取 **Read and write permissions**並按 **Save**。
3. 之後就算你在**手機或別台電腦**直接在 GitHub 網頁新增一篇 `.md` 到 `articles/`，GitHub Actions 就會自動在雲端跑 `_build.py` 產生新版網頁。
