"""Small extension of the existing viewer; each curve keeps its actual grid."""
from .brand import MARK, FAVICON
import base64,csv,html,io,json
from fractions import Fraction as Q
from pathlib import Path
from . import simplify_many,audit_many
from .many_codec import encode_many,decode_many,binary_sizes
from .many_cli import read_many_csv_text
COLORS=['#478bd9','#d68e44','#4ca88b','#ae81c2','#d6687d','#64a3b4','#a19e45','#7e87d0']

def examples():
    x=list(range(17));ys=[[20*c+(2 if i==2+3*c else 0) for i in x] for c in range(4)]
    s=io.StringIO();w=csv.writer(s);w.writerow(['x','A','B','C','D']);w.writerows(zip(x,*ys))
    return {'staggered':{'csv':s.getvalue(),'epsilon':0,'source':'Synthetic · 4'},
            'contact':{'csv':'x,A,B\n0,0,-1\n1,-2,0\n2,1,1\n5,0,1\n8,1,0\n','epsilon':1,'source':'Synthetic · 2'},
            'real':{'csv':(Path(__file__).with_name('assets')/'phase4-appliances.csv').read_text(encoding='utf-8'),'epsilon':.2,'source':'UCI Appliances · 2048–2175 · °C / min'}}

def chart(data,result,witness=None):
    x=data['x'];ys=data['series'];xl,xh=Q(x[0]),Q(x[-1]);yl,yh=min(Q(v) for y in ys for v in y),max(Q(v) for y in ys for v in y)
    pad=(yh-yl)/12 if yh!=yl else Q(1);yl-=pad;yh+=pad
    px=lambda v:42+float((Q(v)-xl)/(xh-xl))*466
    py=lambda v:234-float((Q(v)-yl)/(yh-yl))*210
    out=['<svg class="chart" viewBox="0 0 526 266" role="img" aria-label="Strict multi-curve output">']
    for k in range(5):
        v=yl+(yh-yl)*k/4;y=py(v)
        out.append(f'<line class="grid" x1="42" x2="508" y1="{y:.3f}" y2="{y:.3f}"/><text class="axis" x="37" y="{y+3:.3f}" text-anchor="end">{float(v):.3g}</text>')
    for k in range(3):
        t=xl+(xh-xl)*k/2;out.append(f'<text class="axis" x="{px(t):.3f}" y="255" text-anchor="middle">{float(t):.5g}</text>')
    for c,(original,curve) in enumerate(zip(ys,result['curves'])):
        color=COLORS[c]
        raw=' '.join(f'{px(t):.3f},{py(v):.3f}' for t,v in zip(x,original));points=' '.join(f'{px(t):.3f},{py(v):.3f}' for t,v in zip(curve['x'],curve['y']))
        out.append(f'<polyline fill="none" stroke="{color}" stroke-dasharray="3 4" opacity=".32" stroke-width="1" points="{raw}"/>')
        out.append(f'<polyline data-curve="{c}" fill="none" stroke="{color}" stroke-width="1.6" points="{points}"/>')
        for t,v in zip(curve['x'],curve['y']):out.append(f'<circle class="retained" data-curve="{c}" fill="{color}" cx="{px(t):.3f}" cy="{py(v):.3f}" r="2.3"/>')
    if witness:
        wx=px(Q(witness['x_exact']));out.append(f'<line stroke="var(--muted)" stroke-dasharray="2 3" x1="{wx:.3f}" x2="{wx:.3f}" y1="18" y2="234"/>')
    out.append('</svg>');return ''.join(out)

def view_result(data,result):
    blob=encode_many(result);decoded=decode_many(blob)
    if not audit_many(data,decoded,epsilon=result['epsilon'],relations=result['protected_relations'])['valid']:raise RuntimeError('decoded viewer data failed audit')
    return {'result':result,'binary':binary_sizes(result,blob),'encoded':base64.b64encode(blob).decode(),'svg':chart(data,result,result['solver']['stats'].get('first_conflict'))}

