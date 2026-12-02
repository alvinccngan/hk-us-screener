#!/usr/bin/env python3
"""每日更新：生成 site/data.json、klines.json、etf.json、meta.json、scores_hist.json。

用法：
  python scripts/update_data.py --out site [--prev prev_data.json] [--mock DIR]
  --prev  上一版 data.json（失敗時沿用舊值；由 workflow 從線上網頁下載）
  --mock  離線測試：用 DIR 內的 klines.json + data.json 模擬 Yahoo（不連網）

數據源：Yahoo Finance（yfinance）。若檢查不合格，以非 0 結束，workflow 會失敗並通知你，不會發布。
"""
import argparse, json, math, os, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import indicators as I

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ETFS = [('XLK','科技'),('XLV','醫療保健'),('XLF','金融'),('XLY','非必需消費'),('XLP','必需消費'),('XLE','能源'),
        ('XLI','工業'),('XLB','原材料'),('XLU','公用事業'),('XLRE','房地產'),('XLC','通訊服務'),
        ('TLT','20年+美債'),('GLD','黃金'),('CIBR','網絡安全'),('IGV','軟件')]
BENCH = {'HK': '^HSI', 'US': 'SPY'}
KEEP, PRE = 370, 120   # 每隻保留 370 根日K，另存更早 120 個收市價（供 MA200）

def ysym(m, c):
    return f'{int(c):04d}.HK' if m == 'HK' else c.replace('.', '-')

def num(x, nd=3):
    try:
        if x is None or (isinstance(x, float) and math.isnan(x)): return None
        return round(float(x), nd)
    except Exception:
        return None

# ---------------------------------------------------------------- providers
class YahooProvider:
    def __init__(self):
        import yfinance as yf
        self.yf = yf

    def history(self, syms, period='3y'):
        """回傳 {sym: dict(o,h,l,c,v,d)}，各為 numpy 陣列（由舊到新），已前復權。"""
        out = {}
        B = 80
        for i in range(0, len(syms), B):
            batch = syms[i:i + B]
            for attempt in range(3):
                try:
                    df = self.yf.download(batch, period=period, interval='1d', auto_adjust=True,
                                          group_by='ticker', threads=True, progress=False)
                    break
                except Exception as e:
                    print('download retry', attempt, e, file=sys.stderr); time.sleep(5 * (attempt + 1)); df = None
            if df is None: continue
            for s in batch:
                try:
                    x = df[s] if len(batch) > 1 else df
                    x = x.dropna(subset=['Close', 'Open', 'High', 'Low'])
                    if len(x) < 30: continue
                    out[s] = dict(o=x['Open'].values, h=x['High'].values, l=x['Low'].values, c=x['Close'].values,
                                  v=x['Volume'].fillna(0).values, d=[t.strftime('%y%m%d') for t in x.index])
                except Exception:
                    pass
            time.sleep(1)
        return out

    def info(self, syms):
        def one(s):
            for a in range(3):
                try:
                    return s, self.yf.Ticker(s).info
                except Exception:
                    time.sleep(2 * (a + 1))
            return s, {}
        with ThreadPoolExecutor(6) as ex:
            return dict(ex.map(one, syms))

