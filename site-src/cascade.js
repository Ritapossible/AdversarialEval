// Telegraph Cascade page: asks our live Miners (same origin, /p/<slug>/<endpoint>) and shows their answers.
// Two cards ask osuwon-footing, another builder's Miner (7039), called directly while its validation is pending.
(()=>{
const BASE='/p/';
const FOOTING='https://osuwon-footing.ace-won.workers.dev/footing';
const PORT='https://countersign.ink/api/miners/countersign-maritime/port';
const PORT_BY='countersign-maritime · /port · Miner 6596 (Anthony), called directly';
const WHATIF='https://countersign.ink/api/miners/countersign-supply-chain/propagate';
const WHATIF_BY='countersign-supply-chain · /propagate (Anthony) · combines Miners 6596, 6515 and 7039 · called directly';
const COST='https://34-153-169-35.sslip.io/disruption-cost';
const COST_BY='sensei-disruption-cost · /disruption-cost · Miner 7040 (DEFI SENSEI), called directly, validation pending';
const GRID='https://telegraph-provider.vercel.app/api/aemo-exposure';
const GRID_BY='aemo-exposure · /api/aemo-exposure (Chrysolite) · not a registered Miner yet, called directly';
const FOOTING_BY='osuwon-footing · /footing · Miner 7039, called directly, validation pending';
const $=id=>document.getElementById(id);
const RUN={};               // every raw answer shown on the page, for the download
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl=u=>/^https:\/\//.test(String(u||''))?u:'';

async function ask(slug,ep,body){
  const t0=performance.now();
  try{
    const r=await fetch(BASE+slug+ep,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    return {ok:r.ok&&!j.error,status:r.status,ms:Math.round(performance.now()-t0),body:j,request:body,url:BASE+slug+ep};
  }catch(e){return {ok:false,status:0,ms:Math.round(performance.now()-t0),body:{error:String(e)},request:body,url:BASE+slug+ep}}
}

// GET for Footing, same shape as ask(). body holds the fields fill() reads, raw keeps Footing's reply;
// read() turns the reply's result into {verified, facts}. A timeout or an unexpected reply is "no answer".
async function footing(params,read){
  const url=FOOTING+'?'+new URLSearchParams(params),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(10000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error)return {ok:false,status:r.status,ms:ms(),body:{error:String((j.error&&j.error.message)||j.error||'HTTP '+r.status)},raw:j,request:params,url,facts:[]};
    const {verified,facts}=read(j.result);
    // Confirmation links are listed with their shops, so they are not repeated as sources.
    const evidence=(j.sources||[]).filter(s=>!String(s.name).startsWith('Confirmation')).map(s=>({source:s.name,url:s.url,detail:s.date?`dated ${s.date}`:s.version?`version ${s.version}`:''}));
    return {ok:true,status:r.status,ms:ms(),body:{answer:j.result.reason,evidence,limitations:j.limits,verified},raw:j,request:params,url,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:params,url,facts:[]}}
}

// Countersign port conditions (Miner 6596). Outside the Baltic its congestion and wait are estimated
// from sea state and wind; the card reads its vessels_waiting_measured and wait_hours_basis flags.
async function portAsk(code){
  const url=PORT+'?'+new URLSearchParams({port:code}),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(10000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error||!j.congestion_level)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:{port:code},url,facts:[]};
    const measured=j.vessels_waiting_measured===true&&j.vessels_waiting!=null,estimated=j.wait_hours_basis?j.wait_hours_basis==='marine_weather_estimate':!measured,m=j.marine_conditions||{};
    const host=s=>(String(s).match(/\(([a-z0-9.-]+\.[a-z]{2,})\)/)||[])[1];
    const evidence=(j.sources||[]).map(s=>({source:String(s).replace(/\s*\(.*\)$/,''),url:host(s)?'https://'+host(s)+'/':'',fetched_at:j.as_of}));
    const facts=[
      `Congestion: <strong>${esc(String(j.congestion_level).toUpperCase())}</strong>, wait about ${esc(j.wait_hours)} h`+(estimated?' <em>(estimated from sea state and wind, not from ships counted at anchor)</em>':''),
      `Sea and wind: waves ${esc(m.wave_height_m)} m, wind ${esc(m.wind_speed_kmh)} km/h, gusts ${esc(m.wind_gusts_kmh)} km/h`,
      measured?`Ships waiting at anchor: ${esc(j.vessels_waiting)}`:'Ships waiting at anchor: <strong>not measured</strong> for this port',
      `Terminals: ${list(j.stevedores||[])}`,
      `Critical infrastructure (SOCI Act): ${j.soci_critical_infrastructure===true?'yes':j.soci_critical_infrastructure===false?'no':'not stated'}`,
      `Industries exposed, as the Miner lists them: ${list(j.exposed_industries||[])}`];
    return {ok:true,status:r.status,ms:ms(),chip:estimated?['warn','estimate']:null,
      body:{answer:j.answer,evidence,limitations:j.caveats,verified:true},raw:j,request:{port:code},url,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:{port:code},url,facts:[]}}
}

