"""
backtest_drawdown_growth.py — 成長股在「急跌」與「緩跌」中的相對表現（2026-12-17）

背景／要驗證的問題（事前登記見 CLAUDE.md 十五章「Q6 延伸」那節）：
  2026-10/11 樣本外檢驗的 Q6 看到「這次急跌（19 天 -16.55%）高成長股跌得比較重」，
  而九年回測裡三個空頭年成長股都較抗跌。
  假設 H：下跌的「速度」決定成長股的相對表現——急跌時高成長較差、緩跌時較好。
  2026-10 那一段是假設的來源 ⇒ 不納入判定，單獨列出。

做法（刻意不用策略模擬，直接量橫斷面）：
  1. TAIEX 2018 起，找出每一段從前高回落 ≥10% 的下跌；谷底 = 下次創新高前最低收盤
  2. 前高→谷底 ≤30 個交易日 = 急跌，否則緩跌
  3. 宇宙（點時間）：4 碼普通股、非 00 開頭、有 chips（＝上市，陷阱55）、
     前高日前 130 日日均成交 ≥0.5 億、前高日與谷底日都有收盤
  4. 成長分數：前高日已可用（avail_date ≤ 前高日）的最新月營收 YoY 產業內百分位
  5. 報酬：前高收盤 → 谷底收盤，加回期間除息（前高日 < ex_date ≤ 谷底日）
  6. spread = 高成長前 1/3 平均 − 低成長後 1/3 平均（負值＝成長股跌得比較重）

守衛：
  - 期間有公司行為（相鄰收盤比值落在 [0.65, 1.5] 之外，含跨缺口）的個股排除（陷阱49 修正版）
  - 不印任何 token；只讀 DB

用法：
  python3 -u backtest_drawdown_growth.py              # 讀 data/stock.db
  python3 -u backtest_drawdown_growth.py db=/tmp/s.db
"""
import os
import sys
import sqlite3
import bisect
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

START        = '2018-01-02'
DD_MIN       = 0.10      # 回落 ≥10% 才算一段下跌
FAST_MAX     = 30        # 前高→谷底 ≤30 交易日 = 急跌
LIQ_LOOKBACK = 130
LIQ_MIN      = 5e7       # 0.5 億（prices.value 單位是元）
LIQ_MIN_DAYS = 60
REBOUND_DAYS = 20
SOURCE_EPISODE_PEAK = '2026-10'   # 假設來源那一段（前高落在這個月）⇒ 不入判定


def find_episodes(dates, closes):
    """回傳 [(peak_i, trough_i, recovered)]。下跌段 = 前高後最大回落 ≥ DD_MIN。"""
    eps = []
    peak_i = 0
    i = 1
    n = len(closes)
    while i < n:
        if closes[i] >= closes[peak_i]:
            peak_i = i
            i += 1
            continue
        # 進入回落：找下一次創新高的位置
        j = i
        while j < n and closes[j] < closes[peak_i]:
            j += 1
        seg = range(peak_i + 1, j)
        tr = min(seg, key=lambda k: closes[k])
        dd = 1 - closes[tr] / closes[peak_i]
        if dd >= DD_MIN:
            eps.append((peak_i, tr, j < n))
        peak_i = j if j < n else peak_i
        i = j + 1
    return eps


