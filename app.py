import os, io, csv, json, time, re, math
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

# ───────────────────────── 系統設定與白名單設定 ─────────────────────────
INDEX_TICKER = "^TWII"
ETF_TICKER = "00631L.TW"
FX_TICKER = "TWD=X"
SYM = ETF_TICKER
MAX_ARCHIVE_DAYS = 5
MAX_NEWS_COUNT = 10                              # 網站新聞擷取數量為 10 則

NEWS_WHITELIST = [
    {"name": "中央社",   "domain": "cna.com.tw",       "lang": "zh", "paywall": False},
    {"name": "經濟日報", "domain": "money.udn.com",    "lang": "zh", "paywall": False},
    {"name": "工商時報", "domain": "ctee.com.tw",      "lang": "zh", "paywall": False},
    {"name": "鉅亨網",   "domain": "cnyes.com",        "lang": "zh", "paywall": False},
    {"name": "Reuters",  "domain": "reuters.com",      "lang": "en", "paywall": False},
    {"name": "CNBC",     "domain": "cnbc.com",         "lang": "en", "paywall": False},
    {"name": "Bloomberg","domain": "bloomberg.com",    "lang": "en", "paywall": True},
    {"name": "WSJ",      "domain": "wsj.com",          "lang": "en", "paywall": True},
    {"name": "FT",       "domain": "ft.com",           "lang": "en", "paywall": True},
]
NEWS_BLACKLIST = [
    "ptt.cc", "dcard.tw", "kknews.cc", "mobile01.com", "facebook.com",
    "youtube.com", "threads.net", "cmoney.tw", "medium.com"
]

NEWS_NOISE_PATTERNS = [
    r"盤中速報", r"盤中漲跌停", r"營收速報", r"領漲跌產業", r"大宗交易",
    r"股東會", r"除權息", r"除息日", r"申報轉讓", r"公告本公司",
    r"現增", r"可轉債定價", r"注意股", r"處置股",
]

# 0050（元大台灣50）核心成分股清單（供法說會專區精準比對）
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

