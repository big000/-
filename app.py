import os, io, csv, json, time, re, math, unicodedata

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

.st-key-vote_card [data-testid="stSelectbox"] [data-baseweb="select"],
.st-key-strat_card [data-testid="stSelectbox"] [data-baseweb="select"],
.st-key-vote_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.st-key-strat_card [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.st-key-vote_card [data-baseweb="select"] > div,
.st-key-strat_card [data-baseweb="select"] > div{
  background-color:#282138!important;
  border:1px solid #584b78!important;
  border-radius:8px!important;
  color:#ffffff!important;
}
.st-key-vote_card [data-baseweb="select"] span,
.st-key-vote_card [data-baseweb="select"] div,
.st-key-strat_card [data-baseweb="select"] span,
.st-key-strat_card [data-baseweb="select"] div{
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


/* 儀表板資訊層級：提高閱讀尺寸、保留深色高對比 */
html,body,[data-testid="stAppViewContainer"]{font-size:16px}
.ttl{font-size:1.28rem;line-height:1.45}
.ttl span{font-size:1rem}
.fl-h{font-size:1.38rem;line-height:1.45}
.fl-h small{font-size:1rem}
.fact-box{font-size:1.06rem;line-height:1.75;padding:14px 18px}
.news-item{padding:13px 16px;gap:7px}
.news-item a{font-size:1.12rem;line-height:1.55}
.news-meta{font-size:.96rem;gap:12px}
.badge,.badge-hot,.badge-ir{font-size:.88rem;padding:3px 9px}
.snap-grid{gap:14px}
.snap-card{padding:13px 16px}
.snap-lbl{font-size:1rem}
.snap-val{font-size:1.7rem}
.snap-chg{font-size:1rem}
.st-key-chart_card iframe,.st-key-chart_card_s iframe,.st-key-chart_card_fx iframe{width:100%!important}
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
        # 只有完全沒有視窗內報價才退回最近有效時段；1-2 筆最新報價也必須留在原本時間位置。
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

            item["融券"] = fm.get("short_lots", 0)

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

  // Lightweight Charts 4.x has no visible-price-range-change subscription.
  // Dragging the right price axis changes priceToCoordinate() without changing
  // the logical time range, so refresh the SVG overlay throughout that gesture.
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
  // Mouse fallback for browsers that dispatch axis drags as mouse events.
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
    'const fmtTW=ts=>new Intl.DateTimeFormat("zh-TW",{timeZone:"Asia/Taipei",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(ts*1000));'
    'chart=mk({handleScroll:false,handleScale:false,'
    'localization:{timeFormatter:t=>typeof t==="number"?fmtTW(t):String(t)},'
    'timeScale:{visible:true,borderColor:"#1f1f26",timeVisible:true,secondsVisible:false,fixLeftEdge:true,fixRightEdge:true,rightOffset:0,'
    'tickMarkFormatter:t=>typeof t==="number"?fmtTW(t):String(t)},'
    'rightPriceScale:{borderColor:"#1f1f26",scaleMargins:{top:.12,bottom:.12}}});'
    'const fxUp=DN,fxDn=UP,fmt={type:"price",precision:4,minMove:.0001};'
    'const fx=chart.addBaselineSeries({baseValue:{type:"price",price:D.base},topLineColor:fxUp,'
    'topFillColor1:"rgba(34,197,94,.03)",topFillColor2:"rgba(34,197,94,.30)",'
    'bottomLineColor:fxDn,bottomFillColor1:"rgba(255,77,90,.30)",bottomFillColor2:"rgba(255,77,90,.03)",'
    'lineWidth:2,priceLineVisible:false,lastValueVisible:true,priceFormat:fmt});'
    'const ptMap=new Map();D.pts.forEach(p=>{if(p[0]>=D.startTs&&p[0]<=D.endTs)ptMap.set(p[0],p);});'
    'const sortedPts=Array.from(ptMap.values()).sort((a,b)=>a[0]-b[0]);'
    'const seriesData=[{time:D.startTs}];'
    'sortedPts.forEach(p=>seriesData.push({time:p[0],value:p[2]}));'
    'if(D.endTs>D.startTs)seriesData.push({time:D.endTs});'
    'seriesData.sort((a,b)=>a.time-b.time);fx.setData(seriesData);'
    'fx.createPriceLine({price:D.base,color:"rgba(255,255,255,.58)",lineWidth:1,lineStyle:2,axisLabelVisible:true,title:"觀察基準 "+D.base.toFixed(4)});'
    'if(D.closePx!=null)fx.createPriceLine({price:D.closePx,color:"#facc15",lineWidth:2,lineStyle:2,axisLabelVisible:true,title:D.closeLabel+" "+D.closePx.toFixed(4)});'
    'const setWindow=()=>{try{chart.timeScale().setVisibleRange({from:D.startTs,to:D.endTs});}catch(e){chart.timeScale().fitContent();}};'
    'setWindow();requestAnimationFrame(setWindow);setTimeout(setWindow,120);'
    'window.redraw=setWindow;'
    'const statusEl=document.getElementById("status");if(statusEl){statusEl.textContent=D.status||"固定觀察窗";statusEl.className="status-"+(D.statusClass||"off");}'
    'function nearestAt(t){if(!sortedPts.length)return null;let lo=0,hi=sortedPts.length-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(sortedPts[mid][0]<=t)lo=mid;else hi=mid-1;}return sortedPts[lo][0]<=t?sortedPts[lo]:sortedPts[0];}'
    'function show(t){const p=nearestAt(t);if(!p){lg.textContent="尚無可用匯率報價｜沿用最近交易時段";return;}'
    'const dt=fmtTW(p[0]),delta=p[2]-D.base,clr=delta>=0?fxUp:fxDn,sg=delta>=0?"+":"",pc=D.base?delta/D.base*100:0;'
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
    # 00631L 的 Yahoo 5 分 K 有時最後停在 13:20；若當日日線有官方收盤價，
    # 以該官方價補上 13:30 收盤點，避免分時線在收盤前 10 分鐘中斷。
    close_was_added = False
    close_day = pd.Timestamp(session_date).date() if session_date is not None else ref_day
    if session_close is not None and close_day == ref_day and end_dt.time() == dtime(13, 30):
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

    # 保留原時間窗內所有報價；少於三筆不代表應該切換視窗。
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
    latest_text = latest_dt.strftime("%m/%d %H:%M") if latest_dt else "無報價"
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

    daily = load_taiex_daily_verified(period="max")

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

            latest_intraday = load_intraday()
            daily_display = _merge_latest_intraday_into_daily(daily, latest_intraday, min_bars=1, update_volume=False)
            components.html(daily_html(daily_display, h=560, n=600, is_amount=True), height=560)



    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    with st.container(key="flow_card"):

        with st.spinner("讀取證交所三大法人、融資融券與近 10 日大盤維持率…"):

            days = last_10_flows()

        if days:

            components.html(flows_html(days), height=415, scrolling=False)

        else:

            st.warning("目前無法取得證交所三大法人與融資融券資料。")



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



    # 上市 00631L 的最新兩個月份以證交所官方日成交資料校準；若官方端暫時無回應則沿用 Yahoo。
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

    # Yahoo 最近日線若覆蓋到相同日期，重新套用證交所官方資料，避免官方校準被覆蓋。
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

        # 只更新最後一個日線交易日及其後的新交易日；不拿歷史 5 分 K 重寫整段日線。
        # 若當日已有證交所官方收盤資料且市場已收盤，保留官方日 K，避免不完整 5 分 K 覆蓋。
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
        # 使用 18.8% 作為 20% 漲跌幅限制的緩衝門檻，降低行情資料精度差異造成的漏判。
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
        # 空單平倉需要買進；一字漲停沒有賣單時不可假設成交。
        if pos < 0 and _one_word_limit(i, "up"):
            _record_blocked(i, "買進回補", lbl)
            return False
        # 多單平倉需要賣出；一字跌停沒有買盤時不可假設成交。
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

                components.html(intraday_html(
                    d, prev_close(df, d), h=390, step=300, floor=0.5, dec=2, mm=0.01,
                    session_close=(float(df["Close"].iloc[-1]) if not df.empty else None),
                    session_date=(df.index[-1] if not df.empty else None)), height=400)

        else:

            components.html(daily_html(df, h=560, n=600, is_amount=False, markers=strat_markers), height=560)



    if s["trades"]:

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

        with st.container(key="trade_card"):

            st.markdown(f"<div class='fl-h'>最近 10 筆模擬交易<small>共累積 {len(s['trades'])} 筆</small></div>", unsafe_allow_html=True)

            st.dataframe(pd.DataFrame(s["trades"][-10:][::-1]), hide_index=True, use_container_width=True)

    if s.get("blocked_orders"):

        with st.expander("⚠️ 回測中因一字漲跌停而未成交的委託"):

            st.caption("這些訊號不會計入成交與損益；持倉會保留，後續交易日再依策略訊號判斷。")

            st.dataframe(pd.DataFrame(s["blocked_orders"][::-1]), hide_index=True, use_container_width=True)



# ───────────────────────── 頁面三：匯率 (USD/TWD & 外資期貨空單) ─────────────────────────

def fx_page():

    daily = load_daily(FX_TICKER, period="max")

    with st.container(key="chart_card_fx"):

        l, r = st.columns([5, 2], vertical_alignment="center")

        l.markdown(f"<div class='ttl'>美元兌新台幣<span>USD/TWD ({FX_TICKER})</span></div>", unsafe_allow_html=True)

        with r:

            tf = pick("週期", ["分時圖", "日線圖"], "tf_fx")

        if tf == "分時圖":

            d = load_fx_intraday()

            if daily.empty and d.empty:

                st.warning("目前抓不到匯率分時與日線資料，請稍後再試。")

            else:

                components.html(fx_intraday_html(d, h=390, daily=daily), height=400)

        elif daily.empty:

            st.warning("匯率日線資料載入失敗。")

        else:

            components.html(daily_line_html(daily, h=560, n=600), height=560)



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
            return cl["id"], cl["name"], 24
    return "general_mkt", "市場焦點 / 新興題材", 22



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



NEWS_ENTITY_GROUPS = (
    ("new_life", ("新壽", "新光人壽", "新光壽")),
    ("tsmc", ("台積電", "台積", "TSMC", "2330")),
    ("nvidia", ("輝達", "NVIDIA", "NVDA", "黃仁勳")),
    ("foxconn", ("鴻海", "富士康", "2317")),
    ("fed", ("聯準會", "Fed", "鮑爾", "Powell")),
    ("trump", ("川普", "特朗普", "Trump")),
)

NEWS_EVENT_GROUPS = (
    ("cyber_access", ("異常存取", "異常登入", "未授權存取", "撞庫", "遭駭", "駭客入侵", "帳號遭盜")),
    ("policy_doc", ("電子保單", "保單專區", "保單下載", "保單系統")),
    ("data_leak", ("個資外洩", "資料外洩", "個資遭竊", "資料遭竊")),
    ("earnings", ("財報", "營收", "獲利", "EPS", "每股盈餘")),
    ("guidance", ("展望", "財測", "下修展望", "上修展望")),
    ("rate_decision", ("升息", "降息", "利率決策", "維持利率")),
    ("tariff", ("關稅", "加徵關稅", "豁免關稅", "貿易戰")),
    ("export_control", ("出口管制", "晶片禁令", "出口禁令")),
    ("earthquake", ("地震", "強震", "餘震")),
    ("war", ("空襲", "軍事衝突", "開戰", "停火", "戰事")),
    ("short_selling", ("限空令", "禁空令", "平盤以下不得放空")),
)

NEWS_HEADLINE_NOISE = (
    "今天", "昨日", "今早", "最新消息", "最新報導", "快訊", "市場關注",
    "表示", "指出", "透露", "宣布", "受影響", "多人受影響", "引發關注",
    "金管會", "證交所", "央行", "立法院", "行政院",
)


def _normalize_event_title(title):
    t = unicodedata.normalize("NFKC", str(title or "")).lower()
    t = t.replace("新光人壽", "新壽").replace("新光壽", "新壽")
    t = t.replace("電子保單專區", "電子保單").replace("保單下載系統", "電子保單系統")
    t = t.replace("遭異常存取", "異常存取").replace("出現異常存取", "異常存取")
    return re.sub(r"\s+", "", t)


def _news_char_ngrams(title, n):
    t = _normalize_event_title(title)
    for noise in NEWS_HEADLINE_NOISE:
        t = t.replace(noise.lower(), "")
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]+|[a-z0-9]+", t):
        if len(run) >= n:
            out.update(run[i:i+n] for i in range(len(run)-n+1))
    return out


def _news_concept_hits(title, groups):
    t = _normalize_event_title(title)
    return {key for key, aliases in groups if any(alias.lower() in t for alias in aliases)}


def _news_entity_hits(title):
    t = _normalize_event_title(title)
    hits = _news_concept_hits(t, NEWS_ENTITY_GROUPS)
    for code, aliases in TW50_CONSTITUENTS.items():
        if code.lower() in t or any(str(alias).lower() in t for alias in aliases):
            hits.add("tw50:" + code)
    return hits


def _is_similar_event(title_a, title_b, threshold=0.42):
    """依公司／事件／數字錨點與標題片語重疊，辨識不同寫法的同一新聞事件。"""
    if not title_a or not title_b:
        return False

    a = _normalize_event_title(title_a)
    b = _normalize_event_title(title_b)
    if a == b:
        return True

    entities_a, entities_b = _news_entity_hits(a), _news_entity_hits(b)
    events_a, events_b = _news_concept_hits(a, NEWS_EVENT_GROUPS), _news_concept_hits(b, NEWS_EVENT_GROUPS)
    shared_entities = entities_a & entities_b
    shared_events = events_a & events_b
    nums_a = set(re.findall(r"\d+(?:\.\d+)?", a))
    nums_b = set(re.findall(r"\d+(?:\.\d+)?", b))

    # 同一組織、同一類事件，且出現相同數字，通常代表同一事件的不同標題。
    if shared_entities and shared_events and (len(shared_events) >= 2 or bool(nums_a & nums_b)):
        return True

    a2, b2 = _news_char_ngrams(a, 2), _news_char_ngrams(b, 2)
    a3, b3 = _news_char_ngrams(a, 3), _news_char_ngrams(b, 3)
    a4, b4 = _news_char_ngrams(a, 4), _news_char_ngrams(b, 4)
    if not a2 or not b2:
        return False

    inter2, inter3, inter4 = a2 & b2, a3 & b3, a4 & b4
    union2 = a2 | b2
    jaccard2 = len(inter2) / len(union2) if union2 else 0.0
    overlap2 = len(inter2) / min(len(a2), len(b2)) if min(len(a2), len(b2)) else 0.0

    # 標題長短不一時，使用較短標題的覆蓋率，避免附加背景句稀釋相似度。
    if len(inter4) >= 2 and overlap2 >= 0.48:
        return True
    if len(inter3) >= 5 and overlap2 >= 0.56:
        return True
    if jaccard2 >= threshold:
        return True
    if shared_entities and len(inter3) >= 3 and overlap2 >= 0.42:
        return True
    return False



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

def fetch_and_select_top10_news(start_iso, end_iso, max_count=MAX_NEWS_COUNT, dedup_version="event-v2"):

    start_dt = datetime.fromisoformat(start_iso)

    end_dt = datetime.fromisoformat(end_iso)

    after_str = (start_dt.date() - timedelta(days=1)).strftime("%Y-%m-%d")

    before_str = (end_dt.date() + timedelta(days=1)).strftime("%Y-%m-%d")

    start_ts = int(start_dt.timestamp())

    end_ts = int(end_dt.timestamp())



    raw_candidates = []

    seen_titles = set()
    seen_urls = set()

    headers = {"User-Agent": "Mozilla/5.0"}



    for cat in ("headline", "tw_stock", "us_stock", "wd_macro"):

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

                    url = f"https://news.cnyes.com/news/id/{nid}"

                    pub_str = pub_dt.strftime("%Y/%m/%d %H:%M")

                    score = _score_news_impact(title, cw, pub_dt, end_dt, is_paywall=False)

                    if cat == "headline":

                        score += 4.0

                    seen_titles.add(title)
                    seen_urls.add(url)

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

    risk_query = f"({zh_sites}) (維持率 OR 限空令 OR 禁空令 OR 國安基金 OR 金管會 OR 證交所 OR 斷頭) after:{after_str} before:{before_str}"
    global_query = f"({zh_sites}) (費半 OR 台積電ADR OR 輝達 OR VIX OR 聯準會 OR 升息 OR 降息) after:{after_str} before:{before_str}"

    tasks = [
        ("https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=zh-TW&gl=TW&ceid=TW:zh-Hant", "財經頭條", "tw_biz", False, 20),
        ("https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en", "US Business", "us_biz", False, 12),
        ("https://news.google.com/rss/headlines/section/topic/WORLD?hl=zh-TW&gl=TW&ceid=TW:zh-Hant", "國際頭條", "tw_world", False, 15),
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(risk_query)}&hl=zh-TW&gl=TW", "財經媒體", "zh_whitelist", False, 15),
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(global_query)}&hl=zh-TW&gl=TW", "財經媒體", "zh_whitelist", False, 15),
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

                if item["title"] not in seen_titles and item["url"] not in seen_urls:

                    seen_titles.add(item["title"])
                    seen_urls.add(item["url"])

                    raw_candidates.append(item)



    for i, c1 in enumerate(raw_candidates):

        sources_set = {c1["source"]}

        for j, c2 in enumerate(raw_candidates):

            if i != j and _is_similar_event(c1["title"], c2["title"], threshold=0.38):

                sources_set.add(c2["source"])

        c1["consensus"] = len(sources_set)

        if c1["consensus"] >= 2:

            c1["score"] += (c1["consensus"] - 1) * 18.0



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

            if any(_is_similar_event(cand["title"], s["title"], threshold=0.42) for s in selected):

                continue

            selected.append(cand)



    return selected[:max_count]



