import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from normalize import (  # noqa: E402
    category_slug,
    clean_address,
    clean_district,
    clean_title,
    extract_phones,
    observations_html,
    parse_date,
    parse_day_hours,
    parse_free,
    parse_hours,
    parse_language,
    plain_to_html,
    repair_url,
    sanitize_html,
    title_from_json,
)


class DatesTest(unittest.TestCase):
    def test_formats_seen_in_feed(self):
        self.assertEqual(parse_date("10-12-2026"), date(2026, 12, 10))
        self.assertEqual(parse_date("2026-07-09 12:04:05"), date(2026, 7, 9))
        self.assertEqual(parse_date("2026-12-10"), date(2026, 12, 10))
        self.assertEqual(parse_date("2026-12-01 00:00:00"), date(2026, 12, 1))
        self.assertEqual(parse_date(" 01/01/2026 "), date(2026, 1, 1))

    def test_corrupt_or_empty_dates(self):
        for value in ("2-01-6--20", "7-09-6--20", "", None, "31-02-2026", "mañana"):
            self.assertIsNone(parse_date(value), value)


class HoursTest(unittest.TestCase):
    def test_variants_from_fixtures(self):
        cases = {
            "21:00": ("21:00", None),
            "20:00/19:00": ("20:00", None),
            "18:30/18:00": ("18:30", None),
            "11:00-13:00": ("11:00", "13:00"),
            "Día 10, 20:30. Día 11, 19:30/20:30": ("20:30", None),
            "18:00. Astelehenetik ostegunera / De lunes a jueves  ": ("18:00", None),
            "21:00. Ostiral eta larunbatetan / Los viernes y sábados. ": ("21:00", None),
            "17:00. Larunbatetan / Sábados: 11:30": ("17:00", None),
            "9:30": ("09:30", None),
            "": (None, None),
            None: (None, None),
            "Consultar horario": (None, None),
        }
        for text, expected in cases.items():
            self.assertEqual(parse_hours(text), expected, text)

    def test_day_specific_hours(self):
        result = parse_day_hours("Día 10, 20:30. Día 11, 19:30/20:30", date(2026, 12, 10), date(2026, 12, 11))
        self.assertEqual(result, {"2026-12-10": ["20:30"], "2026-12-11": ["19:30", "20:30"]})

    def test_day_specific_hours_across_month(self):
        result = parse_day_hours("Día 31, 20:00. Día 1, 18:00", date(2026, 12, 31), date(2027, 1, 1))
        self.assertEqual(result, {"2026-12-31": ["20:00"], "2027-01-01": ["18:00"]})

    def test_no_day_pattern(self):
        self.assertIsNone(parse_day_hours("21:00", date(2026, 12, 10), date(2026, 12, 10)))


class TitlesTest(unittest.TestCase):
    def test_json_title_restores_spaces(self):
        xml = "Kontzertua. “Bublé ChristmasTribute”. Red Velvet"
        json_title = "Kontzertua. “Bublé Christmas\r\nTribute”. Red Velvet"
        self.assertEqual(title_from_json(xml, json_title), "Kontzertua. “Bublé Christmas Tribute”. Red Velvet")

    def test_json_title_ignored_if_text_differs(self):
        self.assertEqual(title_from_json("Kontzertua. Merino.", "Otro título"), "Kontzertua. Merino.")
        self.assertEqual(title_from_json("Kontzertua.", None), "Kontzertua.")

    def test_glued_sentences_and_place_prefix(self):
        self.assertEqual(clean_title("Kafe Antzokia.Kontzertua. Etzakit.", "Kafe Antzokia"), "Kontzertua. Etzakit.")
        self.assertEqual(clean_title("Cotton Club Bilbao.Kontzertua. Merino."), "Cotton Club Bilbao. Kontzertua. Merino.")
        self.assertEqual(clean_title("BilboRock. Konbo kontzertua", "Bilborock"), "Konbo kontzertua")

    def test_place_prefix_kept_if_nothing_left(self):
        self.assertEqual(
            clean_title("Artxandako Funikularra / Funicular de Artxanda. ", "Artxandako Funikularra / Funicular de Artxanda"),
            "Artxandako Funikularra / Funicular de Artxanda.",
        )

    def test_slashes(self):
        self.assertEqual(clean_title("Antzerkia /Teatro."), "Antzerkia / Teatro.")
        self.assertEqual(clean_title("Gabongune (nacidas/os entre 2015-2023)"), "Gabongune (nacidas/os entre 2015-2023)")
        self.assertEqual(clean_title("Red Velvet Big Band. /"), "Red Velvet Big Band.")

    def test_closing_quote_used_as_opening(self):
        self.assertEqual(clean_title("EUSKAL MUSEOA. Ra Asensi. ”Uhinak / Ondas”."), "EUSKAL MUSEOA. Ra Asensi. ”Uhinak / Ondas”.")

    def test_entities_and_whitespace(self):
        self.assertEqual(clean_title("  Club&nbsp;de   lectura  "), "Club de lectura")
        self.assertIsNone(clean_title("   "))


