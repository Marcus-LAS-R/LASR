""" Usuwa z warstw pomiarow terenowych (folder warstwy adr_upul, zwykle
"pomiary" - takze warstwy niewczytane do TOC) obiekty lezace w calosci poza
warstwa OBR (obreby opracowania). adr_upul i OBR brane z TOC po nazwie; przy
wiecej niz jednej pasujacej uzytkownik wybiera wlasciwa. Gdy folder nie jest
folderem pomiarow (nazwa bez "pomiar", np. SHP obiektu), brane sa tylko
warstwy o znanych nazwach pomiarow. Porownanie odbywa sie zawsze w PUWG 1992
(EPSG:2180) - kazda warstwa przeliczana ze swojego wlasnego ukladu, same
warstwy nie sa reprojektowane (kasowane sa tylko obiekty). Obiekt
dotykajacy obrebu i obiekt bez geometrii zostaja. """

import glob
import os

from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry,
    QgsProject, QgsSpatialIndex, QgsVectorDataProvider, QgsVectorLayer,
    QgsWkbTypes,
)
from .przyciski import QMessageBox

from .funkcje import wybierz_warstwe_z_kandydatow
from .shp_polacz_teren import _WARSTWY
from . import kopie_manipulacyjne

TYTUL = 'Usuń pomiary poza obrębami'
_CRS_92 = QgsCoordinateReferenceSystem('EPSG:2180')
_TOLERANCJA = 0.01  # m - zaokraglenia przeliczenia ukladu na granicy
_ZNANE = {x.lower() for x in _WARSTWY} | {'bez_zmian', 'do_usuniecia'}


def _sciezka(lyr):
    return os.path.normcase(os.path.abspath(
        lyr.dataProvider().dataSourceUri().split('|')[0]))


def _geometrie_w_92(lyr):
    """ {fid: QgsGeometry w EPSG:2180} dla wszystkich obiektow warstwy
    (pomija puste geometrie) """
    tr = QgsCoordinateTransform(lyr.crs(), _CRS_92, QgsProject.instance())
    wyn = {}
    for f in lyr.getFeatures():
        g = f.geometry()
        if g is None or g.isEmpty():
            continue
        g = QgsGeometry(g)  # kopia - transform() modyfikuje w miejscu
        g.transform(tr)
        if not g.isGeosValid():
            # na blednej geometrii wynik bywa niepewny
            g = g.makeValid()
            if g.isNull() or g.isEmpty():
                continue
        wyn[f.id()] = g
    return wyn


def pliki_pomiarow(adr_sc, obr_sc=''):
    """ Posortowane sciezki SHP z folderu adr_upul (bez podfolderow i bez
    warstwy OBR); poza folderem pomiarow - tylko znane nazwy. """
    kat = os.path.dirname(adr_sc)
    tylko_znane = 'pomiar' not in os.path.basename(kat).lower()
    wyn = []
    for sc in sorted(glob.glob(os.path.join(glob.escape(kat), '*.shp'))):
        nazwa = os.path.splitext(os.path.basename(sc))[0].lower()
        if os.path.normcase(os.path.abspath(sc)) == obr_sc:
            continue
        if tylko_znane and nazwa not in _ZNANE:
            continue
        wyn.append(sc)
    return wyn


def obiekty_poza(lyr, g_obr, si):
    """ Lista fid obiektow warstwy lezacych w calosci poza obrebami """
    wyn = []
    for fid, g in _geometrie_w_92(lyr).items():
        # distance() = -1 przy bledzie GEOS - obiekt wtedy zostaje
        if not any(g_obr[k].distance(g) <= _TOLERANCJA for k in
                   si.intersects(g.boundingBox().buffered(_TOLERANCJA))):
            wyn.append(fid)
    return wyn


