"""Test de eigen verjaardagen op "On this day - born". Alle namen hier zijn verzonnen."""
import datetime as dt
import pathlib
import tempfile

import bouw_feed as b

CSV = """naam,dag,maand
Testpersoon Een,13,12
Testpersoon Twee,13,december
Schrikkel,29,2
Zonder datum,,
Fout,31,4
"""
BRON = {"id": "geboren", "koppen": 5}


def kaart():
    return {"type": "lijst", "id": "geboren", "naam": "On this day - born", "ts": 1, "koppen": 5,
            "items": [{"j": str(1900 + i), "t": f"Bekend {i}"} for i in range(5)]}


def inst(pad, dag, oud=None):
    return {"_verjaardagen": pad, "_vandaag": dag, "_oud": {"geboren": oud} if oud else {}}


def test():
    f = pathlib.Path(tempfile.mkdtemp()) / "v.csv"
    f.write_text(CSV, encoding="utf-8")
    dag = dt.date(2026, 12, 13)

    k = b.met_verjaardagen(kaart(), BRON, inst(str(f), dag))
    assert [i["j"] for i in k["items"][:2]] == ["JARIG", "JARIG"]
    assert k["items"][0]["t"] == "Hiep hiep hoera, Testpersoon Een!"
    assert len(k["items"]) == 5 and len(k["bekend"]) == 5

    # nog een run op dezelfde dag: niets dubbel
    assert b.met_verjaardagen(k, BRON, inst(str(f), dag))["items"] == k["items"]

    # dag erna, met de bewaarde kaart: alle 5 bekende namen weer terug, niemand jarig
    na = b.met_verjaardagen(k, BRON, inst(str(f), dt.date(2026, 12, 14)))
    assert na["items"] == kaart()["items"] and "bekend" not in na and "jarig" not in na

    # Sheet even onbereikbaar: de jarigen van vandaag blijven staan, die van gisteren niet
    weg = str(f.parent / "bestaat-niet.csv")
    assert b.met_verjaardagen(k, BRON, inst(weg, dag, k))["items"] == k["items"]
    assert b.met_verjaardagen(k, BRON, inst(weg, dt.date(2026, 12, 14), k))["items"] == kaart()["items"]

    # een inlogpagina in plaats van CSV (Sheet niet gedeeld)
    h = f.parent / "login.html"
    h.write_text("<!DOCTYPE html><html></html>", encoding="utf-8")
    assert b.met_verjaardagen(kaart(), BRON, inst(str(h), dag))["items"] == kaart()["items"]

    # 29 februari
    assert b.jarigen(b.lees_verjaardagen(CSV), dt.date(2027, 2, 28)) == ["Schrikkel"]
    assert b.jarigen(b.lees_verjaardagen(CSV), dt.date(2028, 2, 28)) == []
    assert b.jarigen(b.lees_verjaardagen(CSV), dt.date(2028, 2, 29)) == ["Schrikkel"]

    # gewone deellink wordt het CSV-adres
    assert b.csv_adres("https://docs.google.com/spreadsheets/d/AbC_-1/edit?usp=sharing") == \
        "https://docs.google.com/spreadsheets/d/AbC_-1/export?format=csv"
    print("test_verjaardagen ok")


if __name__ == "__main__":
    test()
