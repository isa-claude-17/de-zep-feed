# de-zep-feed

Een feed voor een ESP32-sportscherm (kerstcadeau 2026).

GitHub haalt elk kwartier alle bronnen op en publiceert één klein bestand,
`feed.json`, via GitHub Pages. Het scherm leest alleen dat bestand.

## Wat staat waar

| Bestand | Wat het doet |
|---|---|
| `bronnen.yaml` | Lijst met bronnen. Nieuwe RSS-feed: blokje kopiëren. Uitzetten: `aan: false`. |
| `uitspraken.csv` | Uitspraken van de dag (tekst, wie, foto). |
| `bouw_feed.py` | Haalt alles op en schrijft `site/feed.json`. |
| `site/index.html` | Preview van het scherm. Toont de live feed in het nieuwe Matchday-ontwerp (13 seconden per scherm; het nieuwe scherm schuift van boven over het vorige en de koppen vallen erover). Weer en uitspraak staan nog in het oude ontwerp. |
| `site/ontwerp.js` | De goedgekeurde tekeningen, kleuren en tellers per kaart, gegenereerd uit het ontwerpcanvas. Niet met de hand aanpassen. |
| `test_top40.py` | Snelle controle van de Top 40-verwerking met nagemaakte Wikipedia-tabellen (`python test_top40.py`). |
| `site/weer_ontwerp.js` | De vier weerachtergronden (regen, zon, sneeuw, nacht) en de weericonen, gegenereerd uit het ontwerpcanvas. Niet met de hand aanpassen. |
| `test_weer.py` | Controle van de weerkaart met een nagemaakt Open-Meteo-antwoord (`python test_weer.py`). |
| `.github/workflows/bouw-feed.yml` | Draait elk kwartier, na elke wijziging, of met de knop "Run workflow". |
| `.github/workflows/hartslag.yml` | Kijkt elke week en maakt na 30 dagen stilte een kleine commit, zodat GitHub de geplande feed niet na 60 dagen uitzet. |
| `test_p2000.py` | Controleert het 112-filter: plaatsen, ambulance alleen A1, dubbele meldingen (`python test_p2000.py`). |
| `vragen.csv`, `test_vragen.py` | Reservevragen voor de Thuispubquiz (alleen algemene vragen). De echte lijst staat in een Google Sheet; de link zit in het GitHub-secret `VRAGEN_SHEET`. Test: `python test_vragen.py`. |
| `test_verjaardagen.py` | Controleert de eigen jarigen op "On this day - born" met verzonnen namen (`python test_verjaardagen.py`). De link naar de Sheet staat in het GitHub-secret `VERJAARDAGEN_SHEET`. |
| `test_volgorde.py` | Controleert dat sportschermen en On this day-schermen niet achter elkaar staan (`python test_volgorde.py`). |

## Adressen

- Preview: https://isa-claude-17.github.io/de-zep-feed/
- Feed voor het scherm: https://isa-claude-17.github.io/de-zep-feed/feed.json