@st.cache_data(ttl=900, show_spinner=False)

def fetch_tw50_ir_news(start_iso, end_iso, max_count=8):

    start_dt = datetime.fromisoformat(start_iso)

    end_dt = datetime.fromisoformat(end_iso)

    after_str = (start_dt.date() - timedelta(days=1)).strftime("%Y-%m-%d")

    before_str = (end_dt.date() + timedelta(days=1)).strftime("%Y-%m-%d")

    start_ts = int(start_dt.timestamp())

    end_ts = int(end_dt.timestamp())



    headers = {"User-Agent": "Mozilla/5.0"}

    candidates = []

    seen_titles = set()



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

    cards_html = (
        '<div class="snap-grid">'
        f'<div class="snap-card"><div class="snap-lbl">費半</div><div class="snap-val">{us_info["sox_close"]:,.2f}</div>{_chg_html(us_info["sox_pct"])}</div>'
        f'<div class="snap-card"><div class="snap-lbl">台積電 ADR</div><div class="snap-val">{us_info["tsm_close"]:,.2f}</div>{_chg_html(us_info["tsm_pct"])}</div>'
        f'<div class="snap-card"><div class="snap-lbl">VIX</div><div class="snap-val">{us_info["vix_close"]:,.2f}</div>{_chg_html(us_info["vix_pct"])}</div>'
        f'<div class="snap-card"><div class="snap-lbl">美債 10Y 殖利率</div><div class="snap-val">{us_info["tnx_close"]:.2f}%</div>{_chg_html(us_info["tnx_pct"])}</div>'
        f'<div class="snap-card"><div class="snap-lbl">匯率 (USD/TWD)</div><div class="snap-val">{us_info["fx_close"]:.2f}</div><div class="snap-chg" style="color:{DN if float(us_info.get("fx_pct", 0) or 0) >= 0 else UP}">{("▲" if us_info["fx_pct"] > 0 else ("▼" if us_info["fx_pct"] < 0 else "—"))} {us_info["fx_chg"]:+.2f}（{us_info["fx_pct"]:+.2f}%）</div></div>'
        '</div>'
    )
    st.markdown(cards_html, unsafe_allow_html=True)



