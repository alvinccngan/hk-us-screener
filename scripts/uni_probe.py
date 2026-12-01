"""探測：TradingView 指數成份 symbolset，輸出 tests/uni_probe.json（各指數成份數與樣本）"""
import json
from tradingview_screener import Query, col
res = {}
cands = {
 'US': {'SPX': ['SYML:SP;SPX'], 'NDX': ['SYML:NASDAQ;NDX'], 'DJI': ['SYML:DJ;DJI'], 'SOX': ['SYML:NASDAQ;SOX', 'SYML:NASDAQ;SOXX', 'SYML:NASDAQ;SOX1']},
 'HK': {'HSI': ['SYML:HSI;HSI'], 'HSTECH': ['SYML:HSI;HSTECH', 'SYML:HSI;HSTECH1', 'SYML:HSI;HSTECH.HK'],
        'HSCI': ['SYML:HSI;HSCI', 'SYML:HSI;HSCI1', 'SYML:HSI;HSCI.HK', 'SYML:HSI;HSCOMP', 'SYML:HSI;HSCI_ALL']},
}
MK = {'US': 'america', 'HK': 'hongkong'}
for m, d in cands.items():
    for ix, syms in d.items():
        for s in syms:
            try:
                total, df = (Query().set_markets(MK[m]).set_index(s).select('name', 'description', 'close', 'market_cap_basic', 'market_cap_calc')
                             .limit(1000).get_scanner_data())
                res[f'{m}.{ix}.{s}'] = {'total': int(total), 'rows': len(df), 'sample': df.head(3)[['name', 'market_cap_basic']].to_dict('records')}
                break
            except Exception as e:
                res[f'{m}.{ix}.{s}'] = {'err': repr(e)[:150]}
json.dump(res, open('tests/uni_probe.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1)[:5000])
