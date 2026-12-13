"""Dopisz opisy taksacyjne do bazy - na podstawie warstwy punktowej (pole
GRUPA: INNE WYL, L ENERG, SUKCESJA, DROGI L, LZ-Ł, ZRĄB, TURYST, RETENCJA -
patrz warstwa_opisow_dock.py) i warstwy WYDZ (pole ADR_LES) dopisuje do
wskazanej bazy Taksatora F_SUBAREA.AREA_TYPE_CD. Dodatkowo do
SUBAREA_INFO: dla LZ-Ł stały tekst "LZ ze względu na powierzchnię", dla
INNE WYL treść pola INF_ROZNE punktu (jeśli warstwa punktowa je ma).

Przed zapisem kontrole geometryczne (patrz `waliduj_geometrie`), wszystkie
sprawdzane naraz - jeśli którakolwiek nie przejdzie, generowane są warstwy
memory z lokalizacją problemów i zapis do bazy jest wstrzymywany:

1. WYDZ musi mieć uzupełniony ADR_LES na każdym poligonie.
2. Każdy punkt musi leżeć na dokładnie jednym poligonie WYDZ (nie 0 - poza
   WYDZ, nie >1 - nakładające się wydzielenia).
3. Dwa różne punkty nie mogą leżeć na tym samym wydzieleniu (konflikt przy
   zapisie AREA_TYPE_CD - który wpis miałby wygrać). Wyjątek: same punkty
   LZ-Ł w jednym wydzieleniu (połączone poligony Lz) - jeden wpis.
4. Punkt GRUPA='LZ-Ł' musi leżeć na wydzieleniu z WYDZ='Lz'.
5. GRUPA punktu musi być jedną z wartości z `GRUPY_VALIDNE`.

Po geometrii - druga kontrola, tym razem względem bazy (patrz
`zapisz_do_bazy`): jeśli wydzielenie ma już inną, niepustą wartość
AREA_TYPE_CD niż ta z punktu, zapis dla całości jest wstrzymywany i
zgłaszany jako konflikt (zamiast cichego nadpisania) - dopiero gdy
wszystkie pary są bezkonfliktowe, wykonywana jest kopia zapasowa bazy i
faktyczny zapis.

Obok AREA_TYPE_CD zapisywane są F_SUBAREA.SITE_TYPE_CD (pole STL punktu) i
VEG_COVER_CD (pole POKRYWA) - tylko niepuste i nigdy dla L ENERG / LZ-Ł
(patrz opis_stl.py). Punkty bez STL (postawione przed dodaniem pola)
dostają STL z WYDZ_POL_stare tą samą metodą co w Edytorze (poligon pod
punktem albo najbliższy do 20 m). Gdy wydzielenie ma już w bazie inną,
niepustą wartość STL/pokrywy - użytkownik decyduje, czy nadpisać.

STL/pokrywa są sprawdzane dokładnie (co do znaku) ze słownikami tej bazy
(F_SITE_TYPE_DIC, F_VEG_COVER_DIC). Zepsute polskie znaki są naprawiane
automatycznie, jeśli naprawa jest jednoznaczna (opis_stl.napraw_kod, lista
napraw w raporcie). Wartość, której nie da się naprawić, wstrzymuje cały
zapis - jak konflikt AREA_TYPE_CD.
"""
import os

from PyQt5.QtCore import QVariant
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)
from .przyciski import QDialogButtonBox, QInputDialog, QMessageBox
from qgis.core import (
    QgsFeature, QgsField, QgsProject, QgsSpatialIndex, QgsVectorLayer,
    QgsWkbTypes,
)

from .baza_wrapper import Baza
from .funkcje import znajdz_baze_przy
from .funkcje import etykiety_warstw, indeks_domyslnej
from . import opis_stl

GRUPY_VALIDNE = (
    'INNE WYL', 'L ENERG', 'SUKCESJA', 'DROGI L', 'LZ-Ł', 'ZRĄB', 'TURYST',
    'RETENCJA',
)
INFO_LZ = 'LZ ze względu na powierzchnię'
GRUPA_WYMAGA_INF_ROZNE = 'INNE WYL'

