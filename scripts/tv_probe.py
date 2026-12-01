"""測試：GitHub Actions 能否連到 TradingView screener，並取得多少隻股票的指標／基本面欄位。結果寫入 tests/tv_result.json"""
import json, time, sys, traceback
res = {'ts': time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}
try:
    from tradingview_screener import Query
except Exception as e:
    res['import_error'] = repr(e); json.dump(res, open('tests/tv_result.json', 'w'), ensure_ascii=False, indent=1); sys.exit(0)
import tradingview_screener
res['lib'] = getattr(tradingview_screener, '__version__', '?')
uni = json.load(open('universe.json', encoding='utf-8'))
want = {}
for u in uni:
    want.setdefault(u['m'], set()).add(u['c'].lstrip('0') if u['m'] == 'HK' else u['c'])
FIELDS = ['name', 'close', 'volume', 'market_cap_basic', 'RSI', 'MACD.macd', 'MACD.signal', 'SMA5', 'SMA10', 'SMA20', 'SMA30', 'SMA50', 'SMA100', 'SMA200',
          'price_earnings_ttm', 'price_book_fq', 'dividend_yield_recent', 'return_on_equity', 'debt_to_equity',
          'total_revenue_yoy_growth_ttm', 'earnings_per_share_diluted_yoy_growth_ttm', 'net_income_yoy_growth_fy',
          'Perf.W', 'Perf.1M', 'Perf.3M', 'Perf.6M', 'Perf.Y', 'relative_volume_10d_calc', 'average_volume_10d_calc', 'average_volume_60d_calc']
MK = {'HK': 'hongkong', 'US': 'america'}
out = {}
for m, mk in MK.items():
    r = {}
    t0 = time.time()
    try:
        total, df = (Query().set_markets(mk).select(*FIELDS).where().order_by('market_cap_basic', ascending=False).limit(1500).get_scanner_data())
        r['http_ok'] = True; r['total'] = int(total); r['rows'] = len(df); r['secs'] = round(time.time() - t0, 1)
        df['key'] = df['name'].astype(str)
        got = df[df['key'].isin(want[m])]
        r['universe'] = len(want[m]); r['matched'] = int(len(got))
        r['missing_examples'] = sorted(want[m] - set(got['key']))[:30]
        r['nonnull_rate_on_universe'] = {f: round(float(got[f].notna().mean()), 3) for f in FIELDS if f in got.columns and f != 'name'}
        r['sample'] = json.loads(got.head(4).to_json(orient='records'))
    except Exception as e:
        r['http_ok'] = False; r['error'] = (repr(e))[:600]; r['trace'] = traceback.format_exc()[-800:]
    out[m] = r
res['markets'] = out
# ETF + 候選欄位測試
etf = {}
try:
    total, df = Query().set_markets('america').select('name', 'close', 'market_cap_basic', 'aum' if False else 'close').where().limit(1).get_scanner_data()
except Exception:
    pass
cands = ['aum', 'fund_flows', 'fund_flows_1m', 'fundamental_currency_code', 'total_assets', 'nav', 'asset_class', 'fund_family', 'expense_ratio', 'etf_flows', 'net_flows', 'shares_outstanding', 'total_shares_outstanding_fundamental']
ok, bad = [], {}
for f in cands:
    try:
        Query().set_markets('america').select('name', f).limit(1).get_scanner_data(); ok.append(f)
    except Exception as e:
        bad[f] = repr(e)[:120]
res['candidate_fields_ok'] = ok; res['candidate_fields_bad'] = bad
try:
    names = ['TLT', 'GLD', 'CIBR', 'IGV', 'XLK']
    from tradingview_screener import col
    total, df = Query().set_markets('america').select('name', 'close', 'market_cap_basic', *ok).where(col('name').isin(names)).limit(20).get_scanner_data()
    res['etf_sample'] = json.loads(df.to_json(orient='records'))
except Exception as e:
    res['etf_error'] = repr(e)[:400]
json.dump(res, open('tests/tv_result.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: (v if k != 'markets' else {m: {kk: vv for kk, vv in x.items() if kk in ('http_ok', 'total', 'rows', 'matched', 'universe', 'error')} for m, x in v.items()}) for k, v in res.items() if k in ('lib', 'markets', 'candidate_fields_ok')}, ensure_ascii=False, indent=1))
