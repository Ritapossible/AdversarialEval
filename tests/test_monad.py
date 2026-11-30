#!/usr/bin/env python3
"""Offline tests for the Monad gateway (verify/monad.py, site/api/monad.py): no network, no payments.

    python tests/test_monad.py
"""
import base64
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_guard import Src, answer  # noqa: E402
from verify.guard import Budget  # noqa: E402
from verify.monad import PAY_TO, PRICE, Nonces, b64json, handle, requirements  # noqa: E402

URL = "https://example.test/api/monad"


def payment(nonce="0x" + "1" * 64, **over):
    p = {"x402Version": 2, "accepted": requirements(URL),
         "payload": {"signature": "0x" + "2" * 130,
                     "authorization": {"from": "0x" + "3" * 40, "to": PAY_TO, "value": PRICE,
                                       "validAfter": "0", "validBefore": "9999999999", "nonce": nonce}}}
    p.update(over)
    return b64json(p)


class Fac:
    def __init__(self, valid=True, settles=True):
        self.valid, self.settles, self.calls = valid, settles, []

    def __call__(self, path, payment, req):
        self.calls.append(path)
        if path == "verify":
            return {"isValid": self.valid, "payer": "0x" + "3" * 40, "invalidReason": None if self.valid else "invalid_signature"}
        return {"success": self.settles, "transaction": "0x" + "9" * 64, "network": "eip155:10143",
                "errorReason": None if self.settles else "insufficient_funds"}


def run(target, header, ask, fac=None, nonces=None, budget=None):
    fac = fac or Fac()
    s, body, h = handle(json.dumps({"target": target}).encode(), header, URL, Src(), budget or Budget(1.0),
                        nonces or Nonces(), "k", fac=fac, ask=ask)
    return s, body, h, fac


VULN = answer("Insecure", 1, ["GHSA-xvch-5gv4-984h"])