_QML_DIR = os.path.join(os.path.dirname(__file__), '..', 'qml')


def _warstwy_wektorowe(typ_geometrii):
    return [
        lyr for lyr in QgsProject.instance().mapLayers().values()
        if isinstance(lyr, QgsVectorLayer)
        and lyr.geometryType() == typ_geometrii
    ]


def _warstwa_pkt_bledow(crs, tytul, punkty_z_opisem):
    """punkty_z_opisem: lista (QgsGeometry punktowa, opis). Styl -
    point_drop_shadow_red.qml, tak jak warstwy błędów w
    shp_sprawdz_polozenie_opisow.py."""
    lyr = QgsVectorLayer(f'Point?crs={crs.authid()}', tytul, 'memory')
    lyr.dataProvider().addAttributes(
        [QgsField('OPIS', QVariant.String, '', 150)])
    lyr.updateFields()
    feats = []
    for geom, opis in punkty_z_opisem:
        f = QgsFeature(lyr.fields())
        f.setGeometry(geom)
        f['OPIS'] = opis
        feats.append(f)
    lyr.dataProvider().addFeatures(feats)
    dodana = QgsProject.instance().addMapLayer(lyr)
    dodana.loadNamedStyle(
        os.path.join(_QML_DIR, 'point_drop_shadow_red.qml'))
    return dodana


def _warstwa_poly_bledow(wydz_lyr, wydz_feats, fidy, tytul, qml):
    lyr = QgsVectorLayer(
        f'MultiPolygon?crs={wydz_lyr.crs().authid()}', tytul, 'memory')
    lyr.dataProvider().addAttributes(wydz_lyr.fields().toList())
    lyr.updateFields()
    feats = [wydz_feats[fid] for fid in fidy]
    lyr.dataProvider().addFeatures(feats)
    dodana = QgsProject.instance().addMapLayer(lyr)
    dodana.loadNamedStyle(os.path.join(_QML_DIR, qml))
    return dodana


