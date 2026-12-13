# -*- coding: utf-8 -*-
"""Sprawdź cięcie starych WYDZ: WYDZ_PKT_stare na poligonie z adr_upul nie
liczy się do WYDZ_wiele_opisow.
    python-qgis-ltr.bat testy/test_sprawdz_polozenie_opisow.py   (z katalogu wtyczki)"""
import os
import sys
import types
import unittest
import warnings

warnings.simplefilter('ignore', DeprecationWarning)
sys.dont_write_bytecode = True

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_pkg = types.ModuleType('lasr')
_pkg.__path__ = [KATALOG]
sys.modules['lasr'] = _pkg

from qgis.core import QgsApplication  # noqa: E402

app = QgsApplication([], False)
app.initQgis()

from qgis.core import (  # noqa: E402
    QgsFeature, QgsGeometry, QgsSpatialIndex, QgsVectorLayer)
from lasr.skrypty.shp_sprawdz_polozenie_opisow import (  # noqa: E402
    SprawdzPolozenieOpisow, _liczba_adresow, _pomin_warstwe)


def _karty(*numery):
    """Obiekty adr_upul (pola jak z QField: oddz tekst, wydz liczba)."""
    lyr = QgsVectorLayer('Point?crs=epsg:2180&field=oddz:string'
                         '&field=wydz:integer', 'adr_upul', 'memory')
    fs = []
    for oddz, wydz in numery:
        f = QgsFeature(lyr.fields())
        f['oddz'] = oddz
        f['wydz'] = wydz
        fs.append(f)
    lyr.dataProvider().addFeatures(fs)
    return list(lyr.getFeatures())


class TestLiczbaAdresow(unittest.TestCase):
    def test_ten_sam_numer_to_jeden_adres(self):
        self.assertEqual(
            _liczba_adresow('adr_upul', _karty(('T', 1), ('T', 1))), 1)
        self.assertEqual(_liczba_adresow(
            'adr_upul', _karty(('T', 1), ('T', 1), ('T', 1))), 1)

    def test_rozne_numery_liczone(self):
        self.assertEqual(
            _liczba_adresow('adr_upul', _karty(('T', 1), ('T', 2))), 2)
        self.assertEqual(
            _liczba_adresow('adr_upul', _karty(('T', 1), ('J', 1))), 2)

    def test_bez_numeru_osobno(self):
        self.assertEqual(
            _liczba_adresow('adr_upul', _karty((None, None), (None, None))),
            2)

    def test_inne_warstwy_punkt_po_punkcie(self):
        self.assertEqual(
            _liczba_adresow('WYDZ_PKT_stare', _karty(('T', 1), ('T', 1))), 2)


class TestDoceloweKlon(unittest.TestCase):
    def test_koniec_linii_wyznacza_docelowe(self):
        wydz = QgsVectorLayer('Polygon?crs=epsg:2180', 'WYDZ', 'memory')
        fs = []
        for x in (0, 20, 40):
            f = QgsFeature()
            f.setGeometry(QgsGeometry.fromWkt(
                f'Polygon(({x} 0, {x + 10} 0, {x + 10} 10, {x} 10, {x} 0))'))
            fs.append(f)
        wydz.dataProvider().addFeatures(fs)
        si = QgsSpatialIndex()
        sl = {}
        for f in wydz.getFeatures():
            si.insertFeature(f)
            sl[f.id()] = f
        klon = QgsVectorLayer('LineString?crs=epsg:2180', 'opis_klon',
                              'memory')
        k = QgsFeature()
        # źródło w pierwszym poligonie, cel w trzecim, środek bez znaczenia
        k.setGeometry(QgsGeometry.fromWkt('LineString(5 5, 25 5, 45 5)'))
        klon.dataProvider().addFeatures([k])
        obj = SprawdzPolozenieOpisow(None)
        docelowe = obj._docelowe_klon(klon, si, sl)
        trzeci = [fid for fid, f in sl.items()
                  if f.geometry().boundingBox().xMinimum() == 40]
        self.assertEqual(docelowe, set(trzeci))


class TestPominWarstwe(unittest.TestCase):
    def test_stare_pod_adr_upul_pomijane(self):
        per = {'WYDZ_PKT_stare': {1: ['s']}, 'adr_upul': {1: ['a']}}
        self.assertTrue(_pomin_warstwe('WYDZ_PKT_stare', per, 1))
        self.assertFalse(_pomin_warstwe('adr_upul', per, 1))

    def test_kilka_starych_pod_adr_upul_liczone(self):
        per = {'WYDZ_PKT_stare': {1: ['s1', 's2']}, 'adr_upul': {1: ['a']}}
        self.assertFalse(_pomin_warstwe('WYDZ_PKT_stare', per, 1))

    def test_bez_adr_upul_liczone(self):
        per = {'WYDZ_PKT_stare': {1: ['s'], 2: ['s']}, 'adr_upul': {2: ['a']}}
        self.assertFalse(_pomin_warstwe('WYDZ_PKT_stare', per, 1))

    def test_brak_warstwy_adr_upul(self):
        per = {'WYDZ_PKT_stare': {1: ['s']}}
        self.assertFalse(_pomin_warstwe('WYDZ_PKT_stare', per, 1))

    def test_inne_warstwy_bez_zmian(self):
        per = {'opis_pkt': {1: ['o']}, 'adr_upul': {1: ['a']}}
        self.assertFalse(_pomin_warstwe('opis_pkt', per, 1))


if __name__ == '__main__':
    unittest.main(verbosity=2)
