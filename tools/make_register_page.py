#!/usr/bin/env python3
"""Write site/register-evaluator.html: a page the owner opens in her own wallet's browser to
register our evaluator adapter. Nothing is signed here; the page asks the wallet to sign.

    python3 tools/make_register_page.py --hash 0x<keccak256> --url <package URL> \
        --runnable <runnable URL> [--intent SECURITY_REVIEW]

The fee address is the connected wallet. Steps on the page, each a wallet prompt:
  1. switch to Sepolia; 2. mint the $5 test-USDC bond if short; 3. approve it to the Diamond;
  4. check registerWasm with eth_call (no prompt), then send it;
  5. with --deregister ID: check deregisterEntity(ID, 2) with eth_call, then send it. Only the wallet
     that registered ID can do this; it retires an evaluator this one replaces and releases its bond.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIAMOND = "0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b"
BOND_TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
BOND = 5_000_000

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Register Evaluator</title>
<style>
:root{--bg:#fafaf7;--fg:#1d1d1b;--mut:#6b6b66;--line:#ddd9cf;--acc:#b8451f;--ok:#2f7d4f;--bad:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ecebe6;--mut:#a3a29b;--line:#38362f;--acc:#e0774f;--ok:#6cc08b;--bad:#f08a80}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
*{box-sizing:border-box}
main{max-width:640px;margin:0 auto;padding:24px 16px;min-width:0}
h1{font-size:1.4rem;margin:0 0 4px}p{margin:8px 0}.mut{color:var(--mut);font-size:.9rem}
code{font-size:.8rem;word-break:break-all;overflow-wrap:anywhere}
button{display:block;width:100%;margin:12px 0;padding:14px;border:0;border-radius:10px;background:var(--acc);color:#fff;font-size:1rem}
button:disabled{opacity:.45}
dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:4px 12px;border:1px solid var(--line);border-radius:10px;padding:12px}
dt{color:var(--mut)}dd{margin:0;min-width:0;overflow-wrap:anywhere}
#log{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;border-top:1px solid var(--line);margin-top:16px;padding-top:12px;font-size:.9rem}
.ok{color:var(--ok)}.bad{color:var(--bad)}
#log a{color:var(--acc)}
@media (max-width:480px){dl{grid-template-columns:minmax(0,1fr);gap:2px}dd{margin-bottom:8px}h1{font-size:1.2rem}}
</style></head><body><main>
<h1>Register the SECURITY_REVIEW evaluator</h1>
<p class="mut">Open this page in your wallet's browser. Each step asks your wallet to approve it; nothing is signed anywhere else. Network: Sepolia testnet. Bond: $5 test USDC, refundable.</p>
<dl>
<dt>Intent</dt><dd>__INTENT__</dd>
<dt>Package hash</dt><dd><code>__HASH__</code></dd><!-- public-constant -->
<dt>Package</dt><dd><code>__URL__</code></dd>
<dt>Runnable</dt><dd><input id="rn" style="width:100%;font-size:.85rem;padding:6px;box-sizing:border-box" placeholder="https://.../runnable" value="__RUNNABLE__"></dd>
<dt>Fee address</dt><dd>your connected wallet</dd>
</dl>
<button id="go">1. Connect wallet</button>
<button id="bond" disabled>2. Get and approve the $5 bond</button>
<button id="reg" disabled>3. Check, then register</button>
__DEREG_BUTTON__
<div id="log"></div>
<script>
const C=__CONF__; /* public-constant: adapter hash */
const q=new URLSearchParams(location.search).get('runnable');if(q)document.addEventListener('DOMContentLoaded',()=>{document.getElementById('rn').value=q});
const $=id=>document.getElementById(id), log=(t,c)=>{const d=document.createElement('div');d.textContent=t;if(c)d.className=c;$('log').appendChild(d)};
const logTx=(t,h)=>{const d=document.createElement('div');d.append(t+' ');const l=document.createElement('a');l.href='https://sepolia.etherscan.io/tx/'+h;l.target='_blank';l.rel='noopener';l.textContent=h.slice(0,10)+'…'+h.slice(-6)+' (open)';d.append(l);$('log').appendChild(d)};
let me=null;
const eth=window.ethereum;
const pad=h=>h.replace(/^0x/,'').toLowerCase().padStart(64,'0');
const num=n=>BigInt(n).toString(16);
async function rpc(method,params){return eth.request({method,params})}
async function call(to,data){return rpc('eth_call',[{from:me,to,data},'latest'])}
async function waitTx(h){for(let i=0;i<120;i++){const r=await rpc('eth_getTransactionReceipt',[h]);if(r)return r;await new Promise(s=>setTimeout(s,3000))}throw new Error('no receipt yet for '+h)}
async function send(to,data,label){log(label+': waiting for your wallet...');const h=await rpc('eth_sendTransaction',[{from:me,to,data}]);logTx(label+' sent',h);const r=await waitTx(h);if(r.status!=='0x1')throw new Error(label+' failed on chain');log(label+' confirmed','ok');return h}
function regData(){
  C.runnable=$('rn').value.trim();if(!/^https:\\/\\/[^\\s]+$/.test(C.runnable))throw new Error('Paste the runnable URL (https://...) first');
  // registerWasm(bytes32,string,string,address,string): head of 5 words, then three strings.
  const enc=s=>{const b=new TextEncoder().encode(s);let hex=[...b].map(x=>x.toString(16).padStart(2,'0')).join('');return pad(num(b.length))+hex.padEnd(Math.ceil(hex.length/64)*64,'0')};
  const parts=[enc(C.url),enc(C.intent),enc(C.runnable)];
  let off=5*32,head=[pad(C.hash)];const tails=[];
  const offs=parts.map(p=>{const o=off;off+=p.length/2;return o});
  head.push(pad(num(offs[0])),pad(num(offs[1])),pad(me),pad(num(offs[2])));
  return C.sel.reg+head.join('')+parts.join('');
}
$('go').onclick=async()=>{try{
  if(!eth){log('No wallet found in this browser. Open this page inside your wallet app\\'s browser.','bad');return}
  [me]=await rpc('eth_requestAccounts',[]);log('Connected '+me);
  try{await rpc('wallet_switchEthereumChain',[{chainId:'0xaa36a7'}])}catch(e){
    await rpc('wallet_addEthereumChain',[{chainId:'0xaa36a7',chainName:'Sepolia',nativeCurrency:{name:'Sepolia ETH',symbol:'ETH',decimals:18},rpcUrls:['https://ethereum-sepolia-rpc.publicnode.com'],blockExplorerUrls:['https://sepolia.etherscan.io']}])}
  const bal=BigInt(await rpc('eth_getBalance',[me,'latest']));log('Sepolia ETH for gas: '+(Number(bal)/1e18).toFixed(5));
  if(bal===0n)log('You need a little Sepolia ETH for gas first.','bad');
  $('bond').disabled=false;$('reg').disabled=false;if($('dereg'))$('dereg').disabled=false;
}catch(e){log(e.message||String(e),'bad')}};
$('bond').onclick=async()=>{try{
  const bal=BigInt(await call(C.token,C.sel.bal+pad(me)));
  if(bal<BigInt(C.bond))await send(C.token,C.sel.mint+pad(me)+pad(num(BigInt(C.bond)-bal)),'Mint test USDC');
  else log('You already hold the bond','ok');
  const al=BigInt(await call(C.token,C.sel.allow+pad(me)+pad(C.diamond)));
  if(al<BigInt(C.bond))await send(C.token,C.sel.approve+pad(C.diamond)+pad(num(C.bond)),'Approve bond');
  else log('Bond already approved','ok');
}catch(e){log(e.message||String(e),'bad')}};
$('reg').onclick=async()=>{try{
  const data=regData();
  log('Checking the registration first (no transaction)...');
  try{const r=await call(C.diamond,data);log('Check passed: registration id would be '+BigInt(r),'ok')}
  catch(e){log('Check failed, nothing sent: '+(e.data&&e.data.message||e.message||e),'bad');return}
  const h=await send(C.diamond,data,'Register');
  log('Done. Send this transaction hash to Claude: '+h,'ok');
}catch(e){log(e.message||String(e),'bad')}};
if($('dereg'))$('dereg').onclick=async()=>{try{
  const data=C.sel.dereg+pad(num(C.dereg))+pad(num(2));
  log('Checking the removal of evaluator '+C.dereg+' first (no transaction)...');
  try{await call(C.diamond,data);log('Check passed','ok')}
  catch(e){log('Check failed, nothing sent: '+(e.data&&e.data.message||e.message||e),'bad');return}
  const h=await send(C.diamond,data,'Remove evaluator '+C.dereg);
  log('Done. Send this transaction hash to Claude: '+h,'ok');
}catch(e){log(e.message||String(e),'bad')}};
</script></main></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hash", required=True)
    ap.add_argument("--url", required=True)
    ap.add_argument("--runnable", default="")
    ap.add_argument("--intent", default="SECURITY_REVIEW")
    ap.add_argument("--deregister", type=int, default=0,
                    help="registration id of an evaluator of ours that this one replaces (adds step 4)")
    a = ap.parse_args()
    from eth_utils import keccak
    sel = lambda s: "0x" + keccak(text=s)[:4].hex()
    conf = {
        "hash": a.hash, "url": a.url, "runnable": a.runnable, "intent": a.intent,
        "diamond": DIAMOND, "token": BOND_TOKEN, "bond": BOND,
        "sel": {
            "reg": sel("registerWasm(bytes32,string,string,address,string)"),
            "mint": sel("mint(address,uint256)"), "approve": sel("approve(address,uint256)"),
            "bal": sel("balanceOf(address)"), "allow": sel("allowance(address,address)"),
            "dereg": sel("deregisterEntity(uint256,uint8)"),
        },
        "dereg": a.deregister,
    }
    button = (f'<button id="dereg" disabled>4. Remove the old evaluator {a.deregister} (after step 3 is '
              f'confirmed)</button>' if a.deregister else "")
    html = (PAGE.replace("__CONF__", json.dumps(conf)).replace("__INTENT__", a.intent)
            .replace("__HASH__", a.hash).replace("__URL__", a.url).replace("__RUNNABLE__", a.runnable)
            .replace("__DEREG_BUTTON__", button).replace("Register the SECURITY_REVIEW evaluator",
                                                         f"Register the {a.intent} evaluator"))
    out = ROOT / "site" / "register-evaluator.html"
    out.write_text(html)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
