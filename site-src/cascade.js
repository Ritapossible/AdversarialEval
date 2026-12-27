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
const COST_BY='sensei-disruption-cost · /disruption-cost · Miner 7040 (Go Hard Sensei), asked by name through Telegraph';
const GRID='https://telegraph-provider.vercel.app/api/aemo-exposure';
const GRID_BY='aemo-exposure · /api/aemo-exposure (Chrysolite) · not a registered Miner yet, called directly';
const STORM='https://telegraph-provider.vercel.app/api/storm-grid';
const STORM_BY='chrysolite-storm-fire-grid · /api/storm-grid · Miner 7066 (Chrysolite494), called directly, live on Telegraph (approved 3 of 5, 24 Dec)';
const FOOTING_BY='osuwon-footing · /footing · Miner 7039 (ace), asked by name through Telegraph';
const NIGHT='https://nightshift-telegraph.vercel.app/api/miner/';
const FOURCAST='https://miner.sportwarren.com/event-outcome';
const FOURCAST_BY='fourcast-sports-intelligence (quincybob) \u00b7 /event-outcome \u00b7 Miner 6309, EVENT_OUTCOME_RESOLUTION_GENERAL, called directly, validation pending';
const NIGHT_FP_BY='NIGHTSHIFT (dc, onchaindc) · /api/miner/fingerprint · called directly';
const NIGHT_CVE_BY='NIGHTSHIFT (dc, onchaindc) · /api/miner/cve · the node\'s "cve" miner on its fleet roster · called directly';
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
// Footing is asked by name through Telegraph (Miner 7039, at ace's request): Telegraph calls its /footing
// endpoint and pays it, and the reply carries the receipt. If Telegraph cannot answer, the endpoint is
// asked directly and the card says so.
async function footing(params,read){
  if(!TG.down){let r=null,j=null;
    try{r=await fetch('/api/telegraph',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({call:'footing',params}),signal:AbortSignal.timeout(30000)});j=await r.json()}
    catch(e){j={ok:false,error:String(e)}}
    if(j&&j.ok&&j.raw&&j.raw.result){
      TG.asked++;if(j.cached)TG.reused++;else TG.usd+=j.receipt.amount_usd||0;
      TG.receipts.push({intent:j.intent,call:'footing',miner:j.miner,receipt:j.receipt,cached:j.cached});
      const d=footingRead(j.raw,params,read,'Telegraph ask · Miner 7039 · /footing');d.tg=j;return d}
    TG.direct++;const why={intent:'Footing (Miner 7039)',error:(j&&j.error)||'no answer',pay:!!r&&r.status===402};
    if(why.pay)TG.down=why;
    const d=await footingDirect(params,read);d.tgFail=why;return d}
  const d=await footingDirect(params,read);d.tgFail=TG.down;d.tgSkip=true;return d;
}
function footingRead(j,params,read,url){
  const {verified,facts}=read(j.result);
  // Confirmation links are listed with their shops, so they are not repeated as sources.
  const evidence=(j.sources||[]).filter(s=>!String(s.name).startsWith('Confirmation')).map(s=>({source:s.name,url:s.url,detail:s.date?`dated ${s.date}`:s.version?`version ${s.version}`:''}));
  return {ok:true,status:200,ms:0,body:{answer:j.result.reason,evidence,limitations:j.limits,verified},raw:j,request:params,url,facts};
}
async function footingDirect(params,read){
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

// Asked through Telegraph by name (the proxy sends the same three example contracts and takes nothing from
// the page); the Miner's own address is the fallback when Telegraph cannot answer.
async function costAsk(){
  const req={contracts:COST_EXAMPLES,lasts_hours:[24,168,720]},t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  let tg=null,tgFail=null;
  if(!TG.down){let r=null;
    try{r=await fetch('/api/telegraph',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({call:'cost'}),signal:AbortSignal.timeout(30000)});tg=await r.json()}
    catch(e){tg={ok:false,error:String(e)}}
    if(tg&&tg.ok&&tg.answer&&tg.answer.providers){
      TG.asked++;if(tg.cached)TG.reused++;else TG.usd+=tg.receipt.amount_usd||0;
      TG.receipts.push({intent:tg.intent,call:'cost',miner:tg.miner,receipt:tg.receipt,cached:tg.cached});
    }else{TG.direct++;tgFail={intent:'Disruption cost (Miner 7040)',error:(tg&&tg.error)||'no answer',pay:!!r&&r.status===402};if(tgFail.pay)TG.down=tgFail;tg=null}
  }else tgFail=TG.down;
  try{
    let r={ok:true,status:200},j,url='Telegraph ask · Miner 7040 · /disruption-cost';
    if(tg)j=tg.answer;
    else{url=COST;r=await fetch(COST,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(req),signal:AbortSignal.timeout(10000)});
      j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}))}
    if(!r.ok||j.error||!j.providers||!j.totals)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:req,url,tg:tg||undefined,tgFail:tgFail||undefined,facts:[]};
    const unsure=j.providers.flatMap(p=>(p.exclusions||[]).filter(e=>e.status!=='applied').map(e=>`${esc(p.provider)}: exclusion for ${esc(e.cause)}, ${esc(e.status)}`));
    const facts=[
      '<strong>Invented contracts, not real companies\'.</strong> Nothing you typed on this page is sent.',
      `Owed to the customer if all three were disrupted for each length:${costTable(j)}`,
      unsure.length?`Check before relying on it: ${unsure.join('; ')}`:'',
      (j.missing||[]).length?`Missing from the terms: ${list(j.missing)}`:'',
      `<details><summary>The three example contracts</summary><ul>${COST_EXAMPLES.map(c=>`<li><strong>${esc(c.supplier)}</strong>: ${esc(c.terms)}</li>`).join('')}</ul></details>`,
      `<details><summary>The working (${(j.obligations||[]).length} lines)</summary><ul>${(j.obligations||[]).map(o=>`<li>${esc(o)}</li>`).join('')}</ul></details>`].filter(Boolean);
    return {ok:true,status:r.status,ms:ms(),chip:['warn','example contracts'],tg:tg||undefined,tgFail:tgFail||undefined,
      body:{answer:j.summary,limitations:j.assumptions,verified:true},raw:j,request:req,url,facts};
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

// ---------------------------------------------------------------- Telegraph
// A question with a registered intent goes through Telegraph (/api/telegraph -> Telegraph's ask
// endpoint): Telegraph's ranking picks the Miner and the reply carries the Miner, its rank and the
// payment receipt. The page reads the intent's standard fields first and a Miner's extra fields
// (evidence, LEI, DMARC text) only when that Miner gives them. If Telegraph does not answer, the
// question goes to a Miner's own endpoint instead and the card says so.
const TG={asked:0,reused:0,usd:0,direct:0,receipts:[],down:null};
const TGW=[];  // start times of recent Telegraph asks, for the 30-a-minute limit
async function tgSlot(){for(;;){const now=Date.now();while(TGW.length&&now-TGW[0]>61000)TGW.shift();
  if(TGW.length<26){TGW.push(now);return}await new Promise(res=>setTimeout(res,61000-(now-TGW[0])+50))}}
const short=h=>h?String(h).slice(0,10)+'…'+String(h).slice(-6):'';
async function tg(intent,params,fallback){
  const t0=performance.now();let r=null,j=null;
  // Once Telegraph refuses payment in a run, the rest of the run goes direct instead of waiting on each question.
  if(TG.down){TG.direct++;if(fallback){const d=await fallback();d.tgFail=TG.down;d.tgSkip=true;return d}return {ok:false,status:402,ms:0,body:{error:TG.down.error},request:{intent,params},url:'Telegraph ask · '+intent}}
  // The paying key allows 30 asks a minute: keep under it, and if Telegraph still says the minute is
  // used up, wait and ask again (up to 3 times) instead of leaving Telegraph for the Miner's endpoint.
  for(let attempt=0;attempt<4;attempt++){
    await tgSlot();
    try{r=await fetch('/api/telegraph',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({intent,params}),signal:AbortSignal.timeout(30000)});j=await r.json()}
    catch(e){j={ok:false,error:String(e)}}
    if(j&&j.ok||!/requests a minute|rate limit|too many/i.test((j&&j.error)||''))break;
    await new Promise(res=>setTimeout(res,15000+attempt*5000));
  }
  const ms=Math.round(performance.now()-t0);
  if(j&&j.ok){
    TG.asked++;if(j.cached)TG.reused++;else TG.usd+=j.receipt.amount_usd||0;
    TG.receipts.push({intent,miner:j.miner,receipt:j.receipt,cached:j.cached});
    const raw=j.raw||{},ans=j.answer||{};
    const said=raw.answer||raw.reason||Object.entries(ans).filter(([,v])=>v!==null&&v!==''&&!(Array.isArray(v)&&!v.length)).slice(0,5)
      .map(([k,v])=>`${k.replace(/_/g,' ')}: ${Array.isArray(v)?v.slice(0,3).map(x=>typeof x==='object'?(x.name||x.title||JSON.stringify(x)):x).join('; '):v}`).join(' · ');
    const body={...raw,...ans,answer:said,evidence:raw.evidence||[],limitations:raw.limitations||[]};
    const res={ok:true,status:200,ms,body,request:{intent,params},url:'Telegraph ask · '+intent,raw:j,tg:j};
    if(raw.verified===undefined)res.chip=['ok','answered'];
    return res;
  }
  TG.direct++;
  const why={intent,error:(j&&j.error)||'no answer',pay:!!r&&r.status===402,own:!!(j&&j.own_leads)};
  if(why.pay)TG.down=why;
  if(fallback){const d=await fallback();d.tgFail=why;return d}
  return {ok:false,status:r?r.status:0,ms,body:{error:why.error},request:{intent,params},url:'Telegraph ask · '+intent};
}
function tgLine(res){
  if(res.tg){const m=res.tg.miner||{},rc=res.tg.receipt||{};
    return `<p class="tgline"><b>Asked through Telegraph</b> · ${esc(res.tg.intent)}${res.tg.endpoint?` · by name, its ${esc(res.tg.endpoint)} endpoint`:''} · answered by Miner ${esc(m.id)} ${esc(m.name||m.slug||'')}${m.rank?` (rank ${esc(m.rank)})`:''}`+
      `<br>Receipt <code title="${esc(rc.hash)}">${esc(short(rc.hash))}</code>${rc.amount_usd!=null?` · $${esc(rc.amount_usd)} test USDC`:''}${rc.epoch!=null?` · epoch ${esc(rc.epoch)}`:''}${rc.signal_hash?` · signal <code title="${esc(rc.signal_hash)}">${esc(short(rc.signal_hash))}</code>`:''}${res.tg.cached?' · reused from the same question asked minutes ago, not paid again':''}${res.tg.own_miner?' · <strong>routed to one of our own Miners</strong>':''}</p>`}
  if(res.tgFail){const f=res.tgFail;
    if(f.own)return `<p class="tgline dim">Not sent to Telegraph: our own Miner ranks first on ${esc(f.intent)}, and Cascade does not pay itself. Its own endpoint was asked directly; nothing was paid.</p>`;
    return `<p class="tgline warn" title="${esc(f.error)}">${f.pay?(res.tgSkip?'Telegraph is not taking payment for this run':'Telegraph could not take payment for this question')+': the paying account has too little free test USDC for the hold Telegraph places on a routed question.':`Telegraph did not answer (${esc(f.error.slice(0,120))}).`} So the Miner's own endpoint was asked directly; nothing here was paid.</p>`}
  if(res.direct)return `<p class="tgline dim">${esc(res.direct)}</p>`;
  return '';
}

// Storms, bushfires and the power network (Miner 7066, Chrysolite). Forecast, the Rural Fire Service's
// list and the network map are different kinds of fact, so each has its own labelled block. A source
// that was not read shows as "not read", never as "none".
async function stormAsk(location,hours){
  const req={location,window_hours:hours},url=STORM+'?'+new URLSearchParams(req),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(30000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    const d=j.detail,f=j.nearby_fires,n=j.power_network,al=j.official_alerts,m=j.matched;
    if(!r.ok||j.error||!d||!f||!al||!m)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:req,url,facts:[]};
    const est=/^estimated/.test(d.peak_gust_basis||''),dist=k=>k<1?Math.round(k*1000)+' m':k+' km';
    const asset=a=>`${esc(a.name)} ${esc(a.kind)}${a.voltage_kv?` (${esc(a.voltage_kv)} kV)`:''}, ${esc(dist(a.distance_km))}`;
    const fire=x=>`<li>${link(x.url,x.name)}: alert level ${esc(x.alert_level)}, ${esc(String(x.status||'status not stated').toLowerCase())}, ${esc(x.size||'size not stated')}, ${esc(dist(x.distance_km))} away${(x.nearest_power_assets||[]).length?`<br>Closest to the fire: ${x.nearest_power_assets.map(asset).join('; ')}`:''}${/marker/.test(x.measured_from||'')?'<br>Measured from one map marker, so real distances can be shorter':''}</li>`;
    const facts=[
      `<strong>Forecast, next ${esc(hours)} hours</strong><ul>
        <li>Storm risk: <strong>${esc(j.risk_level)}</strong>, ${esc(j.risk_score)} on the Miner's own 0 to 1 scale</li>
        <li>Strongest gust: ${esc(j.peak_gust_kmh)} km/h${est?' <em>(estimated from average wind)</em>':''}; rain: ${esc(j.precipitation_mm)} mm; thunderstorms: ${d.thunderstorms_forecast?'forecast':'not in this forecast'}</li></ul>`,
      !al.source?'':!al.checked?'Official US storm alerts: <strong>could not be read</strong>':al.list.length?`<strong>Official US storm alerts</strong><ul>${al.list.map(a=>`<li>${esc(a.event)}, ${esc(a.issued_by)}</li>`).join('')}</ul>`:'Official US storm alerts: none for this point and window',
      !n?'Bushfires and power network: <strong>not covered here</strong>, New South Wales and the ACT only'
        :!f.checked?'<strong>Fires:</strong> the NSW Rural Fire Service list could not be read, so this is unknown'
        :f.count?`<strong>Listed by the NSW Rural Fire Service within ${esc(f.radius_km)} km: ${esc(f.count)}</strong><ul>${f.list.map(fire).join('')}${f.count>f.list.length?`<li>and ${f.count-f.list.length} more</li>`:''}</ul>`
        :`Listed by the NSW Rural Fire Service within ${esc(f.radius_km)} km: none`,
      n?`<strong>High-voltage network within ${esc(n.radius_km)} km:</strong> power stations ${esc(n.power_stations)}, substations ${esc(n.substations)}, lines ${esc(n.power_lines)}`:'',
      'Whether anything is damaged or power was cut: <strong>not checked by this card</strong>'].filter(Boolean);
    const S=j.sources||{},evidence=[
      {source:'MET Norway forecast',url:S.forecast,fetched_at:j.checked_at},
      S.gusts&&{source:'NOAA GFS wind gusts',url:S.gusts,fetched_at:j.checked_at},
      S.us_alerts&&{source:'US National Weather Service',url:S.us_alerts,fetched_at:j.checked_at},
      S.fires&&f.checked&&{source:'NSW Rural Fire Service major incidents',url:S.fires,fetched_at:j.checked_at},
      S.power_network&&{source:'Geoscience Australia, Electricity Infrastructure 2026',url:S.power_network,detail:'a map of the network, not its live state'}].filter(Boolean);
    const whole=!est&&(!al.source||al.checked)&&(!n||f.checked);
    return {ok:true,status:r.status,ms:ms(),chip:whole?['ok','sources read']:['warn',est?'gust estimated':'a source was not read'],
      body:{answer:`${m.place}: ${j.risk_level} storm risk over the next ${hours} hours, strongest gust about ${Math.round(j.peak_gust_kmh)} km/h${est?' (estimated)':''}.${n&&f.checked?` ${f.count||'No'} fire${f.count===1?'':'s'} listed within ${f.radius_km} km.`:''}`,
        evidence,limitations:['Close does not mean damaged.','Fires do not change the storm score.','The place you type is sent to telegraph-provider.vercel.app to be answered.',...(j.unknowns||[])],verified:whole},raw:j,request:req,url,facts};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:req,url,facts:[]}}
}

