"""Test het filter van de Ajax-bron (VoetbalPrimeur): nieuws, breaking news, transfernieuws en
wedstrijdverslag blijven; opinie, reactie en video's vallen weg."""
import email.utils
import pathlib
import tempfile
import time

import bouw_feed as b

# (titel, link, categorieën); de categorieën zijn zoals in de echte feed (eerst het type bericht)
BERICHTEN = [
    ("Valente krijgt kritiek van Feyenoord-icoon: 'Wil te graag die band om zijn arm'",
     "https://www.voetbalprimeur.nl/videos/2164976/a.html", ["Algemeen", "Feyenoord", "Ajax"]),
    ("Feyenoord O19 wint mini-Klassieker van Ajax O19 en zet grote stap richting titel",
     "https://www.voetbalprimeur.nl/nieuws/2165317/b.html", ["Wedstrijdverslag", "Feyenoord", "Ajax"]),
    ("Vertegenwoordiger Cruijff reageert op geruchten: 'Dat is alles wat ik kan zeggen'",
     "https://www.voetbalprimeur.nl/nieuws/2165312/c.html", ["Nieuws", "Ajax", "Manchester United"]),
    ("'Ajax spot winteroptie bij Barcelona, connectie Cruijff werkt in voordeel'",
     "https://www.voetbalprimeur.nl/nieuws/2165294/d.html", ["Transfernieuws", "Ajax", "FC Barcelona"]),
    ("Driessen ziet oplossing voor problemen bij Ajax: 'Wat Peter Bosz bij PSV doet...'",
     "https://www.voetbalprimeur.nl/nieuws/2165283/e.html", ["Opinie", "Ajax"]),
    ("'Groot nieuws: Ajax-directeur Cruijff gelinkt aan openstaande vacature bij United'",
     "https://www.voetbalprimeur.nl/nieuws/2165188/f.html", ["Breaking news", "Ajax"]),
    ("Sneijder kraakt Ajax-beslissing: 'Dan stel je hem toch op in De Kuip?'",
     "https://www.voetbalprimeur.nl/nieuws/2165112/g.html", ["Reactie", "Feyenoord", "Ajax"]),
    # een video die ten onrechte een ander label zou hebben: de link moet het afvangen
    ("Ajax-fans zien fout van Míchel: 'Hij had hem er allang af moeten halen'",
     "https://www.voetbalprimeur.nl/videos/2165074/h.html", ["Nieuws", "Ajax"]),
]


def test():
    nu = time.time()
    items = ""
    for i, (titel, link, cats) in enumerate(BERICHTEN):
        datum = email.utils.formatdate(nu - i * 3600)
        cat = "".join(f"<category><![CDATA[{c}]]></category>" for c in cats)
        items += (f"<item><title><![CDATA[{titel}]]></title><link>{link}</link>"
                  f"<description><![CDATA[Willem&amp;Wessel&nbsp;]]></description>"
                  f"{cat}<pubDate>{datum}</pubDate></item>")
    f = pathlib.Path(tempfile.mkdtemp()) / "ajax.xml"
    f.write_text(f"<rss><channel>{items}</channel></rss>", encoding="utf-8")
    inst = {"koppen": 4, "regels": 2, "max_koppen_per_bron": 5, "max_tekens_kop": 110, "max_leeftijd_dagen": 14}
    bron = {"id": "ajax", "naam": "Ajax", "url": str(f),
            "zonder_categorie": ["Opinie", "Reactie", "Algemeen"], "zonder_link": ["/videos/"]}
    kaart = b.rss(bron, inst)
    titels = [i["t"] for i in kaart["items"]]
    assert titels == [
        "Feyenoord O19 wint mini-Klassieker van Ajax O19 en zet grote stap richting titel",
        "Vertegenwoordiger Cruijff reageert op geruchten: 'Dat is alles wat ik kan zeggen'",
        "'Ajax spot winteroptie bij Barcelona, connectie Cruijff werkt in voordeel'",
        "'Groot nieuws: Ajax-directeur Cruijff gelinkt aan openstaande vacature bij United'",
    ], titels
    assert kaart["koppen"] == 4 and kaart["regels"] == 2 and kaart["id"] == "ajax"
    print("test_ajax ok")


if __name__ == "__main__":
    test()
