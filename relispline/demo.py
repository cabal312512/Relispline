"""Compact offline viewer. Algorithms and audits are evaluated only in Python."""
from __future__ import annotations
from .brand import MARK, FAVICON

import json
from pathlib import Path

from .audit import audit_pair
from .baselines import lttb_indices, uniform_indices

SEED_A = [11,18,10,1,12,14,1,9,7,14,14,0,3,1,16,3,18,20,12,6]
SEED_B = [13,21,14,5,13,17,2,10,9,16,17,1,6,3,17,5,20,21,15,10]


def _curves(pair):
    if "x" in pair:
        return {key: {"x":pair["x"], "y":pair[key]} for key in ("a","b")}
    return pair


def _shared(original, indices):
    return {key:[original[key][i] for i in indices] for key in ("x","a","b")}


def _at(curve, x):
    for i in range(len(curve["x"])-1):
        lo,hi = curve["x"][i:i+2]
        if lo <= x <= hi:
            return curve["y"][i] + (curve["y"][i+1]-curve["y"][i])*(x-lo)/(hi-lo)
    raise ValueError("display coordinate outside domain")


def _svg(original, pair, witness=False):
    curves = _curves(pair)
    width,height,left,right,top,bottom = 560,310,36,16,26,30
    values = original["a"] + original["b"]
    ylo,yhi = min(values),max(values)
    pad = max((yhi-ylo)*0.1,1)
    ylo,yhi = ylo-pad,yhi+pad
    xlo,xhi = original["x"][0],original["x"][-1]
    px = lambda x:left+(x-xlo)/(xhi-xlo)*(width-left-right)
    py = lambda y:height-bottom-(y-ylo)/(yhi-ylo)*(height-top-bottom)
    parts = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="A / B">']
    for i in range(5):
        y = ylo+(yhi-ylo)*i/4
        parts.extend((f'<line class="grid" x1="{left}" x2="{width-right}" y1="{py(y):.2f}" y2="{py(y):.2f}"/>',
                      f'<text class="axis" x="{left-8}" y="{py(y)+4:.2f}" text-anchor="end">{y:.0f}</text>'))
    for x in (0,5,10,15,19):
        parts.append(f'<text class="axis" x="{px(x):.2f}" y="{height-9}" text-anchor="middle">{x}</text>')
    for key in ("a","b"):
        curve = curves[key]
        points = " ".join(f'{px(x):.3f},{py(y):.3f}' for x,y in zip(curve["x"],curve["y"]))
        parts.append(f'<polyline class="curve {key}" points="{points}"/>')
        for x,y in zip(curve["x"],curve["y"]):
            parts.append(f'<circle class="dot {key}" cx="{px(x):.3f}" cy="{py(y):.3f}" r="2.6"/>')
    if witness:
        x = px(13)
        av,bv = _at(curves["a"],13),_at(curves["b"],13)
        parts.append(f'<line class="witness-line" x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{height-bottom}"/>')
        for y,key in ((av,"a"),(bv,"b")):
            parts.append(f'<circle class="witness-dot {key}" cx="{x:.2f}" cy="{py(y):.2f}" r="4"/>')
        parts.append(f'<text class="witness-label" x="{x:.2f}" y="15" text-anchor="middle">x=13 · A={av:.2g} · B={bv:.2g}</text>')
    return "".join(parts)+"</svg>"


def _case_data(original, epsilon):
    from relispline import simplify_pair
    independent = {}
    for key in ("a","b"):
        indices = lttb_indices(original["x"],original[key],5)
        independent[key] = {"x":[original["x"][i] for i in indices],"y":[original[key][i] for i in indices]}
    anchor = simplify_pair(**original,epsilon=epsilon,method="anchor")
    automatic = simplify_pair(**original,epsilon=epsilon,method="auto")
    variants = {"original":original,"independent":independent,
                "uniform":_shared(original,uniform_indices(len(original["x"]),5)),
                "anchor":anchor["simplified"],"auto":automatic["simplified"]}
    reports = {}
    for key,pair in variants.items():
        curves = _curves(pair)
        reports[key] = {"vertices":sum(len(curves[c]["x"]) for c in ("a","b")),
                        "simplified":pair,"audit":audit_pair(original,pair,epsilon=epsilon)}
    return {"epsilon":epsilon,"auto_method":automatic["method"],"variants":reports}


