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
                  "Change of director's interest notice", "Hackett appointed as director",
                  "2022 cybercrime event - consumer class action", "Medibank cybercrime event - AIC files proceedings"):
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
        W.todays = lambda f: [{"code": "PPS", "date": "2027-06-01", "time": "9:00 am", "price_sensitive": True,
                               "headline": "Cyber incident", "url": "https://www.asx.com.au/c"}]
        s4, c4 = W.run(s3, None, seed=False)  # five months on: a new incident, not an update
        self.assertEqual(len(s4["incidents"]), 2)
        self.assertIn("new_incident", [c["type"] for c in c4])
        self.assertIn("<entry>", W.atom(c3, s3["updated"]))
        json.dumps(s3)


class Forecasts(unittest.TestCase):
    def test_logged_before_outcome_then_resolved_and_scored(self):
        import datetime as dt
        history = {"incidents": [{"code": "AAA", "date": "2023-01-01", "outcomes": {"underperform": True, "follow_up": False}},
                                 {"code": "BBB", "date": "2024-01-01", "outcomes": {"underperform": False, "follow_up": True}},
                                 {"code": "CCC", "date": "2024-06-01", "outcomes": {"underperform": True, "follow_up": None}}]}
        state = {"incidents": [{"id": "PPS-2026-12-24", "code": "PPS", "company": "Praemium Limited", "date": "2026-12-24",
                                "updates": [{"date": "2026-12-24"}]},
                               {"id": "AAA-2023-01-01", "code": "AAA", "company": "A", "date": "2023-01-01", "updates": []}]}
        move = {"trading_days": 1, "relative_pct": -3.0}
        W.five_day = lambda code, date, f: dict(move)
        preds = {}
        c1 = W.forecast(state, preds, history, None, today=dt.date(2026, 12, 27))
        got = {p["question"]: p for p in preds["predictions"]}
        self.assertEqual(set(got), {"underperform", "follow_up"})  # AAA is decided in the history: no forecast
        self.assertEqual(got["underperform"]["p"], round((1 + 2) / (2 + 3), 4))  # 2 yes of 3
        self.assertEqual(got["follow_up"]["p"], 0.5)  # 1 yes of 2
        self.assertEqual(got["underperform"]["days_known_at_logging"], 1)
        self.assertEqual([c["type"] for c in c1], ["forecast", "forecast"])
        self.assertEqual(W.forecast(state, preds, history, None, today=dt.date(2026, 12, 28)), [])  # nothing due
        move.update(trading_days=5, relative_pct=-4.5)
        state["incidents"][0]["updates"].append({"date": "2027-01-10"})
        c3 = W.forecast(state, preds, history, None, today=dt.date(2027, 1, 30))
        self.assertEqual(sorted(c["type"] for c in c3), ["resolved", "resolved"])
        got = {p["question"]: p for p in preds["predictions"]}
        self.assertEqual((got["underperform"]["outcome"], got["underperform"]["brier"]), (True, round((0.6 - 1) ** 2, 4)))
        self.assertEqual((got["follow_up"]["outcome"], got["follow_up"]["brier"]), (True, 0.25))
        self.assertEqual(preds["scores"]["resolved"], 2)


class Backtest(unittest.TestCase):
    def test_time_ordered_base_rate_uses_only_earlier_incidents(self):
        import cascade_history as H
        incs = [{"date": "2020-01-01", "outcomes": {"underperform": True, "follow_up": None}},
                {"date": "2021-01-01", "outcomes": {"underperform": False, "follow_up": True}},
                {"date": "2022-01-01", "outcomes": {"underperform": True, "follow_up": False}}]
        sc = H.score(incs)
        self.assertEqual([i["forecasts"]["underperform"] for i in incs], [0.5, round(2 / 3, 4), 0.5])
        brier = round(((0.5 - 1) ** 2 + (2 / 3 - 0) ** 2 + (0.5 - 1) ** 2) / 3, 4)
        self.assertEqual((sc["underperform"]["resolved"], sc["underperform"]["brier"]), (3, brier))
        self.assertEqual(sc["follow_up"]["resolved"], 2)  # an open outcome is not scored
        self.assertEqual(sc["underperform"]["next_forecast"], 0.6)


if __name__ == "__main__":
    unittest.main()
