"""radioid.net'in ülke yazımları -> ISO 3166 kodu ve dosya adı.

Bir ülkenin farklı yazımları tek listede toplanır (Czechia / Czech Republic).
Karşılaştırma normalize_country ile yapılır; tabloda olmayan bir yazım üretimi
durdurmaz, uyarı olarak raporlanır ve yalnızca Dünya listesinde kalır.
"""
from __future__ import annotations

# kod, dosya adı, diğer yazımlar
_ROWS = """
AD Andorra;AE United Arab Emirates;AF Afghanistan;AG Antigua and Barbuda;AI Anguilla;AL Albania
AM Armenia;AO Angola;AR Argentina|Argentina Republic;AS American Samoa;AT Austria;AU Australia;AW Aruba
AX Aland Islands|Aaland Islands;AZ Azerbaijan;BA Bosnia and Herzegovina|Bosnia and Hercegovina;BB Barbados
BD Bangladesh;BE Belgium;BF Burkina Faso;BG Bulgaria;BH Bahrain;BI Burundi;BJ Benin;BM Bermuda
BN Brunei|Brunei Darussalam;BO Bolivia;BQ Bonaire;BR Brazil;BS Bahamas;BT Bhutan;BW Botswana;BY Belarus
BZ Belize;CA Canada;CD DR Congo|Democratic Republic of the Congo;CF Central African Republic
CG Congo|Republic of the Congo;CH Switzerland;CI Ivory Coast|Cote d'Ivoire;CK Cook Islands;CL Chile
CM Cameroon;CN China;CO Colombia;CR Costa Rica;CU Cuba;CV Cape Verde;CW Curacao;CY Cyprus
CZ Czech Republic|Czechia;DE Germany;DJ Djibouti;DK Denmark;DM Dominica;DO Dominican Republic;DZ Algeria
EC Ecuador;EE Estonia;EG Egypt;ER Eritrea;ES Spain;ET Ethiopia;FI Finland;FJ Fiji;FK Falkland Islands
FM Micronesia;FO Faroe Islands;FR France|Corsica;GA Gabon;GB United Kingdom;GD Grenada;GE Georgia
GF French Guiana;GH Ghana;GI Gibraltar;GL Greenland;GM Gambia;GN Guinea;GP Guadeloupe
GQ Equatorial Guinea;GR Greece;GT Guatemala;GU Guam;GW Guinea-Bissau;GY Guyana;HK Hong Kong;HN Honduras
HR Croatia;HT Haiti;HU Hungary;ID Indonesia;IE Ireland;IL Israel;IM Isle of Man;IN India;IQ Iraq;IR Iran
IS Iceland;IT Italy;JM Jamaica;JO Jordan;JP Japan;KE Kenya;KG Kyrgyzstan;KH Cambodia;KI Kiribati
KM Comoros;KN Saint Kitts and Nevis;KR South Korea|Korea Republic of;KW Kuwait;KY Cayman Islands
KZ Kazakhstan;LA Laos;LB Lebanon;LC Saint Lucia;LI Liechtenstein;LK Sri Lanka;LR Liberia;LS Lesotho
LT Lithuania;LU Luxembourg|Luxemburg;LV Latvia;LY Libya;MA Morocco;MC Monaco;MD Moldova;ME Montenegro
MG Madagascar;MH Marshall Islands;MK North Macedonia|Macedonia;ML Mali;MM Myanmar;MN Mongolia
MO Macao|Macau;MP Northern Mariana Islands;MQ Martinique;MR Mauritania|Mauretania;MS Montserrat;MT Malta
MU Mauritius;MV Maldives;MW Malawi;MX Mexico;MY Malaysia;MZ Mozambique;NA Namibia;NC New Caledonia
NE Niger;NG Nigeria;NI Nicaragua;NL Netherlands;NO Norway;NP Nepal;NR Nauru;NU Niue;NZ New Zealand
OM Oman;PA Panama;PE Peru;PF French Polynesia;PG Papua New Guinea;PH Philippines;PK Pakistan;PL Poland
PM Saint Pierre and Miquelon;PR Puerto Rico;PS Palestine;PT Portugal;PW Palau;PY Paraguay;QA Qatar
RE Reunion;RO Romania;RS Serbia;RU Russia;RW Rwanda;SA Saudi Arabia;SB Solomon Islands;SC Seychelles
SD Sudan;SE Sweden;SG Singapore;SH Saint Helena|Ascension Island;SI Slovenia;SK Slovakia;SL Sierra Leone
SM San Marino;SN Senegal;SO Somalia;SR Suriname;SS South Sudan;ST Sao Tome and Principe;SV El Salvador
SX Sint Maarten;SY Syria;SZ Eswatini|Swaziland|Swasiland;TC Turks and Caicos Islands;TD Chad;TG Togo
TH Thailand;TJ Tajikistan;TL East Timor|Timor-Leste;TM Turkmenistan;TN Tunisia;TO Tonga
TR Turkey|Turkiye;TT Trinidad and Tobago;TV Tuvalu;TW Taiwan;TZ Tanzania;UA Ukraine;UG Uganda
US United States;UY Uruguay;UZ Uzbekistan;VA Vatican City;VC Saint Vincent and the Grenadines
VE Venezuela;VG British Virgin Islands;VI US Virgin Islands|U.S. Virgin Islands;VN Vietnam;VU Vanuatu
WF Wallis and Futuna;WS Samoa;XK Kosovo;YE Yemen;YT Mayotte;ZA South Africa;ZM Zambia;ZW Zimbabwe
"""

NAMES: dict[str, str] = {}
SPELLINGS: dict[str, list[str]] = {}
for _item in _ROWS.replace("\n", ";").split(";"):
    if _item.strip():
        _code, _names = _item.strip().split(" ", 1)
        SPELLINGS[_code] = _names.split("|")
        NAMES[_code] = SPELLINGS[_code][0]
