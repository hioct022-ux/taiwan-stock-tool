"""
backtest_risk_state.py — 大跌「風險狀態」警訊檢驗（2026-12-17）

背景／要驗證的問題（事前登記見 CLAUDE.md 十五章「大跌風險狀態警訊」那節）：
  使用者說現有清單「一點用處都沒有」，要重建大跌警訊。專案已兩次量到
  「隔天大跌無法用盤後資料預判」，所以改問：
  「現在是不是大跌比較容易發生的時段？」（波動叢聚）

定義（固定）：
  大跌日   TAIEX 單日跌幅 ≤ -2%
  Y        D 收盤後 D+1~D+10 內至少一個大跌日
  Y2       D 收盤 → 未來 10 日最低收盤回落 ≥ 5%
  S_V ★   近 20 日日報酬標準差位於過去 250 日的前 20%
  S_D      過去 10 個交易日內已出現大跌日
  S_M      收盤 < MA60
  lift     P(Y|狀態) / P(Y)

判準：
  有效  lift ≥ 1.5 且 有出現狀態的年份中 ≥3/4 年 lift>1（各年用該年自己的基準）且 連續段數 ≥ 15
  無效  lift < 1.2
  其餘  ⚪

只用 TAIEX 收盤；日報酬一律由 close 反推（不用 change_pct，陷阱35）。
用法：
  python3 -u backtest_risk_state.py              # 讀 data/stock.db
  python3 -u backtest_risk_state.py db=/tmp/s.db
  python3 -u backtest_risk_state.py selftest
"""
import os
import sys
import math
import random
import sqlite3
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))

START      = '2018-01-02'
END        = '2026-12-17'
DROP       = -2.0
FWD        = 10
DD5        = -5.0
VOL_WIN    = 20
VOL_LOOK   = 250
VOL_TOP    = 0.20
RECENT     = 10
MA_N       = 60
EPISODE    = ('2026-10-07', '2026-11-05')   # 樣本外檢驗那一段（附帶，不入判定）


def compute(dates, closes):
    """回傳逐日 dict：date, ret, y, y2, sv, sd, sm（狀態為 None 表示暖身不足）"""
    n = len(closes)
    ret = [None] + [(closes[i] / closes[i - 1] - 1) * 100 for i in range(1, n)]
    vol = [None] * n
    for i in range(VOL_WIN, n):
        w = ret[i - VOL_WIN + 1:i + 1]
        m = sum(w) / VOL_WIN
        vol[i] = math.sqrt(sum((x - m) ** 2 for x in w) / VOL_WIN)
    out = []
    for i in range(n):
        if i + FWD >= n:
            break
        row = {'date': dates[i], 'ret': ret[i]}
        fut = ret[i + 1:i + 1 + FWD]
        row['y'] = any(r is not None and r <= DROP for r in fut)
        row['y2'] = (min(closes[i + 1:i + 1 + FWD]) / closes[i] - 1) * 100 <= DD5
        # S_V
        if vol[i] is not None and i >= VOL_LOOK + VOL_WIN:
            hist = [v for v in vol[i - VOL_LOOK + 1:i + 1] if v is not None]
            rank = sum(1 for v in hist if v <= vol[i]) / len(hist)
            row['sv'] = rank >= 1 - VOL_TOP
        else:
            row['sv'] = None
        # S_D
        if i >= RECENT:
            row['sd'] = any(r is not None and r <= DROP for r in ret[i - RECENT + 1:i + 1])
        else:
            row['sd'] = None
        # S_M
        if i >= MA_N - 1:
            row['sm'] = closes[i] < sum(closes[i - MA_N + 1:i + 1]) / MA_N
        else:
            row['sm'] = None
        out.append(row)
    return out


def segments(flags):
    """連續 True 的段數"""
    k, prev = 0, False
    for f in flags:
        if f and not prev:
            k += 1
        prev = f
    return k


