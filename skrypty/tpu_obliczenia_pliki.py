# -*- coding: utf-8 -*-
"""Wykonaj obliczenia końcowe - część bez QGIS-a (testy:
testy/test_tpu_obliczenia.py): kontrole przed obliczeniami, podpowiedzi
"co poprawić" do błędów Taksatora, kontrola kompletności wyniku i tekst
raportu.

Obliczenia liczy biblioteka Taksatora PU (pomocnik tpu_raporty_pomocnik.cs,
polecenie "oblicz") - wynik identyczny z Taksatorem (sprawdzone 2026-12-14
na Nowym Wiśniczu OW: wszystkie tabele, różnią się tylko daty).

Nieudane obliczenia Taksatora NIE są wycofywane: np. za długa nazwa formy
ochrony przerywa je po zapisaniu F_GLOBAL (data obliczeń), a przed F_ETAT,
F_ENV_PROTECT i udziałami - baza wygląda na policzoną. Dlatego wtyczka liczy
na kopii i podmienia bazę dopiero po pełnym sukcesie i kontroli wyniku.
"""
import re

# TEMP_ARODES_SET.LAND_PROTECT_NAME (tabela robocza obliczeń) ma 30 znaków,
# F_LAND_PROTECT.LAND_PROTECT_NAME - 255
MAX_NAZWA_FORMY = 30

# (wzorzec opisu błędu, co poprawić)
PODPOWIEDZI = (
    (r'too small to accept|za ma[łl]e', 'Za długi tekst w bazie - '
     'najczęściej nazwa formy ochrony przyrody (F_LAND_PROTECT.'
     f'LAND_PROTECT_NAME) dłuższa niż {MAX_NAZWA_FORMY} znaków. Skróć nazwę '
     '(np. "Park Krajobrazowy" -> "PK") i policz ponownie.'),
    (r'podłączyć bazy|could not find file|nie można odnaleźć',
     'Taksator nie otworzył bazy - sprawdź, czy plik istnieje i otwiera się '
     'w Taksatorze PU (uszkodzona baza: Napraw/kompaktuj w Accessie).'),
    (r'struktura bazy|inna niż wymaga',
     'Niezgodna wersja struktury bazy - otwórz bazę w Taksatorze PU '
     '(zaktualizuje ją) albo zaktualizuj Taksatora.'),
    (r'already in use|exclusively|locked|zablokowan|otwarta',
     'Baza jest otwarta w innym programie (Taksator, Access, Edytor opisu) '
     '- zamknij ją i policz ponownie.'),
    (r'division by zero|dzielenie przez zero',
     'Dzielenie przez zero - zwykle wydzielenie z zerową powierzchnią albo '
     'gatunek bez udziału/zasobności. Uruchom Kontrolę opisów i popraw '
     'wskazane wydzielenia.'),
    (r'invalid use of null|null|dbnull',
     'Brak wymaganej wartości w opisie (puste pole) - uruchom Kontrolę '
     'opisów i słowników, uzupełnij braki i policz ponownie.'),
    (r'conversion|konwersj|format',
     'Nieprawidłowa wartość w polu liczbowym/dacie (np. tekst zamiast '
     'liczby) - uruchom Kontrolę opisów i słowników.'),
)
PODPOWIEDZ_OGOLNA = (
    'Policz bazę w Taksatorze PU (Obliczenia końcowe) - pokaże, które dane '
    'powodują błąd; popraw je i uruchom ponownie. Szczegóły w Komunikatach '
    'dziennika QGIS, zakładka Las-R.')

# tabele, które obliczenia muszą wypełnić (po pełnym sukcesie)
WYMAGANE = (
    ('F_GLOBAL', 'etat i data obliczeń'),
    ('F_ETAT', 'etaty obrębów'),
    ('F_TEMP_SUBAREA', 'etat wydzieleń'),
    ('V_ARODES_PARTICIPATION_AREA_SUB_OWNER', 'udziały właścicieli'),
)


def podpowiedz(opis):
    """Co poprawić dla opisu błędu z pomocnika/Taksatora."""
    tekst = str(opis or '').lower()
    for wzorzec, rada in PODPOWIEDZI:
        if re.search(wzorzec, tekst):
            return rada
    return PODPOWIEDZ_OGOLNA


