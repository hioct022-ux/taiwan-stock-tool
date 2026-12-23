# ════════════════════════════════════════
# app.py　Streamlit 主介面
# 台股投資分析工具 v2.1
# ════════════════════════════════════════

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.expanduser('~/台股分析工具'))

from rules_text import (BUY_SCORE, STOP_PCT, HOLD_DAYS_TXT, RULE_BUY, RULE_SELL,
                        RULE_SELL_SHORT, TRACK, STAT_PERIOD, USUAL_DAILY_MOVE, MOVE_RANGE,
                        OLD_SIGNAL_HIT, EXPECT, AFTER_DROP)
from config import VERSION, VERSION_DATE, IS_LOCAL, WEIGHT_FUNDAMENTAL, WEIGHT_TECHNICAL, WEIGHT_CHIPS
from database import (init_db, get_prices, get_fundamentals, get_chips,
                      get_watchlist, add_watchlist, remove_watchlist,
                      update_watchlist_tag, search_stock, get_notes,
                      save_note, update_user_note, delete_note, get_last_update,
                      get_etf_holders, get_etf_last_update, get_ownership,
                      get_t86_last_date, get_t86_by_amount, get_inst_amount, avg_price,
                      get_t86_market_aggregate, get_chips_market_aggregate,
                      get_chips_market_agg_from_table,
                      get_exdividend, get_exdividend_upcoming, get_exdividend_by_code,
                      get_market_margin, get_futures_institutional, get_market_pe,
                      get_tags, add_tag, rename_tag, delete_tag,
                      update_watchlist_tags, get_latest_price_date,
                      add_position, get_positions, get_position_by_code,
                      get_positions_by_code, get_position, recalc_position_pnl,
                      renew_position, close_position, update_position, delete_position, incomplete_revenue_months)
from indicators import calc_all, pct_rank_score
from scorer import full_score, get_grade, generate_auto_note
from scheduler import start_scheduler, get_data_status, manual_fetch
from theme_rotation import render_theme_rotation
from sector_flow import render_sector_flow

# ── 頁面設定 ────────────────────────────
st.set_page_config(
    page_title='台股投資分析工具',
    page_icon='📈',
    layout='wide',
    initial_sidebar_state='expanded'
)

# ── 自訂樣式 ────────────────────────────
st.markdown('''
<style>
    /* ── 隱藏側邊欄收起按鈕 ── */
    div[data-testid="stSidebarCollapseButton"] {
        display: none !important;
        visibility: hidden !important;
        width: 0 !important;
        height: 0 !important;
        overflow: hidden !important;
        position: absolute !important;
        pointer-events: none !important;
    }
    .main { background-color: #0d0f12; }
    /* 縮小主內容區頂部留白，讓右側內容盡量往上對齊 */
    .block-container {
        padding-top: 1rem !important;
    }
    /* 修正 metric 元件 */
    [data-testid="stMetric"] {
        background-color: #141720;
        border: 1px solid #252a38;
        border-radius: 10px;
        padding: 12px 16px;
    }
    [data-testid="stMetricLabel"] { color: #8892a4 !important; }
    [data-testid="stMetricValue"] { color: #e2e8f0 !important; }
    [data-testid="stMetricDelta"] { color: #8892a4 !important; }
    /* 修正 info/success/warning/error 框 */
    [data-testid="stAlert"] {
        background-color: #1c2030 !important;
        border-radius: 8px !important;
        color: #e2e8f0 !important;
    }
    .stAlert p { color: #e2e8f0 !important; }
    /* 修正 caption */
    [data-testid="stCaptionContainer"] p { color: #8892a4 !important; }
    /* 修正 expander */
    [data-testid="stExpander"] {
        background-color: #141720 !important;
        border: 1px solid #252a38 !important;
        border-radius: 10px !important;
    }
    /* 修正 text_area */
    [data-testid="stTextArea"] textarea {
        background-color: #1c2030 !important;
        color: #e2e8f0 !important;
        border: 1px solid #252a38 !important;
    }
    /* 修正 selectbox */
    [data-testid="stSelectbox"] select {
        background-color: #1c2030 !important;
        color: #e2e8f0 !important;
    }
    /* 修正 text_input */
    [data-testid="stTextInput"] input {
        background-color: #1c2030 !important;
        color: #e2e8f0 !important;
        border: 1px solid #252a38 !important;
    }
    /* 修正 tab */
    [data-testid="stTabs"] [data-baseweb="tab"] {
        background-color: #141720 !important;
        color: #8892a4 !important;
    }
    [data-testid="stTabs"] [aria-selected="true"] {
        background-color: #1c2030 !important;
        color: #38bdf8 !important;
        border-bottom: 2px solid #38bdf8 !important;
    }
    /* 修正 dataframe */
    [data-testid="stDataFrame"] {
        background-color: #1c2030 !important;
    }
    /* 修正一般文字 */
    p, span, div { color: #e2e8f0; }
    h1, h2, h3, h4 { color: #e2e8f0 !important; }
    .status-bar { padding: 8px 16px; border-radius: 8px; margin-bottom: 16px;
                  font-size: 13px; font-weight: 500; color: #e2e8f0; }
    .grade-box { text-align: center; padding: 20px; border-radius: 12px;
                 border: 1px solid; margin-bottom: 16px;
                 background-color: transparent; color: #e2e8f0; }
    .condition-pass { color: #22c55e; font-size: 13px; margin: 4px 0; }
    .condition-fail { color: #ef4444; font-size: 13px; margin: 4px 0; }
    .condition-warn { color: #f59e0b; font-size: 13px; margin: 4px 0; }
    .note-box { background-color: #141720; border-radius: 10px;
                padding: 16px; margin: 8px 0; border-left: 3px solid #38bdf8;
                color: #e2e8f0; }
    .export-box { background-color: #141720; border-radius: 10px;
                  padding: 16px; font-family: monospace; font-size: 12px;
                  color: #e2e8f0; white-space: pre-wrap; line-height: 1.8; }
/* ── 修正框外偏淡文字 ─────────────────── */
/* 所有 widget label */
label { color: #f0f4f8 !important; }
.stTextInput  > label,
.stSelectbox  > label,
.stTextArea   > label,
.stRadio      > label,
.stCheckbox   > label,
.stSlider     > label,
.stNumberInput > label,
.stDateInput  > label,
.stMultiselect > label { color: #f0f4f8 !important; }
/* 側邊欄所有文字 */
[data-testid="stSidebar"] * { color: #f0f4f8 !important; }
[data-testid="stSidebar"] [data-testid="stMetricLabel"],
[data-testid="stSidebar"] [data-testid="stMetricDelta"] { color: #8892a4 !important; }
/* Markdown 內文 */
.stMarkdown, .stMarkdown p, .stMarkdown li,
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3,
.stMarkdown h4, .stMarkdown h5 { color: #f0f4f8 !important; }
/* 一般文字加強 */
p, span, div, li { color: #f0f4f8; }
h1, h2, h3, h4, h5 { color: #f0f4f8 !important; }
/* Button 文字 */
[data-testid="stBaseButton-secondary"] p { color: #f0f4f8 !important; }
/* SelectBox 選項文字 */
[data-baseweb="select"] span { color: #f0f4f8 !important; }
/* Input placeholder */
input::placeholder, textarea::placeholder { color: #6b7280 !important; }
/* Alert 框內文字（補強） */
[data-testid="stAlert"] * { color: #f0f4f8 !important; }
/* Caption 保持偏淡（刻意設計） */
[data-testid="stCaptionContainer"] p { color: #8892a4 !important; }
/* st.info / st.success / st.warning 圖示旁文字 */
[data-testid="stAlertContainer"] p,
[data-testid="stAlertContainer"] span { color: #f0f4f8 !important; }
/* Expander header */
[data-testid="stExpander"] summary span { color: #f0f4f8 !important; }
/* Dataframe 文字 */
[data-testid="stDataFrame"] * { color: #f0f4f8 !important; }

</style>
''', unsafe_allow_html=True)

# ── 圖表顯示 helper（禁用觸控拖曳/縮放，避免 iPad 變形）──
_CHART_CONFIG = {'scrollZoom': False, 'displayModeBar': False, 'doubleClick': False}


# ── 持倉追蹤 helper ─────────────────────────
def _trading_days_since(entry_date, code='TAIEX'):
    """用 prices 表計算 entry_date（含）之後的交易日數；第一天 = 1"""
    try:
        _p = get_prices(code, days=400)
        if not _p:
            _p = get_prices('TAIEX', days=400)
        n = len([r for r in _p if r['date'] >= entry_date])
        return max(1, n)
    except Exception:
        return 1


def _trade_cost(amount, is_sell=False):
    """單邊交易成本：手續費（含折扣與低消）+ 賣出時的證交稅"""
    from config import FEE_RATE, FEE_DISCOUNT, FEE_MIN, TAX_RATE
    fee = max(amount * FEE_RATE * FEE_DISCOUNT, FEE_MIN) if amount > 0 else 0
    tax = amount * TAX_RATE if is_sell else 0
    return fee + tax


def _position_pnl(entry_price, exit_price, shares):
    """回傳 (毛損益%, 淨損益%, 毛損益金額, 淨損益金額, 總成本)"""
    buy_amt  = entry_price * shares
    sell_amt = exit_price  * shares
    gross    = sell_amt - buy_amt
    cost     = _trade_cost(buy_amt, False) + _trade_cost(sell_amt, True)
    net      = gross - cost
    gross_pct = (gross / buy_amt * 100) if buy_amt else 0
    net_pct   = (net   / buy_amt * 100) if buy_amt else 0
    return round(gross_pct, 2), round(net_pct, 2), round(gross), round(net), round(cost)


def _latest_close(code):
    """取最新收盤價（本機讀 DB、雲端讀 JSON），失敗回 None"""
    try:
        if IS_LOCAL:
            _p = get_prices(code, days=1)
        else:
            _p, _, _, _ = _read_stock_json(code)
        return _p[-1]['close'] if _p else None
    except Exception:
        return None

def _current_data_date():
    """目前資料的最新交易日（本機讀 DB 的 TAIEX、雲端讀 TAIEX.json）。取不到回傳 None。"""
    try:
        if IS_LOCAL:
            _p = get_prices('TAIEX', days=1)
        else:
            import json as _j
            _jb = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'json')
            with open(os.path.join(_jb, 'TAIEX.json'), encoding='utf-8') as _f:
                _p = _j.load(_f).get('prices', [])[-1:]
        return _p[-1]['date'] if _p else None
    except Exception:
        return None


def _positions_unlocked():
    """雲端版持倉區塊的密碼關卡（2026-08新增）。
    本機一律視為已解鎖（自己的電腦不需要密碼）；雲端需輸入 Streamlit Secrets
    裡設定的 POSITIONS_PASSWORD 才能看到持倉觀察（唯讀，不提供新增/編輯）。
    未設定 POSITIONS_PASSWORD 時，保守起見直接不顯示，避免資料誤公開。"""
    if IS_LOCAL:
        return True
    if st.session_state.get('_pos_unlocked'):
        return True
    try:
        _pw_correct = st.secrets.get('POSITIONS_PASSWORD', '')
    except Exception:
        _pw_correct = ''
    if not _pw_correct:
        return False
    with st.sidebar.expander('🔒 我的股票（要輸入密碼）', expanded=False):
        _pw_in = st.text_input('密碼', type='password', key='_pos_pw_input',
                               label_visibility='collapsed', placeholder='輸入密碼')
        if st.button('解鎖', key='_pos_pw_btn', use_container_width=True):
            if _pw_in == _pw_correct:
                st.session_state['_pos_unlocked'] = True
                st.rerun()
            else:
                st.error('密碼錯誤')
    return False

def _check_consolidation_pattern(prices):
    """
    量縮整理型態掃描（三條件同時成立才回傳 True）：
    1. 今日收盤 > MA20（月線之上）
    2. 近3日成交量均低於20日均量（量縮）
    3. 近3日低點不破底（低點不遞減）
    """
    if len(prices) < 22:
        return False
    recent = prices[-22:]
    ma20 = sum(r['close'] for r in recent[-20:]) / 20
    if recent[-1]['close'] <= ma20:
        return False
    vol_ma20 = sum(r['volume'] for r in recent[-20:]) / 20
    last3 = recent[-3:]
    if not all(r['volume'] < vol_ma20 for r in last3):
        return False
    lows = [r['low'] for r in last3]
    if lows[1] < lows[0] or lows[2] < lows[1]:
        return False
    return True


def _check_volume_breakout(prices):
    """
    量縮後放量突破掃描（四條件同時成立才回傳 True）：
    1. 今日收盤 > MA20（月線之上）
    2. 今日成交量 > 20日均量 × 1.5（量明顯放大）
    3. 前2日成交量均低於20日均量（之前有量縮）
    4. 今日收盤 >= 昨日收盤（價格不破底）
    """
    if len(prices) < 22:
        return False
    recent = prices[-22:]
    ma20 = sum(r['close'] for r in recent[-20:]) / 20
    if recent[-1]['close'] <= ma20:
        return False
    vol_ma20 = sum(r['volume'] for r in recent[-20:]) / 20
    if recent[-1]['volume'] <= vol_ma20 * 1.5:
        return False
    if not all(r['volume'] < vol_ma20 for r in recent[-4:-1]):
        return False
    if recent[-1]['close'] < recent[-2]['close']:
        return False
    return True

def _check_short_squeeze(prices, chips_list):
    """
    個股軋空偵測（三階段）：
    - 'squeezing' : 券資比 ≥20% + 5日漲幅 ≥5% + 融券5日萎縮 ≥5%（軋空進行中）
    - 'at_risk'   : 券資比 ≥20% + 5日漲幅 ≥3%，或券資比 ≥30%（軋空風險）
    - None        : 正常
    """
    if not prices or len(prices) < 6:
        return None
    if not chips_list or len(chips_list) < 2:
        return None
    latest      = chips_list[-1]
    short_bal   = latest.get('short_balance', 0) or 0
    margin_bal  = latest.get('margin_balance', 0) or 0
    if margin_bal <= 0 or short_bal <= 0:
        return None
    xr_ratio = short_bal / margin_bal * 100
    if xr_ratio < 15:
        return None
    # 5日收盤漲幅
    p5_ago       = prices[-min(6, len(prices))]['close']
    p_now        = prices[-1]['close']
    price_5d_chg = (p_now - p5_ago) / p5_ago * 100 if p5_ago > 0 else 0
    # 融券餘額5日趨勢
    short_5d_ago = chips_list[-min(5, len(chips_list))].get('short_balance', short_bal) or short_bal
    short_trend  = (short_bal - short_5d_ago) / short_5d_ago * 100 if short_5d_ago > 0 else 0
    if xr_ratio >= 20 and price_5d_chg >= 5 and short_trend <= -5:
        return 'squeezing'   # 軋空進行中
    if xr_ratio >= 20 and price_5d_chg >= 3:
        return 'at_risk'     # 軋空風險
    if xr_ratio >= 30:
        return 'at_risk'     # 超高空單，不需要漲也要留意
    return None


def _eps_broken(fund):
    """
    有本益比、每股獲利卻是 0：資料抓錯了（本益比就是用每股獲利算出來的，不可能一個有一個沒有）。
    2026-12-23 00:19 那次更新就是這樣，分數少算 1～7 分。抓取程式已修好（陷阱59），
    這個檢查留著當保險。
    """
    return bool(fund) and (fund.get('pe') or 0) > 0 and not fund.get('eps_ttm')


EPS_FIX_HINT = '按一次「🔄 手動更新資料」就會恢復。'


def _eps_of(fund, close):
    """每股獲利；資料缺的時候用「收盤價 ÷ 本益比」補（兩者本來就是同一個算法）。只用在顯示，不影響分數。"""
    e = (fund or {}).get('eps_ttm')
    if not e and close and ((fund or {}).get('pe') or 0) > 0:
        return round(close / fund['pe'], 2)
    return e


def _usual_move(prices):
    """最近 20 個交易日，平均每天漲或跌多少 %。資料不夠回傳 None。"""
    cl = [p['close'] for p in prices or [] if p.get('close')][-21:]
    if len(cl) < 11:
        return None
    return sum(abs(b / a - 1) for a, b in zip(cl, cl[1:])) / (len(cl) - 1) * 100


# ── 季度財報的「應有最新季度」 ──────────────────────────────
# 用途：判斷 stock_quarterly_financials 是否過期（陷阱54 的第二半）。
# ⚠️ 為什麼需要這個：懶加載原本的條件是「完全沒資料才抓」，
#    所以每檔股票會永久凍結在「第一次被點進去的那一天」的最新季度
#    ——6 月抓的停在 2026Q1、8 月中之後抓的才有 2026Q2，而畫面上分不出來。
#    實測 103 檔自選股：51 檔停 Q1、50 檔有 Q2（含 7769 鴻勁停在 Q1，
#    而它是市場追蹤頁的監控股）。
#
# 法定申報期限（台灣）：
#   Q1（1~3月）→ 5/15　　Q2 半年報（4~6月）→ 8/14
#   Q3（7~9月）→ 11/14　 Q4／年報 → 隔年 3/31
# ★ 這裡用「法定期限」當應有季度，而資料源（FinMind／yfinance）還會再慢
#   1~2 個月 ⇒ 期限剛過的那段時間會抓不到。因此呼叫端**必須**搭配
#   `QF_RETRY_DAYS` 的重試間隔，否則期限到了但來源還沒有的那幾週，
#   每次點進個股頁都會白抓一次（陷阱44 那個「假的補齊迴圈」的反面教訓：
#   這次不是假裝補得到，而是要避免真的一直去敲）。
QF_RETRY_DAYS = 7      # 已有資料但過期時，最短重試間隔（天）


def _expected_last_period(today=None):
    """依法定申報期限回傳「現在應該已經公布的最新季度」，例如 '2026Q2'。"""
    from datetime import date as _d
    t = today or _d.today()
    y, md = t.year, (t.month, t.day)
    if md >= (11, 14):
        return f'{y}Q3'
    if md >= (8, 14):
        return f'{y}Q2'
    if md >= (5, 15):
        return f'{y}Q1'
    if md >= (3, 31):
        return f'{y - 1}Q4'
    return f'{y - 1}Q3'


def _qf_is_stale(code, today=None):
    """季度財報是否過期且值得重抓。回傳 (stale: bool, have, want)。

    stale 需同時成立：① DB 最新季度 < 應有季度　② 上次抓取已超過
    QF_RETRY_DAYS 天。第二個條件是必要的——見上方 `_expected_last_period`
    的註解（期限已過但來源還沒同步的那幾週）。
    """
    try:
        from database import get_quarterly_financials_last_period as _lp, get_conn as _gc
        have = _lp(code)
        want = _expected_last_period(today)
        if not have or have >= want:
            return False, have, want
        cn = _gc()
        r = cn.execute('SELECT MAX(updated_at) FROM stock_quarterly_financials '
                       'WHERE code=?', (code,)).fetchone()
        cn.close()
        if r and r[0]:
            from datetime import date as _d, datetime as _dt
            last = _dt.strptime(str(r[0])[:10], '%Y-%m-%d').date()
            if ((today or _d.today()) - last).days < QF_RETRY_DAYS:
                return False, have, want
        return True, have, want
    except Exception:
        return False, None, None


def _data_integrity_report(days=30):
    """
    資料完整性檢查（2026-09-08 新增，僅本機）。回傳 {'missing': [...], 'dupes': [...]}。

    ═══ 為什麼需要這個 ═══
    三天內連續發現三個**靜默失敗**（陷阱40/41/42）：程式不報錯、畫面看起來正常，
    但資料其實缺了或錯了，全靠使用者偶然察覺。沒辦法保證每支 fetcher 永遠不出事
    （API 改版、參數失效、逾時都可能），**但可以保證出事時會被看見**。

    兩種偵測互補，缺一不可：

    1. **缺漏日**：拿 TAIEX 的實際交易日當基準，比對各表少了哪幾天。
       （TAIEX 由 yfinance 抓整段，是全專案缺口最少的資料，適合當基準）
       → 抓得到陷阱39/41 那類「補齊機制失效」的問題。

    2. **重複日**（陷阱42 的教訓）：檢查相鄰交易日「開高低收四欄全等」的檔數。
       正常市場單日平盤股只有個位數；一旦整批相同（≥80%）就是寫入錯誤。
       → 抓得到「缺資料檢查完全抓不到」的**資料汙染**——那比缺資料更危險，
         因為錯資料看起來完全正常，會直接汙染評分、均線、波動度、回測。

    效能：只掃最近 days 個交易日，SQL 都走 index，單次約 0.1 秒。
    快取 key 帶 TAIEX 最新日期，資料更新後自動重算（同陷阱40 的通則）。
    """
    if not IS_LOCAL:
        return {'missing': [], 'dupes': []}
    try:
        from database import get_conn as _gc
        conn = _gc()
        tdays = [r[0] for r in conn.execute(
            "SELECT date FROM prices WHERE code='TAIEX' ORDER BY date DESC LIMIT ?",
            (days,)).fetchall()][::-1]
        if len(tdays) < 5:
            conn.close()
            return {'missing': [], 'dupes': []}

        _ck = f'_integrity_{tdays[0]}_{tdays[-1]}_{days}'
        if _ck in st.session_state:
            conn.close()
            return st.session_state[_ck]

        tset = set(tdays)
        checks = [
            ('個股收盤價',   "SELECT DISTINCT date FROM prices WHERE code!='TAIEX' AND date>=?"),
            ('個股法人買賣',   'SELECT DISTINCT date FROM chips WHERE date>=?'),
            ('法人排行',   'SELECT DISTINCT date FROM t86_ranking WHERE date>=?'),
            ('大盤融資融券',   'SELECT DISTINCT date FROM market_margin WHERE date>=?'),
            ('台指期法人', 'SELECT DISTINCT date FROM futures_institutional WHERE date>=?'),
            ('選擇權',  'SELECT DISTINCT date FROM options_pc_ratio WHERE date>=?'),
            ('大盤本益比', 'SELECT DISTINCT date FROM market_pe WHERE date>=?'),
        ]
        missing = []
        for label, sql in checks:
            try:
                have = {r[0] for r in conn.execute(sql, (tdays[0],)).fetchall()}
                miss = [d for d in tdays if d not in have]
                if miss:
                    missing.append((label, miss))
            except Exception:
                continue

        # 大盤自己少了哪幾天（陷阱60）：上面全部拿大盤當日曆，大盤缺的那天會跟著隱形。
        # ⇒ 反過來用個股對：有 500 檔以上收盤價、大盤卻沒有的日子
        try:
            _hole = [r[0] for r in conn.execute(
                "SELECT date FROM chips WHERE date>=? GROUP BY date HAVING COUNT(*)>=500", (tdays[0],))
                if r[0] not in tset and r[0] < tdays[-1]]
            if _hole:
                missing.append(('大盤指數', sorted(_hole)))
        except Exception:
            pass

        # 上櫃收盤「部分缺漏」（2026-11-17，陷阱57 同批發現）：上市那半會由 MI_INDEX
        # 補回，那天就「有資料」了，上面的檢查看不到上櫃整天消失。
        # ⇒ 另外比對上櫃檔數，低於中位數一半就算缺。
        try:
            _tp = dict(conn.execute(
                "SELECT p.date, COUNT(*) FROM prices p JOIN stocks s ON s.code=p.code "
                "WHERE s.market='TPEx' AND p.date>=? GROUP BY p.date", (tdays[0],)).fetchall())
            _vals = sorted(_tp.get(d, 0) for d in tdays)
            _med = _vals[len(_vals) // 2]
            _tp_miss = [d for d in tdays if _med >= 100 and _tp.get(d, 0) < _med * 0.5]
            if _tp_miss:
                missing.append(('上櫃收盤價', _tp_miss))
        except Exception:
            pass

        # 重複日偵測（陷阱42）：分市場檢查相鄰交易日四欄全等的比例
        dupes = []
        for i in range(1, len(tdays)):
            a, b = tdays[i - 1], tdays[i]
            try:
                rows = conn.execute('''
                    SELECT COALESCE(s.market,'?'),
                           SUM(CASE WHEN p1.open=p2.open AND p1.close=p2.close
                                     AND p1.high=p2.high AND p1.low=p2.low THEN 1 ELSE 0 END),
                           COUNT(*)
                    FROM prices p1 JOIN prices p2 ON p1.code=p2.code
                    LEFT JOIN stocks s ON p1.code=s.code
                    WHERE p1.date=? AND p2.date=? AND p1.code!='TAIEX'
                    GROUP BY 1''', (a, b)).fetchall()
            except Exception:
                continue
            for mkt, same, tot in rows:
                if tot and tot >= 100 and (same or 0) / tot >= 0.8:
                    dupes.append((b, mkt, same, tot))

        conn.close()
        res = {'missing': missing, 'dupes': dupes}
        st.session_state[_ck] = res
        return res
    except Exception:
        return {'missing': [], 'dupes': []}


# 按「更新」補不回來的資料：只能從現在起每天累積。不影響分數。
_CANNOT_REFILL = {'大盤本益比'}


def _render_integrity_warning():
    """資料有缺或有錯時，在左邊顯示一格說明；沒問題就什麼都不顯示。"""
    if not IS_LOCAL:
        return
    rep = _data_integrity_report()
    fix = [(l, m) for l, m in rep['missing'] if l not in _CANNOT_REFILL and l != '上櫃收盤價']
    otc = [m for l, m in rep['missing'] if l == '上櫃收盤價']
    if not fix and not otc and not rep['dupes']:
        return
    days = lambda m: '、'.join(d[5:].replace('-', '/') for d in m[-6:]) + ('…' if len(m) > 6 else '')
    with st.expander('⚠️ 有資料不完整，點開看', expanded=False):
        if rep['dupes']:
            st.markdown('**這幾天的股價和前一天一模一樣，是抓錯了：**')
            for d, mkt, same, tot in rep['dupes']:
                st.caption(f'{d}：{"上櫃" if mkt == "TPEx" else "上市"} {same} 檔')
            st.caption('修正方法：在終端機輸入 `python3 repair_tpex_dupes.py`')
        if fix:
            st.markdown('**按一次「🔄 手動更新資料」就會補回來：**')
            for label, m in fix:
                st.caption(f'{label}：少了 {days(m)}')
        if otc:
            st.markdown('**上櫃股票的收盤價，按更新補不回來：**')
            st.caption(f'少了 {days(otc[0])}。修正方法：在終端機輸入 '
                       f'`python3 repair_tpex_missing.py --apply --all`')


def show_chart(fig, key=None, date_xaxis=True):
    fig.update_layout(dragmode=False)
    if date_xaxis:
        fig.update_xaxes(tickformat='%Y-%m-%d', hoverformat='%Y-%m-%d')
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)

# ── 初始化 ──────────────────────────────
init_db()

def _read_stock_json(code):
    """雲端專用：直接從 JSON 讀個股資料，不依賴 DB 匯入。回傳 (prices, fundamentals, chips, ownership)"""
    try:
        import json as _js
        with open(os.path.join('data', 'json', f'{code}.json'), encoding='utf-8') as _f:
            d = _js.load(_f)
        chips_raw = d.get('chips', [])
        return d.get('prices', []), d.get('fundamentals', []), chips_raw, d.get('ownership')
    except Exception:
        return [], [], [], None

def _monthly_revenue_for(code, limit=24):
    """
    月營收（純資訊顯示用）。本機讀 DB、雲端讀個股 JSON。

    ⚠️ **刻意不改 `_read_stock_json()` 的回傳 arity**（它現在回 4-tuple，
      多處呼叫；改成 5-tuple 等於要同步改每一個 call site，而漏掉一處就是
      ValueError）。所以這裡另開一個函式讀同一個 JSON 檔。

    ⚠️ 本機路徑的 avail_date 過濾在 `get_monthly_revenue()` 內；
      雲端讀到的 JSON 是匯出時就已過濾過的，兩邊都不會出現未公布的月份。
    """
    if IS_LOCAL:
        try:
            from database import get_monthly_revenue as _gmr
            return _gmr(code, limit=limit)
        except Exception:
            return []
    try:
        import json as _jr
        with open(os.path.join('data', 'json', f'{code}.json'), encoding='utf-8') as _f:
            return (_jr.load(_f).get('monthly_revenue') or [])[:limit]
    except Exception:
        return []


def _company_profile_for(code):
    """主力產品（2026-11-24 新增，純資訊）。本機讀 DB、雲端讀個股 JSON 的 'profile'。"""
    if IS_LOCAL:
        try:
            from database import get_company_profile as _gcp
            return _gcp(code)
        except Exception:
            return None
    try:
        import json as _jp
        with open(os.path.join('data', 'json', f'{code}.json'), encoding='utf-8') as _f:
            return _jp.load(_f).get('profile')
    except Exception:
        return None


# 公開資訊觀測站「主要經營業務」多久重抓一次。這段文字通常一年才改一次。
PROFILE_REFRESH_DAYS = 90


# 雲端模式初始化：用 exported_at 當版本號，每次新部署（sync 後）才重新匯入
def _get_meta_version():
    try:
        import json as _jv
        with open(os.path.join('data/json', 'meta.json'), encoding='utf-8') as _f:
            return _jv.load(_f).get('exported_at', 'unknown')
    except Exception:
        return 'unknown'

@st.cache_resource
def _init_cloud_cache(version: str):
    try:
        from github_sync import init_cloud_data
        init_cloud_data()
        print(f'雲端資料匯入完成（版本：{version}）')
    except Exception as _ce:
        print(f'雲端資料匯入失敗：{_ce}')
    return version

if not IS_LOCAL:
    _init_cloud_cache(_get_meta_version())

# 本機才啟動自動排程
if IS_LOCAL:
    start_scheduler()


# ── JS：清除sidebar localStorage + 移除收起按鈕 ──
st.html("""
<script>
(function() {
    var p = window.parent;

    // 1. 移除側邊欄收起按鈕
    function removeCollapseBtn() {
        try {
            var btn = p.document.querySelector('[data-testid="stSidebarCollapseButton"]');
            if (btn) btn.remove();
        } catch(e) {}
    }

    // 2. 清除 localStorage sidebar 狀態（只做一次，避免無限 reload）
    try {
        var flag = p.sessionStorage.getItem('_sb_reset');
        if (!flag) {
            var removed = false;
            Object.keys(p.localStorage).forEach(function(k) {
                if (k.toLowerCase().includes('sidebar')) {
                    p.localStorage.removeItem(k);
                    removed = true;
                }
            });
            if (removed) {
                p.sessionStorage.setItem('_sb_reset', '1');
                p.location.reload();
                return;
            }
        }
    } catch(e) {}

    // 3. 持續監聽 DOM，每次 React re-render 後重新移除按鈕
    removeCollapseBtn();
    var n = 0;
    var t = setInterval(function() {
        removeCollapseBtn();
        if (++n > 30) clearInterval(t);
    }, 500);
    try {
        new MutationObserver(removeCollapseBtn).observe(
            p.document.body, {childList: true, subtree: true}
        );
    } catch(e) {}
})();
</script>
""", unsafe_allow_javascript=True)

