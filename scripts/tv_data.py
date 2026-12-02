"""TradingView 數據（非官方 tradingview-screener）：一次查詢取回整個市場的指標與基本面。
任何失敗都回傳空 dict，由呼叫方退回 Yahoo。"""
import json, math, os, sys, time

FIELDS = ['name', 'RSI', 'MACD.macd', 'MACD.signal', 'price_earnings_ttm', 'price_book_fq', 'dividends_yield',
          'return_on_equity', 'debt_to_equity', 'total_revenue_yoy_growth_ttm',
          'earnings_per_share_diluted_yoy_growth_ttm']
MK = {'HK': 'hongkong', 'US': 'america'}

def _f(x):
    try:
        if x is None: return None
        x = float(x)
        return None if math.isnan(x) or math.isinf(x) else x
    except Exception:
        return None

def _scan(mk):
    """直接呼叫 TradingView scanner（與 tradingview-screener 套件相同的端點；套件已從 PyPI 下架，改用 requests）。回傳 list[dict]。"""
    import requests
    body = {'markets': [mk], 'symbols': {'query': {'types': []}, 'tickers': []}, 'options': {'lang': 'en'},
            'columns': FIELDS, 'sort': {'sortBy': 'market_cap_basic', 'sortOrder': 'desc'}, 'range': [0, 1500]}
    r = requests.post('https://scanner.tradingview.com/%s/scan' % mk, json=body, timeout=60,
                      headers={'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.tradingview.com', 'Referer': 'https://www.tradingview.com/'})
    r.raise_for_status()
    return [dict(zip(FIELDS, row['d'])) for row in r.json().get('data', [])]

def fetch(uni):
    """回傳 {'HK.00700': {rsi,dif,dea,pe,pb,dy,roe,db,rg,pg}, ...}；單位與 Yahoo 版一致（百分比）。"""
    want = {}
    for u in uni:
        key = u['c'].lstrip('0') if u['m'] == 'HK' else u['c'].replace('-', '.')
        want.setdefault(u['m'], {})[key] = u['m'] + '.' + u['c']
    out = {}
    for m, mk in MK.items():
        for attempt in range(3):
            try:
                rows = _scan(mk)
                break
            except Exception as e:
                print('TradingView', m, '重試', attempt, repr(e)[:200], file=sys.stderr); time.sleep(5 * (attempt + 1)); rows = None
        if rows is None: continue
        n = 0
        for r in rows:
            k = want.get(m, {}).get(str(r.get('name')))
            if not k: continue
            de = _f(r.get('debt_to_equity'))
            dif, dea = _f(r.get('MACD.macd')), _f(r.get('MACD.signal'))
            out[k] = dict(rsi=_f(r.get('RSI')), dif=dif, dea=dea,
                          hist=(2 * (dif - dea)) if dif is not None and dea is not None else None,
                          pe=_f(r.get('price_earnings_ttm')), pb=_f(r.get('price_book_fq')), dy=_f(r.get('dividends_yield')),
                          roe=_f(r.get('return_on_equity')), de=de,
                          rg=_f(r.get('total_revenue_yoy_growth_ttm')), pg=_f(r.get('earnings_per_share_diluted_yoy_growth_ttm')))
            n += 1
        print(f'TradingView {m}: 匹配 {n}/{len(want.get(m, {}))}')
    return out
