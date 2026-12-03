"""Wspólny format zapisu/odczytu "waypointów" dla Nawigatora błędów.

Waypointy to lista błędów z raportów kontrolnych (Kontrola Ls, Kontrola
słownikowa SULMN) zapisana jako CSV, po której Nawigator błędów potrafi
skakać na mapie (patrz skrypty/nawigator_dock.py). Plik pełni też rolę
stanu roboczego - kolumny status/data_oznaczenia pozwalają przerwać
przeglądanie i wrócić do niego później.
"""
import csv
import os
import re
import tempfile

NAGLOWEK = [
    'zrodlo', 'sekcja', 'typ_klucza', 'klucz', 'opis', 'do_skopiowania',
    'status', 'data_oznaczenia', 'obiekt', 'blad', 'ksztalt',
]

# WKT dużego wydzielenia przekracza domyślny limit pola csv (128 KB)
csv.field_size_limit(2 ** 31 - 1)


def katalog_raportow(katalog_bazy):
    """Zwraca podkatalog "Raporty" obok bazy (tworzy go, jeśli nie ma) -
    wspólne miejsce na raporty TXT i waypointy CSV z kontroli, żeby nie
    zaśmiecały katalogu z bazą."""
    kat = os.path.join(katalog_bazy, 'Raporty')
    os.makedirs(kat, exist_ok=True)
    return kat


def wiersz(zrodlo, sekcja, typ_klucza, klucz, opis, do_skopiowania='',
           obiekt='', blad='', ksztalt=''):
    """Buduje jeden świeży wiersz waypointów (bez oznaczenia).

    obiekt: czego dotyczy błąd, czytelnie (adres leśny, działka, Ls,
    punkt) - pole "Obiekt" w Nawigatorze; pusty -> klucz.
    blad: krótki opis błędu ("Brak Ls w grafice", kilka uwag rozdzielonych
    " | " - w Nawigatorze w osobnych liniach) - pole "Błąd"; pusty ->
    nazwa sekcji.
    ksztalt: WKT obiektu w układzie klucza XY (ksztalt_wkt) - Nawigator
    mruga nim zamiast prostokąta; pusty -> prostokąt z klucza.
    opis: szczegóły (wartości, powierzchnie...) - w Nawigatorze pod
    przyciskiem "i".
    do_skopiowania: opcjonalna wartość do wklejenia wprost w atrybut
    nowo utworzonego obiektu (np. LANDID przy ręcznym dorysowywaniu
    brakującego Ls) - pokazywana w nawigatorze w osobnym, łatwym do
    skopiowania polu, żeby nie trzeba było jej wyłuskiwać z opisu."""
    return {
        'zrodlo': zrodlo,
        'sekcja': sekcja,
        'typ_klucza': typ_klucza,
        'klucz': str(klucz),
        'opis': opis,
        'do_skopiowania': str(do_skopiowania),
        'status': '',
        'data_oznaczenia': '',
        'obiekt': str(obiekt),
        'blad': str(blad),
        'ksztalt': str(ksztalt),
    }


TYP_XY = 'XY'


def klucz_xy(prostokat, crs_authid):
    """Klucz typu XY - miejsce na mapie zamiast atrybutu warstwy, dla
    błędów bez stałego identyfikatora (punkty poza wydzieleniami, świeżo
    pocięte WYDZ bez ADR_LES). `prostokat` to obiekt z xMinimum()/
    yMinimum()/xMaximum()/yMaximum() (np. QgsRectangle - bbox geometrii;
    dla punktu zerowej wielkości). Format: "EPSG:2180|xmin,ymin,xmax,ymax"."""
    return '{}|{:.2f},{:.2f},{:.2f},{:.2f}'.format(
        crs_authid, prostokat.xMinimum(), prostokat.yMinimum(),
        prostokat.xMaximum(), prostokat.yMaximum())


def ksztalt_wkt(geom):
    """WKT geometrii (QgsGeometry) do pola "ksztalt"; punkt i pusta
    geometria - '' (klucz XY wystarcza)."""
    if geom is None or geom.isEmpty() or geom.boundingBox().isEmpty():
        return ''
    return geom.asWkt(2)


def rozbij_klucz_xy(klucz):
    """(crs_authid, [xmin, ymin, xmax, ymax]) z klucza klucz_xy(); None
    przy niepoprawnym formacie."""
    try:
        crs, wsp = str(klucz).split('|', 1)
        liczby = [float(x) for x in wsp.split(',')]
    except (ValueError, AttributeError):
        return None
    return (crs, liczby) if len(liczby) == 4 else None


def klucz_naturalny(tekst):
    """Sortowanie naturalne identyfikatorów (PARCELID, LANDID, ADR_LES...):
    liczby jako liczby (2 przed 10), białe znaki pomijane (spacje
    wyrównujące w ADR_LES), litery bez rozróżniania wielkości."""
    tekst = re.sub(r'\s+', '', '' if tekst is None else str(tekst))
    return [(0, int(c), '') if c.isdigit() else (1, 0, c.lower())
            for c in re.findall(r'\d+|\D+', tekst)]


def uszereguj(wiersze):
    """Szereguje waypointy w obrębie sekcji (źródło+sekcja, kolejność
    sekcji jak w raporcie - wg pierwszego wystąpienia) naturalnie po
    obiekcie (dla Ls "Ls <LANDID>", czyli po PARCELID, potem LANDID),
    a przy równym - po kluczu i wartości do skopiowania."""
    kolejnosc = {}
    for w in wiersze:
        kolejnosc.setdefault((w.get('zrodlo', ''), w.get('sekcja', '')),
                             len(kolejnosc))
    return sorted(wiersze, key=lambda w: (
        kolejnosc[(w.get('zrodlo', ''), w.get('sekcja', ''))],
        klucz_naturalny(w.get('obiekt') or w.get('klucz')),
        klucz_naturalny(w.get('klucz')),
        klucz_naturalny(w.get('do_skopiowania'))))


def zapisz(sciezka, wiersze, szereguj=True):
    """Zapisuje listę wierszy do pliku CSV. Nadpisuje atomowo (plik
    tymczasowy w tym samym katalogu + podmiana), żeby przerwanie zapisu
    (np. zamknięcie QGIS) nie uszkodziło już istniejącego pliku.
    szereguj=False - kolejność wierszy bez zmian (zapis stanu Nawigatora,
    lista w kolejności wybranej przez użytkownika, kolejność klepania
    z raportu kart)."""
    if szereguj:
        wiersze = uszereguj(wiersze)
    kat = os.path.dirname(sciezka) or '.'
    fd, tmp_sc = tempfile.mkstemp(dir=kat, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', newline='', encoding='utf-8') as plik:
            writer = csv.DictWriter(plik, fieldnames=NAGLOWEK, delimiter=';')
            writer.writeheader()
            for w in wiersze:
                writer.writerow({k: w.get(k, '') for k in NAGLOWEK})
        os.replace(tmp_sc, sciezka)
    except Exception:
        if os.path.exists(tmp_sc):
            os.remove(tmp_sc)
        raise


def wczytaj(sciezka):
    """Wczytuje listę wierszy (dict) z pliku CSV zapisanego przez zapisz()."""
    with open(sciezka, 'r', newline='', encoding='utf-8') as plik:
        reader = csv.DictReader(plik, delimiter=';')
        # starsze pliki bez nowszych kolumn (obiekt, blad) - puste
        return [{k: (w.get(k) or '') for k in NAGLOWEK} | {
            k: v for k, v in w.items() if k not in NAGLOWEK and k}
            for w in reader]
