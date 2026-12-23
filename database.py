# ════════════════════════════════════════
# database.py　資料庫操作
# 負責建立和管理 SQLite 資料庫
# ════════════════════════════════════════

import sqlite3
import os
import json
from datetime import datetime
from config import DB_PATH

def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute('PRAGMA journal_mode=WAL')   # 允許多個程序同時讀寫
    conn.execute('PRAGMA busy_timeout=10000') # 等待最多 10 秒再報錯
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()

    # ── 股票基本資料表 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS stocks (
            code        TEXT PRIMARY KEY,
            name        TEXT,
            market      TEXT,
            industry    TEXT,
            updated_at  TEXT
        )
    ''')

    # ── 每日價格資料表 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS prices (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT,
            date        TEXT,
            open        REAL,
            high        REAL,
            low         REAL,
            close       REAL,
            volume      INTEGER,
            value       REAL,
            change      REAL,
            change_pct  REAL,
            UNIQUE(code, date)
        )
    ''')

    # ── 基本面資料表 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS fundamentals (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            code            TEXT,
            date            TEXT,
            eps_ttm         REAL,
            pe              REAL,
            pb              REAL,
            dividend_yield  REAL,
            UNIQUE(code, date)
        )
    ''')

    # ── 籌碼面資料表 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS chips (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            code            TEXT,
            date            TEXT,
            foreign_buy     INTEGER,
            foreign_sell    INTEGER,
            foreign_net     INTEGER,
            trust_buy       INTEGER,
            trust_sell      INTEGER,
            trust_net       INTEGER,
            dealer_buy      INTEGER,
            dealer_sell     INTEGER,
            dealer_net      INTEGER,
            margin_balance  INTEGER,
            short_balance   INTEGER,
            UNIQUE(code, date)
        )
    ''')

    # ── 自選股清單 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS watchlist (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT UNIQUE,
            name        TEXT,
            tag         TEXT,
            added_at    TEXT
        )
    ''')

    # ── 自訂標籤表 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS watchlist_tags (
            name        TEXT PRIMARY KEY,
            sort_order  INTEGER DEFAULT 0
        )
    ''')
    # 預設標籤（只在空白時插入）
    existing = c.execute('SELECT COUNT(*) FROM watchlist_tags').fetchone()[0]
    if existing == 0:
        for i, t in enumerate(['長期', '觀察中', '其他']):
            c.execute('INSERT OR IGNORE INTO watchlist_tags (name, sort_order) VALUES (?,?)', (t, i))

    # ── 備註欄 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT,
            date        TEXT,
            auto_note   TEXT,
            user_note   TEXT,
            created_at  TEXT
        )
    ''')

    # ── ETF 成分股 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS etf_holdings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            etf_code    TEXT,
            etf_name    TEXT,
            stock_code  TEXT,
            weight      REAL,
            shares      INTEGER,
            updated_at  TEXT,
            UNIQUE(etf_code, stock_code)
        )
    ''')

    # ── 更新紀錄 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS update_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT,
            status      TEXT,
            message     TEXT,
            updated_at  TEXT
        )
    ''')

    # ── 外資持股比率（每日更新，來自 TWSE MI_QFIIS）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS ownership (
            code            TEXT PRIMARY KEY,
            foreign_pct     REAL,
            date            TEXT,
            updated_at      TEXT
        )
    ''')

    # ── 除權息資料 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS exdividend (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            ex_date      TEXT,
            code         TEXT,
            name         TEXT,
            prev_close   REAL,
            ref_price    REAL,
            div_value    REAL,
            div_type     TEXT,
            is_confirmed INTEGER DEFAULT 0,
            UNIQUE(ex_date, code)
        )
    ''')

    # ── 三大法人當日買賣超排行（T86）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS t86_ranking (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT,
            code            TEXT,
            name            TEXT,
            foreign_buy     INTEGER,
            foreign_sell    INTEGER,
            foreign_net     INTEGER,
            trust_buy       INTEGER,
            trust_sell      INTEGER,
            trust_net       INTEGER,
            dealer_net      INTEGER,
            total_net       INTEGER,
            UNIQUE(date, code)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS market_margin (
            date             TEXT PRIMARY KEY,
            margin_balance   INTEGER DEFAULT 0,
            margin_buy       INTEGER DEFAULT 0,
            margin_sell      INTEGER DEFAULT 0,
            margin_lots      INTEGER DEFAULT 0,
            short_balance    INTEGER DEFAULT 0,
            short_buy        INTEGER DEFAULT 0,
            short_sell       INTEGER DEFAULT 0
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS futures_institutional (
            date           TEXT PRIMARY KEY,
            foreign_long   INTEGER DEFAULT 0,
            foreign_short  INTEGER DEFAULT 0,
            foreign_net    INTEGER DEFAULT 0,
            trust_long     INTEGER DEFAULT 0,
            trust_short    INTEGER DEFAULT 0,
            trust_net      INTEGER DEFAULT 0,
            dealer_long    INTEGER DEFAULT 0,
            dealer_short   INTEGER DEFAULT 0,
            dealer_net     INTEGER DEFAULT 0
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS market_pe (
            date     TEXT PRIMARY KEY,
            pe_ratio REAL,
            pb_ratio REAL,
            div_yield REAL
        )
    ''')

    # ── 三大法人每天買賣金額（證交所官方，單位：元；2026-12-23）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS inst_amount (
            date        TEXT PRIMARY KEY,
            foreign_amt INTEGER,
            trust_amt   INTEGER,
            dealer_amt  INTEGER
        )
    ''')

    # ── 三大法人現貨每日市場彙總（供雲端使用）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS chips_market_agg (
            date         TEXT PRIMARY KEY,
            foreign_net  INTEGER,
            trust_net    INTEGER,
            dealer_net   INTEGER
        )
    ''')

    # ── 選擇權 P/C 比率 ──
    c.execute('''
        CREATE TABLE IF NOT EXISTS options_pc_ratio (
            date      TEXT PRIMARY KEY,
            call_oi   INTEGER DEFAULT 0,
            put_oi    INTEGER DEFAULT 0,
            pc_ratio  REAL
        )
    ''')

    # ── 個股業務分部營收（AI Server 占比等，手動輸入）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS stock_segment_revenue (
            code        TEXT NOT NULL,
            period      TEXT NOT NULL,   -- 'YYYYQN'
            segment     TEXT NOT NULL,   -- e.g. 'ai_server'
            revenue_pct REAL,            -- % 占總營收
            revenue_abs REAL,            -- 絕對金額（千元，可 NULL）
            note        TEXT,
            updated_at  TEXT,
            PRIMARY KEY (code, period, segment)
        )
    ''')

    # ── 個股季度財報（毛利率等，market_tracker 用）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS stock_quarterly_financials (
            code             TEXT NOT NULL,
            period           TEXT NOT NULL,   -- 'YYYYQN' 例如 '2026Q1'
            revenue          REAL,            -- 營業收入（千元）
            gross_profit     REAL,            -- 毛利（千元）
            gross_margin     REAL,            -- 毛利率（%，e.g. 38.5）
            operating_income REAL,            -- 營業利益（千元）
            net_income       REAL,            -- 稅後淨利（千元）
            updated_at       TEXT,
            PRIMARY KEY (code, period)
        )
    ''')

    # ── DRAM 現貨與合約價（市場追蹤用）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS dram_prices (
            date           TEXT PRIMARY KEY,
            spot_price     REAL,           -- DDR4 16Gb 3200 Session Average（美元）
            spot_chg_pct   REAL,           -- 當日漲跌幅（%）
            contract_price REAL            -- 季度合約價，手動輸入（美元），可為 NULL
        )
    ''')

    # ── 持倉部位（本機專屬個人交易紀錄，不同步雲端）──
    c.execute('''
        CREATE TABLE IF NOT EXISTS positions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            code         TEXT NOT NULL,
            name         TEXT,
            entry_date   TEXT NOT NULL,
            entry_price  REAL NOT NULL,
            shares       INTEGER DEFAULT 1000,
            stop_price   REAL,
            renew_count  INTEGER DEFAULT 0,
            status       TEXT DEFAULT 'holding',
            entry_score  INTEGER,
            entry_ms     INTEGER,
            exit_reason  TEXT,
            exit_date    TEXT,
            exit_price   REAL,
            pnl_pct      REAL,
            note         TEXT DEFAULT '',
            created_at   TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── 公司主力產品（2026-11-24 新增，純資訊顯示，不計入評分）──
    #   main_business：公開資訊觀測站「主要經營業務」官方文字（自動抓）
    #   products     ：使用者手動填的主力產品／營收比重（年報、法說會抄來的）
    c.execute('''
        CREATE TABLE IF NOT EXISTS company_profile (
            code              TEXT PRIMARY KEY,
            main_business     TEXT,
            business_fetched  TEXT,
            products          TEXT,
            products_updated  TEXT
        )
    ''')

    # ── 欄位 migration（舊版 DB 相容）──
    migrations = [
        'ALTER TABLE exdividend ADD COLUMN is_confirmed INTEGER DEFAULT 0',
        'ALTER TABLE market_margin ADD COLUMN margin_lots INTEGER DEFAULT 0',
        'ALTER TABLE positions ADD COLUMN entry_score INTEGER',
        'ALTER TABLE positions ADD COLUMN entry_ms INTEGER',
        'ALTER TABLE positions ADD COLUMN exit_reason TEXT',
        'ALTER TABLE positions ADD COLUMN original_entry_date TEXT',
    ]
    for sql in migrations:
        try:
            c.execute(sql)
        except Exception:
            pass  # 欄位已存在，忽略

    conn.commit()
    conn.close()
    print('資料庫初始化完成')