async function runStorm(){
  const place=$('storm-place').value.trim();if(!place){$('storm-place').focus();return}
  const host=$('c-storm');host.innerHTML='';$('go-storm').disabled=true;
  const c=card(host,'storm','Storms, fires and power lines: '+place,STORM_BY);
  const {facts,...r}=await stormAsk(place,Number($('storm-hours').value));
  fill(c,r,facts);
  $('go-storm').disabled=false;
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
    `<p class="ans">${esc(b.answer||b.reason||b.error||'')}</p>`+tgLine(res)+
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

// NIGHTSHIFT node (dc): two GET miners called directly, same shape as footing(). A timeout,
// an HTTP error or a non-JSON reply is "no answer"; an honest refusal from the node itself
// (available:false with a reason) is shown as-is with "not settled by the source". The node's
// scans hold an 8-second deadline, so 15s covers the longest scan plus CDN latency.
async function nightAsk(path,params,read){
  const url=NIGHT+path+'?'+new URLSearchParams(params),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(15000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error)return {ok:false,status:r.status,ms:ms(),body:{error:String((j.error&&j.error.message)||j.error||'HTTP '+r.status)},raw:j,request:params,url,facts:[]};
    const {verified,facts,limitations,chipOverride,good}=read(j);
    const evidence=j.source?[{source:j.source,fetched_at:j.retrieved_at}]:[];
    return {ok:true,status:r.status,ms:ms(),chip:chipOverride||null,
      body:{answer:j.answer||j.reason,evidence,limitations:limitations||[],verified},raw:j,request:params,url,facts,good};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:params,url,facts:[]}}
}

// Fingerprint read: what the world sees for a domain, read live on the node — DNS records,
// the live TLS certificate, and where the answering IP sits. geo_basis "cdn_edge" is labelled
// "edge": the location is the CDN edge's, not the origin server's.
function nightFpRead(j){
  const recs=r=>{const d=(r.dns&&r.dns.data)||{},parts=[];
    if((d.a||[]).length)parts.push(`A ${list(d.a,3)}`);
    if((d.aaaa||[]).length)parts.push(`AAAA ${list(d.aaaa,2)}`);
    // cname is a single string, cname_chain the hops it points at — show the chain when the node resolved one.
    const cn=(Array.isArray(d.cname_chain)&&d.cname_chain.length)?d.cname_chain:(d.cname?[].concat(d.cname):[]);
    if(cn.length)parts.push(`CNAME ${list(cn,2)}`);
    if((d.mx||[]).length)parts.push(`MX ${d.mx.length} (${list(d.mx.map(x=>x.exchange),2)})`);
    if((d.ns||[]).length)parts.push(`NS ${list(d.ns,3)}`);
    if((d.txt||[]).length)parts.push(`TXT ${d.txt.length}${d.txt.length>3?` (first: ${list(d.txt.slice(0,3),3)})`:''}`);
    return parts.join(' · ')||'none readable';
  };
  const where=r=>{const g=(r.geo&&r.geo.data)||{};
    if(!g.ip)return '';
    const edge=g.geo_basis==='cdn_edge';
    return `Answers from ${esc(g.ip)} — ${esc(g.city||'unknown place')}, ${esc(g.country||'')} (AS${esc(g.asn)} ${esc(g.org||'')})`+
      (edge?` — <strong>edge</strong> (CDN edge of ${esc(g.provider||'the CDN')}): the location is the edge's, not the origin server's`
        :' — origin server, not a CDN edge');
  };
  const tls=r=>{const t=(r.tls&&r.tls.data)||{};
    if(t.valid===true)return `TLS valid: issued by ${esc(t.issuer)}, ${esc(t.days_remaining)} day(s) left`;
    if(t.valid===false)return `<strong>TLS not valid</strong>${t.chain_error?`: ${esc(t.chain_error)}`:''}`;
    return '';
  };
  const results=j.results||[];
  const per=r=>{
    const at=(r.dns&&r.dns.retrieved_at)||j.retrieved_at;
    return `<strong>${esc(r.hostname)}</strong>: ${esc(r.verdict)}${r.components_confirmed!=null?`, ${esc(r.components_confirmed)}/3 of the node's reads confirmed (DNS, TLS, geo)`:''}`+
      `<br>Records (read ${esc(at)} in ${esc(r.elapsed_ms)} ms): ${recs(r)}`+
      (r.dns&&r.dns.source?`<br>DNS source: ${esc(r.dns.source)}`:'')+
      [tls(r),where(r)].filter(Boolean).map(s=>`<br>${s}`).join('');
  };
  const verified=j.available===true&&j.partial!==true&&results.length>0&&results.every(r=>r.available!==false&&(r.components_confirmed??0)===3);
  const facts=[
    ...results.map(per),
    results.some(r=>((r.geo||{}).data||{}).geo_basis==='cdn_edge')?'<strong>An "edge" location is the CDN edge that answered, not where the website\'s own servers sit.</strong>':''].filter(Boolean);
  const limitations=[
    'The typed domain is sent to nightshift-telegraph.vercel.app (the NIGHTSHIFT node) to be answered; nothing else about you is sent.',
    'This reads public DNS, the live certificate on port 443 and the answering IP\'s geolocation. It does not scan ports, read page content or test for vulnerabilities.',
    'An "edge" location is the CDN edge that answered, not the origin server\'s. www.<domain> is read beside the apex; a variant that does not resolve is not an outage.'];
  return {verified,facts,limitations,chipOverride:j.partial===true?['warn','partial read']:null};
}

// npm exposure read: one package@version scanned live on the node against OSV, the deps.dev
// chain, FIRST EPSS and CISA KEV. Per-vulnerability labels, as the node defines them:
// exposed (KEV-listed, exploited in the wild) > confirmed (EPSS-scored) > unknown (the
// enrichment read failed; never inferred). partial:true = the 8s scan deadline cut reads.
function nightPkgRead(j){
  const scan=j.verdict==='package_scan',all=j.vulns||[];
  if(!scan)return {verified:false,facts:[],limitations:[
    'The typed package name is sent to nightshift-telegraph.vercel.app (the NIGHTSHIFT node) to be answered.',
    'The node refuses a bare package name: a version is required, because a wrong-version scan would fabricate an answer.']};
  const shown=all.slice(0,6).map(v=>{
    const id=(v.cve_ids&&v.cve_ids[0])||v.osv_id;
    const head=`<strong>${esc(id)}</strong> in ${esc(v.package)} ${esc(v.version)}${v.is_transitive?' (transitive)':''}: ${esc(v.severity_label||'severity n/a')}${v.cvss_score!=null?`, CVSS ${esc(v.cvss_score)}`:''}${v.fixed_in?`, fixed in ${esc(v.fixed_in)}`:''}`;
    const sum=v.summary?`<br>${esc(v.summary)}`:'';
    let exp;
    if(v.label==='exposed'||v.kev_listed===true)exp=`<br><strong>exposed — CISA KEV-listed, exploited in the wild</strong>${v.kev_date_added?` (added ${esc(v.kev_date_added)})`:''}`;
    else if(v.label==='confirmed')exp=v.epss_score!=null?`<br>confirmed — EPSS ${esc((v.epss_score*100).toFixed(1))}% chance of exploitation activity in the next 30 days (FIRST's estimate)`:'<br>confirmed — EPSS-scored';
    else exp='<br><strong>unknown</strong> — the EPSS/KEV read failed for this CVE; the node does not guess';
    return head+sum+exp;
  });
  const mode=j.scan_mode==='chain'?`across ${esc(j.dependencies_scanned)} resolved dependencies`:'(dependency graph unavailable — direct scan of the named version only)';
  const facts=[
    `<strong>${esc(j.package)} ${esc(j.version)} (${esc(j.ecosystem||'npm')})</strong>: ${all.length} known vulnerabilit${all.length===1?'y':'ies'} (${esc(j.direct_vuln_count)} direct, ${esc(j.transitive_vuln_count)} transitive) ${mode}.`,
    ...shown,
    all.length>6?`and ${all.length-6} more (see the raw answer)`:'',
    (j.kev_count!=null||j.epss_scored_count!=null)?`Exploitation signals the node read: ${j.kev_count!=null?`${esc(j.kev_count)} CISA KEV-listed`:'KEV status unknown'}; ${j.epss_scored_count!=null?`${esc(j.epss_scored_count)} EPSS-scored`:'EPSS unknown'}.`:'',
    (j.chains||[]).length?`Reaches ${esc(j.package)} ${esc(j.version)} via: ${esc(j.chains[0])}`:'',
    j.partial===true?`<strong>Partial scan — the node's 8-second deadline cut reads short; what was cut is not guessed.</strong>${(j.unresolved_hits||[]).length?` ${esc(j.unresolved_hits.length)} advisory detail(s) are listed as unknown in the raw answer.`:''}`:'',
    j.partial!==true&&(j.unresolved_hits||[]).length?`${esc(j.unresolved_hits.length)} advisory detail(s) did not read — listed as unknown in the raw answer.`:''].filter(Boolean);
  const limitations=[
    'The typed package name is sent to nightshift-telegraph.vercel.app (the NIGHTSHIFT node) to be answered.',
    'The dependency chain resolves two levels deep from deps.dev (capped at 40 nodes); up to 12 advisories are read under an 8-second deadline. When the deadline cuts reads the node answers partial:true and the card says so.',
    '"exposed" means CISA KEV says the CVE is exploited in the wild; "confirmed" means FIRST EPSS scored it; "unknown" means the read failed. EPSS is an estimate of exploitation activity, not a measurement of your exposure.'];
  const exposed=all.some(v=>v.label==='exposed'||v.kev_listed===true);
  const verified=j.available===true&&j.partial!==true&&(j.unresolved_hits||[]).length===0;
  return {verified,facts,limitations,chipOverride:j.partial===true?['warn','partial scan']:null,good:!exposed};
}

