# ════════════════════════════════════════
# fetcher.py　資料抓取
# 負責從 TWSE / TPEx 抓取所有資料
# ════════════════════════════════════════

import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
import time
from datetime import datetime, timedelta
from database import (save_prices, save_fundamental, save_chips,
                      save_stock_info, log_update,
                      save_futures_institutional, get_futures_institutional)

HEADERS = {'User-Agent': 'Mozilla/5.0'}

# ── 工具函式 ────────────────────────────
def clean_num(s):
    if not s or s in ('--', '-', '', 'X', '除息', '除權', '除權息', '停止交易'):
        return 0.0
    try:
        return float(str(s).replace(',', '').replace('+', '').strip())
    except:
        return 0.0

def twse_date_to_std(d):
    d = str(d).strip()
    # 有斜線：115/05/22（民國）或 2026/05/22（西元）
    if '/' in d:
        parts = d.split('/')
        if len(parts) == 3:
            year = int(parts[0])
            if year < 1911:   # 民國年
                year += 1911
            return f'{year}-{parts[1].zfill(2)}-{parts[2].zfill(2)}'
    # 7碼：只有開頭是 '1' 才是民國（如 1150522）
    if len(d) == 7 and d[0] == '1':
        return f'{int(d[:3])+1911}-{d[3:5]}-{d[5:7]}'
    # 8碼西元：20260522
    if len(d) == 8:
        return f'{d[:4]}-{d[4:6]}-{d[6:8]}'
    return d

# ── 抓全市場股票清單 ─────────────────────
def fetch_stock_list():
    print('抓取股票清單...')
    results = []

    # 上市
    try:
        url = 'https://openapi.twse.com.tw/v1/opendata/t187ap03_L'
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
        for s in data:
            code = s.get('公司代號','').strip()
            name = s.get('公司簡稱','').strip()
            industry = s.get('產業別','').strip()
            if code and name:
                save_stock_info(code, name, 'TWSE', industry)
                results.append({'code':code,'name':name,'market':'TWSE'})
        print(f'上市股票：{len(results)} 筆')
    except Exception as e:
        print(f'抓取上市清單失敗：{e}')

    # 上櫃
    try:
        url = 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes'
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
        otc_count = 0
        for s in data:
            code = s.get('SecuritiesCompanyCode','').strip()
            name = s.get('CompanyName','').strip()
            if code and name:
                save_stock_info(code, name, 'TPEx', '')
                otc_count += 1
        print(f'上櫃股票：{otc_count} 筆')
    except Exception as e:
        print(f'抓取上櫃清單失敗：{e}')

    return results

# ── 智慧補齊：偵測漏更新的交易日 ───────────
def _missing_weekdays(last_date_str, today=None):
    """
    回傳 last_date_str（不含）到今天（不含）之間的平日日期字串 list，由舊到新。
    只排除週末，國定假日/颱風假等非交易日會在逐日抓取時因該日無資料自然略過（不報錯中斷）。
    last_date_str 為 None 或空字串時回傳空 list（沒有基準點，不做補齊，避免抓出離譜的長區間）。
    """
    if not last_date_str:
        return []
    if today is None:
        today = datetime.now()
    try:
        last = datetime.strptime(last_date_str[:10], '%Y-%m-%d')
    except Exception:
        return []
    dates = []
    d = last + timedelta(days=1)
    while d.date() < today.date():
        if d.weekday() < 5:   # 0-4 = 週一到週五
            dates.append(d.strftime('%Y-%m-%d'))
        d += timedelta(days=1)
    return dates


def _trading_day_calendar(lookback_days=45, today=None):
    """
    近 lookback_days 個日曆日內的**實際交易日**清單（由舊到新），取自 TAIEX。
    TAIEX 由 yfinance 抓整段，是全專案缺口最少的序列，`backfill_missing_days.py`
    與 app.py 的資料完整性檢查都用它當日曆基準，這裡沿用同一個來源。
    取不到回傳 []。
    """
    from database import get_conn
    if today is None:
        today = datetime.now()
    cutoff = (today - timedelta(days=lookback_days)).strftime('%Y-%m-%d')
    tstr   = today.strftime('%Y-%m-%d')
    conn = get_conn()
    try:
        return [r[0] for r in conn.execute(
            "SELECT date FROM prices WHERE code='TAIEX' AND date >= ? AND date <= ? "
            "ORDER BY date", (cutoff, tstr)).fetchall()]
    except Exception:
        return []
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _missing_trading_days(table, where='', lookback_days=45, today=None, exclude_today=True):
    """
    回傳某張表在近 lookback_days 個日曆日內**實際缺哪幾個交易日**（由舊到新）。

    ⚠️ 為什麼不能用 `MAX(date)` 當水位線（2026-09-09 踩到的真實 bug）：
    MAX 只看得到「尾端缺口」，**看不到中間的洞**。實例：9/7 沒更新、9/8 更新成功，
    此時 MAX 已經是 9/8，9/9 再跑時算出來的補齊區間是 9/9~9/9，
    **9/7 那個洞永遠補不到**。而「今天成功、昨天失敗」正是最常見的情境
    （單日 API 逾時、空回應——見陷阱21/38），所以這不是罕見邊角案例。

    改用交易日日曆逐日比對，中間的洞才抓得出來。
    日曆取不到時（例如全新 DB、TAIEX 還沒抓）退回舊的 `_missing_weekdays()` 保底。
    """
    from database import get_conn
    if today is None:
        today = datetime.now()

    cal = _trading_day_calendar(lookback_days, today)
    if not cal:
        return _missing_weekdays(_last_date_of(table), today)

    cutoff = cal[0]
    sql = f'SELECT DISTINCT date FROM {table} WHERE date >= ?'
    if where:
        sql += f' AND {where}'
    conn = get_conn()
    try:
        have = {r[0] for r in conn.execute(sql, (cutoff,)).fetchall()}
    except Exception:
        return []
    finally:
        try:
            conn.close()
        except Exception:
            pass

    tstr = today.strftime('%Y-%m-%d')
    return [d for d in cal if d not in have and not (exclude_today and d == tstr)]


def _recheck_days(table, n=2):
    """
    最近 n 個「已經抓過」的日子，每次更新都要重抓（陷阱62）。
    證交所的法人買賣下午先公布第一版，晚上會改；只抓一次就會永遠留在第一版。
    """
    from database import get_conn
    conn = get_conn()
    try:
        return [r[0] for r in conn.execute(
            f'SELECT DISTINCT date FROM {table} ORDER BY date DESC LIMIT ?', (n,))]
    finally:
        conn.close()


def _last_date_of(table):
    """
    回傳某張表的最大日期字串（'YYYY-MM-DD'），無資料回傳 None。
    table 只由本檔內部以常數字串呼叫，不接受外部輸入。
    """
    from database import get_conn
    conn = get_conn()
    try:
        row = conn.execute(f'SELECT MAX(date) FROM {table}').fetchone()
        return row[0] if row and row[0] else None
    except Exception:
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _taifex_query_windows(missing_dates, today=None, max_span=30):
    """
    依**實際缺漏的交易日**算出 TAIFEX 要查的日期區間清單 [(start_dt, end_dt), ...]，由舊到新。

    TAIFEX 的 queryStartDate / queryEndDate **實測有效**（2026-09-08 驗證：
    要求 2026/09/01~09/04，回傳的就是這四天，不像 TWSE STOCK_DAY_ALL 會忽略
    date 參數 —— 見陷阱41），所以補齊可以用「一次要一段區間」而不必逐日打。
    但單次查詢範圍有上限（約 30 天），因此超過就切段。

    **一律包含今天**（今天的資料可能剛出爐）。`missing_dates` 為空就只查今天。
    區間從「最早的缺漏日」開始，而不是從「DB 最新日期＋1」——後者是 2026-09-09
    修掉的 bug，見 `_missing_trading_days()` 的說明。
    """
    if today is None:
        today = datetime.now()
    today = datetime(today.year, today.month, today.day)

    start = today
    for _d in (missing_dates or []):
        try:
            _dt = datetime.strptime(str(_d)[:10], '%Y-%m-%d')
        except Exception:
            continue
        if _dt < start:
            start = _dt

    windows = []
    s = start
    while s <= today:
        e = min(s + timedelta(days=max_span - 1), today)
        windows.append((s, e))
        s = e + timedelta(days=1)
    return windows


# ── 抓當日全市場收盤價 ───────────────────
def _parse_twse_csv_all(content_bytes):
    """
    解析 TWSE STOCK_DAY_ALL?date=YYYYMMDD 回傳的 CSV。
    格式（utf-8）：
      日期,證券代號,證券名稱,成交股數,成交金額,開盤價,最高價,最低價,收盤價,漲跌價差,成交筆數
      "1150624","0050","元大台灣50","235939737",...
    回傳 (list[dict], actual_date_str)
    """
    import csv, io
    text = content_bytes.decode('utf-8', errors='ignore')
    rows_out = []
    actual_date = None
    reader = csv.reader(io.StringIO(text))
    for i, row in enumerate(reader):
        if i == 0:   # 標題行
            continue
        if len(row) < 11:
            continue
        try:
            raw_date = row[0].strip().strip('"')
            date     = twse_date_to_std(raw_date)   # "1150624" → "2026-06-24"
            code     = row[1].strip().strip('"')
            open_    = clean_num(row[5])
            high     = clean_num(row[6])
            low      = clean_num(row[7])
            close    = clean_num(row[8])
            chg      = clean_num(row[9])
            vol      = clean_num(row[3])
            val      = clean_num(row[4])
            pct      = round(chg / (close - chg) * 100, 2) if (close - chg) != 0 else 0
            if code and close > 0:
                if actual_date is None:
                    actual_date = date
                rows_out.append({'code': code, 'date': date,
                                 'open': open_, 'high': high, 'low': low,
                                 'close': close, 'volume': int(vol),
                                 'value': val, 'change': chg, 'change_pct': pct})
        except Exception:
            pass
    return rows_out, actual_date


def _fetch_mi_index_prices_for_date(date_str_yyyymmdd, retries=3):
    """
    用 MI_INDEX（每日收盤行情，全部不含權證）抓「指定歷史日期」的上市收盤價。

    ⚠️ 2026-09-08 新增，取代 STOCK_DAY_ALL 做歷史補齊——見陷阱41：
    `STOCK_DAY_ALL?date=YYYYMMDD` 的 **date 參數其實無效**，永遠回傳最新交易日。
    實測要求 20260907 卻拿到 1150908（9/8）的資料，補齊迴圈因此靜默失敗
    （印出「補齊成功 2356 筆」，實際只是把今日資料重寫一次）。
    MI_INDEX 的 date 參數則真的有效，實測回傳「115年09月07日 每日收盤行情」。

    欄位順序與 STOCK_DAY_ALL **不同**（少了日期欄、成交筆數位置也不一樣）：
      [0]證券代號 [1]證券名稱 [2]成交股數 [3]成交筆數 [4]成交金額
      [5]開盤價 [6]最高價 [7]最低價 [8]收盤價 [9]漲跌(+/-) [10]漲跌價差

    回傳 (count, actual_date)；查無資料（假日/尚未發布）回傳 (0, None)。
    """
    url = (f'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX'
           f'?date={date_str_yyyymmdd}&type=ALLBUT0999&response=json')
    data = None
    last_err = None
    for _attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20, verify=False)
            data = r.json()
            break
        except Exception as _e:
            last_err = _e
            data = None
            if _attempt < retries - 1:
                time.sleep(5)
    if data is None:
        raise last_err if last_err else ValueError(f'{date_str_yyyymmdd} 重試{retries}次均失敗')

    if data.get('stat') != 'OK':
        return 0, None

    date_std = (f'{date_str_yyyymmdd[:4]}-{date_str_yyyymmdd[4:6]}-{date_str_yyyymmdd[6:8]}')

    # MI_INDEX 回傳多張表，挑「每日收盤行情」那張（fields 以「證券代號」開頭且含「收盤價」）
    target = None
    for tbl in (data.get('tables') or []):
        f = tbl.get('fields') or []
        if f and f[0] == '證券代號' and '收盤價' in f:
            target = tbl
            break
    if target is None:
        return 0, None

    # ⚠️ 日期驗證守衛：標題形如「115年09月07日 每日收盤行情(...)」，
    # 必須確認回傳的就是要求的那一天，否則寧可當失敗也不要靜默寫錯資料。
    _title = str(target.get('title', ''))
    _roc = f'{int(date_str_yyyymmdd[:4]) - 1911}年{date_str_yyyymmdd[4:6]}月{date_str_yyyymmdd[6:8]}日'
    if _roc not in _title:
        print(f'  ⚠️ MI_INDEX 回傳日期與要求不符（要求 {date_std}，標題「{_title[:20]}」），視為失敗')
        return 0, None

    count = 0
    for row in (target.get('data') or []):
        try:
            code = str(row[0]).strip()
            if not code:
                continue
            close = clean_num(row[8])
            if close <= 0:
                continue
            # 漲跌(+/-) 欄含 HTML（<p style=color:red>+</p>），只取正負號
            sign = -1 if '-' in str(row[9]) else 1
            chg  = sign * abs(clean_num(row[10]))
            prev = close - chg
            save_prices(code, [{
                'date':   date_std,
                'open':   clean_num(row[5]),
                'high':   clean_num(row[6]),
                'low':    clean_num(row[7]),
                'close':  close,
                'volume': int(clean_num(row[2])),
                'value':  clean_num(row[4]),
                'change': chg,
                'change_pct': round(chg / prev * 100, 2) if prev else 0,
            }])
            count += 1
        except Exception:
            continue
    return count, (date_std if count else None)


def _fetch_twse_csv_prices_for_date(date_str_yyyymmdd, retries=3):
    """
    抓取「最新交易日」的上市收盤價（STOCK_DAY_ALL），存入 prices 表。

    ⚠️ 這支只能用來抓「當下最新交易日」，**不能用來補歷史**——
    STOCK_DAY_ALL 的 date 參數無效（見陷阱41 與 `_fetch_mi_index_prices_for_date()`）。
    補歷史請一律用 `_fetch_mi_index_prices_for_date()`。

    回傳 (count, actual_date)；查無資料回傳 (0, None)。
    actual_date 取自 CSV 每列的日期欄（不是參數），故不會寫錯日期。
    失敗先隔5秒重試最多 retries 次（晚間流量大時偶爾逾時，見陷阱38）。
    """
    url = f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL?date={date_str_yyyymmdd}'
    r = None
    last_err = None
    for _attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20, verify=False)
            break
        except Exception as _e:
            last_err = _e
            r = None
            if _attempt < retries - 1:
                time.sleep(5)
    if r is None:
        raise last_err if last_err else ValueError(f'{date_str_yyyymmdd} 重試{retries}次均失敗')

    parsed_rows, actual_date = _parse_twse_csv_all(r.content)
    if not parsed_rows:
        return 0, None
    for row in parsed_rows:
        save_prices(row['code'], [row])
    return len(parsed_rows), actual_date


