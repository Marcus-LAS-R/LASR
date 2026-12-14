"""Adres leśny w Edytorze opisu - składanie z okien paska adresu karty,
wolna litera wydzielenia, kontrola i plan zapisu w F_ARODES (nowe
wydzielenie, przeadresowanie). Bez interfejsu; używane przez
opis_taksacyjny.py.

Adres UPUL (25 znaków): COUNTY_L[0] DISTRICT[1:3] MUNICIP[3:6]
COMMUNITY[6:10] - GRP[11:13] ODDZ[13:17] - WYDZ[18:22] - SUFIKS[23:25].
Prefiks [0:6] (gmina) jest stały - w karcie edytowalne są obręb, grupa,
oddział i wydzielenie. Hierarchia F_ARODES na wydzielenie: OBRĘB [:6],
L-CTWO [:10], ODDZ [:17], WYDZIEL (ORDER_KEY i kolejność wpisu jak w
baza_dopisz_wydz.DopiszWydzielenia).
"""
import re

GRUPA_NOWEGO = '10'  # grupa nowego wydzielenia (prywatni)
CZESCI = ('obreb', 'grp', 'oddz', 'wydz')
WYDZ_LZ = 'Lz'  # zapis jak w literowaniu; "lz" nie ma na liście liter


def skladowe(adr):
    """{'obreb', 'grp', 'oddz', 'wydz'} z adresu (bez spacji) albo None."""
    if not adr or len(adr) < 22:
        return None
    return {'obreb': adr[6:10].strip(), 'grp': adr[11:13].strip(),
            'oddz': adr[13:17].strip(), 'wydz': adr[18:22].strip()}


def zloz(prefiks, obreb, grp, oddz, wydz):
    """Adres z części (jak shp_adr_les.zbuduj_adres): grupa pusta -> dwie
    spacje, oddział i wydzielenie wyrównane spacjami do 4 znaków."""
    grp = grp if len(grp) == 2 else '  '
    return f'{prefiks}{obreb}-{grp}{oddz.ljust(4)}-{wydz.ljust(4)}-00'


def normalizuj(czesc, tekst):
    """Postać zapisywana w adresie: obręb 4 cyfry, grupa 2 cyfry (z
    zerami), oddział bez zer wiodących, wydzielenie małymi literami (poza
    Lz, wpisywanym w dowolnej wielkości liter)."""
    tekst = (tekst or '').strip()
    if czesc == 'obreb' and tekst.isdigit():
        return tekst.zfill(4)
    if czesc == 'grp' and tekst.isdigit():
        return tekst.zfill(2)
    if czesc == 'oddz' and tekst.isdigit() and int(tekst):
        return str(int(tekst))
    if czesc == 'wydz':
        tekst = tekst.lower()
        return WYDZ_LZ if tekst == WYDZ_LZ.lower() else tekst
    return tekst


def wolna_litera(litery, adresy_wydz, prefiks, obreb, oddz, pomin=None):
    """Pierwsza litera z listy niezajęta w oddziale obrębu (we wszystkich
    grupach - bez dwóch "1-b" w różnych grupach); pomin - własny adres
    przeadresowywanego wydzielenia. None, gdy lista się skończyła."""
    poczatek = prefiks + obreb
    zajete = {a[18:22].strip() for a in adresy_wydz
              if a != pomin and a[:10] == poczatek
              and a[13:17].strip() == oddz}
    return next((x for x in litery if x not in zajete), None)


def pola_warstwy(adr, kod_woj):
    """Atrybuty poligonu WYDZ z adresu leśnego (wpisywane razem z ADR_LES
    przy nowym wydzieleniu); kod_woj - COUNTY (2 cyfry) dla litery
    województwa adresu albo ''."""
    c = skladowe(adr)
    return {'COUNTY': kod_woj, 'COUNTY_L': adr[0], 'DISTRICT': adr[1:3],
            'MUNICIP': adr[3:6], 'COMMUNITY': c['obreb'], 'GRP': c['grp'],
            'ODDZ': c['oddz'], 'WYDZ': c['wydz'], 'ADR_LES': adr}


