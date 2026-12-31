"""Bayraklı dünya: her ülkeye bir bayrak, alanı DMR kayıt sayısıyla orantılı, yeri haritadaki yeri.

Merkezler Natural Earth 1:50m sınırlarından (kamu malı). Bayraklar önce birbirinden uzağa açılır,
sonra gerçek yerlerine doğru çekilirken çakışanlar itilir; komşuluklar böylece bozulmaz.
Sonuç rastgele değildir: aynı sayılar aynı düzeni verir.
"""
from __future__ import annotations

import math

# kod, boylam, enlem (en büyük kara parçasının ortası; dağınık ülkelerde elle)
_ROWS = """
AD 1.6 42.5;AE 54 24.3;AF 67.7 33.9;AG -61.8 17.1;AI -63.1 18.2;AL 20.2 41.1;AM 45 40.1
AO 17.9 -11.9;AR -63.6 -37.1;AS 189.3 -14.3;AT 13.3 47.7;AU 133.4 -24.9;AW -70 12.5;AX 20 60.2
AZ 47.7 40.1;BA 17.7 43.9;BB -59.5 13.2;BD 90.3 23.7;BE 4.4 50.5;BF -1.6 12.3;BG 25.5 42.7
BH 50.5 26.0;BI 29.9 -3.4;BJ 2.3 9.3;BM -64.8 32.3;BN 114.6 4.5;BO -63.6 -16.3;BQ -68.3 12.2
BR -54.4 -14.2;BS -78.1 24.7;BT 90.4 27.5;BW 24.7 -22.3;BY 27.9 53.7;BZ -88.7 17.2;CA -108 58.0
CD 21.7 -4.1;CF 20.9 6.6;CG 14.9 -0.7;CH 8.2 46.8;CI -5.6 7.5;CK -159.8 -21.2;CL -71 -33.0
CM 12.4 7.4;CN 104.2 36.9;CO -73 4.1;CR -84.2 9.6;CU -79.5 21.5;CV -23.6 15.1;CW -69 12.2
CY 33.2 34.9;CZ 15.5 49.8;DE 10.4 51.1;DJ 42.6 11.8;DK 9.5 56.3;DM -61.4 15.4;DO -70.2 18.8
DZ 1.6 28.0;EC -78.1 -1.8;EE 25.8 58.6;EG 30.8 26.8;ER 39.8 15.2;ES -3 39.9;ET 40.5 9.2;FI 26 63.0
FJ 178 -17.8;FK -58.7 -51.8;FM 158.2 6.9;FO -6.9 62.1;FR 2.5 46.6;GA 11.6 -0.8;GB -1.6 53.0
GD -61.7 12.1;GE 43.3 42.3;GF -53 4.0;GH -1 8.0;GI -5.3 36.1;GL -42.1 71.7;GM -15.3 13.4
GN -11.4 9.9;GP -61.6 16.2;GQ 10.4 1.6;GR 23.3 39.1;GT -90.2 15.8;GU 144.8 13.4;GW -15.2 11.8
GY -58.9 4.9;HK 114.1 22.4;HN -86.3 14.5;HR 16.5 44.7;HT -73.1 19.0;HU 19.5 47.2;ID 113 -1.0
IE -8.2 53.4;IL 35.1 31.5;IM -4.6 54.2;IN 82.8 21.8;IQ 43.7 33.2;IR 53.7 32.4;IS -19 65.0
IT 12.6 42.5;JM -77.3 18.1;JO 37.1 31.3;JP 138.5 36.5;KE 37.9 0.4;KG 74.7 41.2;KH 105 12.6
KI -157.4 1.9;KM 43.4 -11.6;KN -62.7 17.3;KR 127.9 36.5;KW 47.5 29.3;KY -81.3 19.3;KZ 67 48.0
LA 103.9 18.2;LB 35.8 33.9;LC -61 13.9;LI 9.5 47.2;LK 80.8 7.9;LR -9.5 6.4;LS 28.2 -29.6
LT 23.9 55.2;LU 6.1 49.8;LV 24.6 56.9;LY 17.2 26.3;MA -9 28.7;MC 7.4 43.8;MD 28.4 47.0
ME 19.4 42.7;MG 46.9 -18.8;MH 171.2 7.1;MK 21.7 41.6;ML -4 17.6;MM 96.7 19.3;MN 103.8 46.9
MO 113.5 22.2;MP 145.8 15.2;MQ -61 14.6;MR -10.9 21.0;MS -62.2 16.7;MT 14.5 35.9;MU 57.6 -20.3
MV 73.5 4.2;MW 34.3 -13.3;MX -102 23.6;MY 103 4.0;MZ 35.5 -18.7;NA 18.5 -23.0;NC 165.5 -21.3
NE 8.1 17.6;NG 8.7 9.1;NI -85.4 12.9;NL 5.3 52.1;NO 9 61.5;NP 84.1 28.4;NR 166.9 -0.5
NU 190.1 -19.1;NZ 172 -42.0;OM 55.9 20.8;PA -80.1 8.4;PE -75 -9.2;PF -149.4 -17.7;PG 145.9 -6.6
PH 122 15.6;PK 68.9 30.4;PL 19.1 51.9;PM -56.3 46.9;PR -66.4 18.2;PS 35.2 31.9;PT -7.8 39.6
PW 134.6 7.5;PY -58.4 -23.4;QA 51.2 25.4;RE 55.5 -21.1;RO 25 46.0;RS 20.9 44.2;RU 98 62.0
RW 29.9 -1.9;SA 45.1 24.2;SB 160.2 -9.6;SC 55.5 -4.7;SD 30.2 15.4;SE 15.5 62.0;SG 103.8 1.4
SH -5.7 -16.0;SI 14.9 46.1;SK 19.7 48.7;SL -11.8 8.5;SM 12.5 43.9;SN -14.5 14.5;SO 46.2 5.1
SR -56 3.9;SS 29.7 7.9;ST 6.6 0.2;SV -88.9 13.8;SX -63 18.0;SY 39.1 34.8;SZ 31.4 -26.5
TC -71.7 21.8;TD 18.7 15.5;TG 0.8 8.6;TH 101.5 13.0;TJ 71.2 38.9;TL 126.1 -8.9;TM 59.6 39.0
TN 9.5 33.8;TO 184.8 -21.2;TR 35 39.0;TT -61.4 10.5;TV 179 -8.5;TW 121 23.6;TZ 34.9 -6.4
UA 31.1 48.8;UG 32.3 1.4;US -100 30.0;UY -55.8 -32.5;UZ 64.6 41.4;VA 12.4 41.9;VC -61.2 13.3
VE -66.6 6.4;VG -64.6 18.4;VI -64.7 17.7;VN 105.8 16.0;VU 166.9 -15.1;WF 181.9 -14.3
WS 187.5 -13.6;XK 20.9 42.6;YE 47.9 15.8;YT 45.2 -12.8;ZA 24.7 -28.5;ZM 27.8 -13.1;ZW 29.1 -19.0
"""

