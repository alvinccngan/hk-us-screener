#!/usr/bin/env python3
"""由新舊 data.json 生成：名單比較、數據點評、PDF、郵件正文。
用法：make_report.py --site site --prev prev_data.json --work build --site-url URL
需要：node（執行 lists.js）、reportlab + 中文字體（PDF）。"""
import argparse, json, os, re, subprocess, shutil, sys, datetime as dt
ap = argparse.ArgumentParser()
ap.add_argument('--site', default='site'); ap.add_argument('--prev'); ap.add_argument('--work', default='build')
ap.add_argument('--site-url', default='')
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(a.work, exist_ok=True)
J = lambda p: json.load(open(p, encoding='utf-8'))
html = open(os.path.join(a.site, 'index.html'), encoding='utf-8').read()
open(os.path.join(a.work, 'chk.js'), 'w', encoding='utf-8').write(re.findall(r'<script>(.*?)</script>', html, re.S)[-1])
shutil.copy(os.path.join(HERE, 'lists.js'), a.work)

def lists(src, out):
    subprocess.run(['node', 'lists.js', os.path.abspath(src), out], cwd=a.work, check=True, timeout=120)
    return J(os.path.join(a.work, out))

new = lists(os.path.join(a.site, 'data.json'), 'new_lists.json')
old = None
if a.prev and os.path.exists(a.prev):
    try: old = lists(a.prev, 'old_lists.json')
    except Exception as e: print('舊名單計算失敗，略過比較：', e, file=sys.stderr)
etf = J(os.path.join(a.site, 'etf.json')); meta = J(os.path.join(a.site, 'meta.json'))
V = list(new.values())
def sel(d, f): return sorted([v for v in d.values() if v[f]], key=lambda v: -v['score'])
strong, buy, sell, watch = sel(new, 'strong'), sel(new, 'buy'), sel(new, 'sell'), sel(new, 'watch')
key = lambda v: v['m'] + '.' + v['c']
def delta(f):
    if not old: return None, None
    n = {key(v) for v in new.values() if v[f]}; o = {key(v) for v in old.values() if v[f]}
    nm = lambda ks: [new[k]['n'] if k in new else old[k]['n'] for k in sorted(ks)]
    return nm(n - o), nm(o - n)
avg = lambda xs: sum(xs) / len(xs) if xs else 0
asof = meta['asof']
# ---------- 點評（只引用已算出的數字）
mk = []
for m, nm in (('HK', '港股'), ('US', '美股')):
    g = [v for v in V if v['m'] == m]
    mk.append(f"{nm}{len(g)}隻中{sum(1 for v in g if (v['d1'] or 0) > 0)}隻上升，平均當日升跌幅{avg([v['d1'] or 0 for v in g]):+.2f}%，價高於MA60的比例{avg([1 if v['up'] else 0 for v in g]) * 100:.0f}%，平均20日回報{avg([v['r20'] or 0 for v in g]):+.1f}%")
c1 = f"【市場概況】截至{asof}收市：" + '；'.join(mk) + '。'
names = lambda L: '、'.join(f"{v['n']}{v['c']}（綜合分{v['score']:.1f}，距MA60 {v['dm60']:+.1f}%，RSI {v['rsi']:.0f}）" for v in L)
add, drop = delta('buy')
chg = '' if add is None else f"（較上一版新增{'、'.join(add) or '無'}，掉出{'、'.join(drop) or '無'}）"
chase = [v['n'] for v in buy if v['dm60'] is not None and v['dm60'] > 10 and v['score'] < 65]
c2 = f"【買入信號】強買入{len(strong)}隻，買入{len(buy)}隻{chg}：" + (names(strong + buy) if strong or buy else '暫無') + '。' + (f"其中{'、'.join(chase)}已高出MA60超過10%且分數剛過門檻，留意追高風險。" if chase else '')
why = {}
for v in sell:
    for w in v['why']:
        w = re.sub(r'\s*[\d.]+%$', '', w); why[w] = why.get(w, 0) + 1
sadd, sdrop = delta('sell')
c3 = f"【賣出信號】賣出／減持名單{len(sell)}隻" + ('' if sadd is None else f"（新增{len(sadd)}隻、移出{len(sdrop)}隻）") + '。原因分佈：' + '、'.join(f"{k} {n}隻" for k, n in sorted(why.items(), key=lambda x: -x[1])) + '（一隻可有多個原因）。'
fl = []
for e in etf['etfs']:
    s4 = sum(e['i'][-4:]); fl.append((s4, e))