def fetch_today_prices():
    """抓取今日全市場收盤價，回傳實際資料日期（TWSE 回傳的交易日，非今天）或 None。"""
    print('抓取今日收盤價...')
    count = 0
    twse_actual_date = None   # 記錄 TWSE API 回傳的實際交易日，供上櫃使用
    today_str = datetime.now().strftime('%Y%m%d')

    # ── 智慧補齊：先補上次更新到今天之間漏掉的交易日（2026-08新增）──
    # 只補「上市」部分，因為只有帶日期參數的CSV端點支援查任意歷史日期；
    # 上櫃（TPEx）API 沒有日期參數、只能查當下快照，這裡無法回補，是已知限制。
    try:
        # 2026-09-09：改用交易日日曆逐日比對，不再用「最新日期＋1」
        # （後者看不到中間的洞，見 _missing_trading_days() 的說明）
        _missing = _missing_trading_days('prices', where="code != 'TAIEX'")
        if _missing:
            print(f'偵測到 {len(_missing)} 個可能漏掉的交易日（{_missing[0]}～{_missing[-1]}），開始補齊...')
            _backfilled = 0
            for _d in _missing:
                try:
                    # ⚠️ 必須用 MI_INDEX，不能用 STOCK_DAY_ALL（date 參數無效，見陷阱41）
                    _c, _ad = _fetch_mi_index_prices_for_date(_d.replace('-', ''))
                    if _c > 0:
                        _backfilled += _c
                        print(f'  [補齊] {_d}：{_c} 筆')
                    else:
                        print(f'  [補齊] {_d}：無資料（可能是假日，略過）')
                except Exception as _e:
                    print(f'  [補齊] {_d} 失敗：{_e}')
                time.sleep(0.5)
            if _backfilled:
                print(f'上市收盤價補齊完成：共 {_backfilled} 筆')
    except Exception as e:
        print(f'補齊漏掉交易日時發生錯誤（不影響今日抓取）：{e}')

    # 上市（今日）
    # 優先策略：帶日期參數的 CSV 端點（最可靠，即使無日期版本返回舊資料也能取到正確日期）
    # 備援：無日期 JSON 端點（有時返回舊資料）、OpenAPI（有時延遲）
    twse_sources = [
        ('csv_with_date', f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL?date={today_str}'),
        ('json_no_date',  'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL?response=json'),
        ('openapi',       'https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'),
    ]
    for src_type, twse_url in twse_sources:
        try:
            if src_type == 'csv_with_date':
                _c, _ad = _fetch_twse_csv_prices_for_date(today_str)
                if _c == 0:
                    raise ValueError('CSV 解析結果為空（今日資料可能尚未發布）')
                count += _c
                twse_actual_date = _ad
            else:
                r = requests.get(twse_url, headers=HEADERS, timeout=20, verify=False)
                resp = r.json()
                if isinstance(resp, dict) and resp.get('stat') == 'OK':
                    # 網頁端 JSON 格式
                    raw_date = resp.get('date', '')
                    date     = twse_date_to_std(raw_date)
                    rows     = resp.get('data', [])
                    for row in rows:
                        try:
                            code  = str(row[0]).strip()
                            open_ = clean_num(row[4])
                            high  = clean_num(row[5])
                            low   = clean_num(row[6])
                            close = clean_num(row[7])
                            chg   = clean_num(row[8])
                            vol   = clean_num(row[2])
                            val   = clean_num(row[3])
                            pct   = round(chg / (close - chg) * 100, 2) if (close - chg) != 0 else 0
                            if code and close > 0:
                                if twse_actual_date is None:
                                    twse_actual_date = date
                                save_prices(code, [{'date':date,'open':open_,'high':high,
                                                    'low':low,'close':close,'volume':int(vol),
                                                    'value':val,'change':chg,'change_pct':pct}])
                                count += 1
                        except Exception:
                            pass
                elif isinstance(resp, list):
                    # OpenAPI 格式
                    for s in resp:
                        code  = s.get('Code','').strip()
                        date  = twse_date_to_std(s.get('Date',''))
                        close = clean_num(s.get('ClosingPrice',''))
                        open_ = clean_num(s.get('OpeningPrice',''))
                        high  = clean_num(s.get('HighestPrice',''))
                        low   = clean_num(s.get('LowestPrice',''))
                        vol   = clean_num(s.get('TradeVolume',''))
                        val   = clean_num(s.get('TradeValue',''))
                        chg   = clean_num(s.get('Change',''))
                        pct   = round(chg / (close - chg) * 100, 2) if (close - chg) != 0 else 0
                        if code and close > 0:
                            if twse_actual_date is None:
                                twse_actual_date = date
                            save_prices(code, [{'date':date,'open':open_,'high':high,
                                                'low':low,'close':close,'volume':int(vol),
                                                'value':val,'change':chg,'change_pct':pct}])
                            count += 1
                else:
                    raise ValueError('未預期的回應格式')

            print(f'上市收盤價：{count} 筆（來源：{src_type}，實際交易日：{twse_actual_date}）')
            break   # 成功就不再嘗試備援

        except Exception as e:
            print(f'上市收盤失敗（{src_type}）：{e}，嘗試備援...')

    if count == 0:
        print('上市收盤價：所有來源均失敗')

    # 上櫃
    # 重要：TPEx API 沒有回傳日期欄位，必須沿用 TWSE 取得的實際交易日
    # 絕對不可使用 datetime.now() — 那會讓週末執行時產生錯誤日期的資料
    try:
        url = 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes'
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
        otc_count = 0

        # ⚠️ 2026-09-08 重寫（陷阱42）：舊版「強制沿用 TWSE 日期、完全不看 TPEx 自己的日期」
        # 會在「TPEx 比 TWSE 快」時造成**靜默資料汙染**——把較新的 TPEx 快照
        # 蓋上較舊的 TWSE 日期。實測 8/04、8/14、8/20、9/08 四天，
        # 上櫃約 970~979 檔與前一交易日「開高低收完全相同」（同期上市只有 0~6 檔），
        # 即整個上櫃市場被寫入重複資料。
        #
        # TPEx 這支 API 只回傳「當下快照」，沒有日期參數，所以正確做法是：
        #   1. 優先採用 TPEx 自己回傳的日期欄位（那才是這份資料真正的日期）
        #   2. 取不到欄位時，只在「TWSE 日期 == 今天」時才敢存
        #      （TWSE 已發布今日資料 ⇒ 今日已收盤 ⇒ TPEx 快照也是今日，兩者才對得起來）
        #   3. 其餘情況一律跳過，寧可少一天資料，也不要寫錯日期
        _today_std = datetime.now().strftime('%Y-%m-%d')

        def _tpex_api_date(rows):
            """從 TPEx 回傳資料裡找日期欄位，支援民國7碼/西元8碼/YYYY-MM-DD。"""
            if not rows:
                return None
            r0 = rows[0]
            for k in ('Date', 'date', 'TradingDate', 'DataDate'):
                v = str(r0.get(k, '') or '').strip().replace('/', '')
                if len(v) == 7 and v[0] == '1':
                    return f'{int(v[:3]) + 1911}-{v[3:5]}-{v[5:7]}'
                if len(v) == 8 and v[0] == '2':
                    return f'{v[:4]}-{v[4:6]}-{v[6:8]}'
                if len(v) == 10 and v[4] == '-':
                    return v
            return None

        _api_date = _tpex_api_date(data)
        otc_date = None
        if _api_date:
            otc_date = _api_date
            if twse_actual_date and _api_date != twse_actual_date:
                print(f'⚠️ 上櫃日期({_api_date}) 與上市日期({twse_actual_date}) 不同，'
                      f'依 TPEx 自身日期存檔（兩市場發布時間常有落差，非錯誤）')
        elif twse_actual_date == _today_std:
            otc_date = twse_actual_date
        else:
            print(f'上櫃收盤價：跳過——TPEx 無日期欄位，且上市資料日期({twse_actual_date})'
                  f'非今日({_today_std})，無法確認快照屬於哪一天（避免寫入錯誤日期）')

        if not otc_date:
            pass
        else:

            for s in data:
                code  = s.get('SecuritiesCompanyCode','').strip()
                close = clean_num(s.get('Close',''))
                open_ = clean_num(s.get('Open',''))
                high  = clean_num(s.get('High',''))
                low   = clean_num(s.get('Low',''))
                vol   = clean_num(s.get('TradeVolume',''))
                val   = clean_num(s.get('TradeValue',''))
                chg   = clean_num(s.get('Change',''))
                pct   = round(chg / (close - chg) * 100, 2) if (close - chg) != 0 else 0
                if code and close > 0:
                    save_prices(code, [{'date':otc_date,'open':open_,'high':high,
                                        'low':low,'close':close,'volume':int(vol),
                                        'value':val,'change':chg,'change_pct':pct}])
                    otc_count += 1
            print(f'上櫃收盤價：{otc_count} 筆（日期：{otc_date}）')
    except Exception as e:
        print(f'抓取上櫃收盤失敗：{e}')

    return twse_actual_date  # 回傳實際資料日期，None 表示失敗

# ── 抓基本面（PE / 殖利率 / PB）─────────
def fetch_fundamentals():
    """
    抓全市場基本面（PE / 殖利率 / PB）寫入 fundamentals 表。

    ⚠️ 2026-09-08 改用 www 版 BWIBBU_ALL（原本用 openapi 那支）——原因見陷阱44：
    openapi 版本**完全沒有日期欄位**，舊版只好用 `datetime.now()` 當日期存檔，
    但 BWIBBU 的報表實際上晚一個交易日，等於整張 fundamentals 表的日期都標晚一天
    （週末開 App 甚至會產生週六日的資料列）。改用 www 版才拿得到 title 裡的
    真實報表日期，而且**資料與日期出自同一個回應**，不跨來源借日期
    （跨來源借日期正是陷阱42 的錯法）。
    """
    from database import get_conn
    print('抓取基本面資料...')
    report_date, rows = _fetch_bwibbu_all()
    if not report_date or not rows:
        print('基本面資料：無法取得（或無法確定報表日期），本次不寫入')
        return False

    # 用「報表當日」的收盤價反推 EPS（近四季TTM估算）。
    # 一次撈出當日全市場收盤，取代舊版「每檔各查一次 get_prices」（1900+ 次 SQLite 查詢）。
    closes = {}
    try:
        conn = get_conn()
        for _c, _cl in conn.execute('SELECT code, close FROM prices WHERE date = ?', (report_date,)):
            closes[_c] = _cl
        conn.close()
    except Exception as e:
        print(f'  取 {report_date} 收盤價失敗：{e}')

    # 沒有當天收盤價就算不出每股獲利。以前會照樣寫 0 進去，讓全部上市股票的
    # 分數少算最多 7 分（陷阱59）。寧可這次不寫，分數先用上一次的資料。
    if len(closes) < 500:
        print(f'基本面資料：{report_date} 只有 {len(closes)} 檔收盤價，算不出每股獲利，本次不寫入')
        return False
    # 少數股票當天沒成交、沒有收盤價，用 10 天內最近一次的
    conn = get_conn()
    recent = {}
    for _c, _cl in conn.execute(
            "SELECT code, close FROM prices WHERE date < ? AND date >= date(?, '-10 days') "
            "AND close > 0 ORDER BY date", (report_date, report_date)):
        recent[_c] = _cl
    conn.close()

    count = 0
    for row in rows:
        pe    = row['pe'] or 0.0
        close = closes.get(row['code']) or recent.get(row['code'], 0) or 0
        eps   = round(close / pe, 2) if pe > 0 and close > 0 else 0.0
        save_fundamental(row['code'], report_date, eps, pe, row['pb'] or 0.0, row['dy'] or 0.0)
        count += 1
    print(f'基本面資料：{count} 筆（報表日期 {report_date}）')
    return True

# ── 抓三大法人 ───────────────────────────
def _fetch_t86_chips_for_date(date_str_yyyymmdd):
    """
    抓取指定日期（YYYYMMDD）的 T86 個股三大法人買賣超，存入 chips 表。
    回傳 (count, actual_date_std)；查無資料（假日/尚未發布）回傳 (0, None)。
    欄位對照見 fetch_chips() docstring。
    """
    url = f'https://www.twse.com.tw/rwd/zh/fund/T86?date={date_str_yyyymmdd}&selectType=ALLBUT0999&response=json'
    r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
    data = r.json()
    if data.get('stat') != 'OK':
        return 0, None

    raw_date = str(data.get('date', date_str_yyyymmdd)).strip()
    try:
        if len(raw_date) == 7 and raw_date[0] == '1':
            date_str = f'{int(raw_date[:3])+1911}-{raw_date[3:5]}-{raw_date[5:7]}'
        elif len(raw_date) == 8 and raw_date[0] == '2':
            date_str = f'{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}'
        else:
            date_str = f'{date_str_yyyymmdd[:4]}-{date_str_yyyymmdd[4:6]}-{date_str_yyyymmdd[6:8]}'
    except Exception:
        date_str = f'{date_str_yyyymmdd[:4]}-{date_str_yyyymmdd[4:6]}-{date_str_yyyymmdd[6:8]}'

    count = 0
    for row in data.get('data', []):
        try:
            code = row[0].strip()
            chips = {
                'foreign_buy':  round(clean_num(row[2]) / 1000),
                'foreign_sell': round(clean_num(row[3]) / 1000),
                'foreign_net':  round(clean_num(row[4]) / 1000),
                'trust_buy':    round(clean_num(row[8]) / 1000),
                'trust_sell':   round(clean_num(row[9]) / 1000),
                'trust_net':    round(clean_num(row[10]) / 1000),
                'dealer_buy':   round((clean_num(row[12]) + clean_num(row[15])) / 1000),
                'dealer_sell':  round((clean_num(row[13]) + clean_num(row[16])) / 1000),
                'dealer_net':   round(clean_num(row[11]) / 1000),
                'margin_balance': 0,
                'short_balance':  0,
            }
            save_chips(code, date_str, chips)
            count += 1
        except Exception:
            pass
    return count, date_str


def _refetch_chips_day(d):
    """重抓某一天的個股法人買賣，保留原本的融資融券。回傳抓到幾檔（沒抓到是 0，原資料不動）。"""
    from database import get_conn
    conn = get_conn()
    keep = conn.execute('SELECT margin_balance, short_balance, code, date FROM chips WHERE date=?', (d,)).fetchall()
    try:
        n, got = _fetch_t86_chips_for_date(d.replace('-', ''))
    except Exception as e:
        print(f'  法人買賣 {d} 重抓失敗：{type(e).__name__}')
        n, got = 0, None
    if n:
        with conn:
            conn.executemany('UPDATE chips SET margin_balance=?, short_balance=? WHERE code=? AND date=?', keep)
    conn.close()
    time.sleep(0.5)
    return n if got == d else 0


def _refill_zero_chip_days(days=320):
    """
    重抓「有資料、但法人買賣整天都是 0」的日子（陷阱61）。
    那是法人資料沒抓到、融資程式卻先建了一筆空白資料造成的；用「有沒有資料」檢查會以為已經抓過。
    重抓時保留原本的融資融券。回傳補好幾天。
    """
    from database import get_conn
    since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    conn = get_conn()
    bad = [r[0] for r in conn.execute(
        'SELECT date FROM chips WHERE date >= ? GROUP BY date HAVING COUNT(*) >= 300 '
        'AND SUM(foreign_net != 0 OR trust_net != 0) < COUNT(*) * 0.1 ORDER BY date', (since,))]
    conn.close()
    done = 0
    for d in bad:
        n = _refetch_chips_day(d)
        if n:
            done += 1
            print(f'  [補齊] {d} 的法人買賣原本整天是 0，已重抓 {n} 檔')
    return done


def fetch_chips():
    """
    抓取 T86 個股三大法人買賣超，存入 chips 表。
    欄位對照（與 fetch_t86() 相同，2026-07 修正）：
      [2][3][4]   外陸資 買進/賣出/買賣超（不含外資自營商）
      [5][6][7]   外資自營商 買進/賣出/買賣超
      [8][9][10]  投信 買進/賣出/買賣超
      [11]        自營商買賣超（合計）
      [12][13][14] 自營商 買進/賣出/買賣超（自行買賣）
      [15][16][17] 自營商 買進/賣出/買賣超（避險）
    單位為股，除以 1000 轉張。
    ⚠️ 舊版誤用 [11][12][13] 當投信、[5][6][7] 當自營商，
       導致 trust_net 實際存的是「自營商賣出股數」（永遠正值）、
       dealer_net 存的是「外資自營商買賣超」（多數為 0）。
    """
    print('抓取三大法人資料...')
    count = 0

    # ── 智慧補齊：先補上次更新到今天之間漏掉的交易日（2026-08新增）──
    try:
        # 之前抓過的最近兩天重抓一次，換成證交所晚上的最後版本（今天的在最後面抓）
        _today = datetime.now().strftime('%Y-%m-%d')
        for _d in _recheck_days('chips'):
            if _d != _today:
                _refetch_chips_day(_d)
        # 2026-09-09：同上，改用交易日日曆比對
        _missing = _missing_trading_days('chips')
        if _missing:
            print(f'三大法人：偵測到 {len(_missing)} 個可能漏掉的交易日，開始補齊...')
            _backfilled = 0
            for _d in _missing:
                try:
                    _c, _ad = _fetch_t86_chips_for_date(_d.replace('-', ''))
                    if _c > 0:
                        _backfilled += _c
                        print(f'  [補齊] {_d}：{_c} 筆')
                except Exception as _e:
                    print(f'  [補齊] {_d} 失敗：{_e}')
                time.sleep(0.5)
            if _backfilled:
                print(f'三大法人補齊完成：共 {_backfilled} 筆')
        _refill_zero_chip_days()
    except Exception as e:
        print(f'三大法人補齊漏掉交易日時發生錯誤（不影響今日抓取）：{e}')

    try:
        today = datetime.now().strftime('%Y%m%d')
        count, date_str = _fetch_t86_chips_for_date(today)

        if count > 0:
            print(f'三大法人：{count} 筆')
        else:
            # 今日資料未發布，嘗試抓前一個交易日（若上面的智慧補齊已經補過，這裡通常會是重複、無害的覆寫）
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
            count, date_str = _fetch_t86_chips_for_date(yesterday)
            if count > 0:
                print(f'三大法人（前一交易日）：{count} 筆')
            else:
                print('三大法人資料尚未發布')
    except Exception as e:
        print(f'抓取三大法人失敗：{e}')
            

# ── 抓大盤整體融資融券 ────────────────────
def _parse_market_margin_response(data, date_std_fb):
    """解析 MI_MARGN MS 回傳，回傳 (date_str, result_dict) 或 (None, None)"""
    def parse_date_tw(s, fallback):
        s = str(s).strip()
        try:
            if len(s) == 7 and s[0] == '1':
                return f'{int(s[:3])+1911}-{s[3:5]}-{s[5:7]}'
            if len(s) == 8 and s[0] == '2':
                return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
        except Exception:
            pass
        return fallback

    if data.get('stat') != 'OK':
        return None, None

    date_str = parse_date_tw(data.get('date', ''), date_std_fb)
    tables = data.get('tables', []) or []

    margin_lots = margin_buy = margin_sell = 0
    margin_amount = 0
    short_balance = short_buy = short_sell = 0

    for tbl in tables:
        for row in tbl.get('data', []):
            if not row:
                continue
            label = str(row[0]).strip()
            vals  = [clean_num(v) for v in row[1:]]
            if len(vals) < 5:
                continue
            try:
                if label == '融資(交易單位)':
                    margin_buy   = int(vals[0])
                    margin_sell  = int(vals[1])
                    margin_lots  = int(vals[4])
                elif '融資金額' in label:
                    margin_amount = int(vals[4])
                elif label == '融券(交易單位)':
                    short_sell    = int(vals[0])
                    short_buy     = int(vals[1])
                    short_balance = int(vals[4])
            except Exception:
                pass

    margin_balance = round(margin_amount / 100000) if margin_amount > 0 else margin_lots
    if margin_balance == 0 and short_balance == 0:
        return None, None

    return date_str, {
        'margin_balance': margin_balance,   # 億元（融資金額換算）
        'margin_buy':     margin_buy,       # 張
        'margin_sell':    margin_sell,      # 張
        'margin_lots':    margin_lots,      # 張（融資餘額，與 margin_buy/sell 同單位，供比例計算用）
        'short_balance':  short_balance,
        'short_buy':      short_buy,
        'short_sell':     short_sell,
    }


def fetch_market_margin_history(months=3):
    """補抓大盤融資融券歷史（逐交易日查詢，較慢）"""
    from database import save_market_margin, get_market_margin_last_date
    last = get_market_margin_last_date()
    today = datetime.now()
    start = today - timedelta(days=months * 31)
    cur = start
    count = 0
    print(f'補抓大盤融資融券歷史（{months} 個月）...')
    while cur.date() <= today.date():
        if cur.weekday() < 5:
            date_yyyymmdd = cur.strftime('%Y%m%d')
            date_std = cur.strftime('%Y-%m-%d')
            if last and date_std <= last:
                cur += timedelta(days=1)
                continue
            url = (f'https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN'
                   f'?date={date_yyyymmdd}&selectType=MS&response=json')
            try:
                r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
                d, result = _parse_market_margin_response(r.json(), date_std)
                if d and result:
                    save_market_margin(d, result)
                    count += 1
                time.sleep(0.4)
            except Exception as e:
                print(f'  {date_std} 失敗：{e}')
        cur += timedelta(days=1)
    print(f'大盤融資融券歷史補齊：{count} 筆')
    return count


def _parse_date_tw_generic(s, fallback):
    s = str(s).strip()
    try:
        if len(s) == 7 and s[0] == '1':
            return f'{int(s[:3])+1911}-{s[3:5]}-{s[5:7]}'
        if len(s) == 8 and s[0] == '2':
            return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
    except Exception:
        pass
    return fallback


def _fetch_market_margin_for_date(date_yyyymmdd, date_std_fb):
    """
    抓取指定日期的大盤融資融券彙總，成功寫入 DB 回傳實際日期字串，
    查無資料/解析失敗回傳 None（不拋例外，由呼叫端決定要不要繼續嘗試下一天）。
    """
    from database import save_market_margin
    url = (f'https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN'
           f'?date={date_yyyymmdd}&selectType=MS&response=json')
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
    except Exception as e:
        print(f'大盤融資融券請求失敗（{date_yyyymmdd}）：{e}')
        return None

    if data.get('stat') != 'OK':
        return None

    date_str = _parse_date_tw_generic(data.get('date', ''), date_std_fb)

    tables = data.get('tables', []) or []
    if not tables and data.get('data'):
        tables = [data]

    # API 欄位：['項目','買進','賣出','現金(券)償還','前日餘額','今日餘額']
    # vals 索引：  0      1      2        3            4         5  （row[1:]）
    margin_lots = margin_buy = margin_sell = 0   # 融資（張）
    margin_amount = 0                             # 融資金額（千元）
    short_balance = short_buy = short_sell = 0   # 融券（張）

    for tbl in tables:
        for row in tbl.get('data', []):
            if not row:
                continue
            label = str(row[0]).strip()
            vals  = [clean_num(v) for v in row[1:]]
            if len(vals) < 5:
                continue
            try:
                if label == '融資(交易單位)':
                    margin_buy   = int(vals[0])
                    margin_sell  = int(vals[1])
                    margin_lots  = int(vals[4])   # 今日餘額（張）
                elif '融資金額' in label:
                    margin_amount = int(vals[4])  # 今日餘額（千元）
                elif label == '融券(交易單位)':
                    short_sell    = int(vals[0])
                    short_buy     = int(vals[1])
                    short_balance = int(vals[4])  # 今日餘額（張）
            except Exception:
                pass

    # margin_balance 儲存為億元（整數），融資金額仟元 ÷ 100000
    margin_balance = round(margin_amount / 100000) if margin_amount > 0 else margin_lots

    if margin_balance > 0 or short_balance > 0:
        save_market_margin(date_str, {
            'margin_balance': margin_balance,   # 億元
            'margin_buy':     margin_buy,       # 張
            'margin_sell':    margin_sell,       # 張
            'margin_lots':    margin_lots,      # 張（融資餘額，供比例計算，勿與 margin_balance 億元混用）
            'short_balance':  short_balance,    # 張
            'short_buy':      short_buy,        # 張
            'short_sell':     short_sell,       # 張
        })
        return date_str
    return None


def fetch_market_margin():
    """
    抓取全市場融資融券彙總資料（MI_MARGN selectType=MS）。
    儲存到 market_margin 表。
    """
    from database import get_market_margin_last_date, get_latest_price_date

    twse_date = get_latest_price_date('2330') or datetime.now().strftime('%Y-%m-%d')
    last = get_market_margin_last_date()
    if last and last >= twse_date:
        print(f'大盤融資融券已是最新（{last}），略過')
        return

    # 若歷史資料不足 60 筆，先補抓歷史
    from database import get_market_margin
    existing = get_market_margin(days=5)
    if len(existing) < 3:
        fetch_market_margin_history(months=3)
        return

    # ── 智慧補齊：先補上次更新到今天之間漏掉的交易日（2026-08新增）──
    _missing = _missing_trading_days('market_margin')   # 2026-09-09：改用交易日日曆比對
    if _missing:
        print(f'大盤融資融券：偵測到 {len(_missing)} 個可能漏掉的交易日，開始補齊...')
        for _d in _missing:
            _ad = _fetch_market_margin_for_date(_d.replace('-', ''), _d)
            if _ad:
                print(f'  [補齊] {_ad} 完成')
            time.sleep(0.5)

    # 最多往前找 5 天（處理「今天尚未發布」的情況，只取最新一天即可，
    # 更早的缺口已經由上面的智慧補齊處理過了）
    for days_back in range(0, 6):
        try_d = (datetime.now() - timedelta(days=days_back))
        if try_d.weekday() >= 5:
            continue
        date_yyyymmdd = try_d.strftime('%Y%m%d')
        date_std_fb   = try_d.strftime('%Y-%m-%d')

        _cur_last = get_market_margin_last_date()
        if _cur_last and date_std_fb <= _cur_last:
            print(f'大盤融資融券已有 {date_std_fb}，略過')
            return

        date_str = _fetch_market_margin_for_date(date_yyyymmdd, date_std_fb)
        if date_str:
            print(f'大盤融資融券儲存完成（{date_str}）')
            return
        else:
            print(f'大盤融資融券無法解析（{date_yyyymmdd}），嘗試前一天...')

    print('大盤融資融券：所有日期均無資料')


# ── 抓融資融券 ───────────────────────────
def fetch_margin():
    print('抓取融資融券資料...')
    count = 0
    try:
        today = datetime.now().strftime('%Y%m%d')
        url = f'https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={today}&selectType=ALL&response=json'
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
        date_str = datetime.now().strftime('%Y-%m-%d')

        # ── 找融資融券彙總表，同時取得 API 回傳的實際交易日期 ──
        def parse_date_tw(date_tw, fallback):
            try:
                s = str(date_tw).strip()
                if len(s) == 7 and s[0] == '1':   # 民國年 1YYMMDD
                    return f'{int(s[:3])+1911}-{s[3:5]}-{s[5:7]}'
                if len(s) == 8 and s[0] == '2':   # 西元年 YYYYMMDD
                    return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
            except Exception:
                pass
            return fallback

        tables = data.get('tables', [])
        margin_table = None
        for t in tables:
            if '融資融券彙總' in t.get('title', ''):
                margin_table = t
                # 修正：從 API 回傳的實際日期更新 date_str（避免週末日期錯誤）
                date_str = parse_date_tw(
                    data.get('date', today),
                    datetime.now().strftime('%Y-%m-%d')
                )
                break

        if not margin_table:
            # 往前最多找 5 天（應對連假）
            for days_back in range(1, 6):
                prev = (datetime.now() - timedelta(days=days_back)).strftime('%Y%m%d')
                prev_std = (datetime.now() - timedelta(days=days_back)).strftime('%Y-%m-%d')
                url2 = f'https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={prev}&selectType=ALL&response=json'
                try:
                    r2 = requests.get(url2, headers=HEADERS, timeout=15, verify=False)
                    data2 = r2.json()
                    for t in data2.get('tables', []):
                        if '融資融券彙總' in t.get('title', ''):
                            margin_table = t
                            date_str = parse_date_tw(data2.get('date', prev), prev_std)
                            break
                    if margin_table:
                        print(f'融資融券：使用 {date_str} 的資料')
                        break
                    time.sleep(0.3)
                except Exception:
                    pass

        if margin_table:
            conn_db = __import__('database').get_conn()
            c = conn_db.cursor()
            for row in margin_table.get('data', []):
                try:
                    code   = row[0].strip()
                    margin = clean_num(row[6])   # 融資今日餘額
                    short  = clean_num(row[12])  # 融券今日餘額
                    # 先嘗試更新已有的行
                    c.execute('''
                        UPDATE chips SET margin_balance=?, short_balance=?
                        WHERE code=? AND date=?
                    ''', (margin, short, code, date_str))
                    # 若那天還沒有 chips 資料，就新增一行（僅記錄融資融券）
                    if c.rowcount == 0:
                        c.execute('''
                            INSERT OR IGNORE INTO chips
                            (code, date, foreign_buy, foreign_sell, foreign_net,
                             trust_buy, trust_sell, trust_net,
                             dealer_buy, dealer_sell, dealer_net,
                             margin_balance, short_balance)
                            VALUES (?, ?, 0, 0, 0, 0, 0, 0, 0, 0, 0, ?, ?)
                        ''', (code, date_str, margin, short))
                    count += 1
                except:
                    pass
            conn_db.commit()
            conn_db.close()
            print(f'融資融券：{count} 筆（日期：{date_str}）')
        else:
            print('融資融券資料尚未發布')
    except Exception as e:
        print(f'抓取融資融券失敗：{e}')

# ── 回填歷史融資融券資料 ─────────────────
def fetch_margin_history(max_dates=30):
    """
    找出 chips 表中融資融券全部為 0 的歷史日期，
    逐日向 MI_MARGN 補抓，最多回填 max_dates 個交易日。
    每次 fetch_all() 呼叫，會漸進補齊歷史資料。
    """
    from database import get_conn as _gc
    conn = _gc()
    # 找出「全部 margin_balance=0」的日期（代表該日從未回填過）
    rows = conn.execute('''
        SELECT date FROM chips
        GROUP BY date
        HAVING SUM(margin_balance) = 0
        ORDER BY date DESC
        LIMIT ?
    ''', (max_dates,)).fetchall()
    conn.close()

    dates_to_fill = [r[0] for r in rows if r[0]]
    if not dates_to_fill:
        print('融資融券歷史：無需回填')
        return

    print(f'融資融券歷史：回填 {len(dates_to_fill)} 個交易日...')
    filled = 0
    conn = _gc()
    c = conn.cursor()

    def parse_date_tw(s, fallback):
        try:
            s = str(s).strip()
            if len(s) == 7 and s[0] == '1':
                return f'{int(s[:3])+1911}-{s[3:5]}-{s[5:7]}'
            if len(s) == 8 and s[0] == '2':
                return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
        except Exception:
            pass
        return fallback

    for date_std in dates_to_fill:
        date_str = date_std.replace('-', '')
        url = (f'https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN'
               f'?date={date_str}&selectType=ALL&response=json')
        try:
            r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
            data = r.json()
            if data.get('stat') != 'OK':
                time.sleep(0.3)
                continue
            # 確認實際交易日期
            actual_date = parse_date_tw(data.get('date', date_str), date_std)
            if actual_date != date_std:
                time.sleep(0.3)
                continue  # 假日回傳前一交易日資料，跳過
            margin_table = None
            for t in data.get('tables', []):
                if '融資融券彙總' in t.get('title', ''):
                    margin_table = t
                    break
            if not margin_table:
                time.sleep(0.3)
                continue
            for row in margin_table.get('data', []):
                try:
                    code   = str(row[0]).strip()
                    margin = clean_num(row[6])
                    short  = clean_num(row[12])
                    c.execute('''
                        UPDATE chips SET margin_balance=?, short_balance=?
                        WHERE code=? AND date=?
                    ''', (margin, short, code, actual_date))
                except Exception:
                    pass
            conn.commit()
            filled += 1
            print(f'  回填 {actual_date} 完成')
            time.sleep(0.5)
        except Exception as e:
            print(f'  回填 {date_std} 失敗：{e}')
            time.sleep(0.3)

    conn.close()
    print(f'融資融券歷史回填完成：{filled} 個交易日')

# ── 抓個股歷史資料（補齊歷史）───────────
def fetch_history(code, months=3):
    print(f'抓取 {code} 歷史資料...')
    all_rows = []
    today = datetime.now()

    for i in range(months - 1, -1, -1):
        d = datetime(today.year, today.month, 1) - timedelta(days=i*30)
        date_str = d.strftime('%Y%m%d')
        try:
            url = f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date={date_str}&stockNo={code}&response=json'
            r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
            data = r.json()
            if data.get('stat') == 'OK':
                for row in data.get('data', []):
                    try:
                        date  = twse_date_to_std(row[0])
                        vol   = clean_num(row[1])
                        val   = clean_num(row[2])
                        open_ = clean_num(row[3])
                        high  = clean_num(row[4])
                        low   = clean_num(row[5])
                        close = clean_num(row[6])
                        chg   = clean_num(row[7])
                        pct   = round(chg / (close - chg) * 100, 2) if (close - chg) != 0 else 0
                        if close > 0:
                            all_rows.append({
                                'date':date,'open':open_,'high':high,
                                'low':low,'close':close,'volume':int(vol),
                                'value':val,'change':chg,'change_pct':pct
                            })
                    except:
                        pass
            time.sleep(0.5)
        except Exception as e:
            print(f'抓取歷史失敗 {code} {date_str}：{e}')

    if all_rows:
        save_prices(code, all_rows)
        print(f'{code} 歷史資料：{len(all_rows)} 筆')
    return all_rows


def fetch_history_tpex(code, months=15):
    """補抓上櫃（TPEx）個股歷史價格，使用 yfinance（代碼格式：XXXX.TWO）"""
    print(f'抓取上櫃 {code} 歷史資料（yfinance）...')
    try:
        import yfinance as yf
        ticker = yf.Ticker(f'{code}.TWO')
        period = f'{min(months, 24)}mo'
        hist = ticker.history(period=period)
        if hist.empty:
            print(f'{code} yfinance 無資料')
            return []
        # ⚠️ 2026-09-01 修正（陷阱35 主要來源）：
        # 舊版把 change / change_pct 直接寫死為 0，導致所有走過上櫃歷史回補的股票
        # 漲跌幅全部歸零（全表約 4.7%、涵蓋 1,496 檔）。
        # 改為用相鄰收盤價計算；第一筆沒有前一日可比，才留 0。
        all_rows = []
        _prev = None
        for ts, row in hist.iterrows():
            try:
                date_str = ts.strftime('%Y-%m-%d')
                close = round(float(row['Close']), 2)
                open_ = round(float(row['Open']),  2)
                high  = round(float(row['High']),  2)
                low   = round(float(row['Low']),   2)
                vol   = int(row['Volume'] / 1000)  # 股→張
                if close > 0:
                    chg = round(close - _prev, 2) if _prev else 0
                    pct = round(chg / _prev * 100, 2) if _prev else 0
                    all_rows.append({
                        'date': date_str, 'open': open_, 'high': high,
                        'low': low, 'close': close, 'volume': vol,
                        'value': 0, 'change': chg, 'change_pct': pct
                    })
                    _prev = close
            except Exception:
                pass
        if all_rows:
            save_prices(code, all_rows)
            print(f'{code} 上櫃歷史資料：{len(all_rows)} 筆')
        return all_rows
    except ImportError:
        print('yfinance 未安裝，請執行：pip install yfinance')
        return []
    except Exception as e:
        print(f'{code} yfinance 失敗：{e}')
        return []


def fetch_history_auto(code, months=15):
    """自動判斷上市/上櫃，呼叫對應的歷史補抓函數"""
    from database import get_conn
    conn = get_conn()
    row = conn.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone()
    conn.close()
    market = row[0] if row else 'TWSE'
    if market == 'TPEx':
        return fetch_history_tpex(code, months=months)
    else:
        return fetch_history(code, months=months)


def _parse_tpex_pe(data):
    """
    解析櫃買中心的本益比資料，回傳 (報表日期, {代號: (本益比, 淨值比, 殖利率)})。
    日期取不到回傳 None。

    🚨 2026-12-23（陷阱59）：這支 API 的 7 個欄位是
      Date, SecuritiesCompanyCode, CompanyName, PriceEarningRatio,
      DividendPerShare, YieldRatio, PriceBookRatio
    舊版讀的是 PerRatio／PbRatio／DividendYield——**這三個名字根本不存在**，
    而找不到欄位時會靜靜變成 0 ⇒ 上櫃股票的本益比、淨值比、殖利率從 2026-05 起全部是 0。
    沒有本益比（虧損）的公司會回 'N/A'，clean_num 會轉成 0，這是對的。
    """
    import re as _re
    out, date_std = {}, None
    for s in data or []:
        code = str(s.get('SecuritiesCompanyCode') or '').strip()
        if not code:
            continue
        if date_std is None:
            d = twse_date_to_std(s.get('Date') or '')
            if _re.fullmatch(r'20\d\d-\d\d-\d\d', str(d or '')):
                date_std = d
        out[code] = (clean_num(s.get('PriceEarningRatio')),
                     clean_num(s.get('PriceBookRatio')),
                     clean_num(s.get('YieldRatio')))
    return date_std, out


def fetch_fundamentals_tpex_all():
    """
    從櫃買中心 OpenAPI 一次抓全部上櫃股的本益比／淨值比／殖利率。
    API: https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis
    成功回傳 True；抓不到或內容不對回傳 False，**而且不寫入任何資料**。

    只有最新一份、不能查歷史。日期用資料自己的 Date，不用「今天」：
    下午更新時常常還是前一個交易日的報表。
    """
    print('抓取上櫃基本面（批次）...')
    url = 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis'
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        if r.status_code != 200 or not r.text.strip():
            print(f'上櫃基本面 API 無回應（status={r.status_code}）')
            return False
        data = r.json()
    except Exception as e:
        print(f'上櫃基本面批次抓取失敗：{e}')
        return False

    report_date, tpex_map = _parse_tpex_pe(data)
    n_pe = sum(1 for v in tpex_map.values() if v[0] > 0)
    n_pb = sum(1 for v in tpex_map.values() if v[1] > 0)
    if not report_date or n_pe < 100 or n_pb < 100:
        # 欄位改名時會走到這裡。寫 0 進去會讓分數一直錯又看不出來，所以不寫
        print(f'🚨 上櫃基本面：內容不對，本次不寫入（日期 {report_date}、'
              f'有本益比 {n_pe} 檔、有淨值比 {n_pb} 檔）')
        if data:
            print(f'   收到的第一筆：{data[0]}')
        return False

    from database import get_conn as _gc, save_fundamental as _sf
    conn = _gc()
    tpex_codes = [r[0] for r in conn.execute("SELECT code FROM stocks WHERE market='TPEx'")]
    # 報表當天的收盤價；那天沒成交就用 10 天內最近一次的
    closes = {}
    for c, cl in conn.execute(
            "SELECT code, close FROM prices WHERE date <= ? AND date >= date(?, '-10 days') "
            "AND close > 0 ORDER BY date", (report_date, report_date)):
        closes[c] = cl
    conn.close()

    count = 0
    for code in tpex_codes:
        if code not in tpex_map:
            continue
        pe, pb, div = tpex_map[code]
        close = closes.get(code, 0)
        eps = round(close / pe, 2) if pe > 0 and close > 0 else 0.0
        _sf(code, report_date, eps, pe, pb, div)
        count += 1
    print(f'上櫃基本面（批次）：更新 {count} 筆（報表日期 {report_date}，有本益比 {n_pe} 檔）')
    return True


def fetch_fundamentals_tpex(code):
    """
    用 yfinance 抓取上櫃個股基本面（PE、PB、殖利率）。
    yfinance ticker.info 包含 trailingPE、priceToBook、trailingAnnualDividendYield 等欄位。
    """
    print(f'抓取上櫃 {code} 基本面（yfinance）...')
    try:
        import yfinance as yf
        ticker = yf.Ticker(f'{code}.TWO')
        info = ticker.info
        if not info or info.get('regularMarketPrice') is None:
            print(f'{code} yfinance info 無資料')
            return

        pe  = info.get('trailingPE') or info.get('forwardPE') or 0.0
        pb  = info.get('priceToBook') or 0.0
        div = (info.get('trailingAnnualDividendYield') or 0.0) * 100  # 轉成百分比

        # EPS 從收盤價 ÷ PE 反推（近四季TTM）
        close = info.get('regularMarketPrice') or info.get('currentPrice') or 0.0
        eps = round(close / pe, 2) if pe and pe > 0 and close > 0 else 0.0

        # yfinance 的 info 沒有回傳資料日期，只能用當下時間推。至少把週末往回收到週五，
        # 避免產生「週六/週日」這種不存在的交易日資料列（舊版直接用 datetime.now()，
        # 週末開 App 就會寫出週末列——見陷阱44 的說明）。
        _d = datetime.now()
        while _d.weekday() >= 5:
            _d -= timedelta(days=1)
        save_fundamental(code, _d.strftime('%Y-%m-%d'), eps, pe, pb, div)
        print(f'{code} 基本面：EPS={eps}, PE={pe}, PB={pb}, 殖利率={div:.2f}%')
    except ImportError:
        print('yfinance 未安裝，請執行：pip install yfinance')
    except Exception as e:
        print(f'{code} yfinance 基本面失敗：{e}')


def fetch_fundamentals_auto(code):
    """自動判斷上市/上櫃，抓取對應的基本面資料"""
    from database import get_conn
    conn = get_conn()
    row = conn.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone()
    conn.close()
    market = row[0] if row else 'TWSE'
    if market == 'TPEx':
        fetch_fundamentals_tpex(code)
    else:
        # TWSE 基本面由全市場 fetch_fundamentals() 統一抓，這裡只做單股補抓
        fetch_fundamentals_tpex(code)  # 上市也可用 yfinance 補抓單股


# ── 每日完整更新流程 ─────────────────────
# ── 抓外資持股比率 ───────────────────────
def fetch_ownership():
    """從 TWSE MI_QFIIS 抓取全市場外資持股比率（每日更新）"""
    print('抓取外資持股比率...')
    count = 0
    try:
        url = ('https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS'
               '?response=json&selectType=ALLBUT0999')
        r    = requests.get(url, headers=HEADERS, timeout=20, verify=False)
        resp = r.json()

        if resp.get('stat') != 'OK':
            print(f'外資持股比率：API 回傳非 OK（{resp.get("stat")}）')
            return

        raw_date = resp.get('date', '')          # e.g. "20260525"
        date     = twse_date_to_std(raw_date)    # → "2026-05-25"
        rows     = resp.get('data', [])
        # fields: 證券代號(0), 證券名稱(1), ISIN(2), 發行股數(3),
        #         尚可投資股數(4), 全體持有股數(5), 尚可投資比率(6),
        #         全體外資持股比率(7), ...
        from database import save_ownership
        for row in rows:
            try:
                code        = str(row[0]).strip()
                foreign_pct = float(row[7])          # 全體外資及陸資持股比率
                if code:
                    save_ownership(code, foreign_pct, date)
                    count += 1
            except (ValueError, IndexError):
                pass
        print(f'外資持股比率：{count} 筆（日期：{date}）')
    except Exception as e:
        print(f'抓取外資持股比率失敗：{e}')


def fetch_dram_spot():
    """
    從 TrendForce DRAM Spot Price 頁面抓取 DDR4 16Gb (2Gx8) 3200 的當日現貨均價。
    頁面為 SSR（server-side rendering），無需登入即可取得當日數字。
    同時嘗試抓取合約價（最新一期，如有）。
    回傳 (spot_price, spot_chg_pct) 或 (None, None)。
    """
    from database import save_dram_price, get_dram_price_last_date
    import re

    today = datetime.now().strftime('%Y-%m-%d')
    last  = get_dram_price_last_date()
    if last == today:
        print(f'DRAM 現貨價：今日已更新（{today}），略過')
        return today, None, None

    print('抓取 DDR4 16Gb 現貨價（TrendForce）...')
    try:
        url = 'https://www.trendforce.com/price/dram/dram_spot'
        r = requests.get(url, headers=HEADERS, timeout=25, verify=False)
        text = r.text

        # ── 解析現貨均價 ────────────────────
        # 找 "DDR4 16Gb (2Gx8) 3200" 到下一個 DDR/</tr 之間的文字
        m_row = re.search(
            r'DDR4 16Gb \(2Gx8\) 3200(.*?)(?:DDR[345]|</tr>|</tbody)',
            text, re.DOTALL | re.IGNORECASE
        )
        if not m_row:
            print('DRAM 現貨價：找不到 DDR4 16Gb (2Gx8) 3200 列')
            return None, None, None

        row_text = m_row.group(1)

        # 提取所有帶小數的數字（欄位順序：High, Low, S_High, S_Low, S_Avg）
        nums = re.findall(r'\b(\d+\.\d+)\b', row_text)
        if len(nums) < 5:
            # 若不夠 5 個，退一步：找所有 >5 的數（排除百分比的小數）
            nums = [n for n in nums if float(n) > 5]
        if not nums:
            print('DRAM 現貨價：無法從列文字提取數字')
            return None, None, None

        # Session Average = 第 5 個數（index 4），若不足就取最後一個
        spot_price = float(nums[4]) if len(nums) >= 5 else float(nums[-1])

        # 漲跌幅（%）：找帶方向的 % 值
        m_chg = re.search(r'([▲▼\+\-—])\s*([\d\.]+)\s*%', row_text)
        if m_chg:
            direction = m_chg.group(1)
            val       = float(m_chg.group(2))
            spot_chg_pct = -val if direction == '▼' else val
        else:
            spot_chg_pct = 0.0

        # ── 合約價（同頁下方合約表格，DDR4 16Gb 2Gx8）───
        # 合約表格的 "DDR4 16Gb 2Gx8" 與 spot 表格的 "(2Gx8)" 不同
        m_contract_row = re.search(
            r'DDR4 16Gb 2Gx8(.*?)(?:DDR4|DDR5|DDR3|</tr>|</tbody)',
            text, re.DOTALL | re.IGNORECASE
        )
        contract_price = None
        if m_contract_row:
            c_nums = re.findall(r'\b(\d+\.\d+)\b', m_contract_row.group(1))
            # 合約表格欄位：Session High, Session Low, Session Average
            if len(c_nums) >= 3:
                contract_price = float(c_nums[2])  # Session Average
            elif c_nums:
                contract_price = float(c_nums[-1])

        save_dram_price(today, spot_price, spot_chg_pct, contract_price)
        print(f'DDR4 16Gb 現貨價：${spot_price:.3f}（{spot_chg_pct:+.2f}%）'
              + (f'  合約價：${contract_price:.2f}' if contract_price else ''))
        return today, spot_price, spot_chg_pct

    except Exception as e:
        print(f'DRAM 現貨價抓取失敗：{e}')
        return None, None, None


def fetch_quarterly_financials(code: str, years: int = 4) -> int:
    """
    抓取個股季度財報（毛利率、EPS 等）並存入 DB。
    資料來源優先順序：
      1. FinMind API（TaiwanStockFinancialStatements）— 台股最準確
      2. yfinance quarterly_income_stmt — 備援

    回傳成功存入的季數。
    """
    from database import save_quarterly_financials, get_quarterly_financials_last_period
    from datetime import datetime, timedelta

    start_date = (datetime.now() - timedelta(days=years * 365)).strftime('%Y-%m-%d')
    saved = 0

    # ── 方法 1：FinMind API ──────────────
    try:
        from config import GITHUB_TOKEN  # 取 config 路徑
        import importlib, sys
        # 讀取 FINMIND_TOKEN
        _token = ''
        try:
            _cfg_local = importlib.import_module('config_local')
            _token = getattr(_cfg_local, 'FINMIND_TOKEN', '')
        except ImportError:
            pass

        if _token:
            # TaiwanStockFinancialStatements：季度損益科目
            url = ('https://api.finmindtrade.com/api/v4/data'
                   f'?dataset=TaiwanStockFinancialStatements'
                   f'&data_id={code}'
                   f'&start_date={start_date}'
                   f'&token={_token}')
            r = requests.get(url, timeout=20)
            data = r.json()
            if data.get('status') == 200:
                records = data.get('data', [])
                # 整理成 {(date, season): {type: value}}
                quarterly = {}
                for rec in records:
                    key  = (rec['date'][:7], rec.get('type', ''))  # '2026-03', 'GrossProfit'
                    period = _finmind_date_to_period(rec['date'])
                    quarterly.setdefault(period, {})[rec['type']] = float(rec.get('value', 0) or 0)

                for period, fields in quarterly.items():
                    rev  = fields.get('Revenue', 0) or fields.get('OperatingRevenue', 0)
                    gp   = fields.get('GrossProfit', 0)
                    oi   = fields.get('OperatingIncome', 0)
                    ni   = fields.get('NetIncome', 0) or fields.get('EPS', 0)
                    if rev and gp:
                        gm = round(gp / rev * 100, 2)
                        save_quarterly_financials(code, period, rev, gp, gm, oi, ni)
                        saved += 1

                if saved > 0:
                    print(f'季度財報（FinMind）：{code} 存入 {saved} 季')
                    return saved
    except Exception as e:
        print(f'季度財報 FinMind 失敗：{e}，改用 yfinance')

    # ── 方法 2：yfinance ────────────────
    try:
        import yfinance as yf
        suffix = '.TW' if _is_twse(code) else '.TWO'
        tk = yf.Ticker(f'{code}{suffix}')

        qf = tk.quarterly_income_stmt
        if qf is None or qf.empty:
            print(f'季度財報 yfinance：{code} 無資料')
            return 0

        # 找欄位（yfinance 版本不同欄位名不同）
        def _find_row(df, *candidates):
            for c in candidates:
                for idx in df.index:
                    if c.lower() in str(idx).lower():
                        return idx
            return None

        rev_row = _find_row(qf, 'Total Revenue', 'Operating Revenue', 'Revenue')
        gp_row  = _find_row(qf, 'Gross Profit', 'GrossProfit')
        oi_row  = _find_row(qf, 'Operating Income', 'EBIT')
        ni_row  = _find_row(qf, 'Net Income', 'Net Income Common Stockholders')

        import math as _math
        for col in qf.columns:
            try:
                rev = float(qf.loc[rev_row, col]) if rev_row else 0
                gp  = float(qf.loc[gp_row,  col]) if gp_row  else 0
                oi  = float(qf.loc[oi_row,  col]) if oi_row  else 0
                ni  = float(qf.loc[ni_row,  col]) if ni_row  else 0
                # NaN guard：yfinance 未釋出季度的欄位常為 NaN，
                # NaN 在 Python 是 truthy 但存入 SQLite 變 NULL，會覆蓋原本正確資料
                if (rev and gp
                        and not _math.isnan(rev) and not _math.isnan(gp)
                        and rev > 0 and gp > 0):
                    period = _yf_date_to_period(col)
                    gm     = round(gp / rev * 100, 2)
                    if not _math.isnan(gm) and 0 < gm < 100:
                        save_quarterly_financials(code, period, rev, gp, gm, oi, ni)
                        saved += 1
            except Exception:
                continue

        print(f'季度財報（yfinance）：{code} 存入 {saved} 季')
    except Exception as e:
        print(f'季度財報 yfinance 失敗：{e}')

    return saved


def _finmind_date_to_period(date_str: str) -> str:
    """'2026-03-31' → '2026Q1'"""
    try:
        y, m = int(date_str[:4]), int(date_str[5:7])
        q = (m - 1) // 3 + 1
        return f'{y}Q{q}'
    except Exception:
        return date_str[:7]


def _yf_date_to_period(ts) -> str:
    """pandas Timestamp / datetime → '2026Q1'"""
    try:
        import pandas as pd
        dt = pd.Timestamp(ts)
        q  = (dt.month - 1) // 3 + 1
        return f'{dt.year}Q{q}'
    except Exception:
        return str(ts)[:7]


def _is_twse(code: str) -> bool:
    """簡單判斷上市/上櫃（不完整，主要用於拼 yfinance suffix）"""
    from database import get_conn
    conn = get_conn()
    row = conn.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone()
    conn.close()
    if row:
        return row[0] == 'TWSE'
    # 無資料時依代號長度猜測（4碼通常上市）
    return len(code) == 4


def fetch_foxconn_earnings(force: bool = False) -> dict | None:
    """
    從 BigGo 財經爬取鴻海（2317）最新法說會摘要，
    自動提取 AI Server 占比估算值 與 毛利率，存入 DB。

    回傳 dict：{period, ai_server_pct, gross_margin, call_date, source_url} 或 None。
    每個 session 只抓一次（force=True 強制重抓）。
    """
    import re
    from database import save_segment_revenue, save_quarterly_financials
    from database import get_quarterly_financials, get_segment_revenue

    # ── 中文數字對照 ──
    CN_NUM = {'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}

    def cn_to_pct(text: str) -> float | None:
        """
        '五成' → 50.0, '五成三' → 53.0, '近五成' → 49.0, '逼近五成' → 49.0
        '突破五成' → 50.0（保守取 50）
        """
        m = re.search(r'([近逼接約]?)([零一二三四五六七八九十]+)成([零一二三四五六七八九]?)', text)
        if not m:
            return None
        prefix  = m.group(1)       # 近/逼/接/約
        base    = m.group(2)       # 主數字
        decimal = m.group(3)       # 小數（'三' → 3）
        base_val = sum(CN_NUM.get(c, 0) for c in base) * 10
        dec_val  = CN_NUM.get(decimal, 0) if decimal else 0
        pct = float(base_val + dec_val)
        if prefix in ('近', '逼', '接'):
            pct = max(pct - 1, 0)   # '近五成' → 49%
        return pct

    def parse_pct(text: str) -> float | None:
        """先找 XX.X%，再找中文成數"""
        m = re.search(r'(\d+\.?\d*)\s*%', text)
        if m:
            return float(m.group(1))
        return cn_to_pct(text)

    def biggo_date_to_period(date_str: str) -> str:
        """'2026-05-14' → '2026Q2'（依法說會公告季度判斷）"""
        try:
            y, m, _ = date_str.split('-')
            y, m = int(y), int(m)
            # 法說會時間通常落後一季：2月=Q4, 5月=Q1, 8月=Q2, 11月=Q3
            quarter_map = {(2,'Q4',-1): None}  # 處理跨年
            if m <= 3:   return f'{y-1}Q4'
            elif m <= 6: return f'{y}Q1'
            elif m <= 9: return f'{y}Q2'
            else:        return f'{y}Q3'
        except Exception:
            return ''

    print('抓取鴻海法說會資料（BigGo）...')

    # ── Step 1：找最新法說會日期 ──────────────
    listing_url = 'https://finance.biggo.com.tw/quote/2317.TW/earnings-call'
    try:
        r = requests.get(listing_url, headers={**HEADERS, 'Accept-Language': 'zh-TW'}, timeout=20)
        call_dates = re.findall(r'TW_2317\.TW_(\d{4}-\d{2}-\d{2})', r.text)
        if not call_dates:
            # 備援：尋找一般日期格式
            call_dates = re.findall(r'(\d{4}-\d{2}-\d{2})', r.text)
        call_dates = sorted(set(call_dates), reverse=True)
        if not call_dates:
            print('鴻海法說會：找不到日期列表')
            return None
        latest_date = call_dates[0]
    except Exception as e:
        print(f'鴻海法說會列表抓取失敗：{e}')
        return None

    period = biggo_date_to_period(latest_date)
    if not period:
        print(f'鴻海法說會：無法判斷季度（日期：{latest_date}）')
        return None

    # ── Step 2：確認是否已有此季資料（除非 force）──
    if not force:
        existing_seg = get_segment_revenue('2317', 'ai_server', quarters=1)
        if existing_seg and existing_seg[-1]['period'] == period:
            print(f'鴻海法說會：{period} 已有資料，略過')
            return {'period': period, 'cached': True}

    # ── Step 3：抓法說會摘要頁 ──────────────
    source_url = f'https://finance.biggo.com.tw/news/TW_2317.TW_{latest_date}'
    try:
        r2 = requests.get(source_url, headers={**HEADERS, 'Accept-Language': 'zh-TW'}, timeout=25)
        if r2.status_code != 200:
            print(f'鴻海法說會摘要：HTTP {r2.status_code}')
            return None
        html = r2.text
    except Exception as e:
        print(f'鴻海法說會摘要抓取失敗：{e}')
        return None

    # ── Step 4：提取 AI Server 占比 ──────────
    ai_pct = None

    # 優先：找帶有 % 的精確數字（如表格中 "51.2%"）
    for pattern in [
        r'AI\s*伺服器[^。！\n]{0,50}?(\d+\.?\d+)\s*%',
        r'AI\s*server[^。！\n]{0,50}?(\d+\.?\d+)\s*%',
    ]:
        m = re.search(pattern, html, re.IGNORECASE)
        if m:
            ai_pct = float(m.group(1))
            break

    # 備援：中文成數描述
    if ai_pct is None:
        ai_contexts = re.findall(
            r'AI\s*伺服器[^。！\n]{0,80}',
            html, re.IGNORECASE
        )
        for ctx in ai_contexts:
            pct = cn_to_pct(ctx)
            if pct is not None:
                ai_pct = pct
                break
        # 處理「突破X成」→ 保守取 X 成整數
        if ai_pct is None:
            m_break = re.search(
                r'AI\s*伺服器[^。！\n]{0,40}突破([一二三四五六七八九十]+)成',
                html
            )
            if m_break:
                ai_pct = float(sum(CN_NUM.get(c, 0) for c in m_break.group(1)) * 10)

    # ── Step 5：提取毛利率（表格精確值）──────
    gm_pct = None
    # 格式：| 毛利率 | 6.1% | +0.06 個百分點 |
    m_gm = re.search(r'毛利率[^\d]{0,10}(\d+\.?\d+)\s*%', html)
    if m_gm:
        gm_pct = float(m_gm.group(1))

    # ── Step 6：存入 DB ────────────────────
    result = {
        'period':        period,
        'call_date':     latest_date,
        'source_url':    source_url,
        'ai_server_pct': ai_pct,
        'gross_margin':  gm_pct,
    }

    if ai_pct is not None:
        note = f'BigGo法說會摘要 {latest_date}'
        save_segment_revenue('2317', period, 'ai_server', ai_pct, None, note)
        print(f'鴻海 AI Server {period}：{ai_pct:.1f}%（{note}）')

    if gm_pct is not None:
        # 從既有季報資料補充毛利率
        existing_qf = get_quarterly_financials('2317', quarters=8)
        existing = next((d for d in existing_qf if d['period'] == period), None)
        save_quarterly_financials(
            '2317', period,
            existing['revenue'] if existing else 0,
            existing['gross_profit'] if existing else 0,
            gm_pct,
            existing.get('operating_income') if existing else None,
            existing.get('net_income') if existing else None,
        )
        print(f'鴻海毛利率 {period}：{gm_pct:.1f}%')

    return result


def fetch_delta_earnings(force: bool = False) -> dict | None:
    """
    從 BigGo 財經爬取台達電（2308）最新法說會摘要，
    提取 AI 電源占比與毛利率，存入 DB。
    回傳 dict：{period, ai_power_pct, gross_margin, call_date, source_url} 或 None。
    """
    import re
    from database import save_segment_revenue, save_quarterly_financials
    from database import get_quarterly_financials, get_segment_revenue

    CN_NUM = {'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}

    def cn_to_pct(text: str) -> float | None:
        m = re.search(r'([近逼接約]?)([零一二三四五六七八九十]+)成([零一二三四五六七八九]?)', text)
        if not m:
            return None
        base_val = sum(CN_NUM.get(c, 0) for c in m.group(2)) * 10
        dec_val  = CN_NUM.get(m.group(3), 0) if m.group(3) else 0
        pct = float(base_val + dec_val)
        if m.group(1) in ('近', '逼', '接'):
            pct = max(pct - 1, 0)
        return pct

    def biggo_date_to_period(date_str: str) -> str:
        try:
            y, m, _ = date_str.split('-')
            y, m = int(y), int(m)
            if m <= 3:   return f'{y-1}Q4'
            elif m <= 6: return f'{y}Q1'
            elif m <= 9: return f'{y}Q2'
            else:        return f'{y}Q3'
        except Exception:
            return ''

    print('抓取台達電法說會資料（BigGo）...')

    # Step 1：找最新法說會日期
    listing_url = 'https://finance.biggo.com.tw/quote/2308.TW/earnings-call'
    try:
        r = requests.get(listing_url, headers={**HEADERS, 'Accept-Language': 'zh-TW'}, timeout=20)
        call_dates = re.findall(r'TW_2308\.TW_(\d{4}-\d{2}-\d{2})', r.text)
        if not call_dates:
            call_dates = re.findall(r'(\d{4}-\d{2}-\d{2})', r.text)
        call_dates = sorted(set(call_dates), reverse=True)
        if not call_dates:
            print('台達電法說會：找不到日期列表')
            return None
        latest_date = call_dates[0]
    except Exception as e:
        print(f'台達電法說會列表抓取失敗：{e}')
        return None

    period = biggo_date_to_period(latest_date)
    if not period:
        return None

    # Step 2：確認是否已有此季資料
    if not force:
        existing_seg = get_segment_revenue('2308', 'ai_power', quarters=1)
        if existing_seg and existing_seg[-1]['period'] == period:
            print(f'台達電法說會：{period} 已有資料，略過')
            return {'period': period, 'cached': True}

    # Step 3：抓法說會摘要頁
    source_url = f'https://finance.biggo.com.tw/news/TW_2308.TW_{latest_date}'
    try:
        r2 = requests.get(source_url, headers={**HEADERS, 'Accept-Language': 'zh-TW'}, timeout=25)
        if r2.status_code != 200:
            print(f'台達電法說會摘要：HTTP {r2.status_code}')
            return None
        html = r2.text
    except Exception as e:
        print(f'台達電法說會摘要抓取失敗：{e}')
        return None

    # Step 4：提取 AI 電源占比
    # 關鍵字：AI電源、伺服器電源、AI power supply
    ai_pct = None
    for pattern in [
        r'AI\s*電源[^。！\n]{0,50}?(\d+\.?\d+)\s*%',
        r'伺服器電源[^。！\n]{0,50}?(\d+\.?\d+)\s*%',
        r'AI\s*power\s*supply[^。！\n]{0,50}?(\d+\.?\d+)\s*%',
        r'電源[^。！\n]{0,30}?AI[^。！\n]{0,30}?(\d+\.?\d+)\s*%',
    ]:
        m = re.search(pattern, html, re.IGNORECASE)
        if m:
            ai_pct = float(m.group(1))
            break

    # 備援：中文成數
    if ai_pct is None:
        for kw in ['AI電源', '伺服器電源', 'AI power']:
            ctx_list = re.findall(rf'{kw}[^。！\n]{{0,80}}', html, re.IGNORECASE)
            for ctx in ctx_list:
                pct = cn_to_pct(ctx)
                if pct is not None:
                    ai_pct = pct
                    break
            if ai_pct is not None:
                break

    # Step 5：提取毛利率
    gm_pct = None
    m_gm = re.search(r'毛利率[^\d]{0,10}(\d+\.?\d+)\s*%', html)
    if m_gm:
        gm_pct = float(m_gm.group(1))

    # Step 6：存入 DB
    result = {
        'period':       period,
        'call_date':    latest_date,
        'source_url':   source_url,
        'ai_power_pct': ai_pct,
        'gross_margin': gm_pct,
    }

    if ai_pct is not None:
        note = f'BigGo法說會摘要 {latest_date}'
        save_segment_revenue('2308', period, 'ai_power', ai_pct, None, note)
        print(f'台達電 AI電源 {period}：{ai_pct:.1f}%（{note}）')

    if gm_pct is not None:
        existing_qf = get_quarterly_financials('2308', quarters=8)
        existing = next((d for d in existing_qf if d['period'] == period), None)
        save_quarterly_financials(
            '2308', period,
            existing['revenue'] if existing else 0,
            existing['gross_profit'] if existing else 0,
            gm_pct,
            existing.get('operating_income') if existing else None,
            existing.get('net_income') if existing else None,
        )
        print(f'台達電毛利率 {period}：{gm_pct:.1f}%')

    return result


def seed_dram_history():
    """
    植入 DDR4 16Gb 歷史基準點（來源：TrendForce/Silicon Analysts 公開資料）。
    僅在該日期尚無資料時才寫入（INSERT OR IGNORE），不覆蓋已存在的資料。
    """
    from database import get_conn
    # 歷史節點：(date, spot_price, spot_chg_pct, contract_price)
    # spot 來源：Silicon Analysts（8Gb × 2 估算），contract 來源：TrendForce press release
    # 注意：這些是 spot 現貨均價，非 eTT 低端市場
    HISTORY = [
        ('2024-01-31', None, None, 6.00),   # DDR4 16Gb contract Q1 2024 估算
        ('2024-06-30', None, None, 5.50),   # Q2-Q3 2024 contract ($2.75 × 2)
        ('2024-09-30', None, None, 6.20),   # Q4 2024 contract ($3.10 × 2)
        ('2025-03-31', 3.26, None,  None),  # Mar 2025 spot（8Gb $1.63 × 2，歷史低點）
        ('2025-07-31', 10.40, None, None),  # Jul 2025 spot（8Gb $5.20 × 2）
        ('2025-11-30', 25.52, None, None),  # Nov 2025 spot（8Gb $12.76 × 2）
        ('2026-04-30', None, None, 33.50),  # Apr 2026 contract（TrendForce 公告）
    ]
    conn = get_conn()
    inserted = 0
    for date, spot, chg, contract in HISTORY:
        existing = conn.execute(
            'SELECT date FROM dram_prices WHERE date=?', (date,)
        ).fetchone()
        if not existing:
            conn.execute(
                'INSERT OR IGNORE INTO dram_prices (date, spot_price, spot_chg_pct, contract_price) VALUES (?,?,?,?)',
                (date, spot, chg, contract)
            )
            inserted += 1
    conn.commit()
    conn.close()
    if inserted:
        print(f'DRAM 歷史基準點植入：{inserted} 筆')


def fetch_all():
    print(f'\n開始更新資料 {datetime.now().strftime("%Y-%m-%d %H:%M")}')
    print('='*40)
    errors = []

    _twse_data_date = None
    try:
        _twse_data_date = fetch_today_prices()
    except Exception as e:
        errors.append(f'收盤價：{e}')

    # 如果 TWSE 回傳的不是今天的資料，記錄警告（TWSE 有時延遲發布）
    _today_str = datetime.now().strftime('%Y-%m-%d')
    if _twse_data_date and _twse_data_date != _today_str:
        print(f'⚠️  TWSE 回傳的是 {_twse_data_date} 的資料（今天是 {_today_str}），尚未發布今日資料')
        errors.append(f'TWSE 尚未發布今日({_today_str})收盤資料，目前最新為 {_twse_data_date}')

    time.sleep(1)

    try:
        if fetch_fundamentals() is False:
            errors.append('上市本益比：這次沒抓到，分數先用上一次的資料')
    except Exception as e:
        errors.append(f'基本面：{e}')

    time.sleep(1)

    try:
        if fetch_fundamentals_tpex_all() is False:
            errors.append('上櫃本益比：這次沒抓到，分數先用上一次的資料')
    except Exception as e:
        errors.append(f'上櫃基本面：{e}')

    time.sleep(1)

    try:
        fetch_chips()
    except Exception as e:
        errors.append(f'三大法人：{e}')

    time.sleep(1)

    try:
        fetch_margin()
    except Exception as e:
        errors.append(f'融資融券：{e}')

    time.sleep(1)

    # 歷史融資融券回填（每次補最多 30 個未填日期，漸進完成）
    try:
        fetch_margin_history(max_dates=30)
    except Exception as e:
        errors.append(f'融資融券歷史：{e}')

    time.sleep(1)

    try:
        fetch_ownership()
    except Exception as e:
        errors.append(f'外資持股：{e}')

    time.sleep(1)

    # ── 自選股歷史補齊（資料不足 60 天就自動補抓）──
    try:
        from database import get_watchlist, get_prices as _gp, get_chips as _gchips, get_conn as _gcc
        watchlist = get_watchlist()
        for w in watchlist:
            code = w['code']
            # 取得市場別
            _conn_w = _gcc()
            _mkt_w = (_conn_w.execute('SELECT market FROM stocks WHERE code=?', (code,)).fetchone() or [None])[0]
            _conn_w.close()

            existing = _gp(code, days=60)
            if len(existing) < 60:
                print(f'[補齊] {code} 價格歷史不足（{len(existing)} 筆），補抓中...')
                if _mkt_w == 'TPEx':
                    fetch_history_tpex(code, months=15)
                else:
                    fetch_history(code, months=3)
                time.sleep(1)

            # 上櫃股不支援 T86 籌碼，跳過
            if _mkt_w == 'TPEx':
                continue

            existing_chips = _gchips(code, days=60)
            if len(existing_chips) < 30:
                print(f'[補齊] {code} 籌碼歷史不足（{len(existing_chips)} 筆），補抓中...')
                fetch_chips_history(code, months=3)
                time.sleep(1)
    except Exception as e:
        errors.append(f'歷史補齊：{e}')

    # ── ETF 成分股（每月更新一次）──────────────
    try:
        from database import get_etf_last_update
        last_etf = get_etf_last_update()
        need_etf = True
        if last_etf:
            from datetime import datetime as _dt
            days_since = (_dt.now() - _dt.strptime(last_etf[:10], '%Y-%m-%d')).days
            need_etf = days_since >= 30
        if need_etf:
            print('ETF 成分股資料已過期，開始更新...')
            fetch_etf_holdings()
        else:
            print(f'ETF 成分股資料尚新（上次：{last_etf[:10]}），略過')
    except Exception as e:
        errors.append(f'ETF成分股：{e}')

    # ── 三大法人買賣超排行（T86）──────────────
    try:
        if fetch_t86() is False:
            errors.append('T86排行：TWSE 無回應，資料停留在上一交易日')
    except Exception as e:
        errors.append(f'T86排行：{e}')

    # ── 加權指數歷史（大盤走勢）────────────────
    try:
        fetch_taiex()
    except Exception as e:
        errors.append(f'加權指數：{e}')

    # ── 三大法人買賣金額（要在大盤之後，用大盤的日期找缺哪天）──
    try:
        fetch_inst_amount()
    except Exception as e:
        errors.append(f'三大法人金額：{e}')

    # ── 大盤融資融券彙總 ──────────────────────
    try:
        fetch_market_margin()
    except Exception as e:
        errors.append(f'大盤融資融券：{e}')

    # ── 大盤本益比 ────────────────────────────
    try:
        fetch_market_pe()
    except Exception as e:
        errors.append(f'大盤本益比：{e}')

    # ── 台指期三大法人未平倉 ──────────────────
    try:
        futures_data = get_futures_institutional(days=5)
        if len(futures_data) < 3:
            fetch_futures_institutional_history(months=3)
        else:
            fetch_futures_institutional()
    except Exception as e:
        errors.append(f'台指期未平倉：{e}')

    time.sleep(1)

    # ── 選擇權 P/C 比率 ──────────────────────
    try:
        from database import get_options_pc
        pc_data = get_options_pc(days=5)
        if len(pc_data) < 3:
            fetch_options_pc_history(months=3)
        else:
            fetch_options_pc()
    except Exception as e:
        errors.append(f'P/C比率：{e}')

    time.sleep(1)

    # ── DRAM 現貨價（市場追蹤）──────────────
    try:
        seed_dram_history()   # 植入歷史基準點（已存在則略過）
        fetch_dram_spot()
    except Exception as e:
        errors.append(f'DRAM現貨價：{e}')

    # ── 月營收（重抓當月+前兩個月，不可用水位線——見函式 docstring）──
    try:
        fetch_monthly_revenue()
    except Exception as e:
        errors.append(f'月營收：{e}')

    # ── 除權息資料（最後執行，避免被 TWSE 限流）──
    time.sleep(3)
    try:
        fetch_exdividend()
    except Exception as e:
        errors.append(f'除權息：{e}')

    if errors:
        msg = '部分失敗：' + '、'.join(errors)
        # TWSE 未發布今日資料是可預期的情況，用 PENDING 狀態而非 WARNING
        if any('尚未發布' in e for e in errors):
            non_twse_errors = [e for e in errors if '尚未發布' not in e]
            if non_twse_errors:
                log_update('WARNING', '部分失敗：' + '、'.join(non_twse_errors) + f'（TWSE 資料日期：{_twse_data_date}）')
            else:
                log_update('PENDING', f'TWSE 尚未發布今日收盤資料，目前最新為 {_twse_data_date}')
        else:
            log_update('WARNING', msg)
        print(f'\n⚠️  {msg}')
    else:
        log_update('OK', '全部更新成功')
        print('\n✅ 全部更新成功')

    print('='*40)

# ── 工具：BWIBBU_ALL 全市場 PE / 殖利率 / PB ──────────
_BWIBBU_ALL_URL = ('https://www.twse.com.tw/exchangeReport/BWIBBU_ALL'
                   '?response=json&selectType=ALL')


def _bwibbu_title_date(title):
    """
    從 BWIBBU_ALL 的 title 取出**報表日期**（已校正）。
    title 形如：'115/11/15 個股日本益比、殖利率及股價淨值比'（民國年，日不補零）。
    取不到回傳 None。

    🚨 2026-11-17 更正（陷阱57，推翻陷阱44 的結論）：**title 的日期比實際報表
    早一個日曆日**，不是 `date` 欄位晚一天。證據（2026-09-08~11-16，35,297 對）：
      相鄰兩份報表的隱含 EPS（close/pe）一致率
        把 title 當報表日       12.6%
        把 title + 1 天當報表日  97.6%
    title 甚至出現過「115/10/0」（＝10/01 的報表）這種不存在的日期。
    ⇒ 報表日 = title + 1 個日曆日；落在週末就往回推到週五
      （週日更新時 title 是週六、實際資料是週五的）。
    """
    import re as _re
    from datetime import date as _date, timedelta as _td
    m = _re.match(r'\s*(\d{2,3})/(\d{1,2})/(\d{1,2})', str(title or ''))
    if not m:
        return None
    try:
        y, mo, d = int(m.group(1)) + 1911, int(m.group(2)), int(m.group(3))
        # 用「當月1日 + d 天」而不是 date(y,mo,d)+1：title 會出現 day=0
        real = _date(y, mo, 1) + _td(days=d)
        while real.weekday() >= 5:          # 週六日 → 往回到週五
            real -= _td(days=1)
        return real.isoformat()
    except Exception:
        return None


def _match_pe_report_date(pe_by_code, guess):
    """
    用收盤價核對「這份本益比報表是哪一天的」，回傳日期字串（核對不出來就回 guess）。

    為什麼需要（2026-12-23，陷阱59）：BWIBBU 的 title 其實是「查詢當下的前一天」，
    不是報表日的前一天。晚上更新時 title+1 剛好等於當天；但**過了午夜才更新**
    （12/23 00:19）就會把 12/22 的報表標成 12/23，查不到收盤價、EPS 全部變 0。

    做法（與陷阱44／57 同一招）：EPS 一季才變一次 ⇒ 日期對了，
    「收盤 ÷ 本益比」會與上一份報表相同。拿最近幾個交易日逐一比對，
    取相符比例最高的一天；最高的也不到 40% 就不採信，沿用 guess。
    門檻依據（2026-09-10~12-21 共 66 個交易日）：正確那天最低 48.8%（11/13，季報
    集中更新），錯的日子最高 29.3% ⇒ 40% 可以把兩邊完全分開。
    """
    from database import get_conn
    conn = get_conn()
    try:
        # prices 沒有「只依日期」的索引，所以一次撈回近 25 天，不要一天查一次
        close = {}
        for d, c, v in conn.execute(
                "SELECT date, code, close FROM prices "
                "WHERE date <= ? AND date >= date(?, '-25 days') AND close > 0", (guess, guess)):
            close.setdefault(d, {})[c] = v
        days = sorted((d for d, m in close.items() if len(m) >= 500), reverse=True)[:5]
        if not days:
            return guess
        # 對照組：比候選日都早（或同時）的最近一份「每股獲利正常」的報表
        rows = conn.execute(
            "SELECT date, code, pe FROM fundamentals "
            "WHERE date < ? AND date >= date(?, '-25 days') AND pe > 0 AND eps_ttm > 0",
            (days[0], days[0])).fetchall()
    finally:
        conn.close()
    if not rows:
        return guess
    prev = max(r[0] for r in rows)
    base = {c: close[prev][c] / pe for d, c, pe in rows
            if d == prev and close.get(prev, {}).get(c)}
    best = (0.0, guess)
    for d in days:
        cl = close[d]
        pairs = [(cl[c] / pe / base[c] - 1) for c, pe in pe_by_code.items()
                 if pe and cl.get(c) and base.get(c)]
        if len(pairs) >= 100:
            rate = sum(abs(x) < 0.003 for x in pairs) / len(pairs)
            if rate > best[0]:
                best = (rate, d)
    if best[0] < 0.4:
        return guess
    if best[1] != guess:
        print(f'  本益比報表日期由 {guess} 更正為 {best[1]}（收盤價核對相符 {best[0]*100:.0f}%）')
    return best[1]


def _fetch_bwibbu_all():
    """
    抓 TWSE BWIBBU_ALL 全市場本益比 / 殖利率 / 股價淨值比。
    回傳 (report_date, rows)，rows 每項 {'code','pe','pb','dy'}；失敗回傳 (None, [])。

    ⚠️ 兩個 2026-09-08 實測確認的事實（詳見陷阱44）：

    1. **date 參數無效** —— 要求 `date=20260901` 仍回傳最新一份報表，與陷阱41 的
       STOCK_DAY_ALL 是同一個坑。所以**這支 API 無法補歷史**，漏掉的日期永久補不回來，
       唯一的補救是每天都跑一次更新。故意不做「假的補齊迴圈」讓人誤以為補得回來。

    2. ~~回應的 `date` 欄位比實際報表日期晚一個交易日，以 title 為準~~
       **❌ 2026-11-17 推翻（陷阱57）：反過來，是 title 早一個日曆日。**
       相鄰報表隱含 EPS 一致率：用 title 12.6%、用 title+1 天 97.6%（35,297 對）。
       日期換算集中在 `_bwibbu_title_date()`；title 解析不出來仍當失敗。
    """
    try:
        r = requests.get(_BWIBBU_ALL_URL, headers=HEADERS, timeout=20, verify=False)
        data = r.json()
    except Exception as e:
        print(f'  BWIBBU_ALL 請求失敗：{e}')
        return None, []

    if data.get('stat') != 'OK':
        return None, []

    report_date = _bwibbu_title_date(data.get('title'))
    if not report_date:
        print(f'  ⚠️ BWIBBU_ALL 無法從 title 取得報表日期（title={data.get("title")!r}），'
              f'不改用 date 欄位（已知晚一個交易日），本次視為失敗')
        return None, []

    # 欄位順序：["股票代號","股票名稱","本益比","殖利率(%)","股價淨值比"]
    fields = data.get('fields', [])
    try:
        pe_idx = next(i for i, f in enumerate(fields) if '本益比' in f)
        dy_idx = next(i for i, f in enumerate(fields) if '殖利率' in f)
        pb_idx = next(i for i, f in enumerate(fields) if '淨值比' in f)
    except StopIteration:
        pe_idx, dy_idx, pb_idx = 2, 3, 4

    def safe_float(v):
        try:
            f = float(str(v).replace(',', '').strip())
            return f if f > 0 else None
        except Exception:
            return None

    rows = []
    for row in (data.get('data') or []):
        if not row:
            continue
        code = str(row[0]).strip()
        if not code:
            continue
        rows.append({
            'code': code,
            'pe': safe_float(row[pe_idx]) if len(row) > pe_idx else None,
            'dy': safe_float(row[dy_idx]) if len(row) > dy_idx else None,
            'pb': safe_float(row[pb_idx]) if len(row) > pb_idx else None,
        })
    # 過了午夜才更新時 title+1 會多一天，用收盤價核對一次（見該函式說明）
    report_date = _match_pe_report_date({r['code']: r['pe'] for r in rows}, report_date)
    # 過了午夜才更新時 title+1 會多一天，用收盤價核對一次（陷阱59）
    report_date = _match_pe_report_date({r['code']: r['pe'] for r in rows}, report_date)
    return report_date, rows


def _calc_market_pe_from_bwibbu():
    """
    回傳 (report_date, pe_median, pb_median, dy_median)，以上市個股中位數計算
    （排除負值與異常值）。回傳 None 表示失敗。
    """
    report_date, rows = _fetch_bwibbu_all()
    if not report_date or not rows:
        return None

    pes = sorted(r['pe'] for r in rows if r['pe'] and r['pe'] <= 200)   # PE>200 視為極端值
    dys = sorted(r['dy'] for r in rows if r['dy'])
    pbs = sorted(r['pb'] for r in rows if r['pb'] and r['pb'] <= 30)
    if not pes:
        return None

    def median(lst):
        n = len(lst)
        return (lst[n // 2] if n % 2 else (lst[n // 2 - 1] + lst[n // 2]) / 2) if lst else None

    return (report_date, round(median(pes), 2),
            round(median(pbs), 2) if pbs else None,
            round(median(dys), 2) if dys else None)


# ── 大盤本益比（每日更新）──────────────────
def fetch_market_pe():
    """
    從 TWSE BWIBBU_ALL 計算市場中位數本益比並存入 DB。

    ⚠️ **這支沒有智慧補齊，而且做不到**——BWIBBU_ALL 的 date 參數無效
    （見 `_fetch_bwibbu_all()` 說明與陷阱44），只拿得到「最新一份報表」。
    漏掉的交易日永久補不回來，只能靠每天更新累積。
    資料完整性檢查（app.py 十九章）會把缺漏的天數顯示出來。
    """
    from database import save_market_pe
    result = _calc_market_pe_from_bwibbu()
    if not result:
        print('大盤本益比：無資料（非交易日或 API 無回應）')
        return
    date_std, pe, pb, dy = result
    save_market_pe(date_std, pe, pb, dy)
    print(f'大盤本益比：{date_std} PE中位數={pe} PB={pb} 殖利率={dy}%')


# ── 大盤本益比歷史補抓（做不到，只抓最新一份）──
def fetch_market_pe_history(months=6):
    """BWIBBU_ALL 的 date 參數無效，無法補歷史；只儲存最新一份報表當起始點。"""
    print('大盤本益比：TWSE API 不支援歷史查詢（date 參數無效），'
          '只能儲存最新一份報表，往後每日自動累積。')
    fetch_market_pe()
    return 1


# ── 抓即將除權息名單 ──────────────────────
def fetch_monthly_revenue(months_back=2):
    """
    每日更新時重抓「**當月 + 前 months_back 個月**」的全市場月營收（MOPS t21sc03）。

    🚨 **刻意不用 `MAX(date)` 水位線——那正是陷阱45 的病根。**
      MOPS 的某一月營收在「次月 1~10 日」之間是**逐日累積**的：
      法規只要求 10 日前公布完，所以越早查、拿到的公司越少。
      若用「抓過就跳過」的水位線，那個月會**永久停在第一次抓到的不完整快照**。

    ★ 這不是假設，是實測過的：
      2026-10-06 一次性回填時，9 月營收只抓到 **176/993 檔（18%）**，
      而那個子集**不是隨機的**——同樣看 2026-08（完整月）把那 176 檔拆出來，
      YoY 中位 **+21.8%** vs 其餘 817 檔 **+13.3%**，**差 8.5pp**。
      先公布的公司業績系統性較好（陷阱50 預測的方向）。

    ⇒ 所以每天都重抓最近三個月，`INSERT OR REPLACE` 會把不完整的那份蓋掉。
      另外 `database.incomplete_revenue_months()` 是第二道防線：
      就算哪天這支沒跑成功，筆數不足的月份也不會被供應出去。

    ⚠️ MOPS 的解析／寫入**只有一份實作**，在 `backfill_monthly_revenue.py`
      （`upsert_month()`）。不要在這裡複製——陷阱34／43 的病根就是同一邏輯多份實作。
    """
    from database import get_conn
    try:
        import backfill_monthly_revenue as _mrev
    except Exception as e:
        print(f'  月營收：無法載入 backfill_monthly_revenue（{e}）')
        return False

    now = datetime.now()
    # 當月往前數 months_back 個月（營收月份），由舊到新
    todo = []
    y, m = now.year, now.month
    for _ in range(months_back + 1):
        todo.append((y - 1911, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    todo.reverse()

    conn = get_conn()
    conn.executescript(_mrev.DDL)      # 表不存在時自動建（IF NOT EXISTS）
    conn.commit()
    ok = partial = 0
    try:
        for roc, mon in todo:
            try:
                rows, status, _n = _mrev.upsert_month(conn, roc, mon, 'TWSE', apply=True)
            except Exception as e:
                print(f'  月營收 {roc}/{mon}：❌ {type(e).__name__}: {e}')
                continue
            if status == 'NO_DATA':
                # 正常：該月營收還沒開始公布（例如 10 月中查 10 月營收）
                print(f'  月營收 {roc}/{mon}：⚪ 尚未公布（正常）')
            elif status != 'OK':
                # ⚠️ 年月不符是守衛攔下來的，要看得見（陷阱41 的教訓）
                print(f'  月營收 {roc}/{mon}：🚨 {status}')
            else:
                ok += 1
                flag = ''
                if len(rows) < 600:
                    partial += 1
                    flag = '　⚠️ 公布中，明天會再抓一次'
                print(f'  月營收 {roc}/{mon}：✅ {len(rows)} 檔{flag}')
            time.sleep(_mrev.SLEEP)
    finally:
        conn.close()
    return ok > 0


def fetch_exdividend():
    """
    兩階段抓取除權息資料：
    1. TWT48U（早期預告）：120+ 筆，含所有已公告除息日的股票，is_confirmed=0
    2. TWT49U（正式確認）：最近幾天已確認的名單，is_confirmed=1，覆蓋預告資料
    """
    import re as _re
    from database import save_exdividend

    def parse_tw_date(s):
        m = _re.match(r'(\d+)年(\d+)月(\d+)日', str(s).strip())
        if m:
            return f'{int(m.group(1))+1911}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}'
        return ''

    def fetch_url(url):
        for attempt in range(3):
            try:
                resp = requests.get(url, headers=HEADERS, timeout=15, verify=False)
                if resp.text.strip():
                    return resp.json()
            except Exception as e:
                print(f'  第{attempt+1}次失敗：{e}')
            time.sleep(2)
        return None

    # ── Step 1：TWT48U 早期預告 ──
    print('抓取除權息早期預告（TWT48U）...')
    data48 = fetch_url('https://www.twse.com.tw/rwd/zh/exRight/TWT48U?response=json')
    rows_early = []
    if data48 and data48.get('stat') == 'OK':
        for r in data48.get('data', []):
            try:
                ex_date = parse_tw_date(r[0])
                if not ex_date:
                    continue
                code = str(r[1]).strip()
                name = str(r[2]).strip()
                div_type = str(r[3]).strip()
                # r[7] 可能是數字或 HTML「待公告」
                raw_div = str(r[7])
                div_value = clean_num(raw_div) if '<' not in raw_div else 0.0
                prev_close = float(clean_num(r[11])) if r[11] else 0.0
                if code:
                    rows_early.append({
                        'ex_date': ex_date, 'code': code, 'name': name,
                        'prev_close': prev_close, 'ref_price': 0.0,
                        'div_value': div_value, 'div_type': div_type,
                        'is_confirmed': 0,
                    })
            except Exception:
                continue
        if rows_early:
            save_exdividend(rows_early)
            print(f'除權息早期預告：{len(rows_early)} 筆')

    time.sleep(1)

    # ── Step 2：TWT49U 正式確認（覆蓋預告）──
    print('抓取除權息正式確認（TWT49U）...')
    data49 = fetch_url('https://www.twse.com.tw/rwd/zh/exRight/TWT49U?response=json')
    rows_confirmed = []
    if data49 and data49.get('stat') == 'OK':
        for r in data49.get('data', []):
            try:
                ex_date    = parse_tw_date(r[0])
                if not ex_date:
                    continue
                code       = str(r[1]).strip()
                name       = str(r[2]).strip()
                prev_close = float(clean_num(r[3]))
                ref_price  = float(clean_num(r[4]))
                div_value  = float(clean_num(r[5]))
                div_type   = str(r[6]).strip()
                if code:
                    rows_confirmed.append({
                        'ex_date': ex_date, 'code': code, 'name': name,
                        'prev_close': prev_close, 'ref_price': ref_price,
                        'div_value': div_value, 'div_type': div_type,
                        'is_confirmed': 1,
                    })
            except Exception:
                continue
        if rows_confirmed:
            save_exdividend(rows_confirmed)
            print(f'除權息正式確認：{len(rows_confirmed)} 筆（已覆蓋預告）')
        else:
            print('除權息正式確認：目前無新資料')
    else:
        print('除權息正式確認：API 無回應或無資料')

# ── 抓台指期三大法人未平倉 ──────────────────
def _parse_futures_csv(raw):
    """
    解析 TAIFEX CSV（Big5 編碼）。
    raw 可以是 bytes 或已解碼的 str。
    回傳 {date: {foreign_long, ...}} dict
    """
    import csv, io
    # 強制以 Big5 解碼
    if isinstance(raw, bytes):
        text = raw.decode('big5', errors='ignore')
    else:
        # 若已是 str 但亂碼，嘗試 encode back 再解碼
        try:
            text = raw.encode('latin-1').decode('big5', errors='ignore')
        except Exception:
            text = raw

    result = {}
    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # 跳過標題

    for row in reader:
        if len(row) < 15:
            continue
        # row[1]=商品名稱（臺股期貨）, row[2]=身份別
        # 只取臺股期貨（排除電子/金融期貨）
        commodity = row[1].strip()
        if '臺股' not in commodity and '台股' not in commodity:
            continue
        date     = row[0].strip().replace('/', '-')
        identity = row[2].strip()
        try:
            long_oi  = int(row[9].replace(',', '').strip())
            short_oi = int(row[11].replace(',', '').strip())
            net_oi   = int(row[13].replace(',', '').strip())
        except Exception:
            continue
        if date not in result:
            result[date] = {}
        if '外資' in identity:
            result[date].update({'foreign_long': long_oi, 'foreign_short': short_oi, 'foreign_net': net_oi})
        elif '投信' in identity:
            result[date].update({'trust_long': long_oi, 'trust_short': short_oi, 'trust_net': net_oi})
        elif '自營' in identity:
            result[date].update({'dealer_long': long_oi, 'dealer_short': short_oi, 'dealer_net': net_oi})
    return result


def fetch_futures_institutional():
    """
    抓取台指期三大法人未平倉，**含智慧補齊**（2026-09-08 新增，補上陷阱39 沒涵蓋的部分）。

    ═══ 為什麼可以補齊（與 TWSE STOCK_DAY_ALL 的差別）═══
    陷阱41 的教訓是「外部 API 的日期參數不一定有效，會被忽略但仍回 200 + 合法資料」，
    所以動手前先實測（2026-09-08）：
      GET futContractsDateDown?queryStartDate=2026/09/01&queryEndDate=2026/09/04
      → 回傳的就是 09/01、09/02、09/03、09/04 這四天，**參數確實有效**。
    而且 _parse_futures_csv() 是用 CSV 每列自帶的日期當 key，不是用請求參數，
    符合陷阱41 通則2「用回傳內容裡的真實日期存檔」的防禦寫法。

    ═══ 做法 ═══
    查 DB 最新日期 → _taifex_query_windows() 算出要補的區間（超過30天自動切段）
    → 逐段抓 → 存檔前再驗一次「日期落在要求區間內」（雙重保險）。
    """
    from database import save_futures_institutional
    print('抓取台指期三大法人未平倉...')
    url     = 'https://www.taifex.com.tw/cht/3/futContractsDateDown'
    missing = _missing_trading_days('futures_institutional')
    windows = _taifex_query_windows(missing)
    if missing:
        print(f'  偵測到缺漏交易日 {len(missing)} 天（{missing[0]}～{missing[-1]}），'
              f'補齊區間 {windows[0][0]:%Y-%m-%d} ~ {windows[-1][1]:%Y-%m-%d}')

    count = 0
    for ws, we in windows:
        s_str, e_str = ws.strftime('%Y/%m/%d'), we.strftime('%Y/%m/%d')
        try:
            r = requests.get(url, params={
                'down_type': '1', 'commodity_id': 'TXF',
                'queryStartDate': s_str, 'queryEndDate': e_str,
            }, headers=HEADERS, timeout=20)
            parsed = _parse_futures_csv(r.content)
        except Exception as e:
            print(f'  {s_str}~{e_str} 失敗：{e}')
            continue

        lo, hi = ws.strftime('%Y-%m-%d'), we.strftime('%Y-%m-%d')
        for date, data in sorted(parsed.items()):
            # ⚠️ 日期守衛（陷阱41）：只接受落在要求區間內的日期，
            #    寧可少存也不要把別天的資料當成這幾天的。
            if not (lo <= date <= hi):
                print(f'  ⚠️ 回傳日期 {date} 不在要求區間 {lo}~{hi}，略過')
                continue
            if len(data) >= 6:  # 至少有外資+投信+自營
                save_futures_institutional(date, data)
                count += 1
        if len(windows) > 1:
            time.sleep(0.5)

    if count:
        print(f'台指期未平倉：{count} 筆')
    else:
        print('台指期未平倉：0 筆（今日資料尚未發布或非交易日）')


def fetch_futures_institutional_history(months=3):
    """
    補抓台指期三大法人未平倉歷史。
    TAIFEX 限制單次查詢範圍約 30 天，改為逐月分批抓取。
    """
    import calendar
    from database import save_futures_institutional
    print(f'補抓台指期未平倉歷史（{months} 個月，逐月分批）...')
    url   = 'https://www.taifex.com.tw/cht/3/futContractsDateDown'
    total = 0
    now   = datetime.now()

    # 建立月份列表（由舊到新）
    month_ranges = []
    for i in range(months - 1, -1, -1):
        # 往回 i 個月
        m = now.month - i
        y = now.year
        while m <= 0:
            m += 12
            y -= 1
        month_start = datetime(y, m, 1)
        # 最後一個月以今天為結束，其他月份以月底為結束
        if i == 0:
            month_end = now
        else:
            last_day = calendar.monthrange(y, m)[1]
            month_end = datetime(y, m, last_day)
        month_ranges.append((month_start, month_end))

    for month_start, month_end in month_ranges:
        try:
            r = requests.get(url, params={
                'down_type': '1', 'commodity_id': 'TXF',
                'queryStartDate': month_start.strftime('%Y/%m/%d'),
                'queryEndDate':   month_end.strftime('%Y/%m/%d'),
            }, headers=HEADERS, timeout=20)
            parsed = _parse_futures_csv(r.content)
            for date, data in sorted(parsed.items()):
                if len(data) >= 6:
                    save_futures_institutional(date, data)
                    total += 1
            print(f'  {month_start.strftime("%Y/%m/%d")}～{month_end.strftime("%Y/%m/%d")}：{len(parsed)} 筆')
            time.sleep(0.5)
        except Exception as e:
            print(f'  {month_start.strftime("%Y/%m")} 失敗：{e}')

    print(f'台指期未平倉歷史：共 {total} 筆')
    return total


# ── 選擇權 P/C 比率 ───────────────────────
def _parse_pc_csv(content: bytes) -> list:
    """
    解析 TAIFEX pcRatioDown CSV（Big5），回傳 list of dict。
    實際欄位順序（以回傳資料確認）：
      日期, 賣權成交量, 買權成交量, 買賣權成交量比率%,
      賣權未平倉量, 買權未平倉量, 買賣權未平倉量比率%
    日期格式：2026/06/12（斜線分隔西元年）
    比率欄：168.35 代表 put/call OI = 1.6835
    """
    text = content.decode('big5', errors='ignore')
    rows = []
    for line in text.splitlines():
        cols = [c.strip() for c in line.split(',')]
        if len(cols) < 7:
            continue
        raw_date = cols[0].strip()
        try:
            # 格式：2026/06/12 → 2026-06-12
            if '/' in raw_date and len(raw_date) == 10:
                date = raw_date.replace('/', '-')
            else:
                continue
            # 賣權未平倉量 = cols[4]，買權未平倉量 = cols[5]
            put_oi  = int(cols[4].replace(',', '')) if cols[4].replace(',', '').lstrip('-').isdigit() else 0
            call_oi = int(cols[5].replace(',', '')) if cols[5].replace(',', '').lstrip('-').isdigit() else 0
            # 比率欄：168.35 → pc_ratio = 1.6835
            pc_pct   = float(cols[6].replace(',', '')) if cols[6].replace(',', '') else 0.0
            pc_ratio = round(pc_pct / 100, 4)
            if call_oi > 0 and put_oi > 0:
                rows.append({'date': date, 'call_oi': call_oi,
                             'put_oi': put_oi, 'pc_ratio': pc_ratio})
        except (ValueError, IndexError):
            continue
    return rows


def fetch_options_pc():
    """
    抓取選擇權 P/C 比率，**含智慧補齊**（2026-09-08 新增）。

    與 fetch_futures_institutional() 同一套邏輯與同一組實測依據：
    pcRatioDown 的 queryStartDate/queryEndDate 實測有效（2026-09-08 驗證：
    要求 2026/09/01~09/05，回傳 09/01~09/04 四個交易日，週末自然不在其中），
    且 _parse_pc_csv() 用 CSV 自帶日期，不用請求參數。
    """
    from database import save_options_pc
    print('抓取選擇權 P/C 比率...')
    url     = 'https://www.taifex.com.tw/cht/3/pcRatioDown'
    missing = _missing_trading_days('options_pc_ratio')
    windows = _taifex_query_windows(missing)
    if missing:
        print(f'  偵測到缺漏交易日 {len(missing)} 天（{missing[0]}～{missing[-1]}），'
              f'補齊區間 {windows[0][0]:%Y-%m-%d} ~ {windows[-1][1]:%Y-%m-%d}')

    count = 0
    for ws, we in windows:
        s_str, e_str = ws.strftime('%Y/%m/%d'), we.strftime('%Y/%m/%d')
        try:
            r = requests.get(url, params={
                'queryStartDate': s_str, 'queryEndDate': e_str,
            }, headers=HEADERS, timeout=20)
            rows = _parse_pc_csv(r.content)
        except Exception as e:
            print(f'  {s_str}~{e_str} 失敗：{e}')
            continue

        lo, hi = ws.strftime('%Y-%m-%d'), we.strftime('%Y-%m-%d')
        for row in rows:
            # ⚠️ 日期守衛（陷阱41），同 fetch_futures_institutional()
            if not (lo <= row['date'] <= hi):
                print(f'  ⚠️ 回傳日期 {row["date"]} 不在要求區間 {lo}~{hi}，略過')
                continue
            save_options_pc(row['date'], row['call_oi'], row['put_oi'], row['pc_ratio'])
            count += 1
        if len(windows) > 1:
            time.sleep(0.5)

    if count:
        print(f'P/C 比率：{count} 筆')
    else:
        print('P/C 比率：0 筆（今日資料尚未發布或非交易日）')


def fetch_options_pc_history(months=3):
    """補抓選擇權 P/C 比率歷史（逐月分批，最多 30 天/次）"""
    import calendar
    from database import save_options_pc
    print(f'補抓 P/C 比率歷史（{months} 個月）...')
    url   = 'https://www.taifex.com.tw/cht/3/pcRatioDown'
    total = 0
    now   = datetime.now()

    month_ranges = []
    for i in range(months - 1, -1, -1):
        m = now.month - i
        y = now.year
        while m <= 0:
            m += 12
            y -= 1
        month_start = datetime(y, m, 1)
        month_end   = now if i == 0 else datetime(y, m, calendar.monthrange(y, m)[1])
        month_ranges.append((month_start, month_end))

    for ms, me in month_ranges:
        try:
            r = requests.get(url, params={
                'queryStartDate': ms.strftime('%Y/%m/%d'),
                'queryEndDate':   me.strftime('%Y/%m/%d'),
            }, headers=HEADERS, timeout=20)
            rows = _parse_pc_csv(r.content)
            for row in rows:
                save_options_pc(row['date'], row['call_oi'], row['put_oi'], row['pc_ratio'])
                total += 1
            print(f'  {ms.strftime("%Y/%m")}：{len(rows)} 筆')
            time.sleep(0.5)
        except Exception as e:
            print(f'  {ms.strftime("%Y/%m")} 失敗：{e}')

    print(f'P/C 比率歷史：共 {total} 筆')
    return total


# ── 抓三大法人當日買賣超排行（T86）──────────
def fetch_t86():
    """
    抓取 TWSE T86 三大法人買賣超明細（全市場，當日）。
    實際欄位順序（依診斷確認）：
      [0]證券代號  [1]證券名稱
      [2]外陸資買進  [3]外陸資賣出  [4]外陸資買賣超（不含外資自營商）
      [5]外資自營商買進  [6]外資自營商賣出  [7]外資自營商買賣超
      [8]投信買進  [9]投信賣出  [10]投信買賣超
      [11]自營商買賣超（合計）
      [12]自營商買進(自行)  [13]自營商賣出(自行)  [14]自營商買賣超(自行)
      [15]自營商買進(避險)  [16]自營商賣出(避險)  [17]自營商買賣超(避險)
      [18]三大法人買賣超合計
    單位：股數（需除以 1000 轉換為張）
    """
    from database import save_t86_ranking, get_t86_last_date, get_latest_price_date
    from datetime import timedelta

    # 取得 TWSE 最新交易日（用 2330 當基準）
    twse_date = get_latest_price_date('2330')
    if not twse_date:
        print('T86：無法取得 TWSE 日期，略過')
        return

    # ── 候選日 = 實際缺漏的交易日 + 最新交易日（2026-09-09 改寫）──
    #
    # ⚠️ 舊版有兩層「只看尾端」的邏輯，中間的洞永遠補不回來：
    #   1. `if last >= twse_date: return`（已是最新就直接跳出）
    #   2. 候選日從 `last + 1 天` 起算
    # 於是「9/7 沒抓到、9/8 抓到了」之後，last 前進到 9/8，9/7 那個洞就再也不會被碰。
    # **這極可能就是陷阱41 裡「T86 缺 8/26、9/2、9/7，失敗原因不明」的真正原因**——
    # 不是抓取失敗查不出來，是失敗過一次之後就再也沒有重試的機會。
    # 改用交易日日曆逐日比對（見 `_missing_trading_days()`）。
    last = get_t86_last_date()
    candidates = _missing_trading_days('t86_ranking', lookback_days=45)[-30:]
    if (not last or last < twse_date) and twse_date not in candidates:
        candidates.append(twse_date)

    # 最近抓過的兩天也重抓，換成證交所晚上的最後版本（陷阱62）
    candidates = sorted(set(candidates) | set(_recheck_days('t86_ranking')))
    print(f'T86：抓 {len(candidates)} 天（{candidates[0]}～{candidates[-1]}）')

    def shares_to_lots(val):
        return int(clean_num(val) / 1000)

    # 逐日嘗試抓取，成功儲存後繼續下一天
    any_saved = False
    for target_date in candidates:
        date_str = target_date.replace('-', '')
        url = (f'https://www.twse.com.tw/rwd/zh/fund/T86'
               f'?response=json&date={date_str}&selectType=ALL')
        print(f'抓取 T86 三大法人排行（{target_date}）...')
        data = None
        for _attempt in range(3):
            try:
                resp = requests.get(url, headers=HEADERS, timeout=20, verify=False)
                data = resp.json()
                break
            except Exception as e:
                if _attempt < 2:
                    print(f'  第{_attempt+1}次失敗，5秒後重試：{e}')
                    time.sleep(5)
                else:
                    print(f'T86 請求失敗（{target_date}）：{e}')
        if data is None:
            continue

        if data.get('stat') != 'OK':
            print(f'T86 回傳狀態非OK（{target_date}）：{data.get("stat")}，略過')
            continue

        if _parse_date_tw_generic(data.get('date', ''), target_date) != target_date:
            print(f'T86 回傳的不是 {target_date} 的資料，略過')
            continue

        rows_raw = data.get('data', [])
        if not rows_raw:
            print(f'T86 無資料（{target_date}）')
            continue

        rows = []
        for r in rows_raw:
            try:
                code = str(r[0]).strip()
                name = str(r[1]).strip()
                if not code or not code.isdigit():
                    continue
                if len(r) < 12:
                    continue
                fb    = shares_to_lots(r[2])
                fs    = shares_to_lots(r[3])
                fn    = shares_to_lots(r[4])
                tb    = shares_to_lots(r[8])
                ts    = shares_to_lots(r[9])
                tn    = shares_to_lots(r[10])
                dn    = shares_to_lots(r[11])
                total = shares_to_lots(r[18]) if len(r) > 18 else (fn + tn + dn)
                rows.append({
                    'code': code, 'name': name,
                    'foreign_buy': fb, 'foreign_sell': fs, 'foreign_net': fn,
                    'trust_buy':   tb, 'trust_sell':   ts, 'trust_net':   tn,
                    'dealer_net':  dn, 'total_net':    total,
                })
            except Exception:
                continue

        if rows:
            save_t86_ranking(target_date, rows)
            print(f'T86 排行儲存完成：{len(rows)} 筆（{target_date}）')
            any_saved = True
        else:
            print(f'T86 解析後無有效資料（{target_date}）')

    if not any_saved:
        print('T86：所有日期均無資料或請求失敗')
        return False
    return True

# ── 抓個股歷史籌碼資料 ───────────────────
def fetch_chips_history(code, months=3):
    """
    修正版：T86 API 每次只回傳單一交易日資料，
    必須逐個平日（週一到週五）分別查詢，才能取得完整歷史。
    加入已存在日期的跳過邏輯，避免重複抓取。
    """
    print(f'抓取 {code} 歷史籌碼資料...')
    today = datetime.now()
    count = 0

    # 計算起始日期（N個月前的月初）
    start_d = datetime(today.year, today.month, 1) - timedelta(days=(months - 1) * 30)
    start_date = datetime(start_d.year, start_d.month, 1)

    # 查詢 DB 已有的日期，避免重複抓取
    try:
        from database import get_conn as _get_conn
        _conn = _get_conn()
        _c = _conn.cursor()
        _c.execute('SELECT date FROM chips WHERE code=?', (code,))
        existing_dates = {r[0] for r in _c.fetchall()}
        _conn.close()
    except Exception:
        existing_dates = set()

    # 產生所有平日（週一到週五）的查詢清單
    dates_to_query = []
    cur = start_date
    while cur.date() <= today.date():
        if cur.weekday() < 5:  # 週一到週五
            if cur.strftime('%Y-%m-%d') not in existing_dates:
                dates_to_query.append(cur.strftime('%Y%m%d'))
        cur += timedelta(days=1)

    if not dates_to_query:
        print(f'{code} 歷史籌碼已是最新，共 {len(existing_dates)} 筆')
        return len(existing_dates)

    print(f'  需補齊 {len(dates_to_query)} 個交易日（已有 {len(existing_dates)} 筆）...')

    seen_dates = set()  # 同一實際交易日只存一次
    for date_str in dates_to_query:
        try:
            url = (f'https://www.twse.com.tw/rwd/zh/fund/T86'
                   f'?date={date_str}&selectType=ALLBUT0999&response=json')
            r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
            data = r.json()

            if data.get('stat') == 'OK':
                # 取得 API 回傳的實際交易日期（民國年7碼，如 1150522）
                date_tw = data.get('date', '')
                try:
                    s = str(date_tw).strip()
                    if len(s) == 7 and s[0] == '1':   # 民國年 1YYMMDD
                        date_std = f'{int(s[:3])+1911}-{s[3:5]}-{s[5:7]}'
                    elif len(s) == 8 and s[0] == '2':  # 西元年 YYYYMMDD
                        date_std = f'{s[:4]}-{s[4:6]}-{s[6:8]}'
                    else:
                        # 用查詢日期推算
                        date_std = f'{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}'
                except Exception:
                    date_std = today.strftime('%Y-%m-%d')

                # 同一實際交易日跳過（假日前後 API 可能回傳同一天資料）
                if date_std in seen_dates or date_std in existing_dates:
                    time.sleep(0.3)
                    continue
                seen_dates.add(date_std)

                for row in data.get('data', []):
                    try:
                        if row[0].strip() != code:
                            continue
                        chips = {
                            'foreign_buy':  round(clean_num(row[2])  / 1000),
                            'foreign_sell': round(clean_num(row[3])  / 1000),
                            'foreign_net':  round(clean_num(row[4])  / 1000),
                            'trust_buy':    round(clean_num(row[8]) / 1000),
                            'trust_sell':   round(clean_num(row[9]) / 1000),
                            'trust_net':    round(clean_num(row[10]) / 1000),
                            'dealer_buy':   round((clean_num(row[12]) + clean_num(row[15])) / 1000),
                            'dealer_sell':  round((clean_num(row[13]) + clean_num(row[16])) / 1000),
                            'dealer_net':   round(clean_num(row[11]) / 1000),
                            'margin_balance': 0,
                            'short_balance':  0,
                        }
                        save_chips(code, date_std, chips)
                        count += 1
                    except Exception:
                        pass
            # 非交易日 API 回傳 stat != OK，直接跳過即可
            time.sleep(0.5)
        except Exception as e:
            print(f'抓取籌碼歷史失敗 {code} {date_str}：{e}')

    total = len(existing_dates) + count
    print(f'{code} 歷史籌碼資料：新增 {count} 筆（合計 {total} 筆）')
    return count
# ── 抓 ETF 成分股（建立股票→ETF 反向索引）──────
def fetch_etf_holdings():
    """
    抓取所有上市 ETF 的成分股資料，建立反向索引。

    【資料來源現況 - 2026/05】
    策略1 FinMind API：
      - 免費版不含 ETF 成分股資料集（TaiwanETFHolding 不在免費清單中）
      - 若未來 FinMind 開放，修改 dataset 參數名稱即可啟用

    策略2 TWSE OpenAPI（openapi.twse.com.tw）：
      - 所有端點均回傳 HTML 錯誤頁，程式無法解析 JSON
      - TWSE 已封鎖非瀏覽器的程式存取

    策略3 TWSE T201U 逐一抓各 ETF：
      - https://www.twse.com.tw/rwd/zh/fund/T201U
      - 同樣回傳 HTML 404，無法取得 JSON 資料

    【結論】目前無免費可靠的自動抓取方式。
    ETF 持股改由 app.py 的 _ETF_FALLBACK 人工維護備援資料顯示。
    本函式保留供未來資料來源恢復時使用。
    """
    from database import save_etf_holdings
    from collections import defaultdict
    from config import FINMIND_TOKEN

    print('抓取 ETF 成分股資料...')
    total = 0

    # ── 策略 1：FinMind API（最穩定，需免費 token）─────────────────────
    if FINMIND_TOKEN:
        print('  使用 FinMind API...')
        try:
            r = requests.get(
                'https://api.finmindtrade.com/api/v4/data',
                params={
                    'dataset': 'TaiwanETFHolding',
                    'token': FINMIND_TOKEN,
                },
                headers=HEADERS,
                timeout=60,
                verify=False
            )
            resp = r.json()
            if r.status_code == 200 and resp.get('status') == 200:
                data = resp.get('data', [])
                if data:
                    print(f'  FinMind 欄位：{list(data[0].keys())}')
                    etf_map   = defaultdict(list)
                    etf_names = {}
                    for row in data:
                        etf_code = str(row.get('stock_id', '')).strip()
                        etf_name = str(row.get('etf_name', '') or row.get('stock_name', '')).strip()
                        stk_code = str(row.get('security_id', '') or row.get('etf_component', '')).strip()
                        weight   = clean_num(row.get('weight', 0) or row.get('percentage', 0))
                        shares   = int(clean_num(row.get('holding_shares', 0) or row.get('shares', 0)))
                        if etf_code and stk_code:
                            etf_map[etf_code].append({
                                'stock_code': stk_code,
                                'weight': weight,
                                'shares': shares
                            })
                            if etf_name:
                                etf_names[etf_code] = etf_name
                    for etf_code, constituents in etf_map.items():
                        save_etf_holdings(etf_code, etf_names.get(etf_code, etf_code), constituents)
                        total += len(constituents)
                    print(f'  FinMind 完成：{len(etf_map)} 支ETF，{total} 筆成分股')
                    return total
                else:
                    print(f'  FinMind 回傳空資料（status={resp.get("status")}）')
            else:
                print(f'  FinMind 失敗：status={r.status_code}，msg={str(resp)[:100]}')
        except Exception as e:
            print(f'  FinMind 例外：{e}')
    else:
        print('  未設定 FINMIND_TOKEN，跳過 FinMind')

    # ── 策略 2：TWSE OpenAPI（直接抓全部）────────────────────────────
    print('  嘗試 TWSE OpenAPI...')
    twse_session = requests.Session()
    twse_session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Accept': 'application/json, text/javascript, */*',
        'Referer': 'https://www.twse.com.tw/',
        'X-Requested-With': 'XMLHttpRequest',
    })
    twse_endpoints = [
        'https://openapi.twse.com.tw/v1/ETF/constituents',
        'https://openapi.twse.com.tw/v1/opendata/t187ap06_L',
    ]
    for url in twse_endpoints:
        try:
            r = twse_session.get(url, timeout=20, verify=False)
            if r.status_code == 200 and r.text.strip().startswith('['):
                data = r.json()
                if isinstance(data, list) and data:
                    print(f'  TWSE 取得資料：{len(data)} 筆，欄位：{list(data[0].keys())}')
                    etf_map   = defaultdict(list)
                    etf_names = {}
                    for row in data:
                        etf_code = (row.get('ETFid') or row.get('etf_code') or
                                    row.get('基金代號') or '').strip()
                        etf_name = (row.get('Ch_ETFname') or row.get('etf_name') or
                                    row.get('基金名稱') or '').strip()
                        stk_code = (row.get('Stk_code') or row.get('stock_code') or
                                    row.get('成分股代號') or '').strip()
                        weight   = clean_num(row.get('Percent') or row.get('weight') or
                                             row.get('持股比例') or 0)
                        shares   = int(clean_num(row.get('Shares') or row.get('shares') or
                                                 row.get('持股股數') or 0))
                        if etf_code and stk_code:
                            etf_map[etf_code].append({
                                'stock_code': stk_code,
                                'weight': weight,
                                'shares': shares
                            })
                            if etf_name:
                                etf_names[etf_code] = etf_name
                    for etf_code, constituents in etf_map.items():
                        save_etf_holdings(etf_code, etf_names.get(etf_code, etf_code), constituents)
                        total += len(constituents)
                    print(f'  TWSE 完成：{len(etf_map)} 支ETF，{total} 筆成分股')
                    return total
        except Exception as e:
            print(f'  TWSE {url} 失敗：{e}')

    # ── 策略 3：逐一抓各主要 ETF（TWSE T201U 端點）─────────────────────
    print('  嘗試逐一抓各主要 ETF...')
    MAJOR_ETFS = [
        ('0050',   '元大台灣50'),
        ('0051',   '元大中型100'),
        ('0052',   '富邦科技'),
        ('0053',   '元大電子'),
        ('0055',   '元大MSCI金融'),
        ('0056',   '元大高股息'),
        ('006201', '元大富櫃50'),
        ('006204', '永豐臺灣加權'),
        ('006208', '富邦台50'),
        ('00631L', '元大台灣50正2'),
        ('00636',  '國泰臺灣加權'),
        ('00642U', '元大S&P石油'),
        ('00646',  '元大S&P500'),
        ('00652',  '富邦印度'),
        ('00661',  '元大日經225'),
        ('00662',  '富邦NASDAQ'),
        ('00670L', '富邦NASDAQ正2'),
        ('00678',  '群益臺灣精選高息'),
        ('00680L', '富邦臺灣加權正2'),
        ('00690',  '兆豐藍籌30'),
        ('00692',  '富邦公司治理'),
        ('00700',  '富邦台灣優質高息'),
        ('00713',  '元大台灣高息低波'),
        ('00717',  '富邦美國特別股'),
        ('00730',  '富邦臺灣優質高息'),
        ('00731',  '復華台灣科技優息'),
        ('00878',  '國泰永續高股息'),
        ('00881',  '國泰台灣5G+'),
        ('00882',  '中信中國高股息'),
        ('00883',  '國泰中國A150'),
        ('00884',  '國泰北美科技'),
        ('00885',  '富邦越南'),
        ('00886',  '國泰美國道瓊'),
        ('00887',  '國泰美國科技'),
        ('00888',  '永豐ESG低碳高息'),
        ('00891',  '中信關鍵半導體'),
        ('00892',  '富邦台灣核心治理'),
        ('00893',  '國泰智能電動車'),
        ('00894',  '中信小資高價30'),
        ('00895',  '富邦未來車'),
        ('00896',  '中信綠能及電動車'),
        ('00900',  '富邦特選高股息30'),
        ('00901',  '永豐智能車供應鏈'),
        ('00904',  '新光臺灣半導體30'),
        ('00905',  '野村臺灣新科技50'),
        ('00907',  '永豐美國科技'),
        ('00908',  '富邦入息REITs+'),
        ('00909',  '國泰數位支付服務'),
        ('00910',  '第一金太空衛星'),
        ('00912',  '中信臺灣智慧50'),
        ('00913',  '兆豐國際-臺灣晶圓製造'),
        ('00914',  '中信智慧城市'),
        ('00915',  '凱基優選高股息30'),
        ('00916',  '國泰全球品牌50'),
        ('00917',  '中信特選金融'),
        ('00918',  '大華優利高填息30'),
        ('00919',  '群益台灣精選高息'),
        ('00920',  '富邦台灣核心半導體'),
        ('00921',  '兆豐台灣晶圓製造'),
        ('00922',  '國泰台灣領袖50'),
        ('00923',  '群益台ESG低碳50'),
        ('00924',  '第一金太空衛星'),
        ('00925',  '群益全球掌趨勢'),
        ('00927',  '群益半導體收益'),
        ('00928',  '中國信託台灣活力'),
        ('00929',  '復華台灣科技優息'),
        ('00930',  '永豐優息存股'),
        ('00932',  '兆豐永續高息等權'),
        ('00933',  '國泰台灣產業龍頭存股'),
        ('00934',  '中信成長高股息'),
        ('00935',  '野村臺灣ESG'),
        ('00936',  '台新臺灣永續高息'),
        ('00937',  '台新科技ETF'),
        ('00938',  '台新臺灣IC設計'),
        ('00939',  '統一台灣高息動能'),
        ('00940',  '元大台灣價值高息'),
    ]
    etf_map   = defaultdict(list)
    etf_names = {}
    fetched   = 0
    for etf_code, etf_name in MAJOR_ETFS:
        try:
            url = (f'https://www.twse.com.tw/rwd/zh/fund/T201U'
                   f'?response=json&progid=&strDate=&endDate=&ETFid={etf_code}')
            r = twse_session.get(url, timeout=10, verify=False)
            if r.status_code != 200:
                continue
            text = r.text.strip()
            if not text.startswith('{'):
                continue
            data = r.json()
            rows = data.get('data', [])
            fields = data.get('fields', [])
            if not rows:
                continue
            # fields: ['股票代號','股票名稱','持股股數','持股市值(元)','持股比例(%)']
            code_idx   = next((i for i,f in enumerate(fields) if '代號' in f or 'code' in f.lower()), 0)
            shares_idx = next((i for i,f in enumerate(fields) if '股數' in f or 'shares' in f.lower()), 2)
            value_idx  = next((i for i,f in enumerate(fields) if '市值' in f or 'value' in f.lower()), 3)
            pct_idx    = next((i for i,f in enumerate(fields) if '比例' in f or 'percent' in f.lower()), 4)
            for row in rows:
                stk_code = str(row[code_idx]).strip() if len(row) > code_idx else ''
                shares   = int(clean_num(row[shares_idx])) if len(row) > shares_idx else 0
                weight   = clean_num(row[pct_idx]) if len(row) > pct_idx else 0
                if stk_code:
                    etf_map[etf_code].append({
                        'stock_code': stk_code,
                        'weight': weight,
                        'shares': shares
                    })
                    etf_names[etf_code] = etf_name
            fetched += 1
            print(f'    {etf_code} {etf_name}：{len(etf_map[etf_code])} 筆')
            time.sleep(0.5)
        except Exception as e:
            print(f'    {etf_code} 失敗：{e}')
            continue

    if etf_map:
        for etf_code, constituents in etf_map.items():
            save_etf_holdings(etf_code, etf_names.get(etf_code, etf_code), constituents)
            total += len(constituents)
        print(f'  逐一抓完成：{fetched} 支ETF，{total} 筆成分股')
        return total

    print('  ⚠️  所有 ETF 資料來源均失敗')
    print('  👉 建議至 https://finmindtrade.com 免費註冊，取得 token 後')
    print('     在 config_local.py 加入：FINMIND_TOKEN = "your_token"')
    return 0


# ── 抓加權指數歷史資料（TAIEX）────────────
def fetch_taiex(months=6, force=False):
    """
    抓取台灣加權指數（TAIEX）歷史日資料，存入 prices 表（code='TAIEX'）。
    使用 yfinance 套件抓取 Yahoo Finance ^TWII，自動處理 cookie/session。
    如未安裝 yfinance，執行：pip install yfinance --break-system-packages
    force=True：不跳過已有日期，全部 INSERT OR REPLACE（用於回填長歷史，如年線需要 240+ 交易日）
    """
    from database import save_prices, get_latest_price_date, save_stock_info

    save_stock_info('TAIEX', '加權指數', 'TWSE', '大盤')
    last_date = get_latest_price_date('TAIEX')
    all_rows  = []

    # ⚠️ 2026-10-06 擴充：原本上限是 '5y'（約到 2021-10），不足以支援
    #    2018 起的回填。而價格回填（backfill_prices_history.py）**用 TAIEX
    #    當交易日日曆**，TAIEX 多長就決定全市場價格能補多長，
    #    進而決定整個專案有沒有空頭樣本（2020 COVID -30%、2022 熊市 -28%）。
    #    刻意不另寫一份 yfinance 抓取——那會複製陷阱35 修過的 change_pct
    #    計算邏輯（用對照表查前一交易日，不用迴圈遞推），重複的程式碼遲早不同步。
    period = (f'{months}mo' if months <= 11 else
              '2y'  if months <= 24  else
              '5y'  if months <= 60  else
              '10y' if months <= 120 else 'max')
    print(f'抓取加權指數歷史（yfinance ^TWII，{period}）...')

    try:
        import yfinance as yf
        ticker = yf.Ticker('^TWII')
        hist   = ticker.history(period=period, auto_adjust=True)

        if hist.empty:
            raise ValueError('yfinance 回傳空資料')

        # ⚠️ 2026-09-01 修正（陷阱35 根因）：
        # 舊版用一個迴圈內遞推的 prev_close 變數算漲跌幅。只要 yfinance 回傳的 hist
        # 少了某個交易日（延遲或暫時性缺漏），prev_close 就會停在更早的日期，
        # 算出錯的 change_pct 卻不會報錯——實測 TAIEX 400筆中有 3 筆中招
        # （8/04、8/18、8/31），每次隱含前收都剛好是「前兩個交易日」的收盤。
        # 改為：先把整份 hist 收成 {date: close} 對照表，
        # 再用「該日在對照表中的前一個交易日」計算；對照表查不到就退而用 DB 的前一日收盤。
        # 兩者都查不到才給 0（真正的資料起點），而不是靜默用錯誤的基準。
        from database import get_prices as _gp_taiex
        _hist_closes = {}
        for ts, row in hist.iterrows():
            try:
                _hist_closes[ts.strftime('%Y-%m-%d')] = float(row['Close'])
            except Exception:
                pass
        _hist_dates = sorted(_hist_closes)

        # DB 既有收盤（供 hist 有缺漏時回補基準用）
        _db_closes = {r['date']: r['close'] for r in _gp_taiex('TAIEX', days=800)}

        def _prev_close_for(dstr):
            i = _hist_dates.index(dstr) if dstr in _hist_closes else -1
            if i > 0:
                return _hist_closes[_hist_dates[i - 1]]
            _earlier = [d for d in _db_closes if d < dstr]
            return _db_closes[max(_earlier)] if _earlier else None

        for ts, row in hist.iterrows():
            date_str = ts.strftime('%Y-%m-%d')
            # 比最新一天舊的一律跳過 ⇒ 中間少掉的日子這裡補不回來（2026-12-22 就是這樣少的），
            # 由下面的 fill_taiex_official() 用官方資料補（陷阱60）
            if not force and last_date and date_str <= last_date:
                continue
            close = round(float(row['Close']), 2)
            open_ = round(float(row['Open']),  2)
            high  = round(float(row['High']),  2)
            low   = round(float(row['Low']),   2)
            raw_v = int(row['Volume']) if row['Volume'] else 0
            # Volume 單位為股，除以 1e9 得到大約「十億股」量綱方便圖表顯示
            vol   = int(raw_v / 1_000_000) if raw_v else 0
            pv    = _prev_close_for(date_str)
            chg   = round(close - pv, 2) if pv else 0
            pct   = round(chg / pv * 100, 2) if pv else 0
            if close > 0:
                all_rows.append({
                    'date': date_str, 'open': open_, 'high': high,
                    'low': low,  'close': close,
                    'volume': vol, 'value': float(raw_v),
                    'change': chg, 'change_pct': pct,
                })
        print(f'yfinance TAIEX：解析 {len(all_rows)} 筆')

    except ImportError:
        print('❌ yfinance 未安裝，請執行：pip install yfinance --break-system-packages')
    except Exception as e:
        print(f'yfinance TAIEX 失敗：{e}')

    if all_rows:
        seen = {}
        for row in all_rows:
            seen[row['date']] = row
        deduped = sorted(seen.values(), key=lambda x: x['date'])
        save_prices('TAIEX', deduped)
        print(f'加權指數：新增 {len(deduped)} 筆')
    else:
        print('加權指數：無新資料（請確認 yfinance 已安裝）')

    # 用證交所官方的大盤指數補缺漏、改正收盤價，再補成交金額，最後重算漲跌
    fill_taiex_official()
    fetch_market_volume()
    recalc_taiex_change()

    return len(all_rows)


_TWSE = None


def twse_get(url, params):
    """
    連證交所（會驗證憑證）。新版 Python 預設用「嚴格模式」，證交所的憑證少一個欄位會被擋；
    這裡只關掉那個格式要求，憑證是不是真的證交所照樣會檢查。
    """
    global _TWSE
    if _TWSE is None:
        import ssl
        import certifi
        from requests.adapters import HTTPAdapter
        ctx = ssl.create_default_context(cafile=certifi.where())
        ctx.verify_flags &= ~getattr(ssl, 'VERIFY_X509_STRICT', 0)

        class _A(HTTPAdapter):
            def init_poolmanager(self, *a, **k):
                super().init_poolmanager(*a, ssl_context=ctx, **k)

        _TWSE = requests.Session()
        _TWSE.mount('https://', _A())
    return _TWSE.get(url, params=params, headers=HEADERS, timeout=15)


def _parse_taiex_official(data, ym):
    """
    解析證交所「發行量加權股價指數歷史資料」。ym 是要求的年月 'YYYYMM'。
    回傳 [(日期, 開, 高, 低, 收)]；月份對不上或欄位不對回傳 []（陷阱41：參數可能被忽略）。
    """
    if data.get('stat') != 'OK' or '收盤指數' not in ''.join(data.get('fields') or []):
        return []
    out = []
    for row in data.get('data') or []:
        d = twse_date_to_std(row[0])
        if not str(d).replace('-', '').startswith(ym):
            return []
        o, h, l, c = (clean_num(x) for x in row[1:5])
        if c > 0 and h >= l > 0:
            out.append((d, o, h, l, c))
    return out


def fill_taiex_official(months=2):
    """
    用證交所官方指數補大盤缺的日子，並改正和官方不同的收盤價（陷阱60）。
    回傳 (補了幾天, 改了幾天)。連不上只印訊息，fetch_market_volume() 還有第二道。
    """
    from database import get_conn
    added = fixed = 0
    first = datetime.now().replace(day=1)
    for k in range(months):
        ym = first.strftime('%Y%m')
        first = (first - timedelta(days=1)).replace(day=1)
        try:
            r = twse_get('https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST',
                         {'date': ym + '01', 'response': 'json'})
            rows = _parse_taiex_official(r.json(), ym)
        except Exception as e:
            print(f'官方大盤指數 {ym} 沒抓到：{type(e).__name__}')
            continue
        conn = get_conn()
        with conn:
            old = dict(conn.execute("SELECT date, close FROM prices WHERE code='TAIEX'"))
            for d, o, h, l, c in rows:
                if d not in old:
                    conn.execute('INSERT INTO prices (code, date, open, high, low, close, volume, value, '
                                 'change, change_pct) VALUES (?,?,?,?,?,?,0,0,0,0)', ('TAIEX', d, o, h, l, c))
                    added += 1
                    print(f'  [補齊] 大盤 {d}：{c:,.2f}')
                elif abs(old[d] - c) > 0.05:
                    conn.execute("UPDATE prices SET open=?, high=?, low=?, close=? WHERE code='TAIEX' AND date=?",
                                 (o, h, l, c, d))
                    fixed += 1
                    print(f'  [改正] 大盤 {d}：{old[d]:,.2f} → {c:,.2f}')
        conn.close()
        time.sleep(0.3)
    return added, fixed


def _parse_inst_amount(data, ymd):
    """
    解析證交所「三大法人買賣金額統計表」。ymd 是要求的日期 'YYYYMMDD'。
    回傳 (外資, 投信, 自營商) 買賣差額（元）；日期不是要求的那天、或少了哪一列，回傳 None。
    外資自營商已經算在自營商裡，不重複加（證交所附註）。
    """
    if data.get('stat') != 'OK' or str(data.get('date')) != ymd:
        return None
    if (data.get('fields') or [''])[-1] != '買賣差額':
        return None
    v = {}
    for name, *_rest, diff in data.get('data') or []:
        try:
            v[str(name).strip()] = int(str(diff).replace(',', ''))
        except ValueError:
            return None
    try:
        f = next(x for k, x in v.items() if k.startswith('外資及陸資'))
        d = sum(x for k, x in v.items() if k.startswith('自營商'))
        t, total = v['投信'], v['合計']
    except (StopIteration, KeyError):
        return None
    return (f, t, d) if abs(f + t + d - total) < 1000 else None


def fetch_inst_amount():
    """
    三大法人每天買賣多少錢（證交所官方金額）。缺哪天補哪天，第一次會補最近約 30 個交易日。
    最近抓過的兩天每次都重抓：下午 3 點多的第一版和晚上的最後版本不同（陷阱62）。
    回傳還缺幾天。
    """
    from database import save_inst_amount
    missing = _missing_trading_days('inst_amount', exclude_today=False)
    left = 0
    for d in sorted(set(missing) | set(_recheck_days('inst_amount'))):
        ymd = d.replace('-', '')
        try:
            v = _parse_inst_amount(twse_get('https://www.twse.com.tw/rwd/zh/fund/BFI82U',
                                            {'type': 'day', 'dayDate': ymd, 'response': 'json'}).json(), ymd)
        except Exception as e:
            print(f'  三大法人金額 {d} 沒抓到：{type(e).__name__}')
            v = None
        if v:
            save_inst_amount(d, *v)
        elif d in missing:
            left += 1
        time.sleep(0.8)
    if missing:
        print(f'三大法人買賣金額：補了 {len(missing) - left} 天，還缺 {left} 天')
    return left


def recalc_taiex_change(days=90):
    """補了中間的日子之後，隔天的漲跌要重算（原本是跟更早的一天比）。"""
    from database import get_conn
    conn = get_conn()
    with conn:
        rows = conn.execute("SELECT date, close, change, change_pct FROM prices WHERE code='TAIEX' "
                            'ORDER BY date DESC LIMIT ?', (days + 1,)).fetchall()[::-1]
        for a, b in zip(rows, rows[1:]):
            chg = round(b[1] - a[1], 2)
            pct = round(chg / a[1] * 100, 2)
            if abs((b[2] or 0) - chg) > 0.02 or abs((b[3] or 0) - pct) > 0.01:
                conn.execute("UPDATE prices SET change=?, change_pct=? WHERE code='TAIEX' AND date=?",
                             (chg, pct, b[0]))
    conn.close()


def _fmtqik_fetch_month(date_str, conn):
    """
    抓取單一月份的 FMTQIK 資料並更新 DB。
    date_str 格式：YYYYMMDD（取當月任意一天，通常用 01）。
    回傳更新筆數。
    """
    url = f'https://www.twse.com.tw/exchangeReport/FMTQIK?response=json&date={date_str}'
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        data = r.json()
    except Exception as e:
        print(f'FMTQIK {date_str} 失敗：{e}')
        return 0

    if data.get('stat') != 'OK':
        return 0

    updated = 0
    for row in data.get('data', []):
        try:
            date_std = twse_date_to_std(row[0])
            if not date_std or len(date_std) < 8:
                continue
            value_b  = float(str(row[2]).replace(',', '')) / 1e8   # 成交金額 元 → 億元
            volume_b = float(str(row[1]).replace(',', '')) / 1e8   # 成交股數 股 → 億股
            conn.execute(
                'UPDATE prices SET value=?, volume=? WHERE code=? AND date=?',
                (value_b, volume_b, 'TAIEX', date_std)
            )
            if conn.execute('SELECT changes()').fetchone()[0] > 0:
                updated += 1
            elif len(row) > 4 and date_std >= (datetime.now() - timedelta(days=60)).strftime('%Y-%m-%d'):
                # 第二道：前面兩個來源都沒有這一天，至少把官方收盤價補進來。
                # 這裡沒有開高低，先都填收盤價；漲跌由 recalc_taiex_change() 算
                close = clean_num(row[4])
                if close > 0:
                    conn.execute('INSERT INTO prices (code, date, open, high, low, close, volume, value, '
                                 'change, change_pct) VALUES (?,?,?,?,?,?,?,?,0,0)',
                                 ('TAIEX', date_std, close, close, close, close, volume_b, value_b))
                    updated += 1
                    print(f'  [補齊] 大盤 {date_std}：{close:,.2f}（只有收盤價）')
        except Exception:
            continue
    return updated


def fetch_market_volume(months=12):
    """
    從 TWSE FMTQIK 補正 TAIEX 的 value（成交金額 億元）和 volume（成交股數 億股）。
    預設補全近 months 個月，修正 yfinance 原始值單位錯誤的歷史資料。
    """
    from database import get_conn
    from datetime import datetime, timedelta

    conn = get_conn()
    total = 0
    now   = datetime.now()

    # 逐月補抓（最近月份在最後，確保最新資料是最終狀態）
    seen_months = set()
    for i in range(months - 1, -1, -1):
        # 往前推 i 個月（近似：30天 × i）
        target = now - timedelta(days=30 * i)
        ym = target.strftime('%Y%m')
        if ym in seen_months:
            continue
        seen_months.add(ym)
        date_str = target.strftime('%Y%m01')
        updated  = _fmtqik_fetch_month(date_str, conn)
        if updated:
            print(f'FMTQIK {ym}：補正 {updated} 筆')
        time.sleep(0.3)   # 不要太快打 TWSE

    conn.commit()
    conn.close()
    print(f'FMTQIK 成交金額補正完成（近 {months} 個月）')


if __name__ == '__main__':
    fetch_all()


# ── 公司主要經營業務（2026-11-24 新增，純資訊顯示）──────────
_MOPS_T05ST03_URL = 'https://mopsov.twse.com.tw/mops/web/ajax_t05st03'


def _parse_t05st03(html, code):
    """從公開資訊觀測站「公司基本資料」頁取出「主要經營業務」。

    回傳 (text, err)。守衛（陷阱41 的教訓：回傳的必須是要求的那一家）：
      ① 頁面要出現「主要經營業務」
      ② 頁面要出現要求的公司代號，否則當成查錯公司、不寫入
    """
    import re as _re
    import html as _html
    if '查詢過於頻繁' in html or 'TOO MANY' in html.upper():
        return None, '公開資訊觀測站回「查詢過於頻繁」，稍後再試'
    if '主要經營業務' not in html:
        return None, '回應裡找不到「主要經營業務」（網站改版或查無此公司）'
    if code not in html:
        return None, f'回應裡找不到公司代號 {code}，可能查到別家，不寫入'
    m = _re.search(r'主要經營業務\s*</t[hd]>\s*<td[^>]*>(.*?)</td>', html, _re.S)
    if not m:
        return None, '找到「主要經營業務」標題，但解析不到內容（版面可能改了）'
    txt = _re.sub(r'<br\s*/?>', '\n', m.group(1), flags=_re.I)
    txt = _re.sub(r'<[^>]+>', '', txt)
    txt = _html.unescape(txt).replace('\xa0', ' ')
    lines = [' '.join(l.split()) for l in txt.splitlines()]
    txt = '\n'.join(l for l in lines if l)
    if not txt:
        return None, '「主要經營業務」欄位是空的'
    return txt, None


def fetch_company_business(code):
    """抓單一公司的「主要經營業務」並存進 company_profile。回傳 (text, err)。"""
    from database import save_company_business
    form = {'encodeURIComponent': 1, 'step': 1, 'firstin': 1, 'off': 1,
            'queryName': 'co_id', 'inpuType': 'co_id', 'TYPEK': 'all', 'co_id': code}
    try:
        r = requests.post(_MOPS_T05ST03_URL, data=form, headers=HEADERS, timeout=20)
    except Exception as e:
        return None, f'連線失敗：{e}'
    if r.status_code != 200:
        return None, f'HTTP {r.status_code}'
    html = r.content.decode('utf-8', errors='replace')
    if '主要經營業務' not in html:                     # 舊頁面偶爾是 Big5
        html = r.content.decode('cp950', errors='replace')
    txt, err = _parse_t05st03(html, code)
    if txt:
        save_company_business(code, txt)
    return txt, err
