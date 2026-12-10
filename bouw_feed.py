"""
Tussenserver voor het sportscherm.

Leest bronnen.yaml, haalt elke bron op en schrijft één klein bestand:
site/feed.json. Dat bestand leest het schermpje elke paar minuten.

Een nieuw SOORT bron (bijv. een API voor Ajax-uitslagen) toevoegen:
  1. schrijf hieronder een functie  def mijn_soort(bron, inst): ...
     die een "kaart" teruggeeft (een dict met minstens "type")
  2. zet hem in OPHALERS onderaan
  3. gebruik  type: mijn_soort  in bronnen.yaml
Een extra RSS-feed toevoegen hoeft alleen in bronnen.yaml.
"""

import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

MAP = Path(__file__).parent
UIT = MAP / "site" / "feed.json"
USER_AGENT = "de-zep-feed/1.0 (https://github.com/isa-claude-17/de-zep-feed; prive sportscherm)"


# ── hulpjes ──────────────────────────────────────────────────

def haal_op(adres: str) -> bytes:
    """Haalt een url op. Werkt ook met file:// (handig om te testen)."""
    if "://" not in adres:                       # gewoon een bestandsnaam
        return (MAP / adres).read_bytes()
    req = urllib.request.Request(adres, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


# Emoji en andere plaatjes-tekens kan het bord niet tonen; ESPN gebruikt "--" als gedachtestreepje.
EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0000FE00-\U0000FE0F"
    "\U0000200D\U000020E3\U00002190-\U000021FF\U00002300-\U000023FF]+"
)


def schoon_kop(tekst: str) -> str:
    tekst = EMOJI.sub("", tekst)
    tekst = re.sub(r"\s+--+\s+", " – ", tekst)
    return " ".join(tekst.split())


def kort_in(tekst: str, max_tekens: int) -> str:
    tekst = " ".join(tekst.split())              # rare witruimte weg
    if len(tekst) <= max_tekens:
        return tekst
    return tekst[: max_tekens - 1].rsplit(" ", 1)[0] + "…"


# ── ophalers: één functie per soort bron ─────────────────────

def rss(bron, inst):
    root = ET.fromstring(haal_op(bron["url"]))
    grens = time.time() - inst["max_leeftijd_dagen"] * 86400
    max_tekens = bron.get("max_tekens_kop", inst["max_tekens_kop"])
    weg = {c.strip().lower() for c in bron.get("zonder_categorie", [])}
    woorden = [w.strip().lower() for w in bron.get("zonder_woorden", []) if w.strip()]
    links = [w.strip().lower() for w in bron.get("zonder_link", []) if w.strip()]
    items, overgeslagen = [], 0
    for item in root.iter("item"):
        titel = schoon_kop((item.findtext("title") or "").strip())
        datum = item.findtext("pubDate")
        if not titel:
            continue
        if weg and {(c.text or "").strip().lower() for c in item.findall("category")} & weg:
            overgeslagen += 1
            continue
        if links and any(w in (item.findtext("link") or "").lower() for w in links):   # bijv. "/videos/"
            overgeslagen += 1
            continue
        if woorden and any(w in titel.lower() for w in woorden):      # bijv. gokreclame ("promo code")
            overgeslagen += 1
            continue
        ts = int(parsedate_to_datetime(datum).timestamp()) if datum else 0
        if ts and ts < grens:
            continue
        items.append({"t": kort_in(titel, max_tekens), "ts": ts})
    if overgeslagen:
        print(f"    {overgeslagen} bericht(en) overgeslagen (categorie of woord)")
    items.sort(key=lambda i: i["ts"], reverse=True)
    koppen = bron.get("koppen", inst.get("koppen", inst["max_koppen_per_bron"]))
    kaart = {
        "type": "nieuws",
        "id": bron["id"],
        "naam": bron["naam"],
        "kleur": bron.get("kleur", "#FFFFFF"),
        "items": items[: int(koppen)],
        "koppen": int(koppen),
    }
    regels = bron.get("regels", inst.get("regels"))
    if regels:
        kaart["regels"] = int(regels)
    return kaart


# ── "Op deze dag" (onthisday.com): gebeurd, geboren, overleden ──

