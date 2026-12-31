"""Türkiye kayıtlarındaki şehir alanından il plaka kodu.

Alan serbest metin: çoğunda il adı yazıyor, bir bölümünde yalnız ilçe. Tabloda yalnız tek ile ait
ilçe adları ve sık yazım hataları var; Edremit, Ereğli, Merkez gibi belirsizler bilerek yok ve
o kayıtlar haritada sayılmaz.
"""
from __future__ import annotations

import re

# plaka, il adı | ilçeler ve diğer yazımlar (hepsi çevrilmiş, ASCII)
_ROWS = """
01 Adana|Seyhan|Cukurova|Ceyhan|Kozan
02 Adiyaman
03 Afyonkarahisar|Afyon
04 Agri|Dogubayazit
05 Amasya|Merzifon
06 Ankara|Cankaya|Kecioren|Sincan|Mamak|Etimesgut|Pursaklar|Altindag|Yenimahalle|Polatli
07 Antalya|Alanya|Muratpasa|Konyaalti|Kepez|Manavgat|Serik
08 Artvin
09 Aydin|Aydn|Nazilli|Efeler|Kusadasi|Soke|Didim
10 Balikesir|Balikesr|Balkesir|Bandirma|Erdek|Karesi|Bigadic|Gonen|Ayvalik|Altieylul|Susurluk
11 Bilecik
12 Bingol
13 Bitlis
14 Bolu
15 Burdur
16 Bursa|Nilufer|Osmangazi|Inegol|Mudanya|Yildirim|Orhangazi|Mustafakemalpasa|Gemlik
17 Canakkale|Gelibolu|Ezine|Gokceada
18 Cankiri
19 Corum
20 Denizli|Denzl|Pamukkale|Acipayam
21 Diyarbakir
22 Edirne|Edrne|Kesan
23 Elazig
24 Erzincan
25 Erzurum
26 Eskisehir|Eskiehir|Tepebasi|Odunpazari
27 Gaziantep|Antep|Sahinbey|Sehitkamil
28 Giresun
29 Gumushane
30 Hakkari
31 Hatay|Iskenderun|Antakya
32 Isparta
33 Mersin|Icel|Silifke|Mezitli|Tarsus|Erdemli
34 Istanbul|Stanbul|Istambul|Istanbuk|Uskudar|Kartal|Pendik|Maltepe|Kadikoy|Buyukcekmece|Sancaktepe|Umraniye|Esenyurt|Beylikduzu|Atasehir|Avcilar|Tuzla|Basaksehir|Fatih|Sariyer|Kucukcekmece|Eyup|Eyupsultan|Beyoglu|Gaziosmanpasa|Cekmekoy|Bakirkoy|Sultanbeyli|Zeytinburnu|Silivri|Bahcelievler|Bayrampasa|Kagithane|Bagcilar|Arnavutkoy|Sultangazi|Gungoren|Sisli|Catalca|Beykoz
35 Izmir|Zmir|Bergama|Karsiyaka|Buca|Gaziemir|Dikili|Urla|Bornova|Menemen|Menderes|Karabaglar|Torbali|Tire|Seferihisar
36 Kars
37 Kastamonu
38 Kayseri|Melikgazi|Kocasinan|Talas
39 Kirklareli|Krklareli|Kirklaeli|Luleburgaz
40 Kirsehir
41 Kocaeli|Kocael|Koceli|Izmit|Gebze|Darica|Karamursel|Golcuk|Korfez|Kartepe|Derince
42 Konya|Selcuklu|Meram|Karatay|Seydisehir
43 Kutahya
44 Malatya
45 Manisa|Mansa|Yunusemre|Sehzadeler|Salihli|Soma|Alasehir|Turgutlu|Akhisar
46 Kahramanmaras|Maras|Onikisubat|Afsin|Dulkadiroglu
47 Mardin
48 Mugla|Bodrum|Marmaris|Fethiye|Datca|Mentese
49 Mus
50 Nevsehir
51 Nigde
52 Ordu|Altinordu
53 Rize
54 Sakarya|Adapazari|Hendek|Arifiye|Sapanca|Akyazi|Pamukova|Karasu
55 Samsun|Ilkadim
56 Siirt
57 Sinop
58 Sivas
59 Tekirdag|Tekirda|Tekrdag|Corlu|Suleymanpasa|Kapakli|Malkara|Cerkezkoy|Ergene|Sarkoy
60 Tokat
61 Trabzon|Besikduzu|Ortahisar|Akcaabat
62 Tunceli
63 Sanliurfa|Urfa|Siverek
64 Usak
65 Van
66 Yozgat
67 Zonguldak
68 Aksaray
69 Bayburt
70 Karaman
71 Kirikkale
72 Batman
73 Sirnak
74 Bartin|Amasra
75 Ardahan
76 Igdir
77 Yalova
78 Karabuk|Safranbolu
79 Kilis
80 Osmaniye|Kadirli
81 Duzce
"""

PROVINCES: dict[str, str] = {}
_DISTRICTS: dict[str, str] = {}
for _row in _ROWS.strip().splitlines():
    _plate, _names = _row.split(" ", 1)
    _name, *_others = _names.lower().split("|")
    PROVINCES[_name] = _plate
    _DISTRICTS.update(dict.fromkeys(_others, _plate))


def plate_of(city: str) -> str | None:
    """İl adı ilçeden önce gelir; birden çoksa sondaki ("Kartal Istanbul" -> 34)."""
    words = re.findall(r"[a-z]+", city.lower())
    for table in (PROVINCES, _DISTRICTS):
        hits = [table[w] for w in words if w in table]
        if hits:
            return hits[-1]
    return None