async function runNightFp(){
  const raw=$('nfp').value.trim().toLowerCase().replace(/^https?:\/\//,'').split('/')[0];
  if(!raw)return;
  const host=$('c-night-fp');host.innerHTML='';$('go-night-fp').disabled=true;
  const c=card(host,'night-fp','What does the world see for '+raw+'?',NIGHT_FP_BY);
  c.classList.add('night');
  const {facts,good,...r}=await nightAsk('fingerprint',{query:raw},nightFpRead);
  fill(c,r,facts,good);
  $('go-night-fp').disabled=false;
}

async function runNightPkg(){
  const pkg=$('npkg').value.trim();
  if(!pkg)return;
  const host=$('c-night-pkg');host.innerHTML='';$('go-night-pkg').disabled=true;
  const c=card(host,'night-pkg','npm exposure for '+pkg,NIGHT_CVE_BY);
  c.classList.add('night');
  const {facts,good,...r}=await nightAsk('cve',{query:pkg},nightPkgRead);
  fill(c,r,facts,good);
  if(r.ok)await nightCvss(c,r.raw);
  $('go-night-pkg').disabled=false;
}

// The CVEs the scan found, looked up through Telegraph on NIGHTSHIFT's own CVE Miner (6227,
// CVE_LOOKUP_CVSS), as its builder asked: the top 3 by CVSS, so a scan costs at most $0.03.
async function nightCvss(c,j){
  const seen=new Set(),ids=[];
  [...((j&&j.vulns)||[])].sort((x,y)=>(y.cvss_score??-1)-(x.cvss_score??-1)).forEach(v=>{
    const id=((v.cve_ids||[])[0]||'').toUpperCase();if(/^CVE-\d{4}-\d{4,}$/.test(id)&&!seen.has(id)&&ids.length<3){seen.add(id);ids.push(id)}});
  if(!ids.length)return;
  const box=document.createElement('div');box.className='tgcves';
  box.innerHTML=`<h4>Checked through Telegraph: CVSS from Miner 6227 (nightshift-cve)</h4><ul>${ids.map(id=>`<li data-cve="${esc(id)}">${esc(id)}: asking…</li>`).join('')}</ul>`;
  const at=c.querySelector('details');at?c.insertBefore(box,at):c.appendChild(box);
  await Promise.all(ids.map(async id=>{
    const res=await tg('CVE_LOOKUP_CVSS',{cve_id:id}),li=box.querySelector(`[data-cve="${id}"]`);
    if(res.ok&&res.tg){const a=res.tg.answer||{},rc=res.tg.receipt||{};
      li.innerHTML=`<strong>${esc(id)}</strong>: CVSS v3 base score <strong>${a.cvss_score!=null?esc(a.cvss_score):'not given'}</strong>`+
        ` · receipt <code title="${esc(rc.hash)}">${esc(short(rc.hash))}</code>${rc.amount_usd!=null?` · $${esc(rc.amount_usd)} test USDC`:''}${res.tg.cached?' · reused, not paid again':''}`}
    else li.innerHTML=`<strong>${esc(id)}</strong>: Telegraph did not answer (${esc(String((res.body&&res.body.error)||'no answer').slice(0,140))}). Nothing is guessed.`}));
}

// Fourcast (quincybob): occurrence verification of incident claims, one GET, called directly.
// The miner is fail-closed by construction — "unresolved" is an honest negative, not an error,
// so an unresolved answer is a good answer and the chip says exactly what it means.
async function verifyAsk(claim){
  const url=FOURCAST+'?'+new URLSearchParams({event:claim}),t0=performance.now(),ms=()=>Math.round(performance.now()-t0);
  try{
    const r=await fetch(url,{signal:AbortSignal.timeout(30000)});
    const j=await r.json().catch(()=>({error:'not JSON (HTTP '+r.status+')'}));
    if(!r.ok||j.error)return {ok:false,status:r.status,ms:ms(),body:{error:String(j.error||'HTTP '+r.status)},raw:j,request:{event:claim},url,facts:[]};
    const yes=j.outcome==='yes';
    const quote=(j.evidence&&j.evidence.quote)||'';
    const evidence=(j.sources||[]).map(u=>({source:'Wikipedia: '+decodeURIComponent(String(u).split('/wiki/').pop()||u).replace(/_/g,' '),url:u,fetched_at:j.as_of,detail:j.evidence&&j.evidence.quote_verified?'quote verified verbatim in the source':''}));
    const limitations=[
      'The evidentiary source is Wikipedia, not ground truth: a verified quote proves the article contains the sentence, not that the sentence is true.',
      'Unresolved is not a "no": absence of evidence is not evidence of absence.',
      'Numeric claims are confirmed arithmetically, only against numbers stated explicitly in the record.'];
    const facts=[];
    if(yes&&quote)facts.push(`\u201c${esc(quote)}\u201d`);
    if(yes&&j.evidence&&j.evidence.coverage)facts.push(`Coverage of the claim's content terms in the evidence: ${Math.round(j.evidence.coverage*100)}%`);
    const answer=yes
      ?'Yes — explicit public-record evidence confirms this claim.'
      :'Unresolved — no explicit public-record evidence confirms this claim. That is not proof the claim is false: the miner confirms only what the record states verbatim, and declines everything else.';
    return {ok:true,status:r.status,ms:ms(),chip:yes?['ok','confirmed by the record']:['warn','not confirmed'],
      body:{answer,evidence,limitations,verified:yes},raw:j,request:{event:claim},url,facts,good:true};
  }catch(e){return {ok:false,status:0,ms:ms(),body:{error:String(e)},request:{event:claim},url,facts:[]}}
}

async function runVf(ev){
  ev&&ev.preventDefault();
  const claim=$('claim').value.trim();
  if(!claim)return;
  setHash({tab:'vf',claim});
  const host=$('c-vf');host.innerHTML='';$('go-vf').disabled=true;
  const c=card(host,'verify','Is this claim confirmed by the public record?',FOURCAST_BY);
  const {facts,good,...r}=await verifyAsk(claim);
  fill(c,r,facts,good);
  $('go-vf').disabled=false;
}

// ---------------------------------------------------------------- exposure graph
// Every node and link comes from a Miner answer. A link is drawn confirmed (a sourced answer),
// modelled (a stated rule, never a sourced fact) or unknown (asked, not settled). Answers raise
// follow-up questions (who relies on a newly found organisation, who owns it) within a budget.
const NS='http://www.w3.org/2000/svg';
const STATUS={confirmed:'Confirmed: a Miner answered with a source.',modelled:'Modelled: follows a stated rule, not a sourced fact.',
  unknown:'Unknown: the question was asked and not settled.',attention:'Confirmed, and needs attention.'};
const norm=s=>String(s||'').toLowerCase().replace(/\b(limited|ltd|inc|incorporated|plc|group|corp|corporation|pty|llc|ag|sa|the)\b|[^a-z0-9]/g,'');
// The same organisation under a shorter name ("Medibank" for "Medibank Private Limited"): one name is the other's start, 5+ letters.
const sameOrg=(a,b)=>{const x=norm(a),y=norm(b);if(!x||!y)return false;if(x===y)return true;const [s1,l1]=x.length<y.length?[x,y]:[y,x];return s1.length>=5&&l1.startsWith(s1)};
const ALIAS=new Map(),nid=name=>{const id='o:'+norm(name);return ALIAS.get(id)||id};
const G={nodes:new Map(),edges:[],log:[],events:[],t0:0,seq:0,sel:null,budget:0,used:0,active:0,done:null};

function gReset(){G.run=(G.run||0)+1;HQDONE=false;G.nodes.clear();G.edges=[];G.log=[];G.events=[];G.t0=performance.now();G.sel=null;G.used=0;G.active=0;
  $('g-edges').innerHTML='';$('g-nodes').innerHTML='';$('g-bands').innerHTML='';G.anim&&cancelAnimationFrame(G.anim);G.anim=null;$('g-log').innerHTML='';$('g-sel').innerHTML='<p class="muted">Select a node on the graph to see why it is there and where that comes from.</p>';}
function rec(type,data){G.events.push({t:Math.round(performance.now()-G.t0),type,data})}

function addNode(n){
  const old=G.nodes.get(n.id);
  if(old){if(n.facts)old.facts=[...(old.facts||[]),...n.facts];if(n.status==='attention')old.status='attention';drawNode(old);return old}
  const parent=n.parent?G.nodes.get(n.parent):null;
  n.depth=parent?parent.depth+1:0;n.x=parent?parent.x:0;n.y=parent?parent.y:0;n.facts=n.facts||[];
  G.nodes.set(n.id,n);rec('node',n.id);drawNode(n);
  if(n.kind==='org'||n.kind==='origin')qMoney(n);
  if(parent&&!n.noEdge)addEdge({from:parent.id,to:n.id,label:n.via||'',status:n.status==='attention'?'confirmed':n.status,ev:n.ev,tree:true});
  if(n.hidden)n.el.style.display='none';
  relayout();summary();return n;
}
function linked(a,b){const A=G.nodes.get(a),B=G.nodes.get(b),viaHub=(x,y)=>x&&y&&y.parent&&G.nodes.get(y.parent)&&G.nodes.get(y.parent).kind==='hub'&&G.nodes.get(y.parent).parent===x.id;
  return G.edges.some(x=>(x.from===a&&x.to===b)||(x.from===b&&x.to===a))||viaHub(A,B)||viaHub(B,A)}
function addEdge(e){
  if(linked(e.from,e.to))return;
  G.edges.push(e);rec('edge',e.from+'>'+e.to);
  const el=document.createElementNS(NS,'path');el.setAttribute('class','e e-'+e.status+(e.tree?'':' e-cross'));
  el.setAttribute('marker-end','url(#g-arrow)');const t=document.createElementNS(NS,'title');t.textContent=e.label;el.appendChild(t);
  e.el=el;$('g-edges').appendChild(el);relayout();scheduleMap();
}
function drawNode(n){
  let g=n.el;
  if(!g){g=document.createElementNS(NS,'g');g.setAttribute('tabindex','0');g.setAttribute('role','button');
    g.innerHTML='<circle class="halo" r="0"/><circle class="dot"/><text class="lbl"/>';
    g.onclick=()=>{G.userSel=true;select(n.id)};g.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();G.userSel=true;select(n.id)}};
    n.el=g;$('g-nodes').appendChild(g);}
  const r={origin:15,hub:6,you:13,group:10}[n.kind]||8;
  g.setAttribute('class','n n-'+n.kind+' s-'+n.status+(G.sel===n.id?' sel':''));
  g.querySelector('.dot').setAttribute('r',r);g.querySelector('.halo').setAttribute('r',r+7);
  g.setAttribute('aria-label',`${n.label}. ${STATUS[n.status]||''}`);
  const t=g.querySelector('.lbl');t.textContent=n.label.length>26?n.label.slice(0,25)+'…':n.label;n.r=r;
  scheduleMap();
}

// Left-to-right tree: the incident, then one band per kind of link, then what each answer found,
// then the next link out. Leaves get one row each, a parent sits between its children, and a node
// drawn beside others (You, beside the providers you share) sits level with them in the last column.
const LANES=['links','infra','own','checks'],ROW=28,GAP=18;
// Narrow screens (phones) get an outline: one node per row, indented by depth, so the whole graph
// fits the width and reads top to bottom. Wider screens get the left-to-right tree.
const OUT_W=640,IND=18,OROW=30;
function relayout(){
  const kids={},root=G.nodes.get('origin');if(!root)return;
  G.nodes.forEach(n=>{if(n.parent&&!n.hidden&&!n.anchors)(kids[n.parent]=kids[n.parent]||[]).push(n)});
  (kids.origin||[]).sort((x,y)=>LANES.indexOf(x.id.slice(4))-LANES.indexOf(y.id.slice(4)));
  const avail=($('g-scroll').clientWidth||900)-10;
  G.outline=avail<OUT_W;$('g-svg').classList.toggle('outline',G.outline);
  if(G.outline)return outlineLayout(root,kids,avail);
  const vis=[...G.nodes.values()].filter(n=>!n.hidden);
  const maxD=Math.max(1,...vis.filter(n=>!n.anchors).map(n=>n.depth));
  // Each column starts after the widest label of the column before it, so links never cross text.
  const wid=[],X=[0],GX=48;vis.forEach(n=>{if(n.anchors)return;const w=n.kind==='origin'?n.r*2:n.r+12+textW(n);wid[n.depth]=Math.max(wid[n.depth]||0,w)});
  for(let d=1;d<=maxD+1;d++)X[d]=X[d-1]+(wid[d-1]||0)+GX;
  let y=0;const place=n=>{const k=kids[n.id]||[];n.tx=X[n.depth];
    if(!k.length){n.ty=y;y+=ROW}else{k.forEach(place);n.ty=(k[0].ty+k[k.length-1].ty)/2}};
  (kids.origin||[]).forEach((h,i)=>{if(i)y+=GAP;const y0=y;place(h);h.band=[y0-ROW/2,y-ROW/2]});
  root.tx=0;root.ty=(kids.origin||[]).length?((kids.origin[0].ty+kids.origin[kids.origin.length-1].ty)/2):0;
  vis.forEach(n=>{if(!n.anchors)return;const as=n.anchors.map(i=>G.nodes.get(i)).filter(m=>m&&!m.hidden);if(!as.length)return;
    n.tx=X[maxD+1]+20;n.ty=as.reduce((t,m)=>t+m.ty,0)/as.length});
  const you=vis.find(n=>n.anchors);G.h=Math.max(y,ROW);G.w=you?X[maxD+1]+20+you.r+12+textW(you):X[maxD]+(wid[maxD]||0);
  if(!G.anim)G.anim=requestAnimationFrame(tick);
}
function outlineLayout(root,kids,avail){
  let y=0;const vis=[...G.nodes.values()].filter(n=>!n.hidden);
  const place=(n,d)=>{n.tx=d*IND;n.ty=y;y+=OROW;(kids[n.id]||[]).forEach(k=>place(k,d+1))};
  root.tx=0;root.ty=0;y=OROW+4;
  (kids.origin||[]).forEach((h,i)=>{if(i)y+=8;const y0=y;place(h,1);h.band=[y0-OROW/2,y-OROW/2]});
  const you=vis.find(n=>n.anchors&&n.anchors.some(i=>{const m=G.nodes.get(i);return m&&!m.hidden}));
  if(you){y+=10;you.tx=IND;you.ty=y;y+=OROW}
  G.h=Math.max(y-OROW/2,OROW);G.w=Math.max(avail-30,240);
  if(!G.anim)G.anim=requestAnimationFrame(tick);
}
function isTree(e,b){return b.parent===e.from&&!b.anchors}
function textW(n){const t=n.el.querySelector('.lbl');if(n.tw==null||n.twFor!==t.textContent){n.twFor=t.textContent;n.tw=t.getComputedTextLength()||t.textContent.length*7}return n.tw}
function labelEnd(n){return n.x+n.r+6+textW(n)+6}
function tick(){
  let moving=false;
  G.nodes.forEach(n=>{if(n.hidden)return;const dx=n.tx-n.x,dy=n.ty-n.y;if(Math.abs(dx)+Math.abs(dy)>0.4)moving=true;n.x+=dx*0.18;n.y+=dy*0.18;
    n.el.setAttribute('transform',`translate(${n.x.toFixed(1)},${n.y.toFixed(1)})`);
    const t=n.el.querySelector('.lbl');
    if(n.kind==='origin'&&!G.outline){t.setAttribute('x',0);t.setAttribute('y',-n.r-9);t.setAttribute('text-anchor','start')}
    else{t.setAttribute('x',n.r+6);t.setAttribute('y',4);t.setAttribute('text-anchor','start')}});
  // Bands behind each kind of link, drawn under everything.
  const bands=$('g-bands');bands.innerHTML='';
  LANES.forEach((k,i)=>{const h=G.nodes.get('hub:'+k);if(!h||!h.band)return;
    const r=document.createElementNS(NS,'rect');if(G.outline){r.setAttribute('x',h.x-10);r.setAttribute('y',h.band[0]+2);r.setAttribute('width',Math.max(0,G.w-h.x+10));
      r.setAttribute('height',Math.max(0,h.band[1]-h.band[0]-2));r.setAttribute('rx',8);r.setAttribute('class','band');bands.appendChild(r);return}
    r.setAttribute('x',h.x-16);r.setAttribute('y',h.band[0]+4);r.setAttribute('width',Math.max(0,G.w-h.x+16));
    r.setAttribute('height',Math.max(0,h.band[1]-h.band[0]-8));r.setAttribute('rx',8);r.setAttribute('class','band');bands.appendChild(r)});
  G.edges.forEach(e=>{const a=G.nodes.get(e.from),b=G.nodes.get(e.to);if(!a||!b)return;e.el.style.display=a.hidden||b.hidden?'none':'';if(a.hidden||b.hidden)return;
    if(G.outline){
      if(isTree(e,b)){const x1=a.kind==='origin'?a.x:a.x,y1=a.y+a.r+1,x2=b.x-b.r-4;
        e.el.setAttribute('d',`M${x1.toFixed(1)},${y1.toFixed(1)}V${(b.y-4).toFixed(1)}Q${x1.toFixed(1)},${b.y.toFixed(1)} ${(x1+4).toFixed(1)},${b.y.toFixed(1)}H${x2.toFixed(1)}`);return}
      // Cross-links run down the right edge, so they never cross a label.
      const xr=G.w-2,xa=Math.min(labelEnd(a),xr-14),xb=Math.min(labelEnd(b),xr-14);
      e.el.setAttribute('d',`M${xa.toFixed(1)},${a.y.toFixed(1)}H${(xr-10).toFixed(1)}Q${xr},${a.y.toFixed(1)} ${xr},${(a.y+(b.y>a.y?10:-10)).toFixed(1)}V${(b.y+(b.y>a.y?-10:10)).toFixed(1)}Q${xr},${b.y.toFixed(1)} ${(xr-10).toFixed(1)},${b.y.toFixed(1)}H${(xb+4).toFixed(1)}`);return}
    const back=b.x<a.x+4,x1=back?a.x-a.r-2:(a.kind==='origin'?a.x+a.r+2:labelEnd(a)),y1=a.y,x2=back?b.x+b.r+4:b.x-b.r-5,y2=b.y,m=(x1+x2)/2;
    e.el.setAttribute('d',back?`M${x1.toFixed(1)},${y1.toFixed(1)}C${(x1-40).toFixed(1)},${y1.toFixed(1)} ${(x2+40).toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`
      :`M${x1.toFixed(1)},${y1.toFixed(1)}C${m.toFixed(1)},${y1.toFixed(1)} ${m.toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`)});
  const pad=G.outline?8:22,x0=G.outline?-18:-24,y0=G.outline?-18:-40,w=G.w+pad-x0,h=G.h+pad-y0;
  const svg=$('g-svg'),fit=G.outline?1:Math.min(1,Math.max(0.72,(($('g-scroll').clientWidth||w)-10)/w));svg.setAttribute('viewBox',`${x0} ${y0} ${w.toFixed(0)} ${h.toFixed(0)}`);svg.setAttribute('width',(w*fit).toFixed(0));svg.setAttribute('height',(h*fit).toFixed(0));
  G.anim=moving?requestAnimationFrame(tick):null;
}
addEventListener('resize',()=>{clearTimeout(G.rz);G.rz=setTimeout(relayout,150)});