def evaluate(rows, key, target='y'):
    rr = [r for r in rows if r[key] is not None]
    if not rr:
        return None
    base = sum(r[target] for r in rr) / len(rr)
    on = [r for r in rr if r[key]]
    if not on or base == 0:
        return {'n': len(rr), 'on': len(on), 'base': base, 'p': None, 'lift': None,
                'seg': 0, 'years': [], 'yr_pass': 0, 'yr_n': 0}
    p = sum(r[target] for r in on) / len(on)
    seg = segments([r[key] for r in rr])
    by_y = defaultdict(list)
    for r in rr:
        by_y[r['date'][:4]].append(r)
    years = []
    for y, lst in sorted(by_y.items()):
        b = sum(x[target] for x in lst) / len(lst)
        o = [x for x in lst if x[key]]
        if not o:
            years.append((y, len(lst), 0, b, None, None))
            continue
        pp = sum(x[target] for x in o) / len(o)
        years.append((y, len(lst), len(o), b, pp, (pp / b) if b > 0 else None))
    valid = [t for t in years if t[5] is not None]
    yr_pass = sum(1 for t in valid if t[5] > 1)
    return {'n': len(rr), 'on': len(on), 'base': base, 'p': p, 'lift': p / base,
            'seg': seg, 'years': years, 'yr_pass': yr_pass, 'yr_n': len(valid)}


def null_band(rows, key, target='y', reps=500, min_shift=60, seed=7):
    """
    雜訊帶：把狀態序列整段循環錯開（≥60 日），保留兩邊各自的自相關，
    只破壞「狀態與未來」的對應 ⇒ 得到「狀態其實沒資訊」時 lift 的分布。
    （事前登記沒有這一項；當附帶資訊，不改判準。）
    """
    rr = [r for r in rows if r[key] is not None]
    n = len(rr)
    if n < 3 * min_shift:
        return None, None
    s = [r[key] for r in rr]
    y = [r[target] for r in rr]
    base = sum(y) / n
    if base == 0:
        return None, None
    rnd = random.Random(seed)
    out = []
    for _ in range(reps):
        k = rnd.randint(min_shift, n - min_shift)
        ss = s[k:] + s[:k]
        on = [y[i] for i in range(n) if ss[i]]
        if on:
            out.append(sum(on) / len(on) / base)
    out.sort()
    return out[int(len(out) * 0.05)], out[int(len(out) * 0.95)]


def verdict(e):
    if e is None or e['lift'] is None:
        return '⚪ 無資料'
    if e['lift'] < 1.2:
        return '❌ 無效（lift < 1.2）'
    if e['lift'] >= 1.5 and e['yr_n'] and e['yr_pass'] / e['yr_n'] >= 0.75 and e['seg'] >= 15:
        return '✅ 有效'
    return '⚪ 分不出'


def report(rows, label, key, primary=False):
    for tgt, tname in (('y', 'Y：未來10日出現 ≤-2% 大跌日'), ('y2', 'Y2：未來10日回落 ≥5%')):
        e = evaluate(rows, key, tgt)
        if e is None:
            print(f'  {label}：無資料')
            continue
        star = '★' if primary and tgt == 'y' else ' '
        lift = f"{e['lift']:.2f}" if e['lift'] else '—'
        p = f"{e['p']*100:.1f}%" if e['p'] is not None else '—'
        print(f"{star} {label}｜{tname}")
        print(f"     狀態天數 {e['on']}/{e['n']}（{e['on']/e['n']*100:.1f}%）"
              f"　連續段數 {e['seg']}")
        print(f"     P(Y|狀態) {p}　基準 {e['base']*100:.1f}%　lift {lift}"
              f"　年份 lift>1：{e['yr_pass']}/{e['yr_n']}")
        if tgt == 'y':
            lo, hi = null_band(rows, key, tgt)
            print(f"     判定：{verdict(e)}")
            if lo is not None:
                print(f"     （附帶、不入判定）雜訊帶：狀態序列整段錯開 ≥60 日、500 次 ⇒ "
                      f"lift 5~95% 為 {lo:.2f} ~ {hi:.2f}"
                      f"　{'⇒ 實測在帶外' if e['lift'] and e['lift'] > hi else '⇒ 實測在帶內'}")
            print('     逐年：' + '　'.join(
                f"{y} {('%.2f' % l) if l is not None else '—'}({o}天)"
                for y, n, o, b, pp, l in e['years']))
        print()


