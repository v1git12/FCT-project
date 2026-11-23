"""The single-page UI. All result text is inserted with textContent, never innerHTML."""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AMIE: Adverse Media &amp; Entity Screening</title>
<style>
  :root{--bg:#f5f6f8;--card:#fff;--ink:#1c2430;--mut:#667085;--line:#e3e6eb;--acc:#1f4fd8;
        --warn:#b54708;--warnbg:#fff4e5;--ok:#067647;--okbg:#e8f6ee;--bad:#b42318;--badbg:#fdecea}
  *{box-sizing:border-box} body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
  header{background:#10192b;color:#fff;padding:18px 28px}
  header h1{margin:0;font-size:20px;font-weight:600} header p{margin:2px 0 0;color:#aab4c8;font-size:13px}
  main{max-width:920px;margin:24px auto;padding:0 20px}
  form{display:flex;gap:10px;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
  input[type=text]{flex:1;min-width:240px;font:inherit;padding:10px 12px;border:1px solid #c9ced6;border-radius:8px}
  select,button{font:inherit;padding:10px 14px;border-radius:8px;border:1px solid #c9ced6;background:#fff}
  button{background:var(--acc);color:#fff;border-color:var(--acc);cursor:pointer;font-weight:600}
  .banner{margin:16px 0;padding:10px 14px;border-radius:8px;background:var(--warnbg);color:var(--warn);font-size:13px;border:1px solid #fedf89}
  .card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:14px 0}
  .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
  .name{font-size:18px;font-weight:650} .sub{color:var(--mut);font-size:13px}
  .badge{display:inline-block;font-size:12px;font-weight:600;padding:2px 9px;border-radius:99px;margin-right:6px}
  .b-exact{background:var(--badbg);color:var(--bad)} .b-close{background:var(--warnbg);color:var(--warn)}
  .b-part{background:#eef2ff;color:#3538cd} .b-list{background:#10192b;color:#fff} .b-rev{background:var(--warnbg);color:var(--warn)}
  .bar{height:8px;background:#e9ecf1;border-radius:99px;overflow:hidden;width:160px;margin-top:6px}
  .bar>i{display:block;height:100%;background:var(--acc)}
  .score{text-align:right;font-weight:650;font-size:20px}
  .expl{margin:12px 0;padding:10px 12px;background:#f8f9fb;border-left:3px solid var(--acc);border-radius:4px;font-size:14px}
  h3{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);margin:14px 0 6px}
  .ev{border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:6px 0;font-size:14px}
  .ev b{font-weight:600} .none{padding:22px;text-align:center;color:var(--mut)}
  .clear{background:var(--okbg);color:var(--ok)}
  footer{color:var(--mut);font-size:12px;margin:22px 0 40px} code{background:#eceff3;padding:1px 5px;border-radius:4px}
</style></head><body>
<header><h1>AMIE &middot; Adverse Media &amp; Entity Screening</h1>
<p>Financial Crimes Technology prototype. Candidates for analyst review only.</p></header>
<main>
<form id="f"><input type="text" id="q" maxlength="200" placeholder="Enter a client or counterparty name" autofocus required>
<select id="t" title="Minimum name similarity"><option value="0.5">Similarity &ge; 0.5</option><option value="0.6" selected>Similarity &ge; 0.6</option>
<option value="0.7">Similarity &ge; 0.7</option><option value="0.8">Similarity &ge; 0.8</option></select>
<button type="submit">Screen</button></form>
<div class="banner">Every result is a <b>candidate for review</b>. This tool never confirms or clears a match, and
&ldquo;no candidate found&rdquo; is not a clearance.</div>
<div id="out"></div><footer id="audit"></footer></main>
<script>
const $=id=>document.getElementById(id);
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
const TYPE={exact_normalised:["Exact match (normalised)","b-exact"],close_variant:["Close variant","b-close"],partial:["Partial match","b-part"]};
function card(h){
  const c=el("div","card"),top=el("div","top"),l=el("div"),r=el("div","score");
  l.append(el("div","name",h.entity));
  const meta=el("div","sub");
  const [lbl,cls]=TYPE[h.match_type];
  const b1=el("span","badge "+cls,lbl);meta.append(b1);
  if(h.on_watchlist)meta.append(el("span","badge b-list","Watchlist"));
  meta.append(el("span","badge b-rev",h.disposition.replace("_"," ")));
  l.append(meta);
  const lm=h.list_metadata||{};const bits=[lm.program&&("Program: "+lm.program),lm.type&&("Type: "+lm.type),h.list_entry&&("Entry: "+h.list_entry)].filter(Boolean);
  if(bits.length)l.append(el("div","sub",bits.join("  ·  ")));
  r.append(el("div","",h.similarity.toFixed(2)));const bar=el("div","bar"),i=el("i");i.style.width=(h.similarity*100)+"%";bar.append(i);r.append(bar);
  r.append(el("div","sub","matched on: "+h.matched_name));
  top.append(l,r);c.append(top,el("div","expl",h.explanation));
  c.append(el("h3","","Adverse media ("+h.adverse_media.length+")"));
  if(!h.adverse_media.length)c.append(el("div","sub","No news or adverse-media chunks mention this entity in the loaded data."));
  h.adverse_media.forEach(e=>{const d=el("div","ev");d.append(el("b","",e.source),el("div","",e.snippet));c.append(d)});
  if(h.related_entities.length){c.append(el("h3","","Co-mentioned entities"));c.append(el("div","",h.related_entities.join(", ")))}
  return c}
async function run(q,t){
  const out=$("out");out.replaceChildren(el("div","none","Screening…"));
  const res=await fetch("/api/screen?q="+encodeURIComponent(q)+"&threshold="+t);
  const j=await res.json();out.replaceChildren();
  if(!res.ok){out.append(el("div","card none",j.error||"Error"));return}
  out.append(el("div","sub","Query: “"+j.query+"” → normalised key “"+j.query_key+"” · "+j.hits.length+" candidate(s)"));
  if(!j.hits.length)out.append(el("div","card none","No candidate found. This is NOT a clearance: check list coverage and spelling variants."));
  j.hits.forEach(h=>out.append(card(h)));
  const a=j.audit;$("audit").textContent="Audit: "+a.screened_at+" · pipeline "+a.pipeline_version+" · model "+a.embedding_model+" · threshold "+a.similarity_threshold+" · "+a.chunks_indexed+" chunks indexed"}
$("f").addEventListener("submit",e=>{e.preventDefault();const q=$("q").value.trim();if(q){history.replaceState(null,"","?q="+encodeURIComponent(q)+"&t="+$("t").value);run(q,$("t").value)}});
const p=new URLSearchParams(location.search);if(p.get("t"))$("t").value=p.get("t");
if(p.get("q")){$("q").value=p.get("q");run(p.get("q"),$("t").value)}
</script></body></html>"""