# ── 側邊欄 ──────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown(f'### 📈 台股分析工具 {VERSION}')

        # 模式標示
        if IS_LOCAL:
            st.markdown('<div style="background:#1c2030;border-radius:6px;padding:4px 10px;'
                        'font-size:12px;color:#22c55e;border:1px solid #22c55e33">'
                        '🖥️ 電腦版　程式開著時，每天 16:30 會自動更新</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div style="background:#1c2030;border-radius:6px;padding:4px 10px;'
                        'font-size:12px;color:#f59e0b;border:1px solid #f59e0b33">'
                        '☁️ 雲端版　只能看，不能改</div>', unsafe_allow_html=True)

        st.markdown('---')

        if IS_LOCAL:
            # 資料狀態
            status = get_data_status()
            color_map = {'ok':'green','pending':'orange','error':'red','holiday':'blue'}
            st.markdown(
                f'<div class="status-bar" style="background:rgba(0,0,0,0.3);'
                f'border-left:4px solid {color_map.get(status["status"],"gray")}">'
                f'{status["label"]}</div>',
                unsafe_allow_html=True
            )
            if status.get('last_time'):
                st.caption(f'上次更新：{status["last_time"]}')

            # 手動更新（只抓資料，不推 GitHub）
            if st.button('🔄 手動更新資料', use_container_width=True):
                with st.status('更新資料中...', expanded=True) as _status2:
                    try:
                        from fetcher import fetch_all
                        fetch_all()
                        # 重新讀取狀態，確認是否真的拿到今日資料
                        _new_status = get_data_status()
                        if _new_status['status'] == 'ok':
                            _status2.update(label='✅ 今天的資料更新完成', state='complete')
                        elif _new_status['status'] == 'pending':
                            _status2.update(label=f'證交所還沒公布今天的資料，目前最新是 {_new_status["data_date"]}', state='error')
                        else:
                            _status2.update(label='✅ 資料更新完成', state='complete')
                    except Exception as _e:
                        _status2.update(label=f'⚠️ 有一部分沒抓到：{_e}', state='error')
                # 清除評分快取，讓排序使用最新資料
                st.session_state.pop('_wl_scores', None)
                st.rerun()

            # 更新並同步一鍵按鈕（本機限定）
            if st.button('🚀 更新並同步到雲端', use_container_width=True):
                with st.status('更新並同步中...', expanded=True) as _status:
                    # Step 1: 抓資料
                    st.write('第 1 步：抓最新的收盤資料…')
                    _fetch_ok = True
                    try:
                        from fetcher import fetch_all
                        fetch_all()
                        _chk = get_data_status()
                        if _chk['status'] == 'pending':
                            st.write(f'證交所還沒公布今天的資料，目前最新是 {_chk["data_date"]}')
                        else:
                            st.write('✅ 抓好了')
                    except Exception as _e:
                        st.write(f'⚠️ 有一部分沒抓到：{_e}')
                        _fetch_ok = False
                    # Step 2: 同步 GitHub
                    st.write('第 2 步：上傳到雲端…')
                    _sync_ok = False
                    try:
                        from github_sync import sync_via_git
                        ok, msg = sync_via_git()
                        if ok:
                            st.write(f'✅ {msg}')
                            st.write('雲端版大約 1 分鐘後會變成最新的')
                            _sync_ok = True
                        else:
                            st.error(f'❌ 上傳失敗：{msg}')
                            st.warning('雲端還是舊資料。請把上面這段訊息截圖，再回來問。')
                            _sync_ok = False
                    except Exception as _e:
                        st.error(f'❌ 上傳失敗：{_e}')
                        _sync_ok = False
                    _status.update(
                        label='✅ 完成！' if (_fetch_ok and _sync_ok) else '❌ 上傳失敗，雲端還是舊資料' if not _sync_ok else '⚠️ 已上傳，但有一部分資料沒抓到',
                        state='complete' if (_fetch_ok and _sync_ok) else 'error'
                    )
                st.session_state.pop('_wl_scores', None)  # 清評分快取，確保左側用最新資料
                st.rerun()

            st.markdown('---')

        else:
            # 雲端版診斷顯示
            try:
                import json as _jmeta
                from config import JSON_DIR as _jdir
                _meta = _jmeta.load(open(os.path.join(_jdir, 'meta.json'), encoding='utf-8'))
                st.caption(f'資料上傳時間：{_meta.get("exported_at", "—")}')
            except Exception as _me:
                st.caption(f'讀不到上傳時間：{_me}')
            try:
                _db_date = get_latest_price_date('TAIEX')
                if _db_date:
                    st.caption(f'股價到：{_db_date}')
            except Exception:
                pass
            try:
                from database import get_conn as _gc
                _conn = _gc()
                _agg_date = _conn.execute(
                    'SELECT date FROM chips_market_agg ORDER BY date DESC LIMIT 1'
                ).fetchone()
                _conn.close()
                st.caption(f'法人買賣到：{_agg_date[0] if _agg_date else "無資料"}')
            except Exception as _ae:
                st.caption(f'讀不到法人買賣：{_ae}')
            st.markdown('---')

        # 今天總整理
        if st.button('🏠 今天總整理', use_container_width=True):
            st.session_state['page'] = 'today'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 大盤分析
        if st.button('📊 大盤分析', use_container_width=True):
            st.session_state['page'] = 'market'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 投資策略
        if st.button('📋 投資策略', use_container_width=True):
            st.session_state['page'] = 'strategy'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 法人排行
        if st.button('🏆 法人買超排行榜', use_container_width=True):
            st.session_state['page'] = 'ranking'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 市場追蹤
        if st.button('🌐 市場追蹤', use_container_width=True):
            st.session_state['page'] = 'market_tracker'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 主題輪動
        if st.button('🔄 主題輪動', use_container_width=True):
            st.session_state['page'] = 'theme_rotation'
            st.session_state.pop('current_code', None)
            st.rerun()

        # 類股資金流向（2026-10-04 新增）
        # 本機直接算 DB；雲端讀 sector_flow.json（由本機同步時匯出）
        if st.button('💧 類股資金流向', use_container_width=True):
            st.session_state['page'] = 'sector_flow'
            st.session_state.pop('current_code', None)
            st.rerun()

        st.markdown('---')

        # 雲端版：只在進入「大盤分析」或「自選股清單（stock 以外）」頁時清除評分快取
        # 不在每次 sidebar render 都清（避免投資策略頁點擊後重算無限迴圈）
        _cur_page = st.session_state.get('page', 'stock')
        if not IS_LOCAL and _cur_page in ('market', 'ranking', 'strategy'):
            st.session_state.pop('_wl_scores', None)

        # 資料完整性檢查（2026-09-08）：把靜默失敗變成看得見的失敗。
        # 放在側邊欄更新按鈕下方——每一頁都看得到，且緊鄰「更新」這個動作。
        # 沒問題時完全不顯示，不佔版面。
        _render_integrity_warning()

        # 本機版：若 DB 有新資料（排程器在背景更新），清除舊快取
        if IS_LOCAL:
            _last_upd = get_last_update()
            _last_upd_at = _last_upd.get('updated_at', '') if _last_upd else ''
            if _last_upd_at and _last_upd_at != st.session_state.get('_wl_scores_upd_at', ''):
                st.session_state.pop('_wl_scores', None)
                st.session_state['_wl_scores_upd_at'] = _last_upd_at

        # 先讀取自選股和標籤（搜尋區塊也會用到）
        watchlist = get_watchlist()
        TAG_LIST  = get_tags()
        _TAG_ICONS = ['🟢','🔵','🟡','🟠','🔴','🟣','⚪','🟤']
        TAG_COLOR  = {t: _TAG_ICONS[i % len(_TAG_ICONS)] for i, t in enumerate(TAG_LIST)}

        # 股票搜尋 + 加入自選股（合併）
        st.markdown('#### 🔍 搜尋股票')
        if not IS_LOCAL:
            st.caption('雲端版只查得到自選股。')
        keyword = st.text_input('輸入代碼或名稱', placeholder='例如：2330 或 台積電', key='stock_search_kw')
        if keyword:
            results = search_stock(keyword)
            if results:
                existing_codes = {w['code'] for w in watchlist}
                options = {f"{r['code']} {r['name']}": r for r in results}
                selected_label = st.selectbox('搜尋結果', list(options.keys()), label_visibility='collapsed')
                selected_stock = options[selected_label]
                already = selected_stock['code'] in existing_codes
                # 查看 / 加入自選股
                b1, b2 = st.columns(2)
                with b1:
                    if st.button('📊 查看', use_container_width=True):
                        st.session_state['current_code'] = selected_stock['code']
                        st.session_state['page'] = 'stock'
                        st.session_state['stock_search_kw'] = ''
                        st.rerun()
                with b2:
                    if IS_LOCAL:
                        if already:
                            st.button('✅ 已加入', use_container_width=True, disabled=True)
                        else:
                            if st.button('⭐ 自選股', use_container_width=True):
                                st.session_state['_add_wl_stock'] = selected_stock
                                st.rerun()
                # 選標籤後確認加入
                if IS_LOCAL and not already and st.session_state.get('_add_wl_stock', {}).get('code') == selected_stock['code']:
                    add_tags_sel = st.multiselect('選擇標籤（可多選）', TAG_LIST or ['其他'], key='search_add_tag')
                    if st.button('確認加入自選股', use_container_width=True):
                        s = st.session_state.pop('_add_wl_stock')
                        add_watchlist(s['code'], s['name'], add_tags_sel)
                        st.success(f'已加入 {s["code"]} {s["name"]}')
                        st.session_state['stock_search_kw'] = ''
                        st.rerun()
            else:
                st.warning('找不到這檔股票，請確認有沒有打錯。')

        st.markdown('---')

        # ── 持倉觀察（本機唯讀寫；雲端唯讀，需密碼解鎖）──────────
        if IS_LOCAL or _positions_unlocked():
            _sb_hold = get_positions('holding')
            if _sb_hold:
                st.markdown(f'#### 📌 我的股票　<span style="font-size:12px;color:#64748b">'
                            f'({len({p["code"] for p in _sb_hold})} 檔)</span>', unsafe_allow_html=True)
                for _sp in _sb_hold:
                    _sc_cur = _latest_close(_sp['code'])
                    _sf, _sfc, _sft = _position_status(_sp, _sc_cur)
                    if st.button(f'{_sf} {_sp["code"]} {_sp["name"]}　第 {_trading_days_since(_sp["entry_date"])} 天',
                                 key=f'sb_pos_{_sp["id"]}', use_container_width=True):
                        st.session_state['current_code'] = _sp['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                    _money = ''
                    if _sc_cur:
                        _, _sn, _, _snm, _ = _position_pnl(_sp['entry_price'], _sc_cur, _sp['shares'])
                        _money = (f'<span style="color:{"#ef4444" if _snm >= 0 else "#22c55e"};font-weight:700">'
                                  f'{"賺" if _snm >= 0 else "賠"} {abs(_snm):,} 元（{_sn:+.1f}%）</span><br>'
                                  f'<span style="color:#94a3b8">現在 {_price_txt(_sc_cur)}　'
                                  f'停損價 {_price_txt(_sp.get("stop_price") or 0)}</span><br>')
                    st.markdown(f'<div style="font-size:12px;margin:-8px 0 10px 6px;line-height:1.6">{_money}'
                                f'<span style="color:{_sfc}">{_sft}</span></div>', unsafe_allow_html=True)
                if IS_LOCAL:
                    st.caption('續抱、賣出、修改，請到「📋 投資策略」頁。')
                else:
                    st.caption('雲端只能看。要登錄或修改，請用電腦版。')
                st.markdown('---')

        # 自選股清單
        st.markdown('#### ⭐ 自選股清單')

        if watchlist:
            # 標籤篩選
            filter_opts = ['全部', '🔥 今天爆量', '🌀 融券多', '🎯 量變少'] + TAG_LIST
            # 舊 session_state 可能存著已改名的選項（如 '🎯 型態'），清掉避免 DOM 錯誤
            if st.session_state.get('watchlist_tag_filter') not in filter_opts:
                st.session_state.pop('watchlist_tag_filter', None)
            sel_filter  = st.radio(
                '篩選', filter_opts, horizontal=True,
                key='watchlist_tag_filter', label_visibility='collapsed'
            )
            if sel_filter == '全部':
                filtered = watchlist
            elif sel_filter == '🔥 今天爆量':
                _breakout_codes = {
                    w['code'] for w in watchlist
                    if _check_volume_breakout(get_prices(w['code'], days=25))
                }
                filtered = [w for w in watchlist if w['code'] in _breakout_codes]
            elif sel_filter == '🌀 融券多':
                if IS_LOCAL:
                    from database import get_chips as _gc_sq
                    _squeeze_codes = {
                        w['code'] for w in watchlist
                        if _check_short_squeeze(
                            get_prices(w['code'], days=25),
                            _gc_sq(w['code'], days=10)
                        )
                    }
                else:
                    _squeeze_codes = set()
                filtered = [w for w in watchlist if w['code'] in _squeeze_codes]
            elif sel_filter == '🎯 量變少':
                _pattern_codes = {
                    w['code'] for w in watchlist
                    if _check_consolidation_pattern(get_prices(w['code'], days=25))
                }
                filtered = [w for w in watchlist if w['code'] in _pattern_codes]
            else:
                filtered = [w for w in watchlist if sel_filter in w.get('tags', [])]

            if sel_filter in ('🔥 今天爆量', '🌀 融券多', '🎯 量變少'):
                st.caption({
                    '🔥 今天爆量': '今天的成交量是平常的 1.5 倍以上，前三天都比平常少，收盤在月線上面，而且沒有跌。',
                    '🌀 融券多': '借股票來賣的張數很多：是融資的 30% 以上；或 20% 以上，而且五天漲了 3% 以上。',
                    '🎯 量變少': '近三天的成交量都比平常少，收盤在月線上面，每天的最低價沒有比前一天低。',
                }[sel_filter] + '這些只是描述，不是買賣條件。')
            else:
                st.caption('名字前面的符號：🔥 今天爆量　🌀 融券多　🎯 量變少')

            # 排序方式
            sort_mode = st.radio(
                '排序', ['加入順序', '分數高→低', '分數低→高'],
                horizontal=True, key='watchlist_sort', label_visibility='collapsed'
            )

            if sort_mode in ('分數高→低', '分數低→高'):
                _score_cache = st.session_state.get('_wl_scores', {})
                _need_calc   = [w for w in filtered if w['code'] not in _score_cache]
                if _need_calc:
                    with st.spinner(f'計算分數中（{len(_need_calc)} 檔）...'):
                        for w in _need_calc:
                            try:
                                if IS_LOCAL:
                                    _p   = get_prices(w['code'], days=400)
                                    _f   = get_fundamentals(w['code'])
                                    _c   = get_chips(w['code'], days=65)
                                    _own = get_ownership(w['code'])
                                else:
                                    _p, _f, _c_raw, _own = _read_stock_json(w['code'])
                                    _c = _c_raw[-65:] if len(_c_raw) > 65 else _c_raw
                                _fpct = round(_own['foreign_pct'], 1) if _own else 52
                                _ownership = {
                                    'foreign':  _fpct,
                                    'trust':    5,
                                    'dealer':   2,
                                    'director': 12,
                                    'retail':   max(0, 100 - _fpct - 5 - 2 - 12),
                                }
                                _r  = full_score(_p, _f, _c, _ownership)
                                _score_cache[w['code']] = _r['total_score'] if _r else 0
                            except:
                                _score_cache[w['code']] = 0
                    st.session_state['_wl_scores'] = _score_cache
                    # 記錄快取建立時的 DB 更新時間，供下次進頁面時比對
                    if IS_LOCAL:
                        _lu = get_last_update()
                        st.session_state['_wl_scores_upd_at'] = _lu.get('updated_at', '') if _lu else ''

                filtered = sorted(
                    filtered,
                    key=lambda w: _score_cache.get(w['code'], 0),
                    reverse=(sort_mode == '分數高→低')
                )


            for w in filtered:
                w_tags    = w.get('tags', [])
                tag_icons = ''.join(TAG_COLOR.get(t, '⚪') for t in w_tags) or '⚪'
                _score_str = ''
                if sort_mode in ('分數高→低', '分數低→高'):
                    _s = st.session_state.get('_wl_scores', {}).get(w['code'])
                    if _s is not None:
                        _score_str = f' {_s}分'

                # 取最新收盤資料（25天，同時用於價格顯示和型態掃描）
                _latest_prices = get_prices(w['code'], days=25)
                _sq_chips = get_chips(w['code'], days=10) if IS_LOCAL else []
                _sq_result = _check_short_squeeze(_latest_prices, _sq_chips)
                if _sq_result == 'squeezing':
                    _pattern_flag = '🌀 '
                elif _check_volume_breakout(_latest_prices):
                    _pattern_flag = '🔥 '
                elif _sq_result == 'at_risk':
                    _pattern_flag = '🌀 '
                elif _check_consolidation_pattern(_latest_prices):
                    _pattern_flag = '🎯 '
                else:
                    _pattern_flag = ''
                _price_caption = ''
                if _latest_prices:
                    _lp = _latest_prices[-1]
                    _ldate = _lp['date'][5:]      # "2026-06-24" → "06-24"
                    _lclose = _lp['close']
                    _lchg   = _lp['change']
                    _lpct   = _lp['change_pct']
                    _color  = '#ef4444' if _lchg >= 0 else '#22c55e'
                    _arrow  = '▲' if _lchg >= 0 else '▼'
                    _price_caption = (
                        f'<div style="font-size:11px;color:#888;margin:-6px 0 4px 4px;">'
                        f'{_ldate} &nbsp;'
                        f'<span style="color:#e2e8f0;font-weight:600">{_price_txt(_lclose)}</span> &nbsp;'
                        f'<span style="color:{_color}">{_arrow} {abs(_lchg):,.2f}（{_lpct:+.2f}%）</span>'
                        f'</div>'
                    )

                if IS_LOCAL:
                    col1, col2 = st.columns([5, 1])
                    with col1:
                        if st.button(
                            f"{_pattern_flag}{tag_icons} {w['code']} {w['name']}{_score_str}",
                            key=f"watch_{w['code']}", use_container_width=True
                        ):
                            st.session_state['current_code'] = w['code']
                            st.session_state['page'] = 'stock'
                            st.rerun()
                        if _price_caption:
                            st.markdown(_price_caption, unsafe_allow_html=True)
                    with col2:
                        if st.button('⋯', key=f"edit_{w['code']}", help='修改/刪除'):
                            st.session_state[f'_wl_edit_{w["code"]}'] = not st.session_state.get(f'_wl_edit_{w["code"]}', False)
                            st.rerun()
                    # 展開編輯列
                    if st.session_state.get(f'_wl_edit_{w["code"]}'):
                        new_tags_sel = st.multiselect(
                            '標籤（可多選）', TAG_LIST,
                            default=[t for t in w_tags if t in TAG_LIST],
                            key=f'tagsel_{w["code"]}'
                        )
                        bc1, bc2 = st.columns(2)
                        with bc1:
                            if st.button('✔ 儲存', key=f'save_tag_{w["code"]}', use_container_width=True):
                                update_watchlist_tags(w['code'], new_tags_sel)
                                st.session_state.pop(f'_wl_edit_{w["code"]}', None)
                                st.rerun()
                        with bc2:
                            if st.button('🗑 刪除', key=f'del_{w["code"]}', use_container_width=True):
                                remove_watchlist(w['code'])
                                st.session_state.pop(f'_wl_edit_{w["code"]}', None)
                                st.rerun()
                else:
                    tag_icons = ''.join(TAG_COLOR.get(t, '⚪') for t in w_tags) or '⚪'
                    if st.button(
                        f"{_pattern_flag}{tag_icons} {w['code']} {w['name']}{_score_str}",
                        key=f"watch_{w['code']}", use_container_width=True
                    ):
                        st.session_state['current_code'] = w['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                    if _price_caption:
                        st.markdown(_price_caption, unsafe_allow_html=True)
        else:
            st.info('還沒有自選股。先在上面搜尋，再按「⭐ 自選股」加入。')

        if IS_LOCAL:
            st.markdown('---')
            # 標籤管理
            with st.expander('🏷️ 管理標籤'):
                st.caption('新增標籤')
                nc1, nc2 = st.columns([3, 1])
                with nc1:
                    new_tag_name = st.text_input('標籤名稱', placeholder='例如：短線', key='new_tag_input', label_visibility='collapsed')
                with nc2:
                    if st.button('新增', key='btn_add_tag', use_container_width=True):
                        if new_tag_name.strip():
                            if add_tag(new_tag_name.strip()):
                                st.success(f'已新增「{new_tag_name.strip()}」')
                                st.rerun()
                            else:
                                st.error('標籤已存在')
                        else:
                            st.error('請輸入標籤名稱')

                if TAG_LIST:
                    st.caption('重新命名 / 刪除')
                    for t in TAG_LIST:
                        r1, r2, r3 = st.columns([3, 2, 1])
                        with r1:
                            new_name_input = st.text_input(
                                t, value=t, key=f'rename_{t}', label_visibility='collapsed'
                            )
                        with r2:
                            if st.button('改名', key=f'btn_rename_{t}', use_container_width=True):
                                if new_name_input.strip() and new_name_input.strip() != t:
                                    rename_tag(t, new_name_input.strip())
                                    st.rerun()
                        with r3:
                            if st.button('✕', key=f'btn_del_tag_{t}', help=f'刪除標籤「{t}」'):
                                delete_tag(t)
                                st.rerun()
        else:
            st.caption('要增加或刪除自選股，請在電腦上操作，再上傳。')

        st.markdown('---')
        if st.button('📖 程式說明', use_container_width=True):
            st.session_state['page'] = 'doc'
            st.session_state.pop('current_code', None)
            st.rerun()

# ── 圖表：價格走勢 ───────────────────────
def render_price_chart(ind, name):
    dates   = ind.get('dates', [])
    closes  = ind.get('closes', [])
    ma5s    = ind.get('ma5_series', [])
    ma20s   = ind.get('ma20_series', [])
    ma60s   = ind.get('ma60_series', [])
    volumes = ind.get('volumes', [])

    if not dates:
        st.warning('無法載入走勢圖，歷史資料不足')
        return

    # 只取最近 65 個交易日顯示（不論 DB 有多少歷史資料）
    N = 65
    dates   = dates[-N:]
    closes  = closes[-N:] if closes else []
    ma5s    = ma5s[-N:]   if ma5s   else []
    ma20s   = ma20s[-N:]  if ma20s  else []
    ma60s   = ma60s[-N:]  if ma60s  else []
    volumes = volumes[-N:] if volumes else []
    bb_upper_s = ind.get('bb_upper_series', [])
    bb_lower_s = ind.get('bb_lower_series', [])
    bb_upper_s = bb_upper_s[-N:] if bb_upper_s else []
    bb_lower_s = bb_lower_s[-N:] if bb_lower_s else []

    st.markdown(f'**{name} 近3個月走勢（65個交易日）**')

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.7, 0.3],
        subplot_titles=('', '')
    )

    # 收盤價
    fig.add_trace(go.Scatter(
        x=dates, y=closes, name='收盤價',
        line=dict(color='#38bdf8', width=1.5)
    ), row=1, col=1)

    # 均線
    fig.add_trace(go.Scatter(
        x=dates, y=ma5s, name='5日線',
        line=dict(color='#f59e0b', width=1),
        connectgaps=True
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=dates, y=ma20s, name='月線',
        line=dict(color='#a78bfa', width=1),
        connectgaps=True
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=dates, y=ma60s, name='季線',
        line=dict(color='#22c55e', width=1),
        connectgaps=True
    ), row=1, col=1)

    # 布林通道（淺灰色帶）
    if bb_upper_s and bb_lower_s and len(dates) == len(bb_upper_s):
        # 上軌（透明線，作為 fill 的頂部）
        fig.add_trace(go.Scatter(
            x=dates, y=bb_upper_s,
            name='布林通道上緣',
            mode='lines',
            line=dict(color='rgba(180,180,180,0.4)', width=1),
            showlegend=True
        ), row=1, col=1)
        # 下軌（填色到上軌之間）
        fig.add_trace(go.Scatter(
            x=dates, y=bb_lower_s,
            name='布林通道下緣',
            mode='lines',
            line=dict(color='rgba(180,180,180,0.4)', width=1),
            fill='tonexty',
            fillcolor='rgba(160,160,160,0.12)',
            showlegend=True
        ), row=1, col=1)

    # 成交量
    avg_vol = ind.get('avg_vol_20', 0)
    colors  = ['#ef4444' if c >= (closes[i-1] if i > 0 else c) else '#22c55e'
               for i, c in enumerate(closes)]
    fig.add_trace(go.Bar(
        x=dates, y=volumes, name='成交量',
        marker_color=colors, opacity=0.6
    ), row=2, col=1)

    if avg_vol and dates:
        fig.add_trace(go.Scatter(
            x=[dates[0], dates[-1]],
            y=[avg_vol, avg_vol],
            mode='lines',
            line=dict(dash='dash', color='#f59e0b', width=1),
            showlegend=False,
            hovertemplate=f'均量：{avg_vol:,}<extra></extra>'
        ), row=2, col=1)

    fig.update_layout(
        title=dict(text=''),
        paper_bgcolor='#0d0f12',
        plot_bgcolor='#141720',
        font=dict(color='#e2e8f0', size=11),
        height=500,
        showlegend=True,
        legend=dict(orientation='h', yanchor='bottom', y=1.02),
        xaxis=dict(showgrid=True, gridcolor='#252a38'),
        yaxis=dict(showgrid=True, gridcolor='#252a38'),
        xaxis2=dict(showgrid=True, gridcolor='#252a38'),
        yaxis2=dict(showgrid=True, gridcolor='#252a38'),
        margin=dict(l=0, r=0, t=40, b=0)
    )
    show_chart(fig)