TRANSLATIONS = {
    "zh": {"sample":"样例","seed":"交叉反例","easy":"直线样例","algorithm":"算法",
           "original":"原始","independent":"独立 LTTB","uniform":"共同均匀采样","anchor":"事件锚点",
           "auto":"自动","vertices":"顶点","error":"最大误差 A / B","added":"新增交叉",
           "relation":"关系","preserved":"保持","changed":"改变","shape":"误差",
           "within":"达标","exceeded":"超限","raw":"审计 JSON","export":"导出 JSON",
           "language":"语言","light":"日间模式","dark":"夜间模式","budget":"点数由 ε 决定",
           "fixed":"固定 10 顶点","same_axes":"相同坐标范围","close":"关闭"},
    "en": {"sample":"Example","seed":"Crossing example","easy":"Linear example","algorithm":"Method",
           "original":"Original","independent":"Independent LTTB","uniform":"Shared uniform","anchor":"Event anchors",
           "auto":"Auto","vertices":"Vertices","error":"Max error A / B","added":"Added crossings",
           "relation":"Order","preserved":"Preserved","changed":"Changed","shape":"Error",
           "within":"Within ε","exceeded":"Over ε","raw":"Audit JSON","export":"Export JSON",
           "language":"Language","light":"Light mode","dark":"Dark mode","budget":"ε determines count",
           "fixed":"Fixed 10 vertices","same_axes":"Identical axes","close":"Close"},
    "ja": {"sample":"サンプル","seed":"交差の反例","easy":"直線の例","algorithm":"手法",
           "original":"元データ","independent":"個別 LTTB","uniform":"共通の均等抽出","anchor":"イベントアンカー",
           "auto":"自動","vertices":"頂点","error":"最大誤差 A / B","added":"追加された交差",
           "relation":"大小関係","preserved":"維持","changed":"変化","shape":"誤差",
           "within":"許容範囲","exceeded":"上限超過","raw":"監査 JSON","export":"JSON を出力",
           "language":"言語","light":"ライトモード","dark":"ダークモード","budget":"ε に応じた点数",
           "fixed":"10 頂点に固定","same_axes":"同じ座標範囲","close":"閉じる"},
}


