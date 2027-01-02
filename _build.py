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
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote

SITE_NAME = "宏勳老師物流天地"
SITE_DESC = "智慧物流、供應鏈、電商流通與 AI 趨勢的教學與產業觀察"
# TODO: 部署後若綁定自訂網域，請把這裡改成正式網域再重跑（影響 sitemap.xml / robots.txt）
SITE_URL = "https://sanmu007.pages.dev"
NAV_CATEGORIES = [
    "AI與智慧物流科技",
    "倉儲運輸與供應鏈管理",
    "國際物流與港埠貿易",
    "電商流通與零售創新",
    "產業政策與永續趨勢",
    "職涯發展與求職訓練",
    "教學筆記與證照資源",
    "投資理財與生活隨筆",
]

# 廣告欄位（站內搜尋下方）：清單結構，每筆 (連結, 圖片, alt)；
# 多筆時每 5 秒淡入淡出輪播，點圖連各自網站。圖片可填完整網址或站內相對路徑。
ADS = [
    ("https://vplus-shop.com/", "images/ad-vplus-select.png", "V家選物 V+SELECT"),
    ("posts/2026123101.html", "images/ai-smart-manufacturing-poster.png", "AI 智慧製造招生"),
]

# 熱門文章側欄：固定代表作（文章 ID，順序即顯示順序）
POPULAR_IDS = ["2026122702", "2026122501", "2026122302", "2026121603", "4041752954"]

# 股市跑馬燈（TradingView 免費 Ticker Tape，全站導覽列下方）
TICKER_SYMBOLS = [
    ("TWSE:IX0001", "加權指數"),
    ("AMEX:EWT", "台灣50 ETF"),
    ("FOREXCOM:DJI", "道瓊"),
    ("AMEX:SPY", "S&P 500（SPY）"),
    ("NASDAQ:QQQ", "那斯達克 QQQ"),
    ("NASDAQ:SOXX", "費半 SOXX"),
    ("NASDAQ:NVDA", "NVIDIA"),
    ("NASDAQ:AAPL", "Apple"),
    ("NASDAQ:TSLA", "Tesla"),
    ("NYSE:TSM", "台積電 ADR（TSM）"),
]


def ticker_html() -> str:
    symbols = ",\n      ".join(
        '{"proName": "%s", "title": "%s"}' % (s, t) for s, t in TICKER_SYMBOLS
    )
    return f"""<div class="ticker tradingview-widget-container">
<div class="tradingview-widget-container__widget"></div>
<script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-ticker-tape.js" async>
{{
  "symbols": [
      {symbols}
  ],
  "showSymbolLogo": true,
  "colorTheme": "light",
  "isTransparent": true,
  "displayMode": "adaptive",
  "locale": "zh_TW"
}}
</script>
</div>"""


def ad_html(prefix: str = "") -> str:
    ads = [(link, img, alt) for link, img, alt in ADS if link and img]
    if not ads:
        return ""
    slides = []
    for i, (link, img, alt) in enumerate(ads):
        src = img if img.startswith(("http://", "https://")) else prefix + img
        cls = "adslide active" if i == 0 else "adslide"
        slides.append(
            f'<a class="{cls}" href="{html.escape(link, quote=True)}" target="_blank" rel="noopener">'
            f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}"><span style="position:absolute;right:6px;bottom:6px;background:rgba(0,0,0,.55);color:#fff;font-size:12px;padding:2px 6px;border-radius:4px">廣告</span></a>'
        )
    script = ""
    if len(ads) > 1:
        script = """<script>
(function(){var s=document.querySelectorAll('.adcarousel .adslide');if(s.length<2)return;var i=0;
setInterval(function(){s[i].classList.remove('active');i=(i+1)%s.length;s[i].classList.add('active');},5000);})();
</script>
"""
    return '<div class="adcarousel">\n' + "\n".join(slides) + "\n</div>\n" + script


