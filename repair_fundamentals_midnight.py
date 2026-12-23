"""
修正 2026-12-23 午夜更新造成的壞資料，並馬上抓一次上櫃本益比（陷阱59）。

用法：
  python3 repair_fundamentals_midnight.py           只檢查、不寫入
  python3 repair_fundamentals_midnight.py --apply   實際修正

做三件事：
  1. 上市：找出「有本益比、每股獲利卻是 0」的整批資料，用收盤價核對它真正是哪一天的，
     把日期改對、每股獲利重算（大盤本益比同一天的那一筆一起改）。
  2. 上櫃：用修好的程式抓一次最新的本益比、淨值比、殖利率。
  3. 上櫃：刪掉比最新報表還晚、而且三個數字全是 0 的空白資料，
     否則畫面會一直讀到那筆空白。
可以重複執行；沒有壞資料時什麼都不改。
"""
import sys

import fetcher
from database import get_conn

APPLY = '--apply' in sys.argv


def fix_listed():
    conn = get_conn()
    bad = conn.execute("""
        SELECT f.date, COUNT(*), SUM(f.eps_ttm = 0) FROM fundamentals f
        JOIN stocks s ON s.code = f.code
        WHERE s.market = 'TWSE' AND f.pe > 0 AND f.date >= '2026-09-10'
        GROUP BY f.date HAVING COUNT(*) >= 300 AND SUM(f.eps_ttm = 0) > COUNT(*) * 0.9
        ORDER BY f.date""").fetchall()
    if not bad:
        print('1. 上市：沒有壞資料，不用修')
        conn.close()
        return
    for date, n, _ in bad:
        rows = conn.execute("""
            SELECT f.code, f.pe, f.pb, f.dividend_yield FROM fundamentals f
            LEFT JOIN stocks s ON s.code = f.code
            WHERE f.date = ? AND (s.market = 'TWSE' OR (f.pe > 0 AND f.eps_ttm = 0))""",
                            (date,)).fetchall()   # 後半：剛從上櫃轉上市的股票也在這批
        real = fetcher._match_pe_report_date({r[0]: r[1] for r in rows}, date)
        closes = {}
        for c, cl in conn.execute(
                "SELECT code, close FROM prices WHERE date <= ? AND date >= date(?, '-10 days') "
                "AND close > 0 ORDER BY date", (real, real)):
            closes[c] = cl
        has_day = conn.execute("SELECT COUNT(*) FROM prices WHERE date = ?", (real,)).fetchone()[0]
        if has_day < 500:
            print(f'1. 上市：{date} 那批還找不到對應的收盤價，先不動（正常更新一次後再執行）')
            continue
        print(f'1. 上市：標成 {date} 的 {len(rows)} 筆，其實是 {real} 的報表；'
              f'{n} 檔的每股獲利是 0，要重算')
        if not APPLY:
            continue
        with conn:
            for code, pe, pb, dy in rows:
                close = closes.get(code, 0)
                eps = round(close / pe, 2) if pe and pe > 0 and close > 0 else 0.0
                if real != date:
                    conn.execute('DELETE FROM fundamentals WHERE code=? AND date=?', (code, date))
                conn.execute("""INSERT OR REPLACE INTO fundamentals
                    (code, date, eps_ttm, pe, pb, dividend_yield) VALUES (?,?,?,?,?,?)""",
                             (code, real, eps, pe, pb, dy))
            if real != date:
                m = conn.execute('SELECT pe_ratio, pb_ratio, div_yield FROM market_pe WHERE date=?',
                                 (date,)).fetchone()
                if m:
                    conn.execute('INSERT OR REPLACE INTO market_pe (date, pe_ratio, pb_ratio, div_yield) '
                                 'VALUES (?,?,?,?)', (real, *m))
                    conn.execute('DELETE FROM market_pe WHERE date=?', (date,))
        print('   ✅ 已修正')
    conn.close()


def fix_otc():
    if not APPLY:
        print('2. 上櫃：加上 --apply 才會去抓')
        return
    ok = fetcher.fetch_fundamentals_tpex_all()
    if not ok:
        print('2. 上櫃：❌ 沒抓到，什麼都沒改。請把上面的訊息貼給 Claude')
        return
    conn = get_conn()
    latest = conn.execute("""
        SELECT f.date FROM fundamentals f JOIN stocks s ON s.code = f.code
        WHERE s.market = 'TPEx' AND f.pb > 0
        GROUP BY f.date HAVING COUNT(*) >= 100 ORDER BY f.date DESC LIMIT 1""").fetchone()[0]
    with conn:
        n = conn.execute("""
            DELETE FROM fundamentals WHERE date > ? AND pe = 0 AND pb = 0 AND dividend_yield = 0
            AND code IN (SELECT code FROM stocks WHERE market = 'TPEx')""", (latest,)).rowcount
    print(f'3. 上櫃：最新報表是 {latest}，清掉之後的空白資料 {n} 筆')

    print('\n你的上櫃自選股：')
    good = total = 0
    for code, name in conn.execute("""
            SELECT w.code, w.name FROM watchlist w JOIN stocks s ON s.code = w.code
            WHERE s.market = 'TPEx' ORDER BY w.code""").fetchall():
        r = conn.execute("""SELECT date, pe, pb, dividend_yield, eps_ttm FROM fundamentals
                            WHERE code=? ORDER BY date DESC LIMIT 1""", (code,)).fetchone()
        total += 1
        if r and r[2] > 0:
            good += 1
            pe = f'{r[1]:.2f}' if r[1] > 0 else '沒有（近四季虧損）'
            print(f'  {code} {name}　{r[0]}　本益比 {pe}　淨值比 {r[2]:.2f}　'
                  f'殖利率 {r[3]:.2f}%　每股獲利 {r[4]:.2f}')
        else:
            print(f'  {code} {name}　❌ 還是沒有')
    conn.close()
    print(f'\n{"✅" if good == total else "⚠️"} {total} 檔裡有 {good} 檔抓到了')


if __name__ == '__main__':
    fix_listed()
    fix_otc()
