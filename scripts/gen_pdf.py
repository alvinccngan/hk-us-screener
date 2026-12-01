import json,sys,datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
# usage: gen_pdf.py lists.json etf.json comment.txt date out.pdf
L=json.load(open(sys.argv[1]));E=json.load(open(sys.argv[2]));comment=open(sys.argv[3],encoding='utf8').read().strip().split('\n')
date=sys.argv[4];out=sys.argv[5]
import glob
FP=(glob.glob('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')+glob.glob('/usr/share/fonts/**/*zenhei*.ttc',recursive=True)+glob.glob('/usr/share/fonts/**/*CJK*.ttc',recursive=True)+glob.glob('/System/Library/Fonts/*.ttc'))[0]
pdfmetrics.registerFont(TTFont('CJK',FP,subfontIndex=0))
pdfmetrics.registerFont(TTFont('CJKB',FP,subfontIndex=0))
def P(sz,bold=False,col=colors.black,lead=None):return ParagraphStyle('x',fontName='CJKB' if bold else 'CJK',fontSize=sz,leading=lead or sz*1.45,textColor=col)
H1=P(17,True,colors.HexColor('#12355b'));H2=P(12,True,colors.HexColor('#12355b'));B=P(9.2);S=P(7.6,False,colors.HexColor('#555555'));C=P(8)
UP=colors.HexColor('#c62828');DN=colors.HexColor('#1b873f')
def colr(v):return UP if v>0 else DN if v<0 else colors.black
def cell(t,col=colors.black,bold=False,al='LEFT'):
    st=ParagraphStyle('c',fontName='CJKB' if bold else 'CJK',fontSize=7.8,leading=10.5,textColor=col,alignment={'LEFT':0,'RIGHT':2,'CENTER':1}[al])
    return Paragraph(t,st)
SHORT={'動能弱且破MA60':'動能弱破MA60','跌穿MA60 3%+MACD死叉':'破MA60+死叉'}
def why(v):return '、'.join(SHORT.get(w,w) for w in v['why'])
def pct(v,d=2):return '–' if v is None else f'{v:+.{d}f}%'
def table(head,rows,widths,hl=colors.HexColor('#12355b')):
    d=[[cell(h,colors.white,True,'CENTER') for h in head]]+rows
    t=Table(d,colWidths=widths,repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),hl),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f3f6fa')]),('LINEBELOW',(0,0),(-1,-1),0.25,colors.HexColor('#d5dbe3')),('TOPPADDING',(0,0),(-1,-1),2.2),('BOTTOMPADDING',(0,0),(-1,-1),2.2),('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3)]))
    return t
def stock_rows(items,reason):
    rows=[]
    for v in items:
        rows.append([cell(v['c'],bold=True),cell(v['n']),cell(v['m'],al='CENTER'),cell(f"{v['cp']:,.2f}",al='RIGHT'),cell(pct(v['d1']),colr(v['d1'] or 0),al='RIGHT'),
          cell(f"{v['e'][0]}/{v['e'][1]}/{v['e'][2]}",al='CENTER'),cell(reason(v))])
    return rows
HEAD=['代碼','名稱','市場','收市價','當日%','技術/資金/基本面','信號原因']
W=[16*mm,32*mm,12*mm,20*mm,17*mm,27*mm,56*mm]
vals=list(L.values())
strong=sorted([v for v in vals if v['strong']],key=lambda v:-v['score'])
buy=sorted([v for v in vals if v['buy'] and not v['strong']],key=lambda v:-v['score'])
sell=sorted([v for v in vals if v['sell']],key=lambda v:(v['m'],-v['mc']))
watch=[v for v in vals if v['watch']]
doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=14*mm,rightMargin=14*mm,topMargin=14*mm,bottomMargin=14*mm,title='量化選股器每日報告 '+date)
st=[]
st.append(Paragraph('港美股量化選股器　每日報告',H1));st.append(Paragraph(f'日期 {date}（香港時間）　｜　股票池：港股 {sum(v["m"]=="HK" for v in vals)} 隻、美股 {sum(v["m"]=="US" for v in vals)} 隻',S));st.append(Spacer(1,4))
cnt=Table([[cell('強買入',bold=True,al='CENTER'),cell('買入',bold=True,al='CENTER'),cell('關注',bold=True,al='CENTER'),cell('賣出',bold=True,al='CENTER')],[cell(f'<font size=14>{len(strong)}</font>',al='CENTER'),cell(f'<font size=14>{len(buy)}</font>',al='CENTER'),cell(f'<font size=14>{len(watch)}</font>',al='CENTER'),cell(f'<font size=14>{len(sell)}</font>',al='CENTER')]],colWidths=[45*mm]*4,rowHeights=[6*mm,10*mm])
cnt.setStyle(TableStyle([('BOX',(0,0),(-1,-1),0.5,colors.HexColor('#12355b')),('INNERGRID',(0,0),(-1,-1),0.25,colors.HexColor('#cccccc')),('BACKGROUND',(0,0),(0,-1),colors.HexColor('#d7f0de')),('BACKGROUND',(1,0),(1,-1),colors.HexColor('#e8f6ec')),('BACKGROUND',(2,0),(2,-1),colors.HexColor('#fff4d1')),('BACKGROUND',(3,0),(3,-1),colors.HexColor('#fbdcdc'))]))
st+=[cnt,Spacer(1,8),Paragraph('數據點評',H2),Spacer(1,3)]
for ln in comment:
    if ln.strip():st+= [Paragraph(ln,B),Spacer(1,3)]