def waliduj_geometrie(pkt_lyr, wydz_lyr):
    """Waliduje warstwę punktową względem WYDZ (patrz kontrole 1-5 w
    docstringu modułu).

    Returns:
        Dict z kluczem 'ok'. Gdy False - dodatkowo 'komunikat' (str), a
        warstwy błędów są już dodane do projektu. Gdy True - dodatkowo
        'pary': lista (adr_les, grupa, inf_rozne, pkt_fid, stl,
        pokrywa).
    """
    pkt_feats = {f.id(): f for f in pkt_lyr.getFeatures()}
    wydz_feats = {f.id(): f for f in wydz_lyr.getFeatures()}

    si = QgsSpatialIndex()
    for f in wydz_feats.values():
        si.insertFeature(f)

    # 1. puste ADR_LES w WYDZ
    adr_les_puste = [
        fid for fid, f in wydz_feats.items()
        if str(f['ADR_LES']).strip() in ('', 'None', 'NULL')
    ]

    # 2. dopasowanie punkt -> wydzielenia (wszystkie trafienia, do
    # wykrycia niejednoznaczności)
    trafienia = {}
    for pfid, pf in pkt_feats.items():
        geom = pf.geometry()
        trafienia[pfid] = [
            wfid for wfid in si.intersects(geom.boundingBox())
            if wydz_feats[wfid].geometry().contains(geom)
        ]

    poza_wydz = [pfid for pfid, t in trafienia.items() if len(t) == 0]
    niejednoznaczne = [pfid for pfid, t in trafienia.items() if len(t) > 1]
    jednoznaczne = {
        pfid: t[0] for pfid, t in trafienia.items() if len(t) == 1
    }

    # 3. dublety - kilka różnych punktów w tym samym wydzieleniu
    wg_wydz = {}
    for pfid, wfid in jednoznaczne.items():
        wg_wydz.setdefault(wfid, []).append(pfid)
    # wyjątek: same punkty LZ-Ł w jednym wydzieleniu (połączone poligony Lz
    # w oddziale, znacznik na każdej części) to jeden adres, nie dublet -
    # do bazy idzie jeden wpis (pierwszy punkt)
    lz_nadmiarowe = set()
    for wfid, pfidy in wg_wydz.items():
        if len(pfidy) > 1 and all(
                str(pkt_feats[p]['GRUPA']).strip() == 'LZ-Ł' for p in pfidy):
            lz_nadmiarowe.update(sorted(pfidy)[1:])
    dublety_wydz = {
        wfid for wfid, pfidy in wg_wydz.items()
        if len([p for p in pfidy if p not in lz_nadmiarowe]) > 1
    }
    dublety = {
        pfid for wfid in dublety_wydz for pfid in wg_wydz[wfid]
    }

    # 5. GRUPA spoza whitelisty
    grupa_nieznana = [
        pfid for pfid, pf in pkt_feats.items()
        if str(pf['GRUPA']).strip() not in GRUPY_VALIDNE
    ]
    # wydzielenia do warstwy bledow (poligon) - tylko te punkty grupa_nieznana,
    # ktore jednoznacznie trafiaja w jeden WYDZ (poza_wydz/niejednoznaczne sa
    # juz osobno pokazane jako punkty)
    grupa_nieznana_wydz = sorted({
        jednoznaczne[pfid] for pfid in grupa_nieznana if pfid in jednoznaczne
    })

    # 4. LZ-Ł musi trafiać w WYDZ='Lz' - liczone tylko dla punktów już
    # jednoznacznych, bez dubletu i z poprawną GRUPA
    lzl_niezgodne = []
    for pfid, wfid in jednoznaczne.items():
        if pfid in dublety or pfid in grupa_nieznana:
            continue
        if str(pkt_feats[pfid]['GRUPA']).strip() != 'LZ-Ł':
            continue
        if str(wydz_feats[wfid]['WYDZ']).strip().upper() != 'LZ':
            lzl_niezgodne.append(wfid)

    bledy = {}
    if adr_les_puste:
        bledy['adr_les_puste'] = adr_les_puste
    if poza_wydz:
        bledy['poza_wydz'] = poza_wydz
    if niejednoznaczne:
        bledy['niejednoznaczne'] = niejednoznaczne
    if dublety_wydz:
        bledy['dublety'] = sorted(dublety)
        bledy['dublety_wydz'] = sorted(dublety_wydz)
    if grupa_nieznana:
        bledy['grupa_nieznana'] = grupa_nieznana
        bledy['grupa_nieznana_wydz'] = grupa_nieznana_wydz
    if lzl_niezgodne:
        bledy['lzl_niezgodne'] = sorted(lzl_niezgodne)

    if bledy:
        return _raport_bledow_geometrii(
            bledy, pkt_feats, wydz_feats, pkt_lyr.crs(), wydz_lyr)

    pola_pkt = {pole.name().upper(): pole.name() for pole in pkt_lyr.fields()}

    def _pole(pf, nazwa):
        if nazwa not in pola_pkt:
            return ''
        wartosc = pf[pola_pkt[nazwa]]
        if wartosc is None or str(wartosc).strip() in ('NULL', 'None'):
            return ''
        return str(wartosc).strip()

    pary = [
        (wydz_feats[wfid]['ADR_LES'], str(pkt_feats[pfid]['GRUPA']).strip(),
         _pole(pkt_feats[pfid], 'INF_ROZNE'), pfid,
         _pole(pkt_feats[pfid], 'STL'), _pole(pkt_feats[pfid], 'POKRYWA'))
        for pfid, wfid in jednoznaczne.items()
        if pfid not in lz_nadmiarowe
    ]
    return {'ok': True, 'pary': pary}


