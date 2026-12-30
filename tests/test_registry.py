#!/usr/bin/env python3
"""Offline tests for company-register-check: register answers written here, no network.

    python tests/test_registry.py
"""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from providers.kit import schema  # noqa: E402
from providers.kit.http import Response, SourceError  # noqa: E402
from providers.services import registry as R  # noqa: E402


def gleif(lei, name, *, juris="DE", country="DE", status="ACTIVE", reg="ISSUED", reg_as=None, created=None,
          other=(), expiration=None, renewal=None):
    return {"id": lei, "attributes": {"registration": {"status": reg, "nextRenewalDate": renewal}, "entity": {
        "legalName": {"name": name}, "otherNames": [{"name": n} for n in other], "jurisdiction": juris,
        "status": status, "expiration": {"reason": expiration}, "registeredAs": reg_as, "creationDate": created,
        "legalForm": {"id": "XXXX"},
        "legalAddress": {"addressLines": ["Main St 1"], "postalCode": "12345", "city": "Town", "country": country}}}}


def brreg(orgnr, name, **flags):
    return {"organisasjonsnummer": orgnr, "navn": name, "organisasjonsform": {"kode": "AS"},
            "stiftelsesdato": "2017-10-12", "forretningsadresse": {"adresse": ["Gate 1"], "postnummer": "0150",
                                                                  "poststed": "OSLO", "landkode": "NO"}, **flags}


SIEMENS = gleif("W38RGI023J3WT1HWRP32", "Siemens Aktiengesellschaft", reg_as="HRB 6684", created="1996-08-27T22:00:00Z")
SIEMENS_GMBH = gleif("529900AAAAAAAAAAAA00", "Siemens GmbH", reg_as="HRB 1")
ENERGY = gleif("5299005CHJZ14D4FDJ62", "Siemens Energy AG", reg_as="HRB 252581")


class Registers:
    """Answers by URL prefix and query text; unknown is an empty result. Records every URL."""

    def __init__(self, gleif_rows=(), brreg_rows=(), brreg_ids=None, sirene=(), fail=(), pages=None):
        self.pages = pages or {}
        self.g, self.b, self.bid, self.s, self.fail, self.asked = list(gleif_rows), list(brreg_rows), brreg_ids or {}, list(sirene), set(fail), []

    def get(self, url, *, headers=None, ttl=None, max_bytes=None):
        self.asked.append(url)
        if any(f in url for f in self.fail):
            raise SourceError(f"{url}: simulated outage")
        if url.startswith(R.GLEIF + "/"):
            lei = url.rsplit("/", 1)[1]
            row = next((r for r in self.g if r["id"] == lei), None)
            return self.j(200, {"data": row}) if row else self.j(404, {"errors": []})
        if url.startswith(R.GLEIF):
            return self.j(200, {"data": self.g})
        if url.startswith(R.BRREG + "/"):
            st, body = self.bid.get(url.rsplit("/", 1)[1], (404, {}))
            return self.j(st, body)
        if url.startswith(R.BRREG):
            return self.j(200, {"_embedded": {"enheter": self.b}} if self.b else {"page": {}})
        if url.startswith(R.CH_PAGE):
            st = self.pages.get(url.rsplit("/", 1)[1])
            return Response(200, f'<dd class="text data" id="company-status">\n   {st}\n</dd>'.encode(), url) if st \
                else Response(404, b"", url)
        if url.startswith(R.SIRENE):
            return self.j(200, {"results": self.s})
        return self.j(404, {})

    @staticmethod
    def j(status, body):
        return Response(status, json.dumps(body).encode(), "x")


def ask(body, regs, status=200):
    st, a = R.SERVICE.handle("/company", json.dumps(body).encode(), regs)
    assert st == status, (st, a)
    if st == 200:
        problems = schema.check("CORPORATE_REGISTRY_LOOKUP_GENERAL", a)
        assert problems == [], problems
    return a