def compute_many_view(request):
    if not isinstance(request,dict):raise ValueError('request must be an object')
    text=request.get('csv');columns=request.get('columns')
    if not isinstance(text,str) or len(text.encode('utf-8'))>1024**2:raise ValueError('CSV exceeds 1 MiB')
    data=read_many_csv_text(text,columns,max_points=2048);eps=request.get('epsilon',0)
    objective=request.get('objective','vertices')
    if objective not in ('vertices','bytes'):raise ValueError('unknown objective')
    if objective=='bytes':
        from .byte_view import compute_byte_view
        return compute_byte_view(data,eps)
    independent=simplify_many(**data,epsilon=eps,time_limit=3,max_nodes=2000)
    common=simplify_many(**data,epsilon=eps,representation='common_original',method='common_exact',time_limit=3)
    w=independent['solver']['stats'].get('first_conflict')
    if w:
        from .audit import _curve
        w=dict(w);w['names']=[data['names'][i] for i in w['curves']];w['final_values_exact']=[str(_curve(c['x'],c['y'],'view').at(Q(w['x_exact']))) for c in [independent['curves'][i] for i in w['curves']]]
    return {'input':data,'independent':view_result(data,independent),'common':view_result(data,common),'witness':w}

LABELS={
 'zh':{'import':'导入 CSV','run':'计算','staggered':'错开折点','contact':'交叉与接触','real':'真实温度','independent':'独立网格','common':'共同网格','vertices':'总顶点','bytes':'文件大小','time':'总耗时','valid':'全关系通过','optimal':'已证最少','unknown':'最少点数未定','bounds':'点数界','witness':'冲突见证','before':'独立抽稀','after':'联合修复','required':'原关系','raw':'数据与审计','columns':'曲线','busy':'计算中…','export':'导出 CG04','light':'日间模式','dark':'夜间模式','epsilon':'每线误差，单值或逗号分隔','saved':'已保存结果','one':'当前输出','allpairs':'全部曲线对','subset':'指定曲线对','none':'没有保护关系','language':'语言'},
 'en':{'import':'Import CSV','run':'Run','staggered':'Staggered bends','contact':'Crossing & contact','real':'Real temperatures','independent':'Independent grids','common':'Common grid','vertices':'Total vertices','bytes':'File size','time':'Total time','valid':'All relations valid','optimal':'Proven minimum','unknown':'Minimum not proven','bounds':'Bounds','witness':'Conflict witness','before':'Separate simplification','after':'Joint repair','required':'Required','raw':'Data & audit','columns':'Curves','busy':'Computing…','export':'Export CG04','light':'Light mode','dark':'Dark mode','epsilon':'Per-curve errors, single or comma-separated','saved':'Saved result','one':'Current output','allpairs':'All curve pairs','subset':'Selected curve pairs','none':'No protected relations','language':'Language'},
 'ja':{'import':'CSV を読込','run':'計算','staggered':'異なる折点','contact':'交差と接触','real':'実測温度','independent':'独立グリッド','common':'共通グリッド','vertices':'総頂点','bytes':'ファイル容量','time':'総時間','valid':'全関係が有効','optimal':'最小と証明済み','unknown':'最小は未証明','bounds':'点数の上下界','witness':'衝突の証拠','before':'個別の間引き','after':'共同修復','required':'元の関係','raw':'データと監査','columns':'曲線','busy':'計算中…','export':'CG04 を出力','light':'ライトモード','dark':'ダークモード','epsilon':'各線の誤差・単一値またはカンマ区切り','saved':'保存済みの結果','one':'現在の出力','allpairs':'全曲線ペア','subset':'指定ペア','none':'保護関係なし','language':'言語'}}

