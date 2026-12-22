# ════════════════════════════════════════
# scorer.py　個股分數（0～100）
#
# 三項各自從 50 分起算，依下面的條件加減，最後照權重合成總分。
# 2026-12-23：只改「說明文字」，加減分的條件和分數一個都沒動
#   （改版前後用全部股票比對過，分數完全相同）。
#   原本每個條件後面都接一句看法（「評價昂貴需謹慎」「反彈機率高」…），
#   那些話沒有驗證過，而且和真正的買賣規則互相打架。
#   現在只寫「數字」和「加減幾分」。
#   原本的「買進條件 / 出場條件監控」「目標價」也一併拿掉：
#   真正的規則只有兩條（見 rules_text.py），不看那些。
# ════════════════════════════════════════

from config import (WEIGHT_FUNDAMENTAL, WEIGHT_TECHNICAL, WEIGHT_CHIPS, GRADE)


# ── 有沒有達到門檻 ───────────────────────
def get_grade(score):
    for threshold in sorted(GRADE.keys(), reverse=True):
        if score >= threshold:
            return GRADE[threshold]
    return GRADE[0]


class _Tally:
    """從 50 分起算，記下每一條加減了幾分。"""

    def __init__(self):
        self.score = 50
        self.reasons = []

    def add(self, points, text):
        self.score += points
        self.reasons.append(f'{text}：{points:+d} 分' if points else f'{text}：不加不減')

    def result(self):
        return max(0, min(100, self.score)), self.reasons


# ── 獲利與配息 ───────────────────────────
def score_fundamental(fund):
    t = _Tally()
    pe  = fund.get('pe')
    pb  = fund.get('pb')
    div = fund.get('dividend_yield')
    eps = fund.get('eps_ttm')

    if pe and pe > 0:
        s = f'本益比 {pe:.1f} 倍'
        if   pe < 10: t.add(25,  f'{s}（低於 10 倍）')
        elif pe < 15: t.add(20,  f'{s}（10～15 倍）')
        elif pe < 20: t.add(10,  f'{s}（15～20 倍）')
        elif pe < 30: t.add(5,   f'{s}（20～30 倍）')
        elif pe < 50: t.add(-10, f'{s}（30～50 倍）')
        else:         t.add(-20, f'{s}（50 倍以上）')

    if div and div > 0:
        s = f'殖利率 {div:.2f}%'
        if   div > 6: t.add(20, f'{s}（超過 6%）')
        elif div > 5: t.add(15, f'{s}（5～6%）')
        elif div > 3: t.add(8,  f'{s}（3～5%）')
        elif div > 1: t.add(3,  f'{s}（1～3%）')
        else:         t.add(-5, f'{s}（1% 以下）')

    if pb and pb > 0:
        s = f'股價淨值比 {pb:.2f} 倍'
        if   pb < 1:   t.add(15,  f'{s}（低於 1 倍）')
        elif pb < 1.5: t.add(10,  f'{s}（1～1.5 倍）')
        elif pb < 3:   t.add(5,   f'{s}（1.5～3 倍）')
        elif pb < 5:   t.add(-5,  f'{s}（3～5 倍）')
        else:          t.add(-10, f'{s}（5 倍以上）')

    if eps is not None:
        s = f'近四季每股賺 {eps:.2f} 元'
        if   eps < 0:  t.add(-25, f'近四季每股虧 {abs(eps):.2f} 元')
        elif eps < 1:  t.add(-10, f'{s}（不到 1 元）')
        elif eps < 5:  t.add(3,   f'{s}（1～5 元）')
        elif eps < 15: t.add(8,   f'{s}（5～15 元）')
        elif eps < 30: t.add(12,  f'{s}（15～30 元）')
        else:          t.add(15,  f'{s}（30 元以上）')

    return t.result()


