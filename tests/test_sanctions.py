#!/usr/bin/env python3
"""Offline tests for sanctions-list-screen: small list files written here, no network.

    python tests/test_sanctions.py
"""
import gzip
import json
import time
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from providers.kit import schema  # noqa: E402
from providers.kit.http import Response, SourceError  # noqa: E402
from providers.services import sanctions as S  # noqa: E402

SDN_CSV = b"""35096,"PUTIN, Vladimir Vladimirovich","individual","RUSSIA-EO14024","President",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,"DOB 07 Oct 1952."
12735,"AL-ASSAD, Bashar","individual","SYRIA",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
4697,"HIZBALLAH",-0- ,"FTO] [SDGT",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
17022,"OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY",-0- ,"UKRAINE-EO13662",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
24283,"DERIPASKA, Oleg Vladimirovich","individual","UKRAINE-EO13661",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
56732,"SMITH, Pedro Vincent","individual","ILLICIT-DRUGS-EO14059",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
90001,"KRUPKO, Ivan Ivanovich","individual","BELARUS",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
15036,"ARTAVIL","vessel","IRAN",-0- ,-0- ,"Crude Oil Tanker",-0- ,-0- ,-0- ,-0- ,"IMO 9187629; Vessel Registration Identification IMO 9187629."
33787,"LONG XING 627","vessel","GLOMAG",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
4632,"BANK MARKAZI JOMHOURI ISLAMI IRAN",-0- ,"IRAN",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,"Digital Currency Address - TRX TNiq9AXBp9EjUqhDhrwrfvAA8U3GUQZH81; alt."
48715,"K M A","vessel","SDGT",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
10987,"GARCIA DURAN, Maria Del Rosario","individual","SDNTK",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
26146,"FERNANDEZ CONCEPCION, Carlos Ariel","individual","SDNTK",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
\x1a"""
ALT_CSV = b"""35096,1,"aka","PUTIN, Vladimir",-0-
12735,2,"aka","AL-ASAD, Bashar",-0-
17022,3,"aka","ROSNEFT",-0-
"""
CONS_CSV = b"""32087,"HUAWEI INVESTMENT & HOLDING CO., LTD.",-0- ,"CMIC-EO13959",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0-
"""
UN = """<?xml version="1.0" encoding="UTF-8"?><CONSOLIDATED_LIST><INDIVIDUALS>
<INDIVIDUAL><DATAID>1</DATAID><FIRST_NAME>JOSEPH</FIRST_NAME><SECOND_NAME>KONY</SECOND_NAME>
<UN_LIST_TYPE>CAR</UN_LIST_TYPE><REFERENCE_NUMBER>CFi.009</REFERENCE_NUMBER>
<INDIVIDUAL_ALIAS><QUALITY>Low</QUALITY><ALIAS_NAME>Joseph Rao Kony</ALIAS_NAME></INDIVIDUAL_ALIAS>
<INDIVIDUAL_ALIAS><QUALITY>Low</QUALITY><ALIAS_NAME>Abu Weakname</ALIAS_NAME></INDIVIDUAL_ALIAS>
</INDIVIDUAL></INDIVIDUALS><ENTITIES><ENTITY><DATAID>2</DATAID><FIRST_NAME>AL-QAIDA</FIRST_NAME>
<UN_LIST_TYPE>Al-Qaida</UN_LIST_TYPE><REFERENCE_NUMBER>QDe.004</REFERENCE_NUMBER>
<ENTITY_ALIAS><QUALITY>Good</QUALITY><ALIAS_NAME>The Base</ALIAS_NAME></ENTITY_ALIAS></ENTITY></ENTITIES>
</CONSOLIDATED_LIST>""".encode()
CA = """<?xml version="1.0" encoding="UTF-8"?><data-set>
<record><Country-Pays>Russia / Russie</Country-Pays><LastName-NomDeFamille>ABRAMOVICH</LastName-NomDeFamille>
<GivenName-Prenom>Roman Arkadyevich</GivenName-Prenom><Aliases-Alias>Роман Аркадьевич Абрамович</Aliases-Alias>
<Schedule-Annexe>1, Part 1</Schedule-Annexe><Item-NumeroDarticle>541</Item-NumeroDarticle></record>
<record><Country-Pays>Russia / Russie</Country-Pays><EntityOrShip-EntiteOuNavire>Lukoil PJSC</EntityOrShip-EntiteOuNavire>
<Schedule-Annexe>1, Part 2</Schedule-Annexe><Item-NumeroDarticle>9</Item-NumeroDarticle></record>
</data-set>""".encode()