class MockProvider:
    """離線測試：由現有 klines.json / data.json 模擬 Yahoo 的返回格式。"""
    def __init__(self, d):
        self.dir = d
        self.kl = json.load(open(os.path.join(d, 'klines.json')))
        self.old = {o['m'] + '.' + o['c']: o for o in json.load(open(os.path.join(d, 'data.json')))}
        self.rev = {}
    def _key(self, s):
        if s.endswith('.HK'): return 'HK.' + s[:-3].zfill(5)
        return 'US.' + s.replace('-', '.')
    def history(self, syms, period=None):
        out = {}
        for s in syms:
            k = self._key(s)
            if s == '^HSI': k = 'HK.800000'
            if s == 'SPY': k = 'US.SPY'
            if s in [e for e, _ in ETFS]: k = 'US.' + s
            if s in ('^HSI', 'SPY'):
                bj = json.load(open(os.path.join(self.dir, 'bench.json')))['HK' if s == '^HSI' else 'US']
                xs = [0, 20, 60, 120, 250, 300]; ys = [100.0] + [100 / (1 + bj['r%d' % n] / 100) for n in (20, 60, 120, 250)] + [100 / (1 + bj['r250'] / 100)]
                c = np.interp(np.arange(300), [300 - 1 - x for x in xs][::-1], ys[::-1])
                out[s] = dict(o=c, h=c, l=c, c=c, v=np.ones(300), d=['261127'] * 300); continue
            if s in [e for e, _ in ETFS]:   # 測試用：隨機漫步
                rg = np.random.default_rng(abs(hash(s)) % 1000); n = 520
                c = 100 * np.exp(np.cumsum(rg.normal(0, .01, n))); hi = c * 1.01; lo = c * .985
                days = [dt.date(2026, 11, 27) - dt.timedelta(days=int(k)) for k in range(int(n * 1.5))]
                days = [x for x in days if x.weekday() < 5][:n][::-1]
                out[s] = dict(o=c * (1 + rg.normal(0, .004, n)), h=hi, l=lo, c=c, v=rg.uniform(1e6, 3e6, n), d=[x.strftime('%y%m%d') for x in days]); continue
            v = self.kl.get(k)
            if not v: continue
            b = v['b']; pre = v['p']
            n = len(pre)
            c = np.array(list(pre) + [x[4] for x in b], float)
            o = np.array([x[1] for x in b], float); h = np.array([x[2] for x in b], float); l = np.array([x[3] for x in b], float)
            pad = np.full(n, np.nan)
            vol = np.array([x[5] * 1e6 / max((x[2] + x[3] + x[4]) / 3, 1e-9) for x in b])
            d = ['000000'] * n + [str(x[0]) for x in b]
            out[s] = dict(o=np.concatenate([c[:n], o]), h=np.concatenate([c[:n], h]), l=np.concatenate([c[:n], l]),
                          c=c, v=np.concatenate([np.zeros(n), vol]), d=d)
        return out
    def info(self, syms):
        res = {}
        for s in syms:
            o = self.old.get(self._key(s))
            if s in [e for e, _ in ETFS]: res[s] = {'totalAssets': 5e10}; continue
            if not o: res[s] = {}; continue
            res[s] = dict(marketCap=(o['mc'] or 0) * 1e9, trailingPE=o['pe'], priceToBook=o['pb'],
                          dividendRate=(o['dy'] or 0) * o['px'] / 100, regularMarketPrice=o['px'],
                          returnOnEquity=(o['roe'] or 0) / 100 if o['roe'] is not None else None,
                          revenueGrowth=o['rg'] / 100 if o['rg'] is not None else None,
                          earningsGrowth=o['pg'] / 100 if o['pg'] is not None else None,
                          debtToEquity=(o['db'] / (100 - o['db']) * 100) if o['db'] not in (None, 100) else None,
                          shortPercentOfFloat=(o['sp'] / 100) if o.get('sp') is not None else None,
                          shortRatio=o.get('dtc'))
        return res