def _raport_bledow_geometrii(bledy, pkt_feats, wydz_feats, pkt_crs, wydz_lyr):
    czesci = []

    if 'adr_les_puste' in bledy:
        _warstwa_poly_bledow(
            wydz_lyr, wydz_feats, bledy['adr_les_puste'],
            'Opisy - WYDZ bez adresu leśnego', 'WYDZ_bez_kart.qml')
        czesci.append(
            f"{len(bledy['adr_les_puste'])} wydzielenie(a) WYDZ bez "
            "uzupełnionego adresu leśnego")

    if 'poza_wydz' in bledy:
        pkty = [(pkt_feats[fid].geometry(), 'poza WYDZ')
                for fid in bledy['poza_wydz']]
        _warstwa_pkt_bledow(pkt_crs, 'Opisy - punkty poza WYDZ', pkty)
        czesci.append(f"{len(bledy['poza_wydz'])} punkt(ów) poza WYDZ")

    if 'niejednoznaczne' in bledy:
        pkty = [(pkt_feats[fid].geometry(), 'nakładające się WYDZ')
                for fid in bledy['niejednoznaczne']]
        _warstwa_pkt_bledow(pkt_crs, 'Opisy - punkty niejednoznaczne', pkty)
        czesci.append(
            f"{len(bledy['niejednoznaczne'])} punkt(ów) leży na więcej niż "
            "jednym WYDZ (nakładające się wydzielenia)")

    if 'dublety_wydz' in bledy:
        _warstwa_poly_bledow(
            wydz_lyr, wydz_feats, bledy['dublety_wydz'],
            'Opisy - dublety w wydzieleniu', 'WYDZ_z_wieloma_kartami.qml')
        czesci.append(
            f"{len(bledy['dublety_wydz'])} wydzielenie(a) mają więcej niż "
            f"1 punkt ({len(bledy['dublety'])} punkt(ów) łącznie dzieli "
            "wydzielenie z innym punktem)")

    if 'grupa_nieznana' in bledy:
        if bledy['grupa_nieznana_wydz']:
            _warstwa_poly_bledow(
                wydz_lyr, wydz_feats, bledy['grupa_nieznana_wydz'],
                'Opisy - nieznana GRUPA', 'WYDZ_bez_kart.qml')
        czesci.append(
            f"{len(bledy['grupa_nieznana'])} punkt(ów) ma wartość GRUPA "
            "spoza listy (" + ', '.join(GRUPY_VALIDNE) + ")")

    if 'lzl_niezgodne' in bledy:
        _warstwa_poly_bledow(
            wydz_lyr, wydz_feats, bledy['lzl_niezgodne'],
            "Opisy - LZ-Ł niezgodne z WYDZ='Lz'", 'WYDZ_bez_kart.qml')
        czesci.append(
            f"{len(bledy['lzl_niezgodne'])} wydzielenie(a) mają punkt "
            "GRUPA=LZ-Ł, ale WYDZ różne od 'Lz'")

    komunikat = (
        'Znaleziono błędy do poprawy:\n- ' + '\n- '.join(czesci) +
        '\n\nSzczegóły w dodanych warstwach memory. Popraw dane i uruchom '
        'ponownie.'
    )
    return {'ok': False, 'komunikat': komunikat}