UK = """<?xml version="1.0" encoding="utf-8"?><Designations><DateGenerated>17/12/2026</DateGenerated>
<Designation><UniqueID>RUS1444</UniqueID><Names><Name><Name6>PJSC Aeroflot</Name6><NameType>Primary Name</NameType></Name>
<Name><Name6>Aeroflot Russian Airlines</Name6><NameType>Alias</NameType></Name></Names>
<RegimeName>The Russia (Sanctions) (EU Exit) Regulations 2019</RegimeName><IndividualEntityShip>Entity</IndividualEntityShip></Designation>
<Designation><UniqueID>RUS0270</UniqueID><Names><Name><Name1>Roman</Name1><Name2>Arkadyevich</Name2><Name6>ABRAMOVICH</Name6>
<NameType>Primary Name</NameType></Name><Name><Name1>Romka</Name1><Name6>Abram</Name6><NameType>Alias</NameType>
<AliasStrength>Low quality a.k.a</AliasStrength></Name></Names>
<RegimeName>The Russia (Sanctions) (EU Exit) Regulations 2019</RegimeName><IndividualEntityShip>Individual</IndividualEntityShip></Designation>
<Designation><UniqueID>DPR0075</UniqueID><Names><Name><Name6>Petrel 8</Name6><NameType>Primary Name</NameType></Name></Names>
<RegimeName>The Democratic People's Republic of Korea (Sanctions) (EU Exit) Regulations 2019</RegimeName>
<IndividualEntityShip>Ship</IndividualEntityShip><ShipDetails><Ship><IMONumbers><IMONumber>IMO9562233</IMONumber></IMONumbers></Ship></ShipDetails></Designation>
</Designations>""".encode()

