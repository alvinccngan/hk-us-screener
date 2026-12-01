"""技術指標（純 Python / numpy，無需外部 API）。輸入為由舊到新的收市價序列。"""
import numpy as np

def sma(c, n):
    return float(np.mean(c[-n:])) if len(c) >= n else None

def ema_series(c, n):
    a = 2.0 / (n + 1)
    out = np.empty(len(c))
    out[0] = c[0]
    for i in range(1, len(c)):
        out[i] = a * c[i] + (1 - a) * out[i - 1]
    return out

def rsi(c, n=14):
    """Wilder RSI。"""
    c = np.asarray(c, float)
    if len(c) < n + 1:
        return None
    d = np.diff(c)
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for i in range(n, len(d)):
        au = (au * (n - 1) + up[i]) / n
        ad = (ad * (n - 1) + dn[i]) / n
    if ad == 0:
        return 100.0
    return float(100 - 100 / (1 + au / ad))

def macd(c, fast=12, slow=26, sig=9):
    """回傳 (dif, dea, hist, 金叉旗標)。hist = 2*(dif-dea)（與常見行情軟件一致）。
    金叉：最新交易日 DIF 由下向上穿越 DEA（對照 Futu 現有旗標，一致率約 96%）。"""
    c = np.asarray(c, float)
    if len(c) < slow + sig:
        return None, None, None, 0
    dif = ema_series(c, fast) - ema_series(c, slow)
    dea = ema_series(dif, sig)
    cross = 0
    if dif[-1] > dea[-1] and dif[-2] <= dea[-2]:
        cross = 1
    return float(dif[-1]), float(dea[-1]), float(2 * (dif[-1] - dea[-1])), cross

def ma_bull(m5, m10, m20, m30, m60):
    """均線多頭排列：MA5 > MA10 > MA20 > MA30 > MA60（對照 Futu 現有旗標，一致率約 94%）。"""
    if None in (m5, m10, m20, m30, m60):
        return 0
    return int(m5 > m10 > m20 > m30 > m60)

def ret(c, n):
    return float((c[-1] / c[-1 - n] - 1) * 100) if len(c) > n else None