async function runPort(){
  const host=$('c-port');host.innerHTML='';$('go-port').disabled=true;
  const code=$('port').value,c=card(host,'port','Port conditions: '+code,PORT_BY);
  const {facts,...r}=await portAsk(code);
  fill(c,r,facts);
  $('go-port').disabled=false;
}

// Countersign propagation (Anthony). Its risk level and probability come from Countersign's own
// scenario model: what would happen IF the target were disrupted. It is not a report that anything
// is disrupted now, so the card says that first and keeps Footing's links (ace) apart from the model.
async function whatIfAsk(target,duration){
  const req={shipment:target,duration,mode:'live'},t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(WHATIF,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(req),signal:AbortSignal.timeout(30000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error||!j.risk_level)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:req,url:WHATIF,facts:[]};
    const h=(j.horizons||{})[j.duration||duration]||{},po=j.propagation_orders||{};
    const links=(po.order_2_dependent_organisations||[]).filter(l=>l&&l.evidence_class==='confirmed_public_link');
    const pct=typeof j.delay_probability==='number'?Math.round(j.delay_probability*100)+'%':'not given';
    // The far party of a link is l.organisation; the near party is the other side. If the near party is
    // itself one of the target's counterparties, the link is a second hop (the API labels both alike).
    const near=l=>l.organisation===l.supplier?l.customer:l.supplier,orgs=new Set(links.map(l=>l.organisation));
    const direct=links.filter(l=>!orgs.has(near(l))),hop2=links.filter(l=>orgs.has(near(l)));
    const li=l=>{const u=safeUrl(l.source_url);
      return `<li>${esc(l.relation||l.organisation)}${l.supplies?` (${esc(l.supplies)})`:''}, effect ${esc(l.effect||'unknown')}${l.source_date?`, ${esc(l.source_date)}`:''}${u?` · <a href="${esc(u)}" target="_blank" rel="noopener">${esc(l.source_type||'source')}</a>`:''}</li>`};
    const shown=(xs,n)=>xs.slice(0,n).map(li).join('')+(xs.length>n?`<li>and ${xs.length-n} more (see the raw answer)</li>`:'');
    const vias=[...new Set(hop2.map(near))].map(esc).join(', ');
    const ports=(j.ports_assessed||[]).slice(0,4).map(p=>`${esc(p.locode)} ${esc(String(p.congestion_level||'').toUpperCase())}`);
    const prec=j.historical_precedent,pu=prec&&safeUrl(prec.source_url);
    const facts=[
      `<strong>What-if, not a live alert.</strong> Nothing here says ${esc(j.target||target)} is disrupted now.`,
      `Countersign's scenario model, if disrupted for ${esc(j.duration||duration)}: <strong>${esc(String(j.risk_level).toUpperCase())}</strong>, ${esc(pct)} delay or knock-on risk. This is the model's estimate, not a measurement.`,
      h.operational_impact?`Likely effect (model): ${esc(h.operational_impact)}`:'',
      (h.affected_industries||[]).length?`Industries the model expects to feel it: ${list(h.affected_industries)}`:'',
      direct.length?`Confirmed public links, from ace's Footing (#7039): ${direct.length}<ul>${shown(direct,6)}</ul>`:'Confirmed public links from Footing: none found for this name.',
      hop2.length?`One step further, via ${vias} (not links to ${esc(j.target||target)} itself): ${hop2.length}<ul>${shown(hop2,3)}</ul>`:'',
      ports.length?`Live port weather (#6596, estimates): ${ports.join('; ')}`:'',
      prec&&prec.event?`Past event the model compares with: ${esc(prec.event)}${prec.date?`, ${esc(prec.date)}`:''}${pu?` · <a href="${esc(pu)}" target="_blank" rel="noopener">source</a>`:''}`:'',
      (h.assumptions||[]).length?`Assumes: ${list(h.assumptions,3)}`:'',
      (h.invalidation_conditions||[]).length?`Wrong if: ${list(h.invalidation_conditions,3)}`:''].filter(Boolean);
    const named=(j.sources||[]).map(x=>({source:String(x)}));
    const answer=`If ${j.target||target} were disrupted for ${j.duration||duration}, Countersign's scenario model rates the knock-on risk ${String(j.risk_level).toUpperCase()} (${pct}). This is a what-if projection, not a report of a current disruption.`;
    return {ok:true,status:r.status,ms:ms(),chip:['warn','scenario'],
      body:{answer,evidence:named,limitations:j.unknowns||[],verified:true},raw:j,request:req,url:WHATIF,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:req,url:WHATIF,facts:[]}}
}

