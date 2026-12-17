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

from config import VERSION, VERSION_DATE, IS_LOCAL, WEIGHT_FUNDAMENTAL, WEIGHT_TECHNICAL, WEIGHT_CHIPS
from database import (init_db, get_prices, get_fundamentals, get_chips,
                      get_watchlist, add_watchlist, remove_watchlist,
                      update_watchlist_tag, search_stock, get_notes,
                      save_note, update_user_note, delete_note, get_last_update,
                      get_etf_holders, get_etf_last_update, get_ownership,
                      get_t86_ranking, get_t86_ranking_bottom, get_t86_last_date,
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


def _hold_days_label(pos):
    """
    回傳 (本輪天數, 顯示文字)。續抱過的部位額外標出「累計」天數。

    ⚠️ 為什麼要兩個數字（陷阱47）：`entry_date` 是**本輪**起算日，續抱時會被重設；
    `original_entry_date` 才是最初買進那天。只看前者，一檔續抱三次、實際抱了
    六週的部位會顯示「第 3 天」，嚴重低估實際曝險時間。
    """
    _cur = _trading_days_since(pos['entry_date'])
    _orig = pos.get('original_entry_date')
    _rc = pos.get('renew_count') or 0
    if _orig and _orig != pos['entry_date']:
        _tot = _trading_days_since(_orig)
        return _cur, f'第{_cur}天（續抱{_rc}次，累計{_tot}天）'
    return _cur, f'第{_cur}天'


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


def _market_state():
    """
    回傳 `(ms, net, data_date, stale)` —— session_state 裡的大盤評分，**以及它算自哪一天的資料**。

    ⚠️ 為什麼需要這個（2026-09-12 新增，陷阱46）：
    `_market_ms` / `_market_net` **整個程式只有 `render_market()` 會寫入**，
    也就是「你最後一次打開大盤分析頁」算出來的即時評分（S1–S11）。
    但它被四個地方讀去用：側邊欄持倉旗標、投資策略頁門檻、減碼警報、📌 進場登錄。

    舊版只檢查「有沒有值」、**不檢查「是哪一天的值」**，於是：
      - App 一直開著、今天沒進大盤分析頁 → 這四處全部拿到昨天（或更早）的分數
      - 而 📌 登錄的「進場日」預設是 `datetime.now()`（今天）→
        `entry_ms` 與 `entry_date` 可能根本不是同一天

    **實際紀錄裡已有證據**：2026-08-14 登錄的兩筆持倉，`entry_ms` 一筆 100、一筆 60
    ——同一天的大盤評分只會有一個值，代表中間重新載入過大盤分析頁。

    這是陷阱40 那條通則的漏網之魚（當時修了 `_market_score_history_v3_{date}`、
    `_score_hist_{code}_{date}`、`_wl_patterns_{date}` 三個 key，這一組沒動）。
    **本函式不改任何評分邏輯，只讓「舊值」不能無聲通過。**
    """
    _ms  = st.session_state.get('_market_ms')
    _net = st.session_state.get('_market_net')
    _d   = st.session_state.get('_market_ms_date')
    if _ms is None:
        return None, None, None, False
    _cur = _current_data_date()
    # 取不到目前資料日期時不做判斷（寧可不擋，也不要誤擋）
    _stale = bool(_cur) and (_d != _cur)
    return _ms, _net, _d, _stale


def _market_stale_note(data_date):
    """大盤評分過期時的統一提示文字。"""
    return (f'⚠️ 目前帶入的大盤評分是 **{data_date or "更早"}** 的資料，'
            f'並非最新交易日。請重新開啟「📊 大盤分析」頁讓它重算。')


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
    with st.sidebar.expander('🔒 持倉觀察（輸入密碼查看）', expanded=False):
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


def _scan_watchlist_patterns():
    """
    掃描自選股，回傳 {'consol': [(code,name),...], 'breakout': [(code,name),...]}。

    存在理由（2026-08）：大盤評分的操作建議原本寫「買點挑回檔日（量縮、不破前低）」，
    但使用者看完不知道**哪幾檔**符合，得自己一檔一檔翻。而 _check_consolidation_pattern()
    的判斷條件（站上月線＋近3日量縮＋低點不破底）其實就是那句建議的具體化，
    功能早就存在、只是沒接到看得到的地方。這個 helper 把掃描結果集中算一次，
    供大盤評分卡與投資策略頁共用。

    ⚠️ 2026-08-20 後續：那句建議本身已因回測結果被移除（見 _market_advice() 說明）。
    本函式保留，但定位改為**純狀態揭露**——backtest_entry_pattern.py 實測顯示
    🎯/🔥 對期望報酬沒有正面影響（🎯 +4.05%／🔥 +4.19%／不看型態 +4.67%），
    **不可用來排序或篩選標的**。🎯 唯一的差異是停損率較低（18% vs 33%），
    影響的是風險離散度而非期望值——與 vol20 那次的結論同一形狀。

    不影響評分、不影響進場門檻、不是進出場規則。
    快取於 session_state，key 帶 TAIEX 最新日期，資料更新後自動失效。
    """
    try:
        _wl = get_watchlist()
        if not _wl:
            return {'consol': [], 'breakout': []}

        if IS_LOCAL:
            _ref = get_prices('TAIEX', days=1)
            _rd  = _ref[-1]['date'] if _ref else 'na'
        else:
            _rd = _get_meta_version()
        _ck = f'_wl_patterns_{_rd}'
        if _ck in st.session_state:
            return st.session_state[_ck]

        _res = {'consol': [], 'breakout': []}
        for _w in _wl:
            try:
                if IS_LOCAL:
                    _p = get_prices(_w['code'], days=25)
                else:
                    _p, _, _, _ = _read_stock_json(_w['code'])
                    _p = _p[-25:] if _p else _p
                if not _p:
                    continue
                # 兩者互斥，🔥 優先（判斷順序與側邊欄旗標一致）
                if _check_volume_breakout(_p):
                    _res['breakout'].append((_w['code'], _w['name']))
                elif _check_consolidation_pattern(_p):
                    _res['consol'].append((_w['code'], _w['name']))
            except Exception:
                continue
        st.session_state[_ck] = _res
        return _res
    except Exception:
        return {'consol': [], 'breakout': []}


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


# 波動度文字標籤門檻（2026-08新增）
# 依據：backtest_stocks.py 策略C 404筆實際交易，逐筆算進場前20日波動度後三分位切點
# 低：<2.4　中：2.4~3.9　高：≥3.9
# ⚠️ 若日後重新驗證（見CLAUDE.md「波動度標示」段落），此門檻要一併更新，不要留舊數字
VOL20_LOW_CUT  = 2.4
VOL20_HIGH_CUT = 3.9

# ══════════════════════════════════════════════════════════════════════
# 🚨 策略D（大盤淨值轉空就出場）的實測結論 —— 2026-10-08
#
# 回填 2018 起的 S2/S3/S4 之後，第一次能用**真正的觸發條件**（大盤淨值 S1–S8）
# 測策略D，而不是 10/07 那個 MA60 代理。13 組規則 × 20 條配對、2018~2026：
#
#   (j) 淨值≥2「停買」=真C    全期 +142.90%　回檔 -45.48%　換手    52 次
#   (k) 淨值≥2「出清」=真D    全期  -72.65%　回檔 -76.50%　換手 1,967 次
#   (l) 淨值≥4「出清」        全期  -23.70%
#
#   配對比較（同一 seed 同一組排序）：
#     真D vs 真C         Δ報酬 -209.82%  ❌ 0/20 p<.001   Δ|回檔| +33.08%  ❌ 0/20
#     真D vs MA60代理D    Δ報酬 -137.05%  ❌ 0/20 p<.001   Δ|回檔| +39.01%  ❌ 0/20
#
# ★ 機制：**淨值≥2 是高頻閃動的訊號**（觸發 641/2129 天但不連續）。
#   決定性對照——同樣的空手時間，換手差 5 倍：
#     MA60 出清   在場內 66%　換手   396 次　純成本拖累 -31.2%
#     真D  出清   在場內 67%　換手 1,967 次　純成本拖累 **-84.3%**
#   -84.3% 幾乎解釋了全部的 -72.65%。
#
# ★ 為什麼淨值不是空頭偵測器（2026-10-08 另一份量測）：
#   `net≥2` 的觸發率在 **2022（唯一真空頭年 -22.6%）是九年最低 20.7%**、
#   在 **2026（+70% 大多頭）是九年最高 40.8%**。
#   原因：系統的「偏空」訊號大多是**過熱類**（BIAS 過高、位置偏高、融資急增），
#   那些東西在市場強勢上漲時才觸發 ⇒ 它實際上是過熱偵測器，不是空頭偵測器。
#   這與 2026-09-23 量到「大盤評分方向性輸給每天猜漲」是同一件事的兩個角度。
#
# ⇒ **UI 上的減碼警報框一律改為「這一級不構成出場理由」**，並附上這組數字。
#   刻意保留框體而非刪除：使用者已習慣那個位置有東西，突然消失更困惑；
#   留著能持續提醒「這條測過、而且是負的」。
#
# ⚠️ 引用時要一起講的限制：除權息無法調整（陷阱50）、測的是結構不含評分門檻、
#   排序鍵真隨機（不含選股效果）、樣本只有這一條歷史路徑。
# ══════════════════════════════════════════════════════════════════════
D_RETEST_FACT = ('2018~2026 實測（13 組規則 × 20 條配對）：依淨值出清，9 年報酬 -72.65%、'
                 '最大回檔 -76.50%；對照「只停買、不出場」+142.90%，'
                 '報酬與回檔兩個指標都是 0/20 更糟（p<0.001）。'
                 '主因是淨值≥2 高頻閃動，換手 1,967 次，純交易成本就吃掉 -84.3%。')
D_RETEST_WHY = ('而且淨值≥2 的觸發率，在 2022（唯一真空頭年 -22.6%）是九年最低的 20.7%、'
                '在 2026（+70% 大多頭）是九年最高的 40.8%'
                '—— 它實際上是過熱偵測器，不是空頭偵測器。')

def _vol20_label(vol20):
    """回傳 (文字, 顏色) 或 (None, None)。純敘述性標籤，不帶好壞判斷。"""
    if vol20 is None:
        return None, None
    if vol20 < VOL20_LOW_CUT:
        return '低波動', '#64748b'
    elif vol20 < VOL20_HIGH_CUT:
        return '中波動', '#64748b'
    else:
        return '高波動', '#64748b'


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

        _ck = f'_integrity_{tdays[-1]}_{days}'
        if _ck in st.session_state:
            conn.close()
            return st.session_state[_ck]

        tset = set(tdays)
        checks = [
            ('個股收盤',   "SELECT DISTINCT date FROM prices WHERE code!='TAIEX' AND date>=?"),
            ('個股籌碼',   'SELECT DISTINCT date FROM chips WHERE date>=?'),
            ('法人排行',   'SELECT DISTINCT date FROM t86_ranking WHERE date>=?'),
            ('融資融券',   'SELECT DISTINCT date FROM market_margin WHERE date>=?'),
            ('台指期法人', 'SELECT DISTINCT date FROM futures_institutional WHERE date>=?'),
            ('選擇權P/C',  'SELECT DISTINCT date FROM options_pc_ratio WHERE date>=?'),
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
                missing.append(('上櫃收盤', _tp_miss))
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


# 各表缺漏時的修復方式。2026-09-08 更新：台指期/選擇權P/C 已補上智慧補齊
# （fetcher.py，TAIFEX 的日期區間參數實測有效），按更新按鈕就會自動補；
# 大盤本益比則是 BWIBBU_ALL 的 date 參數無效，**補不回來**（陷阱44）。
_INTEGRITY_FIX = {
    '個股收盤':   '按「🔄 手動更新資料」會自動補齊',
    '法人排行':   '按「🔄 手動更新資料」會自動補齊',
    '個股籌碼':   '按「🔄 手動更新資料」會自動補齊',
    '融資融券':   '按「🔄 手動更新資料」會自動補齊',
    '台指期法人': '按「🔄 手動更新資料」會自動補齊',
    '選擇權P/C':  '按「🔄 手動更新資料」會自動補齊',
    '上櫃收盤':   '按更新補不回來（TPEx 不能指定日期）：python3 repair_tpex_missing.py --apply --all',
}
# 2026-09-09：六項全都改成「按更新就會自動補」——補齊邏輯從「MAX(date)+1」改為
# 「與 TAIEX 交易日日曆逐日比對」之後，中間的洞也抓得到了（見陷阱45）。
# 若按了更新這裡仍不消失，代表該日 API 真的沒有資料，才需要人工介入。
# 無法補回的資料表：只能靠每日更新累積，舊缺口是永久的。
# 這類項目**不列入警告框的計數**——一個永遠在示警、又無事可做的監控，
# 會讓人習慣性忽略它，反而害到真正需要處理的那些項目。
_INTEGRITY_UNFIXABLE = {
    '大盤本益比': 'TWSE BWIBBU_ALL 的 date 參數無效，舊缺口補不回來（陷阱44）。'
                  '不影響任何評分與回測（陷阱43 已查證），只會讓估值走勢圖有斷點。',
}


def _render_integrity_warning():
    """把資料完整性問題顯示在側邊欄。沒問題時完全不佔版面。"""
    if not IS_LOCAL:
        return
    rep = _data_integrity_report()
    if not rep['missing'] and not rep['dupes']:
        return

    _fixable   = [(l, m) for l, m in rep['missing'] if l not in _INTEGRITY_UNFIXABLE]
    _unfixable = [(l, m) for l, m in rep['missing'] if l in _INTEGRITY_UNFIXABLE]

    _n_miss = sum(len(m) for _, m in _fixable)
    _n_dupe = len(rep['dupes'])

    if not _n_dupe and not _n_miss:
        # 只剩補不回來的項目：用一行淡色說明帶過，不跳警告框
        if _unfixable:
            _l, _m = _unfixable[0]
            st.caption(f'ℹ️ {_l}近30日缺 {len(_m)} 天（API 限制，無法補回，不影響評分）')
        return

    _sev = '#ef4444' if rep['dupes'] else '#f59e0b'   # 資料汙染比缺資料嚴重
    _bits = []
    if _n_dupe:
        _bits.append(f'{_n_dupe} 個重複日')
    if _n_miss:
        _bits.append(f'{len(_fixable)} 表缺 {_n_miss} 天')

    st.markdown(
        f'<div style="background:#1a1505;border-left:4px solid {_sev};border-radius:6px;'
        f'padding:7px 10px;margin:6px 0;font-size:11px;color:{_sev};font-weight:700">'
        f'⚠️ 資料完整性：{"、".join(_bits)}</div>', unsafe_allow_html=True)

    with st.expander('查看資料問題明細', expanded=False):
        if rep['dupes']:
            st.markdown('**🔴 重複日（資料汙染，比缺資料嚴重）**')
            for d, mkt, same, tot in rep['dupes']:
                st.caption(f'{d}　{mkt}：{same}/{tot} 檔與前一交易日完全相同')
            st.caption('→ 執行 `python3 repair_tpex_dupes.py` 修復（見陷阱42）')
        if _fixable:
            st.markdown('**🟡 缺漏交易日**')
            for label, miss in _fixable:
                _s = '、'.join(d[5:] for d in miss[-6:])
                st.caption(f'{label}：缺 {len(miss)} 天（{_s}{"…" if len(miss) > 6 else ""}）'
                           f'　→ {_INTEGRITY_FIX.get(label, "見 CLAUDE.md 十九章")}')
        if _unfixable:
            st.markdown('**⚪ 缺漏但無法補回**')
            for label, miss in _unfixable:
                st.caption(f'{label}：缺 {len(miss)} 天　→ {_INTEGRITY_UNFIXABLE[label]}')


def _market_advice(ms):
    """
    依大盤評分回傳操作建議文字。大盤分析頁與投資策略頁共用同一份文字。

    2026-08：原本這段字串只寫在 render_market() 內，投資策略頁的評分卡只有
    「個股門檻」而沒有操作建議——但投資策略頁才是使用者實際決定要做什麼的地方。
    抽成共用函式後兩頁一致，日後改文字也不會只改一邊而漂移。

    ⚠️ 2026-08-20 修訂：移除「不追漲」「不追高」「買點挑回檔日」等**未經驗證的
    進場時點主張**。`backtest_entry_pattern.py` 實測結果（429筆基準）：
        基準（不看型態）EV +4.67% ／ 🎯量縮整理 +4.05% ／ 🔥放量突破 +4.19%
    「追漲」（🔥）並沒有比較差，勝率甚至是四組最高（51.6%）；而 🎯 的 EV 反而略低。
    原本那句話會讓使用者誤以為必須等回檔才能買、看到清單全是「—」就不敢進場。
    **這裡只保留有回測基礎的內容：個股門檻、停損單、部位大小。**

    ⚠️ 2026-09-17 再修：`<45` 那句原本寫「持股逢反彈減碼」——**那是策略D 的邏輯，
    不是正式規則**，而且沒有任何標註。正式規則是策略C：持有期間不因大盤轉弱出場，
    只有 停損／滿10日評分不足／大盤淨值+4 三種出場條件。
    這句話與綜合判斷框（陷阱48）是同一個病灶的兩個出口，一起改。
    **這四句話一律只描述「還沒進場的資金」該怎麼做，不碰已持有的部位。**
    """
    if   ms >= 70: return '大盤條件良好，個股 ≥65 分可積極進場；買進當日即掛停損單'
    elif ms >= 55: return '大盤偏多，個股門檻提高至 70 分；可正常進場，買進當日即掛停損單'
    elif ms >= 45: return '大盤中性，個股門檻提高至 75 分；輕倉試單，進場即掛停損單'
    else:          return ('大盤偏空，**暫停進場**（此句僅針對新資金）；'
                          '已持有的部位不因此出場，仍依停損單／滿10日評分／+4警報三項規則')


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
                        '🖥️ 本機版　資料每日自動更新</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div style="background:#1c2030;border-radius:6px;padding:4px 10px;'
                        'font-size:12px;color:#f59e0b;border:1px solid #f59e0b33">'
                        '☁️ 雲端版　唯讀模式</div>', unsafe_allow_html=True)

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
                st.caption(f'🕐 上次嘗試更新：{status["last_time"]}')

            # 手動更新（只抓資料，不推 GitHub）
            if st.button('🔄 手動更新資料', use_container_width=True):
                with st.status('更新資料中...', expanded=True) as _status2:
                    try:
                        from fetcher import fetch_all
                        fetch_all()
                        # 重新讀取狀態，確認是否真的拿到今日資料
                        _new_status = get_data_status()
                        if _new_status['status'] == 'ok':
                            _status2.update(label='✅ 今日收盤資料更新完成', state='complete')
                        elif _new_status['status'] == 'pending':
                            _status2.update(label=f'⏳ TWSE 尚未發布今日資料，最新為 {_new_status["data_date"]}', state='error')
                        else:
                            _status2.update(label='✅ 資料更新完成', state='complete')
                    except Exception as _e:
                        _status2.update(label=f'⚠️ 部分失敗：{_e}', state='error')
                # 清除評分快取，讓排序使用最新資料
                st.session_state.pop('_wl_scores', None)
                st.rerun()

            # 更新並同步一鍵按鈕（本機限定）
            if st.button('🚀 更新並同步到雲端', use_container_width=True):
                with st.status('更新並同步中...', expanded=True) as _status:
                    # Step 1: 抓資料
                    st.write('📥 步驟 1／2　抓取最新收盤資料...')
                    _fetch_ok = True
                    try:
                        from fetcher import fetch_all
                        fetch_all()
                        _chk = get_data_status()
                        if _chk['status'] == 'pending':
                            st.write(f'⏳ TWSE 尚未發布今日資料（最新：{_chk["data_date"]}），其他資料已更新')
                        else:
                            st.write('✅ 資料更新完成')
                    except Exception as _e:
                        st.write(f'⚠️ 抓取部分失敗：{_e}')
                        _fetch_ok = False
                    # Step 2: 同步 GitHub
                    st.write('📤 步驟 2／2　同步到 GitHub...')
                    _sync_ok = False
                    try:
                        from github_sync import sync_via_git
                        ok, msg = sync_via_git()
                        if ok:
                            st.write(f'✅ {msg}')
                            st.write('🌐 雲端版約 1 分鐘後自動更新')
                            _sync_ok = True
                        else:
                            st.error(f'❌ 同步失敗：{msg}')
                            st.warning('雲端資料**未更新**。請至終端機確認：`cd ~/台股分析工具 && git status`')
                            _sync_ok = False
                    except Exception as _e:
                        st.error(f'❌ 同步失敗：{_e}')
                        _sync_ok = False
                    _status.update(
                        label='✅ 完成！' if (_fetch_ok and _sync_ok) else '❌ 同步失敗，雲端未更新' if not _sync_ok else '⚠️ 完成（抓取部分失敗）',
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
                st.caption(f'📅 資料同步：{_meta.get("exported_at", "—")}')
            except Exception as _me:
                st.caption(f'📅 meta.json 讀取失敗：{_me}')
            try:
                _db_date = get_latest_price_date('TAIEX')
                if _db_date:
                    st.caption(f'🗄️ 價格截至：{_db_date}')
            except Exception:
                pass
            try:
                from database import get_conn as _gc
                _conn = _gc()
                _agg_date = _conn.execute(
                    'SELECT date FROM chips_market_agg ORDER BY date DESC LIMIT 1'
                ).fetchone()
                _conn.close()
                st.caption(f'📊 法人現貨截至：{_agg_date[0] if _agg_date else "無資料"}')
            except Exception as _ae:
                st.caption(f'📊 法人現貨讀取失敗：{_ae}')
            st.markdown('---')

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
            st.caption('☁️ 雲端版僅可查詢已同步的股票')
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
                st.warning('找不到符合的股票，請確認代碼是否正確')

        st.markdown('---')

        # ── 持倉觀察（本機唯讀寫；雲端唯讀，需密碼解鎖）──────────
        if IS_LOCAL or _positions_unlocked():
            _sb_hold = get_positions('holding')
            if _sb_hold:
                from config import HOLD_DAYS as _SB_HOLD_DAYS
                # 大盤評分過期時**不拿舊值判「📉 大盤轉空」**（陷阱46）。
                # 顯示一個錯的旗標，比不顯示更糟——使用者會照著它減碼。
                _sb_ms0, _sb_net, _sb_msd, _sb_stale = _market_state()
                if _sb_stale:
                    _sb_net = None
                st.markdown(f'#### 📌 持倉觀察　<span style="font-size:12px;color:#64748b">'
                            f'({len(_sb_hold)})</span>', unsafe_allow_html=True)
                if _sb_stale:
                    st.caption(f'⚠️ 大盤評分停在 {_sb_msd or "更早"}，'
                               f'已暫停「大盤轉空」旗標。請開一次大盤分析頁。')
                # 持倉成本佔比（2026-08新增）：分母＝目前所有持倉成本總和，非帳戶總資金
                _sb_total_cost = sum((p['entry_price'] or 0) * (p['shares'] or 0) for p in _sb_hold)
                for _sp in _sb_hold:
                    _sc_cur = _latest_close(_sp['code'])
                    _sd     = _trading_days_since(_sp['entry_date'])
                    # 續抱過的部位，按鈕後面補上累計天數（陷阱47）
                    _s_orig = _sp.get('original_entry_date')
                    _s_tot  = (f'／累計{_trading_days_since(_s_orig)}'
                               if _s_orig and _s_orig != _sp['entry_date'] else '')
                    _sf, _sfc, _sft = _position_status(_sp, _sc_cur, _sb_net)
                    if st.button(f'{_sf} {_sp["code"]} {_sp["name"]}　'
                                 f'第 {_sd}/{_SB_HOLD_DAYS} 天{_s_tot}',
                                 key=f'sb_pos_{_sp["id"]}', use_container_width=True):
                        st.session_state['current_code'] = _sp['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                    if _sc_cur:
                        _sg, _sn, _sgm, _snm, _s_cost = _position_pnl(_sp['entry_price'], _sc_cur,
                                                                _sp['shares'])
                        _spc = '#ef4444' if _sg >= 0 else '#22c55e'
                        _s_wt = (_sp['entry_price'] * _sp['shares'] / _sb_total_cost * 100
                                 if _sb_total_cost > 0 else 0)
                        # 評分衰退提示（2026-08）：把個股頁的「買入訊號衰退警告」搬到這裡，
                        # 避免偵測到了卻埋在個股頁而沒被看見。純資訊，不改出場規則。
                        _s_alert, _s_alert_c = _position_score_alert(
                            _position_score_trend(_sp['code']))
                        _s_alert_html = (f'<br><span style="color:{_s_alert_c}">📉 {_s_alert}</span>'
                                         if _s_alert else '')
                        st.markdown(
                            f'<div style="font-size:11px;margin:-8px 0 8px 6px;line-height:1.5">'
                            f'<span style="color:{_spc};font-weight:700">{_sg:+.2f}%</span>'
                            f'<span style="color:#64748b">（淨{_sn:+.2f}%／{_snm:+,}元）'
                            f'　佔比{_s_wt:.1f}%</span><br>'
                            f'<span style="color:#ef4444">停損 {(_sp.get("stop_price") or 0):,.2f}</span>'
                            f'<span style="color:#475569">　現 {_sc_cur:,.2f}</span>'
                            f'　<span style="color:{_sfc}">{_sft}</span>'
                            f'{_s_alert_html}</div>',
                            unsafe_allow_html=True)
                    else:
                        st.markdown(f'<div style="font-size:11px;margin:-8px 0 8px 6px;'
                                    f'color:{_sfc}">{_sft}</div>', unsafe_allow_html=True)
                if IS_LOCAL:
                    st.caption('續抱／出場操作請至「💡 投資策略」頁的持倉管理區')
                else:
                    st.caption('雲端僅供唯讀檢視，新增／編輯／出場請回本機操作')
                st.markdown('---')

        # 自選股清單
        st.markdown('#### ⭐ 自選股清單')

        if watchlist:
            # 標籤篩選
            filter_opts = ['全部', '🔥 放量', '🌀 軋空', '🎯 整理'] + TAG_LIST
            # 舊 session_state 可能存著已改名的選項（如 '🎯 型態'），清掉避免 DOM 錯誤
            if st.session_state.get('watchlist_tag_filter') not in filter_opts:
                st.session_state.pop('watchlist_tag_filter', None)
            sel_filter  = st.radio(
                '篩選', filter_opts, horizontal=True,
                key='watchlist_tag_filter', label_visibility='collapsed'
            )
            if sel_filter == '全部':
                filtered = watchlist
            elif sel_filter == '🔥 放量':
                _breakout_codes = {
                    w['code'] for w in watchlist
                    if _check_volume_breakout(get_prices(w['code'], days=25))
                }
                filtered = [w for w in watchlist if w['code'] in _breakout_codes]
            elif sel_filter == '🌀 軋空':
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
            elif sel_filter == '🎯 整理':
                _pattern_codes = {
                    w['code'] for w in watchlist
                    if _check_consolidation_pattern(get_prices(w['code'], days=25))
                }
                filtered = [w for w in watchlist if w['code'] in _pattern_codes]
            else:
                filtered = [w for w in watchlist if sel_filter in w.get('tags', [])]

            # 排序方式
            sort_mode = st.radio(
                '排序', ['加入順序', '評分高→低', '評分低→高'],
                horizontal=True, key='watchlist_sort', label_visibility='collapsed'
            )

            if sort_mode in ('評分高→低', '評分低→高'):
                _score_cache = st.session_state.get('_wl_scores', {})
                _need_calc   = [w for w in filtered if w['code'] not in _score_cache]
                if _need_calc:
                    with st.spinner(f'計算評分中（{len(_need_calc)} 支）...'):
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
                    reverse=(sort_mode == '評分高→低')
                )


            for w in filtered:
                w_tags    = w.get('tags', [])
                tag_icons = ''.join(TAG_COLOR.get(t, '⚪') for t in w_tags) or '⚪'
                _score_str = ''
                if sort_mode in ('評分高→低', '評分低→高'):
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
                    _pattern_flag = '⚡ '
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
                        f'<span style="color:#e2e8f0;font-weight:600">{_lclose:,.0f}</span> &nbsp;'
                        f'<span style="color:{_color}">{_arrow} {_lchg:+.0f} ({_lpct:+.2f}%)</span>'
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
            st.info('尚無自選股，搜尋後加入')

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
            st.caption('✏️ 新增/刪除自選股請在本機操作後同步')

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
        x=dates, y=ma5s, name='MA5',
        line=dict(color='#f59e0b', width=1),
        connectgaps=True
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=dates, y=ma20s, name='MA20',
        line=dict(color='#a78bfa', width=1),
        connectgaps=True
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=dates, y=ma60s, name='MA60',
        line=dict(color='#22c55e', width=1),
        connectgaps=True
    ), row=1, col=1)

    # 布林通道（淺灰色帶）
    if bb_upper_s and bb_lower_s and len(dates) == len(bb_upper_s):
        # 上軌（透明線，作為 fill 的頂部）
        fig.add_trace(go.Scatter(
            x=dates, y=bb_upper_s,
            name='布林上軌',
            mode='lines',
            line=dict(color='rgba(180,180,180,0.4)', width=1),
            showlegend=True
        ), row=1, col=1)
        # 下軌（填色到上軌之間）
        fig.add_trace(go.Scatter(
            x=dates, y=bb_lower_s,
            name='布林下軌',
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
def render_technical(result, name):
    ind   = result['indicators']
    close = result['close']

    # 走勢圖
    render_price_chart(ind, name)

    st.markdown('---')
    st.markdown('#### 技術指標')

    col1, col2, col3 = st.columns(3)

    # 均線
    ma5  = ind.get('ma5')
    ma20 = ind.get('ma20')
    ma60 = ind.get('ma60')
    ma_trend = ind.get('ma_trend')

    with col1:
        st.markdown('**均線狀態**')
        trend_map = {
            'bullish':  ('多頭排列 ↑', '#22c55e'),
            'bearish':  ('空頭排列 ↓', '#ef4444'),
            'sideways': ('均線糾結 →', '#f59e0b')
        }
        label, color = trend_map.get(ma_trend, ('資料不足', '#6b7280'))
        st.markdown(f'<span style="color:{color};font-weight:600">{label}</span>',
                    unsafe_allow_html=True)
        if ma5:  st.metric('MA5',  f'{ma5}元',  delta=f'{close-ma5:+.2f}' if ma5 else None)
        if ma20: st.metric('MA20', f'{ma20}元', delta=f'{close-ma20:+.2f}' if ma20 else None)
        if ma60: st.metric('MA60', f'{ma60}元', delta=f'{close-ma60:+.2f}' if ma60 else None)

        # 說明文字
        if ma_trend == 'bullish':
            st.info(f'MA5({ma5}) > MA20({ma20}) > MA60({ma60})，'
                    f'三條均線由上到下排列，代表短中長期持有者都是獲利狀態，趨勢向上。'
                    f'近3個月（65個交易日）維持多頭排列是偏正面的訊號。')
        elif ma_trend == 'bearish':
            st.warning(f'MA5({ma5}) < MA20({ma20}) < MA60({ma60})，'
                       f'均線空頭排列，代表短中長期持有者都是虧損狀態，趨勢向下，建議謹慎。')
        else:
            st.warning('均線糾結，方向不明確。建議等待均線方向確立後再操作，'
                       '通常需要觀察3個交易日以上確認趨勢。')

    with col2:
        st.markdown('**動能指標**')
        rsi = ind.get('rsi')
        k   = ind.get('k')
        d   = ind.get('d')

        if rsi:
            rsi_color = '#ef4444' if rsi > 80 else '#22c55e' if rsi < 30 else '#38bdf8'
            st.markdown(f'RSI(14)：<span style="color:{rsi_color};font-size:20px;font-weight:700">'
                        f'{rsi}</span>', unsafe_allow_html=True)
            if rsi > 80:
                # ★ 2026-10-08：補上「給誰看」的區分，並標明那句機率主張未經對照驗證。
                #   原文「回檔機率較高…可考慮減碼」有兩個問題：
                #   (a) 沒有與無條件基準並列（2026-09-01 的教訓：不設基準會把訊號都誤判為有效）
                #   (b) 沒有區分「還沒買的」與「已持有的」（陷阱48 的病根）
                st.error(f'RSI={rsi} 超過 80，已進入超買區間。'
                         f'　**尚未進場的資金：** 不建議在這個位置追買。'
                         f'　📌 **已持有的部位：不因 RSI 出場**——正式規則（策略C）的出場'
                         f'只有兩項：觸及停損單、滿 10 個交易日且評分不足。'
                         f'　⚠️ 「RSI>80 後 5 日回檔機率較高」這句話**未經對照驗證**'
                         f'（沒有與不看 RSI 的無條件回檔機率並列過），僅供參考。')
            elif rsi > 70:
                st.warning(f'RSI={rsi} 介於70～80，動能偏強但接近警戒區，需留意回檔風險。')
            elif rsi >= 40:
                st.success(f'RSI={rsi} 介於40～70，動能健康，趨勢正常，不需要特別擔心。')
            elif rsi >= 30:
                st.warning(f'RSI={rsi} 介於30～40，動能偏弱，建議觀察是否持續走跌。')
            else:
                st.success(f'RSI={rsi} 低於30，已進入超賣區間。'
                           f'歷史上此位置常出現反彈機會，但需確認其他指標配合。')

        if k and d:
            st.metric('KD', f'K={k} / D={d}')
            if k > d:
                st.success(f'K值({k})在D值({d})上方，KD黃金交叉，短期偏多。')
            else:
                st.warning(f'K值({k})在D值({d})下方，KD死亡交叉，短期偏空。')

    with col3:
        st.markdown('**量價與其他**')
        vol_ratio = ind.get('vol_ratio')
        macd_dif  = ind.get('macd_dif')
        macd_def  = ind.get('macd_def')
        macd_hist = ind.get('macd_hist')
        pos_65    = ind.get('pos_65')
        cons_days = ind.get('consecutive_days')
        cons_dir  = ind.get('consecutive_dir')

        if vol_ratio:
            vol_color = '#22c55e' if vol_ratio >= 1.5 else '#ef4444' if vol_ratio < 0.8 else '#38bdf8'
            st.markdown(f'量能比：<span style="color:{vol_color};font-size:18px;font-weight:700">'
                        f'{vol_ratio}x</span>', unsafe_allow_html=True)
            avg_vol = ind.get('avg_vol_20', 0)
            last_vol = ind.get('last_vol', 0)
            if vol_ratio >= 2.0:
                st.error(f'今日成交量（{last_vol:,}張）是近20個交易日均量（{avg_vol:,}張）的'
                         f'{vol_ratio}倍，異常放量，需特別注意方向。')
            elif vol_ratio >= 1.5:
                st.success(f'今日成交量（{last_vol:,}張）是近20個交易日均量（{avg_vol:,}張）的'
                           f'{vol_ratio}倍，明顯放量，買盤積極。')
            elif vol_ratio >= 1.0:
                st.info(f'今日成交量是近20個交易日均量的{vol_ratio}倍，溫和放量，量能正常。')
            else:
                st.warning(f'今日成交量是近20個交易日均量的{vol_ratio}倍，明顯縮量，'
                           f'市場參與意願下降。')

        if macd_dif and macd_def:
            st.metric('MACD', f'DIF={macd_dif} / DEF={macd_def}',
                      delta=f'柱={macd_hist}' if macd_hist else None)
            if macd_dif > macd_def:
                st.success('MACD多頭，DIF在DEF上方，中期趨勢偏多。')
            else:
                st.warning('MACD空頭，DIF在DEF下方，中期趨勢偏空。')

        if pos_65 is not None:
            st.metric('近3個月區間位置', f'{pos_65}%')

    # ── 區間相對位置（20日 / 65日 / 250日）──
    st.markdown('---')
    st.markdown('#### 📍 區間相對位置')

    pos_20  = ind.get('pos_20')
    pos_250 = ind.get('pos_250')
    h20  = ind.get('high_20');  l20  = ind.get('low_20')
    h250 = ind.get('high_250'); l250 = ind.get('low_250')

    def _pos_color(p):
        if p is None: return '#94a3b8'
        if p >= 80:   return '#ef4444'
        if p <= 20:   return '#22c55e'
        return '#f59e0b'

    def _pos_label(p):
        if p is None: return '—'
        if p >= 80:   return '高檔區 ⚠️'
        if p <= 20:   return '低檔區 ✅'
        return '中間段'

    pc1, pc2, pc3 = st.columns(3)
    for col, label, days, pos, hi, lo in [
        (pc1, '近1個月（20日）', 20,  pos_20,  h20,  l20),
        (pc2, '近3個月（65日）', 65,  pos_65,  ind.get('high_65'), ind.get('low_65')),
        (pc3, '近1年（250日）',  250, pos_250, h250, l250),
    ]:
        with col:
            color = _pos_color(pos)
            pct_str = f'{pos:.1f}%' if pos is not None else '—'
            col.markdown(
                f'**{label}**<br>'
                f'<span style="font-size:28px;font-weight:700;color:{color}">{pct_str}</span><br>'
                f'<span style="font-size:11px;color:#64748b">{_pos_label(pos)}</span>',
                unsafe_allow_html=True)
            if hi and lo:
                col.caption(f'高 {hi:,.2f}　低 {lo:,.2f}')

    st.caption('位置 % = (今日收盤 − 區間最低) ÷ (區間最高 − 區間最低) × 100　｜　≥80% 高檔、≤20% 低檔')

    # ── 乖離率（BIAS）────────────────────
    bias5  = ind.get('bias5')
    bias20 = ind.get('bias20')
    if bias5 is not None or bias20 is not None:
        st.markdown('#### 📐 乖離率（短線過熱/超賣）')
        bc1, bc2 = st.columns(2)

        def _bias_color(b):
            if b is None: return '#94a3b8'
            if b > 5:  return '#ef4444'
            if b > 2:  return '#f59e0b'
            if b < -5: return '#22c55e'
            if b < -2: return '#38bdf8'
            return '#94a3b8'

        def _bias_label(b):
            if b is None: return '—'
            if b > 5:  return '短線過熱，留意回測 ⚠️'
            if b > 2:  return '偏多偏貴，不追高'
            if b < -5: return '短線超賣，留意反彈 ✅'
            if b < -2: return '偏低偏便宜'
            return '正常貼線'

        with bc1:
            b5c = _bias_color(bias5)
            st.markdown(
                f'**BIAS5（vs MA5）**<br>'
                f'<span style="font-size:28px;font-weight:700;color:{b5c}">'
                f'{bias5:+.2f}%</span><br>'
                f'<span style="font-size:11px;color:#64748b">{_bias_label(bias5)}</span>',
                unsafe_allow_html=True)
        with bc2:
            b20c = _bias_color(bias20)
            st.markdown(
                f'**BIAS20（vs MA20）**<br>'
                f'<span style="font-size:28px;font-weight:700;color:{b20c}">'
                f'{bias20:+.2f}%</span><br>'
                f'<span style="font-size:11px;color:#64748b">{_bias_label(bias20)}</span>',
                unsafe_allow_html=True)
        st.caption('乖離率 = (收盤 − 均線) ÷ 均線 × 100　｜　BIAS5 > +5% 短線過熱、< -5% 超賣')

    if cons_days and cons_dir:
            dir_str = '上漲' if cons_dir == 'up' else '下跌'
            dir_color = '#ef4444' if cons_dir == 'up' else '#22c55e'
            st.markdown(f'連續<span style="color:{dir_color};font-weight:700">'
                        f'{cons_days}個交易日{dir_str}</span>',
                        unsafe_allow_html=True)

    # ── 今日 K 線解讀 ─────────────────────
    st.markdown('---')
    st.markdown('#### 🕯️ 今日 K 線解讀')

    _dates   = ind.get('dates', [])
    _opens   = ind.get('opens', [])
    _highs   = ind.get('highs', [])
    _lows    = ind.get('lows', [])
    _closes  = ind.get('closes', [])
    _volumes = ind.get('volumes', [])

    if _dates and len(_dates) >= 2:
        o       = _opens[-1]   if _opens   else 0
        h       = _highs[-1]   if _highs   else 0
        l       = _lows[-1]    if _lows    else 0
        c       = _closes[-1]  if _closes  else 0
        vol     = _volumes[-1] if _volumes else 0
        prev_c  = _closes[-2]  if len(_closes) >= 2 else c
        avg_vol = ind.get('avg_vol_20', 0)

    if _dates and len(_dates) >= 2 and o and h and l and c:

        if o and h and l and c:
            body        = abs(c - o)
            total_range = h - l if h > l else 0.001
            upper_wick  = h - max(o, c)
            lower_wick  = min(o, c) - l
            is_red      = c < o
            body_pct    = round(body / total_range * 100, 1) if total_range else 0
            upper_pct   = round(upper_wick / total_range * 100, 1) if total_range else 0
            lower_pct   = round(lower_wick / total_range * 100, 1) if total_range else 0
            vol_ratio   = round(vol / avg_vol, 2) if avg_vol else 0

            # ── K 線圖（近3個月，約60個交易日）＋ 均線 ＋ 數值指標並排 ──
            _kl_col, _km_col = st.columns([1, 1])
            with _kl_col:
                _n = min(60, len(_dates))
                _ma5s  = ind.get('ma5_series',  [])
                _ma20s = ind.get('ma20_series', [])
                _ma60s = ind.get('ma60_series', [])
                _fig_k = go.Figure()
                _fig_k.add_trace(go.Candlestick(
                    x=_dates[-_n:],
                    open=_opens[-_n:],  high=_highs[-_n:],
                    low=_lows[-_n:],    close=_closes[-_n:],
                    increasing_line_color='#ef4444', increasing_fillcolor='#ef4444',
                    decreasing_line_color='#22c55e', decreasing_fillcolor='#22c55e',
                    name='K線', showlegend=False,
                ))
                if _ma5s and len(_ma5s) >= _n:
                    _fig_k.add_trace(go.Scatter(
                        x=_dates[-_n:], y=_ma5s[-_n:], name='MA5',
                        line=dict(color='#f59e0b', width=1.2), connectgaps=True))
                if _ma20s and len(_ma20s) >= _n:
                    _fig_k.add_trace(go.Scatter(
                        x=_dates[-_n:], y=_ma20s[-_n:], name='MA20',
                        line=dict(color='#a78bfa', width=1.2), connectgaps=True))
                if _ma60s and len(_ma60s) >= _n:
                    _fig_k.add_trace(go.Scatter(
                        x=_dates[-_n:], y=_ma60s[-_n:], name='MA60',
                        line=dict(color='#22c55e', width=1.2), connectgaps=True))
                _fig_k.update_layout(
                    height=250, margin=dict(l=0, r=0, t=8, b=0),
                    paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                    legend=dict(orientation='h', yanchor='bottom', y=1.02,
                                font=dict(size=9), bgcolor='rgba(0,0,0,0)'),
                    xaxis=dict(showgrid=False, tickformat='%m/%d', tickfont=dict(size=9)),
                    yaxis=dict(showgrid=True, gridcolor='#1e293b', tickfont=dict(size=9)),
                    xaxis_rangeslider_visible=False,
                )
                show_chart(_fig_k)
            with _km_col:
                kc1, kc2 = st.columns(2)
                kc1.metric('開盤', f'{o:.1f}')
                kc2.metric('最高', f'{h:.1f}', delta=f'+{h-o:.1f}' if h > o else None)
                kc3, kc4 = st.columns(2)
                kc3.metric('最低', f'{l:.1f}', delta=f'{l-o:.1f}' if l < o else None)
                kc4.metric('收盤', f'{c:.1f}', delta=f'{c-prev_c:+.1f}')

            # ── 下方全寬顯示指標（佔位用，後面不重複 metric）──
            st.markdown('')

            # ── 影線判斷 ──
            msgs = []

            # 上影線
            if upper_pct >= 40:
                msgs.append(('🔴', f'**長上影線**（{upper_pct:.0f}%）：高檔遇到強烈賣壓，多方攻高後被壓回，次日偏弱。'))
            elif upper_pct >= 20:
                msgs.append(('🟡', f'**中上影線**（{upper_pct:.0f}%）：高點有壓但未被完全壓制，需觀察次日能否突破。'))

            # 下影線
            if lower_pct >= 40:
                msgs.append(('🟢', f'**長下影線**（{lower_pct:.0f}%）：低點有強力買盤承接，次日偏強。'))
            elif lower_pct >= 20:
                msgs.append(('🟡', f'**中下影線**（{lower_pct:.0f}%）：低點有支撐買盤，但力道尚可觀察。'))

            # 實體判斷
            if body_pct >= 60:
                if not is_red:
                    msgs.append(('🟢', f'**大紅K實體**（{body_pct:.0f}%）：多方強勢主導全日，買氣充沛。'))
                else:
                    msgs.append(('🔴', f'**大黑K實體**（{body_pct:.0f}%）：空方強勢主導全日，賣壓沉重。'))
            elif body_pct <= 15:
                if upper_pct >= 30 and lower_pct >= 30:
                    msgs.append(('🟡', '**十字星**：多空交戰激烈，方向未定，為轉折警示訊號。'))
                else:
                    msgs.append(('🟡', '**小實體**：多空力道相當，盤整格局，方向待確認。'))

            # 量能強化判斷
            if vol_ratio >= 2.0:
                if not is_red and upper_pct < 30:
                    msgs.append(('🟢', f'**爆量收紅**（均量 {vol_ratio}倍）：主力積極進場，買盤強勁，次日延續機率高。'))
                elif not is_red and upper_pct >= 30:
                    msgs.append(('🔴', f'**爆量長上影**（均量 {vol_ratio}倍）：放量攻高後遭壓回，主力可能在出貨，**需警戒**。'))
                elif is_red:
                    msgs.append(('🔴', f'**爆量收黑**（均量 {vol_ratio}倍）：空方大量殺出，賣壓沉重，次日偏弱。'))
            elif vol_ratio >= 1.3:
                msgs.append(('🟡', f'**溫和放量**（均量 {vol_ratio}倍）：市場參與度提升，方向參考 K 線型態。'))
            elif vol_ratio <= 0.6 and vol_ratio > 0:
                msgs.append(('🟡', f'**明顯縮量**（均量 {vol_ratio}倍）：市場觀望，型態訊號可信度降低。'))

            # 次日操作提示
            scores = sum(1 for m in msgs if m[0] == '🟢') - sum(1 for m in msgs if m[0] == '🔴')
            if scores >= 2:
                verdict = '🟢 **次日偏多**：多項訊號支持，可留意開盤強弱確認後操作。'
            elif scores <= -2:
                verdict = '🔴 **次日偏空**：多項賣壓訊號，建議謹慎，可設保護停損。'
            else:
                verdict = '🟡 **次日中性**：訊號混雜，建議觀察開盤 30 分鐘量價確認方向。'

            for icon, msg in msgs:
                color = '#22c55e' if icon == '🟢' else '#ef4444' if icon == '🔴' else '#f59e0b'
                st.markdown(
                    f'<div style="padding:5px 10px;border-left:3px solid {color};margin-bottom:5px">'
                    f'{icon} {msg}</div>',
                    unsafe_allow_html=True
                )

            st.markdown(
                f'<div style="background:#1a1f2e;border-radius:8px;padding:12px 16px;margin-top:8px">'
                f'<span style="font-size:14px">{verdict}</span></div>',
                unsafe_allow_html=True
            )
            st.caption(
                f'振幅：{total_range:.1f}元　實體：{body_pct:.0f}%　'
                f'上影：{upper_pct:.0f}%　下影：{lower_pct:.0f}%　'
                f'成交量：均量 {vol_ratio} 倍　｜　僅供參考，不影響評分'
            )
    elif not (_dates and len(_dates) >= 2):
        st.info('需要至少 2 日價格資料才能顯示 K 線解讀。')


# ── 頁籤二：基本面 ──────────────────────
def render_fundamental(result, code, name):
    fund = result['fund']
    close = result['close']

    pe  = fund.get('pe')
    pb  = fund.get('pb')
    div = fund.get('dividend_yield')
    eps = fund.get('eps_ttm')
    _eps_source = 'TWSE'

    # EPS TTM fallback：TWSE 無法計算（虧損股 PE=0）時，改用其他來源
    if not eps:
        # 優先：quarterly_financials 最近 4 季加總
        from database import get_quarterly_financials as _get_qf_eps
        _qf_eps_rows = _get_qf_eps(code, quarters=4)
        _qf_eps_vals = [d['net_income'] for d in _qf_eps_rows
                        if d.get('net_income') is not None and d['net_income'] != 0]
        if len(_qf_eps_vals) == 4:
            eps = round(sum(_qf_eps_vals), 2)
            _eps_source = 'quarterly_financials'
        # 備援：yfinance trailingEps（快取 24 小時）
        if not eps:
            @st.cache_data(ttl=86400, show_spinner=False)
            def _yf_trailing_eps(code, market):
                try:
                    import yfinance as yf
                    suffix = '.TWO' if market == 'TPEx' else '.TW'
                    return yf.Ticker(f'{code}{suffix}').info.get('trailingEps')
                except Exception:
                    return None
            _yf_eps = _yf_trailing_eps(code, market)
            if _yf_eps:
                eps = round(float(_yf_eps), 2)
                _eps_source = 'yfinance'

    # 除權息提示（只顯示未來的）
    ex_records = [r for r in get_exdividend_by_code(code) if r['ex_date'] >= datetime.now().strftime('%Y-%m-%d')]
    if ex_records:
        latest = ex_records[0]
        type_label = {'息': '除息', '權': '除權', '權息': '除權息'}.get(latest['div_type'], latest['div_type'])
        # 用 DB 最新收盤價計算殖利率
        _latest_close = close  # 已從 result 取得
        _yield = round(latest['div_value'] / _latest_close * 100, 2) if _latest_close and _latest_close > 0 and latest['div_value'] > 0 else 0
        _yield_str = f'　殖利率 <span style="color:#22c55e;font-weight:700">{_yield:.2f}%</span>' if _yield > 0 else ''
        _ref_str   = f'　參考價 {latest["ref_price"]:.2f} 元' if latest.get('ref_price') and latest['ref_price'] > 0 else ''
        _status    = '✅ 正式' if latest.get('is_confirmed') else '📋 預告'
        st.markdown(
            f'<div style="background:#0f2818;border:1px solid #22c55e;border-radius:8px;padding:10px 14px">'
            f'🎁 <b>即將{type_label}</b>（{_status}）：{latest["ex_date"]}　'
            f'權息值 <b>{latest["div_value"]:.4f} 元</b>{_ref_str}{_yield_str}'
            f'</div>',
            unsafe_allow_html=True
        )
        st.markdown('')

    col1, col2 = st.columns(2)

    with col1:
        st.markdown('**獲利能力**')

        if eps is not None:
            eps_color = '#22c55e' if eps > 10 else '#ef4444' if eps < 0 else '#38bdf8'
            _eps_src_badge = '' if _eps_source == 'TWSE' else f' <span style="font-size:10px;color:#64748b">({_eps_source})</span>'
            st.markdown(f'EPS（近四季TTM）：'
                        f'<span style="color:{eps_color};font-size:22px;font-weight:700">'
                        f'{eps:.2f}元</span>{_eps_src_badge}', unsafe_allow_html=True)
            if eps < 0:
                st.error(f'EPS為負（{eps:.2f}元），公司目前處於虧損狀態，'
                         f'投資需特別謹慎，需確認虧損是否為短期或長期結構性問題。')
            elif eps < 1:
                st.warning(f'EPS僅{eps:.2f}元，獲利能力偏弱，'
                           f'建議確認公司是否有獲利改善的計畫。')
            elif eps < 5:
                st.info(f'EPS {eps:.2f}元，獲利正常，維持穩定獲利是基本要求。')
            elif eps < 15:
                st.success(f'EPS {eps:.2f}元，獲利能力良好，'
                           f'代表公司具備一定的競爭優勢。')
            else:
                st.success(f'EPS {eps:.2f}元，獲利能力極強，'
                           f'是選股的重要正面條件。')

        if pe:
            pe_color = '#22c55e' if pe < 15 else '#ef4444' if pe > 50 else '#f59e0b'
            st.markdown(f'本益比（PE）：'
                        f'<span style="color:{pe_color};font-size:22px;font-weight:700">'
                        f'{pe:.1f}倍</span>', unsafe_allow_html=True)
            st.info(f'本益比代表你花多少錢買1元的獲利。{pe:.1f}倍代表以現在股價買進，'
                    f'假設獲利不變，約需{pe:.0f}年回本。'
                    f'台股近1年整體平均本益比約15～20倍。')
            if pe < 10:
                st.success(f'本益比{pe:.1f}倍極低，評價非常便宜，但需確認獲利是否持續。')
            elif pe < 15:
                st.success(f'本益比{pe:.1f}倍偏低，評價便宜，低於台股平均水準。')
            elif pe < 20:
                st.info(f'本益比{pe:.1f}倍合理，符合台股平均水準（15～20倍）。')
            elif pe < 30:
                st.warning(f'本益比{pe:.1f}倍略高，需要較高的獲利成長來支撐評價。')
            elif pe < 50:
                st.warning(f'本益比{pe:.1f}倍偏高，市場預期高成長，若成長不如預期股價壓力大。')
            else:
                st.error(f'本益比{pe:.1f}倍極高，評價昂貴，需要非常高的獲利成長支撐，風險較高。')

    with col2:
        st.markdown('**配息與資產**')

        if div:
            div_color = '#22c55e' if div > 5 else '#f59e0b' if div > 3 else '#6b7280'
            st.markdown(f'殖利率：'
                        f'<span style="color:{div_color};font-size:22px;font-weight:700">'
                        f'{div:.2f}%</span>', unsafe_allow_html=True)
            st.info(f'殖利率代表每年可領到股息佔買入成本的比例。'
                    f'台灣銀行1年定存約1.5%，台股平均殖利率約3.2%。')
            if div > 6:
                st.success(f'殖利率{div:.2f}%極高，遠高於定存（1.5%）和市場平均（3.2%）。'
                           f'需確認公司是否有能力持續配息。')
            elif div > 5:
                st.success(f'殖利率{div:.2f}%很高，高於市場平均（3.2%），配息吸引力強。')
            elif div > 3:
                st.info(f'殖利率{div:.2f}%正常，高於定存利率，配息合理。')
            elif div > 1:
                st.warning(f'殖利率{div:.2f}%偏低，配息吸引力不高。')
            else:
                st.warning(f'殖利率{div:.2f}%極低，幾乎沒有配息吸引力，'
                           f'需以資本利得為主要報酬來源。')

        if pb:
            st.metric('股價淨值比（PB）', f'{pb:.2f}倍')
            st.info(
                '**股價淨值比（PB）** 是股價除以每股帳面價值（淨值），'
                '代表你付出多少錢買 1 元的公司資產。\n\n'
                'PB=1 代表股價剛好等於帳面價值；'
                'PB<1 代表用打折的價格買資產，通常出現在景氣低迷或市場過度悲觀時；'
                'PB 越高代表市場願意付出更高的溢價，通常反映對公司未來獲利能力的期待。\n\n'
                '**注意**：高科技或輕資產公司（如台積電、軟體業）因為獲利能力強，'
                'PB 天生就偏高，不能直接與傳統製造業相比，需同產業橫向比較才有意義。'
            )
            if pb < 1:
                st.success(f'PB={pb:.2f}倍，股價低於帳面淨值，理論上具安全邊際，但需確認公司基本面無重大問題。')
            elif pb < 1.5:
                st.success(f'PB={pb:.2f}倍，評價偏低，市場溢價不高，適合重視資產保護的投資人。')
            elif pb < 3:
                st.info(f'PB={pb:.2f}倍，評價合理，在台股一般產業的正常範圍內。')
            elif pb < 5:
                st.warning(f'PB={pb:.2f}倍偏高，市場給予明顯溢價，需要持續的高獲利能力來支撐。')
            else:
                st.error(f'PB={pb:.2f}倍極高，市場期待非常強勁的成長，若獲利不如預期股價修正風險大。')

    # ── 月營收 YoY（★ 2026-10-14 新增，純資訊顯示）──────────
    #
    # 為什麼加這個：2026-10-07 的檢定裡，月營收 YoY 是本專案**第一個通過完整
    # 對照檢定的訊號**（高低組 spread +1.98%/月、t=+6.44、控制動能後仍保留 85%）。
    # 而現有評分的基本面 25% 只有 PE/PB/殖利率——**全是評價類，完全不看成長**。
    # 典型案例：1303 南亞 2026-10 月營收 YoY 連四月加速到 +46.7%，
    # 但 trailing PE 56 倍讓基本面只給 23 分、判為「昂貴」。
    #
    # ⚠️ 但它**只是顯示**，定位與 🎯🔥 型態、量能水位、類股資金流向完全相同。
    #   caption 那串「不計入評分／不影響門檻／不可當作進出場理由」**必須保留**，
    #   少了那句日後必被當訊號用（這是第五次套用同一條通則）。
    #   兩個已量到的硬限制讓它現在還不能當規則：
    #     (a) 優勢約 0.5pp/月，而持 5 檔的運氣波動是 ±8pp/月 ⇒ 完全看不見
    #     (b) 動能交互作用：動能最弱那組 YoY 幾乎沒用（t=+1.42）
    #   要當規則必須先照十五章的流程回測「現有策略 + YoY 篩選」。
    # ── 主力產品（2026-11-24 新增，純資訊顯示）──────────
    # 兩個來源分開存、分開顯示：
    #   ① 公開資訊觀測站「主要經營業務」：自動抓、官方，但只有產品清單、沒有比重，一年才改一次
    #   ② 使用者手動填的主力產品／營收比重（年報、法說會抄來的）：最準，但要自己維護
    # 懶加載照陷阱54 的兩條：條件是「沒資料或已過期」（不是只有沒資料），失敗要看得見。
    _prof = _company_profile_for(code) or {}
    if IS_LOCAL:
        _need = not _prof.get('main_business')
        if not _need and _prof.get('business_fetched'):
            try:
                _need = (datetime.now() - datetime.strptime(_prof['business_fetched'], '%Y-%m-%d')).days \
                        >= PROFILE_REFRESH_DAYS
            except Exception:
                _need = True
        _lock = f'_prof_tried_{code}'
        if _need and not st.session_state.get(_lock):
            st.session_state[_lock] = True
            try:
                from fetcher import fetch_company_business as _fcb
                with st.spinner('抓取公開資訊觀測站「主要經營業務」…'):
                    _txt, _err = _fcb(code)
                if _txt:
                    _prof = _company_profile_for(code) or {}
                else:
                    st.session_state[f'_prof_err_{code}'] = _err
            except Exception as _e:
                st.session_state[f'_prof_err_{code}'] = str(_e)

    st.markdown('---')
    st.markdown('#### 🧩 主力產品')
    if _prof.get('products'):
        st.markdown(_prof['products'].replace('\n', '  \n'))
        st.caption(f'↑ 手動填寫（{_prof.get("products_updated", "")}）')
    if _prof.get('main_business'):
        _mb = _prof['main_business']
        if _prof.get('products'):
            with st.expander('公開資訊觀測站登記的主要經營業務'):
                st.text(_mb)
        else:
            st.text(_mb)
        st.caption(f'↑ 來源：公開資訊觀測站「主要經營業務」（{_prof.get("business_fetched", "")} 抓取）。'
                   '這是公司登記的業務項目，不含營收比重，一年才更新一次。')
    if not _prof.get('products') and not _prof.get('main_business'):
        _perr = st.session_state.get(f'_prof_err_{code}')
        if _perr:
            st.caption(f'⚠️ 抓不到公開資訊觀測站資料：{_perr}。'
                       f'可在 Terminal 執行 `python3 check_company_profile.py {code}` 看詳細原因。')
        else:
            st.caption('尚無主力產品資料。')
    if IS_LOCAL:
        with st.expander('✏️ 手動填寫主力產品／營收比重'):
            st.caption('建議從年報「主要產品營收比重」或最近一次法說會抄，例如：'
                       'MLCC 60%、晶片電阻 25%、其他 15%（2025 年報）。留空並儲存＝清除。')
            _ptxt = st.text_area('主力產品', value=_prof.get('products') or '',
                                 key=f'prod_txt_{code}', height=100, label_visibility='collapsed')
            if st.button('💾 儲存', key=f'prod_save_{code}'):
                from database import save_company_products as _scp
                _scp(code, _ptxt)
                st.success('已儲存。下次「🚀 更新並同步到雲端」後雲端也看得到。')
                st.rerun()
    st.caption('主力產品為純資訊參考，不計入評分、不影響進場門檻。')

    _rev = _monthly_revenue_for(code, limit=24)
    if _rev:
        st.markdown('---')
        st.markdown('#### 🏭 月營收年增率（YoY）')
        try:
            _rv = list(reversed(_rev))          # 轉成時間升序供畫圖
            _rx = [f'{r["rev_year"]}/{r["rev_month"]:02d}' for r in _rv]
            _ry = [r.get('yoy_pct') for r in _rv]
            _rr = [(r.get('revenue') or 0) / 100000 for r in _rv]   # 仟元 → 億元

            _c1, _c2, _c3 = st.columns(3)
            _last = _rev[0]
            _c1.metric('最新月營收',
                       f'{(_last.get("revenue") or 0)/100000:,.1f} 億',
                       delta=f'{_last["rev_year"]}年{_last["rev_month"]}月')
            _yn = _last.get('yoy_pct')
            _c2.metric('年增率 YoY',
                       f'{_yn:+.1f}%' if _yn is not None else 'N/A')
            _mn = _last.get('mom_pct')
            _c3.metric('月增率 MoM',
                       f'{_mn:+.1f}%' if _mn is not None else 'N/A')

            _fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                 vertical_spacing=0.08, row_heights=[0.55, 0.45],
                                 subplot_titles=('年增率 YoY（%）', '月營收（億元）'))
            # 台灣慣例：紅色=成長、綠色=衰退（陷阱25）
            _fig.add_trace(go.Bar(x=_rx, y=_ry, name='YoY',
                                  marker_color=['#ef4444' if (v or 0) >= 0 else '#22c55e'
                                                for v in _ry],
                                  hovertemplate='%{x}　YoY %{y:+.1f}%<extra></extra>'),
                           row=1, col=1)
            _fig.add_hline(y=0, line_dash='dot', line_color='#64748b', row=1, col=1)
            _fig.add_trace(go.Bar(x=_rx, y=_rr, name='月營收',
                                  marker_color='#3b82f6',
                                  hovertemplate='%{x}　%{y:,.1f} 億元<extra></extra>'),
                           row=2, col=1)
            _fig.update_layout(height=420, showlegend=False,
                               margin=dict(l=10, r=10, t=40, b=10))
            show_chart(_fig, key=f'rev_yoy_{code}')

            # ⚠️ 資料新鮮度必須顯示出來。2026-10-17 起已接進 fetch_all()
            #   （每日重抓「當月+前兩個月」，不用水位線——陷阱45），
            #   另有完整度守衛會把「公布中」的月份整片擋掉，所以這裡要說明
            #   「為什麼最新月份看起來比預期舊」——那通常是守衛在作用，不是壞了。
            _rev_blocked = sorted(incomplete_revenue_months())
            st.caption(
                f'資料截至 **{_last["rev_year"]}年{_last["rev_month"]}月**營收'
                f'（最早可用日 {_last.get("avail_date")}）。'
                f'　每日更新會重抓最近三個月。')
            if _rev_blocked:
                _bl = '、'.join(f'{m // 100}年{m % 100}月' for m in _rev_blocked[-3:])
                st.caption(
                    f'　⚠️ **{_bl}** 的資料筆數明顯不足（公布中，法規到次月 10 日才公布完），'
                    f'**整月暫不顯示**——那個階段拿到的是「只有少數公司、而且偏向'
                    f'先公布者」的子集，實測 YoY 中位比完整月高 **8.5pp**，'
                    f'顯示出來比不顯示更糟。隔日更新抓到完整資料後會自動出現。')
            st.caption(
                '🏭 來源 MOPS t21sc03；**每筆只在「營收月的次月 11 日」之後才顯示**'
                '（法規要求 10 日前公布完，用次月 1 日會偷看 10 天——'
                '實測公布首日只有 18% 公司交卷，且偏向業績好的先公布）。'
                '　📌 **純資訊參考：不計入評分、不影響進場門檻、不可當作進出場理由。**'
                '月營收 YoY 在 2026-10-07 的檢定中確實通過（spread +1.98%/月、t=+6.44），'
                '但兩個限制讓它現在不能當規則：(1) 優勢約 0.5pp/月，'
                '而持 5 檔的運氣波動是 ±8pp/月，完全看不見；'
                '(2) 動能最弱的那組 YoY 幾乎沒有效果。'
                '要當規則必須先回測「現有策略＋YoY 篩選」。')
        except Exception as _e:
            # 資料欄位異常就整段不顯示，不讓它打斷整個基本面頁
            st.caption(f'月營收圖表無法顯示：{_e}')

    # ── 季度 EPS 歷史線圖 ────────────────────
    st.markdown('---')
    st.markdown('#### 📊 季度 EPS 趨勢')

    # 優先從 DB quarterly_financials 讀取（速度快，資料較新）
    # 本機版：若 DB 無資料，自動補抓後再顯示
    from database import get_quarterly_financials as _get_qf
    _qf_rows = _get_qf(code, quarters=12)

    # 本機版懶加載：無資料時自動抓一次
    # ⚠️ 2026-10-20 修：原本 `except Exception: pass` 把失敗整個吞掉，而且鎖
    #    （_qf_fetched_{code}）在抓取**之前**就設 True ⇒ 只要那一次抓失敗
    #    （FinMind 逾時、yfinance 連線慢），這個 session 內永遠不會重試，
    #    畫面只是空白、沒有任何痕跡。而 Streamlit App 常開著數天不重啟。
    #    實際後果：103 檔自選股有 39 檔（含 2330／2454／2881）季報全缺，
    #    但本機實測 yfinance 明明有資料 ⇒ 不是資料源問題。
    #    這是陷阱51「零結果會被印成什麼？」的同一族：
    #    **失敗必須長得跟成功不一樣。** 補抓用 backfill_quarterly_financials.py。
    #
    # ⚠️ 2026-10-21 修第二個缺陷：條件原本是 `not _qf_rows`（**只有完全沒資料才抓**）
    #    ⇒ 每檔股票永久凍結在「第一次被點進去那天」的最新季度，之後永遠不更新。
    #    實測 51 檔停在 2026Q1、50 檔有 2026Q2，差別只是當初哪一天被點到。
    #    而 `fetch_all()` 完全沒碰這張表（與月營收在陷阱53 之前一樣）。
    #    ⇒ 改為「沒資料 **或** 季度已過期」；過期判斷見 `_qf_is_stale()`。
    _qf_errkey = f'_qf_err_{code}'
    _qf_stale, _qf_have, _qf_want = (False, None, None)
    if IS_LOCAL and _qf_rows:
        _qf_stale, _qf_have, _qf_want = _qf_is_stale(code)
    if IS_LOCAL and (not _qf_rows or _qf_stale) and not st.session_state.get(f'_qf_fetched_{code}'):
        st.session_state[f'_qf_fetched_{code}'] = True
        try:
            from fetcher import fetch_quarterly_financials as _fetch_qf
            _n = _fetch_qf(code, years=4)
            if _n > 0:
                _qf_rows = _get_qf(code, quarters=12)
                if _qf_stale:
                    from database import get_quarterly_financials_last_period as _lp2
                    st.toast(f'{code} 季度財報已更新（{_qf_have} → {_lp2(code) or "?"}）', icon='📊')
                else:
                    st.toast(f'已取得 {code} 季度財報（{_n} 季）', icon='📊')
            elif not _qf_rows:
                st.session_state[_qf_errkey] = '兩個來源（FinMind／yfinance）都回傳 0 季'
        except Exception as _qe:
            st.session_state[_qf_errkey] = f'{type(_qe).__name__}: {_qe}'[:160]

    # 過期但重抓後來源仍沒有新季度 ⇒ 說清楚是「來源還沒同步」，不是漏抓
    if IS_LOCAL and _qf_rows and _qf_stale:
        from database import get_quarterly_financials_last_period as _lp3
        _now_have = _lp3(code)
        if _now_have and _qf_want and _now_have < _qf_want:
            st.caption(f'⏳ 目前最新為 {_now_have}，法定申報期限上應已有 {_qf_want}'
                       f'——FinMind／yfinance 通常比公司公告再慢 1~2 個月，'
                       f'每 {QF_RETRY_DAYS} 天會自動重試一次。此項不影響評分。')

    # 失敗要看得見，否則使用者只會看到一張空圖（本機才顯示，雲端無從補抓）
    # ★ 但要先分辨「結構性無解」與「補抓失敗」——金融保險業的損益表沒有毛利科目
    #   （收入是利息淨收益／保費，不走「營收 − 銷貨成本」），而兩條抓取路徑都有
    #   `if rev and gp` 的守衛 ⇒ 2881／2882／2891 這類永遠補不回來。
    #   DR（存託憑證）同理，沒有獨立財報。
    #   把無解的也印成「補抓未成功」，使用者會以為有東西壞了（十九章那條通則）。
    if IS_LOCAL and not _qf_rows:
        _qf_struct = None
        try:
            from database import get_conn as _gc_qf
            _cn = _gc_qf()
            _ir = _cn.execute('SELECT industry FROM stocks WHERE code=?', (code,)).fetchone()
            _cn.close()
            if _ir and _ir[0] == '17':
                _qf_struct = '金融保險業的損益表沒有「毛利」科目（收入是利息淨收益／保費收入）'
            elif '-DR' in (name or ''):
                _qf_struct = '存託憑證（DR）沒有獨立財報'
        except Exception:
            pass

        if _qf_struct:
            st.caption(f'⚪ 此股沒有季度毛利／EPS 資料：{_qf_struct}　⇒ 結構性，不是資料漏抓。'
                       f'　此項不影響評分（基本面 25% 走 PE/PB/殖利率）')
        elif st.session_state.get(_qf_errkey):
            st.caption(f'⚠️ 季度財報自動補抓未成功：{st.session_state[_qf_errkey]}　'
                       f'｜ 本機可執行 `python3 -u backfill_quarterly_financials.py --apply {code}` 重試　'
                       f'｜ 此項不影響評分（基本面 25% 走 fundamentals 表的 PE/PB/殖利率）')

    # 從 DB 資料建立 q_dates / q_eps
    q_dates, q_eps, _db_source = [], [], False
    if _qf_rows:
        _valid = [(d['period'], d['net_income']) for d in _qf_rows
                  if d.get('net_income') is not None and d['net_income'] != 0]
        if _valid:
            q_dates = [p for p, _ in _valid]
            q_eps   = [e for _, e in _valid]
            _db_source = True

    # Fallback：DB 無資料 → 即時呼叫 yfinance
    if not _db_source:
        @st.cache_data(ttl=3600, show_spinner=False)
        def _get_quarterly_eps(code, market):
            try:
                import yfinance as yf
                suffix = '.TWO' if market == 'TPEx' else '.TW'
                ticker = yf.Ticker(f'{code}{suffix}')
                qi = ticker.quarterly_income_stmt
                if qi is None or qi.empty or 'Net Income' not in qi.index:
                    return [], []
                net_income = qi.loc['Net Income'].dropna()
                if net_income.empty:
                    return [], []
                info   = ticker.info
                shares = info.get('sharesOutstanding', 0)
                if not shares:
                    return [], []
                net_income = net_income.sort_index()
                quarters = [str(d)[:7] for d in net_income.index]
                eps_vals  = [round(float(v) / shares, 2) for v in net_income.values]
                return quarters, eps_vals
            except Exception:
                pass
            return [], []

        from database import get_conn as _gc_eps
        _conn_eps = _gc_eps()
        _mkt_eps = (_conn_eps.execute(
            'SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
        _conn_eps.close()
        q_dates, q_eps = _get_quarterly_eps(code, _mkt_eps or 'TWSE')

    if q_dates and q_eps:
        # 顏色：比上季成長→綠，衰退→紅
        bar_colors = []
        for i, v in enumerate(q_eps):
            if i == 0:
                bar_colors.append('#38bdf8')
            elif v >= q_eps[i - 1]:
                bar_colors.append('#22c55e')
            else:
                bar_colors.append('#ef4444')

        fig_eps = go.Figure(go.Bar(
            x=q_dates, y=q_eps,
            marker_color=bar_colors,
            text=[f'{v:.2f}' for v in q_eps],
            textposition='outside',
            textfont=dict(size=10)
        ))
        fig_eps.update_layout(
            height=260,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=0, r=0, t=20, b=0),
            yaxis=dict(gridcolor='#1e293b', title='EPS（元）'),
            xaxis=dict(gridcolor='#1e293b'),
            font=dict(color='#94a3b8', size=11),
        )
        show_chart(fig_eps)
        # 趨勢判斷
        if len(q_eps) >= 2:
            trend = q_eps[-1] - q_eps[-2]
            if trend > 0:
                st.caption(f'✅ 最近一季 EPS {q_eps[-1]:.2f} 元，較上季成長 {trend:+.2f} 元')
            else:
                st.caption(f'⚠️ 最近一季 EPS {q_eps[-1]:.2f} 元，較上季衰退 {trend:+.2f} 元')
        _src_label = 'DB（quarterly_financials）' if _db_source else 'yfinance'
        st.caption(f'資料來源：{_src_label}　｜　綠色＝季增，紅色＝季減　｜　此圖僅供參考，不影響評分')
    else:
        st.info('季度 EPS 資料暫無（yfinance 尚未提供此股資料）')


# ── 頁籤三：估值分析 ──────────────────────
def render_valuation(result, code, name, fund_data):
    """歷史估值百分位 + 合理價格區間（三情境）"""
    close   = result.get('close') or 0
    fund    = result.get('fund') or {}
    pe_now  = fund.get('pe')
    pb_now  = fund.get('pb')
    eps_now = fund.get('eps_ttm')

    # ── 工具函式 ─────────────────────────────────────
    def _pct_rank(data, val):
        """val 在 data 中的百分位（0–100，含自身）"""
        if not data: return None
        return round(len([x for x in data if x <= val]) / len(data) * 100, 1)

    def _pct_val(data, p):
        """data 的第 p 百分位值（線性插值）"""
        if not data: return None
        s   = sorted(data)
        idx = (len(s) - 1) * p / 100
        lo  = int(idx)
        hi  = min(lo + 1, len(s) - 1)
        return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 1)

    def _pct_color(p):
        if p is None: return '#64748b'
        if p >= 85: return '#ef4444'
        if p >= 60: return '#f97316'
        if p >= 40: return '#facc15'
        if p >= 20: return '#86efac'
        return '#22c55e'

    def _pct_label(p):
        if p is None: return ''
        if p >= 85: return '⚠️ 估值偏貴'
        if p >= 60: return '📈 略貴'
        if p >= 40: return '⚖️ 估值合理'
        if p >= 20: return '📉 略便宜'
        return '✅ 估值偏低'

    def _pct_desc(p):
        """白話描述：比過去幾%的時間便宜/貴"""
        if p is None: return ''
        cheap_pct = round(100 - p)
        exp_pct   = round(p)
        if p >= 50:
            return f'比過去 {exp_pct}% 的時間都貴'
        else:
            return f'比過去 {cheap_pct}% 的時間都便宜'

    # ── 過濾有效歷史資料 ──────────────────────────────
    pe_valid  = [(r['date'], r['pe']) for r in fund_data
                 if r.get('pe') and 0 < r['pe'] < 500]
    pb_valid  = [(r['date'], r['pb']) for r in fund_data
                 if r.get('pb') and 0 < r['pb'] < 100]
    eps_valid = [(r['date'], r['eps_ttm']) for r in fund_data
                 if r.get('eps_ttm') is not None and r['eps_ttm'] != 0]

    # ═══════════════════════════════════════════════════
    # Section 1：歷史估值百分位
    # ═══════════════════════════════════════════════════
    st.markdown('#### 📊 歷史估值百分位')

    if pe_valid:
        from datetime import datetime as _dt
        try:
            d0 = min(d for d, _ in pe_valid)
            d1 = max(d for d, _ in pe_valid)
            _months = round((_dt.strptime(d1,'%Y-%m-%d') - _dt.strptime(d0,'%Y-%m-%d')).days / 30)
            st.caption(f'📅 估值資料範圍：{d0} ～ {d1}（約 {_months} 個月，{len(pe_valid)} 筆）')
            if _months < 12:
                st.warning('⚠️ 資料涵蓋不足 12 個月，百分位結論僅供參考')
        except Exception:
            pass
    else:
        st.info('無歷史估值資料（基本面尚未收集）')

    _col1, _col2 = st.columns(2)

    # PE 百分位卡片
    with _col1:
        st.markdown('**本益比（PE）**')
        if pe_valid and pe_now and pe_now > 0:
            pe_vals = [v for _, v in pe_valid]
            pe_rank = _pct_rank(pe_vals, pe_now)
            pe_c    = _pct_color(pe_rank)
            _p25 = _pct_val(pe_vals, 25)
            _p50 = _pct_val(pe_vals, 50)
            _p75 = _pct_val(pe_vals, 75)
            st.markdown(
                f'<div style="border:1px solid {pe_c};border-radius:10px;padding:14px 16px;background:#0d1117">'
                f'<div style="font-size:30px;font-weight:700;color:{pe_c}">{pe_now:.1f}x</div>'
                f'<div style="font-size:14px;font-weight:600;color:{pe_c};margin:4px 0 2px">'
                f'{_pct_desc(pe_rank)}</div>'
                f'<div style="font-size:12px;color:{pe_c};margin-bottom:8px">{_pct_label(pe_rank)}</div>'
                f'<div style="font-size:11px;color:#94a3b8">'
                f'最低 {min(pe_vals):.1f}x　25% {_p25}x　中位 {_p50}x　75% {_p75}x　最高 {max(pe_vals):.1f}x'
                f'</div></div>',
                unsafe_allow_html=True
            )
            st.markdown(
                f'<div style="margin-top:6px;background:#1e293b;border-radius:4px;height:7px">'
                f'<div style="width:{min(pe_rank,100):.0f}%;background:{pe_c};border-radius:4px;height:7px"></div>'
                f'</div>',
                unsafe_allow_html=True
            )
        else:
            st.caption('無 PE 資料')

    # PB 百分位卡片
    with _col2:
        st.markdown('**股價淨值比（PB）**')
        if pb_valid and pb_now and pb_now > 0:
            pb_vals = [v for _, v in pb_valid]
            pb_rank = _pct_rank(pb_vals, pb_now)
            pb_c    = _pct_color(pb_rank)
            _b25 = _pct_val(pb_vals, 25)
            _b50 = _pct_val(pb_vals, 50)
            _b75 = _pct_val(pb_vals, 75)
            st.markdown(
                f'<div style="border:1px solid {pb_c};border-radius:10px;padding:14px 16px;background:#0d1117">'
                f'<div style="font-size:30px;font-weight:700;color:{pb_c}">{pb_now:.1f}x</div>'
                f'<div style="font-size:14px;font-weight:600;color:{pb_c};margin:4px 0 2px">'
                f'{_pct_desc(pb_rank)}</div>'
                f'<div style="font-size:12px;color:{pb_c};margin-bottom:8px">{_pct_label(pb_rank)}</div>'
                f'<div style="font-size:11px;color:#94a3b8">'
                f'最低 {min(pb_vals):.1f}x　25% {_b25}x　中位 {_b50}x　75% {_b75}x　最高 {max(pb_vals):.1f}x'
                f'</div></div>',
                unsafe_allow_html=True
            )
            st.markdown(
                f'<div style="margin-top:6px;background:#1e293b;border-radius:4px;height:7px">'
                f'<div style="width:{min(pb_rank,100):.0f}%;background:{pb_c};border-radius:4px;height:7px"></div>'
                f'</div>',
                unsafe_allow_html=True
            )
        else:
            st.caption('無 PB 資料')

    # PE 歷史走勢圖
    if len(pe_valid) >= 6:
        st.markdown('')
        st.markdown('**PE 歷史走勢**')
        _pe_dates = [d for d, _ in pe_valid]
        _pe_vals  = [v for _, v in pe_valid]
        _all_vals = [v for _, v in pe_valid]
        _l25 = _pct_val(_all_vals, 25)
        _l50 = _pct_val(_all_vals, 50)
        _l75 = _pct_val(_all_vals, 75)

        fig_pe = go.Figure()
        # 合理區間帶（25%~75%）
        fig_pe.add_trace(go.Scatter(
            x=_pe_dates + _pe_dates[::-1],
            y=[_l75]*len(_pe_dates) + [_l25]*len(_pe_dates),
            fill='toself', fillcolor='rgba(59,130,246,0.10)',
            line=dict(width=0), name='合理區間（25%–75%）', showlegend=True
        ))
        fig_pe.add_trace(go.Scatter(
            x=_pe_dates, y=_pe_vals, name='PE',
            line=dict(color='#f97316', width=1.5)
        ))
        for _yv, _lbl, _clr in [(_l25, f'25% {_l25}x', '#22c55e'),
                                 (_l50, f'中位 {_l50}x', '#facc15'),
                                 (_l75, f'75% {_l75}x', '#ef4444')]:
            fig_pe.add_hline(y=_yv, line_dash='dot', line_color=_clr,
                             annotation_text=_lbl, annotation_position='right',
                             annotation_font_color=_clr, annotation_font_size=11)
        if pe_now:
            fig_pe.add_hline(y=pe_now, line_dash='solid', line_color='#a855f7', line_width=1.5,
                             annotation_text=f'現在 {pe_now:.1f}x', annotation_position='right',
                             annotation_font_color='#a855f7', annotation_font_size=11)
        fig_pe.update_layout(
            height=260, paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
            font=dict(color='#e2e8f0', size=11),
            margin=dict(l=0, r=90, t=20, b=0),
            xaxis=dict(showgrid=False, tickformat='%y/%m'),
            yaxis=dict(showgrid=True, gridcolor='#252a38', ticksuffix='x'),
            legend=dict(orientation='h', y=1.12)
        )
        show_chart(fig_pe)

    st.markdown('---')

    # ═══════════════════════════════════════════════════
    # Section 2：合理價格區間
    # ═══════════════════════════════════════════════════
    st.markdown('#### 💰 合理價格區間（三情境 PE 估值）')

    if not eps_now or eps_now <= 0:
        st.info('EPS 為負或缺失，PE 估值法不適用。可至「基本面」頁籤查看財務狀況。')
        return

    # EPS 成長趨勢提示（近8筆 vs 更早4筆）
    _eps_vals = [v for _, v in eps_valid]
    _growth_hint = None
    if len(_eps_vals) >= 8:
        _r = _eps_vals[-4:]
        _p = _eps_vals[-8:-4]
        if _p and all(x != 0 for x in _p):
            _avg_r = sum(_r) / 4
            _avg_p = sum(_p) / 4
            if _avg_p != 0:
                _growth_hint = round((_avg_r - _avg_p) / abs(_avg_p) * 100, 1)

    # 歷史 PE 分位作為預設值
    _pe_all = [v for _, v in pe_valid] if pe_valid else []
    _def_bear = float(round(_pct_val(_pe_all, 25) or 15))  if _pe_all else 15.0
    _def_base = float(round(_pct_val(_pe_all, 50) or 20))  if _pe_all else 20.0
    _def_bull = float(round(_pct_val(_pe_all, 75) or 28))  if _pe_all else 28.0

    if _growth_hint is not None:
        _trend_clr = '#22c55e' if _growth_hint > 0 else '#ef4444'
        st.markdown(
            f'<span style="font-size:13px;color:{_trend_clr}">📊 EPS 近期趨勢：{_growth_hint:+.1f}%（年化估算）</span>',
            unsafe_allow_html=True
        )
    st.caption('PE 假設預填自歷史 25% / 50% / 75% 分位；EPS 預估可依自身判斷調整')
    st.markdown('')

    _ca, _cb, _cc = st.columns(3)
    with _ca:
        st.markdown('<div style="color:#ef4444;font-weight:600;font-size:15px">🔴 悲觀情境</div>', unsafe_allow_html=True)
        _pe_bear  = st.number_input('PE 假設', value=_def_bear, min_value=1.0, max_value=999.0,
                                    step=1.0, key=f'pe_bear_{code}', label_visibility='collapsed')
        st.caption(f'PE 假設：{_pe_bear:.0f}x')
        _eps_bear = st.number_input('EPS 預估', value=round(float(eps_now) * 0.9, 1),
                                    min_value=0.1, step=0.5, key=f'eps_bear_{code}', label_visibility='collapsed')
        st.caption(f'EPS 預估：{_eps_bear:.1f} 元')
    with _cb:
        st.markdown('<div style="color:#facc15;font-weight:600;font-size:15px">🟡 合理情境</div>', unsafe_allow_html=True)
        _pe_base  = st.number_input('PE 假設', value=_def_base, min_value=1.0, max_value=999.0,
                                    step=1.0, key=f'pe_base_{code}', label_visibility='collapsed')
        st.caption(f'PE 假設：{_pe_base:.0f}x')
        _eps_base = st.number_input('EPS 預估', value=round(float(eps_now), 1),
                                    min_value=0.1, step=0.5, key=f'eps_base_{code}', label_visibility='collapsed')
        st.caption(f'EPS 預估：{_eps_base:.1f} 元')
    with _cc:
        st.markdown('<div style="color:#22c55e;font-weight:600;font-size:15px">🟢 樂觀情境</div>', unsafe_allow_html=True)
        _pe_bull  = st.number_input('PE 假設', value=_def_bull, min_value=1.0, max_value=999.0,
                                    step=1.0, key=f'pe_bull_{code}', label_visibility='collapsed')
        st.caption(f'PE 假設：{_pe_bull:.0f}x')
        _eps_bull = st.number_input('EPS 預估', value=round(float(eps_now) * 1.2, 1),
                                    min_value=0.1, step=0.5, key=f'eps_bull_{code}', label_visibility='collapsed')
        st.caption(f'EPS 預估：{_eps_bull:.1f} 元')

    _val_bear = round(_pe_bear * _eps_bear)
    _val_base = round(_pe_base * _eps_base)
    _val_bull = round(_pe_bull * _eps_bull)

    def _delta_str(cur, tgt):
        if cur and tgt and tgt > 0:
            d = (cur - tgt) / tgt * 100
            clr = '#ef4444' if d > 0 else '#22c55e'
            return f'<span style="color:{clr}">{d:+.1f}%</span>'
        return '-'

    st.markdown('')
    # 結果卡片
    _r1, _r2, _r3 = st.columns(3)
    for _col_r, _val, _clr, _label in [
            (_r1, _val_bear, '#ef4444', '悲觀'),
            (_r2, _val_base, '#facc15', '合理'),
            (_r3, _val_bull, '#22c55e', '樂觀')]:
        _d = (close - _val) / _val * 100 if _val else 0
        _dc = '#ef4444' if _d > 0 else '#22c55e'
        _col_r.markdown(
            f'<div style="border:1px solid {_clr};border-radius:10px;padding:12px 14px;background:#0d1117;text-align:center">'
            f'<div style="font-size:11px;color:#94a3b8;margin-bottom:4px">{_label}合理股價</div>'
            f'<div style="font-size:26px;font-weight:700;color:{_clr}">{_val:,}</div>'
            f'<div style="font-size:11px;color:#94a3b8;margin-top:4px">現價 {close:,.0f} 元</div>'
            f'<div style="font-size:13px;color:{_dc};margin-top:2px">{_d:+.1f}%</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.markdown('')

    # 視覺化對比圖
    fig_val = go.Figure()
    fig_val.add_trace(go.Bar(
        x=['悲觀', '合理', '樂觀'], y=[_val_bear, _val_base, _val_bull],
        marker_color=['#ef4444', '#facc15', '#22c55e'], opacity=0.75,
        text=[f'{v:,}' for v in [_val_bear, _val_base, _val_bull]],
        textposition='outside', textfont=dict(color='#e2e8f0', size=12)
    ))
    fig_val.add_hline(
        y=close, line_color='#a855f7', line_width=2, line_dash='dash',
        annotation_text=f'現價 {close:,.0f}',
        annotation_font_color='#a855f7', annotation_font_size=12
    )
    fig_val.update_layout(
        height=240, paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
        font=dict(color='#e2e8f0', size=12),
        margin=dict(l=0, r=80, t=40, b=0),
        yaxis=dict(showgrid=True, gridcolor='#252a38', tickformat=','),
        showlegend=False
    )
    show_chart(fig_val)

    # 總結文字
    if close and _val_base:
        if   close > _val_bull: st.error(  f'⚠️ 現價 {close:,} 元高於樂觀估值 {_val_bull:,} 元（{(close-_val_bull)/_val_bull*100:+.1f}%），估值明顯偏貴')
        elif close > _val_base: st.warning(f'📈 現價 {close:,} 元高於合理估值 {_val_base:,} 元（{(close-_val_base)/_val_base*100:+.1f}%），略微偏貴')
        elif close > _val_bear: st.success(f'✅ 現價 {close:,} 元介於悲觀與合理估值之間，估值合理偏低')
        else:                   st.success(f'🟢 現價 {close:,} 元低於悲觀估值 {_val_bear:,} 元，極度低估（或基本面有疑慮，請確認 EPS）')


# ── 頁籤四：籌碼面 ──────────────────────
def render_chips(result, code, name, chips_list, market=None, ownership_override=None, prices=None):
    st.markdown('#### 三大法人')

    if not chips_list:
        if market == 'TPEx':
            st.info(
                '**上櫃股票不支援籌碼面資料。**\n\n'
                '台灣證交所（TWSE）T86 法人買賣超 API 僅涵蓋上市股；'
                '櫃買中心目前未開放對應的逐日法人買賣超歷史查詢介面，'
                '因此上櫃股（TPEx）的三大法人、融資融券資料暫無法取得。'
            )
        else:
            st.warning('籌碼資料不足，請先更新資料')
        return

    recent5  = chips_list[-5:]  if len(chips_list) >= 5  else chips_list
    recent20 = chips_list[-20:] if len(chips_list) >= 20 else chips_list
    recent65 = chips_list[-65:] if len(chips_list) >= 65 else chips_list

    foreign_net5  = sum(r.get('foreign_net', 0) for r in recent5)
    foreign_net20 = sum(r.get('foreign_net', 0) for r in recent20)
    trust_net5    = sum(r.get('trust_net',   0) for r in recent5)
    dealer_net5   = sum(r.get('dealer_net',  0) for r in recent5)

    # 近3個月買超天數統計
    foreign_buy_days = sum(1 for r in recent65 if r.get('foreign_net', 0) > 0)
    foreign_sell_days = len(recent65) - foreign_buy_days

    col1, col2, col3 = st.columns(3)
    with col1:
        color = '#ef4444' if foreign_net5 > 0 else '#22c55e'
        st.markdown(f'**外資近5個交易日**')
        st.markdown(f'<span style="color:{color};font-size:20px;font-weight:700">'
                    f'{foreign_net5:+,}張</span>', unsafe_allow_html=True)
        st.caption(f'近20個交易日（1個月）：{foreign_net20:+,}張')
        st.caption(f'近3個月：買超{foreign_buy_days}天 / 賣超{foreign_sell_days}天')
        if foreign_net5 > 10000:
            st.success('外資大量買超，法人積極佈局，是強烈正面訊號。')
        elif foreign_net5 > 3000:
            st.success('外資買超，法人偏多，籌碼面偏正面。')
        elif foreign_net5 > 0:
            st.info('外資小幅買超，法人態度偏多但力道不強。')
        elif foreign_net5 > -3000:
            st.warning('外資小幅賣超，法人態度偏空但力道不強。')
        else:
            st.error('外資大量賣超，法人積極出脫，需特別注意。')

    with col2:
        color = '#ef4444' if trust_net5 > 0 else '#22c55e'
        st.markdown('**投信近5個交易日**')
        st.markdown(f'<span style="color:{color};font-size:20px;font-weight:700">'
                    f'{trust_net5:+,}張</span>', unsafe_allow_html=True)
        if trust_net5 > 1000:
            st.success('投信積極買超，國內法人看好。')
        elif trust_net5 > 0:
            st.info('投信小幅買超。')
        elif trust_net5 > -1000:
            st.warning('投信小幅賣超。')
        else:
            st.error('投信積極賣超，國內法人看空。')

    with col3:
        color = '#ef4444' if dealer_net5 > 0 else '#22c55e'
        st.markdown('**自營商近5個交易日**')
        st.markdown(f'<span style="color:{color};font-size:20px;font-weight:700">'
                    f'{dealer_net5:+,}張</span>', unsafe_allow_html=True)
        st.caption('自營商為短線操作，參考權重較低')

    # ── 三大法人歷史走勢圖 ──
    if len(chips_list) < 5:
        st.info('籌碼歷史資料不足（需至少 5 個交易日），請在本機更新資料後同步。')
    elif len(chips_list) >= 5:
        dates_c   = [r['date'] for r in recent65]
        f_nets    = [r.get('foreign_net', 0) for r in recent65]
        t_nets    = [r.get('trust_net',   0) for r in recent65]
        d_nets    = [r.get('dealer_net',  0) for r in recent65]

        fig_chips = go.Figure()
        fig_chips.add_trace(go.Bar(
            x=dates_c, y=f_nets, name='外資',
            marker_color='#f97316', opacity=0.85
        ))
        fig_chips.add_trace(go.Scatter(
            x=dates_c, y=t_nets, name='投信',
            mode='lines+markers', line=dict(color='#38bdf8', width=2),
            marker=dict(size=4)
        ))
        if any(v != 0 for v in d_nets):
            fig_chips.add_trace(go.Scatter(
                x=dates_c, y=d_nets, name='自營商',
                mode='lines', line=dict(color='#a78bfa', width=1.5, dash='dot')
            ))
        fig_chips.add_hline(y=0, line_color='#475569', line_width=1)
        fig_chips.update_layout(
            title=dict(text=''),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#e2e8f0'), height=300,
            margin=dict(l=0, r=0, t=40, b=0),
            legend=dict(orientation='h', y=1.0, x=0, bgcolor='rgba(0,0,0,0)'),
            xaxis=dict(gridcolor='#2a2f3e'),
            yaxis=dict(gridcolor='#2a2f3e', tickformat=',d')
        )
        st.markdown('**三大法人每日淨買賣超（張）**')
        show_chart(fig_chips)

        # ── 個股籌碼判斷 ──────────────────────
        _ck_date = chips_list[-1].get('date', '')          # 資料日期
        _ck_f1   = chips_list[-1].get('foreign_net', 0)   # 最新外資
        _ck_t1   = chips_list[-1].get('trust_net',   0)   # 最新投信
        _ck_f5   = foreign_net5                            # 近5日外資累計
        _ck_t5   = trust_net5                              # 近5日投信累計

        # 外資近3日方向
        _ck_f3   = [r.get('foreign_net', 0) for r in chips_list[-3:]] if len(chips_list) >= 3 else []
        _ck_f3_buy  = sum(1 for v in _ck_f3 if v > 0)
        _ck_f3_sell = sum(1 for v in _ck_f3 if v < 0)

        _ck_msgs = []

        # 外資最新日
        if _ck_f1 >= 5000:
            _ck_msgs.append(('🟢', f'外資大量買超 **+{_ck_f1:,} 張**（{_ck_date}），主力積極布局'))
        elif _ck_f1 >= 1000:
            _ck_msgs.append(('🟢', f'外資買超 +{_ck_f1:,} 張（{_ck_date}），籌碼流入'))
        elif _ck_f1 >= 300:
            _ck_msgs.append(('🟢', f'外資小幅買超 +{_ck_f1:,} 張（{_ck_date}）'))
        elif _ck_f1 <= -5000:
            _ck_msgs.append(('🔴', f'外資大量賣超 **{_ck_f1:,} 張**（{_ck_date}），主力明顯出脫'))
        elif _ck_f1 <= -1000:
            _ck_msgs.append(('🔴', f'外資賣超 {_ck_f1:,} 張（{_ck_date}），籌碼流出'))
        elif _ck_f1 <= -300:
            _ck_msgs.append(('🟡', f'外資小幅賣超 {_ck_f1:,} 張（{_ck_date}）'))
        else:
            _ck_msgs.append(('⚪', f'外資近乎中性（{_ck_date}，{_ck_f1:+,} 張）'))

        # 外資近5日累計
        if _ck_f5 >= 3000:
            _ck_msgs.append(('🟢', f'外資近5日累計買超 +{_ck_f5:,} 張，持續布局'))
        elif _ck_f5 <= -3000:
            _ck_msgs.append(('🔴', f'外資近5日累計賣超 {_ck_f5:,} 張，持續調節'))

        # 外資連續方向
        if len(_ck_f3) == 3:
            if _ck_f3_buy == 3:
                _ck_msgs.append(('🟢', f'外資連續 3 日買超（{_ck_f3[0]:+,} / {_ck_f3[1]:+,} / {_ck_f3[2]:+,}），動能持續'))
            elif _ck_f3_sell == 3:
                _ck_msgs.append(('🔴', f'外資連續 3 日賣超（{_ck_f3[0]:+,} / {_ck_f3[1]:+,} / {_ck_f3[2]:+,}），持續出脫'))

        # 投信方向
        if _ck_t1 >= 1000:
            _ck_msgs.append(('🟢', f'投信買超 +{_ck_t1:,} 張（{_ck_date}），國內法人偏多'))
        elif _ck_t1 >= 200:
            _ck_msgs.append(('🟢', f'投信小幅買超 +{_ck_t1:,} 張（{_ck_date}）'))
        elif _ck_t1 <= -1000:
            _ck_msgs.append(('🔴', f'投信賣超 {_ck_t1:,} 張（{_ck_date}），國內法人偏空'))
        elif _ck_t1 <= -200:
            _ck_msgs.append(('🟡', f'投信小幅賣超 {_ck_t1:,} 張（{_ck_date}）'))

        # 外資+投信合計近5日
        _ck_fi5 = _ck_f5 + _ck_t5
        if _ck_fi5 >= 5000:
            _ck_msgs.append(('🟢', f'外資＋投信近5日合計買超 +{_ck_fi5:,} 張，法人共同偏多'))
        elif _ck_fi5 <= -5000:
            _ck_msgs.append(('🔴', f'外資＋投信近5日合計賣超 {_ck_fi5:,} 張，法人共同偏空'))

        # 顯示訊號
        for _ick, _imsg in _ck_msgs:
            _icolor = '#22c55e' if _ick == '🟢' else '#ef4444' if _ick == '🔴' else '#f59e0b' if _ick == '🟡' else '#475569'
            st.markdown(
                f'<div style="padding:5px 12px;border-left:3px solid {_icolor};margin-bottom:4px;font-size:13px">'
                f'{_ick} {_imsg}</div>', unsafe_allow_html=True)

        # 總結
        _ck_bull = sum(1 for m in _ck_msgs if m[0] == '🟢')
        _ck_bear = sum(1 for m in _ck_msgs if m[0] == '🔴')
        # 以外資近5日累計為主要依據
        if _ck_f5 >= 5000 or (_ck_f5 > 0 and _ck_bull > _ck_bear + 1):
            _ckv, _ckb = '#22c55e', '#0a1a0a'
            _ck_verdict = f'🟢 **籌碼偏多**：外資持續買進，法人態度積極，籌碼面有利多方。'
        elif _ck_f5 >= 1000 or _ck_bull > _ck_bear:
            _ckv, _ckb = '#4ade80', '#0a150a'
            _ck_verdict = f'🟢 **籌碼略偏多**：外資小幅淨買，法人態度偏正面。'
        elif _ck_f5 <= -5000 or (_ck_f5 < 0 and _ck_bear > _ck_bull + 1):
            _ckv, _ckb = '#ef4444', '#2d0a0a'
            _ck_verdict = f'🔴 **籌碼偏空**：外資持續賣出，法人調節明顯，籌碼面承壓。'
        elif _ck_f5 <= -1000 or _ck_bear > _ck_bull:
            _ckv, _ckb = '#f97316', '#2d1500'
            _ck_verdict = f'🟡 **籌碼略偏空**：外資小幅淨賣，法人態度偏保守。'
        else:
            _ckv, _ckb = '#94a3b8', '#1a1f2e'
            _ck_verdict = f'⚪ **籌碼中性**：外資買賣超方向不明確，靜待下一步動作。'

        st.markdown(
            f'<div style="background:{_ckb};border:2px solid {_ckv};border-radius:8px;'
            f'padding:12px 16px;margin-top:8px">'
            f'<span style="color:{_ckv};font-size:14px">{_ck_verdict}</span></div>',
            unsafe_allow_html=True)
        st.markdown('')

    st.markdown('---')
    st.markdown('#### 融資融券')

    # 取最近有融資融券資料的那筆（避免今日法人已更新但融資還未更新導致顯示0）
    margin_rows = [r for r in chips_list if r.get('margin_balance', 0) > 0]
    short_rows  = [r for r in chips_list if r.get('short_balance',  0) > 0]

    col1, col2 = st.columns(2)
    with col1:
        if margin_rows:
            margin_now  = margin_rows[-1].get('margin_balance', 0)
            margin_20   = margin_rows[-20].get('margin_balance', 0) if len(margin_rows) >= 20 else margin_rows[0].get('margin_balance', 0)
            margin_chg  = ((margin_now - margin_20) / margin_20 * 100) if margin_20 > 0 else 0
            chg_color   = '#22c55e' if margin_chg < 0 else '#ef4444'
            st.markdown('**融資餘額**')
            st.metric('目前融資餘額', f'{margin_now:,}張',
                      delta=f'{margin_chg:+.1f}% 較20個交易日前')
            st.info(f'融資是投資人向券商借錢買股票。'
                    f'融資餘額{"減少" if margin_chg < 0 else "增加"}{abs(margin_chg):.1f}%，'
                    f'{"代表借錢追高行為減少，籌碼趨穩，偏正面。" if margin_chg < 0 else "代表借錢追高行為增加，需留意斷頭風險。"}')

    with col2:
        if short_rows:
            short_now = short_rows[-1].get('short_balance', 0)
            short_20  = short_rows[-20].get('short_balance', 0) if len(short_rows) >= 20 else short_rows[0].get('short_balance', 0)
            short_chg = ((short_now - short_20) / short_20 * 100) if short_20 > 0 else 0
            st.markdown('**融券餘額**')
            st.metric('目前融券餘額', f'{short_now:,}張',
                      delta=f'{short_chg:+.1f}% 較20個交易日前')
            st.info(f'融券是投資人借股票來賣（放空）。'
                    f'融券{"增加" if short_chg > 0 else "減少"}{abs(short_chg):.1f}%，'
                    f'{"代表看空的投資人增加，需注意。" if short_chg > 0 else "代表空方回補，偏正面。"}')

    # ── 融資融券歷史走勢圖 ──
    margin_vals = [r.get('margin_balance', 0) for r in recent65]
    short_vals  = [r.get('short_balance',  0) for r in recent65]
    if any(v > 0 for v in margin_vals) or any(v > 0 for v in short_vals):
        dates_m = [r['date'] for r in recent65]
        fig_margin = make_subplots(specs=[[{'secondary_y': True}]])
        fig_margin.add_trace(go.Scatter(
            x=dates_m, y=margin_vals, name='融資餘額',
            mode='lines', fill='tozeroy',
            line=dict(color='#ef4444', width=2),
            fillcolor='rgba(239,68,68,0.15)'
        ), secondary_y=False)
        fig_margin.add_trace(go.Scatter(
            x=dates_m, y=short_vals, name='融券餘額',
            mode='lines', fill='tozeroy',
            line=dict(color='#38bdf8', width=2),
            fillcolor='rgba(56,189,248,0.15)'
        ), secondary_y=True)
        fig_margin.update_layout(
            title=dict(text=''),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#e2e8f0'), height=280,
            margin=dict(l=0, r=0, t=40, b=0),
            legend=dict(orientation='h', y=1.0, x=0, bgcolor='rgba(0,0,0,0)'),
            xaxis=dict(gridcolor='#2a2f3e'),
        )
        st.markdown('**融資／融券餘額歷史（張）**')
        fig_margin.update_yaxes(
            title_text='融資餘額（張）', gridcolor='#2a2f3e',
            tickformat=',d', secondary_y=False)
        fig_margin.update_yaxes(
            title_text='融券餘額（張）', gridcolor='#2a2f3e',
            tickformat=',d', secondary_y=True)
        show_chart(fig_margin)
    else:
        st.caption('融資融券歷史資料不足，請先按手動更新補齊歷史資料')

    # ── 軋空風險警示 ──────────────────────────
    _sq = _check_short_squeeze(prices, chips_list) if prices else None
    if _sq and margin_rows and short_rows:
        _sq_margin = margin_rows[-1].get('margin_balance', 0) or 0
        _sq_short  = short_rows[-1].get('short_balance',  0) or 0
        _sq_xr     = _sq_short / _sq_margin * 100 if _sq_margin > 0 else 0
        _sq_p5     = prices[-min(6, len(prices))]['close'] if prices else 0
        _sq_pnow   = prices[-1]['close'] if prices else 0
        _sq_chg5   = (_sq_pnow - _sq_p5) / _sq_p5 * 100 if _sq_p5 > 0 else 0
        _sq_s5ago  = chips_list[-min(5, len(chips_list))].get('short_balance', _sq_short) or _sq_short
        _sq_strend = (_sq_short - _sq_s5ago) / _sq_s5ago * 100 if _sq_s5ago > 0 else 0
        if _sq == 'squeezing':
            _sq_bg, _sq_bc = '#0a2010', '#22c55e'
            _sq_title = '🌀 軋空進行中'
            _sq_desc  = '高空單 + 近期大漲 + 融券持續回補，軋空已在進行，上漲動能強，留意追高風險'
        else:
            _sq_bg, _sq_bc = '#1a1505', '#f59e0b'
            _sq_title = '⚡ 軋空風險'
            _sq_desc  = '高券資比 + 股價啟動，若多頭持續將迫使空方回補，潛在上漲加速動能'
        st.markdown(
            f'<div style="background:{_sq_bg};border-left:5px solid {_sq_bc};'
            f'border-radius:8px;padding:12px 16px;margin:10px 0 12px 0">'
            f'<div style="font-size:15px;font-weight:700;color:{_sq_bc};margin-bottom:8px">'
            f'{_sq_title}</div>'
            f'<div style="display:flex;gap:24px;font-size:13px;color:#d4e4ff;margin-bottom:8px">'
            f'<span>券資比 <b style="color:{_sq_bc}">{_sq_xr:.1f}%</b></span>'
            f'<span>5日漲幅 <b style="color:{"#ef4444" if _sq_chg5>=0 else "#22c55e"}">{_sq_chg5:+.1f}%</b></span>'
            f'<span>融券5日 <b style="color:{"#22c55e" if _sq_strend<0 else "#ef4444"}">{_sq_strend:+.1f}%</b></span>'
            f'</div>'
            f'<div style="font-size:12px;color:#94a3b8">{_sq_desc}</div>'
            f'</div>',
            unsafe_allow_html=True)

    st.markdown('---')
    # ── 持股結構 + ETF 持股（同一排）──
    # 外資持股%（優先用傳入的 ownership_override，確保雲端與評分來源一致）
    _own = ownership_override if ownership_override is not None else get_ownership(code)
    _fp  = round(_own['foreign_pct'], 1) if _own else None
    if _fp is not None:
        ownership = {
            'foreign':  _fp,
            'trust':    5,
            'dealer':   2,
            'director': 12,
            'retail':   max(0, 100 - _fp - 5 - 2 - 12),
        }
    else:
        ownership = {'foreign': 52, 'trust': 5, 'dealer': 2, 'director': 12, 'retail': 29}
    st.markdown('---')

    # ── ETF 持股 ──────────────────────────────────────────────────────────
    # ┌─────────────────────────────────────────────────────────────────────┐
    # │  【資料來源說明 & 維護注意事項】                                         │
    # │                                                                     │
    # │  顯示優先順序：                                                        │
    # │    A. 資料庫即時資料（get_etf_holders）— 最準確，需先抓取               │
    # │    B. 下方 _ETF_FALLBACK 備援資料     — 程式碼內手動維護               │
    # │    C. 完全無資料，顯示抓取按鈕                                          │
    # │                                                                     │
    # │  關於即時抓取（情況A）：                                                │
    # │    • 曾試過 FinMind API：免費版無 ETF 成分股資料集（2026/05）           │
    # │    • 曾試過 TWSE OpenAPI / T201U：全部回傳 HTML，程式無法解析           │
    # │    • 結論：目前無法免費自動取得即時 ETF 成分股資料                       │
    # │    • 若未來 TWSE 或 FinMind 開放，可在 fetcher.py                     │
    # │      的 fetch_etf_holdings() 函式重新啟用對應策略                      │
    # │                                                                     │
    # │  關於備援資料（情況B，_ETF_FALLBACK）：                                 │
    # │    • 資料為人工整理，參考各 ETF 官方公告及公開資訊                        │
    # │    • ETF 成分股每季調整（3、6、9、12月），約 3-6 個月需更新一次           │
    # │    • 更新方式：直接修改下方 _ETF_FALLBACK 字典                          │
    # │    • 涵蓋台股市值前 50 大及常見高息/熱門股，共 40+ 支                    │
    # │    • 上次人工更新：2026/05                                             │
    # └─────────────────────────────────────────────────────────────────────┘
    # 備援資料：常見股票的 ETF 分類（資料庫沒資料時顯示）
    _ETF_FALLBACK = {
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

    etf_holders  = get_etf_holders(code)
    etf_last     = get_etf_last_update()
    close_price  = result['close']
    etf_fallback = _ETF_FALLBACK.get(code, {})

    # ── 兩個圓餅圖同一排 ─────────────────────────────────────────────
    col_own, col_etf = st.columns(2)

    # 左欄：持股結構
    with col_own:
        _own_title = '#### 持股結構'
        if _fp is not None:
            _own_title += f'（外資 {_fp}%，每日更新）'
        else:
            _own_title += '（估算，更新後可見真實外資%）'
        st.markdown(_own_title)
        labels = ['外資', '投信', '自營', '董監', '散戶']
        values = [ownership['foreign'], ownership['trust'],
                  ownership['dealer'], ownership['director'], ownership['retail']]
        colors = ['#38bdf8', '#22c55e', '#f59e0b', '#a78bfa', '#6b7280']
        fig_own = go.Figure(go.Pie(
            labels=labels, values=values,
            marker=dict(colors=colors),
            hole=0.4, textinfo='label+percent'
        ))
        fig_own.update_layout(
            paper_bgcolor='#0d0f12', font=dict(color='#e2e8f0'),
            height=280, margin=dict(l=0, r=0, t=0, b=0), showlegend=True
        )
        show_chart(fig_own)

        # ── 動態判斷文字（依真實資料）──────────────
        if _fp is not None:
            # 外資持股水位判斷
            if _fp >= 60:
                level_msg = f'外資高度持有（{_fp}%），法人長期看好，籌碼集中。'
            elif _fp >= 30:
                level_msg = f'外資持股適中（{_fp}%），有一定法人認同。'
            else:
                level_msg = f'外資持股偏低（{_fp}%），以本土資金為主，波動相對較大。'

            # 近期外資買賣超方向（從 chips_list 讀取）
            recent5_foreign = sum(r.get('foreign_net', 0) for r in chips_list[-5:]) if chips_list else 0
            recent20_foreign = sum(r.get('foreign_net', 0) for r in chips_list[-20:]) if chips_list else 0
            if recent5_foreign > 1000:
                trend_msg = f'近5日外資買超 {recent5_foreign:+,} 張，持續加碼，籌碼偏正面。'
            elif recent5_foreign > 0:
                trend_msg = f'近5日外資小幅買超 {recent5_foreign:+,} 張。'
            elif recent5_foreign > -1000:
                trend_msg = f'近5日外資小幅賣超 {recent5_foreign:+,} 張。'
            else:
                trend_msg = f'近5日外資賣超 {recent5_foreign:+,} 張，法人出脫，需留意。'

            st.caption(f'{level_msg} {trend_msg}')
            st.caption('外資%來源：TWSE MI_QFIIS 每日更新；投信/自營/董監為估算值')
        else:
            st.caption('外資持股比率尚無資料，請先按「手動更新資料」取得真實資料。')

    # 右欄：ETF 持股圓餅圖
    with col_etf:
        st.markdown('#### ETF 持股')
        if etf_holders:
            # 情況A：資料庫即時資料 → 顯示各ETF比例圓餅
            for e in etf_holders:
                e['market_value'] = round(e.get('shares',0) * close_price / 1000) if e.get('shares') and close_price else 0
            pie_data   = etf_holders[:10]
            pie_labels = [f'{e["etf_code"]} {(e["etf_name"] or e["etf_code"])[:6]}' for e in pie_data]
            pie_values = [e['weight'] for e in pie_data]
            if sum(pie_values) > 0:
                fig_ep = go.Figure(go.Pie(
                    labels=pie_labels, values=pie_values, hole=0.4,
                    textinfo='label+percent',
                    marker=dict(colors=['#38bdf8','#22c55e','#f59e0b','#a78bfa','#ef4444',
                                        '#06b6d4','#84cc16','#f97316','#8b5cf6','#ec4899'])
                ))
                fig_ep.update_layout(
                    paper_bgcolor='#0d0f12', font=dict(color='#e2e8f0', size=11),
                    height=280, margin=dict(l=0, r=0, t=0, b=0), showlegend=False
                )
                show_chart(fig_ep)
            st.caption(f'資料來源：TWSE　最後更新：{etf_last[:10] if etf_last else "未知"}')

        elif etf_fallback:
            # 情況B：備援資料 → 顯示類型分布圓餅
            etf_type_labels = ['被動型', '主題型', '主動型']
            etf_type_values = [
                len(etf_fallback.get('passive', [])),
                len(etf_fallback.get('thematic', [])),
                len(etf_fallback.get('active', []))
            ]
            if sum(etf_type_values) > 0:
                fig2 = go.Figure(go.Pie(
                    labels=etf_type_labels, values=etf_type_values,
                    marker=dict(colors=['#38bdf8','#a78bfa','#22c55e']),
                    hole=0.4, textinfo='label+value'
                ))
                fig2.update_layout(
                    paper_bgcolor='#0d0f12', font=dict(color='#e2e8f0'),
                    height=280, margin=dict(l=0, r=0, t=0, b=0), showlegend=True
                )
                show_chart(fig2)
            st.caption('資料來源：參考資料（備援）')

        else:
            # 情況C：無資料（此股票不在備援清單且資料庫無資料）
            st.caption('此股票暫無 ETF 持股資料')

    # ── 圓餅圖下方：ETF 詳細資料 ─────────────────────────────────────
    if etf_holders:
        # 情況A：詳細清單
        top = etf_holders[:20]
        st.markdown(f'**共有 {len(etf_holders)} 支 ETF 持有此股票**，以下顯示持股比例最高前 {len(top)} 支：')
        col_h = st.columns([2, 3, 1.5, 2, 2])
        col_h[0].markdown('**ETF 代號**')
        col_h[1].markdown('**ETF 名稱**')
        col_h[2].markdown('**持股比例**')
        col_h[3].markdown('**持股股數（千股）**')
        col_h[4].markdown('**估算市值（萬元）**')
        for e in top:
            w    = e.get('weight', 0)
            sh   = e.get('shares', 0)
            mv   = e.get('market_value', 0)
            cols = st.columns([2, 3, 1.5, 2, 2])
            cols[0].markdown(f'`{e["etf_code"]}`')
            cols[1].markdown(e['etf_name'] or e['etf_code'])
            bar_w = min(int(w * 3), 100) if w else 0
            cols[2].markdown(
                f'<div style="display:flex;align-items:center;gap:6px">'
                f'<div style="width:{bar_w}px;height:8px;background:#38bdf8;border-radius:4px"></div>'
                f'<span>{w:.2f}%</span></div>', unsafe_allow_html=True)
            cols[3].markdown(f'{sh:,}' if sh else '—')
            cols[4].markdown(f'{mv:,}' if mv else '—')

    elif etf_fallback:
        # 情況B：ETF 卡片
        def _etf_cards(items, color):
            cols = st.columns(3)
            for i, e in enumerate(items):
                with cols[i % 3]:
                    st.markdown(
                        f'<div style="background:#1c2030;border-radius:8px;padding:6px 10px;'
                        f'border:1px solid #252a38;margin-bottom:6px">'
                        f'<div style="font-size:10px;color:#4a5568">{e["code"]}</div>'
                        f'<div style="font-size:12px;font-weight:500">{e["name"]}</div>'
                        f'<div style="font-size:10px;color:{color}">{e["type"]}</div>'
                        f'</div>', unsafe_allow_html=True)

        if etf_fallback.get('passive'):
            st.markdown('**被動型（市值／指數）**')
            _etf_cards(etf_fallback['passive'], '#38bdf8')
        if etf_fallback.get('thematic'):
            st.markdown('**主題型（AI／產業／高息）**')
            _etf_cards(etf_fallback['thematic'], '#a78bfa')
        if etf_fallback.get('active'):
            st.markdown('**主動型**')
            _etf_cards(etf_fallback['active'], '#22c55e')
        if etf_fallback.get('note'):
            st.info(f'💡 {etf_fallback["note"]}')


    # 情況C（無備援資料且資料庫無資料）已在右欄圓餅圖區域顯示提示，此處不重複

# ── 頁籤四：綜合評分 ────────────────────
def render_score(result, code, name, prices=None, fund_data=None, chips_all=None, ownership=None):
    total = result['total_score']
    grade = result['grade']
    ind   = result['indicators']
    close = result['close']

    grade_colors = {
        '強力買進': '#22c55e', '偏多操作': '#86efac',
        '中性觀望': '#facc15', '偏空謹慎': '#f97316',
        '風險偏高': '#ef4444'
    }
    gc = grade_colors.get(grade, '#6b7280')

    # 總分顯示（先佔位，評分歷史計算完後更新趨勢箭頭）
    _grade_ph = st.empty()
    _grade_ph.markdown(
        f'<div class="grade-box" style="border-color:{gc}">'
        f'<div style="font-size:64px;font-weight:700;color:{gc}">{total}</div>'
        f'<div style="font-size:18px;font-weight:600;color:{gc}">{grade}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    # 波動度標示（2026-08新增，純資訊揭露，不影響評分）
    # 分數只反映「體質/方向」，不反映「平常會動多少」，兩者是獨立的面向——
    # 分數再高，若波動度低，短期內也可能不會有明顯漲幅；分數普通但波動度高，短期振幅可能反而更大。
    _vol20 = ind.get('vol20')
    if _vol20 is not None:
        _vlabel, _ = _vol20_label(_vol20)
        st.caption(f'📊 近20日波動度：{_vol20:.1f}（{_vlabel}）（20日日報酬標準差，越大代表平常漲跌幅越劇烈；'
                   f'純資訊參考，不計入評分，高分不代表短期漲幅一定大，低分也不代表不會大幅波動。'
                   f'低/中/高分級依 {VOL20_LOW_CUT}／{VOL20_HIGH_CUT} 門檻，取自404筆歷史交易驗證，日後重新驗證會更新）')

    # ── 評分歷史走勢：個股 + 大盤同圖（總分正下方）──
    if prices and fund_data is not None and chips_all is not None and ownership:
        import plotly.graph_objects as go

        # 個股評分歷史
        # ⚠️ key 需帶資料最新日期（同大盤評分歷史的修正，2026-09-02）：
        # 否則同一 session 內按過「手動更新資料」之後，走勢圖仍停在舊資料。
        _cache_key = f'_score_hist_{code}_{prices[-1]["date"]}'
        if _cache_key not in st.session_state:
            _hist = []
            _STEP, _WIN = 3, 90
            _target_dates = prices[-_WIN::_STEP] if len(prices) > _WIN else prices[::_STEP]
            with st.spinner(f'計算近 {_WIN} 日評分走勢...'):
                for _bar in _target_dates:
                    _d   = _bar['date']
                    _p_s = [p for p in prices    if p['date'] <= _d]
                    _f_s = [f for f in fund_data if f['date'] <= _d]
                    _c_s = [c for c in chips_all if c['date'] <= _d][-65:]
                    if len(_p_s) < 30:
                        continue
                    _r = full_score(_p_s, _f_s, _c_s, ownership)
                    if _r:
                        _hist.append({'date': _d, 'total': _r['total_score'],
                                      'tech': _r['tech_score'], 'fund': _r['fund_score'],
                                      'chips': _r['chip_score']})
            st.session_state[_cache_key] = _hist
        else:
            _hist = st.session_state[_cache_key]

        # 動態補入今日評分（不存快取，每次更新）
        _hist_display = list(_hist)
        _today_price_date = prices[-1]['date'] if prices else None
        if _today_price_date and (not _hist_display or _today_price_date > _hist_display[-1]['date']):
            _chips_for_today = chips_all[-65:] if len(chips_all) > 65 else chips_all
            _r_today = full_score(prices, fund_data, _chips_for_today, ownership)
            if _r_today:
                _hist_display.append({'date': _today_price_date,
                                      'total': _r_today['total_score'],
                                      'tech':  _r_today['tech_score'],
                                      'fund':  _r_today['fund_score'],
                                      'chips': _r_today['chip_score']})

        # 大盤評分歷史（重用大盤分析頁的快取，對齊個股日期區間）
        # key 帶資料日期（見 render_market() 走勢圖區塊說明），取日期最新的一份。
        _ms_keys     = sorted(k for k in st.session_state
                              if k.startswith('_market_score_history_v3_'))
        _ms_hist     = st.session_state.get(_ms_keys[-1], []) if _ms_keys else []
        _ms_by_date  = {h['date']: h['ms'] for h in _ms_hist}

        # ── 計算評分趨勢標籤，更新 grade-box ──
        if len(_hist_display) >= 2:
            _td = _hist_display[-1]['total'] - _hist_display[-2]['total']
            if   _td >= 3:  _ta, _tc = '趨強', '#22c55e'
            elif _td <= -3: _ta, _tc = '趨弱', '#ef4444'
            else:           _ta, _tc = '持穩', '#94a3b8'
            _grade_ph.markdown(
                f'<div class="grade-box" style="border-color:{gc}">'
                f'<div style="font-size:64px;font-weight:700;color:{gc}">{total}</div>'
                f'<div style="font-size:18px;font-weight:600;color:{gc}">{grade}'
                f'&nbsp;&nbsp;<span style="font-size:14px;font-weight:700;color:{_tc};'
                f'background:rgba(0,0,0,0.25);padding:2px 7px;border-radius:4px">{_ta}</span></div>'
                f'</div>',
                unsafe_allow_html=True
            )

        if _hist_display:
            _dates   = [h['date']  for h in _hist_display]
            _totals  = [h['total'] for h in _hist_display]
            # 取大盤評分中對應個股日期的值（找最近日期補齊）
            _ms_dates_sorted = sorted(_ms_by_date.keys())
            def _nearest_ms(d):
                _before = [x for x in _ms_dates_sorted if x <= d]
                return _ms_by_date[_before[-1]] if _before else None
            _mkt_scores = [_nearest_ms(d) for d in _dates]
            _has_mkt    = any(v is not None for v in _mkt_scores)

            _show_sub = st.checkbox('顯示分項走勢（技術／基本面／籌碼）',
                                    key=f'score_hist_sub_{code}')
            fig = go.Figure()

            # 分項走勢（可選）
            if _show_sub:
                fig.add_trace(go.Scatter(x=_dates, y=[h['tech']  for h in _hist_display],
                    name='技術面', line=dict(color='#a855f7', width=1, dash='dot')))
                fig.add_trace(go.Scatter(x=_dates, y=[h['fund']  for h in _hist_display],
                    name='基本面', line=dict(color='#3b82f6', width=1, dash='dot')))
                fig.add_trace(go.Scatter(x=_dates, y=[h['chips'] for h in _hist_display],
                    name='籌碼面', line=dict(color='#f59e0b', width=1, dash='dot')))

            # 個股評分主線（綠/紅點）
            fig.add_trace(go.Scatter(
                x=_dates, y=_totals, name=f'{name} 評分',
                line=dict(color='#22c55e', width=2.5), mode='lines+markers',
                marker=dict(size=5,
                    color=['#22c55e' if s >= 65 else '#ef4444' for s in _totals])))

            # 大盤評分次線（藍色）
            if _has_mkt:
                fig.add_trace(go.Scatter(
                    x=_dates, y=_mkt_scores, name='大盤評分',
                    line=dict(color='#60a5fa', width=1.5, dash='dot'),
                    mode='lines', connectgaps=True))

            # 參考線
            fig.add_hline(y=65, line_dash='dash', line_color='#f97316', line_width=1,
                          annotation_text='個股進場65', annotation_position='left')
            if _has_mkt:
                fig.add_hline(y=70, line_dash='dot', line_color='#22c55e', line_width=1,
                              annotation_text='大盤偏多70', annotation_position='right')
                fig.add_hline(y=45, line_dash='dot', line_color='#ef4444', line_width=1,
                              annotation_text='大盤偏空45', annotation_position='right')

            fig.update_layout(
                height=260, margin=dict(t=10, b=10, l=0, r=60),
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#94a3b8'), yaxis=dict(range=[0, 105]),
                legend=dict(orientation='h', y=1.15))
            fig.update_xaxes(showgrid=False)
            fig.update_yaxes(showgrid=True, gridcolor='#1e293b')
            show_chart(fig, key=f'score_hist_chart_{code}')
            _cap = f'近90日走勢，每3日計算一次；最後一點為今日即時評分。綠點 ≥65分，紅點 <65分。'
            if not _has_mkt:
                _cap += '　｜　大盤評分：請先前往「📊 大盤分析」頁面載入。'
            st.caption(_cap)

            # ── 近7日評分動能 ──
            if len(_hist_display) >= 3:
                _chg7 = _hist_display[-1]['total'] - _hist_display[max(0, len(_hist_display)-3)]['total']
                _mc   = '#ef4444' if _chg7 < -3 else '#22c55e' if _chg7 > 3 else '#94a3b8'
                _desc = ('評分持續趨強' if _chg7 > 5 else '評分小幅趨強' if _chg7 > 2 else
                         '評分持續趨弱' if _chg7 < -5 else '評分小幅趨弱' if _chg7 < -2 else '評分相對持穩')
                st.markdown(
                    f'<div style="display:flex;gap:28px;padding:6px 2px;font-size:13px;color:#8892a4">'
                    f'近7日評分變化：<span style="color:{_mc};font-weight:600">{_chg7:+d}分</span>'
                    f'&nbsp;&nbsp;｜&nbsp;&nbsp;<span style="color:{_mc};font-weight:600">{_desc}</span>'
                    f'</div>',
                    unsafe_allow_html=True
                )

            # ── 買入訊號衰退偵測 ──────────────────────────────────
            if len(_hist_display) >= 3:
                _recent_totals = [h['total'] for h in _hist_display[-5:]]  # 最近5個計算點（約15日）
                _curr_score    = _hist_display[-1]['total']
                _prev_scores   = _recent_totals[:-1]                        # 不含今日的前幾點
                _recent_peak   = max(_prev_scores) if _prev_scores else _curr_score
                _peak_decline  = _curr_score - _recent_peak                  # 負數 = 從峰值下跌

                if _recent_peak >= 65 and _peak_decline <= -5:
                    # 從買入區間的高點明顯下滑
                    if _curr_score >= 65:
                        # 仍在買入門檻之上，但從高點滑落
                        st.markdown(
                            f'<div style="background:#422006;border-left:4px solid #f59e0b;'
                            f'border-radius:6px;padding:10px 14px;margin-top:8px;font-size:13px">'
                            f'<span style="color:#fbbf24;font-weight:700">🟡 買入訊號衰退</span>'
                            f'<span style="color:#d4a14a;margin-left:10px">'
                            f'評分從近期高點 <b>{_recent_peak}</b> 分下滑至 <b>{_curr_score}</b> 分'
                            f'（下滑 {abs(_peak_decline)} 分），仍在買入區間但動能轉弱，留意趨勢轉折</span>'
                            f'</div>',
                            unsafe_allow_html=True
                        )
                    else:
                        # 已跌破買入門檻（65分以下）
                        st.markdown(
                            f'<div style="background:#3f0f0f;border-left:4px solid #ef4444;'
                            f'border-radius:6px;padding:10px 14px;margin-top:8px;font-size:13px">'
                            f'<span style="color:#f87171;font-weight:700">🔴 評分跌破買入門檻</span>'
                            f'<span style="color:#c47070;margin-left:10px">'
                            # ⚠️ 2026-09-17 改：原本寫「考慮減碼或停損」——那**違反這個提示自己的定位**。
                            #    策略F 已回測驗證（851筆）：每次亮燈就出場，扣掉 0.47% 來回成本後
                            #    由賺轉賠（+0.17% 毛EV、勝率僅 26.6%）。十八章明文寫著
                            #    「正確用法是『這檔要特別盯著』，不是『立刻出場』」，但 UI 文字沒跟上。
                            f'從近期高點 <b>{_recent_peak}</b> 分下滑至 <b>{_curr_score}</b> 分'
                            f'（下滑 {abs(_peak_decline)} 分）——<b>這是提醒盯緊，不是出場訊號</b>。'
                            f'出場仍依三項規則：停損單／滿10日評分不足／大盤 +4 警報。'
                            f'（實測：每次亮燈就賣，長期扣成本後是虧的）</span>'
                            f'</div>',
                            unsafe_allow_html=True
                        )
        else:
            st.info('歷史資料不足，無法顯示評分走勢。')

        # ── 個股轉折觀察清單（弱勢→底部觀察；強勢→過熱觀察）──────
        # 與大盤版同一設計：條件判斷非預測。中間地帶（50–64分）不顯示，避免資訊過載。
        # 側邊欄 🎯🔥🌀⚡ 旗標照舊保留（掃描視角）；本清單為深入視角，偵測邏輯對齊。
        _sck_items = []
        _sck_title = None
        if len(prices) >= 30:
            _closes_ck = [p['close'] for p in prices]
            _lows_ck   = [p['low']   for p in prices]
            _vols_ck   = [p.get('volume', 0) for p in prices]
            _vol_ma20_ck = sum(_vols_ck[-20:]) / 20 if len(_vols_ck) >= 20 else None
            _ma20_ck   = ind.get('ma20')
            _bias5_ck  = ind.get('bias5')
            _rsi_ck    = ind.get('rsi')
            # 法人（外資+投信）連續賣超天數與最新動向
            _inst_consec_sell = 0
            for _c in reversed(chips_all):
                if (_c.get('foreign_net', 0) + _c.get('trust_net', 0)) < 0:
                    _inst_consec_sell += 1
                else:
                    break
            _inst_latest = ((chips_all[-1].get('foreign_net', 0) + chips_all[-1].get('trust_net', 0))
                            if chips_all else 0)
            # 融資餘額變化
            _mb_rows_ck = [c.get('margin_balance', 0) for c in chips_all if c.get('margin_balance', 0) > 0]
            _mb_chg20_ck = ((_mb_rows_ck[-1] - _mb_rows_ck[-20]) / _mb_rows_ck[-20] * 100
                            if len(_mb_rows_ck) >= 20 else None)
            _mb_chg5_ck  = ((_mb_rows_ck[-1] - _mb_rows_ck[-6]) / _mb_rows_ck[-6] * 100
                            if len(_mb_rows_ck) >= 6 else None)
            # 評分走勢
            _sc_rising  = (len(_hist_display) >= 3 and
                           _hist_display[-1]['total'] > _hist_display[-2]['total'] >= _hist_display[-3]['total'])
            _recent5_tot = [h['total'] for h in _hist_display[-5:]] if _hist_display else []
            _peak_prev   = max(_recent5_tot[:-1]) if len(_recent5_tot) >= 2 else None
            _sc_decline  = (_peak_prev is not None and _peak_prev >= 65 and
                            _hist_display[-1]['total'] <= _peak_prev - 5)
            _vol_shrink3 = bool(_vol_ma20_ck and len(_vols_ck) >= 3 and
                                all(v < _vol_ma20_ck for v in _vols_ck[-3:]))

            def _sck_row(ok, title, val, plain):
                _ic  = '✅' if ok else '❌'
                _tc2 = '#22c55e' if ok else '#8892a4'
                return (ok,
                        f'<div style="margin:6px 0;font-size:13px;line-height:1.5">'
                        f'{_ic} <b style="color:{_tc2}">{title}</b>'
                        f'<span style="color:#94a3b8">　{val}</span><br>'
                        f'<span style="font-size:11px;color:#64748b">　　白話：{plain}</span></div>')

            if total < 50:
                _sck_title = '🧭 底部轉折觀察清單'
                _sck_sub   = '出現越多 ✅ 代表越接近打底完成；全部 ❌ 代表弱勢尚未止穩'
                _sck_color = '#f97316'
                _sck_items.append(_sck_row(_vol_shrink3, '量縮整理',
                    '近3日量均低於20日均量' if _vol_shrink3 else '量能未明顯萎縮',
                    '想賣的人變少了，賣壓逐漸消化'))
                _ok = (len(_lows_ck) >= 25 and min(_lows_ck[-5:]) > min(_lows_ck[-25:-5]))
                _sck_items.append(_sck_row(_ok, '低點不再創新低',
                    (f'近5日低點 {min(_lows_ck[-5:]):,.1f} vs 前段低點 {min(_lows_ck[-25:-5]):,.1f}'
                     if len(_lows_ck) >= 25 else '資料不足'),
                    '每次下殺都有人接手，底部有支撐'))
                _ok = _inst_consec_sell <= 1
                _sck_items.append(_sck_row(_ok, '法人停止連續賣超',
                    f'外資+投信連續賣超 {_inst_consec_sell} 天',
                    '主要賣壓來源（法人）收手了'))
                _ok = (_mb_chg20_ck is not None and _mb_chg20_ck <= -5)
                _sck_items.append(_sck_row(_ok, '融資餘額明顯下降',
                    (f'近20日 {_mb_chg20_ck:+.1f}%（≤-5% 觸發）'
                     if _mb_chg20_ck is not None else '資料不足'),
                    '借錢買進而套牢的浮動籌碼洗掉了，反彈時上方賣壓變小'))
                _ok = (_ma20_ck is not None and close >= _ma20_ck)
                _sck_items.append(_sck_row(_ok, '站回月線之上',
                    f'股價 {close:,.1f} / 月線 {_ma20_ck:,.1f}' if _ma20_ck else '資料不足',
                    '近一個月買進的人開始解套，心理賣壓減輕'))
                _sck_items.append(_sck_row(_sc_rising, '評分止跌回升',
                    '已連續回升' if _sc_rising else '尚未回升',
                    '綜合訊號連續改善，弱勢可能接近尾聲'))
                _sck_note = ('註：個股受消息面影響大（財報、法說、產業事件），條件再完整也可能單日反轉。'
                             '此清單為輔助確認，重大決策仍應搭配大盤環境與停損紀律。')
            elif total >= 65:
                _sck_title = '🧭 過熱衰竭觀察清單'
                _sck_sub   = '出現越多 ⚠️ 代表漲勢越接近尾聲；全部正常代表多方結構健康'
                _sck_color = '#22c55e'
                _ok = (_bias5_ck is not None and _bias5_ck >= 8)
                _sck_items.append(_sck_row(_ok, '短線乖離過大',
                    (f'BIAS5 {_bias5_ck:+.1f}%（≥+8% 觸發）'
                     if _bias5_ck is not None else '資料不足'),
                    '漲太快、離短線平均成本太遠，容易引來獲利了結賣壓'))
                _ok = (len(_closes_ck) >= 6 and _closes_ck[-1] > _closes_ck[-6] and _vol_shrink3)
                _sck_items.append(_sck_row(_ok, '漲時量縮',
                    '價漲但近3日量縮' if _ok else '未出現',
                    '價格還在漲但買的人變少，可能有人邊漲邊出貨'))
                _ok = _inst_latest < 0
                _sck_items.append(_sck_row(_ok, '法人由買轉賣',
                    f'最新一日外資+投信合計 {_inst_latest:+,} 張',
                    '推升股價的主力（法人）開始收手'))
                _ok = (_mb_chg5_ck is not None and _mb_chg5_ck >= 10)
                _sck_items.append(_sck_row(_ok, '融資急增',
                    (f'近5日 {_mb_chg5_ck:+.1f}%（≥+10% 觸發）'
                     if _mb_chg5_ck is not None else '資料不足'),
                    '散戶借錢追高，籌碼從穩定的大戶換到不穩定的散戶手上'))
                _ok = (_rsi_ck is not None and _rsi_ck >= 80)
                _sck_items.append(_sck_row(_ok, 'RSI 超買',
                    f'RSI {_rsi_ck:.0f}（≥80 觸發）' if _rsi_ck is not None else '資料不足',
                    '短線動能過熱，統計上容易出現回檔修正'))
                _sck_items.append(_sck_row(bool(_sc_decline), '評分從峰值下滑',
                    (f'近期高點 {_peak_prev} → 目前 {_hist_display[-1]["total"]}'
                     if _sc_decline else '未下滑'),
                    '綜合訊號從高檔轉弱（與上方衰退警告連動）'))
                _sck_note = ('註：過熱不等於馬上跌——強勢股可以在過熱狀態續漲一段時間。'
                             '此清單的用途是提醒「逐步調高警覺、檢查停損位」，而非立即賣出訊號。')

        if _sck_title and _sck_items:
            _sck_hit  = sum(1 for ok, _ in _sck_items if ok)
            _sck_html = ''.join(h for _, h in _sck_items)
            # 2026-12-17：改為預設收起。六項都沒有經過回測；其中「評分從峰值下滑」
            # 已實測當出場規則是虧的（十五章策略F）。保留供查看，不佔第一眼位置。
            with st.expander(f'{_sck_title}（{_sck_hit}/{len(_sck_items)} 項）— 未經回測驗證，預設收起',
                             expanded=False):
                st.markdown(
                    f'<div style="background:#141720;border:1px solid #252a38;'
                    f'border-radius:10px;padding:14px 18px;margin-top:12px">'
                    f'<div style="font-size:15px;font-weight:700;color:{_sck_color};margin-bottom:2px">'
                    f'{_sck_title}　<span style="font-size:13px">{_sck_hit} / {len(_sck_items)} 項出現</span></div>'
                    f'<div style="font-size:11px;color:#64748b;margin-bottom:8px">{_sck_sub}</div>'
                    + _sck_html +
                    f'<div style="font-size:11px;color:#475569;margin-top:8px">{_sck_note}</div>'
                    f'<div style="font-size:11px;color:#f59e0b;margin-top:6px">'
                    f'⚠️ 這六項都沒有經過回測，出現幾項不代表離轉折多近；'
                    f'其中「評分從峰值下滑」若當出場規則，實測扣成本後是虧的（策略F）。</div>'
                    f'</div>',
                    unsafe_allow_html=True)

    # 分項評分
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(f'基本面（{round(WEIGHT_FUNDAMENTAL*100):.0f}%）', f'{result["fund_score"]}分')
        for r in result['fund_reasons'][:3]:
            st.caption(f'・{r}')
    with col2:
        st.metric(f'技術面（{round(WEIGHT_TECHNICAL*100):.0f}%）', f'{result["tech_score"]}分')
        for r in result['tech_reasons'][:3]:
            st.caption(f'・{r}')
    with col3:
        st.metric(f'籌碼面（{round(WEIGHT_CHIPS*100):.0f}%）', f'{result["chip_score"]}分')
        for r in result['chip_reasons'][:3]:
            st.caption(f'・{r}')

    st.markdown('---')
    st.markdown('#### 進出場建議')

    buy_low   = ind.get('buy_low')
    buy_high  = ind.get('buy_high')
    target    = ind.get('target')
    stop_loss = ind.get('stop_loss')
    ma20      = ind.get('ma20')
    high_65   = ind.get('high_65')
    bb_upper  = ind.get('bb_upper')

    col1, col2, col3 = st.columns(3)
    with col1:
        if buy_low and buy_high:
            potential = round((buy_high - close) / close * 100, 1) if close else 0
            st.metric('買進參考區間', f'{buy_low}～{buy_high}元')
            st.info(f'計算方式：MA20（{ma20}元）上下各1%。'
                    f'在此區間買進，風險相對較低，'
                    f'因為跌破MA20才代表趨勢改變。')
    with col2:
        if target:
            potential = round((target - close) / close * 100, 1) if close else 0
            st.metric('目標參考價', f'{target}元', delta=f'潛在+{potential}%')
            # ★ 2026-10-08：移除「可考慮分批獲利了結」。
            #   策略C 明文「**不設固定停利**」，這句話與正式規則直接衝突
            #   —— 陷阱48 的同一病根（UI 叫使用者做規則說不要做的事）。
            #   2026-06 的持有天數掃描已測過：20 日 EV 最高，提早出場是扣分的。
            st.info(f'計算方式：近3個月最高點（{high_65}元）'
                    f'與布林上軌（{bb_upper}元）取較低者。'
                    f'　⚠️ **這只是技術面的壓力區參考，不是停利點。**'
                    f'正式規則（策略C）**不設固定停利**——到期時評分仍 ≥65 就續抱，'
                    f'而 2026-10-07 實測確認「續抱」是整個結構裡最值錢的一條'
                    f'（換手 1,102→57 次、成本拖累 -64.6%→-5.3%）。')
    with col3:
        if stop_loss:
            loss_pct = round((stop_loss - close) / close * 100, 1) if close else 0
            st.metric('停損參考價', f'{stop_loss}元', delta=f'{loss_pct}%')
            st.error(f'計算方式：買進區間下緣（{buy_low}元）× 0.90（10%）。'
                     f'跌到此價位代表原先判斷可能是錯的，'
                     f'建議出場保護資金，等待下次機會。')

    st.markdown('---')
    st.markdown('#### 買進條件')
    for c in result['buy_conditions']:
        css = 'condition-pass' if c['status'] == 'pass' else \
              'condition-fail' if c['status'] == 'fail' else 'condition-warn'
        st.markdown(f'<div class="{css}">{c["text"]}</div>',
                    unsafe_allow_html=True)

    st.markdown('#### 出場條件監控')
    for c in result['sell_conditions']:
        css = 'condition-pass' if c['status'] == 'pass' else 'condition-warn'
        st.markdown(f'<div class="{css}">{c["text"]}</div>',
                    unsafe_allow_html=True)

# ── 頁籤五：備註欄 ──────────────────────
def render_notes(result, code, name):
    fund_reasons = result.get('fund_reasons', [])
    tech_reasons = result.get('tech_reasons', [])
    chip_reasons = result.get('chip_reasons', [])
    ind  = result['indicators']
    fund = result['fund']

    # 生成自動摘要
    auto_note = generate_auto_note(
        code, name, result['close'],
        result['total_score'],
        result['fund_score'], result['tech_score'], result['chip_score'],
        fund_reasons, tech_reasons, chip_reasons,
        ind, fund
    )

    st.markdown('#### 系統自動摘要')
    st.markdown(
        f'<div class="note-box">{auto_note.replace(chr(10), "<br>")}</div>',
        unsafe_allow_html=True
    )

    st.markdown('---')
    st.markdown('#### 我的筆記')

    today = datetime.now().strftime('%Y-%m-%d')
    user_note = st.text_area(
        '在此輸入你的觀察和想法',
        height=150,
        placeholder='例如：法說會後外資加碼，持續觀察...',
        key=f'user_note_{code}'   # 隨股票代號變動，換股票時自動清空
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button('💾 儲存筆記', use_container_width=True):
            save_note(code, auto_note, user_note)
            st.success('筆記已儲存')

    st.markdown('---')
    st.markdown('#### 歷史筆記')

    notes = get_notes(code, limit=20)
    if notes:
        st.caption(f'顯示最近 {len(notes)} 筆（最多顯示 20 筆，資料庫無上限）')
        for n in notes:
            title = f"📅 {n['date']}　{n['auto_note'][:30]}..."
            with st.expander(title):
                st.markdown('**系統摘要：**')
                st.text(n['auto_note'])
                if n['user_note']:
                    st.markdown('**我的筆記：**')
                    st.info(n['user_note'])
                # 刪除按鈕
                if st.button('🗑️ 刪除此筆記', key=f'del_note_{n["id"]}'):
                    delete_note(n['id'])
                    st.success('已刪除')
                    st.rerun()
    else:
        st.info('尚無歷史筆記')

# ── 上銀（2049）機器人監控 ──────────────
def _render_hiwin_monitor():
    """上銀（2049）機器人題材轉折監控面板"""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    st.markdown('### 🤖 上銀（2049）｜機器人題材轉折監控')
    st.caption('核心邏輯：毛利率突破 40% → 機器人業務規模化 → 題材股轉獲利股，進場時機確立')

    from database import (get_prices, get_fundamentals, get_chips, get_conn,
                          get_quarterly_financials, get_quarterly_financials_last_period)

    code = '2049'
    prices     = get_prices(code, days=250)
    fund       = get_fundamentals(code, days=600)
    chips_list = get_chips(code, days=65)

    # ── 自動抓取季度財報（本機且距上次更新超過 7 天才重抓）──
    if IS_LOCAL:
        _last_qf = get_quarterly_financials_last_period(code)
        _should_fetch = True
        if _last_qf:
            # 若 cache_key 存在且本次 session 已抓過，跳過
            if st.session_state.get(f'_qf_fetched_{code}'):
                _should_fetch = False
        if _should_fetch:
            try:
                from fetcher import fetch_quarterly_financials
                _n = fetch_quarterly_financials(code, years=4)
                st.session_state[f'_qf_fetched_{code}'] = True
                if _n > 0:
                    st.toast(f'已更新 {code} 季度財報（{_n} 季）', icon='📊')
            except Exception as _qe:
                pass  # 靜默失敗，不影響頁面顯示

    qf_data = get_quarterly_financials(code, quarters=12)

    # ── 即時股價面板 ────────────────────────
    if prices:
        lp  = prices[-1]
        lp2 = prices[-2] if len(prices) >= 2 else lp
        closes = [p['close'] for p in prices]
        hi52 = max(p['high'] for p in prices[-250:]) if len(prices) >= 60 else max(closes)
        lo52 = min(p['low']  for p in prices[-250:]) if len(prices) >= 60 else min(closes)

        def _ma(lst, n):
            return round(sum(lst[-n:]) / min(n, len(lst)), 1) if lst else 0

        ma5  = _ma(closes, 5)
        ma20 = _ma(closes, 20)
        ma60 = _ma(closes, 60)

        chg_color = '#ef4444' if lp['change'] >= 0 else '#22c55e'
        chg_arrow = '▲' if lp['change'] >= 0 else '▼'
        st.markdown(
            f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;'
            f'padding:14px 20px;margin-bottom:12px;">'
            f'<span style="font-size:22px;font-weight:700;color:#e2e8f0">{lp["close"]:,.0f}</span>'
            f'&nbsp;<span style="color:{chg_color};font-size:15px">'
            f'{chg_arrow} {lp["change"]:+.0f} ({lp["change_pct"]:+.2f}%)</span>'
            f'&nbsp;&nbsp;<span style="color:#64748b;font-size:12px">{lp["date"]}</span>'
            f'</div>', unsafe_allow_html=True
        )

        # 技術關鍵價位
        st.markdown('#### 📐 技術面關鍵價位')
        fib_range = hi52 - lo52
        fib382 = round(hi52 - fib_range * 0.382, 0)
        fib500 = round(hi52 - fib_range * 0.500, 0)
        fib618 = round(hi52 - fib_range * 0.618, 0)

        now = lp['close']
        def _signal(val, is_support=True):
            diff = round((now - val) / val * 100, 1)
            if is_support:
                color = '#22c55e' if now > val else '#ef4444'
                label = '守' if now > val else '失守'
            else:
                color = '#ef4444' if now < val else '#22c55e'
                label = '未到' if now < val else '突破'
            return f'<span style="color:{color}">{label}（{diff:+.1f}%）</span>'

        levels = [
            ('MA5',    ma5,   True),
            ('MA20',   ma20,  True),
            ('MA60',   ma60,  True),
            ('Fib 38.2%',  fib382, True),
            ('Fib 50.0%',  fib500, True),
            ('Fib 61.8%',  fib618, True),
            ('52週高點',    hi52,  False),
            ('52週低點',    lo52,  True),
        ]
        rows_html = ''
        for label, val, is_sup in levels:
            rows_html += (
                f'<tr><td style="padding:5px 12px;color:#94a3b8">{label}</td>'
                f'<td style="padding:5px 12px;color:#e2e8f0;font-weight:600">{val:,.0f}</td>'
                f'<td style="padding:5px 12px">{_signal(val, is_sup)}</td></tr>'
            )
        st.markdown(
            f'<table style="width:100%;border-collapse:collapse;background:#0f172a;'
            f'border-radius:8px;overflow:hidden">'
            f'<thead><tr style="background:#1e293b">'
            f'<th style="padding:6px 12px;text-align:left;color:#64748b">指標</th>'
            f'<th style="padding:6px 12px;text-align:left;color:#64748b">價位</th>'
            f'<th style="padding:6px 12px;text-align:left;color:#64748b">狀態</th>'
            f'</tr></thead><tbody>{rows_html}</tbody></table>',
            unsafe_allow_html=True
        )
        st.markdown('')

        # K 線圖（最近 120 天）
        p120 = prices[-120:]
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=[p['date'] for p in p120],
            open=[p['open'] for p in p120],
            high=[p['high'] for p in p120],
            low=[p['low']  for p in p120],
            close=[p['close'] for p in p120],
            name='K線', increasing_line_color='#22c55e',
            decreasing_line_color='#ef4444', showlegend=False
        ))
        c120 = [p['close'] for p in p120]
        d120 = [p['date']  for p in p120]
        def _ma_series(lst, n):
            return [round(sum(lst[max(0,i-n+1):i+1])/min(n,i+1),1) for i in range(len(lst))]
        for n, color, name in [(5,'#f97316','MA5'),(20,'#a855f7','MA20'),(60,'#22c55e','MA60')]:
            fig.add_trace(go.Scatter(x=d120, y=_ma_series(c120, n),
                                     line=dict(color=color, width=1.2), name=name, mode='lines'))
        # 關鍵價位水平線
        for val, lbl, color in [(ma60,'MA60','#22c55e'),(fib618,'Fib 61.8%','#f59e0b'),
                                  (lo52,'52W Low','#ef4444')]:
            fig.add_hline(y=val, line_dash='dot', line_color=color, opacity=0.5,
                          annotation_text=f' {lbl} {val:,.0f}', annotation_position='right')
        fig.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=400,
            margin=dict(l=10, r=80, t=20, b=10),
            legend=dict(orientation='h', y=1.05),
            xaxis_rangeslider_visible=False,
            yaxis=dict(gridcolor='#1e293b'),
            xaxis=dict(gridcolor='#1e293b')
        )
        show_chart(fig, key='hiwin_kline')
    else:
        st.info('尚無 2049 股價資料。請先在自選股加入 2049，並手動更新資料。')

    st.divider()

    # ── 毛利率轉折觀察區 ────────────────────
    st.markdown('#### 📊 毛利率觀察區間（題材→獲利的核心指標）')

    # 從 DB 讀取（已由頁面載入時 fetch_quarterly_financials 自動抓取）
    _gm_data = [{'date': d['period'], 'gm': d['gross_margin']}
                for d in qf_data if d.get('gross_margin') is not None]

    # 手動補充（財報剛公告、yfinance/FinMind 尚未更新時使用）
    with st.expander('✏️ 手動補充或修正毛利率（新財報公告後若自動資料有誤可在此覆蓋）'):
        mc1, mc2, mc3 = st.columns([2, 2, 1])
        with mc1:
            _gm_period = st.selectbox('季度', ['2026Q2','2026Q1','2025Q4','2025Q3','2025Q2','2025Q1','2024Q4'],
                                       key='hiwin_gm_period')
        with mc2:
            _gm_val = st.number_input('毛利率 (%)', min_value=0.0, max_value=100.0,
                                       step=0.1, format='%.1f', key='hiwin_gm_val')
        with mc3:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存至DB', key='btn_hiwin_gm', use_container_width=True):
                if _gm_val > 0:
                    from database import save_quarterly_financials
                    # 若已有該季資料，只更新毛利率欄位
                    _existing_qf = next((d for d in qf_data if d['period'] == _gm_period), None)
                    save_quarterly_financials(
                        code, _gm_period,
                        _existing_qf['revenue'] if _existing_qf else 0,
                        _existing_qf['gross_profit'] if _existing_qf else 0,
                        _gm_val,
                        _existing_qf.get('operating_income') if _existing_qf else None,
                        _existing_qf.get('net_income') if _existing_qf else None,
                    )
                    st.success(f'{_gm_period} 毛利率 {_gm_val:.1f}% 已存入 DB')
                    st.rerun()

    # 轉折閾值定義
    THRESHOLDS = [
        (32, 35, '#64748b', '32-35%', '傳統機械業水準，無機器人貢獻'),
        (35, 38, '#f59e0b', '35-38%', '小量機器人出貨，尚屬題材期'),
        (38, 41, '#3b82f6', '38-41%', '機器人業務規模化，轉折關鍵區'),
        (41, 50, '#22c55e', '41%+',   '✅ 題材轉獲利：積極進場訊號'),
    ]

    # 閾值說明卡
    tcols = st.columns(4)
    for i, (lo, hi, color, label, desc) in enumerate(THRESHOLDS):
        with tcols[i]:
            st.markdown(
                f'<div style="background:{color}22;border:1px solid {color};border-radius:8px;'
                f'padding:10px;text-align:center">'
                f'<div style="color:{color};font-weight:700;font-size:15px">{label}</div>'
                f'<div style="color:#94a3b8;font-size:11px;margin-top:4px">{desc}</div>'
                f'</div>', unsafe_allow_html=True
            )
    st.markdown('')

    if _gm_data:
        _gm_sorted = sorted(_gm_data, key=lambda x: x['date'])
        gm_dates = [d['date'] for d in _gm_sorted]
        gm_vals  = [d['gm']   for d in _gm_sorted]
        gm_colors = []
        for v in gm_vals:
            if v >= 41:   gm_colors.append('#22c55e')
            elif v >= 38: gm_colors.append('#3b82f6')
            elif v >= 35: gm_colors.append('#f59e0b')
            else:         gm_colors.append('#64748b')

        fig_gm = go.Figure()
        fig_gm.add_trace(go.Bar(x=gm_dates, y=gm_vals, marker_color=gm_colors,
                                name='季度毛利率', text=[f'{v:.1f}%' for v in gm_vals],
                                textposition='outside'))
        for threshold, color in [(35,'#f59e0b'),(38,'#3b82f6'),(41,'#22c55e')]:
            fig_gm.add_hline(y=threshold, line_dash='dash', line_color=color, opacity=0.7,
                             annotation_text=f' {threshold}% 門檻', annotation_position='right')
        fig_gm.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=300,
            margin=dict(l=10, r=80, t=20, b=10),
            yaxis=dict(title='毛利率 %', range=[25, max(max(gm_vals)+5, 48)],
                       gridcolor='#1e293b'),
            xaxis=dict(gridcolor='#1e293b')
        )
        show_chart(fig_gm, key='hiwin_gm_chart')

        # 目前位置判斷
        latest_gm = gm_vals[-1]
        if latest_gm >= 41:
            st.success(f'🚀 最新毛利率 {latest_gm:.1f}% — **已超過 41% 門檻，題材轉獲利訊號成立**')
        elif latest_gm >= 38:
            dist = 41 - latest_gm
            st.info(f'📈 最新毛利率 {latest_gm:.1f}% — 轉折關鍵區，距 41% 門檻還差 {dist:.1f} 個百分點')
        elif latest_gm >= 35:
            dist = 41 - latest_gm
            st.warning(f'⏳ 最新毛利率 {latest_gm:.1f}% — 題材觀察期，距轉折門檻 {dist:.1f} 個百分點')
        else:
            st.error(f'📉 最新毛利率 {latest_gm:.1f}% — 傳統水準，機器人業務尚未實質貢獻')
    else:
        st.info('暫無毛利率資料。請展開上方「手動補充」輸入最新財報數字，或等待 yfinance 自動更新。')

    st.divider()

    # ── EPS 轉折點 ────────────────────────
    st.markdown('#### 💹 EPS 轉折點追蹤')
    if fund:
        eps_data = [(d['date'], d['eps_ttm']) for d in fund if d.get('eps_ttm') and d['eps_ttm'] != 0]
        if eps_data:
            eps_dates = [e[0] for e in eps_data[-12:]]
            eps_vals  = [e[1] for e in eps_data[-12:]]
            eps_colors = []
            for i, v in enumerate(eps_vals):
                prev = eps_vals[i-1] if i > 0 else v
                eps_colors.append('#22c55e' if v > prev else '#ef4444')

            fig_eps = go.Figure()
            fig_eps.add_trace(go.Bar(x=eps_dates, y=eps_vals, marker_color=eps_colors,
                                     name='EPS TTM', text=[f'{v:.1f}' for v in eps_vals],
                                     textposition='outside'))
            fig_eps.add_trace(go.Scatter(x=eps_dates, y=eps_vals, mode='lines+markers',
                                         line=dict(color='#60a5fa', width=2),
                                         marker=dict(size=5), name='趨勢'))
            # 找 EPS 低點（轉折點）
            if len(eps_vals) >= 4:
                min_idx = eps_vals.index(min(eps_vals))
                fig_eps.add_annotation(
                    x=eps_dates[min_idx], y=eps_vals[min_idx],
                    text='EPS 低點', showarrow=True, arrowhead=2,
                    arrowcolor='#f59e0b', font=dict(color='#f59e0b', size=11),
                    bgcolor='#1e293b', bordercolor='#f59e0b'
                )
            fig_eps.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)', height=280,
                margin=dict(l=10, r=10, t=20, b=10),
                yaxis=dict(title='EPS TTM', gridcolor='#1e293b', zeroline=True,
                           zerolinecolor='#475569'),
                xaxis=dict(gridcolor='#1e293b')
            )
            show_chart(fig_eps, key='hiwin_eps_chart')

            # EPS 趨勢訊號
            if len(eps_vals) >= 3:
                last3 = eps_vals[-3:]
                if last3[-1] > last3[-2] > last3[-3]:
                    st.success('📈 EPS 連續 3 期回升 — 獲利反轉訊號')
                elif last3[-1] > last3[-2]:
                    st.info('📊 EPS 單期回升 — 觀察是否持續')
                elif last3[-1] < last3[-2]:
                    st.warning('📉 EPS 仍在下滑 — 等待 EPS 低點確認')
    else:
        st.info('暫無基本面資料。')

    st.divider()

    # ── 轉折綜合判斷 ────────────────────────
    st.markdown('#### 🎯 「何時從題材變獲利股」綜合判斷')

    criteria = [
        ('毛利率突破 38%', _gm_data and _gm_data[-1]['gm'] >= 38 if _gm_data else False,
         '機器人業務開始規模化的第一個財務訊號'),
        ('毛利率突破 41%', _gm_data and _gm_data[-1]['gm'] >= 41 if _gm_data else False,
         '獲利股確立門檻（可積極佈局）'),
        ('EPS 回升超過低點 30%', (fund and len([d for d in fund if d.get('eps_ttm','')]) >= 3
                                  and max(d.get('eps_ttm',0) for d in fund[-4:]) >
                                  min(d.get('eps_ttm',0) for d in fund) * 1.3) if fund else False,
         'EPS 明顯脫離低點，基本面改善確認'),
        ('股價站上 MA60', prices and prices[-1]['close'] > _ma([p['close'] for p in prices], 60) if prices else False,
         '趨勢轉多，大資金開始佈局'),
        ('法說會釋出機器人訂單能見度', False, '質性條件：管理層確認 2025-2026 人形機器人量產訂單'),
    ]

    score = sum(1 for _, met, _ in criteria if met)
    total = len(criteria)

    # 進度條
    pct = int(score / total * 100)
    bar_color = '#22c55e' if pct >= 80 else '#f59e0b' if pct >= 50 else '#64748b'
    st.markdown(
        f'<div style="margin-bottom:8px">'
        f'<div style="display:flex;justify-content:space-between;margin-bottom:4px">'
        f'<span style="color:#e2e8f0">轉折進度</span>'
        f'<span style="color:{bar_color};font-weight:700">{score}/{total} 條件達成</span></div>'
        f'<div style="background:#1e293b;border-radius:4px;height:10px">'
        f'<div style="background:{bar_color};width:{pct}%;height:10px;border-radius:4px"></div>'
        f'</div></div>', unsafe_allow_html=True
    )

    for crit, met, desc in criteria:
        icon = '✅' if met else '⬜'
        color = '#22c55e' if met else '#64748b'
        st.markdown(
            f'<div style="display:flex;align-items:flex-start;padding:6px 0;border-bottom:1px solid #1e293b">'
            f'<span style="font-size:16px;margin-right:10px">{icon}</span>'
            f'<div><div style="color:{color};font-weight:600">{crit}</div>'
            f'<div style="color:#64748b;font-size:12px">{desc}</div></div></div>',
            unsafe_allow_html=True
        )

    st.divider()

    # ── 法說會必問重點 ────────────────────
    st.markdown('#### 📋 法說會必問重點')
    qa_items = [
        ('機器人訂單能見度',
         'Q：人形機器人（Tesla Optimus、Figure 等）的滾珠螺桿訂單，目前 NDA 客戶有幾家？量產時程？'
         '\nA 觀察：若能提及「2025H2 試產」或「2026 量產」，題材轉實單；若僅說「洽談中」則仍是題材。'),
        ('ASP 與毛利結構',
         'Q：機器人用滾珠螺桿的 ASP 和毛利率，相較工具機傳統品有多大差異？'
         '\nA 觀察：若 ASP 高出傳統品 3-5 倍以上，且毛利率 > 50%，則整體毛利率轉折時間大幅縮短。'),
        ('機器人業務佔比目標',
         'Q：目標何時機器人相關營收占總體比例超過 15%？'
         '\nA 觀察：15% 是毛利率從 35% 拉升至 38%+ 的臨界點（高毛利品混入效果）。'),
        ('產能擴充時程',
         'Q：精密滾珠螺桿產能是否有瓶頸？擴廠計劃與 capex？'
         '\nA 觀察：若 capex 大幅提升，代表訂單能見度已足夠公司承擔投資風險。'),
        ('競爭格局',
         'Q：NSK、THK 在機器人滾珠螺桿的份額？上銀的技術差異化在哪？'
         '\nA 觀察：上銀要主打小型高精密規格（人形機器人關節用），若能說清楚差異化就代表護城河存在。'),
    ]
    for title, content in qa_items:
        with st.expander(f'❓ {title}'):
            st.markdown(content)


# ── 鴻海（2317）AI Server 監控 ────────────
def _render_foxconn_monitor():
    """鴻海（2317）AI Server 三指標監控面板"""
    import plotly.graph_objects as go
    from database import (get_prices, get_fundamentals, get_chips,
                          get_quarterly_financials, get_quarterly_financials_last_period,
                          get_segment_revenue, save_segment_revenue)
    from datetime import datetime, timedelta

    st.markdown('### 🦊 鴻海（2317）｜AI Server 轉折監控')
    st.caption('三指標同步確認：AI Server 占比上升 ＋ 毛利率回升 ＋ 外資連買 2-3 週 → 佈局訊號')

    code = '2317'
    prices     = get_prices(code, days=250)
    fund       = get_fundamentals(code, days=600)
    chips_list = get_chips(code, days=90)   # 需要較多天數計算週線

    # 自動抓取（一）：季度財報（FinMind / yfinance）
    if IS_LOCAL and not st.session_state.get(f'_qf_fetched_{code}'):
        try:
            from fetcher import fetch_quarterly_financials
            _n = fetch_quarterly_financials(code, years=4)
            st.session_state[f'_qf_fetched_{code}'] = True
            if _n > 0:
                st.toast(f'已更新 {code} 季度財報（{_n} 季）', icon='📊')
        except Exception:
            pass

    # 自動抓取（二）：法說會摘要（BigGo）→ AI Server 占比 + 毛利率
    _biggo_result = None
    if IS_LOCAL and not st.session_state.get(f'_biggo_fetched_{code}'):
        try:
            from fetcher import fetch_foxconn_earnings
            _biggo_result = fetch_foxconn_earnings()
            st.session_state[f'_biggo_fetched_{code}'] = True
            if _biggo_result and not _biggo_result.get('cached'):
                _parts = []
                if _biggo_result.get('ai_server_pct'):
                    _parts.append(f'AI Server {_biggo_result["ai_server_pct"]:.1f}%')
                if _biggo_result.get('gross_margin'):
                    _parts.append(f'毛利率 {_biggo_result["gross_margin"]:.1f}%')
                if _parts:
                    st.toast(f'法說會資料更新：{" / ".join(_parts)}', icon='📋')
        except Exception:
            pass

    qf_data  = get_quarterly_financials(code, quarters=12)
    seg_data = get_segment_revenue(code, 'ai_server', quarters=12)

    # ══ 三指標狀態列 ══════════════════════
    # --- 計算各指標 ---
    # 1. AI Server 占比趨勢
    _ai_trend = '—'
    _ai_color = '#64748b'
    if len(seg_data) >= 2:
        diff = seg_data[-1]['revenue_pct'] - seg_data[-2]['revenue_pct']
        if diff >= 2:
            _ai_trend = f'▲ {diff:+.1f}pp QoQ'; _ai_color = '#22c55e'
        elif diff > 0:
            _ai_trend = f'▲ {diff:+.1f}pp'; _ai_color = '#86efac'
        elif diff < 0:
            _ai_trend = f'▼ {diff:+.1f}pp'; _ai_color = '#ef4444'
        else:
            _ai_trend = '→ 持平'; _ai_color = '#94a3b8'
    _ai_latest = f'{seg_data[-1]["revenue_pct"]:.1f}%' if seg_data else '待輸入'

    # 2. 毛利率趨勢
    _gm_trend = '—'
    _gm_color = '#64748b'
    _gm_vals  = [d['gross_margin'] for d in qf_data if d.get('gross_margin')]
    if len(_gm_vals) >= 2:
        diff = _gm_vals[-1] - _gm_vals[-2]
        if diff >= 0.5:
            _gm_trend = f'▲ {diff:+.1f}pp 上升'; _gm_color = '#22c55e'
        elif diff > 0:
            _gm_trend = f'▲ 微升 {diff:+.2f}pp'; _gm_color = '#86efac'
        elif diff < -0.5:
            _gm_trend = f'▼ {diff:+.1f}pp 下降'; _gm_color = '#ef4444'
        else:
            _gm_trend = '→ 持平'; _gm_color = '#94a3b8'
    _gm_latest = f'{_gm_vals[-1]:.1f}%' if _gm_vals else '自動抓取中'

    # 3. 外資連買週數
    _foreign_weeks, _foreign_color, _foreign_label = _calc_foreign_consecutive_weeks(chips_list)

    # --- 三欄指標卡 ---
    c1, c2, c3 = st.columns(3)
    for col, title, val, trend, color, desc in [
        (c1, '🤖 AI Server 營收占比', _ai_latest, _ai_trend, _ai_color,
         '佔總營收比例，季度法說會公佈'),
        (c2, '📊 毛利率', _gm_latest, _gm_trend, _gm_color,
         '高毛利 AI Server 佔比提升 → 整體毛利率回升'),
        (c3, '🏦 外資連買', f'{_foreign_weeks} 週', _foreign_label, _foreign_color,
         '外資連續淨買超週數（≥2 週為觀察訊號，≥3 週確認）'),
    ]:
        with col:
            st.markdown(
                f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;'
                f'padding:14px;text-align:center">'
                f'<div style="font-size:12px;color:#64748b;margin-bottom:6px">{title}</div>'
                f'<div style="font-size:24px;font-weight:700;color:#e2e8f0">{val}</div>'
                f'<div style="color:{color};font-size:13px;margin-top:4px">{trend}</div>'
                f'<div style="font-size:11px;color:#475569;margin-top:6px">{desc}</div>'
                f'</div>', unsafe_allow_html=True
            )

    # 綜合訊號判斷
    _signals_met = sum([
        bool(seg_data and seg_data[-1]['revenue_pct'] >= 45),
        bool(_gm_vals and _gm_vals[-1] > (_gm_vals[-2] if len(_gm_vals) >= 2 else 0)),
        _foreign_weeks >= 2,
    ])
    _sig_msg = {0: ('⬜ 訊號尚未出現', '#64748b'),
                1: ('🟡 一項訊號確認，持續觀察', '#f59e0b'),
                2: ('🟠 兩項訊號同步，提高關注', '#f97316'),
                3: ('🟢 三項訊號全部確認 — 佈局訊號成立', '#22c55e')}[_signals_met]
    st.markdown(
        f'<div style="background:#0f172a;border:2px solid {_sig_msg[1]};border-radius:8px;'
        f'padding:12px;text-align:center;margin:12px 0;font-weight:700;color:{_sig_msg[1]}">'
        f'{_sig_msg[0]}</div>', unsafe_allow_html=True
    )

    st.divider()

    # ══ AI Server 營收占比 ════════════════
    st.markdown('#### 🤖 AI Server 營收占比')

    # 重新抓取按鈕（法說會資料可能剛更新）
    if IS_LOCAL:
        _fc1, _fc2 = st.columns([4, 1])
        with _fc2:
            if st.button('🔄 重新抓取法說會', key='btn_foxconn_refetch', use_container_width=True):
                with st.spinner('抓取 BigGo 法說會摘要...'):
                    try:
                        from fetcher import fetch_foxconn_earnings
                        _res = fetch_foxconn_earnings(force=True)
                        st.session_state[f'_biggo_fetched_{code}'] = True
                        if _res:
                            st.success(
                                f'{_res["period"]} | '
                                f'AI Server {_res.get("ai_server_pct","—")}% | '
                                f'毛利率 {_res.get("gross_margin","—")}%'
                            )
                        else:
                            st.warning('無法取得資料，請手動輸入')
                    except Exception as _e:
                        st.error(f'失敗：{_e}')
                st.rerun()
        with _fc1:
            if seg_data:
                _last = seg_data[-1]
                st.caption(f'最後更新：{_last["period"]}  AI Server {_last["revenue_pct"]:.1f}%'
                           + (f'（{_last["note"]}）' if _last.get("note") else ''))

    # 手動輸入（法說會資料無法自動取得時備用）
    with st.expander('✏️ 手動輸入或修正 AI Server 占比（自動抓取有誤時使用）'):
        ai1, ai2, ai3, ai4 = st.columns([2, 2, 2, 1])
        with ai1:
            _ai_period = st.selectbox('季度',
                ['2026Q2','2026Q1','2025Q4','2025Q3','2025Q2','2025Q1','2024Q4','2024Q3'],
                key='foxconn_ai_period')
        with ai2:
            _ai_pct = st.number_input('AI Server 占比 (%)', 0.0, 100.0, step=0.5,
                                      format='%.1f', key='foxconn_ai_pct')
        with ai3:
            _ai_note = st.text_input('備註（法說會來源）', key='foxconn_ai_note',
                                     placeholder='e.g. 2026Q1法說會')
        with ai4:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存', key='btn_foxconn_ai', use_container_width=True):
                if _ai_pct > 0:
                    save_segment_revenue(code, _ai_period, 'ai_server', _ai_pct, None, _ai_note)
                    st.success(f'{_ai_period} AI Server {_ai_pct:.1f}% 已存入')
                    st.rerun()

    if seg_data:
        _ai_dates = [d['period'] for d in seg_data]
        _ai_pcts  = [d['revenue_pct'] for d in seg_data]
        _ai_colors_bar = ['#22c55e' if v >= 50 else '#3b82f6' if v >= 40
                          else '#f59e0b' if v >= 30 else '#64748b' for v in _ai_pcts]

        fig_ai = go.Figure()
        fig_ai.add_trace(go.Bar(
            x=_ai_dates, y=_ai_pcts, marker_color=_ai_colors_bar,
            text=[f'{v:.1f}%' for v in _ai_pcts], textposition='outside', name='AI Server 占比'
        ))
        fig_ai.add_trace(go.Scatter(
            x=_ai_dates, y=_ai_pcts, mode='lines+markers',
            line=dict(color='#60a5fa', width=2), marker=dict(size=6), name='趨勢'
        ))
        for threshold, label, color in [(30,'30% 初期','#f59e0b'),(45,'45% 關鍵','#3b82f6'),(60,'60% 主力','#22c55e')]:
            fig_ai.add_hline(y=threshold, line_dash='dash', line_color=color, opacity=0.6,
                             annotation_text=f' {label}', annotation_position='right')
        fig_ai.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=280,
            margin=dict(l=10, r=80, t=20, b=10),
            yaxis=dict(title='%', range=[0, max(max(_ai_pcts)+10, 70)], gridcolor='#1e293b'),
            xaxis=dict(gridcolor='#1e293b')
        )
        show_chart(fig_ai, key='foxconn_ai_chart')
        st.caption('30%：AI Server 崛起期｜45%：毛利率開始明顯受益｜60%：鴻海定位從代工轉 AI infrastructure')
    else:
        st.info('尚無資料。每季法說會後在上方「手動輸入」更新。')

    st.divider()

    # ══ 毛利率趨勢 ════════════════════════
    st.markdown('#### 📊 毛利率趨勢')
    if _gm_vals:
        _gm_periods = [d['period'] for d in qf_data if d.get('gross_margin')]
        _gm_bar_colors = ['#22c55e' if i > 0 and _gm_vals[i] > _gm_vals[i-1]
                          else '#ef4444' if i > 0 and _gm_vals[i] < _gm_vals[i-1]
                          else '#64748b' for i in range(len(_gm_vals))]

        fig_gm = go.Figure()
        fig_gm.add_trace(go.Bar(
            x=_gm_periods, y=_gm_vals, marker_color=_gm_bar_colors,
            text=[f'{v:.1f}%' for v in _gm_vals], textposition='outside', name='毛利率'
        ))
        fig_gm.add_trace(go.Scatter(
            x=_gm_periods, y=_gm_vals, mode='lines+markers',
            line=dict(color='#a855f7', width=2), marker=dict(size=5), name='趨勢'
        ))
        # 鴻海毛利率正常區間 6-8%（代工業）
        fig_gm.add_hrect(y0=6, y1=8, fillcolor='#1e3a5f', opacity=0.3,
                         annotation_text='正常代工區間 6-8%', annotation_position='right')
        fig_gm.add_hline(y=8, line_dash='dot', line_color='#22c55e', opacity=0.7,
                         annotation_text=' 8% 突破門檻', annotation_position='right')
        fig_gm.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=260,
            margin=dict(l=10, r=100, t=20, b=10),
            yaxis=dict(title='毛利率 %', gridcolor='#1e293b'),
            xaxis=dict(gridcolor='#1e293b')
        )
        show_chart(fig_gm, key='foxconn_gm_chart')
        st.caption('鴻海毛利率長期偏低（代工模式），AI Server 高毛利佔比提升後應突破 8%')
    else:
        st.info('季度財報抓取中，請稍後重整頁面，或確認已加入 2317 自選股並手動更新資料。')

    st.divider()

    # ══ 外資籌碼（週線）══════════════════
    st.markdown('#### 🏦 外資籌碼｜連買週數分析')
    if chips_list:
        # 將日線外資籌碼聚合成週（週一為起點）
        from datetime import datetime as _dt
        weekly = {}
        for c in chips_list:
            try:
                d = _dt.strptime(c['date'], '%Y-%m-%d')
                # ISO 週次作為 key
                week_key = d.strftime('%Y-W%W')
                weekly.setdefault(week_key, {'foreign_net': 0, 'dates': []})
                weekly[week_key]['foreign_net'] += c.get('foreign_net', 0)
                weekly[week_key]['dates'].append(c['date'])
            except Exception:
                continue

        weeks_sorted = sorted(weekly.keys())
        week_nets    = [weekly[w]['foreign_net'] for w in weeks_sorted]

        # 計算連買週數（從最近往回數）
        _consec = 0
        for net in reversed(week_nets):
            if net > 0:
                _consec += 1
            else:
                break

        # 週線柱狀圖
        _w_colors = ['#ef4444' if v >= 0 else '#22c55e' for v in week_nets]
        fig_chips = go.Figure()
        fig_chips.add_trace(go.Bar(
            x=weeks_sorted, y=[v / 1000 for v in week_nets],  # 換算為千張
            marker_color=_w_colors, name='外資週淨買超（千張）'
        ))
        # 連買標記區域
        if _consec >= 2:
            fig_chips.add_vrect(
                x0=weeks_sorted[-_consec], x1=weeks_sorted[-1],
                fillcolor='#22c55e', opacity=0.1,
                annotation_text=f' 連買 {_consec} 週', annotation_position='top left',
                annotation_font_color='#22c55e'
            )
        fig_chips.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=260,
            margin=dict(l=10, r=20, t=30, b=10),
            yaxis=dict(title='千張', gridcolor='#1e293b', zeroline=True,
                       zerolinecolor='#475569'),
            xaxis=dict(gridcolor='#1e293b', title='週次')
        )
        show_chart(fig_chips, key='foxconn_chips_chart')

        # 連買訊號說明
        if _consec >= 3:
            st.success(f'✅ 外資連續買超 **{_consec} 週** — 確認訊號，大資金態度明確')
        elif _consec == 2:
            st.info(f'📊 外資連續買超 **{_consec} 週** — 觀察訊號，下週是否延續')
        elif _consec == 1:
            st.warning('⚠️ 外資僅連買 1 週，尚未確認方向')
        else:
            _recent_sell = sum(1 for v in week_nets[-4:] if v < 0)
            st.error(f'❌ 外資近期偏賣（近 4 週有 {_recent_sell} 週賣超）')
    else:
        st.info('尚無籌碼資料。請先加入 2317 自選股並手動更新資料。')


def _calc_foreign_consecutive_weeks(chips_list: list) -> tuple:
    """
    計算外資連續買超週數。
    回傳 (週數, 顏色, 標籤文字)
    """
    if not chips_list:
        return 0, '#64748b', '待資料'

    from datetime import datetime as _dt
    weekly = {}
    for c in chips_list:
        try:
            d = _dt.strptime(c['date'], '%Y-%m-%d')
            wk = d.strftime('%Y-W%W')
            weekly.setdefault(wk, 0)
            weekly[wk] += c.get('foreign_net', 0)
        except Exception:
            continue

    nets = [weekly[w] for w in sorted(weekly.keys())]
    consec = 0
    for net in reversed(nets):
        if net > 0:
            consec += 1
        else:
            break

    if consec >= 3:
        return consec, '#22c55e', f'連買 {consec} 週 ✅'
    elif consec == 2:
        return consec, '#3b82f6', f'連買 {consec} 週 👀'
    elif consec == 1:
        return consec, '#f59e0b', '連買 1 週（觀察）'
    else:
        # 連賣
        sell = 0
        for net in reversed(nets):
            if net < 0: sell += 1
            else: break
        return 0, '#ef4444', f'連賣 {sell} 週'


# ── 鴻勁（7769）AI/HPC 精密零件監控 ──────────
def _render_hongjing_monitor():
    """鴻勁（7769）五指標監控：AI/HPC占比 / 毛利率 / EPS / 產能利用率 / 法說展望"""
    import plotly.graph_objects as go
    from database import (get_chips, get_quarterly_financials,
                          get_segment_revenue, save_segment_revenue)

    code = '7769'
    st.markdown('### 🎯 鴻勁（7769）｜AI/HPC 精密零件成長監控')
    st.caption('五大訊號全確認：AI/HPC占比↑ ＋ 毛利率維持 ＋ EPS超預期 ＋ 產能接近滿載 ＋ 展望上修 → 持續佈局')

    # 自動抓取季度財報（DB 無資料才觸發）
    if IS_LOCAL and not st.session_state.get(f'_qf_fetched_{code}'):
        from database import get_quarterly_financials_last_period
        _has_qf = get_quarterly_financials_last_period(code) is not None
        st.session_state[f'_qf_fetched_{code}'] = True
        if not _has_qf:
            try:
                from fetcher import fetch_quarterly_financials
                _n = fetch_quarterly_financials(code, years=3)
                if _n > 0:
                    st.toast(f'已取得 {code} 季度財報（{_n} 季）', icon='📊')
            except Exception:
                pass

    chips_list   = get_chips(code, days=90)
    qf_data      = get_quarterly_financials(code, quarters=8)
    ai_hpc_data  = get_segment_revenue(code, 'ai_hpc',        quarters=8)
    eps_data     = get_segment_revenue(code, 'quarterly_eps',  quarters=8)
    cap_data     = get_segment_revenue(code, 'capacity_util',  quarters=4)
    guide_data   = get_segment_revenue(code, 'guidance_update', quarters=4)

    # ── 計算五項指標 ──
    # 1. AI/HPC 訂單占比
    _ai_v = ai_hpc_data[-1]['revenue_pct'] if ai_hpc_data else None
    _ai_latest = f'{_ai_v:.1f}%' if _ai_v is not None else '待輸入'
    _ai_trend, _ai_color = '—', '#64748b'
    if len(ai_hpc_data) >= 2:
        _dd = ai_hpc_data[-1]['revenue_pct'] - ai_hpc_data[-2]['revenue_pct']
        if _dd >= 2:   _ai_trend, _ai_color = f'▲ {_dd:+.1f}pp', '#22c55e'
        elif _dd > 0:  _ai_trend, _ai_color = f'▲ {_dd:+.1f}pp', '#86efac'
        elif _dd < 0:  _ai_trend, _ai_color = f'▼ {_dd:+.1f}pp', '#ef4444'
        else:          _ai_trend, _ai_color = '→ 持平', '#94a3b8'

    # 2. 毛利率
    _gm_vals = [d['gross_margin'] for d in qf_data if d.get('gross_margin')]
    _gm_latest = f'{_gm_vals[-1]:.1f}%' if _gm_vals else '待抓取'
    _gm_trend, _gm_color = '—', '#64748b'
    if len(_gm_vals) >= 2:
        _dd = _gm_vals[-1] - _gm_vals[-2]
        if _dd >= 0.5:  _gm_trend, _gm_color = f'▲ {_dd:+.1f}pp', '#22c55e'
        elif _dd > 0:   _gm_trend, _gm_color = f'▲ 微升 {_dd:+.2f}pp', '#86efac'
        elif _dd < -0.5: _gm_trend, _gm_color = f'▼ {_dd:+.1f}pp', '#ef4444'
        else:            _gm_trend, _gm_color = '→ 持平', '#94a3b8'

    # 3. 季度 EPS（直接從 qf_data.net_income 讀，eps_data 只存市場預期 consensus）
    _qf_eps = [{'period': d['period'], 'eps': d['net_income']}
               for d in qf_data if d.get('net_income') is not None]
    # 建立 consensus dict：period → revenue_abs
    _eps_consensus = {d['period']: d.get('revenue_abs') for d in eps_data} if eps_data else {}
    _eps_v = _qf_eps[-1]['eps'] if _qf_eps else None
    _eps_period = _qf_eps[-1]['period'] if _qf_eps else None
    _eps_con = _eps_consensus.get(_eps_period) if _eps_period else None
    _eps_latest = f'NT${_eps_v:.2f}' if _eps_v is not None else '待抓取'
    _eps_trend, _eps_color = '—', '#64748b'
    if _eps_v is not None and _eps_con:
        _beat = _eps_v - _eps_con
        if _beat > 0:   _eps_trend, _eps_color = f'超預期 +{_beat:.2f}', '#22c55e'
        elif _beat < 0: _eps_trend, _eps_color = f'未達預期 {_beat:.2f}', '#ef4444'
        else:           _eps_trend, _eps_color = '符合預期', '#94a3b8'
    elif len(_qf_eps) >= 2:
        _dd = _qf_eps[-1]['eps'] - _qf_eps[-2]['eps']
        if _dd > 0:   _eps_trend, _eps_color = f'QoQ ▲ {_dd:+.2f}', '#22c55e'
        elif _dd < 0: _eps_trend, _eps_color = f'QoQ ▼ {_dd:+.2f}', '#ef4444'

    # 4. 產能利用率
    _cap_v = cap_data[-1]['revenue_pct'] if cap_data else None
    _cap_latest = f'{_cap_v:.0f}%' if _cap_v is not None else '待輸入'
    _cap_color = '#22c55e' if _cap_v and _cap_v >= 90 else '#f59e0b' if _cap_v and _cap_v >= 75 else '#ef4444' if _cap_v else '#64748b'
    _cap_label  = ('🟢 接近滿載' if _cap_v >= 90 else '🟡 正常運行' if _cap_v >= 75 else '🔴 產能偏低') if _cap_v else '—'

    # 5. 法說展望（revenue_pct：1=上修, 0=維持, -1=下修）
    _gv = guide_data[-1]['revenue_pct'] if guide_data else None
    if _gv is None:
        _guide_label, _guide_color = '待確認', '#64748b'
    elif _gv >= 0.5:
        _guide_label, _guide_color = '🟢 上修展望', '#22c55e'
    elif _gv <= -0.5:
        _guide_label, _guide_color = '🔴 下修展望', '#ef4444'
    else:
        _guide_label, _guide_color = '⚪ 維持展望', '#94a3b8'

    # ── 五欄指標卡 ──
    _hj_cols = st.columns(5)
    for _col, _title, _val, _trend, _color in [
        (_hj_cols[0], '⚡ AI/HPC訂單占比', _ai_latest,   _ai_trend,   _ai_color),
        (_hj_cols[1], '📊 毛利率',          _gm_latest,   _gm_trend,   _gm_color),
        (_hj_cols[2], '💰 季度EPS',          _eps_latest,  _eps_trend,  _eps_color),
        (_hj_cols[3], '🏭 產能利用率',       _cap_latest,  _cap_label,  _cap_color),
        (_hj_cols[4], '📢 法說展望',
         _guide_label.split(' ', 1)[-1] if _gv is not None else '待確認',
         guide_data[-1]['period'] if guide_data else '—', _guide_color),
    ]:
        with _col:
            st.markdown(
                f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;'
                f'padding:12px;text-align:center">'
                f'<div style="font-size:11px;color:#64748b;margin-bottom:4px">{_title}</div>'
                f'<div style="font-size:18px;font-weight:700;color:#e2e8f0">{_val}</div>'
                f'<div style="color:{_color};font-size:11px;margin-top:4px">{_trend}</div>'
                f'</div>', unsafe_allow_html=True
            )

    # ── 綜合訊號（5 分制）──
    _sig_n = sum([
        bool(_ai_v and _ai_v >= 50),
        bool(_gm_vals and _gm_vals[-1] >= 55),
        bool(_eps_v and _eps_con and _eps_v >= _eps_con),
        bool(_cap_v and _cap_v >= 90),
        bool(_gv and _gv >= 0.5),
    ])
    _sig_map = {
        0: ('⬜ 尚無訊號確認，持續觀察', '#64748b'),
        1: ('🟡 一項訊號確認', '#f59e0b'),
        2: ('🟡 兩項訊號同步', '#f59e0b'),
        3: ('🟠 三項訊號，可考慮小部位', '#f97316'),
        4: ('🟢 四項訊號確認，積極追蹤', '#22c55e'),
        5: ('🟢 五項全確認 — AI/HPC 成長邏輯完整', '#22c55e'),
    }[_sig_n]
    st.markdown(
        f'<div style="background:#0f172a;border:2px solid {_sig_map[1]};border-radius:8px;'
        f'padding:10px;text-align:center;margin:12px 0;font-weight:700;color:{_sig_map[1]}">'
        f'{_sig_map[0]}</div>', unsafe_allow_html=True
    )

    st.divider()

    # ══ Section 1：AI/HPC 訂單占比 ═══════════════
    st.markdown('#### ⚡ AI/HPC 訂單占比（法說會揭露）')
    with st.expander('✏️ 手動輸入 AI/HPC 訂單占比'):
        _hci1, _hci2, _hci3, _hci4 = st.columns([2, 2, 2, 1])
        with _hci1: _hj_ai_period = st.text_input('季度（如 2026Q2）', key='hj_ai_period', placeholder='2026Q2')
        with _hci2: _hj_ai_pct = st.number_input('AI/HPC 占比 %', 0.0, 100.0, step=0.5, format='%.1f', key='hj_ai_pct')
        with _hci3: _hj_ai_note = st.text_input('備註（法說日期）', key='hj_ai_note')
        with _hci4:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存', key='btn_hj_ai', use_container_width=True):
                if _hj_ai_pct > 0 and _hj_ai_period:
                    save_segment_revenue(code, _hj_ai_period, 'ai_hpc', _hj_ai_pct, None, _hj_ai_note)
                    st.success(f'{_hj_ai_period} AI/HPC {_hj_ai_pct:.1f}% 已存入')
                    st.rerun()

    if ai_hpc_data:
        try:
            fig_ai = go.Figure()
            _hp = [d['period'] for d in ai_hpc_data]
            _hv = [d['revenue_pct'] for d in ai_hpc_data]
            _hc = ['#22c55e' if v >= 60 else '#3b82f6' if v >= 50 else '#f97316' if v >= 40 else '#64748b' for v in _hv]
            fig_ai.add_trace(go.Bar(x=_hp, y=_hv, marker_color=_hc,
                                     marker_line_color='rgba(255,255,255,0.3)', marker_line_width=1,
                                     name='AI/HPC占比'))
            for th, col, lbl in [(60,'#22c55e','60% 強勢'),(50,'#3b82f6','50% 主力')]:
                fig_ai.add_hline(y=th, line_dash='dash', line_color=col, annotation_text=lbl, annotation_position='right')
            fig_ai.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                height=220, margin=dict(l=10, r=80, t=20, b=10),
                yaxis=dict(title='占比 %', gridcolor='#1e293b', range=[0, max(_hv)*1.2]),
                xaxis=dict(gridcolor='#1e293b', type='category'),
            )
            show_chart(fig_ai, key='hj_ai_chart', date_xaxis=False)
        except Exception as _e:
            st.error(f'AI/HPC圖表錯誤：{_e}')
    else:
        st.info('尚無資料，請展開上方手動輸入法說會揭露的 AI/HPC 占比。')

    st.divider()

    # ══ Section 2：毛利率走勢 ═════════════════════
    st.markdown('#### 📊 毛利率走勢（55%+ = 高附加價值維持訊號）')
    _hj_gm_data = [{'x': d['period'], 'y': d['gross_margin']}
                   for d in qf_data if d.get('gross_margin') is not None]

    with st.expander('✏️ 手動輸入毛利率'):
        _hgc1, _hgc2, _hgc3 = st.columns([2, 2, 1])
        with _hgc1: _hj_gm_period = st.text_input('季度', key='hj_gm_period', placeholder='2026Q2')
        with _hgc2: _hj_gm_val = st.number_input('毛利率 %', 0.0, 100.0, step=0.1, format='%.1f', key='hj_gm_val')
        with _hgc3:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存', key='btn_hj_gm', use_container_width=True):
                if _hj_gm_val > 0 and _hj_gm_period:
                    from database import save_quarterly_financials
                    _eq = next((d for d in qf_data if d['period'] == _hj_gm_period), None)
                    save_quarterly_financials(code, _hj_gm_period,
                        _eq['revenue'] if _eq else 0, _eq['gross_profit'] if _eq else 0,
                        _hj_gm_val, _eq['operating_income'] if _eq else 0, _eq['net_income'] if _eq else 0)
                    st.success(f'{_hj_gm_period} 毛利率 {_hj_gm_val:.1f}% 已存入')
                    st.rerun()

    if _hj_gm_data:
        try:
            fig_gm = go.Figure()
            _hgm_ys = [d['y'] for d in _hj_gm_data]
            _hgm_max = max(_hgm_ys) * 1.15
            _hthresh = [50.0, 55.0, 58.0]
            _hzones = [
                (0, _hthresh[0], 'rgba(100,116,139,0.15)', '<50% 偏低'),
                (_hthresh[0], _hthresh[1], 'rgba(249,115,22,0.10)', '50–55% 正常'),
                (_hthresh[1], _hthresh[2], 'rgba(59,130,246,0.10)', '55–58% 偏強'),
                (_hthresh[2], max(_hgm_max, _hthresh[2]+0.1), 'rgba(34,197,94,0.12)', '🟢 58%+ 高附加價值'),
            ]
            for lo, hi, bg, lbl in _hzones:
                fig_gm.add_hrect(y0=lo, y1=hi, fillcolor=bg, opacity=1.0, line_width=0,
                                  annotation_text=lbl, annotation_position='right',
                                  annotation_font=dict(size=10, color='#94a3b8'))
            _hbc = ['#22c55e' if y >= 58 else '#3b82f6' if y >= 55 else '#f97316' if y >= 50 else '#64748b' for y in _hgm_ys]
            fig_gm.add_trace(go.Bar(
                x=[d['x'] for d in _hj_gm_data], y=_hgm_ys, marker_color=_hbc,
                marker_line_color='rgba(255,255,255,0.3)', marker_line_width=1, name='毛利率'
            ))
            for th, col, lbl in [(_hthresh[2],'#22c55e','58%'),(_hthresh[1],'#3b82f6','55%'),(_hthresh[0],'#64748b','50%')]:
                fig_gm.add_hline(y=th, line_dash='dash', line_color=col, annotation_text=lbl, annotation_position='right')
            fig_gm.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                height=260, margin=dict(l=10, r=90, t=20, b=10),
                yaxis=dict(title='毛利率 %', gridcolor='#1e293b',
                           range=[max(0, min(_hgm_ys)-3), max(_hgm_max, 65)]),
                xaxis=dict(gridcolor='#1e293b', type='category'),
            )
            show_chart(fig_gm, key='hj_gm_chart', date_xaxis=False)
            _hlv = _hgm_ys[-1]
            if _hlv >= 58:   st.success(f'🚀 最新毛利率 {_hlv:.1f}% — 高附加價值維持，AI/HPC 定價能力強')
            elif _hlv >= 55: st.info(f'📈 最新毛利率 {_hlv:.1f}% — 偏強，持續觀察是否能突破 58%')
            elif _hlv >= 50: st.caption(f'最新毛利率 {_hlv:.1f}% — 正常水準')
            else:            st.warning(f'⚠️ 最新毛利率 {_hlv:.1f}% — 低於正常，需留意競爭壓力')
        except Exception as _e:
            st.error(f'毛利率圖表錯誤：{_e}')
    else:
        st.info('尚無財報資料，請等待自動抓取或手動輸入。')

    st.divider()

    # ══ Section 3：EPS 追蹤（DB net_income + 手動輸入市場預期）════
    st.markdown('#### 💰 季度 EPS 追蹤（是否超越市場預期）')
    with st.expander('✏️ 輸入市場預期 EPS（Consensus）— 實際值由財報自動讀取'):
        _hec1, _hec2, _hec3 = st.columns([2, 2, 1])
        with _hec1: _hj_eps_period = st.text_input('季度', key='hj_eps_period', placeholder='2026Q2')
        with _hec2: _hj_eps_con_in = st.number_input('市場預期 EPS (NT$)', -50.0, 500.0, step=0.01, format='%.2f',
                                                       key='hj_eps_con', help='法說前分析師共識預期')
        with _hec3:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存', key='btn_hj_eps', use_container_width=True):
                if _hj_eps_period and _hj_eps_con_in != 0:
                    save_segment_revenue(code, _hj_eps_period, 'quarterly_eps',
                                          0.0, _hj_eps_con_in, '市場預期')
                    st.success(f'{_hj_eps_period} 市場預期 EPS NT${_hj_eps_con_in:.2f} 已存入')
                    st.rerun()

    if _qf_eps:
        try:
            fig_eps = go.Figure()
            _ep = [d['period'] for d in _qf_eps]
            _ev = [d['eps'] for d in _qf_eps]
            _ec_map = {d['period']: d.get('revenue_abs') for d in eps_data} if eps_data else {}
            _ecolors = ['#ef4444' if v >= 0 else '#22c55e' for v in _ev]
            fig_eps.add_trace(go.Bar(x=_ep, y=_ev, marker_color=_ecolors,
                                      marker_line_color='rgba(255,255,255,0.3)', marker_line_width=1,
                                      name='季度EPS（實際）'))
            _con_pts = [(p, _ec_map[p]) for p in _ep if _ec_map.get(p)]
            if _con_pts:
                fig_eps.add_trace(go.Scatter(
                    x=[p for p, c in _con_pts], y=[c for p, c in _con_pts],
                    mode='markers', marker_symbol='diamond', marker_size=12,
                    marker_color='#f59e0b', name='市場預期',
                ))
            fig_eps.add_hline(y=0, line_color='#475569', line_width=1)
            fig_eps.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                height=230, margin=dict(l=10, r=20, t=30, b=10),
                yaxis=dict(title='EPS (NT$)', gridcolor='#1e293b'),
                xaxis=dict(gridcolor='#1e293b', type='category'),
                legend=dict(orientation='h', y=1.12, x=0),
            )
            show_chart(fig_eps, key='hj_eps_chart', date_xaxis=False)
            _el = _qf_eps[-1]
            _con_v = _ec_map.get(_el['period'])
            if _con_v:
                _beat = _el['eps'] - _con_v
                if _beat > 0: st.success(f'✅ {_el["period"]} EPS NT${_el["eps"]:.2f}，超越市場預期 +{_beat:.2f}')
                elif _beat < 0: st.warning(f'⚠️ {_el["period"]} EPS NT${_el["eps"]:.2f}，未達市場預期 {_beat:.2f}')
                else: st.info(f'{_el["period"]} EPS NT${_el["eps"]:.2f}，符合市場預期')
            else:
                st.caption(f'最新 {_el["period"]} EPS NT${_el["eps"]:.2f}（尚未輸入市場預期）')
        except Exception as _e:
            st.error(f'EPS圖表錯誤：{_e}')
    else:
        st.info('尚無財報資料，等待自動抓取。')

    st.divider()

    # ══ Section 4：產能利用率 ＋ 法說展望 ════════════
    _hcol_a, _hcol_b = st.columns(2)

    with _hcol_a:
        st.markdown('#### 🏭 產能利用率追蹤')
        with st.expander('✏️ 更新利用率'):
            _hcc1, _hcc2, _hcc3 = st.columns([2, 2, 1])
            with _hcc1: _hj_cap_period = st.text_input('季度', key='hj_cap_period', placeholder='2026Q2')
            with _hcc2: _hj_cap_val = st.number_input('利用率 %', 0.0, 100.0, step=0.5, format='%.1f', key='hj_cap_val')
            with _hcc3:
                st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
                if st.button('儲存', key='btn_hj_cap', use_container_width=True):
                    if _hj_cap_val > 0 and _hj_cap_period:
                        save_segment_revenue(code, _hj_cap_period, 'capacity_util', _hj_cap_val, None, '')
                        st.success(f'{_hj_cap_period} 利用率 {_hj_cap_val:.0f}% 已存入')
                        st.rerun()

        if cap_data:
            _cr = cap_data[-1]['revenue_pct']
            _cap_bg  = '#1a3020' if _cr >= 90 else '#2a2a10' if _cr >= 75 else '#2a1010'
            _cap_fc2 = '#22c55e' if _cr >= 90 else '#f59e0b' if _cr >= 75 else '#ef4444'
            st.markdown(
                f'<div style="background:{_cap_bg};border-radius:10px;padding:24px;text-align:center">'
                f'<div style="font-size:12px;color:#64748b">{cap_data[-1]["period"]} 產能利用率</div>'
                f'<div style="font-size:40px;font-weight:700;color:{_cap_fc2};margin:8px 0">{_cr:.0f}%</div>'
                f'<div style="color:{_cap_fc2};font-size:14px">'
                f'{"🟢 接近滿載（AI需求強勁）" if _cr >= 90 else "🟡 正常運行" if _cr >= 75 else "🔴 產能偏低，需關注訂單"}'
                f'</div></div>', unsafe_allow_html=True
            )
            # 利用率趨勢（如有多筆）
            if len(cap_data) >= 2:
                _cap_trend_txt = ' → '.join(f'{d["period"]} {d["revenue_pct"]:.0f}%' for d in cap_data)
                st.caption(f'趨勢：{_cap_trend_txt}')
        else:
            st.info('尚無資料，請展開上方輸入。')

    with _hcol_b:
        st.markdown('#### 📢 法說展望追蹤')
        with st.expander('✏️ 更新展望'):
            _hgd1, _hgd2, _hgd3 = st.columns([2, 2, 1])
            with _hgd1: _hj_guide_period = st.text_input('季度', key='hj_guide_period', placeholder='2026Q2')
            with _hgd2:
                _hj_guide_sel = st.selectbox('展望動作', ['上修', '維持', '下修'], key='hj_guide_sel')
            with _hgd3:
                st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
                if st.button('儲存', key='btn_hj_guide', use_container_width=True):
                    if _hj_guide_period:
                        _gval = {'上修': 1.0, '維持': 0.0, '下修': -1.0}[_hj_guide_sel]
                        save_segment_revenue(code, _hj_guide_period, 'guidance_update',
                                              _gval, None, _hj_guide_sel)
                        st.success(f'{_hj_guide_period} 展望已記錄為「{_hj_guide_sel}」')
                        st.rerun()

        if guide_data:
            _gl = guide_data[-1]
            _gv2 = round(_gl['revenue_pct'])
            _g_icon, _g_text, _g_fc, _g_bg = {
                1:  ('🟢', '上修全年展望', '#22c55e', '#1a3020'),
                0:  ('⚪', '維持展望', '#94a3b8', '#1e293b'),
                -1: ('🔴', '下修全年展望', '#ef4444', '#2a1010'),
            }.get(_gv2, ('❓', f'值={_gv2}', '#64748b', '#0f172a'))
            st.markdown(
                f'<div style="background:{_g_bg};border-radius:10px;padding:24px;text-align:center">'
                f'<div style="font-size:12px;color:#64748b">{_gl["period"]} 法說展望</div>'
                f'<div style="font-size:36px;margin:8px 0">{_g_icon}</div>'
                f'<div style="font-size:18px;font-weight:700;color:{_g_fc}">{_g_text}</div>'
                f'</div>', unsafe_allow_html=True
            )
            if len(guide_data) > 1:
                _icons = {1: '↑', 0: '→', -1: '↓'}
                st.caption('展望歷史：' + ' → '.join(
                    f'{d["period"]}{_icons.get(round(d["revenue_pct"]), "?")}' for d in guide_data
                ))
        else:
            st.info('尚無資料，請展開上方記錄最新法說展望。')

    st.divider()

    # ── 法說必問清單 ──
    st.markdown('#### 📋 法說會必問清單')
    for _q, _a in [
        ('AI/HPC 訂單目前占整體營收比例？',
         '核心指標。若仍為主要成長來源（50%+且上升）代表 AI 商機持續兌現，是最直接的持股依據。'),
        ('毛利率維持高水準的原因？未來趨勢？',
         '精密零件技術門檻 ＋ 客戶黏著度決定毛利率。若毛利率穩在 30%+ 且逐季上升，代表定價能力強。'),
        ('本季 EPS 是否達到或超越市場預期？',
         '連續超預期是股價強勢的關鍵驅動，確認法說前市場共識，與實際公告比較。'),
        ('目前產能利用率為何？是否有新產能擴充計畫？',
         '接近 90%+ 代表需求強勁且無殺價壓力；若宣布擴產，說明管理層對訂單能見度有信心。'),
        ('全年展望是否再次上修？修正幅度？',
         '同一年度內多次上修是最強的持股訊號，代表 AI 需求持續優於預期且公司無法見頂。'),
    ]:
        with st.expander(f'❓ {_q}'):
            st.markdown(_a)


# ── 台達電（2308）AI 電源監控 ───────────────
def _render_delta_monitor():
    """台達電（2308）三指標監控：毛利率 / AI電源訂單占比 / 外資是否止賣"""
    import plotly.graph_objects as go
    from database import (get_prices, get_chips,
                          get_quarterly_financials, get_segment_revenue, save_segment_revenue)

    st.markdown('### ⚡ 台達電（2308）｜AI 電源轉折監控')
    st.caption('三指標同步確認：AI電源占比上升 ＋ 毛利率突破 32% ＋ 外資止賣轉買 → 佈局訊號')

    code = '2308'
    prices     = get_prices(code, days=250)
    chips_list = get_chips(code, days=90)

    # 自動抓取季度財報（只在 DB 沒有資料時才觸發，避免重複抓取覆蓋正確資料）
    if IS_LOCAL and not st.session_state.get(f'_qf_fetched_{code}'):
        from database import get_quarterly_financials_last_period
        _has_qf = get_quarterly_financials_last_period(code) is not None
        st.session_state[f'_qf_fetched_{code}'] = True  # 每 session 只檢查一次
        if not _has_qf:
            try:
                from fetcher import fetch_quarterly_financials
                _n = fetch_quarterly_financials(code, years=4)
                if _n > 0:
                    st.toast(f'已自動取得 {code} 季度財報（{_n} 季）', icon='📊')
            except Exception:
                pass

    # 自動抓取法說會（BigGo → AI電源占比）
    if IS_LOCAL and not st.session_state.get(f'_biggo_fetched_{code}'):
        try:
            from fetcher import fetch_delta_earnings
            _res = fetch_delta_earnings()
            st.session_state[f'_biggo_fetched_{code}'] = True
            if _res and not _res.get('cached'):
                _parts = []
                if _res.get('ai_power_pct') is not None:
                    _parts.append(f'AI電源 {_res["ai_power_pct"]:.1f}%')
                if _res.get('gross_margin') is not None:
                    _parts.append(f'毛利率 {_res["gross_margin"]:.1f}%')
                if _parts:
                    st.toast(f'法說會資料更新：{" / ".join(_parts)}', icon='📋')
        except Exception:
            pass

    qf_data  = get_quarterly_financials(code, quarters=12)
    seg_data = get_segment_revenue(code, 'ai_power', quarters=12)

    # ══ 計算三指標 ══
    # 1. AI 電源訂單占比趨勢
    _ai_trend = '—'
    _ai_color = '#64748b'
    if len(seg_data) >= 2:
        _d = seg_data[-1]['revenue_pct'] - seg_data[-2]['revenue_pct']
        if _d >= 2:   _ai_trend, _ai_color = f'▲ {_d:+.1f}pp QoQ', '#22c55e'
        elif _d > 0:  _ai_trend, _ai_color = f'▲ {_d:+.1f}pp', '#86efac'
        elif _d < 0:  _ai_trend, _ai_color = f'▼ {_d:+.1f}pp', '#ef4444'
        else:         _ai_trend, _ai_color = '→ 持平', '#94a3b8'
    _ai_latest = f'{seg_data[-1]["revenue_pct"]:.1f}%' if seg_data else '待輸入'

    # 2. 毛利率（台達電現況 34–37%；38%+ = AI電源高毛利主導訊號）
    _gm_vals  = [d['gross_margin'] for d in qf_data if d.get('gross_margin')]
    _gm_trend = '—'
    _gm_color = '#64748b'
    if len(_gm_vals) >= 2:
        _d = _gm_vals[-1] - _gm_vals[-2]
        if _d >= 0.5:  _gm_trend, _gm_color = f'▲ {_d:+.1f}pp 上升', '#22c55e'
        elif _d > 0:   _gm_trend, _gm_color = f'▲ 微升 {_d:+.2f}pp', '#86efac'
        elif _d < -0.5: _gm_trend, _gm_color = f'▼ {_d:+.1f}pp 下降', '#ef4444'
        else:           _gm_trend, _gm_color = '→ 持平', '#94a3b8'
    _gm_latest = f'{_gm_vals[-1]:.1f}%' if _gm_vals else '自動抓取中'

    # 3. 外資方向（止賣判斷）
    _fw, _fc, _fl = _calc_foreign_consecutive_weeks(chips_list)

    # 外資止賣訊號：先看最近 4 週，若前段連賣後轉買 → 止賣成立
    _stopped_selling = False
    if chips_list:
        from datetime import datetime as _dt
        _weekly = {}
        for _c in chips_list:
            try:
                _d2 = _dt.strptime(_c['date'], '%Y-%m-%d')
                _wk = _d2.strftime('%Y-W%W')
                _weekly.setdefault(_wk, 0)
                _weekly[_wk] += _c.get('foreign_net', 0)
            except Exception:
                continue
        _nets = [_weekly[w] for w in sorted(_weekly.keys())]
        # 止賣定義：最近 1 週買超 + 此前至少連賣 2 週
        if len(_nets) >= 3 and _nets[-1] > 0:
            _prev_sell = sum(1 for n in _nets[-4:-1] if n < 0)
            if _prev_sell >= 2:
                _stopped_selling = True

    # ── 三欄指標卡 ──
    c1, c2, c3 = st.columns(3)
    for col, title, val, trend, color, desc in [
        (c1, '⚡ AI 電源訂單占比', _ai_latest, _ai_trend, _ai_color,
         '伺服器電源占總營收比，法說會公佈'),
        (c2, '📊 毛利率', _gm_latest, _gm_trend, _gm_color,
         '38%+ = AI電源高毛利主導（現況 34–37%，持續走高為多）'),
        (c3, '🏦 外資方向', f'{abs(_fw)} 週', _fl, _fc,
         '止賣=先連賣後本週轉買，確認外資態度轉變'),
    ]:
        with col:
            st.markdown(
                f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;'
                f'padding:14px;text-align:center">'
                f'<div style="font-size:12px;color:#64748b;margin-bottom:6px">{title}</div>'
                f'<div style="font-size:24px;font-weight:700;color:#e2e8f0">{val}</div>'
                f'<div style="color:{color};font-size:13px;margin-top:4px">{trend}</div>'
                f'<div style="font-size:11px;color:#475569;margin-top:6px">{desc}</div>'
                f'</div>', unsafe_allow_html=True
            )

    # 止賣特殊提示
    if _stopped_selling:
        st.success('🔔 **外資止賣訊號**：前幾週連賣後本週轉為買超，留意是否延續')

    # 綜合訊號
    _sig_n = sum([
        bool(seg_data and seg_data[-1]['revenue_pct'] >= 35),      # AI電源占比 ≥35%
        bool(_gm_vals and _gm_vals[-1] >= 38),                      # 毛利率突破 38%
        _fw >= 2 or _stopped_selling,                               # 外資連買 2 週或剛止賣
    ])
    _sig_style = {
        0: ('⬜ 訊號尚未出現，持續觀察', '#64748b'),
        1: ('🟡 一項訊號確認，提高關注', '#f59e0b'),
        2: ('🟠 兩項訊號同步，準備佈局', '#f97316'),
        3: ('🟢 三項訊號全部確認 — AI電源轉折成立', '#22c55e'),
    }[_sig_n]
    st.markdown(
        f'<div style="background:#0f172a;border:2px solid {_sig_style[1]};border-radius:8px;'
        f'padding:12px;text-align:center;margin:12px 0;font-weight:700;color:{_sig_style[1]}">'
        f'{_sig_style[0]}</div>', unsafe_allow_html=True
    )

    st.divider()

    # ══ AI 電源訂單占比圖 ════════════════════
    st.markdown('#### ⚡ AI 電源訂單占比（法說會資料）')

    col_refresh, col_btn = st.columns([3, 1])
    with col_btn:
        if IS_LOCAL and st.button('🔄 重新抓取法說會', key='btn_delta_biggo',
                                   use_container_width=True):
            try:
                from fetcher import fetch_delta_earnings
                _r2 = fetch_delta_earnings(force=True)
                st.session_state[f'_biggo_fetched_{code}'] = True
                if _r2:
                    st.success(f'已更新 {_r2.get("period","")} 法說會資料')
                    st.rerun()
                else:
                    st.warning('BigGo 暫無新資料，請手動輸入')
            except Exception as _e:
                st.error(f'失敗：{_e}')

    if seg_data:
        fig_ai = go.Figure()
        _periods = [d['period'] for d in seg_data]
        _pcts    = [d['revenue_pct'] for d in seg_data]
        _colors  = ['#22c55e' if p >= 35 else '#3b82f6' if p >= 25 else '#64748b' for p in _pcts]
        fig_ai.add_trace(go.Bar(x=_periods, y=_pcts, marker_color=_colors, name='AI電源占比'))
        fig_ai.add_hline(y=35, line_dash='dash', line_color='#22c55e',
                         annotation_text='35% 目標', annotation_position='right')
        fig_ai.add_hline(y=25, line_dash='dot', line_color='#94a3b8',
                         annotation_text='25% 觀察線', annotation_position='right')
        fig_ai.update_layout(
            template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)', height=240,
            margin=dict(l=10, r=80, t=20, b=10),
            yaxis=dict(title='占比 %', gridcolor='#1e293b', range=[0, max(_pcts) * 1.2]),
            xaxis=dict(gridcolor='#1e293b'),
        )
        show_chart(fig_ai, key='delta_ai_chart')
    else:
        st.info('尚無資料，BigGo 法說會摘要或手動輸入後顯示。')

    with st.expander('✏️ 手動輸入 AI 電源占比（若 BigGo 未收錄）'):
        _c1, _c2, _c3, _c4 = st.columns([2, 2, 2, 1])
        with _c1:
            _ai_period = st.text_input('季度（如 2026Q2）', key='delta_ai_period',
                                        placeholder='2026Q2')
        with _c2:
            _ai_pct = st.number_input('AI電源占比 %', min_value=0.0, max_value=100.0,
                                       step=0.5, format='%.1f', key='delta_ai_pct')
        with _c3:
            _ai_note = st.text_input('備註', key='delta_ai_note', placeholder='法說會日期或來源')
        with _c4:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存', key='btn_delta_ai', use_container_width=True):
                if _ai_pct > 0 and _ai_period:
                    save_segment_revenue(code, _ai_period, 'ai_power', _ai_pct, None, _ai_note)
                    st.success(f'{_ai_period} AI電源 {_ai_pct:.1f}% 已存入')
                    st.rerun()

    st.divider()

    # ══ 毛利率走勢 ════════════════════════
    st.markdown('#### 📊 毛利率走勢（38%+ = AI電源高毛利主導訊號）')
    _gm_data = [{'x': d['period'], 'y': d['gross_margin']}
                for d in qf_data if d.get('gross_margin') is not None]

    with st.expander('✏️ 手動輸入毛利率（若自動抓取失敗）'):
        _gc1, _gc2, _gc3 = st.columns([2, 2, 1])
        with _gc1:
            _gm_period = st.text_input('季度', key='delta_gm_period', placeholder='2026Q2')
        with _gc2:
            _gm_val = st.number_input('毛利率 %', min_value=0.0, max_value=100.0,
                                       step=0.1, format='%.1f', key='delta_gm_val')
        with _gc3:
            st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
            if st.button('儲存至DB', key='btn_delta_gm', use_container_width=True):
                if _gm_val > 0 and _gm_period:
                    from database import save_quarterly_financials
                    _eq = next((d for d in qf_data if d['period'] == _gm_period), None)
                    save_quarterly_financials(
                        code, _gm_period,
                        _eq['revenue'] if _eq else 0,
                        _eq['gross_profit'] if _eq else 0,
                        _gm_val,
                        _eq['operating_income'] if _eq else 0,
                        _eq['net_income'] if _eq else 0,
                    )
                    st.success(f'{_gm_period} 毛利率 {_gm_val:.1f}% 已存入')
                    st.rerun()

    if _gm_data:
        try:
            fig_gm = go.Figure()
            # 四個毛利率區間
            _gm_ys   = [d['y'] for d in _gm_data]
            _gm_max  = max(_gm_ys) * 1.15
            # 四個區間（依台達電實際現況 2024–2026 定義）
            _thresh  = [32.0, 35.0, 38.0]
            _zones   = [
                (0,          _thresh[0], 'rgba(100,116,139,0.15)', '低於正常（<32%）'),
                (_thresh[0], _thresh[1], 'rgba(249,115,22,0.10)', '正常水準（32–35%）'),
                (_thresh[1], _thresh[2], 'rgba(59,130,246,0.10)', '偏強（35–38%，AI訂單貢獻中）'),
                (_thresh[2], max(_gm_max, _thresh[2] + 0.1), 'rgba(34,197,94,0.12)', '🟢 AI電源主導（>38%）'),
            ]
            for lo, hi, bg, lbl in _zones:
                fig_gm.add_hrect(y0=lo, y1=hi, fillcolor=bg,
                                 opacity=1.0, line_width=0,
                                 annotation_text=lbl,
                                 annotation_position='right',
                                 annotation_font=dict(size=10, color='#94a3b8'))
            _bar_colors = ['#22c55e' if y >= 38 else '#3b82f6' if y >= 35 else
                           '#f97316' if y >= 32 else '#64748b' for y in _gm_ys]
            fig_gm.add_trace(go.Bar(
                x=[d['x'] for d in _gm_data], y=_gm_ys,
                marker_color=_bar_colors,
                marker_line_color='rgba(255,255,255,0.3)',
                marker_line_width=1,
                name='毛利率'
            ))
            for th, col, lbl in [(_thresh[2], '#22c55e', '38% 訊號線'),
                                   (_thresh[1], '#3b82f6', '35%'),
                                   (_thresh[0], '#64748b', '32%')]:
                fig_gm.add_hline(y=th, line_dash='dash', line_color=col,
                                 annotation_text=lbl, annotation_position='right')
            fig_gm.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)', height=280,
                margin=dict(l=10, r=100, t=20, b=10),
                yaxis=dict(title='毛利率 %', gridcolor='#1e293b',
                           range=[28, max(_gm_max, 42)]),
                xaxis=dict(gridcolor='#1e293b', type='category'),
            )
            show_chart(fig_gm, key='delta_gm_chart', date_xaxis=False)

            _lv = _gm_ys[-1]
            if _lv >= 38:
                st.success(f'🚀 最新毛利率 {_lv:.1f}% — 突破 38%，AI電源高毛利產品已主導營收結構')
            elif _lv >= 35:
                _diff = _gm_ys[-1] - _gm_ys[-2] if len(_gm_ys) >= 2 else 0
                _arrow = f'（較上季 {_diff:+.1f}pp）' if _diff else ''
                st.info(f'📈 最新毛利率 {_lv:.1f}%{_arrow} — 偏強區間，AI訂單持續貢獻，距 38% 門檻 {38-_lv:.1f} pp')
            elif _lv >= 32:
                st.caption(f'最新毛利率 {_lv:.1f}%，正常水準，AI電源業務佔比尚未拉高整體毛利')
            else:
                st.warning(f'⚠️ 最新毛利率 {_lv:.1f}%，低於歷史正常水準，需關注成本壓力')
        except Exception as _e:
            st.error(f'毛利率圖表錯誤：{_e}')
    else:
        st.info('尚無財報資料，請等待自動抓取或手動輸入。')

    st.divider()

    # ══ 外資止賣追蹤 ═════════════════════
    st.markdown('#### 🏦 外資動向追蹤（止賣 → 轉買訊號）')
    if chips_list:
        from datetime import datetime as _dt2
        _wk2 = {}
        for _c2 in chips_list:
            try:
                _dd = _dt2.strptime(_c2['date'], '%Y-%m-%d')
                _ww = _dd.strftime('%Y-W%W')
                _wk2.setdefault(_ww, 0)
                _wk2[_ww] += _c2.get('foreign_net', 0)
            except Exception:
                continue
        _weeks_s  = sorted(_wk2.keys())
        _week_ns  = [_wk2[w] for w in _weeks_s]

        try:
            fig_ch = go.Figure()
            _ch_colors = ['#ef4444' if n > 0 else '#22c55e' for n in _week_ns]
            fig_ch.add_trace(go.Bar(x=_weeks_s, y=[n / 1000 for n in _week_ns],
                                     marker_color=_ch_colors, name='外資週淨買賣（千張）'))
            fig_ch.add_hline(y=0, line_color='#475569', line_width=1)
            # 連買區間標記
            if _fw >= 2 and len(_weeks_s) >= _fw:
                fig_ch.add_vrect(
                    x0=_weeks_s[-_fw], x1=_weeks_s[-1],
                    fillcolor='#22c55e', opacity=0.08,
                    annotation_text=f' 連買 {_fw} 週', annotation_position='top left',
                    annotation_font_color='#22c55e'
                )
            elif _stopped_selling and len(_weeks_s) >= 1:
                fig_ch.add_vrect(
                    x0=_weeks_s[-2] if len(_weeks_s) >= 2 else _weeks_s[-1],
                    x1=_weeks_s[-1],
                    fillcolor='#3b82f6', opacity=0.15,
                    annotation_text=' 止賣訊號', annotation_position='top left',
                    annotation_font_color='#3b82f6'
                )
            fig_ch.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)', height=260,
                margin=dict(l=10, r=20, t=30, b=10),
                yaxis=dict(title='千張', gridcolor='#1e293b', zeroline=True,
                           zerolinecolor='#475569'),
                xaxis=dict(gridcolor='#1e293b', title='週次', type='category'),
            )
            show_chart(fig_ch, key='delta_chips_chart', date_xaxis=False)
        except Exception as _e:
            st.error(f'外資動向圖表錯誤：{_e}')

        if _stopped_selling:
            st.success(f'🔔 **止賣訊號**：外資前幾週連賣後本週轉為淨買超，若下週延續則確認')
        elif _fw >= 3:
            st.success(f'✅ 外資連買 {_fw} 週，確認轉買格局')
        elif _fw == 2:
            st.info(f'📊 外資連買 {_fw} 週，觀察是否延續')
        elif _fw == 1:
            st.warning('⚠️ 外資僅連買 1 週，尚未確認方向')
        else:
            _ns = sum(1 for n in _week_ns[-4:] if n < 0)
            st.error(f'❌ 外資近 4 週有 {_ns} 週賣超，尚未止賣')
    else:
        st.info('尚無籌碼資料。請先加入 2308 自選股並手動更新資料。')

    # ══ 法說會重點 Q&A ════════════════════
    st.divider()
    st.markdown('#### 📋 法說會必問重點')
    for q, a in [
        ('AI電源（伺服器電源）占整體營收比例？',
         '此數字最直接反映 AI 商機轉化程度，當比例超過 35% 且持續上升，代表 AI 業務已成為主要驅動力'),
        ('毛利率為何？趨勢如何？',
         '台達電毛利率正常約 28–30%，AI 電源因技術門檻高毛利較佳，當整體毛利率突破 32% 代表 AI 高毛利產品開始主導'),
        ('AI 電源訂單能見度（Visibility）多少季？',
         '客戶拉貨周期、訂單能見度愈長（>2 季）代表需求確認度高，不易受存貨週期影響'),
        ('非 AI 業務（工業、汽車、IoT）趨勢？',
         '台達電有多元業務，非 AI 業務若回溫可進一步提升整體業績，反之若拖累則需評估影響幅度'),
        ('資本支出計畫？是否擴產 AI 電源產能？',
         'Capex 增加且專門針對 AI 電源代表管理層信心，是長線佈局的正面訊號'),
    ]:
        with st.expander(f'❓ {q}'):
            st.markdown(a)


# ── 市場追蹤頁 ──────────────────────────
def render_market_tracker():
    from database import get_dram_prices, save_dram_price, get_dram_price_last_date
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    st.markdown('## 🌐 市場追蹤')
    st.caption('追蹤關鍵商品價格走勢，輔助個股基本面判斷')

    _tab_ddr4, _tab_robot, _tab_fox, _tab_delta, _tab_hj = st.tabs([
        '💾 DDR4（南亞科）', '🤖 機器人（上銀 2049）',
        '🦊 AI Server（鴻海 2317）', '⚡ AI 電源（台達電 2308）',
        '🎯 AI 精密（鴻勁 7769）'
    ])

    with _tab_robot:
        _render_hiwin_monitor()

    with _tab_fox:
        _render_foxconn_monitor()

    with _tab_delta:
        _render_delta_monitor()

    with _tab_hj:
        _render_hongjing_monitor()

    with _tab_ddr4:
        # ══ DDR4 16Gb 現貨價 ══
        st.markdown('### 💾 DDR4 16Gb (2Gx8) 3200 現貨價')
        st.caption('資料來源：TrendForce（每日自動抓取），合約價需手動輸入')

        data = get_dram_prices(days=120)
        last_date = get_dram_price_last_date()
        today_str = datetime.now().strftime('%Y-%m-%d')

        col_status, col_fetch = st.columns([3, 1])
        with col_status:
            if last_date == today_str:
                st.success(f'✅ 今日已更新（{last_date}）')
            elif last_date:
                st.warning(f'⚠️ 最後更新：{last_date}，點右側按鈕更新')
            else:
                st.info('尚無資料，請先抓取')
        with col_fetch:
            if IS_LOCAL and st.button('🔄 抓取現貨價', use_container_width=True):
                with st.spinner('抓取中...'):
                    try:
                        from fetcher import fetch_dram_spot
                        _, spot, chg = fetch_dram_spot()
                        if spot:
                            st.success(f'${spot:.3f}（{chg:+.2f}%）')
                            data = get_dram_prices(days=120)
                        else:
                            st.error('抓取失敗，請稍後再試')
                    except Exception as _e:
                        st.error(f'失敗：{_e}')
                st.rerun()

        # ── 合約價手動輸入 ──
        with st.expander('✏️ 手動輸入合約價（季度，需自行查閱 TrendForce）'):
            ci1, ci2, ci3 = st.columns([2, 2, 1])
            with ci1:
                _c_date = st.date_input('日期', key='dram_contract_date')
            with ci2:
                _c_price = st.number_input('合約價（USD）', min_value=0.0, step=0.1,
                                           format='%.3f', key='dram_contract_price')
            with ci3:
                st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
                if st.button('儲存', key='btn_save_contract', use_container_width=True):
                    if _c_price > 0:
                        _c_date_str = _c_date.strftime('%Y-%m-%d')
                        from database import get_conn as _gc
                        _conn = _gc()
                        _existing = _conn.execute(
                            'SELECT spot_price, spot_chg_pct FROM dram_prices WHERE date=?',
                            (_c_date_str,)
                        ).fetchone()
                        _conn.close()
                        save_dram_price(
                            _c_date_str,
                            _existing[0] if _existing else 0.0,
                            _existing[1] if _existing else 0.0,
                            _c_price
                        )
                        st.success(f'已儲存 {_c_date_str} 合約價 ${_c_price:.3f}')
                        data = get_dram_prices(days=120)
                        st.rerun()

        if not data:
            st.info('尚無資料。點「🔄 抓取現貨價」開始建立記錄，每日更新資料後會自動累積走勢。')
        else:
            # ── 計算 MA ──
            spots     = [d['spot_price'] for d in data if d['spot_price']]
            dates_all = [d['date'] for d in data if d['spot_price']]
            contracts = [(d['date'], d['contract_price']) for d in data if d['contract_price']]

            def _ma(series, n):
                result = [None] * len(series)
                for i in range(n - 1, len(series)):
                    result[i] = round(sum(series[i - n + 1:i + 1]) / n, 3)
                return result

            ma5  = _ma(spots, 5)
            ma20 = _ma(spots, 20)

            # ── 轉折判斷 ──
            _verdict = ''
            _verdict_color = '#888'
            if len(spots) >= 5:
                _recent = spots[-5:]
                _trend  = _recent[-1] - _recent[0]
                _ma5_now  = ma5[-1]
                _ma5_prev = next((v for v in reversed(ma5[:-1]) if v is not None), None)
                if _ma5_now and _ma5_prev:
                    _ma5_up = _ma5_now > _ma5_prev
                    if _trend > 0 and _ma5_up:
                        _verdict = '📈 MA5 向上，近期現貨回升'
                        _verdict_color = '#22c55e'
                    elif _trend < 0 and not _ma5_up:
                        _verdict = '📉 MA5 向下，近期現貨下滑'
                        _verdict_color = '#ef4444'
                    else:
                        _verdict = '➡️ 趨勢尚不明確'
                        _verdict_color = '#f59e0b'

            # ── Metrics ──
            m1, m2, m3, m4 = st.columns(4)
            _latest = data[-1]
            with m1:
                st.metric('最新現貨均價', f'${_latest["spot_price"]:.3f}',
                          f'{_latest["spot_chg_pct"]:+.2f}%' if _latest['spot_chg_pct'] else None)
            with m2:
                _c_latest = next((d['contract_price'] for d in reversed(data) if d['contract_price']), None)
                st.metric('最新合約價', f'${_c_latest:.3f}' if _c_latest else '—')
            with m3:
                _spread = (_latest['spot_price'] - _c_latest) if _c_latest else None
                st.metric('現貨 vs 合約', f'${_spread:+.3f}' if _spread is not None else '—',
                          help='正值=現貨溢價，負值=現貨折價')
            with m4:
                if _verdict:
                    st.markdown(
                        f'<div style="background:#1c2030;border-radius:8px;padding:10px 12px;">'
                        f'<div style="font-size:11px;color:#888">轉折判斷</div>'
                        f'<div style="color:{_verdict_color};font-size:13px;font-weight:600">{_verdict}</div>'
                        f'</div>', unsafe_allow_html=True)

            # ── 走勢圖 ──
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=dates_all, y=spots, name='現貨均價',
                line=dict(color='#60a5fa', width=2), mode='lines+markers',
                marker=dict(size=4)
            ))
            fig.add_trace(go.Scatter(
                x=dates_all, y=ma5, name='MA5',
                line=dict(color='#f97316', width=1.5, dash='dot'), mode='lines'
            ))
            fig.add_trace(go.Scatter(
                x=dates_all, y=ma20, name='MA20',
                line=dict(color='#a855f7', width=1.5, dash='dash'), mode='lines'
            ))
            if contracts:
                fig.add_trace(go.Scatter(
                    x=[c[0] for c in contracts],
                    y=[c[1] for c in contracts],
                    name='合約價（季）',
                    mode='markers+lines',
                    line=dict(color='#22c55e', width=2, dash='longdash'),
                    marker=dict(size=8, symbol='diamond')
                ))
            fig.update_layout(
                template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)', height=380,
                margin=dict(l=10, r=10, t=30, b=10),
                legend=dict(orientation='h', y=1.08),
                yaxis=dict(title='價格（USD）', gridcolor='#1e293b'),
                xaxis=dict(gridcolor='#1e293b'), hovermode='x unified'
            )
            show_chart(fig, key='dram_spot_chart')

            # ── 漲跌幅柱狀圖（從價格序列動態計算，只納入相鄰 ≤7 天的資料避免季度跳空）──
            if len(spots) >= 3:
                from datetime import datetime as _dt
                _chg_dates = []
                _chg_vals  = []
                for _i in range(1, len(spots)):
                    _prev_d = _dt.strptime(dates_all[_i - 1], '%Y-%m-%d')
                    _curr_d = _dt.strptime(dates_all[_i],     '%Y-%m-%d')
                    if (_curr_d - _prev_d).days > 7:   # 跨週以上的缺口不計算
                        continue
                    _prev = spots[_i - 1]
                    _curr = spots[_i]
                    if _prev and _curr and _prev > 0:
                        _chg_dates.append(dates_all[_i])
                        _chg_vals.append(round((_curr - _prev) / _prev * 100, 2))
                _colors    = ['#ef4444' if v >= 0 else '#22c55e' for v in _chg_vals]
                fig2 = go.Figure(go.Bar(x=_chg_dates, y=_chg_vals,
                                        marker_color=_colors, name='日漲跌幅%'))
                fig2.update_layout(
                    template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)', height=180,
                    margin=dict(l=10, r=10, t=20, b=10),
                    yaxis=dict(title='漲跌幅 %', gridcolor='#1e293b', zeroline=True,
                               zerolinecolor='#475569'),
                    xaxis=dict(gridcolor='#1e293b'),
                )
                show_chart(fig2, key='dram_chg_chart')

            st.caption('💡 南亞科（2408）主要產品為 DDR4，現貨價回升通常領先合約價 1-2 季反映在營收上')


# ── 頁籤六：程式說明 ────────────────────
def render_doc():
    st.markdown(f'''
# 台股投資分析工具 {VERSION}　使用說明

**版本**：{VERSION}　**更新日期**：{VERSION_DATE}

---

## 一、這個程式是什麼？

本工具整合技術面、基本面、籌碼面三個面向，幫助投資人客觀評估股票現況，減少情緒性決策。
並提供大盤開盤前預判、選擇權 P/C 比率、個股歷史評分走勢等輔助功能。
所有判斷邏輯透明可查，評分規則固定且可驗證。

---

## 二、主要功能

| 頁面 | 功能 |
|------|------|
| 📊 大盤分析 | 11 個訊號的開盤前預判、大盤評分（0–100）、近 180 日評分走勢、三大法人現貨圖、P/C 比率 |
| ⭐ 自選股 | 個股綜合評分列表，依評分/標籤排序 |
| 🔍 個股查詢 | 技術面、基本面、估值分析、籌碼面、綜合評分（含歷史走勢圖）、備註、匯出 |
| 📋 法人排行 | T86 三大法人買賣超排行 |
| 💰 除權息 | 近期除權息行事曆 |
| 💡 投資策略 | 依今日大盤評分顯示建議進場門檻、符合條件個股、退場警示、**持倉管理與策略驗證儀表板** |
| 🌐 市場追蹤 | DDR4 現貨、上銀、鴻海、台達電、鴻勁等產業指標監控 |
| 🔄 主題輪動 | 各主題 ETF 相對強度（RS Line）與 RRG 四象限圖 |
| 📖 程式說明 | 本頁（含資料時效性說明） |

**側邊欄常駐區塊：**

| 區塊 | 說明 |
|------|------|
| 📌 持倉觀察 | 每筆持倉的旗標（🔴停損／📉大盤轉空／⏰到期／⚠️接近停損／🟢持有中）、天數、毛淨損益、**佔持倉成本比重**、**評分衰退提示** |
| ⭐ 自選股清單 | 每檔顯示最新價格摘要與型態旗標（🎯量縮整理／🔥放量突破／🌀軋空／⚡軋空風險），可依旗標篩選 |

---

## 三、資料來源

| 資料類型 | 來源 | 更新時間 |
|---------|------|---------|
| 收盤價、成交量 | 台灣證交所（TWSE）OpenAPI | 每日 16:30 自動抓取 |
| PE / 殖利率 / PB | 台灣證交所（TWSE）OpenAPI | 每日 16:30 |
| 三大法人買賣超 | 台灣證交所（TWSE） | 每日 16:30 |
| 融資融券 | 台灣證交所（TWSE） | 每日 16:30 |
| 台指期三大法人未平倉 | 台灣期貨交易所（TAIFEX） | 每日 16:30 |
| 選擇權 P/C 比率 | 台灣期貨交易所（TAIFEX） | 每日 16:30 |
| 外部市場（美股/VIX） | yfinance | 即時（15 分鐘快取） |
| 上櫃股票 | 櫃買中心（TPEx）/ yfinance | 每日 16:30 |
| ETF 持股分類 | 人工整理備援資料（參考用） | 每季手動更新 |

**注意**：本工具使用盤後資料，無法提供即時報價。雲端版資料由本機同步推送。

---

## 四、資料時效性與落差說明

並非所有資料都是「當日即時」，部分資料因來源特性天生有落差，使用時請留意：

| 資料 | 落差原因 | 實務影響 |
|------|---------|---------|
| 季度 EPS（quarterly_financials） | yfinance 財報資料**比公司實際公告慢 1–2 個月**同步 | 個股公告後，圖表可能還顯示上一季；若急需最新數字可手動執行 `fetch_quarterly_financials(code)` |
| EPS TTM（近四季合計） | 採三層 fallback：①TWSE 收盤÷PE反推（即時）②quarterly_financials（可能延遲）③yfinance trailingEps（24小時快取）| 畫面數字旁會標註來源（不顯示=TWSE、標註來源=備援資料），來源不同新鮮度不同 |
| 除權息資料 | 預告（TWT48U）在除權息前數週公布，正式（TWT49U）在除權息後才確定 | 除權息前看到的配股配息金額為預告值，可能與正式值有出入 |
| ETF 成分股 | 人工整理備援資料，**每季手動更新** | 非即時反映申購贖回變化，僅供參考持股歸屬 |
| 大盤市值校準係數 | 每 6–12 個月人工校準一次（`TWSE_CAP_COEF`） | 校準週期內市場總市值推算會有些微偏差 |
| 台指期夜盤 | 僅本機版可用（需 FinMind Token） | 雲端版無此區塊，不影響其餘 10 個訊號 |
| 雲端版資料 | 由本機執行「🚀 更新並同步到雲端」才會推送 | 若當日忘記按同步，雲端會停留在上次同步的狀態，非當日最新 |
| 個股評分本身 | 籌碼面靠 T86（隔日才有）、基本面是季度資料、技術指標經過平滑 | **評分反應股價變化天生落後 2–3 天**。2026/08 微星兩日跌 11% 時評分仍在 82–88 高檔，第三天才反映。這是為什麼「買進當日即預掛停損單」是唯一硬規則——價格觸發才是即時的 |

**多日未更新會自動補齊（2026/08 起）：** 若連續數日沒按「🔄 手動更新資料」（例如出遠門），
回來後按一次即可——上市收盤價、個股三大法人、法人排行、大盤融資融券四項會自動偵測缺口並逐日補回。
**例外：上櫃（TPEx）收盤價無法補歷史**，因官方 API 不支援查詢指定日期，只能取當下快照。

**法定財報申報期限（供對照公告時間用）：** Q1／Q3 季報為季度結束後 45 天內；Q2 半年報為半年度結束後 45 天內（約 8 月 14 日）；年報為隔年 3 月底前。大型權值股通常提早於截止日前 2–3 週公告。

---

## 五、個股評分邏輯

### 權重分配
- 技術面：{int(WEIGHT_TECHNICAL*100)}%
- 籌碼面：{int(WEIGHT_CHIPS*100)}%
- 基本面：{int(WEIGHT_FUNDAMENTAL*100)}%

### 評級對照
| 分數 | 評級 |
|------|------|
| 80 分以上 | 強力買進 |
| 65～79 分 | 偏多操作 |
| 50～64 分 | 中性觀望 |
| 35～49 分 | 偏空謹慎 |
| 0～34 分 | 風險偏高 |

### 技術面評分項目
- 均線排列：多頭排列加分，空頭排列扣分
- 收盤與 MA20 關係：站上 MA20 加分，跌破扣分
- RSI(14)：健康區間（40–70）加分，超買超賣各有加扣
- KD 交叉：黃金交叉加分，死亡交叉扣分
- MACD：多頭加分，空頭扣分
- 量能：放量加分，縮量扣分
- 近 3 個月位置：低檔加分，高檔扣分

### 基本面評分項目
- 本益比（PE）：低於 15 倍加分，超過 50 倍扣分
- 殖利率：超過 5% 加分，低於 1% 扣分
- 股價淨值比（PB）：低於 1 倍加分，超過 5 倍扣分
- EPS：正值且高加分，負值扣分

### 籌碼面評分項目
- 外資近 5 日：大量買超加分，大量賣超扣分
- 外資近 20 日：累計方向加扣分
- 投信近 5 日：買超加分，賣超扣分
- 融資餘額：近期減少（籌碼乾淨）加分，快速增加扣分
- 外資持股比例：超過 60% 加分，低於 20% 扣分

---

## 六、大盤評分（0–100 分）

大盤分析頁整合 11 個訊號，計算當日大盤偏多/偏空程度：

| 評分 | 狀態 | 個股建議門檻 |
|------|------|------------|
| ≥70 | 偏多 | ≥65 分可進場 |
| 55–69 | 中性偏多 | 建議提高至 ≥70 分 |
| 45–54 | 中性 | 建議提高至 ≥75 分 |
| <45 | 偏空 | 建議暫停進場 |

**11 個訊號來源：** 融資融券、大盤 PE/PB、三大法人現貨、台指期未平倉、
BIAS 乖離率、布林通道位置、自選股強弱、外部市場（美股/VIX）、
斷頭風險評估、選擇權 P/C 比率。

---

## 七、投資策略（回測定版）

**正式規則＝策略 C**，基於回測結果（157 筆，期望值 +10.2% 毛損益）：

> **🚨 那組回測數字含後見之明（2026-09-24 查證）：** 它在「自選股」上量，
> 而 87/87 檔都是 2026-05 後才加入、回測期卻從 2024-07 開始。改用全市場 510 檔重測，
> alpha 從 **+2.44% 變成 -0.32%**。**規則之間的相對優劣仍可比，但不可當成「這套策略能賺錢」的證據。**
> 另外**勝率不要拿來對照**——全市場實測顯示評分越高、勝率反而越低（45.6%→41.8%），
> 照規則買 ≥65 分，勝率落在 42% 附近是正常的。

- **進場**：大盤評分達標 + 個股評分達門檻，隔日買入
- **停損**：跌破進場價 10%，立即出場（**買進當日即在券商預掛停損單**）
- **持有**：標準 10 個交易日
- **到期決策**：重新評分 ≥65 分續抱，否則出場
- **停利**：不設固定停利，讓評分和持有時間決定
- **持有期間不因大盤轉弱自動出場**（這是 C 與 D 的關鍵差異）

> ⚠️ **大盤警報（淨值 ≥+2 / ≥+4）＝策略 D 的邏輯，不是正式規則。**
> 它是提醒，要不要照做由你決定。D 的全歷史表現本來就低於 C（那是換取空頭防禦力的代價），
> 所以若你常依「大盤轉空減碼」提前出場，**別拿上面 C 的 +10.2% 對照自己的成績**——
> 策略驗證儀表板偵測到這種情況時會自動跳出提醒。

### 什麼「不是」規則：進場時點與型態（2026/08/20 回測後修訂）

過去頁面上的建議曾寫「買點挑回檔日（量縮、不破前低），不追漲」。
這句話**從未經過回測**，2026/08/20 實測後已從介面移除：

| 進場條件 | 期望值 | 勝率 | 筆數 | 保留比例 |
|---------|-------|------|------|---------|
| 不看型態（基準） | **+4.67%** | 47.6% | 429 | — |
| 🎯 量縮整理 | +4.05% | 50.0% | 68 | 17% |
| 🔥 放量突破 | +4.19% | 51.6% | 31 | 7% |
| — 兩者皆非 | +4.62% | 46.7% | 420 | 98% |

**結論：型態對期望報酬沒有正面影響。** 「追漲」（🔥）並沒有比較差，
🎯 的期望值反而略低於不看型態。若拿型態當篩選條件，還會砍掉 83～93% 的進場機會。

🎯 唯一的差異是**停損率較低（18% vs 33%）**——影響的是風險離散度，不是期望報酬，
與「波動度」那次的驗證結論同一形狀。

因此側邊欄與進場清單的 🎯/🔥 標記，定位是**純狀態揭露**，
**不可用來排序或篩選標的**。進場與否請以個股評分與大盤門檻為準。

### 其他驗證過但「不採用」的規則

| 提案 | 驗證結果 | 決定 |
|------|---------|------|
| 移動停損（從高點回落 3/5/8%） | 期望值 +3.54%→+0.91%/+1.83%/+2.90%，勝率腰斬 | 不採用，維持固定停損 |
| 策略 D（大盤轉空即出場） | 全歷史 +1.75%，但空頭段 -1.35%（優於 C 的 -6.51%） | 不接入，僅作警報提醒 |
| 策略 E（D + 連續 N 日確認） | confirm_days=2 最平衡，但只驗證過一次空頭型態 | 暫不接入，待新空頭資料 |
| 策略 F（評分自峰值衰退即出場） | 期望值僅 +0.17%、勝率 26.6%，**扣手續費後由賺轉賠** | 不採用，評分衰退僅作提示 |

**共同形狀：出場規則越敏感，空頭少賠、但常態下報酬被大幅侵蝕。** 這已重複驗證四次。

### 空頭段實測驗證（2026/07/28，市場 7/14 起轉空後首次驗證）

**大盤訊號準確率：**

| 指標 | 全期間 | 空頭段（7/14–7/28）|
|------|-------|------|
| 有方向預判 | 53.7% | 62% |
| 預判偏空 | 50.0% | **75%** |
| 預判偏多 | 57.9% | 50% |

偏空訊號在空頭環境如預期變準（多頭時的失準是環境因素，非設計缺陷）。

**個股策略表現（僅統計 7/14 後進場，⚠️ 此表已被推翻，見下）：**

| 策略 | 平均損益 | 說明 |
|------|---------|------|
| C（現行採用） | -4.52% | 等個股評分警訊出場 |
| D（大盤轉空提前出場） | -1.84% | 不等個股訊號，大盤 net ≥+4 即出場 |

> **🚨 上表那個「D 比 C 好」的結論已於 2026-10-08 被推翻，兩個理由疊加：**
>
> 1. **那兩週根本不是「大盤轉空」。** 2026-08 重跑確認該期間系統淨值
>    全程 0~+1，**從未觸及 +2 警戒門檻** ⇒ 樣本名不副實。
> 2. **回填 2018 起的歷史後，第一次能用真觸發條件測。** 2018~2026、
>    13 組規則 × 20 條配對：依淨值出清 9 年報酬 **-72.65%**、回檔 -76.50%；
>    對照「只停買不出場」**+142.90%** —— **報酬與回檔兩個指標都 0/20 更糟**。
>
> **機制：** 淨值 ≥2 高頻閃動（2,129 天裡觸發 641 天但不連續），
> 換手 **1,967 次**，純交易成本就吃掉 **-84.3%**，幾乎解釋全部的虧損。
>
> **更根本的原因：** 淨值 ≥2 的觸發率在 **2022（唯一真空頭年 -22.6%）是九年最低
> 20.7%**、在 **2026（+70% 大多頭）是九年最高 40.8%**。因為系統的「偏空」訊號
> 大多是**過熱類**（BIAS 過高、位置偏高、融資急增），那些在市場強勢上漲時才觸發
> ⇒ **它是過熱偵測器，不是空頭偵測器。**
>
> ⇒ 投資策略頁與大盤分析頁的「全面減碼」建議**已全部移除**，改為
>   「這一級不構成出場理由」。**「參考停損價」欄位不受影響**——
>   預掛停損單是價格觸發、不依賴這個分數，仍是唯一能即時保護的機制。

**已知結構性限制：** 急殺型下跌（前日有反彈、隔日跳空大跌）無法靠盤後資料提前預警——
7/24、7/28 兩根大跌棒前一晚的預判均為偏多。唯一有效的防線是**預掛停損單**（價格即時觸發）。

---

## 八、估值分析頁籤

個股「📈 估值分析」頁籤提供：
- 歷史 PE / PB 百分位（25% / 50% / 75% 分位線）
- 三情境合理價格試算（悲觀 / 合理 / 樂觀），PE 與 EPS 可自行調整

---

## 九、這個程式不能做什麼

- ❌ 無法預測明天漲跌
- ❌ 無法保證獲利
- ❌ 不考慮突發新聞事件（財報地雷、重大消息）
- ❌ 盤後資料，無法即時操作當日進出
- ❌ 回測主要基於 2024–2026 多頭環境；空頭段已於 2026/07 初步驗證（見第七章），但樣本僅兩週，統計意義有限
- ❌ 急殺型下跌（隔日跳空大跌）無法提前預警，只能靠預掛停損單防守
- ❌ **無法挑進場時點**：型態（🎯/🔥）已驗證對期望報酬無正面影響（見第七章），
  系統能告訴你「買什麼」與「什麼時候該退」，但不會告訴你「今天是不是好買點」
- ❌ **無法偵測個股層級的急跌**：2026/08 那週大盤淨值全程 0～+1、市場層級訊號從未啟動，
  但個股仍有單週 -8% 的情況。大盤警報只防系統性風險，防不了個股自己的事

---

## 十、版本紀錄

| 版本 | 日期 | 說明 |
|------|------|------|
| v2.1 | 2026/05/21 | 初始版本，七個頁籤完整功能 |
| v2.5 | 2026/06/12 | Signal 11 P/C 比率、大盤評分、估值分析頁籤、評分權重調整 |
| v3.0 | 2026/06/13 | 投資策略頁、評分歷史走勢圖（個股+大盤雙線）、backtest_stocks 回測系統 |
| v3.1 | 2026/07/21 | 新增「資料時效性與落差說明」章節、大盤成交量圖單位修正 |
| v3.2 | 2026/07/29 | 空頭段回測驗證、轉折觀察清單（大盤+個股）、參考停損價、全面減碼警報 |
| v3.3 | 2026/08/20 | 波動度標示、持倉成本佔比與資金配置警示、評分衰退提示搬到持倉列表、K線圖延伸為3個月、資料智慧補齊（漏更新自動補回） |
| v3.4 | 2026/08/21 | 策略 E/F 驗證（皆不採用）、**進場型態回測後移除「不追漲」等未驗證建議**、C/D 規則明確標示、手動登錄持倉入口 |
| v3.5 | 2026/08/27 | **停損距離由 8% 校準為 10%**（依 alpha 見頂位置，非原始報酬）、波動度調整停損與趨勢過濾皆驗證後否決、報酬拆解為 beta/alpha |
| v3.6 | 2026/10/08 | **Signal 4 修正**：排除 ETF（主動型 ETF 申購買回量曾讓 11% 的日子外資方向反轉）＋ 絕對門檻改滾動百分位（切點 96/86/72，依 2,071 天校準）；回測與線上同源。**回填 2018 起歷史**（S2/S3/S4 各 2,128 天，第一次有空頭樣本）。**策略D 實測後否決**：依淨值出清 9 年 -72.65%，兩指標 0/20 更糟 ⇒ 全面減碼建議移除 |
    ''')

# ── 頁籤七：匯出分析 ────────────────────
def render_export(result, code, name, chips_list, fund_data=None):
    ind   = result['indicators']
    fund  = result['fund']
    close = result['close']
    now   = datetime.now().strftime('%Y-%m-%d %H:%M')

    ma5   = ind.get('ma5')   or 'N/A'
    ma20  = ind.get('ma20')  or 'N/A'
    ma60  = ind.get('ma60')  or 'N/A'
    rsi   = ind.get('rsi')   or 'N/A'
    k     = ind.get('k')     or 'N/A'
    d     = ind.get('d')     or 'N/A'
    macd_dif  = ind.get('macd_dif')  or 'N/A'
    macd_def  = ind.get('macd_def')  or 'N/A'
    macd_hist = ind.get('macd_hist') or 'N/A'
    bb_upper  = ind.get('bb_upper')  or 'N/A'
    bb_lower  = ind.get('bb_lower')  or 'N/A'
    vol_ratio = ind.get('vol_ratio') or 'N/A'
    pos_65    = ind.get('pos_65')    or 'N/A'
    high_65   = ind.get('high_65')
    low_65    = ind.get('low_65')
    buy_low   = ind.get('buy_low')
    buy_high  = ind.get('buy_high')
    target    = ind.get('target')
    stop_loss = ind.get('stop_loss')

    pe  = fund.get('pe')  or 0.0
    pb  = fund.get('pb')  or 0.0
    div = fund.get('dividend_yield') or 0.0
    eps = fund.get('eps_ttm') or 0.0

    # ── 估值計算（供匯出用） ─────────────────────
    def _exp_pct_val(data, p):
        if not data: return None
        s = sorted(data); idx = (len(s)-1)*p/100
        lo = int(idx); hi = min(lo+1, len(s)-1)
        return round(s[lo] + (s[hi]-s[lo])*(idx-lo), 1)

    def _exp_pct_rank(data, val):
        if not data or not val: return None
        return round(len([x for x in data if x <= val]) / len(data) * 100)

    _val_section = '（無歷史估值資料）'
    if fund_data:
        _pe_hist = [r['pe'] for r in fund_data if r.get('pe') and 0 < r['pe'] < 500]
        _pb_hist = [r['pb'] for r in fund_data if r.get('pb') and 0 < r['pb'] < 100]
        if _pe_hist and pe and eps and eps > 0:
            _pe_p25 = _exp_pct_val(_pe_hist, 25)
            _pe_p50 = _exp_pct_val(_pe_hist, 50)
            _pe_p75 = _exp_pct_val(_pe_hist, 75)
            _pe_rank = _exp_pct_rank(_pe_hist, pe)
            _pb_rank = _exp_pct_rank(_pb_hist, pb) if _pb_hist and pb else None
            _v_bear = round(_pe_p25 * eps * 0.9)
            _v_base = round(_pe_p50 * eps)
            _v_bull = round(_pe_p75 * eps * 1.2)
            def _d(cur, tgt): return f'{(cur-tgt)/tgt*100:+.1f}%' if tgt else 'N/A'
            _pb_line = f'PB：目前 {pb:.1f}x，歷史第 {_pb_rank} 百分位' if _pb_rank else ''
            _val_section = f'''PE：目前 {pe:.1f}x，歷史第 {_pe_rank} 百分位（比過去 {"{}%的時間都貴".format(_pe_rank) if _pe_rank >= 50 else "{}%的時間都便宜".format(100-_pe_rank)}）
{_pb_line}
歷史PE分位：25%={_pe_p25}x　中位={_pe_p50}x　75%={_pe_p75}x
合理股價區間（PE分位 × EPS情境）：
  悲觀（PE {_pe_p25}x × EPS×0.9）：{_v_bear:,}元　現價 {_d(close, _v_bear)}
  合理（PE {_pe_p50}x × EPS×1.0）：{_v_base:,}元　現價 {_d(close, _v_base)}
  樂觀（PE {_pe_p75}x × EPS×1.2）：{_v_bull:,}元　現價 {_d(close, _v_bull)}'''
        elif _pe_hist:
            _pe_rank = _exp_pct_rank(_pe_hist, pe) if pe else None
            _val_section = f'PE：目前 {pe:.1f}x，歷史第 {_pe_rank} 百分位\nEPS ≤ 0，PE 估值法不適用'

    recent5  = chips_list[-5:]  if len(chips_list) >= 5  else chips_list
    recent20 = chips_list[-20:] if len(chips_list) >= 20 else chips_list
    recent65 = chips_list[-65:] if len(chips_list) >= 65 else chips_list

    foreign_net5  = sum(r.get('foreign_net', 0) for r in recent5)
    foreign_net20 = sum(r.get('foreign_net', 0) for r in recent20)
    trust_net5    = sum(r.get('trust_net',   0) for r in recent5)
    margin_now    = chips_list[-1].get('margin_balance', 0) if chips_list else 0
    short_now     = chips_list[-1].get('short_balance',  0) if chips_list else 0
    foreign_buy_days = sum(1 for r in recent65 if r.get('foreign_net', 0) > 0)

    buy_cond_str  = '\n'.join([c['text'] for c in result['buy_conditions']])
    sell_cond_str = '\n'.join([c['text'] for c in result['sell_conditions']])

    export_text = f'''====================================
台股分析資料匯出
股票：{name}（{code}）
匯出時間：{now}
====================================

【基本資料】
收盤價：{close}元
近3個月（65個交易日）區間：{low_65}～{high_65}元
目前位於近3個月區間的 {pos_65}% 位置

【基本面】
EPS（近四季TTM）：{eps:.2f}元
本益比（PE）：{pe:.1f}倍
殖利率：{div:.2f}%
股價淨值比（PB）：{pb:.2f}倍

【估值分析】
{_val_section}

【技術面】
MA5：{ma5}　MA20：{ma20}　MA60：{ma60}
均線排列：{"多頭排列" if ind.get("ma_trend")=="bullish" else "空頭排列" if ind.get("ma_trend")=="bearish" else "均線糾結"}
RSI(14)：{rsi}
KD：K={k} / D={d}
MACD：DIF={macd_dif} / DEF={macd_def} / 柱狀={macd_hist}
布林通道：上軌{bb_upper} / 下軌{bb_lower}
量能比：{vol_ratio}倍近20個交易日均量

【籌碼面】
外資近5個交易日：{foreign_net5:+,}張
外資近20個交易日（1個月）：{foreign_net20:+,}張
外資近3個月：買超{foreign_buy_days}天
投信近5個交易日：{trust_net5:+,}張
融資餘額：{margin_now:,}張
融券餘額：{short_now:,}張

【綜合評分】
總分：{result["total_score"]}分（{result["grade"]}）
基本面：{result["fund_score"]}分
技術面：{result["tech_score"]}分
籌碼面：{result["chip_score"]}分

【進出場建議】
買進參考區間：{buy_low}～{buy_high}元
目標參考價：{target}元
停損參考價：{stop_loss}元

【買進條件達成狀況】
{buy_cond_str}

【出場條件監控】
{sell_cond_str}

====================================
建議問 AI 的問題：
1. 根據以上資料，這支股票現在適合買進嗎？
2. 有什麼我可能忽略的風險？
3. 如果大盤持續下跌，這支股票的抗跌能力如何？
4. 根據技術指標，短期價格走勢可能如何？
5. 這支股票的評價（PE/PB）在歷史上是偏高還是偏低？
6. 外資籌碼的變化代表什麼含義？
===================================='''

    st.markdown('#### 一鍵匯出分析資料')
    st.info('複製以下內容，貼到任何 AI（Claude、ChatGPT、Gemini）即可進行深度分析。')
    st.markdown(
        f'<div class="export-box">{export_text}</div>',
        unsafe_allow_html=True
    )
    if st.button('📋 複製全部', use_container_width=True):
        st.code(export_text)
        st.success('請從上方程式碼區塊複製（點右上角複製按鈕）')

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


def render_market():
    st.markdown('## 📊 大盤走勢分析（加權指數）')
    _market_score_placeholder = st.empty()             # ← 大盤評分佔位符，稍後填入
    _market_alert_placeholder = st.container()         # ← 緊急警告佔位符（多殺多/斷頭 + 市場壓力，正在發生的事）
    _market_checklist_placeholder = st.container()     # ← 轉折觀察清單佔位符
    _market_score_chart_placeholder = st.container()  # ← 評分歷史走勢佔位符，稍後填入

    # ── 外部市場警示 ─────────────────────────
    st.markdown('#### 🌐 外部市場（即時）')
    global_data = _fetch_global_markets()
    if global_data:
        vix_val = global_data.get('VIX', {}).get('close', 0)

        def _market_card(col, name, d):
            chg = d['chg_pct']
            if name == 'VIX':
                color = '#ef4444' if vix_val > 30 else '#f59e0b' if vix_val > 20 else '#22c55e'
                delta_label = f'恐慌 ⚠️' if vix_val > 30 else '警戒' if vix_val > 20 else '正常'
            elif name == '美元指數':
                # DXY 強 = 偏空新興市場，顏色邏輯反轉
                color = '#ef4444' if chg > 0.8 else '#f59e0b' if chg > 0.3 else '#22c55e' if chg < -0.3 else '#94a3b8'
                delta_label = f'{chg:+.2f}%'
            elif name == '美債10年':
                # 殖利率高 / 升息疑慮 = 偏空科技股；殖利率下行 = 偏多
                _tnx = d['close']  # 殖利率值，如 4.25 = 4.25%
                # 變動量（殖利率本身就是 %，用絕對變動 bps 較直覺）
                _tnx_abs_chg = round(_tnx * chg / 100, 3)  # 殖利率絕對變動（百分點）
                color = '#ef4444' if _tnx >= 4.5 else '#f97316' if _tnx >= 4.0 else '#22c55e' if _tnx < 3.5 else '#94a3b8'
                delta_label = f'今日變動 {_tnx_abs_chg:+.3f}%　{"殖利率偏高⚠️" if _tnx >= 4.5 else "升息疑慮" if _tnx >= 4.0 else "利率溫和"}'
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
            st.caption('📈 股市指數')
            eq_cols = st.columns(len(eq_data))
            for i, (name, d) in enumerate(eq_data):
                _market_card(eq_cols[i], name, d)

        # 第二列：總經指標
        macro_keys = ['WTI 原油', '黃金', '美元指數', '美債10年', 'USD/TWD']
        mc_data = [(k, global_data[k]) for k in macro_keys if k in global_data]
        if mc_data:
            st.caption('🌐 總經指標（參考用，不計入評分）')
            mc_cols = st.columns(len(mc_data))
            for i, (name, d) in enumerate(mc_data):
                _market_card(mc_cols[i], name, d)

        # 第三列：台指期夜盤
        _txf = _fetch_taiex_futures()
        if not _txf and not IS_LOCAL:
            st.caption('🇹🇼 台指期夜盤資料需 FinMind Token，僅本機版可用')
        if _txf:
            _txf_any      = _txf.get('day') or _txf.get('night') or {}
            _txf_contract = _txf_any.get('contract', '')
            _txf_date     = _txf_any.get('date', '')
            if 'night' in _txf:
                _nt_note = f'夜盤＝{_txf["night"]["session_of"]} 收盤後那一場，尚未被日盤反映'
            else:
                _nt_note = f'{_txf.get("night_pending", _txf_date)} 收盤後的夜盤尚未公布（FinMind 約隔天凌晨後更新）'
            st.caption(f'🇹🇼 台指期 {_txf_contract}（日盤 {_txf_date}；{_nt_note}；資料來源：FinMind）')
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
                        f'<div style="font-size:11px;color:{_tcolor}">{_td["chg"]:+.0f}pts&nbsp;（{_tc:+.2f}%）</div>'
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
                    f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">夜盤 vs {_ngt["session_of"][5:]} 日盤結算</div>'
                    f'<div style="font-size:18px;font-weight:700;color:{_d_color}">{_diff:+.0f} 點</div>'
                    f'<div style="font-size:11px;color:{_d_color}">{_diff_p:+.2f}%</div>'
                    f'</div>',
                    unsafe_allow_html=True)

        # 警示文字
        sp_chg   = global_data.get('S&P 500',  {}).get('chg_pct', 0) or 0
        nq_chg   = global_data.get('Nasdaq',   {}).get('chg_pct', 0) or 0
        sox_chg  = global_data.get('費半 SOX', {}).get('chg_pct', 0) or 0
        tsm_chg  = global_data.get('TSM ADR',  {}).get('chg_pct', 0) or 0
        oil_chg  = global_data.get('WTI 原油', {}).get('chg_pct', 0) or 0
        gold_chg = global_data.get('黃金',     {}).get('chg_pct', 0) or 0
        dxy_chg  = global_data.get('美元指數', {}).get('chg_pct', 0) or 0

        alerts = []
        if sp_chg <= -2:
            alerts.append(f'🔴 S&P 500 大跌 {sp_chg:.1f}%，台股次日開盤偏弱，留意系統性風險')
        if nq_chg <= -2:
            alerts.append(f'🔴 Nasdaq 大跌 {nq_chg:.1f}%，科技股承壓，台股電子族群注意')
        if sox_chg <= -3:
            alerts.append(f'🔴 費半指數大跌 {sox_chg:.1f}%，台灣半導體族群開盤壓力大')
        elif sox_chg <= -1.5:
            alerts.append(f'🟡 費半指數跌 {sox_chg:.1f}%，半導體族群承壓')
        if tsm_chg <= -3:
            alerts.append(f'🔴 台積電 ADR 跌 {tsm_chg:.1f}%，台積電次日開盤跟跌機率高')
        if vix_val >= 30:
            alerts.append(f'🔴 VIX={vix_val:.1f}，市場恐慌指數偏高，波動劇烈，建議降低倉位')
        elif vix_val >= 20:
            alerts.append(f'🟡 VIX={vix_val:.1f}，市場開始出現警戒情緒，操作宜保守')
        if oil_chg >= 4:
            alerts.append(f'🟡 原油大漲 {oil_chg:+.1f}%，通膨預期升溫，留意升息壓力對科技股的影響')
        elif oil_chg <= -4:
            alerts.append(f'🟡 原油大跌 {oil_chg:.1f}%，需求疑慮升溫，留意景氣方向')
        if gold_chg >= 2:
            alerts.append(f'🟡 黃金大漲 {gold_chg:+.1f}%，避險情緒升溫，留意市場不確定性')
        if dxy_chg >= 0.8:
            alerts.append(f'🟡 美元指數走強 {dxy_chg:+.2f}%，強美元對外資流入新興市場不利')
        _tnx_val = global_data.get('美債10年', {}).get('close', 0) or 0
        _tnx_chg = global_data.get('美債10年', {}).get('chg_pct', 0) or 0
        if _tnx_val >= 4.5:
            alerts.append(f'🔴 美債10年殖利率 {_tnx_val:.2f}%，處於高位，資金成本壓力大，不利科技股估值')
        elif _tnx_val >= 4.0 and _tnx_chg > 2:
            alerts.append(f'🟡 美債10年殖利率 {_tnx_val:.2f}%（持續走升），升息疑慮升溫，留意資金輪動')

        if sp_chg >= 1 and nq_chg >= 1:
            alerts.append(f'🟢 美股普漲（S&P {sp_chg:+.1f}%，Nasdaq {nq_chg:+.1f}%），台股次日開盤偏正面')
        if sox_chg >= 2:
            alerts.append(f'🟢 費半指數大漲 {sox_chg:+.1f}%，台灣半導體族群開盤偏多')

        # 台指期夜盤警示
        if 'night' in _txf:
            _w_diff_p = _txf['night']['chg_pct'] or 0
            _w_ngt_c  = _txf['night']['close']
            if _w_diff_p <= -1.5:
                alerts.insert(0, f'🔴 台指期夜盤大跌 {_w_diff_p:.1f}%，次日開盤跳空開低機率高（收 {_w_ngt_c:,.0f} 點）')
            elif _w_diff_p >= 1.5:
                alerts.insert(0, f'🟢 台指期夜盤大漲 {_w_diff_p:+.1f}%，次日開盤跳空開高（收 {_w_ngt_c:,.0f} 點）')

        if alerts:
            for a in alerts:
                st.markdown(a)
        else:
            st.caption('外部市場無明顯異常')

        st.caption('資料來源：Yahoo Finance + TAIFEX MIS｜每5/15分鐘更新一次｜總經指標僅供參考，不納入開盤前評分')
    else:
        st.info('外部市場資料暫時無法取得（Yahoo Finance 連線中）')

    st.markdown('---')

    # ── 開盤前預判（每日常態化）────────────────
    st.markdown('#### 🔭 開盤前預判')

    # 雲端直接從 JSON 讀，確保資料是最新部署版本，不依賴 DB 匯入是否成功
    if IS_LOCAL:
        _mm  = get_market_margin(days=15)
        _fut = get_futures_institutional(days=15)
        _tpx = get_prices('TAIEX', days=250)   # 250日：S7需MA60(60筆)、pos_250需250筆才名實相符
    else:
        try:
            import json as _jmm
            _jbase = os.path.join('data', 'json')
            with open(os.path.join(_jbase, 'market_margin.json'), encoding='utf-8') as _f:
                _mm = _jmm.load(_f).get('rows', [])[-15:]
            with open(os.path.join(_jbase, 'futures_institutional.json'), encoding='utf-8') as _f:
                _fut = _jmm.load(_f).get('rows', [])[-15:]
            with open(os.path.join(_jbase, 'TAIEX.json'), encoding='utf-8') as _f:
                _tpx = _jmm.load(_f).get('prices', [])[-250:]
        except Exception as _je:
            _mm  = get_market_margin(days=15)
            _fut = get_futures_institutional(days=15)
            _tpx = get_prices('TAIEX', days=250)
    # Signal 4 與三大法人圖統一使用 chips_market_agg 來源，確保上下一致
    #
    # ⚠️ 2026-10-07：取 300 天（原本 15 天）。理由是 Signal 4 改用**滾動百分位**
    #    （見 indicators.pct_rank_score 的說明：絕對張數門檻會隨市場規模漂移，
    #    2025→2026 的 p95 就差 48%），而百分位至少需要 PCT_MIN_N=60 天的歷史。
    #    下游的 `_t86_raw` 仍只取末 15 天，行為完全不變。
    if IS_LOCAL:
        _t86_hist = get_chips_market_aggregate(days=300)
    else:
        try:
            import json as _jt86
            with open(os.path.join('data', 'json', 'chips_market_agg.json'), encoding='utf-8') as _f:
                _t86_hist = _jt86.load(_f).get('rows', [])[-300:]
        except Exception:
            _t86_hist = get_chips_market_agg_from_table(days=300)
    _t86_raw = _t86_hist[-15:]
    # 百分位用的歷史序列（**只含決策日及之前**，_t86_hist 最後一筆就是決策日）
    _t86_fg_hist = [r.get('foreign_net', 0) or 0 for r in _t86_hist]
    _t86_tr_hist = [r.get('trust_net', 0) or 0 for r in _t86_hist]
    _t86 = [{'date': r['date'],
             'foreign_net_total': r.get('foreign_net', 0),
             'trust_net_total':   r.get('trust_net', 0),
             'total_net_total':   r.get('foreign_net', 0) + r.get('trust_net', 0) + r.get('dealer_net', 0)}
            for r in _t86_raw]

    if _mm and _fut and _tpx and len(_mm) >= 2 and len(_fut) >= 2 and len(_tpx) >= 2:
        _bear_score    = 0   # 空方累積分
        _bull_score    = 0   # 多方累積分
        _bear_msgs     = []  # 空方訊號清單 (icon, msg)
        _bull_msgs     = []  # 多方訊號清單 (icon, msg)
        _stress_alerts = []  # 市場壓力監控（統一顯示框用）
        _pv_diverge    = None  # 量價背離：'distribution' | 'accumulation' | None
        _vol_trend     = 0   # Signal 8 成交量趨勢 %（供壓力監控使用）

        # ── 計算大盤技術指標（BIAS / 位置）────
        _ind_tpx   = calc_all(_tpx)
        _bias5_tpx = _ind_tpx.get('bias5')
        _bias20_tpx= _ind_tpx.get('bias20')
        _pos20_tpx = _ind_tpx.get('pos_20')
        _pos250_tpx= _ind_tpx.get('pos_250')
        _ma_trend  = _ind_tpx.get('ma_trend')

        # ══ Signal 1：TAIEX 昨日漲跌（每日必有訊號）══
        _tpx_now  = _tpx[-1]['close']
        _tpx_date = _tpx[-1]['date']   # 資料日期（取代「昨日」字眼）
        _tpx_prev = _tpx[-2]['close'] if len(_tpx) >= 2 else _tpx_now
        _tpx_chg  = (_tpx_now - _tpx_prev) / _tpx_prev * 100 if _tpx_prev else 0

        if _tpx_chg <= -2.0:
            _bear_score += 3
            _bear_msgs.append(('🔴', f'大盤大跌 **{_tpx_chg:.2f}%**（{_tpx_date}，收 {_tpx_now:,.2f}），空方強勢，動能偏空'))
        elif _tpx_chg <= -1.0:
            _bear_score += 2
            _bear_msgs.append(('🔴', f'大盤下跌 {_tpx_chg:.2f}%（{_tpx_date}，收 {_tpx_now:,.2f}），空方有壓'))
        elif _tpx_chg <= -0.3:
            _bear_score += 1
            _bear_msgs.append(('🟡', f'大盤小跌 {_tpx_chg:.2f}%（{_tpx_date}），短線偏弱'))
        elif _tpx_chg >= 2.0:
            _bull_score += 3
            _bull_msgs.append(('🟢', f'大盤大漲 **+{_tpx_chg:.2f}%**（{_tpx_date}，收 {_tpx_now:,.2f}），多方強勢'))
        elif _tpx_chg >= 1.0:
            _bull_score += 2
            _bull_msgs.append(('🟢', f'大盤上漲 +{_tpx_chg:.2f}%（{_tpx_date}，收 {_tpx_now:,.2f}），多方有力'))
        elif _tpx_chg >= 0.3:
            _bull_score += 1
            _bull_msgs.append(('🟢', f'大盤小漲 +{_tpx_chg:.2f}%（{_tpx_date}），短線偏強'))
        else:
            _bull_msgs.append(('⚪', f'大盤收平（{_tpx_date}，{_tpx_chg:+.2f}%，收 {_tpx_now:,.2f}），方向待確認'))

        # ══ Signal 2：融資5日趨勢（相對化）════
        _mb_now  = _mm[-1]['margin_balance']
        _mb_5ago = _mm[-min(5, len(_mm))]['margin_balance']
        _mb_chg  = _mb_now - _mb_5ago
        _mb_chg_pct = _mb_chg / _mb_5ago * 100 if _mb_5ago > 0 else 0

        if _mb_chg_pct >= 2.0:
            _bear_score += 2
            _bear_msgs.append(('🔴', f'融資5日大增 **{_mb_chg_pct:+.1f}%**（+{_mb_chg:,.0f}億）：散戶加槓桿，若行情反轉易出現斷頭賣壓'))
        elif _mb_chg_pct >= 0.5:
            _bear_score += 1
            _bear_msgs.append(('🟡', f'融資5日增加 {_mb_chg_pct:+.1f}%（+{_mb_chg:,.0f}億），槓桿微升'))
        elif _mb_chg_pct <= -2.0:
            _bull_score += 2
            _bull_msgs.append(('🟢', f'融資5日大減 {_mb_chg_pct:+.1f}%（{_mb_chg:,.0f}億）：去槓桿進行中，底部訊號'))
        elif _mb_chg_pct <= -0.5:
            _bull_score += 1
            _bull_msgs.append(('🟢', f'融資5日減少 {_mb_chg_pct:+.1f}%（{_mb_chg:,.0f}億），槓桿緩降偏多'))
        else:
            _bull_msgs.append(('⚪', f'融資餘額 {_mb_now:,.0f}億，5日變化 {_mb_chg_pct:+.1f}%，水位平穩'))

        # ══ Signal 3：外資台指期 日變化量（每日方向）══
        # 用日變化而非絕對值，因外資慣性持有大量淨空單作避險
        #
        # ⚠️ 2026-09-08 修正（陷阱43）：舊版用 `_fut[-2]` 取「前一日」，
        # 但那是**表裡的前一列**，不是**前一個交易日**。台指期資料缺一天時
        # （例如 9/7 缺），就變成拿 9/8 減 9/4 當「單日變化」——
        # 實測跨兩日的變化量中位數 2,513 口 vs 真正單日 1,670 口，
        # ±2分強訊號誤觸率從 8% 翻倍到 16%（門檻是照單日變化校準的）。
        # 改為用 TAIEX 交易日對齊：找不到對應日期就跳過 S3，不用錯誤基準硬算。
        _f_by_date  = {r['date']: r['foreign_net'] for r in _fut}
        _f_dates    = sorted(_f_by_date)
        _f_latest_d = _f_dates[-1] if _f_dates else None
        # 用 TAIEX 交易日序列決定「前一個交易日」與「5個交易日前」
        _tpx_days   = [p['date'] for p in _tpx]
        _f_prev_d   = None
        _f_5ago_d   = None
        if _f_latest_d and _f_latest_d in _tpx_days:
            _i = _tpx_days.index(_f_latest_d)
            _f_prev_d = _tpx_days[_i - 1] if _i >= 1 else None
            _f_5ago_d = _tpx_days[_i - 5] if _i >= 5 else None

        _f_net_now  = _f_by_date.get(_f_latest_d)
        _f_net_prev = _f_by_date.get(_f_prev_d)
        _f_net_5    = _f_by_date.get(_f_5ago_d)
        _f_day_chg  = (_f_net_now - _f_net_prev) if (_f_net_now is not None and _f_net_prev is not None) else None
        _f_trend    = (_f_net_now - _f_net_5)    if (_f_net_now is not None and _f_net_5    is not None) else None

        if _f_day_chg is None:
            _bull_msgs.append(('⚪', f'外資台指期：{_f_prev_d or "前一交易日"} 資料缺漏，'
                                    f'本項不計分（避免用跨日差當單日變化，見陷阱43）'))
        elif _f_day_chg >= 5000:
            _bull_score += 2
            _bull_msgs.append(('🟢', f'外資台指期大幅回補 **+{_f_day_chg:,} 口**（{_tpx_date}，淨 {_f_net_now:+,} 口），期貨轉多'))
        elif _f_day_chg >= 3000:
            _bull_score += 1
            _bull_msgs.append(('🟢', f'外資台指期回補 +{_f_day_chg:,} 口（{_tpx_date}，淨 {_f_net_now:+,} 口），偏多'))
        elif _f_day_chg <= -5000:
            _bear_score += 2
            _bear_msgs.append(('🔴', f'外資台指期大幅擴空 **{_f_day_chg:,} 口**（{_tpx_date}，淨 {_f_net_now:+,} 口），期貨轉空'))
        elif _f_day_chg <= -3000:
            _bear_score += 1
            _bear_msgs.append(('🟡', f'外資台指期擴空 {_f_day_chg:,} 口（{_tpx_date}，淨 {_f_net_now:+,} 口），偏空'))
        else:
            _bull_msgs.append(('⚪', f'外資台指期變化 {_f_day_chg:+,} 口（{_tpx_date}），部位平穩（淨 {_f_net_now:+,} 口）'))

        # 5日趨勢（方向動能）——同樣需要日期對齊，缺資料就不計分
        if _f_trend is None:
            pass
        elif _f_trend <= -8000:
            _bear_score += 1
            _bear_msgs.append(('🟡', f'外資期貨5日持續擴空 {_f_trend:+,} 口，空方方向動能明顯'))
        elif _f_trend >= 8000:
            _bull_score += 1
            _bull_msgs.append(('🟢', f'外資期貨5日持續回補 +{_f_trend:,} 口，多方方向動能明顯'))

        # ══ Signal 4：T86 外資現貨總買賣超（每日直接訊號）══
        if _t86 and len(_t86) >= 1:
            _t86_latest = _t86[-1]
            _t86_foreign = _t86_latest.get('foreign_net_total', 0) or 0
            _t86_trust   = _t86_latest.get('trust_net_total',   0) or 0
            _t86_date    = _t86_latest.get('date', '')

            # 外資現貨（單位：張，全市場約 1,090 檔 4 碼普通股加總）
            #
            # ⚠️ 2026-10-07 兩項修正（為了重測策略D 而做的前置檢查挖出來的）：
            #  (1) **排除 ETF**（database._ORDINARY_STOCK_SQL）。主動型 ETF 的
            #      「外資買賣超」是初級市場申購買回量，不是外資在買股票。
            #      實測 ETF 占外資絕對值中位 41%、**11% 的日子把方向整個翻轉**。
            #  (2) **絕對門檻改成滾動百分位**。原本的 1,050,000／800,000／650,000
            #      是用近 51 天校準的，拉到 258 天實際觸發率只有 1.6/5.0/7.8%
            #      （陷阱34 自訂的目標是 5/15/30%）；而且量級會隨市場規模漂移
            #      （外資 p95：2025 是 366,841、2026 是 544,660，差 48%）。
            #      詳見 indicators.pct_rank_score 的註解。
            _fg_sc, _fg_pct = pct_rank_score(_t86_foreign, _t86_fg_hist)
            _tr_sc, _tr_pct = pct_rank_score(_t86_trust,   _t86_tr_hist)
            _pct_txt = f'近{len(_t86_fg_hist)}日第 {_fg_pct:.0f} 百分位' if _fg_pct is not None else '歷史樣本不足'

            if _fg_sc >= 3:
                _bull_score += 3
                _bull_msgs.append(('🟢', f'外資現貨大買超 **+{_t86_foreign:,} 張**（{_t86_date}，{_pct_txt}），現貨大量流入'))
            elif _fg_sc == 2:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'外資現貨買超 +{_t86_foreign:,} 張（{_t86_date}，{_pct_txt}），籌碼偏多'))
            elif _fg_sc == 1:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'外資現貨小幅買超 +{_t86_foreign:,} 張（{_t86_date}，{_pct_txt}），偏多'))
            elif _fg_sc <= -3:
                _bear_score += 3
                _bear_msgs.append(('🔴', f'外資現貨大賣超 **{_t86_foreign:,} 張**（{_t86_date}，{_pct_txt}），現貨大量流出'))
            elif _fg_sc == -2:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'外資現貨賣超 {_t86_foreign:,} 張（{_t86_date}，{_pct_txt}），籌碼偏空'))
            elif _fg_sc == -1:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'外資現貨小幅賣超 {_t86_foreign:,} 張（{_t86_date}，{_pct_txt}），偏空'))
            else:
                _bull_msgs.append(('⚪', f'外資現貨買賣超 {_t86_foreign:+,} 張（{_t86_date}，{_pct_txt}），中性'))

            # 投信方向（輔助訊號，同樣改用滾動百分位；只給 ±1 分，不分強弱）
            if _tr_sc > 0:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'投信買超 +{_t86_trust:,} 張（{_t86_date}），法人偏多'))
            elif _tr_sc < 0:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'投信賣超 {_t86_trust:,} 張（{_t86_date}），法人調節'))

        # ══ Signal 5：大盤 BIAS5（短線偏差）══
        if _bias5_tpx is not None:
            if _bias5_tpx >= 5:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'大盤 BIAS5={_bias5_tpx:+.1f}%：短線嚴重過熱，高檔壓回機率高'))
            elif _bias5_tpx >= 2:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'大盤 BIAS5={_bias5_tpx:+.1f}%：短線偏熱，注意短線壓力'))
            elif _bias5_tpx <= -5:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'大盤 BIAS5={_bias5_tpx:+.1f}%：短線嚴重超賣，技術反彈機率高'))
            elif _bias5_tpx <= -2:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'大盤 BIAS5={_bias5_tpx:+.1f}%：短線偏超賣，留意反彈'))
            else:
                _bull_msgs.append(('⚪', f'大盤 BIAS5={_bias5_tpx:+.1f}%，短線均線附近'))

        # BIAS20（中線偏差）
        if _bias20_tpx is not None:
            if _bias20_tpx >= 8:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'大盤 BIAS20={_bias20_tpx:+.1f}%：中線過熱，均值回歸壓力'))
            elif _bias20_tpx <= -8:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'大盤 BIAS20={_bias20_tpx:+.1f}%：中線超賣，反彈動能累積'))

        # ══ Signal 6：大盤近1年位置 ══
        if _pos250_tpx is not None:
            if _pos250_tpx >= 90:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'大盤近1年位置 {_pos250_tpx:.0f}%：接近年度高點，追高風險高'))
            elif _pos250_tpx >= 75:
                _bull_msgs.append(('⚪', f'大盤近1年位置 {_pos250_tpx:.0f}%，中高檔'))
            elif _pos250_tpx <= 10:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'大盤近1年位置 {_pos250_tpx:.0f}%：接近年度低點，長線支撐強'))
            elif _pos250_tpx <= 25:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'大盤近1年位置 {_pos250_tpx:.0f}%：中低檔，長線具吸引力'))
            else:
                _bull_msgs.append(('⚪', f'大盤近1年位置 {_pos250_tpx:.0f}%，中間區間'))

        # ══ Signal 7：均線排列（MA趨勢）════
        if _ma_trend == 'bullish':
            _bull_score += 1
            _bull_msgs.append(('🟢', f'大盤均線多頭排列（MA5＞MA20＞MA60），中線趨勢向上'))
        elif _ma_trend == 'bearish':
            _bear_score += 1
            _bear_msgs.append(('🟡', f'大盤均線空頭排列（MA5＜MA20＜MA60），中線趨勢向下'))

        # ══ Signal 8：成交量趨勢 + 量價背離偵測 ═════════
        _vols = [p['value'] for p in _tpx[-5:] if p.get('value', 0) > 0]
        if len(_vols) >= 3:
            _vol_avg3    = sum(_vols[-3:]) / 3
            _vol_avg_pre = sum(_vols[:max(1, len(_vols)-3)]) / max(1, len(_vols)-3)
            _vol_trend   = (_vol_avg3 - _vol_avg_pre) / _vol_avg_pre * 100 if _vol_avg_pre else 0
            if _vol_trend <= -15:
                if _tpx_chg >= 0.5:     # 漲時量縮 → 分配跡象（偏空）
                    _bear_score += 1
                    _bear_msgs.append(('🟡', f'量縮上漲（{_tpx_chg:+.1f}% / 量萎縮 {_vol_trend:.0f}%），分配跡象'))
                    _pv_diverge = 'distribution'
                elif _tpx_chg <= -0.5:  # 跌時量縮 → 跌勢趨緩（偏多）
                    _bull_score += 1
                    _bull_msgs.append(('🟢', f'量縮下跌（{_tpx_chg:.1f}% / 量萎縮 {_vol_trend:.0f}%），跌勢趨緩'))
                    _pv_diverge = 'accumulation'
                else:
                    _bear_score += 1
                    _bear_msgs.append(('🟡', f'近3日成交量萎縮 {_vol_trend:.0f}%，市場觀望'))
            elif _vol_trend >= 20:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'近3日成交量放大 {_vol_trend:.0f}%，市場積極度提升'))

        # ══ Signal 9：外部市場（台指期夜盤 / 美股 / 費半 / TSM ADR / VIX）══
        # 台指期夜盤：只在「最新日盤之後」的那場才計分（陷阱58）。舊版會把已被日盤
        # 反映過的前一晚夜盤再計一次 Bear/Bull +3。
        _txf_score_data = _txf   # 共用已抓的快取，不重複請求
        if 'night' in _txf_score_data:
            _txf_ngt   = _txf_score_data['night']
            _txf_ngt_c = _txf_ngt['close']
            _txf_diff_p = _txf_ngt['chg_pct'] or 0   # spread_per = 夜盤 vs 日盤 %
            if _txf_diff_p <= -1.5:
                _bear_score += 3
                _bear_msgs.append(('🔴', f'台指期夜盤大跌 {_txf_diff_p:.1f}%（收 {_txf_ngt_c:,.0f}），次日開盤跳空開低機率高'))
            elif _txf_diff_p <= -0.5:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'台指期夜盤走弱 {_txf_diff_p:.1f}%（收 {_txf_ngt_c:,.0f}），次日開盤偏弱'))
            elif _txf_diff_p >= 1.5:
                _bull_score += 3
                _bull_msgs.append(('🟢', f'台指期夜盤大漲 {_txf_diff_p:+.1f}%（收 {_txf_ngt_c:,.0f}），次日開盤跳空開高機率高'))
            elif _txf_diff_p >= 0.5:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'台指期夜盤走強 {_txf_diff_p:+.1f}%（收 {_txf_ngt_c:,.0f}），次日開盤偏多'))
            else:
                _bull_msgs.append(('⚪', f'台指期夜盤收平（{_txf_ngt_c:,.0f}），與日盤差距 {_txf_diff_p:+.1f}%'))

        if global_data:
            _sp_chg  = global_data.get('S&P 500',  {}).get('chg_pct', 0) or 0
            _nq_chg  = global_data.get('Nasdaq',   {}).get('chg_pct', 0) or 0
            _sox_chg = global_data.get('費半 SOX', {}).get('chg_pct', 0) or 0
            _tsm_chg = global_data.get('TSM ADR',  {}).get('chg_pct', 0) or 0
            _vix_now = global_data.get('VIX',      {}).get('close',   0) or 0

            # 美股
            if _sp_chg <= -2.5 or _nq_chg <= -2.5:
                _bear_score += 3
                _bear_msgs.append(('🔴', f'美股重挫（S&P {_sp_chg:+.1f}% / Nasdaq {_nq_chg:+.1f}%）：台股跳空開低機率極高'))
            elif _sp_chg <= -1.0:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'美股收跌（S&P {_sp_chg:+.1f}%），台股開盤偏弱'))
            elif _sp_chg >= 1.5:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'美股上漲（S&P {_sp_chg:+.1f}% / Nasdaq {_nq_chg:+.1f}%）：台股跟漲動能充足'))
            elif _sp_chg >= 0.5:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'美股小漲（S&P {_sp_chg:+.1f}%），台股開盤偏正面'))
            else:
                _bull_msgs.append(('⚪', f'美股收平（S&P {_sp_chg:+.1f}%）'))

            # 費半指數（台灣半導體權重高，單獨計分）
            if _sox_chg <= -3.0:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'費半指數大跌 {_sox_chg:.1f}%，台灣半導體族群開盤壓力大'))
            elif _sox_chg <= -1.5:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'費半指數跌 {_sox_chg:.1f}%，半導體族群承壓'))
            elif _sox_chg >= 2.5:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'費半指數大漲 {_sox_chg:+.1f}%，台灣半導體族群開盤偏多'))
            elif _sox_chg >= 1.0:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'費半指數漲 {_sox_chg:+.1f}%，半導體族群有利'))

            # 台積電 ADR
            if _tsm_chg <= -2.5:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'台積電 ADR 大跌 {_tsm_chg:.1f}%，台積電開盤跟跌壓力大'))
            elif _tsm_chg <= -1.0:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'台積電 ADR 跌 {_tsm_chg:.1f}%，台積電開盤有壓'))
            elif _tsm_chg >= 2.0:
                _bull_score += 2
                _bull_msgs.append(('🟢', f'台積電 ADR 大漲 {_tsm_chg:+.1f}%，台積電領漲機率高'))
            elif _tsm_chg >= 1.0:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'台積電 ADR 漲 {_tsm_chg:+.1f}%，台積電開盤有利'))

            # VIX 恐慌指數
            if _vix_now >= 28:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'VIX={_vix_now:.1f}，市場極度恐慌，波動風險大'))
            elif _vix_now >= 20:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'VIX={_vix_now:.1f}，市場情緒偏謹慎'))
            elif 0 < _vix_now <= 16:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'VIX={_vix_now:.1f}，市場情緒穩定，風險偏好良好'))

            # 台幣急貶（USD/TWD 上漲 = 台幣貶值 = 外資匯出壓力上升）
            _twd_chg = global_data.get('USD/TWD', {}).get('chg_pct', 0) or 0
            if _twd_chg >= 1.0:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'台幣急貶 {_twd_chg:+.2f}%（USD/TWD），外資匯出壓力上升'))
                _stress_alerts.append({'level': 2, 'icon': '🔴', 'title': '台幣急貶',
                                       'detail': f'單日大幅貶值 {_twd_chg:+.2f}%，外資匯出壓力高，警戒'})
            elif _twd_chg >= 0.5:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'台幣走弱 {_twd_chg:+.2f}%（USD/TWD），留意外資動向'))
                _stress_alerts.append({'level': 1, 'icon': '🟡', 'title': '台幣走弱',
                                       'detail': f'單日貶值 {_twd_chg:+.2f}%，留意外資是否同步撤退'})
            elif _twd_chg <= -0.5:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'台幣升值 {abs(_twd_chg):.2f}%（USD/TWD），外資匯入跡象'))

        # ══ Signal 10：斷頭 / 多殺多風險評估（大跌時觸發）══
        _s10_alert_level = 0   # 0=無, 1=輕度, 2=警告, 3=嚴重
        _s10_alert_info  = {}  # 供警告框使用的詳細資訊
        if len(_mm) >= 3:
            _ms_now      = _mm[-1].get('margin_sell', 0) or 0
            _mb_s10      = _mm[-1].get('margin_balance', 0) or 0
            _mb_d1_s10   = _mm[-2].get('margin_balance', 0) or 0
            _mb_d2_s10   = _mm[-3].get('margin_balance', 0) or 0
            _ss_buy_s10  = _mm[-1].get('short_buy', 0) or 0
            _ss_bal_s10  = _mm[-1].get('short_balance', 0) or 0
            _mb_lots_s10 = _mm[-1].get('margin_lots', 0) or 0   # 融資餘額（張），與 margin_sell 同單位

            # 融資賣出比例：昨日融資賣出（張） / 融資餘額（張）
            # 注意：分母必須用 margin_lots（張），不能用 margin_balance（億元），單位不同會產生離譜比例
            _ms_ratio = _ms_now / _mb_lots_s10 * 100 if _mb_lots_s10 > 0 else 0
            # 融資餘額連續萎縮幅度
            _mb_d1_shrink = (_mb_s10 - _mb_d1_s10) / _mb_d1_s10 * 100 if _mb_d1_s10 > 0 else 0
            _mb_d2_shrink = (_mb_d1_s10 - _mb_d2_s10) / _mb_d2_s10 * 100 if _mb_d2_s10 > 0 else 0
            # 融券回補比例
            _ss_ratio = _ss_buy_s10 / _ss_bal_s10 * 100 if _ss_bal_s10 > 0 else 0

            # 條件 A/B：多殺多 / 斷頭風險（依嚴重程度取最高）
            if _tpx_chg <= -3.0 and _ms_ratio >= 5.0:
                _bear_score += 3
                _bear_msgs.append(('🔴', f'⚡ **多殺多啟動**：{_tpx_date} 跌幅 {_tpx_chg:.2f}%，'
                                   f'融資賣出比例 **{_ms_ratio:.1f}%**（正常 ＜2.5%），'
                                   f'強制斷頭引發恐慌拋售，今日開盤續跌風險高'))
                _s10_alert_level = 3
                _s10_alert_info  = {'title': '⚡ 多殺多啟動', 'chg': _tpx_chg, 'date': _tpx_date,
                                    'ratio': _ms_ratio, 'type': 'margin_sell'}
            elif _tpx_chg <= -3.0 and _ms_ratio >= 3.5:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'⚠️ **多殺多跡象**：{_tpx_date} 跌幅 {_tpx_chg:.2f}%，'
                                   f'融資賣出比例 **{_ms_ratio:.1f}%**（異常偏高），'
                                   f'斷頭賣壓仍在釋放，注意今日開盤量能'))
                _s10_alert_level = 2
                _s10_alert_info  = {'title': '⚠️ 多殺多跡象', 'chg': _tpx_chg, 'date': _tpx_date,
                                    'ratio': _ms_ratio, 'type': 'margin_sell'}
            elif _tpx_chg <= -2.0 and _ms_ratio >= 3.5:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'🔻 **斷頭風險**：{_tpx_date} 跌幅 {_tpx_chg:.2f}%，'
                                   f'融資賣出比例 {_ms_ratio:.1f}%（＞3.5% 警戒），'
                                   f'槓桿戶面臨維持率壓力，今日若再跌易觸發連鎖斷頭'))
                _s10_alert_level = 2
                _s10_alert_info  = {'title': '🔻 斷頭風險', 'chg': _tpx_chg, 'date': _tpx_date,
                                    'ratio': _ms_ratio, 'type': 'margin_sell'}
            elif _tpx_chg <= -2.0 and _ms_ratio >= 2.5:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'融資賣出比例 {_ms_ratio:.1f}%（{_tpx_date} 跌 {_tpx_chg:.2f}%），'
                                   f'略偏高，注意槓桿戶是否開始被動去槓桿'))
                _s10_alert_level = max(_s10_alert_level, 1)
                if not _s10_alert_info:
                    _s10_alert_info = {'title': '融資去槓桿提示', 'chg': _tpx_chg, 'date': _tpx_date,
                                       'ratio': _ms_ratio, 'type': 'margin_sell'}

            # 條件 C：斷頭加速（連續 2 日融資餘額萎縮 ≥ 1.5%/日，獨立評估）
            if _mb_d1_shrink <= -1.5 and _mb_d2_shrink <= -1.5:
                _bear_score += 2
                _bear_msgs.append(('🔴', f'📉 **斷頭加速**：融資餘額連續 2 日快速萎縮'
                                   f'（{_mb_d2_shrink:.1f}% → {_mb_d1_shrink:.1f}%），'
                                   f'被動斷頭持續進行，賣壓尚未出清'))
                _s10_alert_level = max(_s10_alert_level, 2)
                if _s10_alert_info.get('type') != 'margin_sell' or _s10_alert_level < 3:
                    _s10_alert_info.setdefault('shrink', f'{_mb_d2_shrink:.1f}% → {_mb_d1_shrink:.1f}%')
                    _s10_alert_info.setdefault('title', '📉 斷頭加速')
                    _s10_alert_info.setdefault('date', _tpx_date)
            elif _mb_d1_shrink <= -1.5:
                _bear_score += 1
                _bear_msgs.append(('🟡', f'融資餘額（{_tpx_date}）萎縮 {_mb_d1_shrink:.1f}%，'
                                   f'確認部分強制斷頭已發生，觀察今日是否延續'))
                _s10_alert_level = max(_s10_alert_level, 1)
                _s10_alert_info.setdefault('shrink', f'{_mb_d1_shrink:.1f}%')
                _s10_alert_info.setdefault('title', '融資去槓桿提示')
                _s10_alert_info.setdefault('date', _tpx_date)

            # 條件 D：融券大量回補（空頭獲利了結 = 短線反彈支撐，獨立評估）
            if _tpx_chg <= -2.0 and _ss_ratio >= 3.0:
                _bull_score += 1
                _bull_msgs.append(('🟢', f'💡 **融券回補**：{_tpx_date} 融券回補比例 {_ss_ratio:.1f}%（＞3% 偏高），'
                                   f'空頭獲利了結，可能提供短線技術性反彈支撐'))

        # ══ Signal 11：選擇權 P/C 比率 ══
        _pc_rank = None   # 供轉折觀察清單使用（資料不足時維持 None）
        try:
            if IS_LOCAL:
                from database import get_options_pc as _get_pc
                _pc_data = _get_pc(days=60)
            else:
                import json as _jpc
                _pc_path = os.path.join('data', 'json', 'options_pc.json')
                with open(_pc_path, encoding='utf-8') as _f:
                    _pc_data = _jpc.load(_f).get('rows', [])
            if len(_pc_data) >= 5:
                _pc_now  = _pc_data[-1].get('pc_ratio', 0)
                _pc_vals = [r['pc_ratio'] for r in _pc_data if r.get('pc_ratio')]
                _pc_rank = round(len([x for x in _pc_vals if x <= _pc_now]) / len(_pc_vals) * 100)
                _pc_date = _pc_data[-1].get('date', '')
                # 低百分位（樂觀過熱）→ 偏空；高百分位（悲觀避險）→ 偏空；極高（恐慌底）→ 偏多
                if _pc_rank <= 15:
                    _bull_score += 0  # 樂觀但過熱，不加分，僅記錄
                    _bull_msgs.append(('🟡', f'P/C 比率（{_pc_date}）{_pc_now:.2f}，'
                                       f'歷史第 {_pc_rank} 百分位，市場過度樂觀，留意過熱風險'))
                elif _pc_rank >= 90:
                    _bull_score += 1
                    _bull_msgs.append(('🟢', f'P/C 比率（{_pc_date}）{_pc_now:.2f}，'
                                       f'歷史第 {_pc_rank} 百分位，市場極度恐慌，可能接近短線底部'))
                elif _pc_rank >= 75:
                    _bear_score += 1
                    _bear_msgs.append(('🟡', f'P/C 比率（{_pc_date}）{_pc_now:.2f}，'
                                       f'歷史第 {_pc_rank} 百分位，市場避險需求偏高'))
                elif _pc_rank <= 25:
                    _bear_score += 1
                    _bear_msgs.append(('🟡', f'P/C 比率（{_pc_date}）{_pc_now:.2f}，'
                                       f'歷史第 {_pc_rank} 百分位，市場偏樂觀，注意過熱風險'))
        except Exception:
            pass  # 尚無 P/C 資料，靜默略過

        # ══ 市場壓力監控：三大法人同步賣超 ══
        if _t86_raw:
            _t86_lr  = _t86_raw[-1]
            _t86_fr  = _t86_lr.get('foreign_net', 0) or 0
            _t86_tr  = _t86_lr.get('trust_net',   0) or 0
            _t86_dr  = _t86_lr.get('dealer_net',  0) or 0
            _t86_rd  = _t86_lr.get('date', '')
            if _t86_fr < 0 and _t86_tr < 0 and _t86_dr < 0:
                _all_sell_abs = abs(_t86_fr) + abs(_t86_tr) + abs(_t86_dr)
                if _t86_fr < -80000 and _all_sell_abs > 150000:
                    _bear_score += 2
                    _stress_alerts.append({
                        'level': 2, 'icon': '🔴', 'title': '三大法人同步大賣超',
                        'detail': (f'外資 {_t86_fr:,} / 投信 {_t86_tr:,} / 自營 {_t86_dr:,} 張（{_t86_rd}）'
                                   f'，合計 {-_all_sell_abs:,} 張')
                    })
                elif _all_sell_abs > 30000:
                    _bear_score += 1
                    _stress_alerts.append({
                        'level': 1, 'icon': '🟡', 'title': '三大法人同步賣超',
                        'detail': (f'外資 {_t86_fr:,} / 投信 {_t86_tr:,} / 自營 {_t86_dr:,} 張（{_t86_rd}）')
                    })

        # ══ 市場壓力監控：外資連續賣超天數 ══
        if _t86_raw:
            _foreign_consec = 0
            for _rr in reversed(_t86_raw):
                if _rr.get('foreign_net', 0) < 0:
                    _foreign_consec += 1
                else:
                    break
            if _foreign_consec >= 10:
                _bear_score += 2
                _stress_alerts.append({
                    'level': 2, 'icon': '🔴', 'title': f'外資連續賣超 {_foreign_consec} 天',
                    'detail': f'持續淨賣出 {_foreign_consec} 個交易日，籌碼面壓力沉重'
                })
            elif _foreign_consec >= 5:
                _bear_score += 1
                _stress_alerts.append({
                    'level': 1, 'icon': '🟡', 'title': f'外資連續賣超 {_foreign_consec} 天',
                    'detail': f'連續 {_foreign_consec} 日淨賣出，法人態度偏保守'
                })

        # ══ 市場壓力監控：量價背離（由 Signal 8 計算，此處加入警示清單）══
        if _pv_diverge == 'distribution':
            _stress_alerts.append({
                'level': 1, 'icon': '🟡', 'title': '量縮上漲（分配跡象）',
                'detail': f'大盤漲 {_tpx_chg:+.1f}% 但量萎縮 {_vol_trend:.0f}%，留意法人藉反彈出貨'
            })
        elif _pv_diverge == 'accumulation':
            _stress_alerts.append({
                'level': 0, 'icon': '🟢', 'title': '量縮下跌（跌勢趨緩）',
                'detail': f'大盤跌 {_tpx_chg:.1f}% 但量萎縮 {_vol_trend:.0f}%，賣壓衰竭跡象'
            })

        # ── 整理訊號清單 ──────────────────────
        _bear_real    = [(i, m) for i, m in _bear_msgs if i != '⚪']
        _bull_real    = [(i, m) for i, m in _bull_msgs if i != '⚪']
        _bull_neutral = [(i, m) for i, m in _bull_msgs if i == '⚪']

        # ── 顯示：空方訊號 ─────────────────────
        if _bear_real:
            st.markdown('**📉 空方訊號：**')
            for icon, msg in _bear_real:
                _ic = '#ef4444' if icon == '🔴' else '#f59e0b'
                st.markdown(
                    f'<div style="padding:5px 12px;border-left:3px solid {_ic};margin-bottom:4px;font-size:13px">'
                    f'{icon} {msg}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                '<div style="padding:5px 12px;border-left:3px solid #475569;margin-bottom:4px;'
                'font-size:13px;color:#94a3b8">✅ 目前無空方訊號</div>', unsafe_allow_html=True)

        # ── 顯示：多方訊號 ─────────────────────
        if _bull_real or _bull_neutral:
            st.markdown('**📈 多方訊號：**')
            for icon, msg in _bull_real:
                st.markdown(
                    f'<div style="padding:5px 12px;border-left:3px solid #22c55e;margin-bottom:4px;font-size:13px">'
                    f'{icon} {msg}</div>', unsafe_allow_html=True)
            for icon, msg in _bull_neutral:
                st.markdown(
                    f'<div style="padding:5px 12px;border-left:3px solid #475569;margin-bottom:4px;'
                    f'font-size:13px;color:#94a3b8">{icon} {msg}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                '<div style="padding:5px 12px;border-left:3px solid #475569;margin-bottom:4px;'
                'font-size:13px;color:#94a3b8">⚪ 目前無明顯多方訊號</div>', unsafe_allow_html=True)

        st.markdown('')

        # ── 大盤評分（填入頂部佔位符）────────────
        _net = _bear_score - _bull_score  # 正 = 偏空，負 = 偏多
        _ms  = max(0, min(100, 50 - _net * 5))   # 0–100 分

        # 存入 session_state，供策略頁使用
        st.session_state['_market_ms']   = _ms
        st.session_state['_market_net']  = _net
        st.session_state['_market_bear'] = _bear_score
        st.session_state['_market_bull'] = _bull_score
        # ⚠️ 一起記下「這個分數算自哪一天的資料」（2026-09-12，陷阱46）。
        # 沒有這一行，讀取端就無法分辨手上的值是今天的還是三天前的——
        # 而這四處（側邊欄旗標／策略頁門檻／減碼警報／進場登錄）全都會默默用舊值。
        st.session_state['_market_ms_date'] = _tpx_date

        if   _ms >= 85: _ms_grade = '強烈偏多'; _ms_c = '#22c55e'; _ms_bg = '#0a2010'
        elif _ms >= 70: _ms_grade = '偏多';     _ms_c = '#4ade80'; _ms_bg = '#0a1a0a'
        elif _ms >= 55: _ms_grade = '中性偏多'; _ms_c = '#86efac'; _ms_bg = '#0a150a'
        elif _ms >= 45: _ms_grade = '中性';     _ms_c = '#94a3b8'; _ms_bg = '#1a1f2e'
        elif _ms >= 35: _ms_grade = '中性偏空'; _ms_c = '#f59e0b'; _ms_bg = '#1a1505'
        elif _ms >= 20: _ms_grade = '偏空';     _ms_c = '#f97316'; _ms_bg = '#2d1500'
        else:           _ms_grade = '強烈偏空'; _ms_c = '#ef4444'; _ms_bg = '#2d0a0a'

        _ms_rec = _market_advice(_ms)   # 與投資策略頁共用同一份文字

        # 趨勢標籤：從上次載入的歷史評分取前一點作比較
        # 取最近一份評分歷史快取（key 帶資料日期，見下方走勢圖區塊的說明）。
        # 這裡跑在歷史計算之前，且資料剛更新時當日 key 還不存在，
        # 因此掃描所有 `_market_score_history_v3_*` 取日期最新的一份——
        # 趨勢標籤只需要「前一個評分點」，用稍舊的那份仍然正確。
        _ms_hist_keys = sorted(k for k in st.session_state
                               if k.startswith('_market_score_history_v3_'))
        _ms_prev_hist = st.session_state.get(_ms_hist_keys[-1], []) if _ms_hist_keys else []
        if len(_ms_prev_hist) >= 2:
            _ms_td = _ms - _ms_prev_hist[-2]['ms']
            if   _ms_td >= 3:  _ms_trend, _ms_trend_c = '趨強', '#22c55e'
            elif _ms_td <= -3: _ms_trend, _ms_trend_c = '趨弱', '#ef4444'
            else:              _ms_trend, _ms_trend_c = '持穩', '#94a3b8'
            _ms_trend_html = (
                f'&nbsp;&nbsp;<span style="font-size:13px;font-weight:700;color:{_ms_trend_c};'
                f'background:rgba(0,0,0,0.25);padding:2px 7px;border-radius:4px">{_ms_trend}</span>'
            )
        else:
            _ms_trend_html = ''

        _market_score_placeholder.markdown(
            f'<div style="background:{_ms_bg};border:2px solid {_ms_c};'
            f'border-radius:10px;padding:14px 18px;margin-bottom:16px">'
            f'<div style="display:flex;align-items:center;gap:20px">'
            f'<div style="text-align:center;min-width:70px">'
            f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">大盤評分</div>'
            f'<div style="font-size:40px;font-weight:800;color:{_ms_c};line-height:1">{_ms}</div>'
            f'<div style="font-size:10px;color:#475569;margin-top:2px">滿分100</div></div>'
            f'<div style="border-left:1px solid #2d3748;padding-left:20px;flex:1">'
            f'<div style="font-size:18px;font-weight:700;color:{_ms_c}">{_ms_grade}'
            f'{_ms_trend_html}</div>'
            f'<div style="font-size:12px;color:#94a3b8;margin-top:6px">{_ms_rec}</div>'
            f'<div style="font-size:11px;color:#475569;margin-top:4px">'
            f'空方 +{_bear_score} ／ 多方 +{_bull_score}　｜　淨值 {_net:+d}</div>'
            f'</div></div></div>',
            unsafe_allow_html=True)

        # ── 自選股型態現況（2026-08）──
        # ⚠️ 定位（2026-08-20 依回測修訂）：這裡純粹是「目前有哪些股票處在什麼型態」的
        # 狀態揭露，**不是買點推薦、不代表這些股票比較值得買**。
        # backtest_entry_pattern.py 實測：🎯 EV +4.05%、🔥 +4.19%、不看型態 +4.67%，
        # ── 量能水位（2026-09-15 新增，純資訊，不計分不擋單）──
        # ⚠️ 定位與 🎯🔥 型態完全相同：**沒有驗證過有預測力，不可當進出場理由。**
        # 起因：使用者觀察到近日量一直縮，問系統該不該據此警戒別出手。
        # 實測（253 個交易日）：「5日量 ≤ 20日量 -15%」的日子，未來10日指數
        # 均漲 -0.46%、勝率 46.7%（基準 +2.63%／66.8%），看似有效——
        # **但那 15 天拆開只是 4 段連續期間，2 勝 2 負**，而 -3.09pp 的落差
        # 幾乎全由 2026-07-08~07-28 那一段（＝已知的 7/14 空頭）撐起來。
        # 一個事件被重疊視窗膨脹成 15 個樣本，不構成證據（同「單日進場集中度」那則教訓）。
        # 另：ER 趨勢過濾 2026-08-27 已測過並否決，結論是「震盪期表現差主要是 beta 低，
        # 不是 alpha 壞」，所以量能也不該拿來當第二層過濾器。
        try:
            _vv = [p.get('value') or 0 for p in _tpx if 0 < (p.get('value') or 0) < 50000]
            if len(_vv) >= 20:
                _v5, _v20 = sum(_vv[-5:]) / 5, sum(_vv[-20:]) / 20
                _vr = (_v5 - _v20) / _v20 * 100
                _vlab = ('量縮' if _vr <= -15 else '量能偏低' if _vr <= -5
                         else '量能放大' if _vr >= 15 else '量能回升' if _vr >= 5 else '量能持平')
                st.caption(
                    f'📊 近5日均量 **{_v5:,.0f} 億**（對比20日均量 {_v20:,.0f} 億，'
                    f'{_vr:+.1f}%／{_vlab}）　'
                    f'純現況陳述，**不計入評分、不影響進場門檻**——'
                    f'量能與後續報酬的關聯未經驗證（實測僅 4 段獨立期間、2勝2負，'
                    f'看似的效果來自單一空頭事件），請勿當作進出場理由。')
        except Exception:
            pass

        # 型態對期望報酬沒有可辨識的正面影響（🎯 只是停損率較低 18% vs 33%，
        # 影響的是離散度而非期望值——與波動度那次的結論同一形狀）。
        # 當篩選條件更糟：🎯 只保留 17%、🔥 只保留 7% 的進場機會。
        if _ms >= 45:      # ≥45：顯示型態現況；＜45 走下方 else（明講規則要你暫停）
            _pat = _scan_watchlist_patterns()
            _nc, _nb = len(_pat['consol']), len(_pat['breakout'])
            def _names(lst, k=4):
                _s = '、'.join(f'{c} {n}' for c, n in lst[:k])
                return _s + (f' 等 {len(lst)} 檔' if len(lst) > k else '')
            if _nc or _nb:
                _pat_lines = []
                if _nc:
                    _pat_lines.append(f'<span style="color:#22c55e;font-weight:700">🎯 量縮整理 '
                                      f'{_nc} 檔</span>　<span style="color:#94a3b8">'
                                      f'{_names(_pat["consol"])}</span>')
                if _nb:
                    _pat_lines.append(f'<span style="color:#f59e0b;font-weight:700">🔥 量縮後放量 '
                                      f'{_nb} 檔</span>　<span style="color:#94a3b8">'
                                      f'{_names(_pat["breakout"])}</span>')
                st.markdown(
                    f'<div style="background:#101520;border-left:4px solid #38bdf8;'
                    f'border-radius:6px;padding:10px 14px;margin-bottom:14px;font-size:12px;'
                    f'line-height:1.8">'
                    f'<span style="color:#38bdf8;font-weight:700">📍 自選股型態現況'
                    f'</span><br>' + '<br>'.join(_pat_lines) +
                    f'<div style="color:#475569;font-size:11px;margin-top:6px">'
                    f'🎯＝站上月線＋近3日量縮＋低點不破底；🔥＝量縮後今日放量突破。'
                    f'<b>純狀態揭露，不是買點推薦</b>——回測顯示型態對期望報酬沒有正面影響'
                    f'（🎯 +4.05%／🔥 +4.19%／不看型態 +4.62%），'
                    f'進場與否請以個股評分與門檻為準。</div></div>',
                    unsafe_allow_html=True)
            else:
                st.markdown(
                    f'<div style="background:#101520;border-left:4px solid #334155;'
                    f'border-radius:6px;padding:9px 14px;margin-bottom:14px;font-size:12px;'
                    f'color:#64748b">📍 自選股型態現況：目前 🎯 0 檔、🔥 0 檔。'
                    f'<b>這不影響進場判斷</b>——回測顯示無型態（「—」）的交易期望報酬'
                    f'與整體相當（+4.62% vs +4.67%），評分達標即可正常評估。</div>',
                    unsafe_allow_html=True)
        else:
            # 大盤 <45：規則本身就說暫停進場。
            # ⚠️ 舊版這裡什麼都不顯示（`if _ms >= 45` 沒有 else），理由是「偏空時
            # 不需要顯示型態現況」——但那推論只對了一半：型態確實不必顯示，
            # **「規則現在要你暫停」這件事反而最該講**，因為這正是最容易勉強出手的時候。
            # 使用者 2026-09-15 提出「盤不好時系統該不該警戒」，查下來發現想要的東西
            # 其實已經做好了（型態框的空清單設計），只是被這個條件擋在門外。
            # 純顯示，不改任何規則。
            st.markdown(
                f'<div style="background:#1a1505;border-left:4px solid #f59e0b;'
                f'border-radius:6px;padding:10px 14px;margin-bottom:14px;font-size:12px;'
                f'line-height:1.8">'
                f'<span style="color:#f59e0b;font-weight:700">⏸️ 大盤評分 {_ms} 分（＜45）'
                f'——規則：暫停進場</span><br>'
                f'<span style="color:#94a3b8">這不是「找不到標的」，是<b>策略本來就要你這時候不出手</b>。'
                f'手上部位照既有規則管理（停損／到期重新評分），不需要因為這個提示額外動作。</span>'
                f'<div style="color:#475569;font-size:11px;margin-top:6px">'
                f'空手期間沒有成本，勉強進場才有。'
                f'2026-07 空頭段實測：大盤過濾擋掉的 18 筆平均 -4.21%。</div></div>',
                unsafe_allow_html=True)

        # ── 多殺多 / 斷頭警告框 ──────────────────────────────
        if _s10_alert_level >= 2:
            _al_bg = '#2d0a0a'; _al_bc = '#ef4444'
        elif _s10_alert_level == 1:
            _al_bg = '#1a1505'; _al_bc = '#f59e0b'
        else:
            _al_bg = None

        if _al_bg and _s10_alert_info:
            _al_title = _s10_alert_info.get('title', '融資異常')
            _al_lines = []
            if 'chg' in _s10_alert_info:
                _al_date_label = _s10_alert_info.get('date', '')
                _al_lines.append(f'{_al_date_label} 大盤跌幅 <b>{_s10_alert_info["chg"]:.2f}%</b>')
            if 'ratio' in _s10_alert_info:
                _al_lines.append(f'融資賣出比例 <b>{_s10_alert_info["ratio"]:.1f}%</b>（正常值 ＜2.5%）')
            if 'shrink' in _s10_alert_info:
                _al_lines.append(f'融資餘額萎縮幅度 <b>{_s10_alert_info["shrink"]}</b>')
            _al_advice = ('建議今日暫緩進場，已持倉確認停損位置' if _s10_alert_level >= 2
                          else '留意今日開盤是否延續去槓桿，已持倉注意風控')
            # 填入頂部緊急警告佔位符（評分卡正下方，代表「正在發生的事」）
            _market_alert_placeholder.markdown(
                f'<div style="background:{_al_bg};border-left:5px solid {_al_bc};'
                f'border-radius:8px;padding:12px 16px;margin:8px 0 12px 0">'
                f'<div style="font-size:15px;font-weight:700;color:{_al_bc};margin-bottom:6px">'
                f'🚨 {_al_title}</div>'
                f'<div style="font-size:13px;color:#d4a0a0;line-height:1.7">'
                + '　'.join(_al_lines) +
                f'</div>'
                f'<div style="font-size:12px;color:#94a3b8;margin-top:8px">'
                f'💡 {_al_advice}</div>'
                f'<div style="font-size:11px;color:#64748b;margin-top:6px">'
                f'這個框描述的是<b>已經發生</b>的去槓桿（跌完才觸發），不是預警；'
                f'暫緩進場只針對新資金，已持有的部位照停損／到期規則管理。</div>'
                f'</div>',
                unsafe_allow_html=True)

        # ── 市場壓力監控（方案B統一顯示框）──────────────
        _stress_warn  = [a for a in _stress_alerts if a['level'] >= 1]
        _stress_green = [a for a in _stress_alerts if a['level'] == 0]
        if _stress_warn or _stress_green:
            _stress_max = max((a['level'] for a in _stress_warn), default=0)
            if _stress_max >= 2:
                _smb = '#2d0a0a'; _smc = '#ef4444'; _smi = '🚨'; _sml = '警告'
            else:
                _smb = '#1a1505'; _smc = '#f59e0b'; _smi = '⚠️'; _sml = '注意'
            _stress_count = len(_stress_warn)
            _stress_rows_html = ''
            for _sa in _stress_warn:
                _sc = '#ef4444' if _sa['level'] >= 2 else '#f59e0b'
                _stress_rows_html += (
                    f'<div style="display:flex;align-items:flex-start;gap:8px;margin-bottom:6px">'
                    f'<span style="min-width:18px">{_sa["icon"]}</span>'
                    f'<div><span style="color:{_sc};font-weight:700;font-size:13px">{_sa["title"]}</span>'
                    f'<span style="color:#94a3b8;font-size:12px;margin-left:8px">{_sa["detail"]}</span>'
                    f'</div></div>'
                )
            for _sa in _stress_green:
                _stress_rows_html += (
                    f'<div style="display:flex;align-items:flex-start;gap:8px;margin-bottom:6px">'
                    f'<span style="min-width:18px">{_sa["icon"]}</span>'
                    f'<div><span style="color:#22c55e;font-weight:700;font-size:13px">{_sa["title"]}</span>'
                    f'<span style="color:#94a3b8;font-size:12px;margin-left:8px">{_sa["detail"]}</span>'
                    f'</div></div>'
                )
            _smh = (f'{_smi} 市場壓力監控（{_stress_count} 項異常）'
                    if _stress_count else f'💡 市場壓力監控')
            # 填入頂部緊急警告佔位符（接在多殺多框之後，同屬「正在發生的事」）
            _market_alert_placeholder.markdown(
                f'<div style="background:{_smb};border-left:5px solid {_smc};'
                f'border-radius:8px;padding:12px 16px;margin:8px 0 12px 0">'
                f'<div style="font-size:14px;font-weight:700;color:{_smc};margin-bottom:10px">'
                f'{_smh}</div>'
                + _stress_rows_html +
                f'<div style="font-size:11px;color:#64748b;margin-top:6px">'
                f'以上各項都沒有經過回測，只描述目前的盤面狀態，不預測隔天漲跌、不構成出場理由。</div>'
                f'</div>',
                unsafe_allow_html=True)

        # ── 大盤評分歷史走勢 ──────────────────────────────
        # v3：250日回溯視窗（MA60 + 真正的250日位置），改版時換 v 號強制重算
        # ⚠️ 2026-09-02 修正：key 必須帶「資料最新日期」。
        # 舊版 key 是固定字串，一個 session 只算一次、資料更新後不會重算；
        # 而下方「動態補入今日」只補**一個**點（_tpx_date），
        # 因此若快取建立後過了兩個交易日（例如快取停在 8/31、資料已到 9/2），
        # 中間的 9/1 會整個消失在走勢圖上。帶日期後資料一更新就自動重算，缺口不再發生。
        _ms_hist_key = f'_market_score_history_v3_{_tpx_date}'
        if _ms_hist_key not in st.session_state:
            try:
                # 取 430 日：顯示最後 180 日，前面 250 日供回溯視窗（MA60 / pos_250）使用
                if IS_LOCAL:
                    _h_tpx  = get_prices('TAIEX', days=430)
                    _h_fut  = get_futures_institutional(days=430)
                    _h_mm   = get_market_margin(days=430)
                else:
                    import json as _jh
                    from config import JSON_DIR as _jd
                    _h_tpx  = _jh.load(open(os.path.join(_jd, 'TAIEX.json'))).get('prices', [])[-430:]
                    _h_fut  = _jh.load(open(os.path.join(_jd, 'futures_institutional.json'))).get('rows', [])[-430:]
                    _h_mm   = _jh.load(open(os.path.join(_jd, 'market_margin.json'))).get('rows', [])[-430:]

                _ms_hist = []
                _hi_start = max(1, len(_h_tpx) - 180)   # 只輸出最後 180 日的評分點
                for _hi in range(_hi_start, len(_h_tpx)):
                    _hd   = _h_tpx[_hi]['date']
                    _hprev= _h_tpx[_hi-1]['date']
                    _htpx = _h_tpx[max(0, _hi-250):_hi]
                    _hfut = [r for r in _h_fut if r['date'] <= _hprev][-15:]
                    _hmm  = [r for r in _h_mm  if r['date'] <= _hprev][-15:]
                    _hb, _hbl = 0, 0
                    # S1
                    if len(_htpx) >= 2:
                        _hchg = (_htpx[-1]['close'] - _htpx[-2]['close']) / _htpx[-2]['close'] * 100 if _htpx[-2]['close'] else 0
                        if   _hchg <= -2: _hb += 3
                        elif _hchg <= -1: _hb += 2
                        elif _hchg <= -.3:_hb += 1
                        elif _hchg >= 2:  _hbl+= 3
                        elif _hchg >= 1:  _hbl+= 2
                        elif _hchg >= .3: _hbl+= 1
                    # S2
                    if len(_hmm) >= 2:
                        _mb = _hmm[-1]['margin_balance']; _mb5 = _hmm[-min(5,len(_hmm))]['margin_balance']
                        _mp = (_mb - _mb5) / _mb5 * 100 if _mb5 else 0
                        if   _mp >=  2: _hb += 2
                        elif _mp >=  .5:_hb += 1
                        elif _mp <= -2: _hbl+= 2
                        elif _mp <= -.5:_hbl+= 1
                    # S3
                    if len(_hfut) >= 2:
                        _fc = _hfut[-1]['foreign_net'] - _hfut[-2]['foreign_net']
                        _ft = _hfut[-1]['foreign_net'] - _hfut[-min(5,len(_hfut))]['foreign_net']
                        if   _fc >= 3000: _hbl+= 2
                        elif _fc >= 1000: _hbl+= 1
                        elif _fc <=-3000: _hb += 2
                        elif _fc <=-1000: _hb += 1
                        if   _ft >= 2000: _hbl+= 1
                        elif _ft <=-2000: _hb += 1
                    # S5-S8（技術指標）
                    if len(_htpx) >= 6:
                        _hind = calc_all(_htpx)
                        _hb5  = _hind.get('bias5')
                        _hb20 = _hind.get('bias20')
                        _hp250= _hind.get('pos_250')
                        _hmat = _hind.get('ma_trend')
                        if _hb5 is not None:
                            if   _hb5 >=  5: _hb += 2
                            elif _hb5 >=  2: _hb += 1
                            elif _hb5 <= -5: _hbl+= 2
                            elif _hb5 <= -2: _hbl+= 1
                        if _hb20 is not None:
                            if   _hb20 >=  8: _hb += 1
                            elif _hb20 <= -8: _hbl+= 1
                        if _hp250 is not None:
                            if   _hp250 >= 90: _hb += 1
                            elif _hp250 <= 10: _hbl+= 2
                            elif _hp250 <= 25: _hbl+= 1
                        if _hmat == 'bullish': _hbl+= 1
                        elif _hmat == 'bearish': _hb+= 1
                    _hnet = _hb - _hbl
                    _hms  = max(0, min(100, 50 - _hnet * 5))
                    _ms_hist.append({'date': _hd, 'ms': _hms, 'net': _hnet,
                                     'close': _h_tpx[_hi]['close']})
                st.session_state[_ms_hist_key] = _ms_hist
            except Exception:
                st.session_state[_ms_hist_key] = []

        _ms_hist = st.session_state.get(_ms_hist_key, [])
        # 動態補入今日即時評分（不存快取，每次更新）
        _ms_hist_display = list(_ms_hist)
        if _ms_hist_display and _tpx_date > _ms_hist_display[-1]['date']:
            _ms_hist_display.append({'date': _tpx_date, 'ms': _ms, 'net': _net, 'close': _tpx_now})
        elif _ms_hist_display and _tpx_date == _ms_hist_display[-1]['date']:
            # 同一天：用即時評分（含S9–S11）覆蓋回溯評分（僅S1–S8）
            _ms_hist_display[-1] = {'date': _tpx_date, 'ms': _ms, 'net': _net, 'close': _tpx_now}
        if len(_ms_hist_display) >= 5:
            import plotly.graph_objects as go
            from plotly.subplots import make_subplots
            _mh_dates  = [h['date'] for h in _ms_hist_display]
            _mh_scores = [h['ms']   for h in _ms_hist_display]
            _mh_close  = [h['close']for h in _ms_hist_display]

            _fig_mh = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                    row_heights=[0.6, 0.4], vertical_spacing=0.04)
            _fig_mh.add_trace(go.Scatter(
                x=_mh_dates, y=_mh_scores, name='大盤評分',
                line=dict(color='#22c55e', width=2),
                mode='lines+markers',
                marker=dict(size=4,
                    color=['#22c55e' if s >= 55 else '#f59e0b' if s >= 45 else '#ef4444'
                           for s in _mh_scores])
            ), row=1, col=1)
            _fig_mh.add_hrect(y0=70, y1=100, fillcolor='rgba(34,197,94,0.08)',
                               line_width=0, row=1, col=1)
            _fig_mh.add_hrect(y0=0, y1=45, fillcolor='rgba(239,68,68,0.08)',
                               line_width=0, row=1, col=1)
            _fig_mh.add_hline(y=70, line_dash='dot', line_color='#22c55e',
                               line_width=1, row=1, col=1,
                               annotation_text='偏多70', annotation_position='left')
            _fig_mh.add_hline(y=45, line_dash='dot', line_color='#ef4444',
                               line_width=1, row=1, col=1,
                               annotation_text='偏空45', annotation_position='left')
            _fig_mh.add_trace(go.Scatter(
                x=_mh_dates, y=_mh_close, name='加權指數',
                line=dict(color='#3b82f6', width=1.5), fill='tozeroy',
                fillcolor='rgba(59,130,246,0.08)'
            ), row=2, col=1)
            _fig_mh.update_layout(
                height=300, margin=dict(t=10, b=10, l=0, r=0),
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#94a3b8'),
                legend=dict(orientation='h', y=1.08), showlegend=True)
            _fig_mh.update_xaxes(showgrid=False)
            _fig_mh.update_yaxes(showgrid=True, gridcolor='#1e293b')
            _fig_mh.update_yaxes(range=[0, 105], row=1, col=1)

            with _market_score_chart_placeholder:
                show_chart(_fig_mh, key='market_score_history_chart')
                st.caption('近180日大盤評分走勢。歷史點僅含S1–S8；最後一點為今日即時評分（含S9–S11）。綠點偏多，黃點中性，紅點偏空。')

        # ── 綜合判斷（門檻降低，讓正常行情也能判斷方向）────
        #
        # ⚠️ 2026-09-17 重大修正：這個框的「操作建議」原本從 net≥1 起就在暗示降部位
        #    （≥1「保守持倉」／≥3「逢反彈可減碼」／≥6「持股者酌情減碼」），
        #    **與正式規則策略C「持有期間不因大盤轉弱自動出場」直接矛盾，且完全沒有標註。**
        #
        #    實際後果（使用者 2026-08-19）：照這個框把緯創／微星／國泰金三檔在第 4–5 天
        #    出清（規則是 10 天），三筆出場後 15 日分別 +6.2%／+7.6%／+12.3%，全數賣飛。
        #    而那天 net 只有 +1，策略D 的兩個警報門檻（+2／+4）都沒觸發。
        #
        #    ⚠️ 這是 2026-08-20 那次修正的漏網之魚——當時把 C 與 D 拆開標示，
        #    但只改了「投資策略頁」的策略規則區塊，**大盤分析頁這個框沒跟上**。
        #    正是陷阱30 的通則再次應驗：同一類訊息文字散在多處，只改一處必定漏掉另一處。
        #
        # 修正方式：每個偏空級距都明確拆成「還沒買的」與「已持有的」兩句，
        #          已持有的一律指回策略C，並標明 D 的警報門檻在哪裡才會真的叫你減碼。
        # ⚠️ 只列策略C 的兩項正式出場條件。+4 警報屬策略D，是「提醒」不是規則——
        #    十八章已明文把 D 與 C 拆開，這裡不可把 D 混進正式清單（否則又是一次規則漂移）。
        _HOLD_RULE = ('\n\n📌 **已持有的部位：不因這個分數出場。** 正式規則（策略C）'
                      '的出場只有兩項——① 觸及停損單 ② 滿 10 個交易日且評分不足。'
                      '（⚠️ 大盤 +4 那個「全面減碼」建議已於 2026-10-08 實測後移除：'
                      '依淨值出清在 2018~2026 的 20 條配對上，報酬與回檔都是 0/20 更糟）\n\n'
                      '上面那句只針對「還沒進場」的資金。')

        if _net >= 6:
            _vcolor = '#ef4444'; _vbg = '#2d0a0a'
            _verdict = (f'🚨 **強烈偏空（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'多項空方訊號同時觸發，開盤下壓機率高。\n\n'
                       f'**尚未進場的資金：** 開盤觀望，暫停進場。'
                       + _HOLD_RULE +
                       f'\n\n💡 若確實觸發了 +4 警報要減碼：不恐慌殺低，急跌後常有技術性反彈'
                       f'（空單回補+搶短買盤），挑反彈日執行可拿到較好價格。但反彈≠反轉——'
                       f'空頭反彈通常量縮、過不了前高。若無反彈直接續跌，停損單為最後防線。')
        elif _net >= 3:
            _vcolor = '#f97316'; _vbg = '#2d1500'
            _verdict = (f'⚠️ **偏空（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'空方訊號偏多，開盤偏弱可能性較高。\n\n'
                       f'**尚未進場的資金：** 降低積極度，個股門檻已自動提高。'
                       + _HOLD_RULE +
                       f'\n\n⚠️ **這一級（淨值 {_net:+d}）還沒到減碼門檻。** 回測顯示「大盤一轉弱就出場」'
                       f'（策略D）在多頭段是錯殺：實測 alpha 明顯低於策略C，'
                       f'而本樣本期間指數仍在漲。手上的部位照原規則管理就好。')
        elif _net >= 1:
            _vcolor = '#f59e0b'; _vbg = '#1a1505'
            _verdict = (f'🟡 **中性偏空（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'空方稍佔上風，方向待確認。\n\n'
                       f'**尚未進場的資金：** 等開盤方向明朗後再決策。'
                       + _HOLD_RULE +
                       f'\n\n⚠️ 淨值 {_net:+d} **離減碼門檻（+4）還很遠**，'
                       f'這一級不構成任何出場理由。')
        elif _net <= -6:
            _vcolor = '#22c55e'; _vbg = '#0a2010'
            _verdict = (f'🚀 **強烈偏多（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'多方訊號強勁，反彈或上攻條件完備。\n\n'
                       f'**操作建議：** 開盤若量能回升，可考慮積極分批布局。\n\n'
                       f'💡 分批布局的理由是**分散進場價位**，不是「一定要等回檔」——'
                       f'回測（429筆）顯示等回檔量縮進場（🎯）的期望報酬 +4.05%，'
                       f'並沒有優於不看型態的 +4.67%，追漲（🔥 +4.19%）也沒有比較差。'
                       f'真正該守的是部位大小與停損單，不是進場當天的型態。')
        elif _net <= -3:
            _vcolor = '#4ade80'; _vbg = '#0a1a0a'
            _verdict = (f'🟢 **偏多（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'多方訊號佔優，開盤偏正面。\n\n'
                       f'**操作建議：** 可偏多操作，注意個股選股品質。\n\n'
                       f'💡 為何挑回檔買：方向由趨勢決定（偏多→可加碼），時點由價格決定'
                       f'（回檔日買比追高日買成本低）。多頭中的回檔本質是上車機會而非趨勢反轉'
                       f'（特徵：量縮、守住前低與月線）。若買進後趨勢逆轉，仍以停損單守底線。')
        elif _net <= -1:
            _vcolor = '#86efac'; _vbg = '#0a150a'
            _verdict = (f'🟩 **中性偏多（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'多方略佔優勢，觀察量能是否跟上。\n\n'
                       f'**操作建議：** 現有持股可繼續持有，小幅加碼需量能配合。')
        else:
            _vcolor = '#94a3b8'; _vbg = '#1a1f2e'
            _verdict = (f'⚪ **多空均衡（空方+{_bear_score} / 多方+{_bull_score}）**\n\n'
                       f'多空訊號相當，市場方向尚不明確。\n\n'
                       f'**操作建議：** 中性觀望，等開盤後視量價再決定方向。')

        st.markdown(
            f'<div style="background:{_vbg};border:2px solid {_vcolor};'
            f'border-radius:10px;padding:16px 18px;margin-top:10px">'
            f'<span style="color:{_vcolor};font-size:14px">{_verdict}</span>'
            f'</div>',
            unsafe_allow_html=True)

        st.caption(f'評估基準日：{_tpx_date}　空方/多方分數為各訊號加權總計（每日常態化）　｜　僅供參考，不構成投資建議')

        # ── 轉折觀察清單（偏空→空頭轉折觀察；偏多→多頭衰竭觀察）──────
        # 設計原則：不預測時間（無法可靠預測），改用條件判斷——列出「趨勢接近尾聲」的訊號，
        # 出現越多項代表越接近轉折，全部未出現代表趨勢仍在途中。
        # 顯示模式：偏空→空頭轉折清單；偏多→多頭衰竭清單；
        # 中性(net=0)不隱藏——多空訊號互相抵銷時反而最需要觀察條件，改依股價相對月線決定顯示哪一份
        _ind_ma20_mode = _ind_tpx.get('ma20')
        if _net >= 1:
            _chk_mode = 'bear'
        elif _net <= -1:
            _chk_mode = 'bull'
        else:
            _chk_mode = 'bear' if (_ind_ma20_mode and _tpx_now < _ind_ma20_mode) else 'bull'

        if True:
            # 共用資料準備
            _mb_vals_chk = [r.get('margin_balance', 0) for r in _mm if r.get('margin_balance', 0) > 0]
            _f_consec_sell_chk = 0
            for _r in reversed(_t86_raw):
                if _r.get('foreign_net', 0) < 0:
                    _f_consec_sell_chk += 1
                else:
                    break
            _f_latest_net_chk = _t86_raw[-1].get('foreign_net', 0) if _t86_raw else 0
            _ma20_chk = _ind_tpx.get('ma20')
            _ms_rising_chk = (len(_ms_hist_display) >= 3 and
                              _ms_hist_display[-1]['ms'] > _ms_hist_display[-2]['ms'] >= _ms_hist_display[-3]['ms'])
            _ms_falling_chk = (len(_ms_hist_display) >= 3 and
                               _ms_hist_display[-1]['ms'] < _ms_hist_display[-2]['ms'] <= _ms_hist_display[-3]['ms'])
            _mb_c1_chk = _mb_c2_chk = _mb_5chg_chk = None
            if len(_mb_vals_chk) >= 3:
                _mb_c1_chk = (_mb_vals_chk[-1] - _mb_vals_chk[-2]) / _mb_vals_chk[-2] * 100
                _mb_c2_chk = (_mb_vals_chk[-2] - _mb_vals_chk[-3]) / _mb_vals_chk[-3] * 100
            if len(_mb_vals_chk) >= 6:
                _mb_5chg_chk = (_mb_vals_chk[-1] - _mb_vals_chk[-6]) / _mb_vals_chk[-6] * 100

            _chk_items = []   # list of (ok: bool, html: str)

            def _chk_row(ok, title, val, plain):
                _ic = '✅' if ok else '❌'
                _tc = '#22c55e' if ok else '#8892a4'
                return (ok,
                        f'<div style="margin:6px 0;font-size:13px;line-height:1.5">'
                        f'{_ic} <b style="color:{_tc}">{title}</b>'
                        f'<span style="color:#94a3b8">　{val}</span><br>'
                        f'<span style="font-size:11px;color:#64748b">　　白話：{plain}</span></div>')

            if _chk_mode == 'bear':
                _chk_title = '🧭 空頭轉折觀察清單'
                _chk_sub   = ('出現越多 ✅ 代表越接近底部；全部 ❌ 代表空頭尚無結束跡象'
                              + ('　（目前多空訊號互相抵銷，依股價在月線之下顯示此清單）'
                                 if _net == 0 else ''))
                _chk_color = '#f97316'
                # 1. 融資餘額止穩
                _ok = (_mb_c1_chk is not None and _mb_c1_chk > -0.5 and _mb_c2_chk > -0.5)
                _val = (f'近2日變化 {_mb_c2_chk:+.1f}% / {_mb_c1_chk:+.1f}%'
                        if _mb_c1_chk is not None else '資料不足')
                _chk_items.append(_chk_row(_ok, '融資餘額止穩', _val,
                    '借錢買股票的人被強制賣出（斷頭）的壓力告一段落，該賣的賣得差不多了'))
                # 2. 量縮下跌
                _ok = (_pv_diverge == 'accumulation')
                _val = '已出現' if _ok else '未出現'
                _chk_items.append(_chk_row(_ok, '量縮下跌（賣壓衰竭）', _val,
                    '還在跌但成交量明顯縮小，代表想賣的人已經賣完，跌勢自然趨緩'))
                # 3. 外資停止連續賣超
                _ok = (_f_consec_sell_chk <= 1)
                _chk_items.append(_chk_row(_ok, '外資停止連續賣超',
                    f'目前連續賣超 {_f_consec_sell_chk} 天',
                    '市場最大的賣方（外資）收手了，主要賣壓來源減少'))
                # 4. 恐慌極端（P/C 高百分位）
                _ok = (_pc_rank is not None and _pc_rank >= 90)
                _val = f'P/C 百分位 {_pc_rank}%（≥90% 觸發）' if _pc_rank is not None else '資料不足'
                _chk_items.append(_chk_row(_ok, '恐慌情緒達極端', _val,
                    '買保險（避險部位）的人多到極點；歷史上市場怕到極致時，反而常是底部'))
                # 5. 大盤評分連續回升
                _chk_items.append(_chk_row(_ms_rising_chk, '大盤評分連續回升',
                    '已連續回升' if _ms_rising_chk else '尚未回升',
                    '本工具的綜合訊號連續改善中，空方力道在減弱'))
                # 6. 站回月線
                _ok = (_ma20_chk is not None and _tpx_now >= _ma20_chk)
                _val = (f'指數 {_tpx_now:,.0f} / 月線 {_ma20_chk:,.0f}'
                        if _ma20_chk else '資料不足')
                _chk_items.append(_chk_row(_ok, '站回月線之上', _val,
                    '指數回到近20日平均成本之上，短線買進的人多數解套，賣壓減輕'))
                _chk_note = ('註：清單為條件判斷，非時間預測。空頭要走多久取決於下跌原因'
                             '（估值修正通常數週、系統性風險可能數月），無法從盤後資料預估；'
                             '與其猜時間，不如每天確認上述條件出現了幾項。')
            else:
                _chk_title = '🧭 多頭衰竭觀察清單'
                _chk_sub   = ('出現越多 ⚠️ 代表漲勢越接近尾聲；全部正常代表多頭健康'
                              + ('　（目前多空訊號互相抵銷，依股價在月線之上顯示此清單）'
                                 if _net == 0 else ''))
                _chk_color = '#22c55e'
                # 1. 融資餘額急增
                _ok = (_mb_5chg_chk is not None and _mb_5chg_chk >= 3)
                _val = (f'近5日 {_mb_5chg_chk:+.1f}%（≥+3% 觸發）'
                        if _mb_5chg_chk is not None else '資料不足')
                _chk_items.append(_chk_row(_ok, '融資餘額急增', _val,
                    '散戶借錢追高的量暴增，籌碼變得不穩，一跌就容易引發連環賣壓'))
                # 2. 漲時量縮
                _ok = (_pv_diverge == 'distribution')
                _chk_items.append(_chk_row(_ok, '漲時量縮（分配跡象）',
                    '已出現' if _ok else '未出現',
                    '價格還在漲但成交量縮小，可能是大戶邊漲邊把股票倒給散戶'))
                # 3. 外資由買轉賣
                _ok = (_f_latest_net_chk < 0)
                _chk_items.append(_chk_row(_ok, '外資由買轉賣',
                    f'最新一日 {_f_latest_net_chk:+,} 張',
                    '市場最大的買方開始收手甚至反手賣出，上漲的燃料減少'))
                # 4. 過度樂觀（P/C 低百分位）
                _ok = (_pc_rank is not None and _pc_rank <= 25)
                _val = f'P/C 百分位 {_pc_rank}%（≤25% 觸發）' if _pc_rank is not None else '資料不足'
                _chk_items.append(_chk_row(_ok, '市場過度樂觀', _val,
                    '幾乎沒人買保險（避險）＝大家都不怕跌；歷史上全場樂觀時反而要小心'))
                # 5. 大盤評分連續下滑
                _chk_items.append(_chk_row(_ms_falling_chk, '大盤評分連續下滑',
                    '已連續下滑' if _ms_falling_chk else '未下滑',
                    '本工具的綜合訊號連續轉弱，多方力道在減退'))
                # 6. 短線乖離過大
                _ok = (_bias5_tpx is not None and _bias5_tpx >= 5)
                _val = (f'BIAS5 {_bias5_tpx:+.1f}%（≥+5% 觸發）'
                        if _bias5_tpx is not None else '資料不足')
                _chk_items.append(_chk_row(_ok, '短線乖離過大', _val,
                    '指數漲太快、離近5日平均成本太遠，短線獲利的人容易賣出造成回檔'))
                _chk_note = ('註：清單為條件判斷，非時間預測。多頭能走多久無法預估；'
                             '出現的警訊越多，越應該把「逢回檔買」改成「逢反彈減碼」的心態。')

            _chk_hit = sum(1 for ok, _ in _chk_items if ok)
            _chk_html = ''.join(h for _, h in _chk_items)
            # 填入頁面頂部的佔位符（大盤評分卡正下方）
            # 2026-12-17：改為預設收起的 expander。使用者回饋「設了一堆清單，感覺一點用處都沒有」，
            # 而這份清單的六項**沒有一項經過回測**；2026-07 與 2026-10/11 兩次大跌前都沒有預警作用
            # （十四章、十五章樣本外 Q3）。保留但不再佔據頁面頂部的第一眼位置。
            with _market_checklist_placeholder.expander(
                    f'{_chk_title}（{_chk_hit}/{len(_chk_items)} 項）— 未經回測驗證，預設收起',
                    expanded=False):
                st.markdown(
                    f'<div style="background:#141720;border:1px solid #252a38;'
                    f'border-radius:10px;padding:14px 18px;margin-bottom:14px">'
                    f'<div style="font-size:15px;font-weight:700;color:{_chk_color};margin-bottom:2px">'
                    f'{_chk_title}　<span style="font-size:13px">{_chk_hit} / {len(_chk_items)} 項出現</span></div>'
                    f'<div style="font-size:11px;color:#64748b;margin-bottom:8px">{_chk_sub}</div>'
                    + _chk_html +
                    f'<div style="font-size:11px;color:#475569;margin-top:8px">{_chk_note}</div>'
                    f'<div style="font-size:11px;color:#f59e0b;margin-top:6px">'
                    f'⚠️ 這六項都沒有經過回測：出現幾項不代表離底部或高點多近，'
                    f'也不能拿來預判隔天會不會大跌（2026-07、2026-10/11 兩次實測都沒有預警作用）。'
                    f'只用來描述目前的盤面狀態。</div>'
                    f'</div>',
                    unsafe_allow_html=True)
    else:
        st.info('資料不足，無法進行開盤前預判（需至少5日融資融券及期貨資料）')

    st.markdown('---')

    prices = get_prices('TAIEX', days=400)   # 400日：年線(MA240)需要240+交易日
    if not prices:
        st.warning('尚無大盤資料，請先按左側「🔄 手動更新資料」抓取最新資料。')
        return

    ind = calc_all(prices)

    close     = prices[-1]['close']
    date      = prices[-1]['date']
    chg       = prices[-1]['change']
    chg_pct   = prices[-1]['change_pct']
    prev      = prices[-2]['close'] if len(prices) >= 2 else close

    # ── 頂部指標列 ─────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        chg_color = '🔴' if chg < 0 else '🟢'
        chg_sign  = f'{chg:+.2f}' if chg else '0.00'
        st.metric(
            f'加權指數（{date}）',
            f'{close:,.2f}',
            delta=f'{chg_sign} ({chg_pct:+.2f}%)'
        )
    with col2:
        # 動態均線位置：對稱顯示「腳下支撐」與「頭上反壓」，下跌與回升皆適用
        # 含半年線/年線（需 DB 有 120/240+ 交易日資料，不足時自動略過該線）
        ma5   = ind.get('ma5')
        ma20  = ind.get('ma20')
        ma60  = ind.get('ma60')
        ma120 = ind.get('ma120')
        ma240 = ind.get('ma240')
        _ml_lines = [(n, v) for n, v in [('5日線', ma5), ('月線', ma20), ('季線', ma60),
                                         ('半年線', ma120), ('年線', ma240)] if v]
        if _ml_lines:
            _ml_sup = [(n, v) for n, v in _ml_lines if close >= v]   # 站上的線（支撐）
            _ml_res = [(n, v) for n, v in _ml_lines if close < v]    # 未站上的線（反壓）
            _ml_names = '/'.join(n for n, _ in _ml_lines)
            if not _ml_res:
                st.metric('均線位置', '全數站上', delta='站上所有均線 ✅')
                st.caption('｜'.join(f'{n} {v:,.0f}' for n, v in _ml_lines))
            elif not _ml_sup:
                _near_r = min(_ml_res, key=lambda x: x[1])   # 最近的反壓
                st.metric('均線位置', '全數跌破', delta=f'跌破 {_ml_names} ❌')
                st.caption(f'最近反壓：{_near_r[0]} {_near_r[1]:,.0f}（{close - _near_r[1]:+,.0f} 點）')
            else:
                _ml_order = {'5日線': 1, '月線': 2, '季線': 3, '半年線': 4, '年線': 5}
                _best_sup = max(_ml_sup, key=lambda x: _ml_order[x[0]])   # 站上的最長週期線
                _near_sup = max(_ml_sup, key=lambda x: x[1])              # 最近的支撐（值最高）
                _near_res = min(_ml_res, key=lambda x: x[1])              # 最近的反壓（值最低）
                st.metric('均線位置', f'{_best_sup[0]}之上',
                          delta=f'{_near_res[0]}反壓 {_near_res[1]:,.0f} ⚠️')
                st.caption(f'支撐：{_near_sup[0]} {_near_sup[1]:,.0f}（{close - _near_sup[1]:+,.0f} 點）'
                           f'｜距{_near_res[0]} {close - _near_res[1]:+,.0f} 點')
        else:
            st.metric('均線位置', '資料不足')
    with col3:
        rsi = ind.get('rsi')
        if rsi:
            rsi_label = ('超買區' if rsi > 70 else '超賣區' if rsi < 30 else '健康區')
            st.metric('RSI(14)', f'{rsi}', delta=rsi_label)
        else:
            st.metric('RSI(14)', '—')
    with col4:
        pos_65 = ind.get('pos_65')
        h65    = ind.get('high_65')
        l65    = ind.get('low_65')
        if pos_65 is not None:
            pos_label = '高檔區 ⚠️' if pos_65 >= 80 else '低檔區 ✅' if pos_65 <= 20 else '中段整理'
            st.metric('近3個月位置', f'{pos_65}%', delta=pos_label)
            st.caption(f'區間 {l65:,.0f} ～ {h65:,.0f}')
        else:
            st.metric('近3個月位置', '—')

    # ── 大盤本益比指標 ──────────────────────
    pe_data = get_market_pe(days=250)
    if pe_data:
        latest_pe = pe_data[-1]
        pe_val  = latest_pe.get('pe_ratio')
        pb_val  = latest_pe.get('pb_ratio')
        dy_val  = latest_pe.get('div_yield')
        pe_date = latest_pe.get('date', '')

        # 判斷函式
        def pe_judgment(pe):
            if pe is None:
                return '—', '#94a3b8'
            if pe < 14:
                return f'歷史低估區 ✅', '#22c55e'
            if pe < 18:
                return '合理估值', '#94a3b8'
            if pe < 22:
                return '偏高，留意風險 ⚠️', '#f59e0b'
            return '高估，泡沫風險 🔴', '#ef4444'

        def pb_judgment(pb):
            if pb is None:
                return '—', '#94a3b8'
            if pb < 1.5:
                return '淨值偏低，具支撐', '#22c55e'
            if pb < 2.2:
                return '合理', '#94a3b8'
            if pb < 3.0:
                return '偏高', '#f59e0b'
            return '高估', '#ef4444'

        pe_jdg, pe_color = pe_judgment(pe_val)
        pb_jdg, pb_color = pb_judgment(pb_val)

        pc1, pc2, pc3 = st.columns(3)
        pc1.markdown(
            f'**大盤本益比（PE）**<br>'
            f'<span style="font-size:26px;font-weight:700;color:{pe_color}">'
            f'{"%.2f" % pe_val if pe_val else "—"}</span><br>'
            f'<span style="font-size:12px;color:#64748b">{pe_jdg}　資料日期：{pe_date}</span>',
            unsafe_allow_html=True)
        pc2.markdown(
            f'**大盤股價淨值比（PB）**<br>'
            f'<span style="font-size:26px;font-weight:700;color:{pb_color}">'
            f'{"%.2f" % pb_val if pb_val else "—"}</span><br>'
            f'<span style="font-size:12px;color:#64748b">{pb_jdg}</span>',
            unsafe_allow_html=True)
        pc3.markdown(
            f'**大盤殖利率**<br>'
            f'<span style="font-size:26px;font-weight:700;color:#38bdf8">'
            f'{"%.2f" % dy_val + "%" if dy_val else "—"}</span><br>'
            f'<span style="font-size:12px;color:#64748b">整體市場配息水準</span>',
            unsafe_allow_html=True)

        st.markdown('')

        # 本益比歷史線圖
        if len(pe_data) >= 5:
            pe_dates  = [r['date']     for r in pe_data]
            pe_series = [r['pe_ratio'] for r in pe_data]
            pb_series = [r['pb_ratio'] for r in pe_data]

            fig_pe = go.Figure()
            fig_pe.add_trace(go.Scatter(
                x=pe_dates, y=pe_series, name='本益比(PE)',
                line=dict(color='#f59e0b', width=2),
                yaxis='y1'
            ))
            if any(v is not None for v in pb_series):
                fig_pe.add_trace(go.Scatter(
                    x=pe_dates, y=pb_series, name='股價淨值比(PB)',
                    line=dict(color='#a78bfa', width=1.5, dash='dot'),
                    yaxis='y2'
                ))
            # 本益比參考線
            for ref_val, ref_label, ref_color in [
                (14, 'PE 14（低估）', 'rgba(34,197,94,0.5)'),
                (18, 'PE 18（合理上緣）', 'rgba(148,163,184,0.4)'),
                (22, 'PE 22（高估）', 'rgba(239,68,68,0.4)'),
            ]:
                fig_pe.add_hline(
                    y=ref_val, line_color=ref_color, line_width=1, line_dash='dash',
                    annotation_text=ref_label,
                    annotation_position='left',
                    annotation_font_size=10,
                    annotation_font_color=ref_color,
                )
            fig_pe.update_layout(
                height=260,
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                margin=dict(l=0, r=0, t=10, b=0),
                legend=dict(orientation='h', y=1.12),
                yaxis=dict(title='本益比', gridcolor='#1e293b', side='left'),
                yaxis2=dict(title='PB', overlaying='y', side='right',
                            gridcolor='rgba(0,0,0,0)', showgrid=False),
                xaxis=dict(gridcolor='#1e293b'),
                font=dict(color='#94a3b8', size=11),
            )
            st.markdown('**大盤本益比 / 股價淨值比 歷史走勢**')
            show_chart(fig_pe)

        # 判斷文字
        pe_msgs = []
        if pe_val is not None:
            if pe_val < 14:
                pe_msgs.append(f'🟢 **本益比 {pe_val:.1f}x**，處於歷史低估區（< 14x），市場評價偏低，具長期投資吸引力。')
            elif pe_val < 18:
                pe_msgs.append(f'⚪ **本益比 {pe_val:.1f}x**，估值合理（14–18x），整體市場無明顯高低估。')
            elif pe_val < 22:
                pe_msgs.append(f'🟡 **本益比 {pe_val:.1f}x**，估值偏高（18–22x），需留意獲利能否支撐股價。')
            else:
                pe_msgs.append(f'🔴 **本益比 {pe_val:.1f}x**，估值偏貴（> 22x），歷史高位，建議保守應對。')
        if pb_val is not None and pb_val < 1.5:
            pe_msgs.append(f'📌 股價淨值比 {pb_val:.2f}x，接近帳面價值，下方支撐相對強。')
        if dy_val is not None and dy_val >= 4.0:
            pe_msgs.append(f'💰 大盤殖利率 {dy_val:.2f}%，高於一般定存水準，股市吸引力強。')
        for msg in pe_msgs:
            st.markdown(msg)
        st.caption(f'資料來源：TWSE BWIBBU_ALL｜資料日期：{pe_data[-1].get("date","")}｜本益比為市場中位數，14以下歷史偏低、22以上偏高')
        st.markdown('---')

    st.caption(f'資料來源：Yahoo Finance ^TWII（指數）/ TWSE FMTQIK（成交金額）　｜　指數資料日期：{date}　｜　成交金額單位：億元')

    # ── 乖離率 + 區間位置 ────────────────────
    _bias5  = ind.get('bias5')
    _bias20 = ind.get('bias20')
    _pos20  = ind.get('pos_20')
    _pos250 = ind.get('pos_250')

    def _bc(b):
        if b is None: return '#94a3b8'
        if b > 5:  return '#ef4444'
        if b > 2:  return '#f59e0b'
        if b < -5: return '#22c55e'
        if b < -2: return '#38bdf8'
        return '#94a3b8'

    def _bl(b):
        if b is None: return '—'
        if b > 5:  return '短線過熱 ⚠️'
        if b > 2:  return '偏貴，不追高'
        if b < -5: return '短線超賣 ✅'
        if b < -2: return '偏便宜'
        return '正常貼線'

    def _pc(p):
        if p is None: return '#94a3b8'
        return '#ef4444' if p >= 80 else '#22c55e' if p <= 20 else '#f59e0b'

    def _pl(p):
        if p is None: return '—'
        return '高檔區 ⚠️' if p >= 80 else '低檔區 ✅' if p <= 20 else '中間段'

    mb1, mb2, mb3, mb4 = st.columns(4)
    mb1.markdown(
        f'**BIAS5（vs MA5）**<br>'
        f'<span style="font-size:24px;font-weight:700;color:{_bc(_bias5)}">{f"{_bias5:+.2f}%" if _bias5 is not None else "—"}</span><br>'
        f'<span style="font-size:11px;color:#64748b">{_bl(_bias5)}</span>', unsafe_allow_html=True)
    mb2.markdown(
        f'**BIAS20（vs MA20）**<br>'
        f'<span style="font-size:24px;font-weight:700;color:{_bc(_bias20)}">{f"{_bias20:+.2f}%" if _bias20 is not None else "—"}</span><br>'
        f'<span style="font-size:11px;color:#64748b">{_bl(_bias20)}</span>', unsafe_allow_html=True)
    mb3.markdown(
        f'**近1個月位置（20日）**<br>'
        f'<span style="font-size:24px;font-weight:700;color:{_pc(_pos20)}">{f"{_pos20:.1f}%" if _pos20 is not None else "—"}</span><br>'
        f'<span style="font-size:11px;color:#64748b">{_pl(_pos20)}</span>', unsafe_allow_html=True)
    mb4.markdown(
        f'**近1年位置（250日）**<br>'
        f'<span style="font-size:24px;font-weight:700;color:{_pc(_pos250)}">{f"{_pos250:.1f}%" if _pos250 is not None else "—"}</span><br>'
        f'<span style="font-size:11px;color:#64748b">{_pl(_pos250)}</span>', unsafe_allow_html=True)
    st.caption('BIAS > +5% 短線過熱、< -5% 超賣　｜　位置 ≥80% 高檔、≤20% 低檔')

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
            # 距高點：負值正常（還沒到）→ 灰；趨近0或正值（已在高點附近）→ 紅
            _hi_color = '#ef4444' if _d_hi >= -200 else '#f97316' if _d_hi >= -500 else '#94a3b8'
            # 距低點：正值正常（站在低點上方）→ 綠；趨近0（接近低點）→ 紅
            _lo_color = '#22c55e' if _d_lo >= 500 else '#f59e0b' if _d_lo >= 200 else '#ef4444'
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
    st.caption('距高點：負值 = 目前收盤低於區間最高點的點數（越負離高點越遠）　｜　距低點：正值 = 目前收盤高於區間最低點的點數（越正離低點越遠）')
    st.markdown('')

    # ── 走勢圖 ─────────────────────────────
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
            x=dates, y=ma5s, name='MA5',
            line=dict(color='#f59e0b', width=1),
            connectgaps=True
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=dates, y=ma20s, name='MA20',
            line=dict(color='#a78bfa', width=1),
            connectgaps=True
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=dates, y=ma60s, name='MA60',
            line=dict(color='#22c55e', width=1),
            connectgaps=True
        ), row=1, col=1)

        # 布林通道（淺灰色帶）
        if bb_upper_s and bb_lower_s and len(dates) == len(bb_upper_s):
            fig.add_trace(go.Scatter(
                x=dates, y=bb_upper_s, name='布林上軌',
                mode='lines',
                line=dict(color='rgba(180,180,180,0.4)', width=1),
                showlegend=True
            ), row=1, col=1)
            fig.add_trace(go.Scatter(
                x=dates, y=bb_lower_s, name='布林下軌',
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
                    name='20日均量',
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
            st.caption('⚠️ 部分歷史成交金額尚未補正（舊版資料），請按「🔄 手動更新資料」即可補全。')

        # ── 成交量判斷 ──────────────────────────
        # 過濾掉 0 值（yfinance 近日資料有時為 0）
        valid_vols = [(i, v) for i, v in enumerate(volumes) if v and v > 0]
        if valid_vols and len(valid_vols) >= 10:
            # 取最後一個有效量及其對應日期
            last_idx, vol_today = valid_vols[-1]
            vol_date = dates[last_idx] if last_idx < len(dates) else ''

            valid_only = [v for _, v in valid_vols]
            vol_ma5  = sum(valid_only[-5:])  / min(5,  len(valid_only))
            vol_ma20 = sum(valid_only[-20:]) / min(20, len(valid_only))
            vol_ratio20 = vol_today / vol_ma20 if vol_ma20 > 0 else 1.0

            # 近5日 vs 前5日趨勢
            recent5 = sum(valid_only[-5:])  / min(5, len(valid_only))
            prev5   = sum(valid_only[-10:-5]) / min(5, len(valid_only[-10:-5])) if len(valid_only) >= 10 else recent5
            vol_trend = (recent5 - prev5) / prev5 * 100 if prev5 > 0 else 0

            # 對應的收盤漲跌
            is_up = closes[last_idx] >= closes[last_idx - 1] if last_idx > 0 else True

            vol_msgs = []
            if vol_ratio20 >= 2.0:
                color  = '#ef4444' if is_up else '#22c55e'
                action = '放量上攻，多方積極' if is_up else '放量下殺，空方強勢'
                vol_msgs.append(f'<span style="color:{color}">🔥 **爆量**（{vol_date}，約20日均量 {vol_ratio20:.1f} 倍）：{action}，需觀察後續方向確認。</span>')
            elif vol_ratio20 >= 1.3:
                action = '量增上漲，趨勢偏多' if is_up else '量增下跌，短線偏弱'
                vol_msgs.append(f'<span style="color:#f59e0b">📈 **量能偏大**（{vol_date}，20日均量 {vol_ratio20:.1f} 倍）：{action}。</span>')
            elif vol_ratio20 <= 0.6:
                vol_msgs.append(f'<span style="color:#64748b">😴 **縮量**（{vol_date}，僅20日均量 {vol_ratio20:.1f} 倍）：市場觀望，方向不明，不宜追高殺低。</span>')
            else:
                vol_msgs.append(f'<span style="color:#94a3b8">⚪ **量能正常**（{vol_date}，20日均量 {vol_ratio20:.1f} 倍）：市場交投平穩。</span>')

            if vol_trend >= 30:
                vol_msgs.append(f'<span style="color:#22c55e">📊 近5日量能持續放大（+{vol_trend:.0f}%），市場活絡度提升，動能增強。</span>')
            elif vol_trend <= -30:
                vol_msgs.append(f'<span style="color:#64748b">📉 近5日量能持續萎縮（{vol_trend:.0f}%），動能減弱，短線整理機率較高。</span>')

            for msg in vol_msgs:
                st.markdown(msg, unsafe_allow_html=True)
            st.caption(f'資料日期：{vol_date}　成交金額：{vol_today:,.0f} 億元　5日均量：{vol_ma5:,.0f} 億　20日均量：{vol_ma20:,.0f} 億　（來源：TWSE FMTQIK）')

    # ── 大盤 K 線解讀 ─────────────────────────
    if len(prices) >= 2:
        td = prices[-1]
        yd = prices[-2]
        o, h, l, c = td.get('open',0), td.get('high',0), td.get('low',0), td.get('close',0)
        vol_td   = td.get('value', 0)   # 成交金額（億元，FMTQIK 補正後）
        avg_vol20 = sum(p.get('value',0) for p in prices[-21:-1]) / 20 if len(prices) >= 21 else 0

        if o and h and l and c:
            body        = abs(c - o)
            total_range = h - l if h > l else 0.001
            upper_wick  = h - max(o, c)
            lower_wick  = min(o, c) - l
            is_red      = c < o
            upper_pct   = round(upper_wick / total_range * 100, 1)
            lower_pct   = round(lower_wick / total_range * 100, 1)
            body_pct    = round(body / total_range * 100, 1)
            vol_ratio   = round(vol_td / avg_vol20, 2) if avg_vol20 else 0

            st.markdown('#### 🕯️ 大盤今日 K 線解讀')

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
                        x=_mk_dates, y=_mk_ma5[-_n:], name='MA5',
                        line=dict(color='#f59e0b', width=1.2), connectgaps=True))
                if _mk_ma20 and len(_mk_ma20) >= _n:
                    _fig_mk.add_trace(go.Scatter(
                        x=_mk_dates, y=_mk_ma20[-_n:], name='MA20',
                        line=dict(color='#a78bfa', width=1.2), connectgaps=True))
                if _mk_ma60 and len(_mk_ma60) >= _n:
                    _fig_mk.add_trace(go.Scatter(
                        x=_mk_dates, y=_mk_ma60[-_n:], name='MA60',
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
                mkc4.metric('收盤', f'{c:,.2f}', delta=f'{c-yd["close"]:+.2f}')

            st.markdown('')
            k_msgs = []

            if upper_pct >= 40:
                k_msgs.append(('🔴', f'**長上影線**（{upper_pct:.0f}%）：指數攻高後遭強力壓回，市場高檔賣壓明顯，次日偏弱。'))
            elif upper_pct >= 20:
                k_msgs.append(('🟡', f'**中上影線**（{upper_pct:.0f}%）：高點有壓，多方未能完全掌控，需觀察次日能否突破。'))

            if lower_pct >= 40:
                k_msgs.append(('🟢', f'**長下影線**（{lower_pct:.0f}%）：低點有強力買盤承接，底部支撐力道強，次日偏強。'))
            elif lower_pct >= 20:
                k_msgs.append(('🟡', f'**中下影線**（{lower_pct:.0f}%）：低點有支撐，但承接力道有限，觀察量能確認。'))

            if body_pct >= 60:
                if not is_red:
                    k_msgs.append(('🟢', f'**大紅K**（實體 {body_pct:.0f}%）：多方強勢主導全日，買氣充沛。'))
                else:
                    k_msgs.append(('🔴', f'**大黑K**（實體 {body_pct:.0f}%）：空方強勢主導全日，賣壓沉重。'))
            elif body_pct <= 15:
                if upper_pct >= 25 and lower_pct >= 25:
                    k_msgs.append(('🟡', '**十字星**：多空交戰激烈，方向未定，為潛在轉折訊號。'))
                else:
                    k_msgs.append(('🟡', '**小實體**：多空力道相當，盤整格局，方向待確認。'))

            if vol_ratio >= 2.0:
                if not is_red and upper_pct < 30:
                    k_msgs.append(('🟢', f'**爆量收紅**（均量 {vol_ratio}倍）：市場資金積極進場，指數後市動能強。'))
                elif not is_red and upper_pct >= 30:
                    k_msgs.append(('🔴', f'**爆量長上影**（均量 {vol_ratio}倍）：大量攻高後被壓回，法人可能在出貨，需警戒。'))
                elif is_red:
                    k_msgs.append(('🔴', f'**爆量收黑**（均量 {vol_ratio}倍）：大量殺出，空方主導，次日偏弱。'))
            elif vol_ratio >= 1.3:
                k_msgs.append(('🟡', f'**溫和放量**（均量 {vol_ratio}倍）：市場參與度提升，方向參考 K 線型態。'))
            elif 0 < vol_ratio <= 0.6:
                k_msgs.append(('🟡', f'**明顯縮量**（均量 {vol_ratio}倍）：市場觀望，訊號可信度降低，不宜追高殺低。'))

            scores = sum(1 for m in k_msgs if m[0] == '🟢') - sum(1 for m in k_msgs if m[0] == '🔴')
            if scores >= 2:
                verdict = '🟢 **大盤次日偏多**：多項訊號支持，留意開盤量能確認方向。'
            elif scores <= -2:
                verdict = '🔴 **大盤次日偏空**：多項賣壓訊號，建議謹慎，注意季線支撐。'
            else:
                verdict = '🟡 **大盤次日中性**：訊號混雜，建議觀察開盤 30 分鐘量價確認方向。'

            for icon, msg in k_msgs:
                color = '#22c55e' if icon == '🟢' else '#ef4444' if icon == '🔴' else '#f59e0b'
                st.markdown(
                    f'<div style="padding:5px 10px;border-left:3px solid {color};margin-bottom:5px">'
                    f'{icon} {msg}</div>', unsafe_allow_html=True)

            st.markdown(
                f'<div style="background:#1a1f2e;border-radius:8px;padding:12px 16px;margin-top:8px">'
                f'<span style="font-size:14px">{verdict}</span></div>',
                unsafe_allow_html=True)
            st.caption(
                f'資料日期：{td["date"]}　振幅：{total_range:,.2f}點　'
                f'實體：{body_pct:.0f}%　上影：{upper_pct:.0f}%　下影：{lower_pct:.0f}%　'
                f'成交金額：{vol_td:,.0f} 億　均量：{avg_vol20:,.0f} 億')

    st.markdown('---')

    # ── 三大法人現貨每日買賣超 ──────────────────
    st.markdown('#### 🏦 三大法人現貨每日買賣超（張）')
    # 本機用 chips 原始表彙總；雲端直接讀 JSON 檔（不經 DB，確保資料最新）
    if IS_LOCAL:
        _chips_agg = get_chips_market_aggregate(days=20)
    else:
        try:
            import json as _jca
            with open(os.path.join('data', 'json', 'chips_market_agg.json'), encoding='utf-8') as _f:
                _all_rows = _jca.load(_f).get('rows', [])
            _chips_agg = _all_rows[-20:] if len(_all_rows) > 20 else _all_rows
        except Exception:
            _chips_agg = get_chips_market_agg_from_table(days=20)

    if not _chips_agg:
        st.info('尚無三大法人現貨資料，請按「🔄 手動更新資料」取得。')
    else:
        _ca_dates   = [r['date']        for r in _chips_agg]
        _ca_foreign = [r['foreign_net'] for r in _chips_agg]
        _ca_trust   = [r['trust_net']   for r in _chips_agg]
        _ca_dealer  = [r['dealer_net']  for r in _chips_agg]
        _ca_total   = [f + t + d for f, t, d in zip(_ca_foreign, _ca_trust, _ca_dealer)]

        # 最新一日指標列
        _ca_latest = _chips_agg[-1]
        _cac1, _cac2, _cac3, _cac4 = st.columns(4)
        def _cc(v): return '#ef4444' if v > 0 else '#22c55e' if v < 0 else '#94a3b8'
        def _cl(v): return f'+{v:,}' if v > 0 else f'{v:,}'
        _cac1.markdown(f'**外資現貨**<br><span style="font-size:20px;font-weight:700;color:{_cc(_ca_latest["foreign_net"])}">{_cl(_ca_latest["foreign_net"])}</span><br><span style="font-size:11px;color:#64748b">張　{_ca_latest["date"]}</span>', unsafe_allow_html=True)
        _cac2.markdown(f'**投信現貨**<br><span style="font-size:20px;font-weight:700;color:{_cc(_ca_latest["trust_net"])}">{_cl(_ca_latest["trust_net"])}</span><br><span style="font-size:11px;color:#64748b">張　{_ca_latest["date"]}</span>', unsafe_allow_html=True)
        _cac3.markdown(f'**自營商**<br><span style="font-size:20px;font-weight:700;color:{_cc(_ca_latest["dealer_net"])}">{_cl(_ca_latest["dealer_net"])}</span><br><span style="font-size:11px;color:#64748b">張　{_ca_latest["date"]}</span>', unsafe_allow_html=True)
        _cac4.markdown(f'**三大合計**<br><span style="font-size:20px;font-weight:700;color:{_cc(_ca_latest["foreign_net"]+_ca_latest["trust_net"]+_ca_latest["dealer_net"])}">{_cl(_ca_latest["foreign_net"]+_ca_latest["trust_net"]+_ca_latest["dealer_net"])}</span><br><span style="font-size:11px;color:#64748b">張　{_ca_latest["date"]}</span>', unsafe_allow_html=True)

        st.markdown('')

        # 柱狀圖：外資 / 投信 / 自營商（分組） + 三大合計折線
        _fig_chips = make_subplots(
            rows=2, cols=1, shared_xaxes=True,
            vertical_spacing=0.06, row_heights=[0.6, 0.4],
            subplot_titles=('外資 / 投信 / 自營商 日別淨買賣超', '三大合計')
        )

        # 外資（固定橘色，正負靠柱子方向區分）
        _fig_chips.add_trace(go.Bar(
            x=_ca_dates, y=_ca_foreign, name='外資',
            marker_color='#f97316', opacity=0.85
        ), row=1, col=1)
        # 投信（固定藍色）
        _fig_chips.add_trace(go.Bar(
            x=_ca_dates, y=_ca_trust, name='投信',
            marker_color='#38bdf8', opacity=0.85
        ), row=1, col=1)
        # 自營商（固定紫色）
        _fig_chips.add_trace(go.Bar(
            x=_ca_dates, y=_ca_dealer, name='自營商',
            marker_color='#a78bfa', opacity=0.75
        ), row=1, col=1)
        # 三大合計柱狀
        _fig_chips.add_trace(go.Bar(
            x=_ca_dates, y=_ca_total, name='三大合計',
            marker_color=['#ef4444' if v >= 0 else '#22c55e' for v in _ca_total],
            opacity=0.9
        ), row=2, col=1)
        # 7日移動平均線
        _ca_total_ma7 = [
            sum(_ca_total[max(0, i-6):i+1]) / len(_ca_total[max(0, i-6):i+1])
            for i in range(len(_ca_total))
        ]
        _fig_chips.add_trace(go.Scatter(
            x=_ca_dates, y=_ca_total_ma7, name='7日均線',
            line=dict(color='#f59e0b', width=1.5, dash='dot'),
            showlegend=True
        ), row=2, col=1)
        # 零基準線
        _fig_chips.add_hline(y=0, line_color='#475569', line_width=1, row=1, col=1)
        _fig_chips.add_hline(y=0, line_color='#475569', line_width=1, row=2, col=1)

        _fig_chips.update_layout(
            height=450,
            paper_bgcolor='#0d0f12', plot_bgcolor='#141720',
            font=dict(color='#e2e8f0', size=11),
            barmode='group',
            legend=dict(orientation='h', yanchor='bottom', y=1.02),
            xaxis=dict(showgrid=False, tickformat='%m/%d'),
            yaxis=dict(showgrid=True, gridcolor='#252a38', tickformat=','),
            xaxis2=dict(showgrid=False, tickformat='%m/%d'),
            yaxis2=dict(showgrid=True, gridcolor='#252a38', tickformat=','),
            margin=dict(l=0, r=0, t=40, b=0)
        )
        show_chart(_fig_chips)
        st.caption(f'資料來源：TWSE 三大法人買賣超（T86）彙總　｜　單位：張　｜　僅含上市股票、股數 ≥ 500 檔日期')

        # ── 三大法人籌碼判斷 ──────────────────
        _f_now   = _ca_foreign[-1]
        _t_now   = _ca_trust[-1]
        _d_now   = _ca_dealer[-1]
        _tot_now = _ca_total[-1]
        _ma7_now = _ca_total_ma7[-1]

        # 外資近3日趨勢（連買/連賣）
        _f_3d = _ca_foreign[-3:] if len(_ca_foreign) >= 3 else _ca_foreign
        _f_3d_buy  = sum(1 for v in _f_3d if v > 0)
        _f_3d_sell = sum(1 for v in _f_3d if v < 0)

        _chip_msgs = []
        _ca_last_date = _ca_dates[-1]  # 資料日期

        # 外資判斷
        if _f_now >= 300000:
            _chip_msgs.append(('🟢', f'外資大幅買超 **+{_f_now:,} 張**（{_ca_last_date}），主力資金大規模流入，籌碼強力偏多'))
        elif _f_now >= 100000:
            _chip_msgs.append(('🟢', f'外資買超 +{_f_now:,} 張（{_ca_last_date}），外資態度積極偏多'))
        elif _f_now >= 30000:
            _chip_msgs.append(('🟢', f'外資小幅買超 +{_f_now:,} 張（{_ca_last_date}），偏多但力道有限'))
        elif _f_now <= -300000:
            _chip_msgs.append(('🔴', f'外資大幅賣超 **{_f_now:,} 張**（{_ca_last_date}），主力資金明顯撤退，籌碼強力偏空'))
        elif _f_now <= -100000:
            _chip_msgs.append(('🔴', f'外資賣超 {_f_now:,} 張（{_ca_last_date}），外資態度偏空，需留意'))
        elif _f_now <= -30000:
            _chip_msgs.append(('🟡', f'外資小幅賣超 {_f_now:,} 張（{_ca_last_date}），態度偏保守'))
        else:
            _chip_msgs.append(('⚪', f'外資買賣超 {_f_now:+,} 張（{_ca_last_date}），方向中性'))

        # 外資連續方向
        if _f_3d_buy == 3:
            _chip_msgs.append(('🟢', f'外資連續 3 日買超，短線趨勢偏多'))
        elif _f_3d_sell == 3:
            _chip_msgs.append(('🔴', f'外資連續 3 日賣超，短線持續調節，需謹慎'))

        # 投信判斷
        if _t_now >= 80000:
            _chip_msgs.append(('🟢', f'投信大量買超 +{_t_now:,} 張（{_ca_last_date}），國內法人積極加碼'))
        elif _t_now >= 30000:
            _chip_msgs.append(('🟢', f'投信買超 +{_t_now:,} 張（{_ca_last_date}），國內法人偏多'))
        elif _t_now <= -80000:
            _chip_msgs.append(('🔴', f'投信大量賣超 {_t_now:,} 張（{_ca_last_date}），國內法人持續調節'))
        elif _t_now <= -30000:
            _chip_msgs.append(('🟡', f'投信賣超 {_t_now:,} 張（{_ca_last_date}），國內法人偏保守'))

        # 三大合計 vs 7日均線
        if _tot_now > 0 and _tot_now > _ma7_now * 1.5:
            _chip_msgs.append(('🟢', f'三大合計買超 +{_tot_now:,} 張，顯著高於 7 日均值（{_ma7_now:+,.0f}），資金積極流入'))
        elif _tot_now > 0 and _ma7_now < 0:
            _chip_msgs.append(('🟢', f'三大合計由空轉多（昨 +{_tot_now:,} 張），7 日均線仍為 {_ma7_now:+,.0f}，籌碼轉向訊號'))
        elif _tot_now < 0 and _tot_now < _ma7_now * 1.5:
            _chip_msgs.append(('🔴', f'三大合計賣超 {_tot_now:,} 張，顯著低於 7 日均值（{_ma7_now:+,.0f}），賣壓加重'))
        elif _tot_now < 0 and _ma7_now > 0:
            _chip_msgs.append(('🟡', f'三大合計由多轉空（昨 {_tot_now:,} 張），7 日均線仍為 +{_ma7_now:,.0f}，留意轉弱'))

        # 顯示
        # 三大合計規模決定最終方向（外資主導，投信為輔）
        if _tot_now >= 200000:
            _cv, _cb = '#22c55e', '#0a1a0a'
            _chip_verdict = f'🟢 **籌碼偏多**：三大法人合計大量買超 +{_tot_now:,} 張，資金面強力支撐。'
        elif _tot_now >= 50000:
            _cv, _cb = '#4ade80', '#0a150a'
            _chip_verdict = f'🟢 **籌碼略偏多**：三大法人合計買超 +{_tot_now:,} 張，資金面小幅偏正面。'
        elif _tot_now <= -200000:
            _cv, _cb = '#ef4444', '#2d0a0a'
            _chip_verdict = f'🔴 **籌碼偏空**：三大法人合計大量賣超 {_tot_now:,} 張，資金面明顯承壓。'
        elif _tot_now <= -50000:
            _cv, _cb = '#f97316', '#2d1500'
            _chip_verdict = f'🟡 **籌碼略偏空**：三大法人合計賣超 {_tot_now:,} 張，資金面小幅偏弱。'
        else:
            _cv, _cb = '#94a3b8', '#1a1f2e'
            _chip_verdict = f'⚪ **籌碼中性**：三大法人合計 {_tot_now:+,} 張，買賣方向尚不明確。'

        for icon, msg in _chip_msgs:
            if icon == '⚪':
                _ic = '#475569'
            elif icon == '🟢':
                _ic = '#22c55e'
            elif icon == '🟡':
                _ic = '#f59e0b'
            else:
                _ic = '#ef4444'
            st.markdown(
                f'<div style="padding:5px 12px;border-left:3px solid {_ic};margin-bottom:4px;font-size:13px">'
                f'{icon} {msg}</div>', unsafe_allow_html=True)

        st.markdown(
            f'<div style="background:{_cb};border:2px solid {_cv};border-radius:8px;'
            f'padding:12px 16px;margin-top:8px">'
            f'<span style="color:{_cv};font-size:14px">{_chip_verdict}</span></div>',
            unsafe_allow_html=True)
        st.markdown('')

    st.markdown('---')

    # ── 台指期三大法人未平倉 ─────────────────
    st.markdown('#### 📊 台指期三大法人未平倉口數')
    futures_data = get_futures_institutional(days=90)

    if not futures_data:
        st.info('尚無台指期未平倉資料，請按「🔄 手動更新資料」取得。')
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
        st.markdown('**未平倉口數淨額走勢（正=偏多、負=偏空）**')
        show_chart(fig_fut)

        # ── 判斷文字 ──
        f20 = [r['foreign_net'] for r in futures_data[-20:]]
        f_trend = f_nets[-1] - f_nets[-6] if len(f_nets) >= 6 else 0

        msgs = []
        if f_net > 10000:
            msgs.append(f'🟢 **外資大幅偏多** {f_net:,} 口，期貨市場看多氣氛強烈，支撐指數上漲動能。')
        elif f_net > 0:
            msgs.append(f'🟡 **外資小幅偏多** {f_net:,} 口，多空分歧，方向未明。')
        elif f_net > -10000:
            msgs.append(f'🟡 **外資小幅偏空** {f_net:,} 口，空方略佔優勢，指數偏弱。')
        else:
            msgs.append(f'🔴 **外資大幅偏空** {f_net:,} 口，法人期貨空單沉重，需留意指數下行風險。')

        if f_trend > 5000:
            msgs.append(f'📈 外資近 5 日淨多單增加 {f_trend:+,} 口，持續加碼多單，趨勢偏多。')
        elif f_trend < -5000:
            msgs.append(f'📉 外資近 5 日淨多單減少 {f_trend:+,} 口，持續擴大空單，趨勢偏空。')

        if t_net > 20000:
            msgs.append(f'🟢 **投信期貨多單** {t_net:,} 口，投信大力做多，對後市樂觀。')
        elif t_net < 0:
            msgs.append(f'🔴 **投信期貨偏空** {t_net:,} 口，投信看空後市。')

        if total_net > 20000:
            msgs.append(f'✅ **三大法人合計偏多 {total_net:,} 口**，籌碼面整體支撐行情。')
        elif total_net < -20000:
            msgs.append(f'⚠️ **三大法人合計偏空 {total_net:,} 口**，籌碼面整體壓制行情，操作需謹慎。')

        for msg in msgs:
            st.markdown(msg)

        st.caption(f'資料來源：台灣期貨交易所 TAIFEX｜資料日期：{latest["date"]}｜正值=淨多單（看多）、負值=淨空單（看空）')

    st.markdown('---')

    # ── 大盤融資融券 ─────────────────────────
    st.markdown('#### 💰 大盤融資融券')
    mmargin = get_market_margin(days=120)

    if not mmargin:
        st.info('尚無大盤融資融券資料，更新資料後即可顯示。')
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
        _cmp_label = f'較{_cmp_days}日前' if _cmp_days < 20 else '較20日前'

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
            if usage_pct >= 75:
                usage_label = '融資偏高 ⚠️'
                usage_color = '#ef4444'
            elif usage_pct <= 30:
                usage_label = '融資偏低 ✅'
                usage_color = '#22c55e'
            else:
                usage_label = '融資中性 →'
                usage_color = '#f59e0b'
            st.metric('近120日融資水位', f'{usage_pct:.0f}%', delta=usage_label)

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

        # 判斷說明
        if usage_pct >= 75:
            st.warning(f'⚠️ **融資偏高警訊**：目前融資餘額處於近120日高水位（{usage_pct:.0f}%），'
                       f'代表市場借錢追高行為偏積極。歷史上融資高水位往往是多頭末段訊號，'
                       f'需留意回檔風險，建議降低槓桿、謹慎追高。')
        elif usage_pct <= 30:
            st.success(f'✅ **融資偏低訊號**：目前融資餘額處於近120日低水位（{usage_pct:.0f}%），'
                       f'代表市場恐慌情緒較重、借錢追高意願低。歷史上融資低水位常是底部訊號，'
                       f'逢回可留意低接機會。')
        else:
            st.info(f'→ **融資中性**：目前融資水位在近120日中段（{usage_pct:.0f}%），'
                    f'市場情緒尚屬正常，操作上不特別偏多或偏空。')

        if mb_chg > 5:
            st.caption(f'📈 融資近20日增加 {mb_chg:.1f}%，籌碼略偏激進，留意高檔風險。')
        elif mb_chg < -5:
            st.caption(f'📉 融資近20日減少 {abs(mb_chg):.1f}%，籌碼正在清洗，可觀察是否落底。')
        st.caption(f'資料來源：TWSE MI_MARGN｜資料日期：{mm_date}')

    st.markdown('---')

    # ── 選擇權 P/C 比率趨勢 ──────────────────
    st.markdown('#### 📊 選擇權 P/C 比率（未平倉）')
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
        st.info('尚無 P/C 比率資料，執行「更新並同步」後即可顯示。')
    else:
        _pc_vals_all = [r['pc_ratio'] for r in _pc_chart if r.get('pc_ratio')]
        _pc_latest   = _pc_chart[-1]
        _pc_now_v    = _pc_latest.get('pc_ratio', 0)
        _pc_date_v   = _pc_latest.get('date', '')
        _pc_avg20    = round(sum(_pc_vals_all[-20:]) / min(len(_pc_vals_all), 20), 3) if _pc_vals_all else 0

        def _pc_pct_rank(val):
            if not _pc_vals_all: return 50
            return round(len([x for x in _pc_vals_all if x <= val]) / len(_pc_vals_all) * 100)

        _pc_rank_now = _pc_pct_rank(_pc_now_v)
        _pc_color_now = '#22c55e' if _pc_rank_now <= 25 else '#ef4444' if _pc_rank_now >= 75 else '#3b82f6'

        # 指標卡片
        _pcc1, _pcc2, _pcc3 = st.columns(3)
        _pcc1.metric(f'今日 P/C（{_pc_date_v}）', f'{_pc_now_v:.2f}',
                     help='賣權/買權未平倉比率。>1 代表市場偏向買保護（偏空）；<1 代表偏樂觀')
        _pcc2.metric('20日均值', f'{_pc_avg20:.2f}')
        _pcc3.metric('歷史百分位', f'{_pc_rank_now}%',
                     help=f'比過去 {"{}%的時間都貴（偏空）".format(_pc_rank_now) if _pc_rank_now >= 50 else "{}%的時間都便宜（偏多）".format(100-_pc_rank_now)}')

        # P/C 走勢圖
        _pc_dates_plot = [r['date'] for r in _pc_chart]
        _pc_vals_plot  = [r.get('pc_ratio', 0) for r in _pc_chart]
        _pc_colors     = ['#22c55e' if v < 0.7 else '#ef4444' if v > 1.3 else '#3b82f6'
                          for v in _pc_vals_plot]

        fig_pc = go.Figure()
        fig_pc.add_trace(go.Bar(
            x=_pc_dates_plot, y=_pc_vals_plot,
            marker_color=_pc_colors, opacity=0.8, name='P/C 比率'
        ))
        # 20日均線
        _pc_ma20 = []
        for _i in range(len(_pc_vals_plot)):
            _w = _pc_vals_plot[max(0, _i-19):_i+1]
            _pc_ma20.append(round(sum(_w) / len(_w), 3))
        fig_pc.add_trace(go.Scatter(
            x=_pc_dates_plot, y=_pc_ma20,
            name='20日均值', line=dict(color='#f97316', width=1.5, dash='dot')
        ))
        fig_pc.add_hline(y=0.7, line_dash='dot', line_color='#22c55e',
                         annotation_text='0.7 偏多', annotation_font_color='#22c55e',
                         annotation_font_size=11, annotation_position='right')
        fig_pc.add_hline(y=1.3, line_dash='dot', line_color='#ef4444',
                         annotation_text='1.3 偏空', annotation_font_color='#ef4444',
                         annotation_font_size=11, annotation_position='right')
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
        st.caption('綠＝偏多（<0.7）　藍＝中性（0.7–1.3）　紅＝偏空（>1.3）　橘虛線＝20日均值　｜　資料來源：TAIFEX')

    st.markdown('---')

    # ── 大盤綜合判斷 ─────────────────────────
    st.markdown('#### 大盤趨勢判斷')

    ma_trend  = ind.get('ma_trend')
    ma5       = ind.get('ma5')
    ma60      = ind.get('ma60')
    pos_65    = ind.get('pos_65')
    high_65   = ind.get('high_65')
    low_65    = ind.get('low_65')
    macd_dif  = ind.get('macd_dif')
    macd_def  = ind.get('macd_def')
    macd_hist = ind.get('macd_hist')
    k         = ind.get('k')
    d         = ind.get('d')

    col_a, col_b, col_c = st.columns(3)

    with col_a:
        st.markdown('**均線趨勢**')
        trend_map = {
            'bullish':  ('多頭排列 ↑', '#22c55e'),
            'bearish':  ('空頭排列 ↓', '#ef4444'),
            'sideways': ('均線糾結 →', '#f59e0b'),
        }
        t_label, t_color = trend_map.get(ma_trend, ('資料不足', '#6b7280'))
        st.markdown(f'<span style="color:{t_color};font-size:20px;font-weight:700">'
                    f'{t_label}</span>', unsafe_allow_html=True)
        if ma5:  st.metric('MA5',  f'{ma5:,.2f}')
        if ma20: st.metric('MA20', f'{ma20:,.2f}', delta=f'{close-ma20:+.2f}')
        if ma60: st.metric('MA60', f'{ma60:,.2f}')
        if ma_trend == 'bullish':
            st.success(f'MA5({ma5:,.0f}) > MA20({ma20:,.0f}) > MA60({ma60:,.0f})，'
                       f'三條均線多頭排列，大盤趨勢向上。')
        elif ma_trend == 'bearish':
            st.warning(f'均線空頭排列，短中長期趨勢均向下，操作需謹慎。')
        else:
            st.info('均線糾結，方向待確認，建議觀望為主。')

    with col_b:
        st.markdown('**動能指標**')
        if rsi:
            rsi_color = '#ef4444' if rsi > 75 else '#22c55e' if rsi < 35 else '#38bdf8'
            st.markdown(f'RSI(14)：<span style="color:{rsi_color};font-size:20px;font-weight:700">'
                        f'{rsi}</span>', unsafe_allow_html=True)
            if rsi > 75:
                st.warning(f'大盤 RSI={rsi} 偏高，短期指數已偏熱，留意回測壓力。')
            elif rsi < 35:
                st.success(f'大盤 RSI={rsi} 偏低，指數進入超賣區，可留意反彈機會。')
            else:
                st.info(f'RSI={rsi}，動能正常，大盤沒有明顯過熱或過冷。')

        if k and d:
            st.metric('KD', f'K={k} / D={d}')
            if k > d:
                st.success('KD 黃金交叉，短期大盤偏多。')
            else:
                st.warning('KD 死亡交叉，短期大盤偏空。')

        if macd_dif and macd_def:
            st.metric('MACD', f'DIF={macd_dif:+.1f}',
                      delta=f'柱={macd_hist:+.1f}' if macd_hist else None)
            if macd_dif > macd_def:
                st.success('MACD 多頭，中期趨勢向上。')
            else:
                st.warning('MACD 空頭，中期趨勢向下。')

    with col_c:
        st.markdown('**近3個月位置**')
        if pos_65 is not None:
            pos_color = '#ef4444' if pos_65 >= 80 else '#22c55e' if pos_65 <= 20 else '#f59e0b'
            st.markdown(f'近3個月位置：<span style="color:{pos_color};font-size:18px;font-weight:700">'
                        f'{pos_65}%</span>', unsafe_allow_html=True)
            st.caption(f'近3個月區間：{low_65:,.0f} ～ {high_65:,.0f}')
            if pos_65 >= 80:
                st.warning(f'指數位於近3個月高檔區（{pos_65}%），短期追高風險較大。')
            elif pos_65 <= 20:
                st.success(f'指數位於近3個月低檔區（{pos_65}%），若量能回升可留意反彈。')
            else:
                st.info(f'指數位於近3個月中段（{pos_65}%），方向待確認。')

    # ── 📋 大盤籌碼總判斷 ─────────────────────
    st.markdown('---')
    st.markdown('#### 📋 大盤籌碼總判斷')

    mmargin_all = get_market_margin(days=120)
    _has_data   = mmargin_all and len(mmargin_all) >= 5

    if not _has_data:
        st.info('融資融券資料不足，更新後即可顯示總判斷。')
    else:
        from config import (TWSE_CAP_COEF, TWSE_CAP_CALIBRATED,
                            TWSE_CAP_WARN_DAYS,
                            MARGIN_RATIO_WARNING, MARGIN_RATIO_DANGER)
        from datetime import datetime as _dt

        # 每日用指數估算市值（億元）
        market_cap_b     = close * TWSE_CAP_COEF            # 億元
        market_cap_t     = market_cap_b / 10000             # 兆元

        # 超過校準警告天數才提醒（預設1年）
        _days_since = (_dt.now() - _dt.strptime(TWSE_CAP_CALIBRATED, '%Y-%m-%d')).days
        if _days_since > TWSE_CAP_WARN_DAYS:
            st.warning(
                f'⚠️ 市值校準係數已 **{_days_since} 天**未更新（上次：{TWSE_CAP_CALIBRATED}）。'
                f'請查詢最新市值後更新 `config.py` 的 `TWSE_CAP_COEF`。'
                f'參考：https://www.twse.com.tw/zh/statistics/statisticsReport/marketInformation.html'
            )

        # ── Signal 1：融資佔總市值比 ──────────
        latest_mm   = mmargin_all[-1]
        mb_b        = latest_mm['margin_balance']           # 億元
        margin_ratio = mb_b / market_cap_b * 100 if market_cap_b > 0 else 0

        if margin_ratio >= MARGIN_RATIO_DANGER:
            sig1_score = -2
            sig1_color = '#ef4444'
            sig1_label = f'⛔ 融資佔市值 {margin_ratio:.2f}%，歷史警戒區（>{MARGIN_RATIO_DANGER}%），槓桿過高'
        elif margin_ratio >= MARGIN_RATIO_WARNING:
            sig1_score = -1
            sig1_color = '#f59e0b'
            sig1_label = f'⚠️ 融資佔市值 {margin_ratio:.2f}%，接近警戒線（{MARGIN_RATIO_WARNING}%），需留意'
        elif margin_ratio >= 0.85:
            sig1_score = 0
            sig1_color = '#f59e0b'
            sig1_label = f'🟡 融資佔市值 {margin_ratio:.2f}%，偏高但尚可，注意後續變化'
        else:
            sig1_score = 1
            sig1_color = '#22c55e'
            sig1_label = f'✅ 融資佔市值 {margin_ratio:.2f}%（估算市值 {market_cap_t:.1f} 兆），目前健康，尚未過熱'

        # ── Signal 2：融資5日趨勢 + 季線 ──────
        mb_5day = [r['margin_balance'] for r in mmargin_all[-6:]]
        mb_trend_5d = mb_5day[-1] - mb_5day[0] if len(mb_5day) >= 2 else 0
        mb_5d_chg_b = mb_5day[-1] - mb_5day[0]  # 億元變化

        above_ma60 = close >= ma60 if ma60 else True  # 指數在季線上

        if mb_5d_chg_b <= -200 and not above_ma60:
            sig2_score = -2
            sig2_color = '#ef4444'
            sig2_label = f'⛔ 融資5日大減 {mb_5d_chg_b:+,.0f} 億且指數跌破季線（{ma60:,.0f}），主力斷頭訊號，高度警戒'
        elif mb_5d_chg_b <= -100 and not above_ma60:
            sig2_score = -1
            sig2_color = '#f59e0b'
            sig2_label = f'⚠️ 融資5日減少 {mb_5d_chg_b:+,.0f} 億，指數跌破季線，籌碼鬆動，注意跌勢擴大'
        elif mb_5d_chg_b >= 300 and above_ma60:
            sig2_score = -1
            sig2_color = '#f59e0b'
            sig2_label = f'⚠️ 融資5日大增 {mb_5d_chg_b:+,.0f} 億（單週暴增警戒線 300 億），若指數不過前高需開始減碼'
        elif mb_5d_chg_b >= 300 and not above_ma60:
            sig2_score = -2
            sig2_color = '#ef4444'
            sig2_label = f'⛔ 融資5日大增 {mb_5d_chg_b:+,.0f} 億且指數在季線下，散戶逆勢加碼，風險極高'
        else:
            ma60_txt = f'季線（{ma60:,.0f}）上方' if above_ma60 else f'季線（{ma60:,.0f}）下方'
            sig2_score = 1 if above_ma60 else -1
            sig2_color = '#22c55e' if above_ma60 else '#f59e0b'
            sig2_label = f'{"✅" if above_ma60 else "🟡"} 融資5日變化 {mb_5d_chg_b:+,.0f} 億，指數在{ma60_txt}，{"多方格局"if above_ma60 else "注意季線壓力"}'

        # ── Signal 3：券資比 ───────────────────
        sb_b = latest_mm['short_balance']
        short_ratio = sb_b / mb_b * 100 if mb_b > 0 else 0

        if short_ratio < 2.5:
            sig3_score = -1
            sig3_color = '#f59e0b'
            sig3_label = f'⚠️ 券資比僅 {short_ratio:.1f}%（＜ 2.5%），軋空力道弱，多頭保護墊薄'
        elif short_ratio >= 10:
            sig3_score = 1
            sig3_color = '#22c55e'
            sig3_label = f'✅ 券資比 {short_ratio:.1f}%（高空單），若大盤反彈可能觸發軋空，上漲動能充足'
        elif short_ratio >= 5:
            sig3_score = 1
            sig3_color = '#22c55e'
            sig3_label = f'✅ 券資比 {short_ratio:.1f}%，融券尚有一定保護，市場籌碼結構健康'
        else:
            sig3_score = 0
            sig3_color = '#94a3b8'
            sig3_label = f'⚪ 券資比 {short_ratio:.1f}%，中性水位'

        # ── 總分 & 結論 ────────────────────────
        total_score = sig1_score + sig2_score + sig3_score

        if total_score >= 2:
            verdict_color = '#22c55e'
            verdict = '🟢 **整體籌碼健康，目前無警訊**：融資未過熱、趨勢穩健，可積極參與行情。'
        elif total_score == 1:
            verdict_color = '#22c55e'
            verdict = '🟢 **大致偏多，留意個別風險**：整體籌碼正常，短線可操作，但需注意前文個別警示。'
        elif total_score == 0:
            verdict_color = '#f59e0b'
            verdict = '🟡 **中性觀望**：多空訊號混雜，建議降低持股比重，等待方向明朗後再加碼。'
        elif total_score == -1:
            verdict_color = '#f59e0b'
            verdict = '🟡 **偏空謹慎**：籌碼出現部分警訊，建議持股保守，勿追高，設好停損。'
        else:
            verdict_color = '#ef4444'
            # ★ 2026-10-08：移除「建議大幅減碼」這個出場指示（陷阱48 同一病根）。
            #   這三個籌碼訊號從未經過回測，不可用來指示出場。
            verdict = ('🔴 **籌碼高度警戒**：多個籌碼指標同時亮紅燈。'
                       '**尚未進場的資金：** 不宜進場。'
                       '📌 **已持有的部位：不因這個判讀出場**——這三個籌碼訊號'
                       '未經回測驗證，正式出場條件只有停損與到期評分。')

        # 顯示三個訊號
        st.markdown(f'<div style="padding:6px 10px;border-left:3px solid {sig1_color};margin-bottom:6px">{sig1_label}</div>', unsafe_allow_html=True)
        st.markdown(f'<div style="padding:6px 10px;border-left:3px solid {sig2_color};margin-bottom:6px">{sig2_label}</div>', unsafe_allow_html=True)
        st.markdown(f'<div style="padding:6px 10px;border-left:3px solid {sig3_color};margin-bottom:12px">{sig3_label}</div>', unsafe_allow_html=True)

        # 總結論
        st.markdown(
            f'<div style="background:#1a1f2e;border-radius:8px;padding:14px 16px;'
            f'border:1px solid {verdict_color};margin-top:4px">'
            f'<span style="color:{verdict_color};font-size:15px">{verdict}</span>'
            f'</div>',
            unsafe_allow_html=True
        )
        st.caption(
            f'融資餘額 {mb_b:,} 億　融券餘額 {sb_b:,} 億　季線 {ma60:,.0f}　'
            f'｜ 今日估算市值：{market_cap_t:.1f} 兆'
            f'（指數 {close:,.0f} × 係數 {TWSE_CAP_COEF}，校準日：{TWSE_CAP_CALIBRATED}）'
        )

    # ── 近5個交易日走勢簡表 ────────────────
    st.markdown('---')
    st.markdown('#### 近5個交易日')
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


# ── 法人買超排行榜 ───────────────────────
def render_ranking():
    st.markdown('## 🏆 三大法人買賣超排行榜')

    last_date = get_t86_last_date()
    if not last_date:
        st.warning('尚無排行資料，請先按左側「🔄 手動更新資料」抓取最新資料。')
        return

    st.caption(f'資料日期：{last_date}　｜　投信含 ETF 買盤，可反映 ETF 資金動向')

    tabs = st.tabs([
        '📈 投信買超 Top15', '📉 投信賣超 Top15',
        '📈 外資買超 Top15', '📉 外資賣超 Top15',
        '📈 三大合計買超 Top15', '📉 三大合計賣超 Top15',
        '🎁 即將除權息',
    ])

    def make_table(rows, net_col, net_label, is_sell=False):
        if not rows:
            st.info('無資料')
            return
        for i, r in enumerate(rows, 1):
            net = r.get(net_col, 0)
            color = '#ff5252' if is_sell else '#00c853'
            buy_key  = net_col.replace('net', 'buy')
            sell_key = net_col.replace('net', 'sell')
            buy_val  = r.get(buy_key, 0)
            sell_val = r.get(sell_key, 0)

            c0, c1, c2, c3, c4, c5 = st.columns([0.5, 1.3, 2.8, 1.8, 1.8, 2])
            c0.markdown(f'**#{i}**')
            c1.markdown(f'`{r["code"]}`')
            c2.markdown(f'**{r["name"]}**')
            if buy_val or sell_val:
                c3.caption(f'買 {buy_val:,}')
                c4.caption(f'賣 {sell_val:,}')
            c5.markdown(
                f'<span style="color:{color};font-weight:bold">'
                f'{net_label} {net:+,} 張</span>',
                unsafe_allow_html=True
            )
        st.markdown('---')
        st.caption('💡 在左側搜尋欄輸入代碼可查看該股詳細分析')

    with tabs[0]:
        rows, _ = get_t86_ranking(last_date, sort_by='trust_net', top=15)
        st.markdown('#### 投信淨買超前 15 名（含 ETF 買盤）')
        make_table(rows, 'trust_net', '投信淨')

    with tabs[1]:
        rows, _ = get_t86_ranking_bottom(last_date, sort_by='trust_net', top=15)
        st.markdown('#### 投信淨賣超前 15 名（法人撤退訊號）')
        make_table(rows, 'trust_net', '投信淨', is_sell=True)

    with tabs[2]:
        rows, _ = get_t86_ranking(last_date, sort_by='foreign_net', top=15)
        st.markdown('#### 外資淨買超前 15 名')
        make_table(rows, 'foreign_net', '外資淨')

    with tabs[3]:
        rows, _ = get_t86_ranking_bottom(last_date, sort_by='foreign_net', top=15)
        st.markdown('#### 外資淨賣超前 15 名')
        make_table(rows, 'foreign_net', '外資淨', is_sell=True)

    with tabs[4]:
        rows, _ = get_t86_ranking(last_date, sort_by='total_net', top=15)
        st.markdown('#### 三大法人合計淨買超前 15 名')
        make_table(rows, 'total_net', '合計淨')

    with tabs[5]:
        rows, _ = get_t86_ranking_bottom(last_date, sort_by='total_net', top=15)
        st.markdown('#### 三大法人合計淨賣超前 15 名')
        make_table(rows, 'total_net', '合計淨', is_sell=True)

    with tabs[6]:
        st.markdown('#### 未來 30 天除權息公告')
        st.caption('資料來源：TWSE TWT49U，顯示今日起未來一個月內已公告的除權息預告')
        ex_rows = get_exdividend_upcoming(days=30)
        if not ex_rows:
            st.warning('目前無未來一個月內的除權息公告，請先按左側「🔄 手動更新資料」。')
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
            st.caption('💡 殖利率 = 權息值 ÷ 前收盤價　｜　✅ 正式 = TWSE 已確認　📋 預告 = 早期公告')

# ── 投資策略頁 ──────────────────────────
def _position_score_trend(code):
    """
    回傳 {'curr','peak','decline'} 或 None。
    取最近 5 個評分點（每 3 個交易日一點，約 15 日），與個股頁「買入訊號衰退警告」
    完全同一套判斷邏輯（峰值取「不含今日」的前 4 點最大值）。

    存在理由（2026-08）：買入訊號衰退警告原本只畫在個股頁的「⭐綜合評分」分頁，
    必須主動點進該股才看得到；但使用者每天實際會看的是側邊欄持倉觀察與持倉管理。
    微星 2026-08-18 那天評分自峰值 88 掉到 69（-19 分）確實有觸發警告，卻因為埋在
    個股頁而沒被看見，兩天後才以停損收場。這個 helper 只是把既有偵測結果搬到會被
    看到的位置，**不改任何進出場規則、不影響評分本身、不影響回測結論**。

    效能：單檔算 5 點約 0.6 秒，故以 session_state 快取，key 帶最新價格日期，
    資料更新（日期變動）後自動失效重算。持倉通常僅數檔，首次渲染成本可接受。
    """
    try:
        if IS_LOCAL:
            _p   = get_prices(code, days=250)
            _f   = get_fundamentals(code, days=250)
            _c   = get_chips(code, days=250)
            _own = get_ownership(code)
        else:
            _p, _f, _c, _own = _read_stock_json(code)
            _p = _p[-250:] if _p else _p
        if not _p or len(_p) < 65:
            return None

        # full_score() 要的是正規化後的持股結構 dict，不是 get_ownership() 的原始列，
        # 這裡必須與自選股評分（render_sidebar 內）用完全相同的組法，否則同一檔股票
        # 會在持倉列與自選股頁算出不一樣的分數。
        _fpct = round(_own['foreign_pct'], 1) if _own else 52
        _o = {'foreign': _fpct, 'trust': 5, 'dealer': 2, 'director': 12,
              'retail': max(0, 100 - _fpct - 5 - 2 - 12)}

        _ck = f'_pos_trend_{code}_{_p[-1]["date"]}'
        if _ck in st.session_state:
            return st.session_state[_ck]

        _dates = [x['date'] for x in _p]
        _pts   = []
        for _off in (12, 9, 6, 3, 0):        # 由舊到新，每3個交易日一點
            _i = len(_p) - 1 - _off
            if _i < 60:
                continue
            _d = _dates[_i]
            _r = full_score(_p[:_i+1],
                            [x for x in _f if x['date'] <= _d],
                            [x for x in _c if x['date'] <= _d][-65:], _o)
            if _r:
                _pts.append(_r['total_score'])

        if len(_pts) < 3:
            return None
        _curr = _pts[-1]
        _peak = max(_pts[:-1])               # 峰值不含今日，與個股頁邏輯一致
        _res  = {'curr': _curr, 'peak': _peak, 'decline': _curr - _peak}
        st.session_state[_ck] = _res
        return _res
    except Exception:
        return None


def _position_score_alert(trend):
    """
    把 _position_score_trend() 的結果轉成 (文字, 顏色) 或 (None, None)。
    觸發條件與個股頁「買入訊號衰退警告」相同：近期峰值 ≥65 且今日回落 ≥5 分。
    純資訊提示，不構成出場指令（出場仍依停損／到期評分／大盤警報三項既有規則）。
    """
    if not trend:
        return None, None
    _peak, _curr, _dec = trend['peak'], trend['curr'], trend['decline']
    if _peak < 65 or _dec > -5:
        return None, None
    _txt = f'評分 {_curr}（近期峰值 {_peak}，{_dec:+d}）'
    return (_txt, '#ef4444') if _curr < 65 else (_txt, '#f59e0b')


def _position_status(pos, cur_price, market_net=None):
    """
    回傳 (旗標emoji, 顏色, 狀態文字)。
    優先序：停損 🔴 ＞ 到期 ⏰ ＞ 接近停損 ⚠️ ＞ 大盤偏空 📉（純資訊）＞ 持有中 🟢

    ★ 2026-10-08 兩項修正：
      (1) **📉 從第二順位降到倒數第二。** 原本排在「到期」之前，十八章的理由是
          「空頭回測顯示大盤層級訊號比個股訊號更早也更有效」——**那個理由已被推翻**
          （依淨值出清在 2018~2026 的 20 條配對上，報酬與回檔都是 0/20 更糟）。
          更糟的是排在到期之前會**遮蔽策略C 真正的出場條件**：一筆已滿 10 日、
          該重新評分的部位，畫面上卻只顯示「大盤轉空」。
      (2) 文字由「大盤轉空，建議減碼」改為「大盤偏空（不構成出場理由）」，顏色改中性灰。
    """
    from config import HOLD_DAYS
    _days = _trading_days_since(pos['entry_date'])
    _stop = pos.get('stop_price') or 0
    if cur_price and _stop and cur_price <= _stop:
        return '🔴', '#ef4444', '已觸及停損'
    if _days >= HOLD_DAYS:
        return '⏰', '#f59e0b', '持有到期'
    if cur_price and _stop and cur_price <= _stop * 1.02:
        return '⚠️', '#f59e0b', '接近停損'
    if market_net is not None and market_net >= 4:
        return '📉', '#64748b', '大盤偏空（不構成出場理由）'
    return '🟢', '#22c55e', '持有中'


def _score_for_code(code):
    """算某檔股票「今日」的綜合評分，回傳 int 或 None。與自選股評分同一套組法。"""
    try:
        if IS_LOCAL:
            _p   = get_prices(code, days=400)
            _f   = get_fundamentals(code)
            _c   = get_chips(code, days=65)
            _own = get_ownership(code)
        else:
            _p, _f, _c_raw, _own = _read_stock_json(code)
            _c = _c_raw[-65:] if _c_raw and len(_c_raw) > 65 else _c_raw
        if not _p:
            return None
        _fpct = round(_own['foreign_pct'], 1) if _own else 52
        _o = {'foreign': _fpct, 'trust': 5, 'dealer': 2, 'director': 12,
              'retail': max(0, 100 - _fpct - 5 - 2 - 12)}
        _r = full_score(_p, _f, _c, _o)
        return _r['total_score'] if _r else None
    except Exception:
        return None


def _render_manual_add_position():
    """
    手動登錄任一檔持倉（2026-08 新增）。

    存在理由：原本唯一的登錄入口是投資策略頁「符合進場條件」清單的 📌 按鈕，
    而那份清單每天會隨資料更新變動。使用者實際買進後若再跑一次更新，
    該股可能因為評分下滑、或大盤評分下降導致門檻提高，而從清單中消失——
    於是**已經成交的部位反而無法登錄**。交易紀錄是既成事實，
    不應該取決於系統當下推不推薦這檔股票。

    與 📌 按鈕的差異：這裡可輸入任意代號（含非自選股），
    進場評分改為「可自動帶入今日評分、也可手動修正」——因為使用者往往是
    買進後隔一兩天才補登錄，此時的評分未必等於當初進場那天的評分。
    """
    with st.expander('➕ 手動登錄持倉（任一檔，不受進場清單限制）', expanded=False):
        _mc1, _mc2 = st.columns([1, 2])
        _m_code = _mc1.text_input('股票代號', key='_manual_pos_code',
                                  placeholder='例如 2330').strip()
        if not _m_code:
            st.caption('輸入代號後會自動帶出名稱、最新收盤價與今日評分。')
            return

        _m_name = ''
        try:
            _hit = search_stock(_m_code)
            for _h in _hit:
                if _h['code'] == _m_code:
                    _m_name = _h['name']
                    break
            if not _m_name and _hit:
                _m_name = _hit[0]['name']
        except Exception:
            pass
        if not _m_name:
            _mc2.warning(f'查無代號 {_m_code}，仍可手動輸入名稱後登錄')
        _m_name = _mc2.text_input('名稱', value=_m_name, key='_manual_pos_name')

        _m_close = _latest_close(_m_code) or 0.0
        _m_score = _score_for_code(_m_code)
        _m_exist = get_positions_by_code(_m_code)

        if _m_close:
            st.caption(f'最新收盤 {_m_close:,.2f}　｜　今日評分 '
                       f'{_m_score if _m_score is not None else "—"}')
        else:
            st.caption('查無價格資料（可能是新上市或代號有誤），仍可手動輸入進場價登錄。')
        if _m_exist:
            _et = '、'.join('{}@{:,.2f}'.format(e['entry_date'], e['entry_price'])
                            for e in _m_exist)
            st.caption(f'⚠️ 此檔已有 {len(_m_exist)} 筆未平倉部位（{_et}）　'
                       f'本次為加碼，將獨立計時與獨立停損')

        with st.form(f'manual_pos_form_{_m_code}'):
            _g1, _g2, _g3 = st.columns(3)
            _m_date   = _g1.date_input('進場日', value=datetime.now())
            _m_price  = _g2.number_input('進場價', value=float(_m_close) or 0.01,
                                         min_value=0.01, step=0.05, format='%.2f')
            _m_shares = _g3.number_input('股數（1張=1000股，零股填實際股數）',
                                         value=1000, min_value=1, step=1)
            _h1, _h2, _h3 = st.columns(3)
            _m_stop  = _h1.number_input('停損價（進場價×0.90）',
                                        value=round((float(_m_close) or 0.01) * 0.90, 2),
                                        min_value=0.0, step=0.05, format='%.2f')
            _m_es    = _h2.number_input('進場時個股評分', min_value=0, max_value=100,
                                        value=int(_m_score) if _m_score is not None else 65,
                                        step=1)
            _mm_ms, _, _mm_msd, _mm_stale = _market_state()
            _m_ms    = _h3.number_input('進場時大盤評分', min_value=0, max_value=100,
                                        value=int(_mm_ms or 50), step=1)
            _m_note  = st.text_input('備註（選填）', value='')
            # 明講預設值算自哪一天——這個欄位是策略驗證的分組依據（陷阱46）
            st.caption(f'⚠️ 個股評分預設帶今日值；**大盤評分預設帶的是 '
                       f'{_mm_msd or "（尚未載入大盤分析頁）"} 的分數**'
                       + ('（**已非最新交易日**）' if _mm_stale else '') + '。\n\n'
                       '若你是買進後隔幾天才補登錄，請改成當初進場那天的評分——'
                       '策略驗證的分組統計會用到這兩個欄位，填錯會讓'
                       '「評分門檻是否有效」的驗證失真。')
            _mok = st.form_submit_button('✅ 確認登錄', use_container_width=True)

        if _mok:
            if not _m_name:
                st.error('請輸入名稱')
            else:
                add_position(_m_code, _m_name, _m_date.strftime('%Y-%m-%d'),
                             float(_m_price), int(_m_shares), float(_m_stop),
                             entry_score=int(_m_es), entry_ms=int(_m_ms))
                if _m_note:
                    try:
                        _new = get_positions_by_code(_m_code)
                        if _new:
                            update_position(sorted(_new, key=lambda x: x['id'])[-1]['id'],
                                            note=_m_note)
                    except Exception:
                        pass
                st.success(f'已登錄 {_m_code} {_m_name} 進場')
                st.rerun()


def _render_position_manager():
    """持倉管理區：到期建議、續抱/出場操作、歷史交易紀錄（僅本機）"""
    from config import HOLD_DAYS
    st.markdown('---')
    _hold = get_positions('holding')
    # 大盤評分過期就不拿舊值判旗標／到期建議（陷阱46），與側邊欄同一原則
    _mms0, _mnet, _mmsd, _mstale = _market_state()
    if _mstale:
        _mnet = None
    _scores = st.session_state.get('_wl_scores', {})

    _uniq_codes = len({p['code'] for p in _hold})
    _hd_extra = f'（{len(_hold)} 筆 / {_uniq_codes} 檔）' if len(_hold) != _uniq_codes \
                else f'（{len(_hold)} 檔持有中）'
    st.markdown(f'### 📌 持倉管理　<span style="font-size:14px;color:#64748b">'
                f'{_hd_extra}</span>', unsafe_allow_html=True)
    if _mstale:
        st.warning(_market_stale_note(_mmsd) + '　（在那之前已暫停「大盤轉空」相關判斷）')

    # ── 手動登錄任一檔（2026-08 新增）──────────────────────
    # 問題：原本唯一的登錄入口是「符合進場條件」清單的 📌 按鈕，
    # 但那份清單會隨每日更新而變動——買進後若該股評分掉到門檻以下、
    # 或大盤評分下降使門檻提高，它就會從清單消失，導致**實際已成交的部位無法登錄**。
    # 交易紀錄是既成事實，不該取決於系統當下推不推薦這檔股票。
    _render_manual_add_position()

    if not _hold:
        st.info('目前無持倉紀錄。可用上方「➕ 手動登錄持倉」，'
                '或在「符合進場條件」清單按 📌 登錄。')
    else:
        # ── 資金配置警示（2026-08新增）──────────────────────
        # 分母＝目前所有持倉成本總和（entry_price×shares 加總），不是帳戶總資金／現金水位，
        # 系統目前沒有記錄使用者的總資金，這是刻意的簡化，見CLAUDE.md「資金配置警示」段落。
        _cost_by_code = {}
        _total_cost = 0.0
        for _p in _hold:
            _c = (_p['entry_price'] or 0) * (_p['shares'] or 0)
            _total_cost += _c
            _e = _cost_by_code.setdefault(_p['code'], {'name': _p['name'], 'cost': 0.0})
            _e['cost'] += _c
        _alloc_warns = []
        if _total_cost > 0:
            for _code, _v in sorted(_cost_by_code.items(), key=lambda kv: -kv[1]['cost']):
                _pct = _v['cost'] / _total_cost * 100
                if _pct > 20:
                    _alloc_warns.append(f'{_code} {_v["name"]} 佔目前持倉成本 <b>{_pct:.1f}%</b>（單檔上限 20%）')
        if _uniq_codes > 5:
            _alloc_warns.append(f'目前同時持有 <b>{_uniq_codes} 檔</b>（上限 5 檔）')
        if _alloc_warns:
            st.markdown(
                f'<div style="background:#1a1505;border-left:5px solid #f59e0b;'
                f'border-radius:8px;padding:10px 14px;margin:0 0 14px 0">'
                f'<div style="font-size:13px;font-weight:700;color:#f59e0b;margin-bottom:4px">'
                f'⚠️ 資金配置警示</div>'
                f'<div style="font-size:12px;color:#d4b483;line-height:1.8">'
                + '<br>'.join(_alloc_warns) +
                f'</div>'
                f'<div style="font-size:11px;color:#94a3b8;margin-top:6px">'
                f'分母為目前所有持倉成本總和，非帳戶總資金／現金水位，僅供集中度參考</div>'
                f'</div>', unsafe_allow_html=True)

        # ── 持倉成本佔比圖（2026-08新增）──────────────────────
        if _total_cost > 0:
            with st.expander('📊 持倉成本佔比圖', expanded=True):
                _pie_items = sorted(_cost_by_code.items(), key=lambda kv: kv[1]['cost'])
                _pie_labels = [f'{c} {v["name"]}' for c, v in _pie_items]
                _pie_costs  = [v['cost'] for _, v in _pie_items]
                _pie_pcts   = [v['cost'] / _total_cost * 100 for _, v in _pie_items]
                _pie_colors = ['#f59e0b' if p > 20 else '#3b82f6' for p in _pie_pcts]
                _fig_alloc = go.Figure(go.Bar(
                    x=_pie_pcts, y=_pie_labels, orientation='h',
                    marker_color=_pie_colors,
                    text=[f'{p:.1f}%' for p in _pie_pcts],
                    textposition='outside',
                    customdata=_pie_costs,
                    hovertemplate='%{y}<br>佔比 %{x:.1f}%<br>成本 %{customdata:,.0f} 元<extra></extra>'
                ))
                _fig_alloc.add_vline(x=20, line_dash='dash', line_color='#f59e0b',
                                      annotation_text='單檔上限 20%', annotation_font_color='#f59e0b')
                _fig_alloc.update_layout(
                    height=max(160, 40 * len(_pie_labels)),
                    margin=dict(l=10, r=30, t=10, b=10),
                    xaxis_title='佔目前持倉成本比重 (%)', yaxis_title=None,
                    showlegend=False, plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)'
                )
                show_chart(_fig_alloc, key='pos_alloc_bar', date_xaxis=False)
                st.caption('橘色＝佔比超過單檔上限 20%；藍色＝正常範圍。分母同上方警示框，為目前所有持倉成本總和。')

        _ph1, _ph2, _ph3, _ph4, _ph5 = st.columns([2.1, 1.0, 1.4, 1.6, 1.9])
        _ph1.caption('股票'); _ph2.caption('持有天數'); _ph3.caption('損益（毛/淨）')
        _ph4.caption('停損價 / 現價'); _ph5.caption('操作')

        for _p in _hold:
            _cur   = _latest_close(_p['code'])
            _days  = _trading_days_since(_p['entry_date'])
            _flag, _fc, _ftext = _position_status(_p, _cur, _mnet)
            _sc    = _scores.get(_p['code'])

            _c1, _c2, _c3, _c4, _c5 = st.columns([2.1, 1.0, 1.4, 1.6, 1.9])
            with _c1:
                if st.button(f'{_flag} {_p["code"]} {_p["name"]}',
                             key=f'pos_go_{_p["id"]}', use_container_width=True):
                    st.session_state['current_code'] = _p['code']
                    st.session_state['page'] = 'stock'
                    st.rerun()
                _renew_tag = f'　🔄×{_p["renew_count"]}' if _p['renew_count'] else ''
                # ⚠️ entry_price 是**最初**買進的價格，續抱不會改它；而 entry_date 是
                # 本輪起算日。兩者放在同一行會讓人以為「那天用那個價買的」，
                # 所以續抱過的部位改成明寫原始進場日（陷阱47）
                _p_orig = _p.get('original_entry_date')
                if _p_orig and _p_orig != _p['entry_date']:
                    st.caption(f'{_p_orig} 最初進場 @ {_p["entry_price"]:,.2f}'
                               f'　{_p["shares"]:,} 股{_renew_tag}'
                               f'　｜　本輪自 {_p["entry_date"]} 起算')
                else:
                    st.caption(f'{_p["entry_date"]} 進場 @ {_p["entry_price"]:,.2f}'
                               f'　{_p["shares"]:,} 股{_renew_tag}')
            _c2.markdown(f'<div style="padding:6px 0;font-weight:700;color:{_fc}">'
                         f'{_days} / {HOLD_DAYS}</div>'
                         + (f'<div style="font-size:10px;color:#64748b">累計 '
                            f'{_trading_days_since(_p_orig)} 天</div>'
                            if _p_orig and _p_orig != _p['entry_date'] else ''),
                         unsafe_allow_html=True)
            if _cur:
                _g, _n, _gm, _nm, _cost = _position_pnl(_p['entry_price'], _cur, _p['shares'])
                _pc = '#ef4444' if _g >= 0 else '#22c55e'
                _c3.markdown(f'<div style="padding:6px 0;font-size:13px">'
                             f'<b style="color:{_pc}">{_g:+.2f}%</b>'
                             f'<span style="color:#64748b;font-size:11px">　淨{_n:+.2f}%</span><br>'
                             f'<span style="color:{_pc};font-size:11px">{_gm:+,} 元'
                             f'（淨 {_nm:+,}）</span></div>', unsafe_allow_html=True)
            else:
                _c3.markdown('<div style="padding:6px 0;color:#475569">—</div>',
                             unsafe_allow_html=True)
            _c4.markdown(f'<div style="padding:6px 0;font-size:12px">'
                         f'<span style="color:#ef4444;font-weight:700">'
                         f'{(_p.get("stop_price") or 0):,.2f}</span>'
                         f'<span style="color:#475569">　現 '
                         f'{_cur:,.2f}</span></div>' if _cur else
                         f'<div style="padding:6px 0;font-size:12px;color:#ef4444">'
                         f'{(_p.get("stop_price") or 0):,.2f}</div>',
                         unsafe_allow_html=True)
            with _c5:
                _b1, _b2, _b3 = st.columns(3)
                if _b1.button('🔄', key=f'pos_renew_{_p["id"]}',
                              help='續抱（重新起算10日）', use_container_width=True):
                    renew_position(_p['id'])
                    st.rerun()
                if _b2.button('📤', key=f'pos_exit_{_p["id"]}',
                              help='記錄出場', use_container_width=True):
                    st.session_state['_pos_exit_id'] = _p['id']
                    st.rerun()
                if _b3.button('✏️', key=f'pos_edit_{_p["id"]}',
                              help='修正這筆的進場資料', use_container_width=True):
                    st.session_state['_pos_edit_id'] = _p['id']
                    st.rerun()

            # 評分衰退提示（2026-08）：與個股頁「買入訊號衰退警告」同邏輯，
            # 搬到持倉列表讓它出現在每天會看的地方。純資訊，不是出場指令。
            _pm_alert, _pm_alert_c = _position_score_alert(
                _position_score_trend(_p['code']))
            if _pm_alert:
                st.markdown(f'<div style="border-left:3px solid {_pm_alert_c};padding:4px 10px;'
                            f'margin:0 0 8px 0;font-size:12px;color:{_pm_alert_c}">'
                            f'📉 {_pm_alert}　'
                            f'<span style="color:#94a3b8">評分動能轉弱，出場仍依停損／到期評分／'
                            f'大盤警報三項規則，此列僅供提早留意</span></div>',
                            unsafe_allow_html=True)

            # 到期自動判定建議（策略 C：≥65 續抱、<65 出場）
            if _days >= HOLD_DAYS:
                if _sc is None:
                    _adv = '⏰ 已到期，請先進「自選股」頁計算評分後再決定續抱或出場'
                    _ac  = '#94a3b8'
                elif _sc >= 65:
                    _adv = f'⏰ 已到期 ｜ 評分 {_sc} ≥65 → **建議續抱**（按 🔄 重新起算 10 日）'
                    _ac  = '#22c55e'
                else:
                    _adv = f'⏰ 已到期 ｜ 評分 {_sc} <65 → **建議出場**（按 📤 登錄出場）'
                    _ac  = '#f59e0b'
                st.markdown(f'<div style="border-left:3px solid {_ac};padding:4px 10px;'
                            f'margin:0 0 8px 0;font-size:12px;color:{_ac}">{_adv}</div>',
                            unsafe_allow_html=True)

        if _mnet is not None and _mnet >= 4:
            # ★ 2026-10-08 改寫：原本寫「建議全部持倉減碼或出場」並引用
            #   「-1.84% vs -4.52%」。那組數字出自 2026-07 兩週的空頭段，
            #   而 2026-08 重跑確認那兩週淨值從未達 +2（根本不是大盤轉空）；
            #   2026-10-08 用真觸發條件在 2018~2026 實測 ⇒ 兩個指標 0/20 更糟。
            st.markdown(
                f'<div style="background:#1a1505;border-left:5px solid #f59e0b;'
                f'border-radius:8px;padding:10px 14px;margin-top:6px;font-size:12px">'
                f'<b style="color:#f59e0b">⚠️ 大盤淨值 {_mnet:+d}（偏空）'
                f'——這一級不構成出場理由</b>'
                f'<span style="color:#94a3b8">　持倉照策略C 管理：觸及停損單、'
                f'或滿 10 個交易日且評分不足。<br>{D_RETEST_FACT}</span></div>',
                unsafe_allow_html=True)

    # ── 出場登錄表單 ──
    _exit_id = st.session_state.get('_pos_exit_id')
    if _exit_id:
        _ep = next((p for p in _hold if p['id'] == _exit_id), None)
        if _ep:
            _ecur = _latest_close(_ep['code']) or _ep['entry_price']
            # 依當前狀態預選出場原因，減少手動選擇
            _eflag, _, _ = _position_status(_ep, _ecur, _mnet)
            _exit_default_idx = {'🔴': 1, '📉': 2, '⏰': 0}.get(_eflag, 0)
            with st.form(f'pos_exit_form_{_exit_id}'):
                st.markdown(f'**📤 記錄出場：{_ep["code"]} {_ep["name"]}**')
                _g1, _g2 = st.columns(2)
                _out_date  = _g1.date_input('出場日', value=datetime.now())
                _out_price = _g2.number_input('出場價', value=float(_ecur),
                                              min_value=0.01, step=0.05, format='%.2f')
                _out_reason = st.selectbox(
                    '出場原因（供策略驗證分組）',
                    ['到期出場', '停損', '大盤轉空減碼', '評分轉弱', '主動獲利了結', '其他'],
                    index=_exit_default_idx)
                _g, _n, _gm, _nm, _cost = _position_pnl(_ep['entry_price'], _out_price,
                                                        _ep['shares'])
                st.caption(f'進場 {_ep["entry_price"]:,.2f} × {_ep["shares"]:,} 股　→　'
                           f'毛損益 {_g:+.2f}%（{_gm:+,} 元）　'
                           f'淨損益 {_n:+.2f}%（{_nm:+,} 元，已扣手續費+證交稅約 {_cost:,.0f} 元）')
                _s1, _s2 = st.columns(2)
                _eok     = _s1.form_submit_button('✅ 確認出場', use_container_width=True)
                _ecancel = _s2.form_submit_button('取消', use_container_width=True)
            if _eok:
                close_position(_exit_id, _out_date.strftime('%Y-%m-%d'), float(_out_price),
                               _out_reason)
                st.session_state.pop('_pos_exit_id', None)
                st.success(f'已記錄 {_ep["code"]} 出場，損益 {_g:+.2f}%')
                st.rerun()
            if _ecancel:
                st.session_state.pop('_pos_exit_id', None)
                st.rerun()
        else:
            st.session_state.pop('_pos_exit_id', None)

    # ── 編輯表單（持倉中與已平倉共用，供修正鍵入錯誤）──
    _edit_id = st.session_state.get('_pos_edit_id')
    if _edit_id:
        _xp = get_position(_edit_id)
        if not _xp:
            st.session_state.pop('_pos_edit_id', None)
        else:
            _is_closed = _xp['status'] == 'closed'
            with st.form(f'pos_edit_form_{_edit_id}'):
                st.markdown(f'**✏️ 修正紀錄：{_xp["code"]} {_xp["name"]}**'
                            f'{"（已平倉）" if _is_closed else "（持有中）"}')
                _e1, _e2, _e3 = st.columns(3)
                _ed_date = _e1.date_input(
                    '本輪起算日', value=datetime.strptime(_xp['entry_date'], '%Y-%m-%d'))
                _ed_price = _e2.number_input('進場價（最初買進價）',
                                             value=float(_xp['entry_price']),
                                             min_value=0.01, step=0.05, format='%.2f')
                _ed_shares = _e3.number_input('股數', value=int(_xp['shares'] or 1000),
                                              min_value=1, step=1)
                # 原始進場日（陷阱47）：續抱會重設「本輪起算日」但不動進場價，
                # 這一欄才是與進場價同一個時點的日期。回填腳本的推估值可在此修正。
                _ed_orig = st.date_input(
                    '最初進場日（續抱不會改變；與上方「進場價」是同一個時點）',
                    value=datetime.strptime(
                        _xp.get('original_entry_date') or _xp['entry_date'], '%Y-%m-%d'))
                if (_xp.get('renew_count') or 0) > 0:
                    st.caption(f'⚠️ 此部位續抱過 {_xp["renew_count"]} 次。'
                               f'若「最初進場日」是由 `repair_original_entry_date.py` 推估而來，'
                               f'請對照券商對帳單確認後修正——持有天數與日後的持有期分析會用到它。')
                _e4, _e5, _e6 = st.columns(3)
                _ed_stop = _e4.number_input('停損價', value=float(_xp.get('stop_price') or 0),
                                            min_value=0.0, step=0.05, format='%.2f')
                _ed_sc = _e5.number_input('進場時個股評分（0=未記錄）',
                                          value=int(_xp.get('entry_score') or 0),
                                          min_value=0, max_value=100, step=1)
                _ed_ms = _e6.number_input('進場時大盤評分（0=未記錄）',
                                          value=int(_xp.get('entry_ms') or 0),
                                          min_value=0, max_value=100, step=1)
                if _is_closed:
                    _e7, _e8, _e9 = st.columns(3)
                    _ed_xdate = _e7.date_input(
                        '出場日',
                        value=datetime.strptime(_xp['exit_date'], '%Y-%m-%d')
                        if _xp.get('exit_date') else datetime.now())
                    _ed_xprice = _e8.number_input('出場價',
                                                  value=float(_xp.get('exit_price') or 0),
                                                  min_value=0.01, step=0.05, format='%.2f')
                    _rs_opts = ['到期出場', '停損', '大盤轉空減碼', '評分轉弱',
                                '主動獲利了結', '其他']
                    _cur_rs = _xp.get('exit_reason') or '其他'
                    _ed_xreason = _e9.selectbox(
                        '出場原因', _rs_opts,
                        index=_rs_opts.index(_cur_rs) if _cur_rs in _rs_opts else 5)
                    _pg, _pn, _pgm, _pnm, _pc2 = _position_pnl(_ed_price, _ed_xprice,
                                                               _ed_shares)
                    st.caption(f'修正後損益：毛 {_pg:+.2f}%（{_pgm:+,} 元）　'
                               f'淨 {_pn:+.2f}%（{_pnm:+,} 元）')
                _ed_note = st.text_input('備註', value=_xp.get('note') or '')
                _x1, _x2, _x3 = st.columns([1, 1, 1])
                _xok  = _x1.form_submit_button('✅ 儲存修正', use_container_width=True)
                _xdel = _x2.form_submit_button('🗑 刪除此筆', use_container_width=True)
                _xcan = _x3.form_submit_button('取消', use_container_width=True)
            if _xok:
                _upd = dict(entry_date=_ed_date.strftime('%Y-%m-%d'),
                            original_entry_date=_ed_orig.strftime('%Y-%m-%d'),
                            entry_price=float(_ed_price), shares=int(_ed_shares),
                            stop_price=float(_ed_stop), note=_ed_note,
                            entry_score=int(_ed_sc) or None,
                            entry_ms=int(_ed_ms) or None)
                if _is_closed:
                    _upd.update(exit_date=_ed_xdate.strftime('%Y-%m-%d'),
                                exit_price=float(_ed_xprice), exit_reason=_ed_xreason)
                update_position(_edit_id, **_upd)
                recalc_position_pnl(_edit_id)
                st.session_state.pop('_pos_edit_id', None)
                st.success('已更新紀錄')
                st.rerun()
            if _xdel:
                delete_position(_edit_id)
                st.session_state.pop('_pos_edit_id', None)
                st.warning('已刪除該筆紀錄')
                st.rerun()
            if _xcan:
                st.session_state.pop('_pos_edit_id', None)
                st.rerun()

    # ── 未實現損益總覽（持倉中）──
    if _hold:
        _un_cost = _un_val = 0
        _un_net  = 0
        for _p in _hold:
            _c = _latest_close(_p['code'])
            if not _c:
                continue
            _un_cost += _p['entry_price'] * _p['shares']
            _un_val  += _c * _p['shares']
            _un_net  += _position_pnl(_p['entry_price'], _c, _p['shares'])[3]
        if _un_cost:
            _un_g   = _un_val - _un_cost
            _un_gp  = _un_g / _un_cost * 100
            _un_np  = _un_net / _un_cost * 100
            _uc     = '#ef4444' if _un_g >= 0 else '#22c55e'
            _m1, _m2, _m3, _m4 = st.columns(4)
            _m1.metric('投入成本', f'{_un_cost:,.0f} 元')
            _m2.metric('目前市值', f'{_un_val:,.0f} 元')
            _m3.metric('未實現損益（毛）', f'{_un_g:+,.0f} 元', delta=f'{_un_gp:+.2f}%')
            _m4.metric('未實現損益（淨）', f'{_un_net:+,.0f} 元', delta=f'{_un_np:+.2f}%')
            st.caption('淨額已扣除買賣手續費與證交稅（未平倉部位以最新收盤價估算）')

    # ── 策略驗證儀表板 ──
    _closed = get_positions('closed')
    st.markdown('---')
    st.markdown('### 📊 策略驗證')
    if not _closed:
        st.info('尚無已平倉紀錄。累積交易後，此區會自動與回測基準對照，'
                '驗證「評分門檻」與「大盤過濾」是否真的有效。')
    else:
        def _stat(rows):
            """回傳 (筆數, 勝率%, 平均毛%, 平均淨%, 累計淨額)"""
            rows = [r for r in rows if r.get('exit_price')]
            if not rows:
                return 0, 0.0, 0.0, 0.0, 0
            _w = [r for r in rows if (r.get('pnl_pct') or 0) > 0]
            _gs = [r.get('pnl_pct') or 0 for r in rows]
            _ns, _nm = [], 0
            for r in rows:
                _gp, _np, _gmv, _nmv, _ = _position_pnl(r['entry_price'], r['exit_price'],
                                                        r['shares'])
                _ns.append(_np); _nm += _nmv
            return (len(rows), len(_w) / len(rows) * 100,
                    sum(_gs) / len(_gs), sum(_ns) / len(_ns), _nm)

        _n, _wr, _ag, _an, _nm_sum = _stat(_closed)

        _s1, _s2, _s3, _s4 = st.columns(4)
        # ★ 2026-10-14：勝率那格的「vs 回測 60.6%」已移除 delta，理由有兩個（見 CLAUDE.md 十八章）：
        #   ① 60.6% 來自 176 筆時代的**自選股**回測，2026-09-24 已確認含後見之明
        #      （自選股 alpha +2.44% vs 全市場 -0.32%，差 2.76pp）
        #   ② **高分策略天生勝率低。** 全市場 n=44,521 分五組實測：
        #      評分越高 → 報酬越高（+1.04%→+1.87%）但**勝率越低（45.6%→41.8%）**，
        #      而勝率那一欄是少數超出雜訊的發現（3.8pp ≈ 4.1 個標準誤）。
        #   ⇒ 照規則買 ≥65，勝率落在 42% 附近是**正常的**，拿 60.6% 當基準必然系統性偏紅，
        #     而那會誘使使用者去動其實沒問題的進場門檻（陷阱48 同一個病根）。
        _s1.metric('已平倉筆數', f'{_n} 筆')
        _s2.metric('勝率', f'{_wr:.0f}%')
        _s3.metric('平均損益（毛）', f'{_ag:+.2f}%', delta=f'{_ag - 10.2:+.2f}pp vs 回測')
        _s4.metric('累計已實現淨損益', f'{_nm_sum:+,.0f} 元')

        # 出場原因中「大盤轉空」佔比——用來提醒使用者實際跑的可能是 D 而非 C
        # 分母須與 _stat() 一致（同樣只算有 exit_price 的紀錄），否則佔比會失真
        _d_like = sum(1 for r in _closed
                      if r.get('exit_price') and (r.get('exit_reason') or '') == '大盤轉空減碼')
        _d_pct  = _d_like / _n * 100 if _n else 0

        if _n < 20:
            st.caption(f'⚠️ 樣本僅 {_n} 筆，與回測基準（策略C：期望值 +10.20%）'
                       f'的差異多為隨機波動，建議累積 20 筆以上再做判斷。')
        else:
            st.caption('回測基準（策略C）：期望值 +10.20%（毛損益基準，'
                       '與上方「平均損益（毛）」同基礎可直接對照）')
            st.caption('🚨 **勝率刻意不跟回測對照**，因為那個對照會誤導：'
                       '(1) 舊基準 60.6% 來自 176 筆時代的自選股回測，已確認含後見之明；'
                       '(2) **高分策略天生勝率低**——全市場 44,521 筆分五組實測，'
                       '評分越高報酬越高（+1.04%→+1.87%）但勝率越低（45.6%→41.8%），'
                       '因為高分＝強勢股「贏的次數少但贏得多」。'
                       '**照規則買 ≥65 分，勝率落在 42% 附近是正常的，不是策略失效。**'
                       '請看「平均損益（毛）」與「累計已實現淨損益」，不要看勝率。')

        if _d_pct >= 30:
            st.markdown(
                f'<div style="background:#1a1505;border-left:4px solid #f59e0b;'
                f'border-radius:6px;padding:10px 14px;margin:6px 0;font-size:12px;'
                f'color:#d4a14a;line-height:1.6">'
                f'⚠️ <b>基準可能不適用</b>：已平倉中有 <b>{_d_pct:.0f}%</b>'
                f'（{_d_like}/{_n} 筆）是「大盤轉空減碼」出場——'
                f'那是<b>策略 D</b> 的邏輯，但上方 <code>vs 回測</code> 比的是<b>策略 C</b> 的基準。'
                f'D 的全歷史表現本來就低於 C（換取空頭防禦力的代價），'
                f'因此差值偏紅<b>不代表策略失效</b>，真正的差異只在「出場規則」這一項。'
                f'請改看下方「依出場原因分組」中「大盤轉空」那一組來評估 D 的成效。</div>',
                unsafe_allow_html=True)

        # 分組拆解
        _g1, _g2 = st.columns(2)
        with _g1:
            st.markdown('**依出場原因**')
            _reasons = {}
            for _p in _closed:
                _reasons.setdefault(_p.get('exit_reason') or '未分類', []).append(_p)
            for _r, _rows in sorted(_reasons.items(), key=lambda x: -len(x[1])):
                _rn2, _rwr, _rag, _ran, _ = _stat(_rows)
                if not _rn2:
                    continue
                _rc = '#ef4444' if _rag >= 0 else '#22c55e'
                st.markdown(f'<div style="font-size:12px;margin:3px 0">'
                            f'<span style="color:#cbd5e1">{_r}</span>'
                            f'<span style="color:#64748b">　{_rn2} 筆　勝率 {_rwr:.0f}%　</span>'
                            f'<span style="color:{_rc};font-weight:700">{_rag:+.2f}%</span></div>',
                            unsafe_allow_html=True)
        with _g2:
            st.markdown('**依進場時個股評分**')
            _buckets = [('≥75 分', 75, 999), ('70–74 分', 70, 75), ('65–69 分', 65, 70)]
            _has_sc = [p for p in _closed if p.get('entry_score')]
            if not _has_sc:
                st.caption('舊資料無進場評分，之後登錄的交易才會納入統計')
            for _lb, _lo, _hi2 in _buckets:
                _rows = [p for p in _has_sc if _lo <= (p.get('entry_score') or 0) < _hi2]
                _bn, _bwr, _bag, _, _ = _stat(_rows)
                if not _bn:
                    continue
                _bc = '#ef4444' if _bag >= 0 else '#22c55e'
                st.markdown(f'<div style="font-size:12px;margin:3px 0">'
                            f'<span style="color:#cbd5e1">{_lb}</span>'
                            f'<span style="color:#64748b">　{_bn} 筆　勝率 {_bwr:.0f}%　</span>'
                            f'<span style="color:{_bc};font-weight:700">{_bag:+.2f}%</span></div>',
                            unsafe_allow_html=True)

        _g3, _g4 = st.columns(2)
        with _g3:
            st.markdown('**依進場時大盤評分**')
            _mbk = [('≥70（偏多）', 70, 999), ('55–69（中性偏多）', 55, 70),
                    ('45–54（中性）', 45, 55), ('<45（偏空）', 0, 45)]
            _has_ms = [p for p in _closed if p.get('entry_ms') is not None]
            if not _has_ms:
                st.caption('舊資料無大盤評分，之後登錄的交易才會納入統計')
            for _lb, _lo, _hi2 in _mbk:
                _rows = [p for p in _has_ms if _lo <= (p.get('entry_ms') or 0) < _hi2]
                _bn, _bwr, _bag, _, _ = _stat(_rows)
                if not _bn:
                    continue
                _bc = '#ef4444' if _bag >= 0 else '#22c55e'
                st.markdown(f'<div style="font-size:12px;margin:3px 0">'
                            f'<span style="color:#cbd5e1">{_lb}</span>'
                            f'<span style="color:#64748b">　{_bn} 筆　勝率 {_bwr:.0f}%　</span>'
                            f'<span style="color:{_bc};font-weight:700">{_bag:+.2f}%</span></div>',
                            unsafe_allow_html=True)
        with _g4:
            st.markdown('**續抱 vs 未續抱**')
            for _lb, _rows in [('有續抱', [p for p in _closed if (p.get('renew_count') or 0) > 0]),
                               ('未續抱', [p for p in _closed if not (p.get('renew_count') or 0)])]:
                _bn, _bwr, _bag, _, _ = _stat(_rows)
                if not _bn:
                    continue
                _bc = '#ef4444' if _bag >= 0 else '#22c55e'
                st.markdown(f'<div style="font-size:12px;margin:3px 0">'
                            f'<span style="color:#cbd5e1">{_lb}</span>'
                            f'<span style="color:#64748b">　{_bn} 筆　勝率 {_bwr:.0f}%　</span>'
                            f'<span style="color:{_bc};font-weight:700">{_bag:+.2f}%</span></div>',
                            unsafe_allow_html=True)
            st.caption('回測：續抱子集勝率 83.3%、均報酬 +27.2%')

        # ── 歷史交易明細 ──
        with st.expander(f'📒 歷史交易明細（{len(_closed)} 筆）'):
            for _p in _closed[:100]:
                _pl = _p.get('pnl_pct') or 0
                _pc = '#ef4444' if _pl >= 0 else '#22c55e'
                _rn = f'　🔄×{_p["renew_count"]}' if _p['renew_count'] else ''
                _sc_tag = (f'　評分{_p["entry_score"]}' if _p.get('entry_score') else '')
                if _p.get('exit_price'):
                    _, _npct, _, _nm2, _ = _position_pnl(_p['entry_price'], _p['exit_price'],
                                                         _p['shares'])
                    _net_txt = f'　淨 {_npct:+.2f}%（{_nm2:+,} 元）'
                else:
                    _net_txt = ''
                _d1, _d2, _d3, _d4 = st.columns([2.2, 3.0, 1.9, 0.7])
                _d1.markdown(f'<div style="font-size:13px;font-weight:600">'
                             f'{_p["code"]} {_p["name"]}{_rn}</div>', unsafe_allow_html=True)
                _d2.markdown(f'<div style="font-size:12px;color:#94a3b8">'
                             f'{_p["entry_date"]} @{_p["entry_price"]:,.2f}　→　'
                             f'{_p["exit_date"]} @{(_p.get("exit_price") or 0):,.2f}'
                             f'　{_p["shares"]:,}股{_sc_tag}'
                             f'　<span style="color:#64748b">{_p.get("exit_reason") or ""}</span>'
                             f'</div>', unsafe_allow_html=True)
                _d3.markdown(f'<div style="font-size:13px;font-weight:700;color:{_pc}">'
                             f'{_pl:+.2f}%<span style="font-size:11px;font-weight:400">'
                             f'{_net_txt}</span></div>', unsafe_allow_html=True)
                with _d4:
                    if st.button('✏️', key=f'hist_edit_{_p["id"]}',
                                 help='修正或刪除這筆紀錄', use_container_width=True):
                        st.session_state['_pos_edit_id'] = _p['id']
                        st.rerun()
            st.caption('✏️ 可修正鍵入錯誤（進場/出場價、股數、日期、評分、出場原因）或刪除整筆。'
                       '修正價格後損益會自動重算，確保策略驗證統計不被錯誤資料汙染。')


def render_strategy():
    st.markdown('## 📋 投資策略')

    # ── 大盤評分區塊 ──
    _ms, _net, _ms_date, _ms_stale = _market_state()
    _bear = st.session_state.get('_market_bear')
    _bull = st.session_state.get('_market_bull')

    # 大盤評分過期 → 明講，因為下面整頁的個股門檻都是依它決定的（陷阱46）
    if _ms is not None and _ms_stale:
        st.warning(_market_stale_note(_ms_date)
                   + '　下方的「個股建議門檻」是依這個分數算的。')

    if _ms is None:
        st.info('請先前往「📊 大盤分析」頁面，系統即可自動帶入今日大盤評分。')
        _threshold = 65  # 預設門檻
    else:
        if   _ms >= 85: _ms_grade = '強烈偏多'; _ms_c = '#22c55e'; _ms_bg = '#0a2010'
        elif _ms >= 70: _ms_grade = '偏多';     _ms_c = '#4ade80'; _ms_bg = '#0a1a0a'
        elif _ms >= 55: _ms_grade = '中性偏多'; _ms_c = '#86efac'; _ms_bg = '#0a150a'
        elif _ms >= 45: _ms_grade = '中性';     _ms_c = '#94a3b8'; _ms_bg = '#1a1f2e'
        elif _ms >= 35: _ms_grade = '中性偏空'; _ms_c = '#f59e0b'; _ms_bg = '#1a1505'
        elif _ms >= 20: _ms_grade = '偏空';     _ms_c = '#f97316'; _ms_bg = '#2d1500'
        else:           _ms_grade = '強烈偏空'; _ms_c = '#ef4444'; _ms_bg = '#2d0a0a'

        if   _ms >= 70: _threshold = 65;  _th_note = '≥65 分可進場'
        elif _ms >= 55: _threshold = 70;  _th_note = '建議提高至 ≥70 分'
        elif _ms >= 45: _threshold = 75;  _th_note = '建議提高至 ≥75 分'
        else:           _threshold = 999; _th_note = '建議暫停進場'

        st.markdown(
            f'<div style="background:{_ms_bg};border:2px solid {_ms_c};'
            f'border-radius:10px;padding:14px 18px;margin-bottom:16px">'
            f'<div style="display:flex;align-items:center;gap:24px;flex-wrap:wrap">'
            f'<div style="text-align:center;min-width:70px">'
            f'<div style="font-size:11px;color:#8892a4;margin-bottom:2px">今日大盤評分</div>'
            f'<div style="font-size:40px;font-weight:800;color:{_ms_c};line-height:1">{_ms}</div>'
            f'<div style="font-size:10px;color:#475569;margin-top:2px">滿分100</div></div>'
            f'<div style="border-left:1px solid #2d3748;padding-left:20px;flex:1">'
            f'<div style="font-size:18px;font-weight:700;color:{_ms_c}">{_ms_grade}</div>'
            f'<div style="font-size:13px;color:#94a3b8;margin-top:6px">個股門檻：{_th_note}</div>'
            f'<div style="font-size:12px;color:{_ms_c};margin-top:6px;line-height:1.6">'
            f'💡 {_market_advice(_ms)}</div>'
            f'<div style="font-size:11px;color:#475569;margin-top:6px">'
            f'空方 +{_bear} ／ 多方 +{_bull}　｜　淨值 {_net:+d}</div>'
            f'</div></div></div>',
            unsafe_allow_html=True)

        # ── 大盤偏空資訊框（★ 2026-10-08 改寫）──
        # 原本這裡是「🚨 建議全面減碼或出場」，依據是 2026-07 那兩週空頭段的
        # D -1.84% vs C -4.52%。那個依據已被推翻：
        #   (a) 2026-08 重跑確認「那兩週根本不是大盤轉空」（淨值從未達 +2）
        #   (b) 2026-10-08 用真觸發條件在 2018~2026 實測 ⇒ 兩個指標 0/20 更糟
        # 詳見模組頂層 D_RETEST_FACT 的完整數據。
        # ⚠️ 刻意保留框體（使用者已習慣這個位置），但措辭改為「不構成出場理由」。
        if _net is not None and _net >= 4:
            st.markdown(
                f'<div style="background:#1a1505;border-left:5px solid #f59e0b;'
                f'border-radius:8px;padding:12px 16px;margin-bottom:14px">'
                f'<div style="font-size:15px;font-weight:700;color:#f59e0b;margin-bottom:6px">'
                f'⚠️ 大盤偏空（淨值 {_net:+d}）——<b>這一級不構成出場理由</b></div>'
                f'<div style="font-size:12px;color:#94a3b8;line-height:1.7">'
                f'<b>尚未進場的資金：</b>個股門檻已自動提高，降低積極度。<br>'
                f'📌 <b>已持有的部位：不因這個分數出場。</b>正式規則（策略C）的出場只有兩項'
                f'——① 觸及停損單 ② 滿 10 個交易日且評分不足。<br>'
                f'<b style="color:#fca5a5">🚨 這裡原本寫「建議全面減碼或出場」，已於 2026-10-08 移除。</b><br>'
                f'{D_RETEST_FACT}<br>{D_RETEST_WHY}</div>'
                f'<div style="font-size:12px;color:#64748b;margin-top:8px">'
                f'💡 真正能即時保護的是<b>預掛停損單</b>（價格觸發、不等盤後），'
                f'不是看這個分數決定出場。</div>'
                f'</div>',
                unsafe_allow_html=True)
        elif _net is not None and _net >= 2:
            st.markdown(
                f'<div style="background:#1a1505;border-left:5px solid #f59e0b;'
                f'border-radius:8px;padding:12px 16px;margin-bottom:14px">'
                f'<div style="font-size:14px;font-weight:700;color:#f59e0b;margin-bottom:4px">'
                f'⚠️ 大盤偏空（淨值 {_net:+d}）——提高警覺，<b>先確認停損單都掛了</b></div>'
                f'<div style="font-size:12px;color:#94a3b8;line-height:1.6">'
                f'大盤層級的轉弱通常比個股評分早 1–2 天反映。<br>'
                f'<b style="color:#f59e0b">這一級不構成任何出場理由。</b>'
                f'正式規則（策略C）的出場只有兩項：觸及停損單、滿 10 個交易日且評分不足。<br>'
                f'<b style="color:#fca5a5">🚨 原本這裡寫「大盤一轉弱就出場在多頭段是錯殺」，'
                f'2026-10-08 用真觸發條件在 2018~2026 重測後發現更嚴重——'
                f'連空頭年也更糟。</b><br>{D_RETEST_FACT}</div>'
                f'</div>',
                unsafe_allow_html=True)

    st.markdown('---')

    # ── 今日進場訊號 ──
    st.markdown('### 🎯 今日自選股訊號')

    watchlist = get_watchlist()
    if not watchlist:
        st.info('自選股清單為空，請先新增股票。')
    elif _threshold >= 999:
        st.warning('大盤偏空，建議今日暫停進場，持股設好停損觀望。')
    else:
        # 計算所有自選股評分
        _score_cache = dict(st.session_state.get('_wl_scores', {}))
        _need = [w for w in watchlist if w['code'] not in _score_cache]
        if _need:
            with st.spinner(f'計算評分中（{len(_need)} 支）...'):
                for w in _need:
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
                        _ownership = {'foreign': _fpct, 'trust': 5, 'dealer': 2,
                                      'director': 12, 'retail': max(0, 100 - _fpct - 5 - 2 - 12)}
                        _r = full_score(_p, _f, _c, _ownership)
                        _score_cache[w['code']] = _r['total_score'] if _r else 0
                    except Exception:
                        _score_cache[w['code']] = 0
            st.session_state['_wl_scores'] = _score_cache

        # 分成符合 / 不符合
        qualified = [(w, _score_cache.get(w['code'], 0))
                     for w in watchlist if _score_cache.get(w['code'], 0) >= _threshold]
        qualified.sort(key=lambda x: x[1], reverse=True)
        others    = [(w, _score_cache.get(w['code'], 0))
                     for w in watchlist if _score_cache.get(w['code'], 0) < _threshold]
        others.sort(key=lambda x: x[1], reverse=True)

        if qualified:
            st.markdown(f'**✅ 符合進場條件（評分 ≥{_threshold}）　共 {len(qualified)} 檔**')

            # 取最新收盤價，計算建議停損價（收盤 × 0.90，2026-08-27 由0.92改，依據見 config.py）
            def _latest_close_for(code):
                try:
                    if IS_LOCAL:
                        _lp = get_prices(code, days=1)
                    else:
                        _lp, _, _, _ = _read_stock_json(code)
                    return _lp[-1]['close'] if _lp else None
                except Exception:
                    return None

            # 近20日波動度（2026-08新增，純資訊揭露，不影響評分/門檻）
            # 定義：20日日報酬標準差，算法見 indicators.py calc_all() 的 vol20
            def _vol20_for(code):
                try:
                    if IS_LOCAL:
                        _vp = get_prices(code, days=30)
                    else:
                        _vp, _, _, _ = _read_stock_json(code)
                        _vp = _vp[-30:] if _vp else _vp
                    if not _vp:
                        return None
                    return calc_all(_vp).get('vol20')
                except Exception:
                    return None

            _held_cnt = {}
            if IS_LOCAL:
                for _hp0 in get_positions('holding'):
                    _held_cnt[_hp0['code']] = _held_cnt.get(_hp0['code'], 0) + 1

            # 型態掃描（2026-08）：讓「評分達標」與「現在是不是好買點」兩件事同框呈現。
            # 原本評分達標的清單看不出該股是在回檔量縮、還是正在追高，得自己去側邊欄比對。
            _pat_all = _scan_watchlist_patterns()
            _pat_map = {}
            for _pc, _ in _pat_all['breakout']:
                _pat_map[_pc] = ('🔥', '#f59e0b', '量縮後放量')
            for _pc, _ in _pat_all['consol']:
                _pat_map.setdefault(_pc, ('🎯', '#22c55e', '量縮整理'))

            _hc1, _hc2, _hc3, _hc4, _hc5, _hc6, _hc7 = st.columns(
                [2.0, 0.7, 0.9, 0.9, 1.3, 0.9, 0.6])
            _hc1.caption('股票'); _hc2.caption('評分'); _hc3.caption('型態')
            _hc4.caption('波動度'); _hc5.caption('參考停損價')
            _hc6.caption('標籤'); _hc7.caption('登錄')
            for w, sc in qualified:
                if   sc >= 85: _sc_c = '#22c55e'
                elif sc >= 70: _sc_c = '#4ade80'
                elif sc >= 65: _sc_c = '#86efac'
                else:          _sc_c = '#94a3b8'
                _close = _latest_close_for(w['code'])
                if _close:
                    _stop  = _close * 0.90
                    _stop_str = f'{_stop:,.0f}' if _stop >= 500 else f'{_stop:,.2f}'
                    _close_str = f'{_close:,.0f}' if _close >= 500 else f'{_close:,.2f}'
                    _stop_html = (f'<div style="padding:6px 0;font-size:12px">'
                                  f'<span style="color:#ef4444;font-weight:700">{_stop_str}</span>'
                                  f'<span style="color:#475569">　(現 {_close_str})</span></div>')
                else:
                    _stop_html = '<div style="padding:6px 0;font-size:12px;color:#475569">—</div>'
                _vol = _vol20_for(w['code'])
                if _vol is not None:
                    _vlabel, _ = _vol20_label(_vol)
                    _vol_html = (f'<div style="padding:6px 0;font-size:12px;color:#94a3b8">'
                                 f'{_vol:.1f}　<span style="color:#64748b">{_vlabel}</span></div>')
                else:
                    _vol_html = '<div style="padding:6px 0;font-size:12px;color:#475569">—</div>'
                _pf = _pat_map.get(w['code'])
                if _pf:
                    _pat_html = (f'<div style="padding:6px 0;font-size:12px;color:{_pf[1]}">'
                                 f'{_pf[0]} {_pf[2]}</div>')
                else:
                    _pat_html = '<div style="padding:6px 0;font-size:12px;color:#475569">—</div>'
                _c1, _c2, _c3, _c4, _c5, _c6, _c7 = st.columns(
                    [2.0, 0.7, 0.9, 0.9, 1.3, 0.9, 0.6])
                with _c1:
                    if st.button(f'{w["code"]} {w["name"]}',
                                 key=f'strat_q_{w["code"]}', use_container_width=True):
                        st.session_state['current_code'] = w['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                _c2.markdown(f'<div style="padding:6px 0;font-weight:800;color:{_sc_c}">{sc}</div>',
                             unsafe_allow_html=True)
                _c3.markdown(_pat_html, unsafe_allow_html=True)
                _c4.markdown(_vol_html, unsafe_allow_html=True)
                _c5.markdown(_stop_html, unsafe_allow_html=True)
                _c6.markdown(f'<div style="padding:6px 0;font-size:12px;color:#64748b">'
                             f'{"、".join(w.get("tags", [])) or "—"}</div>',
                             unsafe_allow_html=True)
                with _c7:
                    if not IS_LOCAL:
                        st.caption('—')
                    else:
                        _n_held = _held_cnt.get(w['code'], 0)
                        _btn_help = (f'已持有 {_n_held} 筆，再按可加碼（分批獨立計時）'
                                     if _n_held else '記錄進場')
                        if st.button('📌' if not _n_held else f'📌{_n_held}',
                                     key=f'strat_add_{w["code"]}',
                                     help=_btn_help, use_container_width=True):
                            st.session_state['_pos_add_code'] = w['code']
                            st.session_state['_pos_add_name'] = w['name']
                            st.session_state['_pos_add_score'] = sc
                            st.rerun()
            st.caption(f'型態：🎯＝站上月線＋近3日量縮＋低點不破底；🔥＝量縮後今日放量突破；'
                       f'— ＝兩者皆非。兩者互斥、🔥 優先，與側邊欄旗標同一套判斷。'
                       f'**純狀態揭露，不要用來排序或篩選**——回測（429筆基準）顯示'
                       f'🎯 EV +4.05%、🔥 +4.19%、—  +4.62%、不看型態 +4.67%，'
                       f'型態對期望報酬無正面影響；當篩選條件更會砍掉 83～93% 的進場機會。'
                       f'🎯 唯一的差別是停損率較低（18% vs 33%），影響的是風險離散度而非報酬。')
            st.caption(f'波動度＝近20日日報酬標準差，數字越大代表平常漲跌幅越劇烈。純資訊參考，不影響評分或進場門檻。'
                       f'低/中/高分級門檻（{VOL20_LOW_CUT}／{VOL20_HIGH_CUT}）依404筆歷史交易驗證，日後重新驗證會更新。')

            # ── 進場登錄表單（點 📌 後展開）──
            _add_code = st.session_state.get('_pos_add_code')
            if IS_LOCAL and _add_code:
                _add_name  = st.session_state.get('_pos_add_name', '')
                _add_close = _latest_close_for(_add_code) or 0.0
                _exist = get_positions_by_code(_add_code)
                _exist_txt = '、'.join(
                    '{}@{:,.2f}'.format(e['entry_date'], e['entry_price']) for e in _exist)
                with st.form(f'pos_add_form_{_add_code}'):
                    st.markdown(f'**📌 記錄進場：{_add_code} {_add_name}**')
                    if _exist:
                        st.caption(f'⚠️ 此檔已有 {len(_exist)} 筆未平倉部位（{_exist_txt}）'
                                   f'　本次為加碼，將獨立計時與獨立停損')
                    _f1, _f2, _f3 = st.columns(3)
                    _in_date  = _f1.date_input('進場日', value=datetime.now())
                    _in_price = _f2.number_input('進場價', value=float(_add_close),
                                                 min_value=0.01, step=0.05, format='%.2f')
                    _in_shares = _f3.number_input('股數（1張=1000股，零股填實際股數）',
                                                  value=1000, min_value=1, step=1)
                    _in_stop = st.number_input('停損價（預設進場價 ×0.90，可自行調整）',
                                               value=round(float(_add_close) * 0.90, 2),
                                               min_value=0.0, step=0.05, format='%.2f')
                    _amt = _in_price * _in_shares
                    _bcost = _trade_cost(_amt, False)
                    st.caption(f'投入金額約 {_amt:,.0f} 元（買進手續費約 {_bcost:,.0f} 元）　'
                               f'｜　停損觸發時損失約 {(_in_stop - _in_price) * _in_shares:,.0f} 元')
                    # 明講「會記下哪一天的大盤評分」——這欄是策略驗證的分組依據，
                    # 而它跟上面的「進場日」是各自獨立的，可能不同天（陷阱46）
                    _pm_ms, _, _pm_msd, _pm_stale = _market_state()
                    if _pm_ms is None:
                        st.warning('尚未載入大盤分析頁，本筆的「進場時大盤評分」會留空，'
                                   '策略驗證的大盤分組會少這一筆。')
                    elif _pm_stale:
                        st.warning(f'將記錄的大盤評分 **{_pm_ms}** 分是 **{_pm_msd}** 的，'
                                   f'**已非最新交易日**。建議先開一次大盤分析頁再登錄，'
                                   f'否則這筆的策略驗證分組會失真。')
                    else:
                        # 只陳述事實，不當成錯誤：策略是「D日達標→D+1進場」，
                        # 所以「評分日期 = 進場日的前一個交易日」本來就是對的（那是決策日）。
                        st.caption(f'將記錄「進場時大盤評分 **{_pm_ms}** 分」'
                                   f'——取自 **{_pm_msd}** 的收盤資料。')
                    _sub1, _sub2 = st.columns(2)
                    _ok     = _sub1.form_submit_button('✅ 確認記錄', use_container_width=True)
                    _cancel = _sub2.form_submit_button('取消', use_container_width=True)
                if _ok:
                    add_position(_add_code, _add_name, _in_date.strftime('%Y-%m-%d'),
                                 float(_in_price), int(_in_shares), float(_in_stop),
                                 entry_score=st.session_state.get('_pos_add_score'),
                                 entry_ms=st.session_state.get('_market_ms'))
                    st.session_state.pop('_pos_add_code', None)
                    st.session_state.pop('_pos_add_name', None)
                    st.session_state.pop('_pos_add_score', None)
                    st.success(f'已記錄 {_add_code} {_add_name} 進場')
                    st.rerun()
                if _cancel:
                    st.session_state.pop('_pos_add_code', None)
                    st.session_state.pop('_pos_add_name', None)
                    st.session_state.pop('_pos_add_score', None)
                    st.rerun()

            st.caption('進場時機：確認訊號後隔日買入（回測即以隔日收盤價模擬，'
                       '不需要另外等回檔——型態對期望報酬無正面影響，見型態欄說明）。'
                       '**買進當日立即在券商 App 預掛停損單**（表列價格以最新收盤 ×0.90 估算，'
                       '實際請以你的成交價 ×0.90 為準）。'
                       '預掛停損單是即時價格觸發，可避免「盤後警示 + 隔日才能動作」的延遲。'
                       '成交後按 📌 登錄部位，即可在側邊欄追蹤 10 日持有週期。')
        else:
            st.info(f'目前無自選股達到 {_threshold} 分門檻，建議觀望。')

        # ── 退場警示 ──
        danger  = [(w, sc) for w, sc in others if sc < 45]
        caution = [(w, sc) for w, sc in others if 45 <= sc < 55]
        watch   = [(w, sc) for w, sc in others if 55 <= sc < _threshold]

        if danger or caution:
            st.markdown('**⚠️ 退場警示　若持有以下股票，建議重新評估**')
            _hwc1, _hwc2, _hwc3, _hwc4 = st.columns([2.8, 0.9, 1.6, 0.7])
            _hwc1.caption('股票'); _hwc2.caption('評分')
            _hwc3.caption('狀態'); _hwc4.caption('出場')
            for w, sc in danger + caution:
                if sc < 45:
                    _wc = '#ef4444'; _wlabel = '🔴 偏空'
                else:
                    _wc = '#f59e0b'; _wlabel = '🟡 轉弱'
                _c1, _c2, _c3, _c4 = st.columns([2.8, 0.9, 1.6, 0.7])
                with _c1:
                    if st.button(f'{w["code"]} {w["name"]}',
                                 key=f'strat_d_{w["code"]}', use_container_width=True):
                        st.session_state['current_code'] = w['code']
                        st.session_state['page'] = 'stock'
                        st.rerun()
                _c2.markdown(f'<div style="padding:6px 0;font-weight:800;color:{_wc}">{sc}</div>',
                             unsafe_allow_html=True)
                _c3.markdown(f'<div style="padding:6px 0;font-size:12px;color:{_wc}">{_wlabel}</div>',
                             unsafe_allow_html=True)
                with _c4:
                    _hps = get_positions_by_code(w['code']) if IS_LOCAL else []
                    if _hps:
                        _oldest = sorted(_hps, key=lambda x: x['entry_date'])[0]
                        _lbl = '📤' if len(_hps) == 1 else f'📤{len(_hps)}'
                        _hlp = ('記錄出場' if len(_hps) == 1
                                else f'持有 {len(_hps)} 筆，先處理最早一筆'
                                     f'（{_oldest["entry_date"]}）；其餘可到持倉管理區操作')
                        if st.button(_lbl, key=f'strat_exit_{w["code"]}',
                                     help=_hlp, use_container_width=True):
                            st.session_state['_pos_exit_id'] = _oldest['id']
                            st.rerun()
                    else:
                        st.caption('—')
            st.caption('⚠️ 警示基於當前評分系統，不代表一定虧損。停損（-8%）仍是最優先出場條件。'
                       '持倉中的股票會出現 📤 可直接登錄出場。')

        if watch:
            with st.expander(f'觀察中（{len(watch)} 檔，分數偏低但尚未警示）'):
                for w, sc in watch:
                    _c1, _c2 = st.columns([3, 1])
                    with _c1:
                        if st.button(f'{w["code"]} {w["name"]}',
                                     key=f'strat_ob_{w["code"]}', use_container_width=True):
                            st.session_state['current_code'] = w['code']
                            st.session_state['page'] = 'stock'
                            st.rerun()
                    _c2.markdown(f'<div style="padding:6px 0;font-weight:600;color:#94a3b8">{sc} 分</div>',
                                 unsafe_allow_html=True)

    # ══ 持倉管理（本機專屬）════════════════════════
    if IS_LOCAL:
        _render_position_manager()

    st.markdown('---')

    # ── 策略規則（靜態參考）──
    st.markdown('### 📖 策略規則')

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('''
**進場**
- 大盤 ≥70 → 個股 ≥65 分
- 大盤 55–69 → 個股 ≥70 分
- 大盤 45–54 → 個股 ≥75 分
- 大盤 <45 → 暫停進場

**資金配置**
- 單檔上限：總資金 20%
- 同時持股：最多 5 檔
- 大盤偏空時縮減至 50% 以下
''')
    with col2:
        st.markdown('''
**持有管理（正式規則＝策略 C）**
- 停損：跌 10% 立即出場（最優先）
- **買進當日即預掛停損單**（成交價×0.90），即時觸發不等盤後
- 標準持有：10 個交易日
- 到期重新評分：≥65 續抱，<65 出場
- 不設固定停利
- 持有期間**不因大盤轉弱自動出場**（這是 C 與 D 的關鍵差異）

**🚨 大盤警報：已於 2026-10-08 實測後降級為「不構成出場理由」**
- 原本寫「淨值 ≥+2 開始減碼、≥+4 全面減碼」，**那條建議已移除**
- 2018~2026 實測（13 組 × 20 條配對）：依淨值出清 9 年報酬 **-72.65%**、
  回檔 -76.50%；對照「只停買不出場」**+142.90%**——兩個指標都 **0/20 更糟**
- 機制：淨值 ≥2 高頻閃動（2,129 天裡觸發 641 天但不連續），
  換手 **1,967 次**，純交易成本就吃掉 **-84.3%**
- 而且淨值 ≥2 的觸發率在 **2022（唯一真空頭年）是九年最低 20.7%**、
  在 **2026（大多頭）是九年最高 40.8%** ⇒ **它是過熱偵測器，不是空頭偵測器**
- ⇒ **持有期間不因大盤分數出場。** 真正能即時保護的是預掛停損單

**回測依據（策略 C，僅適用上方 C 規則）**
- 157+ 筆歷史交易　期望值 +10.20%（毛損益）
- 續抱觸發時均報酬 +27%

**🚨 這組數字有兩個已知偏誤（2026-09/10 驗證，引用時必須一起看）**
- **含後見之明**：它是在「自選股」上量的，而 87/87 檔都是 2026-05 後才加入、
  回測期卻從 2024-07 開始。同一套規則改用全市場 510 檔重測，
  alpha 從 **+2.44% 變成 -0.32%** ⇒ 扣掉 0.47% 成本後**落後單純持有指數**
- **勝率不可當指標**：舊基準寫 60.6%，但全市場 44,521 筆分五組實測，
  **評分越高報酬越高（+1.04%→+1.87%）、勝率越低（45.6%→41.8%）**。
  高分＝強勢股「贏的次數少但贏得多」⇒ 照規則買 ≥65，
  **勝率落在 42% 附近是正常的**。所以上方儀表板的勝率刻意不跟回測對照
''')

    st.caption('⚠️ **基準對照請注意**：上方回測數字是策略 C（持有期間不因大盤提前出場）跑出來的。'
               '若你實際操作常依「大盤轉空減碼」提前出場，跑的是策略 D 的邏輯，'
               'D 的全歷史表現本來就低於 C（那是換取空頭防禦力的代價），'
               '此時儀表板的 `vs 回測` 差值會系統性偏紅，**不代表策略失效**。'
               '要看 D 的成效，請改看下方策略驗證儀表板的「依出場原因分組」中「大盤轉空」那一組。')
    st.caption('回測主要基於 2024–2026 多頭環境；2026/07 空頭段初步驗證見程式說明第七章。'
               '混合策略（多頭用C、轉空用D，含連續2日確認機制）已驗證兩次，'
               '待出現真正的市場級空頭段再重跑比對，目前未接入正式邏輯。')


# ── 主程式 ──────────────────────────────
def main():
    render_sidebar()

    page = st.session_state.get('page', 'stock')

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
        st.info('請從左側側邊欄搜尋股票，或點選自選股清單中的股票開始分析。')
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
        with st.status(f'正在補齊 {code} 歷史資料...', expanded=True) as _st:
            if need_price:
                st.write('📥 抓取價格歷史（約 10 秒）...')
                try:
                    from fetcher import fetch_history_auto
                    fetch_history_auto(code, months=15)
                    st.write('✅ 價格資料完成')
                except Exception as _e:
                    st.write(f'⚠️ 價格資料失敗：{_e}')

            # 上櫃股基本面由 TWSE BWIBBU_ALL 無法覆蓋，改用 yfinance 補抓
            fund_check = get_fundamentals(code, days=400)
            if not fund_check:
                from database import get_conn as _gc2
                _mkt2 = (_gc2().execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
                _gc2().close()
                if _mkt2 == 'TPEx':
                    st.write('📥 抓取上櫃基本面（yfinance）...')
                    try:
                        from fetcher import fetch_fundamentals_tpex
                        fetch_fundamentals_tpex(code)
                        st.write('✅ 基本面資料完成')
                    except Exception as _e:
                        st.write(f'⚠️ 基本面資料失敗：{_e}')

            if need_chips:
                # 上櫃股（TPEx）T86 API 無資料，跳過籌碼歷史補抓
                from database import get_conn as _gc
                _mkt = (_gc().execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
                _gc().close()
                if _mkt == 'TPEx':
                    st.write('ℹ️ 上櫃股籌碼歷史暫不支援（TWSE T86 僅涵蓋上市股）')
                else:
                    st.write('📥 抓取籌碼歷史（約 30 秒）...')
                    try:
                        from fetcher import fetch_chips_history
                        n = fetch_chips_history(code, months=3)
                        st.write(f'✅ 籌碼資料完成（新增 {n} 筆）')
                    except Exception as _e:
                        st.write(f'⚠️ 籌碼資料失敗：{_e}')

            _st.update(label='歷史資料補齊完成', state='complete')

        prices     = get_prices(code, days=400)
        fund_data  = get_fundamentals(code, days=400)
        chips_list = get_chips(code, days=65)
    elif not IS_LOCAL and (need_price or need_chips):
        st.info('☁️ 雲端版為唯讀模式，此股票資料需在本機同步後才可查看。')

    if not prices:
        st.warning(f'無法載入 {code} 的資料，請確認股票代碼是否正確。')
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
        st.error('評分計算失敗，資料可能不足')
        return

    # 股票標題
    close = result['close']
    grade = result['grade']
    grade_colors = {
        '強力買進': '🟢', '偏多操作': '🟢',
        '中性觀望': '🟡', '偏空謹慎': '🔴', '風險偏高': '🔴'
    }
    icon = grade_colors.get(grade, '⚪')

    # 查詢市場別
    from database import get_conn as _gc_hdr
    _conn_hdr = _gc_hdr()
    _mkt_hdr = (_conn_hdr.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
    _conn_hdr.close()
    _mkt_label = '🏢 上市（TWSE）' if _mkt_hdr == 'TWSE' else '🏬 上櫃（TPEx）' if _mkt_hdr == 'TPEx' else ''

    st.markdown(f'## {icon} {name}（{code}）　{close}元　{grade}（{result["total_score"]}分）')
    if _mkt_label:
        st.caption(_mkt_label)

    # 七個頁籤
    tabs = st.tabs(['📊 技術面', '💰 基本面', '📈 估值分析',
                    '🏦 籌碼面', '⭐ 綜合評分', '📝 備註欄', '📤 匯出分析'])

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
        render_export(result, code, name, chips_list, fund_data=fund_data)

if __name__ == '__main__':
    main()
