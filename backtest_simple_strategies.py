#!/usr/bin/env python3
"""
「100 萬照著做」：簡單做法 vs 現行工具（2026-12-23）

背景／要回答的問題
  使用者要求「重新評估有效、非學理性的投資策略」。所以不看 alpha、不看勝率，
  只看一般人照著做：100 萬到今天剩多少、中間最慘跌多少、套牢多久、一年動手幾次。

  做法清單、成本、「有效」的定義與事前預期，**先寫在 CLAUDE.md 才跑**
  （十五章「100 萬照著做」那節）。看過結果之後不可以回來改定義。

用法
  python3 -u backtest_simple_strategies.py selftest          自我檢查（不需要資料庫）
  python3 -u backtest_simple_strategies.py extend            把評分快取補算到最新（約 5 分鐘）
  python3 -u backtest_simple_strategies.py run               計算並印出結果
  選項：db=資料庫路徑   src=舊快取路徑   out=補算後快取路徑   seeds=100

時點約定：nav[k] = 第 k 個交易日收盤後的資產；第 0 天收盤買進。
"""
import os
import pickle
import random
import sys
import time
from bisect import bisect_left, bisect_right

START, END = '2018-01-02', '2026-12-21'
RESCORE_FROM = '2026-10-15'          # 這天起的評分重算（舊快取只到 10/21）
DAYS = 2700
FEE = 0.001425 * 0.6
BUY = FEE
SELL_ETF = FEE + 0.001               # ETF 證交稅 0.1%
SELL_STK = FEE + 0.003               # 個股證交稅 0.3%
SPLIT_LO, SPLIT_HI = 0.65, 1.5
SLOTS = 5
HOLD_YEARS = 3


def opt(name, default):
    for a in sys.argv[1:]:
        if a.startswith(name + '='):
            return os.path.expanduser(a.split('=', 1)[1])
    return default


def use_db(path):
    """讓專案的 database 模組改讀指定的資料庫。"""
    import config
    config.DB_PATH = path
    import database
    database.DB_PATH = path


# ════════ 價格與股利 ════════
def split_factors(closes):
    """回傳 {index: 倍數}，沿用 backtest_vs_etf 的偵測。"""
    from backtest_vs_etf import _corporate_actions
    acts = _corporate_actions([(i, c) for i, c in enumerate(closes)])
    return {i: f for i, (f, _r) in acts.items()}


def total_return_series(rows, divs, cal):
    """
    rows: [(date, close)] 升序；divs: {ex_date: 股利}
    回傳 (tr, px)，都對齊 cal：
      tr = 含股利再投入的指數；px = 只還原分割的價格（看高低點用）
    """
    dts = [r[0] for r in rows]
    cl = [r[1] for r in rows]
    f = split_factors(cl)
    tr, px, used = [1.0], [1.0], 0
    ex_sorted = sorted(divs)
    for i in range(1, len(cl)):
        r = cl[i] / cl[i - 1]
        if i in f:
            r /= f[i]
        # 除息日可能剛好沒有價格資料 → 歸到下一個有價格的日子
        lo = bisect_right(ex_sorted, dts[i - 1])
        hi = bisect_right(ex_sorted, dts[i])
        dv = sum(divs[e] for e in ex_sorted[lo:hi])
        used += hi - lo
        px.append(px[-1] * r)
        tr.append(tr[-1] * (r + dv / cl[i - 1]))
    out_t, out_p = [], []
    for d in cal:
        k = bisect_right(dts, d) - 1
        if k < 0:
            raise ValueError(f'{d} 之前沒有價格')
        out_t.append(tr[k])
        out_p.append(px[k])
    return out_t, out_p, used


# ════════ 各種做法（s, e 為 cal 的索引，都從 s 收盤開始） ════════
def hold(tr, s, e):
    return [(1 - BUY) * tr[k] / tr[s] for k in range(s, e + 1)], 1


def phased(tr, cal, s, e, months=12):
    """分 months 個月買完：每月第一個交易日買一份。"""
    cash, units, nav, n, cur = 1.0, 0.0, [], 0, None
    for k in range(s, e + 1):
        if cal[k][:7] != cur and n < months:
            cur = cal[k][:7]
            amt = 1.0 / months
            cash -= amt
            units += amt * (1 - BUY) / tr[k]
            n += 1
        nav.append(max(cash, 0.0) + units * tr[k])
    return nav, n


