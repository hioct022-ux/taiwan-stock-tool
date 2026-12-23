"""
算「今天總整理」頁上的預期結果（數字放在 rules_text.py 的 EXPECT / AFTER_DROP）。

要回答的問題（定義在 CLAUDE.md「今天總整理」那節，先寫好才跑）：
  A. 照規則買一次（65 分以上買、跌 10% 賣、抱滿 10 天看分數），過去是賺還是賠？賺賠多少？
  B. 買了以後跌很多卻沒有賣，過去一年後怎麼樣？

用法（快取先用 backtest_simple_strategies.py extend 產生）：
  python3 -u stats_expected.py cache=路徑 db=路徑
只讀資料，不寫入資料庫。這是描述過去，不是預測。
"""
import os
import pickle
import statistics as S
import sys
from bisect import bisect_right

import backtest_simple_strategies as B

YEAR = 250
DROPS = (10, 15, 20, 30, 45)


def tr_index(prices, dv):
    """個股含股利的累積報酬（prices 已還原分割；dv 是 {除息日: 股利/前一日收盤}）。"""
    v, out = 1.0, [1.0]
    for a, b in zip(prices, prices[1:]):
        v *= b['close'] / a['close'] + dv.get(b['date'], 0.0) if a['close'] else 1.0
        out.append(v)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    B.use_db(B.opt('db', os.path.join(here, 'data', 'stock.db')))
    path = B.opt('cache', os.path.join(here, 'data', 'cache', '_simple_cache.pkl'))
    import backtest_portfolio_slots as P
    from database import get_conn
    cache = pickle.load(open(path, 'rb'))
    cal = [d for d in cache['tpx_dates'] if B.START <= d <= B.END]
    if cal[0] != B.START or cal[-1] != B.END:
        sys.exit(f'🚨 快取期間 {cal[0]}~{cal[-1]} 不對')
    cache['tpx_dates'] = [d for d in cache['tpx_dates'] if d <= B.END]
    conn = get_conn()
    divy = {}
    for c, ex, v, pc in conn.execute('SELECT code, ex_date, div_value, prev_close FROM exdividend '
                                     'WHERE div_value>0 AND prev_close>0'):
        if v / pc < 0.5:
            divy.setdefault(c, {})[ex] = v / pc
    rows = conn.execute("SELECT date, close FROM prices WHERE code='0050' AND close>0 ORDER BY date").fetchall()
    dv50 = dict(conn.execute("SELECT ex_date, div_value FROM exdividend WHERE code='0050' AND div_value>0"))
    conn.close()
    t50, _, _ = B.total_return_series([tuple(r) for r in rows], dv50, cal)
    print(f'還原分割 {B.adjust_cache_prices(cache)} 次')
    at = lambda d: t50[max(0, bisect_right(cal, d) - 1)]
    st = cache['stocks']
    TR = {c: tr_index(s['prices'], divy.get(c, {})) for c, s in st.items()}

    _, trades = P.simulate(cache, lambda c, d, s: c, None, 'A',
                           threshold_fn=lambda d: 65, pit_at=P.pit_lookup(cache['pit_months']))
    trades = [t for t in trades if t['entry_date'] >= B.START]
    done = [t for t in trades if t['exit_reason'] != '回測結束']

    # ── A ──
    net, etf, days, reason = [], [], [], {}
    for t in done:
        s = st[t['code']]
        i0, i1 = s['idx'][t['entry_date']], s['idx'][t['exit_date']]
        tr = TR[t['code']]
        # 停損價出場：最後一天用停損價，不是收盤價
        last = t['exit_price'] / s['prices'][i1]['close']
        net.append((tr[i1] / tr[i0] * last * (1 - B.SELL_STK) / (1 + B.BUY) - 1) * 100)
        etf.append((at(t['exit_date']) / at(t['entry_date']) * (1 - B.SELL_ETF) / (1 + B.BUY) - 1) * 100)
        days.append(i1 - i0)
        reason[t['exit_reason']] = reason.get(t['exit_reason'], 0) + 1
    n = len(net)
    w = [x for x in net if x > 0]
    l = [x for x in net if x <= 0]
    q = sorted(net)
    print(f'\nA. {n:,} 筆（另有 {len(trades)-n} 筆期末還沒走完，不算）')
    print(f'   每 100 筆賺 {len(w)/n*100:.1f} 筆；賺的平均 {S.mean(w):+.2f}%（中間值 {S.median(w):+.2f}%）'
          f'；賠的平均 {S.mean(l):+.2f}%（中間值 {S.median(l):+.2f}%）')
    print(f'   平均每筆 {S.mean(net):+.2f}%；抱幾個交易日：平均 {S.mean(days):.1f}、中間值 {S.median(days):.0f}')
    print(f'   最差 5% 在 {q[int(n*.05)]:+.1f}% 以下；最好 5% 在 {q[int(n*.95)]:+.1f}% 以上；'
          f'中間一半 {q[n//4]:+.1f}% ～ {q[3*n//4]:+.1f}%')
    print(f'   同樣的錢、同樣天數買 0050：平均 {S.mean(etf):+.2f}%，每 100 次賺 {sum(x>0 for x in etf)/n*100:.1f} 次')
    print(f'   怎麼賣的：{ {k: round(v/n*100,1) for k, v in reason.items()} }')
    by = {}
    for t, x in zip(done, net):
        by.setdefault(t['entry_date'][:4], []).append(x)
    print('   逐年平均每筆：' + '　'.join(f'{y} {S.mean(v):+.2f}%（{len(v)}）' for y, v in sorted(by.items())))

    # ── B ──
    print('\nB. 買了以後跌很多、沒有賣（從第一次收盤跌到那個幅度算起）')
    for x in DROPS:
        one, back, more, beat, seen = [], [], [], [], set()
        for t in trades:
            s = st[t['code']]
            pr, tr = s['prices'], TR[t['code']]
            i0 = s['idx'][t['entry_date']]
            cost = t['entry_price']
            k = next((j for j in range(i0 + 1, min(len(pr), i0 + 1 + YEAR))
                      if pr[j]['close'] <= cost * (1 - x / 100)), None)
            if k is None or (t['code'], k) in seen:
                continue
            d = pr[k]['date']
            if d not in cal or bisect_right(cal, d) - 1 + YEAR >= len(cal):
                continue                       # 後面不滿一年，不能算
            seen.add((t['code'], k))
            e = min(k + YEAR, len(pr) - 1)     # 中途下市的，用最後一天的價格
            r = tr[e] / tr[k] - 1
            one.append(r * 100)
            seg = [p['close'] for p in pr[k + 1:e + 1]] or [pr[k]['close']]
            back.append(max(seg) >= cost)
            more.append(min(seg) <= pr[k]['close'] * 0.9)
            beat.append(1 + r > at(cal[bisect_right(cal, d) - 1 + YEAR]) / at(d))
        m = len(one)
        p = lambda v: sum(v) / m * 100
        print(f'   跌 {x}%：{m:,} 次　一年後中間值 {S.median(one):+.1f}%　回到買進價 {p(back):.0f}%　'
              f'再跌 10% 以上 {p(more):.0f}%　贏過 0050 {p(beat):.0f}%')


if __name__ == '__main__':
    main()