def za_dlugie_nazwy(wiersze):
    """[(PROTEC_AREA_CD, INT_NUM, LAND_PROTECT_NAME)] -> te z nazwą dłuższą
    niż MAX_NAZWA_FORMY (po obcięciu spacji)."""
    return [(kod, nr, nazwa) for kod, nr, nazwa in wiersze
            if nazwa is not None and len(str(nazwa).strip()) > MAX_NAZWA_FORMY]


def opis_dlugich_nazw(dlugie):
    linie = [f'{str(kod).strip()} nr {nr}: "{str(nazwa).strip()}" '
             f'({len(str(nazwa).strip())} znaków)' for kod, nr, nazwa in dlugie]
    return ('Nazwy form ochrony przyrody dłuższe niż '
            f'{MAX_NAZWA_FORMY} znaków (Taksator przerwie obliczenia):\n  ' +
            '\n  '.join(linie) +
            f'\nDo poprawy: skróć nazwy w F_LAND_PROTECT (pole '
            f'LAND_PROTECT_NAME) do {MAX_NAZWA_FORMY} znaków, np. "Park '
            'Krajobrazowy" -> "PK", i policz ponownie.')


# skróty nazw form ochrony (podpowiedź w oknie "Za długie nazwy form
# ochrony"); kolejność ważna - dłuższe frazy przed krótszymi
SKROTY = (
    (r'obszar\s+chronionego\s+krajobrazu', 'OChK'),
    (r'zesp[oó][lł]\s+przyrodniczo[\s-]*krajobrazowy', 'ZPK'),
    (r'le[sś]ny\s+kompleks\s+promocyjny', 'LKP'),
    (r'specjalny\s+obszar\s+ochrony(\s+siedlisk)?', 'SOO'),
    (r'obszar\s+specjalnej\s+ochrony(\s+ptak[oó]w)?', 'OSO'),
    (r'park\s+krajobrazowy', 'PK'),
    (r'park\s+narodowy', 'PN'),
    (r'rezerwat\s+przyrody', 'rez.'),
    (r'rezerwat', 'rez.'),
    (r'u[zż]ytek\s+ekologiczny', 'UE'),
    (r'pomnik\s+przyrody', 'PP'),
    (r'stanowisko\s+dokumentacyjne', 'SD'),
    (r'obszar\s+natura\s*2000', 'N2000'),
)

SQL_FORMY = ('select PROTEC_AREA_CD, INT_NUM, LAND_PROTECT_NAME '
             'from F_LAND_PROTECT')
SQL_ZAPIS_NAZWY = ('update F_LAND_PROTECT set LAND_PROTECT_NAME = ? '
                   'where PROTEC_AREA_CD = ? and INT_NUM = ?')


