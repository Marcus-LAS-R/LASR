# -*- coding: utf-8 -*-
"""Kontrole bazy przed obliczeniami końcowymi - część bez QGIS-a (testy:
testy/test_tpu_kontrola.py). Interfejs i zapytania: tpu_kontrola.py.

Dwie kontrole (opcje w oknie Wykonaj obliczenia końcowe):
- ogólna (domyślnie włączona) - to, co psuje obliczenia Taksatora albo ich
  wynik: kody dłuższe niż pole tabeli roboczej (gatunek panujący > 5 znaków
  -> F_TEMP_SUBAREA.MAIN_SPECIES_CD, wywrotka "field is too small") i kody,
  których Taksator nie dopasuje do słownika nawet przy porównaniu Accessa
  (bez wielkości liter i spacji na końcu): literówki, spacje na początku,
  podwójne spacje, tabulatory, entery, twarde spacje - Taksator ich nie
  zgłasza, tylko liczy źle (np. rodzaj powierzchni spoza słownika wypada
  z etatu);
- wg SULMN (domyślnie wyłączona) - ścisła zgodność ze standardem: wielkość
  liter, spacje na końcu, listy dopuszczonych wartości (rodzaje
  powierzchni, flagi), białe znaki w nazwach.

Defekt = jedna błędna wartość w jednym polu (wszystkie wydzielenia z tą
wartością naraz): słownik {kontrola, rodzaj, tabela, pole, opis, wartosc,
podpowiedz, dozwolone (lista albo None), max_dl, adresy, gdzie (fragment
SQL zawężający zapis albo '')}.

Nazwy form ochrony > 30 znaków nie są tu defektem - ma je osobne okno
"Za długie nazwy form ochrony" (tpu_obliczenia.NazwyFormDialog).
"""
import re

OGOLNA = 'ogólna'
SULMN = 'SULMN'

# rodzaje defektów
ZA_DLUGI = 'za długi kod'
SPOZA_SLOWNIKA = 'spoza słownika'
BIALE_ZNAKI = 'białe znaki'
WIELKOSC_LITER = 'wielkość liter'
SPACJE_NA_KONCU = 'spacje na końcu'
SPOZA_LISTY = 'spoza listy dopuszczonych'

# F_TEMP_SUBAREA.MAIN_SPECIES_CD (gatunek panujący, tabela robocza
# obliczeń) - 5 znaków, F_STOREY_SPECIES.SPECIES_CD - 9
MAX_GATUNEK_PANUJACY = 5

# wszystkie białe znaki, także twarde spacje i znaki zerowej szerokości
_BIALE = re.compile(r'[\s   ​﻿]+')
_WIDOCZNE = {' ': '·', '\t': '⇥', '\n': '↵', '\r': '␍', ' ': '⍽',
             ' ': '⍽', ' ': '⍽', '​': '¤', '﻿': '¤'}


def widoczne(v):
    """Wartość z widocznymi białymi znakami (do okna edycji)."""
    return ''.join(_WIDOCZNE.get(z, z) for z in str(v))


def oczysc(v):
    """Białe znaki zbite do pojedynczej spacji, bez spacji na brzegach."""
    return _BIALE.sub(' ', str(v)).strip()


def luzno(v):
    """Porównanie jak w Accessie (Taksator): bez wielkości liter i spacji
    na końcu."""
    return str(v).rstrip(' ').casefold()


def klasyfikuj(wartosc, slownik):
    """Wartość kodu względem słownika (wartości słownika - po obcięciu
    spacji z końca, słowniki bywają dopełniane). Zwraca None (zgodna) albo
    (kontrola, rodzaj, podpowiedź)."""
    dokladne = {str(s).rstrip(' ') for s in slownik if s is not None}
    if wartosc in dokladne:
        return None
    luzne = {luzno(s): s for s in sorted(dokladne)}
    trafienie = luzne.get(luzno(wartosc))
    if trafienie is not None:
        rodzaj = SPACJE_NA_KONCU if wartosc.rstrip(' ') == trafienie \
            else WIELKOSC_LITER
        return SULMN, rodzaj, trafienie
    trafienie = luzne.get(luzno(oczysc(wartosc)))
    if trafienie is not None:
        return OGOLNA, BIALE_ZNAKI, trafienie
    return OGOLNA, SPOZA_SLOWNIKA, ''