# ───────────────────────── 全域樣式（高對比字體） ─────────────────────────
st.markdown("""<style>
header[data-testid=stHeader],footer,#MainMenu{display:none}
.stApp{background:linear-gradient(135deg,#f8c8e6 0%,#dcb8fb 52%,#b9a6f7 100%);background-attachment:fixed}
.block-container{padding:0!important;max-width:100%!important;overflow-x:hidden}
.st-key-nav{background:#0b0b0e;padding:0 1.5rem!important;min-height:64px;display:flex;flex-direction:column;justify-content:center;
  border-bottom:1px solid #26262d;box-shadow:0 4px 24px rgba(60,20,100,.35)}
.st-key-nav [data-testid=stHorizontalBlock]{align-items:center!important;gap:1rem}
.st-key-nav [data-testid=stColumn]{display:flex;align-items:center;min-height:64px}
.st-key-nav [data-testid=stColumn]:last-child{justify-content:flex-end}
.st-key-nav [data-testid=stColumn]>div{width:100%}
.st-key-nav [data-testid=stElementContainer],.st-key-nav [data-testid=stMarkdownContainer]{margin:0!important;padding:0!important}
.st-key-nav [data-testid=stMarkdownContainer]{display:flex;align-items:center}
.st-key-nav h1{color:#FFC83D;font-size:1.35rem;font-weight:800;letter-spacing:.05em;margin:0!important;padding:0!important;line-height:1.4!important}
.st-key-body{padding:.8rem 1.2rem 1.2rem}
.st-key-chart_card,.st-key-chart_card_s,.st-key-chart_card_fx{background:#000;border-radius:18px;padding:.8rem 1rem .6rem;box-shadow:0 10px 30px rgba(70,30,120,.3)}
.st-key-flow_card,.st-key-fx_flow_card,.st-key-strat_card,.st-key-trade_card,.st-key-vote_card{background:#15111c;border-radius:18px;padding:1rem 1.3rem;color:#ffffff;box-shadow:0 10px 30px rgba(70,30,120,.25)}
.st-key-chart_card iframe,.st-key-chart_card_s iframe,.st-key-chart_card_fx iframe,.st-key-flow_card iframe,.st-key-fx_flow_card iframe,.st-key-vote_card iframe{border-radius:12px;display:block}

/* 標題與副標題高對比顯示 */
.ttl{color:#fff;font-size:1.1rem;font-weight:800}.ttl span{color:#d0cde0;font-size:.88rem;margin-left:.45rem;font-weight:600}
.fl-h{color:#fff;font-size:1.18rem;font-weight:800;margin-bottom:.5rem}
.fl-h small{color:#e2dff0!important;font-weight:500;margin-left:.6rem;font-size:.92rem}

/* 強制深色卡片內所有表單標籤為亮金粗體 */
.st-key-vote_card [data-testid=stWidgetLabel],
.st-key-vote_card [data-testid=stWidgetLabel] p,
.st-key-vote_card label p,
.st-key-strat_card [data-testid=stWidgetLabel],
.st-key-strat_card [data-testid=stWidgetLabel] p,
.st-key-strat_card label p{
  color:#FFC83D!important;
  font-size:.98rem!important;
  font-weight:800!important;
  opacity:1!important;
}

/* 數字輸入框、文字輸入框與下拉選單：徹底鎖定深色底＋純白粗體字 */
.st-key-vote_card [data-baseweb=input],
.st-key-vote_card [data-baseweb=base-input],
.st-key-strat_card [data-baseweb=input],
.st-key-strat_card [data-baseweb=base-input],
.st-key-vote_card [data-testid=stNumberInputContainer],
.st-key-strat_card [data-testid=stNumberInputContainer]{
  background-color:#282138!important;
  border:1px solid #584b78!important;
  border-radius:8px!important;
}
.st-key-vote_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.st-key-strat_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.st-key-vote_card [data-baseweb="select"] > div,
.st-key-strat_card [data-baseweb="select"] > div{
  background-color:#282138!important;
  border:1px solid #584b78!important;
  border-radius:8px!important;
  color:#ffffff!important;
}
.st-key-vote_card [data-baseweb="select"] *,
.st-key-strat_card [data-baseweb="select"] *{
  background-color:transparent!important;
  color:#ffffff!important;
  -webkit-text-fill-color:#ffffff!important;
  font-weight:800!important;
}
.st-key-vote_card [data-baseweb="select"] svg,
.st-key-strat_card [data-baseweb="select"] svg{
  fill:#FFC83D!important;
}
div[data-baseweb="popover"] ul[role="listbox"]{
  background-color:#1e1927!important;
  border:1px solid #584b78!important;
}
div[data-baseweb="popover"] li[role="option"]{
  background-color:#1e1927!important;
  color:#ffffff!important;
  font-weight:700!important;
}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[role="option"][aria-selected="true"]{
  background-color:#352c4a!important;
  color:#FFC83D!important;
}
.st-key-vote_card input,
.st-key-strat_card input{
  background-color:transparent!important;
  color:#ffffff!important;
  -webkit-text-fill-color:#ffffff!important;
  caret-color:#FFC83D!important;
  font-weight:800!important;
  font-size:1rem!important;
  opacity:1!important;
}
.st-key-vote_card button[data-testid=stNumberInputStepUp],
.st-key-vote_card button[data-testid=stNumberInputStepDown],
.st-key-strat_card button[data-testid=stNumberInputStepUp],
.st-key-strat_card button[data-testid=stNumberInputStepDown]{
  background-color:#352c4a!important;
  color:#ffffff!important;
  border-color:#584b78!important;
}
.st-key-vote_card button[data-testid=stNumberInputStepUp] svg,
.st-key-vote_card button[data-testid=stNumberInputStepDown] svg,
.st-key-strat_card button[data-testid=stNumberInputStepUp] svg,
.st-key-strat_card button[data-testid=stNumberInputStepDown] svg{
  fill:#ffffff!important;
}
.st-key-vote_card button[data-testid=stNumberInputStepUp]:hover,
.st-key-vote_card button[data-testid=stNumberInputStepDown]:hover,
.st-key-strat_card button[data-testid=stNumberInputStepUp]:hover,
.st-key-strat_card button[data-testid=stNumberInputStepDown]:hover{
  background-color:#4b3f66!important;
  color:#FFC83D!important;
}

/* Expander 摺疊列標題與邊框高對比 */
.st-key-vote_card [data-testid=stExpander],
.st-key-strat_card [data-testid=stExpander]{
  background:#1e1927!important;
  border:1px solid #4b3f66!important;
  border-radius:12px!important;
}
.st-key-vote_card [data-testid=stExpander] summary p,
.st-key-strat_card [data-testid=stExpander] summary p{
  color:#ffffff!important;
  font-size:.98rem!important;
  font-weight:700!important;
}
.st-key-vote_card [data-testid=stExpander] summary svg,
.st-key-strat_card [data-testid=stExpander] summary svg{
  fill:#FFC83D!important;
  color:#FFC83D!important;
}

/* Caption 狀態小字與提示框放大提亮 */
.st-key-vote_card [data-testid=stCaptionContainer],
.st-key-vote_card [data-testid=stCaptionContainer] p,
.st-key-strat_card [data-testid=stCaptionContainer],
.st-key-strat_card [data-testid=stCaptionContainer] p{
  color:#f1f5f9!important;
  font-size:.94rem!important;
  font-weight:600!important;
}
[data-testid=stAlert] p{
  font-size:1rem!important;
  font-weight:700!important;
}

div[data-testid=stMetric]{background:#1e1927;border:1px solid #352c47;border-radius:12px;padding:.55rem .85rem}
div[data-testid=stMetric] label p{color:#e2dff0!important;font-weight:700!important;font-size:.92rem!important}
div[data-testid=stMetricValue]{color:#fff!important;font-weight:800!important}

/* 晨會快照高對比字卡（紅漲綠跌） */
.snap-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:8px}
@media(max-width:900px){.snap-grid{grid-template-columns:repeat(2,1fr)}}
.snap-card{background:#1e1927;border:1px solid #352c47;border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;gap:4px}
.snap-lbl{color:#e2dff0;font-weight:700;font-size:.92rem}
.snap-val{color:#ffffff;font-weight:800;font-size:1.55rem;line-height:1.2}
.snap-chg{font-weight:800;font-size:.92rem;display:flex;align-items:center;gap:4px}

/* 晨會卡片與新聞列表專用樣式 */
.fact-box{background:#1e1927;border:1px solid #3d3354;border-radius:12px;padding:12px 16px;margin-bottom:10px;line-height:1.65;font-size:.95rem;color:#f1f5f9}
.fact-box b{color:#FFC83D}
.news-item{background:#1e1927;border:1px solid #352c47;border-radius:10px;padding:10px 14px;margin-bottom:8px;display:flex;flex-direction:column;gap:4px}
.news-item a{color:#60a5fa;font-weight:800;font-size:1rem;text-decoration:none}
.news-item a:hover{text-decoration:underline;color:#93c5fd}
.news-meta{font-size:.85rem;color:#cbd5e1;display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.badge{background:#312645;color:#FFC83D;padding:2px 8px;border-radius:6px;font-weight:700;font-size:.8rem;border:1px solid rgba(255,200,61,.4)}
.badge-hot{background:#4a1d2e;color:#ff6b7a;padding:2px 8px;border-radius:6px;font-weight:800;font-size:.8rem;border:1px solid rgba(255,77,90,.55)}
.badge-ir{background:#1d354a;color:#38bdf8;padding:2px 8px;border-radius:6px;font-weight:800;font-size:.8rem;border:1px solid rgba(56,189,248,.5)}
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
def load_daily(sym, period="3y"):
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
def load_taiex_daily_verified(period="3y"):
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

@st.cache_data(ttl=60, show_spinner=False)
def load_fx_intraday():
    d = _clean(yf.download(FX_TICKER, period="5d", interval="5m", progress=False))
    if d.empty:
        return d
    d.index = d.index.tz_convert(TZ)
    last_d = d.index[-1].date()
    sub = d[d.index.date == last_d]
    if len(sub) < 3:
        dates = sorted(list(set(d.index.date)))
        if len(dates) >= 2:
            sub = d[d.index.date == dates[-2]]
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
    '#w{position:relative}#cv{position:absolute;left:0;top:0;pointer-events:none}'
    '#lg{position:absolute;left:12px;top:8px;z-index:5;font-size:12px;line-height:1.6;color:#cfcfd8;pointer-events:none;text-shadow:0 0 5px #000}'
    '</style><div id="w"><div id="c"></div><canvas id="cv"></canvas><div id="lg"></div></div><script>'
    'const UP="#ff4d5a",DN="#22c55e",H=__H__,el=document.getElementById("c"),lg=document.getElementById("lg"),D=__DATA__;'
    'const pad=n=>String(n).padStart(2,"0"),f2=x=>x.toLocaleString("en",{minimumFractionDigits:2,maximumFractionDigits:2});'
    'const big=v=>v>=1e8?(v/1e8).toFixed(1)+"億":v>=1e4?(v/1e4).toFixed(0)+"萬":v;'
    'const fmtAmt=v=>v>=1e12?(v/1e12).toFixed(2)+"兆":Math.round(v/1e8).toLocaleString("en")+"億";'
    'const mk=o=>LightweightCharts.createChart(el,Object.assign({width:el.clientWidth,height:H,'
    'layout:{background:{color:"#000"},textColor:"#9a9aa6",fontSize:11},'
    'localization:{dateFormat:"yyyy/MM/dd"},'
    'grid:{vertLines:{color:"rgba(255,255,255,.04)"},horzLines:{color:"rgba(255,255,255,.04)"}},'
    'crosshair:{mode:0,vertLine:{style:2,width:1,color:"rgba(255,255,255,.4)",labelBackgroundColor:"#3b3b46"},'
    'horzLine:{style:2,width:1,color:"rgba(255,255,255,.4)",labelBackgroundColor:"#3b3b46"}},'
    'rightPriceScale:{borderColor:"#1f1f26"}},o));'
    'const tkey=t=>typeof t==="string"?t:(t&&t.year?t.year+"-"+pad(t.month)+"-"+pad(t.day):t);'
    'let chart;addEventListener("resize",()=>{chart.applyOptions({width:el.clientWidth});window.redraw&&redraw()});'
)

DAILY_JS = (
    'chart=mk({timeScale:{borderColor:"#1f1f26",rightOffset:3}});const n=D.k.length;'
    'const cs=chart.addCandlestickSeries({upColor:UP,downColor:DN,borderUpColor:UP,borderDownColor:DN,wickUpColor:UP,wickDownColor:DN});'
    'cs.setData(D.k);cs.priceScale().applyOptions({scaleMargins:{top:.1,bottom:.22}});'
    'const vs=chart.addHistogramSeries({priceFormat:{type:"volume"},priceScaleId:"v",lastValueVisible:false,priceLineVisible:false});'
    'vs.setData(D.k.map((b,i)=>{const p=i?D.k[i-1].close:b.open;return{time:b.time,value:D.v[i],color:b.close>=p?"rgba(255,77,90,.55)":"rgba(34,197,94,.55)"}}));'
    'chart.priceScale("v").applyOptions({scaleMargins:{top:.82,bottom:0}});'
    'const C={5:"#fbbf24",10:"#60a5fa",20:"#c084fc",60:"#34d399",240:"#f472b6"};'
    'for(const p in C){const s=chart.addLineSeries({color:C[p],lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});'
    's.setData(D.k.map((b,i)=>({time:b.time,value:D.m[p][i]})).filter(x=>x.value!=null))}'
    'chart.timeScale().setVisibleLogicalRange({from:n-35,to:n+2});'
    'const idx={};D.k.forEach((b,i)=>idx[b.time]=i);'
    'function show(t){const i=(t in idx)?idx[t]:n-1,b=D.k[i],p=i?D.k[i-1].close:b.open,ch=b.close-p,pc=ch/p*100,c=ch>=0?UP:DN,s=ch>=0?"+":"";'
    'const vStr=D.isAmt?("成交金額 "+fmtAmt(D.v[i])):("量 "+big(D.v[i]));'
    'lg.innerHTML=`<b style="color:#fff">${b.time.replace(/-/g,"/")}</b> 開 ${f2(b.open)} 高 ${f2(b.high)} 低 ${f2(b.low)} 收 <b style="color:${c}">${f2(b.close)}</b> <span style="color:${c}">${s}${f2(ch)} (${s}${pc.toFixed(2)}%)</span> ${vStr}<br>`+'
    'Object.keys(C).map(k=>`<span style="color:${C[k]}">MA${k} ${D.m[k][i]==null?"--":f2(D.m[k][i])}</span>`).join(" ")}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

DAILY_LINE_JS = (
    'chart=mk({timeScale:{borderColor:"#1f1f26",rightOffset:3}});const n=D.k.length;'
    'const ls=chart.addAreaSeries({lineColor:"#60a5fa",topColor:"rgba(96,165,250,.28)",bottomColor:"rgba(96,165,250,.02)",lineWidth:2,priceLineVisible:true,lastValueVisible:true});'
    'ls.setData(D.k.map(b=>({time:b.time,value:b.close})));'
    'ls.priceScale().applyOptions({scaleMargins:{top:.12,bottom:.12}});'
    'chart.timeScale().setVisibleLogicalRange({from:Math.max(0,n-60),to:n+2});'
    'const idx={};D.k.forEach((b,i)=>idx[b.time]=i);'
    'function show(t){const i=(t in idx)?idx[t]:n-1,b=D.k[i],p=i?D.k[i-1].close:b.open,ch=b.close-p,pc=p?ch/p*100:0,c=ch>=0?UP:DN,s=ch>=0?"+":"";'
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
    's.setData(D.pts.map(p=>({time:p[0],value:p[1]})));'
    's.createPriceLine({price:0,color:"rgba(255,255,255,.6)",lineWidth:1,lineStyle:2,axisLabelVisible:true,title:"昨收 "+f2(D.prev)});'
    'chart.timeScale().fitContent();'
    'window.redraw=()=>{chart.timeScale().fitContent()};'
    'setTimeout(()=>chart.timeScale().fitContent(),80);'
    'function show(t){const p=have[t]||D.pts[D.pts.length-1];if(!p){lg.textContent="尚無資料";return}'
    'const ch=p[1],pc=ch/D.prev*100,c=ch>=0?UP:DN,sg=ch>=0?"+":"",d=new Date(p[0]*1000);'
    'lg.innerHTML=`<b style="color:#fff">${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}</b> 價格 <b style="color:${c}">${f2(p[2])}</b> <span style="color:${c}">${sg}${f2(ch)} (${sg}${pc.toFixed(2)}%)</span> 昨收 ${f2(D.prev)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

def intraday_html(d, prev, h=390, step=60, floor=20, dec=0, mm=1, start_hr=9, dur_min=270, grid_sec=1800):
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
    data = dict(pts=pts, prev=float(prev))
    js = INTRA_JS.replace("__FLOOR__", str(floor)).replace("__DEC__", str(dec)).replace("__MM__", str(mm))
    return (BASE + js).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def daily_html(df, h=390, n=130, is_amount=False):
    d = df.copy()
    if "Volume" not in d:
        d["Volume"] = 0
    for p in (5, 10, 20, 60, 240):
        d[f"MA{p}"] = d.Close.rolling(p).mean()
    d = d.tail(n)
    k = [dict(time=i.strftime("%Y-%m-%d"), open=round(float(r.Open), 2), high=round(float(r.High), 2),
              low=round(float(r.Low), 2), close=round(float(r.Close), 2)) for i, r in d.iterrows()]
    m = {p: [None if pd.isna(x) else round(float(x), 2) for x in d[f"MA{p}"]] for p in (5, 10, 20, 60, 240)}
    data = dict(k=k, v=[float(x) if pd.notna(x) else 0.0 for x in d.Volume], m=m, isAmt=is_amount)
    return (BASE + DAILY_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def daily_line_html(df, h=390, n=180):
    d = df.copy().tail(n)
    k = [dict(time=i.strftime("%Y-%m-%d"), open=round(float(r.Open), 3), high=round(float(r.High), 3),
              low=round(float(r.Low), 3), close=round(float(r.Close), 3)) for i, r in d.iterrows()]
    data = dict(k=k)
    return (BASE + DAILY_LINE_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def intraday_html(d, prev, h=390, step=60, floor=20, dec=0, mm=1, start_hr=9, dur_min=270, grid_sec=1800):
    off = 8 * 3600
    base = int(d.index[-1].normalize().timestamp()) + off
    pts = [[int(t.timestamp()) + off, round(float(c) - prev, 4), round(float(c), 2)] for t, c in d.Close.items()]
    allt = [base + start_hr * 3600 + k * step for k in range(dur_min * 60 // step + 1)]
    data = dict(pts=pts, prev=float(prev), all=allt, grid=[t for t in allt if (t - base) % grid_sec == 0])
    js = INTRA_JS.replace("__FLOOR__", str(floor)).replace("__DEC__", str(dec)).replace("__MM__", str(mm))
    return (BASE + js).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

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
body{margin:0;background:transparent;color:#e8e6ee;font-family:-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif;overflow:hidden}
.fl-h{color:#fff;font-size:.98rem;font-weight:800;margin-bottom:.3rem}
.fl-h small{color:#d8d4e8;font-weight:500;margin-left:.5rem}
.fl{display:grid;grid-template-columns:68px 175px 1fr 250px;gap:18px;align-items:center;padding:6px 0;border-top:1px solid #2a2433}
.fl.has-bal{padding-top:26px}
.fl .nm{font-weight:700;color:#fff;white-space:nowrap}
.fl .lt{font-size:1.12rem;font-weight:800;white-space:nowrap}
.fl .lt-wrap{display:inline-flex;flex-direction:column;align-items:center;line-height:1.15}
.fl .lt-sub{font-size:.78rem;font-weight:800;margin-bottom:2px;white-space:nowrap}
.fl .sm{font-size:.98rem;color:#d0cde0}
.fl .sm .row{display:flex;gap:20px;white-space:nowrap}
.fl .sm b{font-weight:700;font-size:1.02rem}
.bars{display:grid;grid-template-columns:repeat(10,1fr);gap:5px;height:42px}
.bars>div{position:relative;display:flex;flex-direction:column;cursor:pointer;border-radius:3px}
.bars>div.hi{background:rgba(255,255,255,.10)}
.bars .u,.bars .d{flex:1;display:flex}
.bars .u{align-items:flex-end}.bars .d{align-items:flex-start}
.bars i{display:block;width:100%;border-radius:2px}
.bal-tag{
  display:none;
  position:absolute;
  bottom:100%;
  margin-bottom:4px;
  white-space:nowrap;
  background:#261f35;
  border:1px solid rgba(255,200,61,.75);
  color:#FFC83D;
  font-size:.73rem;
  font-weight:800;
  padding:1px 8px;
  border-radius:5px;
  pointer-events:none;
  z-index:6;
  box-shadow:0 2px 8px rgba(0,0,0,.55);
}
.bal-tag.show{display:block}
.bal-tag.pos-l{left:0}
.bal-tag.pos-c{left:50%;transform:translateX(-50%)}
.bal-tag.pos-r{right:0}
.dates{display:grid;grid-template-columns:repeat(10,1fr);gap:5px;color:#b8b4c9;font-size:.72rem;text-align:center}
.dates div{cursor:pointer;border-radius:3px}.dates div.hi{color:#fff;background:rgba(255,255,255,.10)}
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
    daily = load_taiex_daily_verified()
    with st.container(key="chart_card"):
        l, r = st.columns([5, 2], vertical_alignment="center")
        l.markdown(f"<div class='ttl'>加權指數<span>{INDEX_TICKER}</span></div>", unsafe_allow_html=True)
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf")
        if tf == "分時圖":
            d = load_intraday()
            if d.empty or daily.empty:
                st.warning("目前抓不到分時資料(可能休市或 Yahoo 暫時無回應)。")
            else:
                components.html(intraday_html(d, prev_close(daily, d), h=390), height=400)
        elif daily.empty:
            st.warning("日線資料載入失敗。")
        else:
            components.html(daily_html(daily, h=390, is_amount=True), height=400)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.container(key="flow_card"):
        with st.spinner("讀取證交所三大法人、融資融券與近 10 日大盤維持率…"):
            days = last_10_flows()
        if days:
            components.html(flows_html(days), height=415, scrolling=False)
        else:
            st.warning("目前無法取得證交所三大法人與融資融券資料。")

# ───────────────────────── 頁面二：策略 (00631L.TW) ─────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def strategy_data():
    df = load_daily(SYM, "3y").copy()
    df5 = load_5m_all(SYM)
    intra = {}
    if not df5.empty:
        for dt, g in df5.groupby(df5.index.date):
            intra[dt] = [(float(o), float(h), float(l), float(c)) for o, h, l, c in zip(g.Open, g.High, g.Low, g.Close)]
        if not df.empty:
            last_idx = df.index[-1]
            g = df5[df5.index.date == last_idx.date()]
            if not g.empty:
                df.loc[last_idx, "High"] = max(df.loc[last_idx, "Open"], df.loc[last_idx, "Close"], g["High"].max())
                df.loc[last_idx, "Low"] = min(df.loc[last_idx, "Open"], df.loc[last_idx, "Close"], g["Low"].min())
                df.loc[last_idx, "Close"] = g["Close"].iloc[-1]
                df.loc[last_idx, "Volume"] = max(df.loc[last_idx, "Volume"], g["Volume"].sum())
    return df, intra

def simulate(df, intra, em=1.04, xm=0.98, sl=0.05, tp1=0.20, sl1=0.03, cool=5):
    d = df.copy()
    for p in (5, 10, 240):
        d[f"m{p}"] = d.Close.rolling(p).mean()
    O, Hh, L, C = d["Open"].values, d["High"].values, d["Low"].values, d["Close"].values
    M5, M10, M240 = d["m5"].values, d["m10"].values, d["m240"].values
    dates = [x.date() for x in d.index]
    pos, ep, reg, ei, last, tr = 0, 0.0, 0, 0, -9999, []
    ent_label = ""

    def close(i, xp, why):
        nonlocal pos, reg, last
        tr.append(dict(
            進場日=d.index[ei].date(),
            進場標籤=ent_label,
            進場價=round(ep, 2),
            出場日=d.index[i].date(),
            出場價=round(xp, 2),
            報酬率=f"{(xp / ep - 1) * 100 - 0.4:+.2f}%",
            原因=why,
            K棒="5分K" if dates[i] in intra else "日K",
        ))
        pos, reg, last = 0, 0, i

    for i in range(241, len(d)):
        m5, m10, m240 = M5[i - 1], M10[i - 1], M240[i - 1]
        m5b, m10b = M5[i - 2], M10[i - 2]
        bars = intra.get(dates[i]) or [(O[i], Hh[i], L[i], C[i])]

        for j, (bo, bh, bl, bc) in enumerate(bars):
            if pos > 0:
                if reg == 1:
                    tp_p = ep * (1.0 + tp1)
                    sl_p = ep * (1.0 - sl1)
                    if bo >= tp_p:
                        close(i, bo, "弱勢觸價停利")
                    elif bo <= sl_p:
                        close(i, bo, "弱勢觸價停損")
                    elif bl <= sl_p:
                        close(i, sl_p, "弱勢觸價停損")
                    elif bh >= tp_p:
                        close(i, tp_p, "弱勢觸價停利")
                elif reg == 2:
                    sl_p = ep * (1.0 - sl)
                    exit_ma = m5 * xm
                    if bo < ep and bo <= sl_p:
                        close(i, bo, "強勢觸價停損")
                    elif bo > ep and bo <= exit_ma:
                        close(i, bo, "強勢均線停利")
                    else:
                        if exit_ma > ep:
                            if bo > exit_ma and bl <= exit_ma:
                                close(i, exit_ma, "強勢均線停利")
                            elif bo <= ep:
                                if bl <= sl_p:
                                    close(i, sl_p, "強勢觸價停損")
                                elif bh > ep:
                                    close(i, min(round(ep + 0.01, 2), exit_ma), "強勢均線停利")
                        else:
                            if bl <= sl_p:
                                close(i, sl_p, "強勢觸價停損")
            elif (i - last) > cool:
                ent, r, lbl = None, 0, ""
                if m5 < m240:
                    if j == 0 and m5 > m10 and m5b <= m10b:
                        ent, r, lbl = bo, 1, "弱勢進場"
                else:
                    lv = m5 * em
                    if bo >= lv:
                        ent, r, lbl = bo, 2, "強勢觸價進場"
                    elif bh >= lv:
                        ent, r, lbl = lv, 2, "強勢觸價進場"

                if ent is not None:
                    pos, ep, reg, ei, ent_label = 1, ent, r, i, lbl
                    if r == 1:
                        tp_p = ep * (1.0 + tp1)
                        sl_p = ep * (1.0 - sl1)
                        if bl <= sl_p:
                            close(i, sl_p, "弱勢觸價停損")
                        elif bh >= tp_p:
                            close(i, tp_p, "弱勢觸價停利")
                    elif r == 2:
                        sl_p = ep * (1.0 - sl)
                        exit_ma = m5 * xm
                        chk_low = bl if ent == bo else bc
                        if chk_low < ep and chk_low <= sl_p:
                            close(i, sl_p, "強勢觸價停損")
                        elif exit_ma > ep and chk_low > ep and chk_low <= exit_ma:
                            close(i, min(chk_low, exit_ma), "強勢均線停利")

    N = len(d)
    return dict(
        pos=pos,
        ep=ep,
        reg=reg,
        ent_label=ent_label if pos else "",
        since=d.index[ei].date() if pos else None,
        cd=max(0, cool + 1 - (N - last)) if last > 0 else 0,
        m5=M5[-1],
        m10=M10[-1],
        m240=M240[-1],
        m5b=M5[-2],
        m10b=M10[-2],
        trades=tr,
    )

def entry_plan(df, s, em, xm, sl, tp1, sl1):
    c = df.Close.values
    last = float(c[-1])
    limit_up = last * 1.20  # 00631L 槓桿 ETF 單日漲停上限 +20%

    if s["m5"] < s["m240"]:
        hit = s["m5"] > s["m10"] and s["m5b"] <= s["m10b"]
        if hit:
            ent, how = last, f"【弱勢進場】5MA 已上穿 10MA，明日開盤進場（以最新價 {last:,.2f} 估算）"
        elif s["m5"] > s["m10"]:
            return None, None, None, "【弱勢區間】5MA 已在 10MA 之上，需先回落到 10MA 下方、再重新上穿才會有弱勢進場訊號"
        else:
            trig = float(c[-9:].sum() - 2 * c[-4:].sum())
            over_tag = "（已超越當日的漲停價格）" if trig > limit_up else ""
            ent = trig
            how = f"【弱勢區間】收盤價需站上 {trig:,.2f}{over_tag}，5MA 才會上穿 10MA，隔日開盤進場（此價為估算進場價）"
        return ent, ent * (1.0 - sl1), ent * (1.0 + tp1), how

    ent = s["m5"] * em
    over_tag = "（已超越當日的漲停價格）" if ent > limit_up else ""
    stop_loss_only = ent * (1.0 - sl)
    return ent, stop_loss_only, None, f"【強勢觸價進場】盤中價 ≥ {ent:,.2f}{over_tag}（前日 5MA {s['m5']:,.2f} × {em}）即觸價買進"

def strategy_page():
    with st.container(key="strat_card"):
        st.markdown(
            "<div class='fl-h'>策略：狀態與訊號"
            "<small>00631L · 已同步 XQ 新版「強勢區間成本分流出場 + Label 標記版」邏輯（以 5 分 K 時序精準判定）</small></div>",
            unsafe_allow_html=True,
        )
        with st.spinner("同步歷史資料…"):
            df, intra = strategy_data()
        if len(df) < 245:
            st.error("歷史資料不足 245 根，無法計算 240MA。")
            return
        if not intra:
            st.warning("抓不到 5 分 K，回測退回日 K 判斷。")
        with st.expander("⚙️ 策略參數設定"):
            c = st.columns(6)
            em = c[0].number_input("強勢進場乘數", value=1.04, step=0.01)
            xm = c[1].number_input("強勢出場乘數", value=0.98, step=0.01)
            sl = c[2].number_input("強勢停損 %", value=5.0, step=0.5) / 100.0
            tp1 = c[3].number_input("弱勢停利 %", value=20.0, step=1.0) / 100.0
            sl1 = c[4].number_input("弱勢停損 %", value=3.0, step=0.5) / 100.0
            cool = int(c[5].number_input("冷卻交易日", value=5, step=1))

        s = simulate(df, intra, em, xm, sl, tp1, sl1, cool)
        is_strong = s["m5"] > s["m240"]
        last = float(df.Close.iloc[-1])
        m = st.columns(4)
        m[0].metric("最新價", f"{last:,.2f}", f"{(last / df.Close.iloc[-2] - 1) * 100:+.2f}%")
        m[1].metric("區間", "強勢區間" if is_strong else "弱勢區間")
        m[2].metric("5MA / 10MA", f"{s['m5']:,.2f} / {s['m10']:,.2f}")
        m[3].metric("240MA", f"{s['m240']:,.2f}")

        if s["pos"]:
            st.info(f"🟢 模擬持有中（{s['ent_label']}，{s['since']} 進場）")
            k = st.columns(3)
            k[0].metric("持有成本", f"{s['ep']:,.2f}", f"{(last / s['ep'] - 1) * 100:+.2f}%")

            if s["reg"] == 1:
                sl_p = s["ep"] * (1.0 - sl1)
                tp_p = s["ep"] * (1.0 + tp1)
                k[1].metric("弱勢觸價停損", f"{sl_p:,.2f}", f"{(sl_p / s['ep'] - 1) * 100:+.2f}%")
                k[2].metric("弱勢觸價停利", f"{tp_p:,.2f}", f"{(tp_p / s['ep'] - 1) * 100:+.2f}%")
            else:
                sl_p = s["ep"] * (1.0 - sl)
                ma_tp = s["m5"] * xm
                k[1].metric("強勢觸價停損 (<成本)", f"{sl_p:,.2f}", f"{(sl_p / s['ep'] - 1) * 100:+.2f}%")
                if ma_tp > s["ep"]:
                    k[2].metric(
                        f"強勢均線停利 (5MA×{xm:g})",
                        f"{ma_tp:,.2f}",
                        f"{(ma_tp / s['ep'] - 1) * 100:+.2f}%（已高於成本，跌破即停利）",
                    )
                else:
                    k[2].metric(
                        f"強勢均線停利 (5MA×{xm:g})",
                        f"{ma_tp:,.2f}（未啟動）",
                        f"需 > 成本 {s['ep']:,.2f} 才會啟動均線停利",
                        delta_color="off",
                    )
        else:
            ent, stop, tp, how = entry_plan(df, s, em, xm, sl, tp1, sl1)
            if s["cd"]:
                days, skipped, ok = future_trading_days(df.index[-1].date(), s["cd"] + 1)
                msg = (
                    f"⏳ 冷卻中，還需 {s['cd']} 個交易日｜冷卻結束：{fmt_d(days[s['cd'] - 1])} "
                    f"最早可再進場：{fmt_d(days[s['cd']])}（冷卻結束後參考下列價位）"
                )
                if skipped:
                    msg += "\n\n已排除休市日：" + "、".join(f"{fmt_d(k)} {v}" for k, v in skipped.items())
                if not ok:
                    msg += "\n\n⚠️ 無法連接證交所 OpenAPI 獲取休假資料，目前只排除週末，遇到國定假日請自行順延。"
                st.info(msg)
            else:
                st.info(f"⚪ 空手：{how}")
            if ent:
                if s["cd"]:
                    st.caption(how)
                over_limit = ent > (last * 1.20)
                ent_label = "合理進場價（已超越當日的漲停價格）" if over_limit else "合理進場價"
                ent_delta = f"{(ent / last - 1) * 100:+.2f}% vs 現價" + ("｜已超越當日的漲停價格" if over_limit else "")
                k = st.columns(3)
                k[0].metric(ent_label, f"{ent:,.2f}", ent_delta, delta_color="off")
                k[1].metric("觸價停損價 (<成本)", f"{stop:,.2f}", f"{(stop / ent - 1) * 100:+.2f}%", delta_color="off")
                k[2].metric(
                    "停利機制",
                    f"{tp:,.2f}" if tp else f"均線停利（5MA×{xm:g} > 成本後啟動）",
                    f"{(tp / ent - 1) * 100:+.2f}%" if tp else f"價格 > 成本 且 ≤ 前日5MA×{xm:g} 觸發",
                    delta_color="off",
                )

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.container(key="chart_card_s"):
        l, r = st.columns([5, 2], vertical_alignment="center")
        l.markdown(f"<div class='ttl'>00631L<span>{SYM}</span></div>", unsafe_allow_html=True)
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf2")
        if tf == "分時圖":
            d = load_5m_today(SYM)
            if d.empty:
                st.warning("目前抓不到 5 分 K 分時資料(可能休市或 Yahoo 暫時無回應)。")
            else:
                components.html(intraday_html(d, prev_close(df, d), h=390, step=300, floor=0.5, dec=2, mm=0.01), height=400)
        else:
            components.html(daily_html(df, h=390, is_amount=False), height=400)
    if s["trades"]:
        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        with st.container(key="trade_card"):
            st.markdown("<div class='fl-h'>最近 5 筆模擬交易</div>", unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(s["trades"][-5:][::-1]), hide_index=True, use_container_width=True)

# ───────────────────────── 頁面三：匯率 (USD/TWD & 外資期貨空單) ─────────────────────────
def fx_page():
    daily = load_daily(FX_TICKER)
    with st.container(key="chart_card_fx"):
        l, r = st.columns([5, 2], vertical_alignment="center")
        l.markdown(f"<div class='ttl'>美元兌新台幣<span>USD/TWD ({FX_TICKER})</span></div>", unsafe_allow_html=True)
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf_fx")
        if tf == "分時圖":
            d = load_fx_intraday()
            if d.empty or daily.empty:
                st.warning("目前抓不到匯率分時資料，請切換至日線圖或稍後再試。")
            else:
                components.html(
                    intraday_html(
                        d,
                        prev_close(daily, d),
                        h=390,
                        step=300,
                        floor=0.05,
                        dec=2,
                        mm=0.01,
                        start_hr=0,
                        dur_min=1435,
                        grid_sec=7200,
                    ),
                    height=400,
                )
        elif daily.empty:
            st.warning("匯率日線資料載入失敗。")
        else:
            components.html(daily_line_html(daily, h=390), height=400)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.container(key="fx_flow_card"):
        with st.spinner("讀取期交所近 10 日外資台指期未平倉空單…"):
            fx_days = last_10_taifex_fx_oi()
        if fx_days:
            components.html(fx_oi_html(fx_days), height=165, scrolling=False)
        else:
            st.warning("目前無法取得期交所外資台指期未平倉資料。")

# ───────────────────────── 頁面四：晨會與一鍵問問 AI ─────────────────────────
@st.cache_data(ttl=900, show_spinner=False)
def fetch_taifex_oi_and_pcr_for_date(ymd):
    fx_days = last_10_taifex_fx_oi()
    sub = [x for x in fx_days if x["ymd"] <= ymd and x.get("net_short") is not None]
    if sub:
        last_item = sub[-1]
        chg = int(last_item.get("chg", 0) or 0)
        s5 = sum(int(x.get("chg", 0) or 0) for x in sub[-5:])
        return {
            "fx_oi_ok": True,
            "net_short": last_item["net_short"],
            "chg": chg,
            "s5": s5,
            "fx_label": f"未平倉淨空單 {last_item['net_short']:,d} 口｜今日變化量 {chg:+,d} 口（近 5 日累積 {s5:+,d} 口）",
            "pcr_ok": False,
            "pcr_label": "未取得",
        }
    return {"fx_oi_ok": False, "fx_label": "未取得", "pcr_ok": False, "pcr_label": "未取得"}

@st.cache_data(ttl=600, show_spinner=False)
def fetch_overnight_us_market(upto_date):
    tickers = {
        "sox": "^SOX",
        "tsm": "TSM",
        "nvda": "NVDA",
        "sp": "^GSPC",
        "vix": "^VIX",
        "tnx": "^TNX",
        "fx": "TWD=X",
    }
    res = {
        "sox_close": 0.0, "sox_pct": 0.0,
        "tsm_close": 0.0, "tsm_pct": 0.0,
        "nvda_close": 0.0, "nvda_pct": 0.0,
        "sp_close": 0.0, "sp_pct": 0.0,
        "vix_close": 0.0, "vix_pct": 0.0,
        "tnx_close": 0.0, "tnx_pct": 0.0,
        "fx_close": 32.0, "fx_chg": 0.0, "fx_pct": 0.0,
    }
    for k, sym in tickers.items():
        try:
            d = load_daily(sym, period="1mo")
            if d.empty:
                continue
            dts = _index_dates(d)
            sub = d[dts <= upto_date] if k == "fx" else d[dts < upto_date]
            if len(sub) < 2:
                sub = d
            c = float(sub["Close"].iloc[-1])
            p = float(sub["Close"].iloc[-2]) if len(sub) >= 2 else c
            if k == "fx" and abs(c - p) < 1e-4 and len(sub) >= 3:
                for prev_candidate in reversed(sub["Close"].iloc[:-1].values):
                    if abs(c - float(prev_candidate)) >= 1e-4:
                        p = float(prev_candidate)
                        break
            pct = (c / p - 1.0) * 100.0 if p else 0.0
            res[f"{k}_close"] = round(c, 2)
            res[f"{k}_pct"] = round(pct, 2)
            if k == "fx":
                res["fx_chg"] = round(c - p, 3)
        except Exception:
            continue
    return res

def get_schedule_state(tw_df):
    now = datetime.now(TZ)
    cur_d = now.date()
    dts = list(_index_dates(tw_df))
    unique_dates = sorted(list(set(dts)), reverse=True)
    is_trading, _ = is_tw_trading_day(cur_d)

    if is_trading:
        if cur_d not in unique_dates:
            unique_dates.insert(0, cur_d)
        if now.time() >= dtime(15, 0):
            next_days, _, _ = future_trading_days(cur_d, 1)
            if next_days and next_days[0] not in unique_dates:
                unique_dates.insert(0, next_days[0])
    else:
        next_days, _, _ = future_trading_days(cur_d, 1)
        if next_days and next_days[0] not in unique_dates:
            unique_dates.insert(0, next_days[0])

    archive_dates = unique_dates[:MAX_ARCHIVE_DAYS]
    has_live_meeting = cur_d in archive_dates

    if is_trading:
        if now.time() < dtime(8, 30):
            banner_state = "waiting"
            banner_msg = f"⏳ 今日（{cur_d:%Y/%m/%d}）晨會將於 08:30 準時開始。目前時間：{now.strftime('%H:%M')}。"
        else:
            banner_state = "live"
            banner_msg = f"🟢 今日（{cur_d:%Y/%m/%d}）08:30 盤前晨會簡報已上線！"
    else:
        banner_state = "closed"
        banner_msg = f"🔴 今日（{cur_d:%Y/%m/%d}）非台股交易日。顯示下一交易日（{archive_dates[0]:%Y/%m/%d}）的盤前晨會簡報。"

    return {
        "archive_dates": archive_dates,
        "now": now,
        "cur_d": cur_d,
        "has_live_meeting": has_live_meeting,
        "banner_state": banner_state,
        "banner_msg": banner_msg,
    }

def compute_tech_fact_card(df_full, target_trade_date, label_name):
    dts = _index_dates(df_full)
    now = datetime.now(TZ)
    cur_d = now.date()

    mask = dts < target_trade_date
    if now.time() < dtime(13, 35):
        mask = mask & (dts < cur_d)

    d = df_full[mask].copy()
    if len(d) < 30:
        return None

    for p in (5, 10, 20, 60, 240):
        d[f"MA{p}"] = d["Close"].rolling(p).mean()
    d["VolMA5"] = d["Volume"].rolling(5).mean()
    d["Ret"] = d["Close"].pct_change() * 100.0

    r_last = d.iloc[-1]
    r_prev = d.iloc[-2] if len(d) >= 2 else r_last
    c = float(r_last["Close"])
    o = float(r_last["Open"])
    h = float(r_last["High"])
    l = float(r_last["Low"])
    prev_c = float(r_prev["Close"])
    chg = c - prev_c
    pct = (c / prev_c - 1.0) * 100.0 if prev_c else 0.0

    ma5 = float(r_last["MA5"])
    ma10 = float(r_last["MA10"]) if pd.notna(r_last["MA10"]) else ma5
    ma20 = float(r_last["MA20"])
    ma60 = float(r_last["MA60"]) if pd.notna(r_last["MA60"]) else ma20
    ma240 = float(r_last["MA240"]) if pd.notna(r_last["MA240"]) else ma60

    def _pos_str(p_val, m_val, m_name):
        diff_pct = (p_val / m_val - 1.0) * 100.0
        rel = "上方" if p_val >= m_val else "下方"
        return f"{m_name} {m_val:,.2f}（位於{rel} {diff_pct:+.2f}%）"

    rank_items = [
        ("收盤價", c),
        ("5MA", ma5),
        ("10MA", ma10),
        ("20MA", ma20),
        ("60MA", ma60),
        ("240MA", ma240),
    ]
    rank_sorted = sorted(rank_items, key=lambda x: x[1], reverse=True)
    ma_align_order = " > ".join(f"{k}({v:,.2f})" for k, v in rank_sorted)

    trend_fact = (
        f"收盤價為 {c:,.2f}（{chg:+.2f}，{pct:+.2f}%）｜"
        f"{_pos_str(c, ma5, '5MA')}、{_pos_str(c, ma10, '10MA')}、{_pos_str(c, ma20, '20MA')}、"
        f"{_pos_str(c, ma60, '60MA')}、{_pos_str(c, ma240, '240MA')}｜"
        f"排列狀態：{ma_align_order}"
    )

    vol_cur = float(r_last["Volume"]) if pd.notna(r_last["Volume"]) else 0.0
    vol_prev = float(r_prev["Volume"]) if pd.notna(r_prev["Volume"]) else 0.0
    vol_ma5 = float(r_last["VolMA5"]) if (pd.notna(r_last["VolMA5"]) and r_last["VolMA5"] > 0) else 0.0
    vol_ratio = vol_cur / vol_ma5 if vol_ma5 > 0 else 0.0
    if vol_prev > 0 and vol_cur > 0:
        vol_chg = vol_cur - vol_prev
        vol_chg_pct = (vol_cur / vol_prev - 1.0) * 100.0
        vol_vs_prev_str = f"較前一交易日 {fmt_tw_amount(vol_chg, signed=True)} / {vol_chg_pct:+.2f}%"
    else:
        vol_vs_prev_str = "前一交易日成交金額無資料"

    vol_fact = (
        f"成交金額 {fmt_tw_amount(vol_cur)}（{vol_vs_prev_str}）"
        f"（五日均量 {fmt_tw_amount(vol_ma5)}，為五日均量的 {vol_ratio:.2f} 倍）"
    )

    body = abs(c - o)
    body_pct = body / prev_c * 100.0 if prev_c else 0.0
    body_color = "紅K（收高於開）" if c > o else ("黑K（收低於開）" if c < o else "十字線（收等於開）")
    u_wick = h - max(o, c)
    l_wick = min(o, c) - l
    kbar_fact = (
        f"開 {o:,.2f} / 高 {h:,.2f} / 低 {l:,.2f} / 收 {c:,.2f}｜"
        f"型態為{body_color}，實體長度：{body:,.2f}（{body_pct:.2f}%），"
        f"上影線長 {u_wick:,.2f}，下影線長 {l_wick:,.2f}，全天高低振幅 {h - l:,.2f}"
    )

    d20 = d.tail(20)
    h20 = float(d20["High"].max())
    l20 = float(d20["Low"].min())

    d60 = d.tail(60)
    unfilled_up_gaps, unfilled_dn_gaps = [], []
    highs_60 = d60["High"].values
    lows_60 = d60["Low"].values
    dates_60 = [x.strftime("%m/%d") for x in d60.index]
    for i in range(1, len(d60)):
        if lows_60[i] > highs_60[i - 1]:
            subsequent_min_low = float(np.min(lows_60[i:]))
            if subsequent_min_low > highs_60[i - 1]:
                unfilled_up_gaps.append(f"{dates_60[i]} 上跳缺口 [{highs_60[i-1]:,.1f} ~ {subsequent_min_low:,.1f}]")
        if highs_60[i] < lows_60[i - 1]:
            subsequent_max_high = float(np.max(highs_60[i:]))
            if subsequent_max_high < lows_60[i - 1]:
                unfilled_dn_gaps.append(f"{dates_60[i]} 下跳缺口 [{subsequent_max_high:,.1f} ~ {lows_60[i-1]:,.1f}]")

    gap_str = "、".join((unfilled_up_gaps[-1:] + unfilled_dn_gaps[-1:])) or "近60日無明顯未回補日K缺口"
    step_round = 500.0
    upper_round = math.ceil(c / step_round) * step_round
    lower_round = math.floor(c / step_round) * step_round
    if upper_round == c:
        upper_round += step_round
    if lower_round == c:
        lower_round -= step_round

    levels_fact = (
        f"前日高點 {h:,.2f}、前日低點 {l:,.2f}｜"
        f"近 20 日高點 {h20:,.2f}、近 20 日低點 {l20:,.2f}｜"
        f"鄰近整數關卡：{lower_round:,.0f} 與 {upper_round:,.0f}（未回補缺口：{gap_str}）"
    )

    pivot_up = max(h, ma5)
    res_1 = min(h20, upper_round) if min(h20, upper_round) > pivot_up else max(h20, upper_round)
    res_2 = max(h20, upper_round) if max(h20, upper_round) > res_1 else res_1 + step_round
    pivot_dn = min(l, ma5)
    sup_1 = max(l20, ma20, lower_round) if max(l20, ma20, lower_round) < pivot_dn else min(ma20, lower_round)
    sup_2 = min(l20, ma60, lower_round)

    cond_fact = (
        f"若開盤站上 {pivot_up:,.2f}（前日高點/5MA 上沿）以上，上方第一觀察位在 {res_1:,.2f}，次一壓力位在 {res_2:,.2f}；"
        f"若開盤落於 {pivot_dn:,.2f}（前日低點/5MA 下沿）以下，下方第一支撐位在 {sup_1:,.2f}，次一支撐位在 {sup_2:,.2f}。"
    )

    return {
        "name": label_name, "date_str": r_last.name.strftime("%Y/%m/%d"),
        "close": c, "open": o, "high": h, "low": l, "prev_close": prev_c,
        "chg": chg, "pct": pct, "ma5": ma5, "ma10": ma10, "ma20": ma20, "ma60": ma60, "ma240": ma240,
        "ma_align_order": ma_align_order,
        "vol_cur": vol_cur, "vol_prev": vol_prev, "vol_ma5": vol_ma5, "vol_ratio": round(vol_ratio, 2),
        "h20": h20, "l20": l20, "gap_str": gap_str,
        "upper_round": upper_round, "lower_round": lower_round,
        "pivot_up": round(pivot_up, 2), "res_1": round(res_1, 2), "res_2": round(res_2, 2),
        "pivot_dn": round(pivot_dn, 2), "sup_1": round(sup_1, 2), "sup_2": round(sup_2, 2),
        "trend_fact": trend_fact, "vol_fact": vol_fact, "kbar_fact": kbar_fact,
        "levels_fact": levels_fact, "cond_fact": cond_fact,
    }

# ───────────────────────── 升級版新聞擷取（跨媒體黑天鵝偵測）與 0050 法說會引擎 ─────────────────────────
TOPIC_CLUSTERS = [
    {"id": "policy_risk", "name": "救市政策 / 限空令 / 融資斷頭", "weight": 32,
     "kw": ["限空令", "禁空令", "國安基金", "金管會", "融資", "維持率", "斷頭", "護盤", "平盤以下", "庫藏股", "央行"]},
    {"id": "us_market",   "name": "美股四大指數 / 費半 / VIX", "weight": 30,
     "kw": ["美股", "費半", "費城半導體", "那斯達克", "那指", "道瓊", "標普", "S&P", "VIX", "恐慌指數", "華爾街", "Nasdaq", "SOX"]},
    {"id": "tsmc_semi",   "name": "台積電 / 晶圓代工 / 先進封裝", "weight": 25,
     "kw": ["台積電", "台積ADR", "TSM", "2330", "CoWoS", "晶圓", "2奈米", "先進製程", "半導體", "semiconductor", "foundry"]},
    {"id": "nvda_ai",     "name": "輝達 NVIDIA / AI 供應鏈", "weight": 24,
     "kw": ["輝達", "NVIDIA", "NVDA", "黃仁勳", "Blackwell", "AI伺服器", "AI股", "鴻海", "廣達", "緯穎", "千金股"]},
    {"id": "fed_macro",   "name": "聯準會利率 / 通膨 / 美債匯率", "weight": 25,
     "kw": ["聯準會", "Fed", "升息", "降息", "利率", "CPI", "PPI", "非農", "鮑爾", "Powell", "美債", "殖利率", "通膨", "inflation", "台幣", "匯率"]},
    {"id": "tariff_geo",  "name": "關稅政策 / 出口管制 / 地緣", "weight": 22,
     "kw": ["關稅", "川普", "Trump", "tariff", "出口管制", "禁令", "晶片法", "制裁", "貿易戰", "232條款"]},
    {"id": "tw_flow",     "name": "台股大盤 / 外資期現貨 / 投信籌碼", "weight": 23,
     "kw": ["加權指數", "台股", "盤前", "外資", "投信", "三大法人", "台指期", "ETF", "權值股", "賣超", "買超"]},
]

HIGH_IMPACT_WORDS = [
    "暴跌", "崩跌", "重挫", "狂瀉", "血洗", "飆漲", "大漲", "急彈", "熔斷",
    "限空令", "禁空令", "國安基金", "維持率", "斷頭", "護盤", "救市",
    "歷史最大", "史上", "新低", "新高", "升息", "降息", "VIX", "費半",
    "台積電ADR", "台積ADR", "盤前", "翻黑", "修正區", "熊市", "黑天鵝", "破產", "倒閉", "違約",
]

def _assign_topic_cluster(title_txt):
    t_up = title_txt.upper()
    for cl in TOPIC_CLUSTERS:
        if any(k.upper() in t_up for k in cl["kw"]):
            return cl["id"], cl["name"], cl["weight"]
    return "general_mkt", "突發焦點 / 財經頭條", 16

def _is_noise_news(title_txt):
    return any(re.search(pat, title_txt) for pat in NEWS_NOISE_PATTERNS)

def _score_news_impact(title_txt, base_weight, pub_dt, ref_dt, is_paywall):
    score = float(base_weight)
    t_up = title_txt.upper()
    for w in HIGH_IMPACT_WORDS:
        if w.upper() in t_up:
            score += 6.5
    if re.search(r"\d+(\.\d+)?%|\d{3,4}點|\d+億", title_txt):
        score += 5.0
    if pub_dt is not None:
        age_hr = max(0.0, (ref_dt - pub_dt).total_seconds() / 3600.0)
        score += max(0.0, 10.0 - age_hr * 0.2)
    if is_paywall:
        score -= 4.0
    return score

def _title_bigrams(t):
    clean = re.sub(r"[^\w\u4e00-\u9fff]", "", t.lower())
    if len(clean) < 2:
        return {clean}
    return {clean[i:i + 2] for i in range(len(clean) - 1)}

def _is_similar_event(title_a, title_b, threshold=0.42):
    ba, bb = _title_bigrams(title_a), _title_bigrams(title_b)
    if not ba or not bb:
        return False
    inter = len(ba & bb)
    union = len(ba | bb)
    return (inter / union) >= threshold if union else False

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

@st.cache_data(ttl=900, show_spinner=False)
def fetch_and_select_top10_news(start_iso, end_iso, max_count=MAX_NEWS_COUNT):
    """
    自動鎖定「上一次晨會 08:30 ～ 本次晨會 08:30」區間：
    1. 無關鍵字財經頭條通道（鉅亨頭條 + Google News 台灣/美國財經頭條）-> 捕捉未知黑天鵝
    2. 專屬政策救市／美股宏觀通道 -> 防泛稱詞稀釋
    3. 跨媒體共識度加權（多媒體同報事件自動躍升至前排）
    """
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = datetime.fromisoformat(end_iso)
    after_str = (start_dt.date() - timedelta(days=1)).strftime("%Y-%m-%d")
    before_str = (end_dt.date() + timedelta(days=1)).strftime("%Y-%m-%d")
    start_ts = int(start_dt.timestamp())
    end_ts = int(end_dt.timestamp())

    raw_candidates = []
    seen_titles = set()
    headers = {"User-Agent": "Mozilla/5.0"}

    # 1. 鉅亨網 API（保留 general_mkt 頭條，不再丟棄未知題材）
    for cat in ("headline", "tw_stock", "us_stock"):
        try:
            r_cn = requests.get(
                f"https://api.cnyes.com/media/api/v1/newslist/category/{cat}",
                params={"startAt": start_ts, "endAt": end_ts, "limit": 30},
                headers=headers,
                timeout=5,
            )
            if r_cn.status_code == 200:
                items = r_cn.json().get("items", {}).get("data", [])
                for it in items:
                    nid = it.get("newsId")
                    title = str(it.get("title", "")).strip()
                    pub_ts = it.get("publishAt", 0)
                    if not nid or not title or len(title) < 8 or title in seen_titles or _is_noise_news(title):
                        continue
                    pub_dt = datetime.fromtimestamp(pub_ts, TZ) if pub_ts else None
                    if not pub_dt or not (start_dt <= pub_dt <= end_dt):
                        continue
                    cid, cname, cw = _assign_topic_cluster(title)
                    # 僅在 tw_stock 分類過濾無關雜訊，headline/us_stock 全保留以捕捉黑天鵝
                    if cat == "tw_stock" and cid == "general_mkt":
                        continue
                    url = f"https://news.cnyes.com/news/id/{nid}"
                    pub_str = pub_dt.strftime("%Y/%m/%d %H:%M")
                    score = _score_news_impact(title, cw, pub_dt, end_dt, is_paywall=False)
                    if cat == "headline":
                        score += 4.0
                    seen_titles.add(title)
                    raw_candidates.append({
                        "source": "鉅亨網", "domain": "cnyes.com", "title": title, "url": url,
                        "pub": pub_str, "pub_dt": pub_dt, "cluster_id": cid, "cluster_name": cname,
                        "is_paywall": False, "score": score, "consensus": 1,
                    })
        except Exception:
            continue

    def _parse_rss_url(rss_url, src_name, dom, is_paywall, limit_n=12):
        out_list = []
        try:
            r = requests.get(rss_url, headers=headers, timeout=5)
            if r.status_code != 200:
                return out_list
            root = ET.fromstring(r.content)
            cnt = 0
            for item in root.findall(".//item"):
                if cnt >= limit_n:
                    break
                raw_t = item.find("title")
                link_el = item.find("link")
                pub_el = item.find("pubDate")
                src_el = item.find("source")
                title = re.sub(r"\s*-\s*[^-]+$", "", raw_t.text if raw_t is not None else "").strip()
                link = (link_el.text if link_el is not None else "").strip()
                if not title or len(title) < 8 or not link or _is_noise_news(title):
                    continue
                if any(b in f"{link} {title}".lower() for b in NEWS_BLACKLIST):
                    continue
                pub_dt = _parse_rss_pubdt(pub_el.text if pub_el is not None else "")
                if pub_dt and not (start_dt <= pub_dt <= end_dt):
                    continue
                cid, cname, cw = _assign_topic_cluster(title)
                score = _score_news_impact(title, cw, pub_dt, end_dt, is_paywall=is_paywall)
                pub_str = pub_dt.strftime("%Y/%m/%d %H:%M") if pub_dt else ""
                real_src = (src_el.text.strip() if (src_el is not None and src_el.text) else src_name)
                cnt += 1
                out_list.append({
                    "source": real_src, "domain": dom, "title": title, "url": link,
                    "pub": pub_str, "pub_dt": pub_dt, "cluster_id": cid, "cluster_name": cname,
                    "is_paywall": is_paywall, "score": score, "consensus": 1,
                })
        except Exception:
            pass
        return out_list

    zh_sites = " OR ".join(f"site:{s['domain']}" for s in NEWS_WHITELIST if s["lang"] == "zh")
    tasks = [
        # 無關鍵字限制：台灣財經頭條 & 美國財經頭條（專門捕捉未知黑天鵝事件）
        ("https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=zh-TW&gl=TW&ceid=TW:zh-Hant", "財經頭條", "tw_biz", False, 20),
        ("https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en", "US Business", "us_biz", False, 12),
        # 專屬高優先政策救市 & 美股宏觀通道
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(f'({zh_sites}) (維持率 OR 限空令 OR 禁空令 OR 國安基金 OR 金管會 OR 證交所 OR 斷頭) after:{after_str} before:{before_str}')}&hl=zh-TW&gl=TW", "財經媒體", "zh_whitelist", False, 15),
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(f'({zh_sites}) (費半 OR 台積電ADR OR 輝達 OR VIX OR 聯準會 OR 升息 OR 降息) after:{after_str} before:{before_str}')}&hl=zh-TW&gl=TW", "財經媒體", "zh_whitelist", False, 15),
    ]
    for src in NEWS_WHITELIST:
        dom, lang = src["domain"], src["lang"]
        if lang == "zh":
            q = f"site:{dom} (台股 OR 美股 OR 盤前 OR 外資 OR 台積電 OR 融資) after:{after_str} before:{before_str}"
        else:
            q = f"site:{dom} (Taiwan stock OR TSMC OR Philadelphia Semiconductor OR NVIDIA OR Fed OR VIX) after:{after_str} before:{before_str}"
        rss_u = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl={'zh-TW' if lang == 'zh' else 'en-US'}&gl={'TW' if lang == 'zh' else 'US'}"
        tasks.append((rss_u, src["name"], dom, src["paywall"], 10))

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_parse_rss_url, *t) for t in tasks]
        for fut in futs:
            for item in fut.result():
                if item["title"] not in seen_titles:
                    seen_titles.add(item["title"])
                    raw_candidates.append(item)

    # 2. 跨媒體共識度偵測（核心：捕捉無歷史關鍵字的突發黑天鵝）
    for i, c1 in enumerate(raw_candidates):
        sources_set = {c1["source"]}
        for j, c2 in enumerate(raw_candidates):
            if i != j and _is_similar_event(c1["title"], c2["title"], threshold=0.38):
                sources_set.add(c2["source"])
        c1["consensus"] = len(sources_set)
        if c1["consensus"] >= 2:
            c1["score"] += (c1["consensus"] - 1) * 18.0

    # 3. 排序＋相似事件去重＋主題上限控管
    raw_candidates.sort(key=lambda x: x["score"], reverse=True)
    selected = []
    cluster_counts = {}
    for cand in raw_candidates:
        if len(selected) >= max_count:
            break
        if any(_is_similar_event(cand["title"], s["title"]) for s in selected):
            continue
        cid = cand["cluster_id"]
        if cluster_counts.get(cid, 0) >= 3:
            continue
        selected.append(cand)
        cluster_counts[cid] = cluster_counts.get(cid, 0) + 1

    if len(selected) < max_count:
        for cand in raw_candidates:
            if len(selected) >= max_count:
                break
            if cand in selected:
                continue
            if any(_is_similar_event(cand["title"], s["title"], threshold=0.6) for s in selected):
                continue
            selected.append(cand)

    return selected[:max_count]

@st.cache_data(ttl=900, show_spinner=False)
def fetch_tw50_ir_news(start_iso, end_iso, max_count=8):
    """擷取區間內 0050 成分股法說會相關新聞"""
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = datetime.fromisoformat(end_iso)
    after_str = (start_dt.date() - timedelta(days=1)).strftime("%Y-%m-%d")
    before_str = (end_dt.date() + timedelta(days=1)).strftime("%Y-%m-%d")
    start_ts = int(start_dt.timestamp())
    end_ts = int(end_dt.timestamp())

    headers = {"User-Agent": "Mozilla/5.0"}
    candidates = []
    seen_titles = set()

    # 1. 鉅亨網台股區間內篩選含「法說」且屬 0050 成分股的新聞
    for cat in ("tw_stock", "headline"):
        try:
            r_cn = requests.get(
                f"https://api.cnyes.com/media/api/v1/newslist/category/{cat}",
                params={"startAt": start_ts, "endAt": end_ts, "limit": 50},
                headers=headers,
                timeout=5,
            )
            if r_cn.status_code == 200:
                for it in r_cn.json().get("items", {}).get("data", []):
                    title = str(it.get("title", "")).strip()
                    nid = it.get("newsId")
                    pub_ts = it.get("publishAt", 0)
                    if not nid or "法說" not in title or title in seen_titles:
                        continue
                    pub_dt = datetime.fromtimestamp(pub_ts, TZ) if pub_ts else None
                    if not pub_dt or not (start_dt <= pub_dt <= end_dt):
                        continue
                    code, comp = _match_tw50_company(title)
                    if code:
                        seen_titles.add(title)
                        candidates.append({
                            "code": code, "company": comp, "title": title,
                            "url": f"https://news.cnyes.com/news/id/{nid}",
                            "source": "鉅亨網", "pub": pub_dt.strftime("%Y/%m/%d %H:%M"),
                            "pub_ts": pub_ts,
                        })
        except Exception:
            continue

    # 2. Google News RSS 中文白名單專搜「法說會 / 法說」
    zh_sites = " OR ".join(f"site:{s['domain']}" for s in NEWS_WHITELIST if s["lang"] == "zh")
    q = f"({zh_sites}) (法說會 OR 法說) after:{after_str} before:{before_str}"
    rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=zh-TW&gl=TW"
    try:
        r = requests.get(rss_url, headers=headers, timeout=6)
        if r.status_code == 200:
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:40]:
                raw_t = item.find("title")
                link_el = item.find("link")
                pub_el = item.find("pubDate")
                src_el = item.find("source")
                title = re.sub(r"\s*-\s*[^-]+$", "", raw_t.text if raw_t is not None else "").strip()
                link = (link_el.text if link_el is not None else "").strip()
                if not title or not link or "法說" not in title or title in seen_titles:
                    continue
                pub_dt = _parse_rss_pubdt(pub_el.text if pub_el is not None else "")
                if pub_dt and not (start_dt <= pub_dt <= end_dt):
                    continue
                code, comp = _match_tw50_company(title)
                if code:
                    seen_titles.add(title)
                    real_src = (src_el.text.strip() if (src_el is not None and src_el.text) else "財經媒體")
                    candidates.append({
                        "code": code, "company": comp, "title": title,
                        "url": link, "source": real_src,
                        "pub": pub_dt.strftime("%Y/%m/%d %H:%M") if pub_dt else "",
                        "pub_ts": int(pub_dt.timestamp()) if pub_dt else 0,
                    })
    except Exception:
        pass

    # 依時間新到舊排序，每家公司最多保留 1 則最具代表性新聞
    candidates.sort(key=lambda x: x["pub_ts"], reverse=True)
    selected, used_codes = [], set()
    for c in candidates:
        if len(selected) >= max_count:
            break
        if c["code"] in used_codes:
            continue
        selected.append(c)
        used_codes.add(c["code"])
    return selected

# ───────────────────────── 動態生成新版 AI 提示詞 ─────────────────────────
def build_external_ai_prompt(briefing):
    target_d = briefing["target_d"]
    tw_c = briefing["tw_card"]
    fl = briefing["flow"]
    mg = briefing["margin"]
    mg5 = briefing["margin_5d"]
    op = briefing["oi_pcr"]
    us = briefing["us"]
    news_list = briefing["news_list"]
    ir_list = briefing.get("ir_list", [])

    if news_list:
        news_lines = []
        for idx, n in enumerate(news_list, 1):
            pub_info = f"｜發布時間：{n['pub']}" if n.get("pub") else ""
            hot_info = f"｜跨媒體共識：{n['consensus']}家" if n.get("consensus", 1) >= 2 else ""
            news_lines.append(
                f"{idx}. [{n['title']}]({n['url']}) （媒體：{n['source']}{pub_info}{hot_info}｜網址：{n['url']}）"
            )
        news_sec = "\n".join(news_lines)
    else:
        news_sec = "1. （目前區間內未擷取到新聞網址）"

    if ir_list:
        ir_lines = []
        for idx, it in enumerate(ir_list, 1):
            pub_info = f"｜發布時間：{it['pub']}" if it.get("pub") else ""
            ir_lines.append(
                f"{idx}. 【{it['code']} {it['company']}】[{it['title']}]({it['url']}) （媒體：{it['source']}{pub_info}｜網址：{it['url']}）"
            )
        ir_sec = "\n".join(ir_lines)
    else:
        ir_sec = "（本區間內無 0050 成分股召開法說會之公開新聞）"

    if mg.get("ok"):
        m_pct = mg.get("margin_chg_pct")
        if m_pct is not None:
            m_pct_txt = f"增加 {abs(m_pct):.2f}%" if m_pct >= 0 else f"減少 {abs(m_pct):.2f}%"
            m_pct_part = f"，變動幅度：{m_pct_txt}"
        else:
            m_pct_part = ""
        m_avg_str = (
            f"｜五日平均餘額 {mg5['m_bal_avg']:,.2f} 億、五日平均增減 {mg5['m_chg_avg']:+.2f} 億"
            if mg5.get("m_bal_avg") is not None else ""
        )
        s_avg_str = (
            f"｜五日平均餘額 {mg5['s_bal_avg']:,.0f} 張、五日平均增減 {mg5['s_chg_avg']:+,.0f} 張"
            if mg5.get("s_bal_avg") is not None else ""
        )
        maint_part = f"｜大盤維持率 {mg['maint_ratio']:.1f}%" if mg.get("maint_ratio") is not None else ""
        margin_line = (
            f"- 融資餘額：{mg['margin_yi']:,.2f} 億（日增減 {mg['margin_chg_yi']:+.2f} 億{m_pct_part}{m_avg_str}{maint_part}）｜"
            f"融券：{mg['short_lots']:,d} 張（日增減 {mg['short_chg_lots']:+,d} 張{s_avg_str}）"
        )
    else:
        margin_line = "- 融資餘額：未取得（日增減：未取得｜變動幅度：未取得｜五日平均：未取得）｜融券：未取得（日增減：未取得｜五日平均：未取得）"

    fx_oi_str = op.get("fx_label", "未取得")

    prompt_text = f"""# 角色
「請擔任專業的台股短線策略分析師。根據我給的資料，為我分析下一個交易日的台股大盤走勢。
請依序評估以下四個維度：
1. 國際盤連動：最新美股四大指數表現、費城半導體指數漲跌幅，以及台積電 ADR 與台指期夜盤的收盤狀況。
2. 籌碼面動向：最近一日外資、投信、自營商的現貨買賣超金額，以及外資在台指期未平倉淨口數、融資融券的增減變化。
3. 技術面位階：加權指數目前相對於 5 日線、月線、季線的位置，以及量價關係是否背離。
4. 題材與風險：近期強勢主流族群（如 AI、半導體、重電或金融等），以及明天的重大財經事件或 0050 成分股法說會。
5. 資金面:
=>從匯率去看資金動向
=>看市場的分別流入什麼市場?流出什麼市場?
6. 看法總結
=> 目前多空力道誰佔上風？資金是在輪動還是撤出？
=>明天開盤的預估走勢（開高走低、開高走高、或低開震盪）與關鍵觀察時間點（如 9:30 前的量能）。

# 硬性規則
1. 新聞：放棄 Google News RSS 的加密重導向網址直接命令 AI改用「標題＋關鍵字」搜尋；讀不到的網址請用「標題＋媒體名稱」搜尋同一則報導，並從中挑出你覺得對於台股市場最有影響力的5篇去分析。 仍然讀不到的，標註「僅憑標題／未能讀取」，不得編造內容。
2. 所有論點必須引用下方提供的具體數字（例如「外資 -35.4 億」「收盤低於 5MA 1.2%」），禁止空泛形容，若提供資料過少，不足於提供分析使用，可自行上網搜尋，但需標示哪些是你去另外找的。
3. 區分「事實」與「推論」。
4. 不給單一「買／不買」標籤，要給「條件式」結論：在什麼價位或條件下可以買、什麼條件下不要買、何處停損。

# 輸入資料

## A. 新聞網址（共 {len(news_list)} 則）(主持人提供之晨會內容)
{news_sec}

## B. 交易日：{target_d.strftime('%Y/%m/%d')}（台股籌碼與日K基準日：{tw_c['date_str']}）

## C. 籌碼面（上市，億元）
- 外資現貨：當日 {fl['f1']:+.2f} 億｜近 5 日 {fl['f5']:+.2f} 億｜近 10 日 {fl['f10']:+.2f} 億
- 投信：當日 {fl['t1']:+.2f} 億｜近 5 日 {fl['t5']:+.2f} 億
- 自營商：當日 {fl['z1']:+.2f} 億
{margin_line}
- 外資期貨未平倉數量以及今日變化量：{fx_oi_str}

## D. 技術面
加權指數（^TWII）：
- 趨勢與均線位階：{tw_c['trend_fact']}
- 量能變化：{tw_c['vol_fact']}
- K 棒結構：{tw_c['kbar_fact']}
- 關鍵價位：{tw_c['levels_fact']}
- 條件式支撐壓力：{tw_c['cond_fact']}

## E. 隔夜國際市場(數值，變化%)
- 費半：{us['sox_close']:,.2f}（{us['sox_pct']:+.2f}%）
- 台積電 ADR：{us['tsm_close']:,.2f}（{us['tsm_pct']:+.2f}%）
- VIX：{us['vix_close']:.2f}（{us['vix_pct']:+.2f}%）
- 美債 10Y 殖利率：{us['tnx_close']:.2f}%（{us['tnx_pct']:+.2f}%）
- 台美匯率：{us['fx_close']:.2f}（{us['fx_chg']:+.3f} / {us['fx_pct']:+.2f}%）

## F. 0050 成分股法說會動態（區間內，共 {len(ir_list)} 則）
{ir_sec}

# 分析流程（請依序完成）
步驟 1：逐則整理新聞（含 0050 成分股法說會重點），並依照你挑選的八則新聞，輸出「事情發展」（發生什麼、關鍵數字、時間點），並放棄 Google News RSS 的加密重導向網址直接命令 AI改用「標題＋關鍵字」搜尋。
步驟 2：逐則分析「對台股大盤的影響」，除了分析字面上的因果關係，也去思考是否會有其他的連鎖反應，並標註利多／利空／、影響產業或個股
步驟 3：解讀籌碼面，透過籌碼面妳看到了什麼?
步驟 4：解讀技術面，指出趨勢位階、量價、關鍵支撐與壓力。
步驟 5 : 解讀資金面，透過外匯去了解外資動向，並且利用產業類別去分析資金去向
步驟 6：整合上述，找出「最可能的短線情境」

# 輸出格式（嚴格依此）
## 一、新聞重點（含 0050 成分股法說會）
| # | 事情發展（100字內） | 方向 | 影響標的 | 其他相關影響 |

## 二、籌碼面解讀
（哪些消息代表多方、哪些消息代表空方）
=>根據上述資訊，列出你的解讀及思考這些數據背後的意義
## 三、技術面解讀
（3~5 點，含明確支撐／壓力價位）

## 四、資金面解讀
=>

## 五、大盤短線展望（1~3 個交易日）
請用表格列出下一個交易日『偏多、震盪、偏空』三種劇本的觸發條件、關鍵支撐與壓力點位，以及對應的操作建議。」

- 基準情境（機率估計）：…
- 偏多情境（機率估計）：…
- 偏空情境（機率估計）：…
- 三者最關鍵的分歧訊號：…

## 六、風險與資料限制
- 本次分析哪些來源讀取失敗或只憑標題
- 缺值與異常值優先去網路找尋正確數據不得推論；如資料依舊缺失則標記說(缺值或異常)
- 市場上你認為還有甚麼還未反映在價格裡面的利多或利空消息，在此處提出來，警示我目前市場上還有什麼風險"""
    return prompt_text

def render_ask_ai_buttons_html(prompt_text):
    encoded_q = urllib.parse.quote(prompt_text)
    gpt_url = f"https://chatgpt.com/?q={encoded_q}"
    claude_url = f"https://claude.ai/new?q={encoded_q}"
    gemini_url = "https://gemini.google.com/app"
    prompt_json = json.dumps(prompt_text)

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:transparent;font-family:-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif;color:#ffffff}}
.ai-bar{{background:linear-gradient(90deg,rgba(255,200,61,.16),rgba(139,92,246,.20));border:1.5px solid rgba(255,200,61,.65);
  border-radius:14px;padding:13px 18px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}}
.ai-title{{font-weight:800;color:#FFC83D;font-size:1.05rem;display:flex;flex-direction:column;gap:4px}}
.ai-title small{{color:#f8fafc;font-weight:600;font-size:.86rem}}
.btn-group{{display:flex;gap:10px;flex-wrap:wrap;align-items:center}}
.ai-btn{{display:inline-flex;align-items:center;gap:7px;padding:9px 16px;border-radius:10px;font-weight:800;font-size:.95rem;
  text-decoration:none;color:#fff;cursor:pointer;border:1px solid rgba(255,255,255,.25);transition:all .15s ease;
  box-shadow:0 4px 12px rgba(0,0,0,.35);font-family:inherit}}
.ai-btn:hover{{transform:translateY(-2px);filter:brightness(1.12)}}
.btn-gpt{{background:linear-gradient(135deg,#10a37f,#0d8a6a)}}
.btn-gemini{{background:linear-gradient(135deg,#3b82f6,#8b5cf6)}}
.btn-claude{{background:linear-gradient(135deg,#d97706,#b45309)}}
.btn-copy{{background:#2a2436;color:#FFC83D;border-color:#FFC83D}}
#toast{{font-size:.88rem;color:#34d399;font-weight:800;display:none;width:100%;margin-top:4px}}
</style></head><body>
<div class="ai-bar">
  <div class="ai-title">
    <span>🚀 一鍵問問 AI（已自動替換為最新 10 則新聞、0050 法說會、籌碼與技術面數據）</span>
    <small>GPT／Claude 點擊即自動帶入對話框；Gemini 因 Google 官方不開放網址填入，點擊時已自動複製提示詞，進頁面直接按 Ctrl+V 貼上即可送出</small>
  </div>
  <div class="btn-group">
    <button type="button" class="ai-btn btn-gpt" onclick="openAI('gpt')">💬 問問 GPT</button>
    <button type="button" class="ai-btn btn-gemini" onclick="openAI('gemini')">✨ 問問 Gemini</button>
    <button type="button" class="ai-btn btn-claude" onclick="openAI('claude')">🧠 問問 Claude</button>
    <button type="button" class="ai-btn btn-copy" onclick="openAI('copy')">📋 僅複製提示詞</button>
  </div>
  <div id="toast"></div>
</div>
<script>
const PROMPT_TEXT = {prompt_json};
const URL_MAP = {{
  gpt: {json.dumps(gpt_url)},
  gemini: {json.dumps(gemini_url)},
  claude: {json.dumps(claude_url)}
}};

function syncCopyText(text) {{
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.top = '0';
  ta.style.left = '0';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  ta.setSelectionRange(0, text.length);
  try {{ document.execCommand('copy'); }} catch (e) {{}}
  document.body.removeChild(ta);
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    try {{ navigator.clipboard.writeText(text); }} catch (e) {{}}
  }}
}}

function openAI(mode) {{
  syncCopyText(PROMPT_TEXT);

  const t = document.getElementById('toast');
  if (mode === 'copy') {{
    t.innerText = '✅ 已成功複製最新提示詞到剪貼簿！';
    t.style.display = 'block';
    return;
  }}
  if (mode === 'gemini') {{
    t.innerText = '✅ 已自動複製提示詞！正在開啟 Gemini，進入後請直接按 Ctrl+V 貼上送出。';
  }} else {{
    t.innerText = '✅ 已同步複製提示詞並正在開啟對話視窗（若網址過長被截斷，直接按 Ctrl+V 貼上即可）！';
  }}
  t.style.display = 'block';
  window.open(URL_MAP[mode], '_blank', 'noopener,noreferrer');
}}
</script></body></html>"""

def _render_snapshot_cards(us_info):
    def _chg_html(pct_val, extra_chg=None):
        c = UP if pct_val >= 0 else DN
        arr = "▲" if pct_val > 0 else ("▼" if pct_val < 0 else "—")
        if extra_chg is not None:
            return f"<div class='snap-chg' style='color:{c}'>{arr} {extra_chg:+.2f}（{pct_val:+.2f}%）</div>"
        return f"<div class='snap-chg' style='color:{c}'>{arr} {pct_val:+.2f}%</div>"

    cards_html = f"""
    <div class="snap-grid">
      <div class="snap-card">
        <div class="snap-lbl">費半</div>
        <div class="snap-val">{us_info['sox_close']:,.2f}</div>
        {_chg_html(us_info['sox_pct'])}
      </div>
      <div class="snap-card">
        <div class="snap-lbl">台積電 ADR</div>
        <div class="snap-val">{us_info['tsm_close']:,.2f}</div>
        {_chg_html(us_info['tsm_pct'])}
      </div>
      <div class="snap-card">
        <div class="snap-lbl">VIX</div>
        <div class="snap-val">{us_info['vix_close']:,.2f}</div>
        {_chg_html(us_info['vix_pct'])}
      </div>
      <div class="snap-card">
        <div class="snap-lbl">美債 10Y 殖利率</div>
        <div class="snap-val">{us_info['tnx_close']:.2f}%</div>
        {_chg_html(us_info['tnx_pct'])}
      </div>
      <div class="snap-card">
        <div class="snap-lbl">匯率 (USD/TWD)</div>
        <div class="snap-val">{us_info['fx_close']:.2f}</div>
        {_chg_html(us_info['fx_pct'], extra_chg=us_info['fx_chg'])}
      </div>
    </div>
    """
    st.markdown(cards_html, unsafe_allow_html=True)

def _render_tech_card_box(title_label, card):
    if not card:
        st.warning(f"{title_label} 資料不足，無法產生技術面事實卡。")
        return
    html = f"""
    <div class="fact-box">
      <div style="font-size:1.05rem;font-weight:800;color:#ffffff;margin-bottom:6px">
        📊 {title_label}（基準日：{card['date_str']}）
      </div>
      <div><b>• 趨勢與均線位階：</b>{card['trend_fact']}</div>
      <div><b>• 量能變化：</b>{card['vol_fact']}</div>
      <div><b>• K 棒結構：</b>{card['kbar_fact']}</div>
      <div><b>• 關鍵價位：</b>{card['levels_fact']}</div>
      <div><b>• 條件式支撐壓力：</b>{card['cond_fact']}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def briefing_page():
    with st.container(key="vote_card"):
        st.markdown(
            "<div class='fl-h'>晨會"
            "<small>08:30 盤前簡報 & 一鍵問問 AI（自動彙整兩次晨會區間內 10 則高影響力新聞、0050 法說會、上市籌碼與大盤技術面）</small></div>",
            unsafe_allow_html=True,
        )
        with st.spinner("正在載入晨會簡報、證交所官方日線與成交金額、籌碼、跨媒體焦點新聞與 0050 法說會…"):
            tw_df = load_taiex_daily_verified()
            flows_all = last_15_flows()

        if tw_df.empty:
            st.error("無法取得台股歷史日線資料，請稍後再試。")
            return

        sched = get_schedule_state(tw_df)
        if sched["banner_state"] == "live":
            st.success(sched["banner_msg"])
        elif sched["banner_state"] == "waiting":
            st.info(sched["banner_msg"])
        else:
            st.warning(sched["banner_msg"])

        c1, c2 = st.columns([1, 1], vertical_alignment="bottom")
        archive_dates = sched["archive_dates"]
        sel_d = c1.selectbox(
            "📅 選擇晨會交易日",
            archive_dates,
            format_func=lambda d: f"{d:%Y/%m/%d}（週{WD[d.weekday()]}）",
        )

        prev_candidates = [d for d in _index_dates(tw_df) if d < sel_d]
        prev_d = max(prev_candidates) if prev_candidates else (sel_d - timedelta(days=1))
        news_start_dt = TZ.localize(datetime.combine(prev_d, dtime(8, 30)))
        news_end_dt = TZ.localize(datetime.combine(sel_d, dtime(8, 30)))
        gap_hours = int((news_end_dt - news_start_dt).total_seconds() // 3600)
        c2.info(f"📰 新聞與法說會自動擷取區間：{prev_d:%m/%d} 08:30 ～ {sel_d:%m/%d} 08:30（共 {gap_hours} 小時）")

        tw_card = compute_tech_fact_card(tw_df, sel_d, "加權指數 (^TWII)")
        if not tw_card:
            st.warning("所選日期的歷史資料不足以計算技術指標。")
            return

        sub_flows = [x for x in flows_all if x["dt"] < sel_d] or flows_all
        if sub_flows:
            f_last = sub_flows[-1]
            f1 = f_last["外資"] / 1e8
            t1 = f_last["投信"] / 1e8
            z1 = f_last["自營"] / 1e8
            f5 = sum(x["外資"] for x in sub_flows[-5:]) / 1e8
            f10 = sum(x["外資"] for x in sub_flows[-10:]) / 1e8
            t5 = sum(x["投信"] for x in sub_flows[-5:]) / 1e8
            ref_ymd = f_last["ymd"]
        else:
            f1 = t1 = z1 = f5 = f10 = t5 = 0.0
            ref_ymd = sel_d.strftime("%Y%m%d")

        recent_5 = sub_flows[-5:] if sub_flows else []
        m_bals_5 = [x["融資餘額"] for x in recent_5 if x.get("融資餘額") is not None]
        m_chgs_5 = [x["融資"] for x in recent_5 if x.get("融資") is not None]
        s_bals_5 = [x["融券餘額"] for x in recent_5 if x.get("融券餘額") is not None]
        s_chgs_5 = [x["融券"] for x in recent_5 if x.get("融券") is not None]

        margin_5d_dict = {
            "m_bal_avg": round(float(np.mean(m_bals_5)), 2) if m_bals_5 else None,
            "m_chg_avg": round(float(np.mean(m_chgs_5)), 2) if m_chgs_5 else None,
            "s_bal_avg": round(float(np.mean(s_bals_5)), 0) if s_bals_5 else None,
            "s_chg_avg": round(float(np.mean(s_chgs_5)), 0) if s_chgs_5 else None,
        }

        flow_dict = {
            "f1": round(f1, 2), "f5": round(f5, 2), "f10": round(f10, 2),
            "t1": round(t1, 2), "t5": round(t5, 2), "z1": round(z1, 2),
            "ymd": ref_ymd,
        }
        margin_info = twse_margin_day(ref_ymd)
        oi_pcr_info = fetch_taifex_oi_and_pcr_for_date(ref_ymd)
        us_info = fetch_overnight_us_market(sel_d)
        news_list = fetch_and_select_top10_news(
            news_start_dt.isoformat(),
            news_end_dt.isoformat(),
            max_count=MAX_NEWS_COUNT,
        )
        ir_list = fetch_tw50_ir_news(
            news_start_dt.isoformat(),
            news_end_dt.isoformat(),
            max_count=8,
        )

        briefing = {
            "target_d": sel_d,
            "tw_card": tw_card,
            "flow": flow_dict,
            "margin": margin_info,
            "margin_5d": margin_5d_dict,
            "oi_pcr": oi_pcr_info,
            "us": us_info,
            "news_list": news_list,
            "ir_list": ir_list,
        }

        prompt_text = build_external_ai_prompt(briefing)
        components.html(render_ask_ai_buttons_html(prompt_text), height=120, scrolling=False)

        with st.expander("📋 檢視／手動複製完整 AI 提示詞內容"):
            st.code(prompt_text, language="markdown")

        st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
        st.markdown("<div class='fl-h'>一、隔夜國際市場與台股籌碼快照</div>", unsafe_allow_html=True)
        _render_snapshot_cards(us_info)

        st.caption(
            f"📌 籌碼補充：外資當日 {flow_dict['f1']:+.2f} 億（近5日 {flow_dict['f5']:+.2f} 億）｜"
            f"投信當日 {flow_dict['t1']:+.2f} 億（近5日 {flow_dict['t5']:+.2f} 億）｜"
            f"自營商當日 {flow_dict['z1']:+.2f} 億｜{margin_info.get('label', '融資融券：未取得')}｜"
            f"外資期貨：{oi_pcr_info.get('fx_label', '未取得')}"
        )

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        st.markdown("<div class='fl-h'>二、技術面數據摘要</div>", unsafe_allow_html=True)
        _render_tech_card_box("加權指數 (^TWII)", tw_card)

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        st.markdown(f"<div class='fl-h'>三、最新精選白名單財經新聞（共 {len(news_list)} 則）</div>", unsafe_allow_html=True)
        if not news_list:
            st.info("目前區間內未抓取到符合條件的新聞。")
        else:
            for idx, n in enumerate(news_list, 1):
                pub_txt = f"<span>🕒 {n['pub']}</span>" if n.get("pub") else ""
                hot_badge = f"<span class='badge-hot'>🔥 跨媒體共識 ({n['consensus']}家)</span>" if n.get("consensus", 1) >= 2 else ""
                st.markdown(
                    f"""<div class="news-item">
                        <a href="{n['url']}" target="_blank" rel="noopener noreferrer">{idx}. {n['title']} ↗</a>
                        <div class="news-meta">
                            {hot_badge}
                            <span class="badge">{n['source']}</span>
                            <span class="badge">{n['cluster_name']}</span>
                            {pub_txt}
                        </div>
                    </div>""",
                    unsafe_allow_html=True,
                )

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        st.markdown(f"<div class='fl-h'>四、0050 成分股法說會動態（共 {len(ir_list)} 則）</div>", unsafe_allow_html=True)
        if not ir_list:
            st.info("本區間內無 0050 成分股召開法說會之公開新聞。")
        else:
            for idx, it in enumerate(ir_list, 1):
                pub_txt = f"<span>🕒 {it['pub']}</span>" if it.get("pub") else ""
                st.markdown(
                    f"""<div class="news-item">
                        <a href="{it['url']}" target="_blank" rel="noopener noreferrer">{idx}. 【{it['code']} {it['company']}】{it['title']} ↗</a>
                        <div class="news-meta">
                            <span class="badge-ir">0050 成分股法說會</span>
                            <span class="badge">{it['source']}</span>
                            {pub_txt}
                        </div>
                    </div>""",
                    unsafe_allow_html=True,
                )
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
    --bg: #0c0a12; --card: #15111c; --card2: #1e1829; --border: #332a47;
    --gold: #FFC83D; --up: #ff4d5a; --dn: #22c55e; --short: #38bdf8;
    --text: #f3f1fa; --muted: #a69ec0;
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
  .grp { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .pill-btn {
    cursor: pointer; border: 1px solid #4c3e6b; background: #261e36; color: #fff;
    padding: 6px 12px; border-radius: 9px; font-size: .82rem; font-weight: 700;
    transition: all .15s; display: inline-flex; align-items: center; gap: 5px;
  }
  .pill-btn:hover:not(:disabled) { background: #362b4d; border-color: var(--gold); transform: translateY(-1px); }
  .pill-btn:disabled { opacity: .4; cursor: not-allowed; }
  .pill-btn.gold { background: linear-gradient(135deg, #f59e0b, #FFC83D); color: #16111f; border-color: #FFC83D; }
  .pill-btn.long { background: linear-gradient(135deg, #dc2626, #ff4d5a); border-color: #ff4d5a; color: #fff; }
  .pill-btn.short { background: linear-gradient(135deg, #0284c7, #38bdf8); border-color: #38bdf8; color: #071320; }
  .pill-btn.close { background: linear-gradient(135deg, #6d28d9, #8b5cf6); border-color: #a78bfa; color: #fff; }
  .pill-btn.next { background: linear-gradient(135deg, #16a34a, #22c55e); border-color: #4ade80; color: #052010; font-size: .92rem; padding: 8px 18px; }
  .pill-btn.active { background: var(--gold); color: #16111f; border-color: var(--gold); }
  .pill-btn.sm { padding: 3px 8px; font-size: .74rem; border-radius: 6px; }
  .inp {
    background: #100c17; border: 1px solid #4c3e6b; color: #fff; border-radius: 8px;
    padding: 5px 9px; font-size: .84rem; font-weight: 700; outline: none;
  }
  .inp:focus { border-color: var(--gold); }
  .file-lbl {
    cursor: pointer; border: 1px dashed #60a5fa; background: rgba(59,130,246,.12);
    color: #bfdbfe; padding: 5px 11px; border-radius: 8px; font-size: .8rem; font-weight: 700;
  }
  .file-lbl.ok { border-color: #22c55e; background: rgba(34,197,94,.14); color: #86efac; }
  .file-lbl input { display: none; }

  .hud-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
  @media (max-width: 1100px) { .hud-grid { grid-template-columns: repeat(3, 1fr); } }
  .hud-card {
    background: linear-gradient(180deg, #211a2e, #171221); border: 1px solid #382d4f;
    border-radius: 12px; padding: 9px 12px; position: relative; overflow: hidden;
  }
  .hud-card::before { content: ""; position: absolute; left: 0; top: 0; width: 4px; height: 100%; background: var(--gold); }
  .hud-card.up::before { background: var(--up); }
  .hud-card.dn::before { background: var(--dn); }
  .hud-lbl { font-size: .74rem; color: var(--muted); font-weight: 700; }
  .hud-val { font-size: 1.24rem; font-weight: 900; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .hud-sub { font-size: .73rem; color: #c7c1dc; margin-top: 2px; font-variant-numeric: tabular-nums; }

  .charts-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
  @media (max-width: 980px) { .charts-grid { grid-template-columns: 1fr; } }
  .chart-box { background: #000; border: 1px solid #352b4a; border-radius: 14px; overflow: hidden; position: relative; }
  .chart-head {
    display: flex; justify-content: space-between; align-items: center; padding: 7px 12px;
    background: #14101d; border-bottom: 1px solid #2b233c; font-size: .85rem; font-weight: 800;
  }
  .chart-lg {
    position: absolute; left: 10px; top: 42px; z-index: 6; font-size: 11.5px; line-height: 1.5;
    color: #d6d2e6; pointer-events: none; text-shadow: 0 0 6px #000; font-variant-numeric: tabular-nums;
  }
  .chart-el { width: 100%; height: 370px; }

  .cockpit { display: grid; grid-template-columns: 1.35fr 1fr; gap: 12px; }
  @media (max-width: 1020px) { .cockpit { grid-template-columns: 1fr; } }
  .cp-box { background: var(--card2); border: 1px solid #392e52; border-radius: 13px; padding: 12px 14px; }
  .cp-title { font-size: .88rem; font-weight: 800; color: var(--gold); margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
  .order-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 9px; }
  .field-mini { display: flex; flex-direction: column; gap: 3px; }
  .field-mini label { font-size: .72rem; color: var(--muted); font-weight: 700; }
  .field-mini .inp { width: 100% !important; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 9px; }
  .grid-alloc { display: grid; grid-template-columns: 1fr 1.8fr; gap: 10px; align-items: end; margin-bottom: 9px; }
  .grid-alloc-btns { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  .grid-3 .pill-btn, .grid-alloc-btns .pill-btn { width: 100%; justify-content: center; }

  .maint-wrap { margin-top: 8px; background: #100c17; border: 1px solid #382d4f; border-radius: 9px; padding: 8px 10px; }
  .maint-track { height: 9px; background: #261e36; border-radius: 99px; overflow: hidden; margin-top: 5px; }
  .maint-fill { height: 100%; width: 100%; background: linear-gradient(90deg, #22c55e, #84cc16); transition: width .25s ease; }
  .maint-fill.warn { background: linear-gradient(90deg, #f59e0b, #f97316); }
  .maint-fill.danger { background: linear-gradient(90deg, #dc2626, #ff4d5a); }

  .event-feed {
    margin-top: 8px; max-height: 92px; overflow-y: auto; font-size: .78rem; line-height: 1.5;
    background: #0d0a13; border: 1px solid #2b233c; border-radius: 8px; padding: 6px 10px; color: #d6d2e6;
    font-variant-numeric: tabular-nums;
  }
  .result-banner {
    display: none; background: linear-gradient(135deg, rgba(255,200,61,.14), rgba(139,92,246,.22));
    border: 1.5px solid var(--gold); border-radius: 14px; padding: 14px 18px; margin-bottom: 12px;
  }
  .rank-badge {
    display: inline-flex; align-items: center; justify-content: center;
    width: 54px; height: 54px; border-radius: 14px; font-size: 1.9rem; font-weight: 900;
    background: linear-gradient(135deg, #f59e0b, #FFC83D); color: #16111f;
    box-shadow: 0 0 20px rgba(255,200,61,.45);
  }
  table { width: 100%; border-collapse: collapse; font-size: .79rem; font-variant-numeric: tabular-nums; margin-top: 8px; }
  th { background: #241c33; color: #d6d2e6; padding: 6px 8px; text-align: right; border-bottom: 1px solid #3c3057; }
  th.c, td.c { text-align: center; }
  td { padding: 6px 8px; text-align: right; border-bottom: 1px solid rgba(60,48,87,.45); }
  .up-txt { color: var(--up); font-weight: 800; }
  .dn-txt { color: var(--dn); font-weight: 800; }

  /* 專業可移動平倉 / 條件單浮動視窗 */
  .float-win {
    display: none; position: fixed; top: 90px; left: calc(50% - 230px); width: 460px; max-width: 94vw;
    z-index: 9999; background: rgba(23, 18, 34, 0.96); backdrop-filter: blur(12px);
    border: 1.5px solid var(--gold); border-radius: 15px;
    box-shadow: 0 18px 48px rgba(0,0,0,.72), 0 0 20px rgba(255,200,61,.16);
    overflow: hidden;
  }
  .fw-head {
    cursor: move; user-select: none; padding: 10px 14px;
    background: linear-gradient(90deg, #271e3b, #1d162c);
    border-bottom: 1px solid #41345e; display: flex; justify-content: space-between; align-items: center;
  }
  .fw-body { padding: 12px 14px; }
  .fw-stats {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px 10px;
    background: #100c17; border: 1px solid #352b4a; border-radius: 10px; padding: 8px 10px;
    font-size: .77rem; margin-bottom: 10px; font-variant-numeric: tabular-nums;
  }
  .fw-tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-bottom: 10px; }
  .fw-cond-list {
    margin-top: 10px; max-height: 115px; overflow-y: auto; background: #100c17;
    border: 1px solid #352b4a; border-radius: 9px; padding: 6px 9px; font-size: .76rem;
  }
  .cond-row {
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
    padding: 4px 0; border-bottom: 1px solid rgba(60,48,87,.45);
  }
  .cond-row:last-child { border-bottom: none; }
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
    <div class="hud-lbl">可用資金 (Cash)</div>
    <div class="hud-val" id="hudCash">1,000,000</div>
    <div class="hud-sub" id="hudCapUse">資金使用率 0.0%</div>
  </div>
  <div class="hud-card" id="hudPosCard">
    <div class="hud-lbl">目前持倉 / 未實現</div>
    <div class="hud-val" id="hudPos">空手</div>
    <div class="hud-sub" id="hudUnpnl">等待進場機會</div>
  </div>
  <div class="hud-card">
    <div class="hud-lbl">本局回撤 / 勝率</div>
    <div class="hud-val" id="hudMdd">0.00%</div>
    <div class="hud-sub" id="hudWr">已平倉 0 筆（勝率 —）</div>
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
  <div class="chart-box">
    <div class="chart-head">
      <div class="grp">
        <span style="color:#FFC83D;" id="idxTitle">📈 大盤指數</span>
        <button class="pill-btn sm" onclick="renderBothCharts(0, true)" title="重置雙圖視角">↺</button>
      </div>
      <span id="idxQuote" style="font-variant-numeric:tabular-nums;">—</span>
    </div>
    <div class="chart-lg" id="idxLegend"></div>
    <div class="chart-el" id="idxChartEl"></div>
  </div>
  <div class="chart-box">
    <div class="chart-head">
      <div class="grp">
        <span style="color:#60a5fa;" id="stkTitle">🎯 練習標的</span>
        <button class="pill-btn sm" onclick="renderBothCharts(0, true)" title="重置雙圖視角">↺</button>
      </div>
      <span id="stkQuote" style="font-variant-numeric:tabular-nums;">—</span>
    </div>
    <div class="chart-lg" id="stkLegend"></div>
    <div class="chart-el" id="stkChartEl"></div>
  </div>
</div>

<div class="cockpit">
  <div class="cp-box">
    <div class="cp-title">
      <span>🎯 下單與資金配置控制台</span>
      <span id="estCostTxt" style="font-size:.76rem;color:#c7c1dc;font-weight:600;">預估自備款：—</span>
    </div>

    <div class="grid-3">
      <button class="pill-btn active" id="modeCash" onclick="setTradeMode('cash')">💵 現股做多 (1x)</button>
      <button class="pill-btn" id="modeMargin" onclick="setTradeMode('margin')">⚡ 融資做多 (2.5x・6成)</button>
      <button class="pill-btn" id="modeShort" onclick="setTradeMode('short')">❄️ 融券放空 (9成保證金)</button>
    </div>

    <div class="grid-alloc">
      <div class="field-mini">
        <label>建倉 / 加碼張數 (1張=1000股)</label>
        <input type="number" id="inQty" class="inp" value="1" min="1" max="9999" step="1" oninput="updateEstCost()" />
      </div>
      <div class="field-mini">
        <label>快速資金配置</label>
        <div class="grid-alloc-btns">
          <button class="pill-btn" onclick="allocPct(0.25)">25%</button>
          <button class="pill-btn" onclick="allocPct(0.50)">50%</button>
          <button class="pill-btn" onclick="allocPct(0.75)">75%</button>
          <button class="pill-btn" onclick="allocPct(1.00)">All-in</button>
        </div>
      </div>
    </div>

    <div class="grid-3" style="margin-bottom:0;">
      <button class="pill-btn long" onclick="placeOrder('long')" style="padding:10px;">🔥 買進 / 加碼 (B)</button>
      <button class="pill-btn short" onclick="placeOrder('short')" style="padding:10px;">❄️ 放空 / 加碼 (S)</button>
      <button class="pill-btn close" id="btnClose" onclick="openCloseModal()" style="padding:10px;" disabled>⚡ 平倉 / 條件單 (C)</button>
    </div>
  </div>

  <div class="cp-box">
    <div class="cp-title">
      <span>⏱ 時間推進與信用風控</span>
      <span id="sltpStatus" style="font-size:.76rem;color:#c7c1dc;font-weight:600;">有效條件單：0 筆</span>
    </div>
    <div class="order-row">
      <button class="pill-btn next" onclick="stepDays(1)" style="flex:1.4;justify-content:center;">▶ 下一天 (+1日)</button>
      <button class="pill-btn" onclick="stepDays(5)">⏩ +5日</button>
      <button class="pill-btn" id="btnAuto" onclick="toggleAutoPlay()">⏯ 自動</button>
      <button class="pill-btn gold" onclick="finishRound()">🏁 結算看答案</button>
    </div>
    <div class="maint-wrap">
      <div style="display:flex;justify-content:space-between;font-size:.78rem;font-weight:700;">
        <span>信用維持率監控（低於 130% 強制追繳斷頭）</span>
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
          <th class="c">#</th><th class="c">模式</th><th class="c">進場日</th><th>進場價</th>
          <th class="c">出場日</th><th>出場價</th><th>張數</th><th>稅費+息</th><th>淨報酬%</th><th>淨損益(元)</th><th class="c">原因</th>
        </tr>
      </thead>
      <tbody id="logBody"><tr><td colspan="11" class="c" style="color:var(--muted);padding:12px;">尚無平倉紀錄</td></tr></tbody>
    </table>
  </div>
</div>

<!-- 專業可移動平倉 / 條件單浮動視窗 -->
<div class="float-win" id="closeModal">
  <div class="fw-head" id="closeModalHead">
    <span style="font-weight:900;color:var(--gold);font-size:.9rem;">⚡ 專業平倉 &amp; 智慧條件單（可拖曳移動）</span>
    <button class="pill-btn sm" onclick="hideCloseModal()">✕</button>
  </div>
  <div class="fw-body">
    <div class="fw-stats" id="fwStats"></div>
    <div class="fw-tabs">
      <button class="pill-btn active" id="tabMkt" onclick="switchFwTab('mkt')" style="justify-content:center;">⚡ 市價立即平倉</button>
      <button class="pill-btn" id="tabCond" onclick="switchFwTab('cond')" style="justify-content:center;">🎯 掛出智慧條件單</button>
    </div>

    <!-- 分頁 1：市價立即平倉 -->
    <div id="fwMktPane">
      <div class="grid-alloc" style="margin-bottom:8px;">
        <div class="field-mini">
          <label>平倉張數</label>
          <input type="number" id="fwMktQty" class="inp" value="1" min="1" step="1" oninput="updateMktPreview()" />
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
      <div id="fwMktPrev" style="font-size:.77rem;color:#c7c1dc;margin-bottom:9px;">—</div>
      <button class="pill-btn close" onclick="execMktClose()" style="width:100%;justify-content:center;padding:9px;">⚡ 確認市價平倉</button>
    </div>

    <!-- 分頁 2：智慧條件單 -->
    <div id="fwCondPane" style="display:none;">
      <div style="display:grid;grid-template-columns:1.25fr 1fr 0.85fr;gap:8px;margin-bottom:8px;">
        <div class="field-mini">
          <label>條件單類型</label>
          <select id="fwCondType" class="inp" onchange="onCondTypeChange()">
            <option value="sl">🛑 觸價停損 (Stop)</option>
            <option value="tp">🎉 觸價停利 (Limit)</option>
            <option value="trail">📐 移動停損 (%)</option>
          </select>
        </div>
        <div class="field-mini">
          <label id="fwCondValLbl">觸發價格</label>
          <input type="number" id="fwCondVal" class="inp" step="0.05" />
        </div>
        <div class="field-mini">
          <label>平倉張數</label>
          <input type="number" id="fwCondQty" class="inp" value="1" min="1" step="1" />
        </div>
      </div>
      <div class="grid-alloc-btns" style="margin-bottom:9px;">
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.25)">25%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.50)">50%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 0.75)">75%倉</button>
        <button class="pill-btn sm" onclick="setFwQty('fwCondQty', 1.00)">100%全平</button>
      </div>
      <button class="pill-btn gold" onclick="addCondOrder()" style="width:100%;justify-content:center;padding:9px;">📌 掛出條件單（繪製於 K 線）</button>
    </div>

    <!-- 有效條件單清單 -->
    <div class="fw-cond-list" id="fwCondList"></div>
  </div>
</div>

<script>
const BUILTIN_DATA = __INIT_DATA__;
const UP = '#ff4d5a', DN = '#22c55e', GOLD = '#FFC83D';
const MA_COLS = { 5: '#fbbf24', 10: '#60a5fa', 20: '#c084fc', 60: '#34d399', 240: '#f472b6' };
const chartMeta = { idx: null, stk: null };

let rawIdxBars = [], rawStkBars = [], rawStkName = '00631L.TW', rawIdxName = '加權指數 (^TWII)';
let alignedIdx = [], alignedStk = [];
let idxChart = null, stkChart = null, idxCs = null, stkCs = null, idxVs = null, stkVs = null;
let idxMaSer = {}, stkMaSer = {}, priceLines = [], autoTimer = null, condIdSeq = 1;

const G = {
  active: false, finished: false, isInfinite: false,
  startIdx: 0, curIdx: 0, endIdx: 0, roundLen: 60,
  initCap: 1000000, cash: 1000000, peakEq: 1000000, mdd: 0,
  totalFeeTax: 0, totalCreditCost: 0, mode: 'cash', pos: null,
  condOrders: [], // [{ id, type:'sl'|'tp'|'trail', triggerPrice, trailPct, qty }]
  trades: [], markers: [], events: [],
  feeRate: 0.001425 * 0.6, taxRate: 0.001, marginRatio: 0.60, marginRate: 0.065, shortFeeRate: 0.0008, shortMarginRatio: 0.90
};

const fmtN = (v) => Math.round(v).toLocaleString('zh-TW');
const fmtP = (v) => Number(v).toLocaleString('en', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const calDaysBetween = (d1, d2) => {
  const a = Date.parse(d1 + 'T00:00:00Z'), b = Date.parse(d2 + 'T00:00:00Z');
  return (Number.isFinite(a) && Number.isFinite(b)) ? Math.max(0, Math.round((b - a) / 86400000)) : 0;
};

// 需求 2：結構化操作紀錄，盲測顯示 [D+X]，結算後自動轉為 [YYYY-MM-DD]
function logEvent(msg, includeDate = true) {
  const bar = alignedStk[G.curIdx];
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
  renderBothCharts(0, false);
  refreshHUD();
  renderTradeLog();
  renderEventFeed();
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
  const cV = findCol(sample, ['成交量張','成交量','成交金額','volume']);
  if (!cD || !cC) throw new Error('找不到日期或收盤價欄位');
  const map = new Map();
  for (const r of rows) {
    const dt = parseSafeDate(r[cD]), c = toNum(r[cC]);
    if (!dt || !Number.isFinite(c) || c <= 0) continue;
    const o = Number.isFinite(toNum(r[cO])) ? toNum(r[cO]) : c;
    const h = Number.isFinite(toNum(r[cH])) ? toNum(r[cH]) : Math.max(o, c);
    const l = Number.isFinite(toNum(r[cL])) ? toNum(r[cL]) : Math.min(o, c);
    const v = Number.isFinite(toNum(r[cV])) ? toNum(r[cV]) : 0;
    map.set(dt, { time: dt, open: o, high: h, low: l, close: c, volume: v });
  }
  return { name: file.name.replace(/\.[^.]+$/, ''), bars: Array.from(map.values()).sort((a,b) => a.time.localeCompare(b.time)) };
}

function alignDatasets() {
  const idxMap = new Map(rawIdxBars.map(b => [b.time, b]));
  alignedIdx = []; alignedStk = [];
  for (const sb of rawStkBars) { const ib = idxMap.get(sb.time); if (ib) { alignedIdx.push(ib); alignedStk.push(sb); } }
  const isEtf = /^00\d+|ETF|正2|反1/i.test(rawStkName);
  G.taxRate = isEtf ? 0.001 : 0.003;
  document.getElementById('hudTaxRule').textContent = `手續費6折｜${isEtf ? 'ETF 稅 0.1%' : '個股稅 0.3%'}`;
}

function loadBuiltInData() {
  rawIdxBars = BUILTIN_DATA.idx || []; rawStkBars = BUILTIN_DATA.stk || [];
  rawIdxName = BUILTIN_DATA.idxName || '加權指數 (^TWII)'; rawStkName = BUILTIN_DATA.stkName || '00631L.TW';
  alignDatasets();
  document.getElementById('lblIdxFile').className = 'file-lbl ok';
  document.getElementById('lblStkFile').className = 'file-lbl ok';
  startNewRound();
}

// ---------- 圖表初始化（成交量獨立於右軸價格） ----------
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
  const vs = ch.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: '', lastValueVisible: false, priceLineVisible: false });
  vs.priceScale().applyOptions({ scaleMargins: { top: 0.80, bottom: 0 } });
  const maSer = {};
  for (const p in MA_COLS) maSer[p] = ch.addLineSeries({ color: MA_COLS[p], lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  return { ch, cs, vs, maSer };
}

// 需求 1：強制重設 X 軸位置與 Y 軸 autoScale，確保新開局直接就定位
function resetChartViewport(chart, cs, vs, containerId, n) {
  const el = document.getElementById(containerId);
  if (el && el.clientWidth > 0) chart.applyOptions({ width: el.clientWidth });
  chart.priceScale('right').applyOptions({ autoScale: true });
  cs.priceScale().applyOptions({ autoScale: true, scaleMargins: { top: 0.14, bottom: 0.24 } });
  vs.priceScale().applyOptions({ autoScale: true, scaleMargins: { top: 0.80, bottom: 0 } });
  chart.timeScale().resetTimeScale();
  chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - 55), to: n + 3 });
}

function updateLegend(meta, timeKey) {
  if (!meta || !meta.bars.length) return;
  const i = (timeKey && meta.idxMap.has(timeKey)) ? meta.idxMap.get(timeKey) : (meta.bars.length - 1);
  const b = meta.bars[i], prev = i > 0 ? meta.bars[i - 1] : b;
  const chg = b.close - prev.close, pct = prev.close ? (chg / prev.close * 100) : 0, c = chg >= 0 ? UP : DN;
  const dLabel = meta.blind ? (meta.timeToRel.get(b.time) || '') : b.time;
  const maHtml = [5, 10, 20, 60, 240].map(p => {
    const v = meta.maMaps[p].get(b.time);
    return `<span style="color:${MA_COLS[p]};font-weight:700;margin-right:8px;">MA${p} ${v != null ? fmtP(v) : '--'}</span>`;
  }).join('');
  document.getElementById(meta.legendId).innerHTML =
    `<b style="color:#fff">${dLabel}</b> 開 ${fmtP(b.open)} 高 ${fmtP(b.high)} 低 ${fmtP(b.low)} 收 <b style="color:${c}">${fmtP(b.close)}</b> <span style="color:${c}">(${chg>=0?'+':''}${pct.toFixed(2)}%)</span><br>${maHtml}`;
}

function initCharts() {
  const a = makeSingleChart('idxChartEl'), b = makeSingleChart('stkChartEl');
  idxChart = a.ch; idxCs = a.cs; idxVs = a.vs; idxMaSer = a.maSer;
  stkChart = b.ch; stkCs = b.cs; stkVs = b.vs; stkMaSer = b.maSer;
  idxChart.subscribeCrosshairMove(p => updateLegend(chartMeta.idx, typeof p.time === 'string' ? p.time : null));
  stkChart.subscribeCrosshairMove(p => updateLegend(chartMeta.stk, typeof p.time === 'string' ? p.time : null));
  window.addEventListener('resize', () => {
    idxChart.applyOptions({ width: document.getElementById('idxChartEl').clientWidth });
    stkChart.applyOptions({ width: document.getElementById('stkChartEl').clientWidth });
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
  vs.setData(bars.map((b, i) => ({ time: b.time, value: b.volume, color: b.close >= (i ? bars[i-1].close : b.open) ? 'rgba(255,77,90,.55)' : 'rgba(34,197,94,.55)' })));

  const maMaps = {};
  for (const p of [5, 10, 20, 60, 240]) {
    const arr = calcMA(bars, p); maSer[p].setData(arr);
    maMaps[p] = new Map(arr.map(x => [x.time, x.value]));
  }

  if (isStock) {
    cs.setMarkers(G.markers);
    priceLines.forEach(pl => { try { cs.removePriceLine(pl); } catch (_) {} }); priceLines = [];
    if (G.pos) {
      priceLines.push(cs.createPriceLine({ price: G.pos.avgPrice, color: GOLD, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `成本 ${G.pos.avgPrice.toFixed(2)}` }));
      for (const co of G.condOrders) {
        const col = co.type === 'tp' ? '#22c55e' : (co.type === 'trail' ? '#f59e0b' : '#ff4d5a');
        const lbl = co.type === 'tp' ? `停利 ${co.qty}張` : (co.type === 'trail' ? `移停 ${co.qty}張` : `停損 ${co.qty}張`);
        priceLines.push(cs.createPriceLine({ price: co.triggerPrice, color: col, lineWidth: 1, lineStyle: 1, axisLabelVisible: true, title: `${lbl} @${co.triggerPrice.toFixed(2)}` }));
      }
    }
  }

  const n = bars.length;
  if (resetView || !oldRange) {
    const snap = () => resetChartViewport(chart, cs, vs, containerId, n);
    snap();
    requestAnimationFrame(snap);
    setTimeout(() => { if (G.active && G.curIdx + 1 === n) snap(); }, 120);
  } else {
    chart.timeScale().setVisibleLogicalRange({ from: oldRange.from + shiftDelta, to: oldRange.to + shiftDelta });
  }

  const last = bars[n - 1], prev = n > 1 ? bars[n - 2] : last, chg = last.close - prev.close, pct = prev.close ? (chg / prev.close * 100) : 0, c = chg >= 0 ? UP : DN;
  if (isStock) {
    if (G.pos) {
      const mkt = last.close * G.pos.qty * 1000, ent = G.pos.avgPrice * G.pos.qty * 1000;
      const unPnl = G.pos.dir === 'long' ? (mkt - ent) : (ent - mkt), unPct = G.pos.ownCap > 0 ? (unPnl / G.pos.ownCap * 100) : 0;
      document.getElementById(quoteId).innerHTML = `<span style="color:${unPct>=0?UP:DN}">未實現損益 ${unPct>=0?'+':''}${unPct.toFixed(2)}%</span>`;
    } else {
      document.getElementById(quoteId).innerHTML = `<span style="color:var(--muted)">空手 (0.00%)</span>`;
    }
  } else {
    document.getElementById(quoteId).innerHTML = `<span style="color:${c}">${fmtP(last.close)} (${chg>=0?'+':''}${pct.toFixed(2)}%)</span>`;
  }

  const meta = { bars, idxMap, timeToRel, maMaps, legendId, blind };
  chartMeta[isStock ? 'stk' : 'idx'] = meta;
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
  stopAuto(); hideCloseModal();
  if (alignedStk.length < 130) return alert('對齊後資料不足 130 根，請上傳較長區間的檔案或使用內建資料。');
  G.initCap = Math.max(100000, (parseFloat(document.getElementById('inInitCap').value) || 100) * 10000);

  // 需求 3：支援「無限」模式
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
  G.active = true; G.finished = false; G.cash = G.initCap; G.peakEq = G.initCap; G.mdd = 0;
  G.totalFeeTax = 0; G.totalCreditCost = 0; G.pos = null; G.condOrders = []; G.trades = []; G.markers = []; G.events = [];

  document.getElementById('resultBanner').style.display = 'none';
  const roundTxt = G.isInfinite ? '無限模式（手動點擊結算）' : `預計推演 ${G.roundLen} 個交易日`;
  logEvent(`🎲 新開一局！初始資金 ${fmtN(G.initCap)} 元，${roundTxt}。進場後按 C 可開啟平倉與條件單視窗。`);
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
function getCurPrice() { return alignedStk[G.curIdx] ? alignedStk[G.curIdx].close : 0; }
function unitCashRequired(price, mode) {
  const amt = price * 1000;
  if (mode === 'cash') return amt * (1 + G.feeRate);
  if (mode === 'margin') return amt * (1 - G.marginRatio + G.feeRate);
  return amt * (G.shortMarginRatio + G.feeRate + G.taxRate + G.shortFeeRate);
}
function allocPct(ratio) {
  const p = getCurPrice(); if (!p || !G.active || G.finished) return;
  document.getElementById('inQty').value = Math.max(1, Math.floor((G.cash * ratio) / unitCashRequired(p, G.mode)));
  updateEstCost();
}
function updateEstCost() {
  const p = getCurPrice(), q = Math.max(1, parseInt(document.getElementById('inQty').value, 10) || 1); if (!p) return;
  document.getElementById('estCostTxt').textContent = `預估需自備款：${fmtN(unitCashRequired(p, G.mode) * q)} 元（可用 ${fmtN(G.cash)} 元）`;
}

function placeOrder(dir) {
  if (!G.active || G.finished) return;
  const bar = alignedStk[G.curIdx], p = bar.close;
  const qty = Math.max(1, parseInt(document.getElementById('inQty').value, 10) || 1);
  const useMode = dir === 'short' ? 'short' : (G.mode === 'margin' ? 'margin' : 'cash');
  if (G.pos && G.pos.dir !== dir) closePosition('反手全平');

  const amt = p * qty * 1000, fee = amt * G.feeRate;
  let cashNeed = 0, loan = 0, ownCap = 0, entryTax = 0, bFee = 0;
  if (dir === 'long') {
    if (useMode === 'margin') { loan = amt * G.marginRatio; ownCap = amt - loan; cashNeed = ownCap + fee; }
    else { ownCap = amt; cashNeed = amt + fee; }
  } else {
    entryTax = amt * G.taxRate; bFee = amt * G.shortFeeRate; ownCap = amt * G.shortMarginRatio; cashNeed = ownCap + fee + entryTax + bFee;
  }
  if (cashNeed > G.cash + 1) return alert(`可用資金不足！需要 ${fmtN(cashNeed)} 元，目前僅餘 ${fmtN(G.cash)} 元。`);

  G.cash -= cashNeed; G.totalFeeTax += (fee + entryTax); G.totalCreditCost += bFee;
  const isAdd = !!G.pos;
  if (!G.pos) {
    G.pos = { dir, mode: useMode, qty, avgPrice: p, ownCap, loan, entryIdx: G.curIdx, entryDate: bar.time, entryFeeTax: fee + entryTax, entryCredit: bFee, highSince: p, lowSince: p };
  } else {
    const newQty = G.pos.qty + qty;
    G.pos.avgPrice = (G.pos.avgPrice * G.pos.qty + p * qty) / newQty; G.pos.qty = newQty;
    G.pos.ownCap += ownCap; G.pos.loan += loan; G.pos.entryFeeTax += (fee + entryTax); G.pos.entryCredit += bFee;
    if (G.pos.loan > 0) G.pos.mode = 'margin';
  }
  const modeLbl = G.pos.mode === 'margin' ? '融資多' : (G.pos.mode === 'short' ? '融券空' : '現股多');
  const actLbl = isAdd ? '加碼' : '建倉';
  G.markers.push({ time: bar.time, position: dir === 'long' ? 'belowBar' : 'aboveBar', color: dir === 'long' ? UP : '#38bdf8', shape: dir === 'long' ? 'arrowUp' : 'arrowDown', text: `${dir==='long'?'🔥':'❄️'}${qty}張` });
  logEvent(`${dir==='long'?'🔥':'❄️'} <b>${modeLbl}${actLbl} ${qty} 張</b> @ ${fmtP(p)}（自備 ${fmtN(ownCap)} 元）`);
  renderBothCharts(0, false); refreshHUD();
}

function closePosition(reason, forcedPrice = null, closeQty = null) {
  if (!G.pos) return;
  const bar = alignedStk[G.curIdx], xp = forcedPrice !== null ? forcedPrice : bar.close;
  const pos = G.pos, q = (closeQty !== null && closeQty > 0 && closeQty < pos.qty) ? closeQty : pos.qty;
  const ratio = q / pos.qty, isPartial = q < pos.qty;

  const shares = q * 1000, exitAmt = xp * shares, entryAmt = pos.avgPrice * shares;
  const ownCapPart = pos.ownCap * ratio, loanPart = pos.loan * ratio;
  const entryFeeTaxPart = pos.entryFeeTax * ratio, entryCreditPart = pos.entryCredit * ratio;
  const xFee = exitAmt * G.feeRate, cdays = calDaysBetween(pos.entryDate, bar.time);
  let xTax = 0, creditInt = 0, gross = 0;

  if (pos.dir === 'long') {
    xTax = exitAmt * G.taxRate; creditInt = loanPart > 0 ? (loanPart * G.marginRate * (cdays / 365.0)) : 0;
    gross = exitAmt - entryAmt; G.cash += (exitAmt - loanPart - xFee - xTax - creditInt);
  } else {
    gross = entryAmt - exitAmt; G.cash += (ownCapPart + gross - xFee);
  }
  G.totalFeeTax += (xFee + xTax); G.totalCreditCost += creditInt;
  const totalCost = entryFeeTaxPart + entryCreditPart + xFee + xTax + creditInt, netPnl = gross - totalCost;
  const retPct = ownCapPart > 0 ? (netPnl / ownCapPart * 100) : 0;
  const modeLbl = pos.mode === 'margin' ? '融資多' : (pos.mode === 'short' ? '融券空' : '現股多');

  G.trades.push({
    no: G.trades.length + 1, mode: modeLbl, dir: pos.dir,
    entryDay: `D+${pos.entryIdx - G.startIdx}`, entryDate: pos.entryDate, entryPrice: pos.avgPrice,
    exitDay: `D+${G.curIdx - G.startIdx}`, exitDate: bar.time, exitPrice: xp,
    qty: q, cost: totalCost, retPct, netPnl, reason
  });
  G.markers.push({
    time: bar.time, position: pos.dir === 'long' ? 'aboveBar' : 'belowBar',
    color: isPartial ? '#f59e0b' : (netPnl >= 0 ? GOLD : '#a78bfa'), shape: 'circle',
    text: `${isPartial ? '減' + q + '張' : '平'}(${retPct>=0?'+':''}${retPct.toFixed(1)}%)`
  });
  logEvent(`${isPartial?'✂️':'⚡'} <b>${reason}</b>（${modeLbl} ${q}張）@ ${fmtP(xp)} → 淨損益 <b class="${netPnl>=0?'up-txt':'dn-txt'}">${fmtN(netPnl)} 元 (${retPct>=0?'+':''}${retPct.toFixed(2)}%)</b>`);

  if (isPartial) {
    pos.qty -= q; pos.ownCap -= ownCapPart; pos.loan -= loanPart;
    pos.entryFeeTax -= entryFeeTaxPart; pos.entryCredit -= entryCreditPart;
    G.condOrders.forEach(co => { if (co.qty > pos.qty) co.qty = pos.qty; });
  } else {
    G.pos = null; G.condOrders = []; hideCloseModal();
  }
  renderBothCharts(0, false); refreshHUD(); renderTradeLog();
}

// ---------- 專業可移動平倉 / 條件單視窗邏輯 ----------
function openCloseModal() {
  if (!G.pos || !G.active || G.finished) return;
  document.getElementById('closeModal').style.display = 'block';
  document.getElementById('fwMktQty').value = G.pos.qty;
  document.getElementById('fwCondQty').value = G.pos.qty;
  onCondTypeChange();
  refreshCloseModal();
}
function hideCloseModal() { document.getElementById('closeModal').style.display = 'none'; }
function switchFwTab(t) {
  document.getElementById('tabMkt').classList.toggle('active', t === 'mkt');
  document.getElementById('tabCond').classList.toggle('active', t === 'cond');
  document.getElementById('fwMktPane').style.display = t === 'mkt' ? 'block' : 'none';
  document.getElementById('fwCondPane').style.display = t === 'cond' ? 'block' : 'none';
}
function setFwQty(inpId, ratio) {
  if (!G.pos) return;
  document.getElementById(inpId).value = Math.max(1, Math.min(G.pos.qty, Math.round(G.pos.qty * ratio)));
  if (inpId === 'fwMktQty') updateMktPreview();
}
function onCondTypeChange() {
  if (!G.pos) return;
  const t = document.getElementById('fwCondType').value, p = getCurPrice(), valEl = document.getElementById('fwCondVal'), lbl = document.getElementById('fwCondValLbl');
  if (t === 'trail') { lbl.textContent = '回檔觸發 (%)'; valEl.step = '0.5'; valEl.value = '5'; }
  else if (t === 'sl') { lbl.textContent = '停損觸發價'; valEl.step = '0.05'; valEl.value = (G.pos.dir === 'long' ? p * 0.95 : p * 1.05).toFixed(2); }
  else { lbl.textContent = '停利觸發價'; valEl.step = '0.05'; valEl.value = (G.pos.dir === 'long' ? p * 1.10 : p * 0.90).toFixed(2); }
}
function updateMktPreview() {
  if (!G.pos) return;
  const q = Math.max(1, Math.min(G.pos.qty, parseInt(document.getElementById('fwMktQty').value, 10) || 1));
  const p = getCurPrice(), gross = (G.pos.dir === 'long' ? (p - G.pos.avgPrice) : (G.pos.avgPrice - p)) * q * 1000;
  document.getElementById('fwMktPrev').innerHTML = `以現價 <b>${fmtP(p)}</b> 平倉 <b>${q} 張</b>（剩餘 ${G.pos.qty - q} 張），預估毛損益 <b class="${gross>=0?'up-txt':'dn-txt'}">${fmtN(gross)} 元</b>`;
}
function execMktClose() {
  if (!G.pos) return;
  const q = Math.max(1, Math.min(G.pos.qty, parseInt(document.getElementById('fwMktQty').value, 10) || 1));
  closePosition(q < G.pos.qty ? `市價減碼 ${q} 張` : '市價全平', null, q);
}
function addCondOrder() {
  if (!G.pos) return;
  const type = document.getElementById('fwCondType').value, rawV = parseFloat(document.getElementById('fwCondVal').value);
  const qty = Math.max(1, Math.min(G.pos.qty, parseInt(document.getElementById('fwCondQty').value, 10) || 1));
  if (!Number.isFinite(rawV) || rawV <= 0) return alert('請輸入有效的觸發價或回檔 %');
  const triggerPrice = type === 'trail' ? (G.pos.dir === 'long' ? G.pos.highSince * (1 - rawV / 100) : G.pos.lowSince * (1 + rawV / 100)) : rawV;
  G.condOrders.push({ id: condIdSeq++, type, triggerPrice, trailPct: type === 'trail' ? rawV : 0, qty });
  const nm = type === 'tp' ? '觸價停利' : (type === 'trail' ? `移動停損(${rawV}%)` : '觸價停損');
  logEvent(`📌 掛出條件單：<b>${nm} ${qty} 張</b> @ 觸發價 ${fmtP(triggerPrice)}`);
  renderBothCharts(0, false); refreshHUD();
}
function cancelCondOrder(id) {
  const target = G.condOrders.find(x => x.id === id);
  G.condOrders = G.condOrders.filter(x => x.id !== id);
  if (target) {
    const nm = target.type === 'tp' ? '觸價停利' : (target.type === 'trail' ? `移動停損(${target.trailPct}%)` : '觸價停損');
    logEvent(`🗑️ 撤銷條件單：<b>${nm} ${target.qty} 張</b> @ ${fmtP(target.triggerPrice)}`);
  }
  renderBothCharts(0, false); refreshHUD();
}
function refreshCloseModal() {
  const modal = document.getElementById('closeModal');
  if (!G.pos || modal.style.display !== 'block') return;
  const p = getCurPrice(), pos = G.pos, mkt = p * pos.qty * 1000, ent = pos.avgPrice * pos.qty * 1000;
  const unPnl = pos.dir === 'long' ? (mkt - ent) : (ent - mkt), unPct = pos.ownCap > 0 ? (unPnl / pos.ownCap * 100) : 0;
  const realized = G.trades.reduce((a, t) => a + t.netPnl, 0);
  const mLbl = pos.mode === 'margin' ? '🔥 融資多' : (pos.mode === 'short' ? '❄️ 融券空' : '🔥 現股多');
  document.getElementById('fwStats').innerHTML = `
    <div>可用資金：<b>${fmtN(G.cash)} 元</b></div>
    <div>持倉：<b>${mLbl} ${pos.qty} 張</b></div>
    <div>均價 / 現價：<b>${fmtP(pos.avgPrice)} / ${fmtP(p)}</b></div>
    <div>未實現：<b class="${unPnl>=0?'up-txt':'dn-txt'}">${fmtN(unPnl)} (${unPct>=0?'+':''}${unPct.toFixed(2)}%)</b></div>
    <div style="grid-column:1/-1;">本局累積已實現盈虧：<b class="${realized>=0?'up-txt':'dn-txt'}">${fmtN(realized)} 元</b></div>`;
  updateMktPreview();
  const cl = document.getElementById('fwCondList');
  if (!G.condOrders.length) {
    cl.innerHTML = '<div style="color:var(--muted);text-align:center;padding:4px;">目前無有效條件單</div>';
  } else {
    cl.innerHTML = G.condOrders.map(co => {
      const nm = co.type === 'tp' ? '🎉 停利' : (co.type === 'trail' ? `📐 移停(${co.trailPct}%)` : '🛑 停損');
      return `<div class="cond-row"><span><b>${nm}</b> ｜ 觸發 <b>${fmtP(co.triggerPrice)}</b> ｜ ${co.qty} 張</span><button class="pill-btn sm" onclick="cancelCondOrder(${co.id})">撤單</button></div>`;
    }).join('');
  }
}

function initDragModal() {
  const win = document.getElementById('closeModal'), hd = document.getElementById('closeModalHead');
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

// ---------- 時間推進與條件單盤中觸價檢查 ----------
function stepDays(n) {
  if (!G.active || G.finished) return;
  let moved = 0;
  for (let s = 0; s < n; s++) {
    if (G.curIdx >= alignedStk.length - 1) {
      stopAuto();
      if (G.isInfinite) {
        logEvent('📌 已推進至歷史資料最後一天，請點擊「🏁 結算看答案」進行結算。');
      } else {
        finishRound();
        return;
      }
      break;
    }
    if (!G.isInfinite && G.curIdx >= G.endIdx) { finishRound(); return; }

    G.curIdx++; moved++;
    const bar = alignedStk[G.curIdx];
    if (G.pos) {
      G.pos.highSince = Math.max(G.pos.highSince, bar.high);
      G.pos.lowSince = Math.min(G.pos.lowSince, bar.low);
      // 更新移動停損線
      for (const co of G.condOrders) {
        if (co.type === 'trail') {
          co.triggerPrice = G.pos.dir === 'long'
            ? Math.max(co.triggerPrice, G.pos.highSince * (1 - co.trailPct / 100))
            : Math.min(co.triggerPrice, G.pos.lowSince * (1 + co.trailPct / 100));
        }
      }
      // 1. 維持率強制斷頭 (<130%)
      if (G.pos.mode === 'margin' && G.pos.loan > 0 && (bar.low * G.pos.qty * 1000 / G.pos.loan) * 100 < 130) {
        closePosition('💀 融資維持率 <130% 斷頭', Math.min(bar.open, G.pos.loan * 1.3 / (G.pos.qty * 1000))); break;
      } else if (G.pos.mode === 'short' && ((G.pos.avgPrice * (1 + G.shortMarginRatio)) / bar.high) * 100 < 130) {
        closePosition('💀 融券維持率 <130% 追繳回補', Math.max(bar.open, G.pos.avgPrice * (1 + G.shortMarginRatio) / 1.3)); break;
      }
      // 2. 逐筆檢核智慧條件單
      for (const co of [...G.condOrders]) {
        if (!G.pos) break;
        let hit = false, execPx = co.triggerPrice;
        if (G.pos.dir === 'long') {
          if ((co.type === 'sl' || co.type === 'trail') && bar.low <= co.triggerPrice) { hit = true; execPx = Math.min(bar.open, co.triggerPrice); }
          else if (co.type === 'tp' && bar.high >= co.triggerPrice) { hit = true; execPx = Math.max(bar.open, co.triggerPrice); }
        } else {
          if ((co.type === 'sl' || co.type === 'trail') && bar.high >= co.triggerPrice) { hit = true; execPx = Math.max(bar.open, co.triggerPrice); }
          else if (co.type === 'tp' && bar.low <= co.triggerPrice) { hit = true; execPx = Math.min(bar.open, co.triggerPrice); }
        }
        if (hit) {
          G.condOrders = G.condOrders.filter(x => x.id !== co.id);
          const lbl = co.type === 'tp' ? '🎉 條件單停利' : (co.type === 'trail' ? '📐 移動停損觸發' : '🛑 條件單停損');
          closePosition(lbl, execPx, Math.min(co.qty, G.pos.qty));
        }
      }
    }
    const eq = computeEquity(); if (eq > G.peakEq) G.peakEq = eq; G.mdd = Math.min(G.mdd, (eq / G.peakEq - 1) * 100);
    if (!G.isInfinite && G.curIdx >= G.endIdx) { finishRound(); return; }
    if (G.isInfinite && G.curIdx >= alignedStk.length - 1) {
      stopAuto();
      logEvent('📌 已推進至歷史資料最後一天，請點擊「🏁 結算看答案」進行結算。');
      break;
    }
  }
  if (moved > 0) {
    renderBothCharts(moved, false);
    refreshHUD();
  }
}

function toggleAutoPlay() {
  if (autoTimer) { stopAuto(); return; }
  if (!G.active || G.finished) return;
  document.getElementById('btnAuto').textContent = '⏸ 暫停';
  autoTimer = setInterval(() => { if (!G.active || G.finished) { stopAuto(); return; } stepDays(1); }, 550);
}

function computeEquity() {
  if (!G.pos) return G.cash;
  const p = getCurPrice(), pos = G.pos, mktVal = p * pos.qty * 1000, entryAmt = pos.avgPrice * pos.qty * 1000;
  if (pos.dir === 'long') {
    const accInt = pos.loan > 0 ? pos.loan * G.marginRate * (calDaysBetween(pos.entryDate, alignedStk[G.curIdx].time) / 365.0) : 0;
    return G.cash + (mktVal - pos.loan - accInt);
  }
  return G.cash + pos.ownCap + (entryAmt - mktVal);
}

function finishRound() {
  stopAuto(); hideCloseModal(); if (!G.active || G.finished) return;
  if (G.pos) closePosition('🏁 回合結束結算');
  G.finished = true;
  renderBothCharts(0, false);
  refreshHUD();
  renderTradeLog();
  renderEventFeed(); // 需求 2：結算後右下角操作列表全部改為實際日期
  const eq = computeEquity(), totRet = (eq / G.initCap - 1) * 100;
  const stkBh = (alignedStk[G.curIdx].close / alignedStk[G.startIdx].close - 1) * 100;
  const idxBh = (alignedIdx[G.curIdx].close / alignedIdx[G.startIdx].close - 1) * 100;
  const alpha = totRet - stkBh;
  const daysPlayed = G.curIdx - G.startIdx;
  const rank = (totRet >= 15 || alpha >= 10) ? 'S' : ((totRet >= 5 || alpha >= 3) ? 'A' : (totRet >= 0 ? 'B' : (totRet >= -8 ? 'C' : 'D')));
  const rb = document.getElementById('resultBanner');
  rb.style.display = 'block';
  rb.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:14px;"><div style="display:flex;align-items:center;gap:14px;"><div class="rank-badge">${rank}</div><div><div style="font-size:1.1rem;font-weight:900;color:var(--gold);">🏁 本局揭曉：${rawStkName}（${alignedStk[G.startIdx].time} ～ ${alignedStk[G.curIdx].time}，共 ${daysPlayed} 交易日）</div><div style="font-size:.88rem;margin-top:3px;">你的總報酬：<b class="${totRet>=0?'up-txt':'dn-txt'}">${totRet>=0?'+':''}${totRet.toFixed(2)}%</b>（${fmtN(eq - G.initCap)} 元）｜標的 B&H：<b>${stkBh>=0?'+':''}${stkBh.toFixed(2)}%</b>｜大盤同期：<b>${idxBh>=0?'+':''}${idxBh.toFixed(2)}%</b>｜超額報酬 (Alpha)：<b class="${alpha>=0?'up-txt':'dn-txt'}">${alpha>=0?'+':''}${alpha.toFixed(2)}%</b></div></div></div><button class="pill-btn gold" onclick="startNewRound()">🎲 再來一局</button></div>`;
}

function refreshHUD() {
  const eq = computeEquity(), totRet = (eq / G.initCap - 1) * 100;
  document.getElementById('hudEq').textContent = fmtN(eq);
  document.getElementById('hudRet').innerHTML = `總報酬 <b class="${totRet>=0?'up-txt':'dn-txt'}">${totRet>=0?'+':''}${totRet.toFixed(2)}%</b>`;
  document.getElementById('hudEqCard').className = `hud-card ${totRet>=0?'up':'dn'}`;
  document.getElementById('hudCash').textContent = fmtN(G.cash);
  document.getElementById('hudCapUse').textContent = `資金使用率 ${Math.max(0, Math.min(100, (1 - G.cash / Math.max(1, eq)) * 100)).toFixed(1)}%`;

  const p = getCurPrice();
  if (G.pos) {
    const pos = G.pos, mkt = p * pos.qty * 1000, ent = pos.avgPrice * pos.qty * 1000;
    const unPnl = pos.dir === 'long' ? (mkt - ent) : (ent - mkt), unPct = pos.ownCap > 0 ? (unPnl / pos.ownCap * 100) : 0;
    const mLbl = pos.mode === 'margin' ? '融資多' : (pos.mode === 'short' ? '融券空' : '現股多');
    document.getElementById('hudPos').textContent = `${mLbl} ${pos.qty} 張`;
    document.getElementById('hudUnpnl').innerHTML = `均價 ${fmtP(pos.avgPrice)}｜<b class="${unPnl>=0?'up-txt':'dn-txt'}">${fmtN(unPnl)} (${unPct>=0?'+':''}${unPct.toFixed(2)}%)</b>`;
    document.getElementById('hudPosCard').className = `hud-card ${unPnl>=0?'up':'dn'}`;
    document.getElementById('btnClose').disabled = false;
    document.getElementById('sltpStatus').textContent = `有效條件單：${G.condOrders.length} 筆`;
    const mf = document.getElementById('maintFill'), mv = document.getElementById('maintVal');
    if (pos.mode === 'margin' && pos.loan > 0) {
      const r = (mkt / pos.loan) * 100; mv.textContent = `融資維持率 ${r.toFixed(1)}%`; mv.style.color = r < 140 ? UP : (r < 155 ? GOLD : '#86efac');
      mf.style.width = `${Math.max(5, Math.min(100, (r - 120) / 80 * 100))}%`; mf.className = `maint-fill ${r<140?'danger':(r<155?'warn':'')}`;
    } else if (pos.mode === 'short') {
      const r = ((pos.avgPrice * (1 + G.shortMarginRatio)) / p) * 100; mv.textContent = `融券維持率 ${r.toFixed(1)}%`; mv.style.color = r < 140 ? UP : (r < 155 ? GOLD : '#86efac');
      mf.style.width = `${Math.max(5, Math.min(100, (r - 120) / 80 * 100))}%`; mf.className = `maint-fill ${r<140?'danger':(r<155?'warn':'')}`;
    } else { mv.textContent = '現股持倉（無追繳風險）'; mv.style.color = '#86efac'; mf.style.width = '100%'; mf.className = 'maint-fill'; }
  } else {
    document.getElementById('hudPos').textContent = '空手'; document.getElementById('hudUnpnl').textContent = '等待進場機會';
    document.getElementById('hudPosCard').className = 'hud-card'; document.getElementById('btnClose').disabled = true;
    document.getElementById('sltpStatus').textContent = '有效條件單：0 筆';
    document.getElementById('maintVal').textContent = '無信用部位（安全）'; document.getElementById('maintVal').style.color = '#86efac';
    document.getElementById('maintFill').style.width = '100%'; document.getElementById('maintFill').className = 'maint-fill';
  }
  const wins = G.trades.filter(t => t.netPnl > 0).length;
  document.getElementById('hudMdd').textContent = `${G.mdd.toFixed(2)}%`;
  document.getElementById('hudWr').textContent = `已平倉 ${G.trades.length} 筆（勝率 ${G.trades.length ? (wins/G.trades.length*100).toFixed(0)+'%' : '—'}）`;
  document.getElementById('hudCost').textContent = `${fmtN(G.totalFeeTax + G.totalCreditCost)} 元`;
  const elapsed = G.curIdx - G.startIdx;
  document.getElementById('hudDay').textContent = G.isInfinite ? `Day ${elapsed} / ∞` : `Day ${elapsed} / ${G.roundLen}`;
  const blind = document.getElementById('chkBlind').checked && !G.finished;
  document.getElementById('hudDateMask').textContent = blind ? '日期盲測隱藏中' : (alignedStk[G.curIdx] ? alignedStk[G.curIdx].time : '');
  updateEstCost(); refreshCloseModal();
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
  else if (e.key === 'b' || e.key === 'B') placeOrder('long');
  else if (e.key === 's' || e.key === 'S') placeOrder('short');
  else if (e.key === 'c' || e.key === 'C') openCloseModal();
  else if (e.key === 'Escape') hideCloseModal();
});

window.addEventListener('DOMContentLoaded', () => { initCharts(); initDragModal(); loadBuiltInData(); });
</script>
</body>
</html>"""


def _df_to_game_bars(df):
    if df is None or df.empty:
        return []
    out = []
    for idx, r in df.iterrows():
        dt = idx.strftime("%Y-%m-%d")
        c = float(r["Close"])
        if pd.isna(c) or c <= 0:
            continue
        o = float(r["Open"]) if pd.notna(r["Open"]) else c
        h = float(r["High"]) if pd.notna(r["High"]) else max(o, c)
        l = float(r["Low"]) if pd.notna(r["Low"]) else min(o, c)
        v = float(r["Volume"]) if ("Volume" in r and pd.notna(r["Volume"])) else 0.0
        out.append({"time": dt, "open": round(o, 2), "high": round(h, 2), "low": round(l, 2), "close": round(c, 2), "volume": round(v, 2)})
    return out


def practice_page():
    with st.container(key="vote_card"):
        with st.spinner("準備大盤與練習標的歷史 K 線…"):
            idx_df = load_taiex_daily_verified(period="3y")
            stk_df = load_daily(SYM, period="3y")
        init_payload = {
            "idxName": "加權指數 (^TWII)",
            "stkName": f"00631L ({SYM})",
            "idx": _df_to_game_bars(idx_df),
            "stk": _df_to_game_bars(stk_df),
        }
        html_out = PRACTICE_GAME_HTML.replace("__INIT_DATA__", json.dumps(init_payload, ensure_ascii=False))
        components.html(html_out, height=1120, scrolling=True)

# ───────────────────────── 頂部導覽列與主程式入口 ─────────────────────────
with st.container(key="nav"):
    nl, nr = st.columns([5, 5], vertical_alignment="center")
    nl.markdown("<h1>📈 破產後重生之我要靠量化交易發財</h1>", unsafe_allow_html=True)
    with nr:
        page = pick("導覽", ["大盤", "策略", "匯率", "晨會", "練習"], "nav_page")

with st.container(key="body"):
    if page == "大盤":
        market_page()
    elif page == "策略":
        strategy_page()
    elif page == "匯率":
        fx_page()
    elif page == "晨會":
        briefing_page()
    elif page == "練習":
        practice_page()
# ───────────────────────── 頂部導覽列與主程式入口 ─────────────────────────
with st.container(key="nav"):
    nl, nr = st.columns([5, 5], vertical_alignment="center")
    nl.markdown("<h1>📈 破產後重生之我要靠量化交易發財</h1>", unsafe_allow_html=True)
    with nr:
        page = pick("導覽", ["大盤", "策略", "匯率", "晨會", "練習"], "nav_page")

with st.container(key="body"):
    if page == "大盤":
        market_page()
    elif page == "策略":
        strategy_page()
    elif page == "匯率":
        fx_page()
    elif page == "晨會":
        briefing_page()
    elif page == "練習":
        practice_page()
        fx_page()
    elif page == "晨會":
        briefing_page()