def mix(tr, cal, s, e, w, sell=SELL_ETF, other=None):
    """w 放 tr，其餘放現金（或 other 這條淨值），每年第一個交易日調回。"""
    ot = other or [1.0] * len(tr)
    has_other = other is not None
    a = w * (1 - BUY) / tr[s]
    b = (1 - w) / ot[s]
    nav, n = [], 1
    for k in range(s, e + 1):
        if k > s and cal[k][:4] != cal[k - 1][:4]:
            va, vb = a * tr[k], b * ot[k]
            tgt = (va + vb) * w
            mv = tgt - va                       # >0：買 tr、賣 other
            cost = abs(mv) * (BUY if mv > 0 else sell)
            if has_other:
                cost += abs(mv) * (SELL_STK if mv > 0 else BUY)
            tot = va + vb - cost
            a, b = tot * w / tr[k], tot * (1 - w) / ot[k]
            n += 1
        nav.append(a * tr[k] + b * ot[k])
    return nav, n


def dip_buy(tr, px, s, e, first=0.5, tiers=(0.10, 0.20, 0.30)):
    """先買 first，其餘等從高點跌到各級各投入一份；看收盤、隔天收盤買；不賣。"""
    units = first * (1 - BUY) / tr[s]
    cash = 1 - first
    part = cash / len(tiers)
    hi, done, todo, nav, n = px[s], 0, 0, [], 1
    for k in range(s, e + 1):
        for _ in range(todo):
            units += part * (1 - BUY) / tr[k]
            cash -= part
            n += 1
        todo = 0
        hi = max(hi, px[k])
        while done < len(tiers) and px[k] / hi - 1 <= -tiers[done] + 1e-12:
            done += 1
            todo += 1
        nav.append(max(cash, 0.0) + units * tr[k])
    return nav, n


def ma_switch(tr, above, s, e):
    """above[k]=第 k 天收盤在均線之上。k 天的部位由 k-1 天的訊號決定，在 k 天收盤成交。"""
    nav, val, n = [], 1.0, 0
    pos = above[s - 1] if s > 0 else above[s]
    if pos:
        val *= 1 - BUY
        n += 1
    nav.append(val)
    for k in range(s + 1, e + 1):
        if pos:
            val *= tr[k] / tr[k - 1]
        want = above[k - 1]
        if want != pos:
            val *= (1 - BUY) if want else (1 - SELL_ETF)
            pos = want
            n += 1
        nav.append(val)
    return nav, n


def monthly_saver(curve, cal, s, e, fee=BUY):
    """每月第一個交易日投入 1 單位。回傳 (每日市值, 累計投入)。"""
    units, paid, cur, v, p = 0.0, 0.0, None, [], []
    for k in range(s, e + 1):
        if cal[k][:7] != cur:
            cur = cal[k][:7]
            units += (1 - fee) / curve[k]
            paid += 1
        v.append(units * curve[k])
        p.append(paid)
    return v, p


# ════════ 指標 ════════
def max_drawdown(nav):
    hi, hi_k, worst, a, b = nav[0], 0, 0.0, 0, 0
    for k, v in enumerate(nav):
        if v > hi:
            hi, hi_k = v, k
        dd = v / hi - 1
        if dd < worst:
            worst, a, b = dd, hi_k, k
    return worst, a, b


def longest_underwater(nav):
    """最長「沒有再創新高」的交易日數（含到期末仍未解套）。"""
    hi, hi_k, best, a, b = nav[0], 0, 0, 0, 0
    for k, v in enumerate(nav):
        if v >= hi:
            hi, hi_k = v, k
        elif k - hi_k > best:
            best, a, b = k - hi_k, hi_k, k
    return best, a, b


def same_drawdown_weight(tr, cal, s, e, target):
    """最大跌幅與 target 相同（取最接近）的 0050 比例。"""
    best = None
    for i in range(1, 101):
        w = i / 100
        dd = max_drawdown(mix(tr, cal, s, e, w)[0])[0]
        gap = abs(dd - target)
        if best is None or gap < best[0]:
            best = (gap, w, dd)
    return best[1], best[2]


