"""Loopback-only CSV comparison tool; every slider result is computed in Python."""
from __future__ import annotations
from .brand import MARK, FAVICON

import csv
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
from pathlib import Path
import hashlib
import time
import threading

MAX_BYTES = 1024*1024
MAX_POINTS = 2048
SOLVER_SECONDS = 5.0
SAMPLE_CSV = "x,A,B\n0,-1,0\n1,-0.2,0\n2,0.4,0\n3,1,0\n4,1.5,0\n"


def _number(token, row, column):
    try:
        value = float(token)
        exact = Decimal(token.strip())
    except (ValueError, InvalidOperation) as exc:
        raise ValueError(f"CSV row {row}, column {column}: expected a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"CSV row {row}, column {column}: expected a finite number")
    if exact == exact.to_integral_value() and exact != Decimal.from_float(value):
        raise ValueError(f"CSV row {row}, column {column}: integer is not exactly representable as float64")
    if exact != 0 and value == 0:
        raise ValueError(f"CSV row {row}, column {column}: nonzero value underflows float64")
    return value


def parse_csv_text(text):
    """Read 2 columns A/B or 3 columns x/A/B, with an optional text header."""
    if not isinstance(text,str) or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("CSV must be UTF-8 text of at most 1 MiB")
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")),strict=True)
    result = {"x":[],"a":[],"b":[]}
    columns = None
    try:
        for line,row in enumerate(reader,1):
            if not row:
                continue
            if columns is None:
                columns = len(row)
                if columns not in (2,3):
                    raise ValueError("CSV requires 2 columns A,B or 3 columns x,A,B")
                numeric = []
                for cell in row:
                    try:
                        float(cell)
                        numeric.append(True)
                    except ValueError:
                        numeric.append(False)
                if not any(numeric):
                    names = [cell.strip() for cell in row]
                    if any(not name for name in names) or len(set(names)) != columns:
                        raise ValueError("CSV header must have nonempty unique column names")
                    continue
            if len(row) != columns:
                raise ValueError(f"CSV row {line}: expected {columns} fields")
            if len(result["x"]) >= MAX_POINTS:
                raise ValueError(f"CSV exceeds {MAX_POINTS} points")
            values = [_number(cell,line,col+1) for col,cell in enumerate(row)]
            if columns == 2:
                values.insert(0,float(len(result["x"])))
            for key,value in zip(result,values):
                result[key].append(value)
    except csv.Error as exc:
        raise ValueError(f"CSV syntax: {exc}") from exc
    from .core import validate_input
    validate_input(**result,epsilon=0)
    return result


def _parameter(value,name):
    if isinstance(value,bool) or not isinstance(value,(int,float)):
        raise ValueError(f"{name} must be a finite nonnegative number")
    try:
        converted = float(value)
    except (ValueError,OverflowError) as exc:
        raise ValueError(f"{name} must be a finite nonnegative number") from exc
    if not math.isfinite(converted) or converted < 0:
        raise ValueError(f"{name} must be a finite nonnegative number")
    if isinstance(value,int) and int(converted) != value:
        raise ValueError(f"{name}: integer is not exactly representable as float64")
    return converted


def _display_events(report):
    if report.get("event_matches"):
        return report["event_matches"]
    # A strict-fallback audit proves that every original root remains fixed.
    # Keep this display annotation separate from the auditor's event_matches.
    if report.get("effective_mode") == "strict" and report["valid"]:
        return [{"event_index":w["event_index"],"kind":w["kind"],
                 "original_x":w["original_x"],"original_x_exact":w["original_x_exact"],
                 "simplified_x":w["original_x"],"simplified_x_exact":w["original_x_exact"],
                 "displacement":0.0,"displacement_exact":"0","absolute_displacement":0.0,
                 "window_start":w["original_x"],"window_end":w["original_x"],
                 "window_start_exact":w["original_x_exact"],"window_end_exact":w["original_x_exact"],
                 "within_delta":True,"pinned_by_strict":True} for w in report.get("windows",[])]
    return []


def _chart_svg(original,simplified,events,*,strict):
    """Display geometry only, using rational scaling to survive extreme ranges."""
    width,height,left,right,top,bottom = 560,300,47,13,15,28
    q = lambda value:Fraction(float(value))
    x0,x1 = q(original["x"][0]),q(original["x"][-1])
    values = original["a"]+original["b"]
    low,high = q(min(values)),q(max(values))
    pad = (high-low)/12 if high > low else max(abs(low)/10,Fraction(1))
    low,high = low-pad,high+pad
    px = lambda value:left+float((value-x0)/(x1-x0))*(width-left-right)
    py = lambda value:height-bottom-float((value-low)/(high-low))*(height-top-bottom)
    number = lambda value:format(Decimal(value.numerator)/Decimal(value.denominator),".3g")
    parts = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="A / B">']
    for k in range(5):
        y = low+(high-low)*k/4
        parts.append(f'<line class="grid" x1="{left}" x2="{width-right}" y1="{py(y):.3f}" y2="{py(y):.3f}"/><text class="axis" x="{left-7}" y="{py(y)+4:.3f}" text-anchor="end">{number(y)}</text>')
    for k in range(5):
        x = x0+(x1-x0)*k/4
        parts.append(f'<text class="axis" x="{px(x):.3f}" y="{height-7}" text-anchor="middle">{number(x)}</text>')
    for event in events:
        old = Fraction(event["original_x_exact"])
        new = old if strict else Fraction(event["simplified_x_exact"])
        lo = old if strict else Fraction(event["window_start_exact"])
        hi = old if strict else Fraction(event["window_end_exact"])
        lo,hi = max(x0,lo),min(x1,hi)
        parts.append(f'<g class="event-mark" data-event="{event["event_index"]}"><rect class="event-window" x="{px(lo):.3f}" y="{top}" width="{max(0,px(hi)-px(lo)):.3f}" height="{height-top-bottom}"/><line class="event-original" x1="{px(old):.3f}" x2="{px(old):.3f}" y1="{top}" y2="{height-bottom}"/><line class="event-output" x1="{px(new):.3f}" x2="{px(new):.3f}" y1="{top}" y2="{height-bottom}"/></g>')
    for pair,source in ((original,True),(simplified,False)):
        for key in ("a","b"):
            points = " ".join(f"{px(q(x)):.3f},{py(q(y)):.3f}" for x,y in zip(pair["x"],pair[key]))
            parts.append(f'<polyline class="curve {key}{" source" if source else ""}" points="{points}"/>')
            if not source:
                parts.extend(f'<circle class="dot {key}" cx="{px(q(x)):.3f}" cy="{py(q(y)):.3f}" r="2.4"/>' for x,y in zip(pair["x"],pair[key]))
    return "".join(parts)+"</svg>"


def compute_comparison(request,cache=None):
    """Run both contracts at one epsilon; cache only an identical strict solve."""
    started = time.perf_counter()
    if not isinstance(request,dict) or set(request) - {"csv","epsilon","delta","mode"}:
        raise ValueError("expected JSON with csv, epsilon, delta and optional mode")
    original = parse_csv_text(request.get("csv"))
    epsilon,delta = (_parameter(request.get(name),name) for name in ("epsilon","delta"))
    from . import simplify_pair, __version__
    mode = request.get("mode","event_window")
    if mode not in ("event_window","event_window_ordered"):
        raise ValueError("comparison mode must be event_window or event_window_ordered")
    cache_key = (request["csv"],epsilon,__version__,SOLVER_SECONDS,"exact_sweep","filtered")
    cached = cache is not None and cache.get("key") == cache_key
    strict = cache["result"] if cached else simplify_pair(**original,epsilon=epsilon,method="exact_sweep",mode="strict",time_limit=SOLVER_SECONDS)
    if cache is not None and not cached:
        cache.clear()
        cache.update(key=cache_key,result=strict)
    relaxed = simplify_pair(**original,epsilon=epsilon,method="exact_sweep",mode=mode,delta=delta,time_limit=SOLVER_SECONDS)
    events = _display_events(relaxed["audit"])
    charts={"strict":_chart_svg(original,strict["simplified"],events,strict=True),
            "event_window":_chart_svg(original,relaxed["simplified"],events,strict=False)}
    return {"original":original,"strict":strict,"event_window":relaxed,
            "comparison_mode":mode,"package_version":__version__,
            "cache_key":hashlib.sha256(repr(cache_key).encode()).hexdigest(),
            "request_end_to_end_seconds":time.perf_counter()-started,
            "strict_cached":cached,"display_events":events,
            "charts":charts}


def compute_window_sweep(request):
    if not isinstance(request,dict) or set(request)-{"csv","epsilon","deltas"}:
        raise ValueError("expected csv, epsilon and explicit deltas")
    original=parse_csv_text(request.get("csv"));epsilon=_parameter(request.get("epsilon"),"epsilon")
    deltas=request.get("deltas")
    if not isinstance(deltas,list) or not 1<=len(deltas)<=8:
        raise ValueError("Choose 1 to 8 explicit deltas")
    deltas=[_parameter(d,"delta") for d in deltas]
    from . import window_sweep
    return window_sweep(**original,epsilon=epsilon,deltas=deltas,time_limit=SOLVER_SECONDS)


def _reject_constant(value):
    raise ValueError(f"non-finite JSON number {value} is not supported")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False

    def __init__(self,address):
        self.compute_lock = threading.Lock()
        self.strict_cache = {}
        super().__init__(address,_Handler)


class _Handler(BaseHTTPRequestHandler):
    server_version = "Relispline"

    def log_message(self,*args):
        pass

    def _reply(self,status,payload,content_type="application/json; charset=utf-8"):
        body = payload.encode("utf-8") if isinstance(payload,str) else json.dumps(payload,ensure_ascii=False,allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def _allowed(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}",f"localhost:{port}"}
        host_values = self.headers.get_all("Host",[])
        origin_values = self.headers.get_all("Origin",[])
        if len(host_values) != 1 or host_values[0] not in hosts or len(origin_values) > 1 or (origin_values and origin_values[0] != f"http://{host_values[0]}"):
            self._reply(403,{"error":"Loopback Host and same-origin requests are required"})
            return False
        return True

    def do_GET(self):
        if not self._allowed():
            return
        if self.path == "/":
            self._reply(200,build_live_html(),"text/html; charset=utf-8")
        elif self.path == "/many":
            from .many_view import build_many_html
            self._reply(200,build_many_html(),"text/html; charset=utf-8")
        elif self.path == "/favicon.ico":
            self._reply(204,"")
        else:
            self._reply(404,{"error":"Not found"})

    def do_POST(self):
        if not self._allowed():
            return
        if self.path not in ("/api/simplify","/api/window-sweep","/api/many"):
            self._reply(404,{"error":"Not found"})
            return
        lengths = self.headers.get_all("Content-Length",[])
        if len(lengths) != 1 or not lengths[0].isdigit() or self.headers.get("Transfer-Encoding"):
            self._reply(411,{"error":"One Content-Length is required"})
            return
        length = int(lengths[0])
        if length > MAX_BYTES:
            self._reply(413,{"error":"JSON upload exceeds 1 MiB"})
            return
        self.connection.settimeout(10)
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError("Incomplete JSON upload")
            # Consume a bounded, declared body before rejecting its media type.
            # Closing with unread incoming bytes can reset the socket on Windows
            # and hide the intended 415 response from the client.
            if self.headers.get_content_type() != "application/json":
                self._reply(415,{"error":"Content-Type must be application/json"})
                return
            request = json.loads(raw.decode("utf-8"),parse_constant=_reject_constant)
        except (ValueError,UnicodeError,TimeoutError) as exc:
            self._reply(400,{"error":str(exc)})
            return
        if not self.server.compute_lock.acquire(blocking=False):
            self._reply(503,{"error":"busy"})
            return
        try:
            if self.path=='/api/many':
                from .many_view import compute_many_view
                result=compute_many_view(request)
            else:
                result=(compute_comparison(request,self.server.strict_cache) if self.path=="/api/simplify" else compute_window_sweep(request))
            self._reply(200,result)
        except (ValueError,TypeError,OverflowError,csv.Error) as exc:
            self._reply(400,{"error":str(exc)})
        except Exception:
            self._reply(500,{"error":"Computation failed; no result was accepted"})
        finally:
            self.server.compute_lock.release()


def create_server(*,host="127.0.0.1",port=0):
    """Create an unstarted local server; port=0 chooses an available local port."""
    if host != "127.0.0.1":
        raise ValueError("live server binds only to 127.0.0.1")
    if isinstance(port,bool) or not isinstance(port,int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer from 0 to 65535")
    return _Server((host,port))


def serve(*,host="127.0.0.1",port=8765):
    """Serve until interrupted; never opens a browser or writes uploaded data."""
    with create_server(host=host,port=port) as server:
        print(f"Relispline: http://127.0.0.1:{server.server_port}  (Ctrl+C to stop)",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


TRANSLATIONS = {
    "zh":{"import":"导入 CSV","sample":"样例","strict":"严格保持","event_window":"事件窗口","knots":"共同点","vertices":"绘制顶点","time":"总耗时","original":"原始时间","output":"输出时间","shift":"位移","window":"有效窗口","events":"交叉","none":"无交叉","optimal":"已证最少","unknown":"尚未证明最少","fallback":"回退严格模式","source":"虚线：原始曲线","cached":"复用上次严格求解；显示上次耗时","busy":"计算中…","upload":"2 列 A,B · 3 列 x,A,B · ≤ 2048 点","raw":"结果 JSON","export":"导出 JSON","language":"语言","light":"日间模式","dark":"夜间模式","error":"最大误差 A / B","invalid":"输入无效","network":"本地服务连接失败","delta_zero":"δ = 0","endpoint_zero":"端点相等","contact":"接触事件","overlap":"重合区间","window_touches_domain":"窗口触及边界","windows_not_disjoint":"窗口重叠","input":"输入","bounds":"点数界","exact":"精确值"},
    "en":{"import":"Import CSV","sample":"Example","strict":"Strict","event_window":"Event window","knots":"Shared knots","vertices":"Vertices","time":"Total time","original":"Original time","output":"Output time","shift":"Shift","window":"Active window","events":"Crossings","none":"No crossings","optimal":"Proven minimum","unknown":"Minimum not proven","fallback":"Strict fallback","source":"Dashed: original curves","cached":"Reused strict result; showing its original runtime","busy":"Computing…","upload":"2 columns A,B · 3 columns x,A,B · ≤ 2048 points","raw":"Result JSON","export":"Export JSON","language":"Language","light":"Light mode","dark":"Dark mode","error":"Max error A / B","invalid":"Invalid input","network":"Cannot reach the local server","delta_zero":"δ = 0","endpoint_zero":"Equal endpoints","contact":"Contact event","overlap":"Overlap interval","window_touches_domain":"Window reaches boundary","windows_not_disjoint":"Overlapping windows","input":"Input","bounds":"Knot bounds","exact":"Exact values"},
    "ja":{"import":"CSV を読込","sample":"サンプル","strict":"厳密保持","event_window":"イベント窓","knots":"共通の点","vertices":"描画頂点","time":"総時間","original":"元の時刻","output":"出力時刻","shift":"変位","window":"有効な窓","events":"交差","none":"交差なし","optimal":"最小と証明済み","unknown":"最小は未証明","fallback":"厳密モードに復帰","source":"破線：元の曲線","cached":"厳密な結果を再利用・前回の時間を表示","busy":"計算中…","upload":"2 列 A,B · 3 列 x,A,B · 2048 点まで","raw":"結果 JSON","export":"JSON を出力","language":"言語","light":"ライトモード","dark":"ダークモード","error":"最大誤差 A / B","invalid":"無効な入力","network":"ローカルサーバーに接続できません","delta_zero":"δ = 0","endpoint_zero":"端点が等しい","contact":"接触イベント","overlap":"重複区間","window_touches_domain":"窓が境界に接する","windows_not_disjoint":"窓が重複する","input":"入力","bounds":"点数の上下界","exact":"厳密値"},
}


for _language, _labels in {
    "zh":{"event_window_ordered":"有序窗口","restricted":"旧窗口","fixture":"重叠样例","real":"真实 ECG","contact_sample":"接触样例","tradeoff":"离散取舍","run":"计算","cert":"认证","actual_time":"本次耗时"},
    "en":{"event_window_ordered":"Ordered windows","restricted":"Legacy windows","fixture":"Overlap example","real":"Real ECG","contact_sample":"Contact example","tradeoff":"Discrete tradeoff","run":"Run","cert":"Optimality","actual_time":"This request"},
    "ja":{"event_window_ordered":"順序付き窓","restricted":"旧ウィンドウ","fixture":"重複の例","real":"実測 ECG","contact_sample":"接触の例","tradeoff":"離散比較","run":"計算","cert":"最適性","actual_time":"今回の時間"},
}.items():
    TRANSLATIONS[_language].update(_labels)


LIVE_STYLE = r'''
.app{margin-top:38px}.controls{gap:15px;padding-top:13px;padding-bottom:13px}.text-button{font:inherit;font-size:11px;border:1px solid var(--line);border-radius:6px;background:var(--surface);padding:6px 10px;cursor:pointer;color:var(--text);white-space:nowrap}.text-button:hover{background:var(--subtle)}.file-name{font-size:11px;color:var(--muted);max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.field input[type=number]{font:12px Consolas,monospace;width:85px;color:var(--text);background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:6px;min-width:0}.delta-field{flex:1;min-width:180px;gap:8px}.delta-field input[type=range]{flex:1;min-width:50px;width:100px;accent-color:var(--blue);height:18px}.delta-field input[type=number]{width:81px}.control-note{padding:0 23px 10px;color:var(--muted);font-size:10px;display:flex;justify-content:space-between;gap:8px;border-bottom:1px solid var(--line)}.controls{border:0}.metrics{grid-template-columns:1fr 1fr 1fr}.metrics dd{font-size:19px}.states{padding:11px 0 14px;display:block;min-height:60px;font-size:10px;color:var(--muted)}.certified{color:var(--good);display:block}.fallback{color:var(--orange);font-size:10px;margin-top:3px}.error-line{display:block;margin-top:3px}.source{stroke-width:1;stroke-dasharray:3 4;opacity:.38}.event-mark{display:block}.event-mark .event-original,.event-mark .event-output{display:none}.event-mark.selected .event-original,.event-mark.selected .event-output{display:inline}.event-window{fill:var(--blue);opacity:.065}.event-original{stroke:var(--muted);stroke-dasharray:3 4;stroke-width:1}.event-output{stroke:var(--good);stroke-width:1}.event-section{margin:0 23px 16px;border-top:1px solid var(--line);padding-top:12px}.event-heading{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;font-size:11px}.event-heading span{color:var(--muted);font-size:10px}.event-scroll{max-height:157px;overflow:auto}.event-table{width:100%;border-collapse:collapse;text-align:right;font-size:11px;font-variant-numeric:tabular-nums}.event-table th{font-weight:400;font-size:10px;color:var(--muted);padding:5px 9px}.event-table td{padding:5px 9px;border-top:1px solid var(--line)}.event-table th:first-child,.event-table td:first-child{text-align:left;width:45px}.event-table tr[data-event]{cursor:pointer}.event-table tr[data-event]:hover,.event-table tr.selected{background:var(--subtle)}.event-table button{border:0;background:none;color:inherit;font:inherit;cursor:pointer;padding:0;width:100%;text-align:left}.event-detail{font-size:10px;color:var(--muted);padding-top:8px;overflow-wrap:anywhere;display:flex;flex-wrap:wrap;gap:8px 15px}.event-detail b{font-weight:400;color:var(--text)}#error-message{font-size:11px;color:var(--bad);padding:12px 23px;margin:0;border-bottom:1px solid var(--line)}#error-message:empty{display:none}#status{color:var(--muted);font-size:10px}#strict-cache{font-size:12px;color:var(--muted);margin-left:5px;cursor:help}.workspace[aria-busy=true]{opacity:.5}.file-tools{display:flex;align-items:center;gap:7px}.empty-chart{height:258px;background:var(--subtle);border-radius:5px}.exact-details{font-size:10px;color:var(--muted);margin-top:7px}.exact-details summary{cursor:pointer;width:fit-content}.exact-details pre{margin:5px 0;max-height:90px}.legend .source-legend{height:0;width:13px;border-top:1px dashed var(--muted);border-radius:0;background:transparent}@media(max-width:760px){.app{margin:16px auto}.controls{gap:12px}.control-note{padding:0 14px 10px}.delta-field{flex:1;min-width:175px}.event-section{margin:0 14px 13px}.file-name{max-width:135px}.states{min-height:51px}.empty-chart{height:210px}.event-table td,.event-table th{padding:5px 4px}.metrics dd{font-size:18px}}@media(max-width:400px){.controls{display:flex}.file-tools{width:100%}.controls .field:nth-child(2){margin-left:auto}.delta-field{width:100%;flex-basis:100%}.control-note{font-size:9px}.file-name{max-width:135px}.event-table{font-size:10px}.event-table th{font-size:9px}.event-detail{font-size:9px;gap:5px 9px}}
'''


LIVE_STYLE += r'''@media(max-width:400px){.controls .field:nth-child(2){margin-left:0}.controls .field:nth-child(2) input{width:57px}.delta-field{width:auto;flex:1;min-width:180px;flex-basis:auto}.delta-field input[type=number]{width:65px}}'''


LIVE_SCRIPT = r'''
const $=id=>document.getElementById(id),i18n=JSON.parse($('translations').textContent);
const safeGet=k=>{try{return localStorage.getItem(k)}catch{return null}},safeSet=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
let language=safeGet('relispline.language');if(!i18n[language])language=navigator.language.startsWith('zh')?'zh':navigator.language.startsWith('ja')?'ja':'en';
let theme=safeGet('relispline.theme');if(!['light','dark'].includes(theme))theme=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
const examples=JSON.parse($('example-data').textContent);let sweepData=null,sweepRunning=false;
let csvText=JSON.parse($('sample-data').textContent),fileName='',data=null,selectedEvent=0,generation=0,timer=null,running=false,pending=false;
const t=k=>i18n[language][k]||k,number=v=>v===null||v===undefined?'—':new Intl.NumberFormat({zh:'zh-CN',en:'en',ja:'ja'}[language],{maximumSignificantDigits:5}).format(v);
function text(el,value){el.textContent=value}
function clearResults(){data=null;sweepData=null;$('sweep-rows').replaceChildren();$('download').disabled=true;for(const mode of ['strict','event_window']){$(mode+'-chart').innerHTML='<div class="empty-chart"></div>';for(const key of ['knots','vertices','time'])text($(mode+'-'+key),'—');for(const key of ['certificate','error','fallback'])text($(mode+'-'+key),'')}$('strict-cache').hidden=true;$('event-rows').replaceChildren();text($('event-count'),'');text($('event-detail'),'');text($('raw'),'');text($('input-count'),'');$('event-exact').hidden=true}
function renderEvent(){document.querySelectorAll('[data-event]').forEach(el=>el.classList.toggle('selected',Number(el.dataset.event)===selectedEvent));const event=data?.display_events.find(e=>e.event_index===selectedEvent);const detail=$('event-detail');detail.replaceChildren();$('exact-data').textContent='';$('event-exact').hidden=!event;if(!event)return;for(const[key,value]of[['original',number(event.original_x)],['output',number(event.simplified_x)],['window','['+number(event.window_start)+', '+number(event.window_end)+']']]){const span=document.createElement('span'),b=document.createElement('b');span.textContent=t(key)+' ';b.textContent=value;span.append(b);detail.append(span)}$('exact-data').textContent=JSON.stringify({original:event.original_x_exact,output:event.simplified_x_exact,shift:event.displacement_exact,window:[event.window_start_exact,event.window_end_exact]},null,2)}
function renderResults(){if(!data)return;text($('window-title'),t(data.comparison_mode||'event_window'));text($('request-time'),t('actual_time')+' '+number(data.request_end_to_end_seconds*1000)+' ms');$('strict-cache').dataset.key=data.cache_key;for(const mode of ['strict','event_window']){const r=data[mode];$(mode+'-chart').innerHTML=data.charts[mode];text($(mode+'-knots'),number(r.knot_count));text($(mode+'-vertices'),number(r.vertex_count));text($(mode+'-time'),number(r.timing_seconds.end_to_end*1000)+' ms');text($(mode+'-certificate'),r.optimal?t('optimal')+' · '+number(r.knot_count):t('unknown')+' · '+t('bounds')+' '+r.lower_bound+'–'+r.upper_bound);$(mode+'-certificate').className=r.optimal?'certified':'';text($(mode+'-error'),t('error')+' '+number(r.audit.max_error.a)+' / '+number(r.audit.max_error.b));text($(mode+'-fallback'),r.fallback_reasons.length?t('fallback')+' · '+r.fallback_reasons.map(t).join(' / '):'')}$('strict-cache').hidden=!data.strict_cached;$('strict-cache').title=t('cached')+' · v'+data.package_version+' · ε='+data.strict.epsilon+' · '+data.cache_key.slice(0,10);text($('input-count'),t('input')+' '+number(data.strict.input_knots)+' '+t('knots'));const body=$('event-rows');body.replaceChildren();for(const event of data.display_events){const row=document.createElement('tr');row.dataset.event=event.event_index;for(const value of ['#'+(event.event_index+1),number(event.original_x),number(event.simplified_x),number(event.displacement)]){const td=document.createElement('td');text(td,value);row.append(td)}const button=document.createElement('button');button.textContent='#'+(event.event_index+1);button.type='button';row.firstChild.replaceChildren(button);const choose=()=>{selectedEvent=event.event_index;renderEvent()};button.addEventListener('click',choose);row.addEventListener('click',choose);body.append(row)}text($('event-count'),data.display_events.length?number(data.display_events.length):t('none'));$('event-table').hidden=!data.display_events.length;const raw={...data};delete raw.charts;text($('raw'),JSON.stringify(raw,null,2));renderEvent()}
function render(){document.documentElement.lang={zh:'zh-CN',en:'en',ja:'ja'}[language];document.documentElement.dataset.theme=theme;document.querySelectorAll('[data-i18n]').forEach(el=>text(el,t(el.dataset.i18n)));document.querySelectorAll('[data-title]').forEach(el=>{el.title=t(el.dataset.title);el.setAttribute('aria-label',t(el.dataset.title))});$('language').value=language;$('language').setAttribute('aria-label',t('language'));$('theme').title=t(theme==='dark'?'light':'dark');$('theme').setAttribute('aria-label',$('theme').title);text($('file-name'),fileName);text($('status'),running||sweepRunning?t('busy'):'');renderResults();renderSweep()}
async function compute(){if(running){pending=true;return}const mine=generation;running=true;pending=false;$('workspace').setAttribute('aria-busy','true');text($('status'),t('busy'));text($('error-message'),'');try{const response=await fetch('/api/simplify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({csv:csvText,epsilon:Number($('epsilon').value),delta:Number($('delta').value),mode:$('mode').value})});const result=await response.json();if(response.status===503){pending=true;return}if(!response.ok)throw Error(result.error||t('invalid'));if(mine!==generation)return;data=result;$('download').disabled=false;renderResults()}catch(error){if(mine===generation){clearResults();text($('error-message'),error.message||t('network'))}}finally{running=false;$('workspace').setAttribute('aria-busy','false');text($('status'),'');if(pending||mine!==generation){clearTimeout(timer);timer=setTimeout(compute,350)}}}
function schedule(){generation++;clearResults();clearTimeout(timer);timer=setTimeout(compute,350)}
$('epsilon').addEventListener('input',schedule);$('delta').addEventListener('input',()=>{const v=Number($('delta').value);if(Number.isFinite(v)&&v>Number($('delta-slider').max))$('delta-slider').max=v;$('delta-slider').value=v;schedule()});$('delta-slider').addEventListener('input',()=>{$('delta').value=$('delta-slider').value;schedule()});
$('import').addEventListener('click',()=>$('csv-file').click());$('csv-file').addEventListener('change',async()=>{const file=$('csv-file').files[0];if(!file)return;if(file.size>1048576){text($('error-message'),'CSV > 1 MiB');return}csvText=await file.text();fileName=file.name;text($('file-name'),fileName);selectedEvent=0;schedule()});function loadExample(){const example=examples[$('example').value];csvText=example.csv;fileName=example.source||'';$('epsilon').value=example.epsilon;$('delta').value=example.delta;$('delta-slider').max=example.slider_max;$('delta-slider').step=example.slider_step;$('delta-slider').value=example.delta;$('sweep-deltas').value=example.deltas.join(', ');selectedEvent=0;render();schedule()}
$('sample').addEventListener('click',loadExample);$('example').addEventListener('change',loadExample);$('mode').addEventListener('change',schedule);
$('language').addEventListener('change',()=>{language=$('language').value;safeSet('relispline.language',language);render()});$('theme').addEventListener('click',()=>{theme=theme==='dark'?'light':'dark';safeSet('relispline.theme',theme);render()});$('download').addEventListener('click',()=>{if(!data)return;const raw={...data};delete raw.charts;const url=URL.createObjectURL(new Blob([JSON.stringify(raw,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='relispline-result.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});function renderSweep(){if(!sweepData)return;const body=$('sweep-rows');body.replaceChildren();for(const r of sweepData.rows){const tr=document.createElement('tr');for(const value of [number(r.delta),number(r.knot_count),r.optimal?t('optimal'):t('unknown'),number(r.audit.max_crossing_displacement),number(r.timing_seconds.end_to_end*1000)+' ms']){const td=document.createElement('td');td.textContent=value;tr.append(td)}body.append(tr)}}
$('run-sweep').addEventListener('click',async()=>{if(sweepRunning||running)return;const mine=generation;sweepRunning=true;$('run-sweep').disabled=true;text($('status'),t('busy'));try{const tokens=$('sweep-deltas').value.split(',').map(s=>s.trim());if(tokens.some(s=>!s))throw Error(t('invalid'));const deltas=tokens.map(Number);if(deltas.some(d=>!Number.isFinite(d)||d<0))throw Error(t('invalid'));const response=await fetch('/api/window-sweep',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({csv:csvText,epsilon:Number($('epsilon').value),deltas})});const result=await response.json();if(!response.ok)throw Error(result.error||t('invalid'));if(mine===generation){sweepData=result;renderSweep()}}catch(error){if(mine===generation){sweepData=null;$('sweep-rows').replaceChildren();text($('error-message'),error.message)}}finally{sweepRunning=false;$('run-sweep').disabled=false;if(!running)text($('status'),'')}});
render();compute();
'''


def build_live_html():
    from .demo import STYLE
    panels = []
    for mode in ("strict","event_window"):
        cache = '<span id="strict-cache" hidden>↺</span>' if mode == "strict" else ""
        panels.append(f'''<section class="chart-panel"><div class="chart-heading"><h2><span data-i18n="{mode}"{' id="window-title"' if mode == "event_window" else ''}></span>{cache}</h2><div class="legend"><span><i class="source-legend" data-title="source"></i></span><span><i></i>A</span><span><i class="b"></i>B</span></div></div><div id="{mode}-chart"><div class="empty-chart"></div></div><dl class="metrics"><div><dt data-i18n="knots"></dt><dd id="{mode}-knots">—</dd></div><div><dt data-i18n="vertices"></dt><dd id="{mode}-vertices">—</dd></div><div><dt data-i18n="time"></dt><dd id="{mode}-time">—</dd></div></dl><div class="states"><span id="{mode}-certificate"></span><span class="error-line" id="{mode}-error"></span><div class="fallback" id="{mode}-fallback"></div></div></section>''')
    translations = json.dumps(TRANSLATIONS,ensure_ascii=False).replace("<","\\u003c")
    examples = {
        "overlap":{"csv":"x,A,B\n"+"".join(f"{i},{a},0\n" for i,a in enumerate([-3,-2,-1,1,2,1,-1,-2,-3])),"epsilon":.5,"delta":3,"slider_max":8,"slider_step":.125,"deltas":[0,.125,1,1.5,2,3]},
        "real":{"csv":(Path(__file__).with_name("assets")/"phase3-mitdb.csv").read_text(encoding="utf-8"),"epsilon":.02,"delta":4/360,"slider_max":.1,"slider_step":1/360,"deltas":[0,1/360,4/360,16/360],"source":"MIT-BIH · 100 · 0–255 · mV / s"},
        "contact":{"csv":"x,A,B\n0,1,0\n1,0,0\n2,1,0\n3,-1,0\n4,1,0\n","epsilon":.5,"delta":2,"slider_max":4,"slider_step":.125,"deltas":[0,.125,1,2]},
    }
    example_data = json.dumps(examples,ensure_ascii=False).replace("<","\\u003c")
    sample = json.dumps(examples["overlap"]["csv"]).replace("<","\\u003c")
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Relispline</title>{FAVICON}<style>{STYLE}{LIVE_STYLE}</style></head><body><main class="app"><header class="topbar"><div class="brand">{MARK}Relispline</div><div class="tools"><a class="text-button" href="/many" style="text-decoration:none">2–8</a><select class="lang" id="language" aria-label="语言"><option value="zh">简体中文</option><option value="en">English</option><option value="ja">日本語</option></select><button class="icon-button" id="theme" type="button"><svg class="icon night-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.2A8.7 8.7 0 0 1 9.8 4a8.7 8.7 0 1 0 10.2 10.2Z"/></svg><svg class="icon day-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.8"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg></button><button class="icon-button" id="download" data-title="export" type="button"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M5 16v4h14v-4"/></svg></button></div></header><div class="controls"><div class="file-tools"><button class="text-button" id="import" data-i18n="import" type="button"></button><button class="text-button" id="sample" data-i18n="sample" type="button"></button><select class="lang" id="example" aria-label="Example"><option value="overlap" data-i18n="fixture"></option><option value="real" data-i18n="real"></option><option value="contact" data-i18n="contact_sample"></option></select><span class="file-name" id="file-name"></span><input id="csv-file" type="file" accept=".csv,text/csv" hidden></div><div class="field"><select class="lang" id="mode" aria-label="Window mode"><option value="event_window_ordered" data-i18n="event_window_ordered"></option><option value="event_window" data-i18n="restricted"></option></select></div><div class="field"><label for="epsilon">ε</label><input id="epsilon" type="number" min="0" step="any" value="0.5"></div><div class="field delta-field"><label for="delta-slider">δ</label><input id="delta-slider" type="range" min="0" max="8" step="0.125" value="3"><input id="delta" aria-label="δ" type="number" min="0" step="any" value="3"></div></div><div class="control-note"><span data-i18n="upload"></span><span id="request-time"></span><span id="status" role="status" aria-live="polite"></span></div><p id="error-message" role="alert"></p><div class="workspace" id="workspace"><div class="charts">{''.join(panels)}</div></div><section class="event-section"><div class="event-heading"><b data-i18n="events"></b><span id="event-count"></span></div><div class="event-scroll"><table class="event-table" id="event-table"><thead><tr><th>#</th><th data-i18n="original"></th><th data-i18n="output"></th><th data-i18n="shift"></th></tr></thead><tbody id="event-rows"></tbody></table></div><div class="event-detail" id="event-detail"></div><details class="exact-details" id="event-exact" hidden><summary data-i18n="exact"></summary><pre id="exact-data"></pre></details></section><section class="event-section"><div class="event-heading"><b data-i18n="tradeoff"></b><button class="text-button" id="run-sweep" type="button" data-i18n="run"></button></div><div class="field"><label for="sweep-deltas">δ</label><input id="sweep-deltas" type="text" value="0, 0.125, 1, 1.5, 2, 3" style="width:100%;font:12px Consolas,monospace;background:var(--surface);color:var(--text);border:1px solid var(--line);border-radius:5px;padding:6px"></div><div class="event-scroll"><table class="event-table"><thead><tr><th>δ</th><th data-i18n="knots"></th><th data-i18n="cert"></th><th data-i18n="shift"></th><th data-i18n="time"></th></tr></thead><tbody id="sweep-rows"></tbody></table></div></section><div class="bottom"><details class="details"><summary data-i18n="raw"></summary><pre id="raw"></pre></details><span class="count-note" id="input-count"></span></div></main><script type="application/json" id="translations">{translations}</script><script type="application/json" id="sample-data">{sample}</script><script type="application/json" id="example-data">{example_data}</script><script>{LIVE_SCRIPT}</script></body></html>'''