class Names(unittest.TestCase):
    def test_legal_forms_written_one_way(self):
        self.assertEqual(R.canon("Siemens Aktiengesellschaft"), R.canon("SIEMENS AG"))
        self.assertEqual(R.canon("Tesco Public Limited Company"), "tesco plc")
        self.assertEqual(R.canon("Nestlé S.A."), "nestle s a")
        self.assertEqual(R.canon("The Coca-Cola Company"), "coca cola co")
        self.assertEqual(R.base("Siemens AG"), "siemens")
        self.assertNotEqual(R.base("Siemens Energy AG"), R.base("Siemens AG"))
        self.assertEqual(R.expand("Siemens AG"), "Siemens Aktiengesellschaft")
        self.assertIsNone(R.expand("Siemens"))

    def test_jurisdictions(self):
        cases = {"Germany": ("DE", None), "DE": ("DE", None), "UK": ("GB", None), "England and Wales": ("GB", None),
                 "Delaware": ("US", "US-DE"), "State of New York": ("US", "US-NY"), "US-CA": ("US", "US-CA"),
                 "Ontario, Canada": ("CA", "CA-ON"), "the Netherlands": ("NL", None), "Norge": ("NO", None),
                 "Côte": None, "Narnia": None, "": None}
        for text, want in cases.items():
            got = R.parse_jurisdiction(text)
            self.assertEqual((got.country, got.sub) if got else None, want, text)

    def test_lei_checksum_and_numbers(self):
        self.assertTrue(R.valid_lei("W38RGI023J3WT1HWRP32"))
        self.assertIsNone(R.find_lei("W38RGI023J3WT1HWRP33"))            # one digit off
        self.assertTrue(R.looks_like_number("HRB 6684"))
        self.assertTrue(R.looks_like_number("00445790"))
        self.assertFalse(R.looks_like_number("3M Company"))

    def test_gleif_dates_are_local(self):
        self.assertEqual(R.gleif_date("1996-08-27T22:00:00Z"), "1996-08-28")
        self.assertEqual(R.gleif_date("1977-01-03T00:00:00Z"), "1977-01-03")
        self.assertIsNone(R.gleif_date(None))

    def test_request_forms(self):
        self.assertEqual(R.split_request({"company": "Equinor ASA", "jurisdiction": "Norway"}), ("Equinor ASA", "Norway"))
        self.assertEqual(R.split_request({"company": "Equinor ASA (Norway)"}), ("Equinor ASA", "Norway"))
        self.assertEqual(R.split_request({"company": "Tesco PLC (00445790)", "jurisdiction": "UK"}), ("00445790", "UK"))
        self.assertEqual(R.split_request({"question": "Is Equinor ASA (Norway) still active?"}), ("Equinor ASA", "Norway"))
        self.assertEqual(R.split_request({"jurisdiction": "Norway"}), (None, "Norway"))


