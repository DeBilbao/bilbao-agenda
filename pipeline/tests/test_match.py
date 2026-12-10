import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from match import match_events  # noqa: E402
from sources import parse_xml_events  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _event(id_, tipo="Música", hora="21:00", desde="10-12-2026", hasta="10-12-2026", titulo="Kontzertua"):
    return {"id": id_, "tipo": tipo, "hora": hora, "fechaDesde": desde, "fechaHasta": hasta, "titulo": titulo}


class MatchFixturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es = parse_xml_events((FIXTURES / "AgendaMunicipal.xml").read_bytes())
        cls.eu = parse_xml_events((FIXTURES / "AgendaMunicipal_eu.xml").read_bytes())

    def test_all_fixture_events_are_paired_by_position(self):
        pairs = match_events(self.es, self.eu)
        self.assertEqual(len(pairs), 29)
        for i, (es, eu) in enumerate(zip(self.es, pairs)):
            self.assertIs(eu, self.eu[i], es["titulo"])

    def test_ids_differ_between_languages(self):
        self.assertEqual(self.es[0]["id"], "1279251721325")
        self.assertEqual(self.eu[0]["id"], "1279251721850")

    def test_shuffled_eu_feed_still_pairs(self):
        shuffled = list(reversed(self.eu))
        pairs = match_events(self.es, shuffled)
        for i, eu in enumerate(pairs):
            self.assertIs(eu, self.eu[i], self.es[i]["titulo"])


class MatchUnitTest(unittest.TestCase):
    def test_corrupt_eu_dates_are_ignored(self):
        es = [_event("1", desde="2026-01-01 10:00:00", hasta="2026-12-31 10:00:00")]
        eu = [_event("a", tipo="Musika", desde="1-01-6--20", hasta="2-31-6--20")]
        self.assertIs(match_events(es, eu)[0], eu[0])

    def test_different_hour_breaks_positional_pair(self):
        es = [_event("1", hora="21:00"), _event("2", hora="19:00")]
        eu = [_event("b", hora="19:00"), _event("a", hora="21:00")]
        pairs = match_events(es, eu)
        self.assertEqual(pairs[0]["id"], "a")
        self.assertEqual(pairs[1]["id"], "b")

    def test_missing_eu_event_returns_none(self):
        es = [_event("1"), _event("2", tipo="Exposiciones", hora="")]
        eu = [_event("a")]
        pairs = match_events(es, eu)
        self.assertEqual(pairs[0]["id"], "a")
        self.assertIsNone(pairs[1])

    def test_ambiguous_candidates_pick_most_similar_title(self):
        es = [_event("1", titulo="Kontzertua. Hard GZ."), _event("2", titulo="Kontzertua. Etzakit."), _event("3")]
        eu = [_event("b", titulo="Kontzertua. Etzakit."), _event("a", titulo="Kontzertua. Hard GZ.")]
        pairs = match_events(es, eu)
        self.assertEqual(pairs[0]["id"], "a")
        self.assertEqual(pairs[1]["id"], "b")


if __name__ == "__main__":
    unittest.main()