# ── 頁籤一：技術面 ──────────────────────
# 哪些 ETF 有買（2026/05 人工整理，之後沒有更新；資料庫有即時資料時優先用資料庫）
_ETF_LIST = {
    # ── 半導體 / 科技 ──────────────────────────────
    '2330': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00692','name':'富邦公司治理','type':'市值型'},{'code':'00850','name':'元大臺灣ESG永續','type':'ESG型'}],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[{'code':'00985A','name':'主動野村台灣50','type':'主動型'},{'code':'00990A','name':'主動元大AI新經濟','type':'主動型'}],'note':'台積電為台股最大市值，幾乎所有市值型與科技主題ETF第一大持股'},
    '2454': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00692','name':'富邦公司治理','type':'市值型'}],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[{'code':'00990A','name':'主動元大AI新經濟','type':'主動型'}],'note':'聯發科為IC設計龍頭，AI手機晶片題材，科技型ETF核心持股'},
    '2303': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'},{'code':'00921','name':'兆豐台灣晶圓製造','type':'晶圓製造'}],'active':[],'note':'聯電為成熟製程晶圓廠，多支半導體主題ETF持有'},
    '3711': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'}],'active':[],'note':'日月光投控為全球最大封測廠，半導體ETF重要成分'},
    '2344': {'passive':[],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'},{'code':'00921','name':'兆豐台灣晶圓製造','type':'晶圓製造'}],'active':[],'note':'華邦電為DRAM/NAND Flash廠，半導體記憶體主題ETF持有'},
    '2379': {'passive':[],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'瑞昱為網路/藍牙晶片龍頭，科技主題ETF常見成分'},
    '3034': {'passive':[],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'聯詠為面板驅動IC龍頭，科技高息ETF成分'},
    '2327': {'passive':[{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'國巨為被動元件龍頭，科技供應鏈ETF重要成分'},
    # ── AI / 伺服器 / 散熱 ──────────────────────────
    '2382': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'},{'code':'00935','name':'野村臺灣新科技50','type':'新科技'}],'active':[{'code':'00990A','name':'主動元大AI新經濟','type':'主動型'}],'note':'廣達為AI伺服器出貨量最大，AI伺服器/雲端主題ETF核心持股'},
    '2357': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00929','name':'復華台灣科技優息','type':'科技高息'},{'code':'00935','name':'野村臺灣新科技50','type':'新科技'}],'active':[],'note':'華碩以個人電腦/電競聞名，近年轉型AI伺服器'},
    '2376': {'passive':[],'thematic':[{'code':'00935','name':'野村臺灣新科技50','type':'新科技'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'技嘉為AI伺服器/顯示卡板卡廠，AI題材受惠'},
    '3231': {'passive':[],'thematic':[{'code':'00935','name':'野村臺灣新科技50','type':'新科技'}],'active':[],'note':'緯創為伺服器ODM廠，AI伺服器擴產受惠'},
    '6415': {'passive':[],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'矽力-KY為電源管理IC廠，AI電源題材'},
    # ── 電子零組件 / 蘋果供應鏈 ────────────────────
    '2308': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00692','name':'富邦公司治理','type':'市值型'}],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體/AI電源'},{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00935','name':'野村臺灣新科技50','type':'新科技'}],'active':[{'code':'00990A','name':'主動元大AI新經濟','type':'主動型'}],'note':'台達電為AI電源/散熱龍頭，幾乎所有科技、AI主題ETF必配'},
    '2317': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00692','name':'富邦公司治理','type':'市值型'}],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'},{'code':'00915','name':'凱基優選高股息30','type':'高息型'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'}],'active':[],'note':'鴻海為大型藍籌股，市值型與高息型ETF均大量配置'},
    '2412': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00692','name':'富邦公司治理','type':'市值型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'中華電為電信龍頭，穩定配息，高股息ETF大量布局'},
    '3008': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00881','name':'國泰台灣科技龍頭','type':'科技龍頭'}],'active':[],'note':'大立光為iPhone鏡頭龍頭，蘋果供應鏈ETF必配'},
    '2301': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'00850','name':'元大臺灣ESG永續','type':'ESG型'}],'thematic':[{'code':'00915','name':'凱基優選高股息30','type':'高息型'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'光寶科殖利率高，高股息型ETF大量持有'},
    # ── 金融 ──────────────────────────────────────
    '2882': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'國泰金為大型金控，高股息與金融主題ETF重要持股'},
    '2881': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'}],'active':[],'note':'富邦金為大型金控，高股息ETF大量配置'},
    '2886': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00915','name':'凱基優選高股息30','type':'高息型'}],'active':[],'note':'兆豐金為官股金控，高填息率，高股息ETF最愛持股之一'},
    '2884': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'}],'active':[],'note':'玉山金以數位金融見長，高股息ETF穩定配置'},
    '2885': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00915','name':'凱基優選高股息30','type':'高息型'}],'active':[],'note':'元大金旗下有元大投信，高股息ETF穩定布局'},
    '2892': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'第一金為官股行庫，高填息、高股息ETF最常見成分股'},
    '5880': {'passive':[],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'合庫金為官股行庫，高填息特性吸引高股息ETF大量持有'},
    '2880': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'華南金為官股金控，高股息ETF穩定持有'},
    '2883': {'passive':[{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00919','name':'群益台灣精選高息','type':'高息型'}],'active':[],'note':'開發金持有中信銀，金融ETF成分'},
    '2891': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'0055','name':'元大MSCI金融','type':'金融型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'中信金為大型民營金控，高股息ETF大量配置'},
    # ── 石化 / 傳產 ────────────────────────────────
    '6505': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'台塑化為台灣最大煉油廠，高配息，高股息ETF重要成分'},
    '1301': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'台塑集團核心，高股息ETF長期持有'},
    '1303': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'南亞為台塑四寶之一，高股息ETF成分'},
    '1326': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'}],'thematic':[{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'台化為台塑四寶之一，高股息ETF成分'},
    '2002': {'passive':[{'code':'0050','name':'元大台灣50','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'}],'thematic':[{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'中鋼為台灣最大鋼鐵廠，高配息，高股息ETF長期持有'},
    # ── 光電 / 面板 ────────────────────────────────
    '2395': {'passive':[],'thematic':[{'code':'00692','name':'富邦公司治理','type':'市值型'},{'code':'00878','name':'國泰永續高股息','type':'高息/ESG'}],'active':[],'note':'研華為工業電腦龍頭，ESG與高息ETF持有'},
    '2408': {'passive':[{'code':'00692','name':'富邦公司治理','type':'市值型'},{'code':'0050','name':'元大台灣50','type':'市值型'}],'thematic':[{'code':'00891','name':'中信關鍵半導體','type':'半導體'},{'code':'00892','name':'富邦台灣半導體','type':'半導體'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'南亞科為DRAM龍頭，半導體主題ETF必配'},
    # ── 生技 / 醫療 ────────────────────────────────
    '4958': {'passive':[],'thematic':[{'code':'00929','name':'復華台灣科技優息','type':'科技高息'}],'active':[],'note':'臻鼎-KY為軟板廠，科技ETF少量持有'},
    # ── 自選股原有資料 ─────────────────────────────
    '2049': {'passive':[{'code':'00692','name':'富邦公司治理','type':'市值型'},{'code':'006208','name':'富邦台50','type':'市值型'},{'code':'0050','name':'元大台灣50','type':'市值型'}],'thematic':[{'code':'00737','name':'國泰AI機器人','type':'AI/機器人'},{'code':'00896','name':'中信綠能及電動車','type':'工業自動化'},{'code':'00911','name':'兆豐洲際半導體','type':'半導體'}],'active':[{'code':'00985A','name':'主動野村台灣50','type':'主動型'}],'note':'上銀為精密機械/機器人龍頭，AI機器人相關主題ETF大量布局'},
    '1476': {'passive':[{'code':'00692','name':'富邦公司治理','type':'市值型'}],'thematic':[{'code':'00915','name':'凱基優選高股息30','type':'高息型'},{'code':'00919','name':'群益台灣精選高息','type':'高息型'},{'code':'00940','name':'元大台灣價值高息','type':'高息型'}],'active':[],'note':'儒鴻為紡織龍頭，殖利率穩定，高股息ETF重要成分股'},
}

# ══ 個股頁 ════════════════════════════════════════════════════════════
# 2026-12-23 改版：每個數字只說「是多少、怎麼算的」，不再各自下買賣結論。
#   原本同一頁有好幾套互相打架的說法（RSI>80 考慮減碼、跌破月線是出場訊號、
#   目標價、買進區間、次日偏多…），沒有一個是真正的規則，也都沒有驗證過。
#   真正的規則只有兩條，寫在「⭐ 分數」頁籤最上面。

def _fact_box(title, big, small, color='#e2e8f0'):
    """一格一件事：標題／大字／一句說明。"""
    return (f'<div style="background:#141720;border:1px solid #252a38;border-radius:10px;'
            f'padding:12px 14px;margin-bottom:8px;min-height:96px">'
            f'<div style="font-size:12px;color:#8892a4">{title}</div>'
            f'<div style="font-size:22px;font-weight:800;color:{color};margin:3px 0">{big}</div>'
            f'<div style="font-size:12px;color:#94a3b8;line-height:1.6">{small}</div></div>')


def _fact_row(boxes):
    """boxes: [(標題, 大字, 說明[, 顏色]), ...]，一列排開。"""
    for col, b in zip(st.columns(len(boxes)), boxes):
        col.markdown(_fact_box(*b), unsafe_allow_html=True)


def render_technical(result, name):
    ind   = result['indicators']
    close = result['close']
    render_price_chart(ind, name)

    # ── 收盤價和三條均線 ──
    st.markdown('#### 收盤價在均線的上面還是下面')
    boxes = []
    for label, days, key in (('5日線', 5, 'ma5'), ('月線', 20, 'ma20'), ('季線', 60, 'ma60')):
        ma = ind.get(key)
        if not ma:
            boxes.append((f'{label}（近 {days} 天平均）', '—', '資料不夠，算不出來'))
            continue
        gap = (close / ma - 1) * 100
        boxes.append((f'{label}（近 {days} 天平均）', f'{"上面" if gap >= 0 else "下面"}',
                      f'{label} {ma} 元，收盤{"高" if gap >= 0 else "低"} {abs(gap):.1f}%'))
    _fact_row(boxes)

    # ── 在高低點之間的位置 ──
    st.markdown('#### 現在的價格，在最高和最低之間的哪裡')
    boxes = []
    for label, pos, hi, lo in (('近一個月', ind.get('pos_20'), ind.get('high_20'), ind.get('low_20')),
                               ('近三個月', ind.get('pos_65'), ind.get('high_65'), ind.get('low_65')),
                               ('近一年', ind.get('pos_250'), ind.get('high_250'), ind.get('low_250'))):
        if pos is None or not hi or not lo:
            boxes.append((label, '—', '資料不夠，算不出來'))
        else:
            boxes.append((label, f'{pos:.0f}%', f'最低 {lo:,.2f}，最高 {hi:,.2f}'))
    _fact_row(boxes)
    st.caption('0% 是那段時間的最低價，100% 是最高價。')

    # ── 今天這一天 ──
    st.markdown('---')
    st.markdown('#### 最近一天')
    dates, opens, highs = ind.get('dates', []), ind.get('opens', []), ind.get('highs', [])
    lows, closes = ind.get('lows', []), ind.get('closes', [])
    if len(dates) >= 2 and all(x and x[-1] for x in (opens, highs, lows, closes)):
        o, h, l, c, pc = opens[-1], highs[-1], lows[-1], closes[-1], closes[-2]
        kc, mc = st.columns([1, 1])
        with kc:
            n = min(60, len(dates))
            fig = go.Figure(go.Candlestick(
                x=dates[-n:], open=opens[-n:], high=highs[-n:], low=lows[-n:], close=closes[-n:],
                increasing_line_color='#ef4444', increasing_fillcolor='#ef4444',
                decreasing_line_color='#22c55e', decreasing_fillcolor='#22c55e',
                name='K線', showlegend=False))
            for key, label, clr in (('ma5_series', '5日線', '#f97316'), ('ma20_series', '月線', '#a855f7'),
                                    ('ma60_series', '季線', '#22c55e')):
                s = ind.get(key) or []
                if len(s) >= n:
                    fig.add_trace(go.Scatter(x=dates[-n:], y=s[-n:], name=label,
                                             line=dict(color=clr, width=1.2), connectgaps=True))
            fig.update_layout(
                height=250, margin=dict(l=0, r=0, t=8, b=0),
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                legend=dict(orientation='h', yanchor='bottom', y=1.02, font=dict(size=9),
                            bgcolor='rgba(0,0,0,0)'),
                xaxis=dict(showgrid=False, tickfont=dict(size=9)),
                yaxis=dict(showgrid=True, gridcolor='#1e293b', tickfont=dict(size=9)),
                xaxis_rangeslider_visible=False)
            show_chart(fig)
        with mc:
            a, b = st.columns(2)
            a.metric('開盤', f'{o:,.2f}')
            b.metric('最高', f'{h:,.2f}')
            a, b = st.columns(2)
            a.metric('最低', f'{l:,.2f}')
            b.metric('收盤', f'{c:,.2f}', delta=f'{c - pc:+.2f}', delta_color='inverse')
            lines = [f'{dates[-1]} 收盤比前一天{"漲" if c >= pc else "跌"} {abs(c / pc - 1) * 100:.2f}%。',
                     f'盤中最高和最低差 {h - l:,.2f} 元（前一天收盤價的 {(h - l) / pc * 100:.1f}%）。']
            vr, lv = ind.get('vol_ratio'), ind.get('last_vol')
            if vr and lv:
                lines.append(f'成交 {lv / 1000:,.0f} 張，是前 20 天平均的 {vr} 倍。')
            cd = ind.get('consecutive_days')
            if cd and cd >= 2:
                lines.append(f'已經連續 {cd} 個交易日{"上漲" if ind.get("consecutive_dir") == "up" else "下跌"}。')
            _bullets(lines)
    else:
        st.info('至少要有兩天的股價資料，才能顯示這一段。')

    # ── 其他技術指標：只列數字 ──
    with st.expander('其他技術指標的數字（會影響分數，加減幾分請看「⭐ 分數」）'):
        rows = []
        def _row(label, v, what):
            if v is not None:
                rows.append(f'| {label} | {v} | {what} |')
        _row('RSI', ind.get('rsi'), '最近 14 天漲的力道占多少，0～100')
        if ind.get('k') and ind.get('d'):
            _row('KD', f'K {ind["k"]}／D {ind["d"]}', '收盤價在最近 9 天高低點之間的位置，D 是 K 的平均')
        if ind.get('macd_dif') and ind.get('macd_def'):
            _row('MACD', f'DIF {ind["macd_dif"]}／DEF {ind["macd_def"]}',
                 'DIF 是 12 天均線減 26 天均線，DEF 是 DIF 的平均')
        for key, label in (('bias5', '離 5 日線'), ('bias20', '離月線')):
            if ind.get(key) is not None:
                _row(label, f'{ind[key]:+.2f}%', '收盤價比均線高或低多少')
        if rows:
            st.markdown('| 名稱 | 現在 | 是什麼 |\n|---|---|---|\n' + '\n'.join(rows))
        else:
            st.caption('資料不夠，算不出來。')


# ── 獲利與配息 ────────────────────────────

@st.cache_data(ttl=86400, show_spinner=False)
def _yf_trailing_eps(code, market):
    """Yahoo 的近四季每股獲利（其他來源都沒有時才用）。"""
    try:
        import yfinance as yf
        return yf.Ticker(f'{code}{".TWO" if market == "TPEx" else ".TW"}').info.get('trailingEps')
    except Exception:
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def _yf_quarterly_eps(code, market):
    """Yahoo 的每季獲利 ÷ 目前股數（資料庫沒有時才用）。回傳 (季別, 每股獲利)。"""
    try:
        import yfinance as yf
        tk = yf.Ticker(f'{code}{".TWO" if market == "TPEx" else ".TW"}')
        qi = tk.quarterly_income_stmt
        if qi is None or qi.empty or 'Net Income' not in qi.index:
            return [], []
        ni = qi.loc['Net Income'].dropna().sort_index()
        shares = tk.info.get('sharesOutstanding', 0)
        if ni.empty or not shares:
            return [], []
        return [str(d)[:7] for d in ni.index], [round(float(v) / shares, 2) for v in ni.values]
    except Exception:
        return [], []


def _market_of(code):
    from database import get_conn as _gc
    cn = _gc()
    r = cn.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone()
    cn.close()
    return (r or [None])[0] or 'TWSE'


def render_fundamental(result, code, name):
    fund, close = result['fund'], result['close']
    pe, pb  = fund.get('pe'), fund.get('pb')
    div, eps = fund.get('dividend_yield'), _eps_of(fund, close)

    # 虧損或新上市的股票，證交所那份資料算不出每股獲利 → 改用最近四季加總，再不行用 Yahoo
    eps_from = ''
    if not eps:
        from database import get_quarterly_financials as _gq
        vals = [d['net_income'] for d in _gq(code, quarters=4) if d.get('net_income')]
        if len(vals) == 4:
            eps, eps_from = round(sum(vals), 2), '最近四季的季報加總'
        else:
            y = _yf_trailing_eps(code, _market_of(code))
            if y:
                eps, eps_from = round(float(y), 2), '資料來自 Yahoo Finance'

    # ── 即將除權息 ──
    today = datetime.now().strftime('%Y-%m-%d')
    ex = [r for r in get_exdividend_by_code(code) if r['ex_date'] >= today]
    if ex:
        e = ex[0]
        kind = {'息': '除息', '權': '除權', '權息': '除權息'}.get(e['div_type'], e['div_type'])
        t = f'{e["ex_date"]} {kind}'
        if e['div_value'] > 0:
            t += f'，每股 {e["div_value"]:.4f} 元'
            if close:
                t += f'（是現在股價的 {e["div_value"] / close * 100:.2f}%）'
        t += '。' if e.get('is_confirmed') else '。這是預告，金額還沒正式確定。'
        st.info(t + f' 要在 {e["ex_date"]} 之前買進才領得到，當天股價會先扣掉這筆金額。')

    # ── 四個數字 ──
    boxes = []
    if eps:
        boxes.append(('近四季每股獲利', f'{eps:.2f} 元',
                      ('公司最近一年是賺錢的' if eps > 0 else '公司最近一年是虧錢的')
                      + (f'（{eps_from}）' if eps_from else '')))
    else:
        boxes.append(('近四季每股獲利', '—', '目前沒有資料'))
    if pe:
        mk = ''
        try:
            mp = get_market_pe(days=5)
            if mp and mp[-1].get('pe_ratio'):
                mk = f'。全部上市公司的中間值是 {mp[-1]["pe_ratio"]:.1f} 倍'
        except Exception:
            pass
        boxes.append(('本益比', f'{pe:.1f} 倍', f'獲利不變的話，要 {pe:.0f} 年才賺回現在的股價{mk}'))
    else:
        boxes.append(('本益比', '—', '公司虧損時沒有本益比' if (eps or 0) < 0 else '目前沒有資料'))
    boxes.append(('殖利率', f'{div:.2f}%', f'照最近的配息，花 1 萬元買一年領 {div * 100:,.0f} 元')
                 if div else ('殖利率', '—', '目前沒有配息資料'))
    boxes.append(('股價淨值比', f'{pb:.2f} 倍', f'公司每 1 元的淨值，股價是 {pb:.2f} 元')
                 if pb else ('股價淨值比', '—', '目前沒有資料'))
    _fact_row(boxes)
    st.caption('每一項加減幾分，請看「⭐ 分數」頁籤。')

    _render_products(code)
    _render_revenue(code)
    _render_quarterly_eps(code, name)


def _render_products(code):
    """主力產品：公開資訊觀測站登記的業務＋自己填的產品比重。不影響分數。"""
    prof = _company_profile_for(code) or {}
    if IS_LOCAL:
        need = not prof.get('main_business')
        if not need and prof.get('business_fetched'):
            try:
                need = (datetime.now() - datetime.strptime(prof['business_fetched'], '%Y-%m-%d')).days \
                       >= PROFILE_REFRESH_DAYS
            except Exception:
                need = True
        lock = f'_prof_tried_{code}'
        if need and not st.session_state.get(lock):
            st.session_state[lock] = True              # 每次開程式只試一次，失敗原因留給下面顯示
            try:
                from fetcher import fetch_company_business as _fcb
                with st.spinner('抓取公司的主要業務…'):
                    txt, err = _fcb(code)
                if txt:
                    prof = _company_profile_for(code) or {}
                else:
                    st.session_state[f'_prof_err_{code}'] = err
            except Exception as e:
                st.session_state[f'_prof_err_{code}'] = str(e)

    st.markdown('---')
    st.markdown('#### 🧩 這家公司賣什麼')
    if prof.get('products'):
        st.markdown(prof['products'].replace('\n', '  \n'))
        st.caption(f'你自己填的（{prof.get("products_updated", "")}）')
    if prof.get('main_business'):
        if prof.get('products'):
            with st.expander('公司向政府登記的主要業務'):
                st.text(prof['main_business'])
        else:
            st.text(prof['main_business'])
        st.caption(f'公司登記的主要業務，來源是公開資訊觀測站（{prof.get("business_fetched", "")} 抓取）。'
                   '沒有寫每種產品占多少營收。')
    if not prof.get('products') and not prof.get('main_business'):
        err = st.session_state.get(f'_prof_err_{code}')
        st.caption(f'抓不到公開資訊觀測站的資料：{err}' if err else '還沒有資料。')
    if IS_LOCAL:
        with st.expander('✏️ 自己填產品和營收比重'):
            st.caption('可以從公司年報的「主要產品營收比重」抄，例如：'
                       'MLCC 60%、晶片電阻 25%、其他 15%（2025 年報）。清空後儲存就是刪除。')
            txt = st.text_area('主力產品', value=prof.get('products') or '',
                               key=f'prod_txt_{code}', height=100, label_visibility='collapsed')
            if st.button('💾 儲存', key=f'prod_save_{code}'):
                from database import save_company_products as _scp
                _scp(code, txt)
                st.success('已儲存。下次按「🚀 更新並同步到雲端」後，手機上也看得到。')
                st.rerun()


def _render_revenue(code):
    """月營收和去年同月比。不影響分數。
    只在「營收月的次月 11 日」之後才顯示（公司最晚 10 日公布）；還沒公布完的月份整月不顯示，
    因為先公布的公司業績通常比較好，只看那些會看錯。過濾寫在 get_monthly_revenue() 裡。"""
    rev = _monthly_revenue_for(code, limit=24)
    if not rev:
        return
    st.markdown('---')
    st.markdown('#### 🏭 每月營收，和去年同一個月比')
    try:
        last = rev[0]
        yoy, mom = last.get('yoy_pct'), last.get('mom_pct')
        up = lambda v: '多' if v >= 0 else '少'
        _fact_row([
            (f'{last["rev_year"]} 年 {last["rev_month"]} 月營收', f'{(last.get("revenue") or 0) / 100000:,.1f} 億元', ''),
            ('和去年同月比', f'{up(yoy)} {abs(yoy):.1f}%' if yoy is not None else '—', '',
             '#e2e8f0' if yoy is None else '#ef4444' if yoy >= 0 else '#22c55e'),
            ('和前一個月比', f'{up(mom)} {abs(mom):.1f}%' if mom is not None else '—', '',
             '#e2e8f0' if mom is None else '#ef4444' if mom >= 0 else '#22c55e')])
        rv = list(reversed(rev))
        x  = [f'{r["rev_year"]}/{r["rev_month"]:02d}' for r in rv]
        y  = [r.get('yoy_pct') for r in rv]
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                            row_heights=[0.55, 0.45],
                            subplot_titles=('比去年同月多或少（%）', '月營收（億元）'))
        fig.add_trace(go.Bar(x=x, y=y, marker_color=['#ef4444' if (v or 0) >= 0 else '#22c55e' for v in y],
                             hovertemplate='%{x}　%{y:+.1f}%<extra></extra>'), row=1, col=1)
        fig.add_hline(y=0, line_dash='dot', line_color='#64748b', row=1, col=1)
        fig.add_trace(go.Bar(x=x, y=[(r.get('revenue') or 0) / 100000 for r in rv], marker_color='#3b82f6',
                             hovertemplate='%{x}　%{y:,.1f} 億元<extra></extra>'), row=2, col=1)
        fig.update_layout(height=420, showlegend=False, margin=dict(l=10, r=10, t=40, b=10))
        show_chart(fig, key=f'rev_yoy_{code}', date_xaxis=False)
        t = '紅色是比去年多，綠色是比去年少。每個月的營收，要到下個月 11 日之後才會出現。營收不影響分數。'
        blocked = sorted(incomplete_revenue_months())
        if blocked:
            t += (f' {"、".join(f"{m // 100} 年 {m % 100} 月" for m in blocked[-3:])}'
                  f'的資料還沒收齊，先不顯示。')
        st.caption(t)
    except Exception as e:
        st.caption(f'月營收圖畫不出來：{e}')


def _render_quarterly_eps(code, name):
    """每季每股獲利。資料庫沒有或過期就自動補抓；抓不到要說清楚原因。不影響分數。"""
    from database import get_quarterly_financials as _gq, get_quarterly_financials_last_period as _lp
    st.markdown('---')
    st.markdown('#### 📊 每一季的每股獲利')
    rows = _gq(code, quarters=12)
    stale, have, want = (_qf_is_stale(code) if IS_LOCAL and rows else (False, None, None))
    err_key, lock = f'_qf_err_{code}', f'_qf_fetched_{code}'
    if IS_LOCAL and (not rows or stale) and not st.session_state.get(lock):
        st.session_state[lock] = True
        try:
            from fetcher import fetch_quarterly_financials as _fq
            if _fq(code, years=4) > 0:
                rows = _gq(code, quarters=12)
            elif not rows:
                st.session_state[err_key] = '兩個資料來源都沒有這檔的季報'
        except Exception as e:
            st.session_state[err_key] = f'{type(e).__name__}: {e}'[:160]

    data = [(d['period'], d['net_income']) for d in rows if d.get('net_income')]
    if data:
        q, v = [a for a, _ in data], [b for _, b in data]
    else:
        q, v = _yf_quarterly_eps(code, _market_of(code))

    if q and v:
        fig = go.Figure(go.Bar(
            x=q, y=v, text=[f'{a:.2f}' for a in v], textposition='outside', textfont=dict(size=10),
            marker_color=['#38bdf8'] + ['#ef4444' if b >= a else '#22c55e' for a, b in zip(v, v[1:])]))
        fig.update_layout(height=260, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          margin=dict(l=0, r=0, t=20, b=0), font=dict(color='#94a3b8', size=11),
                          yaxis=dict(gridcolor='#1e293b', title='元'), xaxis=dict(gridcolor='#1e293b'))
        show_chart(fig, date_xaxis=False)
        t = ''
        if len(v) >= 2:
            t = (f'最新一季 {q[-1]}：每股 {v[-1]:.2f} 元，比前一季{"多" if v[-1] >= v[-2] else "少"} '
                 f'{abs(v[-1] - v[-2]):.2f} 元。')
        st.caption(t + '紅色是比前一季多，綠色是比前一季少。這張圖不影響分數。')
        if IS_LOCAL and stale and (_lp(code) or '') < (want or ''):
            st.caption(f'{want} 的季報依規定應該已經公布，但資料來源還沒有。程式每 {QF_RETRY_DAYS} 天會自動再找一次。')
        return

    why = ''
    try:
        from database import get_conn as _gc
        cn = _gc()
        r = cn.execute('SELECT industry FROM stocks WHERE code=?', (code,)).fetchone()
        cn.close()
        if r and r[0] == '17':
            why = '金融業的財報格式不同，這個工具的資料來源沒有提供。'
        elif '-DR' in (name or ''):
            why = '這是存託憑證，沒有自己的財報。'
    except Exception:
        pass
    if not why and st.session_state.get(err_key):
        why = f'這次抓取失敗：{st.session_state[err_key]}。關掉程式重開後會再試一次。'
    st.info('沒有每季獲利的資料。' + why)


# ── 和自己的過去比 ─────────────────────────

def _pct_point(data, p):
    """把 data 由小排到大，取第 p% 位置的值。"""
    s = sorted(data)
    i = (len(s) - 1) * p / 100
    lo = int(i)
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (i - lo), 1)


def render_valuation(result, code, name, fund_data):
    close = result.get('close') or 0
    fund  = result.get('fund') or {}
    pe_now, pb_now, eps_now = fund.get('pe'), fund.get('pb'), _eps_of(fund, close)
    pe = [(r['date'], r['pe']) for r in fund_data if r.get('pe') and 0 < r['pe'] < 500]
    pb = [(r['date'], r['pb']) for r in fund_data if r.get('pb') and 0 < r['pb'] < 100]

    st.markdown('#### 現在的本益比，和它自己的過去比')
    if not pe and not pb:
        st.info('這檔沒有本益比和淨值比的歷史資料。')
        return
    d0 = min(x[0] for x in (pe or pb))
    d1 = max(x[0] for x in (pe or pb))
    st.caption(f'比較的範圍是 {d0} 到 {d1}，共 {len(pe or pb)} 天。'
               + ('時間不到一年，只能看出最近這段期間的高低。'
                  if (datetime.strptime(d1, '%Y-%m-%d') - datetime.strptime(d0, '%Y-%m-%d')).days < 365 else ''))

    def _cmp(title, now, hist, unit='倍'):
        if not now or not hist:
            return (title, '—', '沒有資料')
        v = [b for _, b in hist]
        if len(v) < 20:
            return (title, f'{now:.1f} {unit}', f'只存了 {len(v)} 天的資料，滿 20 天才會和過去比')
        lower = sum(1 for b in v if b < now) / len(v) * 100
        return (title, f'{now:.1f} {unit}',
                f'這段期間有 {lower:.0f}% 的日子比現在低<br>最低 {min(v):.1f}，最高 {max(v):.1f}，'
                f'一半的日子在 {_pct_point(v, 25)}～{_pct_point(v, 75)} 之間')
    _fact_row([_cmp('本益比', pe_now, pe), _cmp('股價淨值比', pb_now, pb)])

    if len(pe) >= 6:
        x, y = [a for a, _ in pe], [b for _, b in pe]
        lo, hi = _pct_point(y, 25), _pct_point(y, 75)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x + x[::-1], y=[hi] * len(x) + [lo] * len(x), fill='toself',
                                 fillcolor='rgba(59,130,246,0.12)', line=dict(width=0),
                                 name='一半的日子落在這裡'))
        fig.add_trace(go.Scatter(x=x, y=y, name='本益比', line=dict(color='#f97316', width=1.5)))
        fig.update_layout(height=260, paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
                          font=dict(color='#e2e8f0', size=11), margin=dict(l=0, r=20, t=20, b=0),
                          xaxis=dict(showgrid=False), yaxis=dict(showgrid=True, gridcolor='#252a38'),
                          legend=dict(orientation='h', y=1.12))
        show_chart(fig)

    st.markdown('---')
    st.markdown('#### 試算：如果本益比變成別的數字，股價是多少')
    if not eps_now or eps_now <= 0:
        st.info('公司沒有獲利，或缺少每股獲利的資料，沒辦法這樣算。')
        return
    st.caption('算法是「本益比 × 每股獲利」。下面的數字先幫你填好，可以自己改。這只是計算，不是預測。')
    y = [b for _, b in pe] or [15.0, 20.0, 28.0]
    out = []
    for col, label, pct, k in zip(st.columns(3), ('較低', '中間', '較高'), (25, 50, 75), ('bear', 'base', 'bull')):
        with col:
            st.markdown(f'**用這段期間{label}的本益比**')
            p_ = st.number_input('本益比（倍）', value=float(max(1, round(_pct_point(y, pct)))), min_value=1.0,
                                 max_value=999.0, step=1.0, key=f'pe_{k}_{code}')
            e_ = st.number_input('每股獲利（元）', value=max(0.1, round(float(eps_now), 1)), min_value=0.1,
                                 step=0.5, key=f'eps_{k}_{code}')
            v = p_ * e_
            out.append((label, v))
            st.markdown(_fact_box('股價會是', f'{v:,.0f} 元',
                                  f'現在 {_price_txt(close)} 元，要{"漲" if v >= close else "跌"} '
                                  f'{abs(v / close - 1) * 100:.0f}% 才會到' if close else ''),
                        unsafe_allow_html=True)


# ── 法人與融資 ────────────────────────────

def _streak(vals):
    """從最新往回數，同方向連續幾天。回傳 (天數, 是不是買超)。"""
    if not vals or not vals[-1]:
        return 0, True
    up = vals[-1] > 0
    n = 0
    for v in reversed(vals):
        if v and (v > 0) == up:
            n += 1
        else:
            break
    return n, up


def _money(v):
    """金額（不帶正負號）：1 億以上寫億元，1 萬以上寫萬元。"""
    a = abs(v)
    return (f'{a / 1e8:,.1f} 億元' if a >= 1e8 else f'{a / 1e4:,.0f} 萬元' if a >= 1e4 else f'{a:,.0f} 元')


def _with_amount(chips_list, prices):
    """每天的買賣超張數換成金額（元）＝張數 × 1000 × 當天平均成交價。那天沒有股價就用前一天的。"""
    ap = {p['date']: avg_price(p) for p in prices or []}
    out, last = [], 0
    for r in chips_list:
        last = ap.get(r['date']) or last
        out.append({**r, **{k[:-3] + 'amt': (r.get(k, 0) or 0) * 1000 * last
                            for k in ('foreign_net', 'trust_net', 'dealer_net')}})
    return out