class Gleif(unittest.TestCase):
    def test_long_form_found_and_date_local(self):
        a = ask({"company": "Siemens AG", "jurisdiction": "Germany"}, Registers([ENERGY, SIEMENS_GMBH, SIEMENS]))
        self.assertEqual((a["legal_name"], a["registration_id"], a["active"], a["incorporated"], a["verified"]),
                         ("Siemens Aktiengesellschaft", "HRB 6684", True, "1996-08-28", True))
        self.assertEqual(list(a)[:8], ["answer", "legal_name", "registration_id", "active", "jurisdiction",
                                       "registered_address", "incorporated", "verified"])
        self.assertEqual(a["lei"], "W38RGI023J3WT1HWRP32")

    def test_a_named_legal_form_is_never_swapped(self):
        a = ask({"company": "Siemens SE", "jurisdiction": "DE"}, Registers([SIEMENS, SIEMENS_GMBH, ENERGY]))
        self.assertEqual((a["active"], a["verified"]), (None, False))       # not found, not "the AG"

    def test_inactive_dissolved_and_lapsed(self):
        dead = gleif("984500D5944FF98FC588", "APL (UK) LIMITED", juris="GB", country="GB", status="INACTIVE", reg="RETIRED")
        a = ask({"company": "APL (UK) Limited", "jurisdiction": "GB"}, Registers([dead]))
        self.assertEqual((a["active"], a["verified"], a["label"]), (False, True, "inactive"))
        self.assertTrue(any("RETIRED" in x for x in a["limitations"]))
        gone = gleif("529900BBBBBBBBBBBB00", "Old Co Ltd", juris="GB", country="GB", expiration="DISSOLVED")
        self.assertIs(ask({"company": "Old Co Ltd", "jurisdiction": "UK"}, Registers([gone]))["active"], False)
        soon = (dt.date.today() - dt.timedelta(days=200)).isoformat()
        lapsed = gleif("549300FDK6ZP3YIHRJ47", "LEHMAN BROTHERS HOLDINGS INC.", juris="US-DE", country="US", reg="LAPSED", renewal=soon)
        a = ask({"company": "Lehman Brothers Holdings Inc.", "jurisdiction": "Delaware"}, Registers([lapsed]))
        self.assertEqual((a["active"], a["confidence"]), (True, 0.8))      # a recently lapsed LEI is not a dissolution

    def test_long_lapsed_lei_is_not_a_status(self):
        old = gleif("529900W18LQJJN6SJ336", "Wirecard AG", reg_as="HRB 169227", reg="LAPSED", renewal="2020-11-13")
        a = ask({"company": "Wirecard AG", "jurisdiction": "Germany"}, Registers([old]))
        # GLEIF's entity status is still the only status held: answered, with the lapse stated and lower confidence
        self.assertEqual((a["active"], a["confidence"]), (True, 0.6))
        self.assertIn("lapsed two or more years ago", a["reason"])

    def test_short_name_found_inside_the_legal_name(self):
        rows = [gleif("5493000J2N45DDNE4Y28", "PETROLEO BRASILEIRO S A PETROBRAS", juris="BR", country="BR", reg_as="33000167000101"),
                gleif("549300AAAAAAAAAAAA01", "PETROBRAS BIOCOMBUSTIVEL S/A", juris="BR", country="BR"),
                gleif("549300AAAAAAAAAAAA02", "BRADESCO H FUNDO DE INVESTIMENTO EM ACOES PETROBRAS", juris="BR", country="BR", reg="LAPSED")]
        a = ask({"company": "Petrobras", "jurisdiction": "Brazil"}, Registers(rows))
        self.assertEqual((a["active"], a["legal_name"]), (True, "PETROLEO BRASILEIRO S A PETROBRAS"))
        self.assertIn("inside the registered legal name", a["reason"])
        a = ask({"company": "Petrobras"}, Registers(rows))                 # no country: not guessed this way
        self.assertIsNone(a["active"])

    def test_any_iso_country_code(self):
        ftx = gleif("5493000000FTXTRADE01", "FTX Trading Limited", juris="AG", country="AG", reg="LAPSED", renewal="2022-11-01")
        a = ask({"company": "FTX Trading Ltd.", "jurisdiction": "AG"}, Registers([ftx]))
        self.assertEqual(a["legal_name"], "FTX Trading Limited")

    def test_uk_status_read_on_companies_house(self):
        car = gleif("213800ZYKP2NQ2GUB215", "CARILLION PLC", juris="GB", country="GB", reg_as="03782379", reg="LAPSED", renewal="2018-08-30")
        tesco = gleif("2138002P5RNKC5W2JZ46", "TESCO PLC", juris="GB", country="GB", reg_as="00445790")
        regs = Registers([car], pages={"03782379": "Liquidation"})
        a = ask({"company": "Carillion plc", "jurisdiction": "England and Wales"}, regs)
        self.assertEqual((a["active"], a["verified"]), (False, True))
        self.assertIn("Companies House", a["reason"])
        self.assertTrue(any(R.CH_PAGE + "03782379" == u for u in regs.asked))
        self.assertTrue(ask({"company": "Tesco PLC", "jurisdiction": "UK"}, Registers([tesco], pages={"00445790": "Active"}))["active"])
        # Companies House unreadable: GLEIF's answer stands, with its own rules
        self.assertTrue(ask({"company": "Tesco PLC", "jurisdiction": "UK"}, Registers([tesco]))["active"])
        a = ask({"company": "Carillion plc", "jurisdiction": "UK"}, Registers([car]))   # long-lapsed: low confidence
        self.assertEqual((a["active"], a["confidence"]), (True, 0.6))

    def test_us_state_must_match(self):
        apple = gleif("HWUPKR0MPOU8FGXBT394", "Apple Inc.", juris="US-CA", country="US", reg_as="806592")
        self.assertTrue(ask({"company": "Apple Inc.", "jurisdiction": "California"}, Registers([apple]))["active"])
        self.assertIsNone(ask({"company": "Apple Inc.", "jurisdiction": "Delaware"}, Registers([apple]))["active"])
        self.assertTrue(ask({"company": "Apple Inc.", "jurisdiction": "USA"}, Registers([apple]))["active"])

    def test_swedish_form_first(self):
        volvo = gleif("549300HGV012CNC8JX56", "Aktiebolaget Volvo", juris="SE", country="SE", reg_as="556012-5790")
        a = ask({"company": "Volvo AB", "jurisdiction": "Sweden"}, Registers([volvo]))
        self.assertEqual((a["active"], a["legal_name"]), (True, "Aktiebolaget Volvo"))

    def test_incorporated_elsewhere(self):
        # Tencent is asked as Hong Kong but incorporated in the Cayman Islands under its Chinese name
        ten = gleif("254900N4SLNRY3AIMS27", "騰訊控股有限公司", juris="KY", country="KY",
                    other=("Tencent Holdings Limited",))
        a = ask({"company": "Tencent Holdings Limited", "jurisdiction": "Hong Kong"}, Registers([ten]))
        self.assertEqual((a["active"], a["jurisdiction"]), (True, "KY"))
        self.assertIn("not HK as asked", a["reason"])
        # GLEIF keeps this English name under transliteratedOtherNames, not otherNames
        ent = ten["attributes"]["entity"]
        ent["transliteratedOtherNames"], ent["otherNames"] = ent["otherNames"], []
        a = ask({"company": "Tencent Holdings Limited", "jurisdiction": "Hong Kong"}, Registers([ten]))
        self.assertEqual((a["active"], a["jurisdiction"]), (True, "KY"))

    def test_previous_legal_name_said(self):
        row = gleif("549300ZZZZZZZZZZZZ00", "STRIPE, LLC", juris="US-DE", country="US", reg_as="4675506")
        row["attributes"]["entity"]["otherNames"] = [{"name": "STRIPE, INC.", "type": "PREVIOUS_LEGAL_NAME"}]
        a = ask({"company": "Stripe, Inc.", "jurisdiction": "Delaware"}, Registers([row]))
        self.assertTrue(a["active"])
        self.assertIn("previous legal name", a["reason"])

    def test_more_countries(self):
        self.assertEqual(R.parse_jurisdiction("Antigua and Barbuda").country, "AG")
        self.assertEqual(R.parse_jurisdiction("Papua New Guinea").country, "PG")
        self.assertEqual(R.parse_jurisdiction("Dominican Republic").country, "DO")

    def test_namesakes(self):
        a1 = gleif("529900CCCCCCCCCCCC00", "Alpha Ltd", juris="GB", country="GB", reg="LAPSED")
        a2 = gleif("529900DDDDDDDDDDDD00", "Alpha Ltd", juris="GB", country="GB", status="INACTIVE", reg="LAPSED")
        a = ask({"company": "Alpha Ltd", "jurisdiction": "GB"}, Registers([a1, a2]))
        self.assertEqual((a["active"], a["verified"]), (None, False))      # disagree, nothing breaks the tie
        self.assertEqual(len(a["namesakes"]), 2)
        a1["attributes"]["registration"]["status"] = "ISSUED"
        a = ask({"company": "Alpha Ltd", "jurisdiction": "GB"}, Registers([a1, a2]))
        self.assertEqual((a["active"], a["verified"]), (True, True))      # the current LEI decides
        self.assertIn("namesakes", a)

    def test_namesakes_in_different_countries_need_a_place(self):
        de = gleif("529900EEEEEEEEEEEE00", "Beta Holding AG", juris="DE", country="DE")
        ch = gleif("529900FFFFFFFFFFFF00", "Beta Holding AG", juris="CH", country="CH")
        a = ask({"company": "Beta Holding AG"}, Registers([de, ch]))        # same status, two countries
        self.assertEqual((a["active"], a["verified"], a["legal_name"]), (None, False, None))
        self.assertIn("different countries (CH, DE)", a["reason"])
        a = ask({"company": "Beta Holding AG", "jurisdiction": "Switzerland"}, Registers([de, ch]))
        self.assertEqual((a["active"], a["verified"], a["jurisdiction"]), (True, True, "CH"))

    def test_latin_name_of_a_non_latin_legal_name(self):
        toyota = gleif("5493006W3QUS5LMH6R84", "トヨタ自動車株式会社", juris="JP", country="JP",
                       other=["TOYOTA MOTOR CORPORATION"], reg_as="1803-01-018771")
        a = ask({"company": "Toyota Motor Corporation", "jurisdiction": "Japan"}, Registers([toyota]))
        self.assertEqual((a["active"], a["name_as_asked"]), (True, "TOYOTA MOTOR CORPORATION"))

    def test_lei_and_register_number(self):
        regs = Registers([SIEMENS])
        self.assertEqual(ask({"company": "W38RGI023J3WT1HWRP32"}, regs)["legal_name"], "Siemens Aktiengesellschaft")
        self.assertTrue(any(u.endswith("/W38RGI023J3WT1HWRP32") for u in regs.asked))
        self.assertEqual(ask({"company": "HRB 6684", "jurisdiction": "DE"}, Registers([SIEMENS, SIEMENS_GMBH]))["registration_id"], "HRB 6684")


