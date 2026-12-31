"""Anytone D890UV Contact List Generator — radioid.net to CPS-compatible CSV."""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from unidecode import unidecode

import flagmap
import provinces
from countries import NAMES, SPELLINGS

DMR_URL = "https://radioid.net/static/user.csv"
NXDN_URL = "https://radioid.net/static/nxdn.csv"

# Bir önceki başarılı çalışmanın sayıları; kaynak bozulduğunda karşılaştırma tabanı.
BASELINE_STATS_URL = "https://contacts.aprsagent.com/stats.json"

DOWNLOAD_TIMEOUT = 120
BASELINE_TIMEOUT = 30

# Listeler bir gecede bu oranın altına düşmez; düşüyorsa kaynak bozulmuştur.
MIN_RATIO = 0.80

# Taban yoksa (ilk çalışma, Pages erişilemiyor) mutlak alt sınır.
ABSOLUTE_FLOORS = {"dmr_world": 200_000, "nxdn_world": 10_000}

NAME_MAX_LEN = 16
OUTPUT_DIR = Path(__file__).parent / "output"
HISTORY_SEED = Path(__file__).parent / "history_seed.json"
GROWTH_SEED = Path(__file__).parent / "growth_seed.json"
GROWTH_COUNTRIES = 30

# stats.json'daki sayılar; geçmiş serisindeki sıra da bu.
STAT_KEYS = ("dmr_turkey", "dmr_europe", "dmr_world",
             "nxdn_turkey", "nxdn_europe", "nxdn_world")

# radioid.net'te aynı ülke birden çok yazımla geçiyor; hepsi burada olmak zorunda.
# Karşılaştırma normalize edilerek yapılır (bkz. normalize_country).
EUROPE_COUNTRIES = {
    "Albania", "Andorra", "Armenia", "Austria", "Azerbaijan", "Belarus", "Belgium",
    "Bosnia and Herzegovina", "Bosnia and Hercegovina", "Bulgaria", "Corsica",
    "Croatia", "Cyprus", "Czech Republic", "Czechia", "Denmark", "Estonia",
    "Faroe Islands", "Finland", "France", "Georgia", "Germany", "Gibraltar",
    "Greece", "Greenland", "Hungary", "Iceland", "Ireland", "Isle of Man", "Italy",
    "Kazakhstan", "Kosovo", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg",
    "Luxemburg", "Macedonia", "Malta", "Moldova", "Monaco", "Montenegro",
    "Netherlands", "North Macedonia", "Norway", "Poland", "Portugal", "Romania",
    "Russia", "Aland Islands", "Aaland Islands", "San Marino", "Serbia", "Slovakia",
    "Slovenia", "Spain", "Sweden", "Switzerland", "Turkiye", "Turkey", "Ukraine",
    "United Kingdom", "Vatican City",
}

TURKEY_COUNTRIES = {"Turkey", "Turkiye"}

DMR_HEADER = ["No.", "Radio ID", "Callsign", "Name", "City", "State", "Country",
              "Remarks", "Call Type", "Call Alert"]
NXDN_HEADER = ["RADIO_ID", "CALLSIGN", "FIRST_NAME", "LAST_NAME", "CITY", "STATE",
               "COUNTRY", "Attr", "TxForbid", "Ring"]


def normalize_country(value: str) -> str:
    return " ".join(unidecode(value).lower().replace(".", " ").split())


EUROPE_NORMALIZED = {normalize_country(c) for c in EUROPE_COUNTRIES}
TURKEY_NORMALIZED = {normalize_country(c) for c in TURKEY_COUNTRIES}


COUNTRY_CODES = {normalize_country(s): code
                 for code, names in SPELLINGS.items() for s in names}


def split_by_country(records: list[dict], turkish) -> tuple[dict, dict]:
    """{ISO kodu: kayıtlar} ve tabloda olmayan yazımların sayıları.

    Türkiye için bölge listesiyle aynı ölçüt (`turkish`) kullanılır; sayfada iki
    satır farklı sayı göstermesin.
    """
    out: dict[str, list[dict]] = {}
    unknown: dict[str, int] = {}
    for r in records:
        code = "TR" if turkish(r) else COUNTRY_CODES.get(normalize_country(r["country"]))
        if code:
            out.setdefault(code, []).append(r)
        else:
            unknown[r["country"]] = unknown.get(r["country"], 0) + 1
    return out, unknown