st.append(Paragraph('一、強買入（技術、資金、基本面三項分數均 ≥65，價 >MA60）',H2));st.append(Spacer(1,3))
st.append(table(HEAD,stock_rows(strong,why),W) if strong else Paragraph('今日沒有符合條件的強買入股票。',B))
st.append(Spacer(1,8));st.append(Paragraph('二、買入（三項分數均 ≥60，價 >MA60，無賣出及沽空偏高信號）',H2));st.append(Spacer(1,3))
st.append(table(HEAD,stock_rows(buy,why),W) if buy else Paragraph('今日沒有符合條件的買入股票。',B))
# ETF
st.append(Spacer(1,8));st.append(Paragraph('三、美股行業及跨資產 ETF 資金流（11隻 SPDR 行業 + TLT、GLD、CIBR、IGV）（單位：百萬美元，Futu 資金流向數據）',H2));st.append(Spacer(1,3))
wk=E['weeks'][-1]
rows=[]
for e in sorted(E['etfs'],key=lambda e:-sum(e['i'][-4:])):
    i4=sum(e['i'][-4:]);i13=sum(e['i']);sh=i4/(e['aum']*1000)*100
    rows.append([cell(e['c'],bold=True),cell(e['n']),cell(f"{e['aum']:.1f}",al='RIGHT'),cell(pct(e['r5'],1),colr(e['r5']),al='RIGHT'),cell(pct(e['r20'],1),colr(e['r20']),al='RIGHT'),cell(f"{e['i'][-1]:+,.0f}",colr(e['i'][-1]),al='RIGHT'),cell(f"{i4:+,.0f}",colr(i4),al='RIGHT'),cell(f"{i13:+,.0f}",colr(i13),al='RIGHT'),cell(f"{sh:+.2f}%",colr(sh),al='RIGHT')])
st.append(table(['ETF','板塊','規模(十億$)','5日','20日',f'最新週({wk})','近4週','近13週','4週佔規模'],rows,[14*mm,20*mm,22*mm,16*mm,16*mm,26*mm,20*mm,20*mm,20*mm]))
st.append(Paragraph('註：資金流為全部資金淨流入；排序按近4週淨流入由高至低；週為每週一起計，最新週為未完成週。',S))
# sell
st.append(PageBreak());st.append(Paragraph(f'四、賣出信號（共 {len(sell)} 隻，按市場及市值排序）',H2));st.append(Spacer(1,3))
st.append(table(HEAD,stock_rows(sell,why),W,hl=colors.HexColor('#8e1b1b')))
st.append(Spacer(1,10))
st.append(Paragraph('免責聲明：本報告由量化模型自動生成，僅作篩選工具，並非買賣建議。回測（23隻股票、約2.4年）結果統計上不顯著，信號集中於少數美股強勢股；賣出信號未見有效。紅色代表上升、綠色代表下跌（港股慣例）。信號燈號採「綠買紅賣」。',S))
def foot(c,d):
    c.saveState();c.setFont('CJK',7);c.setFillColor(colors.HexColor('#777777'));c.drawString(14*mm,8*mm,'港美股量化選股器 · '+date);c.drawRightString(A4[0]-14*mm,8*mm,f'第 {d.page} 頁');c.restoreState()
doc.build(st,onFirstPage=foot,onLaterPages=foot)
print('ok',out)