class National(unittest.TestCase):
    def test_norway_flags(self):
        ok = brreg("923609016", "EQUINOR ASA")
        bad = brreg("919790369", "123 TRANSPORT AS", konkurs=True)
        self.assertTrue(ask({"company": "Equinor ASA", "jurisdiction": "Norway"}, Registers(brreg_rows=[ok]))["active"])
        a = ask({"company": "123 Transport AS", "jurisdiction": "NO"}, Registers(brreg_rows=[bad]))
        self.assertEqual((a["active"], a["verified"]), (False, True))
        self.assertIn("bankrupt", a["reason"])
        regs = Registers(brreg_ids={"923609016": (410, brreg("923609016", "GONE AS", slettedato="2020-01-01"))})
        a = ask({"company": "923 609 016", "jurisdiction": "Norway"}, regs)
        self.assertEqual((a["active"], a["legal_name"]), (False, "GONE AS"))

    def test_norway_falls_back_to_gleif(self):
        g = gleif("549300EEEEEEEEEEEE00", "Nordic Holding AS", juris="NO", country="NO")
        regs = Registers([g], brreg_rows=[])
        self.assertTrue(ask({"company": "Nordic Holding AS", "jurisdiction": "Norway"}, regs)["active"])
        self.assertTrue(any(u.startswith(R.BRREG) for u in regs.asked) and any(u.startswith(R.GLEIF) for u in regs.asked))

    def test_france_active_ceased_and_siret(self):
        rows = [{"siren": "562002618", "nom_raison_sociale": "THOMAS COOK VOYAGES", "etat_administratif": "C",
                 "date_fermeture": "2009-01-30", "date_creation": "1982-10-01", "siege": {"adresse": "PARIS"}},
                {"siren": "552032534", "nom_raison_sociale": "DANONE", "etat_administratif": "A",
                 "date_creation": "1955-01-01", "siege": {"adresse": "17 BD HAUSSMANN 75009 PARIS"}}]
        a = ask({"company": "Thomas Cook Voyages", "jurisdiction": "France"}, Registers(sirene=rows))
        self.assertEqual((a["active"], a["registration_id"]), (False, "562002618"))
        self.assertTrue(ask({"company": "55203253400703", "jurisdiction": "FR"}, Registers(sirene=rows))["active"])


