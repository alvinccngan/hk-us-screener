#!/usr/bin/env python3
"""由 Claude 版公開網頁取 Futu 數據（ETF 資金流、基本面、K線備份），不依賴 Claude 排程任務的 GitHub 寫入權限。
任何一步失敗都只記錄、不中斷：沿用倉庫內舊檔。輸出 site/etf.json、site/fundamentals.json、klines_claude.json、fetch_status.json"""
import json, os, sys, urllib.request, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://5ec1cee3-0858-4635-b20a-2b94e7a528b1.frame.claudeusercontent.com/'
st = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
def get(name, tmo=120):
    req = urllib.request.Request(BASE + name, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=tmo) as r:
        return r.read()
def J(name):
    return json.loads(get(name).decode('utf-8'))
try:
    e = J('etf.json')
    assert len(e['etfs']) >= 15 and all(len(x['i']) == 13 and len(x['m']) == 13 for x in e['etfs'])
    e['src'] = 'Futu'
    json.dump(e, open(os.path.join(ROOT, 'site', 'etf.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    st['etf'] = 'ok %s n=%d' % (e['asof'], len(e['etfs']))
except Exception as ex:
    st['etf'] = 'fail %r' % (ex,)
try:
    d = J('data.json'); m = J('meta.json')
    fd = {o['m'] + '.' + o['c']: {k: o.get(k) for k in ('pe', 'pb', 'dy', 'roe', 'rg', 'pg', 'db')} for o in d}
    assert len(fd) >= 650
    asof = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).strftime('%Y-%m-%d')
    json.dump({'asof': asof, 'src': 'Futu', 'd': fd}, open(os.path.join(ROOT, 'site', 'fundamentals.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    st['fund'] = 'ok n=%d meta=%s' % (len(fd), m.get('asof'))
except Exception as ex:
    st['fund'] = 'fail %r' % (ex,)
try:
    b = get('klines.json', 300); k = json.loads(b.decode('utf-8'))
    assert len(k) >= 600
    open(os.path.join(ROOT, 'klines_claude.json'), 'wb').write(b)
    last = max(v['b'][-1][0] for v in k.values() if v.get('b'))
    st['klines'] = 'ok n=%d last=%s' % (len(k), last)
except Exception as ex:
    st['klines'] = 'fail %r' % (ex,)
json.dump(st, open(os.path.join(ROOT, 'fetch_status.json'), 'w'), ensure_ascii=False)
print(st)
