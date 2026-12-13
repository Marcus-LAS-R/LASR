# -*- coding: utf-8 -*-
"""Przygotuj cięcie st. UPUL: WYDZ_PKT_stare ma punkt także dla wydzielenia
z nieprawidłową geometrią (samoprzecięcie pierścienia).
    python-qgis-ltr.bat testy/test_przyg_ciecie_st_upul.py   (z katalogu wtyczki)"""
import os
import sys
import tempfile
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
    QgsApplication, QgsFeature, QgsGeometry, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()

# kasowniki.py (import modułu) potrzebuje processing z wtyczek QGIS-a
sys.path.append(os.path.join(QgsApplication.prefixPath(), 'python', 'plugins'))

from lasr.skrypty import shp_przygCiecieStUPUL as m  # noqa: E402


class _Bar:
    def __init__(self):
        self.komunikaty = []

    def pushMessage(self, *a):
        self.komunikaty.append(a)


class _Iface:
    def __init__(self):
        self.bar = _Bar()

    def messageBar(self):
        return self.bar


# samoprzecięcie ("kokardka") - native:pointonsurface pomijał takie obiekty
_KOKARDKA = 'Polygon((0 0, 10 10, 10 0, 0 10, 0 0))'
_KWADRAT = 'Polygon((20 0, 30 0, 30 10, 20 10, 20 0))'


def _warstwa_pol(wkt_adr):
    lyr = QgsVectorLayer('MultiPolygon?crs=epsg:2180', 'pol', 'memory')
    lyr.dataProvider().addAttributes(m._KOLUMNY_POL)
    lyr.updateFields()
    feats = []
    for wkt, adr in wkt_adr:
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromWkt(wkt) if wkt else QgsGeometry())
        f['ADR_LES'] = adr
        feats.append(f)
    lyr.dataProvider().addFeatures(feats)
    return lyr


class TestBudujPkt(unittest.TestCase):
    def _buduj(self, wkt_adr):
        obj = m.PrzygotujCiecieStUPUL.__new__(m.PrzygotujCiecieStUPUL)
        obj.iface = _Iface()
        pol = _warstwa_pol(wkt_adr)
        kat = tempfile.mkdtemp()
        sc = os.path.join(kat, 'WYDZ_PKT_stare.shp')
        obj._buduj_pkt(pol, sc)
        pkt = QgsVectorLayer(sc, 'pkt', 'ogr')
        geom = {f['ADR_LES']: f.geometry() for f in pol.getFeatures()}
        return obj, geom, list(pkt.getFeatures())

    def test_punkt_dla_nieprawidlowej_geometrii(self):
        _, geom, pkt = self._buduj([(_KOKARDKA, 'A'), (_KWADRAT, 'B')])
        self.assertEqual(sorted(f['ADR_LES'] for f in pkt), ['A', 'B'])
        for f in pkt:
            g = geom[f['ADR_LES']]
            if not g.isGeosValid():
                g = g.makeValid()
            self.assertTrue(g.intersects(f.geometry()), f['ADR_LES'])

    def test_pusta_geometria_zgloszona(self):
        obj, _, pkt = self._buduj([(_KWADRAT, 'B'), (None, 'C')])
        self.assertEqual([f['ADR_LES'] for f in pkt], ['B'])
        self.assertEqual(len(obj.iface.bar.komunikaty), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
