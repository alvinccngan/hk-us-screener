"""輸出美股指數成份（SPX/NDX/DJI/SOX）→ tests/us_members.json"""
import json
from tradingview_screener import Query
S = {'SPX': 'SYML:SP;SPX', 'NDX': 'SYML:NASDAQ;NDX', 'DJI': 'SYML:DJ;DJI', 'SOX': 'SYML:NASDAQ;SOX'}
out = {}
for ix, s in S.items():
    _, df = Query().set_markets('america').set_index(s).select('name', 'description', 'market_cap_basic').limit(1000).get_scanner_data()
    out[ix] = [{'c': r['name'], 'en': r['description'], 'mc': r['market_cap_basic'], 'tk': r['ticker']} for r in df.to_dict('records')]
    print(ix, len(df))
json.dump(out, open('tests/us_members.json', 'w'), ensure_ascii=False)