def write_country_lists(dmr: dict, nxdn: dict, out_dir: Path) -> None:
    """countries/ altına ülke başına en çok iki CSV, yanına countries.json.

    Klasör her seferinde baştan yazılır: listesi kalmayan ülkenin eski dosyası
    yayında kalmasın.
    """
    folder = out_dir / "countries"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    index = {}
    for code in sorted(set(dmr) | set(nxdn)):
        d, n = dmr.get(code, []), nxdn.get(code, [])
        if d:
            write_dmr_csv(d, folder / f"DMR Digital Contact List - {NAMES[code]}.csv", quiet=True)
        if n:
            write_nxdn_csv(n, folder / f"NX Digital Contact List - {NAMES[code]}.csv", quiet=True)
        index[code] = [NAMES[code], len(d), len(n)]
    with open(out_dir / "countries.json", "w", encoding="utf-8") as f:
        json.dump(index, f, separators=(",", ":"))
    print(f"  Generated: countries/ ({len(index)} countries)")


def is_european_country(country: str) -> bool:
    return normalize_country(country) in EUROPE_NORMALIZED


def is_turkish_country(country: str) -> bool:
    return normalize_country(country) in TURKEY_NORMALIZED


def is_european_id(radio_id: str) -> bool:
    """DMR ID'sinin ilk üç hanesi MCC ülke kodudur; 2xx bloğu tamamen Avrupa'ya ayrılmış.

    Ülke adına bakmaktan sağlam: radioid.net yazımı değiştirince kırılmıyor.
    """
    return len(radio_id) == 7 and radio_id.startswith("2")


def is_turkish_id(radio_id: str) -> bool:
    """MCC 286 = Türkiye."""
    return len(radio_id) == 7 and radio_id.startswith("286")