# Woorden die op Europa wijzen. Een regel met zo'n woord komt eerder op het scherm.
EUROPA = re.compile(
    r"\b(?:british|britain|english|england|welsh|wales|scotland|scottish|irish|ireland|"
    r"dutch|netherlands|belgi|flemish|flanders|german|france|french|ital|spain|spanish|"
    r"swiss|switzerland|austria|swed|danish|denmark|norw|finnish|finland|polish|poland|"
    r"hungar|czech|slovak|ukrain|russia|soviet|portug|greek|greece|europe|london|paris|"
    r"berlin|rome|vienna|brussels|madrid|bavaria|prussia|holy roman)",
    re.I,
)
# Nederland en België tellen extra mee
THUIS = re.compile(
    r"\b(?:dutch|netherlands|belgi|flemish|flanders|amsterdam|rotterdam|the hague|utrecht|antwerp|brussels)",
    re.I,
)
REGEL = re.compile(
    r"<b>\s*<a[^>]*>\s*([^<]+?)\s*</a>\s*</b>\s*[-–]\s*(.*?)(?=<br\s*/?>|</p>|<b>|$)",
    re.S | re.I,
)


def europa_score(tekst):
    return (1 if EUROPA.search(tekst) else 0) + (2 if THUIS.search(tekst) else 0)


def lees_regels(beschrijving):
    """Haalt (jaar, tekst) uit de HTML van een bericht."""
    uit = []
    for jaar, tekst in REGEL.findall(beschrijving):
        tekst = " ".join(html.unescape(re.sub(r"<[^>]+>", "", tekst)).split())
        if tekst:
            uit.append((jaar.strip(), tekst))
    return uit


def schoon(soort, tekst):
    """Korter maken: bij geboortes weg met geboorteplaats en sterfjaar."""
    if soort == "geboren":
        tekst = re.sub(r"\s*\(d\.\s*\d{3,4}\)\s*$", "", tekst)
        tekst = re.sub(r",?\s*born (?:in|on|at) .*$", "", tekst, flags=re.I)
    return tekst.strip(" ,")


def handtekening(bron, inst):
    """Korte code van de instellingen. Verandert die, dan bouwen we de kaart opnieuw."""
    delen = [bron.get(k) for k in ("naam", "soort", "koppen", "regels", "europa")]
    delen.append(bron.get("max_tekens_kop", inst["max_tekens_kop"]))
    return hashlib.md5(json.dumps(delen).encode()).hexdigest()[:6]


def spreid(lijst, n):
    """Kiest n regels gelijkmatig verdeeld over de lijst (de site sorteert op jaartal)."""
    if len(lijst) <= n:
        return list(lijst)
    return [lijst[round(i * (len(lijst) - 1) / (n - 1))] for i in range(n)] if n > 1 else lijst[:1]


def moet_ophalen(vorige, sig=None, nu=None):
    """De site maakt elke dag rond 05:05 UTC een nieuw bericht. Vaker ophalen is zinloos."""
    nu = nu or dt.datetime.now(dt.timezone.utc)
    if not vorige or not vorige.get("ts"):
        return True
    if sig is not None and vorige.get("sig") != sig:
        return True                           # instellingen veranderd
    gemaakt = dt.datetime.fromtimestamp(vorige["ts"], dt.timezone.utc)
    if gemaakt.date() == nu.date():
        return False                          # kaart van vandaag staat er al
    return (nu.hour, nu.minute) >= (5, 15)    # eerder is er nog niets nieuws


def opdezedag(bron, inst):
    vorige = inst.get("_oud", {}).get(bron["id"])
    sig = handtekening(bron, inst)
    if not moet_ophalen(vorige, sig):
        print("    kaart van vandaag staat er al, niet opnieuw opgehaald")
        return vorige
    root = ET.fromstring(haal_op(bron["url"]))
    item = root.find(".//item")
    if item is None:
        raise ValueError("geen bericht in de feed")
    datum = item.findtext("pubDate")
    ts = int(parsedate_to_datetime(datum).timestamp()) if datum else int(time.time())
    regels = lees_regels(item.findtext("description") or "")
    if not regels:
        raise ValueError("geen regels gevonden in het bericht")
    soort = bron.get("soort", "")
    n = bron.get("koppen", 5)
    # standaard gelijkmatig verspreid over de dag-lijst; met  europa: true  komen eerst de
    # Europese regels (bij gelijke score blijft de volgorde van de site). Altijd op jaartal getoond.
    keuze = list(enumerate(regels))
    if bron.get("europa", False):
        keuze.sort(key=lambda x: (-europa_score(x[1][1]), x[0]))
        keuze = keuze[:n]
    else:
        keuze = spreid(keuze, n)
    keuze = sorted(keuze, key=lambda x: x[0])
    max_tekens = bron.get("max_tekens_kop", inst["max_tekens_kop"])
    kaart = {
        "type": "lijst",
        "id": bron["id"],
        "naam": bron["naam"],
        "ts": ts,
        "sig": sig,
        "items": [{"j": j, "t": kort_in(schoon(soort, t), max_tekens)} for _, (j, t) in keuze],
    }
    for veld in ("koppen", "regels"):
        if veld in bron:
            kaart[veld] = int(bron[veld])
    return kaart