def prefiks_obrebu(adresy, municip, obreb):
    """Prefiks gminy [0:6] adresu z F_ARODES dla gminy (MUNICIP, 3 znaki) i
    obrębu warstwy ODDZ - litera województwa i powiat są tylko w bazie.
    None, gdy takiego obrębu w bazie nie ma."""
    klucz = municip + obreb
    return next((a[:6] for a in adresy if a[3:10] == klucz), None)


def docelowy(prefiks, czesci, litery, adresy, adres_bazy=None,
             zajete_warstwa=()):
    """(adres, błąd, litera_auto) z okien paska adresu.

    czesci - {'obreb', 'grp', 'oddz', 'wydz'} (pusty 'wydz' = następna
    wolna litera), adresy - {ADRESS_FOREST: ARODES_TYP_CD} z F_ARODES,
    adres_bazy - obecny adres wydzielenia (None - nowe), zajete_warstwa -
    ADR_LES z warstwy wydzieleń, których litery też są zajęte (poligony z
    adresem spoza bazy). Błąd = tekst dla użytkownika (adres wtedy None)."""
    c = {k: normalizuj(k, czesci.get(k, '')) for k in CZESCI}
    if not re.fullmatch(r'\d{4}', c['obreb']):
        return None, 'obręb: 4 cyfry', None
    if c['grp'] and not re.fullmatch(r'\d{2}', c['grp']):
        return None, 'grupa: 2 cyfry albo pusta', None
    if not re.fullmatch(r'\d{1,4}', c['oddz']) or not int(c['oddz']):
        return None, 'oddział: liczba 1-9999', None
    if c['wydz'] and c['wydz'] != WYDZ_LZ and \
            not re.fullmatch(r'[a-z]{1,2}', c['wydz']):
        return None, 'wydzielenie: 1-2 małe litery albo Lz', None
    if not any(a[:10] == prefiks + c['obreb'] for a in adresy):
        return None, f'obręb {c["obreb"]} nie istnieje w bazie', None
    auto = None
    if not c['wydz']:
        wydz_bazy = [a for a, t in adresy.items() if t == 'WYDZIEL'] + \
            list(zajete_warstwa)
        auto = wolna_litera(litery, wydz_bazy, prefiks, c['obreb'],
                            c['oddz'], pomin=adres_bazy)
        if auto is None:
            return None, 'brak wolnej litery w oddziale', None
    adr = zloz(prefiks, c['obreb'], c['grp'], c['oddz'], c['wydz'] or auto)
    if adr != adres_bazy and adr in adresy and \
            not dolaczenie_lz(adr, adres_bazy, adresy):
        return None, f'adres zajęty w bazie: {adr}', auto
    return adr, '', auto


def dolaczenie_lz(adr, adres_bazy, adresy):
    """True, gdy adres docelowy to istniejące wydzielenie Lz (inne niż
    własne) - zapis dołącza wtedy wydzielenie do tego Lz zamiast
    blokować zajęty adres (jedno Lz na oddział i grupę)."""
    return bool(adr) and adr[18:22].strip() == WYDZ_LZ and \
        adr != adres_bazy and adresy.get(adr) == 'WYDZIEL'


def lz_w_innej_grupie(adr, adresy, pomin=None):
    """Wydzielenia Lz tego samego oddziału obrębu w innych grupach niż
    adres docelowy (Lz) - do ostrzeżenia; pomin - własny adres."""
    if not adr or adr[18:22].strip() != WYDZ_LZ:
        return []
    return sorted(a for a, t in adresy.items()
                  if t == 'WYDZIEL' and a not in (adr, pomin)
                  and a[:10] == adr[:10]
                  and a[13:17].strip() == adr[13:17].strip()
                  and a[18:22].strip() == WYDZ_LZ)


# tabele z rekordami dołączanego wydzielenia - kasowane w tej kolejności
# (najpierw podrzędne; tabele obliczeń TPU odtworzą obliczenia końcowe)
TABELE_DOLACZANEGO = (
    'TEMP_ARODES_CUE', 'TEMP_ARODES_SET', 'F_TEMP_SUBAREA',
    'F_STOREY_SPECIES', 'F_AROD_STOREY', 'F_AROD_CUE', 'F_AROD_GOAL',
    'F_AROD_STAND_PEC', 'F_SPECIES_SPAREA', 'F_AROD_SPEC_AREA',
    'F_AROD_CATEGORY', 'F_AROD_DAMAGE', 'F_AROD_PHENOMENA',
    'F_AROD_SOIL_SPEC', 'F_AROD_LAND_USE', 'F_SUBAREA', 'F_ERROR_HEAD',
    'F_SET', 'F_ARODES',
)


