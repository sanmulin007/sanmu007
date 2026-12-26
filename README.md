# 宏勳老師的物流天地 — 免費靜態網站

由痞客邦文章備份（339 篇）產生的純靜態網站，可免費部署到 Cloudflare Pages，
使用 `*.pages.dev` 子網域，不需付費、不需主機、不需資料庫。

## 本機預覽

在本目錄執行：

```bash
python3 -m http.server 8000
```

瀏覽器開啟 http://localhost:8000 即可預覽（搜尋功能需要用這種方式開，
直接雙擊 index.html 時瀏覽器會擋下搜尋索引的讀取）。

## 部署到 Cloudflare Pages（免費方案）

### 方法一：Direct Upload（最簡單，拖拉上傳）
1. 註冊／登入 Cloudflare 帳號（免費）。
2. 左側選單 Workers & Pages → Create → Pages → Upload assets。
3. 專案名稱填 `sanmu007`（網址就會是 https://sanmu007.pages.dev；若已被使用，換一個名稱）。
4. 把本目錄（free-site）裡的檔案全部拖進上傳區（不要上傳 `_build.py` 也可以，上傳了也無妨）。
5. 按 Deploy，幾十秒後網站就上線了。
6. 之後更新：重新產生網站後，在同一專案按 Create new deployment，再拖拉上傳一次。

### 方法二：Git 連接（適合長期維護）
1. 把 free-site 目錄推到 GitHub／GitLab repo。
2. Cloudflare Pages → Create → Pages → Connect to Git，選該 repo。
3. Build command 留空、Build output directory 填 `/`（或 free-site 所在路徑）。
4. 之後每次 push，Cloudflare 會自動部署。

## 日後新增文章

1. 在 `../backup-339/articles/` 新增一個 Markdown 檔，檔名格式
   `<編號>_<文章ID>.md`（新文章可用日期或流水號當 ID），內容比照既有檔案：

   ```markdown
   ---
   編號: 340
   標題: 新文章標題
   日期: 2026-12-13
   個人分類: 物流相關
   原始URL:
   備份狀態: 成功
   備份日期: 2026-12-13
   ---

   # 新文章標題

   內文……
   ```

2. 回到本目錄執行 `python3 _build.py` 重新產生網站。
3. 依上面部署步驟重新上傳（或 push 到 Git）。

## 日後綁自訂網域（例如 sanmu007.tw）

1. 先在註冊商買下網域（規劃時查詢 sanmu007.tw 可註冊，年費約 NT$709）。
2. Cloudflare Pages 專案 → Custom domains → Set up a custom domain，輸入網域。
3. 依畫面指示到註冊商設定 DNS（通常是把網域的 nameserver 改成 Cloudflare 提供的，
   或新增一筆 CNAME 指向 `sanmu007.pages.dev`）。
4. 等 DNS 生效（數分鐘到數小時），Cloudflare 會自動核發免費 SSL 憑證。
5. 把 `_build.py` 裡的 `SITE_URL` 改成 `https://sanmu007.tw`，重跑產生 sitemap.xml 與 robots.txt，再重新部署。

## 限制與注意事項

- **留言功能**：每篇文章下方嵌入 Disqus（shortname sanmu007，免費版、全留言審核、允許訪客留言）；發文靠新增 Markdown 後重跑腳本。
- **圖片已搬回本站**：文章圖片已批次下載到 `images/` 目錄，`image-map.json`
  記錄原網址與本地檔名的對照，`_build.py` 建置時自動把圖片換成本地路徑；
  少數下載失敗的圖片保留原外部連結。新增文章若有外部圖片，需先下載到
  `images/` 並在 `image-map.json` 加上對照，再重跑建置。
- **密碼保護文章未含內文**：5 篇密碼保護、3 篇讀取失敗的文章只有標題頁，
  需作者提供密碼或從痞客邦後台匯出後補上。
- **舊站轉址**：痞客邦無法做真正的 301 轉址；新站文章網址保留了痞客邦文章 ID
  （`posts/<文章ID>.html`），可在舊站放轉址程式碼把訪客導到對應新頁。
- **文章總數落差**：痞客邦側欄分類合計 539 篇、公開主列表 339 篇，
  本站只含公開的 339 篇；隱藏／草稿文章需登入後台確認。
- 轉貼文章均保留原始來源標示；若原作者要求下架，應配合移除。