def download(url: str, label: str, timeout: int = DOWNLOAD_TIMEOUT) -> str:
    print(f"Downloading {label}...", end=" ", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "AnytoneContactGen/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            # utf-8-sig: dosya BOM ile gelirse ilk sütun "﻿RADIO_ID" olur,
            # require_csv yine geçer ama her satır geçersiz sayılıp 0 kayıt çıkar.
            data = resp.read().decode("utf-8-sig", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print("FAILED.")
        sys.exit(f"ERROR: {label} could not be downloaded: {exc}")
    print("done.")
    return data


def require_csv(raw: str, label: str, required_columns: list[str]) -> str:
    """radioid.net 200 ile HTML hata sayfası döndürebiliyor; öyleyse burada dur."""
    header = raw.split("\n", 1)[0] if raw else ""
    missing = [c for c in required_columns if c not in header]
    if missing:
        preview = header[:120].replace("\r", "")
        sys.exit(f"ERROR: {label} is not the expected CSV "
                 f"(missing columns: {', '.join(missing)}; got: {preview!r})")
    return raw


def truncate_name(name: str) -> str:
    if len(name) <= NAME_MAX_LEN:
        return name
    truncated = name[:NAME_MAX_LEN]
    # Kesim tam kelime sınırına düştüyse son kelime sığmış demektir; geriye gidip onu
    # atmak "Vermilion County War Museum"u "Vermilion" yapıyordu (2026-10-22: 134 kayıt).
    if name[NAME_MAX_LEN] == " ":
        return truncated.rstrip()
    last_space = truncated.rfind(" ")
    if last_space > NAME_MAX_LEN // 2:
        return truncated[:last_space]
    return truncated


# 4+ harfli olup yer adlarında küçük yazılan bağlaçlar ("Newcastle upon Tyne",
# "Weston super Mare", "Cassano delle Murge").
LOWERCASE_CONNECTORS = {"upon", "under", "near", "super", "della", "delle", "dello",
                        "degli", "sous", "unter", "uber", "sobre"}


def is_lowercase_word(token: str) -> bool:
    """Karışık kutulu alanın içinde unutulmuş küçük harf mi ("Saint cloud").

    3 harf ve altı bilerek dışarıda: o sınıf neredeyse tamamen bağlaç
    (de, am, van, der, nad, og, sur — 2026-09-24 verisinde 7.854 parça). Büyük harfli
    parçalara hiç dokunulmuyor: 4+ harflilerin yarısı kısaltma (ARES, NZART, DARC).
    """
    return (token.isalpha() and token.islower() and len(token) >= 4
            and token not in LOWERCASE_CONNECTORS)


def normalize_case(value: str, source: str | None = None) -> str:
    """CAPS LOCK ile ya da tamamen küçük harfle girilmiş parçaları düzeltir.

    radioid.net kayıtlarının bir kısmı "ESMERALDO", bir kısmı "adriano" biçiminde;
    telsiz listesinde bunlar yan yana durunca dağınık görünüyor.

    Karar parça bazında değil **alan bazında** veriliyor: alanın tamamı tek biçimde
    kutulanmışsa düzeltiliyor, değilse alan olduğu gibi kalıyor. Parça bazında karar
    doğru yazılmış alanların içindeki küçük harfli ekleri ve kısaltmaları bozuyordu:
    "Frankfurt am Main" -> "Frankfurt Am Main", "Jan van der Berg" -> "Jan Van Der
    Berg", "Washington DC" -> "Washington Dc".

    Karışık kutulu alanda yalnızca unutulmuş 4+ harfli küçük kelimeler düzeltiliyor
    ("Saint cloud" -> "Saint Cloud", bkz. is_lowercase_word). Alan bazında karar tek
    başına bunları olduğu gibi bırakıyordu (2026-09-24 verisinde ~1.700 alan).

    Dokunulmayanlar:
    - Karışık kutulu alanların geri kalanı (McDonald, MacKenzie, "Frankfurt am Main",
      "Washington DC") — zaten doğru yazılmış, düzleştirmek bozardı.
    - Rakam içeren parçalar — isim alanına yazılmış çağrı işaretleri (K2BSA, SV8JNL).

    Baş harfler ayrı bir kural istemiyor: title() tek harfi olduğu gibi bırakıyor,
    "J W SMITH" -> "J W Smith".

    Tamamı büyük yazılmış bir ad zaten kendi iç kutulamasını kaybetmiş durumda;
    "MCDONALD" buradan "Mcdonald" çıkar, "McDonald" değil. Bilgi kaynakta yok.

    `source` harf çevirisinden önceki ham değerdir; karar onun büyük/küçük harflerine
    bakılarak verilir. Çeviri tek harfi ikiye açabiliyor (Yunanca Φ -> "Ph"), bu yüzden
    tamamı büyük "ΖΩΓΡΑΦΟΥ" çeviriden sonra karışık "ZOGRAPhOU" görünüp düzeltilmiyordu.
    Kaynakta büyük/küçük harf ayrımı yoksa (Çince, Korece, Tayca) çevrilmiş değere bakılır.
    """
    cased = [c for c in (source or value) if c.isupper() or c.islower()]
    if not cased:
        cased = [c for c in value if c.isupper() or c.islower()]
    uniform = (all(c.isupper() for c in cased)
               or all(c.islower() for c in cased))
    if not uniform:
        return " ".join(token.title() if is_lowercase_word(token) else token
                        for token in value.split())
    return " ".join(token if any(c.isdigit() for c in token) else token.title()
                    for token in value.split())


def clean_name(first: str, last: str) -> str:
    # Ad ve soyad ayrı kutulanıyor: "Jean" + "DUPONT" birleşince karışık kutulu
    # tek alan olur ve normalize_case ona dokunmaz; ayrı ayrı bakınca soyad düzelir.
    parts = [normalize_case(transliterate_field(p), p) for p in (first, last) if p.strip()]
    return truncate_name(" ".join(p for p in parts if p))


def transliterate_field(value: str) -> str:
    """Ülke adı için kutulama yapılmaz — bölge filtresi ham değere bakıyor.

    Boşluk yine de sadeleştiriliyor: unidecode CJK karakterlerin arkasına boşluk
    bırakıyor ("张三" -> "Zhang San "), alan içindeki satır sonu da CSV'de çok
    satırlı bir hücre üretirdi. unidecode'un bazı işaretler için bıraktığı ters
    tırnak da atılıyor: Tayca "เมือง" -> "emuue`ng", ekranda "Emuue`Ng" görünüyordu.
    """
    return " ".join(unidecode(value).replace("`", "").split())


def clean_place(value: str) -> str:
    """Şehir ve bölge alanları da karışık kutulu geliyor (FORTALEZA, osasco)."""
    return normalize_case(transliterate_field(value), value)


def parse_dmr(raw: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw))
    seen_ids: set[str] = set()
    records = []
    transliterated = 0
    skipped_dup = 0
    skipped_invalid = 0
    named_from_callsign = 0

    for row in reader:
        radio_id = row.get("RADIO_ID", "").strip()
        if not radio_id.isdigit():
            skipped_invalid += 1
            continue

        if radio_id in seen_ids:
            skipped_dup += 1
            continue
        seen_ids.add(radio_id)

        callsign = row.get("CALLSIGN", "").strip()
        first = row.get("FIRST_NAME", "")
        last = row.get("LAST_NAME", "")
        name_raw = f"{first.strip()} {last.strip()}".strip()
        name = clean_name(first, last)
        if name != name_raw:
            transliterated += 1
        if not name:
            # Telsiz ekranında boş satır yerine çağrı işareti görünsün.
            name = truncate_name(unidecode(callsign))
            named_from_callsign += 1

        records.append({
            "radio_id": radio_id,
            "callsign": callsign,
            "name": name,
            "city": clean_place(row.get("CITY", "")),
            "state": clean_place(row.get("STATE", "")),
            "country": transliterate_field(row.get("COUNTRY", "")),
        })

    print(f"  Parsed {len(records):,} DMR records")
    print(f"  Removed {skipped_dup:,} duplicates, {skipped_invalid:,} invalid")
    print(f"  Rewrote {transliterated:,} names (transliteration and capitalisation)")
    print(f"  Used callsign as name for {named_from_callsign:,} records")
    return records


def parse_nxdn(raw: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw))
    seen_ids: set[str] = set()
    records = []
    transliterated = 0
    skipped_dup = 0
    skipped_invalid = 0

    for row in reader:
        radio_id = row.get("RADIO_ID", "").strip()
        if not radio_id.isdigit():
            skipped_invalid += 1
            continue

        if radio_id in seen_ids:
            skipped_dup += 1
            continue
        seen_ids.add(radio_id)

        first_raw = row.get("FIRST_NAME", "").strip()
        last_raw = row.get("LAST_NAME", "").strip()
        first = (truncate_name(normalize_case(transliterate_field(first_raw), first_raw))
                 if first_raw else "")
        last = (truncate_name(normalize_case(transliterate_field(last_raw), last_raw))
                if last_raw else "")
        if first != first_raw or last != last_raw:
            transliterated += 1

        records.append({
            "radio_id": radio_id,
            "callsign": row.get("CALLSIGN", "").strip(),
            "first_name": first,
            "last_name": last,
            "city": clean_place(row.get("CITY", "")),
            "state": clean_place(row.get("STATE", "")),
            "country": transliterate_field(row.get("COUNTRY", "")),
        })

    print(f"  Parsed {len(records):,} NXDN records")
    print(f"  Removed {skipped_dup:,} duplicates, {skipped_invalid:,} invalid")
    print(f"  Rewrote {transliterated:,} names (transliteration and capitalisation)")
    return records


