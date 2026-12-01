"""Test het opschonen van NFL-koppen (emoji weg, " -- " naar " – ")."""
import bouw_feed as b

def test():
    assert b.schoon_kop("📈 Bills QB Allen -- MVP race heats up") == "Bills QB Allen – MVP race heats up"
    assert b.schoon_kop("Plain title – fine") == "Plain title – fine"
    assert b.schoon_kop("Rodgers has no suitors -- sources say 🚨") == "Rodgers has no suitors – sources say"
    assert b.schoon_kop("Naam met ë en é blijft") == "Naam met ë en é blijft"
    assert b.schoon_kop("Quote’s “fine”") == "Quote’s “fine”"
    print("test_nfl ok")

if __name__ == "__main__":
    test()