# ── 公司主力產品（2026-11-24 新增）──────────
def get_company_profile(code):
    """回傳 {'main_business','business_fetched','products','products_updated'} 或 None。"""
    conn = get_conn()
    row = conn.execute('SELECT main_business, business_fetched, products, products_updated '
                       'FROM company_profile WHERE code=?', (code,)).fetchone()
    conn.close()
    if not row:
        return None
    cols = ['main_business', 'business_fetched', 'products', 'products_updated']
    return dict(zip(cols, row))


def save_company_business(code, text):
    """寫入公開資訊觀測站的「主要經營業務」，不動使用者手動填的 products。"""
    conn = get_conn()
    conn.execute('INSERT INTO company_profile (code, main_business, business_fetched) VALUES (?,?,?) '
                 'ON CONFLICT(code) DO UPDATE SET main_business=excluded.main_business, '
                 'business_fetched=excluded.business_fetched',
                 (code, text, datetime.now().strftime('%Y-%m-%d')))
    conn.commit()
    conn.close()


def save_company_products(code, text):
    """寫入使用者手動填的主力產品／營收比重，不動官方文字。空字串＝清除。"""
    conn = get_conn()
    conn.execute('INSERT INTO company_profile (code, products, products_updated) VALUES (?,?,?) '
                 'ON CONFLICT(code) DO UPDATE SET products=excluded.products, '
                 'products_updated=excluded.products_updated',
                 (code, text.strip(), datetime.now().strftime('%Y-%m-%d')))
    conn.commit()
    conn.close()


# ── 價格資料 ────────────────────────────
def save_prices(code, rows):
    conn = get_conn()
    c = conn.cursor()
    for r in rows:
        try:
            c.execute('''
                INSERT OR REPLACE INTO prices
                (code, date, open, high, low, close, volume, value, change, change_pct)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (code, r['date'], r['open'], r['high'], r['low'],
                  r['close'], r['volume'], r['value'], r['change'], r['change_pct']))
        except Exception as e:
            print(f'儲存價格失敗 {code} {r}: {e}')
    conn.commit()
    conn.close()

def get_prices(code, days=400):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT date, open, high, low, close, volume, value, change, change_pct
        FROM prices WHERE code=? ORDER BY date DESC LIMIT ?
    ''', (code, days))
    rows = c.fetchall()
    conn.close()
    cols = ['date','open','high','low','close','volume','value','change','change_pct']
    return [dict(zip(cols, r)) for r in reversed(rows)]

def get_latest_price_date(code):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT MAX(date) FROM prices WHERE code=?', (code,))
    result = c.fetchone()[0]
    conn.close()
    return result

# ── 基本面資料 ───────────────────────────
def save_fundamental(code, date, eps, pe, pb, div):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO fundamentals
        (code, date, eps_ttm, pe, pb, dividend_yield)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (code, date, eps, pe, pb, div))
    conn.commit()
    conn.close()