def klasyfikuj_liste(wartosc, lista):
    """Wartość względem listy dopuszczonych (kontrola SULMN)."""
    if wartosc in lista:
        return None
    luzne = {luzno(x): x for x in lista}
    return SULMN, SPOZA_LISTY, luzne.get(luzno(oczysc(wartosc)), '')


def klasyfikuj_tekst(wartosc):
    """Nazwa (bez słownika): białe znaki do poprawy (kontrola SULMN)."""
    czysta = oczysc(wartosc)
    if czysta == wartosc:
        return None
    return SULMN, BIALE_ZNAKI, czysta


def grupuj(wiersze):
    """[(adres, wartość)] -> {wartość: [adresy]} (puste wartości pomijane,
    adresy bez powtórzeń, w kolejności)."""
    wyn = {}
    for adres, wartosc in wiersze:
        if wartosc is None or str(wartosc) == '':
            continue
        lista = wyn.setdefault(str(wartosc), [])
        adres = '' if adres is None else str(adres).strip()
        if adres not in lista:
            lista.append(adres)
    return wyn


def defekty_pola(zrodlo, wiersze, ogolna=True, sulmn=False):
    """Defekty jednego pola. zrodlo: {tabela, pole, opis, slownik (lista
    wartości albo None), lista (dopuszczone albo None), tekst (bool),
    max_dl}; wiersze [(adres, wartość)]. Tylko defekty włączonych
    kontroli."""
    wyn = []
    for wartosc, adresy in grupuj(wiersze).items():
        if zrodlo.get('slownik') is not None:
            k = klasyfikuj(wartosc, zrodlo['slownik'])
            dozwolone = sorted({str(s).rstrip(' ') for s in zrodlo['slownik']
                                if s is not None})
        elif zrodlo.get('lista') is not None:
            k = klasyfikuj_liste(wartosc, zrodlo['lista'])
            dozwolone = list(zrodlo['lista'])
        else:
            k = klasyfikuj_tekst(wartosc)
            dozwolone = None
        if k is None or (k[0] == OGOLNA and not ogolna) or \
                (k[0] == SULMN and not sulmn):
            continue
        wyn.append({'kontrola': k[0], 'rodzaj': k[1],
                    'tabela': zrodlo['tabela'], 'pole': zrodlo['pole'],
                    'opis': zrodlo.get('opis', ''), 'wartosc': wartosc,
                    'podpowiedz': k[2], 'dozwolone': dozwolone,
                    'max_dl': zrodlo.get('max_dl'), 'adresy': adresy,
                    'gdzie': ''})
    return wyn


def defekty_dlugich_kodow(wiersze, slownik):
    """Gatunek panujący (1. gatunek 1. piętra) z kodem > 5 znaków - Taksator
    przerwałby obliczenia. wiersze [(adres, SPEC_STOR_INT_NUM, kod)];
    zapis zawężony do tych rekordów (dalsze gatunki - bez zmian)."""
    grupy = {}
    for adres, nr, kod in wiersze:
        if kod is None or len(str(kod)) <= MAX_GATUNEK_PANUJACY:
            continue
        g = grupy.setdefault(str(kod), ([], []))
        a = '' if adres is None else str(adres).strip()
        if a not in g[0]:
            g[0].append(a)
        g[1].append(int(nr))
    dozwolone = sorted({str(s).rstrip(' ') for s in slownik if s is not None
                        and len(str(s).rstrip(' ')) <= MAX_GATUNEK_PANUJACY})
    return [{'kontrola': OGOLNA, 'rodzaj': ZA_DLUGI,
             'tabela': 'F_STOREY_SPECIES', 'pole': 'SPECIES_CD',
             'opis': 'F_STOREY_SPECIES.SPECIES_CD — gatunek panujący (do '
                     f'F_TEMP_SUBAREA, maks. {MAX_GATUNEK_PANUJACY} znaków)',
             'wartosc': kod, 'podpowiedz': '', 'dozwolone': dozwolone,
             'max_dl': MAX_GATUNEK_PANUJACY, 'adresy': adresy,
             'gdzie': ' and SPEC_STOR_INT_NUM in (' +
                      ', '.join(str(n) for n in sorted(set(nry))) + ')'}
            for kod, (adresy, nry) in grupy.items()]