# ════════ 現行工具的資金曲線（含股利、已還原分割） ════════
def adjust_cache_prices(cache):
    """就地把個股價格的分割／減資往前還原，避免假崩盤與假暴漲。"""
    n = 0
    for st in cache['stocks'].values():
        pr = st['prices']
        f = split_factors([p['close'] for p in pr])
        if not f:
            continue
        n += len(f)
        mul = 1.0
        for i in range(len(pr) - 1, -1, -1):
            if mul != 1.0:
                for c in ('open', 'high', 'low', 'close'):
                    if pr[i][c]:
                        pr[i][c] *= mul
            if i in f:
                mul *= f[i]
    return n


def tool_curve(cache, trades, cal, divy):
    """N 格等權、空格是現金。divy: {code: {ex_date: 股利/前一日收盤}}"""
    w = 1.0 / SLOTS
    pos_of = {d: i for i, d in enumerate(cal)}
    day = [0.0] * len(cal)
    cnt = [0] * len(cal)
    for t in trades:
        st = cache['stocks'][t['code']]
        i0, i1 = st['idx'].get(t['entry_date']), st['idx'].get(t['exit_date'])
        if i0 is None or i1 is None or i1 <= i0:
            continue
        if t['entry_date'] in pos_of:
            day[pos_of[t['entry_date']]] -= w * BUY
        if t['exit_date'] in pos_of and t['exit_reason'] != '回測結束':
            day[pos_of[t['exit_date']]] -= w * SELL_STK
        dv = divy.get(t['code'], {})
        for k in range(i0 + 1, i1 + 1):
            p = st['prices'][k]
            j = pos_of.get(p['date'])
            if j is None:
                continue
            prev = st['prices'][k - 1]['close']
            if not prev:
                continue
            c = t['exit_price'] if k == i1 else p['close']
            day[j] += w * (c / prev - 1 + dv.get(p['date'], 0.0))
            cnt[j] += 1
    nav, v = [], 1.0
    for j in range(len(cal)):
        v *= 1 + day[j]
        nav.append(v)
    return nav, sum(min(c, SLOTS) for c in cnt) / SLOTS / len(cal)


_G = {}


def _tool_one(seed):
    import backtest_portfolio_slots as P
    cache, cal, divy, pit = _G['cache'], _G['cal'], _G['divy'], _G['pit']
    if seed == 'score':
        key = lambda c, d, st: (-st[c]['score'][d], c)
    else:
        rnd = random.Random(seed)
        pref = {c: rnd.random() for c in sorted(cache['stocks'])}   # 一定要 sorted
        key = lambda c, d, st: pref[c]
    _, tr = P.simulate(cache, key, SLOTS, str(seed), pit_at=pit)
    nav, inv = tool_curve(cache, tr, cal, divy)
    return seed, nav, inv, len(tr)


# ════════ 補算評分快取 ════════
def _extend_one(args):
    code, name, old_score = args
    from database import get_prices, get_fundamentals, get_chips, get_ownership
    from scorer import full_score
    import backtest_portfolio_slots as P
    prices = get_prices(code, days=DAYS)
    if len(prices) < P.MIN_HISTORY + P.HOLD_DAYS + 2:
        return None
    score = {d: s for d, s in old_score.items() if d < RESCORE_FROM}
    i0 = bisect_left([p['date'] for p in prices], RESCORE_FROM)
    if i0 < len(prices):
        fund, chips = get_fundamentals(code, days=DAYS), get_chips(code, days=DAYS)
        own = get_ownership(code)
        own = {'foreign': own['foreign_pct']} if own else {'foreign': 52}
        for i in range(max(i0, P.MIN_HISTORY), len(prices) - 1):
            d = prices[i]['date']
            r = full_score(prices[max(0, i - 299):i + 1],
                           [x for x in fund if x['date'] <= d],
                           [x for x in chips if x['date'] <= d][-65:], own)
            if r:
                score[d] = r['total_score']
    slim = [{k: p[k] for k in ('date', 'open', 'high', 'low', 'close')} for p in prices]
    return code, {'name': name, 'prices': slim,
                  'idx': {p['date']: k for k, p in enumerate(slim)},
                  'score': score, 'vol': {}}