def get_fundamentals(code, days=400):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT date, eps_ttm, pe, pb, dividend_yield
        FROM fundamentals WHERE code=? ORDER BY date DESC LIMIT ?
    ''', (code, days))
    rows = c.fetchall()
    conn.close()
    cols = ['date','eps_ttm','pe','pb','dividend_yield']
    return [dict(zip(cols, r)) for r in reversed(rows)]

# ── 籌碼資料 ────────────────────────────
def save_chips(code, date, data):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        INSERT OR REPLACE INTO chips
        (code, date, foreign_buy, foreign_sell, foreign_net,
         trust_buy, trust_sell, trust_net,
         dealer_buy, dealer_sell, dealer_net,
         margin_balance, short_balance)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (code, date,
          data.get('foreign_buy',0), data.get('foreign_sell',0), data.get('foreign_net',0),
          data.get('trust_buy',0), data.get('trust_sell',0), data.get('trust_net',0),
          data.get('dealer_buy',0), data.get('dealer_sell',0), data.get('dealer_net',0),
          data.get('margin_balance',0), data.get('short_balance',0)))
    conn.commit()
    conn.close()

_REV_MIN_RATIO = 0.6     # 某營收月筆數 < 全市場中位 ×0.6 ⇒ 判為「公布中」，不供應


def incomplete_revenue_months(conn=None, min_ratio=_REV_MIN_RATIO):
    """
    🚨 2026-10-17 新增。回傳「筆數明顯不足、視為尚未公布完」的營收月份集合
    （元素是 `rev_year*100 + rev_month` 的整數）。

    ★ 為什麼需要這道守衛（實測，不是推論）：
      `monthly_revenue` 是一次性回填的，而回填那天（2026-10-06）
      9 月營收**只有 176/993 檔已公布**。到了 10-11（9月的 avail_date）之後，
      `get_monthly_revenue()` 就開始供應那個 18% 的子集——
      **而「只有 176 檔」與「這個月真的只有 176 家公司」在數字上長得一模一樣。**

      偏誤方向已用最乾淨的方式量過：同樣看 **2026-08（完整月）**，
      把那 176 檔「早公布者」拆出來，YoY 中位 **+21.8%**，
      其餘 817 檔 **+13.3%** ⇒ **差 +8.5pp**。
      同一個月、完整資料、唯一的分組依據是「9月有沒有早公布」
      ⇒ 那 8.5pp 就是選擇偏誤本身（陷阱50 預測的方向）。

    ⚠️ 這是**阻斷式**的，不是警告——「沒有股利／沒有資料」那一族的教訓
      （陷阱41/42/45/52）：靜默地少一半資料，比直接不給更危險。
      寧可那個月整片不顯示，也不要顯示一份偏誤 8.5pp 的子集。

    門檻 0.6 與 `backfill_monthly_revenue.py` 的 `len(rows) < 600` 同一條線
    （那支腳本早就會標「⚠️ 公布中，之後要重抓」，只是當時沒有擋）。
    """
    own = conn is None
    if own:
        conn = get_conn()
    try:
        rows = conn.execute(
            'SELECT rev_year*100+rev_month, COUNT(*) FROM monthly_revenue '
            'GROUP BY 1').fetchall()
    except Exception:
        return set()
    finally:
        if own:
            conn.close()
    if len(rows) < 6:                       # 樣本太少，無法定義「正常筆數」
        return set()
    counts = sorted(r[1] for r in rows)
    median = counts[len(counts) // 2]
    cutoff = median * min_ratio
    return {r[0] for r in rows if r[1] < cutoff}


def get_monthly_revenue(code, limit=24, as_of=None):
    """
    個股月營收（`monthly_revenue` 表），依「營收月份」**降序**（最新在前）。

    ★ **一律只回傳 `avail_date <= as_of` 的列**（預設 as_of=今天）。
      `avail_date` = 營收月的次月 11 日 = 最早可用日。
      這個過濾**不可以拿掉**——十五章月營收那節花了很大篇幅說明為什麼：
      沒有任何來源提供逐股公布日，FinMind 的 `date` 欄是次月 1 日（偷看 10 天），
      而 2026-10-06 實查 9 月營收當天只有 176/993 檔已公布
      ⇒ 用次月 1 日拿到的是「只有 18% 公司、且偏向先公布者（業績通常較好）」，
        那是比單純偷看 10 天**更惡性的選擇偏誤**。

    ★ 2026-10-17 另加**完整度守衛**：筆數明顯不足（< 全市場中位 ×0.6）的
      營收月份**整片不回傳**，見 `incomplete_revenue_months()`。
      實測那種月份的 YoY 中位比完整月高 8.5pp（純選擇偏誤）。

    回傳 key：rev_year, rev_month, avail_date, revenue, yoy_pct, mom_pct,
              cum_yoy_pct, revenue_last_y
    單位：revenue 為**仟元**（MOPS 原始單位，不要在這裡換算，顯示層自己處理）
    """
    import datetime as _dt
    if as_of is None:
        as_of = _dt.date.today().isoformat()
    conn = get_conn()
    cols = ['rev_year', 'rev_month', 'avail_date', 'revenue', 'yoy_pct',
            'mom_pct', 'cum_yoy_pct', 'revenue_last_y']
    # 🚨 2026-10-17：多取一些，因為下面會濾掉「公布中」的月份
    rows = conn.execute(
        f'SELECT {", ".join(cols)} FROM monthly_revenue '
        'WHERE code=? AND avail_date<=? '
        'ORDER BY rev_year DESC, rev_month DESC LIMIT ?',
        (code, as_of, limit + 6)).fetchall()
    bad = incomplete_revenue_months(conn)
    conn.close()
    # ⚠️ get_conn() 無 row_factory，必須手動 zip（陷阱12 的通則）
    out = [dict(zip(cols, r)) for r in rows]
    # ★ 阻斷式：筆數明顯不足的月份整片不供應（理由見 incomplete_revenue_months）
    out = [x for x in out if x['rev_year'] * 100 + x['rev_month'] not in bad]
    return out[:limit]


def get_chips(code, days=65):
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(days=days * 2)).strftime('%Y-%m-%d')
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT date, foreign_buy, foreign_sell, foreign_net,
               trust_buy, trust_sell, trust_net,
               dealer_buy, dealer_sell, dealer_net,
               margin_balance, short_balance
        FROM chips WHERE code=? AND date >= ?
        ORDER BY date DESC LIMIT ?
    ''', (code, cutoff, days))
    rows = c.fetchall()
    conn.close()
    cols = ['date','foreign_buy','foreign_sell','foreign_net',
            'trust_buy','trust_sell','trust_net',
            'dealer_buy','dealer_sell','dealer_net',
            'margin_balance','short_balance']
    return [dict(zip(cols, r)) for r in reversed(rows)]

# ── 自選股 ──────────────────────────────
def _tags_to_str(tags):
    """list → 逗號分隔字串"""
    if isinstance(tags, list):
        return ','.join(t.strip() for t in tags if t.strip())
    return str(tags) if tags else ''

def _str_to_tags(s):
    """逗號分隔字串 → list（去空白）"""
    if not s:
        return []
    return [t.strip() for t in s.split(',') if t.strip()]

def get_watchlist():
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT code, name, tag, added_at FROM watchlist ORDER BY added_at')
    rows = c.fetchall()
    conn.close()
    return [{'code':r[0],'name':r[1],'tags':_str_to_tags(r[2]),'added_at':r[3]} for r in rows]

def add_watchlist(code, name, tags=None):
    """tags 可為 list 或單一字串"""
    conn = get_conn()
    c = conn.cursor()
    tag_str = _tags_to_str(tags) if tags else ''
    try:
        c.execute('''
            INSERT INTO watchlist (code, name, tag, added_at)
            VALUES (?, ?, ?, ?)
        ''', (code, name, tag_str, datetime.now().strftime('%Y-%m-%d %H:%M')))
        conn.commit()
    except:
        pass
    conn.close()

def remove_watchlist(code):
    conn = get_conn()
    c = conn.cursor()
    c.execute('DELETE FROM watchlist WHERE code=?', (code,))
    conn.commit()
    conn.close()

def update_watchlist_tag(code, tag):
    """向下相容：單一標籤字串"""
    update_watchlist_tags(code, [tag] if tag else [])

def update_watchlist_tags(code, tags):
    """更新多標籤，tags 為 list"""
    conn = get_conn()
    conn.execute('UPDATE watchlist SET tag=? WHERE code=?', (_tags_to_str(tags), code))
    conn.commit()
    conn.close()

# ── 自訂標籤管理 ─────────────────────────
def get_tags():
    """取得所有自訂標籤（依 sort_order 排序）"""
    conn = get_conn()
    rows = conn.execute('SELECT name FROM watchlist_tags ORDER BY sort_order, name').fetchall()
    conn.close()
    return [r[0] for r in rows]

