import argparse
import base64
import json
import os
import random
import re
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import requests
from google import genai
from google.genai import types

TZ_TW = timezone(timedelta(hours=8))
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

DATA_BRANCH = "data"
DB_PATH = "tantan_db.json"

MIN_DURATION_SEC = 300       # 剔除 5 分鐘以下短片
MAX_AI_DURATION_SEC = 3600   # 超過 60 分鐘不自動解析，改由前端生成複製提示詞
MIN_DISCOVERY_SUBS = 3000    # 探索池過濾低訂閱農場台
EMA_ALPHA = 2.0 / (5.0 + 1.0)
EMA_DECAY = 1.0 - EMA_ALPHA
EMA_CAP = 20.0
EMA_PRUNE_THRESHOLD = 1.2
MAX_DYNAMIC_KEYWORDS = 15

# ───────────────────────── 1. 追蹤頻道清單（11 位核心高手）與初始詞庫 ─────────────────────────
TRACKED_CHANNELS = [
    {"name": "王伯達經濟觀點", "cat": "總經資金", "id": "UCPzy3l0-orGovZoN0fx5C_A"},
    {"name": "M觀點", "cat": "總經資金", "id": "UCT3uWFvKLVpRnEealmRwvrw"},
    {"name": "阮慕驊", "cat": "總經資金", "id": "UCZBRm-laN9nRac_Jlh1iLiw"},
    {"name": "游庭皓的財經皓角", "cat": "總經資金", "id": "https://www.youtube.com/@yutinghaofinance"},
    {"name": "老簡講股｜簡之隊", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E7%B0%A1%E4%B9%8B%E9%9A%8A2025"},
    {"name": "辣個分析師-黎志建", "cat": "盤勢籌碼", "id": "UCkf2mVeZAK7JUwR9JzeVlkQ"},
    {"name": "統一投顧", "cat": "盤勢籌碼", "id": "UCsaU-82xFFTd1dZk8P53pAw"},
    {"name": "宏爺講股", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E5%AE%8F%E7%88%BA%E8%AC%9B%E8%82%A1"},
    {"name": "玩股網楚狂人", "cat": "策略心法", "id": "https://www.youtube.com/@MadchuYT"},
    {"name": "疾速飆風", "cat": "策略心法", "id": "https://www.youtube.com/@%E7%96%BE%E9%80%9F%E9%A3%86%E9%A2%A8"},
    {"name": "老王愛說笑", "cat": "策略心法", "id": "https://www.youtube.com/@oldwangstock"},
]

INITIAL_KEYWORDS = [
    {"keyword": "總經 資金流向 流動性", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "匯率 央行 殖利率 結構", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "美債 聯準會 景氣循環", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "台股 籌碼 外資期貨 盤勢", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "台股 供應鏈 產業深度分析", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "法人籌碼 融資維持率 轉折", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "交易系統 風控 資金控管", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    {"keyword": "量化回測 趨勢交易 停損", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    {"keyword": "波段交易 心法 賺賠比", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    {"keyword": "台幣貶值 出口商 美元", "type": "dynamic", "axis": "動態趨勢", "weight": 6.0},
    {"keyword": "00631L 正2 槓桿策略", "type": "dynamic", "axis": "動態趨勢", "weight": 6.0},
    {"keyword": "台積電 CoWoS 先進封裝", "type": "dynamic", "axis": "動態趨勢", "weight": 5.5},
    {"keyword": "美股 AI伺服器 財報", "type": "dynamic", "axis": "動態趨勢", "weight": 5.5},
    {"keyword": "台股 大盤 年線 均線", "type": "dynamic", "axis": "動態趨勢", "weight": 5.0},
]

TW50_CONSTITUENTS = {
    "2330": ["台積電", "台積"], "2317": ["鴻海"], "2454": ["聯發科"], "2308": ["台達電"],
    "2382": ["廣達"], "2881": ["富邦金"], "2882": ["國泰金"], "2891": ["中信金"],
    "2303": ["聯電"], "3711": ["日月光投控", "日月光"], "2412": ["中華電"], "2886": ["兆豐金"],
    "2884": ["玉山金"], "2885": ["元大金"], "2892": ["第一金"], "2880": ["華南金"],
    "2883": ["凱基金", "開發金"], "2887": ["台新金"], "2890": ["永豐金"], "5880": ["合庫金"],
    "1216": ["統一"], "2357": ["華碩"], "2345": ["智邦"], "3231": ["緯創"],
    "6669": ["緯穎"], "2301": ["光寶科"], "3008": ["大立光"], "3034": ["聯詠"],
    "2379": ["瑞昱"], "3017": ["奇鋐"], "2327": ["國巨"], "2395": ["研華"],
    "2383": ["台光電"], "2603": ["長榮"], "2609": ["陽明"], "2615": ["萬海"],
    "2002": ["中鋼"], "1301": ["台塑"], "1303": ["南亞"], "1326": ["台化"],
    "6505": ["台塑化"], "2207": ["和泰車"], "2912": ["統一超"], "3045": ["台灣大"],
    "4904": ["遠傳"], "5871": ["中租-KY", "中租"], "5876": ["上海商銀"], "1101": ["台泥"],
    "2360": ["致茂"], "3661": ["世芯-KY", "世芯"],
}
ZH_NEWS_DOMAINS = ["cna.com.tw", "money.udn.com", "ctee.com.tw", "cnyes.com"]


# ───────────────────────── 2. GitHub `data` 孤兒分支 JSON 讀寫引擎 ─────────────────────────
def _gh_headers() -> dict:
    token = os.environ["GITHUB_TOKEN"].strip()
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _gh_repo() -> str:
    return os.environ["GITHUB_REPOSITORY"].strip()


def _default_db() -> dict:
    today_str = datetime.now(TZ_TW).strftime("%Y-%m-%d")
    return {
        "updated_at": datetime.now(TZ_TW).strftime("%Y-%m-%d %H:%M:%S"),
        "tracked_feed": [],
        "discovery_feed": [],
        "keywords": [
            {
                "keyword": k["keyword"], "type": k["type"], "axis": k["axis"],
                "weight": float(k["weight"]), "likes": 0, "passes": 0,
                "last_decay_date": today_str, "active": True,
            }
            for k in INITIAL_KEYWORDS
        ],
        "blacklist": [],
        "ir_archive_30d": [],
    }


def ensure_data_branch():
    repo = _gh_repo()
    hdrs = _gh_headers()
    ref_url = f"https://api.github.com/repos/{repo}/git/ref/heads/{DATA_BRANCH}"
    r = requests.get(ref_url, headers=hdrs, timeout=15)
    if r.status_code == 200:
        return

    init_json = json.dumps(_default_db(), ensure_ascii=False, indent=2)
    b = requests.post(
        f"https://api.github.com/repos/{repo}/git/blobs",
        headers=hdrs, json={"content": init_json, "encoding": "utf-8"}, timeout=15,
    )
    b.raise_for_status()
    t = requests.post(
        f"https://api.github.com/repos/{repo}/git/trees",
        headers=hdrs,
        json={"tree": [{"path": DB_PATH, "mode": "100644", "type": "blob", "sha": b.json()["sha"]}]},
        timeout=15,
    )
    t.raise_for_status()
    c = requests.post(
        f"https://api.github.com/repos/{repo}/git/commits",
        headers=hdrs,
        json={"message": "Initialize tantan_db.json on orphan data branch", "tree": t.json()["sha"], "parents": []},
        timeout=15,
    )
    c.raise_for_status()
    cr = requests.post(
        f"https://api.github.com/repos/{repo}/git/refs",
        headers=hdrs,
        json={"ref": f"refs/heads/{DATA_BRANCH}", "sha": c.json()["sha"]},
        timeout=15,
    )
    if cr.status_code not in (200, 201, 422):
        cr.raise_for_status()
    print(f"[DB] 已自動建立孤兒分支 `{DATA_BRANCH}` 與 `{DB_PATH}`")


def gh_load_db() -> tuple[dict, str | None]:
    ensure_data_branch()
    repo = _gh_repo()
    url = f"https://api.github.com/repos/{repo}/contents/{DB_PATH}"
    r = requests.get(url, headers=_gh_headers(), params={"ref": DATA_BRANCH}, timeout=15)
    if r.status_code == 404:
        return _default_db(), None
    r.raise_for_status()
    payload = r.json()
    raw = base64.b64decode(payload["content"]).decode("utf-8")
    db = json.loads(raw)
    base = _default_db()
    for k, v in base.items():
        db.setdefault(k, v)
    if not db.get("keywords"):
        db["keywords"] = base["keywords"]
    return db, payload["sha"]


def gh_mutate_db(mutator_fn, commit_msg: str):
    repo = _gh_repo()
    url = f"https://api.github.com/repos/{repo}/contents/{DB_PATH}"
    for attempt in range(4):
        db, sha = gh_load_db()
        mutator_fn(db)
        db["updated_at"] = datetime.now(TZ_TW).strftime("%Y-%m-%d %H:%M:%S")
        cutoff_30d = int((datetime.now(TZ_TW) - timedelta(days=30)).timestamp())
        db["tracked_feed"] = [
            v for v in db["tracked_feed"]
            if not (v.get("status") == "passed" and int(v.get("published_ts") or 0) < cutoff_30d)
        ]
        db["discovery_feed"] = [
            v for v in db["discovery_feed"]
            if not (v.get("status") == "passed" and int(v.get("published_ts") or 0) < cutoff_30d)
        ]

        encoded = base64.b64encode(json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
        body = {"message": commit_msg, "content": encoded, "branch": DATA_BRANCH}
        if sha:
            body["sha"] = sha
        resp = requests.put(url, headers=_gh_headers(), json=body, timeout=20)
        if resp.status_code in (200, 201):
            return db
        if resp.status_code in (409, 422):
            print(f"[DB] 併發寫入重試第 {attempt + 1} 次...")
            time.sleep(1.2)
            continue
        resp.raise_for_status()
    raise RuntimeError("寫入 tantan_db.json 連續衝突失敗")


# ───────────────────────── 3. YouTube 與 Gemini 工具 ─────────────────────────
def resolve_channel_id(identifier: str) -> str | None:
    if identifier.startswith("UC") and len(identifier) == 24:
        return identifier
    try:
        resp = requests.get(identifier, headers=HEADERS, timeout=10)
        m = re.search(r'"channelId":"(UC[a-zA-Z0-9_-]{22})"', resp.text)
        if m:
            return m.group(1)
    except Exception as e:
        print(f"[Warn] resolve_channel_id failed for {identifier}: {e}")
    return None


def parse_iso_duration(iso_str: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso_str or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fmt_duration(sec: int) -> str:
    if not sec or sec <= 0:
        return "未知"
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def extract_preview_from_description(desc: str) -> tuple[bool, str]:
    if not desc:
        return False, "（影片未提供簡介與章節）"
    lines = [ln.strip() for ln in desc.splitlines() if ln.strip()]
    ts_pat = re.compile(r"^(?:(\d{1,2}:)?\d{1,2}:\d{2})\s*[-–—|｜]?\s*(.+)$")
    chapters = [ln for ln in lines if ts_pat.match(ln)]
    if len(chapters) >= 3:
        return True, "\n".join(chapters[:18])

    noise_kw = ("http://", "https://", "訂閱", "按讚", "開啟小鈴鐺", "合作邀約", "免責聲明", "本頻道", "line", "ig", "fb", "臉書", "社群", "加入會員", "課程")
    clean = [ln for ln in lines if len(ln) >= 6 and not any(k in ln.lower() for k in noise_kw)]
    joined = re.sub(r"https?://\S+", "", " ".join(clean) if clean else desc.replace("\n", " ")).strip()
    return False, (joined[:180] + "…") if len(joined) > 180 else joined


def yt_batch_video_details(video_ids: list[str], yt_api_key: str) -> dict:
    if not video_ids or not yt_api_key:
        return {}
    out = {}
    for i in range(0, len(video_ids), 50):
        try:
            r = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,contentDetails,statistics", "id": ",".join(video_ids[i:i + 50]), "key": yt_api_key},
                timeout=12,
            ).json()
            for it in r.get("items", []):
                vid = it["id"]
                sn, cd = it.get("snippet", {}), it.get("contentDetails", {})
                thumbs = sn.get("thumbnails", {})
                thumb_url = thumbs.get("maxres", {}).get("url") or thumbs.get("high", {}).get("url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                out[vid] = {
                    "channel_id": sn.get("channelId", ""),
                    "channel": sn.get("channelTitle", ""),
                    "title": sn.get("title", ""),
                    "description": sn.get("description", ""),
                    "thumbnail": thumb_url,
                    "duration_sec": parse_iso_duration(cd.get("duration", "")),
                    "published_at": sn.get("publishedAt", ""),
                }
        except Exception as e:
            print(f"[Warn] yt_batch_video_details failed: {e}")
    return out


def yt_batch_channel_subs(channel_ids: list[str], yt_api_key: str) -> dict:
    if not channel_ids or not yt_api_key:
        return {}
    out, uniq = {}, list(set(channel_ids))
    for i in range(0, len(uniq), 50):
        try:
            r = requests.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "statistics", "id": ",".join(uniq[i:i + 50]), "key": yt_api_key},
                timeout=12,
            ).json()
            for it in r.get("items", []):
                out[it["id"]] = int(it.get("statistics", {}).get("subscriberCount", 0) or 0)
        except Exception as e:
            print(f"[Warn] yt_batch_channel_subs failed: {e}")
    return out


def analyze_video_with_gemini(url: str, title: str, chapters_hint: str, gemini_key: str) -> dict | None:
    if not gemini_key:
        return None
    client = genai.Client(api_key=gemini_key)
    prompt = f"""請以「專業台股與總經實戰交易員」的視角，直接解析這部 YouTube 影片《{title}》的實際內容。
參考章節／大綱線索（供核對結構用）：
{chapters_hint[:800]}

請嚴格輸出 JSON（不要額外廢話）：
{{
  "one_liner": "一句話點破這支影片最核心的結論與交易價值（45字內）",
  "core_arguments": [
    "主要論述 1：拆解因果鏈與底層結構變化，必須保留講者提到的具體數據水位",
    "主要論述 2：...",
    "主要論述 3：..."
  ],
  "trading_details": {{
    "targets_and_sectors": "影片中提及的具體台股/美股標的、ETF 或產業供應鏈與多空邏輯（無個股請註明）",
    "strategy_and_mindset": "可落地的交易策略、進出場節奏、資金控管或風控心法",
    "risks_and_counterpoints": "講者警示的風險、反面情境，或投資人容易忽略的盲點"
  }}
}}"""
    try:
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=types.Content(
                parts=[types.Part(file_data=types.FileData(file_uri=url)), types.Part(text=prompt)]
            ),
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
        )
        raw = re.sub(r"^```json\s*|\s*```$", "", (resp.text or "").strip(), flags=re.S).strip()
        parsed = json.loads(raw)
        if "one_liner" in parsed and "core_arguments" in parsed:
            return parsed
    except Exception as e:
        print(f"[Warn] Gemini analyze failed for {url}: {e}")
    return None


# ───────────────────────── 4. 0050 法說會 30 天滾動抓取 ─────────────────────────
def _match_tw50(title: str):
    for code, aliases in TW50_CONSTITUENTS.items():
        if code in title or any(a in title for a in aliases):
            return code, aliases[0]
    return None, None


def _norm_title_set(t: str) -> set[str]:
    s = re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", unicodedata.normalize("NFKC", t or "").lower())
    return {s[i:i + 2] for i in range(max(0, len(s) - 1))}


def _is_dup_ir(new_item: dict, existing_list: list[dict]) -> bool:
    n_set = _norm_title_set(new_item["title"])
    for ex in existing_list:
        if ex["url"] == new_item["url"] or ex["title"] == new_item["title"]:
            return True
        if ex["code"] == new_item["code"] and abs(int(ex["pub_ts"]) - int(new_item["pub_ts"])) <= 3 * 86400:
            e_set = _norm_title_set(ex["title"])
            if n_set and e_set and (len(n_set & e_set) / min(len(n_set), len(e_set))) >= 0.45:
                return True
    return False


def fetch_recent_ir_news() -> list[dict]:
    now_tw = datetime.now(TZ_TW)
    cutoff_30d_ts = int((now_tw - timedelta(days=30)).timestamp())
    start_3d_ts = int((now_tw - timedelta(days=3)).timestamp())
    end_ts = int(now_tw.timestamp())
    fetched = []

    for cat in ("tw_stock", "headline"):
        try:
            r = requests.get(
                f"https://api.cnyes.com/media/api/v1/newslist/category/{cat}",
                params={"startAt": start_3d_ts, "endAt": end_ts, "limit": 50},
                headers=HEADERS, timeout=8,
            )
            if r.status_code == 200:
                for it in r.json().get("items", {}).get("data", []):
                    title = str(it.get("title", "")).strip()
                    nid, pts = it.get("newsId"), int(it.get("publishAt") or 0)
                    if not nid or "法說" not in title or pts < start_3d_ts:
                        continue
                    code, comp = _match_tw50(title)
                    if code:
                        fetched.append({
                            "uid": f"cnyes_{nid}", "pub_ts": pts,
                            "pub_str": datetime.fromtimestamp(pts, TZ_TW).strftime("%Y/%m/%d %H:%M"),
                            "code": code, "company": comp, "title": title,
                            "url": f"https://news.cnyes.com/news/id/{nid}", "source": "鉅亨網",
                        })
        except Exception:
            continue

    zh_sites = " OR ".join(f"site:{d}" for d in ZH_NEWS_DOMAINS)
    q = f"({zh_sites}) (法說會 OR 法說) after:{(now_tw - timedelta(days=3)).strftime('%Y-%m-%d')}"
    try:
        r = requests.get(
            f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW",
            headers=HEADERS, timeout=8,
        )
        if r.status_code == 200:
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:40]:
                raw_t, link_el, pub_el, src_el = item.find("title"), item.find("link"), item.find("pubDate"), item.find("source")
                title = re.sub(r"\s*-\s*[^-]+$", "", raw_t.text if raw_t is not None else "").strip()
                link = (link_el.text if link_el is not None else "").strip()
                if not title or not link or "法說" not in title:
                    continue
                try:
                    dt = parsedate_to_datetime(pub_el.text)
                    dt_tw = (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(TZ_TW)
                    pts = int(dt_tw.timestamp())
                except Exception:
                    pts, dt_tw = end_ts, now_tw
                if pts < cutoff_30d_ts:
                    continue
                code, comp = _match_tw50(title)
                if code:
                    fetched.append({
                        "uid": f"rss_{abs(hash(link)) % 10**10}", "pub_ts": pts,
                        "pub_str": dt_tw.strftime("%Y/%m/%d %H:%M"),
                        "code": code, "company": comp, "title": title, "url": link,
                        "source": src_el.text.strip() if (src_el is not None and src_el.text) else "財經媒體",
                    })
    except Exception:
        pass
    return fetched


# ───────────────────────── 5. 每小時排程：追蹤清單 + 收藏補抓 + 30日法說會 ─────────────────────────
def run_hourly():
    yt_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    db_snap, _ = gh_load_db()

    existing_vids = {v["video_id"] for v in db_snap["tracked_feed"]}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=72)
    candidates = []

    for ch in TRACKED_CHANNELS:
        cid = resolve_channel_id(ch["id"])
        if not cid:
            continue
        feed = feedparser.parse(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
        for entry in feed.entries:
            if "/shorts/" in getattr(entry, "link", ""):
                continue
            vid = getattr(entry, "yt_videoid", "")
            pub_parsed = getattr(entry, "published_parsed", None)
            if not vid or vid in existing_vids or not pub_parsed:
                continue
            pub_utc = datetime(*pub_parsed[:6], tzinfo=timezone.utc)
            if pub_utc < cutoff:
                continue
            candidates.append({
                "video_id": vid, "channel_id": cid, "channel": ch["name"], "category": ch["cat"],
                "title": entry.title, "url": f"https://www.youtube.com/watch?v={vid}",
                "pub_utc": pub_utc, "rss_summary": getattr(entry, "summary", ""),
            })
        time.sleep(0.25)

    new_tracked = []
    if candidates:
        details_map = yt_batch_video_details([x["video_id"] for x in candidates], yt_key)
        for it in candidates:
            vid = it["video_id"]
            det = details_map.get(vid, {})
            dur_sec = det.get("duration_sec", 0)
            if dur_sec and dur_sec < MIN_DURATION_SEC:
                continue
            desc = det.get("description") or it["rss_summary"]
            has_ch, preview = extract_preview_from_description(desc)
            thumb = det.get("thumbnail") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            pub_tw = it["pub_utc"].astimezone(TZ_TW).strftime("%m/%d %H:%M")

            if dur_sec and dur_sec > MAX_AI_DURATION_SEC:
                sum_status, ai_obj = "too_long", None
            else:
                ai_obj = analyze_video_with_gemini(it["url"], it["title"], preview, gemini_key)
                sum_status = "ready" if ai_obj else "pending"
                time.sleep(2.5)

            new_tracked.append({
                "video_id": vid, "channel_id": it["channel_id"], "channel": it["channel"],
                "category": it["category"], "title": it["title"], "url": it["url"],
                "thumbnail": thumb, "duration_sec": dur_sec, "duration_str": fmt_duration(dur_sec),
                "published_tw": pub_tw, "published_ts": int(it["pub_utc"].timestamp()),
                "has_chapters": has_ch, "preview_text": preview,
                "summary_status": sum_status, "ai_analysis": ai_obj,
                "status": "unread", "saved_fav": False, "swiped_at": "",
            })

    retry_tr_results = {}
    for v in [x for x in db_snap["tracked_feed"] if x.get("summary_status") == "pending" and x.get("status") != "passed"][:3]:
        res = analyze_video_with_gemini(v["url"], v["title"], v.get("preview_text", ""), gemini_key)
        if res:
            retry_tr_results[v["video_id"]] = res
        time.sleep(2.5)

    fav_di_results = {}
    for v in [x for x in db_snap["discovery_feed"] if x.get("status") == "bookmarked" and x.get("summary_status") == "pending"][:6]:
        if int(v.get("duration_sec") or 0) > MAX_AI_DURATION_SEC:
            fav_di_results[v["video_id"]] = ("too_long", None)
        else:
            res = analyze_video_with_gemini(v["url"], v["title"], v.get("preview_text", ""), gemini_key)
            if res:
                fav_di_results[v["video_id"]] = ("ready", res)
            time.sleep(2.5)

    recent_ir = fetch_recent_ir_news()
    cutoff_30d_ts = int((datetime.now(TZ_TW) - timedelta(days=30)).timestamp())

    def _merge_hourly(db: dict):
        ex_vids = {v["video_id"] for v in db["tracked_feed"]}
        for item in new_tracked:
            if item["video_id"] not in ex_vids:
                db["tracked_feed"].append(item)
                ex_vids.add(item["video_id"])

        for v in db["tracked_feed"]:
            if v["video_id"] in retry_tr_results:
                v["summary_status"] = "ready"
                v["ai_analysis"] = retry_tr_results[v["video_id"]]

        for v in db["discovery_feed"]:
            if v["video_id"] in fav_di_results:
                st_code, obj = fav_di_results[v["video_id"]]
                v["summary_status"] = st_code
                if obj:
                    v["ai_analysis"] = obj

        kept_ir = [r for r in db["ir_archive_30d"] if int(r.get("pub_ts") or 0) >= cutoff_30d_ts]
        for item in sorted(recent_ir, key=lambda x: x["pub_ts"], reverse=True):
            if not _is_dup_ir(item, kept_ir):
                kept_ir.append(item)
        kept_ir.sort(key=lambda x: int(x["pub_ts"]), reverse=True)
        db["ir_archive_30d"] = kept_ir[:200]

    gh_mutate_db(_merge_hourly, f"Hourly sync: +{len(new_tracked)} tracked, +{len(fav_di_results)} favs")
    print(f"[Hourly] 完成：新增追蹤 {len(new_tracked)} 部、解析收藏 {len(fav_di_results)} 部、法說會檢查 {len(recent_ir)} 則")


# ───────────────────────── 6. 探索池（40/30/30 分散）＋ 5 日活躍 EMA 進化 ─────────────────────────
def _evolve_keywords_with_gemini(db_snap: dict, gemini_key: str) -> list[str]:
    if not gemini_key:
        return []
    now_tw = datetime.now(TZ_TW)
    if os.getenv("FORCE_EVOLVE") != "1" and not (now_tw.weekday() in (2, 6) and now_tw.hour >= 19):
        return []

    cutoff_3d = int((now_tw - timedelta(days=3)).timestamp())
    cutoff_7d = int((now_tw - timedelta(days=7)).timestamp())
    tr_titles = [
        f"{v['title']} ({v.get('preview_text','')[:55]})"
        for v in db_snap["tracked_feed"] if int(v.get("published_ts") or 0) >= cutoff_3d
    ][:20]
    fav_titles = [
        v["title"] for v in db_snap["discovery_feed"]
        if v.get("status") == "bookmarked" and int(v.get("published_ts") or 0) >= cutoff_7d
    ][:15]
    if not tr_titles and not fav_titles:
        return []

    client = genai.Client(api_key=gemini_key)
    prompt = f"""你是台股與總經交易員的情報雷達。以下是近期頂尖財經頻道與用戶剛收藏的影片標題：
【追蹤高手近 3 日標題】
{chr(10).join(tr_titles)}
【用戶近 7 日收藏標題】
{chr(10).join(fav_titles)}

請從中萃取 5 個「最新浮現、具體且適合拿去 YouTube 搜尋深度分析片」的繁體中文關鍵字組（每組 2～3 個詞用空白隔開）。
避開過於籠統的詞與存股新手詞。嚴格回傳 JSON 陣列：["關鍵字1", "關鍵字2", "關鍵字3", "關鍵字4", "關鍵字5"]"""
    try:
        resp = client.models.generate_content(
            model=GEMINI_MODEL, contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        raw = re.sub(r"^```json\s*|\s*```$", "", (resp.text or "").strip(), flags=re.S).strip()
        return [str(x).strip() for x in json.loads(raw)[:5] if str(x).strip()]
    except Exception as e:
        print(f"[Warn] Keyword evolution failed: {e}")
        return []


def run_discovery():
    yt_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not yt_key:
        print("[Error] 缺少 YOUTUBE_API_KEY")
        return

    db_snap, _ = gh_load_db()
    new_evolved_kws = _evolve_keywords_with_gemini(db_snap, gemini_key)
    today_str = datetime.now(TZ_TW).strftime("%Y-%m-%d")

    swiped_dates = {
        v.get("swiped_at", "")[:10]
        for v in (db_snap["tracked_feed"] + db_snap["discovery_feed"]) if v.get("swiped_at")
    }

    def _calc_updated_keywords(kw_list: list[dict]) -> list[dict]:
        out = []
        for r in kw_list:
            row = dict(r)
            w = float(row.get("weight") or 5.0)
            last_d = row.get("last_decay_date", "")
            if row.get("type") == "dynamic" and bool(row.get("active", True)):
                if any(d > last_d for d in swiped_dates) and last_d != today_str:
                    w = round(w * EMA_DECAY, 2)
                    row["last_decay_date"] = today_str
                row["weight"] = min(EMA_CAP, max(0.0, w))
                if row["weight"] < EMA_PRUNE_THRESHOLD:
                    continue
            else:
                row["weight"] = w
            out.append(row)

        by_kw = {r["keyword"]: r for r in out}
        for nkw in new_evolved_kws:
            if nkw in by_kw:
                by_kw[nkw]["weight"] = round(min(EMA_CAP, float(by_kw[nkw]["weight"]) + 3.0), 2)
            else:
                item = {
                    "keyword": nkw, "type": "dynamic", "axis": "動態趨勢",
                    "weight": 5.0, "likes": 0, "passes": 0,
                    "last_decay_date": today_str, "active": True,
                }
                out.append(item)
                by_kw[nkw] = item

        ev = [r for r in out if r.get("type") == "evergreen"]
        dy = sorted([r for r in out if r.get("type") == "dynamic"], key=lambda x: float(x["weight"]), reverse=True)[:MAX_DYNAMIC_KEYWORDS]
        return ev + dy

    active_kws = _calc_updated_keywords(db_snap["keywords"])
    evergreen = [r for r in active_kws if r.get("type") == "evergreen" and bool(r.get("active", True))]
    dynamic = sorted([r for r in active_kws if r.get("type") == "dynamic" and bool(r.get("active", True))], key=lambda x: float(x["weight"]), reverse=True)

    # 40% EMA 高分詞 + 30% 三軸常駐框架詞 + 30% 中後段隨機跨界探索詞
    picks = [(r["keyword"], f"EMA熱門詞 #{r['keyword'].split()[0]}") for r in dynamic[:4]]
    for ax in ("總經資金", "盤勢籌碼", "策略心法"):
        pool = [r for r in evergreen if r.get("axis") == ax]
        if pool:
            ch_kw = random.choice(pool)
            picks.append((ch_kw["keyword"], f"核心框架 #{ax}"))
    rest_dyn = dynamic[4:]
    random.shuffle(rest_dyn)
    for r in rest_dyn[:3]:
        picks.append((r["keyword"], f"跨界探索 #{r['keyword'].split()[0]}"))

    tracked_cids = {resolve_channel_id(c["id"]) for c in TRACKED_CHANNELS} - {None}
    blocked_cids = {b["channel_id"] for b in db_snap["blacklist"] if bool(b.get("is_blocked"))}
    seen_vids = {v["video_id"] for v in db_snap["tracked_feed"]} | {v["video_id"] for v in db_snap["discovery_feed"]}

    published_after = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw_hits = []
    for kw, src_tag in picks:
        try:
            resp = requests.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "part": "snippet", "q": kw, "type": "video", "order": "relevance",
                    "relevanceLanguage": "zh-Hant", "publishedAfter": published_after,
                    "maxResults": 8, "key": yt_key,
                },
                timeout=12,
            ).json()
            for it in resp.get("items", []):
                vid = it.get("id", {}).get("videoId")
                cid = it.get("snippet", {}).get("channelId")
                if not vid or vid in seen_vids or cid in tracked_cids or cid in blocked_cids:
                    continue
                raw_hits.append({"video_id": vid, "channel_id": cid, "source_tag": src_tag, "source_keyword": kw})
        except Exception as e:
            print(f"[Warn] Search failed for {kw}: {e}")
        time.sleep(0.2)

    uniq_hits = list({h["video_id"]: h for h in raw_hits}.values())
    vid_details = yt_batch_video_details([h["video_id"] for h in uniq_hits], yt_key)
    sub_map = yt_batch_channel_subs([h["channel_id"] for h in uniq_hits], yt_key)

    kw_cnt, ch_used, new_disc = {}, set(), []
    for h in uniq_hits:
        vid, cid = h["video_id"], h["channel_id"]
        det = vid_details.get(vid)
        if not det or det["duration_sec"] < MIN_DURATION_SEC:
            continue
        if sub_map.get(cid, 0) < MIN_DISCOVERY_SUBS:
            continue
        if cid in ch_used or kw_cnt.get(h["source_keyword"], 0) >= 2:
            continue

        has_ch, preview = extract_preview_from_description(det["description"])
        try:
            pub_dt = datetime.fromisoformat(det["published_at"].replace("Z", "+00:00"))
        except Exception:
            pub_dt = datetime.now(timezone.utc)

        ch_used.add(cid)
        kw_cnt[h["source_keyword"]] = kw_cnt.get(h["source_keyword"], 0) + 1
        new_disc.append({
            "video_id": vid, "channel_id": cid, "channel": det["channel"],
            "source_tag": h["source_tag"], "source_keyword": h["source_keyword"],
            "title": det["title"], "url": f"https://www.youtube.com/watch?v={vid}",
            "thumbnail": det["thumbnail"], "duration_sec": det["duration_sec"],
            "duration_str": fmt_duration(det["duration_sec"]),
            "published_tw": pub_dt.astimezone(TZ_TW).strftime("%m/%d %H:%M"),
            "published_ts": int(pub_dt.timestamp()), "has_chapters": has_ch,
            "preview_text": preview,
            "summary_status": "too_long" if det["duration_sec"] > MAX_AI_DURATION_SEC else "none",
            "ai_analysis": None, "status": "unread", "swiped_at": "",
        })

    def _merge_discovery(db: dict):
        db["keywords"] = _calc_updated_keywords(db["keywords"])
        ex_vids = {v["video_id"] for v in db["discovery_feed"]} | {v["video_id"] for v in db["tracked_feed"]}
        for item in new_disc:
            if item["video_id"] not in ex_vids:
                db["discovery_feed"].append(item)
                ex_vids.add(item["video_id"])

    gh_mutate_db(_merge_discovery, f"Discovery sync: +{len(new_disc)} videos")
    print(f"[Discovery] 完成：新增探索影片 {len(new_disc)} 部，詞庫數 {len(active_kws)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["hourly", "discovery"], required=True)
    args = parser.parse_args()
    if args.mode == "hourly":
        run_hourly()
    else:
        run_discovery()