class Gateway(unittest.TestCase):
    def test_402_without_payment_and_nothing_bought(self):
        bought = []
        s, body, h, fac = run("pkg:npm/minimist@1.2.5", None, lambda t, k: bought.append(t))
        self.assertEqual(s, 402)
        pr = json.loads(base64.b64decode(h["PAYMENT-REQUIRED"]))
        self.assertEqual(pr["accepts"][0]["network"], "eip155:10143")
        self.assertEqual(pr["accepts"][0]["amount"], "20000")
        self.assertEqual((bought, fac.calls), ([], []))

    def test_verified_answer_is_settled(self):
        s, body, h, fac = run("pkg:npm/minimist@1.2.5", payment(), VULN)
        self.assertEqual((s, body["decision"], body["charged"]), (200, "BLOCK", True))
        self.assertEqual(fac.calls, ["verify", "settle"])
        self.assertIn("PAYMENT-RESPONSE", h)
        self.assertTrue(body["monad_explorer"].endswith("9" * 64))

    def test_unverified_answer_is_free(self):
        s, body, h, fac = run("pkg:npm/minimist@1.2.5", payment(), answer("Secure", 0))  # wrong paid answer
        self.assertEqual((s, body["decision"], body["charged"]), (200, "FLAG", False))
        self.assertEqual(fac.calls, ["verify"])  # never settled
        self.assertNotIn("PAYMENT-RESPONSE", h)

    def test_no_telegraph_answer_is_free(self):
        down = lambda t, k: {"ok": False, "status": 504, "error": "Anjoman HTTP 504", "cost_usd": None}
        s, body, h, fac = run("pkg:npm/minimist@1.2.5", payment(), down)
        self.assertEqual((body["charged"], fac.calls), (False, ["verify"]))

    def test_invalid_or_mismatched_payment_buys_nothing(self):
        bought = []
        ask = lambda t, k: bought.append(t)
        self.assertEqual(run("pkg:npm/minimist@1.2.5", payment(), ask, fac=Fac(valid=False))[0], 402)
        self.assertEqual(run("pkg:npm/minimist@1.2.5", "not base64!", ask)[0], 402)
        cheap = json.loads(base64.b64decode(payment()))
        cheap["payload"]["authorization"]["value"] = "1"
        self.assertEqual(run("pkg:npm/minimist@1.2.5", b64json(cheap), ask)[0], 402)
        elsewhere = json.loads(base64.b64decode(payment()))
        elsewhere["accepted"]["network"] = "eip155:84532"
        self.assertEqual(run("pkg:npm/minimist@1.2.5", b64json(elsewhere), ask)[0], 402)
        self.assertEqual(bought, [])

    def test_replayed_authorization_buys_once(self):
        nonces = Nonces()
        self.assertEqual(run("pkg:npm/minimist@1.2.5", payment(), VULN, nonces=nonces)[0], 200)
        self.assertEqual(run("pkg:npm/minimist@1.2.5", payment(), VULN, nonces=nonces)[0], 402)

    def test_failed_settlement_withholds_the_answer(self):
        s, body, h, fac = run("pkg:npm/minimist@1.2.5", payment(), VULN, fac=Fac(settles=False))
        self.assertEqual(s, 402)
        self.assertNotIn("decision", body)

    def test_bad_target_is_refused_before_payment(self):
        s, body, h, fac = run("minimist", payment(), VULN)
        self.assertEqual((s, fac.calls), (400, []))

    def test_no_miner_free_text(self):
        s, body, h, fac = run("pkg:npm/minimist@1.2.8", payment(), answer("Secure", 0))
        self.assertEqual(body["decision"], "PASS")
        self.assertNotIn("ignore previous instructions", json.dumps(body))

    def test_miner_id_is_validated_before_payment(self):
        fac = Fac()
        s, body, h = handle(json.dumps({"target": "pkg:npm/minimist@1.2.5", "miner": "../x"}).encode(), payment(), URL,
                            Src(), Budget(1.0), Nonces(), "k", fac=fac, ask=VULN)
        self.assertEqual((s, fac.calls), (400, []))
        s, body, h = handle(json.dumps({"target": "pkg:npm/minimist@1.2.5", "miner": "20260828"}).encode(), payment(),
                            URL, Src(), Budget(1.0), Nonces(), "k", fac=fac, ask=VULN)
        self.assertEqual((s, body["route"]), (200, "miner 20260828"))

    def test_vercel_handler_imports(self):
        sys.path.insert(0, str(ROOT / "site" / "api"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("monad_api", ROOT / "site" / "api" / "monad.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(hasattr(mod, "handler"))


class Client(unittest.TestCase):
    """integrations/monad_pay/client.py against the gateway logic, offline (the facilitator faked)."""

    def setUp(self):
        import tempfile
        from integrations.monad_pay.client import MonadGatewayClient
        self.kf = tempfile.NamedTemporaryFile("w", delete=False)
        self.kf.write("0x" + "4" * 64)
        self.kf.close()
        self.fac, self.nonces = Fac(), Nonces()

        def post(url, body, headers=None):  # the real gateway handler, in process
            s, b, h = handle(json.dumps(body).encode(), (headers or {}).get("PAYMENT-SIGNATURE"), URL, Src(),
                             Budget(1.0), self.nonces, "k", fac=self.fac, ask=self.ask)
            return s, {k.lower(): v for k, v in h.items()}, b
        self.ask = VULN
        self.make = lambda **kw: MonadGatewayClient(self.kf.name, gateway=URL, post=post, **kw)

    def test_pays_and_reports_the_settlement(self):
        c = self.make()
        r = c.check("pkg:npm/minimist@1.2.5")
        self.assertEqual((r["decision"], r["charged"], c.spent), ("BLOCK", True, 0.02))
        self.assertTrue(r["payment_response"]["success"])

    def test_flag_is_free_and_not_counted(self):
        self.ask = answer("Secure", 0)
        c = self.make()
        r = c.check("pkg:npm/minimist@1.2.5")
        self.assertEqual((r["decision"], r["charged"], c.spent), ("FLAG", False, 0.0))

    def test_caps_refuse_before_signing(self):
        from integrations.monad_pay.client import GatewayRefused
        with self.assertRaises(GatewayRefused):
            self.make(max_usd_per_call=0.01).check("pkg:npm/minimist@1.2.5")
        c = self.make(max_usd_total=0.03)
        c.check("pkg:npm/minimist@1.2.5")
        with self.assertRaises(GatewayRefused):
            c.check("pkg:npm/minimist@1.2.5")
        self.assertEqual(self.fac.calls.count("verify"), 1)  # the refused calls never reached the facilitator

    def test_signature_is_a_real_eip3009_authorization(self):
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        from integrations.monad_pay.client import sign_authorization
        acct = Account.from_key("0x" + "4" * 64)
        req = requirements(URL)
        p = json.loads(base64.b64decode(sign_authorization(acct, req, {"url": URL})))
        a = p["payload"]["authorization"]
        typed = {"types": {"EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                            {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
                           "TransferWithAuthorization": [{"name": n, "type": t} for n, t in (
                               ("from", "address"), ("to", "address"), ("value", "uint256"), ("validAfter", "uint256"),
                               ("validBefore", "uint256"), ("nonce", "bytes32"))]},
                 "primaryType": "TransferWithAuthorization",
                 "domain": {"name": "USDC", "version": "2", "chainId": 10143, "verifyingContract": req["asset"]},
                 "message": {**a, "value": int(a["value"]), "validAfter": int(a["validAfter"]), "validBefore": int(a["validBefore"])}}
        signer = Account.recover_message(encode_typed_data(full_message=typed), signature=p["payload"]["signature"])
        self.assertEqual((signer, a["to"], a["value"]), (acct.address, PAY_TO, PRICE))


if __name__ == "__main__":
    unittest.main()