def add_tag(name):
    """新增標籤"""
    name = name.strip()
    if not name:
        return False
    conn = get_conn()
    try:
        max_order = conn.execute('SELECT MAX(sort_order) FROM watchlist_tags').fetchone()[0] or 0
        conn.execute('INSERT INTO watchlist_tags (name, sort_order) VALUES (?,?)', (name, max_order + 1))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def rename_tag(old_name, new_name):
    """重新命名標籤，同步更新所有自選股中包含該標籤的欄位"""
    new_name = new_name.strip()
    if not new_name or old_name == new_name:
        return False
    conn = get_conn()
    try:
        conn.execute('UPDATE watchlist_tags SET name=? WHERE name=?', (new_name, old_name))
        # 逐筆更新含有 old_name 的自選股
        rows = conn.execute('SELECT code, tag FROM watchlist').fetchall()
        for code, tag_str in rows:
            tags = _str_to_tags(tag_str)
            if old_name in tags:
                new_tags = [new_name if t == old_name else t for t in tags]
                conn.execute('UPDATE watchlist SET tag=? WHERE code=?',
                             (_tags_to_str(new_tags), code))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def delete_tag(name):
    """刪除標籤，同步從所有自選股移除該標籤"""
    conn = get_conn()
    try:
        conn.execute('DELETE FROM watchlist_tags WHERE name=?', (name,))
        # 逐筆移除含有 name 的自選股標籤
        rows = conn.execute('SELECT code, tag FROM watchlist').fetchall()
        for code, tag_str in rows:
            tags = _str_to_tags(tag_str)
            if name in tags:
                new_tags = [t for t in tags if t != name]
                conn.execute('UPDATE watchlist SET tag=? WHERE code=?',
                             (_tags_to_str(new_tags), code))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def reorder_tags(names):
    """依照傳入的 list 順序更新 sort_order"""
    conn = get_conn()
    for i, name in enumerate(names):
        conn.execute('UPDATE watchlist_tags SET sort_order=? WHERE name=?', (i, name))
    conn.commit()
    conn.close()

# ── 備註 ────────────────────────────────
def save_note(code, auto_note, user_note=''):
    conn = get_conn()
    c = conn.cursor()
    date = datetime.now().strftime('%Y-%m-%d')
    now  = datetime.now().strftime('%Y-%m-%d %H:%M')
    c.execute('''
        INSERT INTO notes (code, date, auto_note, user_note, created_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (code, date, auto_note, user_note, now))
    conn.commit()
    conn.close()

def get_notes(code, limit=10):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT id, date, auto_note, user_note, created_at
        FROM notes WHERE code=? ORDER BY created_at DESC LIMIT ?
    ''', (code, limit))
    rows = c.fetchall()
    conn.close()
    return [{'id':r[0],'date':r[1],'auto_note':r[2],'user_note':r[3],'created_at':r[4]} for r in rows]

def delete_note(note_id):
    """刪除指定 id 的筆記"""
    conn = get_conn()
    conn.execute('DELETE FROM notes WHERE id=?', (note_id,))
    conn.commit()
    conn.close()

def update_user_note(code, date, user_note):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        UPDATE notes SET user_note=? WHERE code=? AND date=?
    ''', (user_note, code, date))
    conn.commit()
    conn.close()

# ── 更新紀錄 ────────────────────────────
def log_update(status, message):
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    c.execute('''
        INSERT INTO update_log (date, status, message, updated_at)
        VALUES (?, ?, ?, ?)
    ''', (datetime.now().strftime('%Y-%m-%d'), status, message, now))
    conn.commit()
    conn.close()

def get_last_update():
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT date, status, message, updated_at
        FROM update_log ORDER BY updated_at DESC LIMIT 1
    ''')
    row = c.fetchone()
    conn.close()
    if row:
        return {'date':row[0],'status':row[1],'message':row[2],'updated_at':row[3]}
    return None

# ── 股票搜尋 ────────────────────────────
def search_stock(keyword):
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT code, name, market, industry FROM stocks
        WHERE code LIKE ? OR name LIKE ?
        LIMIT 20
    ''', (f'%{keyword}%', f'%{keyword}%'))
    rows = c.fetchall()
    conn.close()
    return [{'code':r[0],'name':r[1],'market':r[2],'industry':r[3]} for r in rows]

def save_etf_holdings(etf_code, etf_name, constituents):
    """存入某 ETF 的成分股清單（先刪舊資料再寫入）"""
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    c.execute('DELETE FROM etf_holdings WHERE etf_code=?', (etf_code,))
    for item in constituents:
        try:
            c.execute('''
                INSERT OR REPLACE INTO etf_holdings
                (etf_code, etf_name, stock_code, weight, shares, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (etf_code, etf_name,
                  item.get('stock_code', ''),
                  item.get('weight', 0.0),
                  item.get('shares', 0),
                  now))
        except Exception:
            pass
    conn.commit()
    conn.close()

def get_etf_holders(stock_code):
    """查詢持有某股票的所有 ETF，依持股比例排序"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT etf_code, etf_name, weight, shares, updated_at
        FROM etf_holdings
        WHERE stock_code=?
        ORDER BY weight DESC
    ''', (stock_code,))
    rows = c.fetchall()
    conn.close()
    return [{'etf_code': r[0], 'etf_name': r[1],
             'weight': r[2], 'shares': r[3],
             'updated_at': r[4]} for r in rows]

def get_etf_last_update():
    """取得 ETF 成分股最後更新時間"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT MAX(updated_at) FROM etf_holdings')
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

def save_ownership(code, foreign_pct, date):
    """儲存外資持股比率（來自 TWSE MI_QFIIS，每日更新）"""
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    c.execute('''
        INSERT OR REPLACE INTO ownership (code, foreign_pct, date, updated_at)
        VALUES (?, ?, ?, ?)
    ''', (code, foreign_pct, date, now))
    conn.commit()
    conn.close()

def get_ownership(code):
    """取得個股外資持股比率，回傳 dict 或 None"""
    conn = get_conn()
    row = conn.execute(
        'SELECT foreign_pct, date FROM ownership WHERE code=?', (code,)
    ).fetchone()
    conn.close()
    if row:
        return {'foreign_pct': row[0], 'date': row[1]}
    return None

