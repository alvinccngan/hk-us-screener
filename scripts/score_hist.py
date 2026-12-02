"""由日K重算「最近 N 個交易日」每隻股票的動能分(e1)與資金分(e2)，供網頁畫評分走勢。
說明：
- 每一天的百分位都是「當天、同一市場內」的橫截面排名（與網頁 prep() 的算法一致）。
- 基本面分(e3)用現時快照，不隨日子變，所以不在這裡存；網頁會用現時 e3 與你調整的權重合成綜合分。
- 這是用價格重算的估算：與網頁今天的分數同一公式，但最近 N 日的數字是回算，不是當日實際留下的快照。
輸出格式：{"n":30,"d":{"HK":[yymmdd..],"US":[..]},"s":{"HK.00700":[[e1..],[e2..]],...}}（各 N 個值，由舊到新）"""
import numpy as np, pandas as pd

def _ema(c, n):
    a = 2.0 / (n + 1); o = np.empty(len(c)); o[0] = c[0]
    for i in range(1, len(c)): o[i] = a * c[i] + (1 - a) * o[i - 1]
    return o

def _rsi(c, n=14):
    o = np.full(len(c), np.nan)
    if len(c) < n + 2: return o
    d = np.diff(c); up = np.clip(d, 0, None); dn = np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean(); o[n] = 100 if ad == 0 else 100 - 100 / (1 + au / ad)
    for i in range(n, len(d)):
        au = (au * (n - 1) + up[i]) / n; ad = (ad * (n - 1) + dn[i]) / n
        o[i + 1] = 100 if ad == 0 else 100 - 100 / (1 + au / ad)
    return o

def _sma(c, n):
    o = np.full(len(c), np.nan)
    if len(c) >= n:
        cs = np.cumsum(np.insert(c, 0, 0.0)); o[n - 1:] = (cs[n:] - cs[:-n]) / n
    return o

def _ret(c, n):
    o = np.full(len(c), np.nan)
    if len(c) > n: o[n:] = (c[n:] / c[:-n] - 1) * 100
    return o

def _feat(h, bench, N):
    c = np.asarray(h['c'], float)
    if len(c) < N + 130: return None
    t = np.asarray(h['v'], float) * c
    dif = _ema(c, 12) - _ema(c, 26); dea = _ema(dif, 9)
    f = dict(c=c, r5=_ret(c, 5), r20=_ret(c, 20), r60=_ret(c, 60), r120=_ret(c, 120), r250=_ret(c, 250),
             vr=_sma(t, 5) * 5 / (_sma(t, 60) * 60) * 12, m5=_sma(c, 5), m10=_sma(c, 10), m20=_sma(c, 20), m30=_sma(c, 30), m60=_sma(c, 60), m250=_sma(c, 250),
             dif=dif, dea=dea, hist=2 * (dif - dea), rsi=_rsi(c))
    for n in (20, 60, 120, 250):
        b = bench.get(n); r = f['r%d' % n]
        k = min(len(r), len(b))                     # 由尾部對齊
        x = np.full(len(r), np.nan); x[len(r) - k:] = r[len(r) - k:] - b[len(b) - k:]
        f['x%d' % n] = x
    return {k: v[-N:] for k, v in f.items()}

def _pct(M):
    """M: 股票 x 日；回傳各日橫截面百分位（NaN 保持 NaN）。與網頁 pctRank 相同（平均名次）。"""
    rk = pd.DataFrame(M).rank(axis=0, method='average').to_numpy()
    n = np.sum(~np.isnan(M), axis=0).astype(float)          # 每日有效股票數
    with np.errstate(invalid='ignore', divide='ignore'):
        out = (rk - 1) / (n - 1) * 100
    out = np.where(n[None, :] >= 2, out, np.where(np.isnan(M), np.nan, 50.0))
    return out

def _prank(vals):
    """與網頁 pctRank 相同（平均名次百分位）；vals 為已排序的有效值。"""
    return lambda v: 50.0 if len(vals) < 2 else ((np.searchsorted(vals, v, 'left') + np.searchsorted(vals, v, 'right') - 1) / 2) / (len(vals) - 1) * 100