# ── 股價走勢 ─────────────────────────────
def score_technical(ind, close):
    t = _Tally()
    ma5  = ind.get('ma5')
    ma20 = ind.get('ma20')
    ma60 = ind.get('ma60')
    rsi  = ind.get('rsi')
    k    = ind.get('k')
    d    = ind.get('d')
    macd_dif  = ind.get('macd_dif')
    macd_def  = ind.get('macd_def')
    macd_hist = ind.get('macd_hist')
    vol_ratio = ind.get('vol_ratio')
    ma_trend  = ind.get('ma_trend')
    pos_65    = ind.get('pos_65')
    bias5     = ind.get('bias5')
    pos_250   = ind.get('pos_250')

    # 均線由上到下的順序（新股票沒有季線時，只比 5日線和月線）
    # q_txt：季線那一段
    q_hi = f'、季線 {ma60} 最低' if ma60 else ''
    q_lo = f'、季線 {ma60} 最高' if ma60 else ''
    mid = '居中' if ma60 else ''
    if ma_trend == 'bullish':
        t.add(20, f'5日線 {ma5} 最高、月線 {ma20} {mid or "最低"}{q_hi}')
    elif ma_trend == 'bearish':
        t.add(-20, f'5日線 {ma5} 最低、月線 {ma20} {mid or "最高"}{q_lo}')
    else:
        t.add(0, '5日線、月線、季線沒有照高低順序排好')

    # 收盤價和月線
    if ma20 and close:
        if   close > ma20 * 1.05: t.add(5,   f'收盤 {close} 比月線 {ma20} 高 5% 以上')
        elif close > ma20:        t.add(10,  f'收盤 {close} 在月線 {ma20} 上面（5% 以內）')
        elif close > ma20 * 0.95: t.add(-10, f'收盤 {close} 在月線 {ma20} 下面（5% 以內）')
        else:                     t.add(-20, f'收盤 {close} 比月線 {ma20} 低 5% 以上')

    if rsi:
        s = f'RSI {rsi}'
        if   rsi > 80:  t.add(-15, f'{s}（超過 80）')
        elif rsi > 70:  t.add(-5,  f'{s}（70～80）')
        elif rsi >= 40: t.add(10,  f'{s}（40～70）')
        elif rsi >= 30: t.add(5,   f'{s}（30～40）')
        else:           t.add(15,  f'{s}（低於 30）')

    if k and d:
        s = f'KD 的 K={k}、D={d}'
        if   k > 80 and k > d: t.add(-10, f'{s}（K 超過 80，而且 K 比 D 高）')
        elif k < 20 and k < d: t.add(10,  f'{s}（K 低於 20，而且 K 比 D 低）')
        elif k > d:            t.add(8,   f'{s}（K 比 D 高）')
        else:                  t.add(-8,  f'{s}（K 比 D 低）')

    if macd_dif and macd_def and macd_hist:
        s = f'MACD 的 DIF={macd_dif}、DEF={macd_def}'
        if   macd_dif > macd_def and macd_hist > 0: t.add(10,  f'{s}（DIF 比 DEF 高）')
        elif macd_dif < macd_def and macd_hist < 0: t.add(-10, f'{s}（DIF 比 DEF 低）')
        else:                                       t.add(0,   s)

    if vol_ratio:
        s = f'今天成交量是前 20 天平均的 {vol_ratio} 倍'
        if   vol_ratio > 2.0: t.add(10, s)
        elif vol_ratio > 1.5: t.add(8, s)
        elif vol_ratio > 1.0: t.add(5, s)
        elif vol_ratio > 0.8: t.add(0, s)
        else:                 t.add(-8, s)

    if pos_65 is not None:
        s = f'收盤在近三個月最低到最高之間的 {pos_65}% 位置'
        if   pos_65 > 80: t.add(-5, s)
        elif pos_65 > 50: t.add(5, s)
        elif pos_65 > 20: t.add(8, s)
        else:             t.add(12, s)

    if bias5 is not None:
        s = f'收盤比 5日線{"高" if bias5 >= 0 else "低"} {abs(bias5):.1f}%'
        if   bias5 > 8:  t.add(-8, f'{s}（高超過 8%）')
        elif bias5 > 5:  t.add(-5, f'{s}（高 5～8%）')
        elif bias5 < -8: t.add(8,  f'{s}（低超過 8%）')
        elif bias5 < -5: t.add(5,  f'{s}（低 5～8%）')

    if pos_250 is not None:
        s = f'收盤在近一年最低到最高之間的 {pos_250:.0f}% 位置'
        if   pos_250 > 90: t.add(-5, s)
        elif pos_250 < 10: t.add(5, s)

    return t.result()