def main():
    db = os.path.join(HERE, 'data', 'stock.db')
    for a in sys.argv[1:]:
        if a.startswith('db='):
            db = a[3:]
    print(f'DB: {db}')
    conn = sqlite3.connect(db)

    tpx = conn.execute("SELECT date, close FROM prices WHERE code='TAIEX' AND date>=? "
                       "ORDER BY date", (START,)).fetchall()
    tdates = [d for d, _ in tpx]
    tclose = [c for _, c in tpx]
    print(f'TAIEX {tdates[0]} ~ {tdates[-1]}  {len(tdates)} 日')

    eps = find_episodes(tdates, tclose)
    print(f'下跌段（≥{DD_MIN:.0%}）：{len(eps)} 段\n')

    # ── 上市普通股（有 chips）
    listed = {r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM chips WHERE length(code)=4 "
        "AND code GLOB '[0-9][0-9][0-9][0-9]' AND code NOT LIKE '00%'")}
    print(f'上市普通股（有 chips）：{len(listed)} 檔')

    # ── 價格（只載入需要的期間）
    px = defaultdict(dict)       # code -> {date: (close, value)}
    first_needed = tdates[max(0, eps[0][0] - LIQ_LOOKBACK - 5)] if eps else START
    for code, d, c, v in conn.execute(
            "SELECT code, date, close, value FROM prices WHERE date>=? AND length(code)=4 "
            "AND code GLOB '[0-9][0-9][0-9][0-9]' AND code NOT LIKE '00%'", (first_needed,)):
        if code in listed and c:
            px[code][d] = (c, v or 0)
    print(f'載入價格：{len(px)} 檔')

    # ── 產業、月營收
    ind = dict(conn.execute("SELECT code, industry FROM stocks "
                            "WHERE industry IS NOT NULL AND industry != ''"))
    rev = defaultdict(list)      # code -> [(avail_date, yoy)] 升序
    for code, av, yoy in conn.execute(
            "SELECT code, avail_date, yoy_pct FROM monthly_revenue WHERE yoy_pct IS NOT NULL "
            "ORDER BY avail_date"):
        rev[code].append((av, yoy))

    # ── 除息
    divs = defaultdict(list)
    for code, ex, dv in conn.execute(
            "SELECT code, ex_date, div_value FROM exdividend WHERE div_value > 0"):
        divs[code].append((ex, float(dv)))
    print(f'除息資料：{sum(len(v) for v in divs.values())} 列\n')

    def yoy_asof(code, d):
        lst = rev.get(code)
        if not lst:
            return None
        k = bisect.bisect_right([a for a, _ in lst], d) - 1
        return lst[k][1] if k >= 0 else None

    def has_corp_action(code, d0, d1):
        ds = sorted(x for x in px[code] if d0 <= x <= d1)
        for a, b in zip(ds, ds[1:]):
            r = px[code][b][0] / px[code][a][0]
            if r < 0.65 or r > 1.5:
                return True
        return False

    rows_out = []
    for pi, ti, recovered in eps:
        pd, td = tdates[pi], tdates[ti]
        days = ti - pi
        kind = '急跌' if days <= FAST_MAX else '緩跌'
        dd = tclose[ti] / tclose[pi] - 1
        lo = tdates[max(0, pi - LIQ_LOOKBACK)]
        rb_i = min(ti + REBOUND_DAYS, len(tdates) - 1)
        rbd = tdates[rb_i]

        sample = []      # (code, ind, yoy, ret, rebound)
        n_liq = n_ca = n_norev = 0
        for code, series in px.items():
            if pd not in series or td not in series:
                continue
            vals = [series[x][1] for x in series if lo <= x < pd]
            if len(vals) < LIQ_MIN_DAYS or sum(vals) / len(vals) < LIQ_MIN:
                continue
            n_liq += 1
            if has_corp_action(code, pd, rbd):
                n_ca += 1
                continue
            g = ind.get(code)
            y = yoy_asof(code, pd)
            if g is None or y is None:
                n_norev += 1
                continue
            div = sum(v for e, v in divs.get(code, []) if pd < e <= td)
            ret = (series[td][0] + div) / series[pd][0] - 1
            reb = None
            if rbd in series and rb_i > ti:
                div2 = sum(v for e, v in divs.get(code, []) if td < e <= rbd)
                reb = (series[rbd][0] + div2) / series[td][0] - 1
            sample.append((code, g, y, ret, reb))

        # 產業內百分位
        by_ind = defaultdict(list)
        for s in sample:
            by_ind[s[1]].append(s)
        ranked = []
        for g, lst in by_ind.items():
            if len(lst) < 5:
                continue
            lst.sort(key=lambda s: s[2])
            m = len(lst)
            for k, s in enumerate(lst):
                ranked.append((k / (m - 1), s))
        hi = [s for p, s in ranked if p >= 2 / 3]
        lo_ = [s for p, s in ranked if p <= 1 / 3]
        allr = [s for _, s in ranked]

        def avg(lst, idx):
            v = [s[idx] for s in lst if s[idx] is not None]
            return sum(v) / len(v) * 100 if v else float('nan')

        spread = avg(hi, 3) - avg(lo_, 3)
        rb_spread = avg(hi, 4) - avg(lo_, 4)
        is_source = pd.startswith(SOURCE_EPISODE_PEAK)
        rows_out.append(dict(pd=pd, td=td, days=days, kind=kind, dd=dd * 100,
                             recovered=recovered, n=len(ranked), n_liq=n_liq, n_ca=n_ca,
                             n_norev=n_norev, ew=avg(allr, 3), hi=avg(hi, 3), lo=avg(lo_, 3),
                             spread=spread, rb=rb_spread, src=is_source))

    print('前高日       谷底日       天數 類型  大盤    宇宙  等權     高成長   低成長   ★spread  反彈spread')
    for r in rows_out:
        tag = '  ← 假設來源，不入判定' if r['src'] else ''
        tag += '' if r['recovered'] else '（尚未創新高）'
        print(f"{r['pd']}  {r['td']}  {r['days']:4d} {r['kind']}  {r['dd']:+6.1f}%  {r['n']:4d}  "
              f"{r['ew']:+6.1f}%  {r['hi']:+6.1f}%  {r['lo']:+6.1f}%  {r['spread']:+6.2f}pp  "
              f"{r['rb']:+6.2f}pp{tag}")
    print('\n（宇宙 = 有產業內排名的檔數；另排除公司行為 / 無營收或無產業的檔數見下）')
    for r in rows_out:
        print(f"  {r['pd']}：流動性達標 {r['n_liq']}、公司行為排除 {r['n_ca']}、無營收/產業 {r['n_norev']}")

    # ── 判定（事前登記的判準）
    # ⚠️ 宇宙為空的段（例如 2018-01：個股價格只回填到 2017-12-18，湊不滿流動性回看窗）
    #    spread 是 NaN。NaN < 0 為 False ⇒ 若留在分母會被當成「不是負值」，
    #    把緩跌段的負值比例壓低、讓判定偏向支持 H（第一版就發生了）⇒ 一律排除並明講。
    nodata = [r for r in rows_out if r['n'] == 0]
    for r in nodata:
        print(f"  ⚠️ {r['pd']} 那一段宇宙為空（資料不足），不入判定")
    judged = [r for r in rows_out if not r['src'] and r['n'] > 0]
    fast = [r for r in judged if r['kind'] == '急跌']
    slow = [r for r in judged if r['kind'] == '緩跌']
    fneg = sum(r['spread'] < 0 for r in fast)
    sneg = sum(r['spread'] < 0 for r in slow)
    print(f'\n判定（排除假設來源那一段）：')
    print(f'  急跌 {len(fast)} 段，spread 為負 {fneg} 段')
    print(f'  緩跌 {len(slow)} 段，spread 為負 {sneg} 段')
    if not fast:
        verdict = '⚪ 沒有急跌段可判定'
    elif fneg / len(fast) <= 0.5:
        verdict = '❌ H 被否定（急跌段負值比例 ≤ 1/2）'
    elif fneg / len(fast) >= 0.75 and (not slow or sneg / len(slow) <= 0.5):
        verdict = '✅ H 被支持'
    else:
        verdict = '⚪ 分不出'
    print(f'  ⇒ {verdict}')
    print('  ⚠️ 事件數個位數，只看方向一致性，不做顯著性；不改任何規則。')


if __name__ == '__main__':
    main()
