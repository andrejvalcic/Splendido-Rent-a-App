# Splendido – AI agenti

Claude Code agenti za Splendido d.o.o. (Baška, Krk). Nalaze se u `.claude/agents/`.

| Agent | Što radi |
|---|---|
| `opisi` | Opisi apartmana na HR/EN/DE/IT za splendido.hr, Airbnb i Booking |
| `ponude` | Od upita gosta priprema ponudu iz MyRenta. Prvo nudi apartmane u koje se termin najbolje uklapa između postojećih rezervacija |

## Agent `ponude`

Treba spojeni **MyRent** konektor. Agent iz MyRenta samo čita: ne kreira rezervacije, ne mijenja kalendar i ništa ne šalje gostu.

Kako slaže kalendar (`alati/slaganje_kalendara.py`):

- Za svaki slobodni apartman gleda koliko slobodnih noći ostaje prije i poslije traženog termina.
- Rupa kraća od minimalnog boravka (`min_stay` iz MyRent kalendara) znači izgubljene noći. Takav apartman ide na kraj popisa.
- Najbolji je apartman u kojem termin točno popunjava rupu između dvije rezervacije. Iza njega dolazi apartman gdje se termin naslanja na jednu rezervaciju, a cijena odlučuje tek na kraju.

Primjer: u Claude Codeu napiši „Pripremi ponudu za ovaj upit: …“ i zalijepi poruku gosta. Nacrt se sprema u `ponude/`. Ta mapa nije u gitu jer sadrži imena gostiju.

Testovi: `python3 -m pytest tests`