class Honesty(unittest.TestCase):
    def test_not_found_unknown_place_outage_and_400(self):
        a = ask({"company": "Nothing Here Ltd", "jurisdiction": "UK"}, Registers())
        self.assertEqual((a["active"], a["verified"]), (None, False))
        self.assertIn("not the same as inactive", a["reason"])
        self.assertIsNone(ask({"company": "Equinor ASA", "jurisdiction": "Narnia"}, Registers())["active"])
        a = ask({"company": "Siemens AG", "jurisdiction": "DE"}, Registers([SIEMENS], fail={"api.gleif.org"}))
        self.assertEqual((a["active"], a["verified"]), (None, False))
        ask({"jurisdiction": "Norway"}, Registers(), status=400)


class Owned(Registers):
    """GLEIF Level 2: relationship links by LEI; anything not given is a 404."""

    def __init__(self, rows, links, exceptions=None):
        super().__init__(rows)
        self.links, self.exc = links, exceptions or {}

    def get(self, url, **kw):
        if url.startswith(R.GLEIF + "/") and url.count("/") > R.GLEIF.count("/") + 1:
            self.asked.append(url)
            lei, rel = url[len(R.GLEIF) + 1:].split("?")[0].split("/")[:2]
            if rel.endswith("-reporting-exception"):
                why = self.exc.get((lei, rel[:-len("-reporting-exception")]))
                return self.j(200, {"data": {"attributes": {"reason": why}}}) if why else self.j(404, {})
            rows = self.links.get((lei, rel))
            if rows is None:
                return self.j(404, {"errors": []})
            data = rows if rel.endswith("children") else rows[0]
            return self.j(200, {"data": data, "meta": {"pagination": {"total": len(rows)}}})
        return super().get(url, **kw)