def usun_nadmiarowe_adr_upul(iface):
    bar = iface.messageBar()
    lyrs = list(QgsProject.instance().mapLayers().values())

    def blad(tekst):
        bar.pushMessage('BŁĄD', tekst, Qgis.Critical, 10)
        return False

    adr = wybierz_warstwe_z_kandydatow(
        iface, [x for x in lyrs if x.name().upper() == 'ADR_UPUL'],
        'adr_upul')
    if adr is None:
        return blad('Nie wybrano warstwy adr_upul (brak w TOC?)')

    obr = wybierz_warstwe_z_kandydatow(
        iface, [x for x in lyrs if x.name().upper() == 'OBR'], 'OBR')
    if obr is None:
        return blad('Nie wybrano warstwy OBR (brak w TOC?)')

    # --- walidacja wejscia ---------------------------------------------
    for lyr in (adr, obr):
        if not isinstance(lyr, QgsVectorLayer) or not lyr.isValid():
            return blad(f'Warstwa {lyr.name()} jest niepoprawna')
    if not obr.crs().isValid():
        return blad('Warstwa OBR nie ma zdefiniowanego układu współrzędnych '
                    '- nie mogę przeliczyć do PUWG 1992')
    if obr.geometryType() != QgsWkbTypes.PolygonGeometry:
        return blad('Warstwa OBR musi być warstwą poligonową')
    if obr.subsetString():
        return blad('Warstwa OBR ma włączony filtr - wyłącz go i uruchom '
                    'ponownie')
    if not os.path.isfile(_sciezka(adr)):
        return blad('Warstwa adr_upul nie jest zapisana na dysku')

    try:
        g_obr = _geometrie_w_92(obr)
    except Exception as e:
        return blad(f'Nie udało się przeliczyć OBR do PUWG 1992: {e}')
    if not g_obr:
        return blad('Warstwa OBR nie zawiera żadnych poligonów')
    si = QgsSpatialIndex()
    for fid, g in g_obr.items():
        si.addFeature(fid, g.boundingBox())

    # --- wyszukanie obiektow poza OBR (w EPSG:2180) -----------------------
    w_toc = {}
    for lyr in lyrs:
        if isinstance(lyr, QgsVectorLayer) and lyr.isValid():
            w_toc.setdefault(_sciezka(lyr), []).append(lyr)

    wyniki = []  # (nazwa, warstwa, wszystkie, fidy do usuniecia)
    for sc in pliki_pomiarow(_sciezka(adr), _sciezka(obr)):
        nazwa = os.path.splitext(os.path.basename(sc))[0]
        z_toc = w_toc.get(os.path.normcase(os.path.abspath(sc)), [])
        if any(x.isEditable() for x in z_toc):
            return blad(f'Warstwa {nazwa} jest w trybie edycji - zapisz lub '
                        'porzuć zmiany i uruchom ponownie')
        if any(x.subsetString() for x in z_toc):
            return blad(f'Warstwa {nazwa} ma włączony filtr - wyłącz go '
                        'i uruchom ponownie')
        lyr = z_toc[0] if z_toc else QgsVectorLayer(sc, nazwa, 'ogr')
        if not lyr.isValid():
            return blad(f'Nie można odczytać warstwy {nazwa}')
        wszystkie = lyr.featureCount()
        if wszystkie == 0:
            continue
        if not lyr.isSpatial():
            return blad(f'Warstwa {nazwa} nie ma geometrii')
        if not lyr.crs().isValid():
            return blad(f'Warstwa {nazwa} nie ma zdefiniowanego układu '
                        'współrzędnych - nie mogę przeliczyć do PUWG 1992')
        if not (lyr.dataProvider().capabilities() &
                QgsVectorDataProvider.DeleteFeatures):
            return blad(f'Warstwa {nazwa} nie pozwala na usuwanie obiektów')
        try:
            fidy = obiekty_poza(lyr, g_obr, si)
        except Exception as e:
            return blad(f'Nie udało się przeliczyć warstwy {nazwa} do PUWG '
                        f'1992: {e}')
        wyniki.append((nazwa, lyr, wszystkie, fidy))

    do_usun = [w for w in wyniki if w[3]]
    if not do_usun:
        bar.pushMessage(
            'OK', 'Żaden obiekt z pomiarów nie leży poza warstwą OBR - '
            'nic do usunięcia', Qgis.Success, 10)
        return True

    # --- potwierdzenie ----------------------------------------------------
    lista = '\n'.join(
        f'{nazwa}: {len(fidy)} z {ile}' +
        (' - WSZYSTKIE!' if len(fidy) == ile else '')
        for nazwa, _lyr, ile, fidy in wyniki)
    tresc = (
        'Obiekty pomiarów leżące w całości poza warstwą OBR:\n\n' + lista +
        '\n\nFolder: ' + os.path.dirname(
            adr.dataProvider().dataSourceUri().split('|')[0]) +
        '\n\nZostaną one TRWALE USUNIĘTE z plików warstw.\n'
        'Przed usunięciem zostanie utworzona kopia warstw w folderze '
        'Kopie_manipulacyjne.\n\nCzy kontynuować?'
    )
    if any(len(w[3]) == w[2] for w in do_usun):
        tresc = (
            'UWAGA! Są warstwy, w których poza OBR leży 100% obiektów. '
            'Możliwe, że wskazano złą warstwę OBR albo warstwy mają źle '
            'zdefiniowane układy współrzędnych.\n\n' + tresc)

    odp = QMessageBox.question(
        iface.mainWindow(), TYTUL, tresc,
        QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if odp != QMessageBox.Yes:
        return False

    # --- kopia i usuniecie ------------------------------------------------
    if kopie_manipulacyjne.zrob_kopie_manipulacyjna(
            None, [w[1] for w in do_usun],
            'usun_pomiary_poza_obrebami') is None:
        return blad('Nie udało się utworzyć kopii warstw - nic nie usunięto '
                    '(szczegóły w logu Las-R)')

    usunieto, bledy = 0, []
    for nazwa, lyr, _ile, fidy in do_usun:
        if lyr.dataProvider().deleteFeatures(fidy):
            usunieto += len(fidy)
        else:
            bledy.append(nazwa)
        for x in w_toc.get(_sciezka(lyr), []):
            if x is not lyr:
                x.reload()
            x.updateExtents()
            x.triggerRepaint()

    if bledy:
        return blad('Usuwanie nie powiodło się w warstwach: ' +
                    ', '.join(bledy) + f' (z pozostałych usunięto {usunieto} '
                    'ob., kopia w Kopie_manipulacyjne)')
    bar.pushMessage(
        'OK', f'Usunięto obiekty pomiarów poza OBR: {usunieto} '
        '(kopia w Kopie_manipulacyjne)', Qgis.Success, 10)
    return True