# ---------------------------------------------------------------- core
def build_stock(u, h, info, bench, prev, tv=None):
    tv = tv or {}
    c = np.asarray(h['c'], float)
    if len(c) < 130: return None
    px = float(c[-1])
    m = {n: I.sma(c, n) for n in (5, 10, 20, 30, 60, 120, 250)}
    dif, dea, hist, mx = I.macd(c)
    rs = {n: I.ret(c, n) for n in (1, 5, 20, 60, 120, 250)}
    turn = np.asarray(h['v'], float) * c
    t5, t60 = turn[-5:].sum(), turn[-60:].sum()
    o = {'c': u['c'], 'n': u['n'], 'm': u['m']}
    mc = info.get('marketCap')
    price = info.get('regularMarketPrice') or info.get('currentPrice') or px
    dr = info.get('dividendRate'); dy = (dr / price * 100) if dr and price else (0 if info else None)
    de = info.get('debtToEquity')
    db = (de / (100 + de) * 100) if de is not None and de >= 0 else None
    def pct(x): return None if x is None else x * 100
    tdb = (tv['de'] / (1 + tv['de']) * 100) if tv.get('de') is not None and tv['de'] >= 0 else None   # TV 的 D/E 為倍數
    pick = lambda k, y: tv.get(k) if tv.get(k) is not None else y                                       # TV 優先，缺失才用 Yahoo
    fund = dict(mc=num(mc / 1e9, 2) if mc else None, pe=num(pick('pe', info.get('trailingPE'))), pb=num(pick('pb', info.get('priceToBook'))),
                dy=num(pick('dy', dy)), roe=num(pick('roe', pct(info.get('returnOnEquity')))), rg=num(pick('rg', pct(info.get('revenueGrowth')))),
                pg=num(pick('pg', pct(info.get('earningsGrowth')))), db=num(tdb if tdb is not None else db))
    for k, v in fund.items():          # 失敗/缺失 → 沿用上一版
        if v is None and prev: v = prev.get(k)
        o[k] = v
    o.update(px=num(px, 3), r5=num(rs[5]), r20=num(rs[20]), r60=num(rs[60]), r120=num(rs[120]), r250=num(rs[250]),
             vr=num(t5 / t60 * 12) if t60 else None, mx=mx, ma=I.ma_bull(m[5], m[10], m[20], m[30], m[60]), ix=u.get('ix', []),
             rsi=num(pick('rsi', I.rsi(c))), dif=num(pick('dif', dif)), dea=num(pick('dea', dea)), hist=num(pick('hist', hist)))
    for n in (5, 10, 20, 30, 60, 120, 250): o['m%d' % n] = num(m[n], 3)
    o['lp'] = o['cp'] = o['px']; o['d1'] = num(rs[1])
    b = bench
    for n in (20, 60, 120, 250):
        o['x%d' % n] = num(rs[n] - b[n]) if rs[n] is not None and b.get(n) is not None else None
    if 'sp' in u:
        sp = info.get('shortPercentOfFloat'); dtc = info.get('shortRatio')
        o['sp'] = num(sp * 100) if sp is not None else (prev or {}).get('sp')
        o['dtc'] = num(dtc) if dtc is not None else (prev or {}).get('dtc')
    return o

def kline_of(h):
    n = len(h['c'])
    s = max(0, n - KEEP)
    b = []
    for i in range(s, n):
        tm = h['v'][i] * h['c'][i] / 1e6
        b.append([int(h['d'][i]), num(h['o'][i], 3), num(h['h'][i], 3), num(h['l'][i], 3), num(h['c'][i], 3),
                  int(round(tm)) if tm >= 100 else round(float(tm), 1)])
    p = [num(x, 3) for x in h['c'][max(0, s - PRE):s]]
    return {'b': b, 'p': p}

