"""Controle van de weerkaart met een nagemaakt Open-Meteo-antwoord.  Starten:  python test_weer.py"""
import datetime as dt
import bouw_feed as b

dagen = [(dt.date(2026, 12, 1) + dt.timedelta(days=i)).isoformat() for i in range(8)]
uren = [f"2026-12-01T{h:02d}:00" if d == 0 else f"{dagen[d]}T{h:02d}:00" for d in range(8) for h in range(24)]
data = {
    "current": {"time": "2026-12-01T10:45", "temperature_2m": 5.2, "apparent_temperature": 0.4, "weather_code": 3, "wind_speed_10m": 22.1, "relative_humidity_2m": 93, "is_day": 1},
    "hourly": {"time": uren, "temperature_2m": [h % 24 for h in range(len(uren))], "weather_code": [61] * len(uren), "is_day": [1 if 8 <= h % 24 < 17 else 0 for h in range(len(uren))]},
    "daily": {"time": dagen, "weather_code": [3, 53, 63, 45, 2, 0, 71, 3], "temperature_2m_max": [7.2, 8, 8, 6, 5, 4, 3, 5], "temperature_2m_min": [5, 6, 4, 2, 1, -1, -2, 0],
              "precipitation_probability_max": [97, 90, 80, 10, 0, 0, 40, 20], "sunrise": [d + "T08:17" for d in dagen], "sunset": [d + "T16:31" for d in dagen]},
}
k = b.bouw_weer(data, {"id": "weer", "naam": "Weer", "plaats": "Koudekerk aan den Rijn"})
assert k["nu"] == {"t": 5, "voelt": 0, "c": 3, "wind": 22, "kans": 97, "max": 7, "min": 5, "vocht": 93, "dag": 1}, k["nu"]
assert len(k["week"]) == 7 and k["week"][0] == {"d": 3, "c": 53, "max": 8, "min": 6}, k["week"][0]   # 2 dec 2026 is een woensdag
assert k["dagen"] == k["week"][:3]
assert [u["u"] for u in k["uren"]] == ["12", "14", "16", "18", "20"], k["uren"]
assert k["uren"][0]["dag"] == 1 and k["uren"][-1]["dag"] == 0
assert k["zon"] == {"op": "08:17", "onder": "16:31"}
# oud antwoord zonder de nieuwe velden mag niet stuk gaan
oud = {"current": {k_: v for k_, v in data["current"].items() if k_ not in ("relative_humidity_2m", "is_day")}, "daily": {k_: v[:4] for k_, v in data["daily"].items() if k_ not in ("sunrise", "sunset")}}
o = b.bouw_weer(oud, {"id": "weer", "naam": "Weer", "plaats": "X"})
assert "uren" not in o and "zon" not in o and len(o["dagen"]) == 3
print("weer: alles goed")
