"""Controleert de schermvolgorde in bronnen.yaml: geen twee sportschermen en geen twee
On this day-schermen achter elkaar, ook niet bij de overgang van het laatste naar het eerste."""
import pathlib

import yaml

SPORT = {"schaatsen", "wielrennen", "voetbal", "ajax", "f1", "nfl"}


def test():
    config = yaml.safe_load((pathlib.Path(__file__).parent / "bronnen.yaml").read_text(encoding="utf-8"))
    aan = [b for b in config["bronnen"] if b.get("aan", True)]
    for a, b in zip(aan, aan[1:] + aan[:1]):
        assert not (a["id"] in SPORT and b["id"] in SPORT), f"twee sportschermen achter elkaar: {a['id']}, {b['id']}"
        assert not (a["type"] == b["type"] == "opdezedag"), f"twee On this day achter elkaar: {a['id']}, {b['id']}"
    print("test_volgorde ok:", " > ".join(b["id"] for b in aan))


if __name__ == "__main__":
    test()