def _e3_table(data):
    """現時快照的基本面分 e3（權重 33/34/33，同網頁預設）、認知優勢、沽空偏高。回傳 {key: (e3, cog, shortHi)}。"""
    out = {}
    for m in ('HK', 'US'):
        g = [o for o in data if o['m'] == m]
        def val(o, f):
            v = o.get(f)
            if v is None or (isinstance(v, float) and np.isnan(v)): return None
            if f in ('pe', 'pb') and v <= 0: return None
            return v
        rk = {}
        for f in ('pe', 'pb', 'dy', 'roe', 'rg', 'pg', 'db'):
            tab = np.sort(np.array([val(o, f) for o in g if val(o, f) is not None], float))
            rk[f] = _prank(tab)
        nz = lambda v: 50.0 if v is None else v
        for o in g:
            p = {f: (None if val(o, f) is None else rk[f](val(o, f))) for f in rk}
            nzl = lambda v: 15.0 if v is None else 100 - v
            V = .35 * nzl(p['pe']) + .25 * nzl(p['pb']) + .40 * nz(p['dy'])
            G = .5 * nz(p['rg']) + .5 * nz(p['pg'])
            Q = .6 * nz(p['roe']) + .4 * (50.0 if p['db'] is None else 100 - p['db'])
            e3 = (33 * V + 34 * G + 33 * Q) / 100
            pg, rg, roe = o.get('pg'), o.get('rg'), o.get('roe')
            cog = bool(((pg is not None and pg >= 20) or (rg is not None and rg >= 15)) and roe is not None and roe > 0)
            spv, dtc = o.get('sp'), o.get('dtc')
            shi = bool(spv is not None and (spv >= 2.5 or (dtc is not None and dtc >= 4)))
            out[m + '.' + o['c']] = (e3, cog, shi)
    return out

