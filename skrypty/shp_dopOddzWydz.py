import os
from qgis.core import Qgis, QgsProject, QgsMessageLog, QgsSpatialIndex, \
    QgsVectorLayer, QgsField, QgsFeature
from PyQt5.QtCore import QVariant

from .funkcje import wybierz_warstwe_z_kandydatow
from .funkcje import aktywna_warstwa_wektorowa
from .funkcje import warstwy_o_nazwie
from .funkcje import folder_obiektu
from .znacznik_czasu import znacznik
from . import waypointy

ZRODLO_WP = 'Dopisz ODDZ do WYDZ'

_PUSTE_WARTOSCI = ('', ' ', 'NULL', None)


def _puste(wartosc):
    # NULL z SHP to QVariant (nie None), ale NULL == None daje True, więc
    # łapie go test "in"; tekst "NULL" - pozostałość po str(NULL)
    return wartosc in _PUSTE_WARTOSCI or (
        isinstance(wartosc, str) and wartosc.strip().upper() in ('', 'NULL'))


def _puste_pola(warstwa, pola):
    """{pole: [fid, ...]} obiektów z pustą wartością w każdym z `pola`
    (tylko pola, w których coś jest puste)."""
    wynik = {}
    for f in warstwa.getFeatures():
        for p in pola:
            if _puste(f[p]):
                wynik.setdefault(p, []).append(f.id())
    return wynik


def _zglos_puste(iface, puste):
    """Komunikat i log dla pustych atrybutów; puste = [(warstwa, {pole:
    [fid]})]. Zwraca True, gdy było co zgłosić (skrypt ma przerwać)."""
    czesci = []
    for warstwa, pola in puste:
        if not pola:
            continue
        czesci.append(warstwa.name() + ' (' + ', '.join(
            f'{p}: {len(fidy)}' for p, fidy in pola.items()) + ')')
        for p, fidy in pola.items():
            QgsMessageLog.logMessage(
                f'W warstwie {warstwa.name()} puste pole {p} w obiektach '
                f'(fid): ' + ', '.join(str(x) for x in fidy),
                'Las-R', Qgis.Critical)
    if not czesci:
        return False
    iface.messageBar().pushMessage(
        'PUSTE ATRYBUTY',
        'Puste pola atrybutów: ' + '; '.join(czesci) + ' - uzupełnij je i '
        'uruchom ponownie, nic nie zmieniono (lista obiektów w logu Las-R)',
        Qgis.Critical, 15)
    QgsMessageLog.logMessage('------ KONIEC (puste atrybuty) --------- \n',
                             'Las-R', Qgis.Info)
    return True


def _warstwa_bledow(nazwa, crs, geometrie):
    """Warstwa tymczasowa z czerwonym obrysem (pole ID) dodana do TOC."""
    lyr = QgsVectorLayer(
        'MultiPolygon?crs=' + crs.authid(), nazwa, 'memory')
    dp = lyr.dataProvider()
    dp.addAttributes([QgsField('ID', QVariant.Int)])
    lyr.updateFields()
    fs = []
    for i, geom in enumerate(geometrie):
        feat = QgsFeature(lyr.fields())
        feat.setGeometry(geom)
        feat['ID'] = i
        fs.append(feat)
    dp.addFeatures(fs)
    lyr = QgsProject.instance().addMapLayer(lyr)
    lyr.loadNamedStyle(os.path.join(
        os.path.dirname(__file__), '..', 'qml', 'poly_red_outline.qml'))
    return lyr


def _wiersz_wp(sekcja, geom, crs, opis, do_skopiowania, obiekt, blad):
    return waypointy.wiersz(
        ZRODLO_WP, sekcja, waypointy.TYP_XY,
        waypointy.klucz_xy(geom.boundingBox(), crs.authid()),
        opis, do_skopiowania, obiekt=obiekt, blad=blad,
        ksztalt=waypointy.ksztalt_wkt(geom))


