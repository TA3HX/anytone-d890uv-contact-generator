"""Ekran sınırı, CPS format uyumu ve akıl sağlığı kontrolü için testler.

Bu üçü kırılırsa telsiz tarafında sessizce bozuk çıktı oluşur:
- 16 karakter sınırı aşılırsa isim ekranda taşar,
- sütun sırası kayarsa CPS dosyayı reddeder,
- sayı kontrolü kaçarsa bozuk indirme sağlam listelerin üzerine yazar.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import generator as g


# --- 16 karakter kesme sınırı -------------------------------------------------

def test_short_name_untouched():
    assert g.truncate_name("Ahmet Yilmaz") == "Ahmet Yilmaz"


def test_name_exactly_at_limit_untouched():
    name = "A" * g.NAME_MAX_LEN
    assert g.truncate_name(name) == name


def test_long_name_cut_at_word_boundary():
    # "Mehmet Emin Kara" 16, 17. karakter boşluk sonrası -> son kelime düşer
    assert g.truncate_name("Mehmet Emin Karaoglu") == "Mehmet Emin"


def test_word_ending_exactly_at_limit_is_kept():
    # 16. karakterden sonra boşluk: son kelime tam sığıyor, atılmamalı
    assert g.truncate_name("Vermilion County War Museum") == "Vermilion County"
    assert g.truncate_name("Associazione ARI Sezione di Fano") == "Associazione ARI"


def test_single_long_word_cut_hard():
    # Tek kelimede kesilecek boşluk yok, sert kesiliyor
    assert g.truncate_name("Abdurrahmanoglullari") == "Abdurrahmanoglul"


def test_early_space_does_not_leave_stub():
    # Boşluk sınırın ilk yarısındaysa ("Ali " -> 3. karakter) kelimeden kesmek
    # ekranda "Ali" gibi işe yaramaz bir kalıntı bırakır; onun yerine sert kes.
    assert g.truncate_name("Ali Abdurrahmanoglu") == "Ali Abdurrahmano"


@pytest.mark.parametrize("first,last", [
    ("Abdurrahmanoglullarindan", "Mehmetoglu"),
    ("Ali", "Abdurrahmanoglullari"),
    ("Cok Uzun Bir Isim", "Daha Da Uzun Soyisim"),
    ("Дмитрий", "Александрович"),
])
def test_clean_name_never_exceeds_limit(first, last):
    assert len(g.clean_name(first, last)) <= g.NAME_MAX_LEN


# --- ASCII harf çevirisi ------------------------------------------------------

def test_all_caps_greek_is_fixed_although_transliteration_mixes_case():
    # Φ -> "Ph": çeviriden sonra "ZOGRAPhOU" karışık görünüyordu, düzeltilmiyordu
    assert g.clean_place("ΖΩΓΡΑΦΟΥ") == "Zographou"


def test_mixed_case_source_is_still_left_alone():
    assert g.clean_place("Frankfurt am Main") == "Frankfurt am Main"


def test_caseless_script_falls_back_to_transliterated_value():
    # Korece/Çince'de büyük-küçük harf yok; karar çevrilmiş metne göre verilir
    assert g.clean_name("김", "") == "Gim"


def test_transliteration_leaves_no_backtick():
    assert "`" not in g.clean_place("เมือง")

@pytest.mark.parametrize("raw,expected", [
    ("Çetin", "Cetin"),
    ("Güneş", "Gunes"),
    ("Müller", "Muller"),
    ("José", "Jose"),
])
def test_clean_name_transliterates(raw, expected):
    assert g.clean_name(raw, "") == expected


def test_clean_name_collapses_whitespace():
    assert g.clean_name("  Ali   ", "  Veli  ") == "Ali Veli"


def test_clean_name_is_ascii_for_cyrillic():
    assert g.clean_name("Дмитрий", "").isascii()


# --- Büyük/küçük harf düzeltmesi ----------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("ESMERALDO", "Esmeraldo"),
    ("adriano", "Adriano"),
    ("ANDERSON DOS SANTOS", "Anderson Dos Santos"),
    ("PALMA DE MALLORCA", "Palma De Mallorca"),
])
def test_uniform_case_is_normalised(raw, expected):
    assert g.normalize_case(raw) == expected


@pytest.mark.parametrize("already_correct", [
    "McDonald", "MacKenzie", "LaSalle", "DeBaer",
    "Harry McLean", "Ann MacKenzie", "Jean-Pierre",
])
def test_mixed_case_is_left_alone(already_correct):
    # Bu isimler kaynakta zaten doğru; .title() uygulamak bozardı
    assert g.normalize_case(already_correct) == already_correct


@pytest.mark.parametrize("callsign_like", ["K2BSA", "SV8JNL", "AO-27", "PU7MDH"])
def test_tokens_with_digits_are_left_alone(callsign_like):
    # İsim alanına yazılmış çağrı işaretleri; küçültmek okunmaz hale getirir
    assert g.normalize_case(callsign_like) == callsign_like


def test_initials_survive():
    # title() tek harfe dokunmuyor, ayrı bir kural gerekmiyor
    assert g.normalize_case("J W SMITH") == "J W Smith"
    assert g.normalize_case("j w smith") == "J W Smith"


@pytest.mark.parametrize("already_correct", [
    "Frankfurt am Main", "Jan van der Berg", "Ricardo de Souza",
    "Washington DC", "Sao Paulo SP",
])
def test_lowercase_particles_and_abbreviations_in_correct_fields_survive(already_correct):
    # Parça bazında karar "am" -> "Am", "DC" -> "Dc" yapıyordu; alan zaten doğru
    assert g.normalize_case(already_correct) == already_correct


@pytest.mark.parametrize("raw,expected", [
    ("Saint cloud", "Saint Cloud"),
    ("Sao paulo", "Sao Paulo"),
    ("Stoke on trent", "Stoke on Trent"),
    ("Tony de martino", "Tony de Martino"),
    ("PUGET sur Argens", "PUGET sur Argens"),
    ("jugovzhodna Slovenija", "Jugovzhodna Slovenija"),
])
def test_forgotten_lowercase_words_in_mixed_fields_are_fixed(raw, expected):
    # Alan bazında karar bunları olduğu gibi bırakıyordu; kısa bağlaçlar ve
    # büyük harfli parçalar yine korunuyor
    assert g.normalize_case(raw) == expected


@pytest.mark.parametrize("already_correct", [
    "Newcastle upon Tyne", "Weston super Mare", "Cassano delle Murge",
    "Snohomish ACS", "NZART Branch",
])
def test_long_connectors_and_acronyms_in_mixed_fields_survive(already_correct):
    assert g.normalize_case(already_correct) == already_correct


def test_case_fix_applies_through_clean_name():
    assert g.clean_name("ESMERALDO", "FORTALEZA") == "Esmeraldo"
    assert g.clean_name("carlos", "") == "Carlos"


def test_first_and_last_name_are_cased_separately():
    # "Jean DUPONT" birleşik alan olarak karışık kutulu; soyad yine düzelmeli
    assert g.clean_name("Jean", "DUPONT") == "Jean Dupont"
    assert g.clean_name("Jan", "van der Berg") == "Jan van der Berg"


def test_trailing_space_from_transliteration_is_dropped():
    # unidecode CJK sonrası boşluk bırakıyor
    assert g.transliterate_field("张三") == "Zhang San"
    assert g.clean_name("张三", "") == "Zhang San"


def test_newline_inside_field_does_not_reach_csv():
    assert g.transliterate_field("United\nKingdom") == "United Kingdom"


def test_case_fix_applies_to_places():
    assert g.clean_place("FORTALEZA") == "Fortaleza"
    assert g.clean_place("ribeirao pires") == "Ribeirao Pires"
    assert g.clean_place("") == ""


def test_callsign_fallback_is_not_lowercased():
    # Çağrı işareti isim alanına düşerse büyük harf kalmalı
    raw = ("RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
           "2021682,SZ1GRC,,,Athens,,Greece\n")
    assert g.parse_dmr(raw)[0]["name"] == "SZ1GRC"


def test_country_is_not_case_normalised():
    # Bölge filtresi ülke adına bakıyor; buraya dokunmak eşleşmeyi etkiler
    assert g.transliterate_field("UNITED KINGDOM") == "UNITED KINGDOM"


# --- Ülke eşleşmesi -----------------------------------------------------------

@pytest.mark.parametrize("spelling", [
    "Bosnia and Hercegovina",  # radioid.net bu yazımı kullanıyor
    "Bosnia and Herzegovina",
    "Luxemburg",
    "Luxembourg",
    "Macedonia",
    "North Macedonia",
    "Corsica",
    "Gibraltar",
    "Faroe Islands",
    "Aaland Islands",
    "TURKIYE",
    " Germany ",
])
def test_known_european_spellings_match(spelling):
    assert g.is_european_country(spelling)


@pytest.mark.parametrize("country", ["United States", "China", "Brazil", "", "Japan"])
def test_non_european_countries_do_not_match(country):
    assert not g.is_european_country(country)


def test_turkey_spellings():
    assert g.is_turkish_country("Turkiye")
    assert g.is_turkish_country("Turkey")
    assert not g.is_turkish_country("Turkmenistan")


# --- MCC ön eki ---------------------------------------------------------------

@pytest.mark.parametrize("radio_id", ["2860001", "2620123", "2350001", "2500001"])
def test_european_mcc_ids(radio_id):
    assert g.is_european_id(radio_id)


@pytest.mark.parametrize("radio_id", ["3100001", "5050001", "7220001", "286", "28600012"])
def test_non_european_mcc_ids(radio_id):
    assert not g.is_european_id(radio_id)


def test_turkish_mcc_id():
    assert g.is_turkish_id("2860001")
    assert not g.is_turkish_id("2620001")
    assert not g.is_turkish_id("286000")  # 7 haneden kısa


def test_country_gap_report_finds_unknown_spelling():
    records = [
        {"radio_id": "2990001", "country": "Ruritania"},
        {"radio_id": "2990002", "country": "Ruritania"},
        {"radio_id": "2860001", "country": "Turkiye"},
        {"radio_id": "3100001", "country": "United States"},
    ]
    assert g.find_country_gaps(records) == {"Ruritania": 2}


# --- CPS format uyumu ---------------------------------------------------------

def test_dmr_header_is_exact():
    # Sütun sırası veya başlık değişirse CPS dosyayı reddeder.
    assert g.DMR_HEADER == [
        "No.", "Radio ID", "Callsign", "Name", "City", "State", "Country",
        "Remarks", "Call Type", "Call Alert",
    ]


def test_nxdn_header_is_exact():
    assert g.NXDN_HEADER == [
        "RADIO_ID", "CALLSIGN", "FIRST_NAME", "LAST_NAME", "CITY", "STATE",
        "COUNTRY", "Attr", "TxForbid", "Ring",
    ]


def _dmr_record(**over):
    base = {"radio_id": "2860001", "callsign": "TA3HRJ", "name": "Erhan",
            "city": "Izmir", "state": "", "country": "Turkiye"}
    base.update(over)
    return base


def test_dmr_csv_layout(tmp_path):
    path = tmp_path / "dmr.csv"
    g.write_dmr_csv([_dmr_record(), _dmr_record(radio_id="2860002")], path)
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == g.DMR_HEADER
    assert rows[1] == ["1", "2860001", "TA3HRJ", "Erhan", "Izmir", "", "Turkiye",
                       "", "Private Call", "None"]
    assert rows[2][0] == "2"  # No. sütunu 1'den artıyor


def test_dmr_csv_quotes_every_field(tmp_path):
    path = tmp_path / "dmr.csv"
    g.write_dmr_csv([_dmr_record()], path)
    first_line = path.read_text(encoding="utf-8").splitlines()[1]
    assert first_line.startswith('"1","2860001"')
    assert first_line.count('"') == 20  # 10 sütun x 2 tırnak


def test_nxdn_csv_layout(tmp_path):
    path = tmp_path / "nx.csv"
    g.write_nxdn_csv([{"radio_id": "615", "callsign": "TA1SA", "first_name": "Yener",
                       "last_name": "", "city": "Istanbul", "state": "Marmara",
                       "country": "Turkiye"}], path)
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == g.NXDN_HEADER
    assert rows[1] == ["615", "TA1SA", "Yener", "", "Istanbul", "Marmara",
                       "Turkiye", "0", "0", "0"]


def test_csv_uses_crlf(tmp_path):
    # CPS satır sonu olarak CRLF bekliyor; newline="" + csv modülü bunu üretir.
    path = tmp_path / "dmr.csv"
    g.write_dmr_csv([_dmr_record()], path)
    assert path.read_bytes().count(b"\r\n") == 2


# --- Akıl sağlığı kontrolü ----------------------------------------------------

GOOD = {"dmr_turkey": 8342, "dmr_europe": 112901, "dmr_world": 311401,
        "nxdn_turkey": 629, "nxdn_europe": 5965, "nxdn_world": 17434}


def test_sanity_passes_on_normal_growth():
    grown = {k: v + 100 for k, v in GOOD.items()}
    assert g.check_sanity(grown, GOOD) == []


def test_sanity_passes_on_small_drop():
    # Silinen ID'ler yüzünden küçük düşüşler normal
    slightly_lower = {k: int(v * 0.95) for k, v in GOOD.items()}
    assert g.check_sanity(slightly_lower, GOOD) == []


def test_sanity_catches_empty_download():
    empty = {k: 0 for k in GOOD}
    problems = g.check_sanity(empty, GOOD)
    assert problems
    assert any("dmr_world" in p for p in problems)


def test_sanity_catches_half_sized_list():
    halved = dict(GOOD, dmr_europe=GOOD["dmr_europe"] // 2)
    assert any("dmr_europe" in p for p in g.check_sanity(halved, GOOD))


def test_absolute_floor_applies_without_baseline():
    assert g.check_sanity({k: 0 for k in GOOD}, None)
    assert g.check_sanity(GOOD, None) == []


def test_baseline_with_unexpected_keys_is_ignored():
    # Taban ileride yeni anahtar kazanırsa kontrol patlamamalı
    baseline = dict(GOOD, generated_at="2026-09-07")
    assert g.check_sanity(GOOD, baseline) == []


# --- Ülke listeleri --------------------------------------------------------------

def _rec(rid, country):
    return {"radio_id": rid, "callsign": "N0CALL", "name": "A", "first_name": "A",
            "last_name": "", "city": "", "state": "", "country": country}


def test_country_split_merges_spellings_and_reports_unknown():
    by, unknown = g.split_by_country(
        [_rec("2300001", "Czech Republic"), _rec("2300002", "Czechia"),
         _rec("2860001", ""), _rec("3100001", "Atlantis")],
        lambda r: g.is_turkish_id(r["radio_id"]))
    assert {k: len(v) for k, v in by.items()} == {"CZ": 2, "TR": 1}
    assert unknown == {"Atlantis": 1}


def test_every_european_spelling_has_a_country_list():
    missing = [c for c in g.EUROPE_COUNTRIES if g.normalize_country(c) not in g.COUNTRY_CODES]
    assert missing == []


def test_every_country_has_a_flag_and_a_plain_file_name():
    flags = Path(g.__file__).parent / "assets" / "flags"
    for code, name in g.NAMES.items():
        assert (flags / f"{code.lower()}.webp").is_file(), f"{code} icin bayrak yok"
        assert re.fullmatch(r"[A-Za-z' -]+", name), name
    assert len(set(g.NAMES.values())) == len(g.NAMES)


def test_country_files_match_the_index_and_old_ones_go(tmp_path):
    (tmp_path / "countries").mkdir()
    (tmp_path / "countries" / "old.csv").write_text("x")
    g.write_country_lists({"DE": [_rec("2620001", "Germany")]},
                          {"DE": [_rec("1", "Germany")], "FR": [_rec("2", "France")]}, tmp_path)
    index = json.loads((tmp_path / "countries.json").read_text(encoding="utf-8"))
    assert index == {"DE": ["Germany", 1, 1], "FR": ["France", 0, 1]}
    assert sorted(p.name for p in (tmp_path / "countries").iterdir()) == [
        "DMR Digital Contact List - Germany.csv", "NX Digital Contact List - France.csv",
        "NX Digital Contact List - Germany.csv"]


# --- index.html ile stats.json sözleşmesi -------------------------------------

INDEX_HTML = Path(__file__).resolve().parent.parent / "index.html"
STAT_KEYS = ["dmr_turkey", "dmr_europe", "dmr_world",
             "nxdn_turkey", "nxdn_europe", "nxdn_world"]


def test_page_has_a_cell_for_every_count():
    # Sayı yazılacak yeri olmayan bir anahtar sayfada sessizce kaybolur
    html = INDEX_HTML.read_text(encoding="utf-8")
    for key in STAT_KEYS:
        assert f'id="{key}"' in html, f"{key} icin hucre yok"


def test_page_has_a_slot_for_the_timestamp():
    assert 'id="generated_at"' in INDEX_HTML.read_text(encoding="utf-8")


def test_page_has_no_build_time_placeholders():
    # Tarih artık stats.json'dan geliyor; build'de sed ile doldurulan yer kalmamalı
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "{{" not in html, "sayfada doldurulmamis yer tutucu kalmis"


def test_workflow_publishes_every_local_file_the_page_loads():
    # Sayfanın yüklediği CSS/görsel _site'a kopyalanmazsa site temasız yayınlanır.
    # CSV'ler ve stats.json output/'tan geliyor, depoda değil.
    root = Path(__file__).resolve().parent.parent
    html = INDEX_HTML.read_text(encoding="utf-8")
    workflow = (root / ".github" / "workflows" / "generate.yml").read_text(encoding="utf-8")
    local = [ref for ref in re.findall(r'(?:href|src)="([^"#]+)"', html)
             if "://" not in ref and ref not in ("./", "stats.json")
             and not ref.endswith(".csv")]
    assert local, "sayfada yerel dosya bulunamadi; desen bozulmus olabilir"
    for ref in local:
        assert (root / ref).is_file(), f"{ref} depoda yok"
        top = ref.split("/")[0]
        assert top in workflow, f"{ref} workflow'da _site'a kopyalanmiyor"


def test_every_translated_element_has_both_languages():
    # Sözlükte karşılığı olmayan öğe dil değişince eski dilde takılı kalır
    html = INDEX_HTML.read_text(encoding="utf-8")
    used = set(re.findall(r'data-i(?:-aria)?="(\w+)"', html))
    tr_block = html.split("tr: {", 1)[1].split("en: {", 1)[0]
    en_block = html.split("en: {", 1)[1].split("};", 1)[0]
    key = re.compile(r"^\s*(\w+):", re.MULTILINE)
    tr_keys, en_keys = set(key.findall(tr_block)), set(key.findall(en_block))
    assert used, "sayfada data-i bulunamadi; desen bozulmus olabilir"
    assert used <= tr_keys, f"TR sozlukte eksik: {sorted(used - tr_keys)}"
    assert used <= en_keys, f"EN sozlukte eksik: {sorted(used - en_keys)}"
    assert tr_keys == en_keys, f"diller esit degil: {sorted(tr_keys ^ en_keys)}"


def test_workflow_does_not_patch_the_page():
    workflow = (Path(__file__).resolve().parent.parent
                / ".github" / "workflows" / "generate.yml").read_text(encoding="utf-8")
    assert "sed -i" not in workflow


# --- Girdi doğrulama ----------------------------------------------------------

def test_require_csv_accepts_real_header():
    raw = "RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n1,TA3HRJ,,,,,\n"
    assert g.require_csv(raw, "test", ["RADIO_ID", "CALLSIGN", "COUNTRY"]) == raw


def test_require_csv_rejects_html_error_page():
    # radioid.net 200 ile HTML dönebiliyor; bu durum sessizce 0 kayda dönüşmemeli
    with pytest.raises(SystemExit):
        g.require_csv("<!DOCTYPE html><html><body>503</body></html>", "test",
                      ["RADIO_ID", "CALLSIGN", "COUNTRY"])


def test_require_csv_rejects_empty_body():
    with pytest.raises(SystemExit):
        g.require_csv("", "test", ["RADIO_ID"])


# --- Ayrıştırma ---------------------------------------------------------------

DMR_SAMPLE = (
    "RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
    "2860001,TA3HRJ,Erhan,Özkan,İzmir,,Turkiye\n"
    "2860001,TA3HRJ,Erhan,Özkan,İzmir,,Turkiye\n"       # yinelenen ID
    "notanid,XX0XXX,Bad,Row,,,Nowhere\n"                # geçersiz ID
    "2621234,DL1ABC,Jürgen,Müller,München,,Germany\n"
)


def test_parse_dmr_drops_duplicates_and_invalid_rows():
    records = g.parse_dmr(DMR_SAMPLE)
    assert [r["radio_id"] for r in records] == ["2860001", "2621234"]


def test_parse_dmr_transliterates_all_fields():
    records = g.parse_dmr(DMR_SAMPLE)
    assert records[0]["name"] == "Erhan Ozkan"
    assert records[0]["city"] == "Izmir"
    assert records[1]["city"] == "Munchen"
    assert all(v.isascii() for r in records for v in r.values())


def test_nameless_record_falls_back_to_callsign():
    # radioid.net'te ismi boş kayıtlar var; ekranda boş satır görünmesin
    raw = ("RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
           "2021682,SZ1GRC,,,Athens,,Greece\n")
    assert g.parse_dmr(raw)[0]["name"] == "SZ1GRC"


def test_callsign_fallback_respects_display_limit():
    raw = ("RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
           "2021683,ABCDEFGHIJKLMNOPQRSTU,,,Athens,,Greece\n")
    assert len(g.parse_dmr(raw)[0]["name"]) <= g.NAME_MAX_LEN


def test_real_name_wins_over_callsign():
    raw = ("RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
           "2860001,TA3HRJ,Erhan,,Izmir,,Turkiye\n")
    assert g.parse_dmr(raw)[0]["name"] == "Erhan"


def test_parse_nxdn_keeps_first_and_last_separate():
    raw = ("RADIO_ID,CALLSIGN,FIRST_NAME,LAST_NAME,CITY,STATE,COUNTRY\n"
           "615,TA1SA,Yener,Güneş,İstanbul,Marmara Region,Turkiye\n")
    records = g.parse_nxdn(raw)
    assert records[0]["first_name"] == "Yener"
    assert records[0]["last_name"] == "Gunes"
    assert records[0]["city"] == "Istanbul"


# --- Sayfadaki istatistikler -----------------------------------------------------

def test_history_keeps_published_days_and_adds_today():
    old = {"history": {"2030-01-01": [1, 2, 3, 4, 5, 6], "2030-01-02": "bozuk"}}
    history = g.merge_history(old, GOOD, "2030-01-03")
    assert history["2030-01-01"] == [1, 2, 3, 4, 5, 6]
    assert "2030-01-02" not in history
    assert history["2030-01-03"] == [GOOD[k] for k in STAT_KEYS]
    assert list(history) == sorted(history)


def test_history_starts_from_the_seed_without_a_baseline():
    history = g.merge_history(None, GOOD, "2030-01-03")
    assert len(history) == 90 and all(len(v) == 6 for v in history.values())


def test_page_and_generator_agree_on_the_count_order():
    # Geçmiş serisi anahtarsız; sıra ayrışırsa sayfa yanlış satırın farkını gösterir
    assert list(g.STAT_KEYS) == STAT_KEYS
    html = INDEX_HTML.read_text(encoding="utf-8")
    page = html.split("const COUNT_KEYS = [", 1)[1].split("]", 1)[0]
    assert re.findall(r'"(\w+)"', page) == STAT_KEYS


@pytest.mark.parametrize("city,plate", [
    ("Istanbul", "34"), ("Kartal Istanbul", "34"), ("KADIKOY", "34"), ("Afyon", "03"),
    ("Edremit", None), ("Merkez", None), ("", None),
])
def test_province_from_city(city, plate):
    assert g.provinces.plate_of(city) == plate


def test_every_plate_is_known_and_on_the_page():
    plates = sorted(g.provinces.PROVINCES.values())
    assert plates == [f"{i:02d}" for i in range(1, 82)]
    html = INDEX_HTML.read_text(encoding="utf-8")
    grid = html.split("const PROVINCE_GRID = [", 1)[1].split("].flat()", 1)[0]
    assert sorted(int(n) for n in re.findall(r"\d+", grid) if n != "0") == list(range(1, 82))


def test_top_names_count_each_callsign_once():
    rows = [{"callsign": c, "name": n} for c, n in
            (("N0CALL", "Ali Veli"), ("N0CALL", "Ali Veli"), ("N1CALL", "Ayse"), ("N2CALL", "Ayse B"),
             ("N3CALL", "N3CALL"), ("N4CALL", ""))]
    assert g.top_names(rows) == [["Ayse", 2], ["Ali", 1]]


def test_flag_layout_has_no_overlap_and_grows_with_records():
    counts = {"US": 134000, "DE": 18600, "TR": 8900, "GR": 1500, "BG": 700, "CY": 200, "MC": 5, "XX": 9, "FR": 0}
    result = g.flagmap.layout(counts)
    flags, ratio = result["flags"], result["ratio"]
    assert [f[0] for f in flags] == ["US", "DE", "TR", "GR", "BG", "CY", "MC"]
    assert [f[3] for f in flags] == sorted((f[3] for f in flags), reverse=True)
    for i, (_, x, y, w) in enumerate(flags):
        assert -0.02 <= x and x + w <= 100.02
        for _, x2, y2, w2 in flags[i + 1:]:
            across = min(x + w, x2 + w2) - max(x, x2)
            down = min(y * ratio + w * .75, y2 * ratio + w2 * .75) - max(y * ratio, y2 * ratio)
            assert across < 0.05 or down < 0.05


def test_every_country_has_a_place_and_a_large_flag():
    root = INDEX_HTML.parent
    for code in g.NAMES:
        assert code in g.flagmap.CENTRES, f"{code} flagmap.py'de yok"
        assert (root / "assets" / "flags-large" / f"{code.lower()}.webp").is_file(), code


def test_growth_keeps_one_point_per_quarter_and_today():
    counts = {f"{a}{b}": 1000 - i for i, (a, b) in enumerate((a, b) for a in "ABCDEF" for b in "ABCDEFGH")}
    old = {"growth": {"2030-01-02": {"US": 5}, "2030-02-10": {"US": 6}, "2030-04-01": {"US": 7}, "2030-04-09": {"US": 8}}}
    growth = g.merge_growth(old, counts, "2030-05-05")
    assert [d for d in growth if d > "2030"] == ["2030-01-02", "2030-04-01", "2030-05-05"]
    assert growth["2020-07-01"]["TR"] == 1996
    assert len(growth["2030-05-05"]) == g.GROWTH_COUNTRIES and "AA" in growth["2030-05-05"]


def test_growth_starts_from_the_seed_without_a_baseline():
    growth = g.merge_growth(None, {"US": 1}, "2030-01-01")
    assert len(growth) == 27 and list(growth) == sorted(growth)
