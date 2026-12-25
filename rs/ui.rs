pub const INDEX_HTML: &str = r##"<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Report Paper Rust Studio v2.0</title>
<style>
:root{--bg:#0b1120;--card:#111827;--bd:#1e293b;--tx:#e2e8f0;--mut:#94a3b8;--acc:#38bdf8;--ok:#10b981;--err:#f87171}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--tx);padding:20px}
header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:16px;flex-wrap:wrap}
h1{margin:0;font-size:20px;letter-spacing:-.02em}h2{margin:0 0 10px;font-size:14px;color:var(--acc);text-transform:uppercase;letter-spacing:.04em}
.badge{padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;background:#1e293b;color:var(--mut);border:1px solid var(--bd)}
.badge.ok{color:var(--ok);border-color:#065f46;background:#064e3b44}.badge.err{color:var(--err);border-color:#7f1d1d;background:#7f1d1d44}
#kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:16px}
.kpi,.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px 14px}
.kpi b{display:block;font-size:22px;color:#f8fafc;margin-top:2px}.kpi span{font-size:11px;color:var(--mut);text-transform:uppercase}
#toolbar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
button{background:#1e293b;color:var(--tx);border:1px solid #334155;border-radius:8px;padding:8px 13px;font:600 13px/1 inherit;cursor:pointer;transition:.15s}
button:hover{border-color:var(--acc);color:#fff}button.pri{background:#0284c7;border-color:#0284c7;color:#fff}button.pri:hover{background:#0369a1}
.grid{display:grid;grid-template-columns:minmax(300px,1fr) minmax(360px,1.35fr);gap:14px;align-items:start}
@media(max-width:860px){.grid{grid-template-columns:1fr}}
.stack{display:flex;flex-direction:column;gap:14px}
textarea,input{width:100%;background:#0f172a;color:var(--tx);border:1px solid #334155;border-radius:8px;padding:9px 10px;font:13px/1.5 inherit}
textarea{min-height:96px;resize:vertical}.row{display:flex;gap:8px;margin-top:8px;align-items:center}
pre{margin:10px 0 0;background:#020617;border:1px solid var(--bd);border-radius:8px;padding:12px;overflow:auto;max-height:520px;font:12px/1.45 ui-monospace,SFMono-Regular,monospace;color:#cbd5e1;white-space:pre-wrap;word-break:break-word}
#tool-out{max-height:220px}#preview{width:100%;height:520px;border:1px solid var(--bd);border-radius:8px;background:#0f172a;margin-top:10px}
.out-head{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--mut)}
</style>
</head>
<body>
<header><h1>Report Paper Rust Studio v2.0</h1><span id="status" class="badge">Connecting...</span></header>
<section id="kpis">
  <div class="kpi"><span>Roles</span><b id="kpi-roles">—</b></div>
  <div class="kpi"><span>Manuscripts</span><b id="kpi-manuscripts">—</b></div>
  <div class="kpi"><span>Sources</span><b id="kpi-sources">—</b></div>
  <div class="kpi"><span>Stories</span><b id="kpi-stories">—</b></div>
  <div class="kpi"><span>API Latency</span><b id="kpi-latency">— ms</b></div>
</section>
<nav id="toolbar">
  <button id="btn-overview" class="pri">Overview</button>
  <button id="btn-budget">Budget Audit</button>
  <button id="btn-sources">Source Audit</button>
  <button id="btn-verify">Verify All</button>
  <button id="btn-manuscripts">Manuscripts</button>
  <button id="btn-presenter">Presenter View</button>
</nav>
<main class="grid">
  <div class="stack">
    <section class="card">
      <h2>Text-Master Linter &amp; Time Estimator</h2>
      <textarea id="draft" placeholder="Paste lecture draft here...">今天我们从第一性原理出发，探讨人工智能如何重塑学术研究与深度写作的底层逻辑。值得注意的是，真正决定报告质量的不是堆砌辞藻，而是清晰的证据链、克制的表达与精准的节奏控制。</textarea>
      <div class="row"><button id="btn-lint" class="pri">Estimate &amp; Lint</button></div>
      <pre id="tool-out">Click "Estimate &amp; Lint" to run speaking-time &amp; style checks.</pre>
    </section>
    <section class="card">
      <h2>Story Bank Quick Add</h2>
      <div class="row"><input id="story-title" type="text" placeholder="Story title"><button id="btn-add-story" class="pri">Add Story</button></div>
    </section>
  </div>
  <section class="card">
    <div class="out-head"><strong>Live Output</strong><span id="out-meta">Idle</span></div>
    <iframe id="preview" hidden title="Presenter Preview"></iframe>
    <pre id="out">Loading studio overview...</pre>
  </section>
</main>
<script>
const $=id=>document.getElementById(id),out=$('out'),meta=$('out-meta'),prev=$('preview');
const cnt=(o,k)=>Array.isArray(o?.[k])?o[k].length:(o?.[k+'_count']??o?.counts?.[k]??o?.summary?.[k]??o?.stats?.[k]??(typeof o?.[k]==='number'?o[k]:'—'));
async function req(url,opts){const t0=performance.now(),r=await fetch(url,opts),txt=await r.text(),ms=+(performance.now()-t0).toFixed(1);$('kpi-latency').textContent=ms+' ms';let data=txt;try{data=JSON.parse(txt)}catch{}return{ok:r.ok,status:r.status,ms,data,txt}}
function show(label,res,isHtml){prev.hidden=!isHtml;out.hidden=isHtml;if(isHtml){prev.srcdoc=res.txt;out.textContent=''}else{prev.removeAttribute('srcdoc');out.textContent=JSON.stringify(res.data,null,2)}meta.textContent=`${label} · HTTP ${res.status} · ${res.ms} ms`}
function setKpis(d){if(!d||typeof d!=='object')return;$('kpi-roles').textContent=cnt(d,'roles');$('kpi-manuscripts').textContent=cnt(d,'manuscripts');$('kpi-sources').textContent=cnt(d,'sources');$('kpi-stories').textContent=cnt(d,'stories')}
async function runGet(url,isHtml){const r=await req(url);if(url==='/api/overview'&&r.ok)setKpis(r.data);show('GET '+url,r,isHtml);return r}
$('btn-overview').onclick=()=>runGet('/api/overview');$('btn-budget').onclick=()=>runGet('/api/audit/budget');$('btn-sources').onclick=()=>runGet('/api/audit/sources');$('btn-verify').onclick=()=>runGet('/api/verify-all');$('btn-manuscripts').onclick=()=>runGet('/api/manuscripts');$('btn-presenter').onclick=()=>runGet('/api/export/presenter-html',true);
$('btn-lint').onclick=async()=>{const text=$('draft').value,h={'Content-Type':'application/json'};const [est,lnt]=await Promise.all([req('/api/tools/estimate-time',{method:'POST',headers:h,body:JSON.stringify({text})}),req('/api/tools/lint-text',{method:'POST',headers:h,body:JSON.stringify({text,mode:'lecture_spoken'})})]);const res={ok:est.ok&&lnt.ok,status:lnt.status,ms:+(est.ms+lnt.ms).toFixed(1),data:{estimate_time:est.data,lint_text:lnt.data}};$('tool-out').textContent=JSON.stringify(res.data,null,2);show('POST /api/tools/{estimate-time,lint-text}',res,false)};
$('btn-add-story').onclick=async()=>{const title=$('story-title').value.trim();if(!title)return;const r=await req('/api/stories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title,summary:title})});show('POST /api/stories',r,false);if(r.ok){$('story-title').value='';const ov=await req('/api/overview');if(ov.ok)setKpis(ov.data)}};
(async()=>{try{const [h,ov]=await Promise.all([req('/api/health'),req('/api/overview')]);const st=$('status');st.textContent=h.ok?`Engine Online · ${h.data?.version||h.data?.status||'OK'} (${h.ms} ms)`:`Engine Error (${h.status})`;st.className='badge '+(h.ok?'ok':'err');if(ov.ok)setKpis(ov.data);show('GET /api/overview',ov,false)}catch(e){$('status').textContent='Offline';$('status').className='badge err';out.textContent=String(e)}})();
</script>
</body></html>"##;