# ── 三大法人排行 ─────────────────────────
def save_t86_ranking(date, rows):
    """批次儲存 T86 當日三大法人明細（先刪當日舊資料再寫入）"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('DELETE FROM t86_ranking WHERE date=?', (date,))
    for r in rows:
        try:
            c.execute('''
                INSERT OR REPLACE INTO t86_ranking
                (date, code, name, foreign_buy, foreign_sell, foreign_net,
                 trust_buy, trust_sell, trust_net, dealer_net, total_net)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (date, r['code'], r['name'],
                  r.get('foreign_buy', 0), r.get('foreign_sell', 0), r.get('foreign_net', 0),
                  r.get('trust_buy', 0), r.get('trust_sell', 0), r.get('trust_net', 0),
                  r.get('dealer_net', 0), r.get('total_net', 0)))
        except Exception as e:
            print(f'儲存T86失敗 {r}: {e}')
    conn.commit()
    conn.close()

def get_t86_ranking(date=None, sort_by='trust_net', top=15):
    """取得某日三大法人排行，sort_by 可為 trust_net / foreign_net / total_net"""
    conn = get_conn()
    c = conn.cursor()
    if not date:
        row = conn.execute('SELECT MAX(date) FROM t86_ranking').fetchone()
        date = row[0] if row and row[0] else None
    if not date:
        conn.close()
        return [], None
    valid_cols = {'trust_net', 'foreign_net', 'total_net', 'dealer_net'}
    col = sort_by if sort_by in valid_cols else 'trust_net'
    c.execute(f'''
        SELECT code, name, foreign_buy, foreign_sell, foreign_net,
               trust_buy, trust_sell, trust_net, dealer_net, total_net
        FROM t86_ranking WHERE date=?
        ORDER BY {col} DESC LIMIT ?
    ''', (date, top))
    rows = c.fetchall()
    conn.close()
    cols = ['code', 'name', 'foreign_buy', 'foreign_sell', 'foreign_net',
            'trust_buy', 'trust_sell', 'trust_net', 'dealer_net', 'total_net']
    return [dict(zip(cols, r)) for r in rows], date

def get_t86_ranking_bottom(date=None, sort_by='trust_net', top=15):
    """取得賣超排行（最小值在前），sort_by 同 get_t86_ranking"""
    conn = get_conn()
    c = conn.cursor()
    if not date:
        row = conn.execute('SELECT MAX(date) FROM t86_ranking').fetchone()
        date = row[0] if row and row[0] else None
    if not date:
        conn.close()
        return [], None
    valid_cols = {'trust_net', 'foreign_net', 'total_net', 'dealer_net'}
    col = sort_by if sort_by in valid_cols else 'trust_net'
    c.execute(f'''
        SELECT code, name, foreign_buy, foreign_sell, foreign_net,
               trust_buy, trust_sell, trust_net, dealer_net, total_net
        FROM t86_ranking WHERE date=?
        ORDER BY {col} ASC LIMIT ?
    ''', (date, top))
    rows = c.fetchall()
    conn.close()
    cols = ['code', 'name', 'foreign_buy', 'foreign_sell', 'foreign_net',
            'trust_buy', 'trust_sell', 'trust_net', 'dealer_net', 'total_net']
    return [dict(zip(cols, r)) for r in rows], date

def save_inst_amount(date, foreign_amt, trust_amt, dealer_amt):
    """三大法人當天買賣金額差額（元，正數是買超）。"""
    conn = get_conn()
    with conn:
        conn.execute('INSERT OR REPLACE INTO inst_amount VALUES (?,?,?,?)',
                     (date, int(foreign_amt), int(trust_amt), int(dealer_amt)))
    conn.close()


def get_inst_amount(days=20):
    """最近 days 個交易日，舊到新。key：date, foreign_amt, trust_amt, dealer_amt（元）"""
    conn = get_conn()
    rows = conn.execute('SELECT date, foreign_amt, trust_amt, dealer_amt FROM inst_amount '
                        'ORDER BY date DESC LIMIT ?', (days,)).fetchall()
    conn.close()
    return [dict(zip(('date', 'foreign_amt', 'trust_amt', 'dealer_amt'), r)) for r in reversed(rows)]


def avg_price(p):
    """當天平均成交價＝成交金額 ÷ 成交股數；沒有成交金額或算出來不合理，就用收盤價。"""
    vol, val, close = p.get('volume') or 0, p.get('value') or 0, p.get('close') or 0
    if vol > 0 and val > 0:
        a = val / vol
        if (p.get('low') or 0) * 0.98 <= a <= (p.get('high') or 0) * 1.02:
            return a
    return close


def get_t86_by_amount(date, key='foreign_net', top=15, bottom=False):
    """
    法人買賣超排行，照**金額**排（張數 × 當天平均成交價，估算；單位元）。
    key：foreign_net／trust_net／total_net。每列多一個 'amt'。當天沒有股價資料時回傳 []。
    估算與證交所官方總額比對：2026-12-22 外資 -150／-158 億，12-15 投信 -201／-199 億。
    """
    if key not in ('foreign_net', 'trust_net', 'total_net'):
        key = 'foreign_net'
    conn = get_conn()
    rows = conn.execute(f'''
        SELECT t.code, t.name, t.{key}, p.close, p.high, p.low, p.volume, p.value
        FROM t86_ranking t JOIN prices p ON p.code = t.code AND p.date = t.date
        WHERE t.date = ? AND t.{key} != 0''', (date,)).fetchall()
    conn.close()
    out = []
    for code, name, net, close, high, low, vol, val in rows:
        a = avg_price({'close': close, 'high': high, 'low': low, 'volume': vol, 'value': val})
        if a:
            out.append({'code': code, 'name': name, 'net': net, 'amt': round(net * 1000 * a)})
    out.sort(key=lambda r: r['amt'], reverse=not bottom)
    return [r for r in out[:top] if (r['amt'] < 0) == bottom]


def get_t86_last_date():
    """取得 T86 資料最後日期"""
    conn = get_conn()
    row = conn.execute('SELECT MAX(date) FROM t86_ranking').fetchone()
    conn.close()
    return row[0] if row and row[0] else None

def save_chips_market_agg(rows):
    """儲存三大法人現貨市場彙總（供雲端匯入使用）"""
    conn = get_conn()
    for r in rows:
        conn.execute('''
            INSERT OR REPLACE INTO chips_market_agg (date, foreign_net, trust_net, dealer_net)
            VALUES (?, ?, ?, ?)
        ''', (r['date'], r.get('foreign_net', 0), r.get('trust_net', 0), r.get('dealer_net', 0)))
    conn.commit()
    conn.close()

def get_chips_market_agg_from_table(days=30):
    """從 chips_market_agg 表讀取（雲端使用），依日期升序"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, foreign_net, trust_net, dealer_net
        FROM chips_market_agg
        ORDER BY date DESC LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'foreign_net', 'trust_net', 'dealer_net']
    return list(reversed([dict(zip(cols, r)) for r in rows]))

# ══════════════════════════════════════════════════════════════════════
# 🚨 ETF 排除條件（2026-10-07 新增，修正線上 Signal 4 的汙染）
#
# 發現經過：為了重測策略D 而去查「大盤淨值能不能回溯到 2018」，
# 順手比對 `chips` 彙總與 `t86_ranking` 彙總，發現同一天的外資合計
# **連方向都會相反**。拆解 2026-10-05：
#
#   普通股合計       -440,798 張
#   ETF 等           +826,038 張   ← 00403A +150,918、00406A +128,492、00981A +110,265…
#   現用總和（含ETF） +385,240 張   🚨 方向被翻轉
#
# 主動型 ETF 的「外資買賣超」其實是**初級市場的申購買回流量**（發行量），
# 不是外資在買賣股票。全期 258 個交易日量化：
#   • ETF 占外資絕對值 **中位 41%**
#   • **29/258 天（11%）ETF 把外資方向整個翻轉**
#   • 外資絕對值中位數 只算普通股 152,426 ／ 含 ETF 239,848（膨脹 57%）
#
# ⇒ 這不是參數問題，是「把兩種不同性質的數字加在一起」。排除之。
#
# 條件：4 碼純數字、且不以 00 開頭。台股普通股是 1101~9962，
#       00xx 保留給 ETF；5~6 碼是權證／ETN／可展延牛熊證。
# ══════════════════════════════════════════════════════════════════════
_ORDINARY_STOCK_SQL = (
    "LENGTH(code)=4 AND code GLOB '[0-9][0-9][0-9][0-9]' AND code NOT LIKE '00%'"
)


def get_chips_market_aggregate(days=60, min_stocks=500, stocks_only=True):
    """
    從 chips 表彙總全市場三大法人每日淨買賣超（張）。
    只取 stock_count >= min_stocks 的日期，確保是全市場資料而非少數自選股。
    回傳依日期升序的 list of dict。

    stocks_only=True（預設）：**只算 4 碼普通股，排除 ETF／權證**——見上方說明。
      ⚠️ 預設值刻意設 True：Signal 4、市場壓力監控、三大法人現貨圖三處都走這個
         函式，若讓它們各自決定要不要含 ETF，就會重演「同一個數字在不同地方
         不一樣」的老問題（陷阱10／34／43 全是這一類）。
    """
    conn = get_conn()
    _flt = f'AND {_ORDINARY_STOCK_SQL}' if stocks_only else ''
    rows = conn.execute(f'''
        SELECT date,
               COUNT(*)          AS stock_count,
               SUM(foreign_net)  AS foreign_net,
               SUM(trust_net)    AS trust_net,
               SUM(dealer_net)   AS dealer_net
        FROM chips
        WHERE date >= date('now', ? || ' days') {_flt}
        GROUP BY date
        HAVING stock_count >= ?
        ORDER BY date DESC LIMIT ?
    ''', (f'-{days*2}', min_stocks, days)).fetchall()
    conn.close()
    cols = ['date', 'stock_count', 'foreign_net', 'trust_net', 'dealer_net']
    return list(reversed([dict(zip(cols, r)) for r in rows]))


