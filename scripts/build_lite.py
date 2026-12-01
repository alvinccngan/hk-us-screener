#!/usr/bin/env python3
"""由 site/ 生成「精簡獨立版」HTML：內嵌數據、不含K線、純 ASCII（避免電郵附件亂碼）。
用法：build_lite.py site OUT.html [SITE_URL]"""
import json, re, sys, os
site, out = sys.argv[1], sys.argv[2]
url = sys.argv[3] if len(sys.argv) > 3 else ''
s = open(os.path.join(site, 'index.html'), encoding='utf-8').read()
J = lambda n: json.load(open(os.path.join(site, n), encoding='utf-8'))
dj = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
a = "fetch('etf.json').then(function(r){return r.json()}).then(function(d){ETF=d;if(!$('vEtf').hidden)renderEtf()}).catch(function(){});"
b_start = "fetch('meta.json')"
b_end = "render();\n});"
i = s.index(b_start); j = s.index(b_end, i) + len(b_end)
assert s.count(a) == 1
k0 = s.index('/*KL*/'); k1 = s.index('/*KLEND*/') + len('/*KLEND*/')
s = s[:k0] + "KL={};KLLITE=1;function loadKL(){}" + s[k1:]
i = s.index(b_start); j = s.index(b_end, i) + len(b_end)
s = s[:i] + "META=" + dj(J('meta.json')) + ";load(" + dj(J('data.json')) + ",'內建數據');" + s[j:]
h_old = "fetch('scores_hist.json').then(function(r){return r.json()}).then(function(d){HIST=d;if(DATA.length)run()}).catch(function(){});"
assert s.count(h_old) == 1
hist = dj(J('scores_hist.json')) if os.path.exists(os.path.join(site, 'scores_hist.json')) else 'null'
s = s.replace(h_old, "HIST=" + hist + ";")
s = s.replace(a, "ETF=" + dj(J('etf.json')) + ";")
s = s.replace("SITEURL=''", "SITEURL=" + json.dumps(url), 1)
assert 'fetch(' not in s
# 純 ASCII：<script> 內用 \uXXXX，<style> 內用 CSS escape，其餘用 &#N;
def enc(t, mode):
    o = []
    for ch in t:
        c = ord(ch)
        if c < 128: o.append(ch)
        elif mode == 'js':
            if c < 0x10000: o.append('\\u%04x' % c)
            else:
                c -= 0x10000; o.append('\\u%04x\\u%04x' % (0xd800 + (c >> 10), 0xdc00 + (c & 0x3ff)))
        elif mode == 'css': o.append('\\%x ' % c)
        else: o.append('&#%d;' % c)
    return ''.join(o)
parts = re.split(r'(<script[^>]*>.*?</script>|<style[^>]*>.*?</style>)', s, flags=re.S)
res = []
for p in parts:
    m = re.match(r'(<(script|style)[^>]*>)(.*)(</\2>)$', p, re.S)
    if m: res.append(m.group(1) + enc(m.group(3), 'js' if m.group(2) == 'script' else 'css') + m.group(4))
    else: res.append(enc(p, 'html'))
r = ''.join(res).replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta http-equiv="Content-Type" content="text/html; charset=utf-8">', 1)
open(out, 'w', encoding='ascii').write(r)
print(out, len(r))