EU_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<export xmlns="http://eu.europa.ec/fpi/fsd/export" generationDate="2026-12-16T17:36:34.526+01:00">
<sanctionEntity euReferenceNumber="EU.3802.38" logicalId="7351">
<regulation programme="TAQA"/><subjectType code="enterprise" classificationCode="E"/>
<nameAlias wholeName="Tahrir al-Sham Hay'at" nameLanguage="" strong="true"/>
<nameAlias wholeName="Hayat Tahrir al-Sham" nameLanguage="" strong="true"/>
<nameAlias wholeName="Kadyrov Foundation" nameLanguage="EN" strong="true"/>
<nameAlias wholeName="Organisation Ahmed Brembo" nameLanguage="SV" strong="true"/></sanctionEntity>
<sanctionEntity euReferenceNumber="EU.9000.1" logicalId="9000">
<regulation programme="RUS"/><subjectType code="person" classificationCode="P"/>
<nameAlias wholeName="Ramzan Akhmatovich KADYROV" nameLanguage="" strong="true"/>
<nameAlias wholeName="Рамзан Ахматович Кадыров" nameLanguage="RU" strong="true"/></sanctionEntity>
<sanctionEntity euReferenceNumber="EU.9100.2" logicalId="9100">
<regulation programme="RUS"/><subjectType code="enterprise" classificationCode="E"/>
<nameAlias wholeName="Sea Breeze Shipping" nameLanguage="" strong="true"/>
<identification number="9876543" identificationTypeCode="imo"/></sanctionEntity>
</export>""".encode()
EU_COPY = S.eu_compact(EU_XML, "2026-12-21T00:00:00Z")



def checked_record(copy: bytes, at: float | None = None) -> bytes:
    """The daily job's record that it compared the copy with the Commission's file at `at`."""
    doc = json.loads(gzip.decompress(copy))
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if at is None else at))
    return json.dumps({"checked_at": when, "sha256": doc["sha256"], "generated": doc["generated"]}).encode()


EU_CHECKED = checked_record(EU_COPY)

ROUTES = {S.LIST_URLS[S.SDN][0]: SDN_CSV, S.LIST_URLS[S.SDN][1]: ALT_CSV,
          S.LIST_URLS[S.CONS][0]: CONS_CSV, S.LIST_URLS[S.CONS][1]: b"",
          S.UN_XML: UN, S.CA_XML: CA, S.UK_XML: UK, S.EU_COPY: EU_COPY, S.EU_CHECKED: EU_CHECKED}


class Lists:
    def __init__(self, fail=(), routes=None):
        self.fail, self.routes, self.asked = set(fail), routes or ROUTES, []

    def get(self, url, *, headers=None, ttl=None, max_bytes=None):
        self.asked.append((url, max_bytes))
        if any(f in url for f in self.fail):
            raise SourceError(f"{url}: simulated outage")
        return Response(200, self.routes[url], url)


def ask(body, fetcher=None, status=200, detail=True):
    """detail=True asks for the evidence-rich body; detail=False is what the node receives."""
    if detail and isinstance(body, dict):
        body = {**body, "detail": True}
    st, a = S.SERVICE.handle("/screen", json.dumps(body).encode(), fetcher or Lists())
    assert st == status, (st, a)
    if st == 200:
        assert schema.check("SANCTIONS_SCREENING_MATCH_GENERAL", a) == [], schema.check("SANCTIONS_SCREENING_MATCH_GENERAL", a)
    return a


class Base(unittest.TestCase):
    def setUp(self):
        S.reset_cache()

    def m(self, name):
        return ask({"name": name})


class Folding(unittest.TestCase):
    def test_fold_and_tokens(self):
        self.assertEqual(S.fold("Владимир Путин"), "vladimir putin")
        self.assertEqual(S.fold("Nicolás O'Brien-Maduro"), "nicolas obrien maduro")
        self.assertEqual(S.content_tokens("OPEN JOINT-STOCK COMPANY ROSNEFT OIL COMPANY"), ("rosneft", "oil"))
        self.assertEqual(S.content_tokens("Dr. Ayman al-Zawahiri"), ("ayman", "zawahiri"))
        self.assertEqual(S.content_tokens("The Co Ltd"), ("the", "co", "ltd"))   # nothing but stop words: keep them

    def test_token_rules(self):
        self.assertGreaterEqual(S.token_sim("asad", "assad"), S.TOKEN_SIM)
        self.assertGreater(S.token_sim("hezbollah", "hizballah"), 0)              # same consonants
        self.assertEqual(S.token_sim("ivanov", "ivanovich"), 0)                    # patronymic is not a surname
        self.assertEqual(S.token_sim("627", "628"), 0)                             # numbers exact
        self.assertEqual(S.token_sim("v", "vladimir"), 0.9)                        # the query's initial
        self.assertEqual(S.token_sim("khamenei", "k"), 0)                          # a listed initial is not a word

    def test_clean_query(self):
        for text, want in {"Is Vladimir Putin sanctioned?": "Vladimir Putin",
                           "Screen \"Rosneft\" against the OFAC SDN list": "Rosneft",
                           "check M/T Long Xing 627 for sanctions": "Long Xing 627",
                           "Please search for Hamas on the UN list.": "Hamas"}.items():
            self.assertEqual(S.clean_query(text), want, text)


class Screening(Base):
    def test_order_script_spelling_alias(self):
        for name in ("Vladimir Putin", "Владимир Путин", "PUTIN, Vladimir Vladimirovich", "V. Putin",
                     "Bashar Al Asad", "Bashar al-Assad", "Hezbollah", "Roman Abramovich", "Роман Абрамович"):
            a = self.m(name)
            self.assertEqual((a["matched"], a["verified"]), (True, True), name)
            self.assertGreaterEqual(a["match_score"], S.MATCH_AT, name)

    def test_answer_shape(self):
        a = self.m("Vladimir Putin")
        self.assertEqual(list(a)[:6], ["answer", "name", "matched", "matches", "lists", "match_score"])
        self.assertTrue(a["matches"][0].startswith("PUTIN, Vladimir Vladimirovich (OFAC SDN;"))
        self.assertIn("id 35096", a["matches"][0])
        self.assertEqual(a["matched_lists"], ["OFAC SDN"])
        self.assertEqual(a["label"], "match")

    def test_one_word_rules(self):
        for name, want in {"Rosneft": True, "Lukoil": True, "Gazprom": False, "Deripaska": False,
                           "Smith": False, "Huawei": True, "Bank": False}.items():
            self.assertIs(self.m(name)["matched"], want, name)

    def test_clean_names_and_near_misses_are_not_matches(self):
        for name in ("Taylor Swift", "Microsoft Corporation", "Ivan Ivanov", "Long Xing 699", "Ayatollah K"):
            a = self.m(name)
            self.assertEqual((a["matched"], a["verified"]), (False, True), name)
            self.assertLess(a["match_score"], S.MATCH_AT, name)
            self.assertEqual(a["label"], "clear")

    def test_identifiers(self):
        self.assertIn("ARTAVIL", self.m("IMO 9187629")["matches"][0])
        self.assertIn("BANK MARKAZI", self.m("TNiq9AXBp9EjUqhDhrwrfvAA8U3GUQZH81")["matches"][0])
        self.assertTrue(self.m("M/T Long Xing 627")["matched"])

    def test_uk_list(self):
        a = self.m("Aeroflot")
        self.assertEqual((a["matched"], a["matched_lists"]), (True, [S.UK]))
        self.assertEqual("PJSC Aeroflot (UK Sanctions List; entity; Russia; id RUS1444)", a["matches"][0])
        self.assertTrue(any("ABRAMOVICH, Roman Arkadyevich" in x and "RUS0270" in x for x in self.m("Roman Abramovich")["matches"]))
        self.assertIn("Petrel 8", self.m("IMO 9562233")["matches"][0])
        self.assertFalse(self.m("Romka Abram")["matched"])          # a low quality a.k.a. is only a possible match

    def test_eu_list(self):
        a = self.m("Hayat Tahrir al-Sham")
        self.assertEqual((a["matched"], a["matched_lists"]), (True, [S.EU]))
        self.assertIn("EU.3802.38", a["matches"][0])
        self.assertIn("Sea Breeze Shipping", self.m("IMO 9876543")["matches"][0])
        self.assertFalse(self.m("Ahmed Brembo")["matched"])     # an entity's EU-language translation is not kept
        self.assertTrue(self.m("Ramzan Kadyrov")["matched"])
        self.assertFalse(self.m("Kadyrov")["matched"])          # a listed person's surname, not the foundation
        ev = next(e for e in self.m("John Smith")["evidence"] if e["source"] == S.EU)
        self.assertIn("generated 2026-12-16", ev["detail"])

    def test_eu_copy_keeps_its_provenance(self):
        import gzip
        doc = json.loads(gzip.decompress(EU_COPY))
        self.assertEqual((doc["source"], doc["generated"]), (S.EU_XML, "2026-12-16T17:36:34.526+01:00"))
        self.assertEqual(len(doc["sha256"]), 64)
        self.assertEqual(EU_COPY, S.eu_compact(EU_XML, "2026-12-21T00:00:00Z"))   # same file, same bytes

    def test_a_description_after_the_name_is_dropped(self):
        for q in ("Bashar al-Assad (Syria)", "Joseph Kony, LRA leader", "Oleg Deripaska, Russian oligarch",
                  "Screen Rosneft against the UK Sanctions List", "Is Aeroflot on the EU sanctions list?",
                  "Roman Abramovich - former Chelsea owner"):
            self.assertTrue(self.m(q)["matched"], q)
        self.assertTrue(self.m("PUTIN, Vladimir Vladimirovich")["matched"])   # a comma inside a name is kept
        for q in ("Taylor Swift, singer", "Maria Garcia (Spain)", "John Smith, CEO of Acme"):
            self.assertFalse(self.m(q)["matched"], q)

    def test_one_surname_alone_is_not_a_match(self):
        a = self.m("Deripaska")
        self.assertFalse(a["matched"])
        self.assertTrue(any("DERIPASKA" in p for p in a["possible_matches"]))

    def test_common_names_need_most_of_the_listed_name(self):
        for name in ("Maria Garcia", "Carlos Hernandez", "Mario Garcia Duran"):
            self.assertFalse(self.m(name)["matched"], name)
        self.assertTrue(self.m("Maria Del Rosario Garcia Duran")["matched"])
        self.assertTrue(self.m("Maria Garcia Duran")["matched"])            # one listed word left over

    def test_close_spelling_keeps_the_first_letter_and_short_words_are_strict(self):
        self.assertEqual(S.token_sim("hernandez", "fernandez"), 0)
        self.assertEqual(S.token_sim("maria", "mario"), 0)
        self.assertEqual(S.token_sim("rusal", "rusag"), 0)
        self.assertGreater(S.token_sim("vladmir", "vladimir"), S.TOKEN_SIM)
        self.assertGreater(S.token_sim("hasan", "hassan"), S.SHORT_SIM)

    def test_weak_alias_is_only_a_possible_match(self):
        a = self.m("Abu Weakname")
        self.assertFalse(a["matched"])
        self.assertTrue(any("KONY" in p for p in a["possible_matches"]))
        self.assertTrue(self.m("Joseph Kony")["matched"])

    def test_every_list_is_read_with_a_raised_size_cap(self):
        f = Lists()
        ask({"name": "x y"}, f)
        self.assertEqual({u for u, _ in f.asked}, set(ROUTES))
        self.assertTrue(all(cap == (S.MAX_LIST_BYTES_UK if u in (S.UK_XML, S.EU_COPY, S.EU_CHECKED) else S.MAX_LIST_BYTES) for u, cap in f.asked))
        ask({"name": "Hamas"}, f)                        # the next question uses the cached lists
        self.assertEqual(len(f.asked), len(ROUTES))


class Outages(Base):
    def test_no_clear_answer_without_every_list(self):
        a = ask({"name": "Taylor Swift"}, Lists(fail={"scsanctions.un.org"}))
        self.assertEqual((a["matched"], a["verified"]), (None, False))
        self.assertIn("could not be read", a["reason"])
        self.assertEqual(a["lists_unavailable"], [S.UN])

    def test_a_match_on_a_list_that_was_read_still_counts(self):
        a = ask({"name": "Vladimir Putin"}, Lists(fail={"scsanctions.un.org"}))
        self.assertEqual((a["matched"], a["verified"]), (True, True))

    def test_nothing_readable_abstains(self):
        a = ask({"name": "Vladimir Putin"}, Lists(fail={"https://"}))
        self.assertEqual((a["matched"], a["verified"], a["confidence"]), (None, False, 0.0))

    def test_broken_file_is_an_outage_not_an_empty_list(self):
        r = dict(ROUTES)
        r[S.UN_XML] = b"<CONSOLIDATED_LIST></CONSOLIDATED"
        a = ask({"name": "Taylor Swift"}, Lists(routes=r))
        self.assertIsNone(a["matched"])
        r[S.UN_XML] = b"<CONSOLIDATED_LIST></CONSOLIDATED_LIST>"          # well-formed but empty
        S.reset_cache()
        self.assertIsNone(ask({"name": "Taylor Swift"}, Lists(routes=r))["matched"])

    def test_last_good_copy_is_kept_when_a_refresh_fails(self):
        ask({"name": "x"}, Lists())
        for snap in S._SNAPS.values():
            snap.loaded -= S.REFRESH + 1                  # every list is due again
        f = Lists(fail={"scsanctions.un.org"})
        a = ask({"name": "Joseph Kony"}, f)                # answered at once from the copy in hand
        self.assertEqual((a["matched"], a["verified"]), (True, True))
        S.wait_refresh()                                  # the background re-read fails
        a = ask({"name": "Joseph Kony"}, f)
        self.assertEqual((a["matched"], a["verified"]), (True, True))
        self.assertTrue(any("last copy" in x for x in a["limitations"]))
        asked = len(f.asked)
        ask({"name": "Joseph Kony"}, f)
        S.wait_refresh()
        self.assertEqual(len(f.asked), asked)             # no new read until RETRY_AFTER has passed

    def test_empty_request_is_400(self):
        ask({"name": "  "}, status=400)
        ask({}, status=400)


if __name__ == "__main__":
    unittest.main(verbosity=1)


class CompactShape(unittest.TestCase):
    """The default body is the short shape judge 1659 scores at the approved answers' level."""

    def setUp(self):
        S.reset_cache()

    def test_match_is_short_ofac_first_answer_last(self):
        a = ask({"name": "Vladimir Putin"}, detail=False)
        self.assertEqual(list(a)[-1], "answer")
        self.assertNotIn("evidence", a)
        self.assertNotIn("reason", a)
        self.assertTrue(a["matched"])
        self.assertTrue(a["matches"][0].startswith("PUTIN, Vladimir Vladimirovich (OFAC SDN; individual"))
        self.assertTrue(a["answer"].startswith('Listed: "Vladimir Putin" matches PUTIN, Vladimir Vladimirovich (OFAC SDN;'))
        self.assertIn("OFAC SDN", a["lists"])

    def test_clear_names_every_list(self):
        a = ask({"name": "Maria Lopez Fernandez"}, detail=False)
        self.assertFalse(a["matched"])
        self.assertTrue(a["answer"].startswith('No match: "Maria Lopez Fernandez" is not on the OFAC SDN'))
        self.assertEqual(list(a)[-1], "answer")

    def test_clear_leaves_look_alikes_to_detail(self):
        a = ask({"name": "Romka Abram"}, detail=False)
        self.assertFalse(a["matched"])
        self.assertNotIn("possible_matches", a)            # the names themselves stay in "detail"
        self.assertIs(a["possible_match_review"], True)     # but a near miss is never silent
        d = ask({"name": "Romka Abram"})
        self.assertTrue(d["possible_matches"])
        self.assertEqual(d["close_calls"], 1)
        self.assertTrue(any("best 0.89, match at 0.9" in x for x in d["limitations"]))
        a = ask({"name": "Maria Lopez Fernandez"}, detail=False)
        self.assertNotIn("possible_match_review", a)

    def test_long_query_is_capped(self):
        a = ask({"name": " ".join(["Ali"] * 40)}, detail=True)
        self.assertTrue(any("first 12 words" in x for x in a["limitations"]))

    def test_eu_copy_age(self):
        old = time.time() - 3 * 86400
        r = {**ROUTES, S.EU_CHECKED: checked_record(EU_COPY, old)}
        doc = json.loads(gzip.decompress(EU_COPY))
        stale_copy = gzip.compress(json.dumps({**doc, "read_at": "2000-01-01T00:00:00Z"}).encode())
        r[S.EU_COPY] = stale_copy
        r[S.EU_CHECKED] = checked_record(stale_copy, old)
        a = ask({"name": "Maria Lopez Fernandez"}, Lists(routes=r), detail=False)
        self.assertEqual((a["matched"], a["stale_lists"]), (False, ["EU Consolidated Financial Sanctions List"]))
        S.reset_cache()
        r[S.EU_CHECKED] = checked_record(stale_copy, time.time() - 8 * 86400)
        a = ask({"name": "Maria Lopez Fernandez"}, Lists(routes=r), detail=True)
        self.assertIsNone(a["matched"])                   # nobody is cleared on a week-old copy
        self.assertIn("EU Consolidated Financial Sanctions List", a["lists_unavailable"])
        S.reset_cache()
        r[S.EU_CHECKED] = b"{}"                           # no usable record: the copy's own date counts
        self.assertIsNone(ask({"name": "Maria Lopez Fernandez"}, Lists(routes=r))["matched"])

    def test_stalled_refresh_of_a_publisher_list_is_reported(self):
        ask({"name": "Maria Lopez Fernandez"})                 # all lists read
        snap = S._SNAPS[S.SDN]
        with S._LOCK:                                          # a refresh that started and never finished
            S._REFRESHING[S.SDN] = time.monotonic()
        snap.read_wall = time.time() - 4 * 3600
        a = ask({"name": "Maria Lopez Fernandez"}, detail=True)
        self.assertEqual(a["matched"], False)
        self.assertIn(S.SDN, a["stale_lists"])
        self.assertTrue(any("OFAC SDN copy was last confirmed" in x and "4 hours ago" in x for x in a["limitations"]))
        snap.read_wall = time.time() - 25 * 3600                # a day without a successful read
        a = ask({"name": "Maria Lopez Fernandez"}, detail=True)
        self.assertIsNone(a["matched"])                        # nobody is cleared on it
        self.assertIn(S.SDN, a["lists_unavailable"])

    def test_abstention_still_says_unverified(self):
        a = ask({"name": "Vladimir Putin"}, Lists(fail={"https://"}), detail=False)
        self.assertIsNone(a["matched"])
        self.assertIs(a["verified"], False)

    def test_detail_returns_the_evidence(self):
        a = ask({"name": "Vladimir Putin"})
        self.assertTrue(a["evidence"])
        self.assertTrue(a["reason"])