STYLE = r'''
:root{color-scheme:light;--bg:#f4f5f7;--surface:#fff;--subtle:#f8f9fb;--line:#e4e7ec;--text:#202631;--muted:#7b8392;--blue:#3475d9;--orange:#cb7628;--good:#34776a;--bad:#bd5360;--good-bg:#f0f7f4;--bad-bg:#fcf1f2}
:root[data-theme=dark]{color-scheme:dark;--bg:#14161b;--surface:#1c1f26;--subtle:#22252e;--line:#30343e;--text:#e0e3eb;--muted:#969dac;--blue:#78a4ef;--orange:#e0a063;--good:#8cbdae;--bad:#e49ca5;--good-bg:#24342f;--bad-bg:#38292e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:13px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei","Hiragino Kaku Gothic ProN",sans-serif}button,select{font:inherit;color:inherit}button,select,summary{outline-offset:4px}button:focus-visible,select:focus-visible,summary:focus-visible{outline:2px solid var(--blue)}.app{width:min(1080px,calc(100% - 40px));margin:64px auto;background:var(--surface);border:1px solid var(--line);border-radius:15px;overflow:hidden;box-shadow:0 12px 40px #00000005}.topbar{height:62px;padding:0 23px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line)}.brand{display:flex;align-items:center;gap:9px;font-size:15px;font-weight:650;letter-spacing:-.3px}.mark{width:22px;height:22px;display:grid;place-items:center;border:1px solid var(--line);border-radius:6px;font-size:18px;line-height:1}.tools{display:flex;align-items:center;gap:6px}.icon-button{border:0;background:transparent;width:31px;height:31px;display:grid;place-items:center;border-radius:7px;cursor:pointer;color:var(--muted)}.icon-button:hover{background:var(--subtle);color:var(--text)}.icon{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.55;stroke-linecap:round;stroke-linejoin:round}.lang{border:0;background:transparent;max-width:113px;color:var(--muted);font-size:11px;padding:6px 3px;cursor:pointer}.controls{padding:17px 23px;display:flex;gap:22px;align-items:center;border-bottom:1px solid var(--line);flex-wrap:wrap}.field{display:flex;gap:9px;align-items:center}.field label{font-size:11px;color:var(--muted)}.field select{max-width:210px;border:1px solid var(--line);border-radius:7px;background:var(--surface);padding:6px 27px 6px 9px;font-size:12px;cursor:pointer}.epsilon{margin-left:auto;color:var(--muted);font:12px Consolas,monospace;white-space:nowrap}.workspace{padding:20px 23px 0}.charts{display:grid;grid-template-columns:1fr 1fr;gap:24px}.chart-panel{min-width:0}.chart-heading{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;min-height:25px}.chart-heading h2{font-size:13px;font-weight:600;line-height:1.3;margin:0}.legend{display:flex;gap:13px;font-size:10px;color:var(--muted)}.legend span{display:flex;align-items:center;gap:4px}.legend i{height:5px;width:5px;border-radius:50%;background:var(--blue)}.legend .b{background:var(--orange)}.chart{width:100%;height:auto;display:block;overflow:visible}.grid{stroke:var(--line);stroke-width:.7}.axis{fill:var(--muted);font:10px "Segoe UI",sans-serif}.curve{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}.curve.a{stroke:var(--blue)}.curve.b{stroke:var(--orange)}.dot.a{fill:var(--blue)}.dot.b{fill:var(--orange)}.dot{stroke:var(--surface);stroke-width:.8}.witness-line{stroke:var(--muted);stroke-width:.7;stroke-dasharray:3 5;opacity:.55}.witness-dot{fill:var(--surface);stroke-width:1.5}.witness-dot.a{stroke:var(--blue)}.witness-dot.b{stroke:var(--orange)}.witness-label{fill:var(--muted);font:10px "Segoe UI",sans-serif}.metrics{display:grid;grid-template-columns:.6fr 1.15fr .9fr;gap:9px;padding:17px 0 15px;margin:0;border-bottom:1px solid var(--line)}.metrics dt{color:var(--muted);font-size:10px;line-height:1.4}.metrics dd{font-size:18px;font-weight:550;font-variant-numeric:tabular-nums;letter-spacing:-.3px;line-height:1.5;margin:5px 0 0;white-space:nowrap}.metrics .red{color:var(--bad)}.states{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:13px 0 19px;min-height:55px}.state{font-size:10px;display:inline-flex;align-items:center;gap:5px;padding:3px 7px;border-radius:5px}.state.good{color:var(--good);background:var(--good-bg)}.state.bad{color:var(--bad);background:var(--bad-bg)}.state b{font-weight:500}.state i{width:4px;height:4px;border-radius:50%;background:currentColor}.bottom{padding:11px 23px;border-top:1px solid var(--line);display:flex;gap:15px;justify-content:space-between;align-items:flex-start;color:var(--muted);font-size:10px}.count-note{padding-top:3px;white-space:nowrap;flex-shrink:0}.details{min-width:0;width:100%}.details summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:6px;min-height:22px;width:fit-content}.details summary::-webkit-details-marker{display:none}.details summary:before{content:'›';font-size:15px;line-height:1;transition:transform .1s}.details[open] summary:before{transform:rotate(90deg)}pre{max-height:250px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:10px/1.5 Consolas,monospace;background:var(--subtle);padding:13px;border-radius:7px;margin:9px 0;color:var(--muted)}.night-icon{display:block}.day-icon{display:none}[data-theme=dark] .night-icon{display:none}[data-theme=dark] .day-icon{display:block}@media(max-width:760px){.app{width:calc(100% - 20px);margin:16px auto;border-radius:11px}.topbar{height:53px;padding:0 14px}.controls{padding:12px 14px;gap:11px}.field{gap:6px}.field select{font-size:11px;max-width:185px}.epsilon{font-size:11px}.workspace{padding:15px 14px 0}.charts{gap:17px;grid-template-columns:1fr}.chart-heading{margin-bottom:7px}.chart-panel+.chart-panel{border-top:1px solid var(--line);padding-top:16px}.chart{max-height:270px}.metrics{padding:10px 0 11px}.states{padding:10px 0 13px;min-height:43px}.bottom{padding:9px 14px}.metrics dd{font-size:17px}.chart-heading h2{font-size:12px}}@media(max-width:400px){.controls{gap:9px;display:grid;grid-template-columns:1fr auto}.field label{font-size:10px}.field select{max-width:179px;padding-right:20px}.controls .field:nth-child(2){grid-column:1/-1}.epsilon{grid-column:2;grid-row:1;margin:0}.metrics dt{font-size:9px}.lang{max-width:100px}.tools{gap:2px}}
'''