function pathTo(id){const ids=[];let n=G.nodes.get(id);while(n){ids.push(n.id);n=n.parent&&G.nodes.get(n.parent)}return ids}
function highlight(ids,cls){const set=new Set(ids);
  G.nodes.forEach(n=>n.el.classList.toggle(cls,set.has(n.id)));
  G.edges.forEach(e=>e.el.classList.toggle(cls,set.has(e.from)&&set.has(e.to)));
  $('g-svg').classList.toggle('has-'+cls,ids.length>0)}

function toggleGroup(g){g.open=!g.open;G.nodes.forEach(m=>{if(m.parent===g.id&&!m.pinned){m.hidden=!g.open;m.el.style.display=g.open?'':'none';if(g.open){m.x=g.x;m.y=g.y}}});
  g.label=`${g.open?'Hide':'Show'} ${g.base}`;drawNode(g);relayout()}
function select(id){
  const n=G.nodes.get(id);if(!n)return;if(n.kind==='group'){toggleGroup(n)}G.sel=id;G.nodes.forEach(drawNode);highlight(pathTo(id),'on');
  const into=G.edges.filter(e=>e.to===id).map(e=>{const a=G.nodes.get(e.from),ev=e.ev||{};
    return `<li><strong>${esc(a.label)}</strong> → ${esc(n.label)}${e.label?`: ${esc(e.label)}`:''}`+
      (ev.quote?`<br>“${esc(ev.quote)}”`:'')+(ev.url||ev.source?`<br>${link(ev.url,ev.source||'source')}${ev.date?`, ${esc(ev.date)}`:''}`:'')+
      `<br><span class="muted">${esc(STATUS[e.status]||'')}</span></li>`}).join('');
  const chain=pathTo(id).reverse().map(i=>esc(G.nodes.get(i).label)).join(' → ');
  $('g-sel').innerHTML=`<h3>${esc(n.label)}</h3><p class="st s-${n.status}">${esc(STATUS[n.status]||'')}</p>`+
    (n.depth>1?`<p class="muted">Chain: ${chain}</p>`:'')+
    (into?`<h4>How it connects</h4><ul>${into}</ul>`:'')+
    (n.facts.length?`<h4>What the Miners said</h4><ul>${n.facts.map(f=>`<li>${f}</li>`).join('')}</ul>`:'')+
    (n.by?`<p class="muted">Asked: ${esc(n.by)}</p>`:'')+
    (n.kind==='org'&&!n.expanded?`<button type="button" class="ex" id="g-more">Investigate ${esc(n.label)} further</button>`:'')+
    (n.card?`<p><a href="#${esc(n.card)}">Full Miner answer</a></p>`:'')+
    (G.outline?`<p><a href="#g-wrap" class="muted">Back to the graph</a></p>`:'');
  const b=$('g-more');if(b)b.onclick=()=>{G.budget+=6;investigate(n);b.disabled=true;b.textContent='Asking…'};
  $('g-sel').querySelectorAll('a[href^="#card-"]').forEach(a=>a.onclick=()=>{document.querySelector('.gall').open=true});
  $('g-tab-sel').click();
  if(G.outline&&G.userSel)$('g-wrap').querySelector('.gside').scrollIntoView({behavior:'smooth',block:'start'});
  G.userSel=false;scheduleMap();
}

function summary(){
  const ns=[...G.nodes.values()].filter(n=>n.kind!=='hub'&&n.kind!=='origin'&&n.kind!=='group'),c=st=>ns.filter(n=>n.status===st).length;
  const orgs=ns.filter(n=>n.kind==='org'),deep=Math.max(0,...orgs.map(n=>n.depth-1));
  const you=G.nodes.get('you'),viaYou=G.edges.filter(e=>e.to==='you'&&e.from!=='origin').length;
  const tile=(v,l,cls='')=>`<div class="tile ${cls}"><b>${v}</b><span>${l}</span></div>`;
  $('g-sum').innerHTML=tile(orgs.length,'linked organisations')+tile(deep,`link${deep===1?'':'s'} deep`)+
    tile(c('confirmed')+c('attention'),'confirmed findings','t-ok')+tile(c('attention'),'need attention','t-attn')+tile(c('unknown'),'unknown','t-unk')+
    (you?tile(viaYou||'none',viaYou?'shared providers reach you':'shared provider seen',viaYou?'t-you':''):'')+
    tile(G.used+(G.active>0?` <small>(${G.active} running)</small>`:''),'questions asked')+
    (TG.asked?tile(TG.asked,`answered through Telegraph${TG.usd?`, $${TG.usd.toFixed(2)} test USDC`:''}${TG.reused?`, ${TG.reused} reused`:''}`,'t-tg t-wide'):'')+
    (TG.down?tile('paused','Telegraph is not taking payment, so the Miners were asked directly','t-unk t-wide'):'');
}

// The question queue: each task is logged, deduplicated and run within the budget.
const ASKED=new Set();
function askQ(key,question,by,run){
  if(ASKED.has(key))return Promise.resolve();
  if(G.used>=G.budget){logQ(question,by,'skip','budget reached');return Promise.resolve()}
  ASKED.add(key);G.used++;G.active++;const runId=G.run;const li=logQ(question,by,'wait','asking…'),t0=performance.now();
  return run().then(r=>{setLog(li,r&&r.ok===false?'bad':'ok',`${Math.round(performance.now()-t0)} ms${r&&r.note?' · '+r.note:''}`)},
    e=>setLog(li,'bad',String(e))).finally(()=>{if(runId!==G.run)return;G.active=Math.max(0,G.active-1);summary();if(!G.active&&G.done)G.done()});
}
function logQ(q,by,cls,txt){const li=document.createElement('li');li.innerHTML=`<span class="chip ${cls}">${esc(txt)}</span> ${esc(q)}<br><span class="muted">${esc(by)}</span>`;
  $('g-log').appendChild(li);G.log.push({q,by,status:txt});return li}
function setLog(li,cls,txt){const c=li.querySelector('.chip');c.className='chip '+cls;c.textContent=txt;}

const HUBS={own:'Ownership',links:'Suppliers & customers',infra:'Shared providers',checks:'Checks & disclosures'};
function hub(k){return addNode({id:'hub:'+k,label:HUBS[k],kind:'hub',status:'confirmed',parent:'origin'}).id}

// Asked about a company in Australia, a register answer for an entity registered elsewhere is likely a
// namesake (IGA, Foodland), so it is kept as a fact but not used to place the company on the map.
function foreignAnswer(b,juris){if(!/^(au|australia)$/i.test(String(juris||'')))return false;
  const cc=(String(b.registered_address||'').match(/,\s*([A-Z]{2})\s*$/)||[])[1],j=String(b.jurisdiction||'');
  return (!!cc&&cc!=='AU')||(!!j&&!/^(au|australia)\b/i.test(j)&&!/^AU-/i.test(j))}
function qRegistry(n,juris){
  juris=juris||n.country||'';
  if(!juris){logQ(`Who is ${n.label}? (company register)`,'skipped: its country is not known, and Telegraph needs one','skip','skipped');return Promise.resolve()}
  return askQ('reg:'+n.id,`Who is ${n.label}? (company register, ${juris})`,'Telegraph · CORPORATE_REGISTRY_LOOKUP_GENERAL · routed by ranking',async()=>{
  const c=card($('c-org'),'reg-'+norm(n.label),`Who is ${n.label}? Legal entity`,'Telegraph · CORPORATE_REGISTRY_LOOKUP_GENERAL');
  const r=await tg('CORPORATE_REGISTRY_LOOKUP_GENERAL',{company:n.label,jurisdiction:juris},()=>ask('company-register-check','/company',{company:n.label,jurisdiction:juris})),b=r.body;
  fill(c,r,b.legal_name?[`Legal name: <strong>${esc(b.legal_name)}</strong>${b.jurisdiction?` (${esc(b.jurisdiction)})`:''}`,
    b.registration_id?`Registration: ${esc(b.registration_id)}${b.lei?` · LEI ${esc(b.lei)}`:''}`:'',
    `Status: ${b.active===true?'active':b.active===false?'<strong>not active</strong>':'unknown'}`].filter(Boolean):[],b.active!==false);
  if(n.kind==='origin')n.card=c.id;
  const who=r.tg?` (Telegraph, Miner ${r.tg.miner.id})`:'';
  if(r.ok&&r.tg&&b.legal_name&&!b.registered_address){
    // Telegraph's answer named the company but gave no address: the registered office is read from GLEIF directly.
    const g=await ask('company-register-check','/company',{company:n.label,jurisdiction:juris});
    if(g.ok&&g.body.registered_address&&norm(g.body.legal_name)===norm(b.legal_name)){b.registered_address=g.body.registered_address;b.address_from='GLEIF via company-register-check, asked directly (the Telegraph answer had no address)'}}
  if(b.registered_address&&foreignAnswer(b,juris)){const m=G.nodes.get(n.id);if(m)m.facts.push(`The register answer named an entity outside ${esc(juris)} (${esc(b.registered_address)}): a possible namesake, so it is not used for the map.`)}
  else if(b.registered_address){const m=G.nodes.get(n.id);if(m){m.addr=b.registered_address;m.loc=locate(b.registered_address,b.jurisdiction||juris);m.facts.push(`Registered office: ${esc(b.registered_address)}${m.loc&&m.loc.label?` (on the map: ${esc(m.loc.label)})`:''}${b.address_from?` <span class="muted">(${esc(b.address_from)})</span>`:''}`);scheduleMap()}}
  if(b.legal_name)addNode({id:n.id,facts:[`Registered as <strong>${esc(b.legal_name)}</strong>${b.jurisdiction?` (${esc(b.jurisdiction)})`:''}, ${b.active===true?'active':b.active===false?'<strong>not active</strong>':'status unknown'}${b.lei?`, LEI ${esc(b.lei)}`:''}${who}`],status:b.active===false?'attention':n.status});
  if(r.ok&&b.legal_name)qOwnership(n,b.lei,b.legal_name,juris);
  return r})}

function qOwnership(n,lei,legal,juris){const key=lei||norm(legal);return askQ('own:'+key,`Who owns ${n.label}, and whom does it own? (GLEIF)`,'company-register-check · /ownership (GLEIF Level 2)',async()=>{
  const c=card($('c-org'),'own-'+norm(key),`Who owns ${n.label}, and whom does it own?`,'company-register-check · /ownership (GLEIF)');
  const r=await ask('company-register-check','/ownership',lei?{lei}:{company:legal,jurisdiction:juris}),b=r.body;r.direct='Not a Telegraph intent yet: asked from AdversarialEval\'s GLEIF ownership endpoint directly.';
  const ent=x=>`${esc(x.name)}${x.jurisdiction?` (${esc(x.jurisdiction)})`:''}`;
  fill(c,r,[b.direct_parent?`Direct parent: <strong>${ent(b.direct_parent)}</strong>`:'',b.ultimate_parent?`Ultimate parent: ${ent(b.ultimate_parent)}`:'',
    (b.children||[]).length?`Direct subsidiaries (${esc(b.children_total)}): ${list((b.children||[]).map(x=>x.name),10)}`:''].filter(Boolean));
  if(!r.ok||!b.verified)return r;
  const h=n.kind==='origin'?hub('own'):n.id,ev=x=>({source:'GLEIF record',url:x.url});
  const par=[b.direct_parent,b.ultimate_parent].filter(Boolean).filter((x,i,a)=>a.findIndex(y=>y.lei===x.lei)===i);
  par.forEach(x=>addNode({id:nid(x.name),label:x.name,country:x.jurisdiction,kind:'org',status:'confirmed',parent:h,via:'parent company (consolidated accounts)',ev:ev(x),by:'GLEIF via company-register-check',facts:[`Parent of ${esc(n.label)} in GLEIF, LEI ${esc(x.lei)}`]}));
  (b.children||[]).slice(0,8).forEach(x=>addNode({id:nid(x.name),label:x.name,country:x.jurisdiction,kind:'org',status:'confirmed',parent:h,via:'subsidiary (consolidated accounts)',ev:ev(x),by:'GLEIF via company-register-check',facts:[`Subsidiary of ${esc(n.label)} in GLEIF, LEI ${esc(x.lei)}`]}));
  if((b.children_total||0)>8)addNode({id:'own-more:'+key,label:`${b.children_total-8} more subsidiaries`,kind:'fact',status:'confirmed',parent:h,via:'listed in GLEIF, not drawn'});
  return {ok:true,note:`${par.length} parent(s), ${b.children_total||0} subsidiar${b.children_total===1?'y':'ies'}`}})}