def extend(src, out):
    from multiprocessing import Pool
    import backtest_portfolio_slots as P
    import backtest_stocks as bs
    from database import get_conn, get_prices
    t0 = time.time()
    old = pickle.load(open(src, 'rb'))
    print(f'舊快取：{len(old["stocks"])} 檔，到 {old["tpx_dates"][-1]}')
    net = bs._build_market_signals(days=DAYS)
    tpx = get_prices('TAIEX', days=DAYS)
    conn = get_conn()
    months, codes = P.pit_universe(conn)
    P.assert_pit_has_delisted(conn, codes)
    names = dict(conn.execute('SELECT code, name FROM stocks'))
    conn.close()
    new = [c for c in codes if c not in old['stocks']]
    print(f'點時間宇宙 {len(codes)} 檔（新增 {len(new)} 檔），大盤淨值 {len(net)} 天')
    args = [(c, names.get(c, c), old['stocks'].get(c, {}).get('score', {})) for c in codes]
    del old
    stocks = {}
    with Pool(4) as pool:
        for n, r in enumerate(pool.imap_unordered(_extend_one, args, 8), 1):
            if r:
                stocks[r[0]] = r[1]
            if n % 200 == 0 or n == len(args):
                print(f'  [{n}/{len(args)}] {time.time()-t0:.0f} 秒', flush=True)
    pickle.dump({'market_net': net, 'tpx_close': {p['date']: p['close'] for p in tpx},
                 'tpx_dates': [p['date'] for p in tpx], 'stocks': stocks,
                 'pit_months': months}, open(out, 'wb'))
    last = max(max(s['score']) for s in stocks.values() if s['score'])
    print(f'✅ 已存 {out}：{len(stocks)} 檔，評分到 {last}')


# ════════ 主計算 ════════
def pct(x):
    return f'{x*100:+.1f}%'


def quant(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, round(q * (len(v) - 1))))]


