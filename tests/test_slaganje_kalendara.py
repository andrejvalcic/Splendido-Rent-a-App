import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "alati"))

from slaganje_kalendara import rangiraj  # noqa: E402


def ulaz(*kandidati, min_stay=5):
    return {"dolazak": "2027-07-10", "odlazak": "2027-07-17", "min_stay": min_stay, "kandidati": list(kandidati)}


def k(id, rezervacije, cijena=1000, **extra):
    return {"id": id, "naziv": f"A{id}", "cijena": cijena, "rezervacije": rezervacije, **extra}


def test_popunjena_rupa_je_prva():
    rez = rangiraj(ulaz(
        k(1, [], cijena=500),
        k(2, [["2027-07-03", "2027-07-10"], ["2027-07-17", "2027-07-24"]], cijena=1200),
        k(3, [["2027-07-03", "2027-07-10"]], cijena=900),
    ))
    assert [r["id"] for r in rez] == [2, 3, 1]
    assert rez[0]["ocjena"].startswith("savršeno")


def test_rupa_kraca_od_min_stay_je_izgubljena_i_ide_na_kraj():
    rez = rangiraj(ulaz(
        k(1, [["2027-07-03", "2027-07-08"]], cijena=500),   # 2 noći rupe prije
        k(2, [["2027-07-01", "2027-07-03"]], cijena=900),   # 7 noći rupe, prodivo
    ))
    assert [r["id"] for r in rez] == [2, 1]
    assert rez[1]["izgubljene_noci"] == 2
    assert rez[1]["stanje_prije"] == "izgubljeno"


def test_min_stay_po_kandidatu():
    # rupa od 6 noći poslije: s min_stay 7 je izgubljena, sa zadanim 5 nije
    rez = rangiraj(ulaz(k(1, [["2027-07-23", "2027-07-30"]], min_stay_poslije=7)))
    assert rez[0]["izgubljene_noci"] == 6
    rez = rangiraj(ulaz(k(1, [["2027-07-23", "2027-07-30"]])))
    assert rez[0]["izgubljene_noci"] == 0
    assert rez[0]["provjeri_min_stay_na_dan"] == {"min_stay_poslije": "2027-07-17"}


def test_zauzeti_se_izbacuju():
    rez = rangiraj(ulaz(k(1, [["2027-07-15", "2027-07-20"]]), k(2, [])))
    assert [r["id"] for r in rez] == [2]


def test_odlazak_i_dolazak_isti_dan_nije_preklapanje():
    rez = rangiraj(ulaz(k(1, [["2027-07-17", "2027-07-24"]])))
    assert rez[0]["stanje_poslije"] == "spojeno"


def test_kod_istog_uklapanja_odlucuje_cijena():
    rez = rangiraj(ulaz(k(1, [], cijena=900), k(2, [], cijena=800)))
    assert [r["id"] for r in rez] == [2, 1]


def test_neispravni_datumi():
    with pytest.raises(ValueError):
        rangiraj({"dolazak": "2027-07-10", "odlazak": "2027-07-10", "kandidati": []})


def test_iz_myrenta_preskace_otkazane():
    from slaganje_kalendara import iz_myrenta

    slobodni = {"date_from": "2027-07-10", "date_until": "2027-07-17",
                "data": [{"id": 1, "name": "A", "price_total": 900.0}]}
    rezervacije = {"data": [
        {"object_id": 1, "from_date": "2027-07-03", "until_date": "2027-07-10", "active": "Y"},
        {"object_id": 1, "from_date": "2027-07-17", "until_date": "2027-07-24", "active": "N"},
    ]}
    rez = rangiraj(iz_myrenta(slobodni, rezervacije, 5))
    assert rez[0]["stanje_prije"] == "spojeno"
    assert rez[0]["stanje_poslije"] == "otvoreno"