# ── Top 40: nummer 1-hits op deze dag ────────────────────────
# Bron: de jaarlijsten op nl.wikipedia.org (Lijst van nummer 1-hits in de Nederlandse Top 40 in <jaar>).
# Per jaar staat daar de datum van elke weeklijst (zaterdag) met artiest en titel. De kaart wordt
# één keer per dag gebouwd: voor vandaag zoeken we per jaar welke hit in die week op 1 stond en
# kiezen elke dag andere jaren, verdeeld van oud naar nieuw.

MAANDEN = {m: i + 1 for i, m in enumerate(
    "januari februari maart april mei juni juli augustus september oktober november december".split())}


class _Tabellen(HTMLParser):
    """Leest alle tabellen uit een stuk html als rijen van (tekst, rowspan, colspan)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tabellen, self._rij, self._cel, self._diep, self._skip = [], None, None, 0, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._diep += 1
            if self._diep == 1:
                self.tabellen.append([])
        elif tag == "tr" and self._diep == 1:
            self._rij = []
            self.tabellen[-1].append(self._rij)
        elif tag in ("td", "th") and self._diep == 1 and self._rij is not None:
            def getal(x):
                m = re.match(r"\d+", a.get(x) or "1")
                return max(1, int(m.group())) if m else 1
            self._cel = {"tekst": [], "rs": getal("rowspan"), "cs": getal("colspan"), "kop": tag == "th"}
            self._rij.append(self._cel)
        elif tag in ("sup", "style", "script"):
            self._skip += 1
        elif tag == "br" and self._cel is not None:
            self._cel["tekst"].append(" ")

    def handle_endtag(self, tag):
        if tag == "table":
            self._diep -= 1
        elif tag in ("td", "th"):
            self._cel = None
        elif tag in ("sup", "style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._cel is not None and not self._skip:
            self._cel["tekst"].append(data)


def lees_top40_tabel(html_tekst, jaar):
    """Geeft [(datum, artiest, titel), ...] uit de jaartabel(len) van de pagina."""
    p = _Tabellen()
    p.feed(html_tekst)
    uit = []
    for tabel in p.tabellen:
        # rowspan/colspan uitrollen naar een rooster
        rooster, open_ = [], {}          # open_: kolom -> (tekst, nog_rijen)
        for rij in tabel:
            cellen, kol, i = [], 0, 0
            while i < len(rij) or kol in open_:
                if kol in open_:
                    tekst, n = open_[kol]
                    cellen.append(tekst)
                    if n > 1:
                        open_[kol] = (tekst, n - 1)
                    else:
                        del open_[kol]
                    kol += 1
                    continue
                c = rij[i]; i += 1
                tekst = " ".join("".join(c["tekst"]).split())
                for _ in range(c["cs"]):
                    cellen.append(tekst)
                    if c["rs"] > 1:
                        open_[kol] = (tekst, c["rs"] - 1)
                    kol += 1
            rooster.append(cellen)
        kop = next((r for r in rooster if any("datum" in x.lower() for x in r)), None)
        if not kop:
            continue
        low = [x.lower() for x in kop]
        try:
            d_i = next(i for i, x in enumerate(low) if "datum" in x)
            a_i = next(i for i, x in enumerate(low) if "artiest" in x)
            t_i = next(i for i, x in enumerate(low) if "titel" in x)
        except StopIteration:
            continue
        for r in rooster[rooster.index(kop) + 1:]:
            if max(d_i, a_i, t_i) >= len(r):
                continue
            m = re.match(r"(\d{1,2})\s+([a-zé]+)", r[d_i].lower())
            if not m or m.group(2) not in MAANDEN or not r[a_i] or not r[t_i]:
                continue
            if "geen top 40" in (r[a_i] + " " + r[t_i]).lower():
                continue                  # week zonder lijst (Kerst en oud en nieuw)
            try:
                datum = dt.date(jaar, MAANDEN[m.group(2)], int(m.group(1)))
            except ValueError:
                continue
            uit.append((datum, r[a_i], r[t_i]))
    return uit


class TeDruk(Exception):
    """Wikipedia vraagt ons te wachten (HTTP 429); dan stoppen we voor deze keer."""


def haal_wiki(url):
    for poging in range(3):
        try:
            return haal_op(url)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            wacht = int(e.headers.get("Retry-After", "") or 8)
            if wacht > 30 or poging == 2:
                raise TeDruk("429 van Wikipedia")
            time.sleep(wacht + 1)


def haal_top40_jaar(jaar):
    titel = f"Lijst_van_nummer_1-hits_in_de_Nederlandse_Top_40_in_{jaar}"
    url = ("https://nl.wikipedia.org/w/api.php?action=parse&format=json&formatversion=2&redirects=1"
           f"&prop=text&disableeditsection=1&page={titel}")
    data = json.loads(haal_wiki(url))
    if "error" in data:
        raise ValueError(data["error"].get("info", "pagina niet gevonden"))
    return lees_top40_tabel(data["parse"]["text"], jaar)


CACHE_TOP40 = UIT.parent / "top40_cache.json"   # afgelopen jaren veranderen niet meer: eenmaal binnen, nooit weer ophalen


def top40_op_dag(per_jaar, vandaag):
    """Per jaar de hit die in de week rond vandaag op 1 stond (lijst valt op zaterdag, geldt 7 dagen)."""
    uit = []
    for jaar in sorted(per_jaar):
        if jaar >= vandaag.year:
            continue
        try:
            doel = dt.date(jaar, vandaag.month, vandaag.day)
        except ValueError:                # 29 februari
            doel = dt.date(jaar, 2, 28)
        kand = [x for x in per_jaar[jaar] if 0 <= (doel - x[0]).days <= 6]
        if kand:
            uit.append((jaar,) + max(kand, key=lambda x: x[0])[1:])
    return uit


def jaren_van_de_dag(hits, n, vandaag):
    """Verdeelt de jaren in n tijdvakken en kiest uit elk vak elke dag een ander jaar. Binnen een
    vak komt elk jaar aan de beurt voor er een terugkomt; de lijst blijft van oud naar nieuw."""
    if len(hits) <= n:
        return list(hits)
    uit = []
    for i in range(n):
        vak = hits[i * len(hits) // n:(i + 1) * len(hits) // n]
        ronde, plek = divmod(vandaag.toordinal(), len(vak))
        volgorde = list(range(len(vak)))
        random.Random(f"top40-{i}-{ronde}").shuffle(volgorde)
        uit.append(vak[volgorde[plek]])
    return uit


def top40(bron, inst):
    from zoneinfo import ZoneInfo
    vandaag = inst.get("_vandaag") or dt.datetime.now(ZoneInfo("Europe/Amsterdam")).date()   # _vandaag alleen voor de test
    try:
        cache = json.loads(CACHE_TOP40.read_text(encoding="utf-8")).get("jaren", {})
    except Exception:
        cache = {}
    # ontbrekende jaren ophalen, per keer maximaal een stuk, zodat Wikipedia niet te druk wordt;
    # de volgende run (elk kwartier) haalt de rest. Het bewaarbestand gaat mee naar GitHub Pages.
    ontbreekt = [j for j in range(int(bron.get("vanaf_jaar", 1965)), vandaag.year) if str(j) not in cache]
    for jaar in ontbreekt[: int(bron.get("jaren_per_run", 12))]:
        try:
            rijen = haal_top40_jaar(jaar)
            cache[str(jaar)] = [[str(d), a, t] for d, a, t in rijen]
        except TeDruk as e:
            print(f"    {e}, de rest volgt bij de volgende run")
            break
        except Exception as e:
            print(f"    {jaar}: {e}")
            cache[str(jaar)] = []             # pagina bestaat niet of is leeg: niet steeds opnieuw proberen
        time.sleep(1.5)                      # vriendelijk voor Wikipedia
    CACHE_TOP40.parent.mkdir(exist_ok=True)
    CACHE_TOP40.write_text(json.dumps({"jaren": cache}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    per_jaar = {int(j): [(dt.date.fromisoformat(d), a, t) for d, a, t in rijen] for j, rijen in cache.items()}
    hits = top40_op_dag(per_jaar, vandaag)
    if len(hits) < 3:
        raise ValueError(f"nog te weinig hits ({len(hits)}), cache heeft {len(cache)} jaren")
    print(f"    {len(cache)} jaren in het bewaarbestand, {len(ontbreekt) - min(len(ontbreekt), int(bron.get('jaren_per_run', 12)))} nog te halen")
    n = bron.get("koppen", 5)
    keuze = jaren_van_de_dag(hits, n, vandaag)
    max_tekens = bron.get("max_tekens_kop", inst["max_tekens_kop"])
    kaart = {
        "type": "lijst", "id": bron["id"], "naam": bron["naam"],
        "ts": int(time.time()),
        "items": [{"j": str(j), "t": kort_in(f"{a} – {t}", max_tekens)} for j, a, t in keuze],
    }
    for veld in ("koppen", "regels"):
        if veld in bron:
            kaart[veld] = int(bron[veld])
    return kaart


def lees_uitspraken(adres):
    tekst = haal_op(adres).decode("utf-8-sig")
    rijen = [r for r in csv.DictReader(io.StringIO(tekst)) if (r.get("tekst") or "").strip()]
    if not rijen:
        raise ValueError(f"geen uitspraken gevonden in {adres[:60]}")
    return rijen


def tussen_aanhalingstekens(tekst):
    """Zet de uitspraak tussen “ ”. Staat er in de Sheet al een aanhalingsteken aan het begin of
    eind, dan wordt dat eerst weggehaald, zodat er nooit dubbele staan."""
    tekst = tekst.strip().strip('"\u201c\u201d\u201e\u00ab\u00bb').strip()
    return f"\u201c{tekst}\u201d"


def uitspraken(bron, inst):
    # eerst de Google Sheet; lukt dat niet, dan het reservebestand in de repo
    rijen = None
    if bron.get("url"):
        try:
            rijen = lees_uitspraken(bron["url"])
            print(f"    {len(rijen)} uitspraken uit de Google Sheet")
        except Exception as e:
            print(f"    Google Sheet niet bereikbaar ({e}), reservebestand gebruikt")
    if rijen is None:
        rijen = lees_uitspraken(bron["bestand"])
    # elke dag een andere, maar wel de hele dag dezelfde, in willekeurige volgorde:
    # elke "ronde" van len(rijen) dagen is een eigen schudding van de lijst, dus geen
    # herhaling tot alles één keer geweest is, en de volgorde in de Sheet maakt niet uit
    dagnummer = dt.date.today().toordinal()
    ronde, plek = divmod(dagnummer, len(rijen))
    volgorde = list(range(len(rijen)))
    random.Random(ronde).shuffle(volgorde)
    r = rijen[volgorde[plek]]
    return {
        "type": "uitspraak",
        "id": bron["id"],
        "naam": bron["naam"],
        "tekst": tussen_aanhalingstekens(r["tekst"]),
        "wie": r.get("wie", "").strip(),
        "foto": r.get("foto", "").strip().lower(),   # korte naam, altijd kleine letters
    }


def bouw_weer(data, bron):
    """Maakt van het antwoord van Open-Meteo een weerkaart.
    Oude velden (nu, dagen) blijven bestaan; nieuw zijn: vocht, dag, uren, week en zon."""
    nu, dag = data["current"], data["daily"]
    week = []
    for i in range(1, min(8, len(dag["time"]))):     # morgen t/m 7 dagen verder
        d = dt.date.fromisoformat(dag["time"][i])
        week.append({
            "d": (d.weekday() + 1) % 7,       # 0 = zondag, zoals JavaScript
            "c": int(dag["weather_code"][i]),
            "max": round(dag["temperature_2m_max"][i]),
            "min": round(dag["temperature_2m_min"][i]),
        })
    kaart = {
        "type": "weer",
        "id": bron["id"],
        "naam": bron["naam"],
        "plaats": bron["plaats"],
        "nu": {
            "t": round(nu["temperature_2m"]),
            "voelt": round(nu["apparent_temperature"]),
            "c": int(nu["weather_code"]),
            "wind": round(nu["wind_speed_10m"]),
            "kans": int(dag["precipitation_probability_max"][0] or 0),
            "max": round(dag["temperature_2m_max"][0]),
            "min": round(dag["temperature_2m_min"][0]),
        },
        "dagen": week[:3],
        "week": week,
    }
    if nu.get("relative_humidity_2m") is not None:
        kaart["nu"]["vocht"] = round(nu["relative_humidity_2m"])
    if nu.get("is_day") is not None:
        kaart["nu"]["dag"] = int(nu["is_day"])
    if dag.get("sunrise") and dag.get("sunset"):
        kaart["zon"] = {"op": dag["sunrise"][0][11:16], "onder": dag["sunset"][0][11:16]}
    uur = data.get("hourly")
    if uur:
        try:
            i0 = uur["time"].index(nu["time"][:13] + ":00")     # het huidige hele uur
        except (ValueError, KeyError):
            i0 = None
        if i0 is not None:
            kaart["uren"] = [   # de volgende 5 slots, elke 2 uur; het eerste slot ("Nu") komt uit nu
                {"u": uur["time"][j][11:13], "t": round(uur["temperature_2m"][j]),
                 "c": int(uur["weather_code"][j]), "dag": int(uur.get("is_day", [1] * len(uur["time"]))[j])}
                for j in (i0 + 2 * k for k in range(1, 6)) if j < len(uur["time"])]
    return kaart


def weer(bron, inst):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={bron['lat']}&longitude={bron['lon']}"
        "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m,is_day"
        "&hourly=temperature_2m,weather_code,is_day"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset"
        "&timezone=Europe%2FAmsterdam&forecast_days=8&wind_speed_unit=kmh"
    )
    return bouw_weer(json.loads(haal_op(url)), bron)


# ── 112-meldingen (P2000 via alarmeringen.nl) ────────────────
# De regiofeed heeft de laatste 50 meldingen van de hele regio (vaak maar een paar uur).
# We houden alleen de plaatsen uit bronnen.yaml, laten de ambulance weg behalve spoedritten (A1),
# en onthouden meldingen van eerdere runs tot  max_uren  oud, zodat het scherm niet leeg raakt.
# Op het scherm komt de omschrijving van de site ("Woningbrand op Sterkenburg in Alphen aan den Rijn"):
# met straat, zonder huisnummer.

_P2000_PLAATS = re.compile(r"/hollands-midden/([a-z0-9-]+)/", re.I)


def _p2000_plaats(link, omschrijving):
    m = _P2000_PLAATS.search(link or "")
    if m:
        return m.group(1).lower()
    m = re.search(r"\bin ([A-Z][\w' -]+)$", omschrijving or "")     # reserve: "... in Leiden"
    return re.sub(r"[^a-z0-9]+", "-", m.group(1).lower()).strip("-") if m else ""


def _p2000_netjes(tekst):
    tekst = " ".join(tekst.split())
    for oud, nieuw in ((" Aan Den ", " aan den "), (" Aan De ", " aan de "), (" Aan ", " aan "),
                       ("Ijssel", "IJssel"), (" Op ", " op "), (" De ", " de ")):
        tekst = tekst.replace(oud, nieuw)
    return tekst


def p2000_items(xml_bytes, plaatsen, grens):
    """Geeft [{t, ts}] van de meldingen die we willen tonen, nieuwste eerst, zonder dubbele."""
    root = ET.fromstring(xml_bytes)
    plaatsen = {p.lower() for p in plaatsen}
    uit = {}
    for item in root.iter("item"):
        titel = (item.findtext("title") or "").strip().lower()
        oms = _p2000_netjes((item.findtext("description") or "").strip())
        link = item.findtext("link") or ""
        datum = item.findtext("pubDate")
        ts = int(parsedate_to_datetime(datum).timestamp()) if datum else 0
        if not oms or " " not in oms or ts < grens:
            continue                                   # "Brandweer" of "Ambulance" zonder meer: niets te zien
        if titel.startswith("gaarne contact") or titel.startswith("passage ambulance"):
            continue
        if oms.lower().startswith("ambulance") and not titel.startswith("a1"):
            continue                                   # ambulance alleen bij spoed (A1)
        if plaatsen and _p2000_plaats(link, oms) not in plaatsen:
            continue
        if oms not in uit or ts > uit[oms]:            # zelfde melding meerdere keren (meer eenheden)
            uit[oms] = ts
    return [{"t": t, "ts": ts} for t, ts in sorted(uit.items(), key=lambda x: -x[1])]


def p2000(bron, inst):
    grens = time.time() - float(bron.get("max_uren", 24)) * 3600
    max_tekens = bron.get("max_tekens_kop", inst["max_tekens_kop"])
    nieuw = p2000_items(haal_op(bron["url"]), bron.get("plaatsen", []), grens)
    # meldingen van eerdere runs erbij, zolang ze niet te oud zijn
    vorige = inst.get("_oud", {}).get(bron["id"]) or {}
    alles = {i["t"]: i["ts"] for i in vorige.get("items", []) if i.get("ts", 0) >= grens}
    for i in nieuw:
        alles[i["t"]] = max(i["ts"], alles.get(i["t"], 0))
    items = [{"t": kort_in(t, max_tekens), "ts": ts} for t, ts in sorted(alles.items(), key=lambda x: -x[1])]
    print(f"    {len(nieuw)} melding(en) in deze run, {len(items)} in de afgelopen {bron.get('max_uren', 24)} uur")
    koppen = int(bron.get("koppen", inst.get("koppen", 4)))
    kaart = {"type": "nieuws", "id": bron["id"], "naam": bron["naam"], "kleur": bron.get("kleur", "#FFFFFF"),
             "items": items[:koppen], "koppen": koppen}
    regels = bron.get("regels", inst.get("regels"))
    if regels:
        kaart["regels"] = int(regels)
    return kaart


# ── Thuispubquiz: de vraag van de dag ────────────────────────
# De vragen staan in een Google Sheet (kolommen vraag, soort, tonen). Alleen rijen met tonen = ja
# doen mee. De link staat niet in deze openbare repo, maar in het GitHub-secret VRAGEN_SHEET (de
# Sheet staat ook persoonlijke vragen en rijen met tonen = nee). Is er geen link of lukt het lezen
# niet, dan gebruiken we vragen.csv: daar staan alleen algemene vragen in. Elke dag één vraag, de
# hele dag dezelfde. Print hier nooit de link of vragen uit de Sheet.

def lees_vragen(tekst):
    """Geeft de vragen uit de CSV die op tonen = ja staan, zonder dubbele."""
    lezer = csv.DictReader(io.StringIO(tekst))
    lezer.fieldnames = [(v or "").strip().lower() for v in (lezer.fieldnames or [])]
    if not {"vraag", "tonen"} <= set(lezer.fieldnames):
        raise ValueError("kolommen vraag en tonen niet gevonden")          # bijv. een inlogpagina
    uit, gezien = [], set()
    for r in lezer:
        vraag = " ".join((r.get("vraag") or "").split())
        if not vraag or (r.get("tonen") or "").strip().lower() != "ja" or vraag.lower() in gezien:
            continue
        gezien.add(vraag.lower())
        uit.append(vraag)
    if not uit:
        raise ValueError("geen vragen met tonen = ja")
    return uit


def kies_vraag(vragen, vandaag):
    """Elke dag een andere vraag, in willekeurige volgorde: elke "ronde" van len(vragen) dagen is een
    eigen schudding, dus geen herhaling tot alles één keer geweest is."""
    ronde, plek = divmod(vandaag.toordinal(), len(vragen))
    volgorde = list(range(len(vragen)))
    random.Random(f"vragen-{ronde}").shuffle(volgorde)
    return vragen[volgorde[plek]]


def vragen(bron, inst):
    from zoneinfo import ZoneInfo
    vandaag = inst.get("_vandaag") or dt.datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    link = (inst.get("_vragen") or os.environ.get("VRAGEN_SHEET", "")).strip()
    lijst = None
    if link:
        try:
            lijst = lees_vragen(haal_op(csv_adres(link)).decode("utf-8-sig"))
            print(f"    {len(lijst)} vragen uit de Sheet")
        except Exception as e:
            # alleen het soort fout: de melding zelf kan de link bevatten
            print(f"!!  vragen-Sheet niet gelezen ({type(e).__name__}); is hij gedeeld via de link?")
            vorige = inst.get("_oud", {}).get(bron["id"]) or {}
            if vorige.get("dag") == str(vandaag) and vorige.get("tekst"):
                return vorige            # de vraag van vandaag blijft staan, ook al ligt de Sheet even plat
    else:
        print("    geen VRAGEN_SHEET ingesteld, alleen de algemene vragen uit vragen.csv")
    if lijst is None:
        lijst = lees_vragen(haal_op(bron["bestand"]).decode("utf-8-sig"))
    return {
        "type": "vraag",
        "id": bron["id"],
        "naam": bron["naam"],
        "tekst": kies_vraag(lijst, vandaag),
        "dag": str(vandaag),
    }



# ── eigen verjaardagen op "On this day - born" ───────────────
# De namen staan in een Google Sheet (kolommen naam, dag, maand). De link staat niet in deze
# openbare repo, maar in het GitHub-secret VERJAARDAGEN_SHEET. Wie vandaag jarig is, komt
# bovenaan de kaart en neemt de plek in van een bekende jarige. Elke run kijkt opnieuw, ook als
# de bekende namen van vandaag al binnen waren. Print hier nooit de link of namen uit de Sheet.

def lees_verjaardagen(tekst):
    """Geeft [(naam, dag, maand)] uit de CSV. Onvolledige regels slaan we over."""
    lezer = csv.DictReader(io.StringIO(tekst))
    lezer.fieldnames = [(v or "").strip().lower() for v in (lezer.fieldnames or [])]
    if not {"naam", "dag", "maand"} <= set(lezer.fieldnames):
        raise ValueError("kolommen naam, dag en maand niet gevonden")     # bijv. een inlogpagina
    uit, fout = [], 0
    for r in lezer:
        naam = " ".join((r.get("naam") or "").split())
        if not naam:
            continue
        try:
            dag = int((r.get("dag") or "").strip())
            m = (r.get("maand") or "").strip().lower()
            maand = MAANDEN[m] if m in MAANDEN else int(m)
            dt.date(2028, maand, dag)                    # schrikkeljaar: 29 februari mag
        except ValueError:
            fout += 1
            continue
        uit.append((naam, dag, maand))
    if fout:
        print(f"    {fout} regel(s) in de verjaardagen-Sheet zonder geldige datum")
    return uit


def jarigen(lijst, vandaag):
    dagen = {(vandaag.day, vandaag.month)}
    morgen = vandaag + dt.timedelta(days=1)
    if (vandaag.month, vandaag.day) == (2, 28) and morgen.month == 3:
        dagen.add((29, 2))                               # geen schrikkeljaar: vier het op de 28e
    return [naam for naam, dag, maand in lijst if (dag, maand) in dagen]


def csv_adres(link):
    """Maakt van de gewone deellink van een Google Sheet het adres van de CSV-versie."""
    m = re.search(r"docs\.google\.com/spreadsheets/d/([\w-]+)", link)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv" if m else link


def met_verjaardagen(kaart, bron, inst):
    from zoneinfo import ZoneInfo
    vandaag = inst.get("_vandaag") or dt.datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    bekend = kaart.get("bekend", kaart["items"])        # de bekende namen, zonder de eigen jarigen
    namen = []
    link = (inst.get("_verjaardagen") or os.environ.get("VERJAARDAGEN_SHEET", "")).strip()
    if not link:
        print("    geen VERJAARDAGEN_SHEET ingesteld, alleen bekende namen")
    else:
        try:
            lijst = lees_verjaardagen(haal_op(csv_adres(link)).decode("utf-8-sig"))
            namen = jarigen(lijst, vandaag)
            print(f"    {len(lijst)} verjaardagen in de Sheet, {len(namen)} vandaag jarig")
        except Exception as e:
            # alleen het soort fout: de melding zelf kan de link bevatten
            print(f"!!  verjaardagen-Sheet niet gelezen ({type(e).__name__}); is hij gedeeld via de link?")
            vorige = inst.get("_oud", {}).get(bron["id"]) or {}
            if vorige.get("jarig_op") == str(vandaag):
                namen = vorige.get("jarig", [])
    plekken = int(kaart.get("koppen", bron.get("koppen", 5)))
    namen = namen[:plekken]
    eigen = [{"j": "JARIG", "t": f"Hiep hiep hoera, {n}!"} for n in namen]
    over = plekken - len(eigen)
    nieuw = {k: v for k, v in kaart.items() if k not in ("bekend", "jarig", "jarig_op")}
    nieuw["items"] = eigen + (spreid(bekend, over) if over else [])
    if eigen:
        nieuw.update(bekend=bekend, jarig=namen, jarig_op=str(vandaag))
    return nieuw


OPHALERS = {
    "rss": rss,
    "uitspraken": uitspraken,
    "weer": weer,
    "opdezedag": opdezedag,
    "top40": top40,
    "p2000": p2000,
    "vragen": vragen,
}


# ── hoofdprogramma ───────────────────────────────────────────

def main(config_pad="bronnen.yaml"):
    config = yaml.safe_load((MAP / config_pad).read_text(encoding="utf-8"))
    inst = config["instellingen"]

    # vorige versie bewaren: als een bron even plat ligt, tonen we de oude kaart
    oud = {}
    if UIT.exists():
        try:
            oud = {k["id"]: k for k in json.loads(UIT.read_text())["kaarten"]}
        except Exception:
            pass

    inst["_oud"] = oud      # sommige bronnen (opdezedag) hergebruiken de vorige kaart

    kaarten, fouten = [], 0
    for bron in config["bronnen"]:
        if not bron.get("aan", True):
            continue
        ophaler = OPHALERS.get(bron["type"])
        if not ophaler:
            print(f"!! onbekend type '{bron['type']}' bij {bron['id']}")
            continue
        try:
            kaart = ophaler(bron, inst)
            print(f"ok  {bron['id']}")
        except Exception as e:
            fouten += 1
            print(f"!!  {bron['id']} mislukt: {e}")
            kaart = oud.get(bron["id"])
        if kaart and bron.get("verjaardagen"):
            kaart = met_verjaardagen(kaart, bron, inst)
        if kaart:
            kaarten.append(kaart)

    feed = {"v": 1, "bijgewerkt": int(time.time()), "kaarten": kaarten}
    UIT.parent.mkdir(exist_ok=True)
    data = json.dumps(feed, ensure_ascii=False, separators=(",", ":"))
    UIT.write_text(data, encoding="utf-8")
    print(f"feed.json geschreven: {len(kaarten)} kaarten, {len(data.encode())} bytes")
    return fouten


if __name__ == "__main__":
    main(*sys.argv[1:])