def run(cache_path, n_seeds):
    from multiprocessing import Pool
    from database import get_conn
    import backtest_portfolio_slots as P
    cache = pickle.load(open(cache_path, 'rb'))
    if max(max(s['score']) for s in cache['stocks'].values() if s['score']) < '2026-12-01':
        sys.exit('🚨 評分快取沒有補算到 2026-12，先跑 extend')
    all_d = cache['tpx_dates']
    cal = [d for d in all_d if START <= d <= END]
    if cal[0] != START or cal[-1] != END:
        sys.exit(f'🚨 日曆 {cal[0]}~{cal[-1]} 與登記的期間不符')
    s, e = 0, len(cal) - 1
    conn = get_conn()

    def series(code):
        rows = conn.execute('SELECT date, close FROM prices WHERE code=? AND close>0 '
                            'ORDER BY date', (code,)).fetchall()
        dv = dict(conn.execute('SELECT ex_date, div_value FROM exdividend WHERE code=? '
                               'AND div_value>0', (code,)).fetchall())
        return total_return_series([tuple(r) for r in rows], dv, cal)

    t50, p50, u50 = series('0050')
    t56, _p, u56 = series('0056')
    print(f'期間 {cal[0]} ~ {cal[-1]}（{len(cal)} 個交易日，約 {len(cal)/245:.1f} 年）')
    print(f'用到的除息次數：0050 {u50} 次、0056 {u56} 次')

    tpx = cache['tpx_close']
    tc = [tpx[d] for d in all_d]
    off = all_d.index(cal[0])

    def above(n):
        out = []
        for k in range(len(cal)):
            i = off + k
            if i + 1 < n:
                sys.exit(f'🚨 {cal[k]} 湊不滿 {n} 日均線')
            out.append(tc[i] > sum(tc[i - n + 1:i + 1]) / n)
        return out

    # 個股股利殖利率（用未還原的前一日收盤）→ 再還原分割
    divy = {}
    for code, ex, v, pc in conn.execute('SELECT code, ex_date, div_value, prev_close '
                                        'FROM exdividend WHERE div_value>0 AND prev_close>0'):
        if v / pc < 0.5:
            divy.setdefault(code, {})[ex] = v / pc
    conn.close()
    print(f'還原個股分割／減資 {adjust_cache_prices(cache)} 次')

    _G.update(cache=cache, cal=cal, divy=divy, pit=P.pit_lookup(cache['pit_months']))
    t0 = time.time()
    with Pool(4) as pool:
        res = pool.map(_tool_one, ['score'] + list(range(7000, 7000 + n_seeds)), 1)
    print(f'工具模擬 {len(res)} 次，{time.time()-t0:.0f} 秒\n')
    h2 = res[0]
    hs = res[1:]

    # 每個做法：從 s 到 e 的淨值函式
    ab = {n: above(n) for n in (240, 200, 220, 260, 60, 50, 70)}
    plans = [
        ('A', '0050 買了不動', lambda a, b: hold(t50, a, b)),
        ('B', '0056 買了不動', lambda a, b: hold(t56, a, b)),
        ('C', '0050 分12個月買', lambda a, b: phased(t50, cal, a, b)),
        ('D', '一半0050一半現金', lambda a, b: mix(t50, cal, a, b, 0.5)),
        ('E', '0050 逢跌加碼', lambda a, b: dip_buy(t50, p50, a, b)),
        ('F', '0050 看年線進出', lambda a, b: ma_switch(t50, ab[240], a, b)),
        ('G', '0050 看季線進出', lambda a, b: ma_switch(t50, ab[60], a, b)),
    ]
    side = [(f'MA{n}', f'（對照）{n}日線', lambda a, b, n=n: ma_switch(t50, ab[n], a, b))
            for n in (200, 220, 260, 50, 70)]

    starts = [k for k in range(len(cal)) if k == 0 or cal[k][:7] != cal[k - 1][:7]]
    wins = []
    for k in starts:
        tgt = f'{int(cal[k][:4]) + HOLD_YEARS}{cal[k][4:]}'
        if tgt <= cal[-1]:
            wins.append((k, bisect_left(cal, tgt)))
    a_win = [hold(t50, x, y)[0][-1] for x, y in wins]
    yrs = len(cal) / 245

    print(f'「持有 {HOLD_YEARS} 年」的起點共 {len(wins)} 個（每月一個，彼此重疊）\n')
    print(f'{"":5}{"做法":<18}{"100萬變成":>9}{"最慘":>8}{"最長套牢":>9}{"一年動手":>8}'
          f'{"3年賠錢":>8}{"3年最差":>8}{"贏A":>6}{"同跌幅的0050比例→金額":>20}{"贏它":>6}')
    summary = {}

    def show(tag, name, nav, n_act, win_vals, note=''):
        dd, i1, i2 = max_drawdown(nav)
        uw, u1, u2 = longest_underwater(nav)
        w, _ = same_drawdown_weight(t50, cal, s, e, dd)
        mfin = mix(t50, cal, s, e, w)[0][-1]
        mwin = [mix(t50, cal, x, y, w)[0][-1] for x, y in wins]
        ba = sum(v > a for v, a in zip(win_vals, a_win)) / len(wins)
        bm = sum(v > m for v, m in zip(win_vals, mwin)) / len(wins)
        summary[tag] = dict(fin=nav[-1], dd=dd, ba=ba, w=w, mfin=mfin, bm=bm, nav=nav,
                            wins=win_vals)
        print(f'{tag:5}{name:<18}{nav[-1]*100:8.0f}萬{dd*100:7.0f}%{uw/21:7.0f}個月'
              f'{n_act/yrs:7.1f}次{sum(v<1 for v in win_vals)/len(wins)*100:7.0f}%'
              f'{(min(win_vals)-1)*100:7.0f}%{ba*100:5.0f}%{w*100:12.0f}% →{mfin*100:5.0f}萬'
              f'{bm*100:6.0f}%{note}')
        print(f'{"":5}  最慘：{cal[i1]} → {cal[i2]}；套牢：{cal[u1]} → {cal[u2]}'
              + ('（還沒解套）' if u2 == len(cal) - 1 else ''))

    for tag, name, fn in plans + side:
        nav, n = fn(s, e)
        show(tag, name, nav, n, [fn(x, y)[0][-1] for x, y in wins])

    # 現行工具：100 種挑法 → 取期末金額居中的那一條當代表，另列分布
    fins = sorted(hs, key=lambda r: r[1][-1])
    mid = fins[len(fins) // 2]
    win_med = [quant([r[1][y] / r[1][x] for r in hs], .5) for x, y in wins]
    show('H', '工具現行規則', mid[1], mid[3] * 2, win_med)
    f = [r[1][-1] for r in hs]
    dds = [max_drawdown(r[1])[0] for r in hs]
    print(f'       100種挑法：期末 5%~95% = {quant(f,.05)*100:.0f}~{quant(f,.95)*100:.0f}萬'
          f'　中位 {quant(f,.5)*100:.0f}萬　最慘跌幅中位 {quant(dds,.5)*100:.0f}%'
          f'　贏 A 的有 {sum(v > summary["A"]["fin"] for v in f)} 種'
          f'　平均 {sum(r[2] for r in hs)/len(hs)*100:.0f}% 資金在場內')
    show('H2', '工具・挑最高分', h2[1], h2[3] * 2, [h2[1][y] / h2[1][x] for x, y in wins])

    def half(nv):
        return lambda a, b: mix(t50, cal, a, b, 0.5, other=nv)
    i_all = [half(r[1])(s, e)[0] for r in hs]
    i_mid = sorted(i_all, key=lambda n: n[-1])[len(i_all) // 2]
    i_win = [quant([half(r[1])(x, y)[0][-1] for r in hs], .5) for x, y in wins]
    show('I', '一半0050一半工具', i_mid, mid[3] * 2 + 9, i_win)

    print('\n【判定】（定義見 CLAUDE.md 事前登記）')
    A = summary['A']['fin']

    def d1(t):
        return summary[t]['fin'] > A and summary[t]['ba'] >= .6

    def d2(t):
        return summary[t]['fin'] > summary[t]['mfin'] and summary[t]['bm'] >= .6
    for t in ('B', 'C', 'D', 'E', 'F', 'G', 'H', 'H2', 'I'):
        r1, r2 = d1(t), d2(t)
        extra = ''
        if t in 'FG' and len(t) == 1 and (r1 or r2):
            ns = ('MA200', 'MA220', 'MA260') if t == 'F' else ('MA50', 'MA70')
            ok = all(d1(x) or d2(x) for x in ns)
            extra = f'　鄰近天數{"也都通過" if ok else "沒有全部通過 ⇒ 不算"}'
            r1, r2 = r1 and ok, r2 and ok
        print(f'  {t:3} ①賺得比0050多：{"✅" if r1 else "❌"}　②比少買一點0050划算：'
              f'{"✅" if r2 else "❌"}{extra}')

    print('\n【逐年報酬】')
    ys = sorted({d[:4] for d in cal})
    print('     ' + ''.join(f'{y:>8}' for y in ys) + '   10/06→今')
    pk = cal.index('2026-10-06')
    for t in ('A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'H2', 'I'):
        nav, line, prev = summary[t]['nav'], '', None
        for y in ys:
            k = bisect_left(cal, y + '-99') - 1
            line += f'{pct(nav[k] / (prev or 1) - 1):>8}'
            prev = nav[k]
        print(f'{t:5}{line}{pct(nav[-1]/nav[pk]-1):>11}')

    print('\n【每月 1 萬】')
    for t, name, cv, fee in (('J', '買 0050', t50, BUY), ('K', '買 0056', t56, BUY),
                             ('L', '投入工具（中位那條）', mid[1], 0.0)):
        v, p = monthly_saver(cv, cal, s, e, fee)
        low = min(range(len(v)), key=lambda k: v[k] / p[k])
        print(f'  {t} {name}：投入 {p[-1]:.0f} 萬 → {v[-1]:.0f} 萬'
              f'　帳面最差是投入金額的 {(v[low]/p[low]-1)*100:+.0f}%（{cal[low]}）')
    pickle.dump({k: {a: b for a, b in v.items()} for k, v in summary.items()} | {'cal': cal},
                open(os.path.join(os.path.dirname(cache_path) or '.', '_simple_result.pkl'), 'wb'))


# ════════ 自我檢查（人工資料，答案可以手算） ════════
def selftest():
    ok = True

    def chk(name, got, want, tol=1e-9):
        nonlocal ok
        good = abs(got - want) <= tol
        ok &= good
        print(f'  {"✅" if good else "❌"} {name}：{got:.6f}（應為 {want:.6f}）')

    cal = ['2020-12-28', '2020-12-29', '2020-12-30', '2021-01-04', '2021-01-05', '2021-01-06']
    # 100 → 除息 5 元當天收 95（等於沒漲沒跌）→ 1 拆 4 收 23.75（沒漲沒跌）→ 漲 10%
    rows = list(zip(cal, [100, 95, 23.75, 26.125, 26.125, 26.125]))
    tr, px, used = total_return_series(rows, {'2020-12-29': 5}, cal)
    chk('除息日含息報酬為 0', tr[1], 1.0)
    chk('分割日報酬為 0', tr[2], 1.0)
    chk('之後漲 10%', tr[5], 1.1)
    chk('不含息價格少 5%', px[2], 0.95)
    chk('用到 1 次股利', used, 1)

    t = [1, 1.1, 1.21, 1.21, 0.605, 0.605]
    chk('買了不動', hold(t, 0, 5)[0][-1], (1 - BUY) * 0.605)
    chk('中間區間（第1天買、第4天看）', hold(t, 1, 4)[0][-1], (1 - BUY) * 0.605 / 1.1)
    # 均線：第1天收盤跌破 → 第2天收盤賣 → 第2天漲幅仍要吃到，之後空手
    nav, n = ma_switch(t, [True, False, False, False, False, False], 0, 5)
    chk('跌破後隔天才賣', nav[-1], (1 - BUY) * 1.21 * (1 - SELL_ETF))
    chk('動手 2 次', n, 2)
    # 逢跌加碼：第4天跌 50%，三級同時觸發 → 第5天買滿
    nav, n = dip_buy(t, t, 0, 5)
    chk('逢跌加碼', nav[-1], .5 * (1 - BUY) * .605 + .5 * (1 - BUY))
    chk('加碼次數 1+3', n, 4)
    # 混合：0050 不動、每年調回，價格全程持平只付成本
    flat = [1.0] * 6
    chk('一半現金（價格不動）', mix(flat, cal, 0, 5, .5)[0][-2], .5 * (1 - BUY) + .5
        - abs((1 - .5 * BUY) * .5 - .5 * (1 - BUY)) * BUY)
    dd = max_drawdown([1, 2, 1.5, 1, 3, 2.9])
    chk('最大跌幅', dd[0], -.5)
    chk('最長套牢', longest_underwater([1, 2, 1.5, 1, 3, 2.9])[0], 2)
    v, p = monthly_saver(flat, cal, 0, 5, 0)
    chk('每月投入（跨 2 個月）', p[-1], 2)

    # 工具曲線：單檔、進場後漲 10% 再到期賣出，期間除息 2%
    st = {'X': {'prices': [{'date': d, 'close': c} for d, c in
                           zip(cal, [10, 10, 11, 11, 11, 11])],
                'idx': {d: i for i, d in enumerate(cal)}}}
    tr1 = [{'code': 'X', 'entry_date': cal[1], 'exit_date': cal[3], 'exit_price': 11,
            'exit_reason': '持滿10日'}]
    nav, _ = tool_curve({'stocks': st}, tr1, cal, {'X': {cal[1]: .5, cal[3]: .02}})
    chk('進場當天除息領不到、出場當天領得到', nav[-1],
        (1 - .2 * BUY) * (1 + .2 * .1) * (1 + .2 * .02 - .2 * SELL_STK))
    c = {'stocks': {'Y': {'prices': [dict(open=p, high=p, low=p, close=p)
                                     for p in (100., 100., 25., 26.)]}}}
    adjust_cache_prices(c)
    chk('個股分割還原', c['stocks']['Y']['prices'][0]['close'], 25.0)
    print('全部通過' if ok else '🚨 有項目不符')
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'run'
    here = os.path.dirname(os.path.abspath(__file__))
    cdir = os.path.join(here, 'data', 'cache')
    use_db(opt('db', os.path.join(here, 'data', 'stock.db')))
    src = opt('src', os.path.join(cdir, '_rev_filter_cache_pit.pkl'))
    out = opt('out', os.path.join(cdir, '_simple_cache.pkl'))
    if cmd == 'selftest':
        sys.exit(0 if selftest() else 1)
    elif cmd == 'extend':
        extend(src, out)
    else:
        run(out, int(opt('seeds', '100')))
