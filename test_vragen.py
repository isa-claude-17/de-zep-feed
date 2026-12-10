"""Test de vraag van de dag (Thuispubquiz): alleen tonen = ja, geen dubbele, inlogpagina geeft een fout,
elke dag één vraag en een hele ronde lang geen herhaling (python test_vragen.py)."""
import datetime as dt
import pathlib
import tempfile

import bouw_feed as b

SHEET = """vraag,soort,tonen
Wat is de hoofdstad van Kazachstan?,algemeen,ja
Wat is de hoofdstad van Kazachstan?,algemeen,ja
Een vraag die niet mag,persoonlijk,nee
Nog even nakijken,persoonlijk,nakijken
"Welke kleur, precies?",persoonlijk, JA
Hoeveel mensen hebben op de maan gelopen?,algemeen,ja
,algemeen,ja
"""


def test():
    lijst = b.lees_vragen(SHEET)
    assert lijst == ["Wat is de hoofdstad van Kazachstan?", "Welke kleur, precies?", "Hoeveel mensen hebben op de maan gelopen?"], lijst

    # een inlogpagina of lege tabel is een fout, geen kaart
    for slecht in ("<!doctype html><html><title>Inloggen</title>", "vraag,soort,tonen\nx,algemeen,nee\n"):
        try:
            b.lees_vragen(slecht)
        except ValueError:
            pass
        else:
            raise AssertionError("had een fout moeten geven")

    # een ronde lang geen herhaling, en per dag dezelfde vraag
    n = len(lijst)
    start = dt.date(2026, 12, 14).toordinal() // n * n          # begin van een ronde
    dag = dt.date.fromordinal(start)
    getoond = [b.kies_vraag(lijst, dag + dt.timedelta(days=i)) for i in range(n)]
    assert sorted(getoond) == sorted(lijst), getoond
    assert b.kies_vraag(lijst, dag) == b.kies_vraag(lijst, dag)

    # de kaart zelf, met een Sheet in een bestand en met alleen het reservebestand
    map_ = pathlib.Path(tempfile.mkdtemp())
    (map_ / "sheet.csv").write_text(SHEET, encoding="utf-8")
    bron = {"id": "vraag", "naam": "Thuispubquiz", "bestand": "vragen.csv"}
    inst = {"_vandaag": dt.date(2026, 12, 14), "_vragen": str(map_ / "sheet.csv")}
    k = b.vragen(bron, inst)
    assert k["type"] == "vraag" and k["naam"] == "Thuispubquiz" and k["tekst"] in lijst and k["dag"] == "2026-12-14", k
    k2 = b.vragen(bron, {"_vandaag": dt.date(2026, 12, 14)})      # zonder link: reservebestand, alleen algemeen
    assert k2["tekst"] in b.lees_vragen((b.MAP / "vragen.csv").read_text(encoding="utf-8")), k2
    assert "persoonlijk" not in (b.MAP / "vragen.csv").read_text(encoding="utf-8")

    # ligt de Sheet plat (kapotte link), dan blijft de vraag van vandaag staan
    inst = {"_vandaag": dt.date(2026, 12, 14), "_vragen": str(map_ / "bestaat_niet.csv"),
            "_oud": {"vraag": {"type": "vraag", "id": "vraag", "tekst": "Oude vraag van vandaag", "dag": "2026-12-14"}}}
    assert b.vragen(bron, inst)["tekst"] == "Oude vraag van vandaag"
    print("test_vragen ok:", n, "vragen, reserve", len(b.lees_vragen((b.MAP / "vragen.csv").read_text(encoding="utf-8"))))


if __name__ == "__main__":
    test()