# ── 法人與融資 ───────────────────────────
def score_chips(chips_list, ownership):
    if not chips_list:
        return 50, ['沒有法人買賣資料，這一項固定給 50 分']

    t = _Tally()
    recent5  = chips_list[-5:]
    recent20 = chips_list[-20:]
    foreign_net5  = sum(r.get('foreign_net', 0) for r in recent5)
    foreign_net20 = sum(r.get('foreign_net', 0) for r in recent20)
    trust_net5    = sum(r.get('trust_net',   0) for r in recent5)

    def _bs(who, days, n):
        return f'{who}近 {days} 個交易日{"買超" if n > 0 else "賣超"} {abs(n):,} 張'

    s = _bs('外資', 5, foreign_net5)
    if   foreign_net5 > 10000:  t.add(20, s)
    elif foreign_net5 > 3000:   t.add(12, s)
    elif foreign_net5 > 0:      t.add(5, s)
    elif foreign_net5 > -3000:  t.add(-5, s)
    elif foreign_net5 > -10000: t.add(-12, s)
    else:                       t.add(-20, s)

    t.add(8 if foreign_net20 > 0 else -8, _bs('外資', 20, foreign_net20))

    s = _bs('投信', 5, trust_net5)
    if   trust_net5 > 1000:  t.add(10, s)
    elif trust_net5 > 0:     t.add(5, s)
    elif trust_net5 < -1000: t.add(-10, s)
    else:                    t.add(-3, s)

    if len(chips_list) >= 20:
        margin_now = chips_list[-1].get('margin_balance', 0)
        margin_20  = chips_list[-20].get('margin_balance', 0)
        if margin_20 > 0:
            chg = (margin_now - margin_20) / margin_20 * 100
            s = (f'融資張數比 20 個交易日前{"多" if chg >= 0 else "少"} {abs(chg):.1f}%')
            if   chg < -10: t.add(10, s)
            elif chg < 0:   t.add(5, s)
            elif chg > 20:  t.add(-10, s)
            elif chg > 5:   t.add(-5, s)

    foreign_pct = ownership.get('foreign', 0)
    s = f'外資持有 {foreign_pct}% 的股票'
    if   foreign_pct > 60: t.add(10, s)
    elif foreign_pct > 40: t.add(6, s)
    elif foreign_pct > 20: t.add(3, s)
    else:                  t.add(-5, s)

    return t.result()


# ── 總分 ────────────────────────────────
def calc_total_score(fund_score, tech_score, chip_score):
    total = round(
        fund_score * WEIGHT_FUNDAMENTAL +
        tech_score * WEIGHT_TECHNICAL   +
        chip_score * WEIGHT_CHIPS
    )
    return max(0, min(100, total))


# ── 筆記頁的當日摘要 ─────────────────────
def generate_auto_note(code, name, close, total_score,
                       fund_score, tech_score, chip_score,
                       ind, fund, date=''):
    pe, div = fund.get('pe'), fund.get('dividend_yield')
    eps, ma20 = fund.get('eps_ttm'), ind.get('ma20')
    lines = [f'{name}（{code}）{date} 收盤 {close} 元，總分 {total_score}（{get_grade(total_score)}）',
             f'・股價走勢 {tech_score} 分　法人與融資 {chip_score} 分　獲利與配息 {fund_score} 分']
    if ma20:
        lines.append(f'・月線 {ma20} 元，收盤在月線{"上面" if close > ma20 else "下面"}')
    if eps:
        lines.append(f'・近四季每股{"賺" if eps > 0 else "虧"} {abs(eps):.2f} 元')
    if pe:
        lines.append(f'・本益比 {pe:.1f} 倍')
    if div:
        lines.append(f'・殖利率 {div:.2f}%')
    return '\n'.join(lines)


# ── 完整評分流程 ─────────────────────────
def full_score(prices, fund_data, chips_list, ownership, market_chg_5d=None):
    """market_chg_5d 已不使用，保留參數是為了不影響其他呼叫的地方。"""
    from indicators import calc_all

    if not prices:
        return None
    ind   = calc_all(prices)
    close = prices[-1]['close']
    fund  = fund_data[-1] if fund_data else {}     # 取最新一筆

    fund_score, fund_reasons = score_fundamental(fund)
    tech_score, tech_reasons = score_technical(ind, close)
    chip_score, chip_reasons = score_chips(chips_list, ownership)
    total = calc_total_score(fund_score, tech_score, chip_score)

    return {
        'date':         prices[-1].get('date', ''),
        'close':        close,
        'indicators':   ind,
        'fund':         fund,
        'fund_score':   fund_score,
        'tech_score':   tech_score,
        'chip_score':   chip_score,
        'total_score':  total,
        'grade':        get_grade(total),
        'fund_reasons': fund_reasons,
        'tech_reasons': tech_reasons,
        'chip_reasons': chip_reasons,
    }


if __name__ == '__main__':
    print('scorer.py 載入成功')