def render_chips(result, code, name, chips_list, market=None, ownership_override=None, prices=None):
    if not chips_list:
        if market == 'TPEx':
            st.info('這是上櫃股票，證交所的法人買賣資料裡沒有它，所以這一頁沒有內容。'
                    '計分時「法人與融資」固定給 50 分。')
        else:
            st.warning('還沒有這檔的法人資料。請按左邊的「🔄 手動更新資料」。')
        return

    st.markdown('#### 三大法人買賣多少')
    chips_list = _with_amount(chips_list, prices)
    r5, r20, r65 = chips_list[-5:], chips_list[-20:], chips_list[-65:]
    bs = lambda v: f'{"買超" if v >= 0 else "賣超"} {_money(v)}'
    boxes = []
    for who, key in (('外資', 'foreign_amt'), ('投信', 'trust_amt'), ('自營商', 'dealer_amt')):
        v5  = sum(r[key] for r in r5)
        v20 = sum(r[key] for r in r20)
        lots = sum(r.get(key[:-3] + 'net', 0) or 0 for r in r5)
        n, up = _streak([r[key] for r in r65])
        small = f'{"買超" if lots >= 0 else "賣超"} {abs(lots):,} 張<br>近 20 個交易日：{bs(v20)}'
        if n >= 2:
            small += f'<br>已經連續 {n} 天{"買超" if up else "賣超"}'
        boxes.append((f'{who}，近 5 個交易日', bs(v5), small, '#ef4444' if v5 >= 0 else '#22c55e'))
    _fact_row(boxes)
    last = chips_list[-1]
    st.caption(f'最新一天（{last["date"]}）：外資{bs(last["foreign_amt"])}、'
               f'投信{bs(last["trust_amt"])}、自營商{bs(last["dealer_amt"])}。'
               f'買超是買的比賣的多，賣超相反。')
    st.caption('金額是估算的：證交所只公布每檔的張數，這裡用「張數 × 當天平均成交價」換算。'
               '分數是照張數算的，不受這個換算影響。')

    if len(chips_list) >= 5:
        x = [r['date'] for r in r65]
        fig = go.Figure()
        fig.add_trace(go.Bar(x=x, y=[r['foreign_amt'] / 1e8 for r in r65], name='外資',
                             marker_color='#f97316', opacity=0.85))
        fig.add_trace(go.Scatter(x=x, y=[r['trust_amt'] / 1e8 for r in r65], name='投信',
                                 mode='lines+markers', line=dict(color='#38bdf8', width=2), marker=dict(size=4)))
        fig.add_trace(go.Scatter(x=x, y=[r['dealer_amt'] / 1e8 for r in r65], name='自營商',
                                 mode='lines', line=dict(color='#a78bfa', width=1.5, dash='dot')))
        fig.add_hline(y=0, line_color='#475569', line_width=1)
        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font=dict(color='#e2e8f0'), height=300, margin=dict(l=0, r=0, t=40, b=0),
                          legend=dict(orientation='h', y=1.0, x=0, bgcolor='rgba(0,0,0,0)'),
                          xaxis=dict(gridcolor='#2a2f3e'), yaxis=dict(gridcolor='#2a2f3e', tickformat=',.1f'))
        st.markdown('**每天買賣超（億元）**')
        show_chart(fig)

    # ── 融資融券 ──
    st.markdown('---')
    st.markdown('#### 融資和融券')
    # 融資資料比法人晚公布，最新一天可能是 0，所以各自取最近一筆有數字的
    mrow = [r for r in chips_list if (r.get('margin_balance') or 0) > 0]
    srow = [r for r in chips_list if (r.get('short_balance') or 0) > 0]
    boxes = []
    for rows, key, title, what in ((mrow, 'margin_balance', '融資', '還沒還的「借錢買股票」張數'),
                                   (srow, 'short_balance', '融券', '還沒還的「借股票來賣」張數')):
        if not rows:
            boxes.append((title, '—', '沒有資料'))
            continue
        now, old = rows[-1][key], rows[-min(20, len(rows))][key]
        chg = (now - old) / old * 100 if old else 0
        boxes.append((f'{title}（{rows[-1]["date"]}）', f'{now:,} 張',
                      f'{what}<br>比 20 個交易日前{"多" if chg >= 0 else "少"} {abs(chg):.1f}%'))
    if mrow and srow:
        ratio = srow[-1]['short_balance'] / mrow[-1]['margin_balance'] * 100
        boxes.append(('融券是融資的幾 %', f'{ratio:.1f}%', '借股票來賣的人，之後要買回來還'))
    _fact_row(boxes)

    mv = [r.get('margin_balance', 0) or None for r in r65]
    sv = [r.get('short_balance', 0) or None for r in r65]
    if any(mv) or any(sv):
        x = [r['date'] for r in r65]
        fig = make_subplots(specs=[[{'secondary_y': True}]])
        fig.add_trace(go.Scatter(x=x, y=mv, name='融資（左邊的刻度）', mode='lines', connectgaps=True,
                                 line=dict(color='#ef4444', width=2)), secondary_y=False)
        fig.add_trace(go.Scatter(x=x, y=sv, name='融券（右邊的刻度）', mode='lines', connectgaps=True,
                                 line=dict(color='#38bdf8', width=2)), secondary_y=True)
        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font=dict(color='#e2e8f0'), height=280, margin=dict(l=0, r=0, t=40, b=0),
                          legend=dict(orientation='h', y=1.0, x=0, bgcolor='rgba(0,0,0,0)'),
                          xaxis=dict(gridcolor='#2a2f3e'))
        fig.update_yaxes(gridcolor='#2a2f3e', tickformat=',d', secondary_y=False)
        fig.update_yaxes(showgrid=False, tickformat=',d', secondary_y=True)
        st.markdown('**融資和融券張數**')
        show_chart(fig)

    _render_owners_and_etf(result, code, ownership_override)


def _render_owners_and_etf(result, code, ownership_override):
    """外資持股比例＋哪些 ETF 有買。"""
    st.markdown('---')
    c1, c2 = st.columns(2)
    own = ownership_override if ownership_override is not None else get_ownership(code)
    with c1:
        st.markdown('#### 外資持有多少')
        if own:
            fp = round(own['foreign_pct'], 1)
            fig = go.Figure(go.Pie(labels=['外資', '其他人'], values=[fp, max(0, 100 - fp)], hole=0.4,
                                   marker=dict(colors=['#38bdf8', '#475569']), textinfo='label+percent', sort=False))
            fig.update_layout(paper_bgcolor='#0d0f12', font=dict(color='#e2e8f0'), height=260,
                              margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
            show_chart(fig, date_xaxis=False)
            st.caption(f'外資持有這家公司 {fp}% 的股票（{own.get("date") or "最近一次更新"}）。')
        else:
            st.info('還沒有外資持股比例的資料。計分時先用 52% 代替。')

    with c2:
        st.markdown('#### 哪些 ETF 有買這檔')
        holders = get_etf_holders(code)
        listed  = _ETF_LIST.get(code, {})
        if holders:
            st.caption(f'共 {len(holders)} 檔 ETF 持有，資料日期 {(get_etf_last_update() or "不明")[:10]}。')
            rows = '| ETF | 這檔占該 ETF 多少 |\n|---|---|\n'
            for e in holders[:20]:
                rows += f'| {e["etf_code"]} {e["etf_name"] or ""} | {e.get("weight") or 0:.2f}% |\n'
            st.markdown(rows)
        elif listed:
            for key, title in (('passive', '跟著指數買的'), ('thematic', '照主題或配息挑的'), ('active', '由經理人挑的')):
                if listed.get(key):
                    st.markdown(f'**{title}**：' + '、'.join(f'{e["code"]} {e["name"]}' for e in listed[key]))
            st.caption('這份名單是 2026 年 5 月人工整理的，之後沒有更新過。')
        else:
            st.info('沒有這檔的 ETF 資料。')


# ── 分數 ────────────────────────────────

def _score_history(prices, fund_data, chips_all, ownership, code):
    """近 90 個交易日、每 3 天算一次分數，最後一點是最新一天。"""
    ck = f'_score_hist_{code}_{prices[-1]["date"]}'       # key 帶資料日期，更新資料後會自動重算
    if ck in st.session_state:
        return st.session_state[ck]
    out = []
    idx = list(range(len(prices) - 1, max(29, len(prices) - 91), -3))[::-1]
    with st.spinner('計算最近的分數…'):
        for i in idx:
            d = prices[i]['date']
            r = full_score(prices[:i + 1], [f for f in fund_data if f['date'] <= d],
                           [c for c in chips_all if c['date'] <= d][-65:], ownership)
            if r:
                out.append({'date': d, 'total': r['total_score'], 'tech': r['tech_score'],
                            'fund': r['fund_score'], 'chips': r['chip_score']})
    st.session_state[ck] = out
    return out


def render_score(result, code, name, prices=None, fund_data=None, chips_all=None, ownership=None):
    total, close = result['total_score'], result['close']
    ok = total >= BUY_SCORE
    gc = '#38bdf8' if ok else '#94a3b8'
    say = f'達到 {BUY_SCORE} 分，照規則可以隔天買' if ok else f'差 {BUY_SCORE - total} 分到 {BUY_SCORE} 分，照規則不買'
    st.markdown(
        f'<div class="grade-box" style="border-color:{gc}">'
        f'<div style="font-size:64px;font-weight:700;color:{gc}">{total}</div>'
        f'<div style="font-size:18px;font-weight:600;color:{gc}">{say}</div></div>',
        unsafe_allow_html=True)

    fund = result.get('fund') or {}
    if not any(fund.get(k) for k in ('pe', 'pb', 'dividend_yield')):
        st.warning('這檔沒有抓到本益比、殖利率和股價淨值比，「獲利與配息」這一項的分數不準，總分也會跟著不準。')

    elif _eps_broken(fund):
        st.warning('這檔的每股獲利今天抓成 0 元，是錯的，所以分數少算了幾分。' + (EPS_FIX_HINT if IS_LOCAL else ''))

    # ── 規則套用在這一檔 ──
    held = []
    if IS_LOCAL or st.session_state.get('_pos_unlocked'):
        held = get_positions_by_code(code) or []
    extra = ''
    for p in held:
        flag, c, txt = _position_status(p, close)
        extra += (f'<br><b>你手上有：</b>{p["shares"]:,} 股，買進價 {_price_txt(p["entry_price"])}，'
                  f'停損價 {_price_txt(p.get("stop_price") or 0)}，'
                  f'第 {_trading_days_since(p["entry_date"])} 天。<b style="color:{c}">{txt}</b>')
    if not held and close:
        stop = close * (1 - STOP_PCT / 100)
        extra = (f'<br><b>如果用 {_price_txt(close)} 元買：</b>停損價是 {_price_txt(stop)} 元；'
                 f'買 1,000 股要花 {close * 1000:,.0f} 元，跌到停損價會少 {(close - stop) * 1000:,.0f} 元。')
    _rule_box(extra)

    mv = _usual_move(prices)
    if mv and close:
        st.caption(f'這檔最近 20 天，平均一天漲或跌 {mv:.1f}%（約 {close * mv / 100:,.2f} 元）。')

    # ── 分數走勢 ──
    st.markdown('#### 最近的分數')
    hist = _score_history(prices, fund_data, chips_all, ownership, code) \
        if prices and fund_data is not None and chips_all is not None and ownership else []
    if len(hist) >= 2:
        x = [h['date'] for h in hist]
        y = [h['total'] for h in hist]
        sub = st.checkbox('也顯示三個分項', key=f'score_hist_sub_{code}')
        fig = go.Figure()
        if sub:
            for key, label, clr in (('tech', '股價走勢', '#a855f7'), ('chips', '法人與融資', '#f59e0b'),
                                    ('fund', '獲利與配息', '#3b82f6')):
                fig.add_trace(go.Scatter(x=x, y=[h[key] for h in hist], name=label,
                                         line=dict(color=clr, width=1, dash='dot')))
        fig.add_trace(go.Scatter(x=x, y=y, name='總分', mode='lines+markers',
                                 line=dict(color='#38bdf8', width=2.5), marker=dict(size=5)))
        fig.add_hline(y=BUY_SCORE, line_dash='dash', line_color='#f97316', line_width=1,
                      annotation_text=f'{BUY_SCORE} 分', annotation_position='left')
        fig.update_layout(height=260, margin=dict(t=10, b=10, l=0, r=20),
                          paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font=dict(color='#94a3b8'), yaxis=dict(range=[0, 105]),
                          legend=dict(orientation='h', y=1.15))
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=True, gridcolor='#1e293b')
        show_chart(fig, key=f'score_hist_chart_{code}')
        hi = max(hist, key=lambda h: h['total'])
        st.caption(f'每 3 個交易日算一次。這段期間最高 {hi["total"]} 分（{hi["date"]}），'
                   f'最低 {min(y)} 分。3 個交易日前是 {y[-2]} 分。'
                   f'分數變高或變低，都不能用來猜接下來會漲還是會跌。')
    else:
        st.info('這檔的股價資料太短，畫不出分數走勢。')

    # ── 分數怎麼來的 ──
    st.markdown('---')
    st.markdown('#### 分數怎麼來的')
    st.caption(f'三個分項都從 50 分開始加減，最低 0 分、最高 100 分。總分 ＝ 股價走勢 × {WEIGHT_TECHNICAL:.0%} ＋ '
               f'法人與融資 × {WEIGHT_CHIPS:.0%} ＋ 獲利與配息 × {WEIGHT_FUNDAMENTAL:.0%}。')
    for col, title, key in zip(st.columns(3), ('股價走勢', '法人與融資', '獲利與配息'), ('tech', 'chip', 'fund')):
        with col:
            st.metric(title, f'{result[f"{key}_score"]} 分')
            why = result[f'{key}_reasons'] or ['沒有資料，固定給 50 分']
            st.markdown('\n'.join(f'- {r}' for r in why))


# ── 筆記 ────────────────────────────────