function qSanctions(n){return askQ('san:'+n.id,`Is ${n.label} on a sanctions list?`,'Telegraph · SANCTIONS_SCREENING_MATCH_GENERAL · routed by ranking',async()=>{
  const c=card($('c-org'),'san-'+norm(n.label),`Is ${n.label} sanctioned?`,'Telegraph · SANCTIONS_SCREENING_MATCH_GENERAL');
  const r=await tg('SANCTIONS_SCREENING_MATCH_GENERAL',{name:n.label},()=>ask('sanctions-list-screen','/screen',{name:n.label,detail:true})),b=r.body;
  const f=[`Lists read: ${list(b.lists||[])}`];
  if(b.matched)f.unshift(`<strong>Listed.</strong> ${list((b.matches||[]).map(m=>typeof m==='string'?m:(m.name||JSON.stringify(m))),3)}`);
  if(b.possible_match_review)f.push('<strong>A listed name scored just under the match rule: a person should look.</strong>');
  fill(c,r,f,!(b.matched||b.possible_match_review));
  if(b.matched||b.possible_match_review)addNode({id:'san:'+n.id,label:b.matched?'On a sanctions list':'Possible sanctions match',kind:'fact',status:'attention',parent:n.kind==='origin'?hub('checks'):n.id,via:'sanctions screening',by:'sanctions-list-screen',facts:f,card:c.id});
  else if(r.ok&&n.kind==='origin')addNode({id:'san:'+n.id,label:`No sanctions match (${(b.lists||[]).length} lists)`,kind:'fact',status:'confirmed',parent:hub('checks'),via:'sanctions screening',by:'sanctions-list-screen',facts:f,card:c.id});
  else if(r.ok)addNode({id:n.id,facts:[`Not on ${(b.lists||[]).length} sanctions lists`]});
  return r})}

function qFilings(n,per){return askQ('sec:'+n.id,`What has ${n.label} filed with regulators (${per||'last 24 months'})?`,'Telegraph · REGULATORY_FILING_MONITOR_GENERAL · routed by ranking',async()=>{
  const c=card($('c-org'),'sec-'+norm(n.label),`What has ${n.label} filed with regulators?`,'Telegraph · REGULATORY_FILING_MONITOR_GENERAL');
  const r=await tg('REGULATORY_FILING_MONITOR_GENERAL',{entity:n.label,period:per||'last 24 months'},()=>ask('sec-cyber-filings','/filings',{entity:n.label,period:per||'last 24 months'})),b=r.body,fs=(b.filings||[]).map(f=>typeof f==='object'?(f.title||f.form||JSON.stringify(f)):f);
  fill(c,r,fs.length?[`${esc(b.filing_count)} filing(s):`,...fs.slice(0,8).map(esc)]:[]);
  const cnt=b.filing_count!=null?Number(b.filing_count):fs.length,settled=r.ok&&b.verified!==false&&b.filing_count!=null;
  addNode({id:'sec:'+n.id,label:settled?(cnt?`${cnt} regulatory filing${cnt===1?'':'s'}`:'No regulatory filing'):'Filings: not settled',
    kind:'fact',status:settled?'confirmed':'unknown',parent:hub('checks'),via:'regulatory filings',by:r.tg?`Telegraph, Miner ${r.tg.miner.id}`:'sec-cyber-filings',facts:[esc(b.answer||b.error||'')],card:c.id});
  return r})}

function qFootprint(n,dom,mine){return askQ('fp:'+dom,`Which outside providers does ${dom} depend on?`,'infra-footprint · /footprint',async()=>{
  const c=card($('c-org'),'fp-'+norm(dom),`What does ${dom} depend on? Infrastructure footprint`,'infra-footprint · /footprint');
  const r=await ask('infra-footprint','/footprint',{domain:dom}),b=r.body,by={};r.direct='Not a Telegraph intent yet: asked from AdversarialEval\'s infrastructure-footprint endpoint directly.';
  (b.providers||[]).forEach(p=>{(by[p.provider]=by[p.provider]||[]).push(p)});
  fill(c,r,Object.entries(by).map(([k,v])=>`${esc(k)}: ${list(v.map(p=>p.layer),4)}`));
  const h=hub('infra'),saas=Object.entries(by).filter(([,ps])=>ps.every(p=>p.layer==='saas-verified')).length;
  const grp=saas?addNode({id:'grp:saas',label:`Show ${saas} SaaS accounts`,base:`${saas} SaaS accounts`,kind:'group',status:'confirmed',parent:h,via:'domain-verification records in public DNS',by:'infra-footprint',
    facts:['Services the domain has verified ownership with (TXT records). Select to show or hide them.']}).id:null;
  Object.entries(by).forEach(([prov,ps])=>{const isSaas=ps.every(p=>p.layer==='saas-verified');addNode({id:'p:'+norm(prov),label:prov,kind:'provider',status:'confirmed',parent:isSaas?grp:h,hidden:isSaas,
    via:ps.map(p=>p.layer).join(', '),ev:{source:'public DNS: '+ps.map(p=>p.record).slice(0,2).join('; ')},by:'infra-footprint',facts:ps.map(p=>`${esc(p.layer)}: <code>${esc(p.record)}</code>`),card:c.id})});
  if(!r.ok||!b.verified)addNode({id:'fp-unk',label:'Providers: not settled',kind:'fact',status:'unknown',parent:h,via:'infra-footprint'});
  if(mine)qShared(dom,mine);
  return {...r,note:`${Object.keys(by).length} providers`}})}

function qDmarc(dom){return askQ('dmarc:'+dom,`Does ${dom} publish a DMARC policy? (_dmarc.${dom} TXT)`,'Telegraph · EMAIL_SECURITY_GENERAL · routed by ranking',async()=>{
  const c=card($('c-org'),'dmarc-'+norm(dom),`Can ${dom}'s email be spoofed? DMARC policy`,'Telegraph · EMAIL_SECURITY_GENERAL');
  const r=await tg('EMAIL_SECURITY_GENERAL',{domain:'_dmarc.'+dom,record_type:'TXT'},()=>ask('dns-tls-facts','/email',{domain:'_dmarc.'+dom,record_type:'TXT'})),b=r.body;
  // The intent's field says whether the lookup succeeded; the policy itself is in the record text,
  // which only some Miners return (ours returns both resolvers' records).
  const rec=(((b.resolvers||[])[0]||{}).records||b.records||[]).map(x=>String(x).replace(/^"|"$/g,'')),txt=rec.find(x=>/v=DMARC1/i.test(x))||'';
  const p=(txt.match(/\bp=(\w+)/i)||[])[1],strong=!!p&&/^(reject|quarantine)$/i.test(p),told=rec.length>0||b.record_count!=null;
  fill(c,r,[txt?`Record: <code>${esc(txt)}</code>`:told?'No DMARC record published.':'The Miner that answered reports whether the lookup succeeded, not the record text.',p?`Policy: <strong>${esc(p)}</strong>`:''].filter(Boolean),strong);
  const label=!r.ok?'DMARC: not settled':p?`Email DMARC p=${p}`:told?'No DMARC policy':b.lookup_ok===false?'No DMARC record':'DMARC: policy not reported';
  addNode({id:'dmarc:'+dom,label,kind:'fact',status:!r.ok||(!p&&!told&&b.lookup_ok!==false)?'unknown':strong?'confirmed':'attention',
    parent:hub('checks'),via:'DNS',by:r.tg?`Telegraph, Miner ${r.tg.miner.id}`:'dns-tls-facts',facts:[txt?`<code>${esc(txt)}</code>`:esc(b.answer||'')],card:c.id});
  return r})}

function qShared(dom,mine){return askQ('sh:'+mine,`Which of ${dom}'s providers does ${mine} use too?`,'infra-footprint · /shared',async()=>{
  const c=card($('c-org'),'shared-'+norm(mine),`Which providers do ${mine} and ${dom} share?`,'infra-footprint · /shared');
  const r=await ask('infra-footprint','/shared',{domains:[mine,dom]});r.direct='Not a Telegraph intent yet: asked from AdversarialEval\'s infrastructure-footprint endpoint directly.';const b=r.body,both=(b.shared||[]).filter(s=>(s.domains||[]).includes(mine)&&(s.domains||[]).includes(dom));
  fill(c,r,both.length?both.map(s=>`<strong>${esc(s.provider)}</strong> (${esc(s.layer)})`):[`No provider visible in public DNS is shared by ${esc(mine)} and ${esc(dom)}.`],both.length===0);
  both.forEach(s=>{const m=G.nodes.get('p:'+norm(s.provider));if(m&&m.hidden){m.hidden=false;m.pinned=true;m.el.style.display=''}});
  const first=both.find(s=>G.nodes.has('p:'+norm(s.provider)));
  addNode({id:'you',label:'You: '+mine,kind:'you',status:both.length?'attention':'unknown',parent:first?'hub:infra':'origin',ring:first?4:null,noEdge:!!first,anchors:first?both.map(s=>'p:'+norm(s.provider)).filter(i=>G.nodes.has(i)):null,
    via:first?`you also use ${first.provider}`:'no shared provider seen in public DNS',by:'infra-footprint /shared',card:c.id,
    facts:both.length?both.map(s=>`You and ${esc(dom)} both use <strong>${esc(s.provider)}</strong> (${esc(s.layer)})`):[`None of ${esc(mine)}'s providers visible in public DNS is shared with ${esc(dom)}. Not visible is not the same as none.`]});
  both.forEach(s=>{const pid='p:'+norm(s.provider);if(G.nodes.has(pid))addEdge({from:pid,to:'you',label:`you also use ${s.provider} (${s.layer})`,status:'confirmed'})});
  if(both.length)highlight(['you',...both.map(s=>'p:'+norm(s.provider)),...both.map(s=>(G.nodes.get('p:'+norm(s.provider))||{}).parent),'hub:infra','origin'],'path');
  return {...r,note:`${both.length} shared`}})}

// Footing (ace, Miner 7039): published supplier and customer links, each with a quote and its source.
function qLinks(n,depth){return askQ('ft:'+norm(n.label),`Who relies on ${n.label}, and who sells to it?`,FOOTING_BY,async()=>{
  const c=card($('c-org'),'links-'+norm(n.label),`Who relies on ${n.label}, and who sells to it?`,FOOTING_BY);
  const {facts,...r}=await footing({organisation:n.label,depth:2},impact);fill(c,r,facts);
  const x=r.raw&&r.raw.result;if(!r.ok||!x||x.recognised!==true)return {ok:r.ok,note:'not in its list'};
  const h=n.kind==='origin'?hub('links'):n.id,found=[];
  const put=(o,side)=>{let par=h;
    o.path.forEach((p,i)=>{const other=side==='relies'?p.customer:p.supplier,last=i===o.path.length-1;
      const id=nid(other);
      if(id===(n.kind==='origin'?'origin':n.id)||sameOrg(other,n.label)||sameOrg(other,G.nodes.get('origin').label)){par=n.kind==='origin'?h:(sameOrg(other,n.label)?n.id:par);return}
      const via=side==='relies'?`relies on ${p.supplier}: ${p.supplies}`:`supplies ${p.customer}: ${p.supplies}`;
      const ev={quote:p.quote,url:p.source_url,source:p.source_type||'source',date:p.document_date};
      if(G.nodes.has(id)){if(par!==id&&!(id==='origin'&&par===h))addEdge({from:par,to:id,label:via,status:'confirmed',ev});}
      else{addNode({id,label:other,kind:'org',status:'confirmed',parent:par,via,ev,by:'osuwon-footing (ace)',
        facts:[`${side==='relies'?'Relies on':'Sells to'} ${esc(side==='relies'?p.supplier:p.customer)}: ${esc(p.supplies)}`].concat(last&&o.effect&&o.effect!=='unknown'?[`Effect stated by the source: ${esc(o.effect)}`]:[]),card:c.id});
        found.push({id,depth:depth+i+1});}
      par=id})};
  (x.relies_on_it||[]).forEach(o=>put(o,'relies'));(x.sells_to_it||[]).forEach(o=>put(o,'sells'));
  // Follow-up: the same question about each newly found organisation, to the depth limit.
  found.forEach(f=>{const m=G.nodes.get(f.id);if(m&&!m.registryAsked){m.registryAsked=true;qRegistry(m,m.country||'Australia')}});
  found.filter(f=>f.depth<G.maxDepth).forEach(f=>{const m=G.nodes.get(f.id);if(m&&!m.expanded){m.expanded=true;qLinks(m,f.depth)}});
  return {ok:true,note:`${found.length} new organisation${found.length===1?'':'s'}`}})}

function investigate(n){n.expanded=true;qRegistry(n,n.country);qSanctions(n);qLinks(n,n.depth)}

async function runOrg(ev){
  ev&&ev.preventDefault();
  const org=$('org').value.trim(),dom=$('dom').value.trim().toLowerCase(),per=$('per').value.trim(),mine=$('me').value.trim().toLowerCase(),cty=$('cty').value.trim()||'Australia',when=$('when').value;
  if(!org)return;
  setHash({tab:'org',org,dom,per,...(cty?{cty}:{}),...(mine?{me:mine}:{}),...(when?{when}:{})});
  G.when=/^\d{4}-\d{2}-\d{2}$/.test(when)?when:'';G.asof=null;MQ.length=0;FP.code=null;FP.data=null;drawSites();
  $('c-org').innerHTML='';$('go-org').disabled=true;$('g-wrap').hidden=false;$('g-replay').disabled=true;
  ASKED.clear();ALIAS.clear();ALIAS.set('o:'+norm(org),'origin');gReset();G.budget=60;G.maxDepth=5;
  const root=addNode({id:'origin',label:org,kind:'origin',status:'attention',by:'you named it'});
  G.done=()=>{$('go-org').disabled=false;$('g-replay').disabled=false;summary();if(!M.active&&!MQ.length)locateRest()};
  Object.assign(TG,{asked:0,reused:0,usd:0,direct:0,receipts:[],down:null});qRegistry(root,cty);qSanctions(root);qFilings(root,per);qLinks(root,1);
  if(dom){qFootprint(root,dom,mine&&mine!==dom?mine:'');qDmarc(dom)}
}