def build_many_html(saved=None):
    from .demo import STYLE
    from .live import LIVE_STYLE
    boot={'examples':examples() if saved is None else {},'saved':saved,'labels':LABELS,'colors':COLORS}
    if saved is None:
        boot['examples']['byte_toy']={'csv':'x,A,B,C\n0,0,100,200\n1,1,103,203\n2,2,106,202\n3,3,104.5,201\n4,4,103,200\n5,3,101.5,199\n6,2,100,198\n7,1,104,197\n8,0,108,196\n','epsilon':'2,0,0','source':'Synthetic · 3','objective':'bytes'}
    for language,extra in {
        'zh':{'objective':'目标','vertices_goal':'点数','bytes_goal':'字节','point_priority':'点数优先','byte_priority':'字节优先','byte_toy':'多一点，更小','union':'共享时间','byte_bounds':'字节界','byte_unknown':'最少字节未定','export_bytes':'导出 CG05'},
        'en':{'objective':'Objective','vertices_goal':'Vertices','bytes_goal':'Bytes','point_priority':'Vertex objective','byte_priority':'Byte objective','byte_toy':'More points, fewer bytes','union':'Shared times','byte_bounds':'Byte bounds','byte_unknown':'Byte minimum unknown','export_bytes':'Export CG05'},
        'ja':{'objective':'目的','vertices_goal':'頂点','bytes_goal':'バイト','point_priority':'頂点優先','byte_priority':'容量優先','byte_toy':'点を増やし容量削減','union':'共有時刻','byte_bounds':'容量の上下界','byte_unknown':'最小容量は未証明','export_bytes':'CG05 を出力'}
    }.items():LABELS[language].update(extra)
    body=[]
    for mode in ['common','independent']:
        body.append(f'<section class="chart-panel" id="{mode}-panel"><div class="chart-heading"><h2 data-i18n="{mode}"></h2></div><div id="{mode}-chart"><div class="empty-chart"></div></div><dl class="metrics"><div><dt data-i18n="vertices"></dt><dd id="{mode}-vertices">—</dd></div><div><dt data-i18n="bytes"></dt><dd id="{mode}-bytes">—</dd></div><div><dt data-i18n="time"></dt><dd id="{mode}-time">—</dd></div></dl><div class="states"><span id="{mode}-valid" class="certified"></span><span id="{mode}-cert"></span><div class="line-counts" id="{mode}-counts"></div></div></section>')
    data=json.dumps(boot,ensure_ascii=False,allow_nan=False).replace('<','\\u003c');script=(Path(__file__).with_name('assets')/'many.js').read_text(encoding='utf-8')
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Relispline · 2–8</title>{FAVICON}<style>{STYLE}{LIVE_STYLE}
.many-columns{{display:flex;flex-wrap:wrap;gap:8px 12px;padding:0 23px 12px;font-size:11px}}.many-columns label{{display:flex;align-items:center;gap:3px;cursor:pointer}}.many-columns input{{accent-color:var(--blue)}}.line-counts{{display:flex;flex-wrap:wrap;gap:5px 10px;font-size:10px;margin-top:8px}}.controls input[type=text]{{width:100px;font:12px Consolas,monospace;background:var(--surface);color:var(--text);border:1px solid var(--line);border-radius:5px;padding:6px}}#source-note{{padding:0 23px 12px;font-size:10px;color:var(--muted)}}.witness-grid{{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:11px;padding:10px 0}}.witness-grid span{{white-space:pre-wrap}}a.text-button{{text-decoration:none}}@media(max-width:400px){{.controls{{flex-wrap:wrap}}.many-columns{{padding:0 14px 12px}}.line-counts{{gap:5px 8px}}}}[hidden]{{display:none!important}}</style></head><body><main class="app"><header class="topbar"><div class="brand">{MARK}Relispline</div><div class="tools"><a class="text-button" href="/" id="legacy">A/B</a><select class="lang" id="language"><option value="zh">简体中文</option><option value="en">English</option><option value="ja">日本語</option></select><button class="icon-button" id="theme" type="button"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.2A8.7 8.7 0 0 1 9.8 4a8.7 8.7 0 1 0 10.2 10.2Z"/></svg></button><button class="icon-button" id="download" type="button" disabled><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M5 16v4h14v-4"/></svg></button></div></header><div class="controls"><button class="text-button" id="import" data-i18n="import"></button><select class="lang" id="example"><option value="staggered" data-i18n="staggered"></option><option value="contact" data-i18n="contact"></option><option value="real" data-i18n="real"></option><option value="byte_toy" data-i18n="byte_toy"></option></select><select class="lang" id="objective"><option value="vertices" data-i18n="vertices_goal"></option><option value="bytes" data-i18n="bytes_goal"></option></select><div class="field" id="epsilon-field"><label for="epsilon">ε</label><input id="epsilon" type="text" value="0"></div><button class="text-button" id="run" data-i18n="run"></button><span id="status" role="status"></span><input id="file" type="file" accept=".csv,text/csv" hidden></div><div id="columns" class="many-columns"></div><div id="source-note"></div><p id="error-message" role="alert"></p><div class="workspace" id="workspace"><div class="charts">{''.join(body)}</div></div><section class="event-section" id="witness-panel" hidden><details><summary data-i18n="witness"></summary><div class="witness-grid" id="witness"></div></details></section><div class="bottom"><details class="details"><summary data-i18n="raw"></summary><pre id="raw"></pre></details></div></main><script type="application/json" id="boot">{data}</script><script>{script}</script></body></html>'''

def export_result_html(data,result):
    mode='common' if result['representation']=='common_original' else 'independent'
    return build_many_html({'one':{'input':data,mode:view_result(data,result),'witness':None}})