BASE = Path(__file__).resolve().parent
SRC_CANDIDATES = [
    BASE / "content" / "posts",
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
    if "title" in meta:
        meta={"編號":meta.get("編號","999"),"標題":meta.get("title","").strip(chr(34)),"日期":meta.get("date","")[:10],"個人分類":meta.get("category","").strip(chr(34)),"備份狀態":"成功","標籤":meta.get("tags","").strip("[]").replace("'","").replace('"',"").replace(",", "、"),"置頂":"是" if meta.get("pinned")=="true" else ""}
    # 文章 ID：優先取檔名後段，其次原始 URL 最後一段
    m = re.search(r"(?:_|^)(\d+)\.md$", path.name)
    article_id = m.group(1) if m else meta.get("原始URL", "").rstrip("/").split("/")[-1]
    title = meta.get("標題", path.stem)
    # 去掉內文開頭與標題重複的一級標題
    body = re.sub(r"^#\s+" + re.escape(title) + r"\s*\n", "", body, count=1)
    return {
        "id": article_id,
        "num": meta.get("編號", ""),
        "title": title,
        "date": meta.get("日期", ""),
        "sort": meta.get("排序時間", "") or (meta.get("日期", "") + " 00:00"),
        "year": (meta.get("日期", "")[:4] or "未知"),
        "category": meta.get("個人分類", "未顯示") or "未顯示",
        "url": meta.get("原始URL", ""),
        "status": meta.get("備份狀態", "成功"),
        "pinned": meta.get("置頂", "") in ("是","true","True","1"),
        "tags": [t.strip() for t in re.split(r"[,、]", meta.get("標籤", "")) if t.strip()],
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
    if text.strip().startswith(("<video","<img","<p ","<div ")):
        return text.strip()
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
            txt=" ".join(x.strip() for x in para)
            if txt.startswith(("圖片來源","影片來源","圖說","來源：")) and len(txt)<200:
                out.append('<p style="text-align:center">' + "<br>\n".join(inline(x, prefix) for x in para) + "</p>")
            elif txt.startswith("資料來源"):
                parts=[x.strip() for x in txt.replace("、","\n").splitlines() if x.strip()]
                out.append("<p>" + "<br>\n".join(inline(x, prefix) for x in parts) + "</p>")
            else:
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
header.site{background:#0f766e;color:#fff}
.wrap{max-width:1100px;margin:0 auto;padding:0 20px}
header.site .wrap.head{padding-top:22px;padding-bottom:16px}
header.site h1{margin:0;font-size:1.7rem}
header.site h1 a{color:#fff}
header.site p{margin:6px 0 0;color:rgba(255,255,255,.85)}
nav.main{background:#e6f4f1}
nav.main .wrap{display:flex;gap:6px;flex-wrap:wrap;font-size:.82rem;white-space:nowrap;overflow-x:auto;padding-top:9px;padding-bottom:9px;scrollbar-width:none;-webkit-overflow-scrolling:touch}
nav.main .wrap::-webkit-scrollbar{display:none}
nav.main a{flex:0 0 auto;white-space:nowrap;color:#fff;background:linear-gradient(180deg,#14957f,#0f766e);border-radius:999px;padding:5px 11px;font-weight:600;box-shadow:0 1px 3px rgba(15,118,110,.35);transition:background .15s,transform .15s}
nav.main a:hover{background:linear-gradient(180deg,#0f766e,#0b5a53);text-decoration:none;transform:translateY(-1px)}
.tickerbar{background:var(--bg);border-bottom:1px solid var(--border)}
.ticker{min-height:46px}
.adcarousel{position:relative;position:relative;margin:14px 0;aspect-ratio:5/3}
.adcarousel .adslide{position:absolute;inset:0;opacity:0;transition:opacity .8s ease;pointer-events:none}
.adcarousel .adslide.active{opacity:1;pointer-events:auto}
.adcarousel img{width:100%;height:100%;object-fit:cover;display:block;border-radius:10px;border:1px solid var(--border)}
ul.popular{list-style:none;margin:0;padding:0}
ul.popular li{padding:7px 0;border-bottom:1px solid var(--border);font-size:.94rem}
.sharebar{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0 6px}
.sharebar a{color:#fff;border-radius:8px;padding:7px 16px;font-weight:600;font-size:.92rem}
.sharebar a:hover{text-decoration:none;opacity:.88}
.sharebar .share-line{background:#06c755}
.sharebar .share-fb{background:#1877f2}
.related h2.section{margin-top:26px}
#backtop{position:fixed;right:18px;bottom:18px;width:44px;height:44px;border:0;border-radius:50%;background:linear-gradient(180deg,#14957f,#0f766e);color:#fff;font-size:1.15rem;cursor:pointer;box-shadow:0 2px 8px rgba(15,118,110,.4);opacity:0;pointer-events:none;transition:opacity .25s;z-index:50}
#backtop.show{opacity:1;pointer-events:auto}
main .wrap{padding-top:24px;padding-bottom:40px}
main .wrap.layout{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:36px;align-items:start}
main .wrap.single{max-width:860px}
aside.side h2.section{font-size:1.02rem;margin:26px 0 10px}
aside.side h2.section:first-child{margin-top:0}
aside.side .tag{font-size:.82rem;padding:1px 10px;margin:0 4px 6px 0}
.tagcloud{display:flex;flex-wrap:wrap;gap:6px}
aside.side .tagcloud .tag{margin:0}
aside.side .searchbox{padding:10px 12px;font-size:.95rem}
.subscribe p{margin:0 0 10px;color:var(--muted);font-size:.9rem}
.subscribe .rssbtn{display:block;text-align:center;color:#fff;background:linear-gradient(180deg,#14957f,#0f766e);border-radius:8px;padding:9px 12px;font-weight:600;box-shadow:0 1px 3px rgba(15,118,110,.35);margin-bottom:10px}
.subscribe .rssbtn:hover{background:linear-gradient(180deg,#0f766e,#0b5a53);text-decoration:none}
.subscribe form{display:flex;gap:6px}
.subscribe input[type=email]{flex:1;min-width:0;padding:9px 10px;font-size:.92rem;border:1px solid var(--border);border-radius:8px}
.subscribe button{flex:0 0 auto;color:#fff;background:linear-gradient(180deg,#14957f,#0f766e);border:0;border-radius:8px;padding:9px 14px;font-weight:600;cursor:pointer;box-shadow:0 1px 3px rgba(15,118,110,.35)}
.subscribe button:hover{background:linear-gradient(180deg,#0f766e,#0b5a53)}
h2.section{font-size:1.2rem;border-bottom:2px solid var(--accent);padding-bottom:6px;margin:32px 0 14px}
ul.posts{list-style:none;margin:0;padding:0}
ul.posts li{padding:10px 0;border-bottom:1px solid var(--border)}
.newbadge{display:inline-block;vertical-align:middle;margin-left:8px;background:#dc2626;color:#fff;font-size:.68rem;font-weight:700;letter-spacing:.06em;line-height:1;padding:3px 7px;border-radius:999px;animation:newpulse 1.6s ease-in-out infinite}
@keyframes newpulse{0%,100%{opacity:1}50%{opacity:.55}}
@media(prefers-reduced-motion:reduce){.newbadge{animation:none}}
ul.posts .meta{color:var(--muted);font-size:.85rem;margin-left:8px;white-space:nowrap}
.tag{display:inline-block;background:var(--card);border:1px solid var(--border);border-radius:999px;padding:2px 12px;margin:0 6px 8px 0;font-size:.9rem}
.searchbox{width:100%;padding:12px 14px;font-size:1rem;border:1px solid var(--border);border-radius:8px}
#search-results{margin-top:12px}
article .meta{color:var(--muted);font-size:.9rem;margin-bottom:20px}
article{font-size:1rem}article img,article video{max-width:66.666%;max-height:82.5vh;width:auto;height:auto;display:block;margin:16px auto;border-radius:6px;object-fit:contain}article iframe{display:block;margin:16px auto}
figure{margin:16px 0}
blockquote{border-left:4px solid var(--border);margin:16px 0;padding:4px 16px;color:var(--muted)}
pre{background:var(--card);padding:14px;border-radius:8px;overflow-x:auto}
code{background:var(--card);padding:1px 5px;border-radius:4px}
.notice{background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:14px 18px;margin:20px 0}
.pager{display:flex;justify-content:space-between;gap:16px;margin-top:36px;padding-top:18px;border-top:1px solid var(--border);flex-wrap:wrap}
footer.site{border-top:1px solid var(--border);color:var(--muted);font-size:.88rem}
footer.site .wrap{padding-top:18px;padding-bottom:28px}
@media(max-width:860px){main .wrap.layout{grid-template-columns:minmax(0,1fr)}aside.side{margin-top:8px}}
@media(max-width:640px){header.site h1{font-size:1.35rem}nav.main .wrap{font-size:.76rem;gap:5px}nav.main a{padding:4px 9px}ul.posts .meta{display:block;margin-left:0}article img{max-width:90%}}
""".strip()

SEARCH_JS = """
(function(){
  var input=document.getElementById('search-input');
  var box=document.getElementById('search-results');
  if(!input||!box)return;
  var indexUrl=input.getAttribute('data-index')||'search-index.json';
  var prefix=input.getAttribute('data-prefix')||'';
  var index=null;
  function esc(s){return s.replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function render(list,q){
    if(!q){box.innerHTML='';return;}
    if(!list.length){box.innerHTML='<p>找不到符合「'+esc(q)+'」的文章。</p>';return;}
    var h='<p>搜尋結果：</p><ul class="posts">';
    list.slice(0,50).forEach(function(a){
      h+='<li data-date="'+esc(a.date)+'"><a href="'+esc(prefix+a.url)+'">'+esc(a.title)+'</a><span class="meta">'+esc(a.date)+'｜'+esc(a.category)+'</span></li>';
    });
    box.innerHTML=h+'</ul>';
    if(window.__markNew)window.__markNew(box);
  }
  input.addEventListener('input',function(){
    var q=input.value.trim().toLowerCase();
    if(!q){render([],q);return;}
    function run(){
      var hits=index.filter(function(a){
        return (a.title+' '+a.category+' '+(a.tags||[]).join(' ')+' '+a.summary).toLowerCase().indexOf(q)!==-1;
      });
      render(hits,q);
    }
    if(index){run();return;}
    fetch(indexUrl).then(function(r){return r.json();}).then(function(d){index=d;run();})
      .catch(function(){box.innerHTML='<p>搜尋索引載入失敗，請改用分類瀏覽。</p>';});
  });
})();
""".strip()


# 右側欄資料（build() 讀完文章後填入）：分類／標籤／年份與篇數
SIDEBAR_DATA = {"categories": [], "tags": [], "years": [], "popular": []}


def subscribe_html(prefix: str = "") -> str:
    """訂閱新文章：RSS 連結＋ Buttondown Email 訂閱表單。"""
    return f"""<h2 class="section">訂閱新文章</h2>
<div class="subscribe">
<p>有新文章時提醒你，不錯過更新。</p>
<a class="rssbtn" href="{prefix}feed.xml">RSS 訂閱</a>
<form action="https://buttondown.com/api/emails/embed-subscribe/sanmu007" method="post" target="_blank">
<input type="email" name="email" placeholder="輸入 Email 訂閱" required>
<input type="hidden" name="embed" value="1">
<button type="submit">訂閱</button>
</form>
</div>
"""


def popular_html(prefix: str = "") -> str:
    """熱門文章側欄：固定 5 篇代表作。"""
    if not SIDEBAR_DATA["popular"]:
        return ""
    items = "\n".join(
        f'<li data-date="{html.escape(date, quote=True)}"><a href="{prefix}posts/{pid}.html">{html.escape(title)}</a></li>'
        for pid, title, date in SIDEBAR_DATA["popular"]
    )
    return f'<h2 class="section">熱門文章</h2>\n<ul class="popular">\n{items}\n</ul>\n'


def share_html(article: dict) -> str:
    """文章底 LINE／Facebook 分享按鈕（分享新站網址與標題）。"""
    url = quote(f'{SITE_URL}/posts/{article["id"]}.html', safe="")
    title = quote(article["title"], safe="")
    return f"""<div class="sharebar">
<a class="share-line" href="https://social-plugins.line.me/lineit/share?url={url}&amp;text={title}" target="_blank" rel="noopener">分享到 LINE</a>
<a class="share-fb" href="https://www.facebook.com/sharer/sharer.php?u={url}" target="_blank" rel="noopener">分享到 Facebook</a>
</div>
"""


def sidebar_html(prefix: str = "") -> str:
    """B 版右側欄：站內搜尋、廣告、訂閱新文章、依標籤瀏覽（分類在導覽列）。"""
    tag_cloud = "\n".join(
        f'<a class="tag" href="{prefix}tags/{quote(t)}.html">{html.escape(t)}</a>'
        for t, n in SIDEBAR_DATA["tags"]
    )
    return f"""<aside class="side">
<h2 class="section">當地天氣</h2><div id="weather-box">取得位置中…</div><script>(function(){{var b=document.getElementById('weather-box');var W={{0:'晴',1:'大致晴',2:'多雲',3:'陰',45:'霧',48:'霧',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',61:'小雨',63:'雨',65:'大雨',71:'小雪',73:'雪',75:'大雪',80:'陣雨',81:'陣雨',82:'大陣雨',95:'雷雨'}};function show(lat,lon,name){{Promise.all([fetch('https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+'&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,precipitation_probability&timezone=auto').then(r=>r.json()),fetch('https://air-quality-api.open-meteo.com/v1/air-quality?latitude='+lat+'&longitude='+lon+'&current=us_aqi').then(r=>r.json()).catch(()=>null)]).then(function(a){{var c=a[0].current;var aqi=a[1]&&a[1].current?a[1].current.us_aqi:null;var aq=aqi==null?'':(aqi<=50?'良好':aqi<=100?'普通':aqi<=150?'對敏感族群不健康':aqi<=200?'不健康':'非常不健康');b.innerHTML='所在地：'+(name?name+' ':'')+c.temperature_2m+'°C '+(W[c.weather_code]||'')+'<br>體感 '+c.apparent_temperature+'°C・降雨機率 '+(c.precipitation_probability??0)+'%<br>濕度 '+c.relative_humidity_2m+'%'+(aqi==null?'':'・空氣品質 AQI '+aqi+'（'+aq+'）');}}).catch(()=>b.textContent='天氣取得失敗');}}if(navigator.geolocation){{navigator.geolocation.getCurrentPosition(p=>{{fetch('https://api.bigdatacloud.net/data/reverse-geocode-client?latitude='+p.coords.latitude+'&longitude='+p.coords.longitude+'&localityLanguage=zh').then(r=>r.json()).then(g=>show(p.coords.latitude,p.coords.longitude,g.city||g.locality||'當地')).catch(()=>show(p.coords.latitude,p.coords.longitude,'當地'));}},()=>show(24.99,121.30,'桃園')); }}else{{show(24.99,121.30,'桃園');}}}})();</script>
{ad_html(prefix)}
{popular_html(prefix)}<h2 class="section">站內搜尋</h2>
<input class="searchbox" id="search-input" type="search" data-index="{prefix}search-index.json" data-prefix="{prefix}" placeholder="搜尋標題、分類或關鍵字">
<div id="search-results"></div>
<script src="{prefix}assets/search.js"></script>
{subscribe_html(prefix)}
<h2 class="section">依標籤瀏覽</h2>
<div class="tagcloud">{tag_cloud}</div>
</aside>"""


def page(title: str, body_html: str, prefix: str = "", desc: str = SITE_DESC, sidebar: bool = True) -> str:
    category_links = "\n".join(
        f'<a href="{prefix}categories/{quote(cat)}.html">{html.escape(cat)}</a>'
        for cat in NAV_CATEGORIES
    )
    if sidebar:
        main_html = f"""<main><div class="wrap layout">
<div class="content">
{body_html}
</div>
{sidebar_html(prefix)}
</div></main>"""
    else:
        main_html = f"""<main><div class="wrap single">
{body_html}
</div></main>"""
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}｜{SITE_NAME}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<link rel="stylesheet" href="{prefix}assets/style.css">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} RSS" href="{prefix}feed.xml">
</head>
<body>
<header class="site"><div class="wrap head">
<h1><a href="{prefix}index.html">{SITE_NAME}</a></h1>
<p>{SITE_DESC}</p>
</div>
<nav class="main"><div class="wrap">
<a href="{prefix}index.html">首頁</a>
<a href="{prefix}archive.html">全部文章</a>
{category_links}
<a href="{prefix}about.html">關於我</a>
</div></nav>
</header>
{main_html}
<footer class="site"><div class="wrap">
<p>{SITE_NAME}・轉貼文章均保留原始來源標示。</p>
</div></footer>
<button id="backtop" type="button" aria-label="回到頂部" title="回到頂部">↑</button>
<script>
(function(){{var b=document.getElementById('backtop');
window.addEventListener('scroll',function(){{b.classList.toggle('show',window.scrollY>400);}},{{passive:true}});
b.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});}})();
// 三天內新文章 NEW 徽章：依讀者當下日期判斷（含今天共三天，未來日期也算），過期自動消失
window.__markNew=function(root){{
  var now=new Date();var today=new Date(now.getFullYear(),now.getMonth(),now.getDate());
  (root||document).querySelectorAll('[data-date]').forEach(function(el){{
    if(el.querySelector(':scope > .newbadge')||el.querySelector(':scope > a + .newbadge'))return;
    var m=/^(\\d{{4}})-(\\d{{2}})-(\\d{{2}})/.exec(el.getAttribute('data-date')||'');
    if(!m)return;
    var d=new Date(+m[1],+m[2]-1,+m[3]);
    var diff=Math.round((today-d)/86400000);
    if(diff>2)return;
    var badge=document.createElement('span');
    badge.className='newbadge';badge.textContent='NEW';
    var link=el.querySelector(':scope > a');
    if(link&&el.tagName==='LI')link.after(badge);else el.appendChild(badge);
  }});
}};
window.__markNew(document);
</script>
</body>
</html>
"""


def post_list_html(articles, prefix=""):
    items = []
    for a in articles:
        badge = "" if a["status"] == "成功" else f'（{html.escape(a["status"])}）'
        items.append(
            f'<li data-date="{html.escape(a["date"], quote=True)}"><a href="{prefix}posts/{a["id"]}.html">{html.escape(a["title"])}</a>{badge}'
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
    # 依日期新到舊；同日可用 frontmatter「排序時間」對齊痞客邦發佈先後，
    # 未填者同日以編號小者優先（維持歷史文章既有順序）
    articles.sort(key=lambda a: (a["sort"], a["num"]), reverse=False)
    articles.sort(key=lambda a: a["sort"], reverse=True)
    for _id,_t,_d in [("4045787538","上課檔案下載","2025-03-13"),("4043995345","ERP證照資料","2020-05-07"),("4043296484","個人使用資料","2016-09-19"),("4042564193","採購管理參考檔案","2015-10-21"),("4039937879","SOLE 檔案","2013-11-18"),("2026122801","ERP練習考場-基礎模組","2026-12-28")]:
        if not any(a["id"]==_id for a in articles):
            articles.append({"id":_id,"title":_t,"date":_d,"year":_d[:4],"category":"教學筆記與證照資源","tags":["教學與證照考場"],"status":"密碼保護","body":"","pinned":False,"sort":_d,"num":0})
    articles.sort(key=lambda a: a["sort"], reverse=True)

    preserved={}
    for fp in (BASE/"posts").glob("*.html"):
        txt=fp.read_text(encoding="utf-8",errors="ignore")
        if "encrypted-post:start" in txt: preserved[fp.name]=txt
    # 清除舊產生結果（只清本腳本產生的目錄與檔案）
    for d in ["posts", "categories", "years", "tags", "assets"]:
        shutil.rmtree(BASE / d, ignore_errors=True)
        (BASE / d).mkdir(parents=True, exist_ok=True)

    (BASE / "assets" / "style.css").write_text(CSS + "\n", encoding="utf-8")
    (BASE / "assets" / "search.js").write_text(SEARCH_JS + "\n", encoding="utf-8")

    # 密碼保護文章只出現在其分類頁列表與文章頁本身：
    # 全部文章、首頁最新、標籤頁、年份頁與上一篇／下一篇皆排除（搜尋可找標題）。
    public_articles = [a for a in articles if a["status"] == "成功"]
    by_cat = defaultdict(list)
    by_year = defaultdict(list)
    by_tag = defaultdict(list)
    for a in articles:
        by_cat[a["category"]].append(a)
        # 年份／標籤頁仍產生（避免密碼文章頁的年份、標籤連結失效），但列表只放公開文章
        by_year[a["year"]]
        for t in a.get("tags", []):
            by_tag[t]
        if a["status"] == "成功":
            by_year[a["year"]].append(a)
        for t in a.get("tags", []):
            # 例外：「證照資源」標籤頁只顯示密碼文章
            if a["status"] == "成功" and t != "證照資源":
                by_tag[t].append(a)
            elif a["status"] == "密碼保護" and t in ("證照資源","教學與證照考場"):
                by_tag[t].append(a)
    status_count = Counter(a["status"] for a in articles)

    # B 版右側欄資料：分類依導覽順序、標籤依篇數、年份新到舊
    SIDEBAR_DATA["categories"] = [
        (cat, len(by_cat[cat])) for cat in NAV_CATEGORIES if cat in by_cat
    ]
    SIDEBAR_DATA["tags"] = [
        (t, len(by_tag[t]))
        for t in sorted(by_tag, key=lambda t: -len(by_tag[t]))
        if by_tag[t]
    ]
    SIDEBAR_DATA["years"] = [
        (y, len(by_year[y])) for y in sorted(by_year, reverse=True) if by_year[y]
    ]
    by_id = {a["id"]: a for a in articles}
    SIDEBAR_DATA["popular"] = [
        (pid, by_id[pid]["title"], by_id[pid]["date"]) for pid in POPULAR_IDS if pid in by_id
    ]

    # ---- 文章頁 ----
    public_index = {a["id"]: i for i, a in enumerate(public_articles)}
    for a in articles:
        i = public_index.get(a["id"])
        newer = public_articles[i - 1] if i is not None and i > 0 else None
        older = (
            public_articles[i + 1]
            if i is not None and i + 1 < len(public_articles)
            else None
        )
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
        # 相關文章：同標籤公開文章最多 3 篇（排除自己與密碼文章），無相關不顯示
        my_tags = set(a.get("tags", []))
        related = []
        if my_tags:
            scored = [
                (len(my_tags & set(x.get("tags", []))), idx, x)
                for idx, x in enumerate(public_articles)
                if x["id"] != a["id"] and my_tags & set(x.get("tags", []))
            ]
            scored.sort(key=lambda s: (-s[0], s[1]))
            related = [x for _, _, x in scored[:3]]
        related_html = ""
        if related:
            related_html = (
                '<div class="related"><h2 class="section">相關文章</h2>\n'
                + post_list_html(related, prefix="../")
                + "\n</div>\n"
            )
        tags_html = ""
        if a.get("tags"):
            tags_html = "｜標籤：" + " ".join(
                f'<a class="tag" href="../tags/{quote(t)}.html">{html.escape(t)}</a>' for t in a["tags"]
            )
        body = f"""<article>
<h2 data-date="{html.escape(a["date"], quote=True)}">{html.escape(a["title"])}</h2>
<div class="meta">{html.escape(a["date"])}｜分類：<a href="../categories/{quote(a["category"])}.html">{html.escape(a["category"])}</a>｜年份：<a href="../years/{a["year"]}.html">{a["year"]}</a>{tags_html}</div>
{content}
<hr>
{orig}
<div class="pager">{''.join(pager_parts)}</div>
{share_html(a)}{related_html}<hr>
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
        body = f"<h2>分類：{html.escape(cat)}</h2>\n" + post_list_html(items, prefix="../")
        (BASE / "categories" / f"{cat}.html").write_text(page(f"分類：{cat}", body, prefix="../"), encoding="utf-8")
    for year, items in by_year.items():
        body = f"<h2>{html.escape(year)} 年文章</h2>\n" + post_list_html(items, prefix="../")
        (BASE / "years" / f"{year}.html").write_text(page(f"{year} 年文章", body, prefix="../"), encoding="utf-8")

    for tag, items in by_tag.items():
        body = f"<h2>標籤：{html.escape(tag)}</h2>\n" + post_list_html(items, prefix="../")
        (BASE / "tags" / f"{tag}.html").write_text(page(f"標籤：{tag}", body, prefix="../"), encoding="utf-8")

    # ---- 首頁 ----
    pinned = [a for a in articles if a.get("pinned")]
    latest = public_articles[:10]
    pinned_html = ("<h2 class=\"section\">置頂文章</h2>\n" + post_list_html(pinned) + "\n") if pinned else ""
    index_body = f"""<p>歡迎來到{SITE_NAME}，2008 年從無名小站、痞客邦到 2026 年起自建網站，主題涵蓋智慧物流、供應鏈、電商流通、AI 科技趨勢與授課教學筆記。</p>

{pinned_html}<h2 class="section">最新文章</h2>
{post_list_html(latest)}
<p><a href="archive.html">看本站全部文章 →</a></p>
"""
    (BASE / "index.html").write_text(page("首頁", index_body), encoding="utf-8")

    # ---- 全部文章 ----
    archive_body = "<h2>全部文章（依日期新到舊）</h2>\n" + post_list_html(public_articles)
    (BASE / "archive.html").write_text(page("全部文章", archive_body), encoding="utf-8")

    # ---- 關於頁 ----
    about_cat_tags = "\n".join(
        f'<a class="tag" href="categories/{quote(cat)}.html">{html.escape(cat)}</a>'
        for cat in NAV_CATEGORIES
        if cat in by_cat
    )
    about_body = f"""<h2>關於我</h2>
<p>林宏勳，中國科技大學行銷與流通管理系教師，長期關注智慧物流、供應鏈、電商流通與 AI 趨勢發展；多次受邀至台中、苗栗、新竹與桃園等地就業中心及公協會擔任實務講師，分享主題聚焦 AI 智慧物流與自動化發展在物流上的應用。</p>

<h2 class="section">關於本站</h2>
<p>本站自 2008 年起，為教學目的學習紀錄，轉貼之新聞與資料均保留原始來源標示，著作權屬原作者／原媒體所有。</p>
<p>分類一覽：</p>
<p>{about_cat_tags}</p>

<h2 class="section">演講邀約</h2>
<p>多次受邀至台中、苗栗、新竹、桃園等地就業中心、公協會及企業擔任實務講師，演講主題方向：</p>
<ul>
<li>AI 在物流上的應用：從倉儲自動化到現場人員的新價值</li>
<li>智慧物流發展趨勢：從智慧物流到 AI 物流升級</li>
<li>鼎新 ERP 規劃與軟體操作教學</li>
<li>其他就業增能相關主題</li>
</ul>
<p>演講邀約請來信：<a href="mailto:sanmu.lin@gmail.com">sanmu.lin@gmail.com</a></p>
"""
    (BASE / "about.html").write_text(page("關於我", about_body, sidebar=False), encoding="utf-8")

    # ---- 搜尋索引 ----
    index_data = [
        {
            "title": a["title"],
            "date": a["date"],
            "category": a["category"],
            "tags": a.get("tags", []),
            "url": f'posts/{a["id"]}.html',
            # 密碼文章可搜尋標題，但不放內文摘要，避免外洩
            "summary": plain_text(a["body"], 200) if a["status"] == "成功" else "",
        }
        for a in articles
    ]
    (BASE / "search-index.json").write_text(
        json.dumps(index_data, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # ---- RSS feed（最新 20 篇公開文章，密碼文章不列入）----
    tz_tw = timezone(timedelta(hours=8))

    def rfc822(a):
        raw = (a.get("sort") or a["date"]).strip()
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return format_datetime(datetime.strptime(raw, fmt).replace(tzinfo=tz_tw))
            except ValueError:
                continue
        return format_datetime(datetime.now(tz_tw))

    feed_items = []
    for a in public_articles[:20]:
        link = f'{SITE_URL}/posts/{a["id"]}.html'
        feed_items.append(
            "  <item>\n"
            f'    <title>{html.escape(a["title"])}</title>\n'
            f"    <link>{link}</link>\n"
            f'    <guid isPermaLink="true">{link}</guid>\n'
            f"    <pubDate>{rfc822(a)}</pubDate>\n"
            f'    <category>{html.escape(a["category"])}</category>\n'
            f'    <description>{html.escape(plain_text(a["body"], 200))}</description>\n'
            "  </item>"
        )
    feed = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{html.escape(SITE_NAME)}</title>\n"
        f"    <link>{SITE_URL}/</link>\n"
        f"    <description>{html.escape(SITE_DESC)}</description>\n"
        "    <language>zh-Hant</language>\n"
        f'    <atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        f"    <lastBuildDate>{format_datetime(datetime.now(tz_tw))}</lastBuildDate>\n"
        + "\n".join(feed_items)
        + "\n  </channel>\n</rss>\n"
    )
    (BASE / "feed.xml").write_text(feed, encoding="utf-8")

    # ---- sitemap / robots ----
    urls = ["/", "/archive.html", "/about.html"]
    urls += [f'/posts/{a["id"]}.html' for a in articles]
    urls += [f"/categories/{quote(c)}.html" for c in by_cat]
    urls += [f"/years/{y}.html" for y in by_year]
    urls += [f"/tags/{quote(t)}.html" for t in by_tag]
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

    for name,txt in preserved.items():
        (BASE/"posts"/name).write_text(txt,encoding="utf-8")
    print(f"文章總數：{len(articles)}（{dict(status_count)}）")
    print(f"文章頁：{len(list((BASE / 'posts').glob('*.html')))}")
    print(f"分類頁：{len(by_cat)}，年份頁：{len(by_year)}，標籤頁：{len(by_tag)}")
    print(f"搜尋索引：{len(index_data)} 筆")
    print(f"輸出目錄：{BASE}")


if __name__ == "__main__":
    build()