def _suma(a, b):
    """Suma dwóch wartości z bazy (None - brak; oba None -> None)."""
    if a is None and b is None:
        return None
    return round((a or 0) + (b or 0), 4)


def plan_dolaczenia_lz(zrodlo, cel, pow_zrodla, pow_celu, uzytki_zrodla,
                       uzytki_celu, tabele=TABELE_DOLACZANEGO):
    """Operacje [(sql, parametry)] dołączenia wydzielenia zrodlo
    (ARODES_INT_NUM) do wydzielenia Lz cel: powierzchnia celu += źródła,
    użytki (F_AROD_LAND_USE) źródła przechodzą na cel (ten sam
    PARCEL_INT_NUM i SHAPE_NR - powierzchnie i miąższość sumowane),
    potem rekordy źródła kasowane ze wszystkich tabel (tabele - te, które
    baza ma). uzytki_* - [(PARCEL_INT_NUM, SHAPE_NR, AROD_LAND_USE_AREA,
    LARGE_TIMBER_VALUE)]."""
    ops = [('update F_SUBAREA set SUB_AREA = ? where ARODES_INT_NUM = ?',
            (_suma(pow_celu, pow_zrodla), cel))]
    w_celu = {(u[0], u[1]): u for u in uzytki_celu}
    for parc, ksztalt, pow_u, masa in uzytki_zrodla:
        c = w_celu.get((parc, ksztalt))
        if c is None:
            ops.append(('update F_AROD_LAND_USE set ARODES_INT_NUM = ? '
                        'where ARODES_INT_NUM = ? and PARCEL_INT_NUM = ? '
                        'and SHAPE_NR = ?', (cel, zrodlo, parc, ksztalt)))
        else:
            ops.append(('update F_AROD_LAND_USE set AROD_LAND_USE_AREA = ?, '
                        'LARGE_TIMBER_VALUE = ? where ARODES_INT_NUM = ? '
                        'and PARCEL_INT_NUM = ? and SHAPE_NR = ?',
                        (_suma(c[2], pow_u), _suma(c[3], masa), cel, parc,
                         ksztalt)))
    ops += [(f'delete from {t} where ARODES_INT_NUM = ?', (zrodlo,))
            for t in TABELE_DOLACZANEGO if t in tabele]
    return ops


def brakujace_poziomy(adr, adresy, dopisz):
    """Operacje [ADRESS_FOREST, ARODES_TYP_CD, ORDER_KEY, ADRESS_VALID]
    poziomów nad wydzieleniem (ODDZ, OBRĘB, L-CTWO - kolejność jak w
    DopiszWydzielenia), których nie ma w F_ARODES; dopisz - obiekt
    DopiszWydzielenia (stworz_ops_*)."""
    wyn = []
    for f in (dopisz.stworz_ops_oddz, dopisz.stworz_ops_obrebu,
              dopisz.stworz_ops_lctwa):
        op = f(adr)
        if op[0] not in adresy and op[0] not in [o[0] for o in wyn]:
            wyn.append(op)
    return wyn


def puste_poziomy(stary, rekordy):
    """ARODES_INT_NUM poziomów ODDZ / L-CTWO starego adresu, pod którymi
    po przeadresowaniu nie zostało żadne wydzielenie (jak w
    Baza.usun_rekordy). rekordy - [(ADRESS_FOREST, ARODES_INT_NUM,
    ARODES_TYP_CD)] stanu PO zmianie adresu."""
    wyn = []
    if not any(t == 'WYDZIEL' and a[:17] == stary[:17]
               for a, _n, t in rekordy):
        wyn += [n for a, n, t in rekordy
                if t == 'ODDZ' and a[:17] == stary[:17]]
    # leśnictwo tylko wtedy, gdy pod nim nic już nie zostało (także
    # puste oddziały spoza tej zmiany - bez osieroconych rekordów)
    if not any(t != 'L-CTWO' and n not in wyn and a[:10] == stary[:10]
               for a, n, t in rekordy):
        wyn += [n for a, n, t in rekordy
                if t == 'L-CTWO' and a[:10] == stary[:10]]
    return wyn
