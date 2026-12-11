import sys

if "--worker" in sys.argv:
    def _run_background_worker():
        import base64, json, os, random, re, time, unicodedata, urllib.parse
        import xml.etree.ElementTree as ET
        from datetime import datetime, timedelta, timezone
        from email.utils import parsedate_to_datetime
        import feedparser, requests
        from google import genai
        from google.genai import types

        TZ_TW = timezone(timedelta(hours=8))
        HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        DATA_BRANCH, DB_PATH = "data", "tantan_db.json"
        MIN_DUR, MAX_AI_DUR, MIN_SUBS = 300, 3600, 3000
        EMA_DECAY, EMA_CAP, EMA_PRUNE, MAX_DYN_KW = 2.0 / 3.0, 20.0, 1.2, 15

        TRACKED_CHANNELS = [
            # ── 總經資金・華語 (12) ──
            {"name": "王伯達經濟觀點", "cat": "總經資金", "id": "UCPzy3l0-orGovZoN0fx5C_A"},
            {"name": "M觀點", "cat": "總經資金", "id": "UCT3uWFvKLVpRnEealmRwvrw"},
            {"name": "阮慕驊", "cat": "總經資金", "id": "UCZBRm-laN9nRac_Jlh1iLiw"},
            {"name": "游庭皓的財經皓角", "cat": "總經資金", "id": "https://www.youtube.com/@yutinghaofinance"},
            {"name": "MacroMicro財經M平方", "cat": "總經資金", "id": "UC6LU7FUBvbFCh_cQasrHZ_Q"},
            {"name": "財報狗", "cat": "總經資金", "id": "https://www.youtube.com/@statementdog_official"},
            {"name": "群益期全球觀點", "cat": "總經資金", "id": "UCgUp3ld-5v5X5pEByLHdRlg"},
            {"name": "國泰世華銀行", "cat": "總經資金", "id": "UCnJ41_Tdf65EaM8-lfWg8Hg"},
            {"name": "財訊", "cat": "總經資金", "id": "UCh2hilgoPIY-kiy1yFCc-xA"},
            {"name": "美投講美股", "cat": "總經資金", "id": "https://www.youtube.com/@MeiTouJun"},
            {"name": "天下雜誌 video", "cat": "總經資金", "id": "UCoS753iLrVE-1PZrsUak6Qg"},
            {"name": "又上財經學院", "cat": "總經資金", "id": "UC3GeULpLgXi1TNDAv0nyN5Q"},
            # ── 國際總經 (5) ──
            {"name": "Federal Reserve（美國聯準會）", "cat": "國際總經", "id": "UCAzhpt9DmG6PnHXjmJTvRGQ"},
            {"name": "Financial Times", "cat": "國際總經", "id": "https://www.youtube.com/@FinancialTimes"},
            {"name": "The Monetary Matters Network", "cat": "國際總經", "id": "UCeyqw1Ns_cnhSJh5XvXPWgw"},
            {"name": "Goldman Sachs", "cat": "國際總經", "id": "UCyz6-taovlaOkPsPtK4KNEg"},
            {"name": "Patrick Boyle", "cat": "國際總經", "id": "https://www.youtube.com/@PBoyle"},
            # ── 盤勢籌碼 (7) ──
            {"name": "老簡講股｜簡之隊", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E7%B0%A1%E4%B9%8B%E9%9A%8A2025"},
            {"name": "辣個分析師-黎志建", "cat": "盤勢籌碼", "id": "UCkf2mVeZAK7JUwR9JzeVlkQ"},
            {"name": "統一投顧", "cat": "盤勢籌碼", "id": "UCsaU-82xFFTd1dZk8P53pAw"},
            {"name": "宏爺講股", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@%E5%AE%8F%E7%88%BA%E8%AC%9B%E8%82%A1"},
            {"name": "非凡股市現場", "cat": "盤勢籌碼", "id": "https://www.youtube.com/@ustvstockonline"},
            {"name": "永豐金證券", "cat": "盤勢籌碼", "id": "UCqdf3aTRV9T2bIAoIvWYT0Q"},
            {"name": "元大投顧財金頻道-理財最錢線", "cat": "盤勢籌碼", "id": "UCS1bMmw249R7R0wDjAmE6CA"},
            # ── 策略心法 (7) ──
            {"name": "玩股網楚狂人", "cat": "策略心法", "id": "https://www.youtube.com/@MadchuYT"},
            {"name": "疾速飆風", "cat": "策略心法", "id": "https://www.youtube.com/@%E7%96%BE%E9%80%9F%E9%A3%86%E9%A2%A8"},
            {"name": "老王愛說笑", "cat": "策略心法", "id": "https://www.youtube.com/@oldwangstock"},
            {"name": "Gooaye 股癌", "cat": "策略心法", "id": "https://www.youtube.com/@Gooaye"},
            {"name": "權證小哥", "cat": "策略心法", "id": "https://www.youtube.com/@cng07151"},
            {"name": "選擇權搖錢樹（獨孤求敗）", "cat": "策略心法", "id": "https://www.youtube.com/@optree168"},
            {"name": "凱基證券樂活投資人", "cat": "策略心法", "id": "UCAb0OrzVjoc_3S97ng5lemg"},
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

        TW50 = {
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
        ZH_DOMAINS = ["cna.com.tw", "money.udn.com", "ctee.com.tw", "cnyes.com"]

        repo = os.environ["GITHUB_REPOSITORY"].strip()
        gh_hdrs = {
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN'].strip()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        yt_key = os.getenv("YOUTUBE_API_KEY", "").strip()
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

        def default_db():
            td = datetime.now(TZ_TW).strftime("%Y-%m-%d")
            return {
                "updated_at": datetime.now(TZ_TW).strftime("%Y-%m-%d %H:%M:%S"),
                "tracked_feed": [], "discovery_feed": [], "favorites": [], "blacklist": [], "ir_archive_30d": [],
                "keywords": [dict(k, likes=0, reads=0, passes=0, last_decay_date=td, active=True) for k in INITIAL_KEYWORDS],
            }

        def ensure_branch():
            r = requests.get(f"https://api.github.com/repos/{repo}/git/ref/heads/{DATA_BRANCH}", headers=gh_hdrs, timeout=15)
            if r.status_code == 200:
                return
            init_txt = json.dumps(default_db(), ensure_ascii=False, indent=2)
            b = requests.post(f"https://api.github.com/repos/{repo}/git/blobs", headers=gh_hdrs, json={"content": init_txt, "encoding": "utf-8"}, timeout=15)
            b.raise_for_status()
            t = requests.post(f"https://api.github.com/repos/{repo}/git/trees", headers=gh_hdrs, json={"tree": [{"path": DB_PATH, "mode": "100644", "type": "blob", "sha": b.json()["sha"]}]}, timeout=15)
            t.raise_for_status()
            c = requests.post(f"https://api.github.com/repos/{repo}/git/commits", headers=gh_hdrs, json={"message": "Init tantan_db.json", "tree": t.json()["sha"], "parents": []}, timeout=15)
            c.raise_for_status()
            cr = requests.post(f"https://api.github.com/repos/{repo}/git/refs", headers=gh_hdrs, json={"ref": f"refs/heads/{DATA_BRANCH}", "sha": c.json()["sha"]}, timeout=15)
            if cr.status_code not in (200, 201, 422):
                cr.raise_for_status()
            print(f"[DB] 已自動建立孤兒分支 `{DATA_BRANCH}` 與 `{DB_PATH}`")

        def load_db():
            ensure_branch()
            hdrs_nc = dict(gh_hdrs, **{"Cache-Control": "no-cache"})
            r = requests.get(f"https://api.github.com/repos/{repo}/contents/{DB_PATH}", headers=hdrs_nc, params={"ref": DATA_BRANCH}, timeout=15)
            if r.status_code == 404:
                return default_db(), None
            r.raise_for_status()
            p = r.json()
            b64_content = p.get("content", "")
            if not b64_content and p.get("sha"):
                rb = requests.get(f"https://api.github.com/repos/{repo}/git/blobs/{p['sha']}", headers=hdrs_nc, timeout=15)
                rb.raise_for_status()
                b64_content = rb.json().get("content", "")
            db = json.loads(base64.b64decode(b64_content).decode("utf-8"))
            base = default_db()
            for k, v in base.items():
                db.setdefault(k, v)
            if not db.get("keywords"):
                db["keywords"] = base["keywords"]
            return db, p["sha"]

        def mutate_db(fn, msg):
            url = f"https://api.github.com/repos/{repo}/contents/{DB_PATH}"
            for attempt in range(4):
                db, sha = load_db()
                fn(db)
                db["updated_at"] = datetime.now(TZ_TW).strftime("%Y-%m-%d %H:%M:%S")
                c30 = int((datetime.now(TZ_TW) - timedelta(days=30)).timestamp())
                db["tracked_feed"] = [v for v in db["tracked_feed"] if not (v.get("status") == "passed" and int(v.get("published_ts") or 0) < c30)]
                db["discovery_feed"] = [v for v in db["discovery_feed"] if not (v.get("status") == "passed" and int(v.get("published_ts") or 0) < c30)]
                body = {"message": msg, "content": base64.b64encode(json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"), "branch": DATA_BRANCH}
                if sha:
                    body["sha"] = sha
                resp = requests.put(url, headers=gh_hdrs, json=body, timeout=20)
                if resp.status_code in (200, 201):
                    return db
                if resp.status_code in (409, 422):
                    print(f"[DB] 併發衝突重試第 {attempt + 1} 次...")
                    time.sleep(1.2)
                    continue
                resp.raise_for_status()
            raise RuntimeError("寫入 tantan_db.json 連續衝突失敗")

        def resolve_cid(ident):
            if ident.startswith("UC") and len(ident) == 24:
                return ident
            # 1) 優先使用官方 YouTube Data API forHandle（不被海外機房同意頁擋掉）
            m_h = re.search(r"/@([^/?#]+)", str(ident or ""))
            if m_h and yt_key:
                handle_str = urllib.parse.unquote(m_h.group(1)).strip()
                try:
                    r_api = requests.get(
                        "https://www.googleapis.com/youtube/v3/channels",
                        params={"part": "id", "forHandle": handle_str, "key": yt_key},
                        timeout=10,
                    ).json()
                    items = r_api.get("items") or []
                    if items and items[0].get("id", "").startswith("UC"):
                        return items[0]["id"]
                except Exception as e:
                    print(f"[Warn] resolve_cid API failed for @{handle_str}: {e}")
            # 2) 備援：HTML 抓取（附帶 CONSENT Cookie 繞過同意頁）
            try:
                resp_h = requests.get(ident, headers=HEADERS, cookies={"CONSENT": "YES+cb"}, timeout=10)
                m = re.search(r'"channelId":"(UC[a-zA-Z0-9_-]{22})"', resp_h.text)
                if m:
                    return m.group(1)
            except Exception as e:
                print(f"[Warn] resolve_cid HTML failed for {ident}: {e}")
            return None

        def parse_dur(iso):
            m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso or "")
            return (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0

        def fmt_dur(sec):
            if not sec or sec <= 0:
                return "未知"
            m, s = divmod(sec, 60)
            h, m = divmod(m, 60)
            return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

        def extract_preview(desc):
            if not desc:
                return False, "（影片未提供簡介與章節）"
            lines = [ln.strip() for ln in desc.splitlines() if ln.strip()]
            pat = re.compile(r"^(?:(\d{1,2}:)?\d{1,2}:\d{2})\s*[-–—|｜]?\s*(.+)$")
            chs = [ln for ln in lines if pat.match(ln)]
            if len(chs) >= 3:
                return True, "\n".join(chs[:18])
            noise = ("http://", "https://", "訂閱", "按讚", "開啟小鈴鐺", "合作邀約", "免責聲明", "本頻道", "line", "ig", "fb", "臉書", "社群", "加入會員", "課程")
            clean = [ln for ln in lines if len(ln) >= 6 and not any(k in ln.lower() for k in noise)]
            txt = re.sub(r"https?://\S+", "", " ".join(clean) if clean else desc.replace("\n", " ")).strip()
            return False, (txt[:180] + "…") if len(txt) > 180 else txt

        def yt_details(vids):
            if not vids or not yt_key:
                return {}
            out = {}
            uniq_vids = list(dict.fromkeys(vids))
            for i in range(0, len(uniq_vids), 50):
                try:
                    r = requests.get(
                        "https://www.googleapis.com/youtube/v3/videos",
                        params={
                            "part": "snippet,contentDetails,status,liveStreamingDetails",
                            "id": ",".join(uniq_vids[i:i + 50]),
                            "key": yt_key,
                        },
                        timeout=12,
                    ).json()
                    for it in r.get("items", []):
                        vid = it["id"]
                        sn = it.get("snippet", {})
                        cd = it.get("contentDetails", {})
                        st_obj = it.get("status", {})
                        lsd = it.get("liveStreamingDetails", {})
                        th = sn.get("thumbnails", {})
                        live_bc = str(sn.get("liveBroadcastContent", "none") or "none").lower()
                        # 只要有排程時間或實際開播時間、卻還沒結束，代表仍在預告／直播中
                        has_live_active = bool(
                            (lsd.get("scheduledStartTime") or lsd.get("actualStartTime"))
                            and not lsd.get("actualEndTime")
                        )
                        out[vid] = {
                            "channel_id": sn.get("channelId", ""),
                            "channel": sn.get("channelTitle", ""),
                            "title": sn.get("title", ""),
                            "description": sn.get("description", ""),
                            "thumbnail": th.get("maxres", {}).get("url") or th.get("high", {}).get("url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                            "duration_sec": parse_dur(cd.get("duration", "")),
                            "published_at": sn.get("publishedAt", ""),
                            "live_broadcast": live_bc,
                            "has_live_active": has_live_active,
                            "privacy_status": str(st_obj.get("privacyStatus", "public") or "public").lower(),
                            "upload_status": str(st_obj.get("uploadStatus", "processed") or "processed").lower(),
                        }
                except Exception as e:
                    print(f"[Warn] yt_details failed: {e}")
            return out

        def is_video_ready_for_feed(det):
            """嚴格過濾未開播直播預告、直播中、會員／私人／非公開、尚未轉檔完成、片長未知或過短影片。"""
            if not det:
                return False, "missing_or_private"
            if det.get("live_broadcast") in ("upcoming", "live") or det.get("has_live_active"):
                return False, "upcoming_or_live"
            if det.get("privacy_status") not in ("public", ""):
                return False, "not_public"
            if det.get("upload_status") not in ("processed", ""):
                return False, "not_processed"
            dur = int(det.get("duration_sec") or 0)
            if dur <= 0:
                return False, "unknown_duration"
            if dur < MIN_DUR:
                return False, "too_short"
            return True, "ok"

        def yt_subs(cids):
            if not cids or not yt_key:
                return {}
            out, uniq = {}, list(set(cids))
            for i in range(0, len(uniq), 50):
                try:
                    r = requests.get(
                        "https://www.googleapis.com/youtube/v3/channels",
                        params={"part": "statistics", "id": ",".join(uniq[i:i + 50]), "key": yt_key},
                        timeout=12,
                    ).json()
                    for it in r.get("items", []):
                        out[it["id"]] = int(it.get("statistics", {}).get("subscriberCount", 0) or 0)
                except Exception as e:
                    print(f"[Warn] yt_subs failed: {e}")
            return out

        def _safe_parse_ai_json(raw_txt):
            if not raw_txt:
                return None, "空白回應"
            s = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(raw_txt).strip(), flags=re.S | re.I).strip()
            a, b = s.find("{"), s.rfind("}")
            if a != -1 and b != -1 and b > a:
                s = s[a:b + 1]
            # 嘗試直接解析
            for cand in (s, re.sub(r",\s*([}\]])", r"\1", s)):
                try:
                    obj = json.loads(cand, strict=False)
                    if isinstance(obj, dict):
                        return obj, ""
                except Exception:
                    pass
            # 自動修復常見漏逗號（例如行尾 " 或 ] 或 } 換行後直接接 " 或 {）
            repaired = re.sub(r",\s*([}\]])", r"\1", s)
            repaired = re.sub(r'("\s*)\n(\s*")', r'\1,\n\2', repaired)
            repaired = re.sub(r'(\]\s*)\n(\s*")', r'\1,\n\2', repaired)
            repaired = re.sub(r'(\}\s*)\n(\s*")', r'\1,\n\2', repaired)
            try:
                obj = json.loads(repaired, strict=False)
                if isinstance(obj, dict):
                    return obj, ""
            except Exception as e:
                return None, str(e)
            return None, "非 JSON 物件"

        def _ai_response_schema():
            return types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "one_liner": types.Schema(type=types.Type.STRING),
                    "market_stance": types.Schema(type=types.Type.STRING),
                    "core_arguments": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
                    "key_data_points": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
                    "trading_details": types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "targets_and_sectors": types.Schema(type=types.Type.STRING),
                            "strategy_and_mindset": types.Schema(type=types.Type.STRING),
                            "risks_and_counterpoints": types.Schema(type=types.Type.STRING),
                        },
                        required=["targets_and_sectors", "strategy_and_mindset", "risks_and_counterpoints"],
                    ),
                    "actionable_checklist": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
                },
                required=["one_liner", "market_stance", "core_arguments", "key_data_points", "trading_details", "actionable_checklist"],
            )

        def gemini_analyze(url, title, hint):
            if not gemini_key:
                return None
            client = genai.Client(api_key=gemini_key)
            prompt = f"""請以「資深台股、美股與總經實戰量化交易員」的視角，對這部 YouTube 影片《{title}》做**深度研究報告等級**的完整解析。
參考章節／大綱線索（供核對結構用）：
{hint[:1500]}

【撰寫標準】
- 嚴禁空泛概括或只看標題臆測，必須忠實還原影片內講者的邏輯推演、舉例與實證數據。
- 每個論述點請寫足 90～150 字，清楚交代「背景現象 → 因果傳導機制 → 對盤勢或資金面的實質影響」。
- 所有提及的數字、價位、日期、指標水位（如殖利率、匯率、均線、EPS、本益比、外資期貨空單、融資維持率等）務必精準保留。
- 內文引號一律使用中文全形「」或『』，避免使用半形雙引號。

請嚴格輸出 JSON（不要額外廢話）：
{{
  "one_liner": "一句話直指這支影片最核心的市場結論與交易價值（80字內，精準有力）",
  "market_stance": "講者整體多空立場與時間維度判讀（例如：短線震盪偏保守／中長線多頭未破，並簡述核心依據，60字內）",
  "core_arguments": [
    "【論述主題 1】完整展開因果鏈、底層結構變化與講者推論過程，保留所有具體數據與時間點（90～150字）",
    "【論述主題 2】...",
    "【論述主題 3】...",
    "【論述主題 4】...",
    "【論述主題 5】..."
  ],
  "key_data_points": [
    "關鍵數據／價位／事件 1（例如：關鍵水位、財報數字、政策時間點或籌碼門檻）",
    "關鍵數據／價位／事件 2",
    "關鍵數據／價位／事件 3",
    "關鍵數據／價位／事件 4"
  ],
  "trading_details": {{
    "targets_and_sectors": "詳盡盤點影片提及的台美股個股、ETF（如正2/大盤型/債券型）、指數與上下游產業供應鏈，說明講者對各族群看多或看空的具體邏輯、受惠與受害對比（若全片無個股請明確註明，120～220字）",
    "strategy_and_mindset": "具體拆解可落地的操作策略：進出場觸發條件、關鍵支撐／壓力區間、資金控管與槓桿加減碼節奏，以及講者強調的紀律與交易心法（120～220字）",
    "risks_and_counterpoints": "深度拆解講者警示的潛在風險、反面劇本（若關鍵數據或走勢不如預期會如何演變）、論點失效的警戒訊號，以及投資人最容易忽略的盲點（120～220字）"
  }},
  "actionable_checklist": [
    "本週／盤中可直接追蹤驗證的觀察項目 1（含觀察指標與判斷方向）",
    "本週／盤中可直接追蹤驗證的觀察項目 2",
    "本週／盤中可直接追蹤驗證的觀察項目 3"
  ]
}}"""
            schema = _ai_response_schema()
            candidates = [GEMINI_MODEL]
            for m_cand in ("gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"):
                if m_cand not in candidates:
                    candidates.append(m_cand)
            dead_models = set()
            for attempt_round in range(3):
                shortest_wait = None
                for m_name in candidates:
                    if m_name in dead_models:
                        continue
                    try:
                        resp = client.models.generate_content(
                            model=m_name,
                            contents=types.Content(parts=[types.Part(file_data=types.FileData(file_uri=url)), types.Part(text=prompt)]),
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=schema,
                                temperature=0.2,
                                max_output_tokens=4096,
                            ),
                        )
                        parsed, perr = _safe_parse_ai_json(resp.text)
                        if parsed and ("one_liner" in parsed and "core_arguments" in parsed):
                            return parsed
                        if resp.text:
                            fix_resp = client.models.generate_content(
                                model=m_name,
                                contents="請將以下不完整的 JSON 修正為完全合法且結構不變的 JSON（內文引號改用「」）：\n\n" + resp.text,
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    response_schema=schema,
                                    temperature=0.0,
                                    max_output_tokens=4096,
                                ),
                            )
                            parsed2, _ = _safe_parse_ai_json(fix_resp.text)
                            if parsed2 and ("one_liner" in parsed2 and "core_arguments" in parsed2):
                                return parsed2
                        print(f"[Warn] Gemini JSON parse failed {url} ({m_name}): {perr}")
                        continue
                    except Exception as e:
                        es = str(e)
                        low_es = es.lower()
                        if "404" in es or "NOT_FOUND" in es:
                            dead_models.add(m_name)
                            print(f"[Warn] Model {m_name} not found, trying fallback...")
                            continue
                        if "ACCESS_TOKEN_TYPE_UNSUPPORTED" in es or ("401" in es and "API_KEY_INVALID" not in es):
                            dead_models.add(m_name)
                            print(f"[Warn] Model {m_name} auth/access unsupported ({es[:140]}), trying next model...")
                            continue
                        if "429" in es or "RESOURCE_EXHAUSTED" in es or "Quota exceeded" in es:
                            m_d = re.search(r"retry(?:Delay['\"]?:\s*['\"]?| in )([0-9]+(?:\.[0-9]+)?)s", es, re.I)
                            w_sec = min(65.0, max(10.0, float(m_d.group(1)) + 1.5)) if m_d else 25.0
                            if shortest_wait is None or w_sec < shortest_wait:
                                shortest_wait = w_sec
                            print(f"[Warn] Model {m_name} 429 rate-limited, trying next model (retry in {w_sec:.0f}s)...")
                            continue
                        if ("403" not in es and "400" not in es and "401" not in es) and (any(k in es for k in ("503", "UNAVAILABLE", "500", "502", "504", "DEADLINE_EXCEEDED", "INTERNAL")) or any(k in low_es for k in ("high demand", "overloaded", "timed out", "timeout", "connection reset", "temporarily unavailable"))):
                            w_sec = 10.0 * (attempt_round + 1)
                            if shortest_wait is None or w_sec < shortest_wait:
                                shortest_wait = w_sec
                            print(f"[Warn] Model {m_name} temporary overload/503, switching to fallback...")
                            continue
                        print(f"[Warn] Gemini failed {url} ({m_name}): {e}")
                        return None
                if shortest_wait is not None and attempt_round < 2:
                    print(f"[Info] All models busy/cooling down (round {attempt_round + 1}), sleeping {shortest_wait:.1f}s before retry...")
                    time.sleep(shortest_wait)
                else:
                    break
            return None

        def match_tw50(title):
            for code, aliases in TW50.items():
                if code in title or any(a in title for a in aliases):
                    return code, aliases[0]
            return None, None

        def is_dup_ir(ni, ex_list):
            s1 = re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", unicodedata.normalize("NFKC", ni["title"]).lower())
            ns = {s1[i:i + 2] for i in range(max(0, len(s1) - 1))}
            for ex in ex_list:
                if ex["url"] == ni["url"] or ex["title"] == ni["title"]:
                    return True
                if ex["code"] == ni["code"] and abs(int(ex["pub_ts"]) - int(ni["pub_ts"])) <= 3 * 86400:
                    s2 = re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", unicodedata.normalize("NFKC", ex["title"]).lower())
                    es = {s2[i:i + 2] for i in range(max(0, len(s2) - 1))}
                    if ns and es and len(ns & es) / min(len(ns), len(es)) >= 0.45:
                        return True
            return False

        def fetch_ir():
            now_tw = datetime.now(TZ_TW)
            s3 = int((now_tw - timedelta(days=3)).timestamp())
            end_ts = int(now_tw.timestamp())
            c30 = int((now_tw - timedelta(days=30)).timestamp())
            out = []
            for cat in ("tw_stock", "headline"):
                try:
                    r = requests.get(
                        f"https://api.cnyes.com/media/api/v1/newslist/category/{cat}",
                        params={"startAt": s3, "endAt": end_ts, "limit": 50},
                        headers=HEADERS, timeout=8,
                    )
                    if r.status_code == 200:
                        for it in r.json().get("items", {}).get("data", []):
                            t, nid, pts = str(it.get("title", "")).strip(), it.get("newsId"), int(it.get("publishAt") or 0)
                            if not nid or "法說" not in t or pts < s3:
                                continue
                            code, comp = match_tw50(t)
                            if code:
                                out.append({
                                    "uid": f"cnyes_{nid}", "pub_ts": pts,
                                    "pub_str": datetime.fromtimestamp(pts, TZ_TW).strftime("%Y/%m/%d %H:%M"),
                                    "code": code, "company": comp, "title": t,
                                    "url": f"https://news.cnyes.com/news/id/{nid}", "source": "鉅亨網",
                                })
                except Exception:
                    pass
            q = f"({' OR '.join(f'site:{d}' for d in ZH_DOMAINS)}) (法說會 OR 法說) after:{(now_tw - timedelta(days=3)).strftime('%Y-%m-%d')}"
            try:
                r = requests.get(f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW", headers=HEADERS, timeout=8)
                if r.status_code == 200:
                    for item in ET.fromstring(r.content).findall(".//item")[:40]:
                        t = re.sub(r"\s*-\s*[^-]+$", "", item.findtext("title", "")).strip()
                        link = item.findtext("link", "").strip()
                        if not t or not link or "法說" not in t:
                            continue
                        try:
                            dt = parsedate_to_datetime(item.findtext("pubDate", ""))
                            dt_tw = (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(TZ_TW)
                            pts = int(dt_tw.timestamp())
                        except Exception:
                            pts, dt_tw = end_ts, now_tw
                        if pts < c30:
                            continue
                        code, comp = match_tw50(t)
                        if code:
                            out.append({
                                "uid": f"rss_{abs(hash(link)) % 10**10}", "pub_ts": pts,
                                "pub_str": dt_tw.strftime("%Y/%m/%d %H:%M"),
                                "code": code, "company": comp, "title": t, "url": link,
                                "source": item.findtext("source", "財經媒體").strip() or "財經媒體",
                            })
            except Exception:
                pass
            return out

        # ── Step A: 每小時任務（自動清理舊未開播片 + 追蹤清單 + 收藏補解析 + 30日法說會累積） ──
        db_snap, _ = load_db()

        # A-0: 檢查資料庫裡既有「片長未知 (duration_sec <= 0)」的影片（例如先前誤收的直播預告）
        #      若仍未開播／不可讀取 → 自動移除（等直播結束轉檔完再自然進池）；若已轉檔完成 → 自動補齊片長與大綱！
        fav_vids_set = {x.get("video_id") for x in db_snap.get("favorites", []) if x.get("video_id")}
        unknown_dur_vids = []
        for lst in (db_snap["tracked_feed"], db_snap["discovery_feed"]):
            for x in lst:
                vid_x = x.get("video_id")
                if vid_x and int(x.get("duration_sec") or 0) <= 0 and not x.get("ai_analysis"):
                    unknown_dur_vids.append(vid_x)
        healed_meta, drop_unready_vids = {}, set()
        if unknown_dur_vids and yt_key:
            chk_map = yt_details(unknown_dur_vids)
            for vid_x in set(unknown_dur_vids):
                det_x = chk_map.get(vid_x)
                ok_x, reason_x = is_video_ready_for_feed(det_x)
                if ok_x:
                    dur_x = int(det_x["duration_sec"])
                    has_ch_x, prev_x = extract_preview(det_x.get("description", ""))
                    healed_meta[vid_x] = {
                        "duration_sec": dur_x,
                        "duration_str": fmt_dur(dur_x),
                        "thumbnail": det_x.get("thumbnail") or f"https://i.ytimg.com/vi/{vid_x}/hqdefault.jpg",
                        "has_chapters": has_ch_x,
                        "preview_text": prev_x,
                        "summary_status": "too_long" if dur_x > MAX_AI_DUR else "pending",
                    }
                elif vid_x not in fav_vids_set:
                    drop_unready_vids.add(vid_x)
            if healed_meta or drop_unready_vids:
                print(f"[Clean] 既有無片長影片健檢：已轉檔復原 {len(healed_meta)} 部、移除未開播／不可讀 {len(drop_unready_vids)} 部")

        ex_vids = {v["video_id"] for v in db_snap["tracked_feed"] if v.get("video_id") not in drop_unready_vids}
        cutoff, cands = datetime.now(timezone.utc) - timedelta(hours=72), []
        resolved_tracked_cids = set()
        for ch in TRACKED_CHANNELS:
            cid = resolve_cid(ch["id"])
            if not cid:
                print(f"[Warn] 追蹤頻道無法解析 Channel ID：{ch['name']} ({ch['id']})")
                continue
            resolved_tracked_cids.add(cid)
            for e in feedparser.parse(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}").entries:
                if "/shorts/" in getattr(e, "link", ""):
                    continue
                vid, pp = getattr(e, "yt_videoid", ""), getattr(e, "published_parsed", None)
                if not vid or vid in ex_vids or not pp:
                    continue
                pub_utc = datetime(*pp[:6], tzinfo=timezone.utc)
                if pub_utc < cutoff:
                    continue
                cands.append({
                    "video_id": vid, "channel_id": cid, "channel": ch["name"], "category": ch["cat"],
                    "title": e.title, "url": f"https://www.youtube.com/watch?v={vid}",
                    "pub_utc": pub_utc, "rss_summary": getattr(e, "summary", ""),
                })
            time.sleep(0.2)

        new_tr = []
        skip_stats = {}
        MAX_NEW_AI_PER_RUN = 8
        ai_calls_used = 0
        if cands:
            cands.sort(key=lambda x: x["pub_utc"], reverse=True)
            dmap = yt_details([x["video_id"] for x in cands])
            for it in cands:
                det = dmap.get(it["video_id"])
                if yt_key:
                    ok_v, reason_v = is_video_ready_for_feed(det)
                    if not ok_v:
                        skip_stats[reason_v] = skip_stats.get(reason_v, 0) + 1
                        continue
                det = det or {}
                dur = int(det.get("duration_sec") or 0)
                if dur and dur < MIN_DUR:
                    skip_stats["too_short"] = skip_stats.get("too_short", 0) + 1
                    continue
                has_ch, prev = extract_preview(det.get("description") or it["rss_summary"])
                if dur and dur > MAX_AI_DUR:
                    st_code, ai_obj = "too_long", None
                elif ai_calls_used < MAX_NEW_AI_PER_RUN:
                    ai_obj = gemini_analyze(it["url"], it["title"], prev)
                    st_code = "ready" if ai_obj else "pending"
                    ai_calls_used += 1
                    time.sleep(2.5)
                else:
                    st_code, ai_obj = "pending", None
                new_tr.append({
                    "video_id": it["video_id"], "channel_id": it["channel_id"], "channel": it["channel"],
                    "category": it["category"], "title": it["title"], "url": it["url"],
                    "thumbnail": det.get("thumbnail") or f"https://i.ytimg.com/vi/{it['video_id']}/hqdefault.jpg",
                    "duration_sec": dur, "duration_str": fmt_dur(dur),
                    "published_tw": it["pub_utc"].astimezone(TZ_TW).strftime("%m/%d %H:%M"),
                    "published_ts": int(it["pub_utc"].timestamp()), "has_chapters": has_ch,
                    "preview_text": prev, "summary_status": st_code, "ai_analysis": ai_obj,
                    "status": "unread", "saved_fav": False, "swiped_at": "",
                })
        if skip_stats:
            print(f"[Filter] 追蹤池已攔截略過不可解析／未開播影片：{skip_stats}")

        retry_tr, fav_di = {}, {}
        retry_cands = []
        for x in db_snap["tracked_feed"]:
            vid_x = x.get("video_id")
            if not vid_x or vid_x in drop_unready_vids or x.get("status") == "passed":
                continue
            cur_x = dict(x, **healed_meta[vid_x]) if vid_x in healed_meta else x
            dur_x = int(cur_x.get("duration_sec") or 0)
            if cur_x.get("summary_status") == "pending" and MIN_DUR <= dur_x <= MAX_AI_DUR:
                retry_cands.append(cur_x)
        for v in retry_cands[:5]:
            res = gemini_analyze(v["url"], v["title"], v.get("preview_text", ""))
            if res:
                retry_tr[v["video_id"]] = res
            time.sleep(2.5)

        pending_fav_cands = []
        seen_pf = set()
        for src_list in (db_snap.get("favorites", []), db_snap["discovery_feed"]):
            for x in src_list:
                vid_x = x.get("video_id")
                if not vid_x or vid_x in seen_pf or vid_x in drop_unready_vids:
                    continue
                is_fav_pending = (src_list is db_snap.get("favorites", []) or x.get("status") == "bookmarked")
                cur_x = dict(x, **healed_meta[vid_x]) if vid_x in healed_meta else x
                if is_fav_pending and cur_x.get("summary_status") in ("pending", "none", None):
                    if int(cur_x.get("duration_sec") or 0) <= 0:
                        continue
                    seen_pf.add(vid_x)
                    pending_fav_cands.append(cur_x)
        for v in pending_fav_cands[:6]:
            if int(v.get("duration_sec") or 0) > MAX_AI_DUR:
                fav_di[v["video_id"]] = ("too_long", None)
            else:
                res = gemini_analyze(v["url"], v["title"], v.get("preview_text", ""))
                if res:
                    fav_di[v["video_id"]] = ("ready", res)
                time.sleep(2.5)

        recent_ir = fetch_ir()
        c30_ts = int((datetime.now(TZ_TW) - timedelta(days=30)).timestamp())

        def _merge_hourly(db):
            if drop_unready_vids:
                db["tracked_feed"] = [v for v in db["tracked_feed"] if v.get("video_id") not in drop_unready_vids]
                db["discovery_feed"] = [v for v in db["discovery_feed"] if v.get("video_id") not in drop_unready_vids]
            for fk in ("tracked_feed", "discovery_feed", "favorites"):
                for v in db.setdefault(fk, []):
                    vid_v = v.get("video_id")
                    if vid_v in healed_meta:
                        v.update(healed_meta[vid_v])
            ev = {v["video_id"] for v in db["tracked_feed"]}
            for x in new_tr:
                if x["video_id"] not in ev:
                    db["tracked_feed"].append(x)
                    ev.add(x["video_id"])
            for v in db["tracked_feed"]:
                if v["video_id"] in retry_tr:
                    v["summary_status"], v["ai_analysis"] = "ready", retry_tr[v["video_id"]]
                elif v["video_id"] in fav_di:
                    v["summary_status"], obj = fav_di[v["video_id"]]
                    if obj:
                        v["ai_analysis"] = obj
            for v in db["discovery_feed"]:
                if v["video_id"] in fav_di:
                    v["summary_status"], obj = fav_di[v["video_id"]]
                    if obj:
                        v["ai_analysis"] = obj
            for v in db.setdefault("favorites", []):
                if v["video_id"] in retry_tr:
                    v["summary_status"], v["ai_analysis"] = "ready", retry_tr[v["video_id"]]
                elif v["video_id"] in fav_di:
                    v["summary_status"], obj = fav_di[v["video_id"]]
                    if obj:
                        v["ai_analysis"] = obj
            kept = [r for r in db["ir_archive_30d"] if int(r.get("pub_ts") or 0) >= c30_ts]
            for it in sorted(recent_ir, key=lambda x: x["pub_ts"], reverse=True):
                if not is_dup_ir(it, kept):
                    kept.append(it)
            kept.sort(key=lambda x: int(x["pub_ts"]), reverse=True)
            db["ir_archive_30d"] = kept[:200]

        db_after = mutate_db(_merge_hourly, f"Hourly sync: +{len(new_tr)} tracked, -{len(drop_unready_vids)} unready, +{len(fav_di)} favs")
        print(f"[Hourly] 完成：成功解析頻道 {len(resolved_tracked_cids)}/{len(TRACKED_CHANNELS)}、新增追蹤 {len(new_tr)} 部、清理未開播 {len(drop_unready_vids)} 部、收藏解析 {len(fav_di)} 部、法說會檢查 {len(recent_ir)} 則")

        # ── Step B: AI 探索池（40/30/30 防同溫層）＋ 5 日活躍 EMA 詞庫進化 ──
        now_tw = datetime.now(TZ_TW)
        now_epoch = int(time.time())
        last_disc_ts = int(db_after.get("last_discovery_ts") or 0)
        hours_since_disc = (now_epoch - last_disc_ts) / 3600.0 if last_disc_ts else 999.0
        should_run_disc = (
            os.getenv("FORCE_DISCOVERY") == "1"
            or (now_tw.hour in (7, 13, 20) and hours_since_disc >= 2.0)
            or hours_since_disc >= 6.0
        )
        if not yt_key or not should_run_disc:
            return

        new_evolved = []
        if gemini_key and (os.getenv("FORCE_EVOLVE") == "1" or (now_tw.weekday() in (2, 6) and now_tw.hour >= 19)):
            c3d = int((now_tw - timedelta(days=3)).timestamp())
            c7d = int((now_tw - timedelta(days=7)).timestamp())
            tr_t = [f"[追蹤精選] {v['title']} ({v.get('preview_text', '')[:50]})" for v in db_after["tracked_feed"] if v.get("status") != "passed" and int(v.get("published_ts") or 0) >= c3d][:18]
            bm_t = [f"[探索收藏] {v['title']}" for v in db_after["discovery_feed"] if v.get("status") == "bookmarked" and int(v.get("published_ts") or 0) >= c7d][:12]
            lk_t = [f"[探索已讀] {v['title']}" for v in db_after["discovery_feed"] if v.get("status") == "liked" and int(v.get("published_ts") or 0) >= c7d][:12]
            top_ema = [r["keyword"] for r in sorted(db_after.get("keywords", []), key=lambda x: float(x.get("weight") or 0), reverse=True) if float(r.get("weight") or 0) >= 6.0][:8]
            if tr_t or bm_t or lk_t:
                try:
                    ema_hint = f"\n目前高權重偏好詞（請延伸互補新題材、避免完全重複）：{', '.join(top_ema)}\n" if top_ema else "\n"
                    r_kw = genai.Client(api_key=gemini_key).models.generate_content(
                        model=GEMINI_MODEL,
                        contents=(
                            "你是台股與總經交易員的大數據情報雷達。以下包含使用者近期『收藏』與『看完重點滑下一張』的優質影片標題（皆為正向偏好訊號）。"
                            "請從中萃取 5 個『最新浮現、具體且適合拿去 YouTube 搜尋深度分析片』的繁體中文關鍵字組"
                            "（每組 2~3 詞以空白隔開，避開存股新手詞與籠統字眼），嚴格回傳 JSON 陣列："
                            + ema_hint
                            + "\n".join(tr_t + bm_t + lk_t)
                        ),
                        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
                    )
                    raw_kw = re.sub(r"^```json\s*|\s*```$", "", (r_kw.text or "").strip(), flags=re.S).strip()
                    new_evolved = [str(x).strip() for x in json.loads(raw_kw)[:5] if str(x).strip()]
                except Exception as e:
                    print(f"[Warn] Keyword evolution failed: {e}")

        today_str = now_tw.strftime("%Y-%m-%d")
        swiped_days = {v.get("swiped_at", "")[:10] for v in (db_after["tracked_feed"] + db_after["discovery_feed"]) if v.get("swiped_at")}

        def calc_kws(kw_list):
            out = []
            for r in kw_list:
                row = dict(r)
                w, ld = float(row.get("weight") or 5.0), row.get("last_decay_date", "")
                if row.get("type") == "dynamic" and bool(row.get("active", True)):
                    if any(d > ld for d in swiped_days) and ld != today_str:
                        w, row["last_decay_date"] = round(w * EMA_DECAY, 2), today_str
                    row["weight"] = min(EMA_CAP, max(0.0, w))
                    if row["weight"] < EMA_PRUNE:
                        continue
                else:
                    row["weight"] = w
                out.append(row)
            by_k = {r["keyword"]: r for r in out}
            for nk in new_evolved:
                if nk in by_k:
                    by_k[nk]["weight"] = round(min(EMA_CAP, float(by_k[nk]["weight"]) + 3.0), 2)
                else:
                    it = {"keyword": nk, "type": "dynamic", "axis": "動態趨勢", "weight": 5.0, "likes": 0, "reads": 0, "passes": 0, "last_decay_date": today_str, "active": True}
                    out.append(it)
                    by_k[nk] = it
            ev = [r for r in out if r.get("type") == "evergreen"]
            dy = sorted([r for r in out if r.get("type") == "dynamic"], key=lambda x: float(x["weight"]), reverse=True)[:MAX_DYN_KW]
            return ev + dy

        akws = calc_kws(db_after["keywords"])
        ev_k = [r for r in akws if r.get("type") == "evergreen" and bool(r.get("active", True))]
        dy_k = sorted([r for r in akws if r.get("type") == "dynamic" and bool(r.get("active", True))], key=lambda x: float(x["weight"]), reverse=True)
        picks = [(r["keyword"], f"EMA熱門詞 #{r['keyword'].split()[0]}") for r in dy_k[:4]]
        for ax in ("總經資金", "盤勢籌碼", "策略心法"):
            pl = [r for r in ev_k if r.get("axis") == ax]
            if pl:
                picks.append((random.choice(pl)["keyword"], f"核心框架 #{ax}"))
        rest = dy_k[4:]
        random.shuffle(rest)
        picks += [(r["keyword"], f"跨界探索 #{r['keyword'].split()[0]}") for r in rest[:3]]

        blk_cids = {b["channel_id"] for b in db_after["blacklist"] if bool(b.get("is_blocked"))}
        seen = {v["video_id"] for v in db_after["tracked_feed"]} | {v["video_id"] for v in db_after["discovery_feed"]}
        pub_after = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        hits = []
        for kw, tag in picks:
            try:
                rr = requests.get(
                    "https://www.googleapis.com/youtube/v3/search",
                    params={
                        "part": "snippet", "q": kw, "type": "video", "order": "relevance",
                        "relevanceLanguage": "zh-Hant", "publishedAfter": pub_after,
                        "maxResults": 8, "key": yt_key,
                    },
                    timeout=12,
                ).json()
                for it in rr.get("items", []):
                    vid, cid = it.get("id", {}).get("videoId"), it.get("snippet", {}).get("channelId")
                    if vid and vid not in seen and cid not in resolved_tracked_cids and cid not in blk_cids:
                        hits.append({"video_id": vid, "channel_id": cid, "source_tag": tag, "source_keyword": kw})
            except Exception as e:
                print(f"[Warn] YT search failed for {kw}: {e}")
            time.sleep(0.2)

        uniq = list({h["video_id"]: h for h in hits}.values())
        vd, sm = yt_details([h["video_id"] for h in uniq]), yt_subs([h["channel_id"] for h in uniq])
        kw_cnt, ch_used, new_di = {}, set(), []
        for h in uniq:
            vid, cid, det = h["video_id"], h["channel_id"], vd.get(h["video_id"])
            ok_d, _ = is_video_ready_for_feed(det)
            if not ok_d or sm.get(cid, 0) < MIN_SUBS:
                continue
            if cid in ch_used or kw_cnt.get(h["source_keyword"], 0) >= 2:
                continue
            has_ch, prev = extract_preview(det["description"])
            try:
                pub_dt = datetime.fromisoformat(det["published_at"].replace("Z", "+00:00"))
            except Exception:
                pub_dt = datetime.now(timezone.utc)
            ch_used.add(cid)
            kw_cnt[h["source_keyword"]] = kw_cnt.get(h["source_keyword"], 0) + 1
            new_di.append({
                "video_id": vid, "channel_id": cid, "channel": det["channel"],
                "source_tag": h["source_tag"], "source_keyword": h["source_keyword"],
                "title": det["title"], "url": f"https://www.youtube.com/watch?v={vid}",
                "thumbnail": det["thumbnail"], "duration_sec": det["duration_sec"],
                "duration_str": fmt_dur(det["duration_sec"]),
                "published_tw": pub_dt.astimezone(TZ_TW).strftime("%m/%d %H:%M"),
                "published_ts": int(pub_dt.timestamp()), "has_chapters": has_ch,
                "preview_text": prev,
                "summary_status": "too_long" if det["duration_sec"] > MAX_AI_DUR else "none",
                "ai_analysis": None, "status": "unread", "swiped_at": "",
            })

        def _merge_disc(db):
            db["keywords"] = calc_kws(db["keywords"])
            db["last_discovery_ts"] = int(time.time())
            ev = {v["video_id"] for v in db["discovery_feed"]} | {v["video_id"] for v in db["tracked_feed"]}
            for x in new_di:
                if x["video_id"] not in ev:
                    db["discovery_feed"].append(x)
                    ev.add(x["video_id"])

        mutate_db(_merge_disc, f"Discovery sync: +{len(new_di)} videos")
        print(f"[Discovery] 完成：新增探索影片 {len(new_di)} 部，詞庫數 {len(akws)}")

    _run_background_worker()
    sys.exit(0)

import os, io, csv, json, time, re, math, base64, threading, html as html_lib, unicodedata
try:
    from google import genai as _genai
    from google.genai import types as _genai_types
except ImportError:
    _genai = None
    _genai_types = None
import urllib.parse
import urllib3
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, time as dtime, timedelta
import numpy as np, pandas as pd, pytz, requests, yfinance as yf
import streamlit as st
import streamlit.components.v1 as components

# ── 忽略期交所/證交所偶發的 SSL 憑證警告 ──
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

st.set_page_config(
    page_title="破產後重生之我要靠量化交易發財",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)
TZ = pytz.timezone("Asia/Taipei")
UP, DN = "#ff4d5a", "#22c55e"                    # 台股慣例：紅漲(多)綠跌(空)

# ───────────────────────── 系統設定 ─────────────────────────
INDEX_TICKER = "^TWII"
ETF_TICKER = "00631L.TW"
FX_TICKER = "TWD=X"
SYM = ETF_TICKER

ZH_IR_DOMAINS = ("cna.com.tw", "money.udn.com", "ctee.com.tw", "cnyes.com")

# 0050（元大台灣50）核心成分股清單（供大盤頁近 30 日法說會專區精準比對）
TW50_CONSTITUENTS = {
    "2330": ["台積電", "台積"],
    "2317": ["鴻海"],
    "2454": ["聯發科"],
    "2308": ["台達電"],
    "2382": ["廣達"],
    "2881": ["富邦金"],
    "2882": ["國泰金"],
    "2891": ["中信金"],
    "2303": ["聯電"],
    "3711": ["日月光投控", "日月光"],
    "2412": ["中華電"],
    "2886": ["兆豐金"],
    "2884": ["玉山金"],
    "2885": ["元大金"],
    "2892": ["第一金"],
    "2880": ["華南金"],
    "2883": ["凱基金", "開發金"],
    "2887": ["台新金"],
    "2890": ["永豐金"],
    "5880": ["合庫金"],
    "1216": ["統一"],
    "2357": ["華碩"],
    "2345": ["智邦"],
    "3231": ["緯創"],
    "6669": ["緯穎"],
    "2301": ["光寶科"],
    "3008": ["大立光"],
    "3034": ["聯詠"],
    "2379": ["瑞昱"],
    "3017": ["奇鋐"],
    "2327": ["國巨"],
    "2395": ["研華"],
    "2383": ["台光電"],
    "2603": ["長榮"],
    "2609": ["陽明"],
    "2615": ["萬海"],
    "2002": ["中鋼"],
    "1301": ["台塑"],
    "1303": ["南亞"],
    "1326": ["台化"],
    "6505": ["台塑化"],
    "2207": ["和泰車"],
    "2912": ["統一超"],
    "3045": ["台灣大"],
    "4904": ["遠傳"],
    "5871": ["中租-KY", "中租"],
    "5876": ["上海商銀"],
    "1101": ["台泥"],
    "2360": ["致茂"],
    "3661": ["世芯-KY", "世芯"],
}

# ───────────────────────── 全域樣式（原版粉紫漸層背景 × 全寬版面 × 全站統一深炭金卡片） ─────────────────────────
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600;700;800&family=Noto+Sans+TC:wght@400;500;600;700;800;900&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

:root{
  --canvas:linear-gradient(135deg,#efc1e8 0%,#d7b0eb 50%,#c4a7f2 100%);
  --card:#15121d;
  --card-2:#1d1928;
  --card-3:#252033;
  --border:rgba(255,255,255,.10);
  --border-strong:rgba(255,255,255,.18);
  --gold:#f0c44d;
  --gold-bright:#ffd166;
  --gold-soft:rgba(240,196,77,.14);
  --gold-border:rgba(240,196,77,.40);
  --up:#ff4d5a;
  --dn:#22c55e;
  --cyan:#38bdf8;
  --text:#f4f3f8;
  --sub:#cdc8dc;
  --muted:#9b95b0;
}

header[data-testid=stHeader],footer,#MainMenu{display:none}

html,body,[data-testid="stAppViewContainer"]{
  font-family:"Plus Jakarta Sans","Noto Sans TC",-apple-system,BlinkMacSystemFont,"Microsoft JhengHei",sans-serif!important;
  font-size:16px;
  color:var(--text);
  -webkit-font-smoothing:antialiased;
}

.stApp{
  background:var(--canvas)!important;
  background-attachment:fixed!important;
  color:var(--text);
}

/* 全寬無多餘左右留白 */
.block-container,[data-testid="stMainBlockContainer"]{
  padding:0!important;
  max-width:100%!important;
  width:100%!important;
  overflow-x:hidden;
}

/* 細緻暗色捲軸 */
::-webkit-scrollbar{width:7px;height:7px}
::-webkit-scrollbar-track{background:rgba(21,18,29,.45)}
::-webkit-scrollbar-thumb{background:rgba(240,196,77,.35);border-radius:999px}
::-webkit-scrollbar-thumb:hover{background:rgba(240,196,77,.65)}

/* 頂部吸頂導覽列 */
.st-key-nav{
  position:sticky;top:0;z-index:99;
  background:rgba(19,16,27,.95);
  backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
  padding:.35rem 1.15rem!important;min-height:64px;display:flex;flex-direction:column;justify-content:center;
  border-bottom:1.5px solid rgba(240,196,77,.42);
  box-shadow:0 6px 22px rgba(21,15,34,.28);
}
.st-key-nav [data-testid=stHorizontalBlock]{align-items:center!important;gap:1rem}
.st-key-nav [data-testid=stColumn]{display:flex;align-items:center;min-height:56px}
.st-key-nav [data-testid=stColumn]:last-child{justify-content:flex-end}
.st-key-nav [data-testid=stColumn]>div{width:100%}
.st-key-nav [data-testid=stElementContainer],.st-key-nav [data-testid=stMarkdownContainer]{margin:0!important;padding:0!important}
.st-key-nav [data-testid=stMarkdownContainer]{display:flex;align-items:center}
.brand-wrap{display:flex;flex-direction:column;gap:1px}
.brand-title{
  color:var(--gold-bright);font-size:1.28rem;font-weight:900;letter-spacing:.04em;line-height:1.25;
}
.brand-sub{
  color:#a8a2be;font-size:.68rem;font-weight:700;letter-spacing:.14em;
  font-family:"JetBrains Mono",monospace;text-transform:uppercase;
}

/* 全站統一 segmented_control 膠囊切換列 */
[data-testid="stButtonGroup"]{
  background:#110e18!important;
  border:1px solid var(--border-strong)!important;
  border-radius:11px!important;
  padding:3px!important;
  gap:3px!important;
}
[data-testid="stButtonGroup"] button{
  background:transparent!important;
  color:#c8c3d8!important;
  border:1px solid transparent!important;
  border-radius:8px!important;
  font-weight:700!important;
  font-size:.92rem!important;
  padding:.34rem .88rem!important;
  transition:all .14s ease!important;
}
[data-testid="stButtonGroup"] button p{color:#c8c3d8!important;font-weight:700!important}
[data-testid="stButtonGroup"] button:hover{
  background:rgba(255,255,255,.08)!important;
  color:#ffffff!important;
}
[data-testid="stButtonGroup"] button:hover p{color:#ffffff!important}
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
[data-testid="stButtonGroup"] button[aria-pressed="true"]{
  background:var(--gold)!important;
  color:#14101c!important;
  border-color:var(--gold-bright)!important;
  box-shadow:0 2px 8px rgba(240,196,77,.28)!important;
}
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"] p,
[data-testid="stButtonGroup"] button[aria-pressed="true"] p{
  color:#14101c!important;
  font-weight:900!important;
}

/* 主內容區：貼齊寬螢幕（與原版左右 ~18px 邊距一致，不留大片空白） */
.st-key-body{
  padding:.85rem 1.15rem 1.8rem!important;
  max-width:100%!important;
  width:100%!important;
  margin:0!important;
}

/* 全站 11 張卡片 100% 統一深炭紫黑底 × 香檳金細框（絕無一下黑一下白） */
.st-key-chart_card,.st-key-chart_card_s,.st-key-chart_card_fx,
.st-key-flow_card,.st-key-fx_flow_card,.st-key-ir_card,.st-key-us_mkt_card,
.st-key-strat_card,.st-key-trade_card,.st-key-tantan_card,.st-key-vote_card{
  background:var(--card)!important;
  border:1px solid rgba(240,196,77,.26)!important;
  border-radius:16px!important;
  padding:1.1rem 1.35rem!important;
  color:var(--text)!important;
  box-shadow:0 10px 28px rgba(24,16,42,.22)!important;
}
.st-key-chart_card,.st-key-chart_card_s,.st-key-chart_card_fx{
  padding:.95rem 1.2rem .85rem!important;
}
.st-key-vote_card{padding:.6rem .75rem!important}

.st-key-chart_card iframe,.st-key-chart_card_s iframe,.st-key-chart_card_fx iframe,
.st-key-flow_card iframe,.st-key-fx_flow_card iframe,.st-key-vote_card iframe{
  border-radius:10px;display:block;width:100%!important;
}

/* 標題與即時行情摘要列 */
.ttl-block{display:flex;flex-direction:column;gap:4px}
.ttl{color:#ffffff;font-size:1.22rem;font-weight:900;letter-spacing:.02em;line-height:1.3;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.ttl span.sym{color:var(--muted);font-size:.86rem;font-weight:700;font-family:"JetBrains Mono",monospace}
.quote-strip{
  display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin-top:2px;
  font-family:"JetBrains Mono","Noto Sans TC",sans-serif;font-variant-numeric:tabular-nums;
}
.quote-main{font-size:1.58rem;font-weight:900;color:#ffffff;letter-spacing:-.01em}
.quote-chg{font-size:1.02rem;font-weight:800}
.quote-meta{font-size:.88rem;color:var(--muted);font-weight:600}
.quote-meta b{color:var(--sub);font-weight:700}

.fl-h{color:#ffffff!important;font-size:1.22rem;font-weight:900;margin-bottom:.55rem;letter-spacing:.02em;line-height:1.4}
.fl-h small{color:var(--muted)!important;font-weight:500;margin-left:.65rem;font-size:.9rem}

/* 策略頁：一體化 KPI 橫列與狀態條 */
.kpi-strip-5{
  display:grid;grid-template-columns:repeat(5,1fr);
  background:var(--card-2);border:1px solid var(--border);border-radius:12px;overflow:hidden;
  margin:.65rem 0 .75rem;
}
.kpi-strip-3{
  display:grid;grid-template-columns:repeat(3,1fr);
  background:var(--card-2);border:1px solid var(--border);border-radius:12px;overflow:hidden;
  margin-top:.65rem;
}
@media(max-width:980px){.kpi-strip-5{grid-template-columns:repeat(2,1fr)}.kpi-strip-3{grid-template-columns:1fr}}
.kpi-cell{padding:14px 16px;border-right:1px solid var(--border);display:flex;flex-direction:column;gap:4px}
.kpi-cell:last-child{border-right:none}
.kpi-cell-lbl{font-size:.84rem;color:var(--muted);font-weight:700}
.kpi-cell-val{
  font-size:1.38rem;font-weight:900;color:#ffffff;line-height:1.2;
  font-family:"JetBrains Mono","Plus Jakarta Sans",sans-serif;font-variant-numeric:tabular-nums;
}
.kpi-cell-sub{font-size:.86rem;font-weight:700;color:var(--sub);font-variant-numeric:tabular-nums}
.kpi-pill{display:inline-flex;align-items:center;padding:2px 9px;border-radius:6px;font-size:.86rem;font-weight:800;width:fit-content}
.kpi-pill.long{background:rgba(240,196,77,.16);color:var(--gold-bright);border:1px solid var(--gold-border)}
.kpi-pill.short{background:rgba(56,189,248,.16);color:#7dd3fc;border:1px solid rgba(56,189,248,.42)}
.kpi-pill.flat{background:rgba(255,255,255,.08);color:#d8d5e5;border:1px solid var(--border-strong)}

.strat-banner{
  background:rgba(240,196,77,.10);border:1px solid var(--gold-border);border-left:4px solid var(--gold);
  border-radius:10px;padding:11px 16px;color:#f7eccd;font-size:1rem;font-weight:800;line-height:1.5;
}
.strat-banner b{color:var(--gold-bright)}

/* 策略頁：統一深炭細線交易紀錄表 */
.qt-tbl-wrap{overflow-x:auto;border:1px solid var(--border);border-radius:12px;background:var(--card-2)}
.qt-tbl{width:100%;border-collapse:collapse;font-size:.94rem;font-variant-numeric:tabular-nums}
.qt-tbl th{
  background:#241f31;color:#bfb9d2;font-weight:800;font-size:.84rem;
  padding:11px 14px;text-align:right;border-bottom:1px solid var(--border);white-space:nowrap;
}
.qt-tbl th.l,.qt-tbl td.l{text-align:left}
.qt-tbl th.c,.qt-tbl td.c{text-align:center}
.qt-tbl td{
  padding:10px 14px;text-align:right;border-bottom:1px solid rgba(255,255,255,.06);
  color:#f1eff7;font-family:"JetBrains Mono","Noto Sans TC",sans-serif;white-space:nowrap;font-weight:600;
}
.qt-tbl tr:last-child td{border-bottom:none}
.qt-tbl tbody tr:hover{background:rgba(240,196,77,.05)}
.dir-tag{display:inline-block;padding:2px 9px;border-radius:6px;font-size:.8rem;font-weight:800}
.dir-tag.l{background:rgba(255,77,90,.18);color:#ff848e;border:1px solid rgba(255,77,90,.42)}
.dir-tag.s{background:rgba(34,197,94,.18);color:#72eb9f;border:1px solid rgba(34,197,94,.42)}

/* ── 全站統一深色表單與下拉選單（零白黑衝突） ── */
.st-key-body [data-testid=stWidgetLabel],
.st-key-body [data-testid=stWidgetLabel] p,
.st-key-body label p{
  color:var(--gold-bright)!important;font-size:.92rem!important;font-weight:700!important;opacity:1!important;
}
.st-key-body [data-baseweb=input],
.st-key-body [data-baseweb=base-input],
.st-key-body [data-testid=stNumberInputContainer]{
  background-color:var(--card-3)!important;border:1px solid var(--border-strong)!important;border-radius:9px!important;
}
.st-key-body [data-testid="stSelectbox"] [data-baseweb="select"],
.st-key-body [data-baseweb="select"] > div{
  background-color:var(--card-3)!important;border:1px solid var(--border-strong)!important;border-radius:9px!important;color:#ffffff!important;
}
.st-key-body [data-baseweb="select"] span,.st-key-body [data-baseweb="select"] div{
  color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;font-weight:700!important;
}
.st-key-body [data-baseweb="select"] svg{fill:var(--gold)!important}
div[data-baseweb="popover"] ul[role="listbox"]{background-color:#1c1828!important;border:1px solid var(--border-strong)!important;border-radius:10px!important}
div[data-baseweb="popover"] li[role="option"]{background-color:#1c1828!important;color:#f3f1fa!important;font-weight:600!important}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[role="option"][aria-selected="true"]{background-color:#2b253d!important;color:var(--gold-bright)!important}
.st-key-body input{
  background-color:transparent!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;
  caret-color:var(--gold)!important;font-weight:700!important;font-size:.96rem!important;opacity:1!important;
}
.st-key-body button[data-testid=stNumberInputStepUp],
.st-key-body button[data-testid=stNumberInputStepDown]{
  background-color:#2c263e!important;color:#ffffff!important;border-color:var(--border-strong)!important;
}
.st-key-body button[data-testid=stNumberInputStepUp] svg,
.st-key-body button[data-testid=stNumberInputStepDown] svg{fill:#ffffff!important}

/* Expander 全站統一深炭金邊 */
.st-key-body [data-testid=stExpander]{
  background:var(--card-2)!important;border:1px solid var(--border)!important;border-radius:12px!important;margin-bottom:8px!important;
}
.st-key-body [data-testid=stExpander]:hover{border-color:var(--gold-border)!important}
.st-key-body [data-testid=stExpander] summary p{
  color:#f5f4fa!important;font-size:1.02rem!important;font-weight:700!important;
}
.st-key-body [data-testid=stExpander] summary svg{fill:var(--gold)!important;color:var(--gold)!important}
.st-key-body [data-testid=stCaptionContainer] p{color:#b4aec7!important;font-size:.9rem!important;font-weight:500!important}
.st-key-body [data-testid=stMarkdownContainer] p,.st-key-body [data-testid=stMarkdownContainer] li{color:var(--text)}

/* Alert 全站統一深炭底 */
[data-testid="stAlert"]{
  background:var(--card-2)!important;border:1px solid var(--border-strong)!important;
  border-left:4px solid var(--gold)!important;border-radius:11px!important;color:var(--text)!important;
}
[data-testid="stAlert"] p,[data-testid="stAlert"] li{color:var(--text)!important;font-size:.98rem!important;font-weight:600!important;line-height:1.65!important}

/* KPI 指標卡 */
div[data-testid=stMetric]{
  background:var(--card-2)!important;border:1px solid var(--border)!important;border-radius:12px!important;padding:.75rem 1rem!important;
}
div[data-testid=stMetric] label p{color:var(--muted)!important;font-weight:700!important;font-size:.86rem!important}
div[data-testid=stMetricValue]{
  color:#ffffff!important;font-weight:900!important;
  font-family:"JetBrains Mono","Plus Jakarta Sans",sans-serif!important;font-variant-numeric:tabular-nums!important;
}

/* 美股四大指數與台積電 ADR 快照字卡（統一深炭卡片） */
.snap-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-top:6px}
@media(max-width:960px){.snap-grid{grid-template-columns:repeat(2,1fr)}}
.snap-card{
  background:var(--card-2);border:1px solid var(--border);border-radius:13px;padding:14px 16px;
  display:flex;flex-direction:column;gap:5px;transition:border-color .15s ease,transform .15s ease,background .15s ease;
}
.snap-card:hover{border-color:var(--gold-border);background:var(--card-3);transform:translateY(-1px)}
.snap-lbl{color:var(--sub);font-weight:800;font-size:.92rem}
.snap-val{
  color:#ffffff;font-weight:900;font-size:1.66rem;line-height:1.18;
  font-family:"JetBrains Mono","Plus Jakarta Sans",sans-serif;font-variant-numeric:tabular-nums;
}
.snap-chg{font-weight:800;font-size:.94rem;font-family:"JetBrains Mono",sans-serif;font-variant-numeric:tabular-nums}

/* 法說會列表（統一深炭清單，與上方籌碼卡完全一致） */
.ir-scroll{max-height:440px;overflow-y:auto;border:1px solid var(--border);border-radius:12px;background:var(--card-2)}
.news-row{
  display:flex;align-items:center;gap:12px;padding:11px 16px;border-bottom:1px solid rgba(255,255,255,.06);
  transition:background .14s ease;flex-wrap:wrap;
}
.news-row:last-child{border-bottom:none}
.news-row:hover{background:rgba(240,196,77,.06)}
.news-row a{color:#f3f2f8;font-weight:700;font-size:1.02rem;line-height:1.45;text-decoration:none;flex:1;min-width:240px}
.news-row a:hover{color:var(--gold-bright);text-decoration:underline}
.news-time{color:var(--muted);font-size:.86rem;font-family:"JetBrains Mono",monospace;white-space:nowrap}

/* 徽章（全站統一深底高對比配色） */
.badge{background:rgba(240,196,77,.16);color:var(--gold-bright);padding:2px 9px;border-radius:6px;font-weight:800;font-size:.82rem;border:1px solid var(--gold-border);white-space:nowrap}
.badge-hot{background:rgba(255,77,90,.18);color:#ff8993;padding:2px 9px;border-radius:6px;font-weight:800;font-size:.82rem;border:1px solid rgba(255,77,90,.45);white-space:nowrap}
.badge-ir{background:rgba(56,189,248,.16);color:#7dd3fc;padding:2px 9px;border-radius:6px;font-weight:800;font-size:.82rem;border:1px solid rgba(56,189,248,.40);white-space:nowrap}
.badge-muted{background:rgba(255,255,255,.08);color:#d8d4e6;padding:2px 9px;border-radius:6px;font-weight:700;font-size:.82rem;border:1px solid var(--border-strong);white-space:nowrap}

/* ── 探探：左右雙欄統一深炭紫黑 × 香檳金（不刺眼、大字體好讀） ── */
.tt-card{
  background:var(--card-2);border:1px solid var(--border-strong);border-radius:15px;overflow:hidden;
  color:var(--text);
}
.tt-thumb-wrap{position:relative;width:100%;aspect-ratio:16/9;background:#0e0c14;overflow:hidden}
.tt-thumb-wrap img{width:100%;height:100%;object-fit:cover;display:block}
.tt-dur{
  position:absolute;right:12px;bottom:10px;
  background:rgba(15,12,22,.92);color:#ffffff;padding:3px 10px;border-radius:6px;
  font-weight:800;font-size:.9rem;font-family:"JetBrains Mono",monospace;
  border:1px solid rgba(255,255,255,.22);
}
.tt-card-body{padding:16px 18px}
.tt-meta{display:flex;gap:7px;flex-wrap:wrap;align-items:center;font-size:.86rem;color:var(--muted);margin-bottom:10px}
.tt-title{font-size:1.3rem;font-weight:900;color:#ffffff;line-height:1.45;margin:4px 0 12px}
.tt-ch-hdr{font-size:.84rem;color:var(--gold-bright);font-weight:800;letter-spacing:.04em;margin-bottom:6px}
.tt-preview{
  background:var(--card-3);border:1px solid var(--border);border-radius:11px;
  padding:12px 14px;font-size:.96rem;line-height:1.74;color:#e8e5f2;
  white-space:pre-line;max-height:230px;overflow-y:auto;
}

/* 右欄：深炭大字體 Gemini AI 深度研究報告（護眼、層次清晰） */
.tt-report-wrap{
  background:var(--card-2);border:1px solid var(--border-strong);border-radius:15px;padding:20px 24px;
  color:var(--text);
}
.tt-report-hdr{
  display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;
  padding-bottom:14px;margin-bottom:16px;border-bottom:1px solid var(--border);
}
.tt-report-title{font-size:1.26rem;font-weight:900;color:#ffffff;letter-spacing:.02em}
.tt-stance-pill{
  background:rgba(240,196,77,.14);border:1px solid var(--gold-border);color:var(--gold-bright);
  padding:5px 13px;border-radius:8px;font-size:.95rem;font-weight:800;
}
.tt-one-liner{
  background:rgba(240,196,77,.10);border:1px solid var(--gold-border);border-left:5px solid var(--gold);
  border-radius:12px;padding:16px 20px;margin-bottom:18px;
}
.tt-one-liner-lbl{font-size:.86rem;font-weight:900;color:var(--gold-bright);letter-spacing:.05em;margin-bottom:6px}
.tt-one-liner-txt{font-size:1.3rem;font-weight:900;color:#ffffff;line-height:1.65}
.tt-sub-h{
  font-size:1.12rem;font-weight:900;color:#f3f1fa;margin:18px 0 10px;letter-spacing:.02em;
  display:flex;align-items:center;gap:8px;
}
.tt-arg-list{display:flex;flex-direction:column;gap:10px}
.tt-arg-item{
  background:var(--card-3);border:1px solid var(--border);border-radius:12px;
  padding:14px 18px;font-size:1.16rem;line-height:1.88;color:#f3f2f8;font-weight:500;
}
.tt-arg-num{
  display:inline-block;color:var(--gold-bright);font-weight:900;font-size:1rem;
  font-family:"JetBrains Mono",monospace;margin-right:10px;
  background:rgba(240,196,77,.16);border:1px solid var(--gold-border);padding:1px 8px;border-radius:6px;
}
.tt-data-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
@media(max-width:780px){.tt-data-grid{grid-template-columns:1fr}}
.tt-data-chip{
  background:var(--card-3);border:1px solid var(--border);border-radius:10px;
  padding:11px 15px;font-size:1.06rem;line-height:1.64;color:#efedf7;font-weight:600;
}
.tt-detail-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:1180px){.tt-detail-grid{grid-template-columns:1fr}}
.tt-detail-card{
  background:var(--card-3);border:1px solid var(--border);border-radius:12px;
  padding:15px 17px;font-size:1.08rem;line-height:1.84;color:#f1eff7;
}
.tt-detail-card.c-gold{border-top:3px solid var(--gold)}
.tt-detail-card.c-blue{border-top:3px solid var(--cyan)}
.tt-detail-card.c-red{border-top:3px solid var(--up)}
.tt-detail-lbl{display:block;font-size:1.04rem;font-weight:900;margin-bottom:8px}
.tt-check-item{
  background:rgba(34,197,94,.10);border:1px solid rgba(34,197,94,.28);border-left:4px solid var(--dn);
  border-radius:10px;padding:11px 15px;margin-bottom:8px;
  font-size:1.08rem;line-height:1.76;color:#dcfce7;font-weight:600;
}
.tt-check-item:last-child{margin-bottom:0}

/* 背景解析即時通知列（統一深底配色，不刺眼） */
.tt-bg-bar{
  background:rgba(34,197,94,.14);border:1px solid rgba(34,197,94,.42);border-left:5px solid #22c55e;
  border-radius:11px;padding:10px 16px;margin-bottom:10px;color:#bbf7d0;font-weight:700;font-size:.96rem;line-height:1.55;
}
.tt-bg-bar.running{
  background:rgba(240,196,77,.14);border-color:rgba(240,196,77,.45);border-left-color:#f0c44d;color:#fef08a;
}
.tt-bg-bar.err{
  background:rgba(255,77,90,.15);border-color:rgba(255,77,90,.48);border-left-color:#ff4d5a;color:#fecaca;
}

/* 探探專屬按鈕（全深底一致質感） */
.st-key-tantan_card [data-testid="stButton"] button,.st-key-tantan_card [data-testid="stLinkButton"] a{
  background:var(--card-3)!important;color:#f3f2f8!important;border:1px solid var(--border-strong)!important;
  border-radius:10px!important;font-weight:800!important;font-size:.95rem!important;
  padding:.52rem .9rem!important;transition:all .14s ease!important;
}
.st-key-tantan_card [data-testid="stButton"] button p,.st-key-tantan_card [data-testid="stLinkButton"] a p{
  color:#f3f2f8!important;font-weight:800!important;
}
.st-key-tantan_card [data-testid="stButton"] button:hover,.st-key-tantan_card [data-testid="stLinkButton"] a:hover{
  background:#302944!important;border-color:var(--gold-border)!important;color:var(--gold-bright)!important;
}
.st-key-tantan_card [data-testid="stButton"] button:hover p,.st-key-tantan_card [data-testid="stLinkButton"] a:hover p{
  color:var(--gold-bright)!important;
}

.st-key-tantan_card .st-key-tt_btn_pass button{
  background:#201b2c!important;color:#d6d2e6!important;border:1px solid var(--border-strong)!important;
}
.st-key-tantan_card .st-key-tt_btn_pass button:hover{
  background:rgba(255,77,90,.16)!important;border-color:rgba(255,77,90,.6)!important;color:#ff8993!important;
}
.st-key-tantan_card .st-key-tt_btn_pass button:hover p{color:#ff8993!important}

.st-key-tantan_card .st-key-tt_btn_fav button{
  background:rgba(240,196,77,.16)!important;color:var(--gold-bright)!important;border:1.5px solid var(--gold-border)!important;
}
.st-key-tantan_card .st-key-tt_btn_fav button p{color:var(--gold-bright)!important}
.st-key-tantan_card .st-key-tt_btn_fav button:hover{background:rgba(240,196,77,.28)!important}

.st-key-tantan_card .st-key-tt_btn_next button,
.st-key-tantan_card [class*="st-key-bg_go_"] button{
  background:var(--gold)!important;color:#14101c!important;border:1.5px solid var(--gold-bright)!important;
}
.st-key-tantan_card .st-key-tt_btn_next button p,.st-key-tantan_card .st-key-tt_btn_next button:hover p,
.st-key-tantan_card [class*="st-key-bg_go_"] button p,.st-key-tantan_card [class*="st-key-bg_go_"] button:hover p{
  color:#14101c!important;font-weight:900!important;
}
.st-key-tantan_card .st-key-tt_btn_next button:hover,
.st-key-tantan_card [class*="st-key-bg_go_"] button:hover{
  filter:brightness(1.07)!important;
}
</style>""", unsafe_allow_html=True)

# ───────────────────────── 基礎資料與交易日曆模組 ─────────────────────────
def _clean(d):
    if d is None or d.empty:
        return pd.DataFrame()
    d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]
    d = d[~d.index.duplicated()]
    return d.dropna(subset=["Close"])

def _index_dates(df):
    """安全將 DataFrame 索引轉為台北時區對應的 date 陣列，避免 UTC 時區偏移"""
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert(TZ).tz_localize(None)
    return idx.date

def _parse_num(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("%", "").replace("+", "")
    if not s or s in ("-", "--", "N/A", "None", "X"):
        return None
    try:
        return float(s)
    except Exception:
        return None

def _norm_ymd(s):
    """將 '2026/11/4'、'2026-11-17' 或 '115/11/17' 統一轉為 8 碼 'YYYYMMDD'"""
    if not s:
        return None
    s = str(s).strip()
    m = re.match(r"^(\d{3,4})[/-](\d{1,2})[/-](\d{1,2})$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 1911:
            y += 1911
        return f"{y:04d}{mo:02d}{d:02d}"
    digits = re.sub(r"\D", "", s)
    if len(digits) == 8:
        return digits
    return None

def fmt_tw_amount(val, signed=False):
    """格式化大盤成交金額（元）：四捨五入至億元，超過 1 兆則以兆元顯示"""
    if val is None or pd.isna(val):
        return "0億"
    sign = ("+" if val >= 0 else "-") if signed else ("-" if val < 0 else "")
    av = abs(float(val))
    if av >= 1e12:
        return f"{sign}{av / 1e12:,.2f}兆"
    return f"{sign}{int(round(av / 1e8)):,d}億"

@st.cache_data(ttl=300, show_spinner=False)
def load_daily(sym, period="max"):
    return _clean(yf.download(sym, period=period, interval="1d", auto_adjust=False, progress=False))

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_twse_taiex_month(ym_first_day):
    """從證交所 MI_5MINS_HIST 取得該月份官方加權指數日K（開/高/低/收）"""
    out = {}
    try:
        r = requests.get(
            "https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST",
            params={"date": ym_first_day, "response": "json"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
            verify=False,
        ).json()
        if r.get("stat") == "OK":
            for row in r.get("data", []):
                if len(row) >= 5:
                    ymd = _norm_ymd(row[0])
                    o = _parse_num(row[1])
                    h = _parse_num(row[2])
                    l = _parse_num(row[3])
                    c = _parse_num(row[4])
                    if ymd and all(v is not None for v in (o, h, l, c)):
                        dt = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                        out[dt] = (o, h, l, c)
    except Exception:
        pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_twse_stock_day_month(ym_first_day, stock_no):
    """從證交所 STOCK_DAY 取得上市 ETF／股票日 OHLCV，校準 Yahoo 最新月份日線。"""
    out = {}
    try:
        r = requests.get(
            "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY",
            params={"date": ym_first_day, "stockNo": stock_no, "response": "json"},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=8, verify=False,
        ).json()
        if r.get("stat") == "OK":
            for row in r.get("data", []):
                if len(row) < 7:
                    continue
                ymd = _norm_ymd(row[0])
                vol = _parse_num(row[1])
                o, h, l, c = (_parse_num(row[i]) for i in (3, 4, 5, 6))
                if ymd and all(v is not None for v in (o, h, l, c)):
                    dt = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                    out[dt] = (o, h, l, c, vol or 0.0)
    except Exception:
        pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_twse_fmtqik_month(ym_first_day):
    """從證交所 FMTQIK 取得該月份每日大盤成交金額（元）"""
    out = {}
    try:
        r = requests.get(
            "https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK",
            params={"date": ym_first_day, "response": "json"},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
            verify=False,
        ).json()
        if r.get("stat") == "OK":
            for row in r.get("data", []):
                if len(row) >= 3:
                    ymd = _norm_ymd(row[0])
                    amt = _parse_num(row[2])
                    if ymd and amt is not None:
                        dt = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                        out[dt] = amt
    except Exception:
        pass
    return out

@st.cache_data(ttl=300, show_spinner=False)
def load_taiex_daily_verified(period="max"):
    """載入加權指數日線，以證交所 MI_5MINS_HIST 校準開高低收，並以 FMTQIK 寫入每日成交金額（元）"""
    df = load_daily(INDEX_TICKER, period=period).copy()
    if df.empty:
        return df

    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert(TZ).tz_localize(None)
    df.index = idx.normalize()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["Volume"] = 0.0

    now = datetime.now(TZ)
    months = []
    m_cursor = now.replace(day=1).date()
    for _ in range(8):
        months.append(m_cursor.strftime("%Y%m%d"))
        m_cursor = (m_cursor - timedelta(days=1)).replace(day=1)

    official_ohlc = {}
    official_amt = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        ohlc_futs = [ex.submit(_fetch_twse_taiex_month, m) for m in months[:2]]
        amt_futs = [ex.submit(_fetch_twse_fmtqik_month, m) for m in months]
        for fut in ohlc_futs:
            official_ohlc.update(fut.result())
        for fut in amt_futs:
            official_amt.update(fut.result())

    for dt, (o, h, l, c) in official_ohlc.items():
        ts = pd.Timestamp(dt)
        if ts in df.index:
            df.loc[ts, ["Open", "High", "Low", "Close"]] = [o, h, l, c]
        else:
            df.loc[ts, ["Open", "High", "Low", "Close", "Volume"]] = [o, h, l, c, 0.0]

    for dt, amt in official_amt.items():
        ts = pd.Timestamp(dt)
        if ts in df.index:
            df.loc[ts, "Volume"] = float(amt)

    return df.sort_index()

@st.cache_data(ttl=60, show_spinner=False)
def load_intraday():
    d = _clean(yf.download(INDEX_TICKER, period="5d", interval="1m", progress=False))
    if d.empty:
        return d
    d.index = d.index.tz_convert(TZ)
    return d[d.index.date == d.index[-1].date()]

def _fx_window_bounds(now=None):
    """匯率視窗：盤前以前一交易日 13:30 至今日 13:30；其餘交易日為今日 09:00 至隔日 09:00。休市日沿用最近有效時段。"""
    now = now or datetime.now(TZ)
    today_is_session = now.weekday() < 5 and is_tw_trading_day(now.date())[0]

    def previous_session(day):
        cursor = day - timedelta(days=1)
        for _ in range(30):
            if cursor.weekday() < 5 and is_tw_trading_day(cursor)[0]:
                return cursor
            cursor -= timedelta(days=1)
        return day - timedelta(days=1)

    if today_is_session and now.time() < dtime(9, 0):
        prev_day = previous_session(now.date())
        start = TZ.localize(datetime.combine(prev_day, dtime(13, 30)))
        end = TZ.localize(datetime.combine(now.date(), dtime(13, 30)))
    elif today_is_session:
        start = TZ.localize(datetime.combine(now.date(), dtime(9, 0)))
        end = start + timedelta(hours=24)
    else:
        prev_day = previous_session(now.date() + timedelta(days=1))
        start = TZ.localize(datetime.combine(prev_day, dtime(9, 0)))
        end = start + timedelta(hours=24)
    return start, end

@st.cache_data(ttl=60, show_spinner=False)
def load_fx_intraday():
    d = _clean(yf.download(FX_TICKER, period="5d", interval="5m", progress=False))
    if d.empty:
        return d
    idx = pd.DatetimeIndex(d.index)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    d.index = idx.tz_convert(TZ)
    start, end = _fx_window_bounds()
    requested_start = start
    sub = d[(d.index >= start) & (d.index <= end)].copy()
    used_fallback = False
    if sub.empty:
        candidate_days = sorted({x.date() for x in d.index if x.date() <= requested_start.date()}, reverse=True)
        for day in candidate_days:
            candidate_start = TZ.localize(datetime.combine(day, dtime(9, 0)))
            candidate_end = candidate_start + timedelta(hours=24)
            candidate = d[(d.index >= candidate_start) & (d.index <= candidate_end)].copy()
            if len(candidate) >= 3:
                sub, start, end = candidate, candidate_start, candidate_end
                used_fallback = (start != requested_start)
                break
    sub.attrs["window_start"] = start.isoformat()
    sub.attrs["window_end"] = end.isoformat()
    sub.attrs["window_fallback"] = used_fallback
    return sub

@st.cache_data(ttl=60, show_spinner=False)
def load_5m_all(sym):
    d = _clean(yf.download(sym, period="60d", interval="5m", progress=False))
    if d.empty:
        return d
    d.index = d.index.tz_convert(TZ)
    return d

def load_5m_today(sym):
    d = load_5m_all(sym)
    if d.empty:
        return d
    return d[d.index.date == d.index[-1].date()]

# ───────────────────────── 三大法人與融資融券（證交所 + FinMind 雙層備援） ─────────────────────────
@st.cache_data(ttl=900, show_spinner=False)
def twse_day(ymd):
    try:
        r = requests.get("https://www.twse.com.tw/rwd/zh/fund/BFI82U", timeout=8,
                         params={"dayDate": ymd, "type": "day", "response": "json"},
                         headers={"User-Agent": "Mozilla/5.0"}, verify=False).json()
        time.sleep(0.12)
        if r.get("stat") != "OK":
            return None
        t = {row[0]: int(row[3].replace(",", "")) for row in r["data"]}
        f = lambda k: sum(v for n, v in t.items() if n.startswith(k))
        return {"外資": f("外資"), "投信": f("投信"), "自營": f("自營商"), "ymd": ymd}
    except Exception:
        return None

def _fetch_finmind_total_flows(start_d, end_d):
    by_ymd = {}
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={
                "dataset": "TaiwanStockTotalInstitutionalInvestors",
                "start_date": start_d.strftime("%Y-%m-%d"),
                "end_date": end_d.strftime("%Y-%m-%d"),
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        ).json()
        for row in r.get("data", []):
            ymd = _norm_ymd(row.get("date", ""))
            if not ymd:
                continue
            name = str(row.get("name", ""))
            net = float(_parse_num(row.get("buy")) or 0.0) - float(_parse_num(row.get("sell")) or 0.0)
            rec = by_ymd.setdefault(ymd, {"外資": 0.0, "投信": 0.0, "自營": 0.0, "ymd": ymd})
            if name in ("Foreign_Investor", "Foreign_Dealer_Self"):
                rec["外資"] += net
            elif name == "Investment_Trust":
                rec["投信"] += net
            elif name in ("Dealer_self", "Dealer_Hedging"):
                rec["自營"] += net
    except Exception:
        pass
    out = []
    for ymd in sorted(by_ymd.keys()):
        dt = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
        rec = by_ymd[ymd]
        rec["d"] = dt.strftime("%m/%d")
        rec["dt"] = dt
        out.append(rec)
    return out

def _fetch_finmind_total_margin(start_d, end_d):
    by_ymd = {}
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={
                "dataset": "TaiwanStockTotalMarginPurchaseShortSale",
                "start_date": start_d.strftime("%Y-%m-%d"),
                "end_date": end_d.strftime("%Y-%m-%d"),
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        ).json()
        for row in r.get("data", []):
            ymd = _norm_ymd(row.get("date", ""))
            if not ymd:
                continue
            name = str(row.get("name", ""))
            today_b = _parse_num(row.get("TodayBalance"))
            yes_b = _parse_num(row.get("YesBalance"))
            rec = by_ymd.setdefault(ymd, {"ok": False})
            if name == "MarginPurchaseMoney" and today_b is not None:
                rec["ok"] = True
                rec["margin_yi"] = round(today_b / 1e5, 2)
                rec["margin_chg_yi"] = round((today_b - yes_b) / 1e5, 2) if yes_b is not None else 0.0
                rec["margin_chg_pct"] = round(((today_b - yes_b) / yes_b) * 100.0, 2) if (yes_b and yes_b > 0) else 0.0
            elif name == "ShortSale" and today_b is not None:
                rec["short_lots"] = int(today_b)
                rec["short_chg_lots"] = int(today_b - yes_b) if yes_b is not None else 0
    except Exception:
        pass
    return by_ymd

def _fetch_margin_and_maint_raw(ymd):
    headers = {"User-Agent": "Mozilla/5.0"}
    margin_bal = margin_chg = margin_chg_pct = None
    short_bal = short_chg = None
    total_loan_k = None
    maint_ratio = None
    stock_rows = []

    try:
        r_m = requests.get(
            "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
            timeout=10,
            params={"date": ymd, "selectType": "ALL", "response": "json"},
            headers=headers,
            verify=False,
        ).json()
        if r_m.get("stat") == "OK":
            for tbl in r_m.get("tables", []):
                flds = tbl.get("fields", [])
                data_rows = tbl.get("data", [])
                if any("項目" in str(f) for f in flds) or (data_rows and "融資" in str(data_rows[0][0])):
                    for row in data_rows:
                        item_name = str(row[0])
                        if "融資金額" in item_name:
                            prev_v = _parse_num(row[4])
                            curr_v = _parse_num(row[5])
                            if curr_v is not None:
                                total_loan_k = curr_v
                                margin_bal = curr_v / 1e5
                                margin_chg = (curr_v - prev_v) / 1e5 if prev_v is not None else 0.0
                                margin_chg_pct = ((curr_v - prev_v) / prev_v) * 100.0 if (prev_v and prev_v > 0) else 0.0
                        elif "融券" in item_name and "交易單位" in item_name:
                            prev_s = _parse_num(row[4])
                            curr_s = _parse_num(row[5])
                            if curr_s is not None:
                                short_bal = int(curr_s)
                                short_chg = int(curr_s - prev_s) if prev_s is not None else 0
                elif any("代號" in str(f) for f in flds):
                    stock_rows = data_rows
    except Exception:
        pass

    if margin_bal is None:
        try:
            r_ms = requests.get(
                "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
                timeout=8,
                params={"date": ymd, "selectType": "MS", "response": "json"},
                headers=headers,
                verify=False,
            ).json()
            if r_ms.get("stat") == "OK" and r_ms.get("tables"):
                for row in r_ms["tables"][0].get("data", []):
                    item_name = str(row[0])
                    if "融資金額" in item_name:
                        prev_v = _parse_num(row[4])
                        curr_v = _parse_num(row[5])
                        if curr_v is not None:
                            total_loan_k = curr_v
                            margin_bal = curr_v / 1e5
                            margin_chg = (curr_v - prev_v) / 1e5 if prev_v is not None else 0.0
                            margin_chg_pct = ((curr_v - prev_v) / prev_v) * 100.0 if (prev_v and prev_v > 0) else 0.0
                    elif "融券" in item_name and "交易單位" in item_name:
                        prev_s = _parse_num(row[4])
                        curr_s = _parse_num(row[5])
                        if curr_s is not None:
                            short_bal = int(curr_s)
                            short_chg = int(curr_s - prev_s) if prev_s is not None else 0
        except Exception:
            pass

    if total_loan_k and total_loan_k > 0 and stock_rows:
        price_map = {}
        try:
            r_idx = requests.get(
                "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
                timeout=10,
                params={"date": ymd, "type": "ALLBUT0999", "response": "json"},
                headers=headers,
                verify=False,
            ).json()
            for tbl in r_idx.get("tables", []):
                flds = tbl.get("fields", [])
                if "證券代號" in flds and "收盤價" in flds:
                    c_i = flds.index("證券代號")
                    p_i = flds.index("收盤價")
                    b_i = flds.index("最後揭示買價") if "最後揭示買價" in flds else None
                    for row in tbl.get("data", []):
                        code = str(row[c_i]).strip()
                        pr = _parse_num(row[p_i])
                        if pr is None and b_i is not None:
                            pr = _parse_num(row[b_i])
                        if pr is not None:
                            price_map[code] = pr
        except Exception:
            pass

        if price_map:
            total_mkt_val_k = 0.0
            for row in stock_rows:
                code = str(row[0]).strip()
                lots = _parse_num(row[6])
                if lots and lots > 0 and code in price_map:
                    total_mkt_val_k += lots * price_map[code]
            if total_mkt_val_k > 0:
                maint_ratio = round((total_mkt_val_k / total_loan_k) * 100.0, 1)

    if margin_bal is not None:
        maint_txt = f"｜大盤維持率 {maint_ratio:.1f}%" if maint_ratio is not None else ""
        pct_val = round(margin_chg_pct, 2) if margin_chg_pct is not None else 0.0
        pct_dir = f"增加 {abs(pct_val):.2f}%" if pct_val >= 0 else f"減少 {abs(pct_val):.2f}%"
        return {
            "ok": True,
            "margin_yi": round(margin_bal, 2),
            "margin_chg_yi": round(margin_chg, 2),
            "margin_chg_pct": pct_val,
            "short_lots": short_bal or 0,
            "short_chg_lots": short_chg or 0,
            "maint_ratio": maint_ratio,
            "label": f"融資餘額 {margin_bal:,.1f} 億（日增減 {margin_chg:+.2f} 億，{pct_dir}）{maint_txt}｜融券 {short_bal or 0:,d} 張（{short_chg or 0:+,d} 張）",
        }
    return {"ok": False, "label": "未取得", "maint_ratio": None, "margin_chg_pct": None}

@st.cache_data(ttl=900, show_spinner=False)
def twse_margin_day(ymd):
    res = _fetch_margin_and_maint_raw(ymd)
    if res.get("ok"):
        return res
    dt = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
    fm = _fetch_finmind_total_margin(dt - timedelta(days=3), dt).get(ymd)
    if fm and fm.get("ok"):
        pct_val = fm.get("margin_chg_pct", 0.0)
        pct_dir = f"增加 {abs(pct_val):.2f}%" if pct_val >= 0 else f"減少 {abs(pct_val):.2f}%"
        return {
            "ok": True,
            "margin_yi": fm["margin_yi"],
            "margin_chg_yi": fm["margin_chg_yi"],
            "margin_chg_pct": pct_val,
            "short_lots": fm.get("short_lots", 0),
            "short_chg_lots": fm.get("short_chg_lots", 0),
            "maint_ratio": None,
            "label": f"融資餘額 {fm['margin_yi']:,.1f} 億（日增減 {fm['margin_chg_yi']:+.2f} 億，{pct_dir}）｜融券 {fm.get('short_lots', 0):,d} 張（{fm.get('short_chg_lots', 0):+,d} 張）",
        }
    return res

@st.cache_data(ttl=600, show_spinner=False)
def _last_15_flows_cached(time_slot_key):
    now = datetime.now(TZ)
    d = now - timedelta(days=1) if now.time() < dtime(14, 45) else now

    out = []
    for _ in range(38):
        if len(out) == 15:
            break
        if d.weekday() < 5:
            x = twse_day(d.strftime("%Y%m%d"))
            if x:
                x["d"] = d.strftime("%m/%d")
                x["dt"] = d.date()
                out.append(x)
        d = d - timedelta(days=1)
    out = out[::-1]

    if len(out) < 10:
        end_d = (now - timedelta(days=1)).date() if now.time() < dtime(14, 45) else now.date()
        start_d = end_d - timedelta(days=38)
        fm_flows = _fetch_finmind_total_flows(start_d, end_d)
        if fm_flows:
            by_ymd = {x["ymd"]: x for x in out}
            for item in fm_flows:
                if item["ymd"] not in by_ymd:
                    by_ymd[item["ymd"]] = item
            out = [by_ymd[k] for k in sorted(by_ymd.keys())][-15:]

    if not out:
        return []

    target_days = out[-10:]
    with ThreadPoolExecutor(max_workers=5) as ex:
        margin_results = list(ex.map(lambda item: _fetch_margin_and_maint_raw(item["ymd"]), target_days))

    need_fm_margin = any(not (mg and mg.get("ok")) for mg in margin_results)
    fm_margin_map = {}
    if need_fm_margin:
        fm_margin_map = _fetch_finmind_total_margin(
            target_days[0]["dt"] - timedelta(days=3),
            target_days[-1]["dt"],
        )

    for item, mg in zip(target_days, margin_results):
        if mg and mg.get("ok"):
            item["融資"] = mg["margin_chg_yi"]
            item["融資幅度"] = mg.get("margin_chg_pct", 0.0)
            item["融資餘額"] = mg["margin_yi"]
            item["維持率"] = mg.get("maint_ratio")
            item["融券"] = mg["short_chg_lots"]
            item["融券餘額"] = mg["short_lots"]
        elif item["ymd"] in fm_margin_map and fm_margin_map[item["ymd"]].get("ok"):
            fm = fm_margin_map[item["ymd"]]
            item["融資"] = fm["margin_chg_yi"]
            item["融資幅度"] = fm.get("margin_chg_pct", 0.0)
            item["融資餘額"] = fm["margin_yi"]
            item["維持率"] = None
            item["融券"] = fm.get("short_chg_lots", 0)
            item["融券餘額"] = fm.get("short_lots")
        else:
            item["融資"] = 0.0
            item["融資幅度"] = 0.0
            item["融資餘額"] = None
            item["維持率"] = None
            item["融券"] = 0
            item["融券餘額"] = None

    return out

def last_15_flows():
    now = datetime.now(TZ)
    phase = "pre" if now.time() < dtime(14, 45) else ("after_inst" if now.time() < dtime(20, 30) else "after_margin")
    slot_key = f"{now.strftime('%Y%m%d')}_{phase}"
    res = _last_15_flows_cached(slot_key)
    if not res:
        _last_15_flows_cached.clear()
    return res

def last_10_flows():
    return last_15_flows()[-10:]

TAIFEX_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": "https://www.taifex.com.tw/cht/3/futContractsDate",
    "Origin": "https://www.taifex.com.tw",
}

def _fetch_taifex_tx_single_day(ymd):
    q_date = f"{ymd[:4]}/{ymd[4:6]}/{ymd[6:8]}"
    try:
        r = requests.post(
            "https://www.taifex.com.tw/cht/3/futContractsDate",
            data={"queryType": "1", "doQuery": "1", "queryDate": q_date, "commodityId": "TXF"},
            headers=TAIFEX_HEADERS,
            timeout=8,
            verify=False,
        )
        if r.status_code != 200:
            return None
        html = r.text
        idx = html.find("外資及陸資")
        if idx == -1:
            return None
        sub = html[idx:idx + 4000]
        tr_end = sub.find("</tr>")
        if tr_end != -1:
            sub = sub[:tr_end]
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", sub, flags=re.S | re.I)
        nums = []
        for c in cells:
            clean_c = re.sub(r"<[^>]+>", "", c).strip()
            v = _parse_num(clean_c)
            if v is not None:
                nums.append(int(round(v)))
        if len(nums) >= 11:
            long_oi = nums[6]
            short_oi = nums[8]
            net_oi = nums[10]
            return {
                "ymd": ymd,
                "long_oi": long_oi,
                "short_oi": short_oi,
                "net_oi": net_oi,
                "net_short": -net_oi,
            }
    except Exception:
        pass
    return None

def _fetch_finmind_tx_oi(start_d, end_d):
    out = {}
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={
                "dataset": "TaiwanFuturesInstitutionalInvestors",
                "data_id": "TX",
                "start_date": start_d.strftime("%Y-%m-%d"),
                "end_date": end_d.strftime("%Y-%m-%d"),
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        ).json()
        for row in r.get("data", []):
            inv = str(row.get("institutional_investors", ""))
            if "外資" in inv:
                ymd = _norm_ymd(row.get("date", ""))
                if not ymd:
                    continue
                long_oi = int(_parse_num(row.get("long_open_interest_balance_volume")) or 0)
                short_oi = int(_parse_num(row.get("short_open_interest_balance_volume")) or 0)
                net_oi = long_oi - short_oi
                out[ymd] = {
                    "ymd": ymd,
                    "long_oi": long_oi,
                    "short_oi": short_oi,
                    "net_oi": net_oi,
                    "net_short": short_oi - long_oi,
                }
    except Exception:
        pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_taifex_fx_oi_cached(anchor_ymd):
    flows = last_15_flows()
    if not flows:
        return []
    need_days = flows[-11:] if len(flows) >= 11 else flows
    start_d = need_days[0]["dt"] - timedelta(days=5)
    end_d = need_days[-1]["dt"]

    by_ymd = {}
    try:
        r = requests.post(
            "https://www.taifex.com.tw/cht/3/futContractsDateDown",
            data={
                "queryStartDate": start_d.strftime("%Y/%m/%d"),
                "queryEndDate": end_d.strftime("%Y/%m/%d"),
                "commodityId": "TXF",
            },
            headers=TAIFEX_HEADERS,
            timeout=10,
            verify=False,
        )
        if r.status_code == 200 and len(r.content) > 80:
            txt = ""
            for enc in ("cp950", "utf-8-sig", "utf-8", "big5"):
                try:
                    cand = r.content.decode(enc)
                    if "外資" in cand:
                        txt = cand
                        break
                except Exception:
                    continue
            if not txt:
                txt = r.content.decode("cp950", errors="ignore")

            for row in csv.reader(io.StringIO(txt)):
                if len(row) >= 14 and "外資" in row[2] and ("臺股" in row[1] or "台股" in row[1] or "TX" in row[1]):
                    ymd = _norm_ymd(row[0])
                    if ymd:
                        long_oi = int(_parse_num(row[9]) or 0)
                        short_oi = int(_parse_num(row[11]) or 0)
                        net_oi = int(_parse_num(row[13]) or 0)
                        by_ymd[ymd] = {
                            "ymd": ymd,
                            "long_oi": long_oi,
                            "short_oi": short_oi,
                            "net_oi": net_oi,
                            "net_short": -net_oi,
                        }
    except Exception:
        pass

    missing_ymds = [x["ymd"] for x in need_days if x["ymd"] not in by_ymd]
    if missing_ymds:
        fm_map = _fetch_finmind_tx_oi(start_d, end_d)
        for ymd, info in fm_map.items():
            if ymd not in by_ymd:
                by_ymd[ymd] = info

    missing_ymds = [x["ymd"] for x in need_days if x["ymd"] not in by_ymd]
    if missing_ymds:
        with ThreadPoolExecutor(max_workers=5) as ex:
            fetched = list(ex.map(_fetch_taifex_tx_single_day, missing_ymds))
        for ymd, res in zip(missing_ymds, fetched):
            if res:
                by_ymd[ymd] = res

    ordered = []
    for x in need_days:
        ymd = x["ymd"]
        info = by_ymd.get(ymd)
        if info:
            ordered.append({
                "ymd": ymd,
                "d": x["d"],
                "dt": x["dt"],
                "net_short": info["net_short"],
                "short_oi": info["short_oi"],
                "net_oi": info["net_oi"],
            })
        else:
            ordered.append({
                "ymd": ymd,
                "d": x["d"],
                "dt": x["dt"],
                "net_short": None,
                "short_oi": None,
                "net_oi": None,
            })

    for i in range(len(ordered)):
        cur_ns = ordered[i]["net_short"]
        prev_ns = ordered[i - 1]["net_short"] if i > 0 else None
        if cur_ns is not None and prev_ns is not None:
            ordered[i]["chg"] = cur_ns - prev_ns
        else:
            ordered[i]["chg"] = 0

    return ordered[-10:]

def last_10_taifex_fx_oi():
    flows = last_15_flows()
    anchor = flows[-1]["ymd"] if flows else datetime.now(TZ).strftime("%Y%m%d")
    res = _fetch_taifex_fx_oi_cached(anchor)
    if res and all(x.get("net_short") is None for x in res):
        _fetch_taifex_fx_oi_cached.clear()
    return res

@st.cache_data(ttl=86400, show_spinner=False)
def tw_holidays():
    try:
        r = requests.get("https://openapi.twse.com.tw/v1/holidaySchedule/holidaySchedule", timeout=8, verify=False)
        if r.status_code != 200:
            raise ValueError("API Error")
        out = {}
        for row in r.json():
            name = str(row.get("Name", ""))
            desc = str(row.get("Description", ""))
            if "開始交易" in name or "最後交易" in name or "開始交易" in desc or "最後交易" in desc:
                continue
            d_str = str(row.get("Date", "")).strip().replace("-", "").replace("/", "")
            if len(d_str) == 8 and d_str.isdigit():
                y, m, d = int(d_str[:4]), int(d_str[4:6]), int(d_str[6:8])
                out[date(y, m, d)] = name or desc or "國定休市日"
        return out
    except Exception:
        raise ValueError("Fetch failed")

def is_tw_trading_day(d):
    if d.weekday() >= 5:
        return False, "週末休市"
    try:
        hol = tw_holidays()
        if d in hol:
            return False, f"國定休市（{hol[d]}）"
    except Exception:
        pass
    return True, "正常交易日"

def future_trading_days(after, k):
    hol, ok = {}, True
    try:
        hol = tw_holidays()
    except Exception:
        ok = False
    days, skipped, d = [], {}, after
    while len(days) < k:
        d += timedelta(days=1)
        if d.weekday() >= 5:
            continue
        if d in hol:
            skipped[d] = hol[d]
            continue
        days.append(d)
    return days, skipped, ok

WD = "一二三四五六日"
def fmt_d(d):
    return f"{d:%m/%d}（週{WD[d.weekday()]}）"

# ───────────────────────── 圖表與切換模組 (TradingView) ─────────────────────────
LW = '<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>'
BASE = LW + (
    '<style>html,body{margin:0;background:#000;font-family:-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif}'
    '#w{position:relative;min-height:260px}#c{width:100%}#cv{position:absolute;left:0;top:0;pointer-events:none}'
    '#lg{position:absolute;left:12px;top:8px;z-index:5;font-size:13px;line-height:1.7;color:#cfcfd8;pointer-events:none;text-shadow:0 0 5px #000;max-width:52%}'
    '#chartTools{position:absolute;top:8px;right:84px;z-index:12;display:flex;align-items:center;justify-content:flex-end;gap:7px;max-width:calc(100% - 108px);flex-wrap:wrap;box-sizing:border-box}'
    '#status{position:absolute;right:84px;top:46px;z-index:7;padding:5px 9px;border-radius:7px;background:rgba(25,25,32,.94);border:1px solid #454552;color:#e5e7eb;font-size:11px;font-weight:800;max-width:min(44%,520px);text-align:right;line-height:1.35;pointer-events:none;white-space:normal;box-sizing:border-box}'
    '#status.status-live{border-color:rgba(34,197,94,.65);color:#86efac}#status.status-pending{border-color:rgba(250,204,21,.5);color:#fde68a}#status.status-off{border-color:#52525b;color:#d4d4d8}'
    '#measureToolbar,#trendToolbar{position:static;display:flex;gap:6px;align-items:center;flex:0 0 auto;min-width:0}'
    '#measureToolbar{display:none}'
    '#measureToolbar button,#trendToolbar button{height:30px;box-sizing:border-box;border:1px solid #626273;background:rgba(24,24,32,.96);color:#f8fafc;border-radius:7px;padding:0 10px;font-size:11px;font-weight:800;white-space:nowrap;cursor:pointer}'
    '#measureToolbar button.active,#trendToolbar button.active{background:#fbbf24;color:#171717;border-color:#fbbf24}'
    '#trendToolbar button:disabled{opacity:.35;cursor:not-allowed}'
    '#trendClear:disabled{display:none}'
    '#trendHint{display:none}'
    '#measureResult{display:none;position:absolute;right:84px;top:46px;z-index:8;max-width:min(310px,44%);background:rgba(17,17,24,.96);border:1px solid #55556a;border-radius:8px;padding:8px 10px;color:#f8fafc;font-size:11px;line-height:1.55;pointer-events:none;box-sizing:border-box}'
    '@media(max-width:700px){#chartTools{right:70px;max-width:calc(100% - 82px);gap:4px}#measureToolbar button,#trendToolbar button{height:28px;padding:0 7px;font-size:10px}#status,#measureResult{right:70px;max-width:calc(100% - 90px)}}'
    '#trendLayer{position:absolute;left:0;top:0;z-index:6;overflow:visible;pointer-events:none}'
    '.trend-hit{stroke:transparent;stroke-width:14;fill:none;pointer-events:stroke;cursor:move}'
    '.trend-visible{fill:none;stroke-width:2.2;pointer-events:none}'
    '.trend-handle{fill:#111018;stroke:#FFC83D;stroke-width:2.2;cursor:grab;pointer-events:all}'
    '.trend-delete{fill:#7f1d1d;stroke:#fecaca;stroke-width:1;cursor:pointer;pointer-events:all}'
    '.trend-delete-text{fill:#fff;font-size:11px;font-weight:900;text-anchor:middle;dominant-baseline:central;pointer-events:none}'
    '</style><div id="w"><div id="c"></div><canvas id="cv"></canvas><div id="lg"></div><div id="status"></div><div id="chartTools"><div id="trendToolbar"><button id="trendToggle" title="兩點畫趨勢線，可拖曳整條線或端點">／ 趨勢線</button><button id="trendClear" disabled>清除線段</button><span id="trendHint">可畫線、拖曳端點或整條移動</span></div><div id="measureToolbar"><button id="measureToggle" title="點選兩根 K 棒比較價格與漲跌幅">📏 測量K棒</button><button id="measureReset">重設</button></div></div><div id="measureResult"></div><svg id="trendLayer"></svg></div><script>'
    'const UP="#ff4d5a",DN="#22c55e",H=__H__,el=document.getElementById("c"),lg=document.getElementById("lg"),D=__DATA__;'
    'const pad=n=>String(n).padStart(2,"0"),f2=x=>x.toLocaleString("en",{minimumFractionDigits:2,maximumFractionDigits:2});'
    'const big=v=>v>=1e8?(v/1e8).toFixed(1)+"億":v>=1e4?(v/1e4).toFixed(0)+"萬":v;'
    'const fmtAmt=v=>v>=1e12?(v/1e12).toFixed(2)+"兆":Math.round(v/1e8).toLocaleString("en")+"億";'
    'let chart;el.style.height=H+"px";document.getElementById("w").style.height=H+"px";'
    'const mk=o=>LightweightCharts.createChart(el,Object.assign({width:el.clientWidth,height:H,'
    'layout:{background:{color:"#000"},textColor:"#9a9aa6",fontSize:12},'
    'localization:{dateFormat:"yyyy/MM/dd"},'
    'grid:{vertLines:{color:"rgba(255,255,255,.04)"},horzLines:{color:"rgba(255,255,255,.04)"}},'
    'crosshair:{mode:0,vertLine:{style:2,width:1,color:"rgba(255,255,255,.4)",labelBackgroundColor:"#3b3b46"},'
    'horzLine:{style:2,width:1,color:"rgba(255,255,255,.4)",labelBackgroundColor:"#3b3b46"}},'
    'handleScroll:{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:true},'
    'handleScale:{mouseWheel:true,pinch:true,axisPressedMouseMove:{time:true,price:true},axisDoubleClickReset:true},'
    'rightPriceScale:{borderColor:"#1f1f26",autoScale:true,alignLabels:true,scaleMargins:{top:.08,bottom:.08}},'
    'timeScale:{borderColor:"#1f1f26",rightOffset:3,fixLeftEdge:false,fixRightEdge:false,lockVisibleTimeRangeOnResize:false}},o));'
    'const tkey=t=>typeof t==="string"?t:(t&&t.year?t.year+"-"+pad(t.month)+"-"+pad(t.day):t);'
    'let _resizeTimer;addEventListener("resize",()=>{clearTimeout(_resizeTimer);_resizeTimer=setTimeout(()=>{if(chart)chart.applyOptions({width:el.clientWidth,height:H});window.redraw&&redraw();const svg=document.getElementById("trendLayer");if(svg)svg.dispatchEvent(new Event("chartresize"));},40)});'
)

TREND_DRAW_JS = r"""(function initTrendDrawing() {
  const svg = document.getElementById('trendLayer');
  const toggle = document.getElementById('trendToggle');
  const clear = document.getElementById('trendClear');
  const hint = document.getElementById('trendHint');
  if (!svg || !toggle || !clear || !hint || !chart || !el) return;

  const priceSeries = __TREND_SERIES__;
  if (!priceSeries || typeof priceSeries.priceToCoordinate !== 'function') return;

  let active = false, draft = null, drag = null, ignoreClick = false, seq = 1;
  const drawings = [];
  const fmt = n => Number(n).toFixed(2);
  const esc = n => Number.isFinite(n) ? String(Math.round(n * 10000) / 10000) : '0';

  function pointFromEvent(e) {
    const r = el.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    const logical = chart.timeScale().coordinateToLogical(x);
    const price = priceSeries.coordinateToPrice(y);
    if (logical == null || price == null || !Number.isFinite(logical) || !Number.isFinite(price)) return null;
    return { logical, price: Math.round(price * 100) / 100 };
  }

  function coords(item) {
    const x1 = chart.timeScale().logicalToCoordinate(item.l1);
    const x2 = chart.timeScale().logicalToCoordinate(item.l2);
    const y1 = priceSeries.priceToCoordinate(item.p1);
    const y2 = priceSeries.priceToCoordinate(item.p2);
    if ([x1,x2,y1,y2].some(v => v == null || !Number.isFinite(v))) return null;
    return { x1, x2, y1, y2 };
  }

  function render() {
    const w = Math.max(1, el.clientWidth), h = Math.max(1, el.clientHeight);
    svg.setAttribute('width', w); svg.setAttribute('height', h);
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.style.pointerEvents = active ? 'auto' : 'none';
    let out = active ? `<rect x="0" y="0" width="${w}" height="${h}" fill="transparent" pointer-events="all"/>` : '';
    for (const item of drawings) {
      const c = coords(item); if (!c) continue;
      const color = item.p2 >= item.p1 ? '#ff4d5a' : '#22c55e';
      const mx = (c.x1 + c.x2) / 2, my = (c.y1 + c.y2) / 2;
      out += `<line class="trend-hit" x1="${esc(c.x1)}" y1="${esc(c.y1)}" x2="${esc(c.x2)}" y2="${esc(c.y2)}" data-trend-id="${item.id}" data-trend-part="move"/>`;
      out += `<line class="trend-visible" stroke="${color}" x1="${esc(c.x1)}" y1="${esc(c.y1)}" x2="${esc(c.x2)}" y2="${esc(c.y2)}"/>`;
      out += `<circle class="trend-handle" cx="${esc(c.x1)}" cy="${esc(c.y1)}" r="5.5" data-trend-id="${item.id}" data-trend-part="p1"/>`;
      out += `<circle class="trend-handle" cx="${esc(c.x2)}" cy="${esc(c.y2)}" r="5.5" data-trend-id="${item.id}" data-trend-part="p2"/>`;
      out += `<circle class="trend-delete" cx="${esc(c.x2 + 13)}" cy="${esc(c.y2 - 13)}" r="8" data-trend-id="${item.id}" data-trend-part="delete"/><text class="trend-delete-text" x="${esc(c.x2 + 13)}" y="${esc(c.y2 - 13)}">×</text>`;
      out += `<text x="${esc(mx)}" y="${esc(my - 8)}" fill="${color}" font-size="10" text-anchor="middle" stroke="#000" stroke-width="3" paint-order="stroke">${fmt(item.p2 - item.p1)}</text>`;
    }
    if (draft) {
      const c = coords(draft);
      if (c) {
        out += `<line x1="${esc(c.x1)}" y1="${esc(c.y1)}" x2="${esc(c.x2)}" y2="${esc(c.y2)}" stroke="#FFC83D" stroke-width="2" stroke-dasharray="6 4" pointer-events="none"/>`;
        out += `<circle cx="${esc(c.x1)}" cy="${esc(c.y1)}" r="6" fill="#FFC83D" stroke="#fff" stroke-width="1.5" pointer-events="none"/>`;
        out += `<circle cx="${esc(c.x2)}" cy="${esc(c.y2)}" r="4" fill="#111018" stroke="#FFC83D" stroke-width="1.8" pointer-events="none"/>`;
      }
    }
    svg.innerHTML = out;
    clear.disabled = drawings.length === 0;
    toggle.classList.toggle('active', active);
    toggle.textContent = active ? '✓ 畫線中' : '／ 趨勢線';
    if (active) hint.textContent = draft ? '起點已標記：移動滑鼠預覽，點第二下完成；Esc 取消' : '請點第一下設定起點，再移動滑鼠預覽';
    else hint.textContent = drawings.length ? `已畫 ${drawings.length} 條｜拖曳端點調整、拖線身移動` : '可畫線、拖曳端點或整條移動';
  }

  toggle.addEventListener('click', () => {
    active = !active; draft = null; drag = null; render();
  });
  clear.addEventListener('click', () => { drawings.length = 0; draft = null; render(); });

  svg.addEventListener('pointerdown', e => {
    const hit = e.target.closest('[data-trend-part]');
    if (hit) {
      const id = Number(hit.getAttribute('data-trend-id'));
      const part = hit.getAttribute('data-trend-part');
      if (part === 'delete') {
        e.preventDefault(); e.stopPropagation();
        const i = drawings.findIndex(x => x.id === id); if (i >= 0) drawings.splice(i, 1);
        render(); ignoreClick = true; setTimeout(() => { ignoreClick = false; }, 0); return;
      }
      if (!active) {
        const item = drawings.find(x => x.id === id), pt = pointFromEvent(e);
        if (item && pt) {
          e.preventDefault(); e.stopPropagation();
          drag = { id, part, start: pt, original: { ...item } };
          try { svg.setPointerCapture(e.pointerId); } catch (_) {}
          return;
        }
      }
    }
  });

  svg.addEventListener('pointermove', e => {
    const pt = pointFromEvent(e);
    if (drag && pt) {
      const item = drawings.find(x => x.id === drag.id); if (!item) return;
      if (drag.part === 'p1') { item.l1 = pt.logical; item.p1 = pt.price; }
      else if (drag.part === 'p2') { item.l2 = pt.logical; item.p2 = pt.price; }
      else if (drag.part === 'move') {
        const dl = pt.logical - drag.start.logical, dp = pt.price - drag.start.price, o = drag.original;
        item.l1 = o.l1 + dl; item.l2 = o.l2 + dl;
        item.p1 = o.p1 + dp; item.p2 = o.p2 + dp;
      }
      render();
    } else if (active && draft && pt) {
      draft.l2 = pt.logical; draft.p2 = pt.price; render();
    }
  });

  svg.addEventListener('pointerup', () => { if (drag) { drag = null; ignoreClick = true; setTimeout(() => { ignoreClick = false; }, 0); render(); } });
  svg.addEventListener('pointercancel', () => { drag = null; render(); });
  svg.addEventListener('click', e => {
    if (ignoreClick) { ignoreClick = false; return; }
    if (!active) return;
    if (e.target.closest('[data-trend-part="delete"]')) return;
    const pt = pointFromEvent(e); if (!pt) return;
    if (!draft) {
      draft = { l1: pt.logical, p1: pt.price, l2: pt.logical, p2: pt.price };
    } else {
      if (Math.abs(draft.l2 - draft.l1) < 0.05 && Math.abs(draft.p2 - draft.p1) < 0.005) {
        draft.l2 = pt.logical; draft.p2 = pt.price;
      } else {
        drawings.push({ id: seq++, ...draft }); draft = null; active = false;
      }
    }
    render();
  });

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && active) { active = false; draft = null; drag = null; render(); }
  });
  chart.timeScale().subscribeVisibleLogicalRangeChange(render);

  let redrawFrame = 0, chartPointerDown = false;
  const scheduleTrendRender = () => {
    if (redrawFrame) return;
    redrawFrame = requestAnimationFrame(() => { redrawFrame = 0; render(); });
  };
  window.addEventListener('pointerdown', e => {
    if (el.contains(e.target)) chartPointerDown = true;
  }, true);
  window.addEventListener('pointermove', e => {
    if (chartPointerDown && e.buttons !== 0) scheduleTrendRender();
  }, true);
  window.addEventListener('pointerup', () => {
    if (chartPointerDown) { chartPointerDown = false; scheduleTrendRender(); }
  }, true);
  window.addEventListener('pointercancel', () => {
    chartPointerDown = false; scheduleTrendRender();
  }, true);
  window.addEventListener('mousemove', e => {
    if (e.buttons !== 0 && el.matches(':hover')) scheduleTrendRender();
  }, true);
  window.addEventListener('mouseup', scheduleTrendRender, true);
  el.addEventListener('wheel', scheduleTrendRender, { passive: true });
  chart.subscribeCrosshairMove(scheduleTrendRender);
  window.addEventListener('resize', () => requestAnimationFrame(render));
  svg.addEventListener('chartresize', () => requestAnimationFrame(render));
  render();
})();"""

DAILY_JS = (
    'chart=mk({timeScale:{borderColor:"#1f1f26",rightOffset:3}});const n=D.k.length;'
    'const cs=chart.addCandlestickSeries({upColor:UP,downColor:DN,borderUpColor:UP,borderDownColor:DN,wickUpColor:UP,wickDownColor:DN});'
    'cs.setData(D.k);cs.priceScale().applyOptions({scaleMargins:{top:.1,bottom:.22}});'
    'const baseMarkers=(D.mk||[]).slice();if(baseMarkers.length){cs.setMarkers(baseMarkers);}'
    'const measureToolbar=document.getElementById("measureToolbar"),measureResult=document.getElementById("measureResult"),measureToggle=document.getElementById("measureToggle"),measureReset=document.getElementById("measureReset");'
    'measureToolbar.style.display="flex";let measureMode=false,measurePoints=[];'
    'function refreshMeasureMarkers(){const extra=measurePoints.map((p,i)=>({time:p.time,position:"aboveBar",color:i===0?"#fbbf24":"#38bdf8",shape:"circle",text:i===0?"A":"B"}));cs.setMarkers([...baseMarkers,...extra].sort((a,b)=>String(a.time).localeCompare(String(b.time))));}'
    'function refreshMeasureResult(){measureResult.style.display=measurePoints.length?"block":"none";if(!measurePoints.length){measureResult.innerHTML="";return;}const a=measurePoints[0];if(measurePoints.length===1){measureResult.innerHTML=`<b style="color:#fbbf24">A 點</b> ${a.time}｜收盤 ${f2(a.price)}<br>再點選第二根 K 棒設定 B 點。`;return;}const b=measurePoints[1],diff=b.price-a.price,pct=a.price?(diff/a.price*100):0,clr=diff>=0?UP:DN,sign=diff>=0?"+":"",bars=Math.abs(b.index-a.index);measureResult.innerHTML=`<b style="color:#fbbf24">A</b> ${a.time}｜${f2(a.price)}<br><b style="color:#38bdf8">B</b> ${b.time}｜${f2(b.price)}<br><b style="color:${clr}">價差 ${sign}${f2(diff)}｜漲跌幅 ${sign}${pct.toFixed(2)}%</b><br>相隔 ${bars} 根 K 棒（以收盤價計算）`;}'
    'measureToggle.addEventListener("click",()=>{measureMode=!measureMode;if(measureMode){measurePoints=[];refreshMeasureMarkers();refreshMeasureResult();measureToggle.classList.add("active");measureToggle.textContent="量測中：點選 A、B";}else{measureToggle.classList.remove("active");measureToggle.textContent="📏 測量K棒";}});'
    'measureReset.addEventListener("click",()=>{measurePoints=[];measureMode=false;measureToggle.classList.remove("active");measureToggle.textContent="📏 測量K棒";refreshMeasureMarkers();refreshMeasureResult();});'
    'chart.subscribeClick(param=>{if(!measureMode||!param.time)return;const tk=tkey(param.time);const bar=param.seriesData&&param.seriesData.get(cs);if(!bar||!idx.hasOwnProperty(tk))return;const i=idx[tk];if(measurePoints.length>=2)measurePoints=[];measurePoints.push({time:String(tk),price:Number(bar.close),index:i});refreshMeasureMarkers();refreshMeasureResult();if(measurePoints.length===2){measureMode=false;measureToggle.classList.remove("active");measureToggle.textContent="📏 再次量測";}});'
    'const vs=chart.addHistogramSeries({priceFormat:{type:"volume"},priceScaleId:"v",lastValueVisible:false,priceLineVisible:false});'
    'vs.setData(D.k.map((b,i)=>{const p=i?D.k[i-1].close:b.open;return{time:b.time,value:D.v[i],color:b.close>=p?"rgba(255,77,90,.55)":"rgba(34,197,94,.55)"}}));'
    'chart.priceScale("v").applyOptions({scaleMargins:{top:.82,bottom:0}});'
    'const C={5:"#fbbf24",10:"#60a5fa",20:"#c084fc",60:"#34d399",240:"#f472b6"};'
    'for(const p in C){const s=chart.addLineSeries({color:C[p],lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});'
    's.setData(D.k.map((b,i)=>({time:b.time,value:D.m[p][i]})).filter(x=>x.value!=null))}'
    'chart.timeScale().setVisibleLogicalRange({from:Math.max(0,n-90),to:n+2});'
    'const idx={};D.k.forEach((b,i)=>idx[b.time]=i);'
    'function show(t,hoverBar){const i=(t in idx)?idx[t]:n-1,base=D.k[i],b=hoverBar?Object.assign({},base,hoverBar):base,p=i?D.k[i-1].close:b.open,ch=b.close-p,pc=p?ch/p*100:0,c=ch>=0?UP:DN,s=ch>=0?"+":"";'
    'const vStr=D.isAmt?("成交金額 "+fmtAmt(D.v[i])):("量 "+big(D.v[i]));'
    'lg.innerHTML=`<b style="color:#fff">${b.time.replace(/-/g,"/")}</b> 開 ${f2(b.open)} 高 ${f2(b.high)} 低 ${f2(b.low)} 收 <b style="color:${c}">${f2(b.close)}</b> <span style="color:${c}">${s}${f2(ch)} (${s}${pc.toFixed(2)}%)</span> ${vStr}<br>`+'
    'Object.keys(C).map(k=>`<span style="color:${C[k]}">MA${k} ${D.m[k][i]==null?"--":f2(D.m[k][i])}</span>`).join(" ")}'
    'chart.subscribeCrosshairMove(q=>{if(!q||!q.time)return;const tk=tkey(q.time),bar=q.seriesData&&q.seriesData.get(cs);if(tk in idx)show(tk,bar||null)});show();</script>'
)

DAILY_LINE_JS = (
    'chart=mk({timeScale:{borderColor:"#1f1f26",rightOffset:3}});const n=D.k.length;'
    'const ls=chart.addAreaSeries({lineColor:"#60a5fa",topColor:"rgba(96,165,250,.28)",bottomColor:"rgba(96,165,250,.02)",lineWidth:2,priceLineVisible:true,lastValueVisible:true});'
    'ls.setData(D.k.map(b=>({time:b.time,value:b.close})));'
    'ls.priceScale().applyOptions({scaleMargins:{top:.12,bottom:.12}});'
    'chart.timeScale().setVisibleLogicalRange({from:Math.max(0,n-120),to:n+2});'
    'const idx={};D.k.forEach((b,i)=>idx[b.time]=i);'
    'function show(t){const i=(t in idx)?idx[t]:n-1,b=D.k[i],p=i?D.k[i-1].close:b.open,ch=b.close-p,pc=p?ch/p*100:0,c=ch>=0?DN:UP,s=ch>=0?"+":"";'
    'lg.innerHTML=`<b style="color:#fff">${b.time.replace(/-/g,"/")}</b> 收盤 <b style="color:${c}">${f2(b.close)}</b> <span style="color:${c}">${s}${f2(ch)} (${s}${pc.toFixed(2)}%)</span> ｜ 高 ${f2(b.high)} 低 ${f2(b.low)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

INTRA_JS = (
    'chart=mk({handleScroll:false,handleScale:false,'
    'localization:{timeFormatter:t=>{if(typeof t==="number"){const d=new Date(t*1000);return pad(d.getUTCHours())+":"+pad(d.getUTCMinutes())}return String(t)}},'
    'timeScale:{visible:true,borderColor:"#1f1f26",timeVisible:true,secondsVisible:false,fixLeftEdge:true,fixRightEdge:true,rightOffset:0,'
    'tickMarkFormatter:t=>{if(typeof t==="number"){const d=new Date(t*1000);return pad(d.getUTCHours())+":"+pad(d.getUTCMinutes())}return String(t)}},'
    'rightPriceScale:{borderColor:"#1f1f26",scaleMargins:{top:.08,bottom:.08}}});'
    'const s=chart.addBaselineSeries({baseValue:{type:"price",price:0},topLineColor:UP,topFillColor1:"rgba(255,77,90,.38)",topFillColor2:"rgba(255,77,90,.03)",'
    'bottomLineColor:DN,bottomFillColor1:"rgba(34,197,94,.03)",bottomFillColor2:"rgba(34,197,94,.38)",lineWidth:2,priceLineVisible:false,'
    'priceFormat:{type:"custom",minMove:__MM__,formatter:v=>(D.prev+v).toLocaleString("en",{minimumFractionDigits:__DEC__,maximumFractionDigits:__DEC__})},'
    'autoscaleInfoProvider:o=>{const r=o();if(!r||!r.priceRange)return{priceRange:{minValue:-__FLOOR__,maxValue:__FLOOR__}};'
    'let hi=Math.max(r.priceRange.maxValue,0),lo=Math.min(r.priceRange.minValue,0),sp=hi-lo;'
    'if(sp<__FLOOR__){const mid=(hi+lo)/2;hi=mid+__FLOOR__/2;lo=mid-__FLOOR__/2;sp=__FLOOR__;}'
    'const padY=sp*0.08;return{priceRange:{minValue:lo-padY,maxValue:hi+padY}}}});'
    'const have={};D.pts.forEach(p=>have[p[0]]=p);'
    'const fullMap=new Map();'
    'for(let ts=D.startTs;ts<=D.endTs;ts+=D.step){fullMap.set(ts,have[ts]?{time:ts,value:have[ts][1]}:{time:ts});}'
    'D.pts.forEach(p=>{if(!fullMap.has(p[0]))fullMap.set(p[0],{time:p[0],value:p[1]});});'
    'const fullData=Array.from(fullMap.values()).sort((a,b)=>a.time-b.time);'
    's.setData(fullData);'
    's.createPriceLine({price:0,color:"rgba(255,255,255,.6)",lineWidth:1,lineStyle:2,axisLabelVisible:true,title:"昨收 "+f2(D.prev)});'
    'chart.timeScale().fitContent();'
    'const statusEl=document.getElementById("status");if(statusEl){statusEl.textContent=D.status||"行情狀態未提供";statusEl.className="status-"+(D.statusClass||"off");}'
    'window.redraw=()=>{chart.timeScale().fitContent()};'
    'setTimeout(()=>chart.timeScale().fitContent(),80);'
    'function show(t){const p=have[t]||D.pts[D.pts.length-1];if(!p){lg.textContent="尚無資料";return}'
    'const ch=p[1],pc=ch/D.prev*100,c=ch>=0?UP:DN,sg=ch>=0?"+":"",d=new Date(p[0]*1000);'
    'lg.innerHTML=`<b style="color:#fff">${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}</b> 價格 <b style="color:${c}">${f2(p[2])}</b> <span style="color:${c}">${sg}${f2(ch)} (${sg}${pc.toFixed(2)}%)</span> 昨收 ${f2(D.prev)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

FX_INTRA_JS = (
    'const twParts=ts=>{const d=new Date((ts+28800)*1000);return{day:pad(d.getUTCMonth()+1)+"/"+pad(d.getUTCDate()),hm:pad(d.getUTCHours())+":"+pad(d.getUTCMinutes())};};'
    'const baseDay=twParts(D.startTs).day;'
    'const ptMap=new Map();D.pts.forEach(p=>{if(p[0]>=D.startTs&&p[0]<=D.endTs)ptMap.set(p[0],p);});'
    'const sortedPts=Array.from(ptMap.values()).sort((a,b)=>a[0]-b[0]);'
    'const seriesData=[];'
    'if(!ptMap.has(D.startTs))seriesData.push({time:D.startTs});'
    'sortedPts.forEach(p=>seriesData.push({time:p[0],value:p[2]}));'
    'if(D.endTs>D.startTs&&!ptMap.has(D.endTs))seriesData.push({time:D.endTs});'
    'seriesData.sort((a,b)=>a.time-b.time);'
    'const firstNextObj=seriesData.find(x=>twParts(x.time).day!==baseDay);'
    'const firstNextDayTs=firstNextObj?firstNextObj.time:null;'
    'const fmtCrossTW=ts=>{const p=twParts(ts);return p.day===baseDay?p.hm:(p.day+" "+p.hm);};'
    'const fmtTickTW=ts=>{const p=twParts(ts);if(p.day===baseDay)return p.hm;return(ts===firstNextDayTs||p.hm==="00:00")?(p.day+" "+p.hm):p.hm;};'
    'chart=mk({handleScroll:false,handleScale:false,'
    'localization:{timeFormatter:t=>typeof t==="number"?fmtCrossTW(t):String(t)},'
    'timeScale:{visible:true,borderColor:"#1f1f26",timeVisible:true,secondsVisible:false,fixLeftEdge:true,fixRightEdge:true,rightOffset:0,'
    'tickMarkFormatter:t=>typeof t==="number"?fmtTickTW(t):String(t)},'
    'rightPriceScale:{borderColor:"#1f1f26",scaleMargins:{top:.12,bottom:.12}}});'
    'const fxUp=DN,fxDn=UP,fmt={type:"price",precision:4,minMove:.0001};'
    'const fx=chart.addBaselineSeries({baseValue:{type:"price",price:D.base},topLineColor:fxUp,'
    'topFillColor1:"rgba(34,197,94,.03)",topFillColor2:"rgba(34,197,94,.30)",'
    'bottomLineColor:fxDn,bottomFillColor1:"rgba(255,77,90,.30)",bottomFillColor2:"rgba(255,77,90,.03)",'
    'lineWidth:2,priceLineVisible:false,lastValueVisible:true,priceFormat:fmt});'
    'fx.setData(seriesData);'
    'fx.createPriceLine({price:D.base,color:"rgba(255,255,255,.58)",lineWidth:1,lineStyle:2,axisLabelVisible:true,title:"觀察基準 "+D.base.toFixed(4)});'
    'if(D.closePx!=null)fx.createPriceLine({price:D.closePx,color:"#facc15",lineWidth:2,lineStyle:2,axisLabelVisible:true,title:D.closeLabel+" "+D.closePx.toFixed(4)});'
    'const setWindow=()=>{try{chart.timeScale().setVisibleRange({from:D.startTs,to:D.endTs});}catch(e){chart.timeScale().fitContent();}};'
    'setWindow();requestAnimationFrame(setWindow);setTimeout(setWindow,120);'
    'window.redraw=setWindow;'
    'const statusEl=document.getElementById("status");if(statusEl){statusEl.textContent=D.status||"固定觀察窗";statusEl.className="status-"+(D.statusClass||"off");}'
    'function nearestAt(t){if(!sortedPts.length)return null;let lo=0,hi=sortedPts.length-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(sortedPts[mid][0]<=t)lo=mid;else hi=mid-1;}return sortedPts[lo][0]<=t?sortedPts[lo]:sortedPts[0];}'
    'function show(t){const p=nearestAt(t);if(!p){lg.textContent="尚無可用匯率報價｜沿用最近交易時段";return;}'
    'const dt=fmtCrossTW(p[0]),delta=p[2]-D.base,clr=delta>=0?fxUp:fxDn,sg=delta>=0?"+":"",pc=D.base?delta/D.base*100:0;'
    'lg.innerHTML=`<b style="color:${clr}">${dt}</b> USD/TWD <b>${Number(p[2]).toFixed(4)}</b> <span style="color:${clr}">${sg}${delta.toFixed(4)} (${sg}${pc.toFixed(2)}%)</span>｜基準 ${Number(D.base).toFixed(4)}<br><span style="color:#6ee7a1">綠＝台幣貶值／台股偏空</span>；<span style="color:#ff7b86">紅＝台幣升值／台股偏多</span>`;}'
    'chart.subscribeCrosshairMove(q=>{if(q&&q.time!=null)show(tkey(q.time));});show(sortedPts.length?sortedPts[sortedPts.length-1][0]:D.startTs);'
    '</script>'
)

def _normalize_daily_frame(df):
    """將日線索引統一成台北時區的日期，並排序／去重，避免時區偏移造成 K 棒日期錯位。"""
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df.copy()
    d = df.copy()
    idx = pd.DatetimeIndex(d.index)
    if idx.tz is not None:
        idx = idx.tz_convert(TZ).tz_localize(None)
    d.index = idx.normalize()
    return d[~d.index.duplicated(keep="last")].sort_index()

def _merge_latest_intraday_into_daily(daily, intraday, min_bars=1, update_volume=True):
    """用最近可用的分時 OHLCV 補齊或更新日線最後交易日，避免日線停在前一交易日。"""
    d = _normalize_daily_frame(daily)
    if intraday is None or intraday.empty:
        return d
    x = intraday.copy()
    idx = pd.DatetimeIndex(x.index)
    if idx.tz is not None:
        idx = idx.tz_convert(TZ).tz_localize(None)
    x.index = idx
    x = x[~x.index.duplicated(keep="last")].sort_index()
    if d.empty:
        cutoff = x.index.max().normalize() - pd.Timedelta(days=5)
    else:
        cutoff = d.index.max()
    for day, g in x.groupby(x.index.normalize(), sort=True):
        if day < cutoff or len(g) < int(min_bars):
            continue
        o = float(g["Open"].dropna().iloc[0]) if g["Open"].notna().any() else float(g["Close"].iloc[0])
        h = float(g["High"].max()) if "High" in g and g["High"].notna().any() else max(o, float(g["Close"].max()))
        l = float(g["Low"].min()) if "Low" in g and g["Low"].notna().any() else min(o, float(g["Close"].min()))
        c = float(g["Close"].dropna().iloc[-1])
        v = float(g["Volume"].fillna(0).sum()) if update_volume and "Volume" in g else 0.0
        if "Volume" not in d:
            d["Volume"] = 0.0
        d.loc[day, ["Open", "High", "Low", "Close"]] = [o, h, l, c]
        if update_volume:
            d.loc[day, "Volume"] = v
    return d.sort_index()

def daily_html(df, h=390, n=600, is_amount=False, markers=None):
    d = _normalize_daily_frame(df)
    if "Volume" not in d:
        d["Volume"] = 0
    for p in (5, 10, 20, 60, 240):
        d[f"MA{p}"] = d.Close.rolling(p).mean()
    d = d.tail(n)
    shown_dates = {i.strftime("%Y-%m-%d") for i in d.index}
    mk_list = [m for m in (markers or []) if m.get("time") in shown_dates]
    k = [dict(time=i.strftime("%Y-%m-%d"), open=round(float(r.Open), 2), high=round(float(r.High), 2),
              low=round(float(r.Low), 2), close=round(float(r.Close), 2)) for i, r in d.iterrows()]
    m = {p: [None if pd.isna(x) else round(float(x), 2) for x in d[f"MA{p}"]] for p in (5, 10, 20, 60, 240)}
    data = dict(k=k, v=[float(x) if pd.notna(x) else 0.0 for x in d.Volume], m=m, isAmt=is_amount, mk=mk_list)
    html = (BASE + DAILY_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))
    return html.rsplit('</script>', 1)[0] + TREND_DRAW_JS.replace('__TREND_SERIES__', 'cs') + '</script>'

def daily_line_html(df, h=390, n=600):
    d = _normalize_daily_frame(df).tail(n)
    k = [dict(time=i.strftime("%Y-%m-%d"), open=round(float(r.Open), 3), high=round(float(r.High), 3),
              low=round(float(r.Low), 3), close=round(float(r.Close), 3)) for i, r in d.iterrows()]
    data = dict(k=k)
    html = (BASE + DAILY_LINE_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))
    return html.rsplit('</script>', 1)[0] + TREND_DRAW_JS.replace('__TREND_SERIES__', 'ls') + '</script>'

def _latest_local_timestamp(d):
    if d is None or d.empty:
        return None
    ts = pd.Timestamp(d.index[-1])
    if ts.tzinfo is None:
        ts = TZ.localize(ts.to_pydatetime())
    else:
        ts = ts.tz_convert(TZ)
    return ts.to_pydatetime()

def taiwan_session_status(d):
    now = datetime.now(TZ)
    latest = _latest_local_timestamp(d)
    last_text = latest.strftime("%m/%d %H:%M") if latest else "無資料"

    if now.weekday() >= 5:
        return {"text": f"週末休市｜最近報價 {last_text}", "class": "off"}

    trading_day, day_reason = is_tw_trading_day(now.date())
    if not trading_day:
        return {"text": f"{day_reason}｜最近報價 {last_text}", "class": "off"}

    in_session = dtime(9, 0) <= now.time() <= dtime(13, 30)
    if in_session and latest and latest.date() == now.date():
        lag = max(0.0, (now - latest).total_seconds())
        if lag <= 15 * 60:
            return {"text": f"盤中交易中｜最新報價 {latest:%H:%M}", "class": "live"}
        return {"text": f"盤中時段｜資料更新較慢，最後報價 {last_text}", "class": "pending"}
    if in_session:
        return {"text": f"盤中時段｜尚未取得今日行情，最近資料 {last_text}", "class": "pending"}
    if now.time() < dtime(9, 0):
        return {"text": f"尚未開盤｜最近報價 {last_text}", "class": "off"}
    if now.time() > dtime(13, 30):
        if latest and latest.date() == now.date():
            return {"text": f"已收盤｜最後報價 {latest:%H:%M}", "class": "off"}
        return {"text": f"已過收盤時間｜今日行情未取得，最近資料 {last_text}", "class": "pending"}
    return {"text": f"休市時段｜最近報價 {last_text}", "class": "off"}

def intraday_html(d, prev, h=390, step=60, floor=20, dec=0, mm=1, start_hr=9, dur_min=270, grid_sec=1800, session_close=None, session_date=None):
    off = 8 * 3600
    d_clean = d.dropna(subset=["Close"]).sort_index()
    d_clean = d_clean[~d_clean.index.duplicated(keep="last")]
    pts, seen = [], set()
    for t, c in d_clean.Close.items():
        ts = int(t.timestamp()) + off
        if ts in seen:
            continue
        seen.add(ts)
        pts.append([ts, round(float(c) - float(prev), 4), round(float(c), 2)])
    ref_day = d_clean.index[-1].date() if not d_clean.empty else datetime.now(TZ).date()
    start_dt = TZ.localize(datetime.combine(ref_day, dtime(start_hr, 0)))
    end_dt = start_dt + timedelta(minutes=dur_min)
    now_tw = datetime.now(TZ)
    close_was_added = False
    close_day = pd.Timestamp(session_date).date() if session_date is not None else ref_day
    if (
        session_close is not None
        and close_day == ref_day
        and end_dt.time() == dtime(13, 30)
        and now_tw >= end_dt
    ):
        try:
            close_value = float(session_close)
            if np.isfinite(close_value) and close_value > 0:
                close_ts = int(end_dt.timestamp()) + off
                if not pts or close_ts > pts[-1][0]:
                    pts.append([close_ts, round(close_value - float(prev), 4), round(close_value, 2)])
                    close_was_added = True
        except (TypeError, ValueError):
            pass
    pts.sort(key=lambda x: x[0])
    status = taiwan_session_status(d_clean)
    status_text = status["text"] + ("｜13:30 官方收盤價已補齊" if close_was_added else "")
    data = dict(
        pts=pts, prev=float(prev),
        startTs=int(start_dt.timestamp()) + off,
        endTs=int(end_dt.timestamp()) + off,
        step=int(step),
        status=status_text, statusClass=status["class"],
    )
    js = INTRA_JS.replace("__FLOOR__", str(floor)).replace("__DEC__", str(dec)).replace("__MM__", str(mm))
    html = (BASE + js).replace("__H__", str(h)).replace("__DATA__", json.dumps(data, ensure_ascii=False))
    return html.rsplit('</script>', 1)[0] + TREND_DRAW_JS.replace('__TREND_SERIES__', 's') + '</script>'

def fx_intraday_html(d, h=390, daily=None):
    """顯示完整觀察時間窗；報價依真實 Unix 時間定位，未來空白時間保留在右側。"""
    d_clean = (d.dropna(subset=["Close"]).sort_index()
               if isinstance(d, pd.DataFrame) and "Close" in d.columns else pd.DataFrame())
    if not d_clean.empty:
        d_clean = d_clean[~d_clean.index.duplicated(keep="last")]

    start_raw = d.attrs.get("window_start") if isinstance(d, pd.DataFrame) else None
    end_raw = d.attrs.get("window_end") if isinstance(d, pd.DataFrame) else None
    if start_raw:
        start = pd.Timestamp(start_raw).to_pydatetime()
        start = TZ.localize(start) if start.tzinfo is None else start.astimezone(TZ)
    else:
        start, _ = _fx_window_bounds()
    if end_raw:
        end = pd.Timestamp(end_raw).to_pydatetime()
        end = TZ.localize(end) if end.tzinfo is None else end.astimezone(TZ)
    else:
        end = start + timedelta(hours=24)

    now = datetime.now(TZ)
    fallback = bool(d.attrs.get("window_fallback", False)) if isinstance(d, pd.DataFrame) else False

    if d_clean.empty and daily is not None and not daily.empty:
        daily_local = _normalize_daily_frame(daily)
        last_day = daily_local.index[-1].date()
        last_close = float(daily_local["Close"].iloc[-1])
        start = TZ.localize(datetime.combine(last_day, dtime(9, 0)))
        end = start + timedelta(hours=24)
        ts0, ts1 = int(start.timestamp()), int(end.timestamp())
        data = dict(pts=[[ts0, last_close, last_close]], base=last_close,
                    closePx=last_close, closeLabel="最近可用收盤參考", closeTs=ts0,
                    startTs=ts0, endTs=ts1,
                    status=f"無分時報價｜沿用最近日線收盤 {last_close:.4f}｜{last_day:%Y/%m/%d}",
                    statusClass="off")
        return (BASE + FX_INTRA_JS).replace("__H__", str(h)).replace(
            "__DATA__", json.dumps(data, ensure_ascii=False))

    window = d_clean[(d_clean.index >= start) & (d_clean.index <= end)] if not d_clean.empty else pd.DataFrame()
    pts = [[int(pd.Timestamp(t).timestamp()), float(v), float(v)]
           for t, v in window["Close"].items()] if not window.empty else []
    pts.sort(key=lambda x: x[0])

    daily_local = _normalize_daily_frame(daily) if daily is not None and not daily.empty else pd.DataFrame()
    preopen_view = start.time() == dtime(13, 30) and now < TZ.localize(datetime.combine(now.date(), dtime(9, 0)))
    previous_close = None
    if not daily_local.empty:
        boundary = pd.Timestamp(start.date())
        before = daily_local[daily_local.index <= boundary] if preopen_view else daily_local[daily_local.index < boundary]
        if not before.empty:
            previous_close = float(before["Close"].iloc[-1])

    base = previous_close if preopen_view and previous_close is not None else (pts[0][2] if pts else previous_close)
    if base is None or not np.isfinite(base) or base <= 0:
        base = float(d_clean["Close"].iloc[-1]) if not d_clean.empty else 1.0

    if preopen_view:
        close_px, close_label = base, "上一交易日收盤"
        close_cutoff = start
    else:
        close_cutoff = start + timedelta(hours=4, minutes=30)
        if now >= close_cutoff and not window.empty:
            close_rows = window[window.index <= close_cutoff]
            close_px = float(close_rows["Close"].iloc[-1]) if not close_rows.empty else previous_close
            close_label = "當日 13:30 最後報價"
        else:
            close_px, close_label = previous_close, "上一交易日收盤（當日尚未收盤）"

    start_ts, end_ts = int(start.timestamp()), int(end.timestamp())
    close_ts = int(close_cutoff.timestamp())
    latest_dt = window.index[-1].to_pydatetime() if not window.empty else None
    stale = latest_dt is None or (now - latest_dt).total_seconds() > 45 * 60
    latest_text = (
        latest_dt.strftime("%H:%M") if (latest_dt and latest_dt.date() == start.date())
        else (latest_dt.strftime("%m/%d %H:%M") if latest_dt else "無報價")
    )
    status_text = (f"時間窗 {start:%m/%d %H:%M} → {end:%m/%d %H:%M}｜最後報價 {latest_text}｜"
                   f"{'沿用最近有效時段' if fallback or stale else '報價更新中'}")
    if close_px is not None:
        status_text += f"｜收盤參考 {close_px:.4f}"

    data = dict(pts=pts, base=float(base), closePx=close_px, closeLabel=close_label,
                closeTs=close_ts, startTs=start_ts, endTs=end_ts,
                status=status_text, statusClass="off" if fallback or stale else "live")
    return (BASE + FX_INTRA_JS).replace("__H__", str(h)).replace(
        "__DATA__", json.dumps(data, ensure_ascii=False))

def pick(label, opts, key):
    return st.segmented_control(label, opts, default=opts[0], key=key, label_visibility="collapsed") or opts[0]

def prev_close(daily, d):
    dts = _index_dates(daily)
    sub = daily.Close[dts < d.index[-1].date()]
    if not sub.empty:
        c_last = float(d.Close.iloc[-1])
        for val in reversed(sub.values):
            if abs(float(val) - c_last) > 1e-5:
                return float(val)
        return float(sub.iloc[-1])
    return float(daily.Close.iloc[-1])

# ───────────────────────── 0050 成分股法說會（近 30 日累積、最新置頂） ─────────────────────────
def _parse_rss_pubdt(pub_str):
    if not pub_str:
        return None
    try:
        dt = parsedate_to_datetime(pub_str)
        if dt.tzinfo is None:
            dt = pytz.UTC.localize(dt)
        return dt.astimezone(TZ)
    except Exception:
        return None

def _match_tw50_company(title_txt):
    """比對新聞標題是否提及 0050 成分股，回傳 (代號, 公司簡稱) 或 (None, None)"""
    for code, aliases in TW50_CONSTITUENTS.items():
        if code in title_txt:
            return code, aliases[0]
        for alias in aliases:
            if alias in title_txt:
                return code, aliases[0]
    return None, None

def _ir_title_bigrams(t):
    s = re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", unicodedata.normalize("NFKC", str(t or "")).lower())
    return {s[i:i + 2] for i in range(max(0, len(s) - 1))}

def _is_dup_ir_item(cand, kept_list):
    c_set = _ir_title_bigrams(cand["title"])
    for ex in kept_list:
        if ex["url"] == cand["url"] or ex["title"] == cand["title"]:
            return True
        if ex["code"] == cand["code"] and abs(int(ex["pub_ts"]) - int(cand["pub_ts"])) <= 3 * 86400:
            e_set = _ir_title_bigrams(ex["title"])
            if c_set and e_set and (len(c_set & e_set) / min(len(c_set), len(e_set))) >= 0.45:
                return True
    return False

@st.cache_data(ttl=900, show_spinner=False)
def fetch_tw50_ir_30d():
    """分區段並行抓取近 30 日 0050 成分股法說會新聞，超過 30 日自動剔除並依最新時間由上往下排。"""
    now_dt = datetime.now(TZ)
    cutoff_dt = now_dt - timedelta(days=30)
    cutoff_ts = int(cutoff_dt.timestamp())
    headers = {"User-Agent": "Mozilla/5.0"}

    # 將近 30 天切分為 3 個 10 天視窗並行抓，避免單次搜尋結果上限漏掉較早的法說會
    windows = []
    for i in range(3):
        w_end = now_dt - timedelta(days=i * 10)
        w_start = max(cutoff_dt, now_dt - timedelta(days=(i + 1) * 10))
        windows.append((w_start, w_end))

    def _fetch_cnyes_window(cat, w_start, w_end):
        out = []
        try:
            r = requests.get(
                f"https://api.cnyes.com/media/api/v1/newslist/category/{cat}",
                params={"startAt": int(w_start.timestamp()), "endAt": int(w_end.timestamp()), "limit": 50},
                headers=headers,
                timeout=6,
            )
            if r.status_code == 200:
                for it in r.json().get("items", {}).get("data", []):
                    title = str(it.get("title", "")).strip()
                    nid = it.get("newsId")
                    pub_ts = int(it.get("publishAt") or 0)
                    if not nid or "法說" not in title or pub_ts < cutoff_ts:
                        continue
                    code, comp = _match_tw50_company(title)
                    if code:
                        pub_dt = datetime.fromtimestamp(pub_ts, TZ)
                        out.append({
                            "code": code,
                            "company": comp,
                            "title": title,
                            "url": f"https://news.cnyes.com/news/id/{nid}",
                            "source": "鉅亨網",
                            "pub_str": pub_dt.strftime("%Y/%m/%d %H:%M"),
                            "pub_ts": pub_ts,
                        })
        except Exception:
            pass
        return out

    def _fetch_rss_window(w_start, w_end):
        out = []
        zh_sites = " OR ".join(f"site:{d}" for d in ZH_IR_DOMAINS)
        after_s = (w_start.date() - timedelta(days=1)).strftime("%Y-%m-%d")
        before_s = (w_end.date() + timedelta(days=1)).strftime("%Y-%m-%d")
        q = f"({zh_sites}) (法說會 OR 法說) after:{after_s} before:{before_s}"
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW"
        try:
            r = requests.get(rss_url, headers=headers, timeout=8)
            if r.status_code != 200:
                return out
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:80]:
                raw_t = item.find("title")
                link_el = item.find("link")
                pub_el = item.find("pubDate")
                src_el = item.find("source")
                title = re.sub(r"\s*-\s*[^-]+$", "", raw_t.text if raw_t is not None else "").strip()
                link = (link_el.text if link_el is not None else "").strip()
                if not title or not link or "法說" not in title:
                    continue
                pub_dt = _parse_rss_pubdt(pub_el.text if pub_el is not None else "")
                if not pub_dt:
                    continue
                pub_ts = int(pub_dt.timestamp())
                if pub_ts < cutoff_ts:
                    continue
                code, comp = _match_tw50_company(title)
                if code:
                    real_src = (src_el.text.strip() if (src_el is not None and src_el.text) else "財經媒體")
                    out.append({
                        "code": code,
                        "company": comp,
                        "title": title,
                        "url": link,
                        "source": real_src,
                        "pub_str": pub_dt.strftime("%Y/%m/%d %H:%M"),
                        "pub_ts": pub_ts,
                    })
        except Exception:
            pass
        return out

    raw_items = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = []
        for ws, we in windows:
            futs.append(ex.submit(_fetch_rss_window, ws, we))
            futs.append(ex.submit(_fetch_cnyes_window, "tw_stock", ws, we))
            futs.append(ex.submit(_fetch_cnyes_window, "headline", ws, we))
        for fut in futs:
            raw_items.extend(fut.result())

    # 若已連線至 GitHub data 分支，合併背景累積的 30 日法說會存檔
    gh_tok, gh_repo = _gh_cfg()
    if gh_tok and gh_repo:
        db_ir, _ = _gh_fetch_db(gh_tok, gh_repo)
        if db_ir:
            raw_items.extend(db_ir.get("ir_archive_30d", []))

    # 嚴格剔除超過 30 天者，依最新發布時間由上往下排，再執行同公司 3 日內事件去重
    raw_items = [x for x in raw_items if int(x.get("pub_ts") or 0) >= cutoff_ts]
    raw_items.sort(key=lambda x: int(x["pub_ts"]), reverse=True)

    deduped = []
    for item in raw_items:
        if not _is_dup_ir_item(item, deduped):
            deduped.append(item)
    return deduped

def _render_ir_30d_section():
    h1, h2 = st.columns([5, 2], vertical_alignment="center")
    h1.markdown(
        "<div class='fl-h'>0050 成分股法說會動態"
        "<small>近 30 日累積（最新置頂，超過一個月自動移除）</small></div>",
        unsafe_allow_html=True,
    )
    with h2:
        rng = pick("法說區間", ["近 30 日", "近 7 日"], "ir_range_pick")

    with st.spinner("載入近 30 日 0050 成分股法說會動態…"):
        records = fetch_tw50_ir_30d()

    now_ts = int(datetime.now(TZ).timestamp())
    if rng == "近 7 日":
        filtered = [r for r in records if int(r["pub_ts"]) >= now_ts - 7 * 86400]
    else:
        filtered = records

    comps = sorted({f"{r['code']} {r['company']}" for r in filtered if r.get("code")})
    if comps:
        sel_comp = st.selectbox(
            "快速篩選成分股",
            [f"全部成分股（共 {len(filtered)} 則）"] + comps,
            key="ir_comp_filter",
            label_visibility="collapsed",
        )
        if not sel_comp.startswith("全部成分股"):
            code_pick = sel_comp.split()[0]
            filtered = [r for r in filtered if r.get("code") == code_pick]

    if not filtered:
        st.info("目前篩選區間內無 0050 成分股法說會紀錄。")
        return

    items_html = []
    for it in filtered:
        items_html.append(
            f'<div class="news-row">'
            f'<span class="badge-ir">0050 法說會</span>'
            f'<span class="badge-muted">{_esc(it.get("source", "財經媒體"))}</span>'
            f'<span class="news-time">{_esc(it.get("pub_str", ""))}</span>'
            f'<a href="{_esc(it["url"])}" target="_blank" rel="noopener noreferrer">【{_esc(it["code"])} {_esc(it["company"])}】{_esc(it["title"])} ↗</a>'
            f'</div>'
        )
    st.markdown(f'<div class="ir-scroll">{"".join(items_html)}</div>', unsafe_allow_html=True)

# ───────────────────────── 頁面一：大盤 ─────────────────────────
def _bar(a, mx, up):
    ok = (a >= 0) == up
    return f"<i style='height:{abs(a) / mx * 100:.0f}%;background:{UP if up else DN}'></i>" if ok else ""

def _col(a):
    return UP if a >= 0 else DN

def _bar_short(a, mx, up):
    ok = (a >= 0) == up
    return f"<i style='height:{abs(a) / mx * 100:.0f}%;background:{DN if up else UP}'></i>" if ok else ""

def _col_short(a):
    return DN if a >= 0 else UP

def _tag_pos_cls(i, total=10):
    if i <= 2:
        return "pos-l"
    if i >= total - 3:
        return "pos-r"
    return "pos-c"

FL_HEAD = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;background:transparent;color:#e5e7eb;font-family:"Plus Jakarta Sans","Noto Sans TC",-apple-system,"Microsoft JhengHei",sans-serif;overflow:hidden;font-variant-numeric:tabular-nums}
.fl-h{color:#ffffff;font-size:1.1rem;font-weight:900;margin-bottom:.4rem;letter-spacing:.02em}
.fl-h small{color:#7d8594;font-weight:500;margin-left:.55rem;font-size:.84rem}
.fl{display:grid;grid-template-columns:72px 175px 1fr 252px;gap:18px;align-items:center;padding:7px 0;border-top:1px solid rgba(255,255,255,.065)}
.fl.has-bal{padding-top:27px}
.fl .nm{font-weight:800;color:#f3f4f6;white-space:nowrap;letter-spacing:.02em}
.fl .lt{font-size:1.12rem;font-weight:800;white-space:nowrap;font-family:"JetBrains Mono",ui-monospace,monospace}
.fl .lt-wrap{display:inline-flex;flex-direction:column;align-items:center;line-height:1.15}
.fl .lt-sub{font-size:.78rem;font-weight:800;margin-bottom:2px;white-space:nowrap}
.fl .sm{font-size:.96rem;color:#9ca3af}
.fl .sm .row{display:flex;gap:20px;white-space:nowrap}
.fl .sm b{font-weight:800;font-size:1.02rem;font-family:"JetBrains Mono",ui-monospace,monospace}
.bars{display:grid;grid-template-columns:repeat(10,1fr);gap:6px;height:42px}
.bars>div{position:relative;display:flex;flex-direction:column;cursor:pointer;border-radius:3px;transition:background .12s}
.bars>div.hi{background:rgba(224,184,92,.11)}
.bars .u,.bars .d{flex:1;display:flex}
.bars .u{align-items:flex-end}.bars .d{align-items:flex-start}
.bars i{display:block;width:100%;border-radius:2px}
.bal-tag{
  display:none;position:absolute;bottom:100%;margin-bottom:5px;white-space:nowrap;
  background:#17181f;border:1px solid rgba(224,184,92,.65);color:#f0cf7d;
  font-size:.74rem;font-weight:800;padding:2px 9px;border-radius:6px;pointer-events:none;z-index:6;
  box-shadow:0 4px 12px rgba(0,0,0,.6);
}
.bal-tag.show{display:block}
.bal-tag.pos-l{left:0}
.bal-tag.pos-c{left:50%;transform:translateX(-50%)}
.bal-tag.pos-r{right:0}
.dates{display:grid;grid-template-columns:repeat(10,1fr);gap:6px;color:#7d8594;font-size:.74rem;font-weight:700;text-align:center}
.dates div{cursor:pointer;border-radius:3px;padding:1px 0}.dates div.hi{color:#f0cf7d;background:rgba(224,184,92,.12)}
</style></head><body>
"""

FL_JS = """
<script>
const flowData=__DATA__, keys=__KEYS__, lastIdx=flowData.length-1;
function updateFlow(i,hl){
  const d=flowData[i]; if(!d) return;
  keys.forEach(k=>{
    const e=document.getElementById('val_'+k);
    if(e){e.innerText=d[k];e.style.color=d[k+'c'];}
    const sub=document.getElementById('sub_'+k);
    if(sub && d[k+'sub']!==undefined){sub.innerText=d[k+'sub'];sub.style.color=d[k+'c'];}
  });
  document.getElementById('dlab').innerText=(hl?d.d:'最新 '+d.d)+' __DLAB_SUFFIX__';
  document.querySelectorAll('[data-i]').forEach(e=>e.classList.toggle('hi',hl&&Number(e.dataset.i)===i));
  document.querySelectorAll('[data-bal-i]').forEach(e=>e.classList.toggle('show',Number(e.dataset.balI)===i));
}
function resetFlow(){updateFlow(lastIdx,false);}
document.querySelectorAll('[data-i]').forEach(e=>{
  e.addEventListener('mouseenter',()=>updateFlow(Number(e.dataset.i),true));
});
document.querySelectorAll('.bars,.dates').forEach(e=>e.addEventListener('mouseleave',resetFlow));
resetFlow();
</script></body></html>
"""

def flows_html(days):
    raw = []
    m_tags, s_tags = [], []
    for x in days:
        f, t, z = x["外資"] / 1e8, x["投信"] / 1e8, x["自營"] / 1e8
        m_chg = float(x.get("融資", 0.0) or 0.0)
        m_pct = float(x.get("融資幅度", 0.0) or 0.0)
        s_chg = int(x.get("融券", 0) or 0)
        m_bal = x.get("融資餘額")
        maint = x.get("維持率")
        s_bal = x.get("融券餘額")

        maint_str = f"{maint:.1f}%" if maint is not None else "未取得"
        m_bal_str = f"{x['d']} 融資總額 {m_bal:,.1f}億｜大盤維持率 {maint_str}" if m_bal is not None else f"{x['d']} 融資總額 尚未更新｜大盤維持率 {maint_str}"
        s_bal_str = f"{x['d']} 融券總額 {s_bal:,d}張" if s_bal is not None else f"{x['d']} 融券總額 尚未更新"

        m_tags.append(m_bal_str)
        s_tags.append(s_bal_str)
        raw.append({
            "d": x["d"],
            "外資": f"{f:+,.1f}億", "外資c": _col(f),
            "投信": f"{t:+,.1f}億", "投信c": _col(t),
            "自營": f"{z:+,.1f}億", "自營c": _col(z),
            "融資": f"{m_chg:+,.2f}億", "融資c": _col(m_chg), "融資sub": f"{m_pct:+.2f}%",
            "融券": f"{s_chg:+,d}張", "融券c": _col(s_chg),
        })

    total_n = len(days)
    row_configs = [
        ("外資", [x["外資"] / 1e8 for x in days], lambda v: f"{v:+,.1f}億", None, False),
        ("投信", [x["投信"] / 1e8 for x in days], lambda v: f"{v:+,.1f}億", None, False),
        ("自營", [x["自營"] / 1e8 for x in days], lambda v: f"{v:+,.1f}億", None, False),
        ("融資", [float(x.get("融資", 0.0) or 0.0) for x in days], lambda v: f"{v:+,.2f}億", m_tags, True),
        ("融券", [int(x.get("融券", 0) or 0) for x in days], lambda v: f"{int(round(v)):+,d}張", s_tags, False),
    ]

    header_block = (
        '<div class="fl-h">近10日三大法人買賣超及融資融券'
        '<small>上市 · 紅＝買超/增加 綠＝賣超/減少（游標移到長條或日期上，左側數值與柱狀上方總額/維持率會同步切換為該日資料）</small></div>'
        '<div class="fl" style="border:0;padding-bottom:2px">'
        '<div></div><div class="lt" id="dlab" style="font-size:.82rem;color:#d0cde0">最新 當日買賣超/增減</div>'
        '<div></div><div class="sm"><div class="row" style="font-size:.78rem;color:#d0cde0">'
        '<div style="width:105px">近 5 日累積</div><div style="width:105px">近 10 日累積</div></div></div></div>'
    )

    rows = ""
    for k, v, fmt_fn, tag_list, has_sub in row_configs:
        mx = max(abs(a) for a in v) or 1
        bar_cells = []
        for i, a in enumerate(v):
            pos_cls = _tag_pos_cls(i, total_n)
            tag_html = f"<span class='bal-tag {pos_cls}' data-bal-i='{i}'>{tag_list[i]}</span>" if tag_list else ""
            bar_cells.append(
                f"<div data-i='{i}'>{tag_html}<div class='u'>{_bar(a, mx, True)}</div><div class='d'>{_bar(a, mx, False)}</div></div>"
            )
        bars = "".join(bar_cells)
        s5, s10 = sum(v[-5:]), sum(v)
        row_cls = "fl has-bal" if tag_list else "fl"
        if has_sub:
            last_sub = raw[-1].get(f"{k}sub", "") if raw else ""
            lt_cell = (
                f"<div><div class='lt-wrap'>"
                f"<div class='lt-sub' id='sub_{k}' style='color:{_col(v[-1])}'>{last_sub}</div>"
                f"<div class='lt' id='val_{k}' style='color:{_col(v[-1])}'>{fmt_fn(v[-1])}</div>"
                f"</div></div>"
            )
        else:
            lt_cell = f"<div class='lt' id='val_{k}' style='color:{_col(v[-1])}'>{fmt_fn(v[-1])}</div>"

        rows += (
            f"<div class='{row_cls}'><div class='nm'>{k}</div>"
            f"{lt_cell}"
            f"<div class='bars'>{bars}</div>"
            f"<div class='sm'><div class='row'>"
            f"<div style='width:105px'><b style='color:{_col(s5)}'>{fmt_fn(s5)}</b></div>"
            f"<div style='width:105px'><b style='color:{_col(s10)}'>{fmt_fn(s10)}</b></div>"
            f"</div></div></div>"
        )

    dates = "".join(f"<div data-i='{i}'>{x['d']}</div>" for i, x in enumerate(days))
    rows += f"<div class='fl' style='border:0;padding-top:0'><div></div><div></div><div class='dates'>{dates}</div><div></div></div>"
    js_str = (
        FL_JS.replace("__DATA__", json.dumps(raw))
        .replace("__KEYS__", json.dumps(["外資", "投信", "自營", "融資", "融券"]))
        .replace("__DLAB_SUFFIX__", "當日買賣超/增減")
    )
    return FL_HEAD + header_block + rows + js_str

def fx_oi_html(fx_days):
    raw = []
    oi_tags = []
    vals = []
    for x in fx_days:
        chg = int(x.get("chg", 0) or 0)
        ns = x.get("net_short")
        vals.append(chg)
        if ns is not None:
            oi_tags.append(f"{x['d']} 未平倉空單 {ns:,d}口")
        else:
            oi_tags.append(f"{x['d']} 未平倉空單 未取得")
        raw.append({
            "d": x["d"],
            "外資空單": f"{chg:+,d}口",
            "外資空單c": _col_short(chg),
        })

    total_n = len(fx_days)
    mx = max((abs(a) for a in vals), default=1) or 1
    bar_cells = []
    for i, a in enumerate(vals):
        pos_cls = _tag_pos_cls(i, total_n)
        tag_html = f"<span class='bal-tag {pos_cls}' data-bal-i='{i}'>{oi_tags[i]}</span>"
        bar_cells.append(
            f"<div data-i='{i}'>{tag_html}<div class='u'>{_bar_short(a, mx, True)}</div><div class='d'>{_bar_short(a, mx, False)}</div></div>"
        )
    bars = "".join(bar_cells)
    s5, s10 = sum(vals[-5:]), sum(vals)

    header_block = (
        '<div class="fl-h">近10日外資期貨未平倉空單'
        '<small>臺股期貨(TX) · 口 · 綠＝空單增加(看空) 紅＝空單減少（游標移到長條或日期上，左側當日增減與柱狀上方未平倉總額會同步切換）</small></div>'
        '<div class="fl" style="border:0;padding-bottom:2px">'
        '<div></div><div class="lt" id="dlab" style="font-size:.82rem;color:#d0cde0">最新 當日空單增減</div>'
        '<div></div><div class="sm"><div class="row" style="font-size:.78rem;color:#d0cde0">'
        '<div style="width:105px">近 5 日累積</div><div style="width:105px">近 10 日累積</div></div></div></div>'
    )

    last_v = vals[-1] if vals else 0
    rows = (
        f"<div class='fl has-bal'><div class='nm'>外資空單</div>"
        f"<div class='lt' id='val_外資空單' style='color:{_col_short(last_v)}'>{last_v:+,d}口</div>"
        f"<div class='bars'>{bars}</div>"
        f"<div class='sm'><div class='row'>"
        f"<div style='width:105px'><b style='color:{_col_short(s5)}'>{s5:+,d}口</b></div>"
        f"<div style='width:105px'><b style='color:{_col_short(s10)}'>{s10:+,d}口</b></div>"
        f"</div></div></div>"
    )
    dates = "".join(f"<div data-i='{i}'>{x['d']}</div>" for i, x in enumerate(fx_days))
    rows += f"<div class='fl' style='border:0;padding-top:0'><div></div><div></div><div class='dates'>{dates}</div><div></div></div>"

    js_str = (
        FL_JS.replace("__DATA__", json.dumps(raw))
        .replace("__KEYS__", json.dumps(["外資空單"]))
        .replace("__DLAB_SUFFIX__", "當日空單增減")
    )
    return FL_HEAD + header_block + rows + js_str

def market_page():
    daily = load_taiex_daily_verified(period="max")
    latest_intraday = load_intraday()
    with st.container(key="chart_card"):
        l, r = st.columns([5.2, 1.8], vertical_alignment="center")
        quote_html = ""
        if not daily.empty:
            daily_disp = _merge_latest_intraday_into_daily(daily, latest_intraday, min_bars=1, update_volume=False)
            last_row = daily_disp.iloc[-1]
            prev_c = float(daily_disp["Close"].iloc[-2]) if len(daily_disp) >= 2 else float(last_row["Open"])
            cur_c = float(last_row["Close"])
            chg = cur_c - prev_c
            pct = (chg / prev_c * 100.0) if prev_c else 0.0
            clr = UP if chg >= 0 else DN
            amt_str = fmt_tw_amount(last_row.get("Volume", 0.0)) if float(last_row.get("Volume", 0.0) or 0) > 0 else "—"
            quote_html = (
                f'<div class="quote-strip">'
                f'<span class="quote-main">{cur_c:,.2f}</span>'
                f'<span class="quote-chg" style="color:{clr}">{chg:+,.2f} ({pct:+.2f}%)</span>'
                f'<span class="quote-meta">開 <b>{float(last_row["Open"]):,.2f}</b></span>'
                f'<span class="quote-meta">高 <b>{float(last_row["High"]):,.2f}</b></span>'
                f'<span class="quote-meta">低 <b>{float(last_row["Low"]):,.2f}</b></span>'
                f'<span class="quote-meta">成交金額 <b>{amt_str}</b></span>'
                f'</div>'
            )
        else:
            daily_disp = daily

        l.markdown(
            f'<div class="ttl-block"><div class="ttl">加權指數<span class="sym">{INDEX_TICKER}</span></div>{quote_html}</div>',
            unsafe_allow_html=True,
        )
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf")
        if tf == "分時圖":
            if latest_intraday.empty or daily.empty:
                st.warning("目前抓不到分時資料(可能休市或 Yahoo 暫時無回應)。")
            else:
                components.html(intraday_html(latest_intraday, prev_close(daily, latest_intraday), h=390), height=400)
        elif daily.empty:
            st.warning("日線資料載入失敗。")
        else:
            components.html(daily_html(daily_disp, h=560, n=600, is_amount=True), height=560)

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    with st.container(key="flow_card"):
        with st.spinner("讀取證交所三大法人、融資融券與近 10 日大盤維持率…"):
            days = last_10_flows()
        if days:
            components.html(flows_html(days), height=415, scrolling=False)
        else:
            st.warning("目前無法取得證交所三大法人與融資融券資料。")

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    with st.container(key="ir_card"):
        _render_ir_30d_section()

# ───────────────────────── 頁面二：策略 (大盤 SMA240 / EMA5 / EMA10 → 00631L) ─────────────────────────
@st.cache_data(ttl=120, show_spinner=False)
def strategy_data():
    """載入並對齊 00631L 日線、00631L 5分K 與 大盤(^TWII) 官方校準日線（盡量往前抓 max）"""
    df = load_daily(SYM, "max").copy()
    idx_df = load_taiex_daily_verified("max").copy()
    df5 = load_5m_all(SYM)

    if not df.empty:
        i_etf = pd.DatetimeIndex(df.index)
        if i_etf.tz is not None:
            i_etf = i_etf.tz_convert(TZ).tz_localize(None)
        df.index = i_etf.normalize()
        df = df[~df.index.duplicated(keep="last")].sort_index()

    if not idx_df.empty:
        i_tw = pd.DatetimeIndex(idx_df.index)
        if i_tw.tz is not None:
            i_tw = i_tw.tz_convert(TZ).tz_localize(None)
        idx_df.index = i_tw.normalize()
        idx_df = idx_df[~idx_df.index.duplicated(keep="last")].sort_index()

    stock_no = str(SYM).split('.')[0]
    now_local = datetime.now(TZ)
    month_cursor = now_local.replace(day=1).date()
    month_keys = [month_cursor.strftime('%Y%m%d'), (month_cursor - timedelta(days=1)).replace(day=1).strftime('%Y%m%d')]
    official_stock = {}
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(_fetch_twse_stock_day_month, m, stock_no) for m in month_keys]
        for fut in futs:
            official_stock.update(fut.result())
    if official_stock and df.empty:
        df = pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    for dt, (o, h, l, c, v) in official_stock.items():
        ts = pd.Timestamp(dt)
        df.loc[ts, ["Open", "High", "Low", "Close", "Volume"]] = [o, h, l, c, v]
    if not df.empty:
        df = df.sort_index()

    if not idx_df.empty and not df.empty and idx_df.index[-1] > df.index[-1]:
        df_recent = _clean(yf.download(SYM, period="10d", interval="1d", auto_adjust=False, progress=False))
        if not df_recent.empty:
            ir = pd.DatetimeIndex(df_recent.index)
            if ir.tz is not None:
                ir = ir.tz_convert(TZ).tz_localize(None)
            df_recent.index = ir.normalize()
            df_recent = df_recent[~df_recent.index.duplicated(keep="last")]
            df = pd.concat([df, df_recent]).sort_index()
            df = df[~df.index.duplicated(keep="last")]

    for dt, (o, h, l, c, v) in official_stock.items():
        ts = pd.Timestamp(dt)
        df.loc[ts, ["Open", "High", "Low", "Close", "Volume"]] = [o, h, l, c, v]

    if not df.empty:
        df = df.sort_index()

    if not df5.empty and not df.empty:
        df5_local = df5.copy()
        i5 = pd.DatetimeIndex(df5_local.index)
        if i5.tz is not None:
            i5 = i5.tz_convert(TZ).tz_localize(None)
        df5_local.index = i5
        df5_local = df5_local.sort_index()
        last_daily_day = pd.Timestamp(df.index[-1]).normalize()
        official_days = {pd.Timestamp(x) for x in official_stock.keys()}
        session_closed = datetime.now(TZ).time() >= dtime(13, 30)

        for day, g in df5_local.groupby(df5_local.index.normalize(), sort=True):
            if day < last_daily_day or g['Close'].dropna().empty:
                continue
            if session_closed and day in official_days:
                continue
            o = float(g["Open"].dropna().iloc[0]) if g["Open"].notna().any() else float(g["Close"].iloc[0])
            h = float(g["High"].max()) if g["High"].notna().any() else max(o, float(g["Close"].max()))
            l = float(g["Low"].min()) if g["Low"].notna().any() else min(o, float(g["Close"].min()))
            c = float(g["Close"].dropna().iloc[-1])
            v = float(g["Volume"].fillna(0).sum()) if "Volume" in g else 0.0
            df.loc[day, ["Open", "High", "Low", "Close", "Volume"]] = [o, h, l, c, v]
        df = df.sort_index()

    if not df.empty:
        df.attrs["official_days"] = sorted(dt.strftime("%Y-%m-%d") for dt in official_stock.keys())

    return df, idx_df

def _calc_ma(series, n, ma_type):
    if str(ma_type).upper() == "EMA":
        return series.ewm(span=int(n), adjust=False).mean()
    return series.rolling(int(n)).mean()

def simulate_user_strategy(df, idx_df, params):
    """完全依使用者貼上的 strategy() 逐日狀態機執行"""
    if df.empty:
        return None

    ma_src_mode   = str(params.get("MA_Source", "Index")).upper()
    year_ma_type  = str(params.get("Year_MA_Type", "SMA")).upper()
    cross_ma_type = str(params.get("Cross_MA_Type", "EMA")).upper()
    len_flt       = int(params["Len_Filter"])
    len_f         = int(params["Len_Fast"])
    len_s         = int(params["Len_Slow"])
    allow_short   = bool(params["Allow_Short"])
    sl_pct        = float(params["Short_SL_Pct"])
    cd_days       = int(params["Cooldown_Days"])

    d_etf = df.reset_index().rename(columns={df.index.name or "index": "date"})
    d_etf["date"] = pd.to_datetime(d_etf["date"]).dt.strftime("%Y-%m-%d")

    if ma_src_mode == "STOCK" or idx_df is None or idx_df.empty:
        src_df = d_etf[["date", "Close"]].rename(columns={"Close": "close"}).copy()
    else:
        src_df = idx_df.reset_index().rename(columns={idx_df.index.name or "index": "date", "Close": "close"})[["date", "close"]].copy()
        src_df["date"] = pd.to_datetime(src_df["date"]).dt.strftime("%Y-%m-%d")

    src_df["ma_flt"]  = _calc_ma(src_df["close"], len_flt, year_ma_type)
    src_df["ma_fast"] = _calc_ma(src_df["close"], len_f, cross_ma_type)
    src_df["ma_slow"] = _calc_ma(src_df["close"], len_s, cross_ma_type)

    aligned = pd.merge(
        d_etf[["date"]],
        src_df.rename(columns={"close": "sig_c"}),
        on="date",
        how="left",
    ).ffill()

    sig_c  = aligned["sig_c"].values
    ma_flt = aligned["ma_flt"].values
    ma_f   = aligned["ma_fast"].values
    ma_s   = aligned["ma_slow"].values

    dates  = d_etf["date"].values
    opens  = d_etf["Open"].astype(float).values
    highs  = d_etf["High"].astype(float).values
    lows   = d_etf["Low"].astype(float).values
    closes = d_etf["Close"].astype(float).values

    pos = 0
    ep = 0.0
    ei = 0
    ent_label = ""
    last_side = 0
    last_loss = False
    cooldown_left = 0
    wait_for_bull = False
    trades = []
    blocked_orders = []
    blocked_keys = set()

    def _one_word_limit(i, direction):
        """00631L 為國內指數 2 倍 ETF：以 20% 漲跌幅及 OHLC 一價判斷鎖板。"""
        if i <= 0 or not np.isfinite(closes[i - 1]) or closes[i - 1] <= 0:
            return False
        bar_prices = (opens[i], highs[i], lows[i], closes[i])
        if not all(np.isfinite(v) for v in bar_prices):
            return False
        one_price = max(bar_prices) - min(bar_prices) <= 1e-3
        if not one_price:
            return False
        change = closes[i] / closes[i - 1] - 1.0
        return change >= 0.188 if direction == "up" else change <= -0.188

    def _record_blocked(i, side, lbl):
        key = (i, side, lbl)
        if key in blocked_keys:
            return
        blocked_keys.add(key)
        blocked_orders.append({
            "日期": dates[i],
            "委託方向": side,
            "訊號": lbl,
            "狀態": "未成交",
            "原因": "一字漲停，買進委託無法成交" if _one_word_limit(i, "up") else "一字跌停，賣出委託無法成交",
        })

    def _close(i, xp, lbl):
        nonlocal pos, ep, ent_label
        if pos == 0:
            return False
        if pos < 0 and _one_word_limit(i, "up"):
            _record_blocked(i, "買進回補", lbl)
            return False
        if pos > 0 and _one_word_limit(i, "down"):
            _record_blocked(i, "賣出平倉", lbl)
            return False
        fee_pct = 0.27 if pos > 0 else 0.35
        raw_ret = (xp / ep - 1.0) * 100.0 if pos > 0 else (1.0 - xp / ep) * 100.0
        trades.append(dict(
            方向="🔥 多" if pos > 0 else "❄️ 空",
            進場日=dates[ei],
            進場標籤=ent_label,
            進場價=round(ep, 2),
            出場日=dates[i],
            出場標籤=lbl,
            出場價=round(xp, 2),
            報酬率=f"{raw_ret - fee_pct:+.2f}%",
        ))
        pos, ep, ent_label = 0, 0.0, ""
        return True

    def _buy(i, px, lbl):
        nonlocal pos, ep, ei, ent_label
        if pos < 0:
            if not _close(i, px, lbl):
                return False
        elif pos == 0 and _one_word_limit(i, "up"):
            _record_blocked(i, "買進開倉", lbl)
            return False
        if pos == 0:
            pos, ep, ei, ent_label = 1, px, i, lbl
            return True
        return pos > 0

    def _short(i, px, lbl):
        nonlocal pos, ep, ei, ent_label
        if pos > 0:
            if not _close(i, px, lbl):
                return False
        elif pos == 0 and _one_word_limit(i, "down"):
            _record_blocked(i, "放空開倉", lbl)
            return False
        if pos == 0:
            pos, ep, ei, ent_label = -1, px, i, lbl
            return True
        return pos < 0

    for i in range(1, len(d_etf)):
        if cooldown_left > 0:
            cooldown_left -= 1
            continue

        if np.isnan(ma_flt[i - 1]) or np.isnan(ma_s[i - 1]):
            continue

        below_year = sig_c[i - 1] < ma_flt[i - 1]
        bear_ma    = ma_f[i - 1] < ma_s[i - 1]
        bull_ma    = ma_f[i - 1] > ma_s[i - 1]

        o = opens[i]
        h = highs[i]

        if pos == 0:
            if wait_for_bull:
                if bull_ma:
                    if _buy(i, o, "金叉翻多"):
                        wait_for_bull = False
            else:
                if below_year and bear_ma:
                    if allow_short:
                        _short(i, o, "破年線+死叉放空")
                    else:
                        wait_for_bull = True
                else:
                    _buy(i, o, "多頭進場")

        elif pos > 0:
            if below_year and bear_ma:
                this_loss = o <= ep
                if cd_days > 0 and this_loss and last_loss and last_side == -1:
                    if _close(i, o, f"多空皆虧_冷卻{cd_days}日"):
                        cooldown_left = cd_days - 1
                        last_side, last_loss, wait_for_bull = 0, False, False
                else:
                    if allow_short:
                        if _short(i, o, "破年線+死叉反手放空"):
                            last_side, last_loss = 1, this_loss
                    else:
                        if _close(i, o, "破年線+死叉空手避險"):
                            last_side, last_loss = 1, this_loss
                            wait_for_bull = True

        elif pos < 0:
            if bull_ma:
                this_loss = o >= ep
                if cd_days > 0 and this_loss and last_loss and last_side == 1:
                    if _close(i, o, f"多空皆虧_冷卻{cd_days}日"):
                        cooldown_left = cd_days - 1
                        last_side, last_loss, wait_for_bull = 0, False, False
                else:
                    if _buy(i, o, "金叉補空翻多"):
                        last_side, last_loss = -1, this_loss

        if pos < 0 and sl_pct > 0:
            stop_p = ep * (1.0 + sl_pct / 100.0)
            if h >= stop_p:
                exit_p = max(o, stop_p)
                if cd_days > 0 and last_loss and last_side == 1:
                    if _close(i, exit_p, f"空單{sl_pct:g}%停損+冷卻{cd_days}日"):
                        cooldown_left = cd_days
                        last_side, last_loss, wait_for_bull = 0, False, False
                else:
                    if _close(i, exit_p, f"空單{sl_pct:g}%停損轉空手"):
                        last_side, last_loss, wait_for_bull = -1, True, True

    below_now = bool(sig_c[-1] < ma_flt[-1])
    bear_now  = bool(ma_f[-1] < ma_s[-1])
    bull_now  = bool(ma_f[-1] > ma_s[-1])

    if cooldown_left > 0:
        next_msg = f"⏳ 冷卻中（剩餘 {cooldown_left} 個交易日），明日開盤不動作。"
    elif pos == 0:
        if wait_for_bull:
            next_msg = "🔥 明日開盤買進 00631L（金叉翻多）" if bull_now else f"⚪ 空手等待中（需 {cross_ma_type}{len_f} > {cross_ma_type}{len_s} 才翻多進場）"
        else:
            if below_now and bear_now:
                next_msg = "❄️ 明日開盤放空 00631L（破年線+死叉放空）" if allow_short else "⚪ 破年線+死叉，維持空手等待翻多"
            else:
                next_msg = "🔥 明日開盤買進 00631L（多頭進場）"
    elif pos > 0:
        if below_now and bear_now:
            next_msg = "❄️ 明日開盤反手放空 00631L（破年線+死叉）" if allow_short else "⚪ 明日開盤平倉轉空手避險（破年線+死叉）"
        else:
            next_msg = "🔥 續抱多單"
    else:
        if bull_now:
            next_msg = "🔥 明日開盤補空翻多 00631L（金叉）"
        else:
            sl_txt = f"｜盤中空單停損價 {ep * (1.0 + sl_pct / 100.0):,.2f}" if sl_pct > 0 else "｜未設空單停損"
            next_msg = f"❄️ 續抱空單（等 {cross_ma_type}{len_f} > {cross_ma_type}{len_s} 回補翻多{sl_txt}）"

    return dict(
        pos=pos, ep=ep, ent_label=ent_label,
        since=dates[ei] if pos != 0 else None,
        cooldown_left=cooldown_left, wait_for_bull=wait_for_bull,
        sig_c=float(sig_c[-1]), sig_prev=float(sig_c[-2]),
        ma_flt=float(ma_flt[-1]), ma_f=float(ma_f[-1]), ma_s=float(ma_s[-1]),
        etf_last=float(closes[-1]), etf_prev=float(closes[-2]),
        last_date=dates[-1],
        next_msg=next_msg,
        trades=trades,
        blocked_orders=blocked_orders,
    )

def strategy_page():
    with st.container(key="strat_card"):
        st.markdown(
            "<div class='fl-h'>策略：大盤 SMA240 / EMA5 / EMA10 多空系統"
            "<small>昨日收盤確認訊號 → 次日開盤操作 00631L（無多單停損｜僅空單盤中固定停損）</small></div>",
            unsafe_allow_html=True,
        )
        with st.spinner("同步大盤 (^TWII) 與 00631L 歷史資料…"):
            df, idx_df = strategy_data()

        if not df.empty and not idx_df.empty and df.index[-1] < idx_df.index[-1]:
            st.warning(
                f"00631L 日線目前更新至 {df.index[-1]:%Y/%m/%d}，但大盤資料已到 {idx_df.index[-1]:%Y/%m/%d}。"
                "最新日 K 尚未同步，不會用推測資料補造價格；請稍後重新整理，或檢查證交所／Yahoo 報價來源。"
            )
        if len(df) < 245:
            st.error("歷史資料不足 245 根，無法計算年線。")
            return

        with st.expander("⚙️ 策略參數設定（對應 PARAMS）"):
            r1 = st.columns(6)
            ma_source     = r1[0].selectbox("均線與年線基準", ["Index", "Stock"], index=0)
            year_ma_type  = r1[1].selectbox("年線均線類型", ["SMA", "EMA"], index=0)
            cross_ma_type = r1[2].selectbox("金死叉均線類型", ["EMA", "SMA"], index=0)
            len_filter    = int(r1[3].number_input("年線期數", value=240, min_value=60, max_value=480, step=10))
            len_fast      = int(r1[4].number_input("短均線期數", value=5, min_value=2, max_value=30, step=1))
            len_slow      = int(r1[5].number_input("慢均線期數", value=10, min_value=3, max_value=60, step=1))

            r2 = st.columns(3)
            allow_short   = r2[0].checkbox("破年線+死叉反手放空 (取消=空手)", value=True)
            short_sl_pct  = float(r2[1].number_input("空單盤中停損 % (0=關閉)", value=5.0, min_value=0.0, max_value=20.0, step=0.5))
            cooldown_days = int(r2[2].number_input("多空皆虧冷卻日 (0=關閉)", value=0, min_value=0, max_value=20, step=1))

        params = {
            "MA_Source": ma_source, "Year_MA_Type": year_ma_type, "Cross_MA_Type": cross_ma_type,
            "Len_Filter": len_filter, "Len_Fast": len_fast, "Len_Slow": len_slow,
            "Allow_Short": allow_short, "Short_SL_Pct": short_sl_pct, "Cooldown_Days": cooldown_days,
        }
        s = simulate_user_strategy(df, idx_df, params)
        if not s:
            st.error("資料不足，無法計算策略狀態。")
            return

        src_lbl = "大盤" if ma_source == "Index" else "00631L"
        above_yr = s["sig_c"] >= s["ma_flt"]
        sig_pct = (s["sig_c"] / s["sig_prev"] - 1.0) * 100.0 if s["sig_prev"] else 0.0
        etf_pct = (s["etf_last"] / s["etf_prev"] - 1.0) * 100.0 if s["etf_prev"] else 0.0
        pos_cls = "long" if s["pos"] > 0 else ("short" if s["pos"] < 0 else "flat")
        pos_txt = "持有中 (多)" if s["pos"] > 0 else ("持有中 (空)" if s["pos"] < 0 else "空手")
        pos_sub = s["ent_label"] if s["pos"] != 0 else ("待翻多" if s["wait_for_bull"] else "正常")

        st.markdown(
            f'<div class="kpi-strip-5">'
            f'<div class="kpi-cell"><div class="kpi-cell-lbl">{src_lbl}收盤</div>'
            f'<div class="kpi-cell-val">{s["sig_c"]:,.2f}</div>'
            f'<div class="kpi-cell-sub" style="color:{UP if sig_pct>=0 else DN}">{sig_pct:+.2f}%</div></div>'
            f'<div class="kpi-cell"><div class="kpi-cell-lbl">{src_lbl} {year_ma_type}{len_filter}</div>'
            f'<div class="kpi-cell-val">{s["ma_flt"]:,.2f}</div>'
            f'<div class="kpi-cell-sub" style="color:{("#f0cf7d" if above_yr else "#6ee7a1")}">{"年線之上" if above_yr else "年線之下"}</div></div>'
            f'<div class="kpi-cell"><div class="kpi-cell-lbl">{src_lbl} {cross_ma_type}{len_fast} / {len_slow}</div>'
            f'<div class="kpi-cell-val">{s["ma_f"]:,.1f} / {s["ma_s"]:,.1f}</div>'
            f'<div class="kpi-cell-sub" style="color:{("#f0cf7d" if s["ma_f"]>s["ma_s"] else "#6ee7a1")}">{"多頭 (5>10)" if s["ma_f"]>s["ma_s"] else "空頭 (5<10)"}</div></div>'
            f'<div class="kpi-cell"><div class="kpi-cell-lbl">00631L 最新價</div>'
            f'<div class="kpi-cell-val">{s["etf_last"]:,.2f}</div>'
            f'<div class="kpi-cell-sub" style="color:{UP if etf_pct>=0 else DN}">{etf_pct:+.2f}%</div></div>'
            f'<div class="kpi-cell"><div class="kpi-cell-lbl">目前部位</div>'
            f'<div style="margin-top:4px"><span class="kpi-pill {pos_cls}">{pos_txt}</span></div>'
            f'<div class="kpi-cell-sub">{_esc(pos_sub)}</div></div>'
            f'</div>'
            f'<div class="strat-banner"><b>明日開盤預告：</b>{_esc(s["next_msg"])}</div>',
            unsafe_allow_html=True,
        )

        if s["pos"] != 0:
            is_long = s["pos"] > 0
            ret_now = (s["etf_last"] / s["ep"] - 1.0) * 100.0 if is_long else (1.0 - s["etf_last"] / s["ep"]) * 100.0
            if is_long:
                sl_lbl, sl_val, sl_sub = "多單停損", "不設停損", "僅依破年線+死叉出場"
            else:
                sl_px = s["ep"] * (1.0 + short_sl_pct / 100.0) if short_sl_pct > 0 else None
                sl_lbl = "空單盤中停損價"
                sl_val = f"{sl_px:,.2f}" if sl_px else "未啟用"
                sl_sub = f"+{short_sl_pct:g}% 觸價停損" if sl_px else ""
            exit_cond = "破年線 + 死叉" if is_long else f"{cross_ma_type}{len_fast} > {cross_ma_type}{len_slow} 金叉"
            st.markdown(
                f'<div class="kpi-strip-3">'
                f'<div class="kpi-cell"><div class="kpi-cell-lbl">00631L 進場成本</div>'
                f'<div class="kpi-cell-val">{s["ep"]:,.2f}</div>'
                f'<div class="kpi-cell-sub" style="color:{UP if ret_now>=0 else DN}">{ret_now:+.2f}%（{s["since"]} 進場）</div></div>'
                f'<div class="kpi-cell"><div class="kpi-cell-lbl">{sl_lbl}</div>'
                f'<div class="kpi-cell-val" style="color:#d1d5db">{sl_val}</div>'
                f'<div class="kpi-cell-sub">{sl_sub}</div></div>'
                f'<div class="kpi-cell"><div class="kpi-cell-lbl">訊號出場條件</div>'
                f'<div class="kpi-cell-val" style="color:#f0cf7d">{exit_cond}</div>'
                f'<div class="kpi-cell-sub">次日開盤執行</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        strat_markers = []
        for t in s["trades"]:
            is_long = "多" in str(t.get("方向", ""))
            strat_markers.append({
                "time": str(t["進場日"]),
                "position": "belowBar" if is_long else "aboveBar",
                "color": UP if is_long else "#38bdf8",
                "shape": "arrowUp" if is_long else "arrowDown",
                "text": f"{'多' if is_long else '空'} @{t['進場價']}",
            })
            strat_markers.append({
                "time": str(t["出場日"]),
                "position": "aboveBar" if is_long else "belowBar",
                "color": "#e0b85c",
                "shape": "circle",
                "text": f"平 {t['報酬率']}",
            })
        if s.get("pos") and s.get("since"):
            is_long = s["pos"] > 0
            strat_markers.append({
                "time": str(s["since"]),
                "position": "belowBar" if is_long else "aboveBar",
                "color": UP if is_long else "#38bdf8",
                "shape": "arrowUp" if is_long else "arrowDown",
                "text": f"持{'多' if is_long else '空'} @{s['ep']:.2f}",
            })
        strat_markers.sort(key=lambda x: x["time"])

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    with st.container(key="chart_card_s"):
        l, r = st.columns([5.2, 1.8], vertical_alignment="center")
        l.markdown(f"<div class='ttl'>00631L<span class='sym'>{SYM} · 元大台灣50正2</span></div>", unsafe_allow_html=True)
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf2")
        if tf == "分時圖":
            d = load_5m_today(SYM)
            if d.empty:
                st.warning("目前抓不到 5 分 K 分時資料(可能休市或 Yahoo 暫時無回應)。")
            else:
                last_d = df.index[-1] if not df.empty else None
                last_d_str = pd.Timestamp(last_d).strftime("%Y-%m-%d") if last_d is not None else ""
                off_days = set(df.attrs.get("official_days", [])) if not df.empty else set()
                has_official_close = (
                    last_d is not None
                    and (last_d_str in off_days or pd.Timestamp(last_d).date() < datetime.now(TZ).date())
                )
                components.html(intraday_html(
                    d, prev_close(df, d), h=390, step=300, floor=0.5, dec=2, mm=0.01,
                    session_close=(float(df["Close"].iloc[-1]) if has_official_close else None),
                    session_date=(last_d if has_official_close else None)), height=400)
        else:
            components.html(daily_html(df, h=560, n=600, is_amount=False, markers=strat_markers), height=560)

    if s["trades"]:
        st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
        with st.container(key="trade_card"):
            st.markdown(f"<div class='fl-h'>最近 10 筆模擬交易<small>共累積 {len(s['trades'])} 筆</small></div>", unsafe_allow_html=True)
            rows_html = []
            for t in s["trades"][-10:][::-1]:
                is_l = "多" in str(t.get("方向", ""))
                ret_s = str(t.get("報酬率", "0%"))
                ret_clr = UP if not ret_s.startswith("-") else DN
                rows_html.append(
                    f'<tr>'
                    f'<td class="c"><span class="dir-tag {"l" if is_l else "s"}">{"多" if is_l else "空"}</span></td>'
                    f'<td class="c">{_esc(t["進場日"])}</td>'
                    f'<td class="l">{_esc(t["進場標籤"])}</td>'
                    f'<td>{float(t["進場價"]):,.2f}</td>'
                    f'<td class="c">{_esc(t["出場日"])}</td>'
                    f'<td class="l">{_esc(t["出場標籤"])}</td>'
                    f'<td>{float(t["出場價"]):,.2f}</td>'
                    f'<td style="color:{ret_clr};font-weight:800">{_esc(ret_s)}</td>'
                    f'</tr>'
                )
            st.markdown(
                '<div class="qt-tbl-wrap"><table class="qt-tbl"><thead><tr>'
                '<th class="c">方向</th><th class="c">進場日</th><th class="l">進場標籤</th><th>進場價</th>'
                '<th class="c">出場日</th><th class="l">出場標籤</th><th>出場價</th><th>報酬率</th>'
                f'</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>',
                unsafe_allow_html=True,
            )
    if s.get("blocked_orders"):
        with st.expander("⚠️ 回測中因一字漲跌停而未成交的委託"):
            st.caption("這些訊號不會計入成交與損益；持倉會保留，後續交易日再依策略訊號判斷。")
            st.dataframe(pd.DataFrame(s["blocked_orders"][::-1]), hide_index=True, use_container_width=True)

# ───────────────────────── 頁面三：匯率 (USD/TWD、外資期貨空單、美股四大指數與台積電 ADR) ─────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def load_us_indices_and_tsm():
    targets = [
        ("dji", "道瓊工業", "^DJI"),
        ("sp", "標普 500", "^GSPC"),
        ("ixic", "那斯達克", "^IXIC"),
        ("sox", "費城半導體", "^SOX"),
        ("tsm", "台積電 ADR", "TSM"),
    ]
    def _one(item):
        key, label, sym = item
        try:
            d = load_daily(sym, period="1mo")
            if d.empty:
                return key, {"label": label, "sym": sym, "ok": False}
            c = float(d["Close"].iloc[-1])
            p = float(d["Close"].iloc[-2]) if len(d) >= 2 else c
            chg = c - p
            pct = (chg / p * 100.0) if p else 0.0
            dt_str = pd.Timestamp(d.index[-1]).strftime("%Y/%m/%d")
            return key, {"label": label, "sym": sym, "ok": True, "close": c, "chg": chg, "pct": pct, "date": dt_str}
        except Exception:
            return key, {"label": label, "sym": sym, "ok": False}

    out = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for k, v in ex.map(_one, targets):
            out[k] = v
    return out

def fx_page():
    daily = load_daily(FX_TICKER, period="max")
    d_intra = load_fx_intraday()
    with st.container(key="chart_card_fx"):
        l, r = st.columns([5.2, 1.8], vertical_alignment="center")
        fx_quote = ""
        cur_fx = None
        prev_fx = None
        if not d_intra.empty:
            cur_fx = float(d_intra["Close"].iloc[-1])
        elif not daily.empty:
            cur_fx = float(daily["Close"].iloc[-1])
        if not daily.empty:
            prev_fx = float(daily["Close"].iloc[-2]) if len(daily) >= 2 else float(daily["Close"].iloc[-1])
        if cur_fx is not None and prev_fx:
            chg = cur_fx - prev_fx
            pct = (chg / prev_fx * 100.0) if prev_fx else 0.0
            clr = DN if chg >= 0 else UP
            fx_quote = (
                f'<div class="quote-strip">'
                f'<span class="quote-main">{cur_fx:.4f}</span>'
                f'<span class="quote-chg" style="color:{clr}">{chg:+.4f} ({pct:+.2f}%)</span>'
                f'<span class="quote-meta">綠＝台幣貶值／台股偏空；紅＝台幣升值／台股偏多</span>'
                f'</div>'
            )
        l.markdown(
            f'<div class="ttl-block"><div class="ttl">美元兌新台幣<span class="sym">USD/TWD ({FX_TICKER})</span></div>{fx_quote}</div>',
            unsafe_allow_html=True,
        )
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf_fx")
        if tf == "分時圖":
            if daily.empty and d_intra.empty:
                st.warning("目前抓不到匯率分時與日線資料，請稍後再試。")
            else:
                components.html(fx_intraday_html(d_intra, h=390, daily=daily), height=400)
        elif daily.empty:
            st.warning("匯率日線資料載入失敗。")
        else:
            components.html(daily_line_html(daily, h=560, n=600), height=560)

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    with st.container(key="fx_flow_card"):
        with st.spinner("讀取期交所近 10 日外資台指期未平倉空單…"):
            fx_days = last_10_taifex_fx_oi()
        if fx_days:
            components.html(fx_oi_html(fx_days), height=165, scrolling=False)
        else:
            st.warning("目前無法取得期交所外資台指期未平倉資料。")

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)
    with st.container(key="us_mkt_card"):
        with st.spinner("讀取美股四大指數與台積電 ADR 最新收盤…"):
            us = load_us_indices_and_tsm()
        dates = [v.get("date") for v in us.values() if v.get("ok") and v.get("date")]
        ref_d = max(dates) if dates else "未知"
        st.markdown(
            f"<div class='fl-h'>美股四大指數與台積電 ADR"
            f"<small>最新美股收盤基準日：{ref_d} · 台股慣例紅漲綠跌</small></div>",
            unsafe_allow_html=True,
        )
        cards = []
        for k in ("dji", "sp", "ixic", "sox", "tsm"):
            it = us.get(k, {})
            if not it.get("ok"):
                cards.append(
                    f'<div class="snap-card">'
                    f'<div class="snap-lbl">{it.get("label", k)}</div>'
                    f'<div class="snap-val">--</div>'
                    f'<div class="snap-chg" style="color:#7d8594">未取得</div>'
                    f'</div>'
                )
                continue
            clr = UP if it["pct"] >= 0 else DN
            arr = "▲" if it["pct"] > 0 else ("▼" if it["pct"] < 0 else "—")
            cards.append(
                f'<div class="snap-card">'
                f'<div class="snap-lbl">{it["label"]} <span style="color:#7d8594;font-size:.8rem;font-family:\'JetBrains Mono\',monospace">{it["sym"]}</span></div>'
                f'<div class="snap-val">{it["close"]:,.2f}</div>'
                f'<div class="snap-chg" style="color:{clr}">{arr} {it["chg"]:+,.2f}（{it["pct"]:+.2f}%）</div>'
                f'</div>'
            )
        st.markdown(f'<div class="snap-grid">{"".join(cards)}</div>', unsafe_allow_html=True)

# ───────────────────────── 頁面四：探探（獨立 favorites 雲端表 ＋ 零等待背景解析與即時通知） ─────────────────────────
GH_DATA_BRANCH = "data"
GH_DB_PATH = "tantan_db.json"


def _get_secret(key, default=""):
    try:
        val = st.secrets.get(key, default)
        return str(val).strip() if val is not None else default
    except Exception:
        return default


def _gh_cfg():
    token = _get_secret("GITHUB_TOKEN", "")
    repo = _get_secret("GITHUB_REPO", "big000/-")
    if not token or not repo:
        return None, None
    return token, repo


@st.cache_resource
def _get_bg_manager():
    """跨互動背景工作管理中心：
    - ai_exec: 最多 3 條執行緒並行呼叫 Gemini 深度解析（不卡畫面，滑片零等待）
    - gh_exec: 單一序列化執行緒寫入 GitHub data 分支（保證連滑不撞 409 SHA 衝突）
    """
    return {
        "lock": threading.Lock(),
        "ai_exec": ThreadPoolExecutor(max_workers=2, thread_name_prefix="gemini_ai"),
        "gh_exec": ThreadPoolExecutor(max_workers=1, thread_name_prefix="gh_sync"),
        "ai_jobs": {},          # video_id -> dict
        "model_cooldowns": {},  # model_name -> unix_ts
        "gh_pending": 0,
        "gh_last_err": "",
        "gh_last_ok_at": "",
    }


def _gh_fetch_db_with_err(token: str, repo: str):
    url = f"https://api.github.com/repos/{repo}/contents/{GH_DB_PATH}"
    hdrs = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Cache-Control": "no-cache",
    }
    try:
        r = requests.get(url, headers=hdrs, params={"ref": GH_DATA_BRANCH, "_t": int(time.time())}, timeout=12)
        if r.status_code != 200:
            try:
                api_msg = r.json().get("message", "")
            except Exception:
                api_msg = ""
            if r.status_code == 401:
                return None, None, f"HTTP 401（{api_msg}）：GITHUB_TOKEN 無效、過期或貼錯，請重新檢查 Streamlit Secrets。"
            if r.status_code == 403:
                return None, None, f"HTTP 403（{api_msg}）：GITHUB_TOKEN 權限不足，請確認已對 `{repo}` 開啟 Contents: Read and write。"
            if r.status_code == 404:
                return None, None, f"HTTP 404（{api_msg}）：在 `{repo}` 找不到 `{GH_DATA_BRANCH}` 分支或 `{GH_DB_PATH}`。請確認已建立 `.github/workflows/yt_auto.yml` 並至 GitHub Actions 手動執行一次排程。"
            return None, None, f"HTTP {r.status_code}：{api_msg or 'GitHub API 回傳異常'}"
        payload = r.json()
        b64_content = payload.get("content", "")
        if not b64_content and payload.get("sha"):
            rb = requests.get(f"https://api.github.com/repos/{repo}/git/blobs/{payload['sha']}", headers=hdrs, timeout=15)
            if rb.status_code != 200:
                return None, None, f"讀取大檔案 Blob 失敗（HTTP {rb.status_code}）"
            b64_content = rb.json().get("content", "")
        raw = base64.b64decode(b64_content).decode("utf-8")
        return json.loads(raw), payload["sha"], ""
    except Exception as e:
        return None, None, f"連線異常：{e}"


def _gh_fetch_db(token: str, repo: str):
    db, sha, _ = _gh_fetch_db_with_err(token, repo)
    return db, sha


def _gh_mutate_db_raw(token: str, repo: str, mutator_fn, commit_msg: str) -> tuple[bool, str, str]:
    """執行緒安全版 GitHub 寫入（完全不碰 st.session_state / st.secrets，可供背景執行緒呼叫）。"""
    if not token or not repo:
        return False, "Streamlit Secrets 未設定 GITHUB_TOKEN，無法同步到雲端。", ""
    url = f"https://api.github.com/repos/{repo}/contents/{GH_DB_PATH}"
    hdrs = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Cache-Control": "no-cache",
    }
    last_err = "未知錯誤"
    for attempt in range(5):
        db, sha, fetch_err = _gh_fetch_db_with_err(token, repo)
        if db is None:
            return False, f"讀取雲端資料庫失敗：{fetch_err}", ""
        db.setdefault("favorites", [])
        mutator_fn(db)
        now_tw_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
        db["updated_at"] = now_tw_str
        encoded = base64.b64encode(json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
        try:
            resp = requests.put(
                url,
                headers=hdrs,
                json={"message": commit_msg, "content": encoded, "branch": GH_DATA_BRANCH, "sha": sha},
                timeout=18,
            )
            if resp.status_code in (200, 201):
                return True, "", now_tw_str
            try:
                api_msg = resp.json().get("message", "")
            except Exception:
                api_msg = resp.text[:160]
            if resp.status_code in (409, 422):
                last_err = f"HTTP {resp.status_code} 併發寫入衝突（{api_msg}）"
                time.sleep(0.55 * (attempt + 1))
                continue
            if resp.status_code == 401:
                last_err = f"HTTP 401（{api_msg}）：GITHUB_TOKEN 無效或已過期，請更新 Streamlit Secrets。"
                break
            if resp.status_code == 403:
                last_err = f"HTTP 403（{api_msg}）：GITHUB_TOKEN 缺少寫入權限！請對 `{repo}` 開啟 Contents: Read and write（或勾選 repo）並更新 Secrets。"
                break
            if resp.status_code == 404:
                last_err = f"HTTP 404（{api_msg}）：找不到 `{repo}` 的 `{GH_DATA_BRANCH}` 分支或寫入權限受限。"
                break
            last_err = f"HTTP {resp.status_code}：{api_msg or 'GitHub 寫入失敗'}"
            break
        except Exception as e:
            last_err = f"網路連線異常：{e}"
            time.sleep(0.5)
    return False, last_err, ""


def _gh_mutate_db_with_err(mutator_fn, commit_msg: str) -> tuple[bool, str]:
    token, repo = _gh_cfg()
    ok, err, ts_str = _gh_mutate_db_raw(token, repo, mutator_fn, commit_msg)
    mgr = _get_bg_manager()
    with mgr["lock"]:
        if ok:
            mgr["gh_last_err"] = ""
            mgr["gh_last_ok_at"] = ts_str
        else:
            mgr["gh_last_err"] = err
    if ok:
        st.session_state["tt_updated_at"] = ts_str
        st.session_state["tt_last_sync_ts"] = time.time()
    return ok, err


def _gh_mutate_db(mutator_fn, commit_msg: str) -> bool:
    ok, _ = _gh_mutate_db_with_err(mutator_fn, commit_msg)
    return ok


def _enqueue_gh_mutate(mutator_fn, commit_msg: str, token: str = None, repo: str = None):
    """零等待背景序列化寫入：立刻返回讓畫面秒切換，寫入失敗會透過 mgr['gh_last_err'] 立即回報。"""
    if token is None or repo is None:
        token, repo = _gh_cfg()
    mgr = _get_bg_manager()
    if not token or not repo:
        with mgr["lock"]:
            mgr["gh_last_err"] = "Streamlit Secrets 未設定 GITHUB_TOKEN，無法同步到雲端。"
        return
    with mgr["lock"]:
        mgr["gh_pending"] += 1

    def _job():
        try:
            ok, err, ts_str = _gh_mutate_db_raw(token, repo, mutator_fn, commit_msg)
            with mgr["lock"]:
                if ok:
                    mgr["gh_last_err"] = ""
                    mgr["gh_last_ok_at"] = ts_str
                else:
                    mgr["gh_last_err"] = err
        finally:
            with mgr["lock"]:
                mgr["gh_pending"] = max(0, mgr["gh_pending"] - 1)

    mgr["gh_exec"].submit(_job)


def _esc(val) -> str:
    return html_lib.escape(str(val or ""), quote=True)


def _parse_ai_obj(v: dict):
    parsed = v.get("ai_analysis")
    if isinstance(parsed, str) and parsed:
        try:
            parsed = json.loads(parsed)
        except Exception:
            parsed = None
    return parsed if isinstance(parsed, dict) else None


def _build_long_video_prompt(v: dict, summary_section: str = "") -> str:
    channel = v.get("channel", "")
    title = v.get("title", "")
    duration_str = v.get("duration_str", "")
    url = v.get("url", "")
    preview_text = v.get("preview_text", "") or "（影片未提供簡介與章節）"

    return f"""# 角色設定

你是一位具有機構投資研究、總體經濟分析、台股與美股實戰經驗的資深量化交易研究員。

你的專長包含：

1. 總體經濟與全球資金流向分析。
2. 台股、美股、ETF、產業供應鏈研究。
3. 技術分析、籌碼分析與市場微結構。
4. Python 量化指標開發與歷史回測。
5. 趨勢追蹤、均值回歸、動能、波動率及風險管理策略。
6. 統計驗證、過度擬合檢查與策略穩健性分析。

你的任務不是單純替影片寫摘要，而是將影片中的財經知識轉換成「交易者可以理解、觀察、計算、驗證，甚至開發成交易策略」的研究成果。

# 研究目標

請直接讀取並深度分析以下 YouTube 影片的完整內容。

嚴禁只根據標題、影片簡介或搜尋摘要推測影片內容。

如果無法取得完整影片、字幕或逐字稿，必須明確指出實際讀取範圍與限制，不得假裝已經看完整部影片。

【影片資訊】

- 頻道：{channel}
- 標題：{title}
- 片長：{duration_str}
- 連結：{url}
- 原片章節／簡介線索：
{preview_text}{summary_section}

---

# 第一部分：影片核心觀點與市場定調

請先回答：

1. 這部影片最重要的核心觀點是什麼？
2. 講者究竟想表達什麼市場邏輯？
3. 對短線（1～4週）、中線（1～2季）、長線（2季以上）的看法分別為何？
4. 講者的論點主要建立在總經、產業、籌碼、技術面，還是資金流動？
5. 哪些觀點真正具有交易價值，哪些只是市場評論？

必須區分：
- 已發生且有資料支持的事實。
- 講者根據事實提出的推論。
- 講者對未來的預測。
- AI 自己額外提出的解讀。

不可將四者混為一談。

# 第二部分：完整論述與因果傳導鏈

依照影片原本的脈絡，整理4～8個重要論點。

每個論點使用以下架構：

1. 講者的原始觀點。
2. 背後的經濟學、金融學或市場運作原理。
3. 影響市場的傳導機制。
4. 對台股、美股、產業或資金面的可能影響。
5. 這個影響需要多久才可能反映在市場價格上？
6. 有哪些數據可以驗證這個論點？

如果有影片時間軸，請附上時間戳記。

# 第三部分：關鍵數據、價位與投資標的

完整保留影片中的具體數據，不得自行修改或省略重要數值。

包含：

- 台股加權指數、櫃買指數、0050及重要ETF。
- 美股主要指數、費半、個股。
- 美國公債殖利率、美元指數、台幣匯率。
- 外資、投信、自營商買賣超。
- 台指期未平倉量與外資多空部位。
- 融資融券、成交量、週轉率。
- EPS、營收、毛利率、自由現金流。
- 本益比、股價淨值比及其他估值指標。
- 產業庫存、資本支出、供需與報價。

請整理成：

| 指標／標的 | 影片提及數值 | 講者解讀 | 對交易的意義 |
|---|---|---|---|

如果影片沒有提供數據，請標註「影片未提供」，不可自行補造。

# 第四部分：身為交易者，我真正能學到什麼？

這是整份研究最重要的部分。

不要只告訴我講者看多或看空，而是要告訴我如何把這些觀念運用在實際交易。

請從以下角度分析(不須全部列出來，挑你覺得最重要的即可)：

1. 市場判斷：我能否利用這些資訊判斷多空環境？
2. 趨勢辨識：哪些資訊可以協助我辨認趨勢開始、延續或反轉？
3. 進場時機：哪些數據可以作為買進或放空的觸發條件？
4. 出場時機：哪些條件代表原本的交易邏輯不再成立？
5. 風險管理：這些資訊是否能協助我降低回撤或控制槓桿？
6. 資產配置：是否能協助我在股票、ETF、現金或避險部位之間調整？

請特別區分：

- 可以直接用於交易的知識。
- 只能作為市場環境濾網的知識。
- 適合長期投資，但不適合短線交易的知識。
- 目前缺乏證據，不建議直接拿來交易的知識。

# 第五部分：量化指標開發（核心研究）(不硬性規定，有才回答5-7，沒有的話直接跳到八)

請從影片的論點中，找出值得轉換成量化指標的概念。

目標是將原本抽象的財經觀點，轉換成 Python 可以計算的變數。

每個候選指標必須包含：

1. 指標名稱。
2. 想測量的市場現象。
3. 背後的金融邏輯。
4. 所需資料欄位。
5. 資料來源建議。
6. 計算公式或 Python 實作邏輯。
7. 指標數值如何解讀。
8. 適合使用的時間週期（日、週、月或盤中）。
9. 可能的領先、同步或落後特性。
10. 指標的潛在缺陷。

例如：

【範例：市場風險偏好指標】

如果影片提到市場資金正在從防禦型資產轉向成長型資產，可以研究：

- 費半指數／標普500相對強弱。
- 高收益債與公債的相對報酬。
- 台股電子類股／金融類股相對強弱。
- 上漲家數／下跌家數。
- 成交量加權的市場廣度。

但不得為了湊數而硬塞指標。

請依照影片內容提出真正具有邏輯關聯的指標。

# 第六部分：從指標發展成可回測的交易策略(沒有的話也不硬性規定)

請判斷哪些觀點有機會發展成具體策略。

每個策略必須包含：

【策略基本資料】
- 策略名稱。
- 策略核心假設。
- 適用市場（台股、美股、ETF、期貨）。
- 適用時間週期。
- 適合趨勢型、震盪型或特定市場環境。

【交易規則】
- 進場條件。
- 出場條件。
- 做多條件。
- 做空條件（若適用）。
- 平倉與反手條件。
- 倉位配置。
- 風險控制方式。

【量化邏輯】
請盡可能使用明確的數學公式、條件判斷及變數名稱。

避免使用「市場氣氛良好」、「籌碼偏多」、「適當加碼」等無法直接程式化的描述。

如果某項條件無法直接量化，請明確說明原因。

至少評估以下策略方向，但不需要全部採用：

1. 總經環境濾網。
2. 趨勢追蹤。
3. 動能與相對強弱。
4. 波動率與風險控管。
5. 籌碼與資金流向。
6. 市場廣度。
7. 多空切換。
8. 跨資產訊號。

# 第七部分：回測可行性與統計驗證

對每一個值得開發的指標或策略，評估：

1. 歷史資料是否容易取得？
2. 資料頻率是否足夠？
3. 是否存在資料公布時間差？
4. 是否存在未來函數或前視偏誤？
5. 是否有倖存者偏差？
6. 是否容易過度擬合？
7. 是否需要考慮手續費、交易稅、滑價、融資成本？
8. 是否適合樣本外測試？

如果可以進行回測，是否建議使用：
關注指標
- CAGR：年化複合報酬率。
- MDD：最大回撤。
- Sharpe Ratio：夏普值。
- Sortino Ratio：索提諾值。
- Calmar Ratio：年化報酬／最大回撤。
- Profit Factor：獲利因子。
- Win Rate：勝率。
- Expectancy：單筆交易期望值。
- Exposure：資金曝險時間。
- Turnover：資金周轉率。

不能只憑勝率或總報酬判斷策略優劣。

若影片提出的論點缺乏足夠資料或歷史樣本，應該標示「待驗證」，不能直接宣稱策略有效。

# 第八部分：反方壓力測試與論點失效條件

請站在專業交易員及量化研究員的角度：

1. 找出講者可能忽略的2～5個風險。
2. 找出論述中可能存在的因果倒置或邏輯跳躍。
3. 哪些因素可能讓講者的預測完全錯誤？
4. 哪些數據或價格變化代表原本的市場劇本失效？
5. 是否存在其他合理的解釋？



最後回答三個問題：

1. 如果我是實際操作台股ETF的交易者，這部影片最值得帶走的三個觀念是什麼？
2. 哪一個量化指標最值得優先開發？為什麼？
3. 如果要將這部影片的知識轉換成一個 Python 回測專案，你會建議從哪個方向開始？

---

# 嚴格執行原則

1. 不得捏造影片內容、數據、講者觀點或時間戳。
2. 必須明確區分講者原話、AI 推論與待驗證假設。
3. 不要為了產生策略而強行將每個觀點轉成交易訊號。
4. 不要任意使用固定百分比門檻，應優先考慮市場結構、相對強弱、波動率標準化及統計分布。
5. 不要只追求最高歷史報酬，必須考慮回撤、交易頻率、資金效率與實際執行成本。
6. 如果使用外部資料補充影片內容，必須附上來源與資料日期，且不得將外部資料誤認為影片原始內容。
7. 如果缺乏足夠資訊，請直接說明，不得自行補完。
8. 研究的最終目標是建立可重複驗證、可實際執行且具有風險控制能力的交易知識，而不是替講者的觀點背書。"""


def _build_copy_prompt(v: dict) -> tuple[str, bool]:
    """
    獨立複製提示詞產生器：
    - 若影片未超過 1 小時（非 too_long 且片長 <= 3600 秒）且已有站內摘要：將站內既有摘要一併放入提示詞中，搭配完整研究框架。
    - 否則（無摘要或超過 1 小時）：回傳完整研究提示詞直接從影片產出。
    回傳 (prompt_text, has_summary_embedded)。
    """
    parsed = _parse_ai_obj(v)
    dur_sec = int(v.get("duration_sec") or 0)
    under_one_hour = (v.get("summary_status") != "too_long") and (dur_sec <= 3600)

    if under_one_hour and parsed and (parsed.get("one_liner") or parsed.get("core_arguments")):
        lines = []
        if parsed.get("one_liner"):
            lines.append(f"• 核心結論：{parsed['one_liner']}")
        if parsed.get("market_stance"):
            lines.append(f"• 多空立場：{parsed['market_stance']}")
        if parsed.get("core_arguments"):
            lines.append("• 主要論述：")
            for idx, arg in enumerate(parsed["core_arguments"], 1):
                lines.append(f"  {idx}. {arg}")
        if parsed.get("key_data_points"):
            lines.append("• 關鍵數據與價位：")
            for pt in parsed["key_data_points"]:
                lines.append(f"  - {pt}")
        td = parsed.get("trading_details") or {}
        if td:
            lines.append("• 交易延伸細節：")
            if td.get("targets_and_sectors"):
                lines.append(f"  - 標的與產業鏈：{td['targets_and_sectors']}")
            if td.get("strategy_and_mindset"):
                lines.append(f"  - 交易策略與心法：{td['strategy_and_mindset']}")
            if td.get("risks_and_counterpoints"):
                lines.append(f"  - 風險與反面情境：{td['risks_and_counterpoints']}")
        if parsed.get("actionable_checklist"):
            lines.append("• 實戰追蹤清單：")
            for c in parsed["actionable_checklist"]:
                lines.append(f"  - {c}")

        summary_block = "\n".join(lines)
        summary_section = f"\n\n【站內既有摘要（供參考與深化延伸，請一併核對並完成下方完整研究分析）】\n{summary_block}"
        return _build_long_video_prompt(v, summary_section=summary_section), True

    return _build_long_video_prompt(v), False


def _render_copy_prompt_button(v: dict, label: str = "📋 複製提示詞"):
    """純複製提示詞按鈕（不開新分頁、不綁收藏）。"""
    prompt_txt, has_sum = _build_copy_prompt(v)
    prompt_json = json.dumps(prompt_txt)
    done_txt = "✅ 已複製提示詞（已內含站內摘要）" if has_sum else "✅ 已複製提示詞"
    sub_hint = "（含摘要）" if has_sum else ""
    btn_label = _esc(f"{label}{sub_hint}")
    done_json = json.dumps(done_txt)
    orig_json = json.dumps(f"{label}{sub_hint}")
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:transparent;font-family:"Plus Jakarta Sans","Noto Sans TC",-apple-system,"Microsoft JhengHei",sans-serif;overflow:hidden}}
button{{
  width:100%;height:42px;box-sizing:border-box;cursor:pointer;
  background:#252033;color:#ffd166;border:1.5px solid rgba(240,196,77,.48);
  border-radius:10px;font-weight:800;font-size:.94rem;font-family:inherit;
  display:flex;align-items:center;justify-content:center;gap:6px;transition:all .14s ease;
}}
button:hover{{background:#302944;border-color:#ffd166;color:#ffffff}}
button.copied{{background:rgba(34,197,94,.20);border-color:#22c55e;color:#86efac}}
</style></head><body>
<button id="b" onclick="doCopy()">{btn_label}</button>
<script>
const P={prompt_json}, DONE={done_json}, ORIG={orig_json};
function doCopy(){{
  const ta=document.createElement('textarea');
  ta.value=P;ta.style.position='fixed';ta.style.opacity='0';
  document.body.appendChild(ta);ta.select();
  try{{document.execCommand('copy');}}catch(e){{}}
  document.body.removeChild(ta);
  if(navigator.clipboard) navigator.clipboard.writeText(P).catch(()=>{{}});
  const b=document.getElementById('b');
  b.classList.add('copied');b.textContent=DONE;
  setTimeout(()=>{{b.classList.remove('copied');b.textContent=ORIG;}},2200);
}}
</script></body></html>"""
    components.html(html, height=44, scrolling=False)


def _render_long_video_copy_bar(v: dict):
    st.markdown(
        '<div class="tt-report-wrap">'
        '<div class="tt-report-hdr"><div class="tt-report-title">🎙️ 長影片（&gt;60 分鐘）提示詞模式</div>'
        '<span class="tt-stance-pill">超過 1 小時不自動背景濃縮</span></div>'
        '<div style="color:#dcd8ea;font-size:1.06rem;line-height:1.78">'
        '此影片超過 60 分鐘，已略過背景自動解析。請直接點擊下方或左側的 <b>「📋 複製提示詞」</b> 按鈕取得完整量化研究提示詞，貼到 Gemini 或 NotebookLM 即可。'
        '</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    _render_copy_prompt_button(v, label="📋 複製長影片解析提示詞")


def _make_fav_record(v: dict, pool: str) -> dict:
    """建立要獨立寫進 tantan_db.json['favorites'] 的完整收藏快照（就像 blacklist 一樣獨立保存）。"""
    rec = {
        "video_id": v.get("video_id", ""),
        "channel_id": v.get("channel_id", ""),
        "channel": v.get("channel", ""),
        "category": v.get("category", ""),
        "source_tag": v.get("source_tag", ""),
        "source_keyword": v.get("source_keyword", ""),
        "title": v.get("title", ""),
        "url": v.get("url", ""),
        "thumbnail": v.get("thumbnail", ""),
        "duration_sec": int(v.get("duration_sec") or 0),
        "duration_str": v.get("duration_str", ""),
        "published_tw": v.get("published_tw", ""),
        "published_ts": int(v.get("published_ts") or 0),
        "has_chapters": bool(v.get("has_chapters")),
        "preview_text": v.get("preview_text", ""),
        "summary_status": v.get("summary_status", "pending"),
        "ai_analysis": v.get("ai_analysis"),
        "_pool": pool,
        "saved_at": datetime.now(TZ).strftime("%Y-%m-%d %H:%M"),
    }
    if rec["summary_status"] in ("none", "", None):
        rec["summary_status"] = "too_long" if rec["duration_sec"] > 3600 else "pending"
    return rec


def _extract_favorites_from_db(db: dict) -> list:
    """從獨立 `favorites` 表讀取收藏，並自動相容舊版 `saved_fav`/`bookmarked` 紀錄（依 video_id 去重）。"""
    by_vid = {}
    for f in db.get("favorites", []):
        vid = f.get("video_id")
        if vid:
            item = dict(f)
            item.setdefault("_pool", "tracked")
            by_vid[vid] = item
    # 向下相容舊版標記，並同步補入最新的 ai_analysis
    for pool_name, key in (("tracked", "tracked_feed"), ("discovery", "discovery_feed")):
        for v in db.get(key, []):
            vid = v.get("video_id")
            if not vid:
                continue
            if vid in by_vid:
                if v.get("summary_status") == "ready" and v.get("ai_analysis") and not by_vid[vid].get("ai_analysis"):
                    by_vid[vid]["summary_status"] = "ready"
                    by_vid[vid]["ai_analysis"] = v.get("ai_analysis")
            else:
                is_legacy_fav = (pool_name == "tracked" and bool(v.get("saved_fav"))) or (
                    pool_name == "discovery" and v.get("status") == "bookmarked"
                )
                if is_legacy_fav:
                    rec = _make_fav_record(v, pool_name)
                    rec["saved_at"] = v.get("swiped_at") or v.get("published_tw", "")
                    by_vid[vid] = rec
    favs = list(by_vid.values())
    favs.sort(key=lambda x: (str(x.get("saved_at") or ""), int(x.get("published_ts") or 0)), reverse=True)
    return favs


def _sync_swipe_bg(
    pool: str,
    video_id: str,
    new_status: str,
    summary_status: str = None,
    saved_fav: bool = None,
    fav_record: dict = None,
    remove_fav: bool = False,
    src_keyword: str = "",
    channel_id: str = "",
    channel_name: str = "",
):
    """零等待背景同步滑動與獨立 favorites 表到 GitHub `data` 分支。"""
    now_str = "" if new_status == "unread" else datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

    def _mutate(db: dict):
        feed_key = "tracked_feed" if pool == "tracked" else "discovery_feed"
        for v in db.get(feed_key, []):
            if v.get("video_id") == video_id:
                v["status"] = new_status
                v["swiped_at"] = now_str
                if summary_status is not None:
                    v["summary_status"] = summary_status
                if saved_fav is not None:
                    v["saved_fav"] = saved_fav
                break

        favs = db.setdefault("favorites", [])
        if fav_record is not None:
            hit_f = next((x for x in favs if x.get("video_id") == video_id), None)
            if hit_f:
                hit_f.update(fav_record)
            else:
                favs.insert(0, fav_record)
        elif remove_fav:
            db["favorites"] = [x for x in favs if x.get("video_id") != video_id]

        if pool == "discovery":
            if src_keyword and new_status in ("bookmarked", "liked", "passed"):
                for kr in db.get("keywords", []):
                    if kr.get("keyword") == src_keyword:
                        w = float(kr.get("weight") or 5.0)
                        if new_status == "bookmarked":
                            kr["weight"] = round(min(20.0, w + 6.0), 2)
                            kr["likes"] = int(kr.get("likes") or 0) + 1
                        elif new_status == "liked":
                            kr["weight"] = round(min(20.0, w + 4.5), 2)
                            kr["reads"] = int(kr.get("reads") or 0) + 1
                        else:
                            kr["weight"] = round(max(0.0, w - 3.5), 2)
                            kr["passes"] = int(kr.get("passes") or 0) + 1
                        break
            if channel_id:
                bl = db.setdefault("blacklist", [])
                hit = next((b for b in bl if b.get("channel_id") == channel_id), None)
                if new_status == "passed":
                    if hit:
                        hit["pass_count"] = int(hit.get("pass_count") or 0) + 1
                        hit["is_blocked"] = hit["pass_count"] >= 3
                        hit["updated_at"] = now_str
                    else:
                        bl.append({
                            "channel_id": channel_id, "channel_name": channel_name,
                            "pass_count": 1, "is_blocked": False, "updated_at": now_str,
                        })
                elif new_status in ("bookmarked", "liked") and hit and not bool(hit.get("is_blocked")) and int(hit.get("pass_count") or 0) > 0:
                    hit["pass_count"] = max(0, int(hit.get("pass_count") or 0) - 1)
                    hit["updated_at"] = now_str

    _enqueue_gh_mutate(_mutate, f"Sync {pool}:{video_id} -> {new_status}")


def _save_keywords_to_db(df_edited: pd.DataFrame) -> bool:
    today_str = datetime.now(TZ).strftime("%Y-%m-%d")
    cleaned = []
    for _, r in df_edited.iterrows():
        kw = str(r.get("keyword") or "").strip()
        if not kw or kw.lower() == "nan":
            continue
        ktype = str(r.get("type") or "dynamic").strip()
        if ktype not in ("evergreen", "dynamic"):
            ktype = "dynamic"
        axis = str(r.get("axis") or ("動態趨勢" if ktype == "dynamic" else "總經資金")).strip()
        try:
            w = round(min(20.0, max(0.0, float(r.get("weight")))), 2)
        except Exception:
            w = 5.0
        cleaned.append({
            "keyword": kw, "type": ktype, "axis": axis, "weight": w,
            "likes": int(r.get("likes") or 0) if pd.notna(r.get("likes")) else 0,
            "reads": int(r.get("reads") or 0) if pd.notna(r.get("reads")) else 0,
            "passes": int(r.get("passes") or 0) if pd.notna(r.get("passes")) else 0,
            "last_decay_date": str(r.get("last_decay_date") or today_str).strip() or today_str,
            "active": bool(r.get("active", True)),
        })

    def _mutate(db: dict):
        db["keywords"] = cleaned

    ok = _gh_mutate_db(_mutate, "Update keywords from web UI")
    if ok:
        st.session_state["tt_keywords"] = cleaned
    return ok


def _set_channel_block_in_db(channel_id: str, channel_name: str, is_blocked: bool, pass_count: int) -> bool:
    now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

    def _mutate(db: dict):
        bl = db.setdefault("blacklist", [])
        hit = next((b for b in bl if b.get("channel_id") == channel_id), None)
        if hit:
            hit["pass_count"] = pass_count
            hit["is_blocked"] = is_blocked
            hit["updated_at"] = now_str
        else:
            bl.append({
                "channel_id": channel_id, "channel_name": channel_name,
                "pass_count": pass_count, "is_blocked": is_blocked, "updated_at": now_str,
            })

    ok = _gh_mutate_db(_mutate, f"Set blacklist {channel_id} -> {is_blocked}")
    if ok:
        bl_local = st.session_state.setdefault("tt_blacklist", [])
        hit = next((b for b in bl_local if b.get("channel_id") == channel_id), None)
        if hit:
            hit["pass_count"], hit["is_blocked"], hit["updated_at"] = pass_count, is_blocked, now_str
        else:
            bl_local.append({
                "channel_id": channel_id, "channel_name": channel_name,
                "pass_count": pass_count, "is_blocked": is_blocked, "updated_at": now_str,
            })
    return ok


def _safe_parse_ai_json(raw_txt: str) -> tuple[dict | None, str]:
    """多層容錯 JSON 解析器：自動修補漏逗號、尾逗號、Markdown 圍欄與非標準換行。"""
    if not raw_txt:
        return None, "Gemini 回傳空白內容"
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(raw_txt).strip(), flags=re.S | re.I).strip()
    a, b = s.find("{"), s.rfind("}")
    if a != -1 and b != -1 and b > a:
        s = s[a:b + 1]

    for cand in (s, re.sub(r",\s*([}\]])", r"\1", s)):
        try:
            obj = json.loads(cand, strict=False)
            if isinstance(obj, dict):
                return obj, ""
        except Exception:
            pass

    # 修補常見漏逗號（例如陣列元素或鍵值行末忘記加逗號）
    repaired = re.sub(r",\s*([}\]])", r"\1", s)
    repaired = re.sub(r'("\s*)\n(\s*")', r'\1,\n\2', repaired)
    repaired = re.sub(r'(\]\s*)\n(\s*")', r'\1,\n\2', repaired)
    repaired = re.sub(r'(\}\s*)\n(\s*")', r'\1,\n\2', repaired)
    try:
        obj = json.loads(repaired, strict=False)
        if isinstance(obj, dict):
            return obj, ""
    except Exception as e:
        return None, str(e)
    return None, "回傳內容不是有效 JSON 物件"


def _build_app_ai_schema():
    return _genai_types.Schema(
        type=_genai_types.Type.OBJECT,
        properties={
            "one_liner": _genai_types.Schema(type=_genai_types.Type.STRING),
            "market_stance": _genai_types.Schema(type=_genai_types.Type.STRING),
            "core_arguments": _genai_types.Schema(type=_genai_types.Type.ARRAY, items=_genai_types.Schema(type=_genai_types.Type.STRING)),
            "key_data_points": _genai_types.Schema(type=_genai_types.Type.ARRAY, items=_genai_types.Schema(type=_genai_types.Type.STRING)),
            "trading_details": _genai_types.Schema(
                type=_genai_types.Type.OBJECT,
                properties={
                    "targets_and_sectors": _genai_types.Schema(type=_genai_types.Type.STRING),
                    "strategy_and_mindset": _genai_types.Schema(type=_genai_types.Type.STRING),
                    "risks_and_counterpoints": _genai_types.Schema(type=_genai_types.Type.STRING),
                },
                required=["targets_and_sectors", "strategy_and_mindset", "risks_and_counterpoints"],
            ),
            "actionable_checklist": _genai_types.Schema(type=_genai_types.Type.ARRAY, items=_genai_types.Schema(type=_genai_types.Type.STRING)),
        },
        required=["one_liner", "market_stance", "core_arguments", "key_data_points", "trading_details", "actionable_checklist"],
    )


def _parse_retry_delay_sec(err_str: str) -> float:
    m = re.search(r"retry(?:Delay['\"]?:\s*['\"]?| in )([0-9]+(?:\.[0-9]+)?)s", str(err_str or ""), re.I)
    if m:
        try:
            return min(75.0, max(8.0, float(m.group(1)) + 1.5))
        except Exception:
            pass
    return 25.0


def _is_transient_gemini_err(err_str: str) -> bool:
    s = str(err_str or "")
    low = s.lower()
    # 明確的 4xx 客戶端／權限錯誤不應被誤判為 503 伺服器暫時過載（例如 "YouTube video is unavailable"）
    if re.search(r"(?:['\"]code['\"]\s*:\s*|\bHTTP\s*|^|\s)(400|401|403|404)\b", s):
        return False
    if any(k in s for k in ("503", "UNAVAILABLE", "500", "502", "504", "INTERNAL", "DEADLINE_EXCEEDED")):
        return True
    return any(k in low for k in (
        "high demand", "overloaded", "timed out", "timeout",
        "connection reset", "temporarily unavailable",
    ))


def _extract_gemini_err_parts(err_str: str) -> dict:
    """從 google-genai 例外字串中精準抽取 HTTP code、status、reason 與原始 message。"""
    s = str(err_str or "").strip()
    code = ""
    m_code = re.search(r"(?:['\"]code['\"]\s*:\s*|\bHTTP\s*|^|\s)(400|401|403|404|429|500|502|503|504)\b", s)
    if m_code:
        code = m_code.group(1)

    status = ""
    m_st = re.search(r"['\"]status['\"]\s*:\s*['\"]([A-Z_]+)['\"]", s)
    if m_st:
        status = m_st.group(1)
    else:
        for cand_st in ("UNAUTHENTICATED", "PERMISSION_DENIED", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "NOT_FOUND", "INVALID_ARGUMENT", "DEADLINE_EXCEEDED", "INTERNAL"):
            if cand_st in s:
                status = cand_st
                break

    reason = ""
    m_rs = re.search(r"['\"]reason['\"]\s*:\s*['\"]([A-Z0-9_]+)['\"]", s)
    if m_rs:
        reason = m_rs.group(1)
    else:
        for cand_rs in ("ACCESS_TOKEN_TYPE_UNSUPPORTED", "API_KEY_INVALID", "API_KEY_SERVICE_BLOCKED", "API_KEY_HTTP_REFERRER_BLOCKED", "API_KEY_IP_ADDRESS_BLOCKED"):
            if cand_rs in s:
                reason = cand_rs
                break

    msg = ""
    m_msg = re.search(r"['\"]message['\"]\s*:\s*'((?:\\'|[^'])+)'", s)
    if not m_msg:
        m_msg = re.search(r'["\']message["\']\s*:\s*"((?:\\"|[^"])+)"', s)
    if m_msg:
        msg = m_msg.group(1).replace("\\n", " ").replace("\\'", "'").replace('\\"', '"').strip()
    else:
        msg = re.sub(r"\s+", " ", s).strip()

    return {
        "code": code,
        "status": status,
        "reason": reason,
        "message": msg[:260],
        "raw": s,
    }


def _format_gemini_err_zh(err_str: str, model_name: str = "", attempt_logs: list | None = None) -> str:
    """精準診斷錯誤類型，並一律保留 Google 原始錯誤碼與原始訊息，絕不掩蓋真因。"""
    p = _extract_gemini_err_parts(err_str)
    s = p["raw"]
    low = s.lower()
    code, status, reason, msg = p["code"], p["status"], p["reason"], p["message"]

    tag_parts = []
    if model_name:
        tag_parts.append(model_name)
    if code:
        tag_parts.append(f"HTTP {code}")
    if status:
        tag_parts.append(status)
    if reason and reason != status:
        tag_parts.append(reason)
    tag = f"[{' / '.join(tag_parts)}] " if tag_parts else ""

    if reason == "ACCESS_TOKEN_TYPE_UNSUPPORTED" or "access_token_type_unsupported" in low:
        diag = "金鑰驗證類型不被此模型／端點支援（AQ. 新版金鑰呼叫部分舊版 2.x 模型或未開通專案時會觸發此錯誤）"
    elif reason == "API_KEY_SERVICE_BLOCKED" or "api_key_service_blocked" in low:
        diag = "此 API Key 所屬專案尚未啟用 Generative Language API"
    elif "leaked" in low or reason == "API_KEY_INVALID" or "api_key_invalid" in low or "api key not valid" in low:
        diag = "GEMINI_API_KEY 無效或已被 Google 停用（請至 Google AI Studio 檢查或重發）"
    elif reason in ("API_KEY_IP_ADDRESS_BLOCKED", "API_KEY_HTTP_REFERRER_BLOCKED"):
        diag = "GEMINI_API_KEY 設了 IP／網域限制，導致 Streamlit 雲端無法存取"
    elif code == "429" or status == "RESOURCE_EXHAUSTED" or "quota exceeded" in low:
        sec = int(math.ceil(_parse_retry_delay_sec(s)))
        diag = f"免費版 API 速率或每分鐘 Token 額度已滿（建議等約 {sec} 秒後重試）"
    elif _is_transient_gemini_err(s):
        diag = "Google 模型伺服器目前高負載擁塞（已自動切換備援模型與重試仍忙碌）"
    elif code == "403" or status == "PERMISSION_DENIED":
        diag = "權限被拒（常見為該 YouTube 影片未轉檔完成／直播中／會員設限無法讀取，或該模型無權限）"
    elif code == "401" or status == "UNAUTHENTICATED":
        diag = "身分驗證失敗（請確認 Google 原始錯誤訊息與金鑰專案設定）"
    elif code == "404" or status == "NOT_FOUND":
        diag = "找不到指定模型或資源（模型名稱不存在或影片無法取得）"
    elif code == "400" or status == "INVALID_ARGUMENT":
        diag = "請求參數或影片連結無法解析（可能為無效影片、首播尚未開始或超出長度上限）"
    else:
        diag = "Gemini 解析發生錯誤"

    detail = f"{tag}{diag}｜Google 原始訊息：{msg}" if msg else f"{tag}{diag}"
    if attempt_logs and len(attempt_logs) > 1:
        detail += f"（共嘗試 {len(attempt_logs)} 次，點下方展開完整除錯日誌）"
    return detail


def _test_gemini_api_diagnostics() -> list[dict]:
    """用極短純文字請求（不讀 YouTube）逐一測試目前 GEMINI_API_KEY 對各候選模型的真實回應。"""
    api_key = _get_secret("GEMINI_API_KEY", "")
    primary_model = _get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if _genai is None or _genai_types is None:
        return [{"model": "-", "ok": False, "detail": "尚未安裝 google-genai 套件"}]
    if not api_key:
        return [{"model": "-", "ok": False, "detail": "Streamlit Secrets 未設定 GEMINI_API_KEY"}]

    candidates = [primary_model]
    for m_cand in ("gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"):
        if m_cand not in candidates:
            candidates.append(m_cand)

    client = _genai.Client(api_key=api_key)
    results = []
    for m_name in candidates:
        t0 = time.time()
        try:
            resp = client.models.generate_content(
                model=m_name,
                contents="請只回覆兩個英文字母：OK",
                config=_genai_types.GenerateContentConfig(temperature=0.0, max_output_tokens=16),
            )
            ms = int((time.time() - t0) * 1000)
            txt = (resp.text or "").strip().replace("\n", " ")[:40]
            results.append({"model": m_name, "ok": True, "detail": f"連線正常（{ms}ms，回覆：{txt or '空'}）"})
        except Exception as e:
            p = _extract_gemini_err_parts(str(e))
            code_s = f"HTTP {p['code']} " if p["code"] else ""
            st_s = f"{p['status']} " if p["status"] else ""
            rs_s = f"({p['reason']}) " if p["reason"] and p["reason"] != p["status"] else ""
            results.append({"model": m_name, "ok": False, "detail": f"{code_s}{st_s}{rs_s}｜{p['message']}"})
    return results


def _run_gemini_analysis_raw(
    v: dict,
    api_key: str,
    primary_model: str,
    on_status=None,
) -> tuple[dict | None, str, str]:
    """純 Python 背景執行用 Gemini 解析函式：
    - 強制 response_schema 結構化輸出 ＋ 多層 JSON 自動修復
    - 遇 429 免費額度滿載、503 高負載擁塞或特定模型不支援（404 / ACCESS_TOKEN_TYPE_UNSUPPORTED）時，自動切換備援模型池
    - 回傳 (parsed_dict, friendly_err_with_raw_msg, full_debug_trace)
    """
    if _genai is None or _genai_types is None:
        msg = "尚未安裝 `google-genai` 套件，請先在 `requirements.txt` 加上 `google-genai` 後重新部署。"
        return None, msg, msg
    if not api_key:
        msg = "請先在 Streamlit Secrets 設定 `GEMINI_API_KEY`。"
        return None, msg, msg

    client = _genai.Client(api_key=api_key)
    mgr = _get_bg_manager()
    prompt = f"""請以「資深台股、美股與總經實戰量化交易員」的視角，對這部 YouTube 影片《{v['title']}》做**深度研究報告等級**的完整解析。
參考大綱／章節：{v.get('preview_text', '')[:1500]}

【撰寫標準】
- 嚴禁空泛概括或只看標題臆測，必須忠實還原影片內講者的邏輯推演、舉例與實證數據。
- 每個論述點請寫足 90～150 字，清楚交代「背景現象 → 因果傳導機制 → 對盤勢或資金面的實質影響」。
- 所有提及的數字、價位、日期、指標水位（如殖利率、匯率、均線、EPS、本益比、外資期貨空單、融資維持率等）務必精準保留。
- 內文引號一律使用中文全形「」或『』，切勿使用半形雙引號。

請嚴格輸出 JSON（不要額外廢話）：
{{
  "one_liner": "一句話直指這支影片最核心的市場結論與交易價值（80字內，精準有力）",
  "market_stance": "講者整體多空立場與時間維度判讀（例如：短線震盪偏保守／中長線多頭未破，並簡述核心依據，60字內）",
  "core_arguments": [
    "【論述主題 1】完整展開因果鏈、底層結構變化與講者推論過程，保留所有具體數據與時間點（90～150字）",
    "【論述主題 2】...",
    "【論述主題 3】...",
    "【論述主題 4】...",
    "【論述主題 5】..."
  ],
  "key_data_points": [
    "關鍵數據／價位／事件 1（例如：關鍵水位、財報數字、政策時間點或籌碼門檻）",
    "關鍵數據／價位／事件 2",
    "關鍵數據／價位／事件 3",
    "關鍵數據／價位／事件 4"
  ],
  "trading_details": {{
    "targets_and_sectors": "詳盡盤點影片提及的台美股個股、ETF（如正2/大盤型/債券型）、指數與上下游產業供應鏈，說明講者對各族群看多或看空的具體邏輯、受惠與受害對比（若全片無個股請明確註明，120～220字）",
    "strategy_and_mindset": "具體拆解可落地的操作策略：進出場觸發條件、關鍵支撐／壓力區間、資金控管與槓桿加減碼節奏，以及講者強調的紀律與交易心法（120～220字）",
    "risks_and_counterpoints": "深度拆解講者警示的潛在風險、反面劇本（若關鍵數據或走勢不如預期會如何演變）、論點失效的警戒訊號，以及投資人最容易忽略的盲點（120～220字）"
  }},
  "actionable_checklist": [
    "本週／盤中可直接追蹤驗證的觀察項目 1（含觀察指標與判斷方向）",
    "本週／盤中可直接追蹤驗證的觀察項目 2",
    "本週／盤中可直接追蹤驗證的觀察項目 3"
  ]
}}"""
    schema = _build_app_ai_schema()
    model_candidates = [primary_model]
    for m_cand in ("gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"):
        if m_cand not in model_candidates:
            model_candidates.append(m_cand)

    key_prefix = f"{api_key[:4]}…(len={len(api_key)})" if len(api_key) >= 4 else "(too_short)"
    attempt_logs = []
    last_err = ""
    last_model = primary_model

    def _build_debug_trace() -> str:
        hdr = [
            f"影片連結：{v.get('url', '')}",
            f"片長：{v.get('duration_str', '未知')}（{v.get('duration_sec', 0)}s）",
            f"金鑰前綴：{key_prefix} ｜ 候選模型：{', '.join(model_candidates)}",
            "── 各模型嘗試紀錄 ──",
        ]
        return "\n".join(hdr + (attempt_logs or [f"無嘗試紀錄（last_err={last_err}）"]))

    for attempt_round in range(3):
        now_ts = time.time()
        with mgr["lock"]:
            cd_map = dict(mgr.setdefault("model_cooldowns", {}))

        ready_models = [m for m in model_candidates if now_ts >= float(cd_map.get(m, 0.0))]
        if not ready_models:
            # 所有模型都在冷卻中 → 若最快的在 75 秒內解鎖且仍有重試輪數則自動等待
            earliest_m = min(model_candidates, key=lambda m: float(cd_map.get(m, 0.0)))
            wait_sec = max(1.0, float(cd_map.get(earliest_m, now_ts)) - now_ts)
            if wait_sec <= 75.0 and attempt_round < 2:
                reason_lbl = "伺服器高負載排隊中" if _is_transient_gemini_err(last_err) else "免費額度冷卻中"
                if on_status:
                    on_status(f"{reason_lbl}，{int(math.ceil(wait_sec))}s 後自動重試")
                time.sleep(wait_sec)
                ready_models = [earliest_m]
            else:
                break

        for m_name in ready_models:
            last_model = m_name
            if on_status:
                on_status(f"使用 {m_name} 解析中")
            try:
                resp = client.models.generate_content(
                    model=m_name,
                    contents=_genai_types.Content(
                        parts=[
                            _genai_types.Part(file_data=_genai_types.FileData(file_uri=v["url"])),
                            _genai_types.Part(text=prompt),
                        ]
                    ),
                    config=_genai_types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=0.2,
                        max_output_tokens=4096,
                    ),
                )
            except Exception as e_try:
                last_err = str(e_try)
                ep = _extract_gemini_err_parts(last_err)
                attempt_logs.append(
                    f"[第{attempt_round + 1}輪] {m_name} → HTTP {ep['code'] or '?'} {ep['status'] or ''} {ep['reason'] or ''} | {ep['message']}\n  RAW: {last_err[:600]}"
                )
                low_err = last_err.lower()
                # 明確屬於金鑰本身失效／外洩／專案停用：不浪費時間重試其他模型，直接回報真因
                if any(k in low_err for k in ("api_key_invalid", "api key not valid", "reported as leaked", "api_key_service_blocked", "api_key_ip_address_blocked", "api_key_http_referrer_blocked")):
                    return None, _format_gemini_err_zh(last_err, m_name, attempt_logs), _build_debug_trace()
                if "404" in last_err or "NOT_FOUND" in last_err:
                    with mgr["lock"]:
                        mgr["model_cooldowns"][m_name] = time.time() + 3600.0
                    continue
                if "ACCESS_TOKEN_TYPE_UNSUPPORTED" in last_err or ("401" in last_err and "API_KEY_INVALID" not in last_err):
                    with mgr["lock"]:
                        mgr["model_cooldowns"][m_name] = time.time() + 1800.0
                    if on_status:
                        on_status(f"{m_name} 不支援此金鑰類型，嘗試下一個模型")
                    continue
                if "429" in last_err or "RESOURCE_EXHAUSTED" in last_err or "Quota exceeded" in last_err:
                    retry_s = _parse_retry_delay_sec(last_err)
                    with mgr["lock"]:
                        mgr["model_cooldowns"][m_name] = time.time() + retry_s
                    if on_status:
                        on_status(f"{m_name} 額度滿載，自動切換備援模型")
                    continue
                if _is_transient_gemini_err(last_err):
                    retry_s = 12.0 + 8.0 * attempt_round
                    with mgr["lock"]:
                        mgr["model_cooldowns"][m_name] = time.time() + retry_s
                    if on_status:
                        on_status(f"{m_name} 高負載擁塞，自動切換備援模型")
                    continue
                return None, _format_gemini_err_zh(last_err, m_name, attempt_logs), _build_debug_trace()

            raw_text = (resp.text or "").strip()
            parsed, perr = _safe_parse_ai_json(raw_text)
            if parsed and ("one_liner" in parsed or "core_arguments" in parsed):
                return parsed, "", ""

            # 第二層自癒：若模型仍產生語法瑕疵，改用純文字極速修復一次（不重新讀影片，約 1 秒）
            if raw_text:
                try:
                    fix_resp = client.models.generate_content(
                        model=m_name,
                        contents=(
                            "以下是一段語法有瑕疵（可能漏逗號、未跳脫引號或截斷）的 JSON 報告。"
                            "請原封不動保留所有中文內容與數據，將內文引號改為全形「」，修正成 100% 合法 JSON：\n\n"
                            + raw_text
                        ),
                        config=_genai_types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=schema,
                            temperature=0.0,
                            max_output_tokens=4096,
                        ),
                    )
                    parsed2, perr2 = _safe_parse_ai_json(fix_resp.text or "")
                    if parsed2 and ("one_liner" in parsed2 or "core_arguments" in parsed2):
                        return parsed2, "", ""
                    last_err = f"回傳 JSON 解析失敗：{perr2 or perr}"
                    attempt_logs.append(f"[第{attempt_round + 1}輪] {m_name} → {last_err}")
                except Exception as e_fix:
                    last_err = f"回傳 JSON 解析失敗：{perr}（自動修復失敗：{e_fix}）"
                    attempt_logs.append(f"[第{attempt_round + 1}輪] {m_name} → {last_err}")
            else:
                last_err = "Gemini 回傳空白內容"
                attempt_logs.append(f"[第{attempt_round + 1}輪] {m_name} → {last_err}")

    return None, _format_gemini_err_zh(last_err, last_model, attempt_logs), _build_debug_trace()


def _start_bg_analysis(v: dict, pool: str) -> bool:
    """非阻塞啟動背景 Gemini 深度解析，立即返回讓使用者繼續滑下一支影片！"""
    vid = v.get("video_id", "")
    if not vid:
        return False
    api_key = _get_secret("GEMINI_API_KEY", "")
    primary_model = _get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gh_token, gh_repo = _gh_cfg()
    mgr = _get_bg_manager()
    v_copy = dict(v)

    with mgr["lock"]:
        cur = mgr["ai_jobs"].get(vid)
        if cur and cur.get("status") == "running":
            return True
        mgr["ai_jobs"][vid] = {
            "status": "running",
            "status_note": "排隊解析中",
            "video": v_copy,
            "pool": pool,
            "result": None,
            "error": "",
            "raw_error": "",
            "started_at": time.time(),
            "finished_at": 0.0,
            "notified": False,
            "dismissed": False,
        }

    def _set_note(note_txt: str):
        with mgr["lock"]:
            job = mgr["ai_jobs"].get(vid)
            if job and job.get("status") == "running":
                job["status_note"] = note_txt

    def _worker():
        parsed, err, raw_trace = _run_gemini_analysis_raw(v_copy, api_key, primary_model, on_status=_set_note)
        with mgr["lock"]:
            job = mgr["ai_jobs"].get(vid)
            if job:
                if parsed:
                    v_done = dict(v_copy)
                    v_done["summary_status"] = "ready"
                    v_done["ai_analysis"] = parsed
                    job["status"] = "done"
                    job["status_note"] = ""
                    job["video"] = v_done
                    job["result"] = parsed
                    job["error"] = ""
                    job["raw_error"] = ""
                else:
                    job["status"] = "error"
                    job["status_note"] = ""
                    job["error"] = err or "解析失敗"
                    job["raw_error"] = raw_trace or err or ""
                job["finished_at"] = time.time()
                job["notified"] = False
                job["dismissed"] = False

        if parsed and gh_token and gh_repo:
            def _mutate(db: dict):
                for fk in ("tracked_feed", "discovery_feed", "favorites"):
                    for item in db.get(fk, []):
                        if item.get("video_id") == vid:
                            item["summary_status"] = "ready"
                            item["ai_analysis"] = parsed
            _enqueue_gh_mutate(_mutate, f"BG AI summary {vid}", token=gh_token, repo=gh_repo)

    mgr["ai_exec"].submit(_worker)
    return True


def _apply_completed_bg_jobs_to_session():
    """將背景已完成的 AI 摘要即時同步進目前頁面的 session_state。"""
    mgr = _get_bg_manager()
    with mgr["lock"]:
        done_map = {
            vid: j["result"]
            for vid, j in mgr["ai_jobs"].items()
            if j.get("status") == "done" and j.get("result")
        }
    if not done_map:
        return
    for key in ("tt_tracked", "tt_discovery", "tt_favorites"):
        for item in st.session_state.get(key, []):
            vid = item.get("video_id")
            if vid in done_map:
                item["summary_status"] = "ready"
                item["ai_analysis"] = done_map[vid]


def _render_bg_status_bar_body():
    """呈現背景解析進度、完成通知（可直接一鍵打開報告或直接收藏）以及雲端同步錯誤。"""
    _apply_completed_bg_jobs_to_session()
    mgr = _get_bg_manager()
    with mgr["lock"]:
        running = [dict(j, video_id=vid) for vid, j in mgr["ai_jobs"].items() if j.get("status") == "running"]
        done_list = [dict(j, video_id=vid) for vid, j in mgr["ai_jobs"].items() if j.get("status") == "done" and not j.get("dismissed")]
        err_list = [dict(j, video_id=vid) for vid, j in mgr["ai_jobs"].items() if j.get("status") == "error" and not j.get("dismissed")]
        gh_err = mgr.get("gh_last_err", "")
        gh_pending = int(mgr.get("gh_pending") or 0)
        newly_done = [vid for vid, j in mgr["ai_jobs"].items() if j.get("status") == "done" and not j.get("notified")]
        for vid in newly_done:
            mgr["ai_jobs"][vid]["notified"] = True

    for vid in newly_done:
        j = next((x for x in done_list if x["video_id"] == vid), None)
        if j:
            st.toast(f"✅ 解析完成：{j['video'].get('channel', '')}｜{j['video'].get('title', '')[:26]}…")

    if gh_err:
        ge_l, ge_r = st.columns([6.4, 1.1], vertical_alignment="center")
        ge_l.markdown(
            f'<div class="tt-bg-bar err" style="margin:0">⚠️ <b>雲端同步寫入失敗（其他裝置將看不到最新收藏）：</b>{_esc(gh_err)}</div>',
            unsafe_allow_html=True,
        )
        if ge_r.button("✕ 暫時關閉", key="bg_gh_err_dim", use_container_width=True):
            with mgr["lock"]:
                mgr["gh_last_err"] = ""
            st.rerun()

    if running or gh_pending > 0:
        chips = []
        for r in running:
            sec = int(time.time() - float(r.get("started_at") or time.time()))
            note = str(r.get("status_note") or "").strip()
            note_s = f"・{_esc(note)}" if note else ""
            chips.append(f"<b>{_esc(r['video'].get('channel', ''))}</b>《{_esc(r['video'].get('title', '')[:22])}…》({sec}s{note_s})")
        sync_txt = f" ｜ ☁️ 背景同步 {gh_pending} 筆操作中…" if gh_pending > 0 else ""
        if chips:
            st.markdown(
                f'<div class="tt-bg-bar running">⚡ <b>背景深度解析中（你可以繼續滑下一支，完成後立刻通知你）：</b>'
                f'{" 、 ".join(chips)}{sync_txt}</div>',
                unsafe_allow_html=True,
            )

    for j in sorted(done_list, key=lambda x: x.get("finished_at", 0), reverse=True):
        vid = j["video_id"]
        v_done = j["video"]
        c_msg, c_view, c_fav, c_cls = st.columns([4.8, 1.5, 1.3, 0.7], vertical_alignment="center")
        c_msg.markdown(
            f'<div class="tt-bg-bar" style="margin:0">✅ <b>摘要已完成！</b>'
            f'【{_esc(v_done.get("channel", ""))}】{_esc(v_done.get("title", ""))}</div>',
            unsafe_allow_html=True,
        )
        if c_view.button("📖 立刻查看報告", key=f"bg_view_{vid}", use_container_width=True):
            st.session_state["tt_view_job_vid"] = vid
            st.rerun()
        if c_fav.button("⭐ 直接收藏", key=f"bg_fav_{vid}", use_container_width=True):
            fav_rec = _make_fav_record(v_done, j.get("pool", "tracked"))
            fav_list_ss = st.session_state.setdefault("tt_favorites", [])
            if not any(x.get("video_id") == vid for x in fav_list_ss):
                fav_list_ss.insert(0, fav_rec)
            _sync_swipe_bg(
                j.get("pool", "tracked"),
                vid,
                "liked" if j.get("pool") == "tracked" else "bookmarked",
                summary_status="ready",
                saved_fav=True if j.get("pool") == "tracked" else None,
                fav_record=fav_rec,
            )
            with mgr["lock"]:
                if vid in mgr["ai_jobs"]:
                    mgr["ai_jobs"][vid]["dismissed"] = True
            st.toast("⭐ 已同步存入跨裝置收藏夾！")
            st.rerun()
        if c_cls.button("✕", key=f"bg_dim_{vid}", use_container_width=True):
            with mgr["lock"]:
                if vid in mgr["ai_jobs"]:
                    mgr["ai_jobs"][vid]["dismissed"] = True
            st.rerun()

    for j in err_list:
        vid = j["video_id"]
        e_l, e_retry, e_r = st.columns([5.6, 1.15, 0.85], vertical_alignment="center")
        e_l.markdown(
            f'<div class="tt-bg-bar err" style="margin:0">❌ <b>解析失敗</b>【{_esc(j["video"].get("channel", ""))}】：{_esc(j.get("error", ""))}</div>',
            unsafe_allow_html=True,
        )
        if e_retry.button("🔄 重試解析", key=f"bg_err_retry_{vid}", use_container_width=True):
            _start_bg_analysis(j["video"], j.get("pool", "tracked"))
            st.toast("🔄 已重新丟背景解析！")
            st.rerun()
        if e_r.button("✕ 關閉", key=f"bg_err_dim_{vid}", use_container_width=True):
            with mgr["lock"]:
                if vid in mgr["ai_jobs"]:
                    mgr["ai_jobs"][vid]["dismissed"] = True
            st.rerun()
        raw_trace = str(j.get("raw_error") or "").strip()
        if raw_trace:
            with st.expander(f"🔍 查看完整除錯日誌（{j['video'].get('channel', '')}｜{vid}）", expanded=False):
                st.code(raw_trace, language="text")


@st.fragment(run_every=3)
def _bg_status_bar_polling():
    """有背景任務運行時，每 3 秒獨立刷新通知列，完全不打斷主畫面滑片或看片。"""
    _render_bg_status_bar_body()


def _is_unready_video(v: dict) -> bool:
    """判斷影片是否為未開播直播預告、直播中或轉檔未完成（片長為 0 / 未知且尚無 AI 報告）。"""
    if _parse_ai_obj(v):
        return False
    dur_sec = int(v.get("duration_sec") or 0)
    dur_str = str(v.get("duration_str") or "").strip()
    return dur_sec <= 0 or dur_str in ("", "未知")


def _render_analysis_blocks(v: dict, pool: str, key_suffix: str, allow_skip_next: bool = False):
    if v.get("summary_status") == "too_long":
        _render_long_video_copy_bar(v)
        return

    _apply_completed_bg_jobs_to_session()
    vid = v.get("video_id", "")
    mgr = _get_bg_manager()
    with mgr["lock"]:
        job = mgr["ai_jobs"].get(vid)
        is_running = bool(job and job.get("status") == "running")
        elapsed_s = int(time.time() - float(job.get("started_at") or time.time())) if is_running else 0

    parsed = _parse_ai_obj(v)

    if not parsed:
        if _is_unready_video(v) and not is_running:
            st.markdown(
                '<div class="tt-report-wrap">'
                '<div class="tt-report-hdr"><div class="tt-report-title">📡 影片尚未就緒（片長未知）</div>'
                '<span class="badge-hot">尚未開播／轉檔中</span></div>'
                '<div style="color:#dcd8ea;font-size:1.06rem;line-height:1.78">'
                '這支影片抓進來時<b>尚未取得有效片長</b>（通常為直播預約頁、正在直播中、尚未轉檔完成或會員限定），'
                '直接送給 Gemini 解析會被 YouTube 回傳 <code>HTTP 403 PERMISSION_DENIED</code>。<br>'
                '新版排程在下次整點會自動移除未開播預告，並於直播結束轉檔完成後重新補齊片長與報告。'
                '</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            if allow_skip_next:
                u_a, u_b = st.columns([1.45, 1])
                if u_a.button("⏭️ 先略過，看下一支可解析影片 →", key=f"bg_go_unready_{key_suffix}", use_container_width=True):
                    st.session_state.setdefault("tt_deferred_vids", set()).add(vid)
                    st.rerun(scope="fragment")
                if u_b.button("⚠️ 若已播完，強制嘗試解析", key=f"bg_force_{key_suffix}", use_container_width=True):
                    _start_bg_analysis(v, pool)
                    st.toast("⏳ 已送出背景解析，完成後會通知你。")
                    st.rerun()
            else:
                if st.button("⚠️ 若已播完，強制嘗試解析", key=f"bg_force_{key_suffix}", use_container_width=True):
                    _start_bg_analysis(v, pool)
                    st.toast("⏳ 已送出背景解析，完成後會通知你。")
                    st.rerun()
            st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
            with st.expander("▶ 頁內查看原片狀態", expanded=False):
                st.video(v["url"])
            return
        if is_running:
            st.markdown(
                f'<div class="tt-report-wrap">'
                f'<div class="tt-report-hdr"><div class="tt-report-title">⚡ Gemini AI 正在背景深度解析中…</div>'
                f'<span class="tt-stance-pill">⏳ 已執行 {elapsed_s} 秒</span></div>'
                f'<div style="color:#dcd8ea;font-size:1.06rem;line-height:1.78">'
                f'已交給背景執行緒處理！你<b>不需要停在這裡等</b>，直接點下方或左側的「下一張」繼續滑其他影片，摘要一完成上方立刻通知你回來看。'
                f'</div></div>',
                unsafe_allow_html=True,
            )
            if allow_skip_next:
                st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
                if st.button("⏭️ 不等了，立刻滑下一張 →", key=f"bg_go_skip_{key_suffix}", use_container_width=True):
                    st.session_state.setdefault("tt_deferred_vids", set()).add(vid)
                    st.rerun(scope="fragment")
        else:
            st.markdown(
                '<div class="tt-report-wrap">'
                '<div class="tt-report-hdr"><div class="tt-report-title">✨ Gemini AI 深度研究報告</div>'
                '<span class="badge-muted">⏳ 尚未濃縮</span></div>'
                '<div style="color:#dcd8ea;font-size:1.06rem;line-height:1.78">'
                '這部影片尚未生成站內報告。點擊下方按鈕即可<b>丟到背景解析並直接滑下一支</b>（完全零等待），完成後會立即通知你！'
                '</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            if allow_skip_next:
                b_a, b_b = st.columns([1.45, 1])
                if b_a.button("⚡ 背景解析並直接看下一張 →", key=f"bg_go_{key_suffix}", use_container_width=True):
                    _start_bg_analysis(v, pool)
                    st.session_state.setdefault("tt_deferred_vids", set()).add(vid)
                    st.toast("⚡ 已丟背景解析！繼續看下一支，完成會通知你。")
                    st.rerun()
                if b_b.button("⏳ 留在這頁背景解析", key=f"bg_stay_{key_suffix}", use_container_width=True):
                    _start_bg_analysis(v, pool)
                    st.toast("⏳ 已開始背景解析，隨時可點下一張！")
                    st.rerun()
            else:
                if st.button("⚡ 開始背景深度解析（不卡畫面）", key=f"bg_go_{key_suffix}", use_container_width=True):
                    _start_bg_analysis(v, pool)
                    st.toast("⚡ 已加入背景解析佇列，完成後上方會通知你！")
                    st.rerun()

        st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
        with st.expander("▶ 頁內直接觀看原片", expanded=False):
            st.video(v["url"])
        return

    stance = str(parsed.get("market_stance") or "").strip()
    stance_html = f'<span class="tt-stance-pill">🧭 {_esc(stance)}</span>' if stance else '<span class="badge-ir">⚡ AI 深度解析完成</span>'

    parts = [
        '<div class="tt-report-wrap">',
        f'<div class="tt-report-hdr"><div class="tt-report-title">✨ Gemini AI 深度研究報告</div>{stance_html}</div>',
        f'<div class="tt-one-liner"><div class="tt-one-liner-lbl">核心結論</div>'
        f'<div class="tt-one-liner-txt">{_esc(parsed.get("one_liner", ""))}</div></div>',
    ]

    args = parsed.get("core_arguments", [])
    if args:
        arg_cards = "".join(
            f'<div class="tt-arg-item"><span class="tt-arg-num">{i:02d}</span>{_esc(a)}</div>'
            for i, a in enumerate(args, 1)
        )
        parts.append(f'<div class="tt-sub-h">📌 深度主要論述</div><div class="tt-arg-list">{arg_cards}</div>')

    kdp = parsed.get("key_data_points", [])
    if kdp:
        chips_html = "".join(f'<div class="tt-data-chip">📊 {_esc(x)}</div>' for x in kdp if str(x).strip())
        if chips_html:
            parts.append(f'<div class="tt-sub-h">📈 關鍵數據與價位</div><div class="tt-data-grid">{chips_html}</div>')

    td = parsed.get("trading_details", {})
    if td:
        parts.append(
            '<div class="tt-sub-h">🎯 實戰交易延伸細節</div>'
            '<div class="tt-detail-grid">'
            f'<div class="tt-detail-card c-gold"><span class="tt-detail-lbl" style="color:#ffd166">標的與產業鏈</span>{_esc(td.get("targets_and_sectors", "—"))}</div>'
            f'<div class="tt-detail-card c-blue"><span class="tt-detail-lbl" style="color:#7dd3fc">交易策略與心法</span>{_esc(td.get("strategy_and_mindset", "—"))}</div>'
            f'<div class="tt-detail-card c-red"><span class="tt-detail-lbl" style="color:#ff848e">風險與反面情境</span>{_esc(td.get("risks_and_counterpoints", "—"))}</div>'
            '</div>'
        )

    chk = parsed.get("actionable_checklist", [])
    if chk:
        chk_html = "".join(f'<div class="tt-check-item">✅ {_esc(c)}</div>' for c in chk if str(c).strip())
        if chk_html:
            parts.append(f'<div class="tt-sub-h">🧭 本週／盤中實戰追蹤清單</div>{chk_html}')

    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
    re_col1, re_col2 = st.columns([2.4, 4.6], vertical_alignment="center")
    if is_running:
        re_col1.button(f"⏳ 背景重跑中 ({elapsed_s}s)…", key=f"redeep_dis_{key_suffix}", disabled=True, use_container_width=True)
    elif re_col1.button("🔄 背景重新深度解析", key=f"redeep_{key_suffix}", use_container_width=True):
        _start_bg_analysis(v, pool)
        st.toast("🔄 已在背景重新解析，不需等待！")
        st.rerun()
    re_col2.caption("背景非阻塞重跑：點擊後可繼續瀏覽，更新完成後會自動通知。")

    with st.expander("▶ 頁內直接觀看原片", expanded=False):
        st.video(v["url"])


def _load_tantan_state(force_reload: bool = False):
    if not force_reload and "tt_tracked" in st.session_state:
        _apply_completed_bg_jobs_to_session()
        return True
    if force_reload:
        mgr = _get_bg_manager()
        t0 = time.time()
        while time.time() - t0 < 2.0:
            with mgr["lock"]:
                if mgr["gh_pending"] == 0:
                    break
            time.sleep(0.15)
    token, repo = _gh_cfg()
    if not token:
        st.session_state["tt_last_err"] = "Streamlit Secrets 未讀到 `GITHUB_TOKEN`（請檢查 App Settings → Secrets 是否已貼上並按 Save）。"
        return False
    db, _, err = _gh_fetch_db_with_err(token, repo)
    if not db:
        st.session_state["tt_last_err"] = err or "無法讀取雲端資料庫。"
        return False
    st.session_state["tt_last_err"] = ""
    tr = sorted(db.get("tracked_feed", []), key=lambda x: int(x.get("published_ts") or 0), reverse=True)
    di = sorted(db.get("discovery_feed", []), key=lambda x: int(x.get("published_ts") or 0), reverse=True)
    st.session_state["tt_tracked"] = tr
    st.session_state["tt_discovery"] = di
    st.session_state["tt_favorites"] = _extract_favorites_from_db(db)
    st.session_state["tt_keywords"] = db.get("keywords", [])
    st.session_state["tt_blacklist"] = db.get("blacklist", [])
    st.session_state["tt_ir_count"] = len(db.get("ir_archive_30d", []))
    st.session_state["tt_updated_at"] = db.get("updated_at", "")
    st.session_state["tt_last_sync_ts"] = time.time()
    st.session_state.setdefault("tt_deferred_vids", set())
    st.session_state.setdefault("tt_view_job_vid", None)
    _apply_completed_bg_jobs_to_session()
    return True


def _reload_favorites_fresh_from_cloud():
    """查看收藏夾時直接從雲端獨立 `favorites` 表重新讀取，並與本機剛按的待同步收藏合併。"""
    token, repo = _gh_cfg()
    if not token or not repo:
        return
    # 若剛好有背景寫入正在路上，最多等 1.5 秒讓它先落盤，確保讀到最新一份
    mgr = _get_bg_manager()
    t0 = time.time()
    while time.time() - t0 < 1.5:
        with mgr["lock"]:
            if mgr["gh_pending"] == 0:
                break
        time.sleep(0.15)
    db, _ = _gh_fetch_db(token, repo)
    if db:
        st.session_state["tt_favorites"] = _extract_favorites_from_db(db)
        st.session_state["tt_updated_at"] = db.get("updated_at", st.session_state.get("tt_updated_at", ""))
        st.session_state["tt_last_sync_ts"] = time.time()
        _apply_completed_bg_jobs_to_session()


def _render_admin_tab(tr_all: list, di_all: list):
    kw_rows = st.session_state.get("tt_keywords", [])
    bl_rows = st.session_state.get("tt_blacklist", [])
    fav_rows = st.session_state.get("tt_favorites", [])

    dyn_cnt = sum(1 for r in kw_rows if r.get("type") == "dynamic" and bool(r.get("active", True)))
    blk_rows = [r for r in bl_rows if bool(r.get("is_blocked"))]
    watch_rows = [r for r in bl_rows if not bool(r.get("is_blocked")) and int(r.get("pass_count") or 0) > 0]

    m = st.columns(5)
    m[0].metric("追蹤池總片數", f"{len(tr_all)} 部", f"待滑 {sum(1 for v in tr_all if v.get('status', 'unread') == 'unread')} 部", delta_color="off")
    m[1].metric("探索池總片數", f"{len(di_all)} 部", f"待滑 {sum(1 for v in di_all if v.get('status', 'unread') == 'unread')} 部", delta_color="off")
    m[2].metric("跨裝置收藏表", f"{len(fav_rows)} 部", "獨立存於 favorites", delta_color="off")
    m[3].metric("已封鎖頻道", f"{len(blk_rows)} 個", f"觀察中 {len(watch_rows)} 個", delta_color="off")
    upd_tail = st.session_state.get("tt_updated_at", "")[-8:] or "尚未同步"
    m[4].metric("活躍動態詞", f"{dyn_cnt} / 15", f"更新於 {upd_tail}", delta_color="off")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    tc1, tc2, tc3 = st.columns([2.0, 2.2, 3.0], vertical_alignment="center")
    if tc1.button("🧪 測試跨裝置雲端寫入權限", key="tt_test_write_btn", use_container_width=True):
        with st.spinner("正在測試寫入 GitHub data 分支…"):
            ok_w, err_w = _gh_mutate_db_with_err(lambda _db: None, "Verify cross-device write permission")
        if ok_w:
            st.success("✅ 寫入測試通過！收藏表 (`favorites`) 與黑名單都會永久同步在 GitHub `data` 分支，換裝置直接讀取。")
        else:
            st.error(f"❌ 雲端寫入失敗：{err_w}")
    if tc2.button("🔬 測試 Gemini API 與模型可用性", key="tt_test_gemini_btn", use_container_width=True):
        with st.spinner("正在以純文字逐一測試 5 個候選模型…"):
            diag_rows = _test_gemini_api_diagnostics()
        ok_cnt = sum(1 for r in diag_rows if r["ok"])
        lines_out = [f"{'✅' if r['ok'] else '❌'} **{r['model']}**：{r['detail']}" for r in diag_rows]
        if ok_cnt > 0:
            st.success(f"Gemini API 診斷完成（{ok_cnt}/{len(diag_rows)} 個模型可用；若單支影片失敗則為該 YouTube 影片權限／轉檔問題）：\n\n" + "\n\n".join(lines_out))
        else:
            st.error(f"所有候選模型皆無法連線（0/{len(diag_rows)}），請依下方原始錯誤處理：\n\n" + "\n\n".join(lines_out))
    tc3.caption("可一鍵區分是 GitHub 權限、Gemini 金鑰／模型問題，還是單支 YouTube 影片無法讀取。")

    with st.expander("🧠 5 日 EMA 關鍵字詞庫（直接在網頁增刪與調分）", expanded=True):
        st.caption("計分規則：⭐ 收藏 +6.0 ｜ ⏭️ 下一張（已吸收重點）+4.5 ｜ ✕ 不想看 -3.5。常駐詞 (`evergreen`) 永不淘汰；動態詞 (`dynamic`) 權重上限 20、跌破 1.2 自動淘汰。")
        if kw_rows:
            df_kw = pd.DataFrame(kw_rows)
            if "reads" not in df_kw.columns:
                df_kw["reads"] = 0
            df_kw["weight"] = pd.to_numeric(df_kw["weight"], errors="coerce").fillna(5.0)
            df_kw["likes"] = pd.to_numeric(df_kw["likes"], errors="coerce").fillna(0).astype(int)
            df_kw["reads"] = pd.to_numeric(df_kw["reads"], errors="coerce").fillna(0).astype(int)
            df_kw["passes"] = pd.to_numeric(df_kw["passes"], errors="coerce").fillna(0).astype(int)
            df_kw["active"] = df_kw["active"].astype(bool)
            col_order = ["keyword", "type", "axis", "weight", "likes", "reads", "passes", "last_decay_date", "active"]
            df_kw = df_kw[[c for c in col_order if c in df_kw.columns] + [c for c in df_kw.columns if c not in col_order]]
        else:
            df_kw = pd.DataFrame({
                "keyword": pd.Series(dtype="str"), "type": pd.Series(dtype="str"),
                "axis": pd.Series(dtype="str"), "weight": pd.Series(dtype="float"),
                "likes": pd.Series(dtype="int"), "reads": pd.Series(dtype="int"),
                "passes": pd.Series(dtype="int"),
                "last_decay_date": pd.Series(dtype="str"), "active": pd.Series(dtype="bool"),
            })

        edited_df = st.data_editor(
            df_kw, num_rows="dynamic", use_container_width=True, hide_index=True, key="tt_kw_editor",
            column_config={
                "keyword": st.column_config.TextColumn("關鍵字組", required=True),
                "type": st.column_config.SelectboxColumn("類型", options=["evergreen", "dynamic"], default="dynamic"),
                "axis": st.column_config.SelectboxColumn("軸線", options=["總經資金", "盤勢籌碼", "策略心法", "動態趨勢"], default="動態趨勢"),
                "weight": st.column_config.NumberColumn("EMA權重", min_value=0.0, max_value=20.0, step=0.5, format="%.2f", default=5.0),
                "likes": st.column_config.NumberColumn("收藏(+6)", disabled=True),
                "reads": st.column_config.NumberColumn("下一張(+4.5)", disabled=True),
                "passes": st.column_config.NumberColumn("不想看(-3.5)", disabled=True),
                "last_decay_date": st.column_config.TextColumn("上次衰減日", disabled=True),
                "active": st.column_config.CheckboxColumn("啟用", default=True),
            },
        )
        if st.button("💾 儲存詞庫變更", key="tt_save_kw_btn", type="primary"):
            if _save_keywords_to_db(edited_df):
                st.success("✅ 詞庫已寫入雲端！")
                st.rerun(scope="fragment")
            else:
                st.error("儲存失敗，請確認 GITHUB_TOKEN 具備 Contents Read and write 權限。")

    with st.expander(f"🚫 頻道黑名單與觀察名單（已封鎖 {len(blk_rows)}｜觀察中 {len(watch_rows)}）", expanded=True):
        if blk_rows:
            st.markdown("**🚫 已封鎖頻道（不再出現在 AI 探索）**")
            for i, br in enumerate(blk_rows):
                c1, c2, c3 = st.columns([4, 2, 1.8], vertical_alignment="center")
                c1.markdown(f"**{br.get('channel_name', '未命名頻道')}** `{br.get('channel_id', '')}`")
                c2.caption(f"左滑 {br.get('pass_count', 3)} 次｜{br.get('updated_at', '')}")
                if c3.button("🔓 解除封鎖", key=f"unblk_{br.get('channel_id')}_{i}", use_container_width=True):
                    if _set_channel_block_in_db(br["channel_id"], br.get("channel_name", ""), False, 0):
                        st.rerun(scope="fragment")
        else:
            st.info("目前沒有被封鎖的頻道。")

        if watch_rows:
            st.divider()
            st.markdown("**👀 觀察名單（左滑達 3 次自動封鎖）**")
            for i, wr in enumerate(watch_rows):
                c1, c2, c3, c4 = st.columns([3.5, 1.8, 1.5, 1.5], vertical_alignment="center")
                c1.markdown(f"**{wr.get('channel_name', '')}**")
                c2.caption(f"左滑 {wr.get('pass_count', 1)} / 3 次")
                if c3.button("🚫 直接封鎖", key=f"forceblk_{wr.get('channel_id')}_{i}", use_container_width=True):
                    if _set_channel_block_in_db(wr["channel_id"], wr.get("channel_name", ""), True, 3):
                        st.rerun(scope="fragment")
                if c4.button("♻️ 歸零", key=f"rstblk_{wr.get('channel_id')}_{i}", use_container_width=True):
                    if _set_channel_block_in_db(wr["channel_id"], wr.get("channel_name", ""), False, 0):
                        st.rerun(scope="fragment")

        blocked_ids = {r.get("channel_id") for r in blk_rows}
        disc_channels = {
            f"{v.get('channel', '')} ({v.get('channel_id', '')})": (v.get("channel_id", ""), v.get("channel", ""))
            for v in di_all if v.get("channel_id") and v.get("channel_id") not in blocked_ids
        }
        if disc_channels:
            st.divider()
            mc1, mc2 = st.columns([4, 1.5], vertical_alignment="bottom")
            pick_ch = mc1.selectbox("手動封鎖探索池中的頻道", list(disc_channels.keys()), key="tt_manual_blk_sel")
            if mc2.button("🚫 立即封鎖", key="tt_manual_blk_btn", use_container_width=True):
                cid, cname = disc_channels[pick_ch]
                if _set_channel_block_in_db(cid, cname, True, 3):
                    st.rerun(scope="fragment")

    passed_items = (
        [dict(v, _pool="tracked") for v in tr_all if v.get("status") == "passed"]
        + [dict(v, _pool="discovery") for v in di_all if v.get("status") == "passed"]
    )
    passed_items.sort(key=lambda x: x.get("swiped_at", ""), reverse=True)
    with st.expander(f"↩️ 誤滑救回區（顯示最近左滑的 {min(20, len(passed_items))} 部影片）", expanded=False):
        if not passed_items:
            st.info("目前沒有左滑跳過的影片。")
        else:
            for idx, v in enumerate(passed_items[:20]):
                pool_lbl = "📌追蹤" if v["_pool"] == "tracked" else "🧭探索"
                c1, c2 = st.columns([5.5, 1.5], vertical_alignment="center")
                c1.markdown(f"`{pool_lbl}` **{v.get('channel', '')}**｜{v.get('title', '')} *(滑動於 {v.get('swiped_at', '')})*")
                if c2.button("↩️ 救回待滑", key=f"restore_{v['_pool']}_{v['video_id']}_{idx}", use_container_width=True):
                    target_list = tr_all if v["_pool"] == "tracked" else di_all
                    for item in target_list:
                        if item.get("video_id") == v["video_id"]:
                            item["status"], item["swiped_at"] = "unread", ""
                            break
                    _sync_swipe_bg(v["_pool"], v["video_id"], "unread")
                    st.rerun(scope="fragment")


def _render_focused_completed_report(vid: str):
    """點擊「📖 立刻查看報告」時，在不遺失原快滑進度的情況下展開剛解析完成的報告。"""
    mgr = _get_bg_manager()
    with mgr["lock"]:
        job = mgr["ai_jobs"].get(vid)
    if not job or not job.get("video"):
        st.session_state["tt_view_job_vid"] = None
        return
    v = dict(job["video"])
    pool = job.get("pool", "tracked")

    top1, top2 = st.columns([5.5, 1.5], vertical_alignment="center")
    top1.markdown(
        f"<div class='fl-h' style='margin:0'>📖 背景解析完成報告"
        f"<small>{_esc(v.get('channel', ''))}｜{_esc(v.get('title', ''))}</small></div>",
        unsafe_allow_html=True,
    )
    if top2.button("← 關閉並繼續快滑", key="tt_close_focus_btn", use_container_width=True):
        st.session_state["tt_view_job_vid"] = None
        st.rerun(scope="fragment")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    col_l, col_r = st.columns([3.6, 6.4], gap="large")
    with col_l:
        st.markdown(
            f'<div class="tt-card">'
            f'<div class="tt-thumb-wrap"><img src="{_esc(v.get("thumbnail", ""))}" alt="thumb"><span class="tt-dur">{_esc(v.get("duration_str", ""))}</span></div>'
            f'<div class="tt-card-body">'
            f'<div class="tt-meta"><span class="badge-ir">⚡ 剛解析完成</span><span class="badge-muted">{_esc(v.get("channel", ""))}</span><span>{_esc(v.get("published_tw", ""))}</span></div>'
            f'<div class="tt-title">{_esc(v.get("title", ""))}</div>'
            f'<div class="tt-preview">{_esc(v.get("preview_text", ""))}</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
        fc1, fc2 = st.columns(2)
        if fc1.button("⭐ 存入精華庫", key="tt_btn_fav", use_container_width=True):
            fav_rec = _make_fav_record(v, pool)
            fav_ss = st.session_state.setdefault("tt_favorites", [])
            if not any(x.get("video_id") == vid for x in fav_ss):
                fav_ss.insert(0, fav_rec)
            for item in st.session_state.get("tt_tracked" if pool == "tracked" else "tt_discovery", []):
                if item.get("video_id") == vid:
                    item["status"] = "liked" if pool == "tracked" else "bookmarked"
                    if pool == "tracked":
                        item["saved_fav"] = True
            _sync_swipe_bg(
                pool, vid, "liked" if pool == "tracked" else "bookmarked",
                summary_status="ready", saved_fav=True if pool == "tracked" else None, fav_record=fav_rec,
            )
            with mgr["lock"]:
                if vid in mgr["ai_jobs"]:
                    mgr["ai_jobs"][vid]["dismissed"] = True
            st.session_state["tt_view_job_vid"] = None
            st.toast("⭐ 已同步存入跨裝置精華庫！")
            st.rerun(scope="fragment")
        if fc2.button("✅ 看完了，關閉", key="tt_btn_next", use_container_width=True):
            for item in st.session_state.get("tt_tracked" if pool == "tracked" else "tt_discovery", []):
                if item.get("video_id") == vid and item.get("status") == "unread":
                    item["status"] = "liked"
            _sync_swipe_bg(pool, vid, "liked", saved_fav=False if pool == "tracked" else None)
            with mgr["lock"]:
                if vid in mgr["ai_jobs"]:
                    mgr["ai_jobs"][vid]["dismissed"] = True
            st.session_state["tt_view_job_vid"] = None
            st.rerun(scope="fragment")

        st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
        u1, u2 = st.columns([1.35, 1])
        with u1:
            _render_copy_prompt_button(v, label="📋 複製提示詞")
        with u2:
            st.link_button("↗ 開啟 YouTube 原片", v["url"], use_container_width=True)

    with col_r:
        _render_analysis_blocks(v, pool, f"focus_{vid}", allow_skip_next=False)


@st.fragment
def _tantan_fragment():
    if not _load_tantan_state(force_reload=False):
        top_l, top_r = st.columns([5.2, 1.3], vertical_alignment="center")
        top_l.markdown(
            "<div class='fl-h'>財經探探<small>零等待背景解析 ｜ 獨立雲端收藏表 ｜ 獨立提示詞複製</small></div>",
            unsafe_allow_html=True,
        )
        if top_r.button("🔄 同步最新片單", key="tt_reload_btn_err", use_container_width=True):
            _load_tantan_state(force_reload=True)
            st.rerun(scope="fragment")
        err_detail = st.session_state.get("tt_last_err", "")
        st.warning(
            f"尚未連線至 `data` 分支資料庫。\n\n"
            f"**🔍 實際錯誤診斷：** {err_detail}\n\n"
            "請依序確認：\n"
            "1. Streamlit Secrets 已設定 `GITHUB_REPO = \"big000/-\"`、`GITHUB_TOKEN` 與 `GEMINI_API_KEY`。\n"
            "2. 已新增 `.github/workflows/yt_auto.yml` 並至 GitHub Actions 手動觸發一次 **Auto YT Tantan & 0050 IR**（需亮綠勾才會自動建出 `data` 分支）。"
        )
        return

    _apply_completed_bg_jobs_to_session()
    tr_all = st.session_state["tt_tracked"]
    di_all = st.session_state["tt_discovery"]
    fav_list = st.session_state.get("tt_favorites", [])
    deferred = st.session_state.setdefault("tt_deferred_vids", set())

    # 追蹤快滑佇列：未讀且未暫放；自動將片長正常的可看影片排在未開播（片長未知）之前，避免卡在第一張
    tr_unread_all = [v for v in tr_all if v.get("status", "unread") == "unread"]
    tr_unread_sorted = sorted(tr_unread_all, key=lambda v: (1 if _is_unready_video(v) else 0, -int(v.get("published_ts") or 0)))
    tr_queue = [v for v in tr_unread_sorted if v.get("video_id") not in deferred] or tr_unread_sorted
    di_unread_all = [v for v in di_all if v.get("status", "unread") == "unread"]
    di_unread_sorted = sorted(di_unread_all, key=lambda v: (1 if _is_unready_video(v) else 0, -int(v.get("published_ts") or 0)))
    di_queue = [v for v in di_unread_sorted if v.get("video_id") not in deferred] or di_unread_sorted

    # 頂部子列：標題 + 模式切換 + 同步按鈕
    h_l, h_m, h_r = st.columns([1.8, 5.2, 1.5], vertical_alignment="center")
    h_l.markdown("<div class='fl-h' style='margin:0'>財經探探</div>", unsafe_allow_html=True)
    with h_m:
        sub = pick(
            "探探模式",
            [
                f"📌 追蹤快滑 ({len(tr_unread_all)})",
                f"🧭 AI 探索 ({len(di_unread_all)})",
                f"⭐ 收藏精選夾 ({len(fav_list)})",
                "⚙️ 詞庫與黑名單",
            ],
            "tt_subtab",
        )
    if h_r.button("🔄 同步最新片單", key="tt_reload_btn", use_container_width=True):
        st.session_state["tt_deferred_vids"] = set()
        with st.spinner("正在讀取 GitHub 雲端最新片單…"):
            ok_sync = _load_tantan_state(force_reload=True)
        if ok_sync:
            upd_s = st.session_state.get("tt_updated_at", "") or "未知時間"
            tr_u = sum(1 for v in st.session_state.get("tt_tracked", []) if v.get("status", "unread") == "unread")
            di_u = sum(1 for v in st.session_state.get("tt_discovery", []) if v.get("status", "unread") == "unread")
            st.toast(f"✅ 已同步雲端片單（更新於 {upd_s}｜追蹤待滑 {tr_u}・探索待滑 {di_u}）")
            st.rerun(scope="fragment")
        else:
            st.error(f"❌ 同步失敗：{st.session_state.get('tt_last_err', '無法連線至雲端資料庫')}")

    # 切進「⭐ 收藏精選夾」時，直接向雲端獨立 favorites 表重新讀取（換裝置保證一致）
    prev_sub = st.session_state.get("tt_prev_sub", "")
    if sub.startswith("⭐") and not prev_sub.startswith("⭐"):
        st.session_state["tt_prev_sub"] = sub
        _reload_favorites_fresh_from_cloud()
        fav_list = st.session_state.get("tt_favorites", [])
    else:
        st.session_state["tt_prev_sub"] = sub

    # 動態掛載背景解析通知列（有執行中任務時自動每 3 秒靜默刷新，零等待、完成即彈出！）
    mgr = _get_bg_manager()
    with mgr["lock"]:
        has_active_bg = any(j.get("status") == "running" for j in mgr["ai_jobs"].values()) or mgr["gh_pending"] > 0
        has_any_notice = (
            has_active_bg
            or any(j.get("status") in ("done", "error") and not j.get("dismissed") for j in mgr["ai_jobs"].values())
            or bool(mgr.get("gh_last_err"))
        )
    if has_active_bg:
        _bg_status_bar_polling()
    elif has_any_notice:
        _render_bg_status_bar_body()

    # 若使用者剛點了「📖 立刻查看報告」，優先展開該部完成報告
    focus_vid = st.session_state.get("tt_view_job_vid")
    if focus_vid:
        st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
        _render_focused_completed_report(focus_vid)
        return

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    if sub.startswith("📌"):
        if not tr_queue:
            st.success("🎉 追蹤名單的新影片都滑完了！下個整點排程會自動補進新片。")
            return
        v = tr_queue[0]
        ch_lbl = "📑 章節時間軸" if bool(v.get("has_chapters")) else "📝 影片簡介摘要"
        st_code = v.get("summary_status", "pending")
        if _is_unready_video(v):
            long_badge = "<span class='badge-hot'>📡 直播預告／片長未知</span>"
        elif st_code == "too_long":
            long_badge = "<span class='badge-hot'>🎙️ 長片 &gt;60分</span>"
        elif st_code == "ready":
            long_badge = "<span class='badge-ir'>⚡ AI 報告就緒</span>"
        else:
            long_badge = "<span class='badge-muted'>⏳ 待補濃縮</span>"

        # 左右雙欄：左欄 38% 炭黑金影片卡 ｜ 右欄 62% 暖白大字體 Gemini 深度研究報告
        col_left, col_right = st.columns([3.8, 6.2], gap="large")
        with col_left:
            st.markdown(
                f'<div class="tt-card">'
                f'<div class="tt-thumb-wrap"><img src="{_esc(v.get("thumbnail", ""))}" alt="thumb"><span class="tt-dur">{_esc(v.get("duration_str", ""))}</span></div>'
                f'<div class="tt-card-body">'
                f'<div class="tt-meta"><span class="badge">{_esc(v.get("category", ""))}</span><span class="badge-muted">{_esc(v.get("channel", ""))}</span>{long_badge}<span>{_esc(v.get("published_tw", ""))}</span><span>剩餘 {len(tr_unread_all)} 張</span></div>'
                f'<div class="tt-title">{_esc(v.get("title", ""))}</div>'
                f'<div class="tt-ch-hdr">{ch_lbl}</div>'
                f'<div class="tt-preview">{_esc(v.get("preview_text", ""))}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            b1, b2, b3 = st.columns(3)
            if b1.button("✕ 左滑不想看", key="tt_btn_pass", use_container_width=True):
                v["status"] = "passed"
                v["swiped_at"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                deferred.discard(v["video_id"])
                _sync_swipe_bg("tracked", v["video_id"], "passed")
                st.rerun(scope="fragment")
            if b2.button("⭐ 存入精華庫", key="tt_btn_fav", use_container_width=True):
                v["status"], v["saved_fav"] = "liked", True
                v["swiped_at"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                deferred.discard(v["video_id"])
                fav_rec = _make_fav_record(v, "tracked")
                fav_ss = st.session_state.setdefault("tt_favorites", [])
                if not any(x.get("video_id") == v["video_id"] for x in fav_ss):
                    fav_ss.insert(0, fav_rec)
                _sync_swipe_bg("tracked", v["video_id"], "liked", saved_fav=True, fav_record=fav_rec)
                st.toast("⭐ 已存入跨裝置精華庫！")
                st.rerun(scope="fragment")
            if b3.button("下一張 →", key="tt_btn_next", use_container_width=True):
                v["status"], v["saved_fav"] = "liked", False
                v["swiped_at"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                deferred.discard(v["video_id"])
                _sync_swipe_bg("tracked", v["video_id"], "liked", saved_fav=False)
                st.rerun(scope="fragment")

            st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
            u1, u2 = st.columns([1.35, 1])
            with u1:
                _render_copy_prompt_button(v, label="📋 複製提示詞")
            with u2:
                st.link_button("↗ 開啟 YouTube 原片", v["url"], use_container_width=True)

        with col_right:
            _render_analysis_blocks(v, "tracked", f"tr_{v['video_id']}", allow_skip_next=True)

    elif sub.startswith("🧭"):
        if not di_queue:
            st.info("🧭 目前探索池卡片已滑完！排程將於每日 07:00 / 13:00 / 20:00 自動補充新題材。")
            return
        v = di_queue[0]
        ch_lbl = "📑 章節時間軸" if bool(v.get("has_chapters")) else "📝 影片簡介摘要"
        long_tag = "<span class='badge-hot'>🎙️ 長片 &gt;60分</span>" if v.get("summary_status") == "too_long" else "<span class='badge-muted'>可背景即時解析或收藏</span>"

        col_left, col_right = st.columns([3.8, 6.2], gap="large")
        with col_left:
            st.markdown(
                f'<div class="tt-card">'
                f'<div class="tt-thumb-wrap"><img src="{_esc(v.get("thumbnail", ""))}" alt="thumb"><span class="tt-dur">{_esc(v.get("duration_str", ""))}</span></div>'
                f'<div class="tt-card-body">'
                f'<div class="tt-meta"><span class="badge-ir">{_esc(v.get("source_tag", "AI 探索"))}</span><span class="badge-muted">{_esc(v.get("channel", ""))}</span>{long_tag}<span>{_esc(v.get("published_tw", ""))}</span><span>剩餘 {len(di_unread_all)} 張</span></div>'
                f'<div class="tt-title">{_esc(v.get("title", ""))}</div>'
                f'<div class="tt-ch-hdr">{ch_lbl}</div>'
                f'<div class="tt-preview">{_esc(v.get("preview_text", ""))}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            b1, b2, b3 = st.columns(3)
            if b1.button("✕ 左滑不想看", key="tt_btn_pass", use_container_width=True):
                now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                cid = v.get("channel_id", "")
                v["status"], v["swiped_at"] = "passed", now_str
                deferred.discard(v["video_id"])
                for kr in st.session_state.get("tt_keywords", []):
                    if kr.get("keyword") == v.get("source_keyword"):
                        kr["weight"] = round(max(0.0, float(kr.get("weight") or 5.0) - 3.5), 2)
                        kr["passes"] = int(kr.get("passes") or 0) + 1
                if cid:
                    bl_local = st.session_state.setdefault("tt_blacklist", [])
                    hit = next((b for b in bl_local if b.get("channel_id") == cid), None)
                    if hit:
                        hit["pass_count"] = int(hit.get("pass_count") or 0) + 1
                        hit["is_blocked"] = hit["pass_count"] >= 3
                        hit["updated_at"] = now_str
                    else:
                        bl_local.append({
                            "channel_id": cid, "channel_name": v.get("channel", ""),
                            "pass_count": 1, "is_blocked": False, "updated_at": now_str,
                        })
                _sync_swipe_bg(
                    "discovery", v["video_id"], "passed",
                    src_keyword=v.get("source_keyword", ""),
                    channel_id=cid,
                    channel_name=v.get("channel", ""),
                )
                st.rerun(scope="fragment")
            if b2.button("⭐ 收入收藏夾", key="tt_btn_fav", use_container_width=True):
                now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                cid = v.get("channel_id", "")
                next_sum = "too_long" if v.get("summary_status") == "too_long" else ("ready" if _parse_ai_obj(v) else "pending")
                v["status"], v["summary_status"] = "bookmarked", next_sum
                v["swiped_at"] = now_str
                deferred.discard(v["video_id"])
                fav_rec = _make_fav_record(v, "discovery")
                fav_ss = st.session_state.setdefault("tt_favorites", [])
                if not any(x.get("video_id") == v["video_id"] for x in fav_ss):
                    fav_ss.insert(0, fav_rec)
                for kr in st.session_state.get("tt_keywords", []):
                    if kr.get("keyword") == v.get("source_keyword"):
                        kr["weight"] = round(min(20.0, float(kr.get("weight") or 5.0) + 6.0), 2)
                        kr["likes"] = int(kr.get("likes") or 0) + 1
                if cid:
                    for b in st.session_state.get("tt_blacklist", []):
                        if b.get("channel_id") == cid and not bool(b.get("is_blocked")) and int(b.get("pass_count") or 0) > 0:
                            b["pass_count"] = max(0, int(b.get("pass_count") or 0) - 1)
                            b["updated_at"] = now_str
                _sync_swipe_bg(
                    "discovery", v["video_id"], "bookmarked",
                    summary_status=next_sum, fav_record=fav_rec, src_keyword=v.get("source_keyword", ""),
                    channel_id=cid, channel_name=v.get("channel", ""),
                )
                st.toast("⭐ 已收入跨裝置收藏夾（關鍵字 +6.0）！")
                st.rerun(scope="fragment")
            if b3.button("下一張 →", key="tt_btn_next", use_container_width=True):
                now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                cid = v.get("channel_id", "")
                v["status"], v["swiped_at"] = "liked", now_str
                deferred.discard(v["video_id"])
                for kr in st.session_state.get("tt_keywords", []):
                    if kr.get("keyword") == v.get("source_keyword"):
                        kr["weight"] = round(min(20.0, float(kr.get("weight") or 5.0) + 4.5), 2)
                        kr["reads"] = int(kr.get("reads") or 0) + 1
                if cid:
                    for b in st.session_state.get("tt_blacklist", []):
                        if b.get("channel_id") == cid and not bool(b.get("is_blocked")) and int(b.get("pass_count") or 0) > 0:
                            b["pass_count"] = max(0, int(b.get("pass_count") or 0) - 1)
                            b["updated_at"] = now_str
                _sync_swipe_bg(
                    "discovery", v["video_id"], "liked",
                    src_keyword=v.get("source_keyword", ""),
                    channel_id=cid, channel_name=v.get("channel", ""),
                )
                st.rerun(scope="fragment")

            st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
            u1, u2 = st.columns([1.35, 1])
            with u1:
                _render_copy_prompt_button(v, label="📋 複製提示詞")
            with u2:
                st.link_button("↗ 開啟 YouTube 原片", v["url"], use_container_width=True)

        with col_right:
            _render_analysis_blocks(v, "discovery", f"di_{v['video_id']}", allow_skip_next=True)

    elif sub.startswith("⭐"):
        f_top1, f_top2 = st.columns([5.2, 1.5], vertical_alignment="center")
        f_top1.caption("收藏獨立保存於雲端 `tantan_db.json → favorites`（與黑名單相同架構），跨手機／電腦開啟自動同步。")
        if f_top2.button("☁️ 重新讀取雲端收藏", key="tt_reload_favs_btn", use_container_width=True):
            _reload_favorites_fresh_from_cloud()
            st.rerun(scope="fragment")

        fav_list = st.session_state.get("tt_favorites", [])
        if not fav_list:
            st.info("⭐ 收藏夾目前是空的，去「AI 探索」收入收藏夾或從「追蹤快滑」存入精華庫吧！")
            return
        for idx, v in enumerate(fav_list):
            st_code = v.get("summary_status", "pending")
            status_badge = "✅ 論述已就緒" if st_code == "ready" else ("🎙️ 長片提示詞模式" if st_code == "too_long" else "⏳ 等待解析")
            with st.expander(f"[{status_badge}] {v.get('channel', '')}｜{v.get('title', '')} ({v.get('duration_str', '')})", expanded=(idx == 0)):
                st.caption(f"收藏於：{v.get('saved_at') or v.get('published_tw', '')} ｜ 來源：{v.get('category') or v.get('source_tag', '')}")
                _render_analysis_blocks(v, v.get("_pool", "tracked"), f"fav_{v['video_id']}_{idx}", allow_skip_next=False)
                st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
                f1, f2, f3 = st.columns([1.4, 1.2, 1])
                with f1:
                    _render_copy_prompt_button(v, label="📋 複製提示詞")
                f2.link_button("↗ 開啟 YouTube 原片", v["url"], use_container_width=True)
                if f3.button("🗑️ 移出收藏夾", key=f"rmfav_{v['video_id']}_{idx}", use_container_width=True):
                    vid_rm = v["video_id"]
                    pool_rm = v.get("_pool", "tracked")
                    st.session_state["tt_favorites"] = [x for x in st.session_state.get("tt_favorites", []) if x.get("video_id") != vid_rm]
                    if pool_rm == "tracked":
                        for item in tr_all:
                            if item.get("video_id") == vid_rm:
                                item["saved_fav"] = False
                        _sync_swipe_bg("tracked", vid_rm, "liked", saved_fav=False, remove_fav=True)
                    else:
                        for item in di_all:
                            if item.get("video_id") == vid_rm:
                                item["status"] = "archived"
                        _sync_swipe_bg("discovery", vid_rm, "archived", remove_fav=True)
                    st.rerun(scope="fragment")

    else:
        _render_admin_tab(tr_all, di_all)


def tantan_page():
    with st.container(key="tantan_card"):
        _tantan_fragment()

# ───────────────────────── 頁面五：實戰盲測練習（結合大盤與資金配置遊戲） ─────────────────────────
PRACTICE_GAME_HTML = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<script src="https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<style>
  :root {
    --bg: #15121d; --card: #1d1928; --card2: #252033; --border: rgba(255,255,255,.12);
    --gold: #f0c44d; --up: #ff4d5a; --dn: #22c55e; --short: #38bdf8;
    --text: #f4f3f8; --muted: #a49eba;
  }
* { box-sizing: border-box; }
  body {
    margin: 0; padding: 12px 14px 28px; background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
  }
  .panel {
    background: var(--card); border: 1px solid var(--border); border-radius: 16px;
    padding: 12px 16px; margin-bottom: 12px; box-shadow: 0 8px 24px rgba(0,0,0,.35);
  }
  .setup-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
  .grp { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .pill-btn {
    cursor: pointer; border: 1px solid rgba(255,255,255,.13); background: #1c1e26; color: #fff;
    padding: 6px 12px; border-radius: 9px; font-size: .82rem; font-weight: 700;
    transition: all .15s; display: inline-flex; align-items: center; gap: 5px;
  }
  .pill-btn:hover:not(:disabled) { background: #252834; border-color: var(--gold); transform: translateY(-1px); }
  .pill-btn:disabled { opacity: .4; cursor: not-allowed; }
  .pill-btn.gold { background: #e0b85c; color: #111217; border-color: #e0b85c; }
  .pill-btn.long { background: linear-gradient(135deg, #dc2626, #ff4d5a); border-color: #ff4d5a; color: #fff; }
  .pill-btn.short { background: linear-gradient(135deg, #0284c7, #38bdf8); border-color: #38bdf8; color: #071320; }
  .pill-btn.close { background: #2a2f3d; border-color: rgba(255,255,255,.18); color: #f3f4f6; }
  .pill-btn.next { background: linear-gradient(135deg, #16a34a, #22c55e); border-color: #4ade80; color: #052010; font-size: .92rem; padding: 8px 18px; }
  .pill-btn.active { background: var(--gold); color: #16111f; border-color: var(--gold); }
  .pill-btn.sm { padding: 3px 8px; font-size: .74rem; border-radius: 6px; }
  .inp {
    background: #181c27; border: 1px solid rgba(255,255,255,.18); color: #fff; border-radius: 8px;
    padding: 5px 9px; font-size: .84rem; font-weight: 700; outline: none;
  }
  .inp:focus { border-color: var(--gold); }
  .inp:disabled { opacity: .45; cursor: not-allowed; }
  .file-lbl {
    cursor: pointer; border: 1px dashed #60a5fa; background: rgba(59,130,246,.12);
    color: #bfdbfe; padding: 5px 11px; border-radius: 8px; font-size: .8rem; font-weight: 700;
  }
  .file-lbl.ok { border-color: #22c55e; background: rgba(34,197,94,.14); color: #86efac; }
  .file-lbl input { display: none; }

  .hud-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
  @media (max-width: 1100px) { .hud-grid { grid-template-columns: repeat(3, 1fr); } }
  .hud-card {
    background: #232836; border: 1px solid rgba(255,255,255,.13);
    border-radius: 12px; padding: 9px 12px; position: relative; overflow: hidden;
  }
  .hud-card::before { content: ""; position: absolute; left: 0; top: 0; width: 4px; height: 100%; background: var(--gold); }
  .hud-card.up::before { background: var(--up); }
  .hud-card.dn::before { background: var(--dn); }
  .hud-card.short::before { background: var(--short); }
  .hud-lbl { font-size: .74rem; color: var(--muted); font-weight: 700; }
  .hud-val { font-size: 1.2rem; font-weight: 900; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .hud-sub { font-size: .72rem; color: #c7c1dc; margin-top: 2px; font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

  .charts-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
  @media (max-width: 980px) { .charts-grid { grid-template-columns: 1fr; } }
  .chart-box { background: #000; border: 1px solid rgba(255,255,255,.09); border-radius: 14px; overflow: hidden; position: relative; }
  .chart-head {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;
    padding: 7px 12px; background: #14161d; border-bottom: 1px solid rgba(255,255,255,.08); font-size: .85rem; font-weight: 800;
  }
  .chart-stage { position: relative; width: 100%; height: 370px; overflow: hidden; }
  .chart-lg {
    position: absolute; left: 10px; top: 6px; z-index: 12; font-size: 11.5px; line-height: 1.5;
    color: #d6d2e6; pointer-events: none; text-shadow: 0 0 6px #000, 0 0 3px #000; font-variant-numeric: tabular-nums;
  }
  .chart-el { width: 100%; height: 370px; }

  .draw-layer {
    position: absolute; left: 0; top: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 8; overflow: hidden;
  }
  .draw-capture {
    position: absolute; left: 0; top: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 10; cursor: crosshair;
  }
  .draw-capture.active { pointer-events: auto; }
  .draw-hint {
    position: absolute; right: 10px; bottom: 8px; z-index: 13; pointer-events: none;
    background: rgba(20,16,29,.92); border: 1px solid var(--gold); color: var(--gold);
    padding: 4px 10px; border-radius: 8px; font-size: .74rem; font-weight: 800; display: none;
    box-shadow: 0 4px 14px rgba(0,0,0,.6);
  }
  .dw-box { position: absolute; pointer-events: none; user-select: none; }
  .dw-handle-y {
    position: absolute; left: 0; right: 0; height: 10px; margin-top: -5px;
    pointer-events: auto; cursor: ns-resize; z-index: 4;
  }
  .dw-handle-y:hover::after {
    content: ""; position: absolute; left: 0; right: 0; top: 4px; height: 2px; background: #fff; opacity: .9;
  }
  .dw-handle-x {
    position: absolute; top: 0; bottom: 0; width: 10px; margin-left: -5px;
    pointer-events: auto; cursor: ew-resize; z-index: 4;
  }
  .dw-del {
    position: absolute; top: -9px; right: -9px; width: 18px; height: 18px; border-radius: 50%;
    border: 1px solid rgba(255,255,255,.55); background: #1e1829; color: #fff;
    font-size: 10px; line-height: 16px; text-align: center; padding: 0;
    cursor: pointer; pointer-events: auto; z-index: 6; font-weight: 900;
  }
  .dw-del:hover { background: var(--up); border-color: #fff; }
  .dw-line-hit { position:absolute; height:14px; margin-top:-7px; background:transparent; border-top:2px solid transparent; pointer-events:auto; cursor:move; z-index:5; transform-origin:0 7px; }
  .dw-line-hit::after { content:""; position:absolute; left:0; right:0; top:-2px; height:3px; background:var(--line-color,#FFC83D); box-shadow:0 0 4px rgba(255,255,255,.25); }
  .dw-line-hit.draft::after { background:repeating-linear-gradient(90deg,#FFC83D 0 7px,transparent 7px 12px); }
  .dw-line-handle { position:absolute; width:13px; height:13px; margin:-6.5px 0 0 -6.5px; border-radius:50%; background:#14101d; border:2px solid var(--gold); pointer-events:auto; cursor:crosshair; z-index:7; box-shadow:0 0 4px rgba(0,0,0,.8); }
  .dw-line-handle.draft { width:14px;height:14px;background:var(--gold); }
  .dw-pill {
    position: absolute; left: 50%; transform: translateX(-50%); white-space: nowrap;
    padding: 2px 8px; border-radius: 6px; font-size: 11px; font-weight: 800;
    font-variant-numeric: tabular-nums; box-shadow: 0 2px 10px rgba(0,0,0,.65);
    pointer-events: none; z-index: 5;
  }
  .dw-pill-rr {
    background: rgba(18, 14, 28, .95); border: 1.5px solid var(--gold); color: var(--gold);
    padding: 3px 9px; font-size: 11.5px; pointer-events: auto; cursor: ns-resize;
  }
  .dw-zone-lbl {
    position: absolute; left: 6px; right: 6px; text-align: center; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; font-size: 10.5px; font-weight: 800;
    text-shadow: 0 1px 4px #000; pointer-events: none; font-variant-numeric: tabular-nums;
  }

  .cockpit { display: grid; grid-template-columns: 1.45fr 1fr; gap: 12px; }
  @media (max-width: 1020px) { .cockpit { grid-template-columns: 1fr; } }
  .cp-box { background: var(--card2); border: 1px solid rgba(255,255,255,.09); border-radius: 13px; padding: 12px 14px; display: flex; flex-direction: column; }
  .cp-title { font-size: .88rem; font-weight: 800; color: var(--gold); margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
  .order-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
  .field-mini { display: flex; flex-direction: column; gap: 3px; }
  .field-mini label { font-size: .72rem; color: var(--muted); font-weight: 700; }
  .field-mini .inp { width: 100% !important; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 8px; }
  .grid-order-type { display: grid; grid-template-columns: 1.35fr 1fr 0.85fr; gap: 8px; margin-bottom: 8px; }
  .grid-alloc { display: grid; grid-template-columns: 1fr 1.8fr; gap: 10px; align-items: end; margin-bottom: 8px; }
  .grid-alloc-btns { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  .grid-px-btns { display: grid; grid-template-columns: repeat(5, 1fr); gap: 5px; margin-bottom: 8px; }
  .grid-3 .pill-btn, .grid-alloc-btns .pill-btn, .grid-px-btns .pill-btn { width: 100%; justify-content: center; }

  .lev-quick-bar {
    background: #1a1e2a; border: 1px solid rgba(255,255,255,.12); border-radius: 10px;
    padding: 7px 9px; margin-bottom: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
  }
  .lev-quick-bar .lbl { font-size: .75rem; font-weight: 800; color: var(--gold); white-space: nowrap; }

  .maint-wrap { margin-top: 6px; background: #1a1e2a; border: 1px solid rgba(255,255,255,.12); border-radius: 9px; padding: 8px 10px; }
  .maint-track { height: 9px; background: #222530; border-radius: 99px; overflow: hidden; margin-top: 5px; }
  .maint-fill { height: 100%; width: 100%; background: linear-gradient(90deg, #22c55e, #84cc16); transition: width .25s ease; }
  .maint-fill.warn { background: linear-gradient(90deg, #f59e0b, #f97316); }
  .maint-fill.danger { background: linear-gradient(90deg, #dc2626, #ff4d5a); }

  .pending-box {
    margin-top: 8px; background: #1a1e2a; border: 1px solid rgba(255,255,255,.12); border-radius: 8px;
    padding: 6px 9px; font-size: .76rem; max-height: 82px; overflow-y: auto;
  }
  .event-feed {
    margin-top: 8px; flex: 1; min-height: 120px; max-height: 175px; overflow-y: auto; font-size: .78rem; line-height: 1.5;
    background: #171a24; border: 1px solid rgba(255,255,255,.11); border-radius: 8px; padding: 6px 10px; color: #d6d2e6;
    font-variant-numeric: tabular-nums;
  }

  .result-banner {
    display: none; background: #14161d;
    border: 1.5px solid var(--gold); border-radius: 16px; padding: 16px 18px; margin-bottom: 12px;
    box-shadow: 0 12px 32px rgba(0,0,0,.5);
  }
  .rank-badge {
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    width: 58px; height: 58px; border-radius: 14px; font-size: 2rem; font-weight: 900;
    background: linear-gradient(135deg, #f59e0b, #FFC83D); color: #16111f;
    box-shadow: 0 0 20px rgba(255,200,61,.45);
  }
  .kpi-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin-top: 12px; }
  @media (max-width: 1050px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
  .kpi-card { background: #1a1e2a; border: 1px solid rgba(255,255,255,.12); border-radius: 10px; padding: 8px 11px; }
  .kpi-lbl { font-size: .72rem; color: var(--muted); font-weight: 700; }
  .kpi-val { font-size: 1.2rem; font-weight: 900; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .kpi-sub { font-size: .71rem; color: #c7c1dc; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .eq-chart-wrap {
    margin-top: 12px; background: #000; border: 1px solid rgba(255,255,255,.09); border-radius: 12px;
    overflow: hidden; position: relative;
  }
  .eq-chart-head {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
    padding: 7px 12px; background: #14161d; border-bottom: 1px solid rgba(255,255,255,.08); font-size: .82rem; font-weight: 800;
  }
  .eq-lg {
    position: absolute; left: 10px; top: 38px; z-index: 6; font-size: 11.5px; line-height: 1.5;
    color: #e6e2f5; pointer-events: none; text-shadow: 0 0 6px #000, 0 0 3px #000; font-variant-numeric: tabular-nums;
    max-width: calc(100% - 85px);
  }
  .nav-tbl-wrap { margin-top: 12px; background: #1a1e2a; border: 1px solid rgba(255,255,255,.12); border-radius: 12px; padding: 10px 12px; }
  tr.has-op td:first-child { border-left: 3px solid var(--gold); }
  tr.has-op { background: rgba(255, 200, 61, 0.04); }
  tr.has-cond-only td:first-child { border-left: 3px solid #a78bfa; }
  tr.has-cond-only { background: rgba(167, 139, 250, 0.05); }

  .op-line {
    padding: 2px 6px; margin-bottom: 3px; border-radius: 5px; font-size: .75rem; line-height: 1.45;
    border-left: 3px solid #64748b; background: rgba(255,255,255,.035);
  }
  .op-line:last-child { margin-bottom: 0; }
  .op-line.cat-fill { border-left-color: var(--gold); background: rgba(255,200,61,.08); }
  .op-line.cat-cond { border-left-color: #a78bfa; background: rgba(167,139,250,.10); }
  .op-line.cat-order { border-left-color: #38bdf8; background: rgba(56,189,248,.08); }
  .op-line.cat-warn { border-left-color: var(--up); background: rgba(255,77,90,.12); }
  .end-cond-note {
    margin-top: 4px; padding-top: 3px; border-top: 1px dashed rgba(167,139,250,.32);
    font-size: .71rem; color: #c4b5fd; font-weight: 700;
  }

  table { width: 100%; border-collapse: collapse; font-size: .78rem; font-variant-numeric: tabular-nums; margin-top: 6px; }
  th { background: #171921; color: #9ca3af; padding: 6px 8px; text-align: right; border-bottom: 1px solid rgba(255,255,255,.09); position: sticky; top: 0; z-index: 2; }
  th.c, td.c { text-align: center; }
  th.l, td.l { text-align: left; }
  td { padding: 5px 8px; text-align: right; border-bottom: 1px solid rgba(60,48,87,.45); vertical-align: top; }
  .up-txt { color: var(--up); font-weight: 800; }
  .dn-txt { color: var(--dn); font-weight: 800; }
  .short-txt { color: var(--short); font-weight: 800; }

  .float-win {
    display: none; position: fixed; top: 56px; left: calc(50% - 260px); width: 520px; max-width: 95vw;
    z-index: 9999; background: rgba(18, 19, 25, 0.98); backdrop-filter: blur(12px);
    border: 1.5px solid var(--gold); border-radius: 15px;
    box-shadow: 0 18px 48px rgba(0,0,0,.78), 0 0 22px rgba(255,200,61,.18);
    overflow: hidden;
  }
  .fw-head {
    cursor: move; user-select: none; padding: 10px 14px;
    background: #171921;
    border-bottom: 1px solid rgba(255,255,255,.1); display: flex; justify-content: space-between; align-items: center;
  }
  .fw-body { padding: 12px 14px; }
  .fw-stats {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 5px 10px;
    background: #100c17; border: 1px solid rgba(255,255,255,.09); border-radius: 10px; padding: 8px 10px;
    font-size: .77rem; margin-bottom: 9px; font-variant-numeric: tabular-nums;
  }
  .fw-buckets { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 9px; }
  .bkt-card {
    background: #151021; border: 1px solid rgba(255,255,255,.09); border-radius: 8px; padding: 6px 8px;
    font-size: .74rem; line-height: 1.4; cursor: pointer; transition: all .15s;
  }
  .bkt-card.sel { border-color: var(--gold); background: rgba(224,184,92,.14); box-shadow: 0 0 0 1px rgba(255,200,61,.45); }
  .bkt-card.empty { opacity: .42; cursor: default; }
  .fw-tabs { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; margin-bottom: 10px; }
  .fw-cond-list {
    margin-top: 9px; max-height: 120px; overflow-y: auto; background: #100c17;
    border: 1px solid rgba(255,255,255,.09); border-radius: 9px; padding: 6px 9px; font-size: .75rem;
  }
  .cond-row {
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
    padding: 4px 0; border-bottom: 1px solid rgba(60,48,87,.45);
  }
  .cond-row:last-child { border-bottom: none; }
  .rb-step {
    background: #130e1e; border-left: 3px solid var(--gold); border-radius: 6px;
    padding: 6px 9px; margin-bottom: 6px; font-size: .78rem; line-height: 1.45;
  }
  .rb-warn {
    background: rgba(245,158,11,.14); border: 1px solid rgba(245,158,11,.5); color: #fde68a;
    border-radius: 8px; padding: 6px 10px; font-size: .76rem; margin-bottom: 8px;
  }
</style>
</head>
<body>

<div class="panel">
  <div class="setup-bar">
    <div class="grp">
      <strong style="color:var(--gold);font-size:1rem;">🎮 K 線盲測資金配置實戰</strong>
      <label class="file-lbl" id="lblIdxFile">📈 上傳大盤檔 (.xlsx/.csv)<input type="file" id="inIdxFile" accept=".xlsx,.xls,.csv" /></label>
      <label class="file-lbl" id="lblStkFile">🎯 上傳練習標的檔 (.xlsx/.csv)<input type="file" id="inStkFile" accept=".xlsx,.xls,.csv" /></label>
      <button class="pill-btn" onclick="loadBuiltInData()">⚡ 使用內建 00631L + 大盤</button>
    </div>
    <div class="grp">
      <span style="font-size:.78rem;color:var(--muted);">初始資金(萬)</span>
      <input type="number" id="inInitCap" class="inp" value="100" min="10" max="10000" step="10" style="width:74px;" />
      <span style="font-size:.78rem;color:var(--muted);">回合天數</span>
      <select id="inRoundDays" class="inp">
        <option value="40">40 交易日</option>
        <option value="60" selected>60 交易日</option>
        <option value="120">120 交易日</option>
        <option value="0">無限（手動結算）</option>
      </select>
      <label style="font-size:.78rem;display:inline-flex;align-items:center;gap:4px;cursor:pointer;">
        <input type="checkbox" id="chkBlind" checked onchange="onToggleBlind()" /> 盲測遮蔽日期
      </label>
      <button class="pill-btn gold" onclick="startNewRound()">🎲 隨機新開一局</button>
    </div>
  </div>
</div>

<div class="result-banner" id="resultBanner"></div>

<div class="hud-grid" style="margin-bottom:12px;">
  <div class="hud-card" id="hudEqCard">
    <div class="hud-lbl">總權益 (Net Equity)</div>
    <div class="hud-val" id="hudEq">1,000,000</div>
    <div class="hud-sub" id="hudRet">總報酬 +0.00%</div>
  </div>
  <div class="hud-card">
    <div class="hud-lbl">可用資金 (Free Cash)</div>
    <div class="hud-val" id="hudCash">1,000,000</div>
    <div class="hud-sub" id="hudCapUse">資金使用率 0.0%</div>
  </div>
  <div class="hud-card" id="hudPosCard">
    <div class="hud-lbl">持倉明細 (現股 / 融資 / 融券)</div>
    <div class="hud-val" id="hudPos">空手</div>
    <div class="hud-sub" id="hudUnpnl">等待進場機會</div>
  </div>
  <div class="hud-card" id="hudLevCard">
    <div class="hud-lbl">槓桿率 (Leverage)</div>
    <div class="hud-val" id="hudLev">0.00x 空手</div>
    <div class="hud-sub" id="hudLevSub">總曝險 0 元</div>
  </div>
  <div class="hud-card">
    <div class="hud-lbl">累計稅費 ＋ 信用息</div>
    <div class="hud-val" id="hudCost">0 元</div>
    <div class="hud-sub" id="hudTaxRule">手續費6折｜稅率自動辨識</div>
  </div>
  <div class="hud-card">
    <div class="hud-lbl">推演進度（熱鍵：空白鍵）</div>
    <div class="hud-val" id="hudDay">Day 0 / 60</div>
    <div class="hud-sub" id="hudDateMask">日期盲測隱藏中</div>
  </div>
</div>

<div class="charts-grid">
  <div class="chart-box" id="idxChartBox">
    <div class="chart-head">
      <div class="grp">
        <span style="color:#FFC83D;" id="idxTitle">📈 大盤指數</span>
        <button class="pill-btn sm" onclick="renderBothCharts(0, true)" title="重置雙圖視角">↺</button>
        <button class="pill-btn sm" id="btnIdxPR" onclick="toggleDrawTool('idx','pr')" title="價格範圍測量：點起點與終點量測漲跌幅與K棒數">📏 價格範圍</button>
        <button class="pill-btn sm" id="btnIdxLine" onclick="toggleDrawTool('idx','line')" title="兩點畫趨勢線">／ 趨勢線</button>
        <button class="pill-btn sm" id="btnIdxClrDraw" onclick="clearDrawings('idx')" style="display:none;" title="清除大盤畫線">🗑️</button>
        <button class="pill-btn sm" onclick="clearAllDrawings()" title="一鍵清除大盤與標的所有畫線">清除全部</button>
      </div>
      <span id="idxQuote" style="font-variant-numeric:tabular-nums;">—</span>
    </div>
    <div class="chart-stage">
      <div class="chart-lg" id="idxLegend"></div>
      <div class="chart-el" id="idxChartEl"></div>
      <div class="draw-layer" id="idxDrawLayer"></div>
      <div class="draw-capture" id="idxDrawCapture"></div>
      <div class="draw-hint" id="idxDrawHint"></div>
    </div>
  </div>

  <div class="chart-box" id="stkChartBox">
    <div class="chart-head">
      <div class="grp">
        <span style="color:#60a5fa;" id="stkTitle">🎯 練習標的</span>
        <button class="pill-btn sm" onclick="renderBothCharts(0, true)" title="重置雙圖視角">↺</button>
        <button class="pill-btn sm" id="btnStkPR" onclick="toggleDrawTool('stk','pr')" title="價格範圍測量：點起點與終點量測漲跌幅與K棒數">📏 價格範圍</button>
        <button class="pill-btn sm" id="btnStkLine" onclick="toggleDrawTool('stk','line')" title="兩點畫趨勢線">／ 趨勢線</button>
        <button class="pill-btn sm" id="btnStkLongRR" onclick="toggleDrawTool('stk','long_rr')" title="多頭倉位風報比尺：點擊圖表放置並拖曳調整停利/進場/停損">📈 多頭R:R</button>
        <button class="pill-btn sm" id="btnStkShortRR" onclick="toggleDrawTool('stk','short_rr')" title="空頭倉位風報比尺：點擊圖表放置並拖曳調整停利/進場/停損">📉 空頭R:R</button>
        <button class="pill-btn sm" id="btnStkApplyRR" onclick="applyRRToOrders()" style="display:none;border-color:#FFC83D;color:#FFC83D;" title="空手時帶入限價進場；持倉時一鍵套用為停利/停損條件單">⚡ 套用價位</button>
        <button class="pill-btn sm" id="btnStkClrDraw" onclick="clearDrawings('stk')" style="display:none;" title="清除標的畫線">🗑️</button>
      </div>
      <span id="stkQuote" style="font-variant-numeric:tabular-nums;">—</span>
    </div>
    <div class="chart-stage">
      <div class="chart-lg" id="stkLegend"></div>
      <div class="chart-el" id="stkChartEl"></div>
      <div class="draw-layer" id="stkDrawLayer"></div>
      <div class="draw-capture" id="stkDrawCapture"></div>
      <div class="draw-hint" id="stkDrawHint"></div>
    </div>
  </div>
</div>

<div class="cockpit">
  <div class="cp-box">
    <div class="cp-title">
      <span>🎯 盤後委託下單控制台（次日搓合成交）</span>
      <span id="estCostTxt" style="font-size:.75rem;color:#c7c1dc;font-weight:600;">預估自備款：—</span>
    </div>

    <div class="lev-quick-bar">
      <span class="lbl">⚖️ 目標槓桿試算：</span>
      <button class="pill-btn sm short" onclick="openRebalModal(-1.0)">-1.0x</button>
      <button class="pill-btn sm" onclick="openRebalModal(0)">0x</button>
      <button class="pill-btn sm" onclick="openRebalModal(0.5)">0.5x</button>
      <button class="pill-btn sm" onclick="openRebalModal(1.0)">1.0x</button>
      <button class="pill-btn sm" onclick="openRebalModal(1.5)">1.5x</button>
      <button class="pill-btn sm" onclick="openRebalModal(2.0)">2.0x</button>
      <button class="pill-btn sm long" onclick="openRebalModal(2.4)">2.4x</button>
      <input type="number" id="inTargetLevQuick" class="inp" value="1.5" min="-1.1" max="2.5" step="0.1" style="width:62px;padding:3px 6px;font-size:.78rem;" />
      <button class="pill-btn sm gold" onclick="openRebalModal(parseFloat(document.getElementById('inTargetLevQuick').value))">📐 試算調倉 (L)</button>
    </div>

    <div class="grid-3">
      <button class="pill-btn active" id="modeCash" onclick="setTradeMode('cash')">💵 現股買進 (1x)</button>
      <button class="pill-btn" id="modeMargin" onclick="setTradeMode('margin')">⚡ 融資買進 (2.5x・6成)</button>
      <button class="pill-btn" id="modeShort" onclick="setTradeMode('short')">❄️ 融券放空 (9成保證金)</button>
    </div>

    <div class="grid-order-type">
      <div class="field-mini">
        <label>委託方式（看盤為收盤後）</label>
        <select id="inOrdType" class="inp" onchange="onOrderTypeChange()">
          <option value="mkt_open" selected>⚡ 次日開盤市價 (MKT)</option>
          <option value="limit">🎯 限價單 (Limit・低買/高空)</option>
          <option value="stop">🚀 突破觸價單 (Stop・站上買/破低空)</option>
        </select>
      </div>
      <div class="field-mini">
        <label id="lblOrdPx">委託價格（開盤價成交）</label>
        <input type="number" id="inOrdPx" class="inp" step="0.05" disabled oninput="updateEstCost()" />
      </div>
      <div class="field-mini">
        <label>效期</label>
        <select id="inOrdTif" class="inp" disabled>
          <option value="ROD" selected>ROD 當日</option>
          <option value="GTC">GTC 持續</option>
        </select>
      </div>
    </div>

    <div class="grid-px-btns" id="pxQuickRow" style="display:none;">
      <button class="pill-btn sm" onclick="adjOrdPx(-0.03)">-3%</button>
      <button class="pill-btn sm" onclick="adjOrdPx(-0.01)">-1%</button>
      <button class="pill-btn sm" onclick="adjOrdPx(0)">昨收</button>
      <button class="pill-btn sm" onclick="adjOrdPx(0.01)">+1%</button>
      <button class="pill-btn sm" onclick="adjOrdPx(0.03)">+3%</button>
    </div>

    <div class="grid-alloc">
      <div class="field-mini">
        <label>委託張數 (1張=1000股)</label>
        <input type="number" id="inQty" class="inp" value="1" min="1" max="9999" step="1" oninput="updateEstCost()" />
      </div>
      <div class="field-mini">
        <label>依可用資金快速配置</label>
        <div class="grid-alloc-btns">
          <button class="pill-btn" onclick="allocPct(0.25)">25%</button>
          <button class="pill-btn" onclick="allocPct(0.50)">50%</button>
          <button class="pill-btn" onclick="allocPct(0.75)">75%</button>
          <button class="pill-btn" onclick="allocPct(1.00)">All-in</button>
        </div>
      </div>
    </div>

    <div class="grid-3" style="margin-bottom:0;">
      <button class="pill-btn long" onclick="submitEntryOrder('long')" style="padding:10px;">📥 委託買進 (B)</button>
      <button class="pill-btn short" onclick="submitEntryOrder('short')" style="padding:10px;">📥 委託放空 (S)</button>
      <button class="pill-btn close" id="btnClose" onclick="openCloseModal()" style="padding:10px;" disabled>⚡ 平倉 / 條件單 (C)</button>
    </div>

    <div class="pending-box" id="pendingBox">
      <div style="color:var(--muted);text-align:center;">目前無待成交委託單（送出委託後按「▶ 下一天」或空白鍵撮合）</div>
    </div>
  </div>

  <div class="cp-box">
    <div class="cp-title">
      <span>⏱ 時間推進與信用風控</span>
      <span id="sltpStatus" style="font-size:.75rem;color:#c7c1dc;font-weight:600;">委託 0｜條件單 0</span>
    </div>
    <div class="order-row">
      <button class="pill-btn next" onclick="stepDays(1)" style="flex:1.4;justify-content:center;">▶ 下一天 (+1日)</button>
      <button class="pill-btn" onclick="stepDays(5)">⏩ +5日</button>
      <button class="pill-btn" id="btnAuto" onclick="toggleAutoPlay()">⏯ 自動</button>
      <button class="pill-btn gold" onclick="finishRound()">🏁 結算看答案</button>
    </div>
    <div class="maint-wrap">
      <div style="display:flex;justify-content:space-between;font-size:.77rem;font-weight:700;gap:6px;">
        <span>整戶維持率（收盤 &lt;130% 追繳，T+2 斷頭）</span>
        <span id="maintVal" style="color:#86efac;">無信用部位（安全）</span>
      </div>
      <div class="maint-track"><div class="maint-fill" id="maintFill"></div></div>
    </div>
    <div class="event-feed" id="eventFeed">準備就緒：請點擊「隨機新開一局」或按空白鍵開始推演。</div>
  </div>
</div>

<div class="panel" style="margin-top:12px;">
  <div style="font-size:.9rem;font-weight:800;color:var(--gold);margin-bottom:4px;">📋 本局實戰交易紀錄</div>
  <div style="overflow-x:auto;max-height:220px;">
    <table>
      <thead>
        <tr>
          <th class="c">#</th><th class="c">帳別</th><th class="c">進場日</th><th>進場均價</th>
          <th class="c">出場日</th><th>出場價</th><th>張數</th><th>稅費+息</th><th>淨報酬%</th><th>淨損益(元)</th><th class="c">原因</th>
        </tr>
      </thead>
      <tbody id="logBody"><tr><td colspan="11" class="c" style="color:var(--muted);padding:12px;">尚無平倉紀錄</td></tr></tbody>
    </table>
  </div>
</div>

<div class="float-win" id="closeModal">
  <div class="fw-head" id="closeModalHead">
    <span style="font-weight:900;color:var(--gold);font-size:.9rem;">⚡ 分帳平倉、智慧條件單 &amp; 調槓桿（可拖曳）</span>
    <button class="pill-btn sm" onclick="hideCloseModal()">✕</button>
  </div>
  <div class="fw-body">
    <div class="fw-stats" id="fwStats"></div>
    <div style="font-size:.72rem;color:var(--muted);font-weight:700;margin-bottom:4px;">選擇要平倉／設定條件單的帳別（點擊切換）：</div>
    <div class="fw-buckets" id="fwBuckets"></div>

    <div class="fw-tabs">
      <button class="pill-btn active sm" id="tabMkt" onclick="switchFwTab('mkt')" style="justify-content:center;">⚡ 委託平倉</button>
      <button class="pill-btn sm" id="tabCond" onclick="switchFwTab('cond')" style="justify-content:center;">🎯 條件單</button>
      <button class="pill-btn sm" id="tabPay" onclick="switchFwTab('pay')" style="justify-content:center;">💰 還融資</button>
      <button class="pill-btn sm gold" onclick="openRebalModal()" style="justify-content:center;">⚖️ 調槓桿</button>
    </div>

    <div id="fwMktPane">
      <div class="grid-order-type" style="margin-bottom:8px;">
        <div class="field-mini">
          <label>平倉委託方式</label>
          <select id="fwCloseOrdType" class="inp" onchange="onCloseOrdTypeChange()">
            <option value="mkt_open" selected>⚡ 次日開盤市價</option>
            <option value="limit">🎯 限價平倉 (Limit)</option>
          </select>
        </div>
        <div class="field-mini">
          <label id="lblFwClosePx">平倉限價</label>
          <input type="number" id="fwClosePx" class="inp" step="0.05" disabled oninput="updateClosePreview()" />
        </div>
        <div class="field-mini">
          <label>效期</label>
          <select id="fwCloseTif" class="inp" disabled>
            <option value="ROD" selected>ROD 當日</option>
            <option value="GTC">GTC 持續</option>
          </select>
        </div>
      </div>

      <div class="grid-alloc" style="margin-bottom:8px;">
        <div class="field-mini">
          <label>平倉張數</label>
          <input type="number" id="fwMktQty" class="inp" value="1" min="1" step="1" oninput="updateClosePreview()" />
        </div>
        <div class="field-mini">
          <label>快速減碼比例</label>
          <div class="grid-alloc-btns">
            <button class="pill-btn sm" onclick="setFwQty('fwMktQty', 0.25)">25%</button>
            <button class="pill-btn sm" onclick="setFwQty('fwMktQty', 0.50)">50%</button>
            <button class="pill-btn sm" onclick="setFwQty('fwMktQty', 0.75)">75%</button>
            <button class="pill-btn sm" onclick="setFwQty('fwMktQty', 1.00)">全部</button>
          </div>
        </div>
      </div>
      <div id="fwMktPrev" style="font-size:.76rem;color:#c7c1dc;margin-bottom:9px;">—</div>
      <button class="pill-btn close" onclick="submitCloseOrder()" style="width:100%;justify-content:center;padding:9px;">📥 送出平倉委託（次日撮合）</button>
    </div>

    <div id="fwCondPane" style="display:none;">
      <div style="display:grid;grid-template-columns:1.25fr 1fr 0.85fr;gap:8px;margin-bottom:8px;">
        <div class="field-mini">
          <label>條件單類型（盤中觸價）</label>
          <select id="fwCondType" class="inp" onchange="onCondTypeChange()">
            <option value="sl">🛑 觸價停損 (Stop)</option>
            <option value="tp">🎉 觸價停利 (Limit)</option>
            <option value="trail">📐 移動停損 (%)</option>
          </select>
        </div>
        <div class="field-mini">
          <label id="fwCondValLbl">觸發價格</label>
          <input type="number" id="fwCondVal" class="inp" step="0.05" oninput="updateCondPreview()" />
        </div>
        <div class="field-mini">
          <label>平倉張數</label>
          <input type="number" id="fwCondQty" class="inp" value="1" min="1" step="1" oninput="updateCondPreview()" />
        </div>
      </div>
      <div id="fwCondPreview" style="font-size:.78rem;color:#e2dff0;background:#211b2d;border:1px solid #493b61;border-radius:8px;padding:8px 10px;margin:-1px 0 9px;">輸入觸發價後，顯示該價格下所選倉位的預估損益與報酬率。</div>
      <div class="grid-alloc-btns" style="margin-bottom:9px;">
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.25)">25%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.50)">50%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.75)">75%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 1.00)">100%全平</button>
      </div>
      <button class="pill-btn gold" onclick="addCondOrder()" style="width:100%;justify-content:center;padding:9px;">📌 掛出條件單（繪製於 K 線）</button>
    </div>

    <div id="fwPayPane" style="display:none;">
      <div class="grid-alloc" style="margin-bottom:8px;">
        <div class="field-mini">
          <label>償還融資轉現股（張）</label>
          <input type="number" id="fwPayQty" class="inp" value="1" min="1" step="1" oninput="updatePayPreview()" />
        </div>
        <div class="field-mini">
          <label>快速償還比例</label>
          <div class="grid-alloc-btns">
            <button class="pill-btn sm" onclick="setPayQty(0.25)">25%</button>
            <button class="pill-btn sm" onclick="setPayQty(0.50)">50%</button>
            <button class="pill-btn sm" onclick="setPayQty(0.75)">75%</button>
            <button class="pill-btn sm" onclick="setPayQty(1.00)">可還上限</button>
          </div>
        </div>
      </div>
      <div id="fwPayPrev" style="font-size:.76rem;color:#c7c1dc;margin-bottom:9px;">—</div>
      <button class="pill-btn gold" id="btnExecPay" onclick="execMarginPaydown()" style="width:100%;justify-content:center;padding:9px;">💰 立即現金償還融資（轉現股・零稅費）</button>
    </div>

    <div class="fw-cond-list" id="fwCondList"></div>
  </div>
</div>

<div class="float-win" id="rebalModal" style="width:540px;top:64px;left:calc(50% - 270px);z-index:10010;">
  <div class="fw-head" id="rebalModalHead">
    <span style="font-weight:900;color:var(--gold);font-size:.92rem;">⚖️ 目標槓桿自動試算與調倉確認（可拖曳）</span>
    <button class="pill-btn sm" onclick="hideRebalModal()">✕</button>
  </div>
  <div class="fw-body">
    <div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:9px;">
      <button class="pill-btn sm short" onclick="setRbTarget(-1.0)">-1.0x</button>
      <button class="pill-btn sm short" onclick="setRbTarget(-0.5)">-0.5x</button>
      <button class="pill-btn sm" onclick="setRbTarget(0)">0x 清倉</button>
      <button class="pill-btn sm" onclick="setRbTarget(0.5)">0.5x</button>
      <button class="pill-btn sm" onclick="setRbTarget(1.0)">1.0x</button>
      <button class="pill-btn sm" onclick="setRbTarget(1.5)">1.5x</button>
      <button class="pill-btn sm" onclick="setRbTarget(2.0)">2.0x</button>
      <button class="pill-btn sm long" onclick="setRbTarget(2.4)">2.4x</button>
    </div>

    <div class="grid-order-type" style="margin-bottom:9px;">
      <div class="field-mini">
        <label>目標槓桿（負=放空 / 正=做多）</label>
        <input type="number" id="rbTargetLev" class="inp" value="1.0" min="-1.1" max="2.5" step="0.1" oninput="computeRebalancePreview()" />
      </div>
      <div class="field-mini">
        <label>調倉委託方式</label>
        <select id="rbOrdType" class="inp" onchange="onRbOrdTypeChange()">
          <option value="mkt_open" selected>⚡ 次日開盤市價</option>
          <option value="limit">🎯 指定限價</option>
        </select>
      </div>
      <div class="field-mini">
        <label id="lblRbPx">試算價格（收盤）</label>
        <input type="number" id="rbOrdPx" class="inp" step="0.05" disabled oninput="computeRebalancePreview()" />
      </div>
    </div>

    <div class="fw-stats" id="rbStats"></div>
    <div id="rbWarnBox" style="display:none;" class="rb-warn"></div>

    <div style="font-size:.75rem;color:var(--gold);font-weight:800;margin-bottom:5px;">📋 系統建議操作步驟（按下確認後才會送出次日委託）：</div>
    <div id="rbSteps" style="max-height:155px;overflow-y:auto;margin-bottom:8px;"></div>

    <label style="font-size:.75rem;color:#cbd5e1;display:flex;align-items:center;gap:6px;margin-bottom:10px;cursor:pointer;">
      <input type="checkbox" id="rbClearPending" checked /> 送出前自動清除原有待成交委託單（避免重複計算部位）
    </label>

    <div style="display:grid;grid-template-columns:1.35fr 1fr;gap:8px;">
      <button class="pill-btn gold" id="btnConfirmRebal" onclick="confirmRebalance()" style="justify-content:center;padding:10px;">✅ 確認送出上述委託</button>
      <button class="pill-btn" onclick="hideRebalModal()" style="justify-content:center;padding:10px;">🤔 再想想 / 調整倉位</button>
    </div>
  </div>
</div>

<script>
const BUILTIN_DATA = __INIT_DATA__;
const UP = '#ff4d5a', DN = '#22c55e', GOLD = '#FFC83D';
const MA_COLS = { 5: '#fbbf24', 10: '#60a5fa', 20: '#c084fc', 60: '#34d399', 240: '#f472b6' };
const BUCKET_META = {
  cash:   { name: '現股多', icon: '💵', dir: 'long' },
  margin: { name: '融資多', icon: '⚡', dir: 'long' },
  short:  { name: '融券空', icon: '❄️', dir: 'short' }
};
const chartMeta = { idx: null, stk: null };

let rawIdxBars = [], rawStkBars = [], rawStkName = '00631L.TW', rawIdxName = '加權指數 (^TWII)', idxIsAmount = true;
let alignedIdx = [], alignedStk = [];
let idxChart = null, stkChart = null, idxCs = null, stkCs = null, idxVs = null, stkVs = null;
let idxMaSer = {}, stkMaSer = {}, priceLines = [], autoTimer = null, ordIdSeq = 1;
let eqChart = null, navTableFilter = 'all';
let fwSelectedBucket = 'margin', currentRebalPlan = null;

const D = {
  tool: null,
  draft: null,
  hover: null,
  items: { idx: [], stk: [] },
  drag: null,
  seq: 1
};

const G = {
  active: false, finished: false, isInfinite: false,
  startIdx: 0, curIdx: 0, endIdx: 0, roundLen: 60,
  initCap: 1000000, cash: 1000000, peakEq: 1000000, mdd: 0, maxLev: 0,
  totalFeeTax: 0, totalCreditCost: 0, mode: 'cash',
  book: { cash: null, margin: null, short: null },
  pendingOrders: [],
  condOrders: [],
  marginCallDays: 0,
  trades: [], markers: [], events: [],
  navHistory: [],
  feeRate: 0.001425 * 0.6, minFee: 20, taxRate: 0.001,
  marginRatio: 0.60, marginRate: 0.065, shortFeeRate: 0.0008, shortMarginRatio: 0.90,
  is2xEtf: true
};

const fmtN = (v) => Math.round(v).toLocaleString('zh-TW');
const fmtP = (v) => Number(v).toLocaleString('en', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const round2 = (v) => Math.round(v * 100) / 100;
const fmtVol = (v, isAmt) => {
  if (!v || v <= 0) return '--';
  if (isAmt) return v >= 1e12 ? `${(v / 1e12).toFixed(2)}兆` : `${Math.round(v / 1e8).toLocaleString('en')}億`;
  return v >= 1e8 ? `${(v / 1e8).toFixed(1)}億` : (v >= 1e4 ? `${Math.round(v / 1e4).toLocaleString('en')}萬` : `${Math.round(v).toLocaleString('en')}`);
};
const calcFee = (amt) => Math.max(G.minFee, amt * G.feeRate);
const calDaysBetween = (d1, d2) => {
  const a = Date.parse(d1 + 'T00:00:00Z'), b = Date.parse(d2 + 'T00:00:00Z');
  return (Number.isFinite(a) && Number.isFinite(b)) ? Math.max(0, Math.round((b - a) / 86400000)) : 0;
};
const getCurBar = () => alignedStk[G.curIdx] || null;
const getCurPrice = () => alignedStk[G.curIdx] ? alignedStk[G.curIdx].close : 0;
const getReservedCash = () => G.pendingOrders.reduce((s, o) => s + (o.reserved || 0), 0);
const getFreeCash = () => Math.max(0, G.cash - getReservedCash());
const hasAnyPos = () => !!(G.book.cash || G.book.margin || G.book.short);

function getMarginTotalInt(m, refDate) {
  if (!m || m.loan <= 0) return 0;
  const d = calDaysBetween(m.lastIntDate, refDate);
  return m.accruedInt + m.loan * G.marginRate * (d / 365.0);
}
function settleMarginAccrual(m, curDate) {
  if (!m) return;
  if (m.loan > 0) {
    const d = calDaysBetween(m.lastIntDate, curDate);
    if (d > 0) m.accruedInt += m.loan * G.marginRate * (d / 365.0);
  }
  m.lastIntDate = curDate;
}

function getChartHandles(key) {
  return key === 'idx'
    ? { chart: idxChart, cs: idxCs, elId: 'idxChartEl', layerId: 'idxDrawLayer', capId: 'idxDrawCapture', hintId: 'idxDrawHint' }
    : { chart: stkChart, cs: stkCs, elId: 'stkChartEl', layerId: 'stkDrawLayer', capId: 'stkDrawCapture', hintId: 'stkDrawHint' };
}

function getPlotDims(key) {
  const { chart, elId } = getChartHandles(key);
  const el = document.getElementById(elId);
  if (!chart || !el) return { w: 400, h: 340 };
  let rW = 62, tH = 26;
  try { const w = chart.priceScale('right').width(); if (w > 20 && w < 140) rW = w; } catch (_) {}
  try { const h = chart.timeScale().height(); if (h > 10 && h < 60) tH = h; } catch (_) {}
  return { w: Math.max(80, el.clientWidth - rW), h: Math.max(80, el.clientHeight - tH) };
}

function safeLogicalToX(chart, logical, plotW) {
  let x = chart.timeScale().logicalToCoordinate(logical);
  if (x !== null && Number.isFinite(x)) return x;
  const vr = chart.timeScale().getVisibleLogicalRange();
  if (!vr || vr.to === vr.from) return null;
  return ((logical - vr.from) / (vr.to - vr.from)) * plotW;
}

function updateDrawToolbarUI() {
  const act = D.tool;
  const setAct = (id, on) => { const el = document.getElementById(id); if (el) el.classList.toggle('active', on); };
  setAct('btnIdxPR', !!(act && act.chartKey === 'idx' && act.mode === 'pr'));
  setAct('btnStkPR', !!(act && act.chartKey === 'stk' && act.mode === 'pr'));
  setAct('btnIdxLine', !!(act && act.chartKey === 'idx' && act.mode === 'line'));
  setAct('btnStkLine', !!(act && act.chartKey === 'stk' && act.mode === 'line'));
  setAct('btnStkLongRR', !!(act && act.chartKey === 'stk' && act.mode === 'long_rr'));
  setAct('btnStkShortRR', !!(act && act.chartKey === 'stk' && act.mode === 'short_rr'));

  document.getElementById('idxDrawCapture').classList.toggle('active', !!(act && act.chartKey === 'idx'));
  document.getElementById('stkDrawCapture').classList.toggle('active', !!(act && act.chartKey === 'stk'));

  document.getElementById('btnIdxClrDraw').style.display = D.items.idx.length ? 'inline-flex' : 'none';
  document.getElementById('btnStkClrDraw').style.display = D.items.stk.length ? 'inline-flex' : 'none';
  const hasRR = D.items.stk.some(x => x.type === 'rr');
  document.getElementById('btnStkApplyRR').style.display = hasRR ? 'inline-flex' : 'none';

  for (const key of ['idx', 'stk']) {
    const hEl = document.getElementById(getChartHandles(key).hintId);
    if (act && act.chartKey === key) {
      hEl.style.display = 'block';
      if (act.mode === 'pr') {
        hEl.textContent = D.draft ? '📏 點擊第二點完成「價格範圍」測量（Esc 取消）' : '📏 請在圖表上點擊起點開始測量價格範圍（Esc 取消）';
      } else if (act.mode === 'line') {
        hEl.textContent = D.draft ? '／ 起點已標記：移動滑鼠預覽，點第二下完成（Esc 取消）' : '／ 點擊第一點設定趨勢線起點（Esc 取消）';
      } else {
        hEl.textContent = act.mode === 'long_rr'
          ? '📈 點擊圖表設定多頭進場位，放下後可直接拖曳停利／停損線（Esc 取消）'
          : '📉 點擊圖表設定空頭進場位，放下後可直接拖曳停利／停損線（Esc 取消）';
      }
    } else {
      hEl.style.display = 'none';
    }
  }
}

function setDrawTool(nextTool) {
  D.tool = nextTool; D.draft = null; D.hover = null;
  updateDrawToolbarUI(); redrawDrawings('idx'); redrawDrawings('stk');
}
function toggleDrawTool(chartKey, mode) {
  if (!G.active && mode !== 'line') return;
  if (D.tool && D.tool.chartKey === chartKey && D.tool.mode === mode) setDrawTool(null);
  else setDrawTool({ chartKey, mode });
}
function clearDrawings(chartKey) {
  D.items[chartKey] = [];
  if (D.draft && D.draft.chartKey === chartKey) D.draft = null;
  if (D.tool && D.tool.chartKey === chartKey) D.tool = null;
  if (D.drag && D.drag.chartKey === chartKey) D.drag = null;
  updateDrawToolbarUI(); redrawDrawings(chartKey);
}
function clearAllDrawings() {
  D.items.idx = []; D.items.stk = []; D.draft = null; D.hover = null; D.tool = null; D.drag = null;
  updateDrawToolbarUI(); redrawDrawings('idx'); redrawDrawings('stk');
}
function deleteDrawingItem(chartKey, id) {
  D.items[chartKey] = D.items[chartKey].filter(x => x.id !== id);
  updateDrawToolbarUI(); redrawDrawings(chartKey);
}

function calcRRMetrics(item) {
  const isLong = item.dir === 'long';
  const reward = isLong ? (item.tp - item.entry) : (item.entry - item.tp);
  const risk = isLong ? (item.entry - item.sl) : (item.sl - item.entry);
  const rr = risk > 0 ? (reward / risk) : 0;
  const beWR = rr > 0 ? (100 / (1 + rr)) : 100;
  const rewardPct = item.entry > 0 ? (reward / item.entry * 100) : 0;
  const riskPct = item.entry > 0 ? (risk / item.entry * 100) : 0;

  let lots = 0, lotLabel = '';
  if (isLong) {
    const held = (G.book.cash ? G.book.cash.qty : 0) + (G.book.margin ? G.book.margin.qty : 0);
    if (held > 0) { lots = held; lotLabel = `持倉${held}張`; }
  } else {
    const held = G.book.short ? G.book.short.qty : 0;
    if (held > 0) { lots = held; lotLabel = `持倉${held}張`; }
  }
  if (lots <= 0) {
    lots = Math.max(1, parseInt(document.getElementById('inQty').value, 10) || 1);
    lotLabel = `試算${lots}張`;
  }
  const winAmt = reward * lots * 1000, lossAmt = risk * lots * 1000;
  const { equity } = computePortfolioTotals();
  return {
    reward, risk, rr, beWR, rewardPct, riskPct, lots, lotLabel, winAmt, lossAmt,
    winEqPct: equity > 0 ? (winAmt / equity * 100) : 0,
    lossEqPct: equity > 0 ? (lossAmt / equity * 100) : 0
  };
}

function makeDefaultRRBox(logical, entryPx, dir) {
  const e = round2(Math.max(0.05, entryPx));
  const stepSL = round2(Math.max(0.05, e * 0.04));
  const stepTP = round2(Math.max(0.10, e * 0.08));
  const l1 = Math.round(logical), l2 = l1 + 14;
  if (dir === 'long') return { id: D.seq++, type: 'rr', dir: 'long', l1, l2, entry: e, tp: round2(e + stepTP), sl: round2(Math.max(0.05, e - stepSL)) };
  return { id: D.seq++, type: 'rr', dir: 'short', l1, l2, entry: e, tp: round2(Math.max(0.05, e - stepTP)), sl: round2(e + stepSL) };
}

function renderPRHtml(chartKey, item, chart, cs, plotW, plotH, isDraft) {
  const x1 = safeLogicalToX(chart, item.l1, plotW), x2 = safeLogicalToX(chart, item.l2, plotW);
  const y1 = cs.priceToCoordinate(item.p1), y2 = cs.priceToCoordinate(item.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return '';

  const left = Math.min(x1, x2), right = Math.max(x1, x2), width = Math.max(18, right - left);
  const top = Math.min(y1, y2), bottom = Math.max(y1, y2), height = Math.max(2, bottom - top);
  const diff = item.p2 - item.p1, pct = item.p1 > 0 ? (diff / item.p1 * 100) : 0;
  const barsCnt = Math.abs(Math.round(item.l2 - item.l1)), isUp = diff >= 0;
  const col = isUp ? UP : DN, fill = isUp ? 'rgba(255,77,90,.20)' : 'rgba(34,197,94,.20)';
  const sg = diff >= 0 ? '+' : '', arrowDir = isUp ? '▲' : '▼';
  const badgeTop = isUp ? (top - 28 > 4 ? -26 : height + 6) : (bottom + 28 < plotH ? height + 6 : -26);

  const handles = isDraft ? '' : `
    <div class="dw-handle-y" style="top:${y1 - top}px;" data-ck="${chartKey}" data-id="${item.id}" data-part="p1" title="拖曳調整起點價格"></div>
    <div class="dw-handle-y" style="top:${y2 - top}px;" data-ck="${chartKey}" data-id="${item.id}" data-part="p2" title="拖曳調整終點價格"></div>
    <div class="dw-handle-x" style="left:0;" data-ck="${chartKey}" data-id="${item.id}" data-part="l1" title="拖曳調整寬度"></div>
    <div class="dw-handle-x" style="left:100%;" data-ck="${chartKey}" data-id="${item.id}" data-part="l2" title="拖曳調整寬度"></div>
    <button class="dw-del" onclick="deleteDrawingItem('${chartKey}',${item.id})" title="刪除此價格範圍">✕</button>`;

  return `<div class="dw-box" style="left:${left}px;top:${top}px;width:${width}px;height:${height}px;background:${fill};border:1px solid ${col};">
    <div style="position:absolute;left:50%;top:0;bottom:0;border-left:1.5px dashed ${col};opacity:.85;"></div>
    <div style="position:absolute;left:50%;transform:translateX(-50%);${isUp ? 'top:-2px' : 'bottom:-2px'};color:${col};font-size:10px;line-height:1;">${arrowDir}</div>
    <div class="dw-pill" style="top:${badgeTop}px;background:${col};color:#fff;">
      ${sg}${fmtP(diff)} (${sg}${pct.toFixed(2)}%)｜${barsCnt} 根K棒
    </div>
    ${handles}
  </div>`;
}

function renderRRHtml(chartKey, item, chart, cs, plotW, plotH, isPreview) {
  const x1 = safeLogicalToX(chart, item.l1, plotW), x2 = safeLogicalToX(chart, item.l2, plotW);
  const yE = cs.priceToCoordinate(item.entry), yTP = cs.priceToCoordinate(item.tp), ySL = cs.priceToCoordinate(item.sl);
  if (x1 === null || x2 === null || yE === null || yTP === null || ySL === null) return '';

  const left = Math.min(x1, x2), width = Math.max(120, Math.abs(x2 - x1));
  const topAll = Math.min(yTP, ySL, yE), botAll = Math.max(yTP, ySL, yE), totalH = Math.max(10, botAll - topAll);
  const profTop = Math.min(yTP, yE) - topAll, profH = Math.max(2, Math.abs(yTP - yE));
  const lossTop = Math.min(ySL, yE) - topAll, lossH = Math.max(2, Math.abs(ySL - yE));
  const entryY = yE - topAll, tpY = yTP - topAll, slY = ySL - topAll;

  const m = calcRRMetrics(item), dirLbl = item.dir === 'long' ? '多頭' : '空頭';
  const rrTxt = `1 : ${m.rr.toFixed(2)}`, rrCol = m.rr >= 2 ? '#FFC83D' : (m.rr >= 1 ? '#e2e8f0' : '#ff6b7a');

  const handles = isPreview ? '' : `
    <div class="dw-handle-y" style="top:${tpY}px;" data-ck="${chartKey}" data-id="${item.id}" data-part="tp" title="拖曳調整停利目標價"></div>
    <div class="dw-handle-y" style="top:${entryY}px;" data-ck="${chartKey}" data-id="${item.id}" data-part="entry" title="拖曳調整進場價"></div>
    <div class="dw-handle-y" style="top:${slY}px;" data-ck="${chartKey}" data-id="${item.id}" data-part="sl" title="拖曳調整停損價"></div>
    <div class="dw-handle-x" style="left:0;" data-ck="${chartKey}" data-id="${item.id}" data-part="l1" title="拖曳調整左邊界"></div>
    <div class="dw-handle-x" style="left:100%;" data-ck="${chartKey}" data-id="${item.id}" data-part="l2" title="拖曳調整右邊界"></div>
    <button class="dw-del" onclick="deleteDrawingItem('${chartKey}',${item.id})" title="刪除此風報比尺">✕</button>`;

  return `<div class="dw-box" style="left:${left}px;top:${topAll}px;width:${width}px;height:${totalH}px;${isPreview ? 'opacity:.65;' : ''}">
    <div style="position:absolute;left:0;right:0;top:${profTop}px;height:${profH}px;background:rgba(255,77,90,.20);border:1px solid rgba(255,77,90,.85);">
      <div class="dw-zone-lbl" style="top:50%;transform:translateY(-50%);color:#ffd1d6;">
        🎯 停利 ${fmtP(item.tp)} (+${m.rewardPct.toFixed(2)}%)｜+${fmtN(m.winAmt)} (${m.winEqPct>=0?'+':''}${m.winEqPct.toFixed(1)}%權益)
      </div>
    </div>
    <div style="position:absolute;left:0;right:0;top:${lossTop}px;height:${lossH}px;background:rgba(34,197,94,.20);border:1px solid rgba(34,197,94,.85);">
      <div class="dw-zone-lbl" style="top:50%;transform:translateY(-50%);color:#bbf7d0;">
        🛑 停損 ${fmtP(item.sl)} (-${m.riskPct.toFixed(2)}%)｜-${fmtN(m.lossAmt)} (-${m.lossEqPct.toFixed(1)}%權益)
      </div>
    </div>
    <div style="position:absolute;left:0;right:0;top:${entryY}px;border-top:2px solid ${GOLD};"></div>
    <div class="dw-pill dw-pill-rr" style="top:${entryY - 12}px;color:${rrCol};" ${isPreview ? '' : `data-ck="${chartKey}" data-id="${item.id}" data-part="entry"`} title="拖曳可調整進場價">
      ${dirLbl} 進 ${fmtP(item.entry)} ｜ <b>風報比 ${rrTxt}</b>（損平勝率 ${m.beWR.toFixed(0)}%・${m.lotLabel}）
    </div>
    ${handles}
  </div>`;
}

function renderTrendLineHtml(chartKey, item, chart, cs, plotW, plotH, isDraft) {
  const x1 = safeLogicalToX(chart, item.l1, plotW), x2 = safeLogicalToX(chart, item.l2, plotW);
  const y1 = cs.priceToCoordinate(item.p1), y2 = cs.priceToCoordinate(item.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return '';
  const dx=x2-x1, dy=y2-y1, len=Math.sqrt(dx*dx+dy*dy), angle=Math.atan2(dy,dx)*180/Math.PI;
  const color = item.p2 >= item.p1 ? UP : DN;
  const id = isDraft ? 'draft' : item.id;
  const line = `<div class="dw-line-hit ${isDraft?'draft':''}" style="left:${x1}px;top:${y1}px;width:${Math.max(8,len)}px;transform:rotate(${angle}deg);--line-color:${isDraft?'#FFC83D':color};${isDraft?'pointer-events:none;':''}" ${isDraft?'':'data-ck="'+chartKey+'" data-id="'+id+'" data-part="move"'} title="拖曳整條趨勢線移動"></div>`;
  const p1Handle = `<div class="dw-line-handle ${isDraft?'draft':''}" style="left:${x1}px;top:${y1}px" ${isDraft?'':'data-ck="'+chartKey+'" data-id="'+id+'" data-part="p1"'} title="拖曳調整起點"></div>`;
  const p2Handle = isDraft ? `<div class="dw-line-handle" style="left:${x2}px;top:${y2}px;opacity:.6;pointer-events:none"></div>` : `<div class="dw-line-handle" style="left:${x2}px;top:${y2}px" data-ck="${chartKey}" data-id="${id}" data-part="p2" title="拖曳調整終點"></div>`;
  const del = isDraft ? '' : `<button class="dw-del" style="left:${x2+8}px;top:${y2-8}px" onclick="deleteDrawingItem('${chartKey}',${item.id})" title="刪除趨勢線">✕</button>`;
  const label = isDraft ? '<span style="position:absolute;left:'+(x1+8)+'px;top:'+(y1-22)+'px;color:#FFC83D;font-size:10px;font-weight:800;text-shadow:0 1px 3px #000;pointer-events:none">起點</span>' : '';
  return `${line}${p1Handle}${p2Handle}${del}${label}`;
}

function redrawDrawings(chartKey) {
  const { chart, cs, layerId } = getChartHandles(chartKey);
  const layer = document.getElementById(layerId);
  if (!chart || !cs || !layer) return;

  const { w, h } = getPlotDims(chartKey);
  layer.style.width = `${w}px`; layer.style.height = `${h}px`;

  let html = '';
  for (const item of D.items[chartKey]) {
    if (item.type === 'pr') html += renderPRHtml(chartKey, item, chart, cs, w, h, false);
    else if (item.type === 'rr') html += renderRRHtml(chartKey, item, chart, cs, w, h, false);
    else if (item.type === 'line') html += renderTrendLineHtml(chartKey, item, chart, cs, w, h, false);
  }
  if (D.draft && D.draft.chartKey === chartKey) {
    if (D.draft.type === 'line') html += renderTrendLineHtml(chartKey, D.draft, chart, cs, w, h, true);
    else html += renderPRHtml(chartKey, D.draft, chart, cs, w, h, true);
  }
  if (D.tool && D.tool.chartKey === chartKey && D.tool.mode !== 'pr' && D.hover && D.hover.chartKey === chartKey) {
    html += renderRRHtml(chartKey, makeDefaultRRBox(D.hover.logical, D.hover.price, D.tool.mode === 'long_rr' ? 'long' : 'short'), chart, cs, w, h, true);
  }
  layer.innerHTML = html;
}

function applyRRToOrders() {
  if (!G.active || G.finished) return;
  const rrItems = D.items.stk.filter(x => x.type === 'rr');
  if (!rrItems.length) return;
  const rr = rrItems[rrItems.length - 1], m = calcRRMetrics(rr);
  const matchBuckets = rr.dir === 'long' ? ['margin', 'cash'].filter(k => !!G.book[k]) : (G.book.short ? ['short'] : []);

  if (matchBuckets.length) {
    for (const bk of matchBuckets) {
      const pos = G.book[bk];
      G.condOrders = G.condOrders.filter(co => !(co.bucket === bk && (co.type === 'tp' || co.type === 'sl')));
      G.condOrders.push({ id: ordIdSeq++, bucket: bk, type: 'tp', triggerPrice: rr.tp, trailPct: 0, qty: pos.qty });
      G.condOrders.push({ id: ordIdSeq++, bucket: bk, type: 'sl', triggerPrice: rr.sl, trailPct: 0, qty: pos.qty });
    }
    const bNames = matchBuckets.map(k => `${BUCKET_META[k].name} ${G.book[k].qty}張`).join('＋');
    const msg = `⚡ <b>套用風報比尺 (1:${m.rr.toFixed(2)}) 條件單</b>：${bNames}｜停利 ${fmtP(rr.tp)} / 停損 ${fmtP(rr.sl)}`;
    recordNavOp(msg, 'cond');
    syncTodayCondSnapshot();
    logEvent(msg);
    renderBothCharts(0, false);
    refreshHUD();
  } else {
    setTradeMode(rr.dir === 'short' ? 'short' : (G.mode === 'margin' ? 'margin' : 'cash'));
    document.getElementById('inOrdType').value = 'limit';
    onOrderTypeChange();
    document.getElementById('inOrdPx').value = rr.entry.toFixed(2);
    updateEstCost();
    logEvent(`📥 <b>帶入風報比尺 (1:${m.rr.toFixed(2)})</b>：已將進場限價設為 <b>${fmtP(rr.entry)}</b>（目標 ${fmtP(rr.tp)}／停損 ${fmtP(rr.sl)}），確認張數後按委託即可！`);
  }
}

function initDrawingInteractions() {
  for (const key of ['idx', 'stk']) {
    const { chart, cs, elId, layerId, capId } = getChartHandles(key);
    const capEl = document.getElementById(capId), layerEl = document.getElementById(layerId), chartEl = document.getElementById(elId);

    const getCoords = (e) => {
      const rect = capEl.getBoundingClientRect();
      const logical = chart.timeScale().coordinateToLogical(e.clientX - rect.left);
      const price = cs.coordinateToPrice(e.clientY - rect.top);
      if (logical === null || price === null || !Number.isFinite(price)) return null;
      return { logical, price: round2(price) };
    };

    capEl.addEventListener('mousemove', (e) => {
      if (!D.tool || D.tool.chartKey !== key) return;
      const pt = getCoords(e); if (!pt) return;
      if ((D.tool.mode === 'pr' || D.tool.mode === 'line') && D.draft) {
        D.draft.l2 = pt.logical; D.draft.p2 = pt.price;
        redrawDrawings(key);
      } else if (D.tool.mode !== 'pr' && D.tool.mode !== 'line') {
        D.hover = { chartKey: key, logical: pt.logical, price: pt.price };
        redrawDrawings(key);
      }
    });
    capEl.addEventListener('mouseleave', () => { if (D.hover && D.hover.chartKey === key) { D.hover = null; redrawDrawings(key); } });
    capEl.addEventListener('click', (e) => {
      if (!D.tool || D.tool.chartKey !== key) return;
      const pt = getCoords(e); if (!pt) return;
      if (D.tool.mode === 'pr' || D.tool.mode === 'line') {
        const drawType = D.tool.mode;
        if (!D.draft) { D.draft = { chartKey: key, type: drawType, l1: pt.logical, p1: pt.price, l2: pt.logical, p2: pt.price }; updateDrawToolbarUI(); redrawDrawings(key); }
        else {
          D.draft.l2 = pt.logical; D.draft.p2 = pt.price;
          const distance = Math.abs(D.draft.l2 - D.draft.l1) + Math.abs(D.draft.p2 - D.draft.p1);
          if (drawType === 'line' && distance < 0.02) {
            redrawDrawings(key);
            return;
          }
          D.items[key].push({ id: D.seq++, type: drawType, l1: D.draft.l1, p1: D.draft.p1, l2: D.draft.l2, p2: D.draft.p2 });
          setDrawTool(null);
        }
      } else {
        D.items[key].push(makeDefaultRRBox(pt.logical, pt.price, D.tool.mode === 'long_rr' ? 'long' : 'short'));
        setDrawTool(null);
      }
    });

    layerEl.addEventListener('mousedown', (e) => {
      const target = e.target.closest('[data-part]');
      if (!target) return;
      e.preventDefault(); e.stopPropagation();
      const chartKey = target.dataset.ck, itemId = Number(target.dataset.id), part = target.dataset.part;
      const { chart, cs, elId } = getChartHandles(chartKey);
      const rect = document.getElementById(elId).getBoundingClientRect();
      const sx = chart.timeScale().coordinateToLogical(e.clientX - rect.left);
      const sy = cs.coordinateToPrice(e.clientY - rect.top);
      const item = D.items[chartKey].find(x => x.id === itemId);
      D.drag = { chartKey, itemId, part, startLogical: sx, startPrice: sy, original: item ? { ...item } : null };
    });

    chart.timeScale().subscribeVisibleLogicalRangeChange(() => redrawDrawings(key));
    chartEl.addEventListener('wheel', () => requestAnimationFrame(() => redrawDrawings(key)), { passive: true });
    chartEl.addEventListener('mousemove', (e) => { if (e.buttons > 0) requestAnimationFrame(() => redrawDrawings(key)); });
    chartEl.addEventListener('mouseup', () => requestAnimationFrame(() => redrawDrawings(key)));
  }

  window.addEventListener('mousemove', (e) => {
    if (!D.drag) return;
    const { chartKey, itemId, part } = D.drag;
    const { chart, cs, elId } = getChartHandles(chartKey);
    const item = D.items[chartKey].find(x => x.id === itemId);
    if (!item || !chart || !cs) return;
    const rect = document.getElementById(elId).getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    if (item.type === 'line') {
      const logical = chart.timeScale().coordinateToLogical(x);
      const price = cs.coordinateToPrice(y);
      if (logical === null || price === null || !Number.isFinite(logical) || !Number.isFinite(price) || price <= 0) return;
      const px = round2(price);
      if (part === 'p1') { item.l1 = logical; item.p1 = px; }
      else if (part === 'p2') { item.l2 = logical; item.p2 = px; }
      else if (part === 'move' && D.drag.original) {
        const dl = logical - D.drag.startLogical, dp = price - D.drag.startPrice, o = D.drag.original;
        item.l1 = o.l1 + dl; item.l2 = o.l2 + dl;
        item.p1 = round2(Math.max(0.01, o.p1 + dp)); item.p2 = round2(Math.max(0.01, o.p2 + dp));
      }
      redrawDrawings(chartKey);
      return;
    }
    if (part === 'l1' || part === 'l2') {
      const l = chart.timeScale().coordinateToLogical(x);
      if (l !== null && Number.isFinite(l)) item[part] = Math.round(l);
    } else {
      const p = cs.coordinateToPrice(y);
      if (p === null || !Number.isFinite(p) || p <= 0) return;
      const px = round2(p);
      if (item.type === 'pr') item[part] = px;
      else if (item.type === 'rr') {
        const isLong = item.dir === 'long';
        if (part === 'tp') item.tp = isLong ? Math.max(round2(item.entry + 0.05), px) : Math.min(round2(item.entry - 0.05), px);
        else if (part === 'sl') item.sl = isLong ? Math.min(round2(item.entry - 0.05), px) : Math.max(round2(item.entry + 0.05), px);
        else if (part === 'entry') item.entry = isLong
          ? Math.max(round2(item.sl + 0.05), Math.min(round2(item.tp - 0.05), px))
          : Math.max(round2(item.tp + 0.05), Math.min(round2(item.sl - 0.05), px));
      }
    }
    redrawDrawings(chartKey);
  });
  window.addEventListener('mouseup', () => { D.drag = null; });
}

function ensureTodayNavSnapshot() {
  const bar = getCurBar();
  if (!bar) return null;
  let snap = G.navHistory.length && G.navHistory[G.navHistory.length - 1].idx === G.curIdx
    ? G.navHistory[G.navHistory.length - 1]
    : null;
  const prevEq = G.navHistory.length
    ? (snap ? (G.navHistory.length >= 2 ? G.navHistory[G.navHistory.length - 2].equity : G.initCap) : G.navHistory[G.navHistory.length - 1].equity)
    : G.initCap;
  const { equity, netLev } = computePortfolioTotals();
  if (equity > G.peakEq) G.peakEq = equity;
  const dd = G.peakEq > 0 ? (equity / G.peakEq - 1) * 100 : 0;
  const startClose = alignedStk[G.startIdx] ? alignedStk[G.startIdx].close : bar.close;
  const bhEquity = startClose > 0 ? G.initCap * (bar.close / startClose) : G.initCap;
  const dailyRet = prevEq > 0 ? (equity / prevEq - 1) * 100 : 0;
  const cumRet = G.initCap > 0 ? (equity / G.initCap - 1) * 100 : 0;

  if (!snap) {
    snap = {
      idx: G.curIdx, dayNum: G.curIdx - G.startIdx, dayTag: `D+${G.curIdx - G.startIdx}`,
      date: bar.time, close: bar.close, equity, bhEquity, dailyRet, cumRet, dd, netLev,
      ops: [], opCats: [], endConds: []
    };
    G.navHistory.push(snap);
  } else {
    snap.close = bar.close; snap.equity = equity; snap.bhEquity = bhEquity;
    snap.dailyRet = dailyRet; snap.cumRet = cumRet; snap.dd = dd; snap.netLev = netLev;
  }
  return snap;
}

function syncTodayCondSnapshot() {
  const snap = ensureTodayNavSnapshot();
  if (!snap) return;
  snap.endConds = G.condOrders.map(co => {
    const nm = co.type === 'tp' ? '🎉停利' : (co.type === 'trail' ? `📐移停(${co.trailPct}%)` : '🛑停損');
    return `${BUCKET_META[co.bucket].name} ${nm} ${co.qty}張@${fmtP(co.triggerPrice)}`;
  });
}

function recordNavOp(htmlText, cat) {
  const snap = ensureTodayNavSnapshot();
  if (!snap) return;
  snap.ops.push({ html: htmlText, cat: cat || 'order' });
  if (cat && !snap.opCats.includes(cat)) snap.opCats.push(cat);
}

function logEvent(msg, includeDate = true) {
  const bar = getCurBar();
  G.events.unshift({
    dayTag: `D+${G.curIdx - G.startIdx}`,
    dateStr: bar ? bar.time : '',
    html: msg,
    hasDate: includeDate && G.active && !!bar
  });
  renderEventFeed();
}

function renderEventFeed() {
  const el = document.getElementById('eventFeed');
  if (!G.events.length) {
    el.innerHTML = '<div>準備就緒：請點擊「隨機新開一局」或按空白鍵開始推演。</div>';
    return;
  }
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  el.innerHTML = G.events.map(ev => {
    const tag = ev.hasDate
      ? `<span style="color:var(--gold);font-weight:800;margin-right:6px;">[${blind ? ev.dayTag : ev.dateStr}]</span>`
      : '';
    return `<div>• ${tag}${ev.html}</div>`;
  }).join('');
}

function onToggleBlind() {
  renderBothCharts(0, false); refreshHUD(); renderTradeLog(); renderEventFeed();
}

const normK = (k) => String(k || '').replace(/\s+/g, '').replace(/[()（）]/g, '').toLowerCase();
function findCol(sample, cands) {
  const keys = Object.keys(sample || {});
  for (const c of cands) { const t = normK(c), h = keys.find(k => normK(k) === t); if (h) return h; }
  for (const c of cands) { const t = normK(c), h = keys.find(k => normK(k).includes(t)); if (h) return h; }
  return null;
}
function parseSafeDate(v) {
  if (v == null || v === '') return '';
  if (v instanceof Date && !isNaN(v)) return `${v.getFullYear()}-${String(v.getMonth()+1).padStart(2,'0')}-${String(v.getDate()).padStart(2,'0')}`;
  if (typeof v === 'number') {
    if (v >= 19000101 && v <= 21001231) { const s = String(Math.round(v)); return `${s.slice(0,4)}-${s.slice(4,6)}-${s.slice(6,8)}`; }
    if (v > 20000 && v < 80000 && XLSX.SSF) { const dc = XLSX.SSF.parse_date_code(v); if (dc && dc.y) return `${dc.y}-${String(dc.m).padStart(2,'0')}-${String(dc.d).padStart(2,'0')}`; }
  }
  const s = String(v).trim().replace(/\//g, '-').replace(/\./g, '-');
  if (/^\d{8}$/.test(s)) return `${s.slice(0,4)}-${s.slice(4,6)}-${s.slice(6,8)}`;
  const m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
  return m ? `${m[1]}-${m[2].padStart(2,'0')}-${m[3].padStart(2,'0')}` : '';
}
const toNum = (v) => (v == null || v === '') ? NaN : (typeof v === 'number' ? v : parseFloat(String(v).replace(/,/g, '').trim()));

async function parseFileToBars(file) {
  const buf = await file.arrayBuffer();
  let wb;
  if (/\.(csv|txt)$/i.test(file.name)) {
    let txt; try { txt = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (_) { txt = new TextDecoder('big5').decode(buf); }
    wb = XLSX.read(txt, { type: 'string', cellDates: true });
  } else { wb = XLSX.read(buf, { type: 'array', cellDates: true }); }
  const rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { defval: null, raw: true });
  const sample = rows.find(r => r && Object.keys(r).length > 0);
  if (!sample) throw new Error('檔案無資料');
  const cD = findCol(sample, ['時間','年月日','交易日期','日期','date']);
  const cO = findCol(sample, ['開盤價元','開盤價','開盤','open']);
  const cH = findCol(sample, ['最高價元','最高價','最高','high']);
  const cL = findCol(sample, ['最低價元','最低價','最低','low']);
  const cC = findCol(sample, ['收盤價元','收盤價','收盤','close']);
  const cV = findCol(sample, ['成交金額','成交值','成交量張','成交量','成交股數','量','volume','vol','turnover','amount']);
  if (!cD || !cC) throw new Error('找不到日期或收盤價欄位');
  const map = new Map();
  for (const r of rows) {
    const dt = parseSafeDate(r[cD]), c = toNum(r[cC]);
    if (!dt || !Number.isFinite(c) || c <= 0) continue;
    const o = Number.isFinite(toNum(r[cO])) ? toNum(r[cO]) : c;
    const h = Number.isFinite(toNum(r[cH])) ? toNum(r[cH]) : Math.max(o, c);
    const l = Number.isFinite(toNum(r[cL])) ? toNum(r[cL]) : Math.min(o, c);
    const v = Number.isFinite(toNum(r[cV])) ? Math.max(0, toNum(r[cV])) : 0;
    map.set(dt, { time: dt, open: o, high: h, low: l, close: c, volume: v });
  }
  return { name: file.name.replace(/\.[^.]+$/, ''), bars: Array.from(map.values()).sort((a,b) => a.time.localeCompare(b.time)) };
}

function alignDatasets() {
  const idxMap = new Map(rawIdxBars.map(b => [b.time, b]));
  alignedIdx = []; alignedStk = [];
  for (const sb of rawStkBars) { const ib = idxMap.get(sb.time); if (ib) { alignedIdx.push(ib); alignedStk.push(sb); } }
  const isEtf = /^00\d+|ETF|正2|反1/i.test(rawStkName);
  G.is2xEtf = /00631L|00675L|00663L|00685L|正2/i.test(rawStkName);
  G.taxRate = isEtf ? 0.001 : 0.003;
  document.getElementById('hudTaxRule').textContent = `手續費6折(低消20)｜${isEtf ? 'ETF 稅 0.1%' : '個股稅 0.3%'}`;
}

function loadBuiltInData() {
  rawIdxBars = BUILTIN_DATA.idx || []; rawStkBars = BUILTIN_DATA.stk || [];
  rawIdxName = BUILTIN_DATA.idxName || '加權指數 (^TWII)'; rawStkName = BUILTIN_DATA.stkName || '00631L.TW';
  idxIsAmount = !!BUILTIN_DATA.idxIsAmount;
  alignDatasets();
  document.getElementById('lblIdxFile').className = 'file-lbl ok';
  document.getElementById('lblStkFile').className = 'file-lbl ok';
  startNewRound();
}

function makeSingleChart(containerId) {
  const el = document.getElementById(containerId);
  const ch = LightweightCharts.createChart(el, {
    width: el.clientWidth, height: 370,
    layout: { background: { color: '#000000' }, textColor: '#9a9aa6', fontSize: 11 },
    grid: { vertLines: { color: 'rgba(255,255,255,.04)' }, horzLines: { color: 'rgba(255,255,255,.04)' } },
    crosshair: { mode: 0 }, rightPriceScale: { borderColor: '#241c33' }, timeScale: { borderColor: '#241c33', rightOffset: 4 }
  });
  const cs = ch.addCandlestickSeries({ upColor: UP, downColor: DN, borderUpColor: UP, borderDownColor: DN, wickUpColor: UP, wickDownColor: DN });
  cs.priceScale().applyOptions({ scaleMargins: { top: 0.14, bottom: 0.24 } });
  const vs = ch.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: 'vol', lastValueVisible: false, priceLineVisible: false });
  ch.priceScale('vol').applyOptions({ scaleMargins: { top: 0.80, bottom: 0 }, visible: false, autoScale: true });
  const maSer = {};
  for (const p in MA_COLS) maSer[p] = ch.addLineSeries({ color: MA_COLS[p], lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  return { ch, cs, vs, maSer };
}

function resetChartViewport(chart, cs, containerId, n, key) {
  const el = document.getElementById(containerId);
  if (el && el.clientWidth > 0) chart.applyOptions({ width: el.clientWidth });
  chart.priceScale('right').applyOptions({ autoScale: true });
  cs.priceScale().applyOptions({ autoScale: true, scaleMargins: { top: 0.14, bottom: 0.24 } });
  chart.priceScale('vol').applyOptions({ autoScale: true, scaleMargins: { top: 0.80, bottom: 0 }, visible: false });
  chart.timeScale().resetTimeScale();
  chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - 55), to: n + 3 });
  if (key) requestAnimationFrame(() => redrawDrawings(key));
}

function updateLegend(meta, timeKey) {
  if (!meta || !meta.bars.length) return;
  const i = (timeKey && meta.idxMap.has(timeKey)) ? meta.idxMap.get(timeKey) : (meta.bars.length - 1);
  const b = meta.bars[i], prev = i > 0 ? meta.bars[i - 1] : b;
  const chg = b.close - prev.close, pct = prev.close ? (chg / prev.close * 100) : 0, c = chg >= 0 ? UP : DN;
  const dLabel = meta.blind ? (meta.timeToRel.get(b.time) || '') : b.time;
  const vStr = meta.isAmt ? `金額 ${fmtVol(b.volume, true)}` : `量 ${fmtVol(b.volume, false)}`;
  const maHtml = [5, 10, 20, 60, 240].map(p => {
    const v = meta.maMaps[p].get(b.time);
    return `<span style="color:${MA_COLS[p]};font-weight:700;margin-right:8px;">MA${p} ${v != null ? fmtP(v) : '--'}</span>`;
  }).join('');
  document.getElementById(meta.legendId).innerHTML =
    `<b style="color:#fff">${dLabel}</b> 開 ${fmtP(b.open)} 高 ${fmtP(b.high)} 低 ${fmtP(b.low)} 收 <b style="color:${c}">${fmtP(b.close)}</b> <span style="color:${c}">(${chg>=0?'+':''}${pct.toFixed(2)}%)</span> ${vStr}<br>${maHtml}`;
}

function initCharts() {
  const a = makeSingleChart('idxChartEl'), b = makeSingleChart('stkChartEl');
  idxChart = a.ch; idxCs = a.cs; idxVs = a.vs; idxMaSer = a.maSer;
  stkChart = b.ch; stkCs = b.cs; stkVs = b.vs; stkMaSer = b.maSer;
  idxChart.subscribeCrosshairMove(p => updateLegend(chartMeta.idx, typeof p.time === 'string' ? p.time : null));
  stkChart.subscribeCrosshairMove(p => updateLegend(chartMeta.stk, typeof p.time === 'string' ? p.time : null));
  initDrawingInteractions();
  window.addEventListener('resize', () => {
    idxChart.applyOptions({ width: document.getElementById('idxChartEl').clientWidth });
    stkChart.applyOptions({ width: document.getElementById('stkChartEl').clientWidth });
    redrawDrawings('idx'); redrawDrawings('stk');
    if (eqChart) {
      const ec = document.getElementById('eqChartEl');
      if (ec && ec.clientWidth > 0) eqChart.applyOptions({ width: ec.clientWidth });
    }
  });
}

function calcMA(arr, period) {
  const out = []; let sum = 0;
  for (let i = 0; i < arr.length; i++) {
    sum += arr[i].close; if (i >= period) sum -= arr[i - period].close;
    if (i + 1 >= period) out.push({ time: arr[i].time, value: Number((sum / period).toFixed(2)) });
  }
  return out;
}

function renderOneChart(bars, cs, vs, maSer, chart, containerId, legendId, quoteId, isStock, shiftDelta, resetView) {
  const key = isStock ? 'stk' : 'idx';
  const oldRange = resetView ? null : chart.timeScale().getVisibleLogicalRange();
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  const timeToRel = new Map(), idxMap = new Map();
  bars.forEach((b, i) => {
    const rel = i - G.startIdx;
    timeToRel.set(b.time, rel >= 0 ? `D+${rel}` : `D${rel}`);
    idxMap.set(b.time, i);
  });
  chart.applyOptions({
    localization: { timeFormatter: (t) => blind ? (timeToRel.get(t) || '') : String(t) },
    timeScale: { tickMarkFormatter: (t) => blind ? (timeToRel.get(t) || '') : String(t) }
  });
  cs.setData(bars.map(b => ({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close })));
  vs.setData(bars.map((b, i) => ({
    time: b.time,
    value: Number.isFinite(b.volume) && b.volume > 0 ? b.volume : 0,
    color: b.close >= (i ? bars[i-1].close : b.open) ? 'rgba(255,77,90,.55)' : 'rgba(34,197,94,.55)'
  })));

  const maMaps = {};
  for (const p of [5, 10, 20, 60, 240]) {
    const arr = calcMA(bars, p); maSer[p].setData(arr);
    maMaps[p] = new Map(arr.map(x => [x.time, x.value]));
  }

  if (isStock) {
    cs.setMarkers(G.markers);
    priceLines.forEach(pl => { try { cs.removePriceLine(pl); } catch (_) {} }); priceLines = [];
    if (G.book.cash) priceLines.push(cs.createPriceLine({ price: G.book.cash.avgPrice, color: GOLD, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `現股均 ${G.book.cash.avgPrice.toFixed(2)}` }));
    if (G.book.margin) priceLines.push(cs.createPriceLine({ price: G.book.margin.avgPrice, color: '#fb923c', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `融資均 ${G.book.margin.avgPrice.toFixed(2)}` }));
    if (G.book.short) priceLines.push(cs.createPriceLine({ price: G.book.short.avgPrice, color: '#38bdf8', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `融券均 ${G.book.short.avgPrice.toFixed(2)}` }));
    for (const po of G.pendingOrders) {
      if (po.orderType === 'mkt_open' || !po.price) continue;
      const bm = BUCKET_META[po.bucket];
      const act = po.action === 'open' ? (bm.dir === 'long' ? '委買' : '委空') : '委平';
      const tp = po.orderType === 'stop' ? '觸價' : '限價';
      priceLines.push(cs.createPriceLine({
        price: po.price, color: po.action === 'open' ? '#60a5fa' : '#c084fc', lineWidth: 1, lineStyle: 3, axisLabelVisible: true,
        title: `${act}${tp} ${po.qty}張 @${po.price.toFixed(2)}`
      }));
    }
    for (const co of G.condOrders) {
      const col = co.type === 'tp' ? '#22c55e' : (co.type === 'trail' ? '#f59e0b' : '#ff4d5a');
      const lbl = co.type === 'tp' ? `停利` : (co.type === 'trail' ? `移停` : `停損`);
      priceLines.push(cs.createPriceLine({
        price: co.triggerPrice, color: col, lineWidth: 1, lineStyle: 1, axisLabelVisible: true,
        title: `${BUCKET_META[co.bucket].name}${lbl} ${co.qty}張 @${co.triggerPrice.toFixed(2)}`
      }));
    }
  }

  const n = bars.length;
  if (resetView || !oldRange) {
    const snap = () => resetChartViewport(chart, cs, containerId, n, key);
    snap();
    requestAnimationFrame(snap);
    setTimeout(() => { if (G.active && G.curIdx + 1 === n) snap(); }, 120);
  } else {
    chart.timeScale().setVisibleLogicalRange({ from: oldRange.from + shiftDelta, to: oldRange.to + shiftDelta });
    requestAnimationFrame(() => redrawDrawings(key));
  }

  const last = bars[n - 1], prev = n > 1 ? bars[n - 2] : last, chg = last.close - prev.close, pct = prev.close ? (chg / prev.close * 100) : 0, c = chg >= 0 ? UP : DN;
  if (isStock) {
    const { unPnl, totalOwnCap } = computePortfolioTotals();
    if (hasAnyPos()) {
      const unPct = totalOwnCap > 0 ? (unPnl / totalOwnCap * 100) : 0;
      document.getElementById(quoteId).innerHTML = `<span style="color:${unPct>=0?UP:DN}">未實現損益 ${unPct>=0?'+':''}${unPct.toFixed(2)}%</span>`;
    } else {
      document.getElementById(quoteId).innerHTML = `<span style="color:var(--muted)">空手 (0.00%)</span>`;
    }
  } else {
    document.getElementById(quoteId).innerHTML = `<span style="color:${c}">${fmtP(last.close)} (${chg>=0?'+':''}${pct.toFixed(2)}%)</span>`;
  }

  const meta = { bars, idxMap, timeToRel, maMaps, legendId, blind, isAmt: !isStock && idxIsAmount };
  chartMeta[key] = meta;
  updateLegend(meta, null);
}

function renderBothCharts(shiftDelta = 0, resetView = false) {
  if (!alignedStk.length || !G.active) return;
  const subIdx = alignedIdx.slice(0, G.curIdx + 1), subStk = alignedStk.slice(0, G.curIdx + 1);
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  document.getElementById('idxTitle').textContent = `📈 ${rawIdxName}`;
  document.getElementById('stkTitle').textContent = blind ? '🎯 神秘練習標的（結算揭曉）' : `🎯 ${rawStkName}`;
  renderOneChart(subIdx, idxCs, idxVs, idxMaSer, idxChart, 'idxChartEl', 'idxLegend', 'idxQuote', false, shiftDelta, resetView);
  renderOneChart(subStk, stkCs, stkVs, stkMaSer, stkChart, 'stkChartEl', 'stkLegend', 'stkQuote', true, shiftDelta, resetView);
}

function stopAuto() { if (autoTimer) { clearInterval(autoTimer); autoTimer = null; document.getElementById('btnAuto').textContent = '⏯ 自動'; } }

function startNewRound() {
  stopAuto(); hideCloseModal(); hideRebalModal(); setDrawTool(null);
  D.items.idx = []; D.items.stk = []; updateDrawToolbarUI();
  if (eqChart) { try { eqChart.remove(); } catch (_) {} eqChart = null; }
  if (alignedStk.length < 130) return alert('對齊後資料不足 130 根，請上傳較長區間的檔案或使用內建資料。');
  G.initCap = Math.max(100000, (parseFloat(document.getElementById('inInitCap').value) || 100) * 10000);

  const rawDays = document.getElementById('inRoundDays').value;
  G.isInfinite = (rawDays === '0');
  G.roundLen = G.isInfinite ? 0 : (parseInt(rawDays, 10) || 60);

  const minStart = Math.min(260, Math.floor(alignedStk.length * 0.4));
  const minRemain = G.isInfinite ? Math.min(60, Math.floor(alignedStk.length * 0.25)) : G.roundLen;
  const maxStart = alignedStk.length - minRemain - 2;
  if (maxStart <= minStart) return alert('資料長度不足以切出此回合天數。');

  G.startIdx = minStart + Math.floor(Math.random() * (maxStart - minStart));
  G.curIdx = G.startIdx;
  G.endIdx = G.isInfinite ? (alignedStk.length - 1) : (G.startIdx + G.roundLen);
  G.active = true; G.finished = false;
  G.cash = G.initCap; G.peakEq = G.initCap; G.mdd = 0; G.maxLev = 0;
  G.totalFeeTax = 0; G.totalCreditCost = 0;
  G.book = { cash: null, margin: null, short: null };
  G.pendingOrders = []; G.condOrders = []; G.marginCallDays = 0;
  G.trades = []; G.markers = []; G.events = []; G.navHistory = [];

  ensureTodayNavSnapshot();

  document.getElementById('resultBanner').style.display = 'none';
  document.getElementById('resultBanner').innerHTML = '';
  document.getElementById('inOrdType').value = 'mkt_open';
  onOrderTypeChange();
  const roundTxt = G.isInfinite ? '無限模式（手動點擊結算）' : `預計推演 ${G.roundLen} 個交易日`;
  logEvent(`🎲 新開一局！初始資金 ${fmtN(G.initCap)} 元，${roundTxt}。可用圖表上方「／ 趨勢線」先點起點、移動預覽後點終點；完成後可拖曳兩端或整條線，也可使用價格範圍與 R:R 工具。`);
  setTradeMode('cash');
  renderBothCharts(0, true);
  refreshHUD();
  renderTradeLog();
}

function setTradeMode(m) {
  G.mode = m;
  ['modeCash','modeMargin','modeShort'].forEach(id => document.getElementById(id).classList.remove('active'));
  document.getElementById(m === 'cash' ? 'modeCash' : (m === 'margin' ? 'modeMargin' : 'modeShort')).classList.add('active');
  updateEstCost();
}

function onOrderTypeChange() {
  const ot = document.getElementById('inOrdType').value;
  const pxEl = document.getElementById('inOrdPx'), tifEl = document.getElementById('inOrdTif');
  const lbl = document.getElementById('lblOrdPx'), qRow = document.getElementById('pxQuickRow');
  const p = getCurPrice();
  if (ot === 'mkt_open') {
    pxEl.disabled = true; tifEl.disabled = true; tifEl.value = 'ROD';
    pxEl.value = p ? p.toFixed(2) : '';
    lbl.textContent = '委託價格（次日開盤成交）';
    qRow.style.display = 'none';
  } else {
    pxEl.disabled = false; tifEl.disabled = false;
    if (p) pxEl.value = p.toFixed(2);
    lbl.textContent = ot === 'limit' ? '限價委託價' : '突破觸發價';
    qRow.style.display = 'grid';
  }
  updateEstCost();
}

function adjOrdPx(pct) {
  const p = getCurPrice(); if (!p) return;
  document.getElementById('inOrdPx').value = (p * (1 + pct)).toFixed(2);
  updateEstCost();
}

function unitCashRequired(price, bucket) {
  const amt = price * 1000;
  if (bucket === 'cash') return amt * (1 + G.feeRate);
  if (bucket === 'margin') return amt * (1 - G.marginRatio + G.feeRate);
  return amt * (G.shortMarginRatio + G.feeRate + G.taxRate + G.shortFeeRate);
}

function getOrderEvalPrice() {
  const ot = document.getElementById('inOrdType').value;
  if (ot === 'mkt_open') return getCurPrice();
  const v = parseFloat(document.getElementById('inOrdPx').value);
  return (Number.isFinite(v) && v > 0) ? v : getCurPrice();
}

function allocPct(ratio) {
  const p = getOrderEvalPrice(); if (!p || !G.active || G.finished) return;
  document.getElementById('inQty').value = Math.max(1, Math.floor((getFreeCash() * ratio) / unitCashRequired(p, G.mode)));
  updateEstCost();
}

function updateEstCost() {
  const p = getOrderEvalPrice(); if (!p) return;
  const q = Math.max(1, parseInt(document.getElementById('inQty').value, 10) || 1);
  const need = unitCashRequired(p, G.mode) * q;
  const { equity, netVal } = computePortfolioTotals();
  const deltaExp = (G.mode === 'short' ? -1 : 1) * p * q * 1000;
  const projLev = equity > 0 ? ((netVal + deltaExp) / equity) : 0;
  document.getElementById('estCostTxt').innerHTML =
    `需圈存 <b>${fmtN(need)}</b> 元（可用 ${fmtN(getFreeCash())}）｜預估槓桿 <b style="color:${Math.abs(projLev)>1.5?UP:GOLD}">${projLev>=0?'+':''}${projLev.toFixed(2)}x</b>`;
  if (D.items.stk.some(x => x.type === 'rr')) redrawDrawings('stk');
}

function openRebalModal(presetLev = null) {
  if (!G.active || G.finished) return;
  const { netLev } = computePortfolioTotals();
  const target = (presetLev !== null && Number.isFinite(presetLev)) ? presetLev : Number(netLev.toFixed(1));
  document.getElementById('rbTargetLev').value = target.toFixed(1);
  document.getElementById('rbOrdType').value = 'mkt_open';
  const p = getCurPrice();
  document.getElementById('rbOrdPx').value = p ? p.toFixed(2) : '';
  document.getElementById('rbOrdPx').disabled = true;
  document.getElementById('lblRbPx').textContent = '試算價（當日收盤）';
  document.getElementById('rebalModal').style.display = 'block';
  computeRebalancePreview();
}
function hideRebalModal() { document.getElementById('rebalModal').style.display = 'none'; currentRebalPlan = null; }
function setRbTarget(val) { document.getElementById('rbTargetLev').value = val.toFixed(1); computeRebalancePreview(); }
function onRbOrdTypeChange() {
  const ot = document.getElementById('rbOrdType').value, pxEl = document.getElementById('rbOrdPx'), p = getCurPrice();
  if (ot === 'mkt_open') { pxEl.disabled = true; pxEl.value = p ? p.toFixed(2) : ''; document.getElementById('lblRbPx').textContent = '試算價（當日收盤）'; }
  else { pxEl.disabled = false; if (p) pxEl.value = p.toFixed(2); document.getElementById('lblRbPx').textContent = '指定限價'; }
  computeRebalancePreview();
}

function buildTargetLeveragePlan(targetLev, evalPrice, orderType) {
  const bar = getCurBar(), { equity, netLev } = computePortfolioTotals();
  const c0 = G.book.cash ? G.book.cash.qty : 0, m0 = G.book.margin ? G.book.margin.qty : 0, s0 = G.book.short ? G.book.short.qty : 0;
  const mLoan0 = G.book.margin ? G.book.margin.loan : 0, mInt0 = G.book.margin ? getMarginTotalInt(G.book.margin, bar.time) : 0;
  const uCash = unitCashRequired(evalPrice, 'cash'), uMargin = unitCashRequired(evalPrice, 'margin'), uShort = unitCashRequired(evalPrice, 'short');
  const sCashProceeds = evalPrice * 1000 * (1 - G.feeRate - G.taxRate);

  const actions = [], warnings = [];
  let projCash = G.cash, c1 = c0, m1 = m0, s1 = s0, mLoan1 = mLoan0;
  const targetLots = Math.round((targetLev * equity) / (evalPrice * 1000));

  if (targetLots === 0) {
    if (m0 > 0) { projCash += (evalPrice * m0 * 1000 - mLoan0 - mInt0 - calcFee(evalPrice * m0 * 1000) - evalPrice * m0 * 1000 * G.taxRate); m1 = 0; mLoan1 = 0; actions.push({ action: 'close', bucket: 'margin', qty: m0, note: '全數賣出融資多單，清償借款與利息' }); }
    if (c0 > 0) { projCash += (evalPrice * c0 * 1000 - calcFee(evalPrice * c0 * 1000) - evalPrice * c0 * 1000 * G.taxRate); c1 = 0; actions.push({ action: 'close', bucket: 'cash', qty: c0, note: '全數賣出現股多單，收回現金' }); }
    if (s0 > 0) { const sp = G.book.short; projCash += (sp.ownCap + (sp.avgPrice - evalPrice) * s0 * 1000 - calcFee(evalPrice * s0 * 1000)); s1 = 0; actions.push({ action: 'close', bucket: 'short', qty: s0, note: '全數回補融券空單，退回保證金' }); }
  } else if (targetLots > 0) {
    if (s0 > 0) { const sp = G.book.short; projCash += (sp.ownCap + (sp.avgPrice - evalPrice) * s0 * 1000 - calcFee(evalPrice * s0 * 1000)); s1 = 0; actions.push({ action: 'close', bucket: 'short', qty: s0, note: '先回補原有融券空單，轉為多頭方向並釋放保證金' }); }
    const diff = targetLots - (c0 + m0);
    if (diff < 0) {
      let needSell = -diff;
      if (m1 > 0) {
        const sellM = Math.min(m1, needSell), ratio = sellM / m0;
        projCash += (evalPrice * sellM * 1000 - mLoan0 * ratio - mInt0 * ratio - calcFee(evalPrice * sellM * 1000) - evalPrice * sellM * 1000 * G.taxRate);
        m1 -= sellM; mLoan1 -= mLoan0 * ratio; needSell -= sellM;
        actions.push({ action: 'close', bucket: 'margin', qty: sellM, note: '優先減碼融資多單，停止 6.5% 借款利息並拉高整戶維持率' });
      }
      if (needSell > 0 && c1 > 0) {
        const sellC = Math.min(c1, needSell);
        projCash += (evalPrice * sellC * 1000 - calcFee(evalPrice * sellC * 1000) - evalPrice * sellC * 1000 * G.taxRate);
        c1 -= sellC; needSell -= sellC;
        actions.push({ action: 'close', bucket: 'cash', qty: sellC, note: '減碼現股多單，進一步降低曝險至目標槓桿' });
      }
    } else if (diff > 0) {
      const avail = Math.max(0, projCash);
      if (diff * uMargin <= avail) {
        let qCash = Math.min(diff, Math.max(0, Math.floor((avail - diff * uMargin) / Math.max(1, uCash - uMargin)))), qMargin = diff - qCash;
        while (qCash > 0 && (qCash * uCash + qMargin * uMargin > avail)) { qCash--; qMargin++; }
        if (qCash > 0) { projCash -= qCash * uCash; c1 += qCash; actions.push({ action: 'open', bucket: 'cash', qty: qCash, note: '優先以帳上現金買進現股（零借款利息）' }); }
        if (qMargin > 0) { projCash -= qMargin * uMargin; m1 += qMargin; mLoan1 += evalPrice * qMargin * 1000 * G.marginRatio; actions.push({ action: 'open', bucket: 'margin', qty: qMargin, note: '不足部分以融資（自備4成）補足至目標槓桿' }); }
      } else {
        let sellC = (c1 > 0 && sCashProceeds > uMargin) ? Math.min(c1, Math.ceil((diff * uMargin - avail) / (sCashProceeds - uMargin))) : 0;
        if (sellC > 0) { const freed = sellC * sCashProceeds; projCash += freed; c1 -= sellC; actions.push({ action: 'close', bucket: 'cash', qty: sellC, note: `先賣出 ${sellC} 張現股釋放約 ${fmtN(freed)} 元現金作為融資自備款` }); }
        const needMargin = diff + sellC, actualMargin = Math.min(needMargin, Math.max(0, Math.floor(Math.max(0, projCash) / uMargin)));
        if (actualMargin < needMargin) warnings.push(`受限於台股融資 6 成上限（滿倉融資最高約 2.49x），可買張數由 ${needMargin} 張自動調整為 ${actualMargin} 張。`);
        if (actualMargin > 0) { projCash -= actualMargin * uMargin; m1 += actualMargin; mLoan1 += evalPrice * actualMargin * 1000 * G.marginRatio; actions.push({ action: 'open', bucket: 'margin', qty: actualMargin, note: '以融資買進拉高曝險至目標槓桿' }); }
      }
    }
  } else {
    if (m0 > 0) { projCash += (evalPrice * m0 * 1000 - mLoan0 - mInt0 - calcFee(evalPrice * m0 * 1000) - evalPrice * m0 * 1000 * G.taxRate); m1 = 0; mLoan1 = 0; actions.push({ action: 'close', bucket: 'margin', qty: m0, note: '先出清融資多單並釋放資金' }); }
    if (c0 > 0) { projCash += (evalPrice * c0 * 1000 - calcFee(evalPrice * c0 * 1000) - evalPrice * c0 * 1000 * G.taxRate); c1 = 0; actions.push({ action: 'close', bucket: 'cash', qty: c0, note: '先出清現股多單並釋放資金' }); }
    const diffS = Math.abs(targetLots) - s0;
    if (diffS < 0) {
      const closeS = Math.min(s0, -diffS), sp = G.book.short;
      projCash += (sp.ownCap * (closeS / s0) + (sp.avgPrice - evalPrice) * closeS * 1000 - calcFee(evalPrice * closeS * 1000));
      s1 -= closeS; actions.push({ action: 'close', bucket: 'short', qty: closeS, note: '回補部分融券空單，降低空方槓桿' });
    } else if (diffS > 0) {
      const actualS = Math.min(diffS, Math.max(0, Math.floor(Math.max(0, projCash) / uShort)));
      if (actualS < diffS) warnings.push(`受限於台股融券 9 成保證金規定（最高約 -1.10x），可空張數由 ${diffS} 張自動調整為 ${actualS} 張。`);
      if (actualS > 0) { projCash -= actualS * uShort; s1 += actualS; actions.push({ action: 'open', bucket: 'short', qty: actualS, note: '融券放空建立空頭曝險（需9成保證金）' }); }
    }
  }

  const finalNetVal = (c1 + m1 - s1) * evalPrice * 1000;
  const projLev = equity > 0 ? (finalNetVal / equity) : 0;
  let projMr = (m1 > 0 && mLoan1 > 0) ? (evalPrice * m1 * 1000 / mLoan1) * 100 : (s1 > 0 ? (1 + G.shortMarginRatio) * 100 : null);
  return { curLev: netLev, targetLev, projLev, evalPrice, orderType, c1, m1, s1, projCash: Math.max(0, projCash), projMr, actions, warnings };
}

function computeRebalancePreview() {
  const rawLev = parseFloat(document.getElementById('rbTargetLev').value), ot = document.getElementById('rbOrdType').value;
  const pxVal = parseFloat(document.getElementById('rbOrdPx').value);
  const evalPx = (ot === 'limit' && Number.isFinite(pxVal) && pxVal > 0) ? pxVal : getCurPrice();
  if (!Number.isFinite(rawLev) || !evalPx) return;

  const plan = buildTargetLeveragePlan(rawLev, evalPx, ot);
  currentRebalPlan = plan;

  const mrTxt = plan.projMr !== null ? `${plan.projMr.toFixed(1)}%` : '無信用風險';
  const posTxt = [plan.c1 ? `現${plan.c1}` : '', plan.m1 ? `融${plan.m1}` : '', plan.s1 ? `券${plan.s1}` : ''].filter(Boolean).join(' / ') || '空手';
  document.getElementById('rbStats').innerHTML = `
    <div>槓桿變化：<b>${plan.curLev>=0?'+':''}${plan.curLev.toFixed(2)}x</b> → <b style="color:${Math.abs(plan.projLev)>1.5?UP:GOLD}">${plan.projLev>=0?'+':''}${plan.projLev.toFixed(2)}x</b></div>
    <div>調倉後持倉：<b>${posTxt}${posTxt==='空手'?'':' 張'}</b></div>
    <div>預估剩餘現金：<b>${fmtN(plan.projCash)} 元</b></div>
    <div>預估整戶維持率：<b style="color:${plan.projMr && plan.projMr<145?UP:'#86efac'}">${mrTxt}</b></div>`;

  const warnBox = document.getElementById('rbWarnBox');
  if (plan.warnings.length) { warnBox.style.display = 'block'; warnBox.innerHTML = plan.warnings.map(w => `⚠️ ${w}`).join('<br>'); }
  else warnBox.style.display = 'none';

  const stepsEl = document.getElementById('rbSteps'), btnOk = document.getElementById('btnConfirmRebal');
  if (!plan.actions.length) {
    stepsEl.innerHTML = '<div style="color:#86efac;text-align:center;padding:10px;background:#100c17;border-radius:8px;">✅ 目前部位已最接近目標槓桿，無需新增或減碼任何委託。</div>';
    btnOk.disabled = true;
  } else {
    const otLbl = ot === 'mkt_open' ? '次日開盤市價' : `限價 ${fmtP(evalPx)} (ROD)`;
    stepsEl.innerHTML = plan.actions.map((a, idx) => {
      const bm = BUCKET_META[a.bucket];
      const verb = a.action === 'close' ? (bm.dir === 'long' ? '賣出平倉' : '買進回補') : (bm.dir === 'long' ? '買進建倉' : '放空建倉');
      const col = a.action === 'close' ? '#c084fc' : (bm.dir === 'long' ? UP : '#38bdf8');
      return `<div class="rb-step" style="border-left-color:${col};"><div><b>${idx + 1}. ${bm.icon} ${verb}【${bm.name} ${a.qty} 張】</b>｜${otLbl}</div><div style="color:var(--muted);font-size:.73rem;margin-top:2px;">→ ${a.note}</div></div>`;
    }).join('');
    btnOk.disabled = false;
  }
}

function confirmRebalance() {
  if (!currentRebalPlan || !currentRebalPlan.actions.length) return;
  const plan = currentRebalPlan;
  if (document.getElementById('rbClearPending').checked && G.pendingOrders.length) G.pendingOrders = [];

  let estCloseProceeds = 0;
  for (const a of plan.actions) {
    if (a.action === 'close') {
      if (a.bucket === 'cash') estCloseProceeds += plan.evalPrice * a.qty * 1000 * 0.995;
      else if (a.bucket === 'margin' && G.book.margin) estCloseProceeds += Math.max(0, plan.evalPrice * a.qty * 1000 - G.book.margin.loan * (a.qty / G.book.margin.qty));
      else if (a.bucket === 'short' && G.book.short) estCloseProceeds += Math.max(0, G.book.short.ownCap * (a.qty / G.book.short.qty) + (G.book.short.avgPrice - plan.evalPrice) * a.qty * 1000);
    }
  }

  const summaryParts = [];
  for (const a of plan.actions) {
    let resv = 0;
    if (a.action === 'open') {
      const rawNeed = unitCashRequired(plan.evalPrice, a.bucket) * a.qty;
      const useFromClose = Math.min(rawNeed, estCloseProceeds);
      estCloseProceeds -= useFromClose;
      resv = Math.min(getFreeCash(), Math.max(0, rawNeed - useFromClose));
    }
    G.pendingOrders.push({
      id: ordIdSeq++, action: a.action, bucket: a.bucket,
      orderType: plan.orderType, price: plan.orderType === 'limit' ? plan.evalPrice : null,
      tif: 'ROD', qty: a.qty, reserved: resv
    });
    summaryParts.push(`${a.action === 'close' ? '平' : '買/空'}${BUCKET_META[a.bucket].name}${a.qty}張`);
  }

  const msg = `⚖️ <b>目標槓桿調倉（目標 ${plan.projLev>=0?'+':''}${plan.projLev.toFixed(2)}x）</b>：${summaryParts.join(' ＋ ')}`;
  recordNavOp(msg, 'order');
  logEvent(`${msg}，請按「▶ 下一天」撮合。`);
  hideRebalModal(); renderBothCharts(0, false); refreshHUD();
}

function submitEntryOrder(dir) {
  if (!G.active || G.finished) return;
  const bucket = dir === 'short' ? 'short' : (G.mode === 'margin' ? 'margin' : 'cash');
  if (dir === 'short' && G.mode !== 'short') setTradeMode('short');
  if (dir === 'long' && G.mode === 'short') setTradeMode('cash');

  const ot = document.getElementById('inOrdType').value;
  const tif = ot === 'mkt_open' ? 'ROD' : document.getElementById('inOrdTif').value;
  const qty = Math.max(1, parseInt(document.getElementById('inQty').value, 10) || 1);
  const refPx = getOrderEvalPrice();
  if (!refPx || refPx <= 0) return alert('請輸入有效的委託價格。');

  const estNeed = unitCashRequired(refPx, bucket) * qty, free = getFreeCash();
  if (estNeed > free + 1) return alert(`可用資金不足！此筆委託需圈存 ${fmtN(estNeed)} 元，目前可用 ${fmtN(free)} 元（已圈存 ${fmtN(getReservedCash())} 元）。`);

  G.pendingOrders.push({ id: ordIdSeq++, action: 'open', bucket, orderType: ot, price: ot === 'mkt_open' ? null : refPx, tif, qty, reserved: estNeed });

  const bm = BUCKET_META[bucket];
  const otLbl = ot === 'mkt_open' ? '次日開盤市價' : (ot === 'limit' ? `限價 ${fmtP(refPx)} (${tif})` : `突破觸價 ${fmtP(refPx)} (${tif})`);
  recordNavOp(`📥 掛出委託：<b>${bm.name} ${qty} 張</b>｜${otLbl}`, 'order');
  logEvent(`📥 掛出委託：<b>${bm.name} ${qty} 張</b>｜${otLbl}（圈存 ${fmtN(estNeed)} 元）`);
  renderBothCharts(0, false); refreshHUD();
}

function cancelPendingOrder(id) {
  const idx = G.pendingOrders.findIndex(o => o.id === id);
  if (idx === -1) return;
  const o = G.pendingOrders[idx];
  G.pendingOrders.splice(idx, 1);
  const act = o.action === 'open' ? '進場' : '平倉';
  const msg = `🗑️ 撤銷${act}委託：<b>${BUCKET_META[o.bucket].name} ${o.qty} 張</b>`;
  recordNavOp(msg, 'order');
  logEvent(msg);
  renderBothCharts(0, false); refreshHUD();
}

function executeFillOpen(bucket, qty, execPx, bar, labelTag) {
  const amt = execPx * qty * 1000, fee = calcFee(amt);
  let loan = 0, ownCap = 0, entryTax = 0, bFee = 0, cashNeed = 0;

  if (bucket === 'cash') { ownCap = amt; cashNeed = amt + fee; }
  else if (bucket === 'margin') { loan = amt * G.marginRatio; ownCap = amt - loan; cashNeed = ownCap + fee; }
  else { entryTax = amt * G.taxRate; bFee = amt * G.shortFeeRate; ownCap = amt * G.shortMarginRatio; cashNeed = ownCap + fee + entryTax + bFee; }

  const avail = G.cash - getReservedCash();
  if (cashNeed > avail + 1) {
    const maxQ = Math.floor(avail / unitCashRequired(execPx, bucket));
    if (maxQ <= 0) {
      const failMsg = `❌ <b>${BUCKET_META[bucket].name}委託失敗</b>：次日成交價 ${fmtP(execPx)} 超出可用資金`;
      recordNavOp(failMsg, 'warn'); logEvent(`${failMsg}，委託取消。`);
      return false;
    }
    logEvent(`⚠️ 次日價位跳動（${fmtP(execPx)}），資金上限自動調整成交張數：${qty}張 → <b>${maxQ}張</b>`);
    return executeFillOpen(bucket, maxQ, execPx, bar, labelTag);
  }

  G.cash -= cashNeed; G.totalFeeTax += (fee + entryTax); G.totalCreditCost += bFee;
  const prev = G.book[bucket];
  if (!prev) {
    G.book[bucket] = {
      qty, avgPrice: execPx, ownCap, loan, proceeds: bucket === 'short' ? amt : 0,
      entryFeeTax: fee + entryTax, entryCredit: bFee, accruedInt: 0, lastIntDate: bar.time,
      entryIdx: G.curIdx, entryDate: bar.time, highSince: Math.max(execPx, bar.high), lowSince: Math.min(execPx, bar.low)
    };
  } else {
    if (bucket === 'margin') settleMarginAccrual(prev, bar.time);
    const newQty = prev.qty + qty;
    prev.avgPrice = (prev.avgPrice * prev.qty + execPx * qty) / newQty;
    prev.qty = newQty; prev.ownCap += ownCap; prev.loan += loan;
    if (bucket === 'short') prev.proceeds += amt;
    prev.entryFeeTax += (fee + entryTax); prev.entryCredit += bFee;
    prev.highSince = Math.max(prev.highSince, bar.high); prev.lowSince = Math.min(prev.lowSince, bar.low);
  }

  const bm = BUCKET_META[bucket];
  G.markers.push({
    time: bar.time, position: bm.dir === 'long' ? 'belowBar' : 'aboveBar',
    color: bucket === 'short' ? '#38bdf8' : (bucket === 'margin' ? '#fb923c' : UP),
    shape: bm.dir === 'long' ? 'arrowUp' : 'arrowDown', text: `${bm.icon}${qty}張`
  });
  const msg = `${bm.icon} <b>${bm.name}成交 ${qty} 張</b> @ ${fmtP(execPx)}（${labelTag}）`;
  recordNavOp(msg, bm.dir === 'long' ? 'buy' : 'short');
  logEvent(`${bm.icon} <b>${bm.name}成交 ${qty} 張</b> @ ${fmtP(execPx)}（${labelTag}｜自備 ${fmtN(ownCap)} 元）`);
  return true;
}

function executeFillClose(bucket, closeQty, execPx, bar, reason) {
  const pos = G.book[bucket];
  if (!pos || pos.qty <= 0) return false;
  if (bucket === 'margin') settleMarginAccrual(pos, bar.time);

  const q = Math.max(1, Math.min(pos.qty, closeQty || pos.qty));
  const ratio = q / pos.qty, isPartial = q < pos.qty;
  const shares = q * 1000, exitAmt = execPx * shares, entryAmt = pos.avgPrice * shares;
  const ownCapPart = pos.ownCap * ratio, loanPart = pos.loan * ratio;
  const entryFeeTaxPart = pos.entryFeeTax * ratio, entryCreditPart = pos.entryCredit * ratio;
  const intPart = bucket === 'margin' ? (pos.accruedInt * ratio) : 0;
  const xFee = calcFee(exitAmt);
  let xTax = 0, gross = 0;

  if (bucket !== 'short') { xTax = exitAmt * G.taxRate; gross = exitAmt - entryAmt; G.cash += (exitAmt - loanPart - xFee - xTax - intPart); }
  else { gross = entryAmt - exitAmt; G.cash += (ownCapPart + gross - xFee); }

  G.totalFeeTax += (xFee + xTax); G.totalCreditCost += intPart;
  const totalCost = entryFeeTaxPart + entryCreditPart + xFee + xTax + intPart;
  const netPnl = gross - totalCost, retPct = ownCapPart > 0 ? (netPnl / ownCapPart * 100) : 0;
  const holdDays = Math.max(1, G.curIdx - pos.entryIdx), bm = BUCKET_META[bucket];

  G.trades.push({
    no: G.trades.length + 1, mode: bm.name, dir: bm.dir, holdDays,
    entryDay: `D+${pos.entryIdx - G.startIdx}`, entryDate: pos.entryDate, entryPrice: pos.avgPrice,
    exitDay: `D+${G.curIdx - G.startIdx}`, exitDate: bar.time, exitPrice: execPx,
    qty: q, cost: totalCost, retPct, netPnl, reason
  });
  G.markers.push({
    time: bar.time, position: bm.dir === 'long' ? 'aboveBar' : 'belowBar',
    color: isPartial ? '#f59e0b' : (netPnl >= 0 ? GOLD : '#a78bfa'), shape: 'circle',
    text: `${isPartial ? '減' + q : '平'}(${retPct>=0?'+':''}${retPct.toFixed(1)}%)`
  });
  const msg = `${isPartial?'✂️':'⚡'} <b>${reason}</b>（${bm.name} ${q}張）@ ${fmtP(execPx)} → 淨損益 <b class="${netPnl>=0?'up-txt':'dn-txt'}">${netPnl>=0?'+':''}${fmtN(netPnl)} 元 (${retPct>=0?'+':''}${retPct.toFixed(2)}%)</b>`;
  recordNavOp(msg, 'close');
  logEvent(msg);

  if (isPartial) {
    pos.qty -= q; pos.ownCap -= ownCapPart; pos.loan -= loanPart;
    if (bucket === 'short') pos.proceeds -= entryAmt;
    pos.entryFeeTax -= entryFeeTaxPart; pos.entryCredit -= entryCreditPart;
    if (bucket === 'margin') pos.accruedInt -= intPart;
    G.condOrders.forEach(co => { if (co.bucket === bucket && co.qty > pos.qty) co.qty = pos.qty; });
    G.pendingOrders.forEach(po => { if (po.action === 'close' && po.bucket === bucket && po.qty > pos.qty) po.qty = pos.qty; });
  } else {
    G.book[bucket] = null;
    G.condOrders = G.condOrders.filter(co => co.bucket !== bucket);
    G.pendingOrders = G.pendingOrders.filter(po => !(po.action === 'close' && po.bucket === bucket));
  }
  if (!hasAnyPos()) hideCloseModal();
  return true;
}

function pickDefaultBucket() {
  if (G.book[fwSelectedBucket]) return fwSelectedBucket;
  for (const k of ['margin', 'cash', 'short']) if (G.book[k]) { fwSelectedBucket = k; return k; }
  return 'cash';
}
function selectFwBucket(b) {
  if (!G.book[b]) return;
  fwSelectedBucket = b;
  const pos = G.book[b];
  document.getElementById('fwMktQty').value = pos.qty;
  document.getElementById('fwCondQty').value = pos.qty;
  onCloseOrdTypeChange(); onCondTypeChange(); refreshCloseModal();
}
function openCloseModal() {
  if (!hasAnyPos() || !G.active || G.finished) return;
  pickDefaultBucket();
  document.getElementById('closeModal').style.display = 'block';
  const pos = G.book[fwSelectedBucket];
  document.getElementById('fwMktQty').value = pos ? pos.qty : 1;
  document.getElementById('fwCondQty').value = pos ? pos.qty : 1;
  document.getElementById('fwCloseOrdType').value = 'mkt_open';
  onCloseOrdTypeChange(); onCondTypeChange();
  if (G.book.margin) document.getElementById('fwPayQty').value = G.book.margin.qty;
  switchFwTab('mkt'); refreshCloseModal();
}
function hideCloseModal() { document.getElementById('closeModal').style.display = 'none'; }
function switchFwTab(t) {
  document.getElementById('tabMkt').classList.toggle('active', t === 'mkt');
  document.getElementById('tabCond').classList.toggle('active', t === 'cond');
  document.getElementById('tabPay').classList.toggle('active', t === 'pay');
  document.getElementById('fwMktPane').style.display = t === 'mkt' ? 'block' : 'none';
  document.getElementById('fwCondPane').style.display = t === 'cond' ? 'block' : 'none';
  document.getElementById('fwPayPane').style.display = t === 'pay' ? 'block' : 'none';
  if (t === 'pay') updatePayPreview();
}
function onCloseOrdTypeChange() {
  const ot = document.getElementById('fwCloseOrdType').value;
  const pxEl = document.getElementById('fwClosePx'), tifEl = document.getElementById('fwCloseTif'), p = getCurPrice();
  if (ot === 'mkt_open') { pxEl.disabled = true; tifEl.disabled = true; tifEl.value = 'ROD'; pxEl.value = p ? p.toFixed(2) : ''; document.getElementById('lblFwClosePx').textContent = '次日開盤成交'; }
  else { pxEl.disabled = false; tifEl.disabled = false; if (p) pxEl.value = p.toFixed(2); document.getElementById('lblFwClosePx').textContent = '平倉限價'; }
  updateClosePreview();
}
function setFwQty(inpId, ratio) {
  const pos = G.book[fwSelectedBucket]; if (!pos) return;
  document.getElementById(inpId).value = Math.max(1, Math.min(pos.qty, Math.round(pos.qty * ratio)));
  if (inpId === 'fwMktQty') updateClosePreview();
  if (inpId === 'fwCondQty') updateCondPreview();
}
function updateClosePreview() {
  const pos = G.book[fwSelectedBucket]; if (!pos) return;
  const alreadyQ = G.pendingOrders.filter(o => o.action === 'close' && o.bucket === fwSelectedBucket).reduce((sum, o) => sum + o.qty, 0);
  const availableQ = Math.max(0, pos.qty - alreadyQ);
  const previewEl = document.getElementById('fwMktPrev');
  if (availableQ <= 0) {
    previewEl.innerHTML = '<span style="color:#fbbf24">此部位的可平倉張數已全數掛單；請先撤銷既有平倉委託。</span>';
    return;
  }
  const q = Math.max(1, Math.min(availableQ, parseInt(document.getElementById('fwMktQty').value, 10) || 1));
  const ot = document.getElementById('fwCloseOrdType').value;
  const px = ot === 'limit' ? (parseFloat(document.getElementById('fwClosePx').value) || getCurPrice()) : getCurPrice();
  const bm = BUCKET_META[fwSelectedBucket], gross = (bm.dir === 'long' ? (px - pos.avgPrice) : (pos.avgPrice - px)) * q * 1000;
  const ownCapPart = (pos.ownCap || 0) * q / Math.max(1, pos.qty);
  const grossPct = ownCapPart > 0 ? gross / ownCapPart * 100 : 0;
  document.getElementById('fwMktPrev').innerHTML =
    `委託平倉 <b>${bm.name} ${q} 張</b>（剩餘 ${pos.qty - q} 張）｜${ot === 'limit' ? `限價 <b>${fmtP(px)}</b>` : `次日開盤市價（參考價 ${fmtP(px)}）`}，預估毛損益 <b class="${gross>=0?'up-txt':'dn-txt'}">${gross>=0?'+':''}${fmtN(gross)} 元（${grossPct>=0?'+':''}${grossPct.toFixed(2)}%）</b><br><span style="color:#a99dbb;font-size:.72rem">報酬率以本次平倉部位分攤的自有資金／保證金為基準，尚未扣除未來平倉手續費與交易稅。</span>`;
}
function submitCloseOrder() {
  const pos = G.book[fwSelectedBucket]; if (!pos) return;
  const alreadyQ = G.pendingOrders.filter(o => o.action === 'close' && o.bucket === fwSelectedBucket).reduce((s, o) => s + o.qty, 0);
  const availQty = pos.qty - alreadyQ;
  if (availQty <= 0) return alert(`${BUCKET_META[fwSelectedBucket].name} 全部張數皆已掛出平倉委託，請先撤單再重掛。`);
  const q = Math.max(1, Math.min(availQty, parseInt(document.getElementById('fwMktQty').value, 10) || 1));
  const ot = document.getElementById('fwCloseOrdType').value;
  const tif = ot === 'mkt_open' ? 'ROD' : document.getElementById('fwCloseTif').value;
  const px = ot === 'limit' ? parseFloat(document.getElementById('fwClosePx').value) : null;
  if (ot === 'limit' && (!Number.isFinite(px) || px <= 0)) return alert('請輸入有效的平倉限價。');

  G.pendingOrders.push({ id: ordIdSeq++, action: 'close', bucket: fwSelectedBucket, orderType: ot, price: px, tif, qty: q, reserved: 0 });
  const bm = BUCKET_META[fwSelectedBucket];
  const msg = `📥 掛出平倉委託：<b>${bm.name} ${q} 張</b>｜${ot === 'mkt_open' ? '次日開盤市價' : `限價 ${fmtP(px)} (${tif})`}`;
  recordNavOp(msg, 'order');
  logEvent(msg);
  renderBothCharts(0, false); refreshHUD();
}

function onCondTypeChange() {
  const pos = G.book[fwSelectedBucket]; if (!pos) return;
  const bm = BUCKET_META[fwSelectedBucket], t = document.getElementById('fwCondType').value, p = getCurPrice();
  const valEl = document.getElementById('fwCondVal'), lbl = document.getElementById('fwCondValLbl');
  if (t === 'trail') { lbl.textContent = '回檔觸發 (%)'; valEl.step = '0.5'; valEl.value = '5'; }
  else if (t === 'sl') { lbl.textContent = '停損觸發價'; valEl.step = '0.05'; valEl.value = (bm.dir === 'long' ? p * 0.95 : p * 1.05).toFixed(2); }
  else { lbl.textContent = '停利觸發價'; valEl.step = '0.05'; valEl.value = (bm.dir === 'long' ? p * 1.10 : p * 0.90).toFixed(2); }
  updateCondPreview();
}

function updateCondPreview() {
  const pos = G.book[fwSelectedBucket];
  const el = document.getElementById('fwCondPreview');
  if (!el || !pos) return;
  const bm = BUCKET_META[fwSelectedBucket];
  const type = document.getElementById('fwCondType').value;
  const raw = parseFloat(document.getElementById('fwCondVal').value);
  const qty = Math.max(1, Math.min(pos.qty, parseInt(document.getElementById('fwCondQty').value, 10) || 1));
  if (!Number.isFinite(raw) || raw <= 0) { el.textContent = '請輸入有效觸發價／回檔百分比，以查看該價位的預估損益。'; return; }
  const trigger = type === 'trail' ? (bm.dir === 'long' ? pos.highSince * (1 - raw / 100) : pos.lowSince * (1 + raw / 100)) : raw;
  const bar = getCurBar();
  const interest = fwSelectedBucket === 'margin' ? getMarginTotalInt(pos, bar ? bar.time : '') * qty / Math.max(1, pos.qty) : 0;
  const gross = (bm.dir === 'long' ? trigger - pos.avgPrice : pos.avgPrice - trigger) * qty * 1000;
  const pnl = gross - interest;
  const ownCap = pos.ownCap * qty / Math.max(1, pos.qty);
  const pct = ownCap > 0 ? pnl / ownCap * 100 : 0;
  const color = pnl >= 0 ? UP : DN;
  const kind = type === 'tp' ? '停利觸發' : type === 'sl' ? '停損觸發' : `移動停損（回檔 ${raw.toFixed(2)}%）`;
  el.innerHTML = `${kind}價 <b>${fmtP(trigger)}</b>｜${qty} 張預估損益 <b style="color:${color}">${pnl>=0?'+':''}${fmtN(pnl)} 元（${pct>=0?'+':''}${pct.toFixed(2)}%）</b><br><span style="color:#a99dbb">以目前均價與倉位成本估算，未包含未來滑價；融資利息按目前累計值估算。</span>`;
}

function addCondOrder() {
  const pos = G.book[fwSelectedBucket]; if (!pos) return;
  const bm = BUCKET_META[fwSelectedBucket];
  const type = document.getElementById('fwCondType').value, rawV = parseFloat(document.getElementById('fwCondVal').value);
  const qty = Math.max(1, Math.min(pos.qty, parseInt(document.getElementById('fwCondQty').value, 10) || 1));
  if (!Number.isFinite(rawV) || rawV <= 0) return alert('請輸入有效的觸發價或回檔 %');
  const triggerPrice = type === 'trail' ? (bm.dir === 'long' ? pos.highSince * (1 - rawV / 100) : pos.lowSince * (1 + rawV / 100)) : rawV;
  G.condOrders.push({ id: ordIdSeq++, bucket: fwSelectedBucket, type, triggerPrice, trailPct: type === 'trail' ? rawV : 0, qty });
  const nm = type === 'tp' ? '觸價停利' : (type === 'trail' ? `移動停損(${rawV}%)` : '觸價停損');
  const msg = `📌 掛出條件單：<b>${bm.name} ${nm} ${qty} 張</b> @ 觸發價 ${fmtP(triggerPrice)}`;
  recordNavOp(msg, 'cond');
  syncTodayCondSnapshot();
  logEvent(msg);
  renderBothCharts(0, false); refreshHUD();
}
function cancelCondOrder(id) {
  const target = G.condOrders.find(x => x.id === id);
  G.condOrders = G.condOrders.filter(x => x.id !== id);
  if (target) {
    const nm = target.type === 'tp' ? '觸價停利' : (target.type === 'trail' ? `移動停損(${target.trailPct}%)` : '觸價停損');
    const msg = `🗑️ 撤銷條件單：<b>${BUCKET_META[target.bucket].name} ${nm} ${target.qty} 張</b> @ ${fmtP(target.triggerPrice)}`;
    recordNavOp(msg, 'cond');
    syncTodayCondSnapshot();
    logEvent(msg);
  }
  renderBothCharts(0, false); refreshHUD();
}

function setPayQty(ratio) {
  const m = G.book.margin; if (!m) return;
  const unitPay = (m.loan + getMarginTotalInt(m, getCurBar().time)) / m.qty;
  const maxByCash = Math.floor(getFreeCash() / Math.max(1, unitPay));
  document.getElementById('fwPayQty').value = Math.max(1, ratio >= 1 ? Math.min(m.qty, maxByCash) : Math.min(m.qty, Math.round(m.qty * ratio)));
  updatePayPreview();
}
function updatePayPreview() {
  const m = G.book.margin, el = document.getElementById('fwPayPrev'), btn = document.getElementById('btnExecPay');
  if (!m) { el.textContent = '目前無融資部位，無需償還。'; btn.disabled = true; return; }
  const q = Math.max(1, Math.min(m.qty, parseInt(document.getElementById('fwPayQty').value, 10) || 1));
  const ratio = q / m.qty, totInt = getMarginTotalInt(m, getCurBar().time);
  const need = m.loan * ratio + totInt * ratio, free = getFreeCash();
  btn.disabled = need > free + 1;
  el.innerHTML = `償還 <b>${q} 張</b> 融資（轉為現股）：需現金 <b>${fmtN(need)} 元</b>（含息 ${fmtN(totInt * ratio)} 元｜可用 ${fmtN(free)} 元）`;
}
function execMarginPaydown() {
  const m = G.book.margin; if (!m) return;
  const bar = getCurBar(); settleMarginAccrual(m, bar.time);
  const q = Math.max(1, Math.min(m.qty, parseInt(document.getElementById('fwPayQty').value, 10) || 1));
  const ratio = q / m.qty, loanPart = m.loan * ratio, intPart = m.accruedInt * ratio, ownPart = m.ownCap * ratio, feePart = m.entryFeeTax * ratio;
  const payCash = loanPart + intPart;
  if (payCash > getFreeCash() + 1) return alert(`可用資金不足！需 ${fmtN(payCash)} 元。`);

  G.cash -= payCash; G.totalCreditCost += intPart;
  if (!G.book.cash) {
    G.book.cash = {
      qty: q, avgPrice: m.avgPrice, ownCap: ownPart + loanPart, loan: 0, proceeds: 0,
      entryFeeTax: feePart, entryCredit: 0, accruedInt: 0, lastIntDate: bar.time,
      entryIdx: m.entryIdx, entryDate: m.entryDate, highSince: m.highSince, lowSince: m.lowSince
    };
  } else {
    const c = G.book.cash, newQ = c.qty + q;
    c.avgPrice = (c.avgPrice * c.qty + m.avgPrice * q) / newQ;
    c.qty = newQ; c.ownCap += (ownPart + loanPart); c.entryFeeTax += feePart;
  }

  if (q < m.qty) {
    m.qty -= q; m.ownCap -= ownPart; m.loan -= loanPart; m.accruedInt -= intPart; m.entryFeeTax -= feePart;
    G.condOrders.forEach(co => { if (co.bucket === 'margin' && co.qty > m.qty) co.qty = m.qty; });
  } else {
    G.book.margin = null;
    G.condOrders = G.condOrders.filter(co => co.bucket !== 'margin');
    G.pendingOrders = G.pendingOrders.filter(po => !(po.action === 'close' && po.bucket === 'margin'));
    fwSelectedBucket = 'cash';
  }
  const msg = `💰 <b>融資現金償還 ${q} 張</b>（支出 ${fmtN(payCash)} 元）→ 轉現股持倉`;
  recordNavOp(msg, 'close');
  syncTodayCondSnapshot();
  logEvent(msg);
  renderBothCharts(0, false); refreshHUD();
}

function refreshCloseModal() {
  const modal = document.getElementById('closeModal');
  if (!hasAnyPos() || modal.style.display !== 'block') return;
  pickDefaultBucket();

  const p = getCurPrice(), bar = getCurBar();
  const { netLev, unPnl, totalOwnCap } = computePortfolioTotals();
  const unPct = totalOwnCap > 0 ? (unPnl / totalOwnCap * 100) : 0;
  const realized = G.trades.reduce((a, t) => a + t.netPnl, 0);

  document.getElementById('fwStats').innerHTML = `
    <div>可用資金：<b>${fmtN(getFreeCash())} 元</b></div>
    <div>目前槓桿率：<b style="color:${Math.abs(netLev)>1.5?UP:GOLD}">${netLev>=0?'+':''}${netLev.toFixed(2)}x</b></div>
    <div>合計未實現：<b class="${unPnl>=0?'up-txt':'dn-txt'}">${fmtN(unPnl)} 元（${unPct>=0?'+':''}${unPct.toFixed(2)}%）</b></div>
    <div>本局已實現：<b class="${realized>=0?'up-txt':'dn-txt'}">${fmtN(realized)} 元</b></div>`;

  document.getElementById('fwBuckets').innerHTML = ['cash', 'margin', 'short'].map(k => {
    const pos = G.book[k], bm = BUCKET_META[k], sel = (k === fwSelectedBucket && pos) ? 'sel' : '';
    if (!pos) return `<div class="bkt-card empty"><b>${bm.icon} ${bm.name}</b><br><span style="color:var(--muted)">0 張</span></div>`;
    const mkt = p * pos.qty * 1000, ent = pos.avgPrice * pos.qty * 1000;
    const intCost = k === 'margin' ? getMarginTotalInt(pos, bar.time) : 0;
    const u = (bm.dir === 'long' ? (mkt - ent) : (ent - mkt)) - intCost;
    const posPct = pos.ownCap > 0 ? u / pos.ownCap * 100 : 0;
    const extra = k === 'margin' ? `借 ${(pos.loan/10000).toFixed(1)}萬` : (k === 'short' ? `保 ${(pos.ownCap/10000).toFixed(1)}萬` : `值 ${(mkt/10000).toFixed(1)}萬`);
    return `<div class="bkt-card ${sel}" onclick="selectFwBucket('${k}')">
      <b>${bm.icon} ${bm.name} ${pos.qty}張</b><br>
      均 ${fmtP(pos.avgPrice)}｜${extra}<br>
      <span class="${u>=0?'up-txt':'dn-txt'}">${u>=0?'+':''}${fmtN(u)} 元（${posPct>=0?'+':''}${posPct.toFixed(2)}%）</span>
    </div>`;
  }).join('');

  document.getElementById('tabPay').disabled = !G.book.margin;
  updateClosePreview(); updatePayPreview(); updateCondPreview();

  const cl = document.getElementById('fwCondList');
  const closePend = G.pendingOrders.filter(o => o.action === 'close');
  if (!closePend.length && !G.condOrders.length) {
    cl.innerHTML = '<div style="color:var(--muted);text-align:center;padding:4px;">目前無有效平倉委託或智慧條件單</div>';
  } else {
    const pRows = closePend.map(o => `<div class="cond-row"><span>📥 <b>${BUCKET_META[o.bucket].name}平倉</b>｜${o.orderType === 'mkt_open' ? '次日開盤市價' : `限價 ${fmtP(o.price)} (${o.tif})`}｜${o.qty}張</span><button class="pill-btn sm" onclick="cancelPendingOrder(${o.id})">撤單</button></div>`).join('');
    const cRows = G.condOrders.map(co => `<div class="cond-row"><span><b>${BUCKET_META[co.bucket].name} ${co.type === 'tp' ? '🎉 停利' : (co.type === 'trail' ? `📐 移停(${co.trailPct}%)` : '🛑 停損')}</b>｜觸發 <b>${fmtP(co.triggerPrice)}</b>｜${co.qty}張</span><button class="pill-btn sm" onclick="cancelCondOrder(${co.id})">撤單</button></div>`).join('');
    cl.innerHTML = pRows + cRows;
  }
}

function makeDraggable(winId, headId) {
  const win = document.getElementById(winId), hd = document.getElementById(headId);
  if (!win || !hd) return;
  let drag = false, dx = 0, dy = 0;
  hd.addEventListener('mousedown', (e) => {
    if (e.target.tagName === 'BUTTON') return;
    drag = true; const r = win.getBoundingClientRect(); dx = e.clientX - r.left; dy = e.clientY - r.top;
  });
  window.addEventListener('mousemove', (e) => {
    if (!drag) return;
    win.style.left = `${Math.max(4, Math.min(window.innerWidth - win.offsetWidth - 4, e.clientX - dx))}px`;
    win.style.top = `${Math.max(4, Math.min(window.innerHeight - win.offsetHeight - 4, e.clientY - dy))}px`;
  });
  window.addEventListener('mouseup', () => { drag = false; });
}

function computeMaintenanceRatio(price) {
  const m = G.book.margin, s = G.book.short;
  if (!m && !s) return null;
  let num = 0, den = 0;
  if (m && m.loan > 0) { num += price * m.qty * 1000; den += m.loan; }
  if (s && s.qty > 0) { num += (s.proceeds + s.ownCap); den += price * s.qty * 1000; }
  return den > 0 ? (num / den * 100) : null;
}

function computePortfolioTotals() {
  const p = getCurPrice(), bar = getCurBar(), dt = bar ? bar.time : '';
  let equity = G.cash, unPnl = 0, totalOwnCap = 0, longVal = 0, shortVal = 0;

  if (G.book.cash) {
    const c = G.book.cash, mkt = p * c.qty * 1000, ent = c.avgPrice * c.qty * 1000;
    equity += mkt; longVal += mkt; totalOwnCap += c.ownCap;
    unPnl += (mkt - ent - c.entryFeeTax - calcFee(mkt) - mkt * G.taxRate);
  }
  if (G.book.margin) {
    const m = G.book.margin, mkt = p * m.qty * 1000, ent = m.avgPrice * m.qty * 1000, accInt = getMarginTotalInt(m, dt);
    equity += (mkt - m.loan - accInt); longVal += mkt; totalOwnCap += m.ownCap;
    unPnl += (mkt - ent - m.entryFeeTax - accInt - calcFee(mkt) - mkt * G.taxRate);
  }
  if (G.book.short) {
    const s = G.book.short, mkt = p * s.qty * 1000, ent = s.avgPrice * s.qty * 1000;
    equity += (s.ownCap + (ent - mkt)); shortVal += mkt; totalOwnCap += s.ownCap;
    unPnl += (ent - mkt - s.entryFeeTax - s.entryCredit - calcFee(mkt));
  }

  const netVal = longVal - shortVal, grossVal = longVal + shortVal;
  return { equity, unPnl, totalOwnCap, longVal, shortVal, netVal, grossVal, netLev: equity > 0 ? netVal / equity : 0, grossLev: equity > 0 ? grossVal / equity : 0 };
}

function stepDays(n) {
  if (!G.active || G.finished) return;
  let moved = 0;
  for (let s = 0; s < n; s++) {
    if (G.curIdx >= alignedStk.length - 1) {
      stopAuto();
      if (G.isInfinite) logEvent('📌 已推進至歷史資料最後一天，請點擊「🏁 結算看答案」進行結算。');
      else { finishRound(); return; }
      break;
    }
    if (!G.isInfinite && G.curIdx >= G.endIdx) { finishRound(); return; }

    syncTodayCondSnapshot();

    const prevClose = alignedStk[G.curIdx].close;
    G.curIdx++; moved++;
    const bar = alignedStk[G.curIdx];
    ensureTodayNavSnapshot();

    const limPct = 0.10 * (G.is2xEtf ? 2 : 1);
    const barPrices = [bar.open, bar.high, bar.low, bar.close].map(Number);
    const oneWord = barPrices.every(Number.isFinite) && (Math.max(...barPrices) - Math.min(...barPrices) <= 1e-3);
    const dailyChange = prevClose > 0 ? (bar.close / prevClose - 1) : 0;
    const lockedUp = oneWord && dailyChange >= limPct * 0.94;
    const lockedDown = oneWord && dailyChange <= -limPct * 0.94;

    if (G.marginCallDays >= 2 && (G.book.margin || G.book.short)) {
      if (G.book.margin && !lockedDown) executeFillClose('margin', G.book.margin.qty, bar.open, bar, '💀 維持率追繳逾期開盤斷頭');
      else if (G.book.margin && lockedDown) { const m = '⚠️ 一字跌停鎖死，融資賣出斷頭單無法成交；維持部位並於下一交易日重試。'; recordNavOp(m, 'warn'); logEvent(m); }
      if (G.book.short && !lockedUp) executeFillClose('short', G.book.short.qty, bar.open, bar, '💀 融券追繳逾期開盤回補');
      else if (G.book.short && lockedUp) { const m = '⚠️ 一字漲停鎖死，融券買進回補單無法成交；維持空單並於下一交易日重試。'; recordNavOp(m, 'warn'); logEvent(m); }
      const stillBlocked = (G.book.margin && lockedDown) || (G.book.short && lockedUp);
      G.marginCallDays = stillBlocked ? 2 : 0;
    }

    const orderedPending = [...G.pendingOrders.filter(o => o.action === 'close'), ...G.pendingOrders.filter(o => o.action === 'open')];
    const nextPending = [];
    for (const po of orderedPending) {
      const bm = BUCKET_META[po.bucket];
      const isBuySide = (po.action === 'open' && bm.dir === 'long') || (po.action === 'close' && bm.dir === 'short');
      if (po.action === 'close' && !G.book[po.bucket]) continue;

      let filled = false, execPx = null, tag = '';
      if (isBuySide && lockedUp) {
        if (po.tif === 'GTC') nextPending.push(po);
        else { const m = `⚠️ <b>一字漲停鎖死</b>：${bm.name} ${po.qty}張 ROD 失效`; recordNavOp(m, 'warn'); logEvent(m); }
        continue;
      }
      if (!isBuySide && lockedDown) {
        if (po.tif === 'GTC') nextPending.push(po);
        else { const m = `⚠️ <b>一字跌停鎖死</b>：${bm.name} ${po.qty}張 ROD 失效`; recordNavOp(m, 'warn'); logEvent(m); }
        continue;
      }

      if (po.orderType === 'mkt_open') { filled = true; execPx = bar.open; tag = '開盤市價'; }
      else if (po.orderType === 'limit') {
        if (isBuySide) {
          if (bar.open <= po.price) { filled = true; execPx = bar.open; tag = '開盤優價限價'; }
          else if (bar.low <= po.price) { filled = true; execPx = po.price; tag = '盤中限價'; }
        } else {
          if (bar.open >= po.price) { filled = true; execPx = bar.open; tag = '開盤優價限價'; }
          else if (bar.high >= po.price) { filled = true; execPx = po.price; tag = '盤中限價'; }
        }
      } else if (po.orderType === 'stop') {
        if (isBuySide) {
          if (bar.open >= po.price) { filled = true; execPx = bar.open; tag = '開盤突破觸價'; }
          else if (bar.high >= po.price) { filled = true; execPx = po.price; tag = '盤中突破觸價'; }
        } else {
          if (bar.open <= po.price) { filled = true; execPx = bar.open; tag = '開盤跌破觸價'; }
          else if (bar.low <= po.price) { filled = true; execPx = po.price; tag = '盤中跌破觸價'; }
        }
      }

      if (filled) {
        po.reserved = 0;
        G.pendingOrders = G.pendingOrders.filter(x => x.id !== po.id);
        if (po.action === 'open') executeFillOpen(po.bucket, po.qty, execPx, bar, tag);
        else executeFillClose(po.bucket, po.qty, execPx, bar, `${tag}平倉`);
      } else {
        if (po.tif === 'GTC') nextPending.push(po);
        else {
          const m = `⌛ ROD 未成交失效：${bm.name}${po.action==='open'?'進場':'平倉'} ${po.qty}張 @ ${fmtP(po.price)}`;
          recordNavOp(m, 'order'); logEvent(`${m}（圈存已釋放）`);
        }
      }
    }
    G.pendingOrders = nextPending;

    for (const k of ['cash', 'margin', 'short']) {
      const pos = G.book[k]; if (!pos) continue;
      pos.highSince = Math.max(pos.highSince, bar.high); pos.lowSince = Math.min(pos.lowSince, bar.low);
    }
    for (const co of G.condOrders) {
      const pos = G.book[co.bucket]; if (!pos) continue;
      if (co.type === 'trail') {
        co.triggerPrice = BUCKET_META[co.bucket].dir === 'long'
          ? Math.max(co.triggerPrice, pos.highSince * (1 - co.trailPct / 100))
          : Math.min(co.triggerPrice, pos.lowSince * (1 + co.trailPct / 100));
      }
    }
    for (const co of [...G.condOrders]) {
      const pos = G.book[co.bucket]; if (!pos) continue;
      const isLong = BUCKET_META[co.bucket].dir === 'long';
      if ((isLong && lockedDown) || (!isLong && lockedUp)) continue;
      let hit = false, execPx = co.triggerPrice;
      if (isLong) {
        if ((co.type === 'sl' || co.type === 'trail') && bar.low <= co.triggerPrice) { hit = true; execPx = Math.min(bar.open, co.triggerPrice); }
        else if (co.type === 'tp' && bar.high >= co.triggerPrice) { hit = true; execPx = Math.max(bar.open, co.triggerPrice); }
      } else {
        if ((co.type === 'sl' || co.type === 'trail') && bar.high >= co.triggerPrice) { hit = true; execPx = Math.max(bar.open, co.triggerPrice); }
        else if (co.type === 'tp' && bar.low <= co.triggerPrice) { hit = true; execPx = Math.min(bar.open, co.triggerPrice); }
      }
      if (hit) {
        G.condOrders = G.condOrders.filter(x => x.id !== co.id);
        const lbl = co.type === 'tp' ? '🎉 條件單停利' : (co.type === 'trail' ? '📐 移動停損觸發' : '🛑 條件單停損');
        executeFillClose(co.bucket, Math.min(co.qty, pos.qty), execPx, bar, lbl);
      }
    }

    const mr = computeMaintenanceRatio(bar.close);
    if (mr !== null && mr < 130) {
      G.marginCallDays++;
      const rem = Math.max(0, 2 - G.marginCallDays);
      const m = rem > 0
        ? `🚨 <b>追繳通知！</b>維持率 <b class="up-txt">${mr.toFixed(1)}%</b> (&lt;130%)，剩 ${rem} 日補救`
        : `🚨 <b>追繳逾期警告！</b>維持率連2日 &lt;130% (${mr.toFixed(1)}%)，次日開盤斷頭`;
      recordNavOp(m, 'warn'); logEvent(m);
    } else if (G.marginCallDays > 0) {
      const m = `✅ 整戶維持率回升至安全水位，解除追繳警報`;
      recordNavOp(m, 'warn'); logEvent(m);
      G.marginCallDays = 0;
    }

    const snap = ensureTodayNavSnapshot();
    syncTodayCondSnapshot();
    const { grossLev } = computePortfolioTotals();
    if (snap) G.mdd = Math.min(G.mdd, snap.dd);
    G.maxLev = Math.max(G.maxLev, grossLev);

    if (!G.isInfinite && G.curIdx >= G.endIdx) { finishRound(); return; }
    if (G.isInfinite && G.curIdx >= alignedStk.length - 1) {
      stopAuto();
      logEvent('📌 已推進至歷史資料最後一天，請點擊「🏁 結算看答案」進行結算。');
      break;
    }
  }
  if (moved > 0) {
    if (document.getElementById('inOrdType').value === 'mkt_open') document.getElementById('inOrdPx').value = getCurPrice().toFixed(2);
    renderBothCharts(moved, false);
    refreshHUD();
    renderTradeLog();
  }
}

function toggleAutoPlay() {
  if (autoTimer) { stopAuto(); return; }
  if (!G.active || G.finished) return;
  document.getElementById('btnAuto').textContent = '⏸ 暫停';
  autoTimer = setInterval(() => { if (!G.active || G.finished) { stopAuto(); return; } stepDays(1); }, 550);
}

function _opRowClass(cat) {
  if (cat === 'buy' || cat === 'short' || cat === 'close') return 'cat-fill';
  if (cat === 'cond') return 'cat-cond';
  if (cat === 'warn') return 'cat-warn';
  return 'cat-order';
}

function _isCondOrRiskDay(r) {
  return r.opCats.includes('cond') || r.opCats.includes('warn') ||
    r.ops.some(o => o.html.includes('條件單') || o.html.includes('移動停損'));
}
function _isFillDay(r) {
  return r.opCats.includes('buy') || r.opCats.includes('short') || r.opCats.includes('close');
}

function renderNavTable(filterMode) {
  navTableFilter = filterMode || navTableFilter;
  ['All','Ops','Cond','Fill'].forEach(k => {
    const el = document.getElementById('btnNav' + k);
    if (el) el.classList.toggle('active', navTableFilter === k.toLowerCase());
  });

  const tb = document.getElementById('navTblBody');
  if (!tb) return;
  let rows = G.navHistory;
  if (navTableFilter === 'ops') {
    rows = G.navHistory.filter(r => r.ops.length > 0 || r.dayNum === 0 || r.idx === G.curIdx);
  } else if (navTableFilter === 'cond') {
    rows = G.navHistory.filter(r => _isCondOrRiskDay(r));
  } else if (navTableFilter === 'fill') {
    rows = G.navHistory.filter(r => _isFillDay(r));
  }

  if (!rows.length) {
    tb.innerHTML = '<tr><td colspan="9" class="c" style="color:var(--muted);padding:12px;">此篩選條件下無對應紀錄</td></tr>';
    return;
  }

  tb.innerHTML = rows.slice().reverse().map(r => {
    const hasFill = _isFillDay(r), hasCondOnly = !hasFill && (r.opCats.includes('cond') || r.opCats.includes('order'));
    const trCls = hasFill ? 'has-op' : (hasCondOnly ? 'has-cond-only' : '');
    let opHtml = r.ops.length
      ? r.ops.map(o => `<div class="op-line ${_opRowClass(o.cat)}">${o.html}</div>`).join('')
      : '<span style="color:var(--muted)">—</span>';
    if (r.endConds && r.endConds.length && r.idx !== G.curIdx) {
      opHtml += `<div class="end-cond-note">🛡️ 收盤生效中：${r.endConds.join(' ｜ ')}</div>`;
    }
    const levTxt = Math.abs(r.netLev) < 0.01 ? '0.00x' : `${r.netLev>=0?'+':''}${r.netLev.toFixed(2)}x`;
    return `<tr class="${trCls}">
      <td class="c">${r.dayTag}</td><td class="c">${r.date}</td><td>${fmtP(r.close)}</td>
      <td><b>${fmtN(r.equity)}</b></td>
      <td class="${r.dailyRet>=0?'up-txt':'dn-txt'}">${r.dailyRet>=0?'+':''}${r.dailyRet.toFixed(2)}%</td>
      <td class="${r.cumRet>=0?'up-txt':'dn-txt'}">${r.cumRet>=0?'+':''}${r.cumRet.toFixed(2)}%</td>
      <td style="color:${r.dd<-10?UP:'#cbd5e1'}">${r.dd.toFixed(2)}%</td>
      <td class="c">${levTxt}</td>
      <td class="l" style="min-width:290px;max-width:440px;white-space:normal;">${opHtml}</td>
    </tr>`;
  }).join('');
}

function renderEquityCurveChart() {
  const el = document.getElementById('eqChartEl');
  if (!el || !G.navHistory.length) return;
  if (eqChart) { try { eqChart.remove(); } catch (_) {} eqChart = null; }

  eqChart = LightweightCharts.createChart(el, {
    width: el.clientWidth, height: 285,
    layout: { background: { color: '#000000' }, textColor: '#9a9aa6', fontSize: 11 },
    grid: { vertLines: { color: 'rgba(255,255,255,.04)' }, horzLines: { color: 'rgba(255,255,255,.05)' } },
    crosshair: { mode: 0 },
    rightPriceScale: { borderColor: '#241c33', scaleMargins: { top: 0.24, bottom: 0.12 } },
    timeScale: { borderColor: '#241c33', rightOffset: 3 }
  });

  const eqSer = eqChart.addAreaSeries({
    lineColor: '#60a5fa', topColor: 'rgba(96,165,250,.32)', bottomColor: 'rgba(96,165,250,.02)',
    lineWidth: 2.5, priceLineVisible: true, lastValueVisible: true
  });
  const bhSer = eqChart.addLineSeries({
    color: 'rgba(203,213,225,.55)', lineWidth: 1.5, lineStyle: 2,
    priceLineVisible: false, lastValueVisible: true, title: '標的B&H'
  });

  eqSer.setData(G.navHistory.map(r => ({ time: r.date, value: Math.round(r.equity) })));
  bhSer.setData(G.navHistory.map(r => ({ time: r.date, value: Math.round(r.bhEquity) })));
  eqSer.createPriceLine({ price: G.initCap, color: 'rgba(255,200,61,.45)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: '初始本金' });

  const eqMarkers = [];
  for (const r of G.navHistory) {
    if (!r.ops.length) continue;
    const hasBuy = r.opCats.includes('buy'), hasShort = r.opCats.includes('short'), hasClose = r.opCats.includes('close');
    const hasCond = r.opCats.includes('cond'), hasOrd = r.opCats.includes('order'), hasWarn = r.opCats.includes('warn');
    const condSuffix = hasCond ? '+📌' : '';

    if (hasClose && !hasBuy && !hasShort) {
      eqMarkers.push({ time: r.date, position: 'aboveBar', color: GOLD, shape: 'circle', text: `平${condSuffix}` });
    } else if (hasBuy) {
      eqMarkers.push({ time: r.date, position: 'belowBar', color: UP, shape: 'arrowUp', text: `${hasClose ? '調倉' : '買'}${condSuffix}` });
    } else if (hasShort) {
      eqMarkers.push({ time: r.date, position: 'aboveBar', color: '#38bdf8', shape: 'arrowDown', text: `${hasClose ? '調倉' : '空'}${condSuffix}` });
    } else if (hasCond) {
      eqMarkers.push({ time: r.date, position: 'aboveBar', color: '#a78bfa', shape: 'square', text: '📌條件' });
    } else if (hasWarn) {
      eqMarkers.push({ time: r.date, position: 'aboveBar', color: UP, shape: 'circle', text: '🚨警示' });
    } else if (hasOrd) {
      eqMarkers.push({ time: r.date, position: 'belowBar', color: '#38bdf8', shape: 'circle', text: '📥掛單' });
    }
  }
  eqSer.setMarkers(eqMarkers);
  eqChart.timeScale().fitContent();

  const byDate = new Map(G.navHistory.map(r => [r.date, r]));
  const lg = document.getElementById('eqLegend');
  const showEq = (t) => {
    const r = (t && byDate.has(t)) ? byDate.get(t) : G.navHistory[G.navHistory.length - 1];
    if (!r || !lg) return;
    const rc = r.cumRet >= 0 ? UP : DN;
    let extraLines = '';
    if (r.ops.length) {
      const shown = r.ops.slice(0, 4).map(o => `<div style="margin-top:1px;">• ${o.html}</div>`).join('');
      const more = r.ops.length > 4 ? `<div style="color:var(--muted);">…另有 ${r.ops.length - 4} 筆異動（見下方淨值表）</div>` : '';
      extraLines += `<div style="margin-top:3px;color:#f8fafc;">${shown}${more}</div>`;
    }
    if (r.endConds && r.endConds.length && r.idx !== G.curIdx) {
      extraLines += `<div style="margin-top:2px;color:#c4b5fd;font-weight:700;">🛡️ 收盤有效條件單：${r.endConds.join(' ｜ ')}</div>`;
    }
    lg.innerHTML =
      `<b style="color:#fff">${r.date} (${r.dayTag})</b> 總權益 <b style="color:#60a5fa">$${fmtN(r.equity)}</b> ` +
      `<span style="color:${rc}">(${r.cumRet>=0?'+':''}${r.cumRet.toFixed(2)}%)</span> ｜ 回撤 <b>${r.dd.toFixed(2)}%</b> ｜ 槓桿 <b>${r.netLev>=0?'+':''}${r.netLev.toFixed(2)}x</b> ｜ 標的B&H $${fmtN(r.bhEquity)}${extraLines}`;
  };
  eqChart.subscribeCrosshairMove(p => showEq(typeof p.time === 'string' ? p.time : null));
  showEq(null);
}

function finishRound() {
  stopAuto(); hideCloseModal(); hideRebalModal(); setDrawTool(null);
  if (!G.active || G.finished) return;
  G.pendingOrders = []; G.condOrders = [];
  const bar = getCurBar();
  for (const k of ['margin', 'cash', 'short']) if (G.book[k]) executeFillClose(k, G.book[k].qty, bar.close, bar, '🏁 回合結束結算');
  const finalSnap = ensureTodayNavSnapshot();
  if (finalSnap) G.mdd = Math.min(G.mdd, finalSnap.dd);

  G.finished = true;
  renderBothCharts(0, false); refreshHUD(); renderTradeLog(); renderEventFeed();

  const { equity } = computePortfolioTotals();
  const netProfit = equity - G.initCap, totRet = (equity / G.initCap - 1) * 100;
  const stkBh = (alignedStk[G.curIdx].close / alignedStk[G.startIdx].close - 1) * 100;
  const idxBh = (alignedIdx[G.curIdx].close / alignedIdx[G.startIdx].close - 1) * 100;
  const alpha = totRet - stkBh, daysPlayed = Math.max(1, G.curIdx - G.startIdx);

  const nTr = G.trades.length, wins = G.trades.filter(t => t.netPnl > 0), losses = G.trades.filter(t => t.netPnl <= 0);
  const wrStr = nTr ? `${(wins.length / nTr * 100).toFixed(1)}%` : '—';
  const grossWin = wins.reduce((s, t) => s + t.netPnl, 0), grossLoss = Math.abs(losses.reduce((s, t) => s + t.netPnl, 0));
  const pfStr = grossLoss > 0 ? (grossWin / grossLoss).toFixed(2) : (grossWin > 0 ? '∞' : '—');
  const avgWin = wins.length ? (grossWin / wins.length) : 0, avgLoss = losses.length ? (grossLoss / losses.length) : 0;
  const rrStr = (avgWin > 0 && avgLoss > 0) ? (avgWin / avgLoss).toFixed(2) : (avgWin > 0 ? '∞' : '—');
  const expVal = nTr ? (G.trades.reduce((s, t) => s + t.netPnl, 0) / nTr) : 0;
  const avgHold = nTr ? (G.trades.reduce((s, t) => s + (t.holdDays || 1), 0) / nTr) : 0;

  const dRets = G.navHistory.slice(1).map(r => r.dailyRet / 100.0);
  let sharpeStr = '—';
  if (dRets.length >= 2) {
    const meanR = dRets.reduce((a, b) => a + b, 0) / dRets.length;
    const sdR = Math.sqrt(dRets.reduce((a, b) => a + (b - meanR) ** 2, 0) / (dRets.length - 1));
    sharpeStr = sdR > 1e-8 ? ((meanR / sdR) * Math.sqrt(252)).toFixed(2) : '—';
  }
  const annRet = (Math.pow(Math.max(0.01, equity / G.initCap), 252 / daysPlayed) - 1) * 100;
  const calmarStr = Math.abs(G.mdd) > 0.01 ? (annRet / Math.abs(G.mdd)).toFixed(2) : '—';
  const totCost = G.totalFeeTax + G.totalCreditCost;
  const rank = (totRet >= 15 || alpha >= 10) ? 'S' : ((totRet >= 5 || alpha >= 3) ? 'A' : (totRet >= 0 ? 'B' : (totRet >= -8 ? 'C' : 'D')));

  const cntOps = G.navHistory.filter(r => r.ops.length > 0).length;
  const cntCond = G.navHistory.filter(r => _isCondOrRiskDay(r)).length;
  const cntFill = G.navHistory.filter(r => _isFillDay(r)).length;

  const rb = document.getElementById('resultBanner');
  rb.style.display = 'block';
  rb.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div style="display:flex;align-items:center;gap:14px;">
        <div class="rank-badge">${rank}</div>
        <div>
          <div style="font-size:1.1rem;font-weight:900;color:var(--gold);">
            🏁 本局交易績效分析：${rawStkName}（${alignedStk[G.startIdx].time} ～ ${alignedStk[G.curIdx].time}，共 ${daysPlayed} 交易日）
          </div>
          <div style="font-size:.84rem;color:#cbd5e1;margin-top:2px;">
            標的同期 B&H：<b>${stkBh>=0?'+':''}${stkBh.toFixed(2)}%</b> ｜ 大盤同期：<b>${idxBh>=0?'+':''}${idxBh.toFixed(2)}%</b> ｜ 期末淨值：<b>$${fmtN(equity)}</b>
          </div>
        </div>
      </div>
      <button class="pill-btn gold" onclick="startNewRound()">🎲 再來一局</button>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-lbl">總報酬率</div><div class="kpi-val ${totRet>=0?'up-txt':'dn-txt'}">${totRet>=0?'+':''}${totRet.toFixed(2)}%</div><div class="kpi-sub">淨損益 ${netProfit>=0?'+':''}${fmtN(netProfit)} 元</div></div>
      <div class="kpi-card"><div class="kpi-lbl">最大回撤 (MDD)</div><div class="kpi-val ${G.mdd<-10?'up-txt':''}">${G.mdd.toFixed(2)}%</div><div class="kpi-sub">Calmar 比率：${calmarStr}</div></div>
      <div class="kpi-card"><div class="kpi-lbl">Profit Factor</div><div class="kpi-val" style="color:var(--gold);">${pfStr}</div><div class="kpi-sub">總賺 ${fmtN(grossWin)} / 總賠 ${fmtN(grossLoss)}</div></div>
      <div class="kpi-card"><div class="kpi-lbl">平均盈虧比</div><div class="kpi-val">${rrStr}</div><div class="kpi-sub">均賺 ${fmtN(avgWin)} / 均賠 ${fmtN(avgLoss)}</div></div>
      <div class="kpi-card"><div class="kpi-lbl">勝率 (Win Rate)</div><div class="kpi-val">${wrStr}</div><div class="kpi-sub">共 ${nTr} 筆（${wins.length}勝 / ${losses.length}敗）</div></div>
      <div class="kpi-card"><div class="kpi-lbl">超額報酬 (Alpha)</div><div class="kpi-val ${alpha>=0?'up-txt':'dn-txt'}">${alpha>=0?'+':''}${alpha.toFixed(2)}%</div><div class="kpi-sub">對比標的買進持有</div></div>
      <div class="kpi-card"><div class="kpi-lbl">夏普比率 (Sharpe)</div><div class="kpi-val">${sharpeStr}</div><div class="kpi-sub">年化報酬約 ${annRet>=0?'+':''}${annRet.toFixed(1)}%</div></div>
      <div class="kpi-card"><div class="kpi-lbl">單筆期望值</div><div class="kpi-val ${expVal>=0?'up-txt':'dn-txt'}">${expVal>=0?'+':''}${fmtN(expVal)}</div><div class="kpi-sub">平均持有 ${avgHold.toFixed(1)} 交易日</div></div>
      <div class="kpi-card"><div class="kpi-lbl">最高使用槓桿</div><div class="kpi-val" style="color:${G.maxLev>1.8?UP:GOLD}">${G.maxLev.toFixed(2)}x</div><div class="kpi-sub">風險曝險峰值</div></div>
      <div class="kpi-card"><div class="kpi-lbl">累計稅費 ＋ 信用息</div><div class="kpi-val">${fmtN(totCost)} 元</div><div class="kpi-sub">佔本金 ${(totCost/G.initCap*100).toFixed(2)}%</div></div>
    </div>

    <div class="eq-chart-wrap">
      <div class="eq-chart-head">
        <span>📈 資產淨值曲線（藍線＝你的淨值｜灰虛線＝標的 B&amp;H｜箭頭／圓點＝成交｜紫方塊＝📌條件單異動）</span>
        <span style="font-size:.75rem;color:var(--muted);">滑鼠移至曲線可逐日檢視淨值、成交與條件單調整紀錄</span>
      </div>
      <div class="eq-lg" id="eqLegend"></div>
      <div id="eqChartEl" style="width:100%;height:285px;"></div>
    </div>

    <div class="nav-tbl-wrap">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:4px;">
        <span style="font-size:.85rem;font-weight:800;color:var(--gold);">📊 每日淨值、委託與條件單完整復盤表</span>
        <div class="grp">
          <button class="pill-btn sm active" id="btnNavAll" onclick="renderNavTable('all')">全部交易日 (${G.navHistory.length})</button>
          <button class="pill-btn sm" id="btnNavOps" onclick="renderNavTable('ops')">全部異動日 (${cntOps})</button>
          <button class="pill-btn sm" id="btnNavCond" onclick="renderNavTable('cond')">📌 條件單／風控日 (${cntCond})</button>
          <button class="pill-btn sm" id="btnNavFill" onclick="renderNavTable('fill')">⚡ 僅成交日 (${cntFill})</button>
        </div>
      </div>
      <div style="overflow-x:auto;max-height:280px;">
        <table>
          <thead>
            <tr>
              <th class="c">天數</th><th class="c">日期</th><th>標的收盤</th><th>帳戶淨值(元)</th>
              <th>日報酬%</th><th>累計報酬%</th><th>回撤%</th><th class="c">槓桿率</th><th class="l">當日成交、委託與條件單異動（含收盤有效條件單）</th>
            </tr>
          </thead>
          <tbody id="navTblBody"></tbody>
        </table>
      </div>
    </div>`;

  renderNavTable('ops');
  requestAnimationFrame(() => renderEquityCurveChart());
  rb.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderPendingBox() {
  const el = document.getElementById('pendingBox');
  if (!G.pendingOrders.length) {
    el.innerHTML = '<div style="color:var(--muted);text-align:center;">目前無待成交委託單（送出委託後按「▶ 下一天」或空白鍵撮合）</div>';
    return;
  }
  el.innerHTML = G.pendingOrders.map(o => {
    const bm = BUCKET_META[o.bucket];
    const act = o.action === 'open' ? (bm.dir === 'long' ? '買進' : '放空') : '平倉';
    const pxStr = o.orderType === 'mkt_open' ? '次日開盤市價' : `${o.orderType==='stop'?'觸價':'限價'} ${fmtP(o.price)} (${o.tif})`;
    const resTxt = o.reserved > 0 ? `｜圈存 ${fmtN(o.reserved)}` : '';
    return `<div class="cond-row"><span>📥 <b>${bm.icon} ${bm.name}${act} ${o.qty}張</b>｜${pxStr}${resTxt}</span><button class="pill-btn sm" onclick="cancelPendingOrder(${o.id})">撤單</button></div>`;
  }).join('');
}

function refreshHUD() {
  const { equity, unPnl, totalOwnCap, longVal, shortVal, netVal, grossVal, netLev, grossLev } = computePortfolioTotals();
  const totRet = (equity / G.initCap - 1) * 100, freeCash = getFreeCash(), reserved = getReservedCash();

  document.getElementById('hudEq').textContent = fmtN(equity);
  document.getElementById('hudRet').innerHTML = `總報酬 <b class="${totRet>=0?'up-txt':'dn-txt'}">${totRet>=0?'+':''}${totRet.toFixed(2)}%</b>`;
  document.getElementById('hudEqCard').className = `hud-card ${totRet>=0?'up':'dn'}`;

  document.getElementById('hudCash').textContent = fmtN(freeCash);
  const capUse = Math.max(0, Math.min(100, (1 - freeCash / Math.max(1, equity)) * 100));
  document.getElementById('hudCapUse').textContent = reserved > 0 ? `圈存 ${fmtN(reserved)} 元｜使用率 ${capUse.toFixed(1)}%` : `資金使用率 ${capUse.toFixed(1)}%`;

  const parts = [];
  if (G.book.cash) parts.push(`現${G.book.cash.qty}`);
  if (G.book.margin) parts.push(`融${G.book.margin.qty}`);
  if (G.book.short) parts.push(`券${G.book.short.qty}`);
  if (parts.length) {
    const unPct = totalOwnCap > 0 ? (unPnl / totalOwnCap * 100) : 0;
    document.getElementById('hudPos').textContent = parts.join(' / ') + ' 張';
    document.getElementById('hudUnpnl').innerHTML = `未實現 <b class="${unPnl>=0?'up-txt':'dn-txt'}">${fmtN(unPnl)} (${unPct>=0?'+':''}${unPct.toFixed(2)}%)</b>`;
    document.getElementById('hudPosCard').className = `hud-card ${unPnl>=0?'up':'dn'}`;
    document.getElementById('btnClose').disabled = G.finished;
  } else {
    document.getElementById('hudPos').textContent = '空手';
    document.getElementById('hudUnpnl').textContent = '等待進場機會';
    document.getElementById('hudPosCard').className = 'hud-card';
    document.getElementById('btnClose').disabled = true;
  }

  const levEl = document.getElementById('hudLev'), levSub = document.getElementById('hudLevSub'), levCard = document.getElementById('hudLevCard');
  if (grossVal <= 0) {
    levEl.textContent = '0.00x 空手'; levEl.style.color = '#ffffff'; levSub.textContent = '總曝險 0 元'; levCard.className = 'hud-card';
  } else if (longVal > 0 && shortVal > 0) {
    levEl.textContent = `${netLev >= 0 ? '+' : ''}${netLev.toFixed(2)}x ${netLev >= 0 ? '淨多' : '淨空'}`;
    levEl.style.color = GOLD; levSub.textContent = `總槓桿 ${grossLev.toFixed(2)}x｜多${(longVal/1e4).toFixed(0)}萬/空${(shortVal/1e4).toFixed(0)}萬`; levCard.className = 'hud-card';
  } else if (netLev > 0) {
    levEl.textContent = `+${netLev.toFixed(2)}x 做多`; levEl.style.color = UP; levSub.textContent = `多頭曝險 ${fmtN(longVal)} 元`; levCard.className = 'hud-card up';
  } else {
    levEl.textContent = `${netLev.toFixed(2)}x 放空`; levEl.style.color = '#38bdf8'; levSub.textContent = `空頭曝險 ${fmtN(shortVal)} 元`; levCard.className = 'hud-card short';
  }

  const mr = computeMaintenanceRatio(getCurPrice()), mf = document.getElementById('maintFill'), mv = document.getElementById('maintVal');
  if (mr !== null) {
    mv.textContent = `整戶維持率 ${mr.toFixed(1)}% ${G.marginCallDays > 0 ? `【追繳中 D${G.marginCallDays}/2】` : ''}`;
    mv.style.color = mr < 140 ? UP : (mr < 155 ? GOLD : '#86efac');
    mf.style.width = `${Math.max(5, Math.min(100, (mr - 120) / 80 * 100))}%`;
    mf.className = `maint-fill ${mr < 140 ? 'danger' : (mr < 155 ? 'warn' : '')}`;
  } else if (G.book.cash) {
    mv.textContent = '純現股持倉（無追繳風險）'; mv.style.color = '#86efac'; mf.style.width = '100%'; mf.className = 'maint-fill';
  } else {
    mv.textContent = '無信用部位（安全）'; mv.style.color = '#86efac'; mf.style.width = '100%'; mf.className = 'maint-fill';
  }

  document.getElementById('sltpStatus').textContent = `委託 ${G.pendingOrders.length}｜條件單 ${G.condOrders.length}`;
  document.getElementById('hudCost').textContent = `${fmtN(G.totalFeeTax + G.totalCreditCost)} 元`;
  const elapsed = G.curIdx - G.startIdx;
  document.getElementById('hudDay').textContent = G.isInfinite ? `Day ${elapsed} / ∞` : `Day ${elapsed} / ${G.roundLen}`;
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  document.getElementById('hudDateMask').textContent = blind ? '日期盲測隱藏中' : (alignedStk[G.curIdx] ? alignedStk[G.curIdx].time : '');

  renderPendingBox();
  updateEstCost();
  refreshCloseModal();
}

function renderTradeLog() {
  const tb = document.getElementById('logBody');
  if (!G.trades.length) { tb.innerHTML = '<tr><td colspan="11" class="c" style="color:var(--muted);padding:12px;">尚無平倉紀錄</td></tr>'; return; }
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  tb.innerHTML = G.trades.slice().reverse().map(t => `<tr><td class="c">#${t.no}</td><td class="c">${t.mode}</td><td class="c">${blind ? t.entryDay : t.entryDate}</td><td>${fmtP(t.entryPrice)}</td><td class="c">${blind ? t.exitDay : t.exitDate}</td><td>${fmtP(t.exitPrice)}</td><td>${t.qty}</td><td>${fmtN(t.cost)}</td><td class="${t.retPct>=0?'up-txt':'dn-txt'}">${t.retPct>=0?'+':''}${t.retPct.toFixed(2)}%</td><td class="${t.netPnl>=0?'up-txt':'dn-txt'}">${fmtN(t.netPnl)}</td><td class="c">${t.reason}</td></tr>`).join('');
}

document.getElementById('inIdxFile').addEventListener('change', async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try {
    const res = await parseFileToBars(f); rawIdxBars = res.bars; rawIdxName = res.name;
    idxIsAmount = res.bars.some(b => b.volume >= 1e9);
    document.getElementById('lblIdxFile').className = 'file-lbl ok';
    document.getElementById('lblIdxFile').firstChild.textContent = `📈 大盤：${res.name} (${res.bars.length}日)`;
    if (rawStkBars.length) { alignDatasets(); startNewRound(); }
  } catch (err) { alert('大盤檔解析失敗：' + err.message); }
});
document.getElementById('inStkFile').addEventListener('change', async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try {
    const res = await parseFileToBars(f); rawStkBars = res.bars; rawStkName = res.name;
    document.getElementById('lblStkFile').className = 'file-lbl ok';
    document.getElementById('lblStkFile').firstChild.textContent = `🎯 標的：${res.name} (${res.bars.length}日)`;
    if (rawIdxBars.length) { alignDatasets(); startNewRound(); }
  } catch (err) { alert('標的檔解析失敗：' + err.message); }
});

window.addEventListener('keydown', (e) => {
  if (['INPUT','SELECT','TEXTAREA'].includes(document.activeElement.tagName)) return;
  if (e.code === 'Space') { e.preventDefault(); stepDays(1); }
  else if (e.key === 'b' || e.key === 'B') submitEntryOrder('long');
  else if (e.key === 's' || e.key === 'S') submitEntryOrder('short');
  else if (e.key === 'c' || e.key === 'C') openCloseModal();
  else if (e.key === 'l' || e.key === 'L') openRebalModal();
  else if (e.key === 'Escape') { setDrawTool(null); hideCloseModal(); hideRebalModal(); }
});

window.addEventListener('DOMContentLoaded', () => {
  initCharts();
  makeDraggable('closeModal', 'closeModalHead');
  makeDraggable('rebalModal', 'rebalModalHead');
  loadBuiltInData();
});
</script>
</body>
</html>"""

def _df_to_game_bars(df):
    if df is None or df.empty:
        return []
    d = _normalize_daily_frame(df)
    out = []
    for idx, r in d.iterrows():
        dt = pd.Timestamp(idx).strftime("%Y-%m-%d")
        c = float(r["Close"])
        if pd.isna(c) or c <= 0:
            continue
        o = float(r["Open"]) if pd.notna(r["Open"]) else c
        h = float(r["High"]) if pd.notna(r["High"]) else max(o, c)
        l = float(r["Low"]) if pd.notna(r["Low"]) else min(o, c)
        v = float(r["Volume"]) if ("Volume" in r and pd.notna(r["Volume"])) else 0.0
        out.append({"time": dt, "open": round(o, 2), "high": round(h, 2), "low": round(l, 2), "close": round(c, 2), "volume": round(v, 2)})
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _load_practice_taiex_df(period="max"):
    idx_df = load_taiex_daily_verified(period=period).copy()
    if idx_df.empty:
        return idx_df, True

    yf_df = load_daily(INDEX_TICKER, period=period).copy()
    has_twse_amt = bool((idx_df["Volume"] > 0).any())

    if not yf_df.empty and "Volume" in yf_df.columns:
        yidx = pd.DatetimeIndex(yf_df.index)
        if yidx.tz is not None:
            yidx = yidx.tz_convert(TZ).tz_localize(None)
        yf_df.index = yidx.normalize()
        yf_df = yf_df[~yf_df.index.duplicated(keep="last")]
        yf_vol = yf_df["Volume"].reindex(idx_df.index).fillna(0.0).astype(float)

        overlap = (idx_df["Volume"] > 0) & (yf_vol > 0)
        if overlap.any():
            scale = float((idx_df.loc[overlap, "Volume"] / yf_vol.loc[overlap]).median())
        else:
            scale = 1.0

        missing_mask = (idx_df["Volume"] <= 0) & (yf_vol > 0)
        if missing_mask.any():
            idx_df.loc[missing_mask, "Volume"] = yf_vol.loc[missing_mask] * scale

    pos_vol = idx_df["Volume"].where(idx_df["Volume"] > 0)
    if pos_vol.notna().any():
        med5 = pos_vol.rolling(5, min_periods=1).median()
        idx_df["Volume"] = pos_vol.fillna(med5).bfill().ffill().fillna(0.0)

    is_amount = has_twse_amt and float(idx_df["Volume"].max()) >= 1e9
    return idx_df, is_amount

def practice_page():
    with st.container(key="vote_card"):
        with st.spinner("準備大盤與練習標的歷史 K 線…"):
            idx_df, idx_is_amt = _load_practice_taiex_df(period="max")
            stk_df = load_daily(SYM, period="max")
        init_payload = {
            "idxName": "加權指數 (^TWII)",
            "stkName": f"00631L ({SYM})",
            "idxIsAmount": idx_is_amt,
            "idx": _df_to_game_bars(idx_df),
            "stk": _df_to_game_bars(stk_df),
        }
        html_out = PRACTICE_GAME_HTML.replace("__INIT_DATA__", json.dumps(init_payload, ensure_ascii=False))
        components.html(html_out, height=1360, scrolling=True)

# ───────────────────────── 頂部導覽列與主程式入口 ─────────────────────────
with st.container(key="nav"):
    nl, nr = st.columns([5.2, 4.8], vertical_alignment="center")
    nl.markdown(
        '<div class="brand-wrap">'
        '<div class="brand-title">📈 破產後重生之我要靠量化交易發財</div>'
        '<div class="brand-sub">QUANTITATIVE TRADING WORKSTATION</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    with nr:
        page = pick("導覽", ["大盤", "策略", "匯率", "探探", "練習"], "nav_page")

with st.container(key="body"):
    if page == "大盤":
        market_page()
    elif page == "策略":
        strategy_page()
    elif page == "匯率":
        fx_page()
    elif page == "探探":
        tantan_page()
    elif page == "練習":
        practice_page()
