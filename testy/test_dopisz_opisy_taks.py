# -*- coding: utf-8 -*-
"""Dopisz generyczne OT: kilka punktów LZ-Ł na jednym (połączonym)
wydzieleniu Lz to nie dublet.
    python-qgis-ltr.bat testy/test_dopisz_opisy_taks.py   (z katalogu wtyczki)"""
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

from qgis.core import (  # noqa: E402
    QgsApplication, QgsFeature, QgsGeometry, QgsProject, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()

from lasr.skrypty.baza_dopisz_opisy_taks import waliduj_geometrie  # noqa: E402

# Lz z dwóch części (połączone poligony) + zwykłe wydzielenie
_LZ = ('MultiPolygon(((0 0, 10 0, 10 10, 0 10, 0 0)),'
       '((20 0, 30 0, 30 10, 20 10, 20 0)))')
_A = 'MultiPolygon(((40 0, 50 0, 50 10, 40 10, 40 0)))'


def _wydz():
    lyr = QgsVectorLayer('MultiPolygon?crs=epsg:2180&field=ADR_LES:string'
                         '&field=WYDZ:string', 'WYDZ', 'memory')
    fs = []
    for wkt, adr, wydz in ((_LZ, 'ADR-LZ', 'Lz'), (_A, 'ADR-A', 'a')):
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromWkt(wkt))
        f['ADR_LES'] = adr
        f['WYDZ'] = wydz
        fs.append(f)
    lyr.dataProvider().addFeatures(fs)
    return lyr


def _pkt(punkty):
    lyr = QgsVectorLayer('Point?crs=epsg:2180&field=GRUPA:string',
                         'opis_pkt', 'memory')
    fs = []
    for x, y, grupa in punkty:
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromWkt(f'Point({x} {y})'))
        f['GRUPA'] = grupa
        fs.append(f)
    lyr.dataProvider().addFeatures(fs)
    return lyr


class TestDubletyLz(unittest.TestCase):
    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()

    def test_kilka_lz_na_polaczonym_lz_to_jeden_wpis(self):
        w = waliduj_geometrie(
            _pkt([(5, 5, 'LZ-Ł'), (25, 5, 'LZ-Ł'), (45, 5, 'ZRĄB')]), _wydz())
        self.assertTrue(w['ok'], w.get('komunikat'))
        adresy = sorted(p[0] for p in w['pary'])
        self.assertEqual(adresy, ['ADR-A', 'ADR-LZ'])

    def test_lz_z_inna_grupa_to_dublet(self):
        w = waliduj_geometrie(
            _pkt([(5, 5, 'LZ-Ł'), (25, 5, 'ZRĄB')]), _wydz())
        self.assertFalse(w['ok'])

    def test_dwa_inne_punkty_to_dublet(self):
        w = waliduj_geometrie(
            _pkt([(41, 5, 'ZRĄB'), (45, 5, 'ZRĄB')]), _wydz())
        self.assertFalse(w['ok'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