// Replay: the graph rebuilt in the order and rhythm the answers arrived, four times faster.
function replay(){
  const evs=G.events.slice(),saved=[...G.nodes.values()],edges=G.edges.slice();if(!evs.length)return;
  saved.forEach(n=>n.el.style.display='none');edges.forEach(e=>e.el.style.display='none');$('g-replay').disabled=true;
  const byId=new Map(saved.map(n=>[n.id,n]));
  // Only what is on show now comes back: a node folded into a closed group has no place in the layout.
  evs.forEach(e=>setTimeout(()=>{if(e.type==='node'){const n=byId.get(e.data);if(!n||n.hidden)return;n.el.style.display='';n.el.classList.remove('pop');void n.el.getBBox();n.el.classList.add('pop')}
    else{const ed=edges.find(x=>x.from+'>'+x.to===e.data),a=ed&&byId.get(ed.from),z=ed&&byId.get(ed.to);if(ed&&a&&z&&!a.hidden&&!z.hidden)ed.el.style.display=''}scheduleMap()},e.t/4));
  setTimeout(()=>{$('g-replay').disabled=false},evs[evs.length-1].t/4+300);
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
  await Promise.all(ids.map(id=>{const c=card(host,'cve-'+id,id,'Telegraph · VULNERABILITY_TRIAGE_GENERAL');
    return tg('VULNERABILITY_TRIAGE_GENERAL',{cve_id:id},()=>ask('cve-facts-nvd','/triage',{cve_id:id})).then(r=>{const b=r.body;
      fill(c,r,[b.cvss_base_score!=null?`CVSS ${b.cvss_version?esc(b.cvss_version)+' ':''}base score: <strong>${esc(b.cvss_base_score)}</strong>${b.label?` (${esc(b.label)})`:''}${b.score_source?`, scored by ${esc(b.score_source)}`:''}`:'',
        b.in_kev?`<strong>In CISA KEV</strong>: exploited in the wild, added ${esc(b.kev&&b.kev.date_added)}${b.kev&&b.kev.ransomware==='Known'?', known ransomware use':''}`:(b.in_kev===false?'Not in CISA KEV':''),
        b.epss!=null?`EPSS (FIRST's estimate): ${b.epss>=0.999?'over 99.9':esc((b.epss*100).toFixed(1))}% chance of exploitation activity in the next 30 days`:''].filter(Boolean),!b.in_kev)})}));
  $('go-cve').disabled=false;
}

function show(tab){['org','fp','cve','vf'].forEach(t=>{$('t-'+t).setAttribute('aria-selected',t===tab);$('p-'+t).hidden=t!==tab})}
['org','fp','cve','vf'].forEach(t=>$('t-'+t).onclick=()=>show(t));
$('f-org').onsubmit=runOrg;$('f-fp').onsubmit=runFp;$('f-cve').onsubmit=runCve;$('go-past').onclick=runPast;$('go-port').onclick=runPort;$('go-grid').onclick=runGrid;$('go-storm').onclick=runStorm;$('storm-place').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();runStorm()}};$('go-wi').onclick=runWhatIf;$('go-cost').onclick=runCost;
$('go-night-fp').onclick=runNightFp;$('go-night-pkg').onclick=runNightPkg;
$('f-vf').onsubmit=runVf;
document.querySelectorAll('[data-vf]').forEach(b=>b.onclick=()=>{$('claim').value=b.dataset.vf;runVf()});
document.querySelectorAll('[data-ex]').forEach(b=>b.onclick=()=>{const x=JSON.parse(b.dataset.ex);$('org').value=x.org;$('dom').value=x.dom;$('per').value=x.per;$('cty').value=x.cty||'';$('me').value=x.me||'';$('when').value=x.when||'';runOrg()});
$('g-replay').onclick=replay;
$('g-tab-log').onclick=()=>gTab('log');$('g-tab-sel').onclick=()=>gTab('sel');
function gTab(t){['log','sel'].forEach(k=>{$('g-tab-'+k).setAttribute('aria-selected',k===t);$('g-'+k).hidden=k!==t})}
document.querySelectorAll('[data-fx]').forEach(b=>b.onclick=()=>{const x=JSON.parse(b.dataset.fx);$('mine').value=x.mine;$('theirs').value=x.theirs;runFp()});
document.querySelectorAll('[data-cx]').forEach(b=>b.onclick=()=>{$('cves').value=b.dataset.cx;runCve()});

function setHash(o){history.replaceState(null,'','#'+new URLSearchParams(o).toString())}
$('share').onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(location.href).then(()=>{$('share').textContent='Link copied'});
$('dl').onclick=()=>{const blob=new Blob([JSON.stringify({made_by:'Telegraph Cascade (AdversarialEval)',page:location.href,saved_at:new Date().toISOString(),answers:RUN,graph:{nodes:[...G.nodes.values()].map(({el,...n})=>n),edges:G.edges.map(({el,...e})=>e),questions:G.log},telegraph:{asked:TG.asked,reused:TG.reused,usd:TG.usd,direct:TG.direct,receipts:TG.receipts}},null,1)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='cascade-answers.json';a.click()};

const h=new URLSearchParams(location.hash.slice(1));
if(h.get('tab')==='org'&&h.get('org')){$('org').value=h.get('org');$('dom').value=h.get('dom')||'';$('per').value=h.get('per')||'last 24 months';$('me').value=h.get('me')||'';$('cty').value=h.get('cty')||'Australia';$('when').value=h.get('when')||'';runOrg()}
else if(h.get('tab')==='fp'){show('fp');if(h.get('mine')){$('mine').value=h.get('mine');$('theirs').value=h.get('theirs')||'';runFp()}if(h.get('nfp')){$('nfp').value=h.get('nfp');runNightFp()}if(h.get('npkg')){$('npkg').value=h.get('npkg');runNightPkg()}}
else if(h.get('tab')==='cve'&&h.get('cves')){show('cve');$('cves').value=h.get('cves');runCve()}
else if(h.get('tab')==='vf'){show('vf');if(h.get('claim')){$('claim').value=h.get('claim');runVf()}}

// ---- The map: where each organisation in the cascade is registered.
// A place comes only from a registered office in a company-register answer (GLEIF): the postcode
// names a city or metro area, or at least the state. Nothing is placed by guess, and a registered
// office is never presented as the area an incident affects.
const AU_CITY={sydney:[-33.87,151.21],melbourne:[-37.81,144.96],brisbane:[-27.47,153.03],perth:[-31.95,115.86],adelaide:[-34.93,138.6],
  hobart:[-42.88,147.33],darwin:[-12.46,130.84],canberra:[-35.28,149.13],'gold coast':[-28.02,153.4],newcastle:[-32.93,151.78],
  wollongong:[-34.42,150.89],geelong:[-38.15,144.36],townsville:[-19.26,146.82],cairns:[-16.92,145.77],toowoomba:[-27.56,151.95],
  ballarat:[-37.56,143.85],bendigo:[-36.76,144.28],launceston:[-41.43,147.14],mackay:[-21.14,149.19],rockhampton:[-23.38,150.51],
  'sunshine coast':[-26.65,153.09],albury:[-36.08,146.92],'wagga wagga':[-35.12,147.37],orange:[-33.28,149.1],dubbo:[-32.25,148.6],
  bunbury:[-33.33,115.64],geraldton:[-28.77,114.61],kalgoorlie:[-30.75,121.47],'alice springs':[-23.7,133.88],mildura:[-34.19,142.16],
  shepparton:[-36.38,145.4],tamworth:[-31.09,150.93],'port macquarie':[-31.43,152.91],'coffs harbour':[-30.3,153.11],
  bundaberg:[-24.87,152.35],devonport:[-41.18,146.35],burnie:[-41.05,145.91]};
// Postcode ranges of metro areas (Australia Post allocations), checked before the whole-state rule.
const AU_METRO=[[2280,2300,'newcastle'],[2500,2530,'wollongong'],[2600,2620,'canberra'],[2900,2920,'canberra'],[2000,2234,'sydney'],
  [2555,2574,'sydney'],[2740,2786,'sydney'],[3211,3227,'geelong'],[3000,3210,'melbourne'],[4208,4230,'gold coast'],[4000,4207,'brisbane'],
  [5000,5199,'adelaide'],[6000,6199,'perth'],[7000,7099,'hobart'],[800,832,'darwin']];
const AU_STATE={NSW:['New South Wales',-32.0,147.0],VIC:['Victoria',-37.0,144.3],QLD:['Queensland',-22.5,144.5],SA:['South Australia',-30.0,135.8],
  WA:['Western Australia',-25.5,122.0],TAS:['Tasmania',-42.0,146.6],NT:['Northern Territory',-19.5,133.4],ACT:['Australian Capital Territory',-35.47,149.0]};
const STATE_CODE={CT:'ACT',NS:'NSW',NT:'NT',QL:'QLD',SA:'SA',TS:'TAS',VI:'VIC',WA:'WA'};
function pcState(pc){if(pc>=200&&pc<=299||pc>=2600&&pc<=2618||pc>=2900&&pc<=2920)return 'ACT';if(pc>=800&&pc<=999)return 'NT';
  if(pc>=1000&&pc<=2999)return 'NSW';if(pc>=3000&&pc<=3999||pc>=8000&&pc<=8999)return 'VIC';if(pc>=4000&&pc<=4999||pc>=9000&&pc<=9999)return 'QLD';
  if(pc>=5000&&pc<=5999)return 'SA';if(pc>=6000&&pc<=6999)return 'WA';if(pc>=7000&&pc<=7999)return 'TAS';return null}
const cap=s=>s.replace(/\b\w/g,c=>c.toUpperCase());
function locate(addr,juris){
  const a=String(addr||''),cc=((a.match(/,\s*([A-Z]{2})\s*$/)||[])[1]||String(juris||'').slice(0,2)).toUpperCase(),j=String(juris||'').toLowerCase();
  const au=cc==='AU'||j==='au'||j==='australia';
  if(!au)return cc?{abroad:cc}:null;
  const m=a.match(/,\s*(\d{4})\s+([^,]+),\s*AU\s*$/i),pc=m?+m[1]:NaN,city=m?m[2].trim().toLowerCase():'';
  if(AU_CITY[city])return {lat:AU_CITY[city][0],lon:AU_CITY[city][1],label:cap(city),precision:'city'};
  const metro=!isNaN(pc)&&AU_METRO.find(([lo,hi])=>pc>=lo&&pc<=hi);
  if(metro){const c=AU_CITY[metro[2]];return {lat:c[0],lon:c[1],label:`${cap(city||metro[2])}, greater ${cap(metro[2])}`,precision:'city'}}
  const named=Object.keys(AU_CITY).find(k=>new RegExp('\\b'+k+'\\b','i').test(a));
  if(named)return {lat:AU_CITY[named][0],lon:AU_CITY[named][1],label:cap(named),precision:'city'};
  const st=!isNaN(pc)&&pcState(pc);
  if(st){const S=AU_STATE[st];return {lat:S[1],lon:S[2],label:`${S[0]} (state only)`,precision:'state'}}
  return null;
}
const MP=(lat,lon)=>[(lon-AU_MAP.lon0)/(AU_MAP.lon1-AU_MAP.lon0)*AU_MAP.w,(AU_MAP.lat0-lat)/(AU_MAP.lat0-AU_MAP.lat1)*AU_MAP.h];
let mapQueued=false;
function scheduleMap(){if(mapQueued)return;mapQueued=true;requestAnimationFrame(()=>{mapQueued=false;drawMap()})}
function mapStates(){const g=$('m-states');if(!g||g.childNodes.length)return;
  g.innerHTML=AU_MAP.states.map(s=>`<path class="st" d="${s.d}"><title>${esc(s.name)}</title></path>`).join('')+
    Object.entries(AU_STATE).filter(([k])=>k!=='ACT').map(([k,v])=>{const [x,y]=MP(v[1],v[2]);return `<text class="stl" x="${x.toFixed(0)}" y="${y.toFixed(0)}">${k}</text>`}).join('')}
function drawMap(){
  if(!$('m-svg'))return;mapStates();
  const shown=n=>!n.hidden&&(!n.el||n.el.style.display!=='none')&&known(n);
  G.nodes.forEach(n=>{if(n.el){n.el.classList.toggle('out',(n.kind==='org')&&!inReach(n));n.el.style.opacity=known(n)?'':'.12'}});
  const orgs=[...G.nodes.values()].filter(n=>(n.kind==='org'||n.kind==='origin')&&shown(n));
  const placed=orgs.filter(n=>n.loc&&n.loc.lat!=null),abroad=orgs.filter(n=>!placed.includes(n)&&((n.loc&&n.loc.abroad)||(n.country&&!/^(au|australia)$/i.test(n.country))));
  const unplaced=orgs.filter(n=>!placed.includes(n)&&!abroad.includes(n));
  // Several organisations in one city fan out around it, the affected one in the middle.
  const at=new Map(),pos=new Map();
  placed.sort((a,b)=>(a.kind==='origin'?-1:0)-(b.kind==='origin'?-1:0)).forEach(n=>{const k=n.loc.lat.toFixed(2)+','+n.loc.lon.toFixed(2),i=at.get(k)||0;at.set(k,i+1);
    let [x,y]=MP(n.loc.lat,n.loc.lon);if(i){const ring=Math.ceil(i/8),ang=((i-1)%8)/8*2*Math.PI+ring*.4;x+=Math.cos(ang)*30*ring;y+=Math.sin(ang)*30*ring}pos.set(n.id,[x,y])});
  // Links between two placed organisations, following the graph (through a band hub to the affected one).
  const up=id=>{let n=G.nodes.get(id);while(n&&n.kind==='hub')n=G.nodes.get(n.parent);return n&&n.id};
  const seen=new Set(),on=new Set(G.sel?pathTo(G.sel):[]);
  const es=G.edges.filter(e=>!e.el||e.el.style.display!=='none').map(e=>[up(e.from),up(e.to),e]).filter(([a,b])=>a&&b&&a!==b&&pos.has(a)&&pos.has(b)&&!seen.has(a+'>'+b)&&seen.add(a+'>'+b));
  $('m-edges').innerHTML=es.map(([a,b,e])=>{const [x1,y1]=pos.get(a),[x2,y2]=pos.get(b),mx=(x1+x2)/2,my=(y1+y2)/2,dx=x2-x1,dy=y2-y1,len=Math.hypot(dx,dy)||1,bend=Math.min(80,len*.25);
    const cx=mx-dy/len*bend,cy=my+dx/len*bend,cls='me'+(a==='origin'?' from-origin':'')+(on.has(a)&&on.has(b)?' on':'')+(!inReach(G.nodes.get(b))?' out':'');
    return `<path class="${cls}" d="M${x1.toFixed(1)},${y1.toFixed(1)}Q${cx.toFixed(1)},${cy.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" marker-end="url(#m-arrow)"><title>${esc(G.nodes.get(a).label)} → ${esc(G.nodes.get(b).label)}${e.label?': '+esc(e.label):''}</title></path>`}).join('');
  // On a narrow screen the 1000-unit map is drawn small: dots and labels grow so they stay readable.
  const K=mapK();
  // Labels go right of their dot, or left if that side is blocked or runs off the map. A label is hidden
  // (shown on hover) if both sides would cover another label or another organisation's dot.
  const boxes=[],showLbl=new Set(),side=new Map(),hit=(a,o)=>a[0]<o[2]&&a[2]>o[0]&&a[1]<o[3]&&a[3]>o[1];
  const dots=placed.map(n=>{const [x,y]=pos.get(n.id),r=((n.kind==='origin'?11:7)+2)*K;return [x-r,y-r,x+r,y+r,n.id]});
  placed.slice().sort((a,b)=>(b.kind==='origin')-(a.kind==='origin')||(b.id===G.sel)-(a.id===G.sel)||(b.money?1:0)-(a.money?1:0)).forEach(n=>{
    const [x,y]=pos.get(n.id),r=(n.kind==='origin'?11:7)*K,w=Math.min(n.label.length,22)*14*K*.62+4*K,h=18*K;
    const box=([left,dy])=>{const x0=left?x-r-5-w:x+r+5;return [x0,y+dy-h*.75,x0+w,y+dy+h*.35]};
    const bad=b=>(b[0]<5||b[2]>995?9:0)+boxes.filter(o=>hit(b,o)).length+dots.filter(d=>d[4]!==n.id&&hit(b,d)).length;
    const prefer=x+r+5+w>995,c=[[prefer,0],[!prefer,0],[prefer,-h],[prefer,h],[!prefer,-h],[!prefer,h]];
    const score=c.map(k=>bad(box(k))),best=score.indexOf(Math.min(...score)),forced=n.kind==='origin'||n.id===G.sel;
    side.set(n.id,c[best]);
    if(score[best]===0||forced){boxes.push(box(c[best]));showLbl.add(n.id)}});
  $('m-nodes').innerHTML=placed.slice().sort((a,b)=>showLbl.has(a.id)-showLbl.has(b.id)||(a.kind==='origin')-(b.kind==='origin')).map(n=>{const [x,y]=pos.get(n.id),r=(n.kind==='origin'?11:7)*K,lbl=n.label.length>22?n.label.slice(0,21)+'…':n.label,[left,dy]=side.get(n.id);
    const cls=`mn ${n.loc.precision} ${n.kind==='origin'?'origin':''} ${n.status==='attention'?'attention':''} ${G.sel===n.id?'sel':''} ${inReach(n)?'':'out'} ${n.money&&n.money.relative_pct!=null&&n.money.relative_pct<=-2?'down':''}`;
    return `<g class="${cls}" data-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(n.label)}, registered in ${esc(n.loc.label)}">`+
      (n.kind==='origin'?`<circle class="pulse" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}"/>`:'')+
      `<circle class="d" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}"/><text x="${(left?x-r-5:x+r+5).toFixed(1)}" y="${(y+dy+5*K).toFixed(1)}" style="font-size:${(14*K).toFixed(1)}px;stroke-width:${(4*K).toFixed(1)}px"${left?' text-anchor="end"':''}${showLbl.has(n.id)?'':' class="hid"'}>${esc(lbl)}</text>`+
      `<title>${esc(n.label)}: registered office ${esc(n.addr||'')} (${esc(n.loc.label)})</title></g>`}).join('');
  $('m-nodes').querySelectorAll('.mn').forEach(g=>{const go=()=>{G.userSel=true;select(g.dataset.id)};g.onclick=go;g.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();go()}}});
  const btn=n=>`<button type="button" data-id="${esc(n.id)}">${esc(n.label)}</button>`;
  const byCc={};abroad.forEach(n=>{const c=((n.loc&&n.loc.abroad)||n.country||'?').toUpperCase().slice(0,2);(byCc[c]=byCc[c]||[]).push(n)});
  $('m-abroad').innerHTML=abroad.length?Object.keys(byCc).sort().map(c=>`<div class="cc">${esc(c)}</div>${byCc[c].map(btn).join(', ')}`).join(''):'None found yet.';
  $('m-unplaced').innerHTML=unplaced.length?`${unplaced.length} organisation${unplaced.length===1?'':'s'} not placed: no registered office (register answers, GLEIF) and no headquarters on record (Wikidata), so nothing is guessed: ${unplaced.slice(0,30).map(btn).join(', ')}${unplaced.length>30?' …':''}`:'Every organisation found is placed.';
  renderReach(orgs);renderMoney(orgs);asofRange();renderFoot(orgs);
  document.querySelectorAll('#m-abroad button,#m-unplaced button,#m-money button,#m-foot button[data-id]').forEach(b=>b.onclick=()=>{G.userSel=true;select(b.dataset.id)});
}

