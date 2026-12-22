#!/usr/bin/env python3
"""Write site/register-intent.html: a page the owner opens in her own wallet's browser to register
a new intent with registerIntent (permissionless; it must extend a registered prefix). Nothing is
signed here; the page asks the wallet to sign.

    python3 tools/make_intent_page.py intents/stock_price_asx_equity.json

The calldata is computed here with eth_abi from the spec file and embedded, so the browser does
no ABI encoding. Steps on the page, each a wallet prompt: switch to Sepolia; mint and approve the
registration bond if short (read live from registerIntentUsd); check registerIntent with eth_call
(no prompt), then send it. Within 7 days, retireIntent(name) takes it back and releases the bond.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from eth_abi import encode
from eth_utils import keccak

ROOT = Path(__file__).resolve().parent.parent
DIAMOND = "0x72a70e949362670Bf8bceAd24eFC5b8f950aa08b"
BOND_TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
SPEC_T = "(uint8,uint32,uint64,string[],string,string,string,string,string)"
SIG = f"registerIntent(string,string,{SPEC_T})"


def sel(s: str) -> str:
    return "0x" + keccak(text=s)[:4].hex()


def calldata(d: dict) -> str:
    s = d["spec"]
    spec = (s["comparatorCode"], s["toleranceBps"], s["scale"], s["questionKeys"], s["questionTemplate"],
            s["label"], s["fusion"], s["responseFormat"], s["truthParams"])
    return sel(SIG) + encode(["string", "string", SPEC_T], [d["intent"], d["description"], spec]).hex()


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Register Intent</title>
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
<h1>Register the __INTENT__ intent</h1>
<p class="mut">Open this page in your wallet's browser. Each step asks your wallet to approve it; nothing is signed anywhere else. Network: Sepolia testnet. Bond: __BOND__ test USDC, held while the intent exists; you can take the intent back within 7 days.</p>
<dl>
<dt>Intent</dt><dd><code>__INTENT__</code></dd>
<dt>Family</dt><dd>__PREFIX__ (scored by the node's built-in checker)</dd>
<dt>Question</dt><dd>__TEMPLATE__</dd>
<dt>Asked for</dt><dd>__KEYS__</dd>
<dt>Scored field</dt><dd><code>__FIELD__</code>, within __TOL__ of the reference</dd>
<dt>Description</dt><dd class="mut">__DESC__</dd>
</dl>
<button id="go">1. Connect wallet</button>
<button id="bond" disabled>2. Check the bond (approve only if needed)</button>
<button id="reg" disabled>3. Check, then register the intent</button>
<div id="log"></div>
<script>
const C=__CONF__;
const $=id=>document.getElementById(id), log=(t,c)=>{const d=document.createElement('div');d.textContent=t;if(c)d.className=c;$('log').appendChild(d)};
const logTx=(t,h)=>{const d=document.createElement('div');d.append(t+' ');const l=document.createElement('a');l.href='https://sepolia.etherscan.io/tx/'+h;l.target='_blank';l.rel='noopener';l.textContent=h.slice(0,10)+'…'+h.slice(-6)+' (open)';d.append(l);$('log').appendChild(d)};
const eth=window.ethereum;let me;
const pad=h=>h.replace(/^0x/,'').toLowerCase().padStart(64,'0'), num=n=>BigInt(n).toString(16);
async function rpc(method,params){return eth.request({method,params})}
async function call(to,data){return rpc('eth_call',[{from:me,to,data},'latest'])}
async function waitTx(h){for(let i=0;i<120;i++){const r=await rpc('eth_getTransactionReceipt',[h]);if(r)return r;await new Promise(s=>setTimeout(s,3000))}throw new Error('no receipt yet for '+h)}
async function send(to,data,label,gas){log(label+': waiting for your wallet...');const tx={from:me,to,data};if(gas)tx.gas=gas;const h=await rpc('eth_sendTransaction',[tx]);logTx(label+' sent',h);const r=await waitTx(h);if(r.status!=='0x1')throw new Error(label+' failed on chain');log(label+' confirmed','ok');return h}
async function bondNeeded(){return BigInt(await call(C.diamond,C.sel.usd))}
$('go').onclick=async()=>{try{
  if(!eth){log('No wallet found in this browser. Open this page inside your wallet app\\'s browser.','bad');return}
  [me]=await rpc('eth_requestAccounts',[]);log('Connected '+me);
  try{await rpc('wallet_switchEthereumChain',[{chainId:'0xaa36a7'}])}catch(e){
    await rpc('wallet_addEthereumChain',[{chainId:'0xaa36a7',chainName:'Sepolia',nativeCurrency:{name:'Sepolia ETH',symbol:'ETH',decimals:18},rpcUrls:['https://ethereum-sepolia-rpc.publicnode.com'],blockExplorerUrls:['https://sepolia.etherscan.io']}])}
  const bal=BigInt(await rpc('eth_getBalance',[me,'latest']));log('Sepolia ETH for gas: '+(Number(bal)/1e18).toFixed(5));
  if(bal===0n)log('You need a little Sepolia ETH for gas first.','bad');
  if(BigInt(await call(C.diamond,C.sel.canon+C.nameArg))!==0n){log(C.intent+' is already registered. Nothing to do.','ok');return}
  $('bond').disabled=false;$('reg').disabled=false;
}catch(e){log(e.message||String(e),'bad')}};
$('bond').onclick=async()=>{try{
  const need=await bondNeeded();log('Bond: '+(Number(need)/1e6)+' test USDC');
  const bal=BigInt(await call(C.token,C.sel.bal+pad(me)));
  if(bal<need)await send(C.token,C.sel.mint+pad(me)+pad(num(need-bal)),'Mint test USDC');
  else log('You already hold it','ok');
  const al=BigInt(await call(C.token,C.sel.allow+pad(me)+pad(C.diamond)));
  if(al<need)await send(C.token,C.sel.approve+pad(C.diamond)+pad(num(need)),'Approve bond');
  else log('Already approved, no transaction needed','ok');
}catch(e){log(e.message||String(e),'bad')}};
$('reg').onclick=async()=>{try{
  log('Checking the registration first (no transaction)...');
  try{await call(C.diamond,C.data);log('Check passed','ok')}
  catch(e){log('Check failed, nothing sent: '+(e.data&&e.data.message||e.message||e),'bad');return}
  const h=await send(C.diamond,C.data,'Register intent',C.gas);
  log('Done. Send this transaction hash to Claude: '+h,'ok');
}catch(e){log(e.message||String(e),'bad')}};
</script></main></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", help="intents/<name>.json")
    ap.add_argument("--out", default=str(ROOT / "site" / "register-intent.html"))
    a = ap.parse_args()
    d = json.loads(Path(a.spec).read_text())
    s = d["spec"]
    field = json.loads(s["responseFormat"])["fields"][0]["name"] if s["responseFormat"] else "-"
    name_arg = encode(["string"], [d["intent"]]).hex()
    conf = {
        "intent": d["intent"], "diamond": DIAMOND, "token": BOND_TOKEN, "data": calldata(d),
        "gas": hex(7_000_000),  # 5.46M on a Sepolia fork (22 Dec); headroom for wallets that underestimate
        "nameArg": name_arg,
        "sel": {"usd": sel("registerIntentUsd()"), "canon": sel("isCanonicalIntent(string)"),
                "mint": sel("mint(address,uint256)"), "approve": sel("approve(address,uint256)"),
                "bal": sel("balanceOf(address)"), "allow": sel("allowance(address,address)")},
    }
    tol = f"{s['toleranceBps'] / 100:g}%" if s["comparatorCode"] == 2 else f"{s['toleranceBps']} bps"
    rep = {
        "__CONF__": json.dumps(conf), "__INTENT__": html.escape(d["intent"]),
        "__PREFIX__": html.escape(d["intent"].rsplit("_", 2)[0]), "__TEMPLATE__": html.escape(s["questionTemplate"]),
        "__KEYS__": html.escape(", ".join(s["questionKeys"])), "__FIELD__": html.escape(field),
        "__TOL__": tol, "__DESC__": html.escape(d["description"]), "__BOND__": "$1",
    }
    out = PAGE
    for k, v in rep.items():
        out = out.replace(k, v)
    Path(a.out).write_text(out)
    print(f"wrote {a.out}  calldata {len(conf['data']) // 2 - 1} bytes, selector {conf['data'][:10]}")


if __name__ == "__main__":
    main()