def get_chips_market_series(since=None, min_stocks=500, stocks_only=True):
    """
    全期間（或 since 之後）全市場三大法人每日淨額，依日期**升序**。

    與 get_chips_market_aggregate() 的差別：**不受 `date('now', -N days)` 限制**，
    供回測與歷史回溯使用（那些情境要的是整段歷史，不是「近 N 天」）。

    ⚠️ 2026-10-07 新增的理由：`backtest.py` / `backtest_stocks.py` 的 Signal 4
       原本讀 `t86_ranking`，而 app.py 線上讀 `chips` 彙總 —— **兩邊不同源**。
       陷阱34 當初只同步了「門檻」，沒同步「來源」，於是回測的 S4 門檻
       （依 chips 分布校準的 1,050,000）套在 t86_ranking 的加總上，
       實測觸發率 ±3分 **0.0%**、±1分 5.9% —— **回測裡的 S4 幾乎是死的**。
       這個函式讓兩邊讀同一份資料。
    """
    conn = get_conn()
    _flt = f'AND {_ORDINARY_STOCK_SQL}' if stocks_only else ''
    _since = 'AND date >= ?' if since else ''
    args = ([since] if since else []) + [min_stocks]
    rows = conn.execute(f'''
        SELECT date,
               COUNT(*)          AS stock_count,
               SUM(foreign_net)  AS foreign_net,
               SUM(trust_net)    AS trust_net,
               SUM(dealer_net)   AS dealer_net
        FROM chips
        WHERE 1=1 {_since} {_flt}
        GROUP BY date
        HAVING stock_count >= ?
        ORDER BY date
    ''', args).fetchall()
    conn.close()
    cols = ['date', 'stock_count', 'foreign_net', 'trust_net', 'dealer_net']
    return [dict(zip(cols, r)) for r in rows]

def get_t86_market_aggregate(days=10):
    """取得 T86 全市場外資/投信/合計淨買賣超（每日彙總），依日期升序"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT date,
               SUM(foreign_net) AS foreign_net_total,
               SUM(trust_net)   AS trust_net_total,
               SUM(total_net)   AS total_net_total
        FROM t86_ranking
        GROUP BY date
        ORDER BY date DESC LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'foreign_net_total', 'trust_net_total', 'total_net_total']
    return list(reversed([dict(zip(cols, r)) for r in rows]))

# ── 大盤融資融券 ────────────────────────
def save_market_margin(date, data):
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO market_margin
        (date, margin_balance, margin_buy, margin_sell, margin_lots,
         short_balance, short_buy, short_sell)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (date,
          data.get('margin_balance', 0), data.get('margin_buy', 0), data.get('margin_sell', 0),
          data.get('margin_lots', 0),
          data.get('short_balance', 0),  data.get('short_buy', 0),  data.get('short_sell', 0)))
    conn.commit()
    conn.close()

def get_market_margin(days=120):
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, margin_balance, margin_buy, margin_sell, margin_lots,
               short_balance, short_buy, short_sell
        FROM market_margin ORDER BY date DESC LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'margin_balance', 'margin_buy', 'margin_sell', 'margin_lots',
            'short_balance', 'short_buy', 'short_sell']
    return [dict(zip(cols, r)) for r in reversed(rows)]

def get_market_margin_last_date():
    conn = get_conn()
    row = conn.execute('SELECT MAX(date) FROM market_margin').fetchone()
    conn.close()
    return row[0] if row and row[0] else None

# ── 持倉部位（本機專屬，不匯出 JSON）──────────
_POS_COLS = ['id', 'code', 'name', 'entry_date', 'original_entry_date',
             'entry_price', 'shares',
             'stop_price', 'renew_count', 'status', 'entry_score', 'entry_ms',
             'exit_reason', 'exit_date', 'exit_price', 'pnl_pct', 'note', 'created_at']

# ⚠️ entry_date vs original_entry_date 的分工（2026-09-12 新增，陷阱47）
#   entry_date          = **本輪持有期的起算日**，續抱時會被 renew_position() 重設為今天
#   original_entry_date = **最初真正買進的那天**，續抱時不動
# 兩者分開的原因：`entry_price` 從來不隨續抱改變（那是最初的成交價），
# 但舊版只有 entry_date 且會被重設，於是「進場日」與「進場價」對不起來——
# 實際資料中緯創登錄 8/13＠169.5，但 8/12 收 193.5、隔天跌停也只到 174.2，
# 根本不可能成交在 169.5（169.5 其實是 8/03 的價位，續抱一輪後日期被推到 8/13）。
#   → pnl_pct / entry_score / entry_ms 都對應「最初進場」，彼此一致；
#     只有 entry_date 與持有天數會誤導，故補上這個欄位。

def add_position(code, name, entry_date, entry_price, shares=1000,
                 stop_price=None, note='', entry_score=None, entry_ms=None) -> int:
    """
    新增持倉，回傳 id。stop_price 未給則自動 = entry_price × STOP_LOSS_RATIO
    entry_score / entry_ms：進場當下的個股評分與大盤評分，供日後策略驗證用
    同一檔股票可有多筆未平倉（分批獨立追蹤，各自計時與停損）
    """
    from config import STOP_LOSS_RATIO
    if stop_price is None:
        stop_price = round(entry_price * STOP_LOSS_RATIO, 2)
    conn = get_conn()
    cur = conn.execute('''
        INSERT INTO positions (code, name, entry_date, original_entry_date,
                               entry_price, shares,
                               stop_price, renew_count, status, note,
                               entry_score, entry_ms)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'holding', ?, ?, ?)
    ''', (code, name, entry_date, entry_date, entry_price, int(shares),
          stop_price, note, entry_score, entry_ms))
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return pid

def get_positions(status='holding') -> list:
    """status='holding' | 'closed' | None(全部)，依進場日排序"""
    conn = get_conn()
    if status:
        rows = conn.execute(
            f'SELECT {",".join(_POS_COLS)} FROM positions WHERE status=? '
            'ORDER BY entry_date DESC, id DESC', (status,)).fetchall()
    else:
        rows = conn.execute(
            f'SELECT {",".join(_POS_COLS)} FROM positions '
            'ORDER BY entry_date DESC, id DESC').fetchall()
    conn.close()
    return [dict(zip(_POS_COLS, r)) for r in rows]

def get_position_by_code(code, status='holding'):
    """回傳該代號最新一筆持倉，無則 None（分批情境請用 get_positions_by_code）"""
    rows = get_positions_by_code(code, status)
    return rows[0] if rows else None


def get_positions_by_code(code, status='holding') -> list:
    """回傳該代號所有持倉（同股分批獨立追蹤，各自計時與停損）"""
    return [p for p in get_positions(status) if p['code'] == code]

def renew_position(pid, new_entry_date=None) -> None:
    """
    策略 C 續抱：renew_count +1，並把**本輪**持有期起算日重設為 new_entry_date（預設今天）。

    ⚠️ `original_entry_date` 刻意不動——那是最初真正買進的日期，
    與 `entry_price` 同一個時點，兩者必須保持一致（見 _POS_COLS 上方說明）。
    若該欄為 NULL（升級前建立、之後才第一次續抱的舊資料），
    這裡用「續抱前的 entry_date」補上——那是目前能取得最接近原始進場的值。
    """
    from datetime import datetime as _dt
    d = new_entry_date or _dt.now().strftime('%Y-%m-%d')
    conn = get_conn()
    conn.execute('''UPDATE positions
                       SET renew_count = renew_count + 1,
                           original_entry_date = COALESCE(original_entry_date, entry_date),
                           entry_date = ?
                     WHERE id = ? AND status = ?''', (d, pid, 'holding'))
    conn.commit()
    conn.close()

def close_position(pid, exit_date, exit_price, exit_reason='') -> None:
    """出場：記錄出場價與價差損益%（毛），狀態轉 closed。
    exit_reason：停損 / 到期出場 / 大盤轉空 / 主動出場（供策略驗證分組）"""
    conn = get_conn()
    row = conn.execute('SELECT entry_price FROM positions WHERE id=?', (pid,)).fetchone()
    if not row:
        conn.close()
        return
    entry = row[0] or 0
    pnl = round((exit_price - entry) / entry * 100, 2) if entry else 0
    conn.execute('''UPDATE positions SET status='closed', exit_date=?, exit_price=?,
                           pnl_pct=?, exit_reason=? WHERE id=?''',
                 (exit_date, exit_price, pnl, exit_reason, pid))
    conn.commit()
    conn.close()

def update_position(pid, **fields) -> None:
    """更新任意欄位（entry_price/shares/stop_price/note 等）"""
    allowed = {'entry_date', 'original_entry_date', 'entry_price', 'shares',
               'stop_price', 'note',
               'exit_date', 'exit_price', 'status', 'entry_score', 'entry_ms',
               'exit_reason', 'pnl_pct', 'name'}
    sets = {k: v for k, v in fields.items() if k in allowed}
    if not sets:
        return
    conn = get_conn()
    conn.execute(f'UPDATE positions SET {",".join(f"{k}=?" for k in sets)} WHERE id=?',
                 (*sets.values(), pid))
    conn.commit()
    conn.close()

def get_position(pid):
    """依 id 取單筆持倉（含已平倉），無則 None"""
    conn = get_conn()
    row = conn.execute(
        f'SELECT {",".join(_POS_COLS)} FROM positions WHERE id=?', (pid,)).fetchone()
    conn.close()
    return dict(zip(_POS_COLS, row)) if row else None


def recalc_position_pnl(pid) -> None:
    """依目前的 entry_price / exit_price 重算 pnl_pct（編輯價格後必須呼叫）"""
    conn = get_conn()
    row = conn.execute('SELECT entry_price, exit_price FROM positions WHERE id=?',
                       (pid,)).fetchone()
    if row and row[0] and row[1]:
        pnl = round((row[1] - row[0]) / row[0] * 100, 2)
        conn.execute('UPDATE positions SET pnl_pct=? WHERE id=?', (pnl, pid))
        conn.commit()
    conn.close()


def delete_position(pid) -> None:
    conn = get_conn()
    conn.execute('DELETE FROM positions WHERE id=?', (pid,))
    conn.commit()
    conn.close()

def import_positions(rows) -> None:
    """雲端唯讀匯入專用（2026-08新增）：清空後依JSON內容整批寫入，保留原始id。
    只給 init_cloud_data() 呼叫，本機端不應使用（本機永遠用 add_position 等CRUD函式）。"""
    conn = get_conn()
    conn.execute('DELETE FROM positions')
    for r in rows:
        conn.execute(f'''
            INSERT INTO positions ({",".join(_POS_COLS)})
            VALUES ({",".join(["?"] * len(_POS_COLS))})
        ''', tuple(r.get(c) for c in _POS_COLS))
    conn.commit()
    conn.close()

# ── 選擇權 P/C 比率 ─────────────────────
def save_options_pc(date: str, call_oi: int, put_oi: int, pc_ratio: float) -> None:
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO options_pc_ratio (date, call_oi, put_oi, pc_ratio)
        VALUES (?, ?, ?, ?)
    ''', (date, call_oi, put_oi, round(pc_ratio, 4)))
    conn.commit()
    conn.close()

def get_options_pc(days: int = 60) -> list:
    """回傳近 days 筆，升序。key：date, call_oi, put_oi, pc_ratio"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, call_oi, put_oi, pc_ratio
        FROM options_pc_ratio
        ORDER BY date DESC
        LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'call_oi', 'put_oi', 'pc_ratio']
    return [dict(zip(cols, r)) for r in reversed(rows)]