// ---- Order, scenario and look-back.
// Order: how many organisations stand between this one and the affected one (1 = a direct link).
function ord(n){let k=0,p=n;while(p&&p.id!=='origin'){if(p.kind==='org')k++;p=G.nodes.get(p.parent)}return p?k:0}
// Scenario (modelled, stated on the page): a disruption of 24 hours reaches first-order links, 7 days
// up to second order, 30 days every order found. Confirmed links never change; only "reached" does.
G.scenario=2;
const SCEN={1:['24 hours','best case','first-order links only'],2:['7 days','baseline','up to second-order links'],99:['30 days','worst case','every order found']};
function inReach(n){return !n||n.kind!=='org'||ord(n)<=G.scenario}
// Revenue at stake: the company's last reported annual revenue (ASX key statistics) spread over the
// scenario's days. It is the most that could be lost if every sale stopped for that long: an upper
// bound with one stated assumption, not an estimate of the actual loss.
const SDAYS={1:1,2:7,99:30};
function atStake(m){return m&&m.revenue_aud?m.revenue_aud*SDAYS[G.scenario]/365:null}
// Look-back: a link is known from the date of the document it was found in. At a past date only what
// had been published by then is shown; an undated link counts as not yet known.
function nodeDate(n){if(n.kind==='origin')return '0000';const ds=[n.ev&&n.ev.date].concat(G.edges.filter(e=>e.to===n.id).map(e=>e.ev&&e.ev.date)).filter(d=>/^\d{4}-\d{2}/.test(d||''));return ds.sort()[0]||null}
function known(n){if(!G.asof||n.kind==='hub'||n.kind==='origin')return true;if(n.kind!=='org')return true;const d=nodeDate(n);return !!d&&d.slice(0,10)<=G.asof}
let ASOF=[];
function asofRange(){const el=$('m-asof');if(!el)return;
  const ds=[...new Set([...G.nodes.values()].filter(n=>n.kind==='org').map(nodeDate).filter(Boolean).map(d=>d.slice(0,10)))].sort();
  if(G.when&&!ds.includes(G.when))ds.push(G.when),ds.sort();
  if(ds.join()===ASOF.join())return;ASOF=ds;const atEnd=+el.value>=+el.max;el.max=ds.length;if(atEnd||!G.asof)el.value=ds.length;asofLabel()}
function asofLabel(){const el=$('m-asof'),i=+el.value;G.asof=i>=ASOF.length?null:ASOF[i];
  $('m-asof-v').textContent=G.asof?G.asof+(G.asof===G.when?' (incident)':''):'today'}
document.addEventListener('input',ev=>{if(ev.target.id==='m-asof'){asofLabel();scheduleMap()}});
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-sc]');if(!b)return;G.scenario=+b.dataset.sc;
  document.querySelectorAll('[data-sc]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));scheduleMap()});
const bn=v=>v>=1e9?`A$${(v/1e9).toFixed(1)} bn`:`A$${(v/1e6).toFixed(0)} m`;
const pc=v=>v==null?'':`<span class="${v<0?'neg':'pos'}">${v>0?'+':''}${v.toFixed(2)}%</span>`;
function renderReach(orgs){const el=$('m-reach');if(!el)return;
  const o=orgs.filter(n=>n.kind==='org'),by={};o.forEach(n=>{const k=ord(n);by[k]=(by[k]||0)+1});
  const r=o.filter(inReach),listed=r.filter(n=>n.money&&n.money.market_cap_aud),cap=listed.reduce((a,n)=>a+n.money.market_cap_aud,0);
  const inds=new Set(listed.map(n=>n.money.industry).filter(Boolean)),[d,c,rule]=SCEN[G.scenario];
  el.innerHTML=`<b>${d} · ${c}.</b> Modelled reach, ${rule}: <b>${r.length}</b> of ${o.length} organisations found`+
    (Object.keys(by).length?` (${Object.keys(by).sort((a,b)=>a-b).map(k=>`order ${k}: ${by[k]}`).join(', ')})`:'')+
    (listed.length?`; <b>${listed.length}</b> listed on the ASX in reach, ${bn(cap)} market value across ${inds.size} industr${inds.size===1?'y':'ies'}`:'')+
    (()=>{const o0=orgs.find(n=>n.kind==='origin'),s0=atStake(o0&&o0.money),rv=listed.filter(n=>n.money.revenue_aud),sr=rv.reduce((a,n)=>a+atStake(n.money),0);
      return (s0?`; <b>${bn(s0)}</b> of ${esc(o0.label)}'s revenue falls in the ${d} window (modelled upper bound)`:'')+
        (rv.length?`; ${bn(sr)} revenue of ${rv.length} listed compan${rv.length===1?'y':'ies'} in reach over the same window (exposure, not a loss)`:'')})()+
    `. <span class="muted">The scenario is an assumption (a longer disruption travels further down the chain). Confirmed links stay as found; only which ones count as reached changes.${G.asof?` Showing only links published by ${esc(G.asof)}; undated links are hidden.`:''}</span>`}
function renderMoney(orgs){const el=$('m-money');if(!el)return;
  const seen=new Set(),L=orgs.filter(n=>n.money&&n.money.asx_code&&!seen.has(n.money.asx_code)&&seen.add(n.money.asx_code)).sort((a,b)=>(b.kind==='origin')-(a.kind==='origin')||(b.money.market_cap_aud||0)-(a.money.market_cap_aud||0));
  if(!L.length){el.innerHTML=MQ.length||M.active?'Checking which organisations are listed…':'No listed company found yet.';return}
  el.innerHTML=`<ul class="money">${L.map(n=>{const m=n.money;return `<li><button type="button" data-id="${esc(n.id)}">${esc(n.label)}</button> <span class="muted">${esc(m.asx_code)} · ${esc(m.industry||'')}</span><br>`+
    `${m.market_cap_aud?bn(m.market_cap_aud)+' market value':''}${m.revenue_aud?` · ${bn(m.revenue_aud)} revenue (${esc(m.revenue_period||'')}${m.revenue_reported_after_date?', reported after the incident':''}), <span class="chip warn">modelled</span> up to ${bn(atStake(m))} at stake over ${SCEN[G.scenario][0]}`:''}${m.move_pct!=null?` · from ${esc(m.base_date)}: ${pc(m.day_pct)} on the day, ${pc(m.move_pct)} after ${m.trading_days} trading days${m.relative_pct!=null?` (${m.relative_pct>0?'+':''}${m.relative_pct.toFixed(2)} pts vs ASX 200)`:''}`:''}`+
    `${inReach(n)?'':' <span class="muted">(outside this scenario)</span>'}</li>`}).join('')}</ul>`+
    `<p class="muted" style="font-size:12.5px">ASX directory, ASX key statistics (reported annual revenue) and Yahoo daily closes, via asx-share-price /reaction. Revenue at stake is reported annual revenue × the scenario's days ÷ 365: the most that could be lost if every sale stopped, not a measured loss. In replay, revenue is the last year that ended before the incident where one is on file. A share move is a market fact, not its cause; a fall at one company is never shown as a gain at another.</p>`}
// Money: is each organisation listed on the ASX, how large is it, and how did its shares move from
// the incident date? Asked of asx-share-price /reaction directly (no Telegraph intent covers it), four at a time.
const MQ=[],M={active:0};
function qMoney(n){if(n.moneyAsked)return;n.moneyAsked=true;MQ.push(n);pumpMoney()}
function pumpMoney(){while(M.active<4&&MQ.length){const n=MQ.shift();M.active++;
  const q=G.when?`Is ${n.label} listed on the ASX, and how did its shares move after ${G.when}?`:`Is ${n.label} listed on the ASX, and how large is it?`;
  const li=logQ(q,'asx-share-price · /reaction (AdversarialEval), asked directly: no Telegraph intent covers it','wait','asking…'),t0=performance.now();
  ask('asx-share-price','/reaction',{company:n.label,...(G.when?{date:G.when,days:10}:{})}).then(r=>{const b=r.body||{};
    if(b.asx_code&&!n.addr&&b.head_office){n.addr=b.head_office;n.loc=locate(b.head_office,'Australia');n.facts.push(`Head office given to the ASX: ${esc(b.head_office)}`)}
    if(b.asx_code&&FP.index&&FP.index[b.asx_code]&&FP.index[b.asx_code].total>0){n.sites=b.asx_code;if(!FP.code||n.kind==='origin')showSites(b.asx_code)}
    if(b.asx_code){n.money=b;n.facts.push(`Listed on the ASX as <strong>${esc(b.asx_code)}</strong> (${esc(b.company||'')}), ${esc(b.industry||'')}${b.market_cap_aud?`, ${bn(b.market_cap_aud)} market value`:''}${b.move_pct!=null?`; ${esc(b.answer)}`:''}`);
      setLog(li,'ok',`${Math.round(performance.now()-t0)} ms · ${b.asx_code}`)}else setLog(li,'skip','not listed')}).catch(e=>setLog(li,'bad',String(e)))
   .finally(()=>{M.active--;scheduleMap();pumpMoney()})}
  if(!M.active&&!MQ.length&&G.active===0)locateRest()}
// Where is it? Organisations whose register question did not fit in the Telegraph budget are looked
// up directly in GLEIF (company-register-check), only for the registered office, and labelled so.
let LOC=0;
function locateRest(){const todo=[...G.nodes.values()].filter(n=>n.kind==='org'&&!n.addr&&!n.located&&!ASKED.has('reg:'+n.id));
  const q=todo.slice(0,40);q.forEach(n=>n.located=true);const one=()=>{const n=q.shift();if(!n)return Promise.resolve();LOC++;const juris=n.country||'Australia';
    const li=logQ(`Where is ${n.label} registered? (${juris})`,'company-register-check (GLEIF), asked directly for the map: outside the Telegraph question budget','wait','asking…');
    ask('company-register-check','/company',{company:n.label,jurisdiction:juris}).then(r=>{const b=r.body||{};
      if(r.ok&&b.registered_address&&!foreignAnswer(b,juris)){n.addr=b.registered_address;n.loc=locate(b.registered_address,b.jurisdiction||juris);
        n.facts.push(`Registered office: ${esc(b.registered_address)} <span class="muted">(GLEIF, asked directly for the map${b.legal_name?`: ${esc(b.legal_name)}`:''})</span>`);setLog(li,'ok',(n.loc&&n.loc.label)||'found')}
      else return hqLocate(n,juris).then(ok=>setLog(li,ok?'ok':'skip',ok?(n.loc.label||('abroad: '+n.loc.abroad)):'not found'))}).catch(e=>setLog(li,'bad',String(e))).finally(()=>scheduleMap()).then(one)};
  LOCRUN++;Promise.all([0,1,2,3].map(()=>one())).finally(()=>{LOCRUN--;if(!LOCRUN)placeRest()})}
let LOCRUN=0;
// Last resort for the map: the headquarters city Wikidata gives (company-register-check /headquarters,
// asked directly). It places government bodies and companies without an LEI, labelled as a headquarters
// city from Wikidata, never as a registered office.
function hqLocate(n,juris){return ask('company-register-check','/headquarters',{company:n.label,jurisdiction:juris||'Australia'}).then(r=>{const b=r.body||{};
  if(!r.ok||b.lat==null){n.hqErr=/failed|refused|HTTP|rate limit|non-JSON|budget/i.test(String(b.reason||''));return false}
  const inAU=b.country_code==='AU'&&b.lat<-9&&b.lat>-44&&b.lon>112&&b.lon<154;
  n.loc=inAU?{lat:b.lat,lon:b.lon,label:`${b.headquarters} (headquarters)`,precision:'city'}:{abroad:b.country_code||'??'};
  n.addr=n.addr||`${b.headquarters}${b.country_code?', '+b.country_code:''}`;
  n.facts.push(`Headquarters: ${esc(b.headquarters)}${b.country_code?` (${esc(b.country_code)})`:''} <span class="muted">(Wikidata ${esc(b.wikidata||'')}, asked directly for the map; a headquarters city, not a registered office)</span>`);
  return true}).catch(()=>false)}
// After every question has finished, anything still off the map gets the headquarters lookup.
let HQDONE=false;
function placeRest(){if(HQDONE)return;HQDONE=true;const q=[...G.nodes.values()].filter(n=>n.kind==='org'&&!n.loc&&!n.hqTried).slice(0,30);
  const one=()=>{const n=q.shift();if(!n)return Promise.resolve();n.hqTried=true;
    const li=logQ(`Where is ${n.label} headquartered?`,'company-register-check /headquarters (Wikidata), asked directly for the map: no register address was found','wait','asking…');
    return hqLocate(n,n.country).then(ok=>setLog(li,ok?'ok':'skip',ok?(n.loc.label||('abroad: '+n.loc.abroad)):(n.hqErr?'lookup failed':'not found'))).finally(()=>scheduleMap()).then(one)};
  for(let i=0;i<2;i++)one()}

// ---- Watching now: what the scheduled watcher (tools/cascade_watch.py) found, and what changed
// since this browser's last visit. Read from the static feed the watcher publishes.
(async()=>{const box=$('w-list');if(!box)return;
  try{const [w,f]=await Promise.all(['watch.json','feed.json'].map(x=>fetch('/data/cascade/'+x,{cache:'no-store'}).then(r=>r.json())));
    const last=localStorage.getItem('cascade-seen')||'',fresh=(f.changes||[]).filter(c=>c.at>last);
    $('w-upd').textContent=`Checked ${String(w.updated).replace('T',' ').slice(0,16)} UTC · ${w.incidents.length} incidents watched`;
    $('w-new').innerHTML=last?(fresh.length?`<b>${fresh.length} change${fresh.length===1?'':'s'} since your last visit:</b><ul>${fresh.slice(0,8).map(c=>`<li><span class="chip ${c.type==='new_incident'?'bad':'ok'}">${esc(c.type.replace('_',' '))}</span> ${esc(c.text)}</li>`).join('')}</ul>`:'Nothing new since your last visit.'):'';
    box.innerHTML=w.incidents.slice(0,8).map(i=>{const r=i.reaction||{},u=safeUrl(i.url),meta=[];
      if(i.updates&&i.updates.length>1)meta.push(`${i.updates.length} updates`);
      if(r.relative_pct!=null)meta.push(`shares ${pc(r.relative_pct).replace('%','')} pts vs ASX 200 over ${r.trading_days} day${r.trading_days===1?'':'s'}`);
      return `<li><div class="wh"><b>${esc(i.company)}</b><span class="muted">${esc(i.code)} · ${esc(i.date)}</span></div>`+
      `<div class="whl">${u?`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(i.headline)}</a>`:esc(i.headline)}</div>`+
      (meta.length?`<div class="wm">${meta.join(' · ')}</div>`:'')+
      `<div><button type="button" class="ex" data-w="${esc(JSON.stringify({org:i.company,when:i.date}))}">Investigate</button></div></li>`}).join('');
    box.querySelectorAll('[data-w]').forEach(b=>b.onclick=()=>{const x=JSON.parse(b.dataset.w);show('org');$('org').value=x.org;$('dom').value='';$('per').value='last 24 months';$('cty').value='Australia';$('me').value='';$('when').value=x.when;runOrg();$('g-wrap').scrollIntoView({behavior:'smooth'})});
    localStorage.setItem('cascade-seen',w.updated);
  }catch(e){$('w-upd').textContent='The watch feed could not be read.'}})();

