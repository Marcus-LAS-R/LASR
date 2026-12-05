""" Usuń nadmiarowe stare adresy (Aktualizacja UPUL) - kasuje z warstwy
WYDZ_PKT_stare punkty lezace na wydzieleniach (WYDZ), na ktorych jest juz
karta adresowa z pomiarow (adr_upul). Uruchamiane przed "Przepisz ODDZ
i WYDZ ze starych WYDZ", zeby stary adres nie konkurowal z nowym.

1. Kontrola (jak "Sprawdz ciecie"): na kazdym poligonie WYDZ liczone sa
   punkty adr_upul - kilka punktow z tym samym ODDZ+WYDZ to jedna karta,
   punkty bez pelnego numeru licza sie osobno. Gdy jakis poligon ma wiecej
   niz jedna karte: warstwa WYDZ_wiele_adr_upul + Nawigator, bez usuwania.
   Gdy nie - skrypt przechodzi dalej bez komunikatu.
2. Usuwane sa punkty WYDZ_PKT_stare lezace jednoznacznie (na dokladnie
   jednym poligonie WYDZ) na wydzieleniu z adr_upul. Punkty na granicy
   dwoch poligonow, na poligonach bez adr_upul i poza WYDZ zostaja.
3. Potwierdzenie (domyslnie Nie), ostrzezenie przy 100% warstwy, kopia
   WYDZ_PKT_stare w Kopie_manipulacyjne przed usunieciem. """

import os

from qgis.core import (
    Qgis, QgsCoordinateTransform, QgsGeometry, QgsProject, QgsSpatialIndex,
    QgsVectorDataProvider, QgsVectorLayer, QgsWkbTypes,
)
from .przyciski import QMessageBox

from .funkcje import wybierz_warstwe_z_kandydatow, folder_obiektu
from .znacznik_czasu import znacznik
from .shp_sprawdz_polozenie_opisow import (
    SprawdzPolozenieOpisow, adres_lesny, opis_punktu,
)
from . import kopie_manipulacyjne
from . import waypointy

TYTUL = 'Usuń nadmiarowe stare adresy'
ZRODLO_WP = TYTUL


def _sciezka(lyr):
    return os.path.normcase(os.path.abspath(
        lyr.dataProvider().dataSourceUri().split('|')[0]))


def _wart(feat, nazwa):
    """ Wartosc pola bez rozrozniania wielkosci liter ('' gdy brak/puste) """
    for p in feat.fields().names():
        if p.upper() == nazwa:
            v = feat[p]
            if v is None or str(v).strip().upper() in ('', 'NULL', 'NONE'):
                return ''
            return str(v).strip()
    return ''


def _geometrie(lyr, crs_docelowy):
    """ [(feat, QgsGeometry w ukladzie WYDZ)] - bez pustych geometrii """
    tr = None
    if lyr.crs() != crs_docelowy:
        tr = QgsCoordinateTransform(lyr.crs(), crs_docelowy,
                                    QgsProject.instance())
    wyn = []
    for f in lyr.getFeatures():
        g = f.geometry()
        if g is None or g.isEmpty():
            continue
        if tr is not None:
            g = QgsGeometry(g)
            g.transform(tr)
        wyn.append((f, g))
    return wyn


def _poligony(g, si, sl_wydz):
    """ fid-y poligonow WYDZ, z ktorymi przecina sie geometria g """
    return [w for w in si.intersects(g.boundingBox())
            if sl_wydz[w].geometry().intersects(g)]


def _liczba_kart(punkty):
    """ Liczba kart adr_upul na poligonie: ten sam ODDZ+WYDZ = jedna karta,
    punkty bez pelnego numeru licza sie kazdy osobno """
    numery, bez_numeru = set(), 0
    for f in punkty:
        oddz, wydz = _wart(f, 'ODDZ'), _wart(f, 'WYDZ')
        if oddz and wydz:
            numery.add((oddz, wydz))
        else:
            bez_numeru += 1
    return len(numery) + bez_numeru