def render_notes(result, code, name):
    auto_note = generate_auto_note(
        code, name, result['close'], result['total_score'], result['fund_score'],
        result['tech_score'], result['chip_score'], result['indicators'], result['fund'],
        date=result.get('date', ''))
    st.markdown('#### 我的筆記')
    st.caption('存筆記時，會一起存下今天的這些數字：')
    st.markdown(f'<div class="note-box">{auto_note.replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
    user_note = st.text_area('寫下你的想法', height=150, key=f'user_note_{code}',
                             placeholder='例如：為什麼想買、打算抱多久')
    if st.button('💾 儲存筆記'):
        save_note(code, auto_note, user_note)
        st.success('已儲存')

    st.markdown('---')
    st.markdown('#### 以前的筆記')
    notes = get_notes(code, limit=20)
    if not notes:
        st.info('還沒有筆記。')
        return
    st.caption(f'最近 {len(notes)} 筆。')
    for n in notes:
        with st.expander(f'{n["date"]}　{(n["user_note"] or "（沒有寫想法）")[:30]}'):
            if n['user_note']:
                st.info(n['user_note'])
            st.text(n['auto_note'])
            if st.button('🗑️ 刪除', key=f'del_note_{n["id"]}'):
                delete_note(n['id'])
                st.rerun()


# ── 頁籤二：基本面 ──────────────────────


# ── 頁籤三：估值分析 ──────────────────────


# ── 頁籤四：籌碼面 ──────────────────────


    # 情況C（無備援資料且資料庫無資料）已在右欄圓餅圖區域顯示提示，此處不重複

# ── 頁籤四：綜合評分 ────────────────────

# ── 頁籤五：備註欄 ──────────────────────

# ── 上銀（2049）機器人監控 ──────────────
# ── 市場追蹤 ─────────────────────────────
# 2026-12-23 改版：四家公司共用同一個版型，只列數字。
#   原本每一家各有一套自己訂的門檻（毛利率 41% ＝「積極進場訊號」、
#   外資連買 2 週 ＝「佈局訊號」…），那些門檻從來沒有驗證過，全部拿掉。

# (代號, 名稱, 頁籤標題, 產品占比的名稱, 存在資料庫的欄位代號, 自動抓法說會的函式名稱)
_WATCH = [
    ('2049', '上銀',   '🤖 上銀',   None, None, None),
    ('2317', '鴻海',   '🦊 鴻海',   'AI 伺服器占營收多少', 'ai_server', 'fetch_foxconn_earnings'),
    ('2308', '台達電', '⚡ 台達電', 'AI 電源占營收多少',   'ai_power',  'fetch_delta_earnings'),
    ('7769', '鴻勁',   '🎯 鴻勁',   'AI 相關占營收多少',   'ai_hpc',    None),
]


def _recent_quarters(n=8):
    """最近 n 季的代號，新的在前（給手動輸入選）。"""
    y, q = datetime.now().year, (datetime.now().month - 1) // 3 + 1
    out = []
    for _ in range(n):
        out.append(f'{y}Q{q}')
        y, q = (y - 1, 4) if q == 1 else (y, q - 1)
    return out


def _quarter_bars(title, periods, vals, unit, key):
    """一張每季長條圖＋一句和前一季比。"""
    st.markdown(f'#### {title}')
    fig = go.Figure(go.Bar(x=periods, y=vals, marker_color='#3b82f6',
                           text=[f'{v:.1f}' for v in vals], textposition='outside'))
    fig.update_layout(height=240, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      font=dict(color='#94a3b8', size=11), margin=dict(l=0, r=0, t=20, b=0),
                      yaxis=dict(gridcolor='#1e293b', title=unit), xaxis=dict(gridcolor='#1e293b', type='category'))
    show_chart(fig, key=key, date_xaxis=False)
    t = f'最新一季 {periods[-1]}：{vals[-1]:.1f}{"%" if unit == "%" else " " + unit}'
    if len(vals) >= 2:
        d = vals[-1] - vals[-2]
        t += f'，比前一季{"多" if d >= 0 else "少"} {abs(d):.1f}'
    st.caption(t + '。')


def _render_company_watch(code, name, seg_label, seg_key, seg_fetch):
    from database import (get_quarterly_financials, save_quarterly_financials,
                          get_segment_revenue, save_segment_revenue)
    st.markdown(f'### {name}（{code}）')

    # 自動補抓：季報、法說會摘要。每次開程式只試一次，失敗要看得見。
    errs = []
    if IS_LOCAL:
        def _try(lock, label, fn):
            if st.session_state.get(lock):
                return
            st.session_state[lock] = True
            try:
                fn()
            except Exception as e:
                errs.append(f'{label}（{type(e).__name__}）')
        import fetcher
        _try(f'_qf_fetched_{code}', '季報', lambda: fetcher.fetch_quarterly_financials(code, years=4))
        if seg_fetch:
            _try(f'_biggo_fetched_{code}', '法說會摘要', lambda: getattr(fetcher, seg_fetch)())
    if errs:
        st.caption(f'這次沒有抓到：{"、".join(errs)}。下面是之前存的資料。')

    p = get_prices(code, days=250) if IS_LOCAL else _read_stock_json(code)[0][-250:]
    if p:
        close = p[-1]['close']
        chg = (close / p[-2]['close'] - 1) * 100 if len(p) >= 2 else 0
        top = max(p, key=lambda r: r['close'])
        boxes = [(f'收盤價（{p[-1]["date"]}）', f'{_price_txt(close)} 元', f'比前一天{"漲" if chg >= 0 else "跌"} {abs(chg):.2f}%',
                  '#ef4444' if chg >= 0 else '#22c55e'),
                 ('離近一年最高收盤價', '就在最高點' if close >= top['close'] else f'跌了 {(1 - close / top["close"]) * 100:.1f}%',
                  f'最高是 {top["date"]} 的 {_price_txt(top["close"])} 元')]
        if len(p) >= 60:
            ma = sum(r['close'] for r in p[-60:]) / 60
            boxes.append(('季線（近 60 天平均）', '上面' if close >= ma else '下面', f'季線 {_price_txt(ma)} 元'))
        _fact_row(boxes)
    else:
        st.info('沒有這檔的股價資料。加入自選股並更新資料後就會有。')
    if st.button(f'看 {name} 的完整資料', key=f'watch_go_{code}'):
        st.session_state['current_code'] = code
        st.session_state['page'] = 'stock'
        st.rerun()

    qf = get_quarterly_financials(code, quarters=12)
    if seg_key:
        seg = [d for d in get_segment_revenue(code, seg_key, quarters=12) if d.get('revenue_pct') is not None]
        if seg:
            _quarter_bars(seg_label, [d['period'] for d in seg], [d['revenue_pct'] for d in seg], '%', f'w_seg_{code}')
            if seg[-1].get('note'):
                st.caption(f'出處：{seg[-1]["note"]}')
        else:
            st.markdown(f'#### {seg_label}')
            st.info('還沒有資料，可以在下面自己填。')

    gm = [d for d in qf if d.get('gross_margin') is not None]
    if gm:
        _quarter_bars('毛利率（每賣 100 元，扣掉成本剩幾元）', [d['period'] for d in gm],
                      [d['gross_margin'] for d in gm], '%', f'w_gm_{code}')
    else:
        st.markdown('#### 毛利率')
        st.info('還沒有資料，可以在下面自己填。')
    ep = [d for d in qf if d.get('net_income')]
    if ep:
        _quarter_bars('每季每股獲利', [d['period'] for d in ep], [d['net_income'] for d in ep], '元', f'w_eps_{code}')

    if IS_LOCAL:
        with st.expander('✏️ 自己填數字（公司剛公布、這裡還沒更新時用）'):
            what = ['毛利率'] + ([seg_label] if seg_key else [])
            c1, c2, c3 = st.columns(3)
            w = c1.selectbox('要填什麼', what, key=f'w_what_{code}')
            q = c2.selectbox('哪一季', _recent_quarters(), key=f'w_q_{code}')
            v = c3.number_input('數字（%）', 0.0, 100.0, step=0.1, format='%.1f', key=f'w_v_{code}')
            note = st.text_input('出處（可不填）', key=f'w_note_{code}')
            if st.button('💾 儲存', key=f'w_save_{code}'):
                if v <= 0:
                    st.error('請先填數字')
                else:
                    if w == '毛利率':
                        old = next((d for d in qf if d['period'] == q), {})
                        save_quarterly_financials(code, q, old.get('revenue') or 0, old.get('gross_profit') or 0,
                                                  v, old.get('operating_income'), old.get('net_income'))
                    else:
                        save_segment_revenue(code, q, seg_key, v, None, note or '自己填的')
                    st.success('已儲存')
                    st.rerun()
        if seg_fetch and st.button('🔄 重新抓法說會摘要', key=f'w_refetch_{code}'):
            with st.spinner('抓取中…'):
                try:
                    import fetcher
                    ok = getattr(fetcher, seg_fetch)(force=True)
                except Exception as e:
                    ok = None
                    st.error(f'抓取失敗：{e}')
            if ok:
                st.success(f'已更新 {ok.get("period", "")} 的資料')
                st.rerun()
            else:
                st.warning('沒有抓到新的資料，可以在上面自己填。')


def _render_ddr4():
    """DDR4 記憶體現貨價（南亞科的主要產品）。"""
    from database import get_dram_prices, save_dram_price, get_dram_price_last_date
    st.markdown('### DDR4 記憶體的價格')
    st.caption('南亞科（2408）的主要產品就是這種記憶體。現貨價是當天市場買賣的價格；'
               '合約價是大客戶每季談好的價格。資料來源：TrendForce。')
    last = get_dram_price_last_date()
    c1, c2 = st.columns([3, 1])
    c1.caption(f'最後一筆是 {last} 的價格。' if last else '還沒有資料。')
    if IS_LOCAL and c2.button('🔄 抓今天的價格', use_container_width=True):
        with st.spinner('抓取中…'):
            try:
                from fetcher import fetch_dram_spot
                spot = fetch_dram_spot()[1]
                err = '' if spot else '網站沒有回傳價格'
            except Exception as e:
                err = str(e)
        if err:
            st.error(f'抓取失敗：{err}')
        else:
            st.rerun()

    data = get_dram_prices(days=120)
    spot = [(d['date'], d['spot_price']) for d in data if d['spot_price']]
    cont = [(d['date'], d['contract_price']) for d in data if d['contract_price']]
    if spot:
        d0, v0 = spot[-1]
        gap = lambda n: (v0 / spot[-1 - n][1] - 1) * 100 if len(spot) > n else None
        boxes = [(f'現貨價（{d0}）', f'{v0:.2f} 美元', '')]
        for n, t in ((5, '和 5 筆前比'), (20, '和 20 筆前比')):
            g = gap(n)
            if g is not None:
                boxes.append((t, f'{"漲" if g >= 0 else "跌"} {abs(g):.1f}%', f'{spot[-1 - n][0]} 是 {spot[-1 - n][1]:.2f} 美元',
                              '#ef4444' if g >= 0 else '#22c55e'))
        if cont:
            boxes.append((f'合約價（{cont[-1][0]}）', f'{cont[-1][1]:.2f} 美元',
                          f'現貨比合約{"貴" if v0 >= cont[-1][1] else "便宜"} {abs(v0 - cont[-1][1]):.2f} 美元'))
        _fact_row(boxes)
        fig = go.Figure(go.Scatter(x=[a for a, _ in spot], y=[b for _, b in spot], name='現貨價',
                                   line=dict(color='#60a5fa', width=2), mode='lines+markers', marker=dict(size=4)))
        if cont:
            fig.add_trace(go.Scatter(x=[a for a, _ in cont], y=[b for _, b in cont], name='合約價（每季）',
                                     mode='markers+lines', line=dict(color='#22c55e', width=2, dash='dash'),
                                     marker=dict(size=8)))
        fig.update_layout(height=360, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                          font=dict(color='#94a3b8'), margin=dict(l=10, r=10, t=30, b=10),
                          legend=dict(orientation='h', y=1.08), hovermode='x unified',
                          yaxis=dict(title='美元', gridcolor='#1e293b'), xaxis=dict(gridcolor='#1e293b'))
        show_chart(fig, key='dram_spot_chart')
    else:
        st.info('還沒有價格資料。')

    if IS_LOCAL:
        with st.expander('✏️ 自己填合約價（每季一次，要自己到 TrendForce 查）'):
            a, b = st.columns(2)
            day = a.date_input('日期', key='dram_contract_date')
            val = b.number_input('合約價（美元）', min_value=0.0, step=0.1, format='%.3f', key='dram_contract_price')
            if st.button('💾 儲存', key='btn_save_contract') and val > 0:
                from database import get_conn as _gc
                ds, cn = day.strftime('%Y-%m-%d'), _gc()
                old = cn.execute('SELECT spot_price, spot_chg_pct FROM dram_prices WHERE date=?', (ds,)).fetchone()
                cn.close()
                save_dram_price(ds, old[0] if old else 0.0, old[1] if old else 0.0, val)
                st.success('已儲存')
                st.rerun()


def render_market_tracker():
    st.markdown('## 🌐 市場追蹤')
    st.caption('五個固定追蹤的題目。只列數字，不影響分數，也不是買賣規則。')
    tabs = st.tabs(['💾 DDR4 記憶體'] + [w[2] for w in _WATCH])
    with tabs[0]:
        _render_ddr4()
    for tab, (code, name, _, seg_label, seg_key, seg_fetch) in zip(tabs[1:], _WATCH):
        with tab:
            _render_company_watch(code, name, seg_label, seg_key, seg_fetch)


# ── 程式說明 ─────────────────────────────

def render_doc():
    T = TRACK
    hit = '\n'.join(f'| {a} | {b}% | {c}% |' for a, b, c in OLD_SIGNAL_HIT)
    st.markdown(f'''
# 使用說明

版本 {VERSION}（{VERSION_DATE}）

---

## 一、買賣規則

- **買進：** {RULE_BUY}
- **賣出：** {RULE_SELL}
- **買多少：** 最多同時持有 5 檔，每檔最多用總資金的 20%。
- **買進當天：** 在券商 App 設好停損單。這個工具收盤後才更新，盤中跌破停損價時不會通知你。

抱滿 {HOLD_DAYS_TXT} 個交易日時，分數還有 {BUY_SCORE} 分以上就續抱，再重新算 {HOLD_DAYS_TXT} 天。
賺多少都不用因此賣掉，大盤漲跌也不影響這些規則。

---

## 二、每天怎麼用

1. 下午 5 點以後，按左邊的「🔄 手動更新資料」。想在手機上看，就改按「🚀 更新並同步到雲端」。
2. 看「🏠 今天總整理」（打開程式的第一頁）：今天要賣哪幾檔、可以買哪幾檔、買一次過去是賺賠多少錢。
3. 買進或賣出後，到「📋 投資策略」頁登錄。

幾天沒更新也沒關係，按一次就會把中間缺的日子補回來（上櫃股票的收盤價例外，補不回來）。

---

## 三、這套規則過去的成績

用 {STAT_PERIOD}的實際股價，從 100 萬開始照規則買賣，股利和交易費用都算進去：

| 做法 | 100 萬變成 | 中間最慘少了 |
|---|---|---|
| 達到 {BUY_SCORE} 分就買，超過 5 檔時隨便挑（試 200 次，取中間那一次） | {T["tool"]} 萬 | {T["tool_drop"]}% |
| 達到 {BUY_SCORE} 分就買，超過 5 檔時挑分數最高的 | {T["best"]} 萬 | {T["best_drop"]}% |
| 買 0050 放著不動 | {T["etf"]} 萬 | {T["etf_drop"]}% |

隨便挑的 200 次裡，只有 {T["beat"]} 次贏過 0050。每 100 筆交易約 {T["win"]} 筆賺錢、{100 - T["win"]} 筆賠錢。
這是過去的結果，不代表以後也會一樣。

---

## 四、分數怎麼算

三個分項都從 50 分開始加減，再照比例加總，滿分 100。

| 分項 | 占多少 | 看什麼 |
|---|---|---|
| 股價走勢 | {WEIGHT_TECHNICAL:.0%} | 收盤價和均線的高低、RSI、KD、MACD、成交量、在近三個月和近一年高低點之間的位置 |
| 法人與融資 | {WEIGHT_CHIPS:.0%} | 外資和投信最近買賣多少、融資張數的變化、外資持股比例 |
| 獲利與配息 | {WEIGHT_FUNDAMENTAL:.0%} | 本益比、殖利率、股價淨值比、近四季每股獲利 |

每一檔加減了幾分，個股頁的「⭐ 分數」都有列出來。

**分數做不到的事：** 分數是用已經發生的事算出來的，不能預測接下來會漲還是會跌。
實際檢查過：扣掉大盤本身的漲跌之後，分數高的股票並沒有漲得比較多。

---

## 五、大盤頁為什麼不說會漲還是會跌

以前的大盤頁每天會寫「偏多」或「偏空」。用 {STAT_PERIOD}的 2,178 個交易日檢查，
結果比「每次都猜會漲」還差：

| 看多遠 | 照以前的訊號猜，猜對幾成 | 每次都猜會漲，猜對幾成 |
|---|---|---|
{hit}

而且平均不到兩天就改口一次。所以現在只放三件變動慢、看得懂的事：
離最高點多遠、在季線和年線的上面還是下面、最近一天通常漲跌多少。
以前的訊號還留在大盤頁最下面，想看再點開。

---

## 六、資料什麼時候更新

| 資料 | 什麼時候有 |
|---|---|
| 收盤價、法人買賣、融資融券、期貨 | 交易日下午 3 點到晚上 9 點陸續公布 |
| 本益比、殖利率、股價淨值比 | 交易日晚上 |
| 每月營收 | 下個月 11 日之後 |
| 每季獲利 | 公司公布後，資料來源還要 1～2 個月才會有 |
| 美股、匯率、原油 | 每 15 分鐘 |
| 哪些 ETF 有買這檔 | 2026 年 5 月整理，之後沒有更新 |

上櫃股票沒有法人買賣資料，計分時「法人與融資」固定給 50 分。

---

## 七、這個工具做不到的事

- 預測大盤或個股會漲還是會跌。
- 盤中即時通知。
- 知道突發新聞，例如財報不好、工廠出事。
- 保證賺錢。

---

## 八、改版紀錄

| 版本 | 日期 | 改了什麼 |
|---|---|---|
| v4.1 | 2026/12/23 | 新增「今天總整理」；三大法人買賣改成金額；修正大盤偶爾少一天的問題 |
| v4.0 | 2026/12/23 | 大盤頁只放事實，不再每天說偏多偏空；買進門檻固定 65 分，不再跟著大盤變；所有訊息改成白話，每一分怎麼來的都列出來 |
| v3.6 | 2026/10/08 | 補回 2018 年以來的歷史資料，修正法人買賣訊號 |
| v3.5 | 2026/08/27 | 停損從跌 8% 改成跌 10% |
| v3.4 | 2026/08/21 | 可以登錄任何一檔買進紀錄 |
| v3.3 | 2026/08/20 | 漏掉幾天沒更新時，會自動補回資料 |
| v3.0 | 2026/06/13 | 新增投資策略頁 |
| v2.1 | 2026/05/21 | 第一版 |
''')


# ── 鴻海（2317）AI Server 監控 ────────────


# ── 鴻勁（7769）AI/HPC 精密零件監控 ──────────


# ── 台達電（2308）AI 電源監控 ───────────────


# ── 市場追蹤頁 ──────────────────────────


# ── 頁籤六：程式說明 ────────────────────

# ── 頁籤七：匯出分析 ────────────────────
# ── 匯出 ────────────────────────────────

def render_export(result, code, name, chips_list, fund_data=None, prices=None):
    chips_list = _with_amount(chips_list, prices)
    ind, fund, close = result['indicators'], result['fund'], result['close']
    v = lambda x, unit='': '沒有資料' if x in (None, '', 0) else f'{x}{unit}'
    net = lambda key, n: sum(r.get(key, 0) or 0 for r in chips_list[-n:])
    last = chips_list[-1] if chips_list else {}

    val = '沒有資料'
    hist = [r['pe'] for r in (fund_data or []) if r.get('pe') and 0 < r['pe'] < 500]
    if hist and fund.get('pe'):
        low = sum(1 for b in hist if b < fund['pe']) / len(hist) * 100
        val = (f'最近 {len(hist)} 天裡有 {low:.0f}% 的日子比現在低'
               f'（最低 {min(hist):.1f}、中間 {_pct_point(hist, 50)}、最高 {max(hist):.1f}）')

    text = f'''{name}（{code}）　資料日期 {result.get("date", "")}　匯出時間 {datetime.now():%Y-%m-%d %H:%M}

【股價】
收盤價：{close} 元
近三個月最低～最高：{v(ind.get("low_65"))}～{v(ind.get("high_65"))} 元，現在在 {v(ind.get("pos_65"), "%")} 的位置
近一年最低～最高：{v(ind.get("low_250"))}～{v(ind.get("high_250"))} 元，現在在 {v(ind.get("pos_250"), "%")} 的位置
均線：5日 {v(ind.get("ma5"))}　20日 {v(ind.get("ma20"))}　60日 {v(ind.get("ma60"))}
RSI(14)：{v(ind.get("rsi"))}　KD：K={v(ind.get("k"))} D={v(ind.get("d"))}　MACD：DIF={v(ind.get("macd_dif"))} DEF={v(ind.get("macd_def"))}
成交量：前 20 天平均的 {v(ind.get("vol_ratio"), " 倍")}

【獲利與配息】
近四季每股獲利：{v(_eps_of(fund, close), " 元")}
本益比：{v(fund.get("pe"), " 倍")}　和自己的過去比：{val}
殖利率：{v(fund.get("dividend_yield"), "%")}
股價淨值比：{v(fund.get("pb"), " 倍")}

【法人與融資】（買超為正；金額是用張數 × 當天平均成交價估算）
外資：近 5 日 {net("foreign_amt", 5) / 1e8:+,.2f} 億元（{net("foreign_net", 5):+,} 張）　近 20 日 {net("foreign_amt", 20) / 1e8:+,.2f} 億元（{net("foreign_net", 20):+,} 張）
投信：近 5 日 {net("trust_amt", 5) / 1e8:+,.2f} 億元（{net("trust_net", 5):+,} 張）　近 20 日 {net("trust_amt", 20) / 1e8:+,.2f} 億元（{net("trust_net", 20):+,} 張）
融資餘額 {last.get("margin_balance", 0) or 0:,} 張　融券餘額 {last.get("short_balance", 0) or 0:,} 張

【這個工具的分數】
總分 {result["total_score"]}（買進門檻 {BUY_SCORE}）
股價走勢 {result["tech_score"]}　法人與融資 {result["chip_score"]}　獲利與配息 {result["fund_score"]}

【可以問 AI 的問題】
1. 這家公司最近一年的獲利是增加還是減少？原因是什麼？
2. 它的本益比和同產業的公司比，是高還是低？
3. 有哪些事情發生時，會讓它的獲利明顯變少？
4. 上面的數字裡，有沒有互相矛盾或看起來不合理的地方？'''
    st.markdown('#### 把資料複製給 AI')
    st.caption('按右上角的複製圖示，貼到 Claude、ChatGPT 或 Gemini。')
    st.code(text, language=None)


# ── 台指期夜盤行情（FinMind API）────────────
@st.cache_data(ttl=300, show_spinner=False)
def _fetch_taiex_futures():
    """
    從 FinMind API 抓取台指期（TX）日盤 + 夜盤最新行情。
    回傳 {'day': {...}, 'night': {...}}，失敗的 session 不含對應 key。
    每 5 分鐘快取一次。
    spread / spread_per：夜盤相對於「前一交易日」日盤結算的漲跌點 / %（陷阱58）。
    'night' 只在它晚於最新日盤時才回傳；否則回傳 'night_pending'（今晚夜盤尚未公布）。
    FinMind 偶有回應緩慢（ReadTimeout），故加重試 + 拉長 timeout，避免單次逾時就整個區塊消失。
    """
    try:
        try:
            from config import FINMIND_TOKEN as _fmt
        except ImportError:
            _fmt = ''
        if not _fmt:
            return {}

        import requests as _req
        import time as _time
        from datetime import datetime as _dt, timedelta as _td

        start = (_dt.now() - _td(days=5)).strftime('%Y-%m-%d')

        data = None
        for _attempt in range(3):
            try:
                r = _req.get(
                    'https://api.finmindtrade.com/api/v4/data',
                    params={'dataset': 'TaiwanFuturesDaily', 'data_id': 'TX',
                            'start_date': start, 'token': _fmt},
                    timeout=20
                )
                data = r.json()
                break
            except _req.exceptions.RequestException:
                if _attempt < 2:
                    _time.sleep(3)
                    continue
                return {}
        if data is None or data.get('status') != 200:
            return {}

        rows = data.get('data', [])
        if not rows:
            return {}

        # 🚨 2026-11-23 修正（陷阱58）：FinMind 把夜盤標成「結束的那一天」。
        # 標著 D 的夜盤 = 前一交易日 15:00 ~ D 05:00 那一場，spread 是對前一交易日日盤結算，
        # 而 D 的日盤在它之後才開，早已反映它。實測（2026-11-13~11-23 每一天）：
        #   11/23 夜盤 33919、spread -1881 ⇒ 基準 35800 ＝ 11/20 日盤結算（不是 11/23）
        # 舊版把同一天的日盤與夜盤並排、還拿夜盤 -5.25% 計入 Signal 9 Bear+3
        # ⇒ 把一場已經被隔天日盤（+2.17%）消化掉的夜盤當成「明天開盤會跳空」。
        # ⇒ 夜盤只有在「日期晚於最新日盤」時才是新的（隔天凌晨後、日盤開盤前）。
        def _front(rows_of_day):
            ym = _dt.now().strftime('%Y%m')
            cs = [r for r in rows_of_day if '/' not in str(r['contract_date'])]
            ok = [r for r in cs if r['contract_date'] >= ym] or cs
            if not ok:
                return []
            f = min(r['contract_date'] for r in ok)
            return [r for r in ok if r['contract_date'] == f]

        by_date = {}
        for row in rows:
            by_date.setdefault(row['date'], []).append(row)
        day_rows, night_rows = {}, {}
        for d_, rs in by_date.items():
            for row in _front(rs):
                (night_rows if row['trading_session'] == 'after_market' else day_rows)[d_] = row
        if not day_rows and not night_rows:
            return {}

        def _pack(row, d_):
            return {'close': row['close'], 'chg': row['spread'], 'chg_pct': row['spread_per'],
                    'contract': row['contract_date'], 'date': d_}

        result = {}
        last_day = max(day_rows) if day_rows else ''
        if last_day:
            result['day'] = _pack(day_rows[last_day], last_day)
        last_night = max(night_rows) if night_rows else ''
        if last_night and last_night > last_day:
            # 新的夜盤：發生在 last_day 日盤收盤之後，對照的是 last_day 日盤結算
            result['night'] = _pack(night_rows[last_night], last_night)
            result['night']['session_of'] = last_day
        else:
            # 最新日盤之後的夜盤 FinMind 還沒公布（通常隔天凌晨 5 點收盤後才有）
            result['night_pending'] = last_day
        return result
    except Exception:
        return {}


# ── 大盤走勢分析 ────────────────────────
@st.cache_data(ttl=900, show_spinner=False)
def _fetch_global_markets():
    """即時抓取美股指數、VIX、台積電ADR、費半、原油、黃金、美元指數（每15分鐘快取一次）"""
    try:
        import yfinance as yf
        # 股市指數群（納入預判評分）
        equity_symbols = {
            'S&P 500': '^GSPC',
            'Nasdaq':  '^IXIC',
            '費半 SOX': '^SOX',
            'TSM ADR': 'TSM',
            'VIX':     '^VIX',
        }
        # 總經指標群（僅顯示參考，不計入評分）
        macro_symbols = {
            'WTI 原油':    'CL=F',
            '黃金':        'GC=F',
            '美元指數':    'DX-Y.NYB',
            '美債10年':    '^TNX',   # 10年期公債殖利率（值為 % 數，如 4.25 = 4.25%）
            'USD/TWD':     'TWD=X',  # 美元兌台幣（值愈高 = 台幣愈弱）
        }
        result = {}
        for name, sym in {**equity_symbols, **macro_symbols}.items():
            try:
                t = yf.Ticker(sym)
                hist = t.history(period='5d')
                if not hist.empty:
                    latest = hist.iloc[-1]
                    prev   = hist.iloc[-2] if len(hist) >= 2 else hist.iloc[-1]
                    chg_pct = (latest['Close'] - prev['Close']) / prev['Close'] * 100
                    result[name] = {
                        'close':   round(float(latest['Close']), 2),
                        'chg_pct': round(chg_pct, 2),
                        'date':    str(hist.index[-1])[:10],
                    }
            except:
                pass
        return result
    except:
        return {}


# ══ 大盤頁 ════════════════════════════════════════════════════════════
# 2026-12-23 改版。原本這一頁有六個地方各自下結論（評分卡、綜合判斷、K 線、
# 法人、期貨、融資），每天翻來翻去。實測 2,178 個交易日：看法平均 1.9 天就變、
# 83% 在一週內出現相反訊號，照它猜漲跌的猜對率 47～50%，比每次都猜漲還低。
# ⇒ 最上面只放「變動慢的事實」，不下偏多偏空的結論，也不給買賣建議。
#   舊的計分收在頁面最下面（_render_old_signals），不影響任何規則。

def _md(d):
    """'2026-12-22' → '12/22'"""
    return d[5:].replace('-', '/') if d else ''


def _market_facts(prices):
    """從加權指數收盤價算出最上面那排事實。只描述現況，不做判斷。"""
    cl = [p['close'] for p in prices]
    n = len(cl)

    def _line(days):
        """回傳 (均線值, 在上面?, 連續幾個交易日, 天數是否已數到資料開頭)"""
        if n < days:
            return None
        def _ma(i):
            return sum(cl[i - days + 1:i + 1]) / days
        up = cl[-1] >= _ma(n - 1)
        k = 0
        i = n - 1
        while i >= days - 1 and (cl[i] >= _ma(i)) == up:
            k += 1
            i -= 1
        return _ma(n - 1), up, k, i < days - 1

    year = prices[-250:]
    top = max(year, key=lambda p: p['close'])
    moves = [abs(cl[i] / cl[i - 1] - 1) * 100 for i in range(max(1, n - 20), n)]
    return {
        'date': prices[-1]['date'], 'close': cl[-1],
        'prev_date': prices[-2]['date'] if n >= 2 else '',
        'chg_pct': (cl[-1] / cl[-2] - 1) * 100 if n >= 2 else 0.0,
        'chg': cl[-1] - cl[-2] if n >= 2 else 0.0,
        'top': top['close'], 'top_date': top['date'],
        'from_top': (cl[-1] / top['close'] - 1) * 100,
        'q': _line(60), 'y': _line(240),
        'move': sum(moves) / len(moves) if moves else 0.0,
    }


def _render_market_facts(prices):
    f = _market_facts(prices)

    def _box(title, big, small, color='#e2e8f0'):
        return (f'<div style="background:#141720;border:1px solid #252a38;border-radius:10px;'
                f'padding:12px 14px;margin-bottom:8px;min-height:104px">'
                f'<div style="font-size:12px;color:#8892a4">{title}</div>'
                f'<div style="font-size:24px;font-weight:800;color:{color};margin:3px 0">{big}</div>'
                f'<div style="font-size:12px;color:#94a3b8;line-height:1.6">{small}</div></div>')

    up_c = '#ef4444' if f['chg'] >= 0 else '#22c55e'
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(_box(f'加權指數（{f["date"]}）', f'{f["close"]:,.0f}',
                     f'比 {_md(f["prev_date"])} {"漲" if f["chg"] >= 0 else "跌"} {abs(f["chg"]):,.0f} 點'
                     f'（{f["chg_pct"]:+.2f}%）', up_c), unsafe_allow_html=True)
    if f['from_top'] >= -0.005:
        c2.markdown(_box('離近一年最高點', '就在最高點', '今天的收盤是近一年最高'),
                    unsafe_allow_html=True)
    else:
        c2.markdown(_box('離近一年最高點', f'跌了 {abs(f["from_top"]):.1f}%',
                         f'最高是 {f["top_date"]} 的 {f["top"]:,.0f}'), unsafe_allow_html=True)

    def _side(name, days, x):
        if not x:
            return f'{name}：資料不夠，算不出來'
        ma, up, k, cut = x
        return (f'{name}（近 {days} 天平均 {ma:,.0f}）：在<b>{"上面" if up else "下面"}</b>，'
                f'{"至少 " if cut else "已 "}{k} 個交易日')
    sides = [x[1] for x in (f['q'], f['y']) if x]
    big = ('—' if not sides else '都在上面' if all(sides) else '都在下面' if not any(sides)
           else '一上一下')
    c3.markdown(_box('季線和年線', big, _side('季線', 60, f['q']) + '<br>'
                     + _side('年線', 240, f['y'])), unsafe_allow_html=True)
    ratio = f['move'] / USUAL_DAILY_MOVE
    c4.markdown(_box('最近一天通常漲跌多少', f'{f["move"]:.1f}%',
                     f'約 {f["close"] * f["move"] / 100:,.0f} 點（近 20 天平均）<br>'
                     f'平常約 {USUAL_DAILY_MOVE}%，現在是平常的 {ratio:.1f} 倍'),
                unsafe_allow_html=True)

    st.markdown(
        f'<div style="background:#101520;border-left:4px solid #38bdf8;border-radius:6px;'
        f'padding:12px 16px;margin:4px 0 14px 0;font-size:14px;line-height:1.9;color:#cbd5e1">'
        f'<b style="color:#38bdf8">這一頁只說大盤現在在哪裡，不預測明天會漲還是會跌。</b><br>'
        f'<b>買進：</b>{RULE_BUY}<br><b>賣出：</b>{RULE_SELL}</div>', unsafe_allow_html=True)

    st.markdown('#### 接下來通常會漲跌多少')
    rows = '| 之後 | 一半的時候會落在 | 十次有九次會落在 |\n|---|---|---|\n'
    for lab, a, b, lo, hi in MOVE_RANGE:
        p = lambda x: f'{f["close"] * (1 + x / 100):,.0f}'
        rows += (f'| {lab} | {a:+.1f}% ～ {b:+.1f}%（{p(a)} ～ {p(b)}） '
                 f'| {lo:+.1f}% ～ {hi:+.1f}%（{p(lo)} ～ {p(hi)}） |\n')
    st.markdown(rows)
    st.caption(f'這是 {STAT_PERIOD}的實際統計，只告訴你範圍有多大，不告訴你往哪個方向。'
               + (f'最近的漲跌幅度是平常的 {ratio:.1f} 倍，所以實際範圍會比表上更大。'
                  if ratio >= 1.3 else ''))


def _bullets(lines):
    """把一串事實印成條列（一行一件事）。"""
    st.markdown('\n'.join(f'- {x}' for x in lines if x))


def _load_old_signal_data():
    """舊計分要用的四份資料（雲端直接讀 JSON，確保是最新部署版本）。"""
    if not IS_LOCAL:
        try:
            import json as _j

            def _rd(fn, key, n):
                with open(os.path.join('data', 'json', fn), encoding='utf-8') as _f:
                    return _j.load(_f).get(key, [])[-n:]
            return (_rd('market_margin.json', 'rows', 15),
                    _rd('futures_institutional.json', 'rows', 15),
                    _rd('TAIEX.json', 'prices', 250),
                    _rd('chips_market_agg.json', 'rows', 300))
        except Exception:
            pass
    return (get_market_margin(days=15), get_futures_institutional(days=15),
            get_prices('TAIEX', days=250),        # 250 日：均線與近一年位置都需要（陷阱32）
            get_chips_market_aggregate(days=300) if IS_LOCAL
            else get_chips_market_agg_from_table(days=300))


def _old_market_score(mm, fut, tpx, t86_hist, global_data, txf):
    """
    舊的大盤計分（Signal 1–11），算式與門檻和改版前完全相同，只是不再下結論。
    回傳 (rows, bear, bull)；rows 每項 (項目, 今天的數字, 分數)，分數 >0 = 舊算法認為不利。
    ⚠️ 2026-12-23 起**不影響任何買賣規則**，只收在大盤頁最下面備查，
       並在登錄買進時順手記下（positions.entry_ms），供日後統計用。
    """
    bear = bull = 0
    rows, _last = [], [0]

    def mark(name, text):
        """把上一次 mark 之後增加的分數記到這一列。"""
        rows.append((name, text, (bear - bull) - _last[0]))
        _last[0] = bear - bull

    ind = calc_all(tpx)
    now, date = tpx[-1]['close'], tpx[-1]['date']
    prev = tpx[-2]['close']
    chg = (now - prev) / prev * 100 if prev else 0

    # 1 大盤當天漲跌
    if   chg <= -2.0: bear += 3
    elif chg <= -1.0: bear += 2
    elif chg <= -0.3: bear += 1
    elif chg >= 2.0:  bull += 3
    elif chg >= 1.0:  bull += 2
    elif chg >= 0.3:  bull += 1
    mark('大盤當天漲跌', f'{chg:+.2f}%（{date}）')

    # 2 融資 5 日變化
    mb, mb5 = mm[-1]['margin_balance'], mm[-min(5, len(mm))]['margin_balance']
    mp = (mb - mb5) / mb5 * 100 if mb5 > 0 else 0
    if   mp >= 2.0:  bear += 2
    elif mp >= 0.5:  bear += 1
    elif mp <= -2.0: bull += 2
    elif mp <= -0.5: bull += 1
    mark('借錢買股票的金額（融資）', f'{mb:,.0f} 億元，比 5 天前 {mp:+.1f}%')

    # 3 外資台指期（用交易日對齊，缺資料就不算分；陷阱43）
    by = {r['date']: r['foreign_net'] for r in fut}
    fd = max(by) if by else None
    days = [p['date'] for p in tpx]
    d1 = d5 = None
    if fd in days:
        i = days.index(fd)
        d1 = days[i - 1] if i >= 1 else None
        d5 = days[i - 5] if i >= 5 else None
    f0, f1, f5 = by.get(fd), by.get(d1), by.get(d5)
    fc = f0 - f1 if f0 is not None and f1 is not None else None
    ft = f0 - f5 if f0 is not None and f5 is not None else None
    if fc is not None:
        if   fc >= 5000:  bull += 2
        elif fc >= 3000:  bull += 1
        elif fc <= -5000: bear += 2
        elif fc <= -3000: bear += 1
    if ft is not None:
        if   ft <= -8000: bear += 1
        elif ft >= 8000:  bull += 1
    mark('外資的台指期部位',
         '缺前一天的資料，今天不算分' if fc is None else
         f'比前一天 {fc:+,} 口' + (f'，比 5 天前 {ft:+,} 口' if ft is not None else ''))

    # 4 外資、投信買賣超（用近 300 天的排名決定強弱；陷阱51）
    t15 = t86_hist[-15:]
    if t15:
        fg, tr = t15[-1].get('foreign_net', 0) or 0, t15[-1].get('trust_net', 0) or 0
        fs, _ = pct_rank_score(fg, [r.get('foreign_net', 0) or 0 for r in t86_hist])
        ts, _ = pct_rank_score(tr, [r.get('trust_net', 0) or 0 for r in t86_hist])
        if   fs > 0: bull += min(fs, 3)
        elif fs < 0: bear += min(-fs, 3)
        if   ts > 0: bull += 1
        elif ts < 0: bear += 1
        mark('外資和投信買賣超', f'外資 {fg:+,} 張，投信 {tr:+,} 張（{t15[-1].get("date", "")}）')

    # 5 離均線多遠
    b5, b20 = ind.get('bias5'), ind.get('bias20')
    if b5 is not None:
        if   b5 >= 5:  bear += 2
        elif b5 >= 2:  bear += 1
        elif b5 <= -5: bull += 2
        elif b5 <= -2: bull += 1
    if b20 is not None:
        if   b20 >= 8:  bear += 1
        elif b20 <= -8: bull += 1
    if b5 is not None:
        mark('離 5 天平均價多遠', f'{b5:+.1f}%'
             + (f'（離 20 天平均價 {b20:+.1f}%）' if b20 is not None else ''))

    # 6 近一年位置
    p250 = ind.get('pos_250')
    if p250 is not None:
        if   p250 >= 90: bear += 1
        elif p250 <= 10: bull += 2
        elif p250 <= 25: bull += 1
        mark('在近一年高低點之間的位置', f'{p250:.0f}%（0% 是最低點，100% 是最高點）')

    # 7 均線排列
    mt = ind.get('ma_trend')
    if   mt == 'bullish': bull += 1
    elif mt == 'bearish': bear += 1
    mark('5 日線、月線、季線的高低順序',
         {'bullish': '5 日線最高、季線最低', 'bearish': '5 日線最低、季線最高'}.get(mt, '沒有照順序排'))

    # 8 成交金額變化
    vols = [p['value'] for p in tpx[-5:] if p.get('value', 0) > 0]
    if len(vols) >= 3:
        a3 = sum(vols[-3:]) / 3
        pre = sum(vols[:max(1, len(vols) - 3)]) / max(1, len(vols) - 3)
        vt = (a3 - pre) / pre * 100 if pre else 0
        if vt <= -15:
            if   chg >= 0.5:  bear += 1
            elif chg <= -0.5: bull += 1
            else:             bear += 1
        elif vt >= 20:
            bull += 1
        mark('成交金額', f'近 3 天平均比再前面 2 天 {vt:+.0f}%')

    # 9 夜盤與美股（夜盤只算「最新日盤之後」那一場；陷阱58）
    if 'night' in txf:
        ng = txf['night']['chg_pct'] or 0
        if   ng <= -1.5: bear += 3
        elif ng <= -0.5: bear += 1
        elif ng >= 1.5:  bull += 3
        elif ng >= 0.5:  bull += 1
        mark('台指期夜盤', f'{ng:+.1f}%')
    if global_data:
        def g(key, field='chg_pct'):
            return global_data.get(key, {}).get(field, 0) or 0
        sp, nq, sox, tsm = g('S&P 500'), g('Nasdaq'), g('費半 SOX'), g('TSM ADR')
        vix, twd = g('VIX', 'close'), g('USD/TWD')
        if   sp <= -2.5 or nq <= -2.5: bear += 3
        elif sp <= -1.0: bear += 1
        elif sp >= 1.5:  bull += 2
        elif sp >= 0.5:  bull += 1
        mark('美股', f'S&P 500 {sp:+.1f}%，Nasdaq {nq:+.1f}%')
        if   sox <= -3.0: bear += 2
        elif sox <= -1.5: bear += 1
        elif sox >= 2.5:  bull += 2
        elif sox >= 1.0:  bull += 1
        mark('美國半導體股（費半）', f'{sox:+.1f}%')
        if   tsm <= -2.5: bear += 2
        elif tsm <= -1.0: bear += 1
        elif tsm >= 2.0:  bull += 2
        elif tsm >= 1.0:  bull += 1
        mark('台積電在美國的股價（ADR）', f'{tsm:+.1f}%')
        if   vix >= 28: bear += 2
        elif vix >= 20: bear += 1
        elif 0 < vix <= 16: bull += 1
        mark('美股恐慌指數（VIX）', f'{vix:.1f}')
        if   twd >= 1.0:  bear += 2
        elif twd >= 0.5:  bear += 1
        elif twd <= -0.5: bull += 1
        mark('台幣', '沒有變動' if not twd else f'一天{"貶值" if twd > 0 else "升值"} {abs(twd):.2f}%')

    # 10 大跌日的融資被迫賣出
    if len(mm) >= 3:
        lots = mm[-1].get('margin_lots', 0) or 0          # 與 margin_sell 同單位（張；陷阱28）
        sell = mm[-1].get('margin_sell', 0) or 0
        ratio = sell / lots * 100 if lots > 0 else 0
        m0, m1, m2 = (mm[-k].get('margin_balance', 0) or 0 for k in (1, 2, 3))
        s1 = (m0 - m1) / m1 * 100 if m1 > 0 else 0
        s2 = (m1 - m2) / m2 * 100 if m2 > 0 else 0
        sb, sbal = mm[-1].get('short_buy', 0) or 0, mm[-1].get('short_balance', 0) or 0
        sr = sb / sbal * 100 if sbal > 0 else 0
        if   chg <= -3.0 and ratio >= 5.0: bear += 3
        elif chg <= -3.0 and ratio >= 3.5: bear += 2
        elif chg <= -2.0 and ratio >= 3.5: bear += 2
        elif chg <= -2.0 and ratio >= 2.5: bear += 1
        if   s1 <= -1.5 and s2 <= -1.5: bear += 2
        elif s1 <= -1.5: bear += 1
        if chg <= -2.0 and sr >= 3.0: bull += 1
        mark('融資一天賣出的比例', f'{ratio:.1f}%，融資金額一天 {s1:+.1f}%')

    # 11 選擇權賣權/買權比
    try:
        if IS_LOCAL:
            from database import get_options_pc as _gpc
            pc = _gpc(days=60)
        else:
            import json as _j
            with open(os.path.join('data', 'json', 'options_pc.json'), encoding='utf-8') as _f:
                pc = _j.load(_f).get('rows', [])
        if len(pc) >= 5:
            v = pc[-1].get('pc_ratio', 0)
            vs = [r['pc_ratio'] for r in pc if r.get('pc_ratio')]
            rk = round(len([x for x in vs if x <= v]) / len(vs) * 100)
            if   rk <= 15: pass
            elif rk >= 90: bull += 1
            elif rk >= 75: bear += 1
            elif rk <= 25: bear += 1
            mark('買「下跌保險」的人多不多（賣權／買權比）',
                 f'{v:.2f}（近 60 天平均 {sum(vs) / len(vs):.2f}）')
    except Exception:
        pass

    # 12 三大法人一起賣、外資連續賣
    if t15:
        a, b, c = (t15[-1].get(k, 0) or 0 for k in ('foreign_net', 'trust_net', 'dealer_net'))
        all_sell = a < 0 and b < 0 and c < 0
        if all_sell:
            tot = abs(a) + abs(b) + abs(c)
            if   a < -80000 and tot > 150000: bear += 2
            elif tot > 30000: bear += 1
        k = 0
        for r in reversed(t15):
            if r.get('foreign_net', 0) < 0:
                k += 1
            else:
                break
        if   k >= 10: bear += 2
        elif k >= 5:  bear += 1
        mark('外資連續賣超', f'{k} 天' + ('，而且三大法人當天都賣' if all_sell else ''))
    return rows, bear, bull


def _render_old_signals(global_data, txf):
    """頁面最下面的收合區：舊的每日計分。只留備查，不影響任何規則。"""
    with st.expander('📁 以前的每日大盤訊號（猜不準，只留著備查）', expanded=False):
        mm, fut, tpx, t86 = _load_old_signal_data()
        if not (len(mm or []) >= 2 and len(fut or []) >= 2 and len(tpx or []) >= 2):
            st.info('資料不夠，算不出來。請按左邊的「🔄 手動更新資料」。')
            return
        rows, bear, bull = _old_market_score(mm, fut, tpx, t86 or [], global_data, txf)
        ms = max(0, min(100, 50 - (bear - bull) * 5))
        # 登錄買進時順手記下，供日後統計；帶資料日期才知道是哪一天的（陷阱46）
        st.session_state['_market_ms'] = ms
        st.session_state['_market_ms_date'] = tpx[-1]['date']

        st.markdown(
            f'**這些訊號不準，請不要拿來決定買賣。** 用 {STAT_PERIOD}的 2,178 個交易日檢查：'
            f'它的看法平均不到 2 天就變一次，有 83% 會在一週內出現相反的訊號。')
        t = '| 看多遠 | 照這些訊號猜漲跌，猜對 | 每次都猜「會漲」，猜對 |\n|---|---|---|\n'
        for lab, a, b in OLD_SIGNAL_HIT:
            t += f'| {lab} | {a}% | {b}% |\n'
        st.markdown(t)

        st.markdown(f'**{tpx[-1]["date"]} 的計分：{ms} 分**（0～100，分數越高代表舊算法越看好）')
        t = '| 項目 | 數字 | 舊算法的看法 |\n|---|---|---|\n'
        for name, text, pt in rows:
            how = f'不利（{pt} 分）' if pt > 0 else f'有利（{-pt} 分）' if pt < 0 else '不加不減'
            t += f'| {name} | {text} | {how} |\n'
        st.markdown(t)


def _inst_amounts(days=20):
    """三大法人每天買賣金額（元）。電腦版讀資料庫、雲端讀 chips_market_agg.json 的 amounts。"""
    if IS_LOCAL:
        return get_inst_amount(days)
    try:
        import json as _jia
        with open(os.path.join('data', 'json', 'chips_market_agg.json'), encoding='utf-8') as _f:
            return (_jia.load(_f).get('amounts') or [])[-days:]
    except Exception:
        return []


def _render_inst_amount():
    rows = _inst_amounts(20)
    if not rows:
        st.info('還沒有金額資料。' + ('按一次左邊的「🔄 手動更新資料」就會有。' if IS_LOCAL
                               else '用電腦版按「🚀 更新並同步到雲端」之後就會有。'))
        return
    x = [r['date'] for r in rows]
    y = {k: [r[k] / 1e8 for r in rows] for k in ('foreign_amt', 'trust_amt', 'dealer_amt')}
    total = [sum(v) for v in zip(*y.values())]
    word = lambda v: f'{"買超" if v >= 0 else "賣超"} {abs(v):,.1f} 億元'
    red = lambda v: '#ef4444' if v >= 0 else '#22c55e'
    boxes = []
    for who, v in (('外資', y['foreign_amt']), ('投信', y['trust_amt']), ('自營商', y['dealer_amt']),
                   ('三大法人合計', total)):
        n, up = _streak(v)
        boxes.append((f'{who}（{_md(x[-1])}）', word(v[-1]),
                      f'最近 5 天合計：{word(sum(v[-5:]))}'
                      + (f'<br>已經連續 {n} 天{"買超" if up else "賣超"}' if n >= 2 else ''), red(v[-1])))
    _fact_row(boxes)

    # 是哪幾檔造成的（法人排行和金額是同一天才寫）
    if get_t86_last_date() == x[-1]:
        top3 = lambda key, bottom: '、'.join(f'{r["name"]} {_money(r["amt"])}'
                                             for r in _rank_by_amount(x[-1], key, bottom)[:3])
        lines = []
        for who, key in (('外資', 'foreign_net'), ('投信', 'trust_net')):
            b, sl = top3(key, False), top3(key, True)
            if b and sl:
                lines.append(f'{who}買最多：{b}。賣最多：{sl}。')
        if lines:
            lines.append('上面只列最多的 3 檔。買賣超總數是全部股票的「買進減賣出」，所以光這 3 檔加起來，有時就比總數大。')
        _bullets(lines)

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.6, 0.4],
                        subplot_titles=('外資、投信、自營商（億元）', '三大法人合計（億元）'))
    for key, who, c in (('foreign_amt', '外資', '#f97316'), ('trust_amt', '投信', '#38bdf8'),
                        ('dealer_amt', '自營商', '#a78bfa')):
        fig.add_trace(go.Bar(x=x, y=y[key], name=who, marker_color=c, opacity=0.85), row=1, col=1)
    fig.add_trace(go.Bar(x=x, y=total, name='合計', marker_color=[red(v) for v in total], showlegend=False),
                  row=2, col=1)
    fig.update_layout(height=430, paper_bgcolor='#0d0f12', plot_bgcolor='#141720', barmode='group',
                      font=dict(color='#e2e8f0', size=11), margin=dict(l=0, r=0, t=40, b=0),
                      legend=dict(orientation='h', yanchor='bottom', y=1.05))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor='#252a38', tickformat=',.0f', zerolinecolor='#475569')
    show_chart(fig)
    st.caption('正數是買超、負數是賣超。這是證交所公布的金額，包含 ETF，只有上市股票，沒有上櫃。')
    st.caption('證交所下午 3 點多先公布第一版，晚上會再改一次。新聞寫的通常是下午那一版，所以會和這裡不同。'
               '下午更新過的話，晚上再更新一次，就會換成最後的數字。')