// ---- Where it operates: the affected company's sites in Australia, from OpenStreetMap (built by
// tools/build_sites.py into /data/sites/<CODE>.json). States are shaded by their share of the sites.
// A site is where exposure is, not a measured impact.
const FP={index:null,code:null,data:null,cache:{}};
function mapK(){const w=($('m-svg')&&$('m-svg').clientWidth)||1000;return Math.max(1,Math.min(2.6,640/w))}
let MK=0;addEventListener('resize',()=>{const k=mapK();if(Math.abs(k-MK)>.15){MK=k;drawSites();scheduleMap()}});
fetch('/data/sites/index.json').then(r=>r.json()).then(j=>{FP.index=j.companies||{};G.nodes.forEach(n=>{if(n.money&&FP.index[n.money.asx_code]&&FP.index[n.money.asx_code].total>0){n.sites=n.money.asx_code;if(!FP.code)showSites(n.sites)}})}).catch(()=>{FP.index={}});
async function showSites(code){FP.code=code;
  try{FP.data=FP.cache[code]||(FP.cache[code]=await fetch(`/data/sites/${code}.json`).then(r=>r.json()))}catch(e){FP.data=null}
  if(FP.code===code){drawSites();scheduleMap()}}
function drawSites(){const g=$('m-sites'),st=$('m-states');if(!g||!st)return;mapStates();
  const paths=[...st.querySelectorAll('path.st')],d=FP.data;
  paths.forEach(p=>{p.classList.remove('sh');p.style.fill='';p.removeAttribute('data-share')});
  if(!d||!d.sites||!d.sites.length){g.innerHTML='';FP.by=null;return}
  const by=new Array(paths.length).fill(0),pt=$('m-svg').createSVGPoint(),q=(2.6*Math.min(mapK(),1.8)).toFixed(1);let dots='';
  d.sites.forEach(([la,lo])=>{const [x,y]=MP(la,lo);dots+=`M${x.toFixed(1)} ${y.toFixed(1)}h${q}v${q}h-${q}z`;pt.x=x;pt.y=y;
    const i=paths.findIndex(p=>p.isPointInFill(pt));if(i>=0)by[i]++});
  const tot=by.reduce((a,b)=>a+b,0)||1,mx=Math.max(...by)||1;
  paths.forEach((p,i)=>{if(by[i]){p.classList.add('sh');p.style.fill=`rgba(232,85,39,${(.08+.42*by[i]/mx).toFixed(3)})`;
    p.querySelector('title').textContent=`${AU_MAP.states[i].name}: ${by[i]} of ${d.total} mapped sites of ${d.company} (${Math.round(100*by[i]/tot)}%)`}});
  g.innerHTML=`<path class="sites" d="${dots}"/>`;const SC={CT:'ACT',NS:'NSW',NT:'NT',QL:'QLD',SA:'SA',TS:'TAS',VI:'VIC',WA:'WA'};FP.by=AU_MAP.states.map((s,i)=>[SC[s.code]||s.code,s.name,by[i]]).filter(x=>x[2]).sort((a,b)=>b[2]-a[2])}
function renderFoot(orgs){const el=$('m-foot');if(!el)return;
  const L=orgs.filter(n=>n.sites);const seen=new Set(),U=L.filter(n=>!seen.has(n.sites)&&seen.add(n.sites));
  if(!U.length){el.innerHTML=FP.index&&Object.keys(FP.index).length?'No listed company in this cascade has mapped sites yet.':'Loading site data…';return}
  const d=FP.data,tot=(FP.by||[]).reduce((a,x)=>a+x[2],0)||1;
  el.innerHTML=`<div class="fpick">${U.map(n=>`<button type="button" data-site="${esc(n.sites)}" aria-pressed="${n.sites===FP.code}">${esc(n.label)} (${FP.index[n.sites].total})</button>`).join('')}</div>`+
    (d&&d.code===FP.code?`<p style="margin:0 0 6px"><b>${esc(d.company)}</b>: ${d.total.toLocaleString()} mapped sites in Australia${d.brands.length?` (${d.brands.slice(0,4).map(b=>`${esc(b)} ${d.counts[b]}`).join(', ')}${d.brands.length>4?', …':''})`:''}.</p>`+
      (FP.by||[]).map(([c,nm,v])=>`<div class="fbar"><span>${esc(c)}</span><i style="width:${(100*v/tot).toFixed(1)}%" title="${esc(nm)}"></i><span>${Math.round(100*v/tot)}%</span></div>`).join('')+
      `<p class="muted" style="font-size:12.5px;margin-top:6px">Sites © OpenStreetMap contributors (ODbL), read ${esc(String(d.osm_base||d.read_at).slice(0,10))}; brands from Wikidata. Where its sites are is where a disruption's exposure falls: not a measured impact, and volunteer mapping varies by region.</p>`:'');
  el.querySelectorAll('[data-site]').forEach(b=>b.onclick=()=>showSites(b.dataset.site))}

// ---- Track record: the backtest of the base-rate forecasts on past ASX cyber disclosures
// (tools/cascade_history.py) and the live forecasts the watcher logs before outcomes are known.
(async()=>{const el=$('w-score');if(!el)return;
  const get=x=>fetch('/data/cascade/'+x,{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null);
  const [h,p]=await Promise.all([get('history.json'),get('predictions.json')]);
  if(!h&&!p){el.textContent='No forecasts yet.';return}
  const sc=h&&h.scores||{},Q={underperform:'Shares fall more than 2 points vs the ASX 200 within 5 trading days',follow_up:'Another cyber announcement within 30 days'};
  const pctx=v=>v==null?'–':Math.round(v*100)+'%',b=v=>v==null?'–':v.toFixed(3);
  let html='';
  if(h)html+=`<p style="margin:4px 0">Backtest on <b>${h.incidents.length}</b> cyber disclosures by ${h.companies_read} large ASX companies since ${h.since}. Each forecast uses only the incidents disclosed before it. Lower Brier is better; a coin flip scores 0.250.</p>`+
    `<div class="tscroll"><table class="stab"><thead><tr><th>Question</th><th>Resolved</th><th>Happened</th><th>Brier</th><th>vs coin flip</th><th>Forecast now</th></tr></thead><tbody>`+
    Object.keys(Q).map(q=>{const s=sc[q]||{};return `<tr><td data-label="Question">${esc(Q[q])}</td><td class="n" data-label="Resolved">${s.resolved??'–'}</td><td class="n" data-label="Happened">${s.resolved?Math.round(100*s.yes/s.resolved)+'%':'–'}</td><td class="n" data-label="Brier (coin flip 0.250)">${b(s.brier)}</td><td class="n" data-label="Better than a coin flip by">${s.skill_vs_coin==null?'–':(s.skill_vs_coin>0?'+':'')+Math.round(100*s.skill_vs_coin)+'%'}</td><td class="n" data-label="Forecast now">${pctx(s.next_forecast)}</td></tr>`}).join('')+`</tbody></table></div>`;
  const L=(p&&p.predictions)||[];
  if(L.length){const ps=p.scores||{};html+=`<p style="margin:10px 0 4px"><b>Live forecasts</b>: ${ps.open||0} open, ${ps.resolved||0} resolved${ps.brier!=null?`, Brier ${b(ps.brier)}`:''}. Each was committed to the repository by the scheduled job before its outcome, so the git history shows it came first.</p>`+
    `<div class="tscroll"><table class="stab"><thead><tr><th>Incident</th><th>Question</th><th>Forecast</th><th>Logged</th><th>Outcome</th></tr></thead><tbody>`+
    L.slice().reverse().slice(0,12).map(x=>`<tr><td data-label="Incident">${esc(x.company)} <span class="muted">${esc(x.code)} · ${esc(x.date)}</span></td><td data-label="Question">${esc(Q[x.question]||x.question)}</td><td class="n" data-label="Forecast">${pctx(x.p)}</td><td class="n" data-label="Logged">${esc(String(x.made_at).slice(0,10))}${x.days_known_at_logging?` <span class="muted">(${x.days_known_at_logging} of 5 days closed)</span>`:''}</td><td class="n" data-label="Outcome">${x.outcome==null?'open':(x.outcome?'yes':'no')+` · Brier ${b(x.brier)}`}</td></tr>`).join('')+`</tbody></table></div>`}
  html+=`<p class="muted" style="font-size:12.5px">The forecast is a base rate that learns in time order, (1 + yes) / (2 + n): simple on purpose, so its score is easy to check. <a href="/data/cascade/history.json">Backtest data</a> · <a href="/data/cascade/predictions.json">forecast log</a>. ${h?esc((h.limits||[])[0]||''):''}</p>`;
  el.innerHTML=html;el.classList.remove('muted')})();
})();