def skroc_nazwe(nazwa):
    """Nazwa formy ochrony ze skrótami z SKROTY (tylko gdy dłuższa niż
    MAX_NAZWA_FORMY; spacje zbite). Może nadal być za długa - wtedy
    poprawia użytkownik."""
    n = re.sub(r'\s+', ' ', str(nazwa or '')).strip()
    if len(n) <= MAX_NAZWA_FORMY:
        return n
    for wzor, skrot in SKROTY:
        n = re.sub(wzor, skrot, n, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', n).strip()


def blad_nazwy(nazwa):
    """Opis błędu nowej nazwy formy ('' - dobra)."""
    n = (nazwa or '').strip()
    if not n:
        return 'pusta nazwa'
    if len(n) > MAX_NAZWA_FORMY:
        return f'{len(n)} znaków (maks. {MAX_NAZWA_FORMY})'
    return ''


def opis_zmian_nazw(zmiany):
    """[(kod, nr, stara, nowa)] -> linie do raportu obliczeń."""
    return [f'nazwa formy {str(kod).strip()} nr {nr}: "{str(stara).strip()}"'
            f' -> "{nowa}"' for kod, nr, stara, nowa in zmiany]


def braki_wyniku(liczby, wydzielen):
    """liczby: {tabela: liczba wierszy} po obliczeniach; wydzielen - liczba
    wydzieleń w F_SUBAREA. Zwraca opisy pustych tabel wynikowych (obliczenia
    niepełne) - pusta lista, gdy wszystko jest."""
    if not wydzielen:
        return []
    return [f'{tabela} ({co}) - pusta' for tabela, co in WYMAGANE
            if not liczby.get(tabela)]


def parsuj_wyjscie(linie):
    """Linie pomocnika -> (status, uwagi, bledy). Linie biblioteki obliczeń
    (zapytania SQL itp.) pomijane."""
    status, uwagi, bledy = None, [], []
    for linia in linie:
        p = linia.rstrip('\r\n').split('\t')
        if p[0] == 'WYNIK' and len(p) > 1:
            status = p[1]
        elif p[0] == 'UWAGA' and len(p) > 2:
            uwagi.append(p[2].strip())
        elif p[0] == 'BLAD':
            bledy.append((p[2] if len(p) > 2 else p[-1]).strip())
    return status, uwagi, bledy


def tekst_raportu(wyniki, taksator, czas):
    """wyniki: [{baza, ok, blad, rada, uwagi, info}] -> tekst raportu."""
    ok = sum(1 for w in wyniki if w['ok'])
    linie = [f'Obliczenia końcowe TPU - Taksator PU: {taksator}',
             f'Policzone bazy: {ok}/{len(wyniki)}, czas: '
             f'{int(czas // 60)} min {int(czas % 60)} s', '']
    for w in wyniki:
        linie.append(('OK     ' if w['ok'] else 'BŁĄD   ') + w['baza'])
        if w.get('info'):
            linie.append('  ' + w['info'])
        if w.get('blad'):
            linie.append('  Błąd: ' + w['blad'])
            linie.append('  Do poprawy: ' + w['rada'])
            linie.append('  Baza NIE została zmieniona (obliczenia na kopii).')
        for k in w.get('kontrola') or []:
            linie.append('  Kontrola: ' + k)
        for u in w.get('uwagi') or []:
            linie.append('  Uwaga Taksatora: ' + u)
        linie.append('')
    return '\n'.join(linie)


# ------------------------------------------------- ustawienia bazy (dialog)
# F_PARAMETER: okres obowiązywania (DbValidityYearFrom/To), ewidencja - stan
# na (EWID_STATE) i data ostatniej modernizacji (LAST_UPDATE); w oknie
# obliczeń jedna data "Stan na ewidencji" dla obu pól
SQL_USTAWIENIA = ('select DbValidityYearFrom, DbValidityYearTo, EWID_STATE, '
                  'LAST_UPDATE from F_PARAMETER')
SQL_ZAPIS_USTAWIEN = ('update F_PARAMETER set DbValidityYearFrom = ?, '
                      'DbValidityYearTo = ?, EWID_STATE = ?, LAST_UPDATE = ?')


def _data(w):
    """datetime/date/None -> date/None."""
    if w is None:
        return None
    return w.date() if hasattr(w, 'date') and callable(w.date) else w


def ustawienia_z_wiersza(wiersz):
    """Wiersz SQL_USTAWIENIA -> {od, do, stan, modern} (lata int/None,
    daty date/None)."""
    od, do, stan, modern = wiersz
    return {'od': None if od is None else int(od),
            'do': None if do is None else int(do),
            'stan': _data(stan), 'modern': _data(modern)}


def zmiany_ustawien(odczyt, wpisane):
    """Ustawienia do zapisu albo None, gdy zgodne z bazą. wpisane:
    {od, do, stan}; "Stan na ewidencji" trafia do EWID_STATE i LAST_UPDATE
    - różne daty w bazie też są zmianą (ujednolicenie)."""
    nowe = {'od': wpisane['od'], 'do': wpisane['do'],
            'stan': _data(wpisane['stan'])}
    if nowe['od'] == odczyt['od'] and nowe['do'] == odczyt['do'] and \
            nowe['stan'] == odczyt['stan'] and \
            nowe['stan'] == odczyt['modern']:
        return None
    return nowe


def blad_ustawien(wpisane):
    """Opis błędu wpisanych ustawień albo ''."""
    od, do = wpisane['od'], wpisane['do']
    if od is None or do is None:
        return 'Podaj okres obowiązywania (rok od i do).'
    if od > do:
        return f'Okres obowiązywania: rok od ({od}) późniejszy niż do ({do}).'
    if wpisane['stan'] is None:
        return 'Podaj datę "Stan na ewidencji".'
    return ''


def opis_ustawien(u):
    def d(x):
        return x.strftime('%d.%m.%Y') if x else 'brak'
    return (f"okres {u['od'] or '?'}-{u['do'] or '?'}, stan na ewidencji "
            f"{d(u['stan'])}")
