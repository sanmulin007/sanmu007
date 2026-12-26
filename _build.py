#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
宏勳老師的物流天地 — 免費靜態網站產生器

用途：把 ../backup-339/articles/ 的 Markdown 文章備份轉成純靜態網站，
可直接部署到 Cloudflare Pages 免費方案（*.pages.dev 子網域），不需 build 工具。

用法：
    python3 _build.py

日後新增文章：在 ../backup-339/articles/ 新增一個 Markdown 檔
（格式比照既有檔案的 frontmatter），再重跑本腳本即可。

只用 Python 標準函式庫，不需安裝任何套件。
"""

import html
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

SITE_NAME = "宏勳老師物流天地"
SITE_DESC = "物流、電子商務、供應鏈與科技趨勢的教學與觀察筆記。"
# TODO: 部署後若綁定自訂網域，請把這裡改成正式網域再重跑（影響 sitemap.xml / robots.txt）
SITE_URL = "https://sanmu007.pages.dev"
NAV_CATEGORIES = [
    "倉儲與配送實務",
    "趨勢與產業觀察",
    "電商與零售流通",
    "AI 與智慧物流",
    "生活隨筆與投資",
    "就業與職涯",
    "供應鏈與採購",
    "教學與證照資源",
]

BASE = Path(__file__).resolve().parent
SRC_CANDIDATES = [
    BASE.parent / "backup-339" / "articles",
    Path.home() / "workspace/your_files/pixnet-sanmu007/backup-339/articles",
]


def find_src() -> Path:
    for p in SRC_CANDIDATES:
        if p.is_dir():
            return p
    raise SystemExit("找不到文章來源目錄 backup-339/articles，請確認目錄結構。")


# ---------- 文章讀取 ----------

def parse_article(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta = {}
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = text[end + 4:].lstrip("\n")
    # 文章 ID：優先取檔名後段，其次原始 URL 最後一段
    m = re.search(r"_(\d+)\.md$", path.name)
    article_id = m.group(1) if m else meta.get("原始URL", "").rstrip("/").split("/")[-1]
    title = meta.get("標題", path.stem)
    # 去掉內文開頭與標題重複的一級標題
    body = re.sub(r"^#\s+" + re.escape(title) + r"\s*\n", "", body, count=1)
    return {
        "id": article_id,
        "num": meta.get("編號", ""),
        "title": title,
        "date": meta.get("日期", ""),
        "year": (meta.get("日期", "")[:4] or "未知"),
        "category": meta.get("個人分類", "未顯示") or "未顯示",
        "url": meta.get("原始URL", ""),
        "status": meta.get("備份狀態", "成功"),
        "pinned": meta.get("置頂", "") in ("是","true","True","1"),
        "body": body.strip(),
        "src_file": path.name,
    }


# ---------- 本地圖片對照表 ----------
# image-map.json：原圖片網址 -> images/檔名（圖片已下載到本站 images/ 目錄）。
# 建置時把文章內的外部圖片網址換成本地路徑；對照表沒有的（下載失敗）
# 保留原外部連結。對照表不存在時不做任何替換，行為與舊版相同。

def load_image_map() -> dict:
    p = BASE / "image-map.json"
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return {}
    return {}


IMAGE_MAP = load_image_map()


def plain_text(md: str, limit: int = 200) -> str:
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"[#>*`_~\-]{1,}", " ", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limit]


# ---------- Markdown 轉 HTML（輕量版，先跳脫再轉換） ----------

def inline(text: str, prefix: str = "") -> str:
    """處理行內格式。輸入為原始文字，先跳脫 HTML 再套用 Markdown 語法。
    prefix 為目前頁面到網站根目錄的相對路徑（文章頁在 posts/ 下用 "../"，
    根目錄頁面用 ""），用來把本地圖片路徑 images/… 接正確。"""
    s = html.escape(text, quote=False)
    # 圖片 ![alt](url)
    def img_tag(m):
        url = html.unescape(m.group(2))  # s 已跳脫，& 變 &amp;，查對照表前先還原
        local = IMAGE_MAP.get(url)
        src = prefix + local if local else url
        return f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(m.group(1), quote=True)}" loading="lazy">'
    s = re.sub(r"!\[([^\]]*)\]\((https?://[^)\s]+)\)", img_tag, s)
    # 連結 [text](url)（含連結圖片 [![alt](img)](url)，圖片已先轉成 <img>）
    s = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        lambda m: f'<a href="{html.escape(html.unescape(m.group(2)), quote=True)}" target="_blank" rel="noopener">{m.group(1)}</a>',
        s,
    )
    # 裸網址自動連結（避免重複處理已在 href/src 裡的網址）
    s = re.sub(
        r'(?<!["=])(https?://[^\s<>"\)\u3000-\u9fff\uff00-\uffef]+)',
        lambda m: f'<a href="{html.escape(html.unescape(m.group(1)), quote=True)}" target="_blank" rel="noopener">{m.group(1)}</a>',
        s,
    )
    # 粗體、刪除線、行內程式碼
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def md_to_html(md: str, prefix: str = "") -> str:
    lines = md.splitlines()
    out = []
    para = []
    list_type = None  # 'ul' / 'ol'
    in_code = False
    code_buf = []

    def flush_para():
        if para:
            out.append("<p>" + "<br>\n".join(inline(x, prefix) for x in para) + "</p>")
            para.clear()

    def flush_list():
        nonlocal list_type
        if list_type:
            out.append(f"</{list_type}>")
            list_type = None

    for raw in lines:
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                flush_para(); flush_list()
                in_code = True
            continue
        if in_code:
            code_buf.append(raw)
            continue
        if not line.strip():
            flush_para(); flush_list()
            continue
        ym = re.match(r"^https://(?:youtu\.be/|www\.youtube\.com/watch\?v=)([A-Za-z0-9_-]{6,})(?:\?\S*)?$", line.strip())
        if ym:
            flush_para(); flush_list()
            vid = ym.group(1)
            out.append(f'<div style="position:relative;padding-top:56.25%"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" title="YouTube video" style="position:absolute;inset:0;width:100%;height:100%;border:0" allowfullscreen loading="lazy"></iframe></div>')
            out.append(f'<p><a href="{html.escape(line.strip(), quote=True)}" target="_blank" rel="noopener">{html.escape(line.strip())}</a></p>')
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush_para(); flush_list()
            level = min(len(m.group(1)) + 1, 6)  # 內文標題降一級，頁面 H1 留給文章標題
            out.append(f"<h{level}>{inline(m.group(2).strip(), prefix)}</h{level}>")
            continue
        if re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", line):
            flush_para(); flush_list()
            out.append("<hr>")
            continue
        if line.lstrip().startswith("> "):
            flush_para(); flush_list()
            out.append(f"<blockquote>{inline(line.lstrip()[2:].strip(), prefix)}</blockquote>")
            continue
        m = re.match(r"^\s*[-*+]\s+(.*)$", line)
        if m:
            flush_para()
            if list_type != "ul":
                flush_list()
                out.append("<ul>"); list_type = "ul"
            out.append(f"<li>{inline(m.group(1).strip(), prefix)}</li>")
            continue
        m = re.match(r"^\s*\d+[.、]\s+(.*)$", line)
        if m:
            flush_para()
            if list_type != "ol":
                flush_list()
                out.append("<ol>"); list_type = "ol"
            out.append(f"<li>{inline(m.group(1).strip(), prefix)}</li>")
            continue
        # 單獨一行的圖片自成一段
        if re.match(r"^!\[[^\]]*\]\(https?://[^)]+\)$", line.strip()):
            flush_para(); flush_list()
            out.append(f'<figure>{inline(line.strip(), prefix)}</figure>')
            continue
        para.append(line.strip())
    if in_code and code_buf:
        out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
    flush_para(); flush_list()
    return "\n".join(out)


# ---------- 版面 ----------

CSS = """
:root{--fg:#1f2937;--muted:#6b7280;--accent:#0f766e;--bg:#ffffff;--card:#f8fafc;--border:#e5e7eb}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;color:var(--fg);background:var(--bg);line-height:1.75}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
header.site{border-bottom:1px solid var(--border);background:var(--card)}
.wrap{max-width:860px;margin:0 auto;padding:0 20px}
header.site .wrap{padding-top:28px;padding-bottom:20px}
header.site h1{margin:0;font-size:1.7rem}
header.site h1 a{color:var(--fg)}
header.site p{margin:6px 0 0;color:var(--muted)}
nav.main{margin-top:14px;display:flex;gap:8px 11px;flex-wrap:nowrap;font-size:.8rem;white-space:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:thin;-webkit-overflow-scrolling:touch}
nav.main a{flex:0 0 auto;white-space:nowrap}
main .wrap{padding-top:24px;padding-bottom:40px}
h2.section{font-size:1.2rem;border-bottom:2px solid var(--accent);padding-bottom:6px;margin:32px 0 14px}
ul.posts{list-style:none;margin:0;padding:0}
ul.posts li{padding:10px 0;border-bottom:1px solid var(--border)}
ul.posts .meta{color:var(--muted);font-size:.85rem;margin-left:8px;white-space:nowrap}
.tag{display:inline-block;background:var(--card);border:1px solid var(--border);border-radius:999px;padding:2px 12px;margin:0 6px 8px 0;font-size:.9rem}
.searchbox{width:100%;padding:12px 14px;font-size:1rem;border:1px solid var(--border);border-radius:8px}
#search-results{margin-top:12px}
article .meta{color:var(--muted);font-size:.9rem;margin-bottom:20px}
article img{max-width:66.666%;height:auto;display:block;margin:16px auto;border-radius:6px}
figure{margin:16px 0}
blockquote{border-left:4px solid var(--border);margin:16px 0;padding:4px 16px;color:var(--muted)}
pre{background:var(--card);padding:14px;border-radius:8px;overflow-x:auto}
code{background:var(--card);padding:1px 5px;border-radius:4px}
.notice{background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:14px 18px;margin:20px 0}
.pager{display:flex;justify-content:space-between;gap:16px;margin-top:36px;padding-top:18px;border-top:1px solid var(--border);flex-wrap:wrap}
footer.site{border-top:1px solid var(--border);color:var(--muted);font-size:.88rem}
footer.site .wrap{padding-top:18px;padding-bottom:28px}
@media(max-width:640px){header.site h1{font-size:1.35rem}ul.posts .meta{display:block;margin-left:0}article img{max-width:90%}}
""".strip()

SEARCH_JS = """
(function(){
  var input=document.getElementById('search-input');
  var box=document.getElementById('search-results');
  if(!input||!box)return;
  var index=null;
  function esc(s){return s.replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function render(list,q){
    if(!q){box.innerHTML='';return;}
    if(!list.length){box.innerHTML='<p>找不到符合「'+esc(q)+'」的文章。</p>';return;}
    var h='<p>找到 '+list.length+' 篇（最多顯示 50 篇）：</p><ul class="posts">';
    list.slice(0,50).forEach(function(a){
      h+='<li><a href="'+esc(a.url)+'">'+esc(a.title)+'</a><span class="meta">'+esc(a.date)+'｜'+esc(a.category)+'</span></li>';
    });
    box.innerHTML=h+'</ul>';
  }
  input.addEventListener('input',function(){
    var q=input.value.trim().toLowerCase();
    if(!q){render([],q);return;}
    function run(){
      var hits=index.filter(function(a){
        return (a.title+' '+a.category+' '+a.summary).toLowerCase().indexOf(q)!==-1;
      });
      render(hits,q);
    }
    if(index){run();return;}
    fetch('search-index.json').then(function(r){return r.json();}).then(function(d){index=d;run();})
      .catch(function(){box.innerHTML='<p>搜尋索引載入失敗，請改用分類或年份瀏覽。</p>';});
  });
})();
""".strip()


def page(title: str, body_html: str, prefix: str = "", desc: str = SITE_DESC) -> str:
    category_links = "\n".join(
        f'<a href="{prefix}categories/{quote(cat)}.html">{html.escape(cat)}</a>'
        for cat in NAV_CATEGORIES
    )
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}｜{SITE_NAME}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<header class="site"><div class="wrap">
<h1><a href="{prefix}index.html">{SITE_NAME}</a></h1>
<p>{SITE_DESC}</p>
<nav class="main">
<a href="{prefix}index.html">首頁</a>
<a href="{prefix}archive.html">全部文章</a>
{category_links}
<a href="{prefix}about.html">關於宏勳老師</a>
</nav>
</div></header>
<main><div class="wrap">
{body_html}
</div></main>
<footer class="site"><div class="wrap">
<p>{SITE_NAME}・轉貼文章均保留原始來源標示。</p>
</div></footer>
</body>
</html>
"""


def post_list_html(articles, prefix=""):
    items = []
    for a in articles:
        badge = ("【置頂】" if a.get("pinned") else "") + ("" if a["status"] == "成功" else f'（{html.escape(a["status"])}）')
        items.append(
            f'<li><a href="{prefix}posts/{a["id"]}.html">{html.escape(a["title"])}</a>{badge}'
            f'<span class="meta">{html.escape(a["date"])}｜{html.escape(a["category"])}</span></li>'
        )
    return '<ul class="posts">\n' + "\n".join(items) + "\n</ul>"


README_TEXT = """# 宏勳老師的物流天地 — 免費靜態網站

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
"""


def build():
    src = find_src()
    files = sorted(src.glob("*.md"))
    articles = [parse_article(p) for p in files]
    # 依日期新到舊（清單原本即此順序；同日以編號小者優先）
    articles.sort(key=lambda a: (a["date"], a["num"]), reverse=False)
    articles.sort(key=lambda a: a["date"], reverse=True)

    # 清除舊產生結果（只清本腳本產生的目錄與檔案）
    for d in ["posts", "categories", "years", "assets"]:
        shutil.rmtree(BASE / d, ignore_errors=True)
        (BASE / d).mkdir(parents=True, exist_ok=True)

    (BASE / "assets" / "style.css").write_text(CSS + "\n", encoding="utf-8")
    (BASE / "assets" / "search.js").write_text(SEARCH_JS + "\n", encoding="utf-8")

    by_cat = defaultdict(list)
    by_year = defaultdict(list)
    for a in articles:
        by_cat[a["category"]].append(a)
        by_year[a["year"]].append(a)
    status_count = Counter(a["status"] for a in articles)

    # ---- 文章頁 ----
    for i, a in enumerate(articles):
        newer = articles[i - 1] if i > 0 else None
        older = articles[i + 1] if i + 1 < len(articles) else None
        if a["status"] == "成功":
            content = md_to_html(a["body"], prefix="../")
        elif a["status"] == "密碼保護":
            content = (
                '<div class="notice"><strong>此篇為密碼保護文章。</strong>'
                "輸入密碼後可閱讀全文。</div>"
            )
        else:
            content = (
                '<div class="notice"><strong>此篇備份時讀取失敗。</strong>'
                "暫無全文可顯示，日後補上。</div>"
            )
        orig = ""
        pager_parts = []
        if newer:
            pager_parts.append(
                f'<span>← 上一篇（較新）：<a href="{newer["id"]}.html">{html.escape(newer["title"])}</a></span>'
            )
        if older:
            pager_parts.append(
                f'<span>下一篇（較舊）：<a href="{older["id"]}.html">{html.escape(older["title"])}</a> →</span>'
            )
        body = f"""<article>
<h2>{html.escape(a["title"])}</h2>
<div class="meta">{html.escape(a["date"])}｜分類：<a href="../categories/{quote(a["category"])}.html">{html.escape(a["category"])}</a>｜年份：<a href="../years/{a["year"]}.html">{a["year"]}</a></div>
{content}
<hr>
{orig}
<div class="pager">{''.join(pager_parts)}</div>
<hr>
<div id="disqus_thread"></div>
<script>
var disqus_config = function () {{
this.page.url = "https://sanmu007.pages.dev/posts/{a["id"]}.html";
this.page.identifier = "{a["id"]}";
}};
(function() {{
var d = document, s = d.createElement('script');
s.src = 'https://sanmu007.disqus.com/embed.js';
s.setAttribute('data-timestamp', +new Date());
(d.head || d.body).appendChild(s);
}})();
</script>
<noscript>請啟用 JavaScript 以檢視 <a href="https://disqus.com/?ref_noscript">Disqus 留言</a>。</noscript>
</article>"""
        (BASE / "posts" / f'{a["id"]}.html').write_text(
            page(a["title"], body, prefix="../", desc=plain_text(a["body"], 120) or SITE_DESC),
            encoding="utf-8",
        )

    # ---- 分類頁 / 年份頁 ----
    for cat, items in by_cat.items():
        body = f"<h2>分類：{html.escape(cat)}（{len(items)} 篇）</h2>\n" + post_list_html(items, prefix="../")
        (BASE / "categories" / f"{cat}.html").write_text(page(f"分類：{cat}", body, prefix="../"), encoding="utf-8")
    for year, items in by_year.items():
        body = f"<h2>{html.escape(year)} 年文章（{len(items)} 篇）</h2>\n" + post_list_html(items, prefix="../")
        (BASE / "years" / f"{year}.html").write_text(page(f"{year} 年文章", body, prefix="../"), encoding="utf-8")

    # ---- 首頁 ----
    cat_tags = "\n".join(
        f'<a class="tag" href="categories/{quote(cat)}.html">{html.escape(cat)}（{len(by_cat[cat])}）</a>'
        for cat in sorted(by_cat, key=lambda c: -len(by_cat[c]))
    )
    year_tags = "\n".join(
        f'<a class="tag" href="years/{y}.html">{y}（{len(by_year[y])}）</a>'
        for y in sorted(by_year, reverse=True)
    )
    pinned = [a for a in articles if a.get("pinned")]
    latest = articles[:30]
    pinned_html = ("<h2 class=\"section\">置頂文章</h2>\n" + post_list_html(pinned) + "\n") if pinned else ""
    index_body = f"""<p>歡迎來到{SITE_NAME}。這裡收錄 {len(articles)} 篇文章（{articles[-1]["date"]} 至 {articles[0]["date"]}），
主題涵蓋物流、電子商務、供應鏈、科技趨勢與教學筆記。</p>

{pinned_html}<h2 class="section">最新文章</h2>
{post_list_html(latest)}
<p><a href="archive.html">看全部 {len(articles)} 篇文章 →</a></p>

<h2 class="section">站內搜尋</h2>
<input class="searchbox" id="search-input" type="search" placeholder="搜尋標題、分類或內文關鍵字，例如：無人機、亞馬遜、RFID">
<div id="search-results"></div>
<script src="assets/search.js"></script>

<h2 class="section">依分類瀏覽</h2>
<p>{cat_tags}</p>

<h2 class="section">依年份瀏覽</h2>
<p>{year_tags}</p>
"""
    (BASE / "index.html").write_text(page("首頁", index_body), encoding="utf-8")

    # ---- 全部文章 ----
    archive_body = f"<h2>全部文章（{len(articles)} 篇，依日期新到舊）</h2>\n" + post_list_html(articles)
    (BASE / "archive.html").write_text(page("全部文章", archive_body), encoding="utf-8")

    # ---- 關於頁 ----
    about_body = f"""<h2>關於宏勳老師</h2>
<p>林宏勳，中國科技大學行銷與流通管理系教師，長期關注物流、供應鏈、電子商務與流通產業發展；
多次擔任台中就業服務訓練客座講師，主題為 AI 在物流上的應用。</p>

<h2 class="section">關於本站</h2>
<p>本站「{SITE_NAME}」，自 2008-10-31 起，
目的自修用轉貼之新聞與資料均保留原始來源標示，著作權屬原作者／原媒體所有。</p>
<p>分類一覽：</p>
<p>{cat_tags}</p>
"""
    (BASE / "about.html").write_text(page("關於宏勳老師", about_body), encoding="utf-8")

    # ---- 搜尋索引 ----
    index_data = [
        {
            "title": a["title"],
            "date": a["date"],
            "category": a["category"],
            "url": f'posts/{a["id"]}.html',
            "summary": plain_text(a["body"], 200) if a["status"] == "成功" else a["status"],
        }
        for a in articles
    ]
    (BASE / "search-index.json").write_text(
        json.dumps(index_data, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # ---- sitemap / robots ----
    urls = ["/", "/archive.html", "/about.html"]
    urls += [f'/posts/{a["id"]}.html' for a in articles]
    urls += [f"/categories/{quote(c)}.html" for c in by_cat]
    urls += [f"/years/{y}.html" for y in by_year]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sitemap.append(f"  <url><loc>{SITE_URL}{u}</loc></url>")
    sitemap.append("</urlset>")
    (BASE / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (BASE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8"
    )

    (BASE / "README.md").write_text(README_TEXT, encoding="utf-8")

    print(f"文章總數：{len(articles)}（{dict(status_count)}）")
    print(f"文章頁：{len(list((BASE / 'posts').glob('*.html')))}")
    print(f"分類頁：{len(by_cat)}，年份頁：{len(by_year)}")
    print(f"搜尋索引：{len(index_data)} 筆")
    print(f"輸出目錄：{BASE}")


if __name__ == "__main__":
    build()
