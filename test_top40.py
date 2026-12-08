"""Snelle controle van de Top 40-verwerking met nagemaakte Wikipedia-tabellen.  Starten:  python test_top40.py"""
import datetime as dt, json
import bouw_feed as b

T1980 = """<table class="wikitable"><tbody>
<tr><th>Nummer</th><th>Datum</th><th>Artiest</th><th>Titel</th></tr>
<tr><td rowspan="2">246</td><td>29 november</td><td rowspan="2"><a href="#">ABBA</a></td><td rowspan="2">Super trouper<sup>[1]</sup></td></tr>
<tr><td>6 december</td></tr>
<tr><td>248</td><td>20 december</td><td>Roland Kaiser</td><td>Santa Maria</td></tr>
<tr><td></td><td>27 december</td><td colspan="2">Geen Top 40 verschenen</td></tr>
</tbody></table>"""
T2004 = """<table><tr><th>Nummer</th><th>Datum</th><th>Artiest</th><th>Titel</th><th>Reeks</th></tr>
<tr><td>594</td><td>27 november</td><td>Marco&nbsp;Borsato</td><td>Afscheid nemen bestaat niet</td><td></td></tr>
<tr><td></td><td>4 december</td><td>Marco Borsato</td><td>Afscheid nemen bestaat niet</td><td></td></tr></table>"""
T1990 = """<table><tr><th>Datum</th><th>Artiest</th><th>Titel</th></tr><tr><td>1 december</td><td>Madonna</td><td>Vogue</td></tr></table>"""

r = b.lees_top40_tabel(T1980, 1980)
assert [(str(d), a, t) for d, a, t in r] == [("1980-11-29", "ABBA", "Super trouper"), ("1980-12-06", "ABBA", "Super trouper"), ("1980-12-20", "Roland Kaiser", "Santa Maria")], r
r04 = b.lees_top40_tabel(T2004, 2004); assert r04[0][1] == "Marco Borsato", r04
per_jaar = {1980: r, 2004: r04, 1990: b.lees_top40_tabel(T1990, 1990)}
hits = b.top40_op_dag(per_jaar, dt.date(2026, 11, 30))
assert hits == [(1980, "ABBA", "Super trouper"), (1990, "Madonna", "Vogue")] or hits[0][0] == 1980, hits
# 30 november 2026: 1980 -> lijst van 29 nov; 2004 -> lijst van 27 nov (3 dagen eerder); 1990 -> 1 dec valt erna, dus niet
assert [h[0] for h in hits] == [1980, 2004], hits
assert b.top40_op_dag(per_jaar, dt.date(2026, 12, 3))[0][0] == 1980   # 6 dec ligt in de toekomst, 29 nov is 4 dagen eerder
# hele kaart, met nagemaakte ophaalfunctie en een tijdelijk bewaarbestand
import pathlib, tempfile
b.CACHE_TOP40 = pathlib.Path(tempfile.mkdtemp()) / "cache.json"
aantal = []
def nep(j):
    aantal.append(j)
    return {1980: r, 2004: r04, 1990: [(dt.date(1990, 11, 24), "Madonna", "Vogue")]}.get(j, [])
b.haal_top40_jaar = nep
bron = {"id": "top40", "naam": "Top 40 nummer 1", "koppen": 5, "regels": 2, "vanaf_jaar": 1980, "jaren_per_run": 60}
kaart = b.top40(bron, {"max_tekens_kop": 105, "_oud": {}, "_vandaag": dt.date(2026, 11, 30)})
print(json.dumps(kaart, ensure_ascii=False)[:400])
assert kaart["type"] == "lijst" and len(kaart["items"]) >= 3
eerste = len(aantal)
b.top40(bron, {"max_tekens_kop": 105, "_oud": {}, "_vandaag": dt.date(2026, 11, 30)})        # tweede run: alles uit het bewaarbestand
assert len(aantal) == eerste, "jaren mogen niet opnieuw opgehaald worden"
# 429: stopt netjes en bewaart wat er al was
def te_druk(j):
    raise b.TeDruk("429")
b.haal_top40_jaar = te_druk
b.top40(bron, {"max_tekens_kop": 105, "_oud": {}, "_vandaag": dt.date(2026, 11, 30)})
# elke dag andere jaren: 5 stuks, oud naar nieuw, de hele dag gelijk, en niet steeds 1965
alle = [(j, "a", "t") for j in range(1965, 2026)]
dagen = [[h[0] for h in b.jaren_van_de_dag(alle, 5, dt.date(2026, 12, 9) + dt.timedelta(days=i))] for i in range(60)]
assert all(len(d) == 5 and d == sorted(d) for d in dagen)
assert b.jaren_van_de_dag(alle, 5, dt.date(2026, 12, 9)) == b.jaren_van_de_dag(alle, 5, dt.date(2026, 12, 9))
assert sum(1965 in d for d in dagen) <= 8 and len({j for d in dagen for j in d}) > 55
print("voorbeeld komende dagen:", dagen[:4])
print("alles goed")
