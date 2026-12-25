"""Slaganje kalendara: rangira slobodne apartmane tako da se nova rezervacija
što bolje uklopi između postojećih, bez praznih noći koje se više ne mogu prodati.

Ulaz (JSON na stdin):
{
  "dolazak": "2027-07-10",
  "odlazak": "2027-07-17",
  "min_stay": 5,                       # zadani minimalni boravak za rupe
  "kandidati": [
    {
      "id": 42048, "naziv": "Ines 2", "cijena": 980,
      "rezervacije": [["2027-07-03", "2027-07-10"], ["2027-07-19", "2027-07-26"]],
      "min_stay_prije": 6,             # neobavezno: min. boravak na prvi dan rupe prije
      "min_stay_poslije": 6            # neobavezno: min. boravak na prvi dan rupe poslije
    }
  ]
}

Rezervacije su [dolazak, odlazak] aktivnih rezervacija (i zatvorenih razdoblja)
u prozoru oko traženog termina. Kandidat bez rezervacije s neke strane ima
otvorenu stranu (rupa = null).

Izlaz (JSON na stdout): kandidati poredani od najboljeg uklapanja.

Pokretanje: python3 alati/slaganje_kalendara.py < ulaz.json

Drugi način, izravno iz spremljenih MyRent odgovora (search_available_properties
i list_bookings, neizmijenjeni JSON):
    python3 alati/slaganje_kalendara.py --slobodni slobodni.json \
        --rezervacije rezervacije.json [--min-stay 5]
Datumi se tada čitaju iz odgovora pretrage, a otkazane rezervacije (active = N)
se preskaču.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import Any


def _d(s: str) -> date:
    return date.fromisoformat(s)


def procijeni(kandidat: dict[str, Any], dolazak: date, odlazak: date, min_stay: int) -> dict[str, Any]:
    rezervacije = [(_d(od), _d(do)) for od, do in kandidat.get("rezervacije", [])]

    if any(od < odlazak and dolazak < do for od, do in rezervacije):
        return {**_osnova(kandidat), "zauzeto": True}

    kraj_prije = max((do for _, do in rezervacije if do <= dolazak), default=None)
    pocetak_poslije = min((od for od, _ in rezervacije if od >= odlazak), default=None)

    rupa_prije = (dolazak - kraj_prije).days if kraj_prije else None
    rupa_poslije = (pocetak_poslije - odlazak).days if pocetak_poslije else None

    ms_prije = kandidat.get("min_stay_prije") or min_stay
    ms_poslije = kandidat.get("min_stay_poslije") or min_stay

    strane = [_strana(rupa_prije, ms_prije), _strana(rupa_poslije, ms_poslije)]
    izgubljene = sum(rupa for rupa, stanje in zip((rupa_prije, rupa_poslije), strane) if stanje == "izgubljeno")
    spojeno = strane.count("spojeno")

    if izgubljene:
        ocjena = "ostavlja neprodive noći"
    elif spojeno == 2:
        ocjena = "savršeno – popunjava rupu"
    elif spojeno == 1:
        ocjena = "odlično – naslanja se na rezervaciju"
    elif rupa_prije is None and rupa_poslije is None:
        ocjena = "neutralno – prazan kalendar"
    else:
        ocjena = "dobro – rupe ostaju prodive"

    rezultat = {
        **_osnova(kandidat),
        "zauzeto": False,
        "rupa_prije": rupa_prije,
        "rupa_poslije": rupa_poslije,
        "stanje_prije": strane[0],
        "stanje_poslije": strane[1],
        "izgubljene_noci": izgubljene,
        "spojene_strane": spojeno,
        "ocjena": ocjena,
    }
    # Datumi na koje treba provjeriti min. boravak (prvi dan svake kratke rupe).
    provjeri = {}
    if rupa_prije and kraj_prije:
        provjeri["min_stay_prije"] = kraj_prije.isoformat()
    if rupa_poslije:
        provjeri["min_stay_poslije"] = odlazak.isoformat()
    if provjeri:
        rezultat["provjeri_min_stay_na_dan"] = provjeri
    return rezultat


def _osnova(kandidat: dict[str, Any]) -> dict[str, Any]:
    return {k: kandidat.get(k) for k in ("id", "naziv", "cijena")}


def _strana(rupa: int | None, min_stay: int) -> str:
    if rupa is None:
        return "otvoreno"
    if rupa == 0:
        return "spojeno"
    if rupa < min_stay:
        return "izgubljeno"
    return "prodivo"


def rangiraj(ulaz: dict[str, Any]) -> list[dict[str, Any]]:
    dolazak, odlazak = _d(ulaz["dolazak"]), _d(ulaz["odlazak"])
    if odlazak <= dolazak:
        raise ValueError("Odlazak mora biti nakon dolaska.")
    min_stay = int(ulaz.get("min_stay", 5))

    procjene = [procijeni(k, dolazak, odlazak, min_stay) for k in ulaz["kandidati"]]
    slobodni = [p for p in procjene if not p["zauzeto"]]

    def kljuc(p: dict[str, Any]) -> tuple:
        cijena = p["cijena"] if p["cijena"] is not None else float("inf")
        return (p["izgubljene_noci"], -p["spojene_strane"], cijena)

    return sorted(slobodni, key=kljuc)


def iz_myrenta(slobodni: dict[str, Any], rezervacije: dict[str, Any], min_stay: int) -> dict[str, Any]:
    """Složi ulaz za rangiraj() iz neizmijenjenih MyRent odgovora."""
    po_objektu: dict[int, list[list[str]]] = {}
    for r in rezervacije["data"]:
        if r.get("active") == "Y":
            po_objektu.setdefault(int(r["object_id"]), []).append([r["from_date"], r["until_date"]])
    return {
        "dolazak": slobodni["date_from"],
        "odlazak": slobodni["date_until"],
        "min_stay": min_stay,
        "kandidati": [
            {"id": p["id"], "naziv": p["name"], "cijena": p.get("price_total"), "rezervacije": po_objektu.get(int(p["id"]), [])}
            for p in slobodni["data"]
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--slobodni", help="spremljeni odgovor search_available_properties")
    parser.add_argument("--rezervacije", help="spremljeni odgovor list_bookings")
    parser.add_argument("--min-stay", type=int, default=5)
    args = parser.parse_args()

    if args.slobodni or args.rezervacije:
        if not (args.slobodni and args.rezervacije):
            parser.error("--slobodni i --rezervacije idu zajedno")
        with open(args.slobodni, encoding="utf-8") as f1, open(args.rezervacije, encoding="utf-8") as f2:
            ulaz = iz_myrenta(json.load(f1), json.load(f2), args.min_stay)
    else:
        ulaz = json.load(sys.stdin)
    json.dump(rangiraj(ulaz), sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
