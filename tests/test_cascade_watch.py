"""Cascade watch: discovery from the ASX's all-company list, follow-ups and what counts as a change."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import cascade_watch as W  # noqa: E402

ROW = """<tr class="">
  <td>PPS</td>
  <td>
      24/12/2026<br>
      <span class="dates-time">9:01 am</span>
  </td>
  <td class="pricesens" style="vertical-align: middle"><img class="pricesens" title="price sensitive"></td>
  <td>
      <a style="text-decoration: none;" target="_blank" href="/asx/v2/statistics/displayAnnouncement.do?display=pdf&amp;idsId=03182741">
          Important update regarding security incident for Powerwrap<br>
"""


class Watch(unittest.TestCase):
    def test_row_parse(self):
        (code, d, t, sens, href, head), = W._ROW.findall(ROW)
        self.assertEqual((code, d, t.strip()), ("PPS", "24/12/2026", "9:01 am"))
        self.assertIn("pricesens", sens)
        self.assertTrue(W.is_incident(head))

    def test_incident_words(self):
        for h in ("Medibank cyber incident", "MyDeal data breach notification", "Cybercrime update",
                  "Unauthorised access to Hosted Exchange service", "Ransomware attack on systems"):
            self.assertTrue(W.is_incident(h), h)
        for h in ("Acquisition of cyber security business", "Quarterly activities report", "Cyber security investor presentation",
                  "Change of director's interest notice", "Hackett appointed as director"):
            self.assertFalse(W.is_incident(h), h)

    def test_names(self):
        self.assertEqual(W.nice("TPG TELECOM LIMITED"), "TPG Telecom Limited")
        self.assertEqual(W.nice("BANK OF QUEENSLAND LIMITED"), "Bank of Queensland Limited")

    def test_changes(self):
        class Co:
            def __init__(s, n): s.name = n
        W.A.directory = lambda f: {"PPS": Co("PRAEMIUM LIMITED")}
        W.todays = lambda f: [{"code": "PPS", "date": "2026-12-24", "time": "9:01 am", "price_sensitive": True,
                               "headline": "Important update regarding security incident for Powerwrap", "url": "https://www.asx.com.au/a"}]
        ups = [{"date": "2026-12-24", "headline": "security incident", "url": "https://www.asx.com.au/a", "price_sensitive": True}]
        W.updates = lambda code, since, f: list(ups)
        move = {"relative_pct": -3.0, "trading_days": 1}
        W.reaction = lambda code, date, f: dict(move)
        s1, c1 = W.run({}, None, seed=False)
        self.assertEqual([c["type"] for c in c1], ["new_incident"])
        self.assertIn("when=2026-12-24", s1["incidents"][0]["investigate"])
        s2, c2 = W.run(s1, None, seed=False)
        self.assertEqual(c2, [])  # nothing new: nothing reported
        ups.append({"date": "2026-12-29", "headline": "Cyber update", "url": "https://www.asx.com.au/b", "price_sensitive": False})
        move["relative_pct"] = -6.5
        s3, c3 = W.run(s2, None, seed=False)
        self.assertEqual(sorted(c["type"] for c in c3), ["market_move", "update"])
        self.assertIn("(was -3.00)", next(c["text"] for c in c3 if c["type"] == "market_move"))
        self.assertEqual(len(s3["incidents"]), 1)  # the update did not become a second incident
        self.assertIn("<entry>", W.atom(c3, s3["updated"]))
        json.dumps(s3)


if __name__ == "__main__":
    unittest.main()