def get_options_pc_last_date() -> str | None:
    conn = get_conn()
    row = conn.execute(
        'SELECT date FROM options_pc_ratio ORDER BY date DESC LIMIT 1'
    ).fetchone()
    conn.close()
    return row[0] if row else None


# ── 大盤本益比 ───────────────────────────
def save_market_pe(date, pe_ratio, pb_ratio=None, div_yield=None):
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO market_pe (date, pe_ratio, pb_ratio, div_yield)
        VALUES (?, ?, ?, ?)
    ''', (date, pe_ratio, pb_ratio, div_yield))
    conn.commit()
    conn.close()

def get_market_pe(days=250):
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, pe_ratio, pb_ratio, div_yield
        FROM market_pe ORDER BY date DESC LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'pe_ratio', 'pb_ratio', 'div_yield']
    return [dict(zip(cols, r)) for r in reversed(rows)]

def get_market_pe_last_date():
    conn = get_conn()
    row = conn.execute('SELECT MAX(date) FROM market_pe').fetchone()
    conn.close()
    return row[0] if row and row[0] else None


# ── DRAM 現貨與合約價 ──────────────────────
def save_dram_price(date: str, spot_price: float = None, spot_chg_pct: float = None,
                    contract_price: float = None) -> None:
    """儲存 DDR4 16Gb 3200 現貨價（自動抓取）及合約價（手動輸入，可 None）。"""
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO dram_prices (date, spot_price, spot_chg_pct, contract_price)
        VALUES (?, ?, ?, ?)
    ''', (date,
          round(spot_price, 3) if spot_price is not None else None,
          round(spot_chg_pct, 2) if spot_chg_pct is not None else None,
          round(contract_price, 3) if contract_price is not None else None))
    conn.commit()
    conn.close()

