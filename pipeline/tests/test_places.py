"""Lugar de cada evento en la agenda: «Varios lugares» y lugar deducido del texto (SPECS §4.5, §12)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import build_data  # noqa: E402
from geocode import Geocoder, load_places  # noqa: E402

PLACES = {
    "lugares": [
        {"id": "institut-francais", "nombre": "Institut français de Bilbao", "alias": ["Instituto Francés"],
         "coords": [43.26714, -2.92685], "distrito": "Uribarri"},
        {"id": "sala-bbk", "nombre": "Sala BBK", "nombre_eu": "BBK Aretoa", "alias": [],
         "coords": [43.26189, -2.93082], "distrito": "Abando"},
        {"id": "arenal", "nombre": "El Arenal", "nombre_eu": "Areatza", "alias": ["Arenal"],
         "coords": [43.26079, -2.9234], "distrito": "Ibaiondo", "deducir": False},
        {"id": "bilborock", "nombre": "Bilborock", "alias": [], "coords": [43.25576, -2.92875], "distrito": "Ibaiondo"},
    ]
}


def geocoder() -> Geocoder:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lugares.json"
        path.write_text(json.dumps(PLACES), encoding="utf-8")
        places = load_places(path)
    return Geocoder(places=places, cache={}, offline=True)


def event(eid, title, description=None, *, fuente="kulturklik", categoria="cine", lugar=None, direccion=None):
    return {
        "id": eid,
        "fuente": fuente,
        "categoria": categoria,
        "titulo": {"es": title, "eu": title},
        "descripcion_html": {"es": description, "eu": description} if description else None,
        "lugar": {"es": lugar, "eu": lugar} if lugar else None,
        "direccion": {"es": direccion, "eu": direccion} if direccion else None,
        "distrito": None,
        "coords": None,
        **build_data._PLACE_FLAGS_DEFAULT,
    }


def locate(*events):
    report = build_data.Report()
    build_data.locate_events(list(events), geocoder(), report)
    return report


class MultiVenueTest(unittest.TestCase):
    def test_festivals_without_place(self):
        self.assertTrue(build_data.is_multi_venue(event("1", "Programa Mendi Film Festival 2026", categoria="festival")))
        self.assertTrue(build_data.is_multi_venue(event("2", "Egitaraua Zinetika 2026", categoria="festival")))
        # Cualquier festival sin lugar, empiece o no por «Programa»
        self.assertTrue(build_data.is_multi_venue(event("3", "Zinetxiki 2026 - Festival", categoria="festival")))
        self.assertTrue(build_data.is_multi_venue(event("3b", "FAKA 2026 - Feria de Fanzine", categoria="festival")))
        # Las fiestas «Programa …» no son festival: no se marcan
        self.assertFalse(build_data.is_multi_venue(event("4", "Programa de Santo Tomás", categoria="fiestas")))
        # Una exposición dentro de un festival tampoco
        self.assertFalse(build_data.is_multi_venue(
            event("4b", 'Mendi Film Festival 2026: "CVCEPHOTO CONTEST 2026"', categoria="exposiciones")))
        # Con lugar, no son «varios lugares»
        self.assertFalse(build_data.is_multi_venue(event("5", "Programa Gizazinea 2026", categoria="festival",
                                                         lugar="Bilborock")))

    def test_parades_but_not_routes(self):
        parade = "Desfile Olentzero y Mari Domingi 2026 en Bilbao (recorrido y recepción)"
        self.assertTrue(build_data.is_multi_venue(event("1", parade, categoria="otros")))
        self.assertTrue(build_data.is_multi_venue(event("2", "Olentzeroren kalejira", categoria="otros")))
        # Cada entrada de la Ruta de los Belenes es una parada: no se marca
        self.assertFalse(build_data.is_multi_venue(
            event("3", "Ruta de los Belenes por Bilbao 2026/27: La Encarnación de Atxuri", categoria="otros")))
        # Con lugar, no
        self.assertFalse(build_data.is_multi_venue(event("4", "Desfile de moda", categoria="otros", lugar="Bilborock")))

    def test_municipal_programs_without_place(self):
        self.assertTrue(build_data.is_multi_venue(
            event("6", "Red de Caminantes de diciembre", fuente="ayuntamiento", categoria="programas")))
        self.assertFalse(build_data.is_multi_venue(
            event("7", "Visitas guiadas", fuente="ayuntamiento", categoria="programas", direccion="Plaza Ernesto Erkoreka 1")))
        self.assertFalse(build_data.is_multi_venue(event("8", "Exposición", fuente="ayuntamiento", categoria="exposiciones")))

    def test_flag_is_set_and_counted(self):
        program = event("1", "Programa Mendi Film Festival 2026", "Proyecciones en Bilborock", categoria="festival")
        report = locate(program)
        self.assertTrue(program["varios_lugares"])
        # No se deduce lugar de un programa, aunque la descripción nombre uno
        self.assertIsNone(program["lugar"])
        self.assertFalse(program["lugar_deducido"])
        self.assertEqual(report.multi_venue, 1)


class DeducedPlaceTest(unittest.TestCase):
    def test_one_place_in_description(self):
        e = event("1", "zinetxiki 2026: Sesión Especial Zinekin",
                  "<p>El <strong>Instituto Francés</strong> acogerá el 12 de diciembre una sesión especial.</p>")
        report = locate(e)
        self.assertEqual(e["lugar"], {"es": "Institut français de Bilbao", "eu": "Institut français de Bilbao"})
        self.assertTrue(e["lugar_deducido"])
        self.assertEqual((e["coords"], e["distrito"]), ([43.26714, -2.92685], "Uribarri"))
        self.assertEqual(report.deduced, [("zinetxiki 2026: Sesión Especial Zinekin", "Institut français de Bilbao")])

    def test_one_place_in_title_uses_basque_name(self):
        e = event("1", "Concierto de Navidad en la Sala BBK")
        locate(e)
        self.assertEqual(e["lugar"], {"es": "Sala BBK", "eu": "BBK Aretoa"})

    def test_landmark_is_never_deduced(self):
        # «… la iglesia de San Nicolás, en el Arenal …»: punto de referencia, no el lugar del evento
        e = event("1", "Ruta de los Belenes: La Encarnación de Atxuri",
                  "<p>Durante doce años, en el entorno de la iglesia de San Nicolás en el Arenal.</p>")
        locate(e)
        self.assertIsNone(e["lugar"])

    def test_several_places(self):
        e = event("1", "Gira", "<p>El 12 en Bilborock y el 20 en el Instituto Francés.</p>")
        locate(e)
        self.assertEqual((e["lugar"], e["coords"], e["lugar_deducido"]), (None, None, False))

    def test_no_place(self):
        e = event("1", "CANDLELIGHT Bilbao", "<p>Conciertos a la luz de las velas.</p>")
        report = locate(e)
        self.assertEqual((e["lugar"], e["coords"], e["lugar_deducido"]), (None, None, False))
        self.assertEqual(report.deduced, [])

    def test_no_deduction_for_parades_and_routes(self):
        parade = event("1", "Desfile Olentzero y Mari Domingi 2026 en Bilbao (recorrido y recepción)",
                       "<p>Recepción en Bilborock.</p>", categoria="otros")
        route = event("2", "Ruta de los Belenes: La Encarnación de Atxuri", "<p>Antes, en Bilborock.</p>",
                      categoria="otros")
        report = locate(parade, route)
        self.assertEqual((parade["lugar"], parade["varios_lugares"]), (None, True))
        self.assertEqual((route["lugar"], route["varios_lugares"], route["coords"]), (None, False, None))
        self.assertEqual(report.deduced, [])

    def test_only_kulturklik_without_place_and_not_festivals(self):
        municipal = event("1", "Charla", "<p>En Bilborock</p>", fuente="ayuntamiento")
        with_place = event("2", "Charla", "<p>En Bilborock</p>", lugar="Instituto Francés")
        festival = event("3", "ITURFEST 2026", "<p>Inauguración en Bilborock</p>", categoria="festival")
        locate(municipal, with_place, festival)
        self.assertIsNone(municipal["lugar"])
        self.assertEqual((with_place["lugar"]["es"], with_place["lugar_deducido"]), ("Instituto Francés", False))
        self.assertIsNone(festival["lugar"])


class ValidationAndSavedTest(unittest.TestCase):
    def test_flags_must_be_booleans(self):
        e = {**event("1", "X", lugar="Bilborock"), "inicio": "2026-12-12", "fin": "2026-12-12",
             "enlaces": {"es": [], "eu": []}, "imagenes": [], "idioma": None, "gratuito": None, "estado": None}
        agenda = {"version": 2, "generado": "x", "fecha_feed": "2026-12-12", "fuente": {}, "eventos": [e]}
        self.assertEqual(build_data.validate_agenda(agenda), [])
        e["varios_lugares"] = "sí"
        self.assertTrue(any("varios_lugares" in err for err in build_data.validate_agenda(agenda)))

    def test_deduced_place_is_not_reused_as_municipal_data(self):
        # Si mañana no responde el feed municipal, el lugar deducido no pasa por dato del XML
        previous = {
            "version": 2, "generado": "x", "fecha_feed": "2026-12-12", "fecha_ayuntamiento": "2026-12-12", "fuente": {},
            "eventos": [
                {**event("k1", "A", lugar="Institut français de Bilbao"), "lugar_deducido": True,
                 "ficha_url": {"es": "https://www.bilbao.eus/a", "eu": "https://www.bilbao.eus/a"}, "fin": "2026-12-31"},
                {**event("k2", "B", lugar="Bilborock"),
                 "ficha_url": {"es": "https://www.bilbao.eus/b", "eu": "https://www.bilbao.eus/b"}, "fin": "2026-12-31"},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "agenda.json"
            build_data.write_agenda(previous, out)
            saved = build_data.saved_municipal(out, build_data.date(2026, 12, 13), build_data.Report())
        self.assertIsNone(saved.extras["k1"]["lugar"])
        self.assertEqual(saved.extras["k2"]["lugar"]["es"], "Bilborock")


if __name__ == "__main__":
    unittest.main()
