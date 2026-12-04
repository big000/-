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
UP, DN = "#ff4d5a", "#22c55e"

INDEX_TICKER = "^TWII"
ETF_TICKER = "00631L.TW"
FX_TICKER = "TWD=X"
SYM = ETF_TICKER
MAX_ARCHIVE_DAYS = 5
MAX_NEWS_COUNT = 10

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
.ttl{color:#fff;font-size:1.1rem;font-weight:800}.ttl span{color:#d0cde0;font-size:.88rem;margin-left:.45rem;font-weight:600}
.fl-h{color:#fff;font-size:1.18rem;font-weight:800;margin-bottom:.5rem}
.fl-h small{color:#e2dff0!important;font-weight:500;margin-left:.6rem;font-size:.92rem}
.st-key-vote_card [data-testid=stWidgetLabel],.st-key-vote_card [data-testid=stWidgetLabel] p,.st-key-vote_card label p,
.st-key-strat_card [data-testid=stWidgetLabel],.st-key-strat_card [data-testid=stWidgetLabel] p,.st-key-strat_card label p{
  color:#FFC83D!important;font-size:.98rem!important;font-weight:800!important;opacity:1!important}
.st-key-vote_card [data-baseweb=input],.st-key-vote_card [data-baseweb=base-input],
.st-key-strat_card [data-baseweb=input],.st-key-strat_card [data-baseweb=base-input],
.st-key-vote_card [data-testid=stNumberInputContainer],.st-key-strat_card [data-testid=stNumberInputContainer]{
  background-color:#282138!important;border:1px solid #584b78!important;border-radius:8px!important}
.st-key-vote_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,.st-key-strat_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.st-key-vote_card [data-baseweb="select"] > div,.st-key-strat_card [data-baseweb="select"] > div{
  background-color:#282138!important;border:1px solid #584b78!important;border-radius:8px!important;color:#ffffff!important}
.st-key-vote_card [data-baseweb="select"] *,.st-key-strat_card [data-baseweb="select"] *{
  background-color:transparent!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;font-weight:800!important}
.st-key-vote_card [data-baseweb="select"] svg,.st-key-strat_card [data-baseweb="select"] svg{fill:#FFC83D!important}
div[data-baseweb="popover"] ul[role="listbox"]{background-color:#1e1927!important;border:1px solid #584b78!important}
div[data-baseweb="popover"] li[role="option"]{background-color:#1e1927!important;color:#ffffff!important;font-weight:700!important}
div[data-baseweb="popover"] li[role="option"]:hover,div[data-baseweb="popover"] li[role="option"][aria-selected="true"]{
  background-color:#352c4a!important;color:#FFC83D!important}
.st-key-vote_card input,.st-key-strat_card input{
  background-color:transparent!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;
  caret-color:#FFC83D!important;font-weight:800!important;font-size:1rem!important;opacity:1!important}
.st-key-vote_card button[data-testid=stNumberInputStepUp],.st-key-vote_card button[data-testid=stNumberInputStepDown],
.st-key-strat_card button[data-testid=stNumberInputStepUp],.st-key-strat_card button[data-testid=stNumberInputStepDown]{
  background-color:#352c4a!important;color:#ffffff!important;border-color:#584b78!important}
.st-key-vote_card [data-testid=stExpander],.st-key-strat_card [data-testid=stExpander]{
  background:#1e1927!important;border:1px solid #4b3f66!important;border-radius:12px!important}
.st-key-vote_card [data-testid=stExpander] summary p,.st-key-strat_card [data-testid=stExpander] summary p{
  color:#ffffff!important;font-size:.98rem!important;font-weight:700!important}
.st-key-vote_card [data-testid=stExpander] summary svg,.st-key-strat_card [data-testid=stExpander] summary svg{
  fill:#FFC83D!important;color:#FFC83D!important}
.st-key-vote_card [data-testid=stCaptionContainer],.st-key-vote_card [data-testid=stCaptionContainer] p,
.st-key-strat_card [data-testid=stCaptionContainer],.st-key-strat_card [data-testid=stCaptionContainer] p{
  color:#f1f5f9!important;font-size:.94rem!important;font-weight:600!important}
[data-testid=stAlert] p{font-size:1rem!important;font-weight:700!important}
div[data-testid=stMetric]{background:#1e1927;border:1px solid #352c47;border-radius:12px;padding:.55rem .85rem}
div[data-testid=stMetric] label p{color:#e2dff0!important;font-weight:700!important;font-size:.92rem!important}
div[data-testid=stMetricValue]{color:#fff!important;font-weight:800!important}
.snap-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:8px}
@media(max-width:900px){.snap-grid{grid-template-columns:repeat(2,1fr)}}
.snap-card{background:#1e1927;border:1px solid #352c47;border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;gap:4px}
.snap-lbl{color:#e2dff0;font-weight:700;font-size:.92rem}
.snap-val{color:#ffffff;font-weight:800;font-size:1.55rem;line-height:1.2}
.snap-chg{font-weight:800;font-size:.92rem;display:flex;align-items:center;gap:4px}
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

def _clean(d):
    if d is None or d.empty:
        return pd.DataFrame()
    d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]
    d = d[~d.index.duplicated()]
    return d.dropna(subset=["Close"])

def _index_dates(df):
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
    return digits if len(digits) == 8 else None

def fmt_tw_amount(val, signed=False):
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
    out = {}
    try:
        r = requests.get(
            "https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST",
            params={"date": ym_first_day, "response": "json"},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=8, verify=False,
        ).json()
        if r.get("stat") == "OK":
            for row in r.get("data", []):
                if len(row) >= 5:
                    ymd = _norm_ymd(row[0])
                    o, h, l, c = _parse_num(row[1]), _parse_num(row[2]), _parse_num(row[3]), _parse_num(row[4])
                    if ymd and all(v is not None for v in (o, h, l, c)):
                        out[date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))] = (o, h, l, c)
    except Exception:
        pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_twse_fmtqik_month(ym_first_day):
    out = {}
    try:
        r = requests.get(
            "https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK",
            params={"date": ym_first_day, "response": "json"},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=8, verify=False,
        ).json()
        if r.get("stat") == "OK":
            for row in r.get("data", []):
                if len(row) >= 3:
                    ymd = _norm_ymd(row[0])
                    amt = _parse_num(row[2])
                    if ymd and amt is not None:
                        out[date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))] = amt
    except Exception:
        pass
    return out

@st.cache_data(ttl=300, show_spinner=False)
def load_taiex_daily_verified(period="max"):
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

    official_ohlc, official_amt = {}, {}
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

def _get_tw_session_status():
    now = datetime.now(TZ)
    is_tr, reason = is_tw_trading_day(now.date())
    t = now.time()
    if is_tr and dtime(9, 0) <= t <= dtime(13, 35):
        return True, f"🟢 盤中交易中（{now.strftime('%H:%M')}）"
    if is_tr and t < dtime(9, 0):
        return False, f"⏳ 尚未開盤（今日 09:00 開盤，目前 {now.strftime('%H:%M')}）"
    return False, f"🔒 已收盤（{reason}・目前 {now.strftime('%H:%M')}）"

@st.cache_data(ttl=60, show_spinner=False)
def load_intraday():
    d = _clean(yf.download(INDEX_TICKER, period="5d", interval="1m", progress=False))
    if d.empty:
        return d
    d.index = d.index.tz_convert(TZ)
    last_d = d.index[-1].date()
    sub = d[d.index.date == last_d]
    # Filter to regular 09:00-13:35 session
    sub = sub[(sub.index.time >= dtime(9, 0)) & (sub.index.time <= dtime(13, 35))]
    return sub

@st.cache_data(ttl=60, show_spinner=False)
def load_fx_intraday():
    """抓取美元/台幣 5 分 K，並整理為 09:00（當日）至隔日 09:00 的 24 小時視窗"""
    d = _clean(yf.download(FX_TICKER, period="5d", interval="5m", progress=False))
    if d.empty:
        return d, None, None
    d.index = d.index.tz_convert(TZ)
    now = datetime.now(TZ)
    if now.time() >= dtime(9, 0):
        win_start = TZ.localize(datetime.combine(now.date(), dtime(9, 0)))
    else:
        win_start = TZ.localize(datetime.combine(now.date() - timedelta(days=1), dtime(9, 0)))
    win_end = win_start + timedelta(hours=24)

    sub = d[(d.index >= win_start) & (d.index <= win_end)]
    if len(sub) < 3:
        # fallback to previous 24h window from latest bar
        latest_t = d.index[-1]
        win_start = TZ.localize(datetime.combine(latest_t.date() - timedelta(days=1), dtime(9, 0)))
        win_end = win_start + timedelta(hours=24)
        sub = d[(d.index >= win_start) & (d.index <= win_end)]
        if sub.empty:
            sub = d.tail(60)
    return sub, win_start, win_end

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
    last_d = d.index[-1].date()
    sub = d[d.index.date == last_d]
    sub = sub[(sub.index.time >= dtime(9, 0)) & (sub.index.time <= dtime(13, 35))]
    return sub

# ───────────────────────── 三大法人與融資融券 ─────────────────────────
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
            params={"dataset": "TaiwanStockTotalInstitutionalInvestors",
                    "start_date": start_d.strftime("%Y-%m-%d"), "end_date": end_d.strftime("%Y-%m-%d")},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=10,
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
        rec["d"], rec["dt"] = dt.strftime("%m/%d"), dt
        out.append(rec)
    return out

def _fetch_finmind_total_margin(start_d, end_d):
    by_ymd = {}
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={"dataset": "TaiwanStockTotalMarginPurchaseShortSale",
                    "start_date": start_d.strftime("%Y-%m-%d"), "end_date": end_d.strftime("%Y-%m-%d")},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=10,
        ).json()
        for row in r.get("data", []):
            ymd = _norm_ymd(row.get("date", ""))
            if not ymd:
                continue
            name = str(row.get("name", ""))
            today_b, yes_b = _parse_num(row.get("TodayBalance")), _parse_num(row.get("YesBalance"))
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
    total_loan_k = maint_ratio = None
    stock_rows = []
    try:
        r_m = requests.get(
            "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN", timeout=10,
            params={"date": ymd, "selectType": "ALL", "response": "json"}, headers=headers, verify=False,
        ).json()
        if r_m.get("stat") == "OK":
            for tbl in r_m.get("tables", []):
                flds, data_rows = tbl.get("fields", []), tbl.get("data", [])
                if any("項目" in str(f) for f in flds) or (data_rows and "融資" in str(data_rows[0][0])):
                    for row in data_rows:
                        item_name = str(row[0])
                        if "融資金額" in item_name:
                            prev_v, curr_v = _parse_num(row[4]), _parse_num(row[5])
                            if curr_v is not None:
                                total_loan_k = curr_v
                                margin_bal = curr_v / 1e5
                                margin_chg = (curr_v - prev_v) / 1e5 if prev_v is not None else 0.0
                                margin_chg_pct = ((curr_v - prev_v) / prev_v) * 100.0 if (prev_v and prev_v > 0) else 0.0
                        elif "融券" in item_name and "交易單位" in item_name:
                            prev_s, curr_s = _parse_num(row[4]), _parse_num(row[5])
                            if curr_s is not None:
                                short_bal = int(curr_s)
                                short_chg = int(curr_s - prev_s) if prev_s is not None else 0
                elif any("代號" in str(f) for f in flds):
                    stock_rows = data_rows
    except Exception:
        pass

    if total_loan_k and total_loan_k > 0 and stock_rows:
        price_map = {}
        try:
            r_idx = requests.get(
                "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX", timeout=10,
                params={"date": ymd, "type": "ALLBUT0999", "response": "json"}, headers=headers, verify=False,
            ).json()
            for tbl in r_idx.get("tables", []):
                flds = tbl.get("fields", [])
                if "證券代號" in flds and "收盤價" in flds:
                    c_i, p_i = flds.index("證券代號"), flds.index("收盤價")
                    for row in tbl.get("data", []):
                        code, pr = str(row[c_i]).strip(), _parse_num(row[p_i])
                        if pr is not None:
                            price_map[code] = pr
        except Exception:
            pass
        if price_map:
            total_mkt_val_k = sum(
                _parse_num(row[6]) * price_map[str(row[0]).strip()]
                for row in stock_rows
                if (_parse_num(row[6]) or 0) > 0 and str(row[0]).strip() in price_map
            )
            if total_mkt_val_k > 0:
                maint_ratio = round((total_mkt_val_k / total_loan_k) * 100.0, 1)

    if margin_bal is not None:
        maint_txt = f"｜大盤維持率 {maint_ratio:.1f}%" if maint_ratio is not None else ""
        pct_val = round(margin_chg_pct, 2) if margin_chg_pct is not None else 0.0
        pct_dir = f"增加 {abs(pct_val):.2f}%" if pct_val >= 0 else f"減少 {abs(pct_val):.2f}%"
        return {
            "ok": True, "margin_yi": round(margin_bal, 2), "margin_chg_yi": round(margin_chg, 2),
            "margin_chg_pct": pct_val, "short_lots": short_bal or 0, "short_chg_lots": short_chg or 0,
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
            "ok": True, "margin_yi": fm["margin_yi"], "margin_chg_yi": fm["margin_chg_yi"],
            "margin_chg_pct": pct_val, "short_lots": fm.get("short_lots", 0), "short_chg_lots": fm.get("short_chg_lots", 0),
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
                x["d"], x["dt"] = d.strftime("%m/%d"), d.date()
                out.append(x)
        d = d - timedelta(days=1)
    out = out[::-1]
    if len(out) < 10:
        end_d = (now - timedelta(days=1)).date() if now.time() < dtime(14, 45) else now.date()
        fm_flows = _fetch_finmind_total_flows(end_d - timedelta(days=38), end_d)
        if fm_flows:
            by_ymd = {x["ymd"]: x for x in out}
            for item in fm_flows:
                by_ymd.setdefault(item["ymd"], item)
            out = [by_ymd[k] for k in sorted(by_ymd.keys())][-15:]
    if not out:
        return []
    target_days = out[-10:]
    with ThreadPoolExecutor(max_workers=5) as ex:
        margin_results = list(ex.map(lambda item: _fetch_margin_and_maint_raw(item["ymd"]), target_days))
    for item, mg in zip(target_days, margin_results):
        if mg and mg.get("ok"):
            item.update({"融資": mg["margin_chg_yi"], "融資幅度": mg.get("margin_chg_pct", 0.0),
                         "融資餘額": mg["margin_yi"], "維持率": mg.get("maint_ratio"),
                         "融券": mg["short_chg_lots"], "融券餘額": mg["short_lots"]})
        else:
            item.update({"融資": 0.0, "融資幅度": 0.0, "融資餘額": None, "維持率": None, "融券": 0, "融券餘額": None})
    return out

def last_15_flows():
    now = datetime.now(TZ)
    phase = "pre" if now.time() < dtime(14, 45) else ("after_inst" if now.time() < dtime(20, 30) else "after_margin")
    return _last_15_flows_cached(f"{now.strftime('%Y%m%d')}_{phase}")

def last_10_flows():
    return last_15_flows()[-10:]

TAIFEX_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": "https://www.taifex.com.tw/cht/3/futContractsDate", "Origin": "https://www.taifex.com.tw",
}

def _fetch_taifex_tx_single_day(ymd):
    q_date = f"{ymd[:4]}/{ymd[4:6]}/{ymd[6:8]}"
    try:
        r = requests.post(
            "https://www.taifex.com.tw/cht/3/futContractsDate",
            data={"queryType": "1", "doQuery": "1", "queryDate": q_date, "commodityId": "TXF"},
            headers=TAIFEX_HEADERS, timeout=8, verify=False,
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
        nums = [int(round(v)) for c in cells if (v := _parse_num(re.sub(r"<[^>]+>", "", c).strip())) is not None]
        if len(nums) >= 11:
            return {"ymd": ymd, "long_oi": nums[6], "short_oi": nums[8], "net_oi": nums[10], "net_short": -nums[10]}
    except Exception:
        pass
    return None

def _fetch_finmind_tx_oi(start_d, end_d):
    out = {}
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={"dataset": "TaiwanFuturesInstitutionalInvestors", "data_id": "TX",
                    "start_date": start_d.strftime("%Y-%m-%d"), "end_date": end_d.strftime("%Y-%m-%d")},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=10,
        ).json()
        for row in r.get("data", []):
            if "外資" in str(row.get("institutional_investors", "")):
                ymd = _norm_ymd(row.get("date", ""))
                if ymd:
                    lo = int(_parse_num(row.get("long_open_interest_balance_volume")) or 0)
                    so = int(_parse_num(row.get("short_open_interest_balance_volume")) or 0)
                    out[ymd] = {"ymd": ymd, "long_oi": lo, "short_oi": so, "net_oi": lo - so, "net_short": so - lo}
    except Exception:
        pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_taifex_fx_oi_cached(anchor_ymd):
    flows = last_15_flows()
    if not flows:
        return []
    need_days = flows[-11:] if len(flows) >= 11 else flows
    start_d, end_d = need_days[0]["dt"] - timedelta(days=5), need_days[-1]["dt"]
    by_ymd = {}
    try:
        r = requests.post(
            "https://www.taifex.com.tw/cht/3/futContractsDateDown",
            data={"queryStartDate": start_d.strftime("%Y/%m/%d"), "queryEndDate": end_d.strftime("%Y/%m/%d"), "commodityId": "TXF"},
            headers=TAIFEX_HEADERS, timeout=10, verify=False,
        )
        if r.status_code == 200 and len(r.content) > 80:
            txt = r.content.decode("cp950", errors="ignore")
            for row in csv.reader(io.StringIO(txt)):
                if len(row) >= 14 and "外資" in row[2] and ("臺股" in row[1] or "台股" in row[1] or "TX" in row[1]):
                    ymd = _norm_ymd(row[0])
                    if ymd:
                        lo = int(_parse_num(row[9]) or 0)
                        so = int(_parse_num(row[11]) or 0)
                        no = int(_parse_num(row[13]) or 0)
                        by_ymd[ymd] = {"ymd": ymd, "long_oi": lo, "short_oi": so, "net_oi": no, "net_short": -no}
    except Exception:
        pass

    missing = [x["ymd"] for x in need_days if x["ymd"] not in by_ymd]
    if missing:
        fm_map = _fetch_finmind_tx_oi(start_d, end_d)
        for ymd in missing:
            if ymd in fm_map:
                by_ymd[ymd] = fm_map[ymd]

    missing = [x["ymd"] for x in need_days if x["ymd"] not in by_ymd]
    if missing:
        with ThreadPoolExecutor(max_workers=5) as ex:
            for ymd, res in zip(missing, ex.map(_fetch_taifex_tx_single_day, missing)):
                if res:
                    by_ymd[ymd] = res

    ordered = []
    for x in need_days:
        info = by_ymd.get(x["ymd"])
        ordered.append({
            "ymd": x["ymd"], "d": x["d"], "dt": x["dt"],
            "net_short": info["net_short"] if info else None,
            "short_oi": info["short_oi"] if info else None,
            "net_oi": info["net_oi"] if info else None,
        })
    for i in range(len(ordered)):
        cur_ns = ordered[i]["net_short"]
        prev_ns = ordered[i - 1]["net_short"] if i > 0 else None
        ordered[i]["chg"] = (cur_ns - prev_ns) if (cur_ns is not None and prev_ns is not None) else 0
    return ordered[-10:]

def last_10_taifex_fx_oi():
    flows = last_15_flows()
    anchor = flows[-1]["ymd"] if flows else datetime.now(TZ).strftime("%Y%m%d")
    return _fetch_taifex_fx_oi_cached(anchor)

@st.cache_data(ttl=86400, show_spinner=False)
def tw_holidays():
    r = requests.get("https://openapi.twse.com.tw/v1/holidaySchedule/holidaySchedule", timeout=8, verify=False)
    if r.status_code != 200:
        raise ValueError("API Error")
    out = {}
    for row in r.json():
        name, desc = str(row.get("Name", "")), str(row.get("Description", ""))
        if "開始交易" in name or "最後交易" in name or "開始交易" in desc or "最後交易" in desc:
            continue
        d_str = str(row.get("Date", "")).strip().replace("-", "").replace("/", "")
        if len(d_str) == 8 and d_str.isdigit():
            out[date(int(d_str[:4]), int(d_str[4:6]), int(d_str[6:8]))] = name or desc or "國定休市日"
    return out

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

# ───────────────────────── 圖表模組 ─────────────────────────
LW = '<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>'
BASE = LW + (
    '<style>html,body{margin:0;background:#000;font-family:-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif}'
    '#w{position:relative}#cv{position:absolute;left:0;top:0;pointer-events:none}'
    '#lg{position:absolute;left:12px;top:8px;z-index:5;font-size:12px;line-height:1.6;color:#cfcfd8;pointer-events:none;text-shadow:0 0 5px #000}'
    '#stBadge{position:absolute;right:68px;top:8px;z-index:5;font-size:11px;font-weight:800;padding:2px 8px;border-radius:6px;background:rgba(24,20,34,.85);border:1px solid rgba(255,255,255,.15);pointer-events:none}'
    '</style><div id="w"><div id="c"></div><canvas id="cv"></canvas><div id="lg"></div><div id="stBadge"></div></div><script>'
    'const UP="#ff4d5a",DN="#22c55e",H=__H__,el=document.getElementById("c"),lg=document.getElementById("lg"),stB=document.getElementById("stBadge"),D=__DATA__;'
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
    'if(D.statusText){stB.innerText=D.statusText;stB.style.color=D.isLive?"#4ade80":"#fbbf24";}'
    'let chart;addEventListener("resize",()=>{chart.applyOptions({width:el.clientWidth});window.redraw&&redraw()});'
)

DAILY_JS = (
    'chart=mk({timeScale:{borderColor:"#1f1f26",rightOffset:3}});const n=D.k.length;'
    'const cs=chart.addCandlestickSeries({upColor:UP,downColor:DN,borderUpColor:UP,borderDownColor:DN,wickUpColor:UP,wickDownColor:DN});'
    'cs.setData(D.k);cs.priceScale().applyOptions({scaleMargins:{top:.1,bottom:.22}});'
    'if(D.mk&&D.mk.length){cs.setMarkers(D.mk);}'
    'const vs=chart.addHistogramSeries({priceFormat:{type:"volume"},priceScaleId:"v",lastValueVisible:false,priceLineVisible:false});'
    'vs.setData(D.k.map((b,i)=>{const p=i?D.k[i-1].close:b.open;return{time:b.time,value:D.v[i],color:b.close>=p?"rgba(255,77,90,.55)":"rgba(34,197,94,.55)"}}));'
    'chart.priceScale("v").applyOptions({scaleMargins:{top:.82,bottom:0}});'
    'const C={5:"#fbbf24",10:"#60a5fa",20:"#c084fc",60:"#34d399",240:"#f472b6"};'
    'for(const p in C){const s=chart.addLineSeries({color:C[p],lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});'
    's.setData(D.k.map((b,i)=>({time:b.time,value:D.m[p][i]})).filter(x=>x.value!=null))}'
    'chart.timeScale().setVisibleLogicalRange({from:Math.max(0,n-90),to:n+2});'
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
    'chart.timeScale().setVisibleLogicalRange({from:Math.max(0,n-120),to:n+2});'
    'const idx={};D.k.forEach((b,i)=>idx[b.time]=i);'
    'function show(t){const i=(t in idx)?idx[t]:n-1,b=D.k[i],p=i?D.k[i-1].close:b.open,ch=b.close-p,pc=p?ch/p*100:0,c=ch>=0?UP:DN,s=ch>=0?"+":"";'
    'lg.innerHTML=`<b style="color:#fff">${b.time.replace(/-/g,"/")}</b> 收盤 <b style="color:${c}">${f2(b.close)}</b> <span style="color:${c}">${s}${f2(ch)} (${s}${pc.toFixed(2)}%)</span> ｜ 高 ${f2(b.high)} 低 ${f2(b.low)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

# Standard intraday baseline chart (09:00-13:30)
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
    'chart.timeScale().fitContent();window.redraw=()=>{chart.timeScale().fitContent()};setTimeout(()=>chart.timeScale().fitContent(),80);'
    'function show(t){const p=have[t]||D.pts[D.pts.length-1];if(!p){lg.textContent="尚無資料";return}'
    'const ch=p[1],pc=ch/D.prev*100,c=ch>=0?UP:DN,sg=ch>=0?"+":"",d=new Date(p[0]*1000);'
    'lg.innerHTML=`<b style="color:#fff">${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}</b> 價格 <b style="color:${c}">${f2(p[2])}</b> <span style="color:${c}">${sg}${f2(ch)} (${sg}${pc.toFixed(2)}%)</span> 昨收 ${f2(D.prev)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

# FX 09:00 -> next day 09:00 chart with distinct session colors:
# Regular TW session (09:00-13:30): warm gold/amber line (#fbbf24)
# After-hours / overnight (13:30-09:00): cool cyan/sky-blue line (#38bdf8)
FX_INTRA_JS = (
    'chart=mk({handleScroll:false,handleScale:false,'
    'localization:{timeFormatter:t=>{if(typeof t==="number"){const d=new Date(t*1000);return pad(d.getUTCHours())+":"+pad(d.getUTCMinutes())}return String(t)}},'
    'timeScale:{visible:true,borderColor:"#1f1f26",timeVisible:true,secondsVisible:false,fixLeftEdge:true,fixRightEdge:true,rightOffset:0,'
    'tickMarkFormatter:t=>{if(typeof t==="number"){const d=new Date(t*1000);return pad(d.getUTCHours())+":"+pad(d.getUTCMinutes())}return String(t)}},'
    'rightPriceScale:{borderColor:"#1f1f26",scaleMargins:{top:.10,bottom:.10}}});'
    'const sDay=chart.addLineSeries({color:"#fbbf24",lineWidth:2.2,priceLineVisible:false,lastValueVisible:true,title:"盤中09-13:30"});'
    'const sNight=chart.addLineSeries({color:"#38bdf8",lineWidth:2.2,priceLineVisible:false,lastValueVisible:true,title:"盤後/夜盤"});'
    'const have={};D.pts.forEach(p=>have[p[0]]=p);'
    'sDay.setData(D.pts.map(p=>({time:p[0],value:p[3]==="day"?p[2]:null})));'
    'sNight.setData(D.pts.map(p=>({time:p[0],value:p[3]!=="day"?p[2]:null})));'
    'sDay.createPriceLine({price:D.prev,color:"rgba(255,255,255,.55)",lineWidth:1,lineStyle:2,axisLabelVisible:true,title:"昨收 "+f2(D.prev)});'
    'chart.timeScale().fitContent();window.redraw=()=>{chart.timeScale().fitContent()};setTimeout(()=>chart.timeScale().fitContent(),80);'
    'function show(t){const p=have[t]||D.pts[D.pts.length-1];if(!p){lg.textContent="尚無資料";return}'
    'const ch=p[2]-D.prev,pc=D.prev?(ch/D.prev*100):0,c=ch>=0?UP:DN,sg=ch>=0?"+":"",d=new Date(p[0]*1000);'
    'const sessTag=p[3]==="day"?"<span style=\\"color:#fbbf24\\">[09:00-13:30 盤中時段]</span>":"<span style=\\"color:#38bdf8\\">[13:30-09:00 盤後/隔夜時段]</span>";'
    'lg.innerHTML=`<b style="color:#fff">${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}</b> ${sessTag} 匯率 <b style="color:${c}">${f2(p[2])}</b> <span style="color:${c}">${sg}${ch.toFixed(3)} (${sg}${pc.toFixed(2)}%)</span> 昨收 ${f2(D.prev)}`}'
    'chart.subscribeCrosshairMove(q=>show(tkey(q.time)));show();</script>'
)

def daily_html(df, h=390, n=600, is_amount=False, markers=None):
    d = df.copy()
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
    data = dict(k=k, v=[float(x) if pd.notna(x) else 0.0 for x in d.Volume], m=m, isAmt=is_amount, mk=mk_list, statusText="", isLive=False)
    return (BASE + DAILY_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def daily_line_html(df, h=390, n=600):
    d = df.copy().tail(n)
    k = [dict(time=i.strftime("%Y-%m-%d"), open=round(float(r.Open), 3), high=round(float(r.High), 3),
              low=round(float(r.Low), 3), close=round(float(r.Close), 3)) for i, r in d.iterrows()]
    data = dict(k=k, statusText="", isLive=False)
    return (BASE + DAILY_LINE_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def intraday_html(d, prev, h=390, step=60, floor=20, dec=0, mm=1, status_text="", is_live=False):
    off = 8 * 3600
    d_clean = d.dropna(subset=["Close"]).sort_index()
    d_clean = d_clean[~d_clean.index.duplicated(keep="last")]
    pts, seen = [], set()
    for t, c in d_clean.Close.items():
        ts = int(t.timestamp()) + off
        if ts not in seen:
            seen.add(ts)
            pts.append([ts, round(float(c) - float(prev), 4), round(float(c), 2)])
    data = dict(pts=pts, prev=float(prev), statusText=status_text, isLive=is_live)
    js = INTRA_JS.replace("__FLOOR__", str(floor)).replace("__DEC__", str(dec)).replace("__MM__", str(mm))
    return (BASE + js).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

def fx_intraday_html(d, prev, h=390):
    off = 8 * 3600
    d_clean = d.dropna(subset=["Close"]).sort_index()
    d_clean = d_clean[~d_clean.index.duplicated(keep="last")]
    pts, seen = [], set()
    for t, c in d_clean.Close.items():
        ts = int(t.timestamp()) + off
        if ts not in seen:
            seen.add(ts)
            is_day = (dtime(9, 0) <= t.time() <= dtime(13, 30))
            pts.append([ts, round(float(c) - float(prev), 4), round(float(c), 3), "day" if is_day else "after"])
    data = dict(pts=pts, prev=float(prev), statusText="黃線：09:00-13:30 盤中｜藍線：13:30-次日09:00 盤後/夜盤", isLive=True)
    return (BASE + FX_INTRA_JS).replace("__H__", str(h)).replace("__DATA__", json.dumps(data))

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
.bal-tag{display:none;position:absolute;bottom:100%;margin-bottom:4px;white-space:nowrap;background:#261f35;border:1px solid rgba(255,200,61,.75);color:#FFC83D;font-size:.73rem;font-weight:800;padding:1px 8px;border-radius:5px;pointer-events:none;z-index:6}
.bal-tag.show{display:block}.bal-tag.pos-l{left:0}.bal-tag.pos-c{left:50%;transform:translateX(-50%)}.bal-tag.pos-r{right:0}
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
document.querySelectorAll('[data-i]').forEach(e=>e.addEventListener('mouseenter',()=>updateFlow(Number(e.dataset.i),true)));
document.querySelectorAll('.bars,.dates').forEach(e=>e.addEventListener('mouseleave',resetFlow));
resetFlow();
</script></body></html>
"""

def flows_html(days):
    raw, m_tags, s_tags = [], [], []
    for x in days:
        f, t, z = x["外資"] / 1e8, x["投信"] / 1e8, x["自營"] / 1e8
        m_chg, m_pct = float(x.get("融資", 0.0) or 0.0), float(x.get("融資幅度", 0.0) or 0.0)
        s_chg = int(x.get("融券", 0) or 0)
        m_bal, maint, s_bal = x.get("融資餘額"), x.get("維持率"), x.get("融券餘額")
        maint_str = f"{maint:.1f}%" if maint is not None else "未取得"
        m_tags.append(f"{x['d']} 融資總額 {m_bal:,.1f}億｜大盤維持率 {maint_str}" if m_bal is not None else f"{x['d']} 融資總額 尚未更新｜大盤維持率 {maint_str}")
        s_tags.append(f"{x['d']} 融券總額 {s_bal:,d}張" if s_bal is not None else f"{x['d']} 融券總額 尚未更新")
        raw.append({
            "d": x["d"], "外資": f"{f:+,.1f}億", "外資c": _col(f),
            "投信": f"{t:+,.1f}億", "投信c": _col(t), "自營": f"{z:+,.1f}億", "自營c": _col(z),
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
        '<div class="fl-h">近10日三大法人買賣超及融資融券<small>上市 · 紅＝買超/增加 綠＝賣超/減少</small></div>'
        '<div class="fl" style="border:0;padding-bottom:2px"><div></div><div class="lt" id="dlab" style="font-size:.82rem;color:#d0cde0">最新 當日買賣超/增減</div>'
        '<div></div><div class="sm"><div class="row" style="font-size:.78rem;color:#d0cde0"><div style="width:105px">近 5 日累積</div><div style="width:105px">近 10 日累積</div></div></div></div>'
    )
    rows = ""
    for k, v, fmt_fn, tag_list, has_sub in row_configs:
        mx = max(abs(a) for a in v) or 1
        bar_cells = []
        for i, a in enumerate(v):
            pos_cls = _tag_pos_cls(i, total_n)
            if tag_list:
                tag_html = f"<span class='bal-tag {pos_cls}' data-bal-i='{i}'>{tag_list[i]}</span>"
            else:
                tag_html = ""
            bar_cells.append(f"<div data-i='{i}'>{tag_html}<div class='u'>{_bar(a, mx, True)}</div><div class='d'>{_bar(a, mx, False)}</div></div>")
        bars = "".join(bar_cells)
        s5, s10 = sum(v[-5:]), sum(v)
        if has_sub:
            lt_cell = (
                f"<div><div class='lt-wrap'><div class='lt-sub' id='sub_{k}' style='color:{_col(v[-1])}'>{raw[-1].get(f'{k}sub', '')}</div>"
                f"<div class='lt' id='val_{k}' style='color:{_col(v[-1])}'>{fmt_fn(v[-1])}</div></div></div>"
            )
        else:
            lt_cell = f"<div class='lt' id='val_{k}' style='color:{_col(v[-1])}'>{fmt_fn(v[-1])}</div>"
        bal_cls = "fl has-bal" if tag_list else "fl"
        rows += f"<div class='{bal_cls}'><div class='nm'>{k}</div>{lt_cell}<div class='bars'>{bars}</div><div class='sm'><div class='row'><div style='width:105px'><b style='color:{_col(s5)}'>{fmt_fn(s5)}</b></div><div style='width:105px'><b style='color:{_col(s10)}'>{fmt_fn(s10)}</b></div></div></div></div>"
    dates = "".join(f"<div data-i='{i}'>{x['d']}</div>" for i, x in enumerate(days))
    rows += f"<div class='fl' style='border:0;padding-top:0'><div></div><div></div><div class='dates'>{dates}</div><div></div></div>"
    return FL_HEAD + header_block + rows + FL_JS.replace("__DATA__", json.dumps(raw)).replace("__KEYS__", json.dumps(["外資", "投信", "自營", "融資", "融券"])).replace("__DLAB_SUFFIX__", "當日買賣超/增減")

def fx_oi_html(fx_days):
    raw, oi_tags, vals = [], [], []
    for x in fx_days:
        chg, ns = int(x.get("chg", 0) or 0), x.get("net_short")
        vals.append(chg)
        oi_tags.append(f"{x['d']} 未平倉空單 {ns:,d}口" if ns is not None else f"{x['d']} 未平倉空單 未取得")
        raw.append({"d": x["d"], "外資空單": f"{chg:+,d}口", "外資空單c": _col_short(chg)})
    total_n = len(fx_days)
    mx = max((abs(a) for a in vals), default=1) or 1
    bars = "".join(f"<div data-i='{i}'><span class='bal-tag {_tag_pos_cls(i, total_n)}' data-bal-i='{i}'>{oi_tags[i]}</span><div class='u'>{_bar_short(a, mx, True)}</div><div class='d'>{_bar_short(a, mx, False)}</div></div>" for i, a in enumerate(vals))
    s5, s10 = sum(vals[-5:]), sum(vals)
    last_v = vals[-1] if vals else 0
    header_block = '<div class="fl-h">近10日外資期貨未平倉空單<small>臺股期貨(TX) · 口</small></div><div class="fl" style="border:0;padding-bottom:2px"><div></div><div class="lt" id="dlab" style="font-size:.82rem;color:#d0cde0">最新 當日空單增減</div><div></div><div class="sm"><div class="row" style="font-size:.78rem;color:#d0cde0"><div style="width:105px">近 5 日累積</div><div style="width:105px">近 10 日累積</div></div></div></div>'
    rows = f"<div class='fl has-bal'><div class='nm'>外資空單</div><div class='lt' id='val_外資空單' style='color:{_col_short(last_v)}'>{last_v:+,d}口</div><div class='bars'>{bars}</div><div class='sm'><div class='row'><div style='width:105px'><b style='color:{_col_short(s5)}'>{s5:+,d}口</b></div><div style='width:105px'><b style='color:{_col_short(s10)}'>{s10:+,d}口</b></div></div></div></div>"
    dates = "".join(f"<div data-i='{i}'>{x['d']}</div>" for i, x in enumerate(fx_days))
    rows += f"<div class='fl' style='border:0;padding-top:0'><div></div><div></div><div class='dates'>{dates}</div><div></div></div>"
    return FL_HEAD + header_block + rows + FL_JS.replace("__DATA__", json.dumps(raw)).replace("__KEYS__", json.dumps(["外資空單"])).replace("__DLAB_SUFFIX__", "當日空單增減")

def market_page():
    daily = load_taiex_daily_verified(period="max")
    is_live, st_msg = _get_tw_session_status()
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
                components.html(intraday_html(d, prev_close(daily, d), h=390, status_text=st_msg, is_live=is_live), height=400)
        elif daily.empty:
            st.warning("日線資料載入失敗。")
        else:
            components.html(daily_html(daily, h=390, n=600, is_amount=True), height=400)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.container(key="flow_card"):
        with st.spinner("讀取證交所三大法人、融資融券與近 10 日大盤維持率…"):
            days = last_10_flows()
        if days:
            components.html(flows_html(days), height=415, scrolling=False)
        else:
            st.warning("目前無法取得證交所三大法人與融資融券資料。")

# ───────────────────────── 頁面二：策略 ─────────────────────────
@st.cache_data(ttl=120, show_spinner=False)
def strategy_data():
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

    if not df5.empty and not df.empty:
        last_idx = df.index[-1]
        g = df5[df5.index.date == last_idx.date()]
        if len(g) >= 40:
            df.loc[last_idx, "High"] = max(df.loc[last_idx, "Open"], df.loc[last_idx, "Close"], g["High"].max())
            df.loc[last_idx, "Low"] = min(df.loc[last_idx, "Open"], df.loc[last_idx, "Close"], g["Low"].min())
            df.loc[last_idx, "Close"] = g["Close"].iloc[-1]
            df.loc[last_idx, "Volume"] = max(df.loc[last_idx, "Volume"], g["Volume"].sum())

    return df, idx_df

def _calc_ma(series, n, ma_type):
    if str(ma_type).upper() == "EMA":
        return series.ewm(span=int(n), adjust=False).mean()
    return series.rolling(int(n)).mean()

def simulate_user_strategy(df, idx_df, params):
    """依大盤/標的均線訊號執行，並加入 00631L 一字漲/跌停鎖死判定（如 11/20 一字跌停不平空單）"""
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

    def _close(i, xp, lbl):
        nonlocal pos, ep, ent_label
        if pos == 0:
            return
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

    def _buy(i, px, lbl):
        nonlocal pos, ep, ei, ent_label
        if pos < 0:
            _close(i, px, lbl)
        if pos == 0:
            pos, ep, ei, ent_label = 1, px, i, lbl

    def _short(i, px, lbl):
        nonlocal pos, ep, ei, ent_label
        if pos > 0:
            _close(i, px, lbl)
        if pos == 0:
            pos, ep, ei, ent_label = -1, px, i, lbl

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
        l = lows[i]
        c = closes[i]
        prev_c = closes[i - 1]

        # 偵測 00631L（2倍槓桿ETF，漲跌停約20%）當日是否出現一字漲/跌停鎖死
        is_flat_bar = (abs(o - h) <= 1e-4) and (abs(h - l) <= 1e-4) and (abs(c - o) <= 1e-4)
        chg_ratio = (c / prev_c - 1.0) if prev_c > 0 else 0.0
        locked_down = is_flat_bar and (chg_ratio <= -0.18)
        locked_up   = is_flat_bar and (chg_ratio >= 0.18)

        if pos == 0:
            if wait_for_bull:
                if bull_ma and not locked_up:
                    _buy(i, o, "金叉翻多")
                    wait_for_bull = False
            else:
                if below_year and bear_ma:
                    if allow_short and not locked_down:
                        _short(i, o, "破年線+死叉放空")
                    elif not allow_short:
                        wait_for_bull = True
                else:
                    if not locked_up:
                        _buy(i, o, "多頭進場")

        elif pos > 0:
            if below_year and bear_ma:
                if locked_down:
                    pass  # 一字跌停鎖死無法賣出平倉/反手
                else:
                    this_loss = o <= ep
                    if cd_days > 0 and this_loss and last_loss and last_side == -1:
                        _close(i, o, f"多空皆虧_冷卻{cd_days}日")
                        cooldown_left = cd_days - 1
                        last_side, last_loss, wait_for_bull = 0, False, False
                    else:
                        last_side, last_loss = 1, this_loss
                        if allow_short:
                            _short(i, o, "破年線+死叉反手放空")
                        else:
                            _close(i, o, "破年線+死叉空手避險")
                            wait_for_bull = True

        elif pos < 0:
            if bull_ma:
                if locked_down:
                    pass  # 11/20 等一字跌停鎖死時不合理回補空單
                else:
                    this_loss = o >= ep
                    if cd_days > 0 and this_loss and last_loss and last_side == 1:
                        _close(i, o, f"多空皆虧_冷卻{cd_days}日")
                        cooldown_left = cd_days - 1
                        last_side, last_loss, wait_for_bull = 0, False, False
                    else:
                        last_side, last_loss = -1, this_loss
                        _buy(i, o, "金叉補空翻多")

        if pos < 0 and sl_pct > 0 and not locked_down:
            stop_p = ep * (1.0 + sl_pct / 100.0)
            if h >= stop_p:
                exit_p = max(o, stop_p)
                if cd_days > 0 and last_loss and last_side == 1:
                    _close(i, exit_p, f"空單{sl_pct:g}%停損+冷卻{cd_days}日")
                    cooldown_left = cd_days
                    last_side, last_loss, wait_for_bull = 0, False, False
                else:
                    _close(i, exit_p, f"空單{sl_pct:g}%停損轉空手")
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
    )

def strategy_page():
    is_live, st_msg = _get_tw_session_status()
    with st.container(key="strat_card"):
        st.markdown(
            "<div class='fl-h'>策略：大盤 SMA240 / EMA5 / EMA10 多空系統"
            "<small>昨日收盤確認訊號 → 次日開盤操作 00631L（無多單停損｜僅空單盤中固定停損｜一字鎖不成交）</small></div>",
            unsafe_allow_html=True,
        )
        with st.spinner("同步大盤 (^TWII) 與 00631L 歷史資料…"):
            df, idx_df = strategy_data()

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
        m = st.columns(5)
        m[0].metric(f"{src_lbl}收盤", f"{s['sig_c']:,.2f}", f"{(s['sig_c'] / s['sig_prev'] - 1) * 100:+.2f}%")
        m[1].metric(f"{src_lbl} {year_ma_type}{len_filter}", f"{s['ma_flt']:,.2f}", "年線之上" if above_yr else "年線之下", delta_color="off")
        m[2].metric(f"{src_lbl} {cross_ma_type}{len_fast} / {len_slow}", f"{s['ma_f']:,.1f} / {s['ma_s']:,.1f}", "多頭 (5>10)" if s["ma_f"] > s["ma_s"] else "空頭 (5<10)", delta_color="off")
        m[3].metric("00631L 最新價", f"{s['etf_last']:,.2f}", f"{(s['etf_last'] / s['etf_prev'] - 1) * 100:+.2f}%")
        pos_txt = "🔥 持有中 (多)" if s["pos"] > 0 else ("❄️ 持有中 (空)" if s["pos"] < 0 else "⚪ 空手")
        m[4].metric("目前部位", pos_txt, s["ent_label"] if s["pos"] != 0 else ("待翻多" if s["wait_for_bull"] else "正常"))

        st.info(f"**明日開盤預告：** {s['next_msg']}")

        if s["pos"] != 0:
            is_long = s["pos"] > 0
            ret_now = (s["etf_last"] / s["ep"] - 1.0) * 100.0 if is_long else (1.0 - s["etf_last"] / s["ep"]) * 100.0
            k = st.columns(3)
            k[0].metric("00631L 進場成本", f"{s['ep']:,.2f}", f"{ret_now:+.2f}%（{s['since']} 進場）")
            if is_long:
                k[1].metric("多單停損", "不設停損", "僅依破年線+死叉出場", delta_color="off")
            else:
                sl_px = s["ep"] * (1.0 + short_sl_pct / 100.0) if short_sl_pct > 0 else None
                k[1].metric("空單盤中停損價", f"{sl_px:,.2f}" if sl_px else "未啟用", f"+{short_sl_pct:g}% 觸價停損" if sl_px else "", delta_color="off")
            k[2].metric("訊號出場條件", "破年線 + 死叉" if is_long else f"{cross_ma_type}{len_fast} > {cross_ma_type}{len_slow} 金叉", "次日開盤執行", delta_color="off")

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
                "color": "#FFC83D",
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
                components.html(intraday_html(d, prev_close(df, d), h=390, step=300, floor=0.5, dec=2, mm=0.01, status_text=st_msg, is_live=is_live), height=400)
        else:
            components.html(daily_html(df, h=390, n=600, is_amount=False, markers=strat_markers), height=400)

    if s["trades"]:
        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        with st.container(key="trade_card"):
            st.markdown(f"<div class='fl-h'>最近 10 筆模擬交易<small>共累積 {len(s['trades'])} 筆</small></div>", unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(s["trades"][-10:][::-1]), hide_index=True, use_container_width=True)

# ───────────────────────── 頁面三：匯率 ─────────────────────────
def fx_page():
    daily = load_daily(FX_TICKER, period="max")
    with st.container(key="chart_card_fx"):
        l, r = st.columns([5, 2], vertical_alignment="center")
        l.markdown(f"<div class='ttl'>美元兌新台幣<span>USD/TWD ({FX_TICKER})｜09:00 → 隔日 09:00</span></div>", unsafe_allow_html=True)
        with r:
            tf = pick("週期", ["分時圖", "日線圖"], "tf_fx")
        if tf == "分時圖":
            d, _, _ = load_fx_intraday()
            if d.empty or daily.empty:
                st.warning("目前抓不到匯率分時資料，請切換至日線圖或稍後再試。")
            else:
                components.html(fx_intraday_html(d, prev_close(daily, d), h=390), height=400)
        elif daily.empty:
            st.warning("匯率日線資料載入失敗。")
        else:
            components.html(daily_line_html(daily, h=390, n=600), height=400)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.container(key="fx_flow_card"):
        with st.spinner("讀取期交所近 10 日外資台指期未平倉空單…"):
            fx_days = last_10_taifex_fx_oi()
        if fx_days:
            components.html(fx_oi_html(fx_days), height=165, scrolling=False)
        else:
            st.warning("目前無法取得期交所外資台指期未平倉資料。")

# ───────────────────────── 頁面四：晨會 ─────────────────────────
@st.cache_data(ttl=900, show_spinner=False)
def fetch_taifex_oi_and_pcr_for_date(ymd):
    fx_days = last_10_taifex_fx_oi()
    sub = [x for x in fx_days if x["ymd"] <= ymd and x.get("net_short") is not None]
    if sub:
        last_item = sub[-1]
        chg = int(last_item.get("chg", 0) or 0)
        s5 = sum(int(x.get("chg", 0) or 0) for x in sub[-5:])
        return {
            "fx_oi_ok": True, "net_short": last_item["net_short"], "chg": chg, "s5": s5,
            "fx_label": f"未平倉淨空單 {last_item['net_short']:,d} 口｜今日變化量 {chg:+,d} 口（近 5 日累積 {s5:+,d} 口）",
            "pcr_ok": False, "pcr_label": "未取得",
        }
    return {"fx_oi_ok": False, "fx_label": "未取得", "pcr_ok": False, "pcr_label": "未取得"}

@st.cache_data(ttl=600, show_spinner=False)
def fetch_overnight_us_market(upto_date):
    tickers = {"sox": "^SOX", "tsm": "TSM", "nvda": "NVDA", "sp": "^GSPC", "vix": "^VIX", "tnx": "^TNX", "fx": "TWD=X"}
    res = {"sox_close": 0.0, "sox_pct": 0.0, "tsm_close": 0.0, "tsm_pct": 0.0, "nvda_close": 0.0, "nvda_pct": 0.0,
           "sp_close": 0.0, "sp_pct": 0.0, "vix_close": 0.0, "vix_pct": 0.0, "tnx_close": 0.0, "tnx_pct": 0.0,
           "fx_close": 32.0, "fx_chg": 0.0, "fx_pct": 0.0}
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
            pct = (c / p - 1.0) * 100.0 if p else 0.0
            res[f"{k}_close"], res[f"{k}_pct"] = round(c, 2), round(pct, 2)
            if k == "fx":
                res["fx_chg"] = round(c - p, 3)
        except Exception:
            continue
    return res

def get_schedule_state(tw_df):
    now = datetime.now(TZ)
    cur_d = now.date()
    unique_dates = sorted(list(set(_index_dates(tw_df))), reverse=True)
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
    banner_state = "live" if (is_trading and now.time() >= dtime(8, 30)) else ("waiting" if is_trading else "closed")
    banner_msg = (f"🟢 今日（{cur_d:%Y/%m/%d}）08:30 盤前晨會簡報已上線！" if banner_state == "live"
                  else (f"⏳ 今日（{cur_d:%Y/%m/%d}）晨會將於 08:30 準時開始。" if banner_state == "waiting"
                        else f"🔴 今日（{cur_d:%Y/%m/%d}）非台股交易日。顯示下一交易日（{archive_dates[0]:%Y/%m/%d}）的盤前晨會簡報。"))
    return {"archive_dates": archive_dates, "banner_state": banner_state, "banner_msg": banner_msg}

def compute_tech_fact_card(df_full, target_trade_date, label_name):
    dts = _index_dates(df_full)
    now = datetime.now(TZ)
    mask = dts < target_trade_date
    if now.time() < dtime(13, 35):
        mask = mask & (dts < now.date())
    d = df_full[mask].copy()
    if len(d) < 30:
        return None
    for p in (5, 10, 20, 60, 240):
        d[f"MA{p}"] = d["Close"].rolling(p).mean()
    d["VolMA5"] = d["Volume"].rolling(5).mean()
    r_last, r_prev = d.iloc[-1], d.iloc[-2] if len(d) >= 2 else d.iloc[-1]
    c, o, h, l = float(r_last["Close"]), float(r_last["Open"]), float(r_last["High"]), float(r_last["Low"])
    prev_c = float(r_prev["Close"])
    chg, pct = c - prev_c, (c / prev_c - 1.0) * 100.0 if prev_c else 0.0
    ma5, ma20, ma60, ma240 = float(r_last["MA5"]), float(r_last["MA20"]), float(r_last["MA60"] or r_last["MA20"]), float(r_last["MA240"] or r_last["MA20"])
    vol_cur = float(r_last["Volume"] or 0.0)
    vol_ma5 = float(r_last["VolMA5"] or 0.0)
    h20, l20 = float(d.tail(20)["High"].max()), float(d.tail(20)["Low"].min())
    return {
        "date_str": r_last.name.strftime("%Y/%m/%d"), "close": c,
        "trend_fact": f"收盤 {c:,.2f}（{chg:+.2f}，{pct:+.2f}%）｜5MA {ma5:,.2f}｜20MA {ma20:,.2f}｜60MA {ma60:,.2f}｜240MA {ma240:,.2f}",
        "vol_fact": f"成交金額 {fmt_tw_amount(vol_cur)}（五日均量 {fmt_tw_amount(vol_ma5)}）",
        "kbar_fact": f"開 {o:,.2f} / 高 {h:,.2f} / 低 {l:,.2f} / 收 {c:,.2f}",
        "levels_fact": f"前高 {h:,.2f}、前低 {l:,.2f}｜20日高 {h20:,.2f}、20日低 {l20:,.2f}",
        "cond_fact": f"站上 {max(h, ma5):,.2f} 偏強觀察；跌破 {min(l, ma5):,.2f} 偏弱留意支撐。",
    }

@st.cache_data(ttl=900, show_spinner=False)
def fetch_and_select_top10_news(start_iso, end_iso, max_count=MAX_NEWS_COUNT):
    start_dt, end_dt = datetime.fromisoformat(start_iso), datetime.fromisoformat(end_iso)
    start_ts, end_ts = int(start_dt.timestamp()), int(end_dt.timestamp())
    out, seen = [], set()
    try:
        r = requests.get("https://api.cnyes.com/media/api/v1/newslist/category/headline",
                         params={"startAt": start_ts, "endAt": end_ts, "limit": 20},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        if r.status_code == 200:
            for it in r.json().get("items", {}).get("data", []):
                title = str(it.get("title", "")).strip()
                nid, pub_ts = it.get("newsId"), it.get("publishAt", 0)
                if nid and title and len(title) >= 8 and title not in seen:
                    seen.add(title)
                    pub_str = datetime.fromtimestamp(pub_ts, TZ).strftime("%Y/%m/%d %H:%M") if pub_ts else ""
                    out.append({"source": "鉅亨網", "title": title, "url": f"https://news.cnyes.com/news/id/{nid}",
                                "pub": pub_str, "cluster_name": "財經頭條", "consensus": 1})
                    if len(out) >= max_count:
                        break
    except Exception:
        pass
    return out

def build_external_ai_prompt(briefing):
    tw_c, fl, us = briefing["tw_card"], briefing["flow"], briefing["us"]
    news_sec = "\n".join(f"{i}. [{n['title']}]({n['url']})" for i, n in enumerate(briefing["news_list"], 1)) or "無"
    return f"""請擔任專業台股策略分析師，分析 {briefing['target_d']:%Y/%m/%d} 交易日展望：
- 大盤技術面：{tw_c['trend_fact']}｜{tw_c['vol_fact']}｜{tw_c['cond_fact']}
- 籌碼面：外資 {fl['f1']:+.2f}億（5日 {fl['f5']:+.2f}億）、投信 {fl['t1']:+.2f}億、自營 {fl['z1']:+.2f}億
- 國際盤：費半 {us['sox_close']:,.2f} ({us['sox_pct']:+.2f}%)、台積電ADR {us['tsm_close']:,.2f} ({us['tsm_pct']:+.2f}%)、匯率 {us['fx_close']:.2f}
- 新聞：\n{news_sec}"""

def _render_snapshot_cards(us_info):
    st.markdown(f"""<div class="snap-grid">
      <div class="snap-card"><div class="snap-lbl">費半</div><div class="snap-val">{us_info['sox_close']:,.2f}</div><div class="snap-chg" style="color:{UP if us_info['sox_pct']>=0 else DN}">{us_info['sox_pct']:+.2f}%</div></div>
      <div class="snap-card"><div class="snap-lbl">台積電 ADR</div><div class="snap-val">{us_info['tsm_close']:,.2f}</div><div class="snap-chg" style="color:{UP if us_info['tsm_pct']>=0 else DN}">{us_info['tsm_pct']:+.2f}%</div></div>
      <div class="snap-card"><div class="snap-lbl">VIX</div><div class="snap-val">{us_info['vix_close']:,.2f}</div><div class="snap-chg" style="color:{UP if us_info['vix_pct']>=0 else DN}">{us_info['vix_pct']:+.2f}%</div></div>
      <div class="snap-card"><div class="snap-lbl">美債 10Y</div><div class="snap-val">{us_info['tnx_close']:.2f}%</div><div class="snap-chg" style="color:{UP if us_info['tnx_pct']>=0 else DN}">{us_info['tnx_pct']:+.2f}%</div></div>
      <div class="snap-card"><div class="snap-lbl">USD/TWD</div><div class="snap-val">{us_info['fx_close']:.2f}</div><div class="snap-chg" style="color:{UP if us_info['fx_pct']>=0 else DN}">{us_info['fx_pct']:+.2f}%</div></div>
    </div>""", unsafe_allow_html=True)

def _render_tech_card_box(title_label, card):
    if not card:
        st.warning(f"{title_label} 資料不足。")
        return
    st.markdown(f"""<div class="fact-box">
      <div style="font-size:1.05rem;font-weight:800;color:#fff;margin-bottom:6px">📊 {title_label}（基準日：{card['date_str']}）</div>
      <div><b>• 趨勢與均線：</b>{card['trend_fact']}</div>
      <div><b>• 量能：</b>{card['vol_fact']}</div>
      <div><b>• K棒：</b>{card['kbar_fact']}</div>
      <div><b>• 支撐壓力：</b>{card['cond_fact']}</div>
    </div>""", unsafe_allow_html=True)

def briefing_page():
    with st.container(key="vote_card"):
        st.markdown("<div class='fl-h'>晨會<small>盤前簡報與 AI 提示詞</small></div>", unsafe_allow_html=True)
        tw_df = load_taiex_daily_verified()
        flows_all = last_15_flows()
        if tw_df.empty:
            st.error("無法取得台股歷史日線資料。")
            return
        sched = get_schedule_state(tw_df)
        st.info(sched["banner_msg"])
        sel_d = st.selectbox("📅 選擇晨會交易日", sched["archive_dates"], format_func=lambda d: f"{d:%Y/%m/%d}（週{WD[d.weekday()]}）")
        tw_card = compute_tech_fact_card(tw_df, sel_d, "加權指數 (^TWII)")
        sub_flows = [x for x in flows_all if x["dt"] < sel_d] or flows_all
        f_last = sub_flows[-1] if sub_flows else {"外資": 0, "投信": 0, "自營": 0, "ymd": sel_d.strftime("%Y%m%d")}
        flow_dict = {"f1": round(f_last["外資"] / 1e8, 2), "f5": round(sum(x["外資"] for x in sub_flows[-5:]) / 1e8, 2),
                     "t1": round(f_last["投信"] / 1e8, 2), "z1": round(f_last["自營"] / 1e8, 2), "ymd": f_last["ymd"]}
        us_info = fetch_overnight_us_market(sel_d)
        news_list = fetch_and_select_top10_news((sel_d - timedelta(days=1)).isoformat(), sel_d.isoformat())
        briefing = {"target_d": sel_d, "tw_card": tw_card, "flow": flow_dict, "us": us_info, "news_list": news_list}
        prompt_text = build_external_ai_prompt(briefing)
        with st.expander("📋 檢視 AI 提示詞"):
            st.code(prompt_text, language="markdown")
        _render_snapshot_cards(us_info)
        _render_tech_card_box("加權指數 (^TWII)", tw_card)

def _df_to_game_bars(df):
    if df is None or df.empty:
        return []
    return [{"time": idx.strftime("%Y-%m-%d"), "open": round(float(r["Open"]), 2), "high": round(float(r["High"]), 2),
             "low": round(float(r["Low"]), 2), "close": round(float(r["Close"]), 2), "volume": round(float(r.get("Volume", 0) or 0), 2)}
            for idx, r in df.iterrows() if pd.notna(r["Close"]) and float(r["Close"]) > 0]

@st.cache_data(ttl=900, show_spinner=False)
def _load_practice_taiex_df(period="max"):
    idx_df = load_taiex_daily_verified(period=period).copy()
    return idx_df, bool(not idx_df.empty and (idx_df["Volume"] > 0).any() and float(idx_df["Volume"].max()) >= 1e9)

def practice_page():
    with st.container(key="vote_card"):
        st.markdown("<div class='fl-h'>練習<small>K 線盲測與資金配置</small></div>", unsafe_allow_html=True)
        idx_df, idx_is_amt = _load_practice_taiex_df("max")
        stk_df = load_daily(SYM, "max")
        st.dataframe(pd.DataFrame(_df_to_game_bars(stk_df)[-10:][::-1]), hide_index=True, use_container_width=True)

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
