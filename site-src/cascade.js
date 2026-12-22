// Telegraph Cascade page: asks our live Miners (same origin, /p/<slug>/<endpoint>) and shows their answers.
(()=>{
const BASE='/p/';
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

function card(host,key,title,miner){
  const d=document.createElement('article');d.className='card';d.id='card-'+key;
  d.innerHTML=`<h3>${esc(title)}<span class="chip wait">asking…</span></h3><div class="meta">${esc(miner)}</div>`;
  host.appendChild(d);return d;
}

// Status from the Miner's own fields: verified true = checked against the source; anything else is shown as not settled.
function chip(res,good){
  if(!res.ok)return ['bad','no answer'];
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
    `<details><summary>Raw answer · ${res.ms} ms · HTTP ${res.status}</summary><pre>${esc(JSON.stringify({request:res.request,endpoint:res.url,response:b},null,1))}</pre></details>`);
}

const list=(xs,n=8)=>xs.slice(0,n).map(esc).join('; ')+(xs.length>n?`; and ${xs.length-n} more`:'');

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
  await Promise.all(jobs);$('go-org').disabled=false;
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
$('f-org').onsubmit=runOrg;$('f-fp').onsubmit=runFp;$('f-cve').onsubmit=runCve;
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
