import argparse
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
import gspread
import requests
from google import genai
from google.genai import types
from google.oauth2.service_account import Credentials

TZ_TW = timezone(timedelta(hours=8))
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

MIN_DURATION_SEC = 300    # 過濾 5 分鐘以下短片
MAX_AI_DURATION_SEC = 3600 # 超過 60 分鐘不自動解析，改由前端生成複製提示詞
MIN_DISCOVERY_SUBS = 3000  # 探索池過濾低訂閱農場台
EMA_ALPHA = 2.0 / (5.0 + 1.0)  # 5 日活躍 EMA 平滑係數 (~0.3333)
EMA_DECAY = 1.0 - EMA_ALPHA    # 0.6667
EMA_CAP = 20.0
EMA_PRUNE_THRESHOLD = 1.2
MAX_DYNAMIC_KEYWORDS = 15

# ───────────────────────── 1. 追蹤頻道清單（11 位核心高手） ─────────────────────────
TRACKED_CHANNELS = [
    # 總經資金
    {"name": "王伯達經濟觀點", "cat": "總經資金", "id": "UCPzy3l0-orGovZoN0fx5C_A"},
    {"name": "M觀點", "cat": "總經資金", "id": "UCT3uWFvKLVpRnEealmRwvrw"},
    {"name": "阮慕驊", "cat": "總經資金", "id": "UCZBRm-laN9nRac_Jlh1iLiw"},
    {"name": "游庭皓的財經皓角", "cat": "總經資金", "id": "https://www.youtube.com/@yutinghaofinance"},
    # 盤勢籌碼
    {"name": "老簡講股｜簡之隊", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E7%B0%A1%E4%B9%8B%E9%9A%8A2025"},
    {"name": "辣個分析師-黎志建", "cat": "盤勢籌碼", "id": "UCkf2mVeZAK7JUwR9JzeVlkQ"},
    {"name": "統一投顧", "cat": "盤勢籌碼", "id": "UCsaU-82xFFTd1dZk8P53pAw"},
    {"name": "宏爺講股", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E5%AE%8F%E7%88%BA%E8%AC%9B%E8%82%A1"},
    # 策略心法
    {"name": "玩股網楚狂人", "cat": "策略心法", "id": "https://www.youtube.com/@MadchuYT"},
    {"name": "疾速飆風", "cat": "策略心法", "id": "https://www.youtube.com/@%E7%96%BE%E9%80%9F%E9%A3%86%E9%A2%A8"},
    {"name": "老王愛說笑", "cat": "策略心法", "id": "https://www.youtube.com/@oldwangstock"},
]

# 初始詞庫（自動寫入空表）
INITIAL_KEYWORDS = [
    # 常駐底層框架詞（三軸各 3 個，永不淘汰）
    {"keyword": "總經 資金流向 流動性", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "匯率 央行 殖利率 結構", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "美債 聯準會 景氣循環", "type": "evergreen", "axis": "總經資金", "weight": 8.0},
    {"keyword": "台股 籌碼 外資期貨 盤勢", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "台股 供應鏈 產業深度分析", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "法人籌碼 融資維持率 轉折", "type": "evergreen", "axis": "盤勢籌碼", "weight": 8.0},
    {"keyword": "交易系統 風控 資金控管", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    {"keyword": "量化回測 趨勢交易 停損", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    {"keyword": "波段交易 心法 賺賠比", "type": "evergreen", "axis": "策略心法", "weight": 8.0},
    # 動態趨勢種子詞（依 5 日活躍 EMA 浮動與淘汰）
    {"keyword": "台幣貶值 出口商 美元", "type": "dynamic", "axis": "動態趨勢", "weight": 6.0},
    {"keyword": "00631L 正2 槓桿策略", "type": "dynamic", "axis": "動態趨勢", "weight": 6.0},
    {"keyword": "台積電 CoWoS 先進封裝", "type": "dynamic", "axis": "動態趨勢", "weight": 5.5},
    {"keyword": "美股 AI伺服器 財報", "type": "dynamic", "axis": "動態趨勢", "weight": 5.5},
    {"keyword": "台股 大盤 年線 均線", "type": "dynamic", "axis": "動態趨勢", "weight": 5.0},
]

# 0050 核心成分股清單（供 30 天法說會累積庫比對）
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

SHEET_SCHEMAS = {
    "Tracked_Feed": [
        "video_id", "channel_id", "channel", "category", "title", "url", "thumbnail",
        "duration_sec", "duration_str", "published_tw", "published_ts",
        "has_chapters", "preview_text", "summary_status", "ai_json",
        "status", "saved_fav", "swiped_at"
    ],
    "Discovery_Feed": [
        "video_id", "channel_id", "channel", "source_tag", "source_keyword", "title", "url", "thumbnail",
        "duration_sec", "duration_str", "published_tw", "published_ts",
        "has_chapters", "preview_text", "summary_status", "ai_json",
        "status", "swiped_at"
    ],
    "Keyword_Brain": [
        "keyword", "type", "axis", "weight", "likes", "passes", "last_decay_date", "active"
    ],
    "Channel_Blacklist": [
        "channel_id", "channel_name", "pass_count", "is_blocked", "updated_at"
    ],
    "IR_Archive_30D": [
        "uid", "pub_ts", "pub_str", "code", "company", "title", "url", "source"
    ],
}


# ───────────────────────── 2. Google Sheets 連線與初始化 ─────────────────────────
def get_spreadsheet():
    raw_cred = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    sheet_id = os.environ["GOOGLE_SHEET_ID"]
    info = json.loads(raw_cred)
    creds = Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    existing = {ws.title: ws for ws in sh.worksheets()}

    for title, headers in SHEET_SCHEMAS.items():
        if title not in existing:
            ws = sh.add_worksheet(title=title, rows=1000, cols=len(headers) + 2)
            ws.append_row(headers)
            existing[title] = ws
        else:
            ws = existing[title]
            first_row = ws.row_values(1)
            if first_row != headers:
                ws.update("A1", [headers])

    # 若 Keyword_Brain 為空，自動填入初始詞庫
    kw_ws = existing["Keyword_Brain"]
    if len(kw_ws.get_all_values()) <= 1:
        today_str = datetime.now(TZ_TW).strftime("%Y-%m-%d")
        rows = [
            [k["keyword"], k["type"], k["axis"], k["weight"], 0, 0, today_str, "TRUE"]
            for k in INITIAL_KEYWORDS
        ]
        kw_ws.append_rows(rows)

    return sh


def ws_to_dicts(ws):
    vals = ws.get_all_values()
    if len(vals) <= 1:
        return []
    headers = vals[0]
    out = []
    for r in vals[1:]:
        padded = r + [""] * max(0, len(headers) - len(r))
        out.append(dict(zip(headers, padded[:len(headers)])))
    return out


# ───────────────────────── 3. YouTube 工具（解析、章節清洗、API 批次查詢） ─────────────────────────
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
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mi * 60 + s


def fmt_duration(sec: int) -> str:
    if not sec or sec <= 0:
        return "未知"
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def extract_preview_from_description(desc: str) -> tuple[bool, str]:
    """章節優先清洗器：偵測 >=3 個時間軸章節就直接抽出，否則洗掉廣告連結回傳前 180 字"""
    if not desc:
        return False, "（影片未提供簡介與章節）"

    lines = [ln.strip() for ln in desc.splitlines() if ln.strip()]
    ts_pat = re.compile(r"^(?:(\d{1,2}:)?\d{1,2}:\d{2})\s*[-–—|｜]?\s*(.+)$")
    chapters = []
    for ln in lines:
        if ts_pat.match(ln):
            chapters.append(ln)

    if len(chapters) >= 3:
        return True, "\n".join(chapters[:18])

    # 無章節：過濾網址、社群邀請、免責警語
    noise_kw = ("http://", "https://", "訂閱", "按讚", "開啟小鈴鐺", "合作邀約", "免責聲明", "本頻道", "Line", "IG", "FB", "臉書", "社群", "加入會員", "課程")
    clean_lines = []
    for ln in lines:
        if any(k.lower() in ln.lower() for k in noise_kw):
            continue
        if len(ln) < 6:
            continue
        clean_lines.append(ln)
    joined = " ".join(clean_lines) if clean_lines else desc.replace("\n", " ")
    joined = re.sub(r"https?://\S+", "", joined).strip()
    return False, (joined[:180] + "…") if len(joined) > 180 else joined


def yt_batch_video_details(video_ids: list[str], yt_api_key: str) -> dict:
    """用 videos.list 批次查片長、完整簡介、縮圖、頻道ID（每 50 部僅耗 1 unit）"""
    if not video_ids or not yt_api_key:
        return {}
    out = {}
    for i in range(0, len(video_ids), 50):
        chunk = video_ids[i:i + 50]
        try:
            r = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={
                    "part": "snippet,contentDetails,statistics",
                    "id": ",".join(chunk),
                    "key": yt_api_key,
                },
                timeout=12,
            ).json()
            for it in r.get("items", []):
                vid = it["id"]
                sn = it.get("snippet", {})
                cd = it.get("contentDetails", {})
                thumbs = sn.get("thumbnails", {})
                thumb_url = (
                    thumbs.get("maxres", {}).get("url")
                    or thumbs.get("high", {}).get("url")
                    or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                )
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
    out = {}
    uniq = list(set(channel_ids))
    for i in range(0, len(uniq), 50):
        chunk = uniq[i:i + 50]
        try:
            r = requests.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "statistics", "id": ",".join(chunk), "key": yt_api_key},
                timeout=12,
            ).json()
            for it in r.get("items", []):
                st_obj = it.get("statistics", {})
                out[it["id"]] = int(st_obj.get("subscriberCount", 0) or 0)
        except Exception as e:
            print(f"[Warn] yt_batch_channel_subs failed: {e}")
    return out


# ───────────────────────── 4. Gemini API 深度論述引擎 ─────────────────────────
def analyze_video_with_gemini(url: str, title: str, chapters_hint: str, gemini_key: str) -> dict | None:
    if not gemini_key:
        return None
    client = genai.Client(api_key=gemini_key)
    prompt = f"""請以「專業台股與總經實戰交易員」的視角，直接解析這部 YouTube 影片《{title}》的實際內容。
參考章節／大綱線索（供核對結構用）：
{chapters_hint[:800]}

請嚴格輸出 JSON（不要額外廢話），格式如下：
{{
  "one_liner": "一句話點破這支影片最核心的結論與交易價值（45字內）",
  "core_arguments": [
    "主要論述 1：拆解因果鏈與底層結構變化，必須保留講者提到的具體數據水位（匯率/殖利率/均線/籌碼/成長率）",
    "主要論述 2：...",
    "主要論述 3：..."
  ],
  "trading_details": {{
    "targets_and_sectors": "影片中提及的具體台股/美股標的、ETF 或產業供應鏈與多空邏輯（若純講心法或總經無個股，請寫『純總經／交易心法，未點名特定個股』）",
    "strategy_and_mindset": "可落地的交易策略、進出場節奏、資金控管或風控心法",
    "risks_and_counterpoints": "講者警示的風險、反面情境，或投資人容易忽略的盲點"
  }}
}}"""
    try:
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=types.Content(
                parts=[
                    types.Part(file_data=types.FileData(file_uri=url)),
                    types.Part(text=prompt),
                ]
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.S).strip()
        parsed = json.loads(raw)
        if "one_liner" in parsed and "core_arguments" in parsed:
            return parsed
    except Exception as e:
        print(f"[Warn] Gemini analyze failed for {url}: {e}")
    return None


# ───────────────────────── 5. 每小時任務：追蹤清單 + 收藏補抓 + 30日法說會 ─────────────────────────
def run_hourly(sh):
    yt_key = os.getenv("YOUTUBE_API_KEY", "")
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(hours=72)

    # A. 掃描 11 個追蹤頻道 RSS
    ws_tr = sh.worksheet("Tracked_Feed")
    existing_rows = ws_to_dicts(ws_tr)
    existing_vids = {r["video_id"] for r in existing_rows}

    candidate_items = []
    for ch in TRACKED_CHANNELS:
        cid = resolve_channel_id(ch["id"])
        if not cid:
            continue
        feed = feedparser.parse(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
        for entry in feed.entries:
            if "/shorts/" in entry.link:
                continue
            vid = getattr(entry, "yt_videoid", "")
            if not vid or vid in existing_vids:
                continue
            pub_utc = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            if pub_utc < cutoff:
                continue
            candidate_items.append({
                "video_id": vid,
                "channel_id": cid,
                "channel": ch["name"],
                "category": ch["cat"],
                "title": entry.title,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "pub_utc": pub_utc,
                "rss_summary": getattr(entry, "summary", ""),
            })
        time.sleep(0.3)

    if candidate_items:
        details_map = yt_batch_video_details([x["video_id"] for x in candidate_items], yt_key)
        new_rows = []
        for it in candidate_items:
            vid = it["video_id"]
            det = details_map.get(vid, {})
            dur_sec = det.get("duration_sec", 0)
            # 若 API 有回傳片長且小於 5 分鐘則踢掉
            if dur_sec and dur_sec < MIN_DURATION_SEC:
                continue
            desc = det.get("description") or it["rss_summary"]
            has_ch, preview = extract_preview_from_description(desc)
            thumb = det.get("thumbnail") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            pub_tw = it["pub_utc"].astimezone(TZ_TW).strftime("%m/%d %H:%M")

            # 長片超過 60 分鐘不自動呼叫 Gemini，標記 too_long
            if dur_sec and dur_sec > MAX_AI_DURATION_SEC:
                sum_status = "too_long"
                ai_json_str = ""
            else:
                res = analyze_video_with_gemini(it["url"], it["title"], preview, gemini_key)
                if res:
                    sum_status = "ready"
                    ai_json_str = json.dumps(res, ensure_ascii=False)
                else:
                    sum_status = "pending"
                    ai_json_str = ""
                time.sleep(2.5)  # 避免觸發免費版 Gemini RPM 上限

            new_rows.append([
                vid, it["channel_id"], it["channel"], it["category"], it["title"],
                it["url"], thumb, dur_sec, fmt_duration(dur_sec), pub_tw, int(it["pub_utc"].timestamp()),
                "TRUE" if has_ch else "FALSE", preview, sum_status, ai_json_str,
                "unread", "FALSE", ""
            ])

        if new_rows:
            ws_tr.append_rows(new_rows)
            print(f"[Hourly] Tracked_Feed 新增 {len(new_rows)} 部影片")

    # 順便重試 Tracked_Feed 裡上次失敗的 pending（每次最多補 3 部）
    retry_tr = [r for r in existing_rows if r.get("summary_status") == "pending" and r.get("status") != "passed"][:3]
    for r in retry_tr:
        res = analyze_video_with_gemini(r["url"], r["title"], r.get("preview_text", ""), gemini_key)
        if res:
            cell = ws_tr.find(r["video_id"], in_column=1)
            if cell:
                ws_tr.update_cell(cell.row, 14, "ready")
                ws_tr.update_cell(cell.row, 15, json.dumps(res, ensure_ascii=False))
        time.sleep(2.5)

    # B. 補解析 Discovery_Feed 中使用者剛按收藏（pending）的影片
    ws_di = sh.worksheet("Discovery_Feed")
    disc_rows = ws_to_dicts(ws_di)
    pending_favs = [r for r in disc_rows if r.get("status") == "bookmarked" and r.get("summary_status") == "pending"]
    for r in pending_favs[:6]:
        dur_sec = int(float(r.get("duration_sec") or 0))
        cell = ws_di.find(r["video_id"], in_column=1)
        if not cell:
            continue
        if dur_sec > MAX_AI_DURATION_SEC:
            ws_di.update_cell(cell.row, 15, "too_long")
            continue
        res = analyze_video_with_gemini(r["url"], r["title"], r.get("preview_text", ""), gemini_key)
        if res:
            ws_di.update_cell(cell.row, 15, "ready")
            ws_di.update_cell(cell.row, 16, json.dumps(res, ensure_ascii=False))
            print(f"[Hourly] 已解析收藏影片：{r['title']}")
        time.sleep(2.5)

    # C. 累積並清理 30 天 0050 成分股法說會
    update_ir_archive_30d(sh)


# ───────────────────────── 6. 0050 法說會 30 天滾動累積引擎 ─────────────────────────
def _match_tw50(title: str):
    for code, aliases in TW50_CONSTITUENTS.items():
        if code in title or any(a in title for a in aliases):
            return code, aliases[0]
    return None, None


def _norm_title_set(t: str) -> set[str]:
    s = unicodedata.normalize("NFKC", t or "").lower()
    s = re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", s)
    return {s[i:i + 2] for i in range(max(0, len(s) - 1))}


def _is_dup_ir(new_item, existing_list) -> bool:
    n_set = _norm_title_set(new_item["title"])
    for ex in existing_list:
        if ex["url"] == new_item["url"] or ex["title"] == new_item["title"]:
            return True
        # 同公司且發布時間在 3 天內，比對標題重疊度避免重複洗版
        if ex["code"] == new_item["code"] and abs(int(ex["pub_ts"]) - int(new_item["pub_ts"])) <= 3 * 86400:
            e_set = _norm_title_set(ex["title"])
            if n_set and e_set:
                ov = len(n_set & e_set) / min(len(n_set), len(e_set))
                if ov >= 0.45:
                    return True
    return False


def update_ir_archive_30d(sh):
    ws = sh.worksheet("IR_Archive_30D")
    now_tw = datetime.now(TZ_TW)
    cutoff_30d_ts = int((now_tw - timedelta(days=30)).timestamp())
    start_3d_ts = int((now_tw - timedelta(days=3)).timestamp())
    end_ts = int(now_tw.timestamp())

    # 讀取現有資料並剔除超過 30 天者
    existing = []
    for r in ws_to_dicts(ws):
        try:
            pts = int(float(r.get("pub_ts") or 0))
            if pts >= cutoff_30d_ts:
                r["pub_ts"] = pts
                existing.append(r)
        except Exception:
            continue

    fetched = []
    # 1. 鉅亨網 API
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
                    nid = it.get("newsId")
                    pts = int(it.get("publishAt") or 0)
                    if not nid or "法說" not in title or pts < start_3d_ts:
                        continue
                    code, comp = _match_tw50(title)
                    if code:
                        pub_str = datetime.fromtimestamp(pts, TZ_TW).strftime("%Y/%m/%d %H:%M")
                        fetched.append({
                            "uid": f"cnyes_{nid}", "pub_ts": pts, "pub_str": pub_str,
                            "code": code, "company": comp, "title": title,
                            "url": f"https://news.cnyes.com/news/id/{nid}", "source": "鉅亨網",
                        })
        except Exception:
            continue

    # 2. Google News RSS（白名單媒體）
    zh_sites = " OR ".join(f"site:{d}" for d in ZH_NEWS_DOMAINS)
    after_str = (now_tw - timedelta(days=3)).strftime("%Y-%m-%d")
    q = f"({zh_sites}) (法說會 OR 法說) after:{after_str}"
    rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW"
    try:
        r = requests.get(rss_url, headers=HEADERS, timeout=8)
        if r.status_code == 200:
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:40]:
                raw_t = item.find("title")
                link_el = item.find("link")
                pub_el = item.find("pubDate")
                src_el = item.find("source")
                title = re.sub(r"\s*-\s*[^-]+$", "", raw_t.text if raw_t is not None else "").strip()
                link = (link_el.text if link_el is not None else "").strip()
                if not title or not link or "法說" not in title:
                    continue
                try:
                    dt = parsedate_to_datetime(pub_el.text)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    dt_tw = dt.astimezone(TZ_TW)
                    pts = int(dt_tw.timestamp())
                except Exception:
                    pts = end_ts
                    dt_tw = now_tw
                if pts < cutoff_30d_ts:
                    continue
                code, comp = _match_tw50(title)
                if code:
                    src_name = src_el.text.strip() if (src_el is not None and src_el.text) else "財經媒體"
                    fetched.append({
                        "uid": f"rss_{abs(hash(link)) % 10**10}", "pub_ts": pts,
                        "pub_str": dt_tw.strftime("%Y/%m/%d %H:%M"),
                        "code": code, "company": comp, "title": title, "url": link, "source": src_name,
                    })
    except Exception:
        pass

    added = 0
    for item in sorted(fetched, key=lambda x: x["pub_ts"], reverse=True):
        if not _is_dup_ir(item, existing):
            existing.append(item)
            added += 1

    # 嚴格依最新發布時間由上往下排，並寫回試算表
    existing.sort(key=lambda x: int(x["pub_ts"]), reverse=True)
    headers = SHEET_SCHEMAS["IR_Archive_30D"]
    table = [headers] + [[r.get(h, "") for h in headers] for r in existing[:200]]
    ws.clear()
    ws.update("A1", table)
    print(f"[Hourly] IR_Archive_30D 更新完成：新增 {added} 則，目前保留近 30 日共 {len(existing[:200])} 則")


# ───────────────────────── 7. 探索池（40/30/30 分散）＋ 5 日活躍 EMA 進化 ─────────────────────────
def _apply_active_day_ema_decay(sh, kw_rows: list[dict]) -> list[dict]:
    """僅在有滑動紀錄的活躍日執行 5 日 EMA 衰減，並淘汰權重 < 1.2 的動態詞"""
    today_str = datetime.now(TZ_TW).strftime("%Y-%m-%d")
    ws_tr = sh.worksheet("Tracked_Feed")
    ws_di = sh.worksheet("Discovery_Feed")
    swiped_dates = {
        r.get("swiped_at", "")[:10]
        for r in (ws_to_dicts(ws_tr) + ws_to_dicts(ws_di))
        if r.get("swiped_at")
    }

    updated = []
    for r in kw_rows:
        w = float(r.get("weight") or 5.0)
        last_d = r.get("last_decay_date", "")
        if r.get("type") == "dynamic" and r.get("active", "TRUE") == "TRUE":
            # 若上次衰減日之後有新的活躍滑動日，且今天還沒衰減過，則執行衰減
            has_new_activity = any(d > last_d for d in swiped_dates)
            if has_new_activity and last_d != today_str:
                w = round(w * EMA_DECAY, 2)
                r["last_decay_date"] = today_str
            r["weight"] = min(EMA_CAP, max(0.0, w))
            if r["weight"] < EMA_PRUNE_THRESHOLD:
                continue  # 跌破門檻自動淘汰
        else:
            r["weight"] = w
        updated.append(r)
    return updated


def _evolve_dynamic_keywords(sh, kw_rows: list[dict], gemini_key: str) -> list[dict]:
    """每週三、日晚間由 Gemini 從高手新片＋你的收藏中萃取 5 個最新潮流詞"""
    if not gemini_key:
        return kw_rows
    now_tw = datetime.now(TZ_TW)
    # 僅在週三 (2) 或週日 (6) 晚上 19:00 後執行，或透過環境變數 FORCE_EVOLVE=1 手動觸發
    if os.getenv("FORCE_EVOLVE") != "1" and not (now_tw.weekday() in (2, 6) and now_tw.hour >= 19):
        return kw_rows

    ws_tr = sh.worksheet("Tracked_Feed")
    ws_di = sh.worksheet("Discovery_Feed")
    cutoff_3d = int((now_tw - timedelta(days=3)).timestamp())
    cutoff_7d = int((now_tw - timedelta(days=7)).timestamp())

    tr_titles = [
        f"{r['title']} ({r.get('preview_text','')[:60]})"
        for r in ws_to_dicts(ws_tr)
        if int(float(r.get("published_ts") or 0)) >= cutoff_3d
    ][:20]
    fav_titles = [
        r["title"]
        for r in ws_to_dicts(ws_di)
        if r.get("status") == "bookmarked" and int(float(r.get("published_ts") or 0)) >= cutoff_7d
    ][:15]

    if not tr_titles and not fav_titles:
        return kw_rows

    client = genai.Client(api_key=gemini_key)
    prompt = f"""你是台股與總經交易員的情報雷達。以下是近期頂尖財經頻道與用戶剛收藏的影片標題：
【追蹤高手近 3 日標題】
{chr(10).join(tr_titles)}
【用戶近 7 日收藏標題】
{chr(10).join(fav_titles)}

請從中萃取 5 個「最新浮現、具體且適合拿去 YouTube 搜尋深度分析片」的繁體中文關鍵字組（每組 2～3 個詞用空白隔開，例如『台幣貶值 資金外流』、『美債殖利率 壽險』）。
避開過於籠統的詞（如『台股分析』）與存股新手詞。
嚴格回傳 JSON 陣列：["關鍵字1", "關鍵字2", "關鍵字3", "關鍵字4", "關鍵字5"]"""

    try:
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        raw = re.sub(r"^```json\s*|\s*```$", "", (resp.text or "").strip(), flags=re.S).strip()
        new_kws = json.loads(raw)
        existing_map = {r["keyword"]: r for r in kw_rows}
        today_str = now_tw.strftime("%Y-%m-%d")

        for kw in new_kws[:5]:
            kw = str(kw).strip()
            if not kw:
                continue
            if kw in existing_map:
                # 高手再次高頻提及 -> 加權 +3
                cur_w = float(existing_map[kw].get("weight") or 5.0)
                existing_map[kw]["weight"] = round(min(EMA_CAP, cur_w + 3.0), 2)
            else:
                kw_rows.append({
                    "keyword": kw, "type": "dynamic", "axis": "動態趨勢",
                    "weight": 5.0, "likes": 0, "passes": 0,
                    "last_decay_date": today_str, "active": "TRUE"
                })

        # 動態詞池上限控制：超過 15 個直接砍最低分
        evergreen = [r for r in kw_rows if r.get("type") == "evergreen"]
        dynamic = sorted(
            [r for r in kw_rows if r.get("type") == "dynamic"],
            key=lambda x: float(x.get("weight") or 0),
            reverse=True,
        )[:MAX_DYNAMIC_KEYWORDS]
        print(f"[Discovery] 關鍵字進化完成，現有動態詞 {len(dynamic)} 個")
        return evergreen + dynamic
    except Exception as e:
        print(f"[Warn] Keyword evolution failed: {e}")
        return kw_rows


def run_discovery(sh):
    yt_key = os.getenv("YOUTUBE_API_KEY", "")
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if not yt_key:
        print("[Error] 缺少 YOUTUBE_API_KEY，無法執行探索池搜尋")
        return

    ws_kw = sh.worksheet("Keyword_Brain")
    ws_bl = sh.worksheet("Channel_Blacklist")
    ws_tr = sh.worksheet("Tracked_Feed")
    ws_di = sh.worksheet("Discovery_Feed")

    # 1. 先執行活躍日 EMA 衰減與週期性新詞萃取
    kw_rows = ws_to_dicts(ws_kw)
    kw_rows = _apply_active_day_ema_decay(sh, kw_rows)
    kw_rows = _evolve_dynamic_keywords(sh, kw_rows, gemini_key)

    # 寫回更新後的 Keyword_Brain
    kw_headers = SHEET_SCHEMAS["Keyword_Brain"]
    ws_kw.clear()
    ws_kw.update("A1", [kw_headers] + [[r.get(h, "") for h in kw_headers] for r in kw_rows])

    # 2. 40 / 30 / 30 分散抽樣（共 10 個查詢詞，單次僅耗 ~1000 units）
    evergreen = [r for r in kw_rows if r.get("type") == "evergreen" and r.get("active", "TRUE") == "TRUE"]
    dynamic = sorted(
        [r for r in kw_rows if r.get("type") == "dynamic" and r.get("active", "TRUE") == "TRUE"],
        key=lambda x: float(x.get("weight") or 0),
        reverse=True,
    )

    picks = []
    # 40% (4個)：近 5 活躍日 EMA 高分詞
    top_dyn = dynamic[:4]
    picks.extend([(r["keyword"], f"EMA熱門詞 #{r['keyword'].split()[0]}") for r in top_dyn])

    # 30% (3個)：三大軸線常駐框架詞各抽 1 個
    for ax in ("總經資金", "盤勢籌碼", "策略心法"):
        pool = [r for r in evergreen if r.get("axis") == ax]
        if pool:
            chosen = random.choice(pool)
            picks.append((chosen["keyword"], f"核心框架 #{ax}"))

    # 30% (3個)：中後段/新鮮動態詞隨機探索（打破同溫層）
    rest_dyn = dynamic[4:]
    random.shuffle(rest_dyn)
    for r in rest_dyn[:3]:
        picks.append((r["keyword"], f"跨界探索 #{r['keyword'].split()[0]}"))

    # 3. 準備過濾清單：已追蹤頻道 + 黑名單頻道 + 已出現過的 video_id
    tracked_cids = {resolve_channel_id(c["id"]) for c in TRACKED_CHANNELS} - {None}
    blocked_cids = {
        r["channel_id"] for r in ws_to_dicts(ws_bl)
        if str(r.get("is_blocked", "")).upper() == "TRUE"
    }
    seen_vids = {r["video_id"] for r in ws_to_dicts(ws_tr)} | {r["video_id"] for r in ws_to_dicts(ws_di)}

    published_after = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw_hits = []

    for kw, src_tag in picks:
        try:
            resp = requests.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "part": "snippet",
                    "q": kw,
                    "type": "video",
                    "order": "relevance",
                    "relevanceLanguage": "zh-Hant",
                    "publishedAfter": published_after,
                    "videoDuration": "medium",  # 4~20分鐘為主，另於下方同時放寬詳情驗證
                    "maxResults": 8,
                    "key": yt_key,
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

    if not raw_hits:
        print("[Discovery] 本次無新探索候選片")
        return

    # 批次補齊片長、簡介、頻道訂閱數
    uniq_vids = list({h["video_id"]: h for h in raw_hits}.values())
    vid_details = yt_batch_video_details([h["video_id"] for h in uniq_vids], yt_key)
    sub_map = yt_batch_channel_subs([h["channel_id"] for h in uniq_vids], yt_key)

    # 防洗版硬上限：單詞最多 2 部、單頻道最多 1 部
    kw_cnt = {}
    ch_used = set()
    new_rows = []
    for h in uniq_vids:
        vid = h["video_id"]
        cid = h["channel_id"]
        det = vid_details.get(vid)
        if not det:
            continue
        dur_sec = det["duration_sec"]
        if dur_sec < MIN_DURATION_SEC:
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
        pub_tw = pub_dt.astimezone(TZ_TW).strftime("%m/%d %H:%M")

        ch_used.add(cid)
        kw_cnt[h["source_keyword"]] = kw_cnt.get(h["source_keyword"], 0) + 1
        sum_status = "too_long" if dur_sec > MAX_AI_DURATION_SEC else "none"

        new_rows.append([
            vid, cid, det["channel"], h["source_tag"], h["source_keyword"], det["title"],
            f"https://www.youtube.com/watch?v={vid}", det["thumbnail"],
            dur_sec, fmt_duration(dur_sec), pub_tw, int(pub_dt.timestamp()),
            "TRUE" if has_ch else "FALSE", preview, sum_status, "",
            "unread", ""
        ])

    if new_rows:
        ws_di.append_rows(new_rows)
        print(f"[Discovery] 新增 {len(new_rows)} 部探索影片至 Discovery_Feed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["hourly", "discovery"], required=True)
    args = parser.parse_args()
    spreadsheet = get_spreadsheet()
    if args.mode == "hourly":
        run_hourly(spreadsheet)
    else:
        run_discovery(spreadsheet)
