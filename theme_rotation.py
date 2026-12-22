# ════════════════════════════════════════
# theme_rotation.py — 主題輪動頁（比較四檔 ETF 的漲跌）
# ════════════════════════════════════════
#
# 獨立模組：新增/修改此頁不需更動其他任何功能
#
# 資料來源：yfinance（外部 API，雲端本機均可用）
# 快取策略：@st.cache_data(ttl=900)，15 分鐘
# DB 依賴：無
# github_sync 依賴：無
# IS_LOCAL 分支：無（不需要）
#
# app.py 只需要：
#   1. from theme_rotation import render_theme_rotation
#   2. 側邊欄按鈕（page='theme_rotation'）
#   3. main() 路由 elif page == 'theme_rotation'
# ════════════════════════════════════════

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ── 主題定義（要新增主題只改這裡）───────────────────────
THEMES = {
    '台灣寬基': {
        'ticker':       '0050.TW',
        'label':        '0050 元大台灣50',
        'color':        '#94a3b8',
        'is_benchmark': True,
    },
    '台灣半導體': {
        'ticker':       '00891.TW',
        'label':        '00891 中信關鍵半導體',
        'color':        '#f97316',
        'is_benchmark': False,
    },
    '高股息': {
        'ticker':       '0056.TW',
        'label':        '0056 元大高股息',
        'color':        '#3b82f6',
        'is_benchmark': False,
    },
    '費城半導體（美）': {
        'ticker':       '00830.TW',
        'label':        '00830 國泰費城半導體',
        'color':        '#a855f7',
        'is_benchmark': False,
    },
}

BENCHMARK_KEY = '台灣寬基'

_CHART_CFG = {'scrollZoom': False, 'displayModeBar': False, 'doubleClick': False}

_PERIOD_MAP = {
    '1個月':  21,
    '3個月':  63,
    '6個月': 126,
    '1年':   252,
}


# ── 圖表輔助 ─────────────────────────────────────────────
def _show(fig, key=None):
    fig.update_layout(dragmode=False)
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CFG, key=key)


# ── 資料抓取 ─────────────────────────────────────────────
@st.cache_data(ttl=900)
def _fetch() -> pd.DataFrame:
    """
    下載所有主題 ETF 近 1 年日收盤。
    回傳寬表 DataFrame，columns = ticker，index = date。
    任一 ticker 失敗不影響其他。
    """
    try:
        import yfinance as yf
        tickers = [v['ticker'] for v in THEMES.values()]
        raw = yf.download(tickers, period='1y', auto_adjust=True,
                          progress=False, threads=True)
        # yfinance 多 ticker 回傳 MultiIndex；單 ticker 回傳普通 columns
        if isinstance(raw.columns, pd.MultiIndex):
            df = raw['Close']
        else:
            df = raw[['Close']] if 'Close' in raw.columns else raw
            # 若只有一個 ticker 的 fallback
            if len(tickers) == 1:
                df.columns = tickers
        return df.dropna(how='all')
    except Exception as e:
        st.error(f'下載失敗：{e}')
        return pd.DataFrame()


# ── 計算 ─────────────────────────────────────────────────
def _changes(df: pd.DataFrame, n_days: int) -> dict:
    """每檔 ETF 這段期間的走勢，起點都當作 100。回傳 {主題: Series}（含 0050）。"""
    cols = {k: v['ticker'] for k, v in THEMES.items() if v['ticker'] in df.columns}
    data = df[list(cols.values())].dropna().iloc[-(n_days + 1):]
    if len(data) < 5:
        return {}
    return {k: data[t] / data[t].iloc[0] * 100 for k, t in cols.items()}


# ── 頁面 ─────────────────────────────────────────────────
# 2026-12-23 改版：原本有「相對強度指數」和四象限圖（領先／轉弱／落後／改善），
# 名詞難懂，而且「改善＝輪動進場訊號」沒有驗證過。改成直接比漲跌幅。
def render_theme_rotation():
    st.markdown('## 🔄 主題輪動')
    st.caption('比較四檔 ETF 在同一段期間漲跌多少（含配息）。只是比較，不是買賣建議。')

    with st.spinner('載入中…'):
        df = _fetch()
    if df.empty or THEMES[BENCHMARK_KEY]['ticker'] not in df.columns:
        st.warning('現在連不上 Yahoo Finance，看不到這一頁的資料。')
        return

    rows = {k: {} for k in THEMES}
    for label, n in _PERIOD_MAP.items():
        for k, s in _changes(df, n).items():
            rows[k][label] = s.iloc[-1] - 100
    bench = rows[BENCHMARK_KEY]
    head = '| ETF | ' + ' | '.join(f'近 {p}' for p in _PERIOD_MAP) + ' |\n|---|' + '---|' * len(_PERIOD_MAP) + '\n'
    for k, v in THEMES.items():
        cells = []
        for p in _PERIOD_MAP:
            x = rows[k].get(p)
            if x is None:
                cells.append('—')
            elif v['is_benchmark'] or p not in bench:
                cells.append(f'{x:+.1f}%')
            else:
                d = x - bench[p]
                cells.append(f'{x:+.1f}%（比 0050 {"多" if d >= 0 else "少"} {abs(d):.1f}）')
        head += f'| {v["label"]} | ' + ' | '.join(cells) + ' |\n'
    st.markdown(head)
    st.caption(f'資料到 {df.index[-1]:%Y-%m-%d}，每 15 分鐘更新一次。')

    period = st.radio('看多長', list(_PERIOD_MAP), index=2, horizontal=True, key='tr_period')
    lines = _changes(df, _PERIOD_MAP[period])
    if not lines:
        st.info('這段期間的資料不夠，畫不出圖。')
        return
    fig = go.Figure()
    for k, s in lines.items():
        fig.add_trace(go.Scatter(x=s.index, y=s.values - 100, name=THEMES[k]['label'],
                                 line=dict(color=THEMES[k]['color'], width=2),
                                 hovertemplate='%{x|%Y-%m-%d}　%{y:+.1f}%<extra></extra>'))
    fig.add_hline(y=0, line_dash='dot', line_color='#475569')
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      font=dict(color='#e2e8f0'), height=360, margin=dict(t=10, b=70, l=55, r=20),
                      legend=dict(orientation='h', y=-0.2, font=dict(size=11)),
                      yaxis=dict(gridcolor='#1e293b', title='從起點到當天漲跌（%）'),
                      xaxis=dict(gridcolor='#1e293b', tickformat='%Y-%m-%d'))
    _show(fig, key='tr_rs_line')