def render_market():
    st.markdown('## 📊 大盤現況')
    prices = get_prices('TAIEX', days=400)      # 年線要 240 個交易日以上
    if len(prices) < 2:
        st.warning('還沒有大盤資料，請先按左邊的「🔄 手動更新資料」。')
        return
    ind   = calc_all(prices)
    close = prices[-1]['close']

    _render_market_facts(prices)

    st.markdown('---')
    st.markdown('#### 📈 走勢圖')
    dates   = ind.get('dates', [])
    closes  = ind.get('closes', [])
    ma5s    = ind.get('ma5_series', [])
    ma20s   = ind.get('ma20_series', [])
    ma60s   = ind.get('ma60_series', [])
    # 成交金額（億元）：使用 value 欄位（FMTQIK 補正後），與 Signal 8 / K 線解讀一致
    # 注意：ind.get('volumes') 是成交股數（億股），Y 軸單位不同，不能用
    # 安全過濾：未補正的舊 yfinance 原始值 >> 50,000，超過此值代表單位不對（非億元），顯示 0
    _tpx_val_dict = {p['date']: p.get('value', 0) for p in prices}
    volumes = [v if 0 < v < 50000 else 0
               for v in [_tpx_val_dict.get(d, 0) for d in dates]]
    _has_missing_vol = any(v == 0 for v in volumes[-60:])  # 近60日有空值代表尚未補正
    bb_upper_s = ind.get('bb_upper_series', [])
    bb_lower_s = ind.get('bb_lower_series', [])

    if dates:
        # 成交量顏色：漲紅跌綠
        vol_colors = []
        for k in range(len(dates)):
            if k == 0:
                vol_colors.append('#ef4444')
            elif closes[k] >= closes[k - 1]:
                vol_colors.append('#ef4444')
            else:
                vol_colors.append('#22c55e')

        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            row_heights=[0.72, 0.28],
            vertical_spacing=0.03
        )

        # 指數線
        fig.add_trace(go.Scatter(
            x=dates, y=closes, name='加權指數',
            line=dict(color='#38bdf8', width=2)
        ), row=1, col=1)

        # 均線
        fig.add_trace(go.Scatter(
            x=dates, y=ma5s, name='5日線',
            line=dict(color='#f59e0b', width=1),
            connectgaps=True
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=dates, y=ma20s, name='月線（20日）',
            line=dict(color='#a78bfa', width=1),
            connectgaps=True
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=dates, y=ma60s, name='季線（60日）',
            line=dict(color='#22c55e', width=1),
            connectgaps=True
        ), row=1, col=1)

        # 布林通道（淺灰色帶）
        if bb_upper_s and bb_lower_s and len(dates) == len(bb_upper_s):
            fig.add_trace(go.Scatter(
                x=dates, y=bb_upper_s, name='布林通道上緣',
                mode='lines',
                line=dict(color='rgba(180,180,180,0.4)', width=1),
                showlegend=True
            ), row=1, col=1)
            fig.add_trace(go.Scatter(
                x=dates, y=bb_lower_s, name='布林通道下緣',
                mode='lines',
                line=dict(color='rgba(180,180,180,0.4)', width=1),
                fill='tonexty', fillcolor='rgba(160,160,160,0.12)',
                showlegend=True
            ), row=1, col=1)

        # 成交金額柱狀圖（億元，FMTQIK 補正）
        if volumes:
            fig.add_trace(go.Bar(
                x=dates, y=volumes,
                name='成交金額',
                marker_color=vol_colors,
                opacity=0.75,
                showlegend=True
            ), row=2, col=1)
            # 20日均量參考線
            _valid_vols = [v for v in volumes if v and v > 0]
            if len(_valid_vols) >= 20:
                _avg20 = sum(_valid_vols[-20:]) / 20
                fig.add_trace(go.Scatter(
                    x=dates, y=[_avg20] * len(dates),
                    name='20日平均成交金額',
                    line=dict(color='#94a3b8', width=1, dash='dot'),
                    showlegend=True
                ), row=2, col=1)

        fig.update_layout(
            paper_bgcolor='#0d0f12',
            plot_bgcolor='#141720',
            font=dict(color='#e2e8f0', size=11),
            height=520,
            showlegend=True,
            legend=dict(orientation='h', yanchor='bottom', y=1.02),
            xaxis2=dict(showgrid=True, gridcolor='#252a38'),
            yaxis=dict(showgrid=True, gridcolor='#252a38'),
            yaxis2=dict(showgrid=True, gridcolor='#252a38', title='成交金額（億元）',
                        title_font=dict(size=10)),
            margin=dict(l=0, r=0, t=40, b=0),
            bargap=0.2
        )
        fig.update_xaxes(showgrid=True, gridcolor='#252a38')
        show_chart(fig)

        if _has_missing_vol:
            st.caption('有些日子缺成交金額，按「🔄 手動更新資料」會補上。')

        # 成交金額：只講日期和倍數，不解讀
        _vv = [(d, v) for d, v in zip(dates, volumes) if v > 0]
        if len(_vv) >= 21:
            _vd, _vt = _vv[-1]
            _va = sum(v for _, v in _vv[-21:-1]) / 20
            st.caption(f'{_vd} 成交 {_vt:,.0f} 億元，是前 20 天平均（{_va:,.0f} 億元）的 {_vt / _va:.1f} 倍。')

    # ── 各天數區間高低點與目前收盤落差 ──────────
    _hl_rows = []
    for _days, _label in [(5, '5日（週）'), (20, '20日（1個月）'), (60, '60日（3個月）'), (120, '120日（半年）'), (250, '250日（1年）')]:
        if len(prices) >= _days:
            _seg   = prices[-_days:]
            _hi    = max(p['high']  for p in _seg)
            _lo    = min(p['low']   for p in _seg)
            _d_hi  = close - _hi   # 負值 = 距高點還有 X 點
            _d_lo  = close - _lo   # 正值 = 已在低點上方 X 點
            _hl_rows.append((_label, _hi, _d_hi, _lo, _d_lo))

    if _hl_rows:
        _hi_cols = st.columns(len(_hl_rows))
        for _col, (_label, _hi, _d_hi, _lo, _d_lo) in zip(_hi_cols, _hl_rows):
            _hi_color = _lo_color = '#cbd5e1'
            _col.markdown(
                f'<div style="background:#141720;border:1px solid #252a38;border-radius:8px;'
                f'padding:10px 12px;margin-bottom:4px">'
                f'<div style="font-size:11px;color:#8892a4;margin-bottom:4px">{_label}</div>'
                f'<div style="font-size:12px;color:#cbd5e1;margin-bottom:2px">'
                f'最高 <b style="color:{_hi_color}">{_hi:,.0f}</b>'
                f'　<span style="color:{_hi_color};font-size:11px">{_d_hi:+,.0f}（距高點）</span></div>'
                f'<div style="font-size:12px;color:#cbd5e1">'
                f'最低 <b style="color:{_lo_color}">{_lo:,.0f}</b>'
                f'　<span style="color:{_lo_color};font-size:11px">{_d_lo:+,.0f}（距低點）</span></div>'
                f'</div>',
                unsafe_allow_html=True)
    st.caption('「距高點 -500」是比那段時間的最高點低 500 點，「距低點 +500」是比最低點高 500 點。')
    st.markdown('')
    st.markdown('---')

    # ── K 線 ──
    td = prices[-1]
    o, h, l, c = (td.get(x) or 0 for x in ('open', 'high', 'low', 'close'))
    if o and h and l and c:
        with st.container():
            st.markdown('#### 🕯️ 近 3 個月 K 線')

            # ── K 線圖（近3個月，約60個交易日）＋ 均線 ＋ 數值並排 ──
            _mk_col, _mm_col = st.columns([1, 1])
            with _mk_col:
                _n = min(60, len(prices))
                _mk_dates  = [p['date']  for p in prices[-_n:]]
                _mk_opens  = [p['open']  for p in prices[-_n:]]
                _mk_highs  = [p['high']  for p in prices[-_n:]]
                _mk_lows   = [p['low']   for p in prices[-_n:]]
                _mk_closes = [p['close'] for p in prices[-_n:]]
                _mk_ma5  = ind.get('ma5_series',  [])
                _mk_ma20 = ind.get('ma20_series', [])
                _mk_ma60 = ind.get('ma60_series', [])
                _fig_mk = go.Figure()
                _fig_mk.add_trace(go.Candlestick(
                    x=_mk_dates,
                    open=_mk_opens, high=_mk_highs,
                    low=_mk_lows,   close=_mk_closes,
                    increasing_line_color='#ef4444', increasing_fillcolor='#ef4444',
                    decreasing_line_color='#22c55e', decreasing_fillcolor='#22c55e',
                    name='K線', showlegend=False,
                ))
                if _mk_ma5 and len(_mk_ma5) >= _n:
                    _fig_mk.add_trace(go.Scatter(
                        x=_mk_dates, y=_mk_ma5[-_n:], name='5日線',
                        line=dict(color='#f59e0b', width=1.2), connectgaps=True))
                if _mk_ma20 and len(_mk_ma20) >= _n:
                    _fig_mk.add_trace(go.Scatter(
                        x=_mk_dates, y=_mk_ma20[-_n:], name='月線',
                        line=dict(color='#a78bfa', width=1.2), connectgaps=True))
                if _mk_ma60 and len(_mk_ma60) >= _n:
                    _fig_mk.add_trace(go.Scatter(
                        x=_mk_dates, y=_mk_ma60[-_n:], name='季線',
                        line=dict(color='#22c55e', width=1.2), connectgaps=True))
                _fig_mk.update_layout(
                    height=250, margin=dict(l=0, r=0, t=8, b=0),
                    paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                    legend=dict(orientation='h', yanchor='bottom', y=1.02,
                                font=dict(size=9), bgcolor='rgba(0,0,0,0)'),
                    xaxis=dict(showgrid=False, tickformat='%m/%d', tickfont=dict(size=9)),
                    yaxis=dict(showgrid=True, gridcolor='#1e293b', tickfont=dict(size=9)),
                    xaxis_rangeslider_visible=False,
                )
                show_chart(_fig_mk)
            with _mm_col:
                mkc1, mkc2 = st.columns(2)
                mkc1.metric('開盤', f'{o:,.2f}')
                mkc2.metric('最高', f'{h:,.2f}', delta=f'+{h-o:,.2f}' if h > o else None)
                mkc3, mkc4 = st.columns(2)
                mkc3.metric('最低', f'{l:,.2f}', delta=f'{l-o:,.2f}' if l < o else None)
                mkc4.metric('收盤', f'{c:,.2f}', delta=f'{c-prices[-2]["close"]:+.2f}')
            if h > l:
                st.caption(f'{td["date"]} 盤中最高和最低差 {h - l:,.0f} 點。')

    st.markdown('---')

    # ── 美股與夜盤 ──
    st.markdown('#### 🌐 美股與夜盤')
    global_data = _fetch_global_markets()
    _txf = {}
    if global_data:
        vix_val = global_data.get('VIX', {}).get('close', 0)

        def _market_card(col, name, d):
            chg = d['chg_pct']
            if name == 'VIX':
                color = '#ef4444' if vix_val > 30 else '#f59e0b' if vix_val > 20 else '#22c55e'
                delta_label = '比平常高很多' if vix_val > 30 else '比平常高' if vix_val > 20 else '平常水準'
            elif name == '美元指數':
                # 只顯示數字，不解讀
                color = '#ef4444' if chg > 0.8 else '#f59e0b' if chg > 0.3 else '#22c55e' if chg < -0.3 else '#94a3b8'
                delta_label = f'{chg:+.2f}%'
            elif name == '美債10年':
                # 只顯示數字，不解讀
                _tnx = d['close']  # 殖利率值，如 4.25 = 4.25%
                # 變動量（殖利率本身就是 %，用絕對變動 bps 較直覺）
                _tnx_abs_chg = round(_tnx * chg / 100, 3)  # 殖利率絕對變動（百分點）
                color = '#ef4444' if _tnx >= 4.5 else '#f97316' if _tnx >= 4.0 else '#22c55e' if _tnx < 3.5 else '#94a3b8'
                delta_label = f'比前一天 {_tnx_abs_chg:+.3f} 個百分點'
            else:
                color = '#22c55e' if chg < -2 else '#f59e0b' if chg < 0 else '#ef4444'
                delta_label = f'{chg:+.2f}%'
            if name == '美債10年':
                close_str = f'{d["close"]:.2f}%'
            elif d['close'] < 10000:
                close_str = f'{d["close"]:,.2f}'
            else:
                close_str = f'{d["close"]:,.0f}'
            col.markdown(
                f'<div style="background:#141720;border:1px solid #252a38;border-radius:8px;padding:10px 14px;margin-bottom:4px">'
                f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">{name}</div>'
                f'<div style="font-size:18px;font-weight:700;color:{color}">{close_str}</div>'
                f'<div style="font-size:11px;color:{color}">{delta_label}&nbsp;&nbsp;'
                f'<span style="color:#475569">{d["date"]}</span></div>'
                f'</div>',
                unsafe_allow_html=True)

        # 第一列：股市指數
        equity_keys = ['S&P 500', 'Nasdaq', '費半 SOX', 'TSM ADR', 'VIX']
        eq_data = [(k, global_data[k]) for k in equity_keys if k in global_data]
        if eq_data:
            st.caption('美國股市')
            eq_cols = st.columns(len(eq_data))
            for i, (name, d) in enumerate(eq_data):
                _market_card(eq_cols[i], name, d)

        # 第二列：總經指標
        macro_keys = ['WTI 原油', '黃金', '美元指數', '美債10年', 'USD/TWD']
        mc_data = [(k, global_data[k]) for k in macro_keys if k in global_data]
        if mc_data:
            st.caption('原油、黃金、匯率、利率')
            mc_cols = st.columns(len(mc_data))
            for i, (name, d) in enumerate(mc_data):
                _market_card(mc_cols[i], name, d)

        # 第三列：台指期夜盤
        _txf = _fetch_taiex_futures()
        if not _txf and not IS_LOCAL:
            st.caption('台指期夜盤只有電腦版看得到。')
        if _txf:
            _txf_any      = _txf.get('day') or _txf.get('night') or {}
            _txf_contract = _txf_any.get('contract', '')
            _txf_date     = _txf_any.get('date', '')
            if 'night' in _txf:
                _nt_note = f'夜盤是 {_txf["night"]["session_of"]} 收盤之後那一場'
            else:
                _nt_note = f'{_txf.get("night_pending", _txf_date)} 收盤之後的夜盤還沒公布，隔天凌晨後才有'
            st.caption(f'台指期（日盤 {_txf_date}；{_nt_note}）')
            _txf_cols = st.columns(4)
            for _col_i, (_skey, _slabel) in enumerate([('day', '台指期 日盤'), ('night', '台指期 夜盤')]):
                if _skey in _txf:
                    _td    = _txf[_skey]
                    _tc    = _td['chg_pct']
                    _tcolor = '#22c55e' if _tc < -1 else '#f59e0b' if _tc < 0 else '#ef4444' if _tc > 0 else '#94a3b8'
                    _txf_cols[_col_i].markdown(
                        f'<div style="background:#141720;border:1px solid #252a38;border-radius:8px;padding:10px 14px;margin-bottom:4px">'
                        f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">{_slabel}</div>'
                        f'<div style="font-size:18px;font-weight:700;color:{_tcolor}">{_td["close"]:,.0f}</div>'
                        f'<div style="font-size:11px;color:{_tcolor}">{_td["chg"]:+.0f}點&nbsp;（{_tc:+.2f}%）</div>'
                        f'</div>',
                        unsafe_allow_html=True)
            # 夜盤 vs 前一場日盤：FinMind spread 是對 session_of 那天的日盤結算（陷阱58）
            if 'night' in _txf:
                _ngt    = _txf['night']
                _diff   = _ngt['chg']
                _diff_p = _ngt['chg_pct']
                _d_color = '#ef4444' if _diff > 0 else '#22c55e' if _diff < 0 else '#94a3b8'
                _txf_cols[2].markdown(
                    f'<div style="background:#141720;border:1px solid #252a38;border-radius:8px;padding:10px 14px;margin-bottom:4px">'
                    f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">夜盤和 {_ngt["session_of"][5:]} 日盤相差</div>'
                    f'<div style="font-size:18px;font-weight:700;color:{_d_color}">{_diff:+.0f} 點</div>'
                    f'<div style="font-size:11px;color:{_d_color}">{_diff_p:+.2f}%</div>'
                    f'</div>',
                    unsafe_allow_html=True)

        st.caption('這些數字只供了解，不影響買賣規則。資料來源：Yahoo Finance，每 15 分鐘更新一次。')
    else:
        st.info('現在連不上 Yahoo Finance，看不到美股資料。')

    st.markdown('---')

    # ── 三大法人每天買賣金額（證交所官方）──────────────────
    st.markdown('#### 🏦 三大法人每天買賣多少錢')
    _render_inst_amount()
    st.markdown('---')

    # ── 台指期三大法人未平倉 ─────────────────
    st.markdown('#### 📊 三大法人手上的台指期')
    futures_data = get_futures_institutional(days=90)

    if not futures_data:
        st.info('還沒有資料，請按「🔄 手動更新資料」。')
    else:
        latest = futures_data[-1]
        f_net  = latest['foreign_net']
        t_net  = latest['trust_net']
        d_net  = latest['dealer_net']
        total_net = f_net + t_net + d_net

        # ── 最新數值指標 ──
        c1, c2, c3, c4 = st.columns(4)
        def net_color(v): return '#ef4444' if v > 0 else '#22c55e' if v < 0 else '#94a3b8'
        def net_label(v): return f'+{v:,}' if v > 0 else f'{v:,}'

        c1.markdown(f'**外資**<br><span style="font-size:22px;font-weight:700;color:{net_color(f_net)}">{net_label(f_net)} 口</span><br><span style="font-size:11px;color:#64748b">多{latest["foreign_long"]:,} / 空{latest["foreign_short"]:,}</span>', unsafe_allow_html=True)
        c2.markdown(f'**投信**<br><span style="font-size:22px;font-weight:700;color:{net_color(t_net)}">{net_label(t_net)} 口</span><br><span style="font-size:11px;color:#64748b">多{latest["trust_long"]:,} / 空{latest["trust_short"]:,}</span>', unsafe_allow_html=True)
        c3.markdown(f'**自營商**<br><span style="font-size:22px;font-weight:700;color:{net_color(d_net)}">{net_label(d_net)} 口</span><br><span style="font-size:11px;color:#64748b">多{latest["dealer_long"]:,} / 空{latest["dealer_short"]:,}</span>', unsafe_allow_html=True)
        c4.markdown(f'**三大合計**<br><span style="font-size:22px;font-weight:700;color:{net_color(total_net)}">{net_label(total_net)} 口</span><br><span style="font-size:11px;color:#64748b">資料日期：{latest["date"]}</span>', unsafe_allow_html=True)

        # ── 趨勢折線圖 ──
        dates  = [r['date'] for r in futures_data]
        f_nets = [r['foreign_net'] for r in futures_data]
        t_nets = [r['trust_net']   for r in futures_data]
        d_nets = [r['dealer_net']  for r in futures_data]
        totals = [f + t + d for f, t, d in zip(f_nets, t_nets, d_nets)]

        fig_fut = go.Figure()
        fig_fut.add_trace(go.Scatter(x=dates, y=f_nets, name='外資', line=dict(color='#60a5fa', width=2)))
        fig_fut.add_trace(go.Scatter(x=dates, y=t_nets, name='投信', line=dict(color='#34d399', width=1.5)))
        fig_fut.add_trace(go.Scatter(x=dates, y=d_nets, name='自營商', line=dict(color='#f59e0b', width=1.5)))
        fig_fut.add_trace(go.Scatter(x=dates, y=totals, name='三大合計', line=dict(color='#e2e8f0', width=2, dash='dot')))
        fig_fut.add_hline(y=0, line_color='#475569', line_width=1)
        fig_fut.update_layout(
            height=280, margin=dict(l=0, r=0, t=10, b=0),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            legend=dict(orientation='h', y=1.1),
            yaxis=dict(gridcolor='#1e293b', zeroline=False),
            xaxis=dict(gridcolor='#1e293b'),
            font=dict(color='#94a3b8'),
        )
        st.markdown('**手上的部位（口）**')
        show_chart(fig_fut)

        _n5 = futures_data[-6]['foreign_net'] if len(futures_data) >= 6 else None
        _bullets([
            f'外資手上的{"買進部位比賣出部位多" if f_net > 0 else "賣出部位比買進部位多"} {abs(f_net):,} 口。',
            (f'和 5 個交易日前比，外資往{"買進" if f_net > _n5 else "賣出"}的方向加了 {abs(f_net - _n5):,} 口。'
             if _n5 is not None and f_net != _n5 else ''),
            '外資長期都留著很多賣出部位，用來保護手上的股票，所以賣出部位多不等於外資看跌。',
        ])
        st.caption(f'正數是買進部位比較多，負數是賣出部位比較多。資料日期：{latest["date"]}。資料來源：期交所。')

    st.markdown('---')

    # ── 大盤融資融券 ─────────────────────────
    st.markdown('#### 💰 借錢買股票（融資）和借股票來賣（融券）')
    mmargin = get_market_margin(days=120)

    if not mmargin:
        st.info('還沒有資料，請按「🔄 手動更新資料」。')
    else:
        mm_latest = mmargin[-1]
        mm_date   = mm_latest['date']
        mb_now    = mm_latest['margin_balance']
        sb_now    = mm_latest['short_balance']
        # 比較基準：20日前，若不足20筆則用最舊的一筆
        _cmp_idx  = min(20, len(mmargin) - 1)
        _cmp_days = _cmp_idx  # 實際相差幾筆
        mb_20     = mmargin[-_cmp_idx - 1]['margin_balance'] if _cmp_idx > 0 else mb_now
        sb_20     = mmargin[-_cmp_idx - 1]['short_balance']  if _cmp_idx > 0 else sb_now
        mb_chg    = (mb_now - mb_20) / mb_20 * 100 if mb_20 > 0 else 0
        sb_chg    = (sb_now - sb_20) / sb_20 * 100 if sb_20 > 0 else 0
        _cmp_label = f'（和 {_cmp_days} 天前比）'

        # 融資使用率判斷（以近120日最高值為基準）
        mb_max    = max(r['margin_balance'] for r in mmargin)
        mb_min    = min(r['margin_balance'] for r in mmargin if r['margin_balance'] > 0)
        usage_pct = (mb_now - mb_min) / (mb_max - mb_min) * 100 if mb_max > mb_min else 50

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric(f'融資餘額（{mm_date}）',
                      f'{mb_now:,} 億元',
                      delta=f'{mb_chg:+.1f}% {_cmp_label}')
        with col2:
            st.metric('融券餘額',
                      f'{sb_now:,} 張',
                      delta=f'{sb_chg:+.1f}% {_cmp_label}')
        with col3:
            st.metric('融資在近 120 天的位置', f'{usage_pct:.0f}%')
            st.caption('0% 是這 120 天最低，100% 是最高')

        # 融資融券走勢圖
        mm_dates = [r['date'] for r in mmargin]
        mb_vals  = [r['margin_balance'] for r in mmargin]
        sb_vals  = [r['short_balance']  for r in mmargin]

        fig_mm = make_subplots(specs=[[{'secondary_y': True}]])
        fig_mm.add_trace(go.Scatter(
            x=mm_dates, y=mb_vals, name='融資餘額',
            mode='lines', fill='tozeroy',
            line=dict(color='#ef4444', width=2),
            fillcolor='rgba(239,68,68,0.15)'
        ), secondary_y=False)
        fig_mm.add_trace(go.Scatter(
            x=mm_dates, y=sb_vals, name='融券餘額',
            mode='lines',
            line=dict(color='#38bdf8', width=2),
        ), secondary_y=True)
        fig_mm.update_layout(
            paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
            font=dict(color='#e2e8f0', size=11),
            height=300, margin=dict(l=0, r=0, t=30, b=0),
            legend=dict(orientation='h', yanchor='bottom', y=1.02),
            xaxis=dict(showgrid=True, gridcolor='#252a38'),
        )
        fig_mm.update_yaxes(title_text='融資餘額', showgrid=True, gridcolor='#252a38', secondary_y=False)
        fig_mm.update_yaxes(title_text='融券餘額', showgrid=False, secondary_y=True)
        show_chart(fig_mm)
        _bullets([
            f'{mm_date} 融資金額 {mb_now:,} 億元，比 {_cmp_days} 天前'
            f'{"增加" if mb_chg >= 0 else "減少"} {abs(mb_chg):.1f}%。',
            '融資是投資人向券商借錢買股票。股價大跌時，借錢的人會被券商強制賣出，讓股價跌得更快。',
        ])
        st.caption('資料來源：證交所。')

    st.markdown('---')

    # ── 選擇權 P/C 比率趨勢 ──────────────────
    st.markdown('#### 📊 買「下跌保險」的人多不多')
    try:
        if IS_LOCAL:
            from database import get_options_pc as _get_pc_chart
            _pc_chart = _get_pc_chart(days=60)
        else:
            import json as _jpc2
            with open(os.path.join('data', 'json', 'options_pc.json'), encoding='utf-8') as _f2:
                _pc_chart = _jpc2.load(_f2).get('rows', [])[-60:]
    except Exception:
        _pc_chart = []

    if not _pc_chart:
        st.info('還沒有資料，請按「🔄 手動更新資料」。')
    else:
        _pc_vals_all = [r['pc_ratio'] for r in _pc_chart if r.get('pc_ratio')]
        _pc_latest   = _pc_chart[-1]
        _pc_now_v    = _pc_latest.get('pc_ratio', 0)
        _pc_date_v   = _pc_latest.get('date', '')
        _pc_avg20    = round(sum(_pc_vals_all[-20:]) / min(len(_pc_vals_all), 20), 3) if _pc_vals_all else 0

        # 指標卡片
        _pcc1, _pcc2, _pcc3 = st.columns(3)
        _pcc1.metric(f'賣權／買權比（{_pc_date_v}）', f'{_pc_now_v:.2f}')
        _pcc2.metric('近 20 天平均', f'{_pc_avg20:.2f}')
        _pcc3.metric('近 60 天最低～最高', f'{min(_pc_vals_all):.2f}～{max(_pc_vals_all):.2f}'
                     if _pc_vals_all else '—')

        # P/C 走勢圖
        _pc_dates_plot = [r['date'] for r in _pc_chart]
        _pc_vals_plot  = [r.get('pc_ratio', 0) for r in _pc_chart]
        _pc_colors     = '#3b82f6'

        fig_pc = go.Figure()
        fig_pc.add_trace(go.Bar(
            x=_pc_dates_plot, y=_pc_vals_plot,
            marker_color=_pc_colors, opacity=0.8, name='賣權／買權比'
        ))
        # 20日均線
        _pc_ma20 = []
        for _i in range(len(_pc_vals_plot)):
            _w = _pc_vals_plot[max(0, _i-19):_i+1]
            _pc_ma20.append(round(sum(_w) / len(_w), 3))
        fig_pc.add_trace(go.Scatter(
            x=_pc_dates_plot, y=_pc_ma20,
            name='20日平均', line=dict(color='#f97316', width=1.5, dash='dot')
        ))
        fig_pc.update_layout(
            height=240, paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
            font=dict(color='#e2e8f0', size=11),
            margin=dict(l=0, r=80, t=20, b=0),
            xaxis=dict(showgrid=False, tickformat='%m/%d'),
            yaxis=dict(showgrid=True, gridcolor='#252a38'),
            legend=dict(orientation='h', y=1.12),
            barmode='overlay'
        )
        show_chart(fig_pc)
        st.caption('數字越大，代表買「下跌保險」（選擇權的賣權）的人越多。資料來源：期交所。')

    st.markdown('---')

    # ── 大盤本益比：和自己過去比，不用寫死的高估/低估門檻 ──
    pe_data = [r for r in get_market_pe(days=250) if r.get('pe_ratio')]
    if len(pe_data) >= 5:
        st.markdown('#### 📐 大盤股價貴不貴')
        _pe = pe_data[-1]
        _pes = [r['pe_ratio'] for r in pe_data]
        _p1, _p2, _p3 = st.columns(3)
        _p1.metric(f'本益比（{_pe["date"]}）', f'{_pe["pe_ratio"]:.2f} 倍')
        _p2.metric('股價淨值比', f'{_pe["pb_ratio"]:.2f} 倍' if _pe.get('pb_ratio') else '—')
        _p3.metric('殖利率', f'{_pe["div_yield"]:.2f}%' if _pe.get('div_yield') else '—')
        _fig = go.Figure(go.Scatter(x=[r['date'] for r in pe_data], y=_pes, name='本益比',
                                    line=dict(color='#f59e0b', width=2)))
        _fig.update_layout(height=220, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                           margin=dict(l=0, r=0, t=10, b=0), font=dict(color='#94a3b8', size=11),
                           yaxis=dict(title='本益比（倍）', gridcolor='#1e293b'),
                           xaxis=dict(gridcolor='#1e293b'))
        show_chart(_fig, key='mkt_pe_chart')
        _bullets([
            f'從 {pe_data[0]["date"]} 到現在的 {len(_pes)} 筆資料裡，有 '
            f'{sum(v < _pes[-1] for v in _pes) / len(_pes) * 100:.0f}% 的日子比現在便宜'
            f'（最低 {min(_pes):.1f} 倍，最高 {max(_pes):.1f} 倍）。',
            '本益比是「花幾元買公司一年賺的 1 元」，數字越大代表股價越貴。',
        ])
        st.caption('取全部上市公司的中間值。資料來源：證交所。')
        st.markdown('---')

    st.markdown('#### 📅 最近 5 個交易日')
    recent5 = prices[-5:] if len(prices) >= 5 else prices
    cols = st.columns(len(recent5))
    for i, row in enumerate(recent5):
        chg_d = row['change']
        pct_d = row['change_pct']
        color = '#ef4444' if chg_d >= 0 else '#22c55e'
        with cols[i]:
            st.markdown(
                f'<div style="text-align:center;background:#141720;border-radius:8px;'
                f'padding:8px 4px;border:1px solid #252a38">'
                f'<div style="font-size:11px;color:#8892a4">{row["date"][5:]}</div>'
                f'<div style="font-size:15px;font-weight:700">{row["close"]:,.2f}</div>'
                f'<div style="font-size:12px;color:{color}">{chg_d:+.2f} ({pct_d:+.2f}%)</div>'
                f'<div style="font-size:11px;color:#6b7280">&nbsp;</div>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.markdown('---')
    _render_old_signals(global_data, _txf)


# ── 法人買超排行榜 ───────────────────────
def _rank_by_amount(date, key, bottom):
    """買賣超金額排行。電腦版當場算；雲端沒有全市場股價，讀電腦版算好的 t86.json。"""
    if IS_LOCAL:
        return get_t86_by_amount(date, key, 15, bottom)
    try:
        import json as _jrk
        with open(os.path.join('data', 'json', 't86.json'), encoding='utf-8') as _f:
            return _jrk.load(_f).get('by_amount', {}).get(f'{key}{"_bot" if bottom else "_top"}', [])
    except Exception:
        return []


def render_ranking():
    st.markdown('## 🏆 三大法人買賣超排行榜')

    last_date = get_t86_last_date()
    if not last_date:
        st.warning('還沒有資料。請按左邊的「🔄 手動更新資料」。')
        return

    st.caption(f'{last_date} 這一天買賣最多的股票。只是列出來，不是買賣建議。')

    tabs = st.tabs([
        '投信買最多', '投信賣最多',
        '外資買最多', '外資賣最多',
        '三大法人買最多', '三大法人賣最多',
        '快要除權息',
    ])

    def make_table(key, who, bottom):
        rows = _rank_by_amount(last_date, key, bottom)
        st.markdown(f'#### {who}{"賣超" if bottom else "買超"}金額最多的 15 檔')
        if not rows:
            st.info('還沒有這一天的資料。請先更新一次。')
            return
        color = '#22c55e' if bottom else '#ef4444'
        for i, r in enumerate(rows, 1):
            c0, c1, c2, c3 = st.columns([0.5, 3, 2.2, 2])
            c0.markdown(f'**{i}**')
            if c1.button(f'{r["code"]} {r["name"]}', key=f'rk_{key}_{bottom}_{r["code"]}',
                         use_container_width=True):
                st.session_state['current_code'] = r['code']
                st.session_state['page'] = 'stock'
                st.rerun()
            c2.markdown(f'<div style="padding:6px 0;color:{color};font-weight:700">'
                        f'{"賣超" if bottom else "買超"} {_money(r["amt"])}</div>', unsafe_allow_html=True)
            c3.markdown(f'<div style="padding:6px 0;color:#94a3b8;font-size:13px">{abs(r["net"]):,} 張</div>',
                        unsafe_allow_html=True)
        st.caption('照金額排名。金額是用「張數 × 當天平均成交價」估算的。點股票名稱可以看那一檔。')

    for tab, key, who, bottom in ((tabs[0], 'trust_net', '投信', False), (tabs[1], 'trust_net', '投信', True),
                                  (tabs[2], 'foreign_net', '外資', False), (tabs[3], 'foreign_net', '外資', True),
                                  (tabs[4], 'total_net', '三大法人合計', False),
                                  (tabs[5], 'total_net', '三大法人合計', True)):
        with tab:
            make_table(key, who, bottom)

    with tabs[6]:
        st.markdown('#### 未來 30 天要除權息的股票')
        st.caption('要在除權息日之前買進才領得到。當天股價會先扣掉配發的金額。')
        ex_rows = get_exdividend_upcoming(days=30)
        if not ex_rows:
            st.info('未來一個月沒有公告要除權息的股票。')
        else:
            # 用 DB 最新收盤價補正 prev_close（比 TWSE 預告時的舊價格更準確）
            from database import get_conn as _gc_ex
            _conn_ex = _gc_ex()
            for r in ex_rows:
                _row = _conn_ex.execute(
                    'SELECT close FROM prices WHERE code=? ORDER BY date DESC LIMIT 1',
                    (r['code'],)
                ).fetchone()
                if _row and _row[0]:
                    r['prev_close'] = _row[0]
            _conn_ex.close()

            # 計算殖利率並排序
            for r in ex_rows:
                r['yield_pct'] = round(r['div_value'] / r['prev_close'] * 100, 2) if r['prev_close'] > 0 else 0.0

            sort_opt = st.radio('排序方式', ['依除權息日', '依殖利率（高→低）'],
                                horizontal=True, label_visibility='collapsed')
            if sort_opt == '依殖利率（高→低）':
                ex_rows = sorted(ex_rows, key=lambda x: x['yield_pct'], reverse=True)

            # 產生 HTML 表格（固定標題列 + 捲動視窗，本機/雲端一致）
            type_label = {'息': '💰 息', '權': '📊 權', '權息': '💰📊 權息'}
            rows_html = ''
            for r in ex_rows:
                yld = r['yield_pct']
                yld_color = '#22c55e' if yld >= 5 else '#facc15' if yld >= 3 else '#94a3b8'
                yld_str   = f'<span style="color:{yld_color};font-weight:600">{yld:.2f}%</span>' if yld > 0 else '<span style="color:#475569">—</span>'
                div_str   = f'<span style="color:#facc15;font-weight:600">{r["div_value"]:.4f}</span>' if r['div_value'] > 0 else '<span style="color:#475569">待公告</span>'
                close_str = f'{r["prev_close"]:.2f}' if r['prev_close'] > 0 else '—'
                status    = '✅ 正式' if r.get('is_confirmed') else '📋 預告'
                status_c  = '#22c55e' if r.get('is_confirmed') else '#f59e0b'
                tl        = type_label.get(r['div_type'], r['div_type'])
                rows_html += f'''<tr>
                    <td>{r["ex_date"]}</td>
                    <td style="color:#60a5fa">{r["code"]}</td>
                    <td>{r["name"]}</td>
                    <td style="text-align:right">{close_str}</td>
                    <td style="text-align:right">{div_str}</td>
                    <td style="text-align:right">{yld_str}</td>
                    <td>{tl}</td>
                    <td style="color:{status_c};font-size:12px">{status}</td>
                </tr>'''

            html_table = f'''
            <div style="border:1px solid #334155;border-radius:8px;overflow:hidden">
              <div style="overflow-y:auto;max-height:480px">
                <table style="width:100%;border-collapse:collapse;font-size:13px">
                  <thead>
                    <tr style="background:#1e293b;position:sticky;top:0;z-index:1">
                      <th style="padding:8px 10px;text-align:left;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">除權息日</th>
                      <th style="padding:8px 10px;text-align:left;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">代號</th>
                      <th style="padding:8px 10px;text-align:left;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">名稱</th>
                      <th style="padding:8px 10px;text-align:right;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">前收盤</th>
                      <th style="padding:8px 10px;text-align:right;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">權息值</th>
                      <th style="padding:8px 10px;text-align:right;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">殖利率</th>
                      <th style="padding:8px 10px;text-align:left;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">類型</th>
                      <th style="padding:8px 10px;text-align:left;color:#94a3b8;font-weight:500;border-bottom:1px solid #334155">狀態</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows_html}
                  </tbody>
                </table>
              </div>
            </div>
            '''
            st.markdown(html_table, unsafe_allow_html=True)
            st.caption('殖利率是配發金額除以最新收盤價。「預告」的金額還沒正式確定。')

# ── 投資策略頁 ──────────────────────────
# ── 投資策略頁：今天可以買什麼、手上的要不要賣 ────────────────
# 2026-12-23 改版：買進門檻固定 65 分，不再跟著大盤變（使用者指定）。
#   大盤評分、減碼警報、「進場時大盤評分」分組一併拿掉。
#   訊息規矩見 rules_text.py 開頭：只寫「發生了什麼」和「規則要你做什麼」。

# 賣出原因：資料庫存的是左邊的舊字串（不能改，否則舊紀錄會對不上），畫面顯示右邊
_EXIT_LABEL = {
    '停損':         '跌到停損價',
    '到期出場':     '抱滿 10 天，分數低於 65',
    '大盤轉空減碼': '看大盤不好先賣（規則外）',
    '評分轉弱':     '分數變低先賣（規則外）',
    '主動獲利了結': '有賺先賣（規則外）',
    '其他':         '其他（規則外）',
}


def _price_txt(v):
    """股價顯示：500 元以上不留小數。"""
    return f'{v:,.0f}' if v >= 500 else f'{v:,.2f}'


def _ownership_for_score(own):
    """評分用的持股比例。只有外資那一格會影響分數，其餘是補滿 100% 的固定值。"""
    fp = round(own['foreign_pct'], 1) if own else 52
    return {'foreign': fp, 'trust': 5, 'dealer': 2, 'director': 12,
            'retail': max(0, 100 - fp - 5 - 2 - 12)}


def _load_for_score(code):
    """回傳 (價格, 基本面, 法人, 持股) — 和側邊欄自選股評分同一套取法。"""
    if IS_LOCAL:
        return (get_prices(code, days=400), get_fundamentals(code),
                get_chips(code, days=250), get_ownership(code))
    return _read_stock_json(code)


def _score_for_code(code):
    """某一檔最新一天的分數，算不出來回傳 None。"""
    t = _position_score_trend(code)
    return t['curr'] if t else None


def _position_score_trend(code):
    """
    回傳 {'curr': 最新分數, 'peak': 前 12 個交易日內的最高分, 'date': 日期} 或 None。
    每檔約 0.6 秒，所以存在 session_state；key 帶最新價格日期，資料更新後會自動重算。
    """
    try:
        p, f, c, own = _load_for_score(code)
        if not p:
            return None
        ck = f'_pos_trend_{code}_{p[-1]["date"]}'
        if ck in st.session_state:
            return st.session_state[ck]
        o = _ownership_for_score(own)
        pts = []
        for off in (12, 9, 6, 3, 0):
            i = len(p) - 1 - off
            if i < 0 or (off and i < 60):
                continue
            d = p[i]['date']
            r = full_score(p[:i + 1], [x for x in f if x['date'] <= d],
                           [x for x in c if x['date'] <= d][-65:], o)
            if r:
                pts.append(r['total_score'])
        if not pts:
            return None
        res = {'curr': pts[-1], 'peak': max(pts[:-1]) if len(pts) > 1 else None,
               'date': p[-1]['date']}
        st.session_state[ck] = res
        return res
    except Exception:
        return None


def _stop_break_date(pos):
    """本輪起算日之後，第一次盤中碰到停損價的日期；沒有碰到回傳 None。"""
    stop = pos.get('stop_price') or 0
    if not stop:
        return None
    try:
        p = get_prices(pos['code'], days=400) if IS_LOCAL else _read_stock_json(pos['code'])[0]
        for r in p:
            if r['date'] >= pos['entry_date'] and (r.get('low') or r['close']) <= stop:
                return r['date']
    except Exception:
        pass
    return None


def _position_status(pos, cur_price):
    """
    回傳 (符號, 顏色, 一句話)。只看正式規則的兩個賣出條件，不看大盤。
    順序：碰到停損價 🔴 ＞ 抱滿天數 ⏰ ＞ 離停損價不到 2% ⚠️ ＞ 還沒到賣出條件 🟢
    """
    from config import HOLD_DAYS
    stop = pos.get('stop_price') or 0
    broke = _stop_break_date(pos)
    if broke or (cur_price and stop and cur_price <= stop):
        when = f'{broke[5:].replace("-", "/")} ' if broke else ''
        return '🔴', '#ef4444', f'{when}跌破停損價，規則是賣出'
    if _trading_days_since(pos['entry_date']) >= HOLD_DAYS:
        return '⏰', '#f59e0b', f'抱滿 {HOLD_DAYS} 天，今天要看分數'
    if cur_price and stop and cur_price <= stop * 1.02:
        return '⚠️', '#f59e0b', f'再跌 {(1 - stop / cur_price) * 100:.1f}% 就到停損價'
    return '🟢', '#22c55e', '還沒到賣出條件'


def _stop_for(price, stop, close):
    """
    停損價沒有手動改過（還是用收盤價算的預設值）時，改用實際買進價重算。
    台達電那筆就是這樣少了一點：買進價 1,995 的九折是 1,795.5，登錄的卻是 1,791。
    """
    k = 1 - STOP_PCT / 100
    return round(price * k, 2) if abs(stop - round(float(close) * k, 2)) < 0.005 else stop


def _entry_ms_now():
    """登錄時順手記下舊版大盤評分（畫面不顯示）。只有分數和最新資料同一天才記，否則留空。"""
    if st.session_state.get('_market_ms_date') == _current_data_date():
        return st.session_state.get('_market_ms')
    return None


def _rule_box(extra=''):
    st.markdown(
        f'<div style="background:#101520;border-left:4px solid #38bdf8;border-radius:6px;'
        f'padding:12px 16px;margin:4px 0 14px 0;font-size:14px;line-height:1.9;color:#cbd5e1">'
        f'<b>買進：</b>{RULE_BUY}<br><b>賣出：</b>{RULE_SELL}{extra}</div>',
        unsafe_allow_html=True)


def _render_manual_add_position():
    """
    登錄任何一檔買進紀錄。
    這個入口不能放在「達到 65 分」清單裡：買進後分數掉下來，那檔會從清單消失，
    已經買的股票反而登錄不了。
    """
    with st.expander('➕ 登錄我買的股票（任何一檔都可以）', expanded=False):
        c1, c2 = st.columns([1, 2])
        code = c1.text_input('股票代號', key='_manual_pos_code', placeholder='例如 2330').strip()
        if not code:
            st.caption('輸入代號後，會自動帶出名稱、最新收盤價和分數。')
            return

        name = ''
        try:
            hit = search_stock(code)
            name = next((h['name'] for h in hit if h['code'] == code),
                        hit[0]['name'] if hit else '')
        except Exception:
            pass
        if not name:
            c2.warning(f'找不到代號 {code}。確定沒打錯的話，可以自己輸入名稱。')
        name = c2.text_input('名稱', value=name, key='_manual_pos_name')

        close = _latest_close(code) or 0.0
        score = _score_for_code(code)
        exist = get_positions_by_code(code)
        if close:
            st.caption(f'最新收盤 {_price_txt(close)} 元　分數 {score if score is not None else "算不出來"}')
        else:
            st.caption('沒有這檔的股價資料，請自己輸入買進價。')
        if exist:
            st.caption(f'這檔你手上已經有 {len(exist)} 筆。這次會另外記一筆，天數和停損價分開算。')

        with st.form(f'manual_pos_form_{code}'):
            g1, g2, g3 = st.columns(3)
            d      = g1.date_input('買進日', value=datetime.now())
            price  = g2.number_input('買進價', value=float(close) or 0.01, min_value=0.01,
                                     step=0.05, format='%.2f')
            shares = g3.number_input('股數（1 張＝1000 股）', value=1000, min_value=1, step=1)
            h1, h2 = st.columns(2)
            stop   = h1.number_input(f'停損價（買進價少 {STOP_PCT}%）',
                                     value=round((float(close) or 0.01) * (1 - STOP_PCT / 100), 2),
                                     min_value=0.0, step=0.05, format='%.2f')
            es     = h2.number_input('買進那天的分數', min_value=0, max_value=100,
                                     value=int(score) if score is not None else 0, step=1)
            note   = st.text_input('備註（可不填）', value='')
            st.caption('分數預設帶今天的。如果是前幾天買的，請改成買進那天的分數，不記得就填 0。'
                       '停損價沒有動的話，會自動照你填的買進價重算。')
            ok = st.form_submit_button('✅ 登錄', use_container_width=True)

        if ok:
            if not name:
                st.error('請輸入名稱')
                return
            ds = d.strftime('%Y-%m-%d')
            stop = _stop_for(price, stop, close or 0.01)
            add_position(code, name, ds, float(price), int(shares), float(stop),
                         entry_score=int(es) or None,
                         entry_ms=_entry_ms_now() if ds >= datetime.now().strftime('%Y-%m-%d') else None)
            if note:
                try:
                    new = get_positions_by_code(code)
                    update_position(max(new, key=lambda x: x['id'])['id'], note=note)
                except Exception:
                    pass
            st.success(f'已登錄 {code} {name}')
            st.rerun()


def _render_sell_form(hold):
    pid = st.session_state.get('_pos_exit_id')
    if not pid:
        return
    p = next((x for x in hold if x['id'] == pid), None)
    if not p:
        st.session_state.pop('_pos_exit_id', None)
        return
    cur = _latest_close(p['code']) or p['entry_price']
    flag = _position_status(p, cur)[0]
    opts = list(_EXIT_LABEL)
    with st.form(f'pos_exit_form_{pid}'):
        st.markdown(f'**記錄賣出：{p["code"]} {p["name"]}**')
        g1, g2 = st.columns(2)
        d     = g1.date_input('賣出日', value=datetime.now())
        price = g2.number_input('賣出價', value=float(cur), min_value=0.01, step=0.05, format='%.2f')
        why   = st.selectbox('為什麼賣', opts, format_func=_EXIT_LABEL.get,
                             index={'🔴': 0, '⏰': 1}.get(flag, len(opts) - 1))
        g, n, gm, nm, cost = _position_pnl(p['entry_price'], price, p['shares'])
        st.caption(f'買進 {_price_txt(p["entry_price"])} 元 × {p["shares"]:,} 股。'
                   f'以上面的賣出價計算：{"賺" if nm >= 0 else "賠"} {abs(nm):,} 元（{n:+.2f}%），'
                   f'已扣手續費和證交稅約 {cost:,.0f} 元。')
        s1, s2 = st.columns(2)
        ok     = s1.form_submit_button('✅ 確認賣出', use_container_width=True)
        cancel = s2.form_submit_button('取消', use_container_width=True)
    if ok:
        close_position(pid, d.strftime('%Y-%m-%d'), float(price), why)
        st.session_state.pop('_pos_exit_id', None)
        st.success(f'已記錄 {p["code"]} 賣出')
        st.rerun()
    if cancel:
        st.session_state.pop('_pos_exit_id', None)
        st.rerun()


def _render_edit_form():
    """修改一筆紀錄（手上的和已賣出的共用）。"""
    pid = st.session_state.get('_pos_edit_id')
    if not pid:
        return
    x = get_position(pid)
    if not x:
        st.session_state.pop('_pos_edit_id', None)
        return
    closed = x['status'] == 'closed'
    dt = lambda s: datetime.strptime(s, '%Y-%m-%d')
    with st.form(f'pos_edit_form_{pid}'):
        st.markdown(f'**修改紀錄：{x["code"]} {x["name"]}（{"已賣出" if closed else "還沒賣"}）**')
        a1, a2, a3 = st.columns(3)
        orig   = a1.date_input('買進日', value=dt(x.get('original_entry_date') or x['entry_date']))
        price  = a2.number_input('買進價', value=float(x['entry_price']), min_value=0.01,
                                 step=0.05, format='%.2f')
        shares = a3.number_input('股數', value=int(x['shares'] or 1000), min_value=1, step=1)
        b1, b2, b3 = st.columns(3)
        start = b1.date_input('10 天從哪一天開始算', value=dt(x['entry_date']))
        stop  = b2.number_input('停損價', value=float(x.get('stop_price') or 0), min_value=0.0,
                                step=0.05, format='%.2f')
        sc    = b3.number_input('買進那天的分數（0＝沒記）', value=int(x.get('entry_score') or 0),
                                min_value=0, max_value=100, step=1)
        if (x.get('renew_count') or 0) > 0:
            st.caption(f'這筆續抱過 {x["renew_count"]} 次。每按一次續抱，10 天就重新開始算，'
                       f'買進日和買進價不會變。買進日如果和券商的對帳單不同，請在這裡改正。')
        xd = xp = why = None
        if closed:
            c1, c2, c3 = st.columns(3)
            xd  = c1.date_input('賣出日', value=dt(x['exit_date']) if x.get('exit_date') else datetime.now())
            xp  = c2.number_input('賣出價', value=float(x.get('exit_price') or 0.01), min_value=0.01,
                                  step=0.05, format='%.2f')
            opts = list(_EXIT_LABEL)
            cur  = x.get('exit_reason') if x.get('exit_reason') in opts else '其他'
            why = c3.selectbox('為什麼賣', opts, format_func=_EXIT_LABEL.get, index=opts.index(cur))
            _, n, _, nm, _ = _position_pnl(price, xp, shares)
            st.caption(f'改完後：{"賺" if nm >= 0 else "賠"} {abs(nm):,} 元（{n:+.2f}%，已扣費用）')
        note = st.text_input('備註', value=x.get('note') or '')
        k1, k2, k3 = st.columns(3)
        ok     = k1.form_submit_button('✅ 儲存', use_container_width=True)
        delete = k2.form_submit_button('🗑 刪除這筆', use_container_width=True)
        cancel = k3.form_submit_button('取消', use_container_width=True)
    if ok:
        upd = dict(entry_date=start.strftime('%Y-%m-%d'),
                   original_entry_date=orig.strftime('%Y-%m-%d'),
                   entry_price=float(price), shares=int(shares), stop_price=float(stop),
                   note=note, entry_score=int(sc) or None)
        if closed:
            upd.update(exit_date=xd.strftime('%Y-%m-%d'), exit_price=float(xp), exit_reason=why)
        update_position(pid, **upd)
        recalc_position_pnl(pid)            # 損益是存起來的，改了價格一定要重算
        st.session_state.pop('_pos_edit_id', None)
        st.success('已儲存')
        st.rerun()
    if delete:
        delete_position(pid)
        st.session_state.pop('_pos_edit_id', None)
        st.warning('已刪除')
        st.rerun()
    if cancel:
        st.session_state.pop('_pos_edit_id', None)
        st.rerun()


def _render_position_manager():
    """手上的股票、賣出登錄、已賣出的成績（只有電腦版有）。"""
    from config import HOLD_DAYS
    hold = get_positions('holding')
    codes = {p['code'] for p in hold}
    st.markdown('---')
    st.markdown(f'### 📌 手上的股票　<span style="font-size:14px;color:#64748b">'
                f'（{len(codes)} 檔）</span>', unsafe_allow_html=True)
    _render_manual_add_position()

    if not hold:
        st.info('還沒有登錄任何股票。買進後，按上面的「➕ 登錄我買的股票」。')
    else:
        h = st.columns([2.0, 0.9, 1.5, 1.5, 0.9, 2.1])
        for col, t in zip(h, ('股票', '第幾天', '賺賠（扣掉費用後）', '停損價／現在', '分數', '')):
            col.caption(t)
        cost_all = val_all = net_all = 0
        for p in hold:
            cur  = _latest_close(p['code'])
            days = _trading_days_since(p['entry_date'])
            flag, fc, ftext = _position_status(p, cur)
            tr   = _position_score_trend(p['code'])
            sc   = tr['curr'] if tr else None
            c1, c2, c3, c4, c5, c6 = st.columns([2.0, 0.9, 1.5, 1.5, 0.9, 2.1])
            with c1:
                if st.button(f'{flag} {p["code"]} {p["name"]}', key=f'pos_go_{p["id"]}',
                             use_container_width=True):
                    st.session_state['current_code'] = p['code']
                    st.session_state['page'] = 'stock'
                    st.rerun()
            orig = p.get('original_entry_date') or p['entry_date']
            c2.markdown(f'<div style="padding:6px 0;font-weight:700">{days}</div>', unsafe_allow_html=True)
            if cur:
                _, n, _, nm, _ = _position_pnl(p['entry_price'], cur, p['shares'])
                cost_all += p['entry_price'] * p['shares']
                val_all  += cur * p['shares']
                net_all  += nm
                pc = '#ef4444' if nm >= 0 else '#22c55e'
                c3.markdown(f'<div style="padding:6px 0;font-size:13px;color:{pc}"><b>{n:+.1f}%</b>'
                            f'　{nm:+,} 元</div>', unsafe_allow_html=True)
            else:
                c3.markdown('<div style="padding:6px 0;color:#64748b">沒有股價</div>', unsafe_allow_html=True)
            c4.markdown(f'<div style="padding:6px 0;font-size:13px">{_price_txt(p.get("stop_price") or 0)}'
                        f'<span style="color:#64748b">　／　{_price_txt(cur) if cur else "—"}</span></div>',
                        unsafe_allow_html=True)
            c5.markdown(f'<div style="padding:6px 0;font-weight:700">{sc if sc is not None else "—"}</div>',
                        unsafe_allow_html=True)
            with c6:
                b1, b2, b3 = st.columns(3)
                if b1.button('續抱', key=f'pos_renew_{p["id"]}', use_container_width=True,
                             help=f'從今天起重新算 {HOLD_DAYS} 天'):
                    renew_position(p['id'])
                    st.rerun()
                if b2.button('賣出', key=f'pos_exit_{p["id"]}', use_container_width=True,
                             help='記錄你已經賣掉了（不會幫你下單）'):
                    st.session_state['_pos_exit_id'] = p['id']
                    st.rerun()
                if b3.button('修改', key=f'pos_edit_{p["id"]}', use_container_width=True,
                             help='改買進價、股數、停損價'):
                    st.session_state['_pos_edit_id'] = p['id']
                    st.rerun()

            # 每檔一句話：現在的狀態＋規則要做什麼
            if flag == '⏰':
                if sc is None:
                    ftext, fc = f'抱滿 {HOLD_DAYS} 天，但分數算不出來', '#94a3b8'
                elif sc >= BUY_SCORE:
                    ftext, fc = f'抱滿 {HOLD_DAYS} 天，分數 {sc}（{BUY_SCORE} 以上）→ 續抱，請按「續抱」', '#22c55e'
                else:
                    ftext, fc = f'抱滿 {HOLD_DAYS} 天，分數 {sc}（低於 {BUY_SCORE}）→ 規則是賣出', '#ef4444'
            line = f'{orig} 買進 {p["shares"]:,} 股，每股 {_price_txt(p["entry_price"])} 元'
            if orig != p['entry_date']:
                line += (f'，到今天 {_trading_days_since(orig)} 個交易日'
                         f'（續抱 {p.get("renew_count") or 0} 次，這一輪從 {p["entry_date"]} 算起）')
            if tr and tr.get('peak') is not None and sc is not None and tr['peak'] - sc >= 5:
                line += f'。最近 12 個交易日裡，分數最高 {tr["peak"]}，今天 {sc}'
            st.markdown(f'<div style="border-left:3px solid {fc};padding:2px 10px;margin:-4px 0 12px 0;'
                        f'font-size:12px;line-height:1.7"><b style="color:{fc}">{ftext}</b><br>'
                        f'<span style="color:#94a3b8">{line}</span></div>', unsafe_allow_html=True)

        if cost_all:
            m1, m2, m3 = st.columns(3)
            m1.metric('買進總共花了', f'{cost_all:,.0f} 元')
            m2.metric('現在值', f'{val_all:,.0f} 元')
            m3.metric('現在全部賣掉', f'{net_all:+,.0f} 元', delta=f'{net_all / cost_all * 100:+.1f}%',
                      delta_color='inverse')
            st.caption('賺賠都已扣掉買賣手續費和證交稅，用最新收盤價計算。紅色是賺，綠色是賠。')

        # 資金分配：規則是最多 5 檔、每檔最多總資金的 20%。
        # 工具不知道使用者的總資金，所以直接說「總資金要有多少才符合」，不假裝算得出比例。
        by = {}
        for p in hold:
            e = by.setdefault(p['code'], [p['name'], 0.0])
            e[1] += (p['entry_price'] or 0) * (p['shares'] or 0)
        code, (nm_, big) = max(by.items(), key=lambda kv: kv[1][1])
        msg = [f'{code} {nm_} 花了 {big:,.0f} 元，是最多的一檔。你的總資金要有 {big * 5:,.0f} 元以上，'
               f'它才不會超過 20%。']
        if len(codes) > 5:
            msg.insert(0, f'<b style="color:#f59e0b">你手上有 {len(codes)} 檔，規則最多 5 檔。</b>')
        st.markdown('<div style="font-size:13px;color:#cbd5e1;line-height:1.8;margin:8px 0">'
                    '<b>每檔買多少：</b>規則是最多 5 檔，每檔最多用總資金的 20%。<br>'
                    + '<br>'.join(msg) + '</div>', unsafe_allow_html=True)

    _render_sell_form(hold)
    _render_edit_form()
    _render_closed_results()


def _render_closed_results():
    """已賣出的成績。"""
    closed = [p for p in get_positions('closed') if p.get('exit_price')]
    st.markdown('---')
    st.markdown('### 📒 已經賣掉的')
    if not closed:
        st.info('還沒有賣出紀錄。')
        return

    def _net(p):
        _, n, _, nm, _ = _position_pnl(p['entry_price'], p['exit_price'], p['shares'])
        return n, nm

    def _sum(rows):
        ns = [_net(p) for p in rows]
        return len(rows), sum(1 for n, _ in ns if n > 0), sum(n for n, _ in ns) / len(ns), sum(m for _, m in ns)

    n, win, avg, total = _sum(closed)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric('賣出', f'{n} 筆')
    m2.metric('賺錢的', f'{win} 筆')
    m3.metric('平均每筆', f'{avg:+.1f}%')
    m4.metric('加起來', f'{total:+,.0f} 元')
    st.caption(f'都已扣掉手續費和證交稅。對照：同一套規則用 {STAT_PERIOD}的資料跑，每 100 筆約 '
               f'{TRACK["win"]} 筆賺錢、{100 - TRACK["win"]} 筆賠錢，平均每筆 {TRACK["avg"]:+.1f}%。'
               + (f'你只有 {n} 筆，還看不出和這個數字有沒有差別。' if n < 30 else ''))

    def _group(title, groups):
        st.markdown(f'**{title}**')
        for label, rows in groups:
            if not rows:
                continue
            k, w, a, _ = _sum(rows)
            c = '#ef4444' if a >= 0 else '#22c55e'
            st.markdown(f'<div style="font-size:13px;margin:3px 0;color:#cbd5e1">{label}：{k} 筆，'
                        f'{w} 筆賺錢，平均 <b style="color:{c}">{a:+.1f}%</b></div>',
                        unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        why = {}
        for p in closed:
            why.setdefault(_EXIT_LABEL.get(p.get('exit_reason'), '沒有填原因'), []).append(p)
        _group('照賣出原因分', sorted(why.items(), key=lambda kv: -len(kv[1])))
    with g2:
        es = lambda p: p.get('entry_score') or 0
        _group('照買進時的分數分', [
            ('75 分以上', [p for p in closed if es(p) >= 75]),
            ('70～74 分', [p for p in closed if 70 <= es(p) < 75]),
            ('65～69 分', [p for p in closed if 65 <= es(p) < 70]),
            ('不到 65 分', [p for p in closed if 0 < es(p) < 65]),
            ('沒有記分數', [p for p in closed if not es(p)])])

    with st.expander(f'每一筆的明細（{n} 筆）'):
        for p in closed[:100]:
            pct, nm = _net(p)
            c = '#ef4444' if nm >= 0 else '#22c55e'
            d1, d2, d3, d4 = st.columns([1.8, 3.6, 1.7, 0.8])
            d1.markdown(f'<div style="font-size:13px;font-weight:600">{p["code"]} {p["name"]}</div>',
                        unsafe_allow_html=True)
            d2.markdown(f'<div style="font-size:12px;color:#94a3b8">'
                        f'{p.get("original_entry_date") or p["entry_date"]} 買 {_price_txt(p["entry_price"])}'
                        f'　→　{p["exit_date"]} 賣 {_price_txt(p["exit_price"])}　{p["shares"]:,} 股'
                        f'<br>{_EXIT_LABEL.get(p.get("exit_reason"), "沒有填原因")}'
                        f'{"　買進時 " + str(p["entry_score"]) + " 分" if p.get("entry_score") else ""}</div>',
                        unsafe_allow_html=True)
            d3.markdown(f'<div style="font-size:13px;color:{c}"><b>{pct:+.1f}%</b>　{nm:+,} 元</div>',
                        unsafe_allow_html=True)
            if d4.button('修改', key=f'hist_edit_{p["id"]}', use_container_width=True):
                st.session_state['_pos_edit_id'] = p['id']
                st.rerun()


def _watchlist_scores(watchlist):
    """自選股的分數（和側邊欄共用同一份快取）。算不出來的記 0。"""
    cache = dict(st.session_state.get('_wl_scores', {}))
    need = [w for w in watchlist if w['code'] not in cache]
    if need:
        with st.spinner(f'計算分數中（{len(need)} 檔）...'):
            for w in need:
                try:
                    p, f, c, own = _load_for_score(w['code'])
                    r = full_score(p, f, c[-65:], _ownership_for_score(own))
                    cache[w['code']] = r['total_score'] if r else 0
                except Exception:
                    cache[w['code']] = 0
        st.session_state['_wl_scores'] = cache
    return cache


def _watchlist_check(watchlist):
    """回傳 (自選股資料的最新日期, 每股獲利抓錯的檔數)。"""
    ck = f'_wl_check_{st.session_state.get("_wl_scores_upd_at", "")}_{len(watchlist)}'
    if ck in st.session_state:
        return st.session_state[ck]
    date, bad = '', 0
    for w in watchlist:
        try:
            if IS_LOCAL:
                p, f = get_prices(w['code'], days=1), get_fundamentals(w['code'], days=1)
            else:
                p, f = _read_stock_json(w['code'])[:2]
            date = max(date, p[-1]['date'] if p else '')
            bad += _eps_broken(f[-1] if f else None)
        except Exception:
            continue
    st.session_state[ck] = (date, bad)
    return date, bad


def _render_buy_form(code):
    """按「登錄」之後的表單。"""
    name  = st.session_state.get('_pos_add_name', '')
    close = _latest_close(code) or 0.01
    exist = get_positions_by_code(code)
    with st.form(f'pos_add_form_{code}'):
        st.markdown(f'**登錄買進：{code} {name}**')
        if exist:
            st.caption(f'這檔你手上已經有 {len(exist)} 筆。這次會另外記一筆，天數和停損價分開算。')
        f1, f2, f3 = st.columns(3)
        d      = f1.date_input('買進日', value=datetime.now())
        price  = f2.number_input('買進價', value=float(close), min_value=0.01, step=0.05, format='%.2f')
        shares = f3.number_input('股數（1 張＝1000 股）', value=1000, min_value=1, step=1)
        stop   = st.number_input(f'停損價（買進價少 {STOP_PCT}%）',
                                 value=round(float(close) * (1 - STOP_PCT / 100), 2),
                                 min_value=0.0, step=0.05, format='%.2f')
        st.caption(f'以預設的 1,000 股計算：要花 {close * 1000:,.0f} 元；'
                   f'跌到停損價時少 {close * 1000 * STOP_PCT / 100:,.0f} 元。'
                   f'停損價沒有動的話，會自動照你填的買進價重算。')
        s1, s2 = st.columns(2)
        ok     = s1.form_submit_button('✅ 登錄', use_container_width=True)
        cancel = s2.form_submit_button('取消', use_container_width=True)
    if ok:
        stop = _stop_for(price, stop, close)
        add_position(code, name, d.strftime('%Y-%m-%d'), float(price), int(shares), float(stop),
                     entry_score=st.session_state.get('_pos_add_score'), entry_ms=_entry_ms_now())
    if ok or cancel:
        for k in ('_pos_add_code', '_pos_add_name', '_pos_add_score'):
            st.session_state.pop(k, None)
        st.rerun()


def render_strategy():
    st.markdown('## 📋 投資策略')
    _rule_box()

    # ── 今天可以買什麼 ──
    st.markdown('### 🎯 今天達到 65 分的自選股')
    watchlist = get_watchlist()
    if not watchlist:
        st.info('自選股是空的，請先從左邊搜尋並加入。')
    else:
        score = _watchlist_scores(watchlist)
        rows = sorted(((w, score.get(w['code'], 0)) for w in watchlist), key=lambda x: -x[1])
        ok   = [(w, s) for w, s in rows if s >= BUY_SCORE]
        rest = [(w, s) for w, s in rows if s < BUY_SCORE]
        date, bad = _watchlist_check(watchlist)
        if bad >= 5:
            st.warning(f'有 {bad} 檔的每股獲利今天抓成 0 元，是錯的，這些股票的分數最多少算 7 分，'
                       f'所以有些該達到 {BUY_SCORE} 分的沒有列在下面。' + (EPS_FIX_HINT if IS_LOCAL else ''))
        st.caption(f'分數用 {date or "—"} 的收盤資料計算。'
                   f'{len(watchlist)} 檔自選股裡，{len(ok)} 檔達到 {BUY_SCORE} 分。')
        if not ok:
            st.info(f'今天沒有任何一檔達到 {BUY_SCORE} 分，照規則今天不買。')
        else:
            widths = [2.0, 0.7, 1.0, 1.0, 1.3, 1.1, 0.8]
            for col, t in zip(st.columns(widths),
                              ('股票', '分數', '收盤價', '停損價', '平常一天漲跌', '標籤', '')):
                col.caption(t)
            held = {}
            if IS_LOCAL:
                for p in get_positions('holding'):
                    held[p['code']] = held.get(p['code'], 0) + 1
            cell = lambda t, extra='': f'<div style="padding:6px 0;font-size:13px;{extra}">{t}</div>'
            for w, s in ok:
                try:
                    p = get_prices(w['code'], days=30) if IS_LOCAL else _read_stock_json(w['code'])[0][-30:]
                except Exception:
                    p = []
                close = p[-1]['close'] if p else None
                mv = _usual_move(p)
                c = st.columns(widths)
                if c[0].button(f'{w["code"]} {w["name"]}', key=f'strat_q_{w["code"]}',
                               use_container_width=True):
                    st.session_state['current_code'] = w['code']
                    st.session_state['page'] = 'stock'
                    st.rerun()
                c[1].markdown(cell(s, 'font-weight:800'), unsafe_allow_html=True)
                c[2].markdown(cell(_price_txt(close) if close else '—'), unsafe_allow_html=True)
                c[3].markdown(cell(_price_txt(close * (1 - STOP_PCT / 100)) if close else '—',
                                   'color:#ef4444'), unsafe_allow_html=True)
                c[4].markdown(cell(f'{mv:.1f}%' if mv else '—'), unsafe_allow_html=True)
                c[5].markdown(cell('、'.join(w.get('tags', [])) or '—', 'color:#64748b'),
                              unsafe_allow_html=True)
                if IS_LOCAL:
                    n = held.get(w['code'], 0)
                    if c[6].button(f'已有{n}筆' if n else '登錄', key=f'strat_add_{w["code"]}',
                                   help='買進後按這裡記錄（不會幫你下單）', use_container_width=True):
                        st.session_state['_pos_add_code']  = w['code']
                        st.session_state['_pos_add_name']  = w['name']
                        st.session_state['_pos_add_score'] = s
                        st.rerun()
            st.caption(f'停損價是用今天收盤價少 {STOP_PCT}% 算的，實際要用你自己的成交價來算。'
                       f'「平常一天漲跌」是最近 20 天平均每天漲或跌多少。')
            st.markdown('**買進當天，就在券商 App 設好停損單。** 這個工具收盤後才更新，'
                        '盤中跌破停損價時不會通知你。')
            if IS_LOCAL and st.session_state.get('_pos_add_code'):
                _render_buy_form(st.session_state['_pos_add_code'])

        if rest:
            with st.expander(f'還沒到 {BUY_SCORE} 分的（{len(rest)} 檔）'):
                for w, s in rest:
                    c1, c2 = st.columns([3, 2])
                    if c1.button(f'{w["code"]} {w["name"]}', key=f'strat_ob_{w["code"]}',
                                 use_container_width=True):
                        st.session_state['current_code'] = w['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                    c2.markdown(f'<div style="padding:6px 0;color:#94a3b8">'
                                f'{f"{s} 分，差 {BUY_SCORE - s} 分" if s else "分數算不出來"}</div>',
                                unsafe_allow_html=True)

    if IS_LOCAL:
        _render_position_manager()

    # ── 這套規則過去的成績 ──
    st.markdown('---')
    st.markdown('### 📖 這套規則過去的成績')
    T = TRACK
    st.markdown(
        f'用 {STAT_PERIOD}的實際股價，從 100 萬開始照規則買賣：\n\n'
        f'| 做法 | 100 萬變成 | 中間最慘少了 |\n|---|---|---|\n'
        f'| 達到 65 分就買，超過 5 檔時隨便挑（試 200 次，取中間那一次） | {T["tool"]} 萬 | {T["tool_drop"]}% |\n'
        f'| 達到 65 分就買，超過 5 檔時挑分數最高的 | {T["best"]} 萬 | {T["best_drop"]}% |\n'
        f'| 買 0050 放著不動 | {T["etf"]} 萬 | {T["etf_drop"]}% |')
    st.caption(f'從全部上市股票裡挑（不是只挑自選股），股利和交易費用都算進去了。'
               f'隨便挑的 200 次裡，運氣差的 10 次剩不到 {T["lo"]} 萬，運氣好的 10 次超過 {T["hi"]} 萬，'
               f'只有 {T["beat"]} 次贏過 0050。這是過去的結果，不代表以後也會一樣。')


# ── 今天總整理（打開程式的第一頁，2026-12-23）────────────────
def _after_drop_text(loss_pct):
    """目前賠 loss_pct%（正數）時，過去跌到差不多幅度、沒有賣的人一年後怎麼樣。跌不到 10% 回傳空字串。"""
    hit = [r for r in AFTER_DROP if loss_pct >= r[0]]
    if not hit:
        return ''
    x, back, more, beat = hit[-1]
    return (f'過去跌了 {x}% 還沒賣的，每 100 次裡：一年內回到買進價的有 {back} 次，'
            f'中間又再跌 10% 以上的有 {more} 次，一年後贏過改買 0050 的有 {beat} 次。')


def _todo_lines(hold):
    """手上股票照規則今天要做的事。回傳 (要賣的, 要按續抱的, 快到停損價的, 不用動的)，各是 [(持股, 說明)]。"""
    sell, renew, near, keep = [], [], [], []
    for p in hold:
        flag, _, text = _position_status(p, _latest_close(p['code']))
        if flag == '🔴':
            sell.append((p, text.replace('，規則是賣出', '')))
        elif flag == '⏰':
            sc = _score_for_code(p['code'])
            if sc is not None and sc >= BUY_SCORE:
                renew.append((p, f'抱滿 {HOLD_DAYS_TXT} 天，分數 {sc}'))
            elif sc is not None:
                sell.append((p, f'抱滿 {HOLD_DAYS_TXT} 天，分數 {sc}，低於 {BUY_SCORE}'))
            else:
                near.append((p, f'抱滿 {HOLD_DAYS_TXT} 天，但分數算不出來'))
        elif flag == '⚠️':
            near.append((p, text))
        else:
            keep.append((p, text))
    return sell, renew, near, keep


def render_today():
    st.markdown('## 🏠 今天總整理')
    tpx = get_prices('TAIEX', days=400)
    if len(tpx) < 2:
        st.warning('還沒有資料，請先按左邊的「🔄 手動更新資料」。' if IS_LOCAL else '還沒有資料。')
        return
    f = _market_facts(tpx)
    st.caption(f'用 {f["date"]} 的收盤資料整理。')

    can_see = IS_LOCAL or bool(st.session_state.get('_pos_unlocked'))
    hold = get_positions('holding') if can_see else []
    watch = get_watchlist()
    score = _watchlist_scores(watch) if watch else {}
    ok = sorted(((w, score.get(w['code'], 0)) for w in watch if score.get(w['code'], 0) >= BUY_SCORE),
                key=lambda x: -x[1])
    held = {p['code'] for p in hold}
    ok_new = [x for x in ok if x[0]['code'] not in held]
    sell, renew, near, keep = _todo_lines(hold)
    room = max(0, 5 - len(held - {p['code'] for p, _ in sell}))
    names = lambda xs: '、'.join(f'{p["name"]}（{t}）' for p, t in xs)

    # ── 1. 今天要做的事 ──
    li = []
    if not can_see:
        li.append('🔒 <b>手上的股票：</b>在左邊「我的股票」輸入密碼後，這裡才會列出來。')
    elif not hold:
        li.append('📌 <b>手上的股票：</b>沒有登錄任何股票。')
    if sell:
        li.append(f'🔴 <b>賣出 {len(sell)} 檔：</b>{names(sell)}')
    if renew:
        li.append(f'🟢 <b>續抱 {len(renew)} 檔：</b>{names(renew)}。到「📋 投資策略」頁按「續抱」')
    if near:
        li.append(f'⚠️ <b>快到停損價或要自己看的 {len(near)} 檔：</b>{names(near)}')
    if keep:
        li.append(f'⚪ <b>不用動 {len(keep)} 檔：</b>{"、".join(p["name"] for p, _ in keep)}')
    if not ok_new:
        li.append(f'🎯 <b>今天不買：</b>自選股裡沒有{"新的" if ok else ""}股票達到 {BUY_SCORE} 分。')
    elif can_see and not room:
        li.append(f'🎯 <b>今天不買：</b>有 {len(ok_new)} 檔達到 {BUY_SCORE} 分，但手上已經滿 5 檔。')
    else:
        li.append(f'🎯 <b>可以買：</b>有 {len(ok_new)} 檔達到 {BUY_SCORE} 分'
                  + (f'；規則最多 5 檔，{"賣掉上面那些之後" if sell else "現在"}還能買 {room} 檔。'
                     if can_see else '；規則是手上最多 5 檔。'))
    li.append(f'📊 <b>大盤：</b>{_md(f["date"])} 收 {f["close"]:,.0f} 點，'
              f'比 {_md(f["prev_date"])} {"漲" if f["chg"] >= 0 else "跌"} {abs(f["chg_pct"]):.2f}%。'
              f'大盤漲跌不影響上面的規則。')
    st.markdown('<div style="background:#101520;border-left:4px solid #38bdf8;border-radius:6px;'
                'padding:12px 16px;margin:4px 0 16px 0;font-size:15px;line-height:2;color:#e2e8f0">'
                '<b style="color:#38bdf8">照規則，今天要做的事</b><br>' + '<br>'.join(li) + '</div>',
                unsafe_allow_html=True)

    # ── 2. 手上的股票 ──
    if hold:
        st.markdown('### 📌 手上的股票')
        act = {**{p['id']: ('賣出', '#ef4444', t) for p, t in sell},
               **{p['id']: ('續抱', '#22c55e', t) for p, t in renew},
               **{p['id']: ('看一下', '#f59e0b', t) for p, t in near},
               **{p['id']: ('不用動', '#94a3b8', t) for p, t in keep}}
        total = 0
        for p in hold:
            cur = _latest_close(p['code'])
            a, c, t = act[p['id']]
            c1, c2 = st.columns([1.3, 5])
            if c1.button(f'{p["code"]} {p["name"]}', key=f'td_pos_{p["id"]}', use_container_width=True):
                st.session_state['current_code'] = p['code']
                st.session_state['page'] = 'stock'
                st.rerun()
            if not cur:
                c2.markdown('沒有股價，算不出賺賠。')
                continue
            _, n, _, nm, _ = _position_pnl(p['entry_price'], cur, p['shares'])
            total += nm
            drop = _after_drop_text((1 - cur / p['entry_price']) * 100)
            c2.markdown(
                f'<div style="font-size:14px;line-height:1.8;margin-bottom:10px">'
                f'<b style="color:{c}">規則：{a}</b>　<span style="color:#94a3b8">{t}</span><br>'
                f'現在賣掉{"賺" if nm >= 0 else "賠"} <b style="color:{"#ef4444" if nm >= 0 else "#22c55e"}">'
                f'{abs(nm):,} 元（{n:+.1f}%）</b>　'
                f'<span style="color:#94a3b8">買進價 {_price_txt(p["entry_price"])}、現在 {_price_txt(cur)}、'
                f'停損價 {_price_txt(p.get("stop_price") or 0)}</span>'
                + (f'<br><span style="color:#94a3b8;font-size:13px">{drop}</span>' if drop else '')
                + '</div>', unsafe_allow_html=True)
        if len(hold) > 1:
            st.caption(f'全部加起來，現在賣掉{"賺" if total >= 0 else "賠"} {abs(total):,} 元（已扣手續費和證交稅）。')

    # ── 3. 買一次，過去的結果是多少錢 ──
    st.markdown('### 💰 照規則買一次，過去是賺還是賠')
    amt = st.number_input('每一檔打算花多少錢（元）', min_value=1000, max_value=100_000_000,
                          value=100_000, step=10_000, key='_today_amt')
    E = EXPECT
    unit = 100 if amt >= 50_000 else 1
    m = lambda pct: f'{int(amt * abs(pct) / 100 / unit + 0.5) * unit:,} 元'
    _fact_row([
        ('每買 100 次', f'賺 {E["win"]} 次、賠 {100 - E["win"]} 次', f'平均抱 {E["days"]} 個交易日'),
        ('賺的那幾次，平均', f'賺 {m(E["gain"])}', f'運氣最好的 5%：賺 {m(E["good"])} 以上', '#ef4444'),
        ('賠的那幾次，平均', f'賠 {m(E["loss"])}', f'運氣最差的 5%：賠 {m(E["bad"])} 以上', '#22c55e'),
        ('全部平均，每次', f'{"賺" if E["avg"] >= 0 else "賠"} {m(E["avg"])}',
         f'同樣的錢、同樣天數買 0050：平均賺 {m(E["etf"])}'),
    ])
    st.caption(f'用 {STAT_PERIOD}的實際股價照規則買賣 {E["n"]:,} 次，手續費和證交稅都扣了。'
               f'這是過去的結果，不是預測這一次會賺還是賠。')

    # ── 4. 可以買的 ──
    if ok_new:
        st.markdown(f'### 🎯 達到 {BUY_SCORE} 分的股票（{len(ok_new)} 檔）')
        widths = [2.0, 0.7, 1.0, 1.1, 1.0, 1.5]
        for col, t in zip(st.columns(widths), ('股票', '分數', '收盤價', '大約買幾股', '停損價', '跌到停損價會賠')):
            col.caption(t)
        cell = lambda t, extra='': f'<div style="padding:6px 0;font-size:14px;{extra}">{t}</div>'
        for w, sc in ok_new[:10]:
            close = _latest_close(w['code'])
            c = st.columns(widths)
            if c[0].button(f'{w["code"]} {w["name"]}', key=f'td_buy_{w["code"]}', use_container_width=True):
                st.session_state['current_code'] = w['code']
                st.session_state['page'] = 'stock'
                st.rerun()
            c[1].markdown(cell(sc, 'font-weight:800'), unsafe_allow_html=True)
            if not close:
                c[2].markdown(cell('—'), unsafe_allow_html=True)
                continue
            n = int(amt // close)
            stop = close * (1 - STOP_PCT / 100)
            c[2].markdown(cell(_price_txt(close)), unsafe_allow_html=True)
            c[3].markdown(cell(f'{n:,} 股' if n else '錢不夠買 1 股'), unsafe_allow_html=True)
            c[4].markdown(cell(_price_txt(stop), 'color:#f59e0b'), unsafe_allow_html=True)
            c[5].markdown(cell(f'{abs(_position_pnl(close, stop, n)[3]):,} 元' if n else '—'), unsafe_allow_html=True)
        more = f'還有 {len(ok_new) - 10} 檔沒列出來，在「📋 投資策略」頁。' if len(ok_new) > 10 else ''
        st.caption(f'照分數由高到低排。{more}過去的資料裡，看不出分數越高後來就賺越多，'
                   f'不用一定挑最高分的。買進和賣出的登錄在「📋 投資策略」頁。')

    # ── 5. 大盤 ──
    st.markdown('### 📊 大盤現在在哪裡')
    side = lambda name, x: f'{name}的{"上面" if x[1] else "下面"}' if x else ''
    lo, hi = MOVE_RANGE[1][3], MOVE_RANGE[1][4]
    _bullets([
        f'比近一年最高點（{f["top_date"]} 的 {f["top"]:,.0f}）低 {abs(f["from_top"]):.1f}%。'
        if f['from_top'] < -0.005 else '今天的收盤是近一年最高。',
        '現在在' + '、'.join(t for t in (side('季線', f['q']), side('年線', f['y'])) if t) + '。'
        if f['q'] or f['y'] else '',
        f'過去十次有九次，一個月後會落在 {f["close"] * (1 + lo / 100):,.0f} ～ '
        f'{f["close"] * (1 + hi / 100):,.0f} 點（{lo:+.1f}% ～ {hi:+.1f}%）。範圍很大，'
        f'因為沒有方法能事先知道會往哪邊走。',
    ])


# ── 主程式 ──────────────────────────────
def main():
    st.session_state.setdefault('page', 'today')      # 打開程式先看總整理
    render_sidebar()

    page = st.session_state.get('page', 'stock')

    # 今天總整理
    if page == 'today':
        render_today()
        return

    # 大盤分析頁
    if page == 'market':
        render_market()
        return

    # 排行榜頁
    if page == 'ranking':
        render_ranking()
        return

    # 投資策略頁
    if page == 'strategy':
        render_strategy()
        return

    # 市場追蹤頁
    if page == 'market_tracker':
        render_market_tracker()
        return

    # 主題輪動頁
    if page == 'theme_rotation':
        render_theme_rotation()
        return

    # 類股資金流向頁（2026-10-04 新增）
    if page == 'sector_flow':
        render_sector_flow()
        return

    # 程式說明頁
    if page == 'doc':
        render_doc()
        return

    if 'current_code' not in st.session_state:
        st.markdown('## 📈 台股投資分析工具')
        st.info('請從左邊搜尋股票，或點一檔自選股。')
        return

    code = st.session_state['current_code']

    # 抓取資料（雲端直接讀 JSON，確保與左側評分來源一致）
    if not IS_LOCAL:
        _p_json, _f_json, _c_json, _own_json = _read_stock_json(code)
        prices     = _p_json
        fund_data  = _f_json
        chips_all  = _c_json                                     # 完整籌碼（評分歷史用）
        chips_list = _c_json[-65:] if len(_c_json) > 65 else _c_json
        _stock_ownership_json = _own_json   # 後面 render_score 用
    else:
        prices     = get_prices(code, days=400)
        fund_data  = get_fundamentals(code, days=400)
        chips_all  = get_chips(code, days=200)                   # 完整籌碼（評分歷史用）
        chips_list = chips_all[-65:] if len(chips_all) > 65 else chips_all
        _stock_ownership_json = None        # 本機從 DB 讀，見下方

    # 價格或籌碼歷史不足時自動補抓（每支股票每次 session 只試一次，避免無限循環）
    need_price = len(prices) < 60
    need_chips = len(chips_list) < 20
    fetch_key  = f'_fetched_{code}'

    if IS_LOCAL and (need_price or need_chips) and not st.session_state.get(fetch_key):
        st.session_state[fetch_key] = True
        with st.status(f'第一次看 {code}，正在抓以前的資料…', expanded=True) as _st:
            if need_price:
                st.write('抓以前的股價（約 10 秒）…')
                try:
                    from fetcher import fetch_history_auto
                    fetch_history_auto(code, months=15)
                    st.write('✅ 股價抓好了')
                except Exception as _e:
                    st.write(f'⚠️ 股價沒抓到：{_e}')

            # 上櫃股基本面由 TWSE BWIBBU_ALL 無法覆蓋，改用 yfinance 補抓
            fund_check = get_fundamentals(code, days=400)
            if not fund_check:
                from database import get_conn as _gc2
                _mkt2 = (_gc2().execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
                _gc2().close()
                if _mkt2 == 'TPEx':
                    st.write('抓本益比和殖利率…')
                    try:
                        from fetcher import fetch_fundamentals_tpex
                        fetch_fundamentals_tpex(code)
                        st.write('✅ 抓好了')
                    except Exception as _e:
                        st.write(f'⚠️ 本益比和殖利率沒抓到：{_e}')

            if need_chips:
                # 上櫃股（TPEx）T86 API 無資料，跳過籌碼歷史補抓
                from database import get_conn as _gc
                _mkt = (_gc().execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
                _gc().close()
                if _mkt == 'TPEx':
                    st.write('上櫃股票沒有法人買賣資料。')
                else:
                    st.write('抓以前的法人買賣（約 30 秒）…')
                    try:
                        from fetcher import fetch_chips_history
                        n = fetch_chips_history(code, months=3)
                        st.write(f'✅ 法人買賣抓好了（{n} 筆）')
                    except Exception as _e:
                        st.write(f'⚠️ 法人買賣沒抓到：{_e}')

            _st.update(label='資料抓好了', state='complete')

        prices     = get_prices(code, days=400)
        fund_data  = get_fundamentals(code, days=400)
        chips_list = get_chips(code, days=65)
    elif not IS_LOCAL and (need_price or need_chips):
        st.info('雲端沒有這檔的完整資料。請在電腦上打開這檔，再按「🚀 更新並同步到雲端」。')

    if not prices:
        st.warning(f'沒有 {code} 的資料，請確認代號有沒有打錯。')
        return

    # 取得股票名稱
    from database import search_stock
    results = search_stock(code)
    name = results[0]['name'] if results else code

    # 計算評分（外資持股比率：雲端從 JSON，本機從 DB）
    if not IS_LOCAL:
        _own = _stock_ownership_json
    else:
        _own = get_ownership(code)
    _foreign_pct = round(_own['foreign_pct'], 1) if _own else 52
    ownership = {
        'foreign':  _foreign_pct,
        'trust':    5,                          # 投信：暫無每日持股%資料，預設估算
        'dealer':   2,                          # 自營：暫無每日持股%資料，預設估算
        'director': 12,                         # 董監：季報資料，暫用估算
        'retail':   max(0, 100 - _foreign_pct - 5 - 2 - 12),
    }
    result = full_score(prices, fund_data, chips_list, ownership)

    if not result:
        st.error('算不出分數。')
        return

    # 股票標題
    close = result['close']
    grade = result['grade']
    # 查詢市場別
    from database import get_conn as _gc_hdr
    _conn_hdr = _gc_hdr()
    _mkt_hdr = (_conn_hdr.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
    _conn_hdr.close()
    _mkt_label = '上市股票' if _mkt_hdr == 'TWSE' else '上櫃股票' if _mkt_hdr == 'TPEx' else ''

    st.markdown(f'## {name}（{code}）　{close} 元　{result["total_score"]} 分')
    st.caption(f'{_mkt_label}　｜　{prices[-1]["date"]} 收盤　｜　{grade}')

    # 七個頁籤
    tabs = st.tabs(['📊 股價', '💰 獲利與配息', '📈 和過去比',
                    '🏦 法人與融資', '⭐ 分數', '📝 筆記', '📤 複製給 AI'])

    with tabs[0]:
        render_technical(result, name)
    with tabs[1]:
        render_fundamental(result, code, name)
    with tabs[2]:
        render_valuation(result, code, name, fund_data)
    with tabs[3]:
        from database import get_conn as _gc_tab
        _conn_tab = _gc_tab()
        _mkt_tab = (_conn_tab.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
        _conn_tab.close()
        render_chips(result, code, name, chips_list, market=_mkt_tab, ownership_override=_own, prices=prices)
    with tabs[4]:
        render_score(result, code, name,
                     prices=prices, fund_data=fund_data,
                     chips_all=chips_all, ownership=ownership)
    with tabs[5]:
        render_notes(result, code, name)
    with tabs[6]:
        render_export(result, code, name, chips_list, fund_data=fund_data, prices=prices)

if __name__ == '__main__':
    main()
