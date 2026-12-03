"""Test het 112-filter: plaatsen, ambulance alleen A1, dubbele meldingen, oude meldingen bewaren."""
import email.utils
import json
import pathlib
import tempfile
import time

import bouw_feed as b

HM = "https://alarmeringen.nl/zuid-holland/hollands-midden/"
# (titel, link, omschrijving, minuten geleden); voorbeelden zoals in de echte feed van 3 dec
MELDINGEN = [
    ("passage ambulance albert schweitzerbrug alphen", "https://alarmeringen.nl", "Ambulance", 1),
    ("a1 wilgenlaan alphrn : 16162", HM + "alphen-aan-den-rijn/56186668/x.html",
     "Ambulance met spoed naar Wilgenlaan in Alphen Aan Den Rijn", 2),
    ("a2 duijvelaar pompen kalkovenweg alphrn directe inzet 16163", HM + "alphen-aan-den-rijn/",
     "Ambulance met gepaste spoed naar Kalkovenweg in Alphen Aan Den Rijn", 3),
    ("b2 lumc einthovenweg leiden : 16182", HM + "leiden/", "Ambulance naar Einthovenweg in Leiden", 4),
    ("p 2 bdh-02 middel br br woning sterkenburg alphen aan den rijn 164182", HM + "alphen-aan-den-rijn/56186549/w.html",
     "Woningbrand op Sterkenburg in Alphen Aan Den Rijn", 5),
    ("p 1 bdh-02 br woning sterkenburg alphen aan den rijn 162252", HM + "alphen-aan-den-rijn/56186549/w.html",
     "Woningbrand op Sterkenburg in Alphen Aan Den Rijn", 9),
    ("prio 4 a4 re 33,7 leiden ongeval wegvervoer materieel", HM + "leiden/",
     "Brandweer naar A4 in Leiden voor Ongeval Wegvervoer Materieel", 10),
    ("gaarne contact mkb", "https://alarmeringen.nl", "Brandweer", 11),
    ("prio 1 n206 re 21,3 katwzh ongeval wegvervoer letsel", HM + "katwijk/56186576/k.html",
     "Ongeval met letsel op N206 in Katwijk", 12),           # Katwijk: buiten ons gebied
    ("a1 achterweg nwwetr : 16183", "https://alarmeringen.nl/messages/p2000-1.html", "Ambulance met spoed", 13),
    ("p 1 bdh-03 brandgerucht prins clausstraat benthuizen 169235", HM + "benthuizen/",
     "Brandgerucht op Prins Clausstraat in Benthuizen", 14),
]


def maak_feed(nu):
    items = "".join(
        f"<item><title>{t}</title><link>{l}</link><description>{d}</description>"
        f"<pubDate>{email.utils.formatdate(nu - m * 60)}</pubDate></item>" for t, l, d, m in MELDINGEN)
    f = pathlib.Path(tempfile.mkdtemp()) / "p2000.xml"
    f.write_text(f"<rss><channel>{items}</channel></rss>", encoding="utf-8")
    return str(f)


def test():
    nu = time.time()
    inst = {"koppen": 4, "regels": 2, "max_koppen_per_bron": 5, "max_tekens_kop": 110, "max_leeftijd_dagen": 14}
    bron = {"id": "p2000", "naam": "112", "url": maak_feed(nu), "max_uren": 24,
            "plaatsen": ["alphen-aan-den-rijn", "koudekerk-aan-den-rijn", "leiderdorp", "leiden"]}
    # een melding van 5 uur geleden uit de vorige feed blijft staan, eentje van 30 uur geleden niet
    inst["_oud"] = {"p2000": {"items": [
        {"t": "Brandgerucht op Hoogewaard in Koudekerk aan den Rijn", "ts": int(nu - 5 * 3600)},
        {"t": "Oude melding in Leiden", "ts": int(nu - 30 * 3600)}]}}
    kaart = b.p2000(bron, inst)
    titels = [i["t"] for i in kaart["items"]]
    assert titels == [
        "Ambulance met spoed naar Wilgenlaan in Alphen aan den Rijn",
        "Woningbrand op Sterkenburg in Alphen aan den Rijn",
        "Brandweer naar A4 in Leiden voor Ongeval Wegvervoer Materieel",
        "Brandgerucht op Hoogewaard in Koudekerk aan den Rijn",
    ], json.dumps(titels, ensure_ascii=False, indent=1)
    assert kaart["type"] == "nieuws" and kaart["koppen"] == 4 and kaart["regels"] == 2
    print("test_p2000 ok")


if __name__ == "__main__":
    test()