class FieldsTest(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(category_slug("Música"), "musica")
        self.assertEqual(category_slug("Musika"), "musica")
        self.assertEqual(category_slug("Jornada, Conferencia, Congreso"), "conferencias")
        self.assertEqual(category_slug("Haurrentzako Ekitaldiak"), "infantiles")
        self.assertEqual(category_slug("Ikastaroak, Bekak, Tailerrak"), "cursos-talleres")
        self.assertIsNone(category_slug("Deportes"))
        self.assertIsNone(category_slug(""))

    def test_address(self):
        self.assertEqual(clean_address("Calle Telleria 27 48004 Bilbao"), "Calle Telleria 27 48004 Bilbao")
        self.assertEqual(clean_address("Alameda Mazarredo, 33"), "Alameda Mazarredo, 33")
        self.assertIsNone(clean_address("Cotton Club Bilbao"))
        self.assertIsNone(clean_address(""))

    def test_district(self):
        self.assertEqual(clean_district("Abando"), "Abando")
        self.assertIsNone(clean_district("Bilbao"))
        self.assertIsNone(clean_district(""))
        self.assertIsNone(clean_district(None))

    def test_legend(self):
        self.assertTrue(parse_free("Evento gratuito"))
        self.assertTrue(parse_free("Doako jarduera"))
        self.assertFalse(parse_free("Evento de pago"))
        self.assertFalse(parse_free("Saio ordaindua"))
        self.assertIsNone(parse_free(""))
        self.assertEqual(parse_language("Evento en castellano"), "es")
        self.assertEqual(parse_language("Evento en euskera"), "eu")
        self.assertEqual(parse_language("Evento biling&uuml;e (Euskera y Castellano)"), "bilingue")
        self.assertEqual(parse_language("Evento bilingüe (Euskera y Castellano)"), "bilingue")
        self.assertEqual(parse_language("Saio elebiduna (euskara eta gaztelania)"), "bilingue")
        self.assertEqual(parse_language("Saioa gaztelaniaz"), "es")
        self.assertEqual(parse_language("Euskarazko jarduera"), "eu")
        self.assertIsNone(parse_language(""))


class HtmlTest(unittest.TestCase):
    def test_repair_glued_url(self):
        self.assertEqual(
            repair_url("https://www.bilbao.eushttp://www.bilbao.net/cs/Satellite?cid=1&amp;language=es"),
            "http://www.bilbao.net/cs/Satellite?cid=1&language=es",
        )
        self.assertIsNone(repair_url("javascript:alert(1)"))
        self.assertEqual(repair_url("tel:944010010"), "tel:944010010")

    def test_sanitize_allowlist_and_links(self):
        raw = (
            '<p>Hola <span class="negrita">mundo</span>&nbsp;</p><p>&nbsp;</p>'
            '<div class="x"><ul>\t<li><a href=\\"https://www.bilbao.eushttp://www.bilbao.net/a\\" target=\\"_blank\\">Info</a></li></ul></div>'
            '<script>alert(1)</script><img src="x.png" onerror="alert(1)"><p onclick="x()">Fin</p>'
        )
        out, links = sanitize_html(raw)
        self.assertEqual(
            out,
            '<p>Hola <strong>mundo</strong></p>'
            '<ul><li><a href="http://www.bilbao.net/a" target="_blank" rel="noopener noreferrer">Info</a></li></ul>'
            '<p>Fin</p>',
        )
        self.assertEqual(links, [{"url": "http://www.bilbao.net/a", "texto": "Info"}])

    def test_sanitize_drops_unsafe_link_but_keeps_text(self):
        out, links = sanitize_html('<p><a href="javascript:alert(1)">pulsa</a></p>')
        self.assertEqual(out, "<p>pulsa</p>")
        self.assertEqual(links, [])

    def test_sanitize_wraps_loose_text_and_empty(self):
        self.assertEqual(sanitize_html("Texto suelto<p>Párrafo</p>")[0], "<p>Texto suelto</p><p>Párrafo</p>")
        self.assertEqual(sanitize_html("<p>&nbsp;</p><p> </p>")[0], None)
        self.assertEqual(sanitize_html("")[0], None)

    def test_plain_text_paragraphs(self):
        self.assertEqual(
            plain_to_html("Primer sábado del mes en castellano, 10:00.Euskarazko taldeekin adostuko da data eta ordua."),
            "<p>Primer sábado del mes en castellano, 10:00.</p><p>Euskarazko taldeekin adostuko da data eta ordua.</p>",
        )
        self.assertEqual(
            plain_to_html("- Euskeraz: astelehenetan.- En castellano: martes."),
            "<p>- Euskeraz: astelehenetan.</p><p>- En castellano: martes.</p>",
        )

    def test_observations_use_json_html_only_if_text_matches(self):
        xml_text = "Hola mundo.Adiós."
        good_json = "<p>Hola <span class=\\\"negrita\\\">mundo</span>.</p><p>Adiós.</p>"
        stale_json = "<p>Descripción de otro evento.</p>"
        self.assertEqual(observations_html(xml_text, good_json), good_json)
        self.assertEqual(observations_html(xml_text, stale_json), "<p>Hola mundo.</p><p>Adiós.</p>")
        self.assertIsNone(observations_html("", stale_json))  # el arrastre no se cuela si el XML está vacío

    def test_phones(self):
        self.assertEqual(extract_phones("Informazioa + Erreserbak: 94 401 00 10 / 010"), ["944010010", "010"])
        self.assertEqual(extract_phones("Teléfono 010 / 944 010 010 (8:00-20:00h)"), ["944010010", "010"])
        self.assertEqual(extract_phones("94 608 55 00 -- http://www.itsasmuseum.eus"), ["946085500"])
        self.assertEqual(extract_phones("nacidos entre 2015-2023, cid=1279172709971"), [])


if __name__ == "__main__":
    unittest.main()
