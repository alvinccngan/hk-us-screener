"""查欄位名與單位：息率候選欄位、樣本值。輸出 tests/tv_fields.json"""
import json
from tradingview_screener import Query, col
res = {}
cands = ['dividend_yield_recent', 'dividends_yield', 'dividends_yield_current', 'dividend_yield_forward', 'dividends_per_share_fy',
         'dividends_per_share_fq', 'dividend_payout_ratio_ttm', 'dividends_yield_fy']
names = {'america': ['AAPL', 'MSFT', 'KO', 'XOM', 'JPM'], 'hongkong': ['700', '939', '5', '1398', '883']}
base = ['name', 'close', 'price_earnings_ttm', 'price_book_fq', 'return_on_equity', 'debt_to_equity',
        'total_revenue_yoy_growth_ttm', 'earnings_per_share_diluted_yoy_growth_ttm', 'Perf.Y', 'MACD.macd', 'MACD.signal', 'RSI']
ok = []
for f in cands:
    try:
        Query().set_markets('america').select('name', f).limit(1).get_scanner_data(); ok.append(f)
    except Exception as e:
        res.setdefault('bad', {})[f] = repr(e)[:100]
res['ok'] = ok
for mk, nm in names.items():
    try:
        _, df = Query().set_markets(mk).select(*base, *ok).where(col('name').isin(nm)).limit(20).get_scanner_data()
        res[mk] = json.loads(df.to_json(orient='records'))
    except Exception as e:
        res[mk + '_err'] = repr(e)[:300]
json.dump(res, open('tests/tv_fields.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])