CENTRES = {r.split()[0]: (float(r.split()[1]), float(r.split()[2]))
           for r in _ROWS.replace("\n", ";").split(";") if r.strip()}

WIDTH = 1600            # yerleşim birimi; çıktı orana çevrilir
FILL = 0.32             # bayrakların toplam alanı / (WIDTH * WIDTH / 2)
MIN_W = 9               # en küçük bayrak görünsün diye alt sınır
GAP = 3
SPREAD, CONTRACT_STEPS, MAX_STEPS = 5, 700, 4000


def _project(lon: float, lat: float) -> tuple[float, float]:
    """Miller izdüşümü, 170 batıdan 190 doğuya."""
    y = 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))
    return (lon + 170) / 360 * WIDTH, -math.degrees(y) / 360 * WIDTH


def layout(counts: dict[str, int]) -> dict:
    """{"ratio": yükseklik/genişlik, "flags": [[kod, sol %, üst %, genişlik %], ...]}, büyükten küçüğe."""
    counts = {c: n for c, n in counts.items() if n > 0 and c in CENTRES}
    if not counts:
        return {"ratio": 0.5, "flags": []}
    unit = FILL * WIDTH * WIDTH / 2 / sum(counts.values())
    boxes = []                                   # [kod, x, y, genişlik, yükseklik], x ve y orta nokta
    for code, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        w = max(MIN_W, math.sqrt(n * unit * 4 / 3))
        boxes.append([code, *_project(*CENTRES[code]), w, w * 0.75])

    cx = sum(b[1] for b in boxes) / len(boxes)
    cy = sum(b[2] for b in boxes) / len(boxes)

    def scale(k: float) -> None:
        for b in boxes:
            b[1], b[2] = cx + (b[1] - cx) * k, cy + (b[2] - cy) * k

    scale(SPREAD)
    shrink = (1 / SPREAD) ** (1 / CONTRACT_STEPS)
    for step in range(MAX_STEPS):
        if step < CONTRACT_STEPS:
            scale(shrink)
        if not _push_apart(boxes) and step >= CONTRACT_STEPS:
            break

    left = min(b[1] - b[3] / 2 for b in boxes)
    top = min(b[2] - b[4] / 2 for b in boxes)
    width = max(b[1] + b[3] / 2 for b in boxes) - left
    height = max(b[2] + b[4] / 2 for b in boxes) - top
    boxes.sort(key=lambda b: (-counts[b[0]], b[0]))
    return {"ratio": round(height / width, 4),
            "flags": [[c, round((x - w / 2 - left) / width * 100, 2),
                       round((y - h / 2 - top) / height * 100, 2),
                       round(w / width * 100, 2)] for c, x, y, w, h in boxes]}


def _push_apart(boxes: list[list]) -> bool:
    """Çakışan çiftleri kısa yönde ayırır; küçük olan daha çok kayar. Çakışma var mıydı?"""
    moved = False
    boxes.sort(key=lambda b: (b[1] - b[3] / 2, b[0]))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if b[1] - b[3] / 2 > a[1] + a[3] / 2 + GAP:
                break
            dx, dy = b[1] - a[1], b[2] - a[2]
            ox = (a[3] + b[3]) / 2 + GAP - abs(dx)
            oy = (a[4] + b[4]) / 2 + GAP - abs(dy)
            if ox <= 0.05 or oy <= 0.05:
                continue
            moved = True
            area_a, area_b = a[3] * a[4], b[3] * b[4]
            axis, push = (1, math.copysign(ox, dx)) if ox < oy else (2, math.copysign(oy, dy))
            a[axis] -= push * area_b / (area_a + area_b)
            b[axis] += push * area_a / (area_a + area_b)
    return moved