def compute(H, uni, data, bench_close, N=30, NL=320, NS=250):
    sp = {o['m'] + '.' + o['c']: o.get('sp') for o in data}
    bench = {m: {n: _ret(np.asarray(bc, float), n) for n in (20, 60, 120, 250)} for m, bc in bench_close.items()}
    lens = sorted(len(h['c']) for h in H.values() if h)
    if lens:                      # 歷史長度不足時自動縮短回算期（以第10百分位的K線長度為準，預設目標一年）
        NL = max(N + 2, min(NL, lens[len(lens) // 10] - 130)); NS = min(NS, NL - 2)
    res = {'n': N, 'nl': NS, 'd': {}, 's': {}, 'L': {}, 'hb': {}}
    dm = {o['m'] + '.' + o['c']: o for o in data}
    E3 = _e3_table(data)
    for m in ('HK', 'US'):
        keys, F = [], []
        for u in uni:
            if u['m'] != m: continue
            k = m + '.' + u['c']; h = H.get(u['_y'])
            if not h: continue
            f = _feat(h, bench[m], NL)
            if f: keys.append(k); F.append((f, h))
        if len(keys) < 20: continue
        ref = max(F, key=lambda t: t[1]['d'][-1])[1]
        dates = [int(x) for x in ref['d'][-NL:]]
        res['d'][m] = dates[-N:]
        g = lambda name: np.array([f[name] for f, _ in F])
        P = {n: _pct(g(n)) for n in ('r5', 'r20', 'r60', 'r120', 'r250', 'vr')}
        nz = lambda a: np.where(np.isnan(a), 50.0, a)
        mom = .25 * nz(P['r20']) + .30 * nz(P['r60']) + .25 * nz(P['r120']) + .20 * nz(P['r250'])
        px, m5, m20, m60, m250 = g('c'), g('m5'), g('m20'), g('m60'), g('m250')
        c = np.zeros_like(px); n_ = np.zeros_like(px)
        for a, b in ((px, m20), (px, m60), (m20, m60), (m60, m250), (m5, m20)):
            ok = ~(np.isnan(a) | np.isnan(b)); n_ += ok; c += ok & (a > b)
        maS = np.where(n_ > 0, c / np.where(n_ > 0, n_, 1) * 100, 50.0)
        dif, dea, hist, r = g('dif'), g('dea'), g('hist'), g('rsi')
        macdS = np.where(np.isnan(dif), 50.0, (dif > 0) * 30 + (dif > dea) * 40 + (hist > 0) * 30)
        rr = np.nan_to_num(r, nan=50.0)
        rsiS = np.where(np.isnan(r), 50.0, np.where(rr < 30, 20, np.where(rr < 50, 20 + (rr - 30) * 2, np.where(rr < 70, 60 + (rr - 50) * 2,
                np.where(rr < 80, 100 - (rr - 70) * 3, np.maximum(20, 70 - (rr - 80) * 3))))))
        rs = 0
        for key, w, cap in (('x20', .25, 10), ('x60', .30, 20), ('x120', .25, 30), ('x250', .20, 50)):
            v = np.clip(np.nan_to_num(g(key), nan=0.0), -cap, cap); rs = rs + w * (50 + v / cap * 50)
        e1 = .30 * mom + .15 * maS + .15 * macdS + .15 * rsiS + .25 * rs
        r5, vr = g('r5'), g('vr')
        e2 = .5 * nz(P['vr']) + .5 * nz(P['r5'])
        e2 = np.where((~np.isnan(r5)) & (r5 < 0) & (~np.isnan(vr)) & (vr > 1.3), e2 * .7, e2)
        spv = np.array([(sp.get(k) if sp.get(k) is not None else 0) for k in keys])
        e2 = np.where((spv >= 2)[:, None], e2 * .9, e2)
        # ---- 燈號歷史（半年）：逐日重算與網頁 score() 相同的規則；基本面(e3)、認知優勢、沽空沿用現時快照
        sc = lambda a, b: a
        c_, m10, m30, r20, r60, rsi_ = g('c'), g('m10'), g('m30'), g('r20'), g('r60'), g('rsi')
        up = (c_ > m60) & ~np.isnan(m60)
        e3 = np.array([E3.get(k, (50.0, False, False))[0] for k in keys])[:, None]
        cog = np.array([E3.get(k, (50.0, False, False))[1] for k in keys])[:, None]
        shi = np.array([E3.get(k, (50.0, False, False))[2] for k in keys])[:, None]
        score = (35 * e1 + 30 * e2 + 35 * e3) / 100
        tac = (nz(P['r60']) >= 70) & (~np.isnan(vr)) & (vr >= 1.2)
        strongT = (nz(P['r120']) >= 65) & up
        near20 = (~np.isnan(m20)) & (np.abs(c_ / np.where(m20 == 0, np.nan, m20) - 1) <= 0.03)
        pull = strongT & (((~np.isnan(r5)) & (r5 <= 0)) | near20)
        ma = (m5 > m10) & (m10 > m20) & (m20 > m30) & (m30 > m60)
        tec = strongT & (pull | ma | (dif > dea))
        edges = cog.astype(int) + tac.astype(int) + tec.astype(int)
        triple = (e1 >= 60) & (e2 >= 60) & (e3 >= 60)
        risk = (e1 < 30) & ~up
        dm60 = (c_ / np.where(m60 == 0, np.nan, m60) - 1) * 100
        hot = (~np.isnan(r)) & (r >= 80) & (dm60 > 25)
        brk = (~np.isnan(m60)) & (c_ < m60 * 0.97) & (dif < dea) & (r20 < 0) & (r60 < 0) & (e1 < 35)
        sell = risk | brk | hot
        fresh = (~sell) & up & (~shi) & triple
        # 買入「延續」規則（回測 G）：入場條件＝三項≥60＋站上MA60＋無賣出／沽空偏高；入場後持有，直至跌穿MA60或出現賣出信號才離場
        buy = np.zeros_like(fresh)
        for t in range(NL):
            buy[:, t] = fresh[:, t] | ((buy[:, t - 1] & up[:, t] & ~sell[:, t]) if t > 0 else False)
        strong = buy & (np.minimum(np.minimum(e1, e2), e3) >= 65)
        watch = (~buy) & (~sell) & (((edges >= 2) & up) | (pull & up & (score >= 55)) | (triple & ~up))
        state = np.where(sell, 4, np.where(strong, 3, np.where(buy, 2, np.where(watch, 1, 0))))
        for i, k in enumerate(keys):
            s_ = sp.get(k)
            e2i = e2[i]
            res['s'][k] = [[round(float(x), 1) for x in e1[i][-N:]], [round(float(x), 1) for x in e2i[-N:]]]
            st, tr = state[i], []
            res['hb'][k] = int(buy[i][-2]) if NL >= 2 else 0   # 前一交易日是否處於買入（供網頁延續規則使用）
            for j in range(NL - NS, NL):
                if j == NL - NS or st[j] != st[j - 1]:
                    tr.append([dates[j], int(st[j]), round(float((c_[i][-1] / c_[i][j] - 1) * 100), 1) if c_[i][j] else None])   # 第3項＝由該日至最新的股價變動%
            res['L'][k] = tr
    return res
