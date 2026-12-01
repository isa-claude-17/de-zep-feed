"""Test het opschonen van NFL-koppen (emoji weg, " -- " naar " – ")."""
import bouw_feed as b

def test():
    assert b.schoon_kop("📈 Bills QB Allen -- MVP race heats up") == "Bills QB Allen – MVP race heats up"
    assert b.schoon_kop("Plain title – fine") == "Plain title – fine"
    assert b.schoon_kop("Rodgers has no suitors -- sources say 🚨") == "Rodgers has no suitors – sources say"
    assert b.schoon_kop("Naam met ë en é blijft") == "Naam met ë en é blijft"
    assert b.schoon_kop("Quote’s “fine”") == "Quote’s “fine”"
    # koppen met gokreclame worden overgeslagen
    import time, email.utils, tempfile, pathlib
    nu = email.utils.formatdate(time.time())
    xml = "<rss><channel>" + "".join(
        f"<item><title>{t}</title><pubDate>{nu}</pubDate></item>" for t in [
            "Chiefs-Bengals flexed out of prime slot",
            "Use BetMGM bonus code CBSSPORTS to get $1,500 bonus bets",
            "NFL Week 14 picks and odds",
            "Packers sign veteran WR",
        ]) + "</channel></rss>"
    f = pathlib.Path(tempfile.mkdtemp()) / "t.xml"
    f.write_text(xml)
    inst = {"koppen": 4, "regels": 2, "max_koppen_per_bron": 5, "max_tekens_kop": 110, "max_leeftijd_dagen": 14}
    k = b.rss({"id": "nfl", "naam": "NFL", "url": str(f), "zonder_woorden": ["bonus code", "odds"]}, inst)
    assert [i["t"] for i in k["items"]] == ["Chiefs-Bengals flexed out of prime slot", "Packers sign veteran WR"], k["items"]
    print("test_nfl ok")

if __name__ == "__main__":
    test()