def _render_tech_card_box(title_label, card):
    if not card:
        st.warning(f"{title_label} 資料不足，無法產生技術面事實卡。")
        return
    html = (
        '<div class="fact-box">'
        f'<div style="font-size:1.05rem;font-weight:800;color:#ffffff;margin-bottom:6px">📊 {title_label}（基準日：{card["date_str"]}）</div>'
        f'<div><b>• 趨勢與均線位階：</b>{card["trend_fact"]}</div>'
        f'<div><b>• 量能變化：</b>{card["vol_fact"]}</div>'
        f'<div><b>• K 棒結構：</b>{card["kbar_fact"]}</div>'
        f'<div><b>• 關鍵價位：</b>{card["levels_fact"]}</div>'
        f'<div><b>• 條件式支撐壓力：</b>{card["cond_fact"]}</div>'
        '</div>'
    )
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

            dedup_version="event-v2",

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
                    f'<div class="news-item">'
                    f'<a href="{n["url"]}" target="_blank" rel="noopener noreferrer">{idx}. {n["title"]} ↗</a>'
                    f'<div class="news-meta">{hot_badge}<span class="badge">{n["source"]}</span><span class="badge">{n["cluster_name"]}</span>{pub_txt}</div>'
                    f'</div>',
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
                    f'<div class="news-item">'
                    f'<a href="{it["url"]}" target="_blank" rel="noopener noreferrer">{idx}. 【{it["code"]} {it["company"]}】{it["title"]} ↗</a>'
                    f'<div class="news-meta"><span class="badge-ir">0050 成分股法說會</span><span class="badge">{it["source"]}</span>{pub_txt}</div>'
                    f'</div>',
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

  .grp { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }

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

    background: linear-gradient(180deg, #211a2e, #171221); border: 1px solid #382d4f;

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

  .chart-box { background: #000; border: 1px solid #352b4a; border-radius: 14px; overflow: hidden; position: relative; }

  .chart-head {

    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;

    padding: 7px 12px; background: #14101d; border-bottom: 1px solid #2b233c; font-size: .85rem; font-weight: 800;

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

  .cp-box { background: var(--card2); border: 1px solid #392e52; border-radius: 13px; padding: 12px 14px; display: flex; flex-direction: column; }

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

    background: #130e1e; border: 1px solid #3f325c; border-radius: 10px;

    padding: 7px 9px; margin-bottom: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px;

  }

  .lev-quick-bar .lbl { font-size: .75rem; font-weight: 800; color: var(--gold); white-space: nowrap; }



  .maint-wrap { margin-top: 6px; background: #100c17; border: 1px solid #382d4f; border-radius: 9px; padding: 8px 10px; }

  .maint-track { height: 9px; background: #261e36; border-radius: 99px; overflow: hidden; margin-top: 5px; }

  .maint-fill { height: 100%; width: 100%; background: linear-gradient(90deg, #22c55e, #84cc16); transition: width .25s ease; }

  .maint-fill.warn { background: linear-gradient(90deg, #f59e0b, #f97316); }

  .maint-fill.danger { background: linear-gradient(90deg, #dc2626, #ff4d5a); }



  .pending-box {

    margin-top: 8px; background: #100c17; border: 1px solid #382d4f; border-radius: 8px;

    padding: 6px 9px; font-size: .76rem; max-height: 82px; overflow-y: auto;

  }

  .event-feed {

    margin-top: 8px; flex: 1; min-height: 120px; max-height: 175px; overflow-y: auto; font-size: .78rem; line-height: 1.5;

    background: #0d0a13; border: 1px solid #2b233c; border-radius: 8px; padding: 6px 10px; color: #d6d2e6;

    font-variant-numeric: tabular-nums;

  }



  .result-banner {

    display: none; background: linear-gradient(180deg, #1b1429, #130f1d);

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

  .kpi-card { background: #100c18; border: 1px solid #34294a; border-radius: 10px; padding: 8px 11px; }

  .kpi-lbl { font-size: .72rem; color: var(--muted); font-weight: 700; }

  .kpi-val { font-size: 1.2rem; font-weight: 900; margin-top: 2px; font-variant-numeric: tabular-nums; }

  .kpi-sub { font-size: .71rem; color: #c7c1dc; margin-top: 2px; font-variant-numeric: tabular-nums; }

  .eq-chart-wrap {

    margin-top: 12px; background: #000; border: 1px solid #352b4a; border-radius: 12px;

    overflow: hidden; position: relative;

  }

  .eq-chart-head {

    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;

    padding: 7px 12px; background: #14101d; border-bottom: 1px solid #2b233c; font-size: .82rem; font-weight: 800;

  }

  .eq-lg {

    position: absolute; left: 10px; top: 38px; z-index: 6; font-size: 11.5px; line-height: 1.5;

    color: #e6e2f5; pointer-events: none; text-shadow: 0 0 6px #000, 0 0 3px #000; font-variant-numeric: tabular-nums;

    max-width: calc(100% - 85px);

  }

  .nav-tbl-wrap { margin-top: 12px; background: #100c18; border: 1px solid #34294a; border-radius: 12px; padding: 10px 12px; }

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

  th { background: #241c33; color: #d6d2e6; padding: 6px 8px; text-align: right; border-bottom: 1px solid #3c3057; position: sticky; top: 0; z-index: 2; }

  th.c, td.c { text-align: center; }

  th.l, td.l { text-align: left; }

  td { padding: 5px 8px; text-align: right; border-bottom: 1px solid rgba(60,48,87,.45); vertical-align: top; }

  .up-txt { color: var(--up); font-weight: 800; }

  .dn-txt { color: var(--dn); font-weight: 800; }

  .short-txt { color: var(--short); font-weight: 800; }



  .float-win {

    display: none; position: fixed; top: 56px; left: calc(50% - 260px); width: 520px; max-width: 95vw;

    z-index: 9999; background: rgba(23, 18, 34, 0.98); backdrop-filter: blur(12px);

    border: 1.5px solid var(--gold); border-radius: 15px;

    box-shadow: 0 18px 48px rgba(0,0,0,.78), 0 0 22px rgba(255,200,61,.18);

    overflow: hidden;

  }

  .fw-head {

    cursor: move; user-select: none; padding: 10px 14px;

    background: linear-gradient(90deg, #271e3b, #1d162c);

    border-bottom: 1px solid #41345e; display: flex; justify-content: space-between; align-items: center;

  }

  .fw-body { padding: 12px 14px; }

  .fw-stats {

    display: grid; grid-template-columns: repeat(2, 1fr); gap: 5px 10px;

    background: #100c17; border: 1px solid #352b4a; border-radius: 10px; padding: 8px 10px;

    font-size: .77rem; margin-bottom: 9px; font-variant-numeric: tabular-nums;

  }

  .fw-buckets { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 9px; }

  .bkt-card {

    background: #151021; border: 1px solid #392e52; border-radius: 8px; padding: 6px 8px;

    font-size: .74rem; line-height: 1.4; cursor: pointer; transition: all .15s;

  }

  .bkt-card.sel { border-color: var(--gold); background: #261d3a; box-shadow: 0 0 0 1px rgba(255,200,61,.45); }

  .bkt-card.empty { opacity: .42; cursor: default; }

  .fw-tabs { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; margin-bottom: 10px; }

  .fw-cond-list {

    margin-top: 9px; max-height: 120px; overflow-y: auto; background: #100c17;

    border: 1px solid #352b4a; border-radius: 9px; padding: 6px 9px; font-size: .75rem;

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



    // 00631L 為國內指數 2 倍 ETF，漲跌幅上限為 10% × 2；非 2 倍標的使用 10%。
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

    nl, nr = st.columns([5, 5], vertical_alignment="center")

    nl.markdown("<h1>📈 破產後重生之我要靠量化交易發財</h1>", unsafe_allow_html=True)

    with nr:

        page = pick("導覽", ["大盤", "策略", "匯率", "晨會", "練習"], "nav_page")



with st.container(key="body"):

    if page == "大盤":

        market_page()

    elif page == "策略":

        strategy_page()

    elif page== "匯率":

        fx_page()

    elif page == "晨會":

        briefing_page()

    elif page == "練習":

        practice_page()