def _adres_lesny(feat):
    if 'ADR_LES' not in feat.fields().names() or _puste(feat['ADR_LES']):
        return ''
    return str(feat['ADR_LES']).strip()


def _zapisz_waypointy(iface, wydz, wiersze):
    """Plik dla Nawigatora w Raporty folderu obiektu; ścieżka albo None."""
    if not wiersze:
        return None
    kat = folder_obiektu(wydz)
    if not kat:
        return None
    try:
        sc = os.path.join(waypointy.katalog_raportow(kat),
                          'dopisz_oddz_wydz_' + znacznik() + '.csv')
        waypointy.zapisz(sc, wiersze)
        return sc
    except Exception as e:
        iface.messageBar().pushWarning(
            'Nawigator', 'Nie udało się zapisać pliku waypointów: ' + str(e))
        return None


def dopOddzWydz(iface, oddz=False):  # noqa
    """Zwraca ścieżkę pliku błędów dla Nawigatora (wydzielenia przecinające
    ODDZ, poza ODDZ, oddziały z >87 wydzieleniami) albo None."""
    QgsMessageLog.logMessage(
        '------ DOPISZ WYDZIELENIA DO ODDZIAŁÓW --------- ',
        'Las-R',
        Qgis.Info
    )

    # SPRAWDZ WARUNKI POCZATKOWE ----------------------
    # Sprawdz czy w TOC jest warstwa z nazwa ODDZ - jesli jest ich wiecej
    # niz jedna, uzytkownik musi wskazac wlasciwa
    go = False

    if oddz is False:
        # dokładnie ODDZ ma pierwszeństwo (ODDZ_stare nie wchodzi, gdy jest
        # ODDZ); przy kilku - ODDZ z obiektu aktywnej warstwy
        kandydaci = warstwy_o_nazwie('ODDZ', prefiks=True)
        oddz = wybierz_warstwe_z_kandydatow(iface, kandydaci, 'ODDZ')

    if isinstance(oddz, QgsVectorLayer):
        if oddz.isValid():
            go = True

    if not go:
        QgsMessageLog.logMessage(
            'W TOC może znajdować się tylko i aż jedna warstwa ODDZ',
            'Las-R',
            Qgis.Critical
        )
        iface.messageBar().pushMessage(
            'ODDZ',
            'W TOC może znajdować się tylko i aż jedna warstwa ODDZ',
            Qgis.Critical,
            10)
        return

    wydz = aktywna_warstwa_wektorowa(iface)
    if wydz is None:
        return

    if wydz.name()[:4] == 'ODDZ':
        QgsMessageLog.logMessage(
            'Aktywną warstwą powinny być wydzielenia',
            'Las-R',
            Qgis.Critical
        )
        iface.messageBar().pushMessage(
            'Aktywna warstwa',
            'jako aktywna warstwa powinny być zaznaczone wydzielenia',
            Qgis.Critical,
            10)
        return

    pola_w = [x.name() for x in wydz.fields()]
    pola_o = [x.name() for x in oddz.fields()]
    brak_pola = [[], []]

    brakw = [x for x in ['ODDZ', 'MUNICIP', 'COMMUNITY']
             if x not in pola_w]
    if len(brakw) > 0:
        brak_pola[0].append(wydz.name())
        brak_pola[1].append(brakw)

    brako = [x for x in ['ODDZ', 'MUNICIP', 'COMMUNITY']
             if x not in pola_o]
    if len(brako) > 0:
        brak_pola[0].append(oddz.name())
        brak_pola[1].append(brako)

    if len(brak_pola[0]) > 0:
        for i in range(len(brak_pola[0])):
            QgsMessageLog.logMessage(
                'W warstwie ' + brak_pola[0][i] +
                ' brakuje kolumn: ' + ', '.join(brak_pola[1][i]),
                'Las-R',
                Qgis.Critical
            )

        iface.messageBar().pushMessage(
            'BRAK KOLUMN',
            '(Sprawdź log Las-R)',
            Qgis.Critical,
            10)
        return

    # puste atrybuty - przerwij, zanim cokolwiek się zmieni: w ODDZ numer
    # oddziału i kody gminy/obrębu (str(NULL) wpisywał do WYDZ tekst
    # "NULL"), w WYDZ kody gminy/obrębu (sklejanie z NULL wywracało skrypt
    # w trakcie edycji). Pustego WYDZ.ODDZ nie sprawdzamy - ten skrypt go
    # uzupełnia.
    if _zglos_puste(iface, [
            (oddz, _puste_pola(oddz, ['ODDZ', 'MUNICIP', 'COMMUNITY'])),
            (wydz, _puste_pola(wydz, ['MUNICIP', 'COMMUNITY'])),
    ]):
        return

    # ------ KONIEC WARUNKOW POCZATKOWYCH ---------------

    # zbuduj indeks przestrzenny dla wydzielen
    si = QgsSpatialIndex()
    sl_wydz = {}

    for f in wydz.getFeatures():
        si.insertFeature(f)
        sl_wydz[f.id()] = f

    # slownik ze zliczeniami wydzielen dla poszczegolnych oddz
    # sl_licz = {'GGGOOOO-ODDZ': [0, feat_oddz], }
    sl_licz = {}

    # sprawdz przeciecia wydzielen z poszczegolnymi oddzialami
    # jeżeli są poprawne dopisz numer oddziału
    fnm = wydz.dataProvider().fieldNameMap()
    f_przec = []
    f_dop = []  # tablica z juz dopisanymi id wydzielen
    udzialy = {}  # {fid wydz: [(nr oddz, udzial pow.), ...]}
    dopisano = 0
    wydz.startEditing()
    for foddz in oddz.getFeatures():
        ids = si.intersects(foddz.geometry().boundingBox())

        for idk in ids:
            if sl_wydz[idk].geometry().intersects(foddz.geometry()):
                inter = sl_wydz[idk].geometry().intersection(foddz.geometry())
                if inter.area() > 0:
                    udzialy.setdefault(idk, []).append((
                        str(foddz['ODDZ']),
                        inter.area() / sl_wydz[idk].geometry().area()))
                    if abs(inter.area() /
                           sl_wydz[idk].geometry().area()) >= 0.99:
                        if idk not in f_dop:
                            f_dop.append(idk)

                            # zestawa adres dla slowniki zliczajacego wydz
                            gm = sl_wydz[idk]['MUNICIP']
                            gm = gm if gm is not None else 'mmm'
                            obr = sl_wydz[idk]['COMMUNITY']
                            obr = obr if obr is not None else 'cccc'

                            # sprawdz czy w sl jest juz cos dodane
                            adr = gm + obr + '-' + str(foddz['ODDZ'])
                            if adr not in sl_licz:
                                sl_licz[adr] = [0, foddz]

                            # dodaj do slownika liczbe jezeli nie jest lz
                            if str(sl_wydz[idk]['WYDZ']).upper() != 'LZ':
                                sl_licz[adr][0] += 1

                            # nie nadpisuj ODDZ, jesli wydzielenie juz je ma
                            if _puste(sl_wydz[idk]['ODDZ']):
                                wydz.changeAttributeValues(
                                    idk, {fnm['ODDZ']: str(foddz['ODDZ'])})
                                dopisano += 1

                    elif abs(inter.area() /
                             sl_wydz[idk].geometry().area()) > 0.01\
                            and abs(inter.area() /
                                    sl_wydz[idk].geometry().area()) < 0.99:
                        if idk not in [x.id() for x in f_przec]:
                            f_przec.append(sl_wydz[idk])

    wydz.commitChanges()

    oke = True  # trig do wyswietlenia okejki na koncu
    if len(f_przec) > 0:
        iface.messageBar().pushMessage(
            'ZNALEZIONO PRZECIĘCIA',
            'do TOC dodano warstwę z wydzieleniami przykrywającymi '
            'granice oddziałów   ||| '
            'Dopisano numery oddziałów do: '+str(dopisano) + '/' +
            str(wydz.featureCount()) + ' wydzieleń',
            Qgis.Warning,
            10
        )

        _warstwa_bledow('WYDZ_przecinające_ODDZ', wydz.crs(),
                        [x.geometry() for x in f_przec])
        oke = False

    # dodaj warstwe z oddzialami z za duza liczba wydzielen
    licz_wydz = [x[1] for x in sl_licz.values() if x[0] > 87]
    if len(licz_wydz):
        opolyLyr = QgsVectorLayer(
                "MultiPolygon?crs=" + oddz.crs().authid(),
                "ODDZ_za_duzo_wydzielen",
                "memory")

        opolylyr_dp = opolyLyr.dataProvider()
        opolyLyr.startEditing()
        opolylyr_dp.addAttributes([
            QgsField("ID", QVariant.Int),
        ])
        opolyLyr.updateFields()

        opolylyr_dp.addFeatures(licz_wydz)
        opolyLyr.commitChanges()
        QgsProject.instance().addMapLayer(opolyLyr)

        iface.messageBar().pushMessage(
            'ZA DUZO WYDZIELEN',
            'do TOC dodano warstwę z oddz o liczbie wydz>87',
            Qgis.Warning,
            10
        )
        oke = False

    # wydzielenia, ktore w zadnym oddziale nie maja wiecej niz 1% pow.
    id_przec = {x.id() for x in f_przec}
    poza = [fid for fid, f in sl_wydz.items()
            if fid not in f_dop and fid not in id_przec and
            not f.geometry().isEmpty()]
    if poza:
        _warstwa_bledow('WYDZ_poza_ODDZ', wydz.crs(),
                        [sl_wydz[x].geometry() for x in poza])
        iface.messageBar().pushMessage(
            'WYDZ POZA ODDZ',
            f'{len(poza)} wydzieleń leży poza oddziałami - do TOC dodano '
            'warstwę WYDZ_poza_ODDZ',
            Qgis.Warning,
            10
        )
        oke = False

    # wyniki dla Nawigatora bledow
    wiersze = []
    for fw in f_przec:
        adr = _adres_lesny(fw)
        czesci = sorted(udzialy.get(fw.id(), []), key=lambda x: -x[1])
        wiersze.append(_wiersz_wp(
            'WYDZ_przecinające_ODDZ', fw.geometry(), wydz.crs(),
            f'pow. {fw.geometry().area() / 10000:.2f} ha', adr,
            f'WYDZ {adr or "fid " + str(fw.id())}',
            'Przecina granice oddziałów: ' + ', '.join(
                f'{nr} ({u * 100:.0f}%)' for nr, u in czesci)))
    for fid in poza:
        fw = sl_wydz[fid]
        adr = _adres_lesny(fw)
        wiersze.append(_wiersz_wp(
            'WYDZ_poza_ODDZ', fw.geometry(), wydz.crs(),
            f'pow. {fw.geometry().area() / 10000:.2f} ha', adr,
            f'WYDZ {adr or "fid " + str(fid)}',
            'Poza oddziałami warstwy ' + oddz.name()))
    for adr, (ile, fo) in sl_licz.items():
        if ile > 87:
            wiersze.append(_wiersz_wp(
                'ODDZ_za_duzo_wydzielen', fo.geometry(), oddz.crs(),
                adr, str(fo['ODDZ']), f'ODDZ {fo["ODDZ"]}',
                f'{ile} wydzieleń (więcej niż 87)'))
    waypointy_sc = _zapisz_waypointy(iface, wydz, wiersze)

    if oke:
        iface.messageBar().pushMessage(
            'OK',
            'Dopisano numery oddziałów do: '+str(dopisano) + '/' +
            str(wydz.featureCount()) + ' wydzieleń',
            Qgis.Success,
            10
        )

    QgsMessageLog.logMessage(
        '------ KONIEC --------- \n',
        'Las-R',
        Qgis.Info
    )
    return waypointy_sc