async function runWhatIf(){
  const host=$('c-wi');host.innerHTML='';$('go-wi').disabled=true;
  const t=$('wi-target').value,d=$('wi-dur').value,c=card(host,'wi','What if '+t+' is disrupted ('+d+')?',WHATIF_BY);
  const {facts,...r}=await whatIfAsk(t,d);
  fill(c,r,facts);
  $('go-wi').disabled=false;
}

// Disruption cost (Miner 7040). The Miner's host logs request text, so this card only ever sends the
// three invented contracts below. There is no box for a visitor's own terms.
const COST_EXAMPLES=[
  {id:'hosting',supplier:'Example cloud host',terms:'Monthly fee AUD 120,000. Service credit of 10% of the monthly fee if availability falls below 99.9%, and 25% if it falls below 99.0%. The customer may terminate if an outage lasts more than 72 hours.'},
  {id:'carrier',supplier:'Example freight carrier',terms:'Delay damages of AUD 2,000 per day of delay, capped at AUD 30,000.'},
  {id:'payments',supplier:'Example payments provider',terms:'Monthly fee AUD 40,000. Service credit of 5% of the monthly fee for each full 24 hours of outage, capped at 50% of the monthly fee. No credit is due if the outage is caused by a third-party network failure.'}];

function costTable(j){
  const money=(cur,n)=>n==null?'cannot be worked out':`${esc(cur||'')}&nbsp;${esc(Number(n).toLocaleString('en-AU',{maximumFractionDigits:2}))}`.trim();
  const lengths=j.totals.map(t=>t.length);
  const cell=x=>x?`<strong>${money(x.currency,x.amount_owed)}</strong>${x.cap_reached?'<br>at the cap':''}${x.can_terminate===true?'<br>can terminate':''}`:'no answer';
  const row=(name,cells)=>`<tr><td data-label="Supplier">${name}</td>${cells.map((c,i)=>`<td data-label="${esc(lengths[i])}">${c}</td>`).join('')}</tr>`;
  return `<table><thead><tr><th>Supplier</th>${lengths.map(l=>`<th>${esc(l)}</th>`).join('')}</tr></thead><tbody>`+
    j.providers.map(p=>row(esc(p.provider),lengths.map(l=>cell(p.by_length.find(x=>x.length===l))))).join('')+
    row('<strong>All three</strong>',j.totals.map(t=>`<strong>${t.owed.map(o=>money(o.currency,o.amount)).join(' + ')||'cannot be worked out'}</strong>`))+'</tbody></table>';
}