def find_country_gaps(dmr_records: list[dict]) -> dict[str, int]:
    """MCC'ye göre Avrupa ama adı listede olmayan ülkeler.

    Bunlar EUROPE_COUNTRIES'e eklenmesi gereken yazımlar. NXDN'de MCC yok,
    orada tek ölçüt ad; bu rapor oradaki sessiz kaybı da haber verir.
    """
    gaps: dict[str, int] = {}
    for r in dmr_records:
        if is_european_id(r["radio_id"]) and not is_european_country(r["country"]):
            gaps[r["country"]] = gaps.get(r["country"], 0) + 1
    return gaps


def report_country_gaps(dmr_records: list[dict]) -> None:
    gaps = find_country_gaps(dmr_records)
    if not gaps:
        return
    print("  WARNING: MCC says Europe but the country name is unknown "
          "(add these spellings to EUROPE_COUNTRIES):")
    for name, count in sorted(gaps.items(), key=lambda kv: -kv[1])[:10]:
        print(f"    {name or '(empty)'}: {count:,}")


def load_baseline() -> dict | None:
    """Karşılaştırma tabanı: önce yerel stats.json, yoksa yayındaki Pages kopyası."""
    local = OUTPUT_DIR / "stats.json"
    if local.exists():
        try:
            return json.loads(local.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    try:
        req = urllib.request.Request(BASELINE_STATS_URL,
                                     headers={"User-Agent": "AnytoneContactGen/1.0"})
        with urllib.request.urlopen(req, timeout=BASELINE_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # taban isteğe bağlı; yoksa mutlak sınırlarla devam
        print(f"  Note: baseline stats unavailable ({exc}); using absolute floors only")
        return None


def merge_history(baseline: dict | None, stats: dict, day: str) -> dict[str, list[int]]:
    """Günlük sayılar {tarih: [altı sayı, STAT_KEYS sırasıyla]}.

    Seri yayındaki stats.json'ın içinde taşınır; oraya ulaşılamazsa history_seed.json'dan
    (Actions günlüklerinden kurtarılan ilk 89 gün) yeniden başlar.
    """
    history: dict[str, list[int]] = {}
    try:
        history.update(json.loads(HISTORY_SEED.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"  Note: history seed unavailable ({exc})")
    previous = (baseline or {}).get("history")
    if isinstance(previous, dict):
        history.update({d: v for d, v in previous.items()
                        if isinstance(v, list) and len(v) == len(STAT_KEYS)})
    history[day] = [stats[k] for k in STAT_KEYS]
    return dict(sorted(history.items()))


def merge_growth(baseline: dict | None, counts: dict[str, int], day: str) -> dict[str, dict[str, int]]:
    """Ülkelerin DMR kayıtları {tarih: {kod: sayı}}: her çeyreğin ilk günü ve bugün.

    Geçmişi growth_seed.json (2020-07 - 2026-10), sonrası yayındaki stats.json'dan gelir.
    """
    growth: dict[str, dict[str, int]] = {}
    try:
        growth.update(json.loads(GROWTH_SEED.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"  Note: growth seed unavailable ({exc})")
    previous = (baseline or {}).get("growth")
    if isinstance(previous, dict):
        growth.update({d: v for d, v in previous.items() if isinstance(v, dict)})
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    growth[day] = dict(ranked[:GROWTH_COUNTRIES])
    firsts: dict[str, str] = {}
    for d in sorted(growth):
        firsts.setdefault(f"{d[:4]}-{(int(d[5:7]) - 1) // 3}", d)
    return {d: growth[d] for d in sorted({*firsts.values(), day})}


def province_counts(records: list[dict]) -> dict[str, int]:
    """{plaka: kayıt}; ili anlaşılamayan kayıtlar sayılmaz."""
    plates = (provinces.plate_of(r["city"]) for r in records)
    return dict(sorted(Counter(p for p in plates if p).items()))


def top_names(records: list[dict], limit: int = 8) -> list[list]:
    """En sık ilk adlar [[ad, kişi], ...]; birden çok ID'si olan çağrı işareti bir kez sayılır."""
    by_call = {r["callsign"]: r["name"] for r in records}
    firsts = (name.split()[0] for name in by_call.values() if name.split())
    counts = Counter(n for n in firsts if re.fullmatch(r"[A-Za-z]{2,}", n))
    return [[n, c] for n, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def check_sanity(stats: dict, baseline: dict | None) -> list[str]:
    problems = []
    for key, floor in ABSOLUTE_FLOORS.items():
        if stats.get(key, 0) < floor:
            problems.append(f"{key}={stats.get(key, 0):,} is below the absolute "
                            f"floor {floor:,}")
    if baseline:
        for key, previous in baseline.items():
            if key not in stats or not isinstance(previous, int) or previous <= 0:
                continue
            minimum = int(previous * MIN_RATIO)
            if stats[key] < minimum:
                problems.append(f"{key}={stats[key]:,} dropped below {MIN_RATIO:.0%} "
                                f"of the previous run ({previous:,}, minimum {minimum:,})")
    return problems


def write_dmr_csv(records: list[dict], path: Path, quiet: bool = False) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_ALL)
        writer.writerow(DMR_HEADER)
        for i, r in enumerate(records, 1):
            writer.writerow([
                str(i), r["radio_id"], r["callsign"], r["name"],
                r["city"], r["state"], r["country"],
                "", "Private Call", "None",
            ])
    if not quiet:
        print(f"  Generated: {path.name} ({len(records):,} records)")


def write_nxdn_csv(records: list[dict], path: Path, quiet: bool = False) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_ALL)
        writer.writerow(NXDN_HEADER)
        for r in records:
            writer.writerow([
                r["radio_id"], r["callsign"], r["first_name"], r["last_name"],
                r["city"], r["state"], r["country"],
                "0", "0", "0",
            ])
    if not quiet:
        print(f"  Generated: {path.name} ({len(records):,} records)")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    dmr_raw = require_csv(download(DMR_URL, "user.csv (DMR)"), "user.csv (DMR)",
                          ["RADIO_ID", "CALLSIGN", "COUNTRY"])
    nxdn_raw = require_csv(download(NXDN_URL, "nxdn.csv (NXDN)"), "nxdn.csv (NXDN)",
                           ["RADIO_ID", "CALLSIGN", "COUNTRY"])

    print("\nProcessing DMR...")
    dmr_records = parse_dmr(dmr_raw)
    report_country_gaps(dmr_records)

    print("\nProcessing NXDN...")
    nxdn_records = parse_nxdn(nxdn_raw)

    # DMR'de birincil ölçüt MCC; ad eşleşmesi yalnızca MCC 2xx dışında kalan
    # Avrupa ülkeleri (Azerbaycan 400, Kazakistan 401) için yedek.
    dmr_turkey = [r for r in dmr_records
                  if is_turkish_id(r["radio_id"]) or is_turkish_country(r["country"])]
    dmr_europe = [r for r in dmr_records
                  if is_european_id(r["radio_id"]) or is_european_country(r["country"])]
    # NXDN ID'leri MCC taşımıyor (1-5 hane), burada tek ölçüt ülke adı.
    nxdn_turkey = [r for r in nxdn_records if is_turkish_country(r["country"])]
    nxdn_europe = [r for r in nxdn_records if is_european_country(r["country"])]

    stats = {
        "dmr_turkey": len(dmr_turkey),
        "dmr_europe": len(dmr_europe),
        "dmr_world": len(dmr_records),
        "nxdn_turkey": len(nxdn_turkey),
        "nxdn_europe": len(nxdn_europe),
        "nxdn_world": len(nxdn_records),
    }

    # Kontrol yazmadan önce: bozuk indirme sağlam dosyaların üzerine yazmasın.
    print("\nChecking record counts...")
    baseline = load_baseline()
    problems = check_sanity(stats, baseline)
    if problems:
        for p in problems:
            print(f"  FAIL: {p}")
        sys.exit("ERROR: record counts look wrong; refusing to overwrite existing output.")
    print("  OK")

    print("\nWriting CSV files...")
    write_dmr_csv(dmr_turkey, OUTPUT_DIR / "DMR Digital Contact List - Turkey.csv")
    write_dmr_csv(dmr_europe, OUTPUT_DIR / "DMR Digital Contact List - Europe.csv")
    write_dmr_csv(dmr_records, OUTPUT_DIR / "DMR Digital Contact List - World.csv")
    write_nxdn_csv(nxdn_turkey, OUTPUT_DIR / "NX Digital Contact List - Turkey.csv")
    write_nxdn_csv(nxdn_europe, OUTPUT_DIR / "NX Digital Contact List - Europe.csv")
    write_nxdn_csv(nxdn_records, OUTPUT_DIR / "NX Digital Contact List - World.csv")

    dmr_by, dmr_unknown = split_by_country(
        dmr_records, lambda r: is_turkish_id(r["radio_id"]) or is_turkish_country(r["country"]))
    nxdn_by, nxdn_unknown = split_by_country(
        nxdn_records, lambda r: is_turkish_country(r["country"]))
    for label, unknown in (("DMR", dmr_unknown), ("NXDN", nxdn_unknown)):
        if unknown:
            print(f"  WARNING: {label} country names missing from countries.py: "
                  + ", ".join(f"{k or '(empty)'}={v}" for k, v in
                              sorted(unknown.items(), key=lambda kv: -kv[1])[:10]))
    write_country_lists(dmr_by, nxdn_by, OUTPUT_DIR)

    # Üretim tarihi de sayılarla aynı dosyada duruyor; sayfa ikisini tek istekte
    # aldığı için taze tarihin eski sayılarla eşleşmesi artık mümkün değil.
    # Sayfadaki grafiklerin verisi de burada: ayrı dosya olsa yayın betiğine de eklemek gerekirdi.
    now = datetime.now(timezone.utc)
    dmr_counts = {c: len(rs) for c, rs in dmr_by.items()}
    payload = dict(stats, generated_at=now.strftime("%Y-%m-%d %H:%M UTC"),
                   history=merge_history(baseline, stats, now.strftime("%Y-%m-%d")),
                   growth=merge_growth(baseline, dmr_counts, now.strftime("%Y-%m-%d")),
                   flags=flagmap.layout(dmr_counts),
                   provinces=province_counts(dmr_turkey),
                   names={"tr": top_names(dmr_turkey), "world": top_names(dmr_records)})
    with open(OUTPUT_DIR / "stats.json", "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    print("\nDone!")


if __name__ == "__main__":
    main()