SCRIPT = r'''
const payload=JSON.parse(document.getElementById('viewer-data').textContent);
const translations=JSON.parse(document.getElementById('translations').textContent);
const safeGet=k=>{try{return localStorage.getItem(k)}catch{return null}};
const safeSet=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
const initialLanguage=safeGet('relispline.language');
let language=translations[initialLanguage]?initialLanguage:(navigator.language.startsWith('zh')?'zh':navigator.language.startsWith('ja')?'ja':'en');
const initialTheme=safeGet('relispline.theme');
let theme=initialTheme==='light'||initialTheme==='dark'?initialTheme:(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
const sample=document.getElementById('sample'),method=document.getElementById('method'),languageSelect=document.getElementById('language');
const t=key=>translations[language][key];
function methodName(key){return key==='auto'?`${t('auto')} · ${t(payload[sample.value].auto_method)||payload[sample.value].auto_method}`:t(key)}
function state(id,good,label,value){const element=document.getElementById(id);element.className='state '+(good?'good':'bad');element.replaceChildren();const dot=document.createElement('i');const text=document.createElement('b');text.textContent=label+' · '+value;element.append(dot,text)}
function number(value){return value===null?'—':new Intl.NumberFormat(language==='zh'?'zh-CN':language==='ja'?'ja-JP':'en-US',{maximumSignificantDigits:4}).format(value)}
function renderSide(side,key){const result=payload[sample.value].variants[key],audit=result.audit;const host=document.getElementById(side+'-chart');host.replaceChildren(document.getElementById('chart-'+sample.value+'-'+key).content.cloneNode(true));document.getElementById(side+'-title').textContent=methodName(key);document.getElementById(side+'-vertices').textContent=result.vertices;document.getElementById(side+'-error').textContent=number(audit.max_error.a)+' / '+number(audit.max_error.b);const added=audit.fabricated_events.filter(event=>event.kind.startsWith('crossing')).length;const counter=document.getElementById(side+'-added');counter.textContent=added;counter.className=added?'red':'';state(side+'-relation',audit.relation_preserved,t('relation'),t(audit.relation_preserved?'preserved':'changed'));state(side+'-shape',audit.error_within_bound,t('shape'),t(audit.error_within_bound?'within':'exceeded'))}
function render(){document.documentElement.lang={zh:'zh-CN',en:'en',ja:'ja'}[language];document.documentElement.dataset.theme=theme;document.querySelectorAll('[data-i18n]').forEach(element=>element.textContent=t(element.dataset.i18n));languageSelect.value=language;languageSelect.setAttribute('aria-label',t('language'));document.getElementById('theme').title=t(theme==='dark'?'light':'dark');document.getElementById('theme').setAttribute('aria-label',document.getElementById('theme').title);document.getElementById('download').title=t('export');document.getElementById('download').setAttribute('aria-label',t('export'));document.querySelector('#method option[value=auto]').textContent=methodName('auto');document.getElementById('epsilon').textContent='ε = '+payload[sample.value].epsilon;renderSide('left','original');renderSide('right',method.value);document.getElementById('count-note').textContent=t(method.value==='uniform'||method.value==='independent'?'fixed':'budget');document.getElementById('raw').textContent=JSON.stringify(payload[sample.value].variants[method.value],null,2)}
sample.addEventListener('change',render);method.addEventListener('change',render);
languageSelect.addEventListener('change',()=>{language=languageSelect.value;safeSet('relispline.language',language);render()});
document.getElementById('theme').addEventListener('click',()=>{theme=theme==='dark'?'light':'dark';safeSet('relispline.theme',theme);render()});
document.getElementById('download').addEventListener('click',()=>{const data={sample:sample.value,epsilon:payload[sample.value].epsilon,method:method.value,...payload[sample.value].variants[method.value]};const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='relispline-'+sample.value+'-'+method.value+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
render();
'''