async function costAsk(){
  const req={contracts:COST_EXAMPLES,lasts_hours:[24,168,720]},t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(COST,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(req),signal:AbortSignal.timeout(10000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error||!j.providers||!j.totals)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:req,url:COST,facts:[]};
    const unsure=j.providers.flatMap(p=>(p.exclusions||[]).filter(e=>e.status!=='applied').map(e=>`${esc(p.provider)}: exclusion for ${esc(e.cause)}, ${esc(e.status)}`));
    const facts=[
      '<strong>Invented contracts, not real companies\'.</strong> Nothing you typed on this page is sent.',
      `Owed to the customer if all three were disrupted for each length:${costTable(j)}`,
      unsure.length?`Check before relying on it: ${unsure.join('; ')}`:'',
      (j.missing||[]).length?`Missing from the terms: ${list(j.missing)}`:'',
      `<details><summary>The three example contracts</summary><ul>${COST_EXAMPLES.map(c=>`<li><strong>${esc(c.supplier)}</strong>: ${esc(c.terms)}</li>`).join('')}</ul></details>`,
      `<details><summary>The working (${(j.obligations||[]).length} lines)</summary><ul>${(j.obligations||[]).map(o=>`<li>${esc(o)}</li>`).join('')}</ul></details>`].filter(Boolean);
    return {ok:true,status:r.status,ms:ms(),chip:['warn','example contracts'],
      body:{answer:j.summary,limitations:j.assumptions,verified:true},raw:j,request:req,url:COST,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:req,url:COST,facts:[]}}
}

async function runCost(){
  const host=$('c-cost');host.innerHTML='';$('go-cost').disabled=true;
  const c=card(host,'cost','What suppliers owe when a disruption lasts',COST_BY);
  const {facts,...r}=await costAsk();
  fill(c,r,facts);
  $('go-cost').disabled=false;
}

// Australian grid price shock (Chrysolite). AEMO's published prices and the sector figures worked out
// from them are different kinds of fact, so the card keeps them in two labelled blocks.
async function gridAsk(region){
  const req={node_or_zone:region,interval_start:'latest'},url=GRID+'?'+new URLSearchParams(req),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(30000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    const p=j.price_aud_per_mwh,x=j.exposure,w=j.window;
    if(!r.ok||j.error||!p||!x||!w)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:req,url,facts:[]};
    const aud=(n,d=0)=>(n<0?'-':'')+'A$'+Math.abs(n).toLocaleString('en-AU',{minimumFractionDigits:d,maximumFractionDigits:d});
    const up=p.change_vs_normal>=0,at=t=>String(t).slice(0,16).replace('T',' '),whole=w.coverage_pct===100;
    const cost=n=>`${aud(Math.abs(n))} ${n>=0?'more':'less'}`;
    const facts=[
      `<strong>Published by AEMO</strong><ul>
        <li>Average price: <strong>${esc(aud(p.window_average,2))}</strong> per MWh, peak ${esc(aud(p.window_peak,2))}</li>
        <li>Normal at these times of day, average of the last ${esc(p.baseline_days)} days: ${esc(aud(p.normal_same_times_of_day,2))} per MWh</li>
        <li>Five-minute prices found: ${esc(w.intervals_found)} of ${esc(w.intervals_expected)}</li></ul>`,
      `<strong>Estimated from those prices and yearly electricity use (${esc(x.year)})</strong><ul>
        <li>All electricity used in ${esc(x.state)}: about ${esc(cost(x.total_spot_cost_change_aud))} than normal at spot prices</li>
        ${(x.sectors||[]).filter(s=>s.spot_cost_change_aud!=null).slice(0,5).map(s=>`<li>${esc(String(s.sector).split(' (')[0])}: about ${esc(cost(s.spot_cost_change_aud))}</li>`).join('')}</ul>`,
      'Whether power was cut: <strong>not checked by this card</strong>'];
    const evidence=((j.sources||{}).prices||[]).map(s=>{const [u,...d]=String(s).split(' ');return {source:'AEMO prices, '+(u.split('/').filter(Boolean).pop()||'NEMweb'),url:u,fetched_at:j.checked_at,detail:d.join(' ').replace(/[()]/g,'')}});
    evidence.splice(1,0,{source:'Australian Energy Statistics 2026, Table F (DCCEEW)',url:(j.sources||{}).industry_use,detail:'yearly electricity use by industry'});
    return {ok:true,status:r.status,ms:ms(),chip:whole?['ok','prices verified']:['warn',`${w.coverage_pct}% of prices found`],
      body:{answer:`From ${at(w.start)} to ${at(w.end)} UTC, wholesale power in ${x.state} averaged ${aud(p.window_average,2)} per MWh, ${aud(Math.abs(p.change_vs_normal),2)} ${up?'above':'below'} normal.`,
        evidence,limitations:["A price shock, not anyone's bill.",'A price spike is not a blackout.',...(j.unknowns||[])],verified:whole},raw:j,request:req,url,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:req,url,facts:[]}}
}