def etf_block(prov):
    syms = [e for e, _ in ETFS]
    H = prov.history(syms, '2y'); info = prov.info(syms)
    last = max(h['d'][-1] for h in H.values())
    weeks = None; rows = []
    for c, n in ETFS:
        h = H.get(c)
        if not h: continue
        cl = np.asarray(h['c'], float); op = np.asarray(h['o'], float); hi = np.asarray(h['h'], float); lo = np.asarray(h['l'], float); v = np.asarray(h['v'], float)
        dates = [dt.datetime.strptime(x, '%y%m%d').date() for x in h['d']]
        rng = np.where(hi - lo > 0, hi - lo, np.nan)
        clv = np.nan_to_num((2 * cl - hi - lo) / rng)
        flow = v * cl * clv / 1e6                          # 佔位：Chaikin 式資金流（百萬美元）
        big = np.where(v > np.convolve(v, np.ones(20) / 20, 'same') * 1.0, v * cl * np.sign(cl - op) / 1e6, 0)
        mons = sorted({d - dt.timedelta(days=d.weekday()) for d in dates})[-13:]
        if weeks is None: weeks = mons
        fi, fm = [], []
        for w in weeks:
            idx = [k for k, d in enumerate(dates) if w <= d < w + dt.timedelta(days=7)]
            fi.append(num(flow[idx].sum(), 2) if idx else 0.0); fm.append(num(big[idx].sum(), 2) if idx else 0.0)
        aum = (info.get(c) or {}).get('totalAssets')
        px = float(cl[-1])
        rr = lambda k: num(I.ret(cl, k), 2)
        rows.append({'c': c, 'n': n, 'aum': num((aum or 0) / 1e9, 2), 'units': num((aum or 0) / px / 1e6, 2), 'px': num(px, 2),
                     'r5': rr(5), 'r20': rr(20), 'r60': rr(60), 'r120': rr(120), 'r250': rr(250), 'pr': 0, 'i': fi, 'm': fm})
    asof = dt.datetime.strptime(last, '%y%m%d').strftime('%Y-%m-%d')
    return {'asof': asof, 'weeks': [w.strftime('%m-%d') for w in weeks or []], 'etfs': rows,
            'src': '資金流為根據每日價量推算的估算值（Chaikin 式資金流；「大單」為高於20日均量日子的方向成交額），'
                   '不是基金的申購贖回，亦與 Futu 的大單統計不同，只宜看方向。'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'site'))
    ap.add_argument('--prev'); ap.add_argument('--mock'); ap.add_argument('--no-tv', action='store_true')
    a = ap.parse_args()
    uni = json.load(open(os.path.join(ROOT, 'universe.json'), encoding='utf-8'))
    prev = {}
    if a.prev and os.path.exists(a.prev):
        try:
            prev = {o['m'] + '.' + o['c']: o for o in json.load(open(a.prev, encoding='utf-8'))}
        except Exception as e:
            print('prev 讀取失敗，略過：', e, file=sys.stderr)
    prov = MockProvider(a.mock) if a.mock else YahooProvider()
    syms = {u['m'] + '.' + u['c']: ysym(u['m'], u['c']) for u in uni}
    allsyms = list(syms.values()) + list(BENCH.values())
    print('下載價格…', len(allsyms)); H = prov.history(allsyms)
    print('下載基本面…'); INFO = prov.info(list(syms.values()))
    TV = {}
    if not a.mock and not a.no_tv:
        try:
            import tv_data; TV = tv_data.fetch(uni)
        except Exception as e:
            print('TradingView 失敗，全部用 Yahoo：', repr(e)[:200], file=sys.stderr)
        if len(TV) < 0.8 * len(uni):
            print(f'TradingView 只匹配 {len(TV)}/{len(uni)}（<80%），整體退回 Yahoo', file=sys.stderr); TV = {}
    # 基準回報
    bench = {}
    for m, s in BENCH.items():
        h = H.get(s)
        if not h: sys.exit(f'FAIL: 基準 {s} 取不到')
        bench[m] = {n: I.ret(np.asarray(h['c'], float), n) for n in (20, 60, 120, 250)}
    # 基本面（pe/pb/dy/roe/rg/pg/db）優先用 Claude 版每日推送的 Futu 數字（site/fundamentals.json，不超過 6 日）；股價、K線、技術指標仍由 TradingView／Yahoo 計算
    FUND = {}
    try:
        fp = os.path.join(ROOT, 'site', 'fundamentals.json')
        if os.path.exists(fp):
            ff = json.load(open(fp, encoding='utf-8'))
            fage = (dt.date.today() - dt.datetime.strptime(ff['asof'], '%Y-%m-%d').date()).days
            if str(ff.get('src', '')).startswith('Futu') and fage <= 6 and len(ff.get('d', {})) >= 300:
                FUND = ff['d']; print('基本面：使用 Futu 版（', ff['asof'], '，', len(FUND), '隻）')
            else: print('Futu 基本面檔過舊或不合格，沿用 TradingView／Yahoo', file=sys.stderr)
    except Exception as e:
        print('Futu 基本面讀取失敗，沿用 TradingView／Yahoo：', e, file=sys.stderr)
    data, kl, miss = [], {}, []
    for u in uni:
        k = u['m'] + '.' + u['c']; s = syms[k]
        h = H.get(s)
        if not h: miss.append(k); continue
        o = build_stock(u, h, INFO.get(s) or {}, bench[u['m']], prev.get(k), TV.get(k))
        if not o: miss.append(k); continue
        for fk, fv in (FUND.get(k) or {}).items():
            if fk in ('pe', 'pb', 'dy', 'roe', 'rg', 'pg', 'db') and fv is not None: o[fk] = fv
        data.append(o); kl[k] = kline_of(h)
    # ---- 品質檢查
    fails = []
    if len(data) < 500: fails.append(f'股票數 {len(data)} < 500')
    if len(data) / len(uni) < 0.9: fails.append(f'成功比例 {len(data)/len(uni):.1%} < 90%')
    lastd = {}
    for k in kl: lastd.setdefault(k.split('.')[0], []).append(kl[k]['b'][-1][0])
    for m, ds in lastd.items():
        ref = max(ds); stale = sum(1 for x in ds if x < ref - 10)
        if stale / len(ds) > 0.1: fails.append(f'{m} 市場有 {stale}/{len(ds)} 隻K線落後超過10日')
    if prev:
        jumps = [(o['m'] + '.' + o['c'], prev[o['m'] + '.' + o['c']]['px'], o['px']) for o in data
                 if (o['m'] + '.' + o['c']) in prev and prev[o['m'] + '.' + o['c']].get('px')
                 and abs(o['px'] / prev[o['m'] + '.' + o['c']]['px'] - 1) > 0.4]
        if len(jumps) > 10: fails.append(f'{len(jumps)} 隻股價較上版變動超過 ±40%（可能數據錯誤或拆股）：{jumps[:5]}')
        elif jumps: print('提示：以下股票較上版變動超過 ±40%：', jumps)
    for f in fails: print('檢查失敗：', f, file=sys.stderr)
    if fails: sys.exit(1)
    os.makedirs(a.out, exist_ok=True)
    dump = lambda name, obj: open(os.path.join(a.out, name), 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, separators=(',', ':')))
    dump('data.json', data); dump('klines.json', kl)
    try:
        import score_hist
        for u in uni: u['_y'] = syms[u['m'] + '.' + u['c']]
        sh = score_hist.compute(H, uni, data, {m: H[sy]['c'] for m, sy in BENCH.items()})
        hb = sh.pop('hb', {})
        for o in data: o['hb'] = hb.get(o['m'] + '.' + o['c'], 0)      # 買入延續規則用：前一交易日是否處於買入
        dump('data.json', data)
        if len(sh['s']) >= 300: dump('scores_hist.json', sh)
        else: print('評分歷史股票數不足，略過：', len(sh['s']), file=sys.stderr)
    except Exception as e:
        print('評分歷史計算失敗，略過：', repr(e), file=sys.stderr)
    etf = None
    try:   # 優先用 Claude 版每日推送的 Futu ETF 資金流（repo 內 site/etf.json，src 以 Futu 開頭且不超過 6 日）
        ep = os.path.join(ROOT, 'site', 'etf.json')
        if os.path.exists(ep):
            fe = json.load(open(ep, encoding='utf-8'))
            age = (dt.date.today() - dt.datetime.strptime(fe['asof'], '%Y-%m-%d').date()).days
            if str(fe.get('src', '')).startswith('Futu') and len(fe.get('etfs', [])) >= 8 and age <= 6:
                fe['src'] = ('資金流來自 Futu（與 Claude 版相同，每日同步；「全部」為全部資金淨流入、「大單」為主力淨流入）。'
                             '不是基金的申購贖回。')
                etf = fe; print('ETF：使用 Futu 版（', fe['asof'], '）')
    except Exception as e:
        print('Futu ETF 讀取失敗，改用估算：', e, file=sys.stderr)
    if etf is None:
        try:
            etf = etf_block(prov)
        except Exception as e:
            print('ETF 資金流更新失敗，沿用舊檔：', e, file=sys.stderr); etf = None
    if etf and len(etf['etfs']) >= 8: dump('etf.json', etf)
    elif os.path.exists(os.path.join(ROOT, 'site', 'etf.json')) and a.out != os.path.join(ROOT, 'site'):
        import shutil; shutil.copy(os.path.join(ROOT, 'site', 'etf.json'), os.path.join(a.out, 'etf.json'))
    asof = max(max(v) for v in lastd.values())
    asof = dt.datetime.strptime(str(asof), '%y%m%d').strftime('%Y-%m-%d')
    dump('meta.json', {'asof': asof, 'src': (('TradingView（股價／技術指標）＋ Yahoo Finance（K線）' if TV else 'Yahoo Finance') + ('；基本面來自 Futu' if FUND else '')), 'tv': len(TV), 'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
                       'n': len(data), 'missing': miss})
    print(f'完成：{len(data)} 隻，缺 {len(miss)} 隻，數據日 {asof}')

if __name__ == '__main__':
    main()