def scal(defekty):
    """Jeden defekt na (tabela, pole, wartość): przy powtórce (np. rodzaj
    powierzchni spoza słownika i spoza listy SULMN) zostaje pierwszy
    (kontrola ogólna przed SULMN), dozwolone - część wspólna."""
    wyn, indeks = [], {}
    for d in defekty:
        klucz = (d['tabela'].upper(), d['pole'].upper(), d['wartosc'],
                 d['gdzie'])
        if klucz not in indeks:
            indeks[klucz] = len(wyn)
            wyn.append(dict(d))
            continue
        pierwszy = wyn[indeks[klucz]]
        if pierwszy['dozwolone'] is None:
            pierwszy['dozwolone'] = d['dozwolone']
        elif d['dozwolone'] is not None:
            wspolne = [x for x in pierwszy['dozwolone']
                       if x in set(d['dozwolone'])]
            pierwszy['dozwolone'] = wspolne
            if pierwszy['podpowiedz'] not in wspolne:
                pierwszy['podpowiedz'] = d['podpowiedz'] \
                    if d['podpowiedz'] in wspolne else ''
        pierwszy['rodzaj'] += ', ' + d['rodzaj']
    wyn.sort(key=lambda d: (d['kontrola'] != OGOLNA, d['tabela'], d['pole'],
                            d['wartosc']))
    return wyn


def blad_poprawki(defekt, nowa):
    """Opis błędu nowej wartości ('' - można zapisać)."""
    if nowa is None or nowa == '':
        return 'pusta wartość'
    if nowa == defekt['wartosc']:
        return 'bez zmian'
    if oczysc(nowa) != nowa:
        return 'białe znaki na brzegach albo podwójne / tabulatory'
    if defekt.get('max_dl') and len(nowa) > defekt['max_dl']:
        return f'{len(nowa)} znaków (maks. {defekt["max_dl"]})'
    if defekt.get('dozwolone') is not None and \
            nowa not in defekt['dozwolone']:
        return 'wartości nie ma w słowniku / na liście dopuszczonych'
    return ''


def sql_poprawki(defekt, nowa):
    """(sql, parametry) zapisu poprawki: wszystkie rekordy z dokładnie tą
    błędną wartością (StrComp binarny - z wielkością liter i spacjami),
    zawężone fragmentem 'gdzie'."""
    t, p = defekt['tabela'], defekt['pole']
    return (f'update {t} set {p} = ? where StrComp({p}, ?, 0) = 0'
            + defekt.get('gdzie', ''), (nowa, defekt['wartosc']))


def podsumowanie(defekty):
    """Tekst liczby defektów wg kontroli i rodzaju."""
    linie = []
    for kontrola, nazwa in ((OGOLNA, 'Kontrola ogólna'),
                            (SULMN, 'Kontrola wg SULMN')):
        ds = [d for d in defekty if d['kontrola'] == kontrola]
        if not ds:
            continue
        rodzaje = {}
        for d in ds:
            r = d['rodzaj'].split(',')[0]
            rodzaje[r] = rodzaje.get(r, 0) + 1
        linie.append(f'{nazwa}: {len(ds)} (' + ', '.join(
            f'{r}: {n}' for r, n in sorted(rodzaje.items())) + ')')
    return '\n'.join(linie)


def opis_zmiany(defekt, nowa):
    """Linia raportu o zapisanej poprawce."""
    return (f'{defekt["tabela"]}.{defekt["pole"]}: "{widoczne(defekt["wartosc"])}"'
            f' -> "{nowa}" ({len(defekt["adresy"])} obiekt(ów), '
            f'{defekt["rodzaj"]})')