def build_demo_html():
    originals = {"seed":{"x":list(range(20)),"a":SEED_A,"b":SEED_B},
                 "easy":{"x":list(range(20)),"a":[2*i+2 for i in range(20)],"b":[2*i+7 for i in range(20)]}}
    data = {key:_case_data(original,3 if key=="seed" else 0) for key,original in originals.items()}
    templates = "".join(f'<template id="chart-{sample}-{method}">{_svg(originals[sample],result["simplified"],sample=="seed")}</template>'
                        for sample,case in data.items() for method,result in case["variants"].items())
    encoded = json.dumps(data,ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    languages = json.dumps(TRANSLATIONS,ensure_ascii=False).replace("<","\\u003c")
    panels = []
    for side in ("left","right"):
        panels.append(f'''<section class="chart-panel"><div class="chart-heading"><h2 id="{side}-title"></h2><div class="legend" aria-label="A / B"><span><i></i>A</span><span><i class="b"></i>B</span></div></div><div id="{side}-chart"></div>
<dl class="metrics"><div><dt data-i18n="vertices"></dt><dd id="{side}-vertices"></dd></div><div><dt data-i18n="error"></dt><dd id="{side}-error"></dd></div><div><dt data-i18n="added"></dt><dd id="{side}-added"></dd></div></dl><div class="states"><span id="{side}-relation"></span><span id="{side}-shape"></span></div></section>''')
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Relispline</title>{FAVICON}<style>{STYLE}</style></head><body>
<main class="app"><header class="topbar"><div class="brand">{MARK}Relispline</div><div class="tools"><select class="lang" id="language" aria-label="语言"><option value="zh">简体中文</option><option value="en">English</option><option value="ja">日本語</option></select><button class="icon-button" id="theme" type="button" aria-label="夜间模式"><svg class="icon night-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.2A8.7 8.7 0 0 1 9.8 4a8.7 8.7 0 1 0 10.2 10.2Z"/></svg><svg class="icon day-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.8"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg></button><button class="icon-button" id="download" type="button" aria-label="导出 JSON"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M5 16v4h14v-4"/></svg></button></div></header>
<div class="controls"><div class="field"><label for="sample" data-i18n="sample"></label><select id="sample"><option value="seed" data-i18n="seed"></option><option value="easy" data-i18n="easy"></option></select></div><div class="field"><label for="method" data-i18n="algorithm"></label><select id="method"><option value="independent" data-i18n="independent"></option><option value="uniform" data-i18n="uniform"></option><option value="anchor" data-i18n="anchor"></option><option value="auto" data-i18n="auto"></option></select></div><span class="epsilon" id="epsilon"></span></div>
<div class="workspace"><div class="charts">{''.join(panels)}</div></div><div class="bottom"><details class="details"><summary data-i18n="raw"></summary><pre id="raw"></pre></details><span class="count-note" id="count-note"></span></div></main>
{templates}<script type="application/json" id="viewer-data">{encoded}</script><script type="application/json" id="translations">{languages}</script><script>{SCRIPT}</script></body></html>'''


def export_demo(path, *, force=False):
    """Write the standalone viewer; replacement requires explicit permission."""
    path = Path(path)
    if path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite {path}; pass --force or choose another path")
    content = build_demo_html()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w" if force else "x",encoding="utf-8",newline="\n") as stream:
        stream.write(content)
    return path