async function runGrid(){
  const host=$('c-grid');host.innerHTML='';$('go-grid').disabled=true;
  const s=$('grid-region'),c=card(host,'grid','Power prices: '+s.options[s.selectedIndex].text,GRID_BY);
  const {facts,...r}=await gridAsk(s.value);
  fill(c,r,facts);
  $('go-grid').disabled=false;
}

function card(host,key,title,miner){
  const d=document.createElement('article');d.className='card';d.id='card-'+key;
  d.innerHTML=`<h3>${esc(title)}<span class="chip wait">asking…</span></h3><div class="meta">${esc(miner)}</div>`;
  host.appendChild(d);return d;
}

// Status from the Miner's own fields: verified true = checked against the source; anything else is shown as not settled.
function chip(res,good){
  if(!res.ok)return ['bad','no answer'];
  if(res.chip)return res.chip;
  if(res.body.verified!==true)return ['warn','not settled by the source'];
  return good===false?['warn','verified · needs attention']:['ok','verified'];
}

function fill(el,res,facts,good){
  RUN[el.id]=res;
  const b=res.body,[cls,txt]=chip(res,good);
  const ev=(b.evidence||[]).slice(0,6).map(e=>{const u=safeUrl(e.url);return `<li>${u?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(e.source)}</a>`:esc(e.source)}${e.fetched_at?` · fetched ${esc(e.fetched_at)}`:''}${e.detail?` · ${esc(e.detail)}`:''}</li>`}).join('');
  const lim=(b.limitations||[]).map(l=>`<li>${esc(l)}</li>`).join('');
  el.querySelector('.chip').className='chip '+cls;el.querySelector('.chip').textContent=txt;
  el.insertAdjacentHTML('beforeend',
    `<p class="ans">${esc(b.answer||b.reason||b.error||'')}</p>`+
    (facts&&facts.length?`<ul class="facts">${facts.map(f=>`<li>${f}</li>`).join('')}</ul>`:'')+
    (ev?`<details><summary>Sources (${(b.evidence||[]).length})</summary><ul class="ev">${ev}</ul></details>`:'')+
    (lim?`<details><summary>Limits of this answer (${(b.limitations||[]).length})</summary><ul class="lim">${lim}</ul></details>`:'')+
    `<details><summary>Raw answer · ${res.ms} ms · HTTP ${res.status}</summary><pre>${esc(JSON.stringify({request:res.request,endpoint:res.url,response:res.raw||b},null,1))}</pre></details>`);
}

const list=(xs,n=8)=>xs.slice(0,n).map(esc).join('; ')+(xs.length>n?`; and ${xs.length-n} more`:'');
const link=(u,text)=>safeUrl(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(text)}</a>`:esc(text);

// Footing, recorded links: who relies on the organisation and who sells to it, kept apart.
function impact(x){
  const hop=p=>`${esc(p.supplier)} supplies ${esc(p.customer)} with ${esc(p.supplies)}<br>“${esc(p.quote)}”<br>${link(p.source_url,p.source_type||'source')}, dated ${esc(p.document_date||'not stated')}${p.status==='current'?'':` · status ${esc(p.status)}`}`;
  const group=(title,xs)=>`<strong>${esc(title)} (${xs.length})</strong>${xs.length?`<ul>${xs.map(o=>`<li><strong>${esc(o.organisation)}</strong>${o.order>1?` (${esc(o.order)} links away)`:''}<br>${o.path.map(hop).join('<br>')}<br>Effect: ${esc(o.effect)}</li>`).join('')}</ul>`:': no recorded link'}`;
  const links=x.relies_on_it.length+x.sells_to_it.length,found=x.recognised===true&&links>0;
  return {verified:found,facts:found?[group('Relies on it',x.relies_on_it),group('Sells to it',x.sells_to_it),'<strong>A link is not proof of harm. The effect is unknown where no source says.</strong>']:[]};
}

// Footing, a past incident: a result saved from one run. Only shops a public source confirmed are named.
function rewind(x){
  const w=x.rewind,score=w.score,shops=w.confirmed_shops;
  const day=s=>String(s).replace(/^(\d{4})(\d\d)(\d\d).*/,'$1-$2-$3');
  const shop=s=>{const e=s.evidence,c=s.confirmed_later;
    return `<li><strong>${esc(s.shop)}</strong>: ${e?`page captured ${esc(day(e.captured))} points at ${esc(e.host)}`:`no ${esc(w.supplier)} host found`} · ${link(c.url,'confirmation: '+c.by)}, ${esc(c.date)}</li>`};
  const blind=shops.filter(s=>s.group==='blind'),trial=shops.filter(s=>s.group!=='blind');
  const seen=trial.filter(s=>s.evidence),missed=trial.filter(s=>!s.evidence);
  const fold=(title,xs)=>`<details><summary>${esc(title)} (${xs.length})</summary><ul>${xs.map(shop).join('')}</ul></details>`;
  return {verified:w.available===true&&shops.length>0,facts:[
    `<strong>A past incident, not a check of your domain.</strong> ${esc(w.name)}; add-on looked for: ${esc(w.supplier)}. Saved result using what was published before ${esc(w.as_of)}; nothing is looked up now.`,
    `<strong>Blind list: ${esc(score.found)} of ${esc(score.confirmed_with_pages)} confirmed shops found. Too few to judge.</strong> Missed on the blind list: ${esc(score.missed)}. ${esc(w.supplier)} was seen at ${esc(score.supplier_seen_across_list)} (the list holds ${esc(w.seen.blind.shops)}).`,
    `Confirmed shops on the blind list:<ul>${blind.map(shop).join('')}</ul>`,
    `Trial list (not blind, not in the score): ${seen.length} of ${trial.length} confirmed shops seen, ${missed.length} missed.${fold('Trial shops seen',seen)}${fold('Misses: trial shops not seen',missed)}`,
    'A widget on a page shows the shop used the supplier then. It does not show the shop was breached.']};
}

async function runOrg(ev){
  ev&&ev.preventDefault();
  const org=$('org').value.trim(),dom=$('dom').value.trim().toLowerCase(),per=$('per').value.trim();
  if(!org)return;
  setHash({tab:'org',org,dom,per});
  const host=$('c-org');host.innerHTML='';$('go-org').disabled=true;
  const jobs=[];
  const c1=card(host,'company','Who is it? Legal entity','company-register-check · /company');
  jobs.push(ask('company-register-check','/company',{name:org}).then(r=>{const b=r.body;fill(c1,r,b.legal_name?[
    `Legal name: <strong>${esc(b.legal_name)}</strong>${b.jurisdiction?` (${esc(b.jurisdiction)})`:''}`,
    b.registration_id?`Registration: ${esc(b.registration_id)}${b.lei?` · LEI ${esc(b.lei)}`:''}`:'',
    b.registered_address?`Registered address: ${esc(b.registered_address)}`:'',
    `Status: ${b.active===true?'active':b.active===false?'<strong>not active</strong>':'unknown'}`].filter(Boolean):[],b.active!==false)}));
  const c2=card(host,'sanctions','Is it sanctioned?','sanctions-list-screen · /screen');
  jobs.push(ask('sanctions-list-screen','/screen',{name:org,detail:true}).then(r=>{const b=r.body;
    const f=[`Lists read: ${list(b.lists||[])}`];
    if(b.matched)f.unshift(`<strong>Listed.</strong> ${list((b.matches||[]).map(m=>typeof m==='string'?m:(m.name||JSON.stringify(m))),3)}`);
    if(b.possible_match_review)f.push('<strong>A listed name scored just under the match rule: a person should look.</strong>');
    if((b.stale_lists||[]).length)f.push(`Answered from an older copy of: ${list(b.stale_lists)}`);
    fill(c2,r,f,!(b.matched||b.possible_match_review))}));
  const c3=card(host,'sec','What has it disclosed? SEC cyber-incident filings','sec-cyber-filings · /filings');
  jobs.push(ask('sec-cyber-filings','/filings',{entity:org+' cybersecurity incident',period:per||'last 24 months'}).then(r=>{const b=r.body;
    fill(c3,r,(b.filings||[]).length?[`${esc(b.filing_count)} filing(s):`,...(b.filings||[]).slice(0,8).map(esc)]:[])}));
  if(dom){
    const c4=card(host,'footprint','What does it depend on? Infrastructure footprint','infra-footprint · /footprint');
    jobs.push(ask('infra-footprint','/footprint',{domain:dom}).then(r=>{const b=r.body,by={};
      (b.providers||[]).forEach(p=>{(by[p.layer]=by[p.layer]||[]).push(p.provider)});
      fill(c4,r,Object.entries(by).map(([k,v])=>`${esc(k)}: ${list(v,6)}`))}));
    const c5=card(host,'dmarc','Can its email be spoofed? DMARC policy','dns-tls-facts · /email');
    jobs.push(ask('dns-tls-facts','/email',{domain:dom,record_type:'DMARC'}).then(r=>{const b=r.body;
      const rec=((b.resolvers||[])[0]||{}).records||[];const txt=String(rec[0]||'').replace(/^"|"$/g,'');
      const p=(txt.match(/\bp=(\w+)/i)||[])[1];
      fill(c5,r,[txt?`Record: <code>${esc(txt)}</code>`:'No DMARC record published.',
        p?`Policy: <strong>${esc(p)}</strong>${/^(reject|quarantine)$/i.test(p)?' (spoofed mail is blocked or quarantined)':' (spoofed mail is only reported, not blocked)'}`:''].filter(Boolean),
        !!p&&/^(reject|quarantine)$/i.test(p))}));
  }
  const c6=card(host,'links','Who relies on it, and who sells to it?',FOOTING_BY);
  jobs.push(footing({organisation:org,depth:2},impact).then(({facts,...r})=>fill(c6,r,facts)));
  await Promise.all(jobs);$('go-org').disabled=false;
}

// Loaded only from its own button; it takes nothing the visitor typed.
async function runPast(){
  const host=$('c-past');host.innerHTML='';$('go-past').disabled=true;
  const c=card(host,'past','Which add-ons did shops use before a breach?',FOOTING_BY);
  const {facts,...r}=await footing({incident:'yotpo-2026-12'},rewind);
  fill(c,r,facts);
  $('go-past').disabled=false;
}

const splitList=s=>s.split(/[\s,;]+/).map(x=>x.trim().toLowerCase()).filter(Boolean);

async function runFp(ev){
  ev&&ev.preventDefault();
  const mine=$('mine').value.trim().toLowerCase(),theirs=splitList($('theirs').value).filter(d=>d!==mine).slice(0,5);
  if(!mine||!theirs.length)return;
  setHash({tab:'fp',mine,theirs:theirs.join(',')});
  const host=$('c-fp');host.innerHTML='';$('go-fp').disabled=true;
  const c=card(host,'shared',`Which providers do ${mine} and the affected organisations share?`,'infra-footprint · /shared');
  const r=await ask('infra-footprint','/shared',{domains:[mine,...theirs]});
  const b=r.body,withMe=(b.shared||[]).filter(s=>(s.domains||[]).includes(mine));
  const rows=withMe.map(s=>`<strong>${esc(s.provider)}</strong> (${esc(s.layer)}): you and ${list(s.domains.filter(d=>d!==mine))}`);
  fill(c,r,[withMe.length?`${withMe.length} provider(s) you share with at least one affected organisation:`:`None of the providers visible in public DNS for ${esc(mine)} is shared with ${list(theirs)}.`,...rows],withMe.length===0);
  $('go-fp').disabled=false;
}

async function runCve(ev){
  ev&&ev.preventDefault();
  const ids=[...new Set(splitList($('cves').value).map(x=>x.toUpperCase()).filter(x=>/^CVE-\d{4}-\d{4,}$/.test(x)))].slice(0,5);
  if(!ids.length)return;
  setHash({tab:'cve',cves:ids.join(',')});
  const host=$('c-cve');host.innerHTML='';$('go-cve').disabled=true;
  await Promise.all(ids.map(id=>{const c=card(host,'cve-'+id,id,'cve-facts-nvd · /triage');
    return ask('cve-facts-nvd','/triage',{cve_id:id}).then(r=>{const b=r.body;
      fill(c,r,[b.cvss_base_score!=null?`CVSS ${esc(b.cvss_version||'')} base score: <strong>${esc(b.cvss_base_score)}</strong> (${esc(b.label)}), scored by ${esc(b.score_source||'')}`:'',
        b.in_kev?`<strong>In CISA KEV</strong>: exploited in the wild, added ${esc(b.kev&&b.kev.date_added)}${b.kev&&b.kev.ransomware==='Known'?', known ransomware use':''}`:(b.in_kev===false?'Not in CISA KEV':''),
        b.epss!=null?`EPSS (FIRST's estimate): ${b.epss>=0.999?'over 99.9':esc((b.epss*100).toFixed(1))}% chance of exploitation activity in the next 30 days`:''].filter(Boolean),!b.in_kev)})}));
  $('go-cve').disabled=false;
}

function show(tab){['org','fp','cve'].forEach(t=>{$('t-'+t).setAttribute('aria-selected',t===tab);$('p-'+t).hidden=t!==tab})}
['org','fp','cve'].forEach(t=>$('t-'+t).onclick=()=>show(t));
$('f-org').onsubmit=runOrg;$('f-fp').onsubmit=runFp;$('f-cve').onsubmit=runCve;$('go-past').onclick=runPast;$('go-port').onclick=runPort;$('go-grid').onclick=runGrid;$('go-wi').onclick=runWhatIf;$('go-cost').onclick=runCost;
document.querySelectorAll('[data-ex]').forEach(b=>b.onclick=()=>{const x=JSON.parse(b.dataset.ex);$('org').value=x.org;$('dom').value=x.dom;$('per').value=x.per;runOrg()});
document.querySelectorAll('[data-fx]').forEach(b=>b.onclick=()=>{const x=JSON.parse(b.dataset.fx);$('mine').value=x.mine;$('theirs').value=x.theirs;runFp()});
document.querySelectorAll('[data-cx]').forEach(b=>b.onclick=()=>{$('cves').value=b.dataset.cx;runCve()});

function setHash(o){history.replaceState(null,'','#'+new URLSearchParams(o).toString())}
$('share').onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(location.href).then(()=>{$('share').textContent='Link copied'});
$('dl').onclick=()=>{const blob=new Blob([JSON.stringify({made_by:'Telegraph Cascade (AdversarialEval)',page:location.href,saved_at:new Date().toISOString(),answers:RUN},null,1)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='cascade-answers.json';a.click()};

const h=new URLSearchParams(location.hash.slice(1));
if(h.get('tab')==='org'&&h.get('org')){$('org').value=h.get('org');$('dom').value=h.get('dom')||'';$('per').value=h.get('per')||'last 24 months';runOrg()}
else if(h.get('tab')==='fp'&&h.get('mine')){show('fp');$('mine').value=h.get('mine');$('theirs').value=h.get('theirs')||'';runFp()}
else if(h.get('tab')==='cve'&&h.get('cves')){show('cve');$('cves').value=h.get('cves');runCve()}
})();