def zapisz_do_bazy(baza_sc, pary, pytaj_nadpisanie=None):
    """pary: lista (adr_les, grupa, inf_rozne, pkt_fid, stl, pokrywa).

    pytaj_nadpisanie: funkcja(lista (adr_les, pole, jest, ma_byc)) -> bool,
    wołana przed zapisem, gdy wydzielenia mają w bazie inne, niepuste
    SITE_TYPE_CD/VEG_COVER_CD niż punkty. True = nadpisać, False =
    zostawić wartości z bazy (dla tych pól). Brak funkcji = nie nadpisuj.

    Returns:
        Dict z kluczem 'ok' i 'komunikat' (raport do pokazania
        użytkownikowi niezależnie od wyniku).
    """
    baza = Baza(baza_sc)
    if not baza.polacz():
        return {'ok': False, 'komunikat': 'Nie udało się połączyć z bazą.'}

    wydzielenia = baza.pobierz_wydzielenia()
    if not wydzielenia:
        baza.zamknij()
        return {
            'ok': False,
            'komunikat': 'Nie udało się pobrać wydzieleń z bazy.'}

    slowniki = {}
    for pole, sql in (
            ('SITE_TYPE_CD', 'select SITE_TYPE_CD from F_SITE_TYPE_DIC;'),
            ('VEG_COVER_CD', 'select VEG_COVER_CD from F_VEG_COVER_DIC;')):
        wynik = baza.pobierz(sql)
        if not wynik:
            baza.zamknij()
            return {
                'ok': False,
                'komunikat': f'Nie udało się pobrać słownika dla {pole} z '
                'bazy - nic nie zostało zapisane.'}
        slowniki[pole] = [r[0] for r in wynik]

    brak_w_bazie = []
    konflikty = []  # (adr_les, obecna_wartosc, nowa_wartosc)
    spoza_slownika = []  # (adr_les, pole, wartosc)
    naprawy = []  # (adr_les, pole, bylo, jest)
    do_zapisu = []  # (arodes_int_num, grupa, adr_les, inf_rozne, stl, pokr)
    rozne_stl_pokr = []  # (adr_les, pole, jest, ma_byc)

    for adr_les, grupa, inf_rozne, _pfid, stl, pokrywa in pary:
        if adr_les not in wydzielenia:
            brak_w_bazie.append(adr_les)
            continue

        aint = wydzielenia[adr_les]
        wynik = baza.pobierz(
            'select AREA_TYPE_CD from F_SUBAREA where ARODES_INT_NUM = '
            + str(aint) + ';')
        obecna = ''
        if wynik and wynik[0][0] is not None:
            obecna = str(wynik[0][0])

        if obecna.strip() not in ('', grupa):
            konflikty.append((adr_les, obecna, grupa))
            continue

        if not opis_stl.grupa_wymaga_stl(grupa):
            stl = pokrywa = ''

        poprawne = {}
        for pole, wartosc in (
                ('SITE_TYPE_CD', stl), ('VEG_COVER_CD', pokrywa)):
            if not wartosc:
                poprawne[pole] = ''
                continue
            kod, naprawiony = opis_stl.napraw_kod(wartosc, slowniki[pole])
            if kod is None:
                spoza_slownika.append((adr_les, pole, wartosc))
            elif naprawiony:
                naprawy.append((adr_les, pole, wartosc, kod))
            poprawne[pole] = kod or ''
        stl = poprawne['SITE_TYPE_CD']
        pokrywa = poprawne['VEG_COVER_CD']
        if stl or pokrywa:
            wynik = baza.pobierz(
                'select SITE_TYPE_CD, VEG_COVER_CD from F_SUBAREA where '
                'ARODES_INT_NUM = ' + str(aint) + ';')
            if wynik:
                for pole, jest, ma_byc in (
                        ('SITE_TYPE_CD', wynik[0][0], stl),
                        ('VEG_COVER_CD', wynik[0][1], pokrywa)):
                    jest = '' if jest is None else str(jest).strip()
                    if ma_byc and jest and jest != ma_byc:
                        rozne_stl_pokr.append((adr_les, pole, jest, ma_byc))

        do_zapisu.append((aint, grupa, adr_les, inf_rozne, stl, pokrywa))

    if brak_w_bazie or konflikty or spoza_slownika:
        czesci = []
        if spoza_slownika:
            pokazane = spoza_slownika[:20]
            czesci.append(
                f'{len(spoza_slownika)} wartość(i) STL/pokrywy spoza '
                'słownika bazy, których nie da się naprawić (popraw pole '
                'STL/POKRYWA w warstwie punktów): ' + '; '.join(
                    f'{a} {p}={w!r}' for a, p, w in pokazane) +
                (', ...' if len(spoza_slownika) > len(pokazane) else ''))
        if brak_w_bazie:
            pokazane = brak_w_bazie[:20]
            czesci.append(
                f'{len(brak_w_bazie)} adres(ów) leśnych nieobecnych w '
                'bazie: ' + ', '.join(pokazane) +
                (', ...' if len(brak_w_bazie) > len(pokazane) else ''))
        if konflikty:
            pokazane = konflikty[:20]
            opisy = [
                f'{a} (jest: {o!r}, ma być: {n!r})' for a, o, n in pokazane
            ]
            czesci.append(
                f'{len(konflikty)} wydzielenie(a) mają już inną wartość '
                'AREA_TYPE_CD niż wynika z punktu: ' + '; '.join(opisy) +
                (', ...' if len(konflikty) > len(pokazane) else ''))
        baza.zamknij()
        return {
            'ok': False,
            'komunikat': 'Znaleziono błędy do poprawy:\n- ' +
            '\n- '.join(czesci) +
            '\n\nNic nie zostało zapisane do bazy. Popraw dane i uruchom '
            'ponownie.'
        }

    if not do_zapisu:
        baza.zamknij()
        return {'ok': True, 'komunikat': 'Brak zmian do zapisania.'}

    # wydzielenia, dla których zostawiamy STL/pokrywę z bazy
    nie_nadpisuj = set()
    if rozne_stl_pokr:
        nadpisac = pytaj_nadpisanie(rozne_stl_pokr) if pytaj_nadpisanie \
            else False
        if not nadpisac:
            nie_nadpisuj = {(a, pole) for a, pole, _j, _m in rozne_stl_pokr}

    baza.utworz_kopie('dopisz_opisy_taksacyjne')
    if not baza.polacz():
        return {
            'ok': False,
            'komunikat': 'Nie udało się połączyć z bazą po kopii '
            'zapasowej.'}

    zapisano = 0
    bledy_zapisu = []
    for aint, grupa, adr_les, inf_rozne, stl, pokrywa in do_zapisu:
        if grupa == 'LZ-Ł':
            dopisek = INFO_LZ
        elif grupa == GRUPA_WYMAGA_INF_ROZNE and inf_rozne:
            dopisek = inf_rozne
        else:
            dopisek = ''

        if dopisek:
            wynik = baza.pobierz(
                'select SUBAREA_INFO from F_SUBAREA where '
                'ARODES_INT_NUM = ' + str(aint) + ';')
            info_obecne = ''
            if wynik and wynik[0][0] is not None:
                info_obecne = str(wynik[0][0])

            if dopisek in info_obecne:
                info_nowe = info_obecne
            elif info_obecne.strip():
                info_nowe = info_obecne.rstrip() + '; ' + dopisek
            else:
                info_nowe = dopisek
        else:
            info_nowe = None

        kolumny = ['AREA_TYPE_CD']
        wartosci = [grupa]
        if info_nowe is not None:
            kolumny.append('SUBAREA_INFO')
            wartosci.append(info_nowe)
        if stl and (adr_les, 'SITE_TYPE_CD') not in nie_nadpisuj:
            kolumny.append('SITE_TYPE_CD')
            wartosci.append(stl)
        if pokrywa and (adr_les, 'VEG_COVER_CD') not in nie_nadpisuj:
            kolumny.append('VEG_COVER_CD')
            wartosci.append(pokrywa)

        ok = baza.wpisz_tab([
            'update F_SUBAREA set ' + ', '.join(f'{k} = ?' for k in kolumny)
            + ' where ARODES_INT_NUM = ?;',
            tuple(wartosci) + (aint,)
        ])

        if ok:
            zapisano += 1
        else:
            bledy_zapisu.append(adr_les)

    baza.zamknij()

    komunikat = f'Zapisano {zapisano} wydzieleń.'
    if naprawy:
        pokazane = naprawy[:20]
        komunikat += (
            f'\nNaprawiono automatycznie {len(naprawy)} wartość(i) z '
            'zepsutymi znakami: ' + '; '.join(
                f'{a} {p}: {b!r} -> {j!r}' for a, p, b, j in pokazane) +
            (', ...' if len(naprawy) > len(pokazane) else ''))
    if bledy_zapisu:
        komunikat += (
            f'\nBłędy zapisu ({len(bledy_zapisu)}): ' +
            ', '.join(bledy_zapisu[:20]))
    return {'ok': True, 'komunikat': komunikat}


class DopiszOpisyTaksDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Dopisz opisy taksacyjne do bazy')
        self.setMinimumSize(520, 200)
        self._wydzielenia_lyr = []
        self._punkty_lyr = []
        self._build_ui()
        self._wczytaj_warstwy()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            'Na podstawie warstwy punktowej (pole GRUPA) i warstwy WYDZ '
            '(pole ADR_LES) dopisuje do bazy F_SUBAREA.AREA_TYPE_CD (dla '
            'LZ-Ł i INNE WYL dodatkowo SUBAREA_INFO), a poza L ENERG i '
            'LZ-Ł także SITE_TYPE_CD (pole STL) i VEG_COVER_CD (pole '
            'POKRYWA).\n'
            'Każdy punkt musi leżeć na dokładnie jednym WYDZ, bez dubletów '
            'w jednym wydzieleniu; LZ-Ł musi leżeć na wydzieleniu z '
            "WYDZ='Lz'."
        ))

        wydz_row = QHBoxLayout()
        wydz_row.addWidget(QLabel('Warstwa WYDZ:'))
        self.combo_wydz = QComboBox()
        wydz_row.addWidget(self.combo_wydz, 1)
        layout.addLayout(wydz_row)

        pkt_row = QHBoxLayout()
        pkt_row.addWidget(QLabel('Warstwa punktowa (opis_pkt):'))
        self.combo_pkt = QComboBox()
        pkt_row.addWidget(self.combo_pkt, 1)
        layout.addLayout(pkt_row)

        baza_row = QHBoxLayout()
        baza_row.addWidget(QLabel('Baza Taksatora:'))
        self.line_baza = QLineEdit()
        baza_row.addWidget(self.line_baza, 1)
        self.btn_baza = QPushButton('...')
        self.btn_baza.clicked.connect(self._wybierz_baze)
        baza_row.addWidget(self.btn_baza)
        layout.addLayout(baza_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Uruchom')
        buttons.accepted.connect(self._uruchom)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _wczytaj_warstwy(self):
        self._wydzielenia_lyr = _warstwy_wektorowe(QgsWkbTypes.PolygonGeometry)
        self._punkty_lyr = _warstwy_wektorowe(QgsWkbTypes.PointGeometry)

        self.combo_wydz.addItems(etykiety_warstw(self._wydzielenia_lyr))
        self.combo_pkt.addItems(etykiety_warstw(self._punkty_lyr))

        # domyślnie warstwa aktywna albo z obiektu aktywnej (funkcje.
        # indeks_domyslnej); bez dopasowania nazwy - brak wyboru
        self.combo_wydz.setCurrentIndex(indeks_domyslnej(
            self._wydzielenia_lyr, lambda lyr: lyr.name().upper() == 'WYDZ'))
        self.combo_pkt.setCurrentIndex(indeks_domyslnej(
            self._punkty_lyr, lambda lyr: lyr.name().upper() == 'OPIS_PKT'))

        self._zgadnij_baze()

    def _zgadnij_baze(self):
        if self.line_baza.text().strip():
            return
        lyr = self._wybrane_pkt() or self._wybrane_wydz()
        if lyr is None:
            return
        try:
            sc = lyr.dataProvider().dataSourceUri().split('|')[0]
        except Exception:
            return
        if not sc or not os.path.isfile(sc):
            return
        baza = znajdz_baze_przy(sc, ('*.mdb',))
        if baza:
            self.line_baza.setText(baza)

    def _wybierz_baze(self):
        kat = os.path.dirname(self.line_baza.text().strip())
        sc, _ = QFileDialog.getOpenFileName(
            self, 'Wskaż bazę Taksatora', kat, 'Access MDB (*.mdb)')
        if sc:
            self.line_baza.setText(sc)

    def _wybrane_wydz(self):
        i = self.combo_wydz.currentIndex()
        if 0 <= i < len(self._wydzielenia_lyr):
            return self._wydzielenia_lyr[i]
        return None

    def _wybrane_pkt(self):
        i = self.combo_pkt.currentIndex()
        if 0 <= i < len(self._punkty_lyr):
            return self._punkty_lyr[i]
        return None

    def _uruchom(self):
        wydz = self._wybrane_wydz()
        pkt = self._wybrane_pkt()
        if wydz is None or pkt is None:
            QMessageBox.warning(
                self, 'Brak warstw',
                'W projekcie brakuje warstwy poligonowej (WYDZ) i/lub '
                'punktowej (opis_pkt).')
            return

        baza_sc = self.line_baza.text().strip()
        if not baza_sc or not os.path.isfile(baza_sc):
            QMessageBox.warning(
                self, 'Brak bazy', 'Wskaż plik bazy Taksatora.')
            return

        wynik = waliduj_geometrie(pkt, wydz)
        if not wynik['ok']:
            QMessageBox.warning(self, 'Popraw dane', wynik['komunikat'])
            return

        if not wynik['pary']:
            QMessageBox.information(
                self, 'Brak punktów',
                'Warstwa punktowa nie zawiera żadnych punktów do '
                'przetworzenia.')
            return

        pary, uwaga_stl = self._uzupelnij_stl(pkt, wynik['pary'])
        if pary is None:
            return

        wynik_bazy = zapisz_do_bazy(
            baza_sc, pary, self._pytaj_nadpisanie)
        if not wynik_bazy['ok']:
            QMessageBox.warning(self, 'Popraw dane', wynik_bazy['komunikat'])
            return

        QMessageBox.information(
            self, 'OK', wynik_bazy['komunikat'] + uwaga_stl)
        self.accept()

    def _uzupelnij_stl(self, pkt, pary):
        """Punkty bez STL (grupy wymagające STL) - STL z WYDZ_POL_stare
        metodą z Edytora. Zwraca (pary, dopisek do raportu) albo (None, '')
        po anulowaniu wyboru warstwy."""
        brak = [
            i for i, p in enumerate(pary)
            if opis_stl.grupa_wymaga_stl(p[1]) and not p[4]
        ]
        if not brak:
            return pary, ''

        kandydaci = [
            lyr for lyr in opis_stl.warstwy_zrodla_stl()
            if opis_stl.nazwa_pola_stl(lyr) is not None
        ]
        if not kandydaci:
            return pary, (
                f'\n\n{len(brak)} punkt(ów) bez STL - w projekcie nie ma '
                f'warstwy {opis_stl.NAZWA_ZRODLA_STL} z polem STL, STL dla '
                'nich nie został zapisany.')
        lyr = kandydaci[0]
        if len(kandydaci) > 1:
            opisy = [
                f"{k.name()}   ({k.dataProvider().dataSourceUri().split('|')[0]})"
                for k in kandydaci]
            wybor, ok = QInputDialog.getItem(
                self, 'Wybierz warstwę',
                f'Punkty bez STL - wskaż warstwę '
                f'{opis_stl.NAZWA_ZRODLA_STL}:', opisy, 0, False)
            if not ok:
                return None, ''
            lyr = kandydaci[opisy.index(wybor)]

        odczyt, komunikat_kod = opis_stl.warstwa_do_odczytu(lyr)
        zrodlo = opis_stl.ZrodloSTL(lyr, odczyt)
        pary = list(pary)
        uzupelniono = 0
        for i in brak:
            p = pary[i]
            f = pkt.getFeature(p[3])
            stl = zrodlo.stl_dla_punktu(
                f.geometry().centroid().asPoint(), pkt.crs())
            if stl:
                pary[i] = p[:4] + (stl,) + p[5:]
                uzupelniono += 1

        uwaga = f'\n\nUzupełniono STL z {lyr.name()} dla {uzupelniono} ' \
            f'z {len(brak)} punktów bez STL.'
        if komunikat_kod:
            uwaga += ' ' + komunikat_kod
        if uzupelniono < len(brak):
            uwaga += (
                f' Dla {len(brak) - uzupelniono} nie znaleziono poligonu z '
                f'STL w promieniu {opis_stl.MAX_ODLEGLOSC:.0f} m - STL nie '
                'zapisany.')
        return pary, uwaga

    def _pytaj_nadpisanie(self, rozne):
        pokazane = rozne[:20]
        opisy = [
            f'{a} {pole}: jest {j!r}, z punktu {m!r}'
            for a, pole, j, m in pokazane]
        odp = QMessageBox.question(
            self, 'STL / pokrywa różne od bazy',
            f'{len(rozne)} wartości STL/pokrywy w bazie różni się od '
            'wartości z punktów:\n- ' + '\n- '.join(opisy) +
            ('\n- ...' if len(rozne) > len(pokazane) else '') +
            '\n\nNadpisać je w bazie wartościami z punktów?\n'
            '(Nie = zostaw wartości z bazy, reszta zapisu bez zmian)',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return odp == QMessageBox.Yes


def uruchom(iface=None):
    dlg = DopiszOpisyTaksDialog(iface.mainWindow() if iface else None)
    dlg.exec_()