def _zapisz_waypointy(wydz, wiersze):
    kat = folder_obiektu(wydz)
    if not kat or not wiersze:
        return None
    sc = os.path.join(waypointy.katalog_raportow(kat),
                      'usun_stare_adresy_' + znacznik() + '.csv')
    waypointy.zapisz(sc, wiersze)
    return sc


def usun_stare_adresy(iface):
    """ Zwraca sciezke pliku waypointow dla Nawigatora (gdy kontrola
    znalazla wydzielenia z kilkoma kartami adr_upul) albo None. """
    bar = iface.messageBar()
    lyrs = list(QgsProject.instance().mapLayers().values())

    def blad(tekst):
        bar.pushMessage('BŁĄD', tekst, Qgis.Critical, 10)
        return None

    def wybierz(nazwa):
        return wybierz_warstwe_z_kandydatow(
            iface, [x for x in lyrs if x.name().upper() == nazwa.upper()],
            nazwa)

    wydz = wybierz('WYDZ')
    if wydz is None:
        return blad('Nie wybrano warstwy WYDZ (brak w TOC?)')
    adr = wybierz('adr_upul')
    if adr is None:
        return blad('Nie wybrano warstwy adr_upul (brak w TOC?)')
    stare = wybierz('WYDZ_PKT_stare')
    if stare is None:
        return blad('Nie wybrano warstwy WYDZ_PKT_stare (brak w TOC?)')

    # --- walidacja wejscia ---------------------------------------------
    for lyr in (wydz, adr, stare):
        if not isinstance(lyr, QgsVectorLayer) or not lyr.isValid():
            return blad(f'Warstwa {lyr.name()} jest niepoprawna')
        if lyr.subsetString():
            return blad(f'Warstwa {lyr.name()} ma włączony filtr - wyłącz '
                        'go i uruchom ponownie')
        if not lyr.crs().isValid():
            return blad(f'Warstwa {lyr.name()} nie ma zdefiniowanego układu '
                        'współrzędnych')
    if wydz.geometryType() != QgsWkbTypes.PolygonGeometry:
        return blad('Warstwa WYDZ musi być warstwą poligonową')
    for lyr in (adr, stare):
        if lyr.geometryType() != QgsWkbTypes.PointGeometry:
            return blad(f'Warstwa {lyr.name()} musi być warstwą punktową')
    if stare.isEditable():
        return blad('Warstwa WYDZ_PKT_stare jest w trybie edycji - zapisz '
                    'lub porzuć zmiany i uruchom ponownie')
    if not (stare.dataProvider().capabilities() &
            QgsVectorDataProvider.DeleteFeatures):
        return blad('Warstwa WYDZ_PKT_stare nie pozwala na usuwanie obiektów')
    if not os.path.isfile(_sciezka(stare)):
        return blad('Warstwa WYDZ_PKT_stare nie jest zapisana na dysku')
    nazwy_adr = [x.upper() for x in adr.fields().names()]
    if 'ODDZ' not in nazwy_adr or 'WYDZ' not in nazwy_adr:
        return blad('Warstwa adr_upul powinna zawierać kolumny ODDZ i WYDZ')

    si = QgsSpatialIndex()
    sl_wydz = {}
    for f in wydz.getFeatures():
        if f.geometry() is None or f.geometry().isEmpty():
            continue
        si.addFeature(f)
        sl_wydz[f.id()] = f
    if not sl_wydz:
        return blad('Warstwa WYDZ nie zawiera żadnych poligonów')

    # --- 1. kontrola: wiecej niz jedna karta adr_upul na poligonie -------
    try:
        pkt_adr = _geometrie(adr, wydz.crs())
        pkt_stare = _geometrie(stare, wydz.crs())
    except Exception as e:
        return blad(f'Nie udało się przeliczyć punktów do układu WYDZ: {e}')

    na_poligonie = {}  # {fid WYDZ: [feat adr_upul, ...]}
    for f, g in pkt_adr:
        for w in _poligony(g, si, sl_wydz):
            na_poligonie.setdefault(w, []).append(f)

    wiele = sorted(w for w, pkt in na_poligonie.items()
                   if _liczba_kart(pkt) > 1)
    if wiele:
        SprawdzPolozenieOpisow(iface)._utworz_warstwe_poligonow(
            wydz, sl_wydz, wiele, 'WYDZ_wiele_adr_upul',
            'WYDZ_z_wieloma_kartami.qml')
        wiersze = []
        for w in wiele:
            wf = sl_wydz[w]
            adr_les = adres_lesny(wf)
            punkty = [f'adr_upul {opis_punktu(f)}' for f in na_poligonie[w]]
            wiersze.append(waypointy.wiersz(
                ZRODLO_WP, 'WYDZ_wiele_adr_upul', waypointy.TYP_XY,
                waypointy.klucz_xy(wf.geometry().boundingBox(),
                                   wydz.crs().authid()),
                f'pow. {wf.geometry().area() / 10000:.2f} ha', adr_les,
                obiekt=f'WYDZ {adr_les or "fid " + str(w)}',
                blad=f'Kilka kart adr_upul ({len(punkty)}): | ' +
                ' | '.join(punkty),
                ksztalt=waypointy.ksztalt_wkt(wf.geometry())))
        sc = None
        try:
            sc = _zapisz_waypointy(wydz, wiersze)
        except Exception as e:
            bar.pushWarning('Nawigator', 'Nie udało się zapisać pliku '
                            'waypointów: ' + str(e))
        bar.pushMessage(
            'BŁĄD', 'Wydzielenia z więcej niż jedną kartą adr_upul: '
            f'{len(wiele)} (warstwa WYDZ_wiele_adr_upul) - popraw i uruchom '
            'ponownie. Nic nie usunięto.', Qgis.Critical, 15)
        return sc

    # --- 2. punkty WYDZ_PKT_stare na wydzieleniach z adr_upul -------------
    fidy = []
    for f, g in pkt_stare:
        pol = _poligony(g, si, sl_wydz)
        if len(pol) == 1 and pol[0] in na_poligonie:
            fidy.append(f.id())

    if not fidy:
        bar.pushMessage(
            'OK', 'Żaden punkt WYDZ_PKT_stare nie leży na wydzieleniu '
            'z adr_upul - nic do usunięcia', Qgis.Success, 10)
        return None

    # --- 3. potwierdzenie, kopia, usuniecie -------------------------------
    ile = stare.featureCount()
    tresc = (
        f'Punkty WYDZ_PKT_stare leżące na wydzieleniach z kartą adr_upul: '
        f'{len(fidy)} z {ile}.\n\nWarstwa: {_sciezka(stare)}\n\n'
        'Zostaną one TRWALE USUNIĘTE z pliku warstwy.\n'
        'Przed usunięciem zostanie utworzona kopia warstwy w folderze '
        'Kopie_manipulacyjne.\n\nCzy kontynuować?')
    if len(fidy) == ile:
        tresc = (
            '<b style="color:red">UWAGA! Do usunięcia jest 100% punktów '
            'WYDZ_PKT_stare. Możliwe, że wskazano złą warstwę.</b><br><br>' +
            tresc.replace('\n', '<br>'))
    odp = QMessageBox.question(
        iface.mainWindow(), TYTUL, tresc,
        QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if odp != QMessageBox.Yes:
        return None

    if kopie_manipulacyjne.zrob_kopie_manipulacyjna(
            None, [stare], 'usun_stare_adresy') is None:
        return blad('Nie udało się utworzyć kopii warstwy - nic nie usunięto '
                    '(szczegóły w logu Las-R)')

    if not stare.dataProvider().deleteFeatures(fidy):
        return blad('Usuwanie z WYDZ_PKT_stare nie powiodło się (kopia '
                    'w Kopie_manipulacyjne)')
    for x in lyrs:
        if isinstance(x, QgsVectorLayer) and x.isValid() and \
                _sciezka(x) == _sciezka(stare):
            if x is not stare:
                x.reload()
            x.updateExtents()
            x.triggerRepaint()

    bar.pushMessage(
        'OK', 'Usunięte punkty WYDZ_PKT_stare z wydzieleń z adr_upul: '
        f'{len(fidy)} (kopia w Kopie_manipulacyjne)', Qgis.Success, 10)
    return None