class Ownership(unittest.TestCase):
    PARENT = gleif("529900PARENT000000001", "Parent Holdings AG")
    KID = gleif("529900KID00000000000A", "Kid GmbH")

    def own(self, body, regs):
        st, a = R.SERVICE.handle("/ownership", json.dumps(body).encode(), regs)
        self.assertEqual(st, 200, a)
        return a

    def test_parent_and_children(self):
        regs = Owned([SIEMENS, self.PARENT, self.KID], {
            (SIEMENS["id"], "direct-parent"): [self.PARENT], (SIEMENS["id"], "ultimate-parent"): [self.PARENT],
            (SIEMENS["id"], "direct-children"): [self.KID, ENERGY]})
        a = self.own({"lei": SIEMENS["id"]}, regs)
        self.assertEqual(a["direct_parent"]["name"], "Parent Holdings AG")
        self.assertEqual([c["name"] for c in a["children"]], ["Kid GmbH", "Siemens Energy AG"])
        self.assertEqual((a["children_total"], a["verified"]), (2, True))
        self.assertNotIn("ultimate parent", a["answer"])  # same as the direct parent: said once

    def test_no_parent_gives_the_reported_reason(self):
        regs = Owned([SIEMENS], {}, {(SIEMENS["id"], "direct-parent"): "NATURAL_PERSONS"})
        a = self.own({"company": "Siemens AG"}, regs)
        self.assertIsNone(a["direct_parent"])
        self.assertIn("controlled by natural persons", a["answer"])
        self.assertEqual(a["parent_exception"], "NATURAL_PERSONS")

    def test_unknown_company_is_not_guessed(self):
        a = self.own({"company": "Nobody Ltd"}, Owned([], {}))
        self.assertEqual((a["verified"], a["direct_parent"], a["children"]), (False, None, []))

    def test_ownership_is_not_registered(self):
        self.assertEqual([e.path for e in R.SERVICE.registered()], ["/company"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