fl.sort(key=lambda x: -x[0])
inflow = [x for x in fl if x[0] > 0]; outflow = [x for x in fl if x[0] <= 0]
f = lambda x: f"{x[1]['n']}{x[1]['c']} {x[0]:+,.0f}百萬美元" + (f"（佔規模{x[0] / (x[1]['aum'] * 1000) * 100:.2f}%）" if x[1]['aum'] else '')
div = [f"{x[1]['n']}（近4週資金流{x[0]:+,.0f}，20日價格{x[1]['r20']:+.1f}%）" for x in fl if x[1]['r20'] is not None and (x[0] > 0) != (x[1]['r20'] > 0)]
c4 = '【ETF資金流】20隻美國ETF（11隻行業＋TLT/GLD/CIBR/IGV＋QQQ/SPY/SMH/VUG/VTV）近4週估算資金流由高到低：' + '、'.join(f(x) for x in inflow[:5]) + ('；流出：' + '、'.join(f(x) for x in outflow[:3]) if outflow else '') + '。' + (f"資金流與20日價格走勢背離：{'、'.join(div[:3])}。" if div else '資金流與價格走勢大致同向。') + '資金流為價量推算的估算值，只宜看方向。'
c5 = '回測不顯著（回測為加入相對大盤強弱前的版本），僅作篩選工具，非買賣建議。'
comment = '\n'.join([c1, c2, c3, c4]) + '\n'
open(os.path.join(a.work, 'comment.txt'), 'w', encoding='utf-8').write(comment + c5 + '\n')
# ---------- PDF
pdf = os.path.join(a.work, f'量化選股器每日報告_{asof}.pdf')
try:
    subprocess.run([sys.executable, os.path.join(HERE, 'gen_pdf.py'), os.path.join(a.work, 'new_lists.json'), os.path.join(a.site, 'etf.json'),
                    os.path.join(a.work, 'comment.txt'), asof, pdf], check=True, timeout=300)
except Exception as e:
    print('PDF 生成失敗：', e, file=sys.stderr); pdf = None
# ---------- 郵件正文
def row(v): return f"<tr><td>{v['c']}</td><td>{v['n']}</td><td align=right>{v['cp']:,.2f}</td><td align=right>{(v['d1'] or 0):+.2f}%</td><td align=right>{v['score']:.1f}</td></tr>"
tb = lambda L: ('<table cellpadding=3 style="border-collapse:collapse;font-size:13px"><tr style="background:#eef2f7"><th>代碼</th><th>名稱</th><th>收市價</th><th>當日</th><th>綜合分</th></tr>' + ''.join(row(v) for v in L) + '</table>') if L else '暫無'
body = f"""<div style="font-family:sans-serif;font-size:14px;line-height:1.6">
<p><b>港美股量化選股器 每日報告（數據截至 {asof} 收市）</b></p>
<p>網頁（含近一年K線圖、成交額、MA20/60/100/200、POC）：<a href="{a.site_url}">{a.site_url}</a></p>
<p>名單數量：強買入 {len(strong)} 隻、買入 {len(buy)} 隻、關注 {len(watch)} 隻、賣出／減持 {len(sell)} 隻。</p>
<p><b>強買入</b>：{tb(strong)}</p><p><b>買入</b>：{tb(buy)}</p>
<p>{c1}</p><p>{c2}</p><p>{c4}</p>
<p>附件：PDF 為每日報告；HTML 為精簡獨立版（毋須網絡，雙擊即可用瀏覽器開啟，含選股表和評分；不含K線圖，請用網頁連結查看K線）。</p>
<p style="color:#666">{c5}</p></div>"""
open(os.path.join(a.work, 'body.html'), 'w', encoding='utf-8').write(body)
open(os.path.join(a.work, 'subject.txt'), 'w', encoding='utf-8').write(f'量化選股器每日報告 {asof}（HKT）')
print('報告完成', 'PDF:' + str(pdf), f'強買入{len(strong)} 買入{len(buy)} 賣出{len(sell)}')