def get_dram_prices(days: int = 120) -> list:
    """回傳近 days 筆，升序。key：date, spot_price, spot_chg_pct, contract_price"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, spot_price, spot_chg_pct, contract_price
        FROM dram_prices
        ORDER BY date DESC
        LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'spot_price', 'spot_chg_pct', 'contract_price']
    return [dict(zip(cols, r)) for r in reversed(rows)]

def get_dram_price_last_date() -> str | None:
    conn = get_conn()
    row = conn.execute('SELECT MAX(date) FROM dram_prices').fetchone()
    conn.close()
    return row[0] if row and row[0] else None


# ── 個股季度財報（毛利率追蹤用）──────────────
def save_quarterly_financials(code: str, period: str, revenue: float,
                               gross_profit: float, gross_margin: float,
                               operating_income: float = None,
                               net_income: float = None) -> None:
    """
    儲存個股季度財報資料。
    period 格式：'2026Q1'（年＋季）
    金額單位：千元（yfinance 原始單位）
    gross_margin：百分比，例如 38.5
    """
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO stock_quarterly_financials
            (code, period, revenue, gross_profit, gross_margin,
             operating_income, net_income, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (code, period, revenue, gross_profit, round(gross_margin, 2),
          operating_income, net_income, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()


def get_quarterly_financials(code: str, quarters: int = 12) -> list:
    """
    回傳個股近 quarters 季的財報資料，升序。
    key：period, revenue, gross_profit, gross_margin, operating_income, net_income
    """
    conn = get_conn()
    rows = conn.execute('''
        SELECT period, revenue, gross_profit, gross_margin,
               operating_income, net_income
        FROM stock_quarterly_financials
        WHERE code = ?
        ORDER BY period DESC
        LIMIT ?
    ''', (code, quarters)).fetchall()
    conn.close()
    cols = ['period', 'revenue', 'gross_profit', 'gross_margin',
            'operating_income', 'net_income']
    return [dict(zip(cols, r)) for r in reversed(rows)]


def get_quarterly_financials_last_period(code: str) -> str | None:
    conn = get_conn()
    row = conn.execute(
        'SELECT MAX(period) FROM stock_quarterly_financials WHERE code=?', (code,)
    ).fetchone()
    conn.close()
    return row[0] if row and row[0] else None


# ── 個股業務分部營收 ────────────────────────
def save_segment_revenue(code: str, period: str, segment: str,
                          revenue_pct: float, revenue_abs: float = None,
                          note: str = '') -> None:
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO stock_segment_revenue
            (code, period, segment, revenue_pct, revenue_abs, note, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (code, period, segment, round(revenue_pct, 1), revenue_abs, note,
          datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()


def get_segment_revenue(code: str, segment: str, quarters: int = 12) -> list:
    """回傳指定業務分部的歷史占比，升序。key：period, revenue_pct, revenue_abs, note"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT period, revenue_pct, revenue_abs, note
        FROM stock_segment_revenue
        WHERE code=? AND segment=?
        ORDER BY period DESC LIMIT ?
    ''', (code, segment, quarters)).fetchall()
    conn.close()
    cols = ['period', 'revenue_pct', 'revenue_abs', 'note']
    return [dict(zip(cols, r)) for r in reversed(rows)]


# ── 除權息資料 ──────────────────────────
def save_exdividend(rows):
    """
    批次存入除權息資料。
    is_confirmed=1（TWT49U 正式）時無條件覆蓋；
    is_confirmed=0（TWT48U 早期預告）時若已有正式資料則跳過。
    同時執行 ALTER TABLE 補欄位（舊版 DB 相容）。
    """
    conn = get_conn()
    c = conn.cursor()
    # 舊版 DB 相容：補 is_confirmed 欄位
    try:
        c.execute('ALTER TABLE exdividend ADD COLUMN is_confirmed INTEGER DEFAULT 0')
        conn.commit()
    except Exception:
        pass  # 欄位已存在，忽略

    for r in rows:
        try:
            is_confirmed = 1 if r.get('is_confirmed') else 0
            if is_confirmed:
                # 正式資料：直接 INSERT OR REPLACE（覆蓋預告）
                c.execute('''
                    INSERT OR REPLACE INTO exdividend
                    (ex_date, code, name, prev_close, ref_price, div_value, div_type, is_confirmed)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ''', (r['ex_date'], r['code'], r['name'],
                      r.get('prev_close', 0), r.get('ref_price', 0),
                      r.get('div_value', 0), r.get('div_type', '')))
            else:
                # 早期預告：僅在無資料時才插入，有正式資料則跳過
                c.execute('''
                    INSERT OR IGNORE INTO exdividend
                    (ex_date, code, name, prev_close, ref_price, div_value, div_type, is_confirmed)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                ''', (r['ex_date'], r['code'], r['name'],
                      r.get('prev_close', 0), r.get('ref_price', 0),
                      r.get('div_value', 0), r.get('div_type', '')))
                # 若已存在且仍是預告，更新內容（名稱/股息可能更新）
                c.execute('''
                    UPDATE exdividend
                    SET name=?, prev_close=?, div_value=?, div_type=?
                    WHERE ex_date=? AND code=? AND is_confirmed=0
                ''', (r['name'], r.get('prev_close', 0),
                      r.get('div_value', 0), r.get('div_type', ''),
                      r['ex_date'], r['code']))
        except Exception as e:
            print(f'儲存除權息失敗：{e}')
    conn.commit()
    conn.close()

def get_exdividend(days=30):
    """取得最近 N 天的除權息清單，依除權息日降序"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT ex_date, code, name, prev_close, ref_price, div_value, div_type
        FROM exdividend
        WHERE ex_date >= date('now', ?)
        ORDER BY ex_date DESC
    ''', (f'-{days} days',))
    rows = c.fetchall()
    conn.close()
    cols = ['ex_date', 'code', 'name', 'prev_close', 'ref_price', 'div_value', 'div_type']
    return [dict(zip(cols, r)) for r in rows]

def get_exdividend_upcoming(days=30):
    """取得今天起未來 N 天的除權息清單，依除權息日升序"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT ex_date, code, name, prev_close, ref_price, div_value, div_type,
               COALESCE(is_confirmed, 0) as is_confirmed
        FROM exdividend
        WHERE ex_date >= date('now')
          AND ex_date <= date('now', ?)
        ORDER BY ex_date ASC
    ''', (f'+{days} days',))
    rows = c.fetchall()
    conn.close()
    cols = ['ex_date', 'code', 'name', 'prev_close', 'ref_price', 'div_value', 'div_type', 'is_confirmed']
    return [dict(zip(cols, r)) for r in rows]

def get_exdividend_by_code(code):
    """查詢特定股票的除權息紀錄（近一年）"""
    conn = get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT ex_date, prev_close, ref_price, div_value, div_type
        FROM exdividend
        WHERE code=? AND ex_date >= date('now', '-365 days')
        ORDER BY ex_date DESC
    ''', (code,))
    rows = c.fetchall()
    conn.close()
    cols = ['ex_date', 'prev_close', 'ref_price', 'div_value', 'div_type']
    return [dict(zip(cols, r)) for r in rows]

def save_stock_info(code, name, market, industry):
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    c.execute('''
        INSERT OR REPLACE INTO stocks (code, name, market, industry, updated_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (code, name, market, industry, now))
    conn.commit()
    conn.close()

def save_futures_institutional(date, data):
    """儲存三大法人台指期未平倉口數"""
    conn = get_conn()
    conn.execute('''
        INSERT OR REPLACE INTO futures_institutional
        (date, foreign_long, foreign_short, foreign_net,
         trust_long, trust_short, trust_net,
         dealer_long, dealer_short, dealer_net)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (date,
          data.get('foreign_long', 0), data.get('foreign_short', 0), data.get('foreign_net', 0),
          data.get('trust_long', 0),   data.get('trust_short', 0),   data.get('trust_net', 0),
          data.get('dealer_long', 0),  data.get('dealer_short', 0),  data.get('dealer_net', 0)))
    conn.commit()
    conn.close()

def get_futures_institutional(days=90):
    """取得最近 N 天的三大法人台指期未平倉，依日期升序"""
    conn = get_conn()
    rows = conn.execute('''
        SELECT date, foreign_long, foreign_short, foreign_net,
               trust_long, trust_short, trust_net,
               dealer_long, dealer_short, dealer_net
        FROM futures_institutional
        ORDER BY date DESC LIMIT ?
    ''', (days,)).fetchall()
    conn.close()
    cols = ['date', 'foreign_long', 'foreign_short', 'foreign_net',
            'trust_long', 'trust_short', 'trust_net',
            'dealer_long', 'dealer_short', 'dealer_net']
    return list(reversed([dict(zip(cols, r)) for r in rows]))

if __name__ == '__main__':
    init_db()