def load(db):
    conn = sqlite3.connect(db)
    rows = conn.execute("SELECT date, close FROM prices WHERE code='TAIEX' AND close>0 "
                        "AND date<=? ORDER BY date", (END,)).fetchall()
    return [d for d, _ in rows], [c for _, c in rows]


def main():
    if 'selftest' in sys.argv:
        return selftest()
    db = os.path.join(HERE, 'data', 'stock.db')
    for a in sys.argv[1:]:
        if a.startswith('db='):
            db = a[3:]
    print(f'DB: {db}')
    dates, closes = load(db)
    if not dates or dates[0] > '2017-01-31':
        print(f'🚨 TAIEX 只從 {dates[0] if dates else "—"} 開始，S_V 需要 270 日暖身 ⇒ 中止')
        sys.exit(1)
    allrows = compute(dates, closes)
    rows = [r for r in allrows if r['date'] >= START]
    print(f'TAIEX {dates[0]} ~ {dates[-1]}　評估 {rows[0]["date"]} ~ {rows[-1]["date"]}　{len(rows)} 日')
    nd = sum(1 for r in rows if r['ret'] is not None and r['ret'] <= DROP)
    print(f'大跌日（≤{DROP}%）：{nd} 天\n')

    report(rows, 'S_V 高波動（主）', 'sv', primary=True)
    report(rows, 'S_D 剛大跌過', 'sd')
    report(rows, 'S_M 收盤＜MA60', 'sm')

    # 附帶：2026-10/11 那段的大跌日，前一天各狀態是否已亮
    print(f'附帶（不入判定）：{EPISODE[0]} ~ {EPISODE[1]} 的大跌日，前一個交易日的狀態')
    idx = {r['date']: k for k, r in enumerate(allrows)}
    for k, r in enumerate(allrows):
        if EPISODE[0] <= r['date'] <= EPISODE[1] and r['ret'] is not None and r['ret'] <= DROP and k > 0:
            p = allrows[k - 1]
            f = lambda v: '亮' if v else ('—' if v is None else '暗')
            print(f"  {r['date']} {r['ret']:+.2f}%　前一天 {p['date']}："
                  f"S_V {f(p['sv'])}　S_D {f(p['sd'])}　S_M {f(p['sm'])}")


def selftest():
    """合成資料成對檢查：無叢聚 ⇒ lift≈1；有叢聚 ⇒ lift 明顯 >1"""
    rnd = random.Random(1)
    n = 2600
    dates = [f'2016-{i:05d}' for i in range(n)]       # 只用來排序，格式不影響
    def make(cluster):
        # 無叢聚：固定波動 1.2；有叢聚：兩態切換（平靜 0.8 ／ 動盪 2.5），每天 2% 機率換態
        c, out, high = 100.0, [], False
        for _ in range(n):
            if cluster and rnd.random() < 0.02:
                high = not high
            sig = (2.5 if high else 0.8) if cluster else 1.2
            r = rnd.gauss(0.03, sig)
            c *= 1 + r / 100
            out.append(c)
        return out
    # ⚠️ 單一 seed 的 lift 噪音很大：無叢聚 6 個 seed 實測 0.66~1.19
    #    ⇒ 用 10 個 seed 的中位數判斷（照 10/18「對照組要跑多個實現」那條）
    ok = True
    for cl, want in ((False, 'flat'), (True, 'up')):
        lifts = []
        for _ in range(10):
            e = evaluate(compute(dates, make(cl)), 'sv', 'y')
            lifts.append(e['lift'] or 0)
        lifts.sort()
        med = lifts[len(lifts) // 2]
        good = (0.85 <= med <= 1.15) if want == 'flat' else (lifts[0] > 1.3)
        ok &= good
        print(f"  {'有' if cl else '無'}叢聚：lift 中位 {med:.2f}（{lifts[0]:.2f}~{lifts[-1]:.2f}）"
              f"　{'✅' if good else '❌'}")
    print('自我測試', '通過' if ok else '失敗')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
