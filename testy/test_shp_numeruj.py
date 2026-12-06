# -*- coding: utf-8 -*-
"""Zanumeruj oddziały: wybór warstwy (domyślnie dokładnie ODDZ).
    python-qgis-ltr.bat testy/test_shp_numeruj.py   (z katalogu wtyczki)"""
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

from qgis.core import QgsApplication, QgsProject, QgsVectorLayer  # noqa: E402

app = QgsApplication([], False)
app.initQgis()

from lasr.skrypty.shp_numeruj import _warstwa_oddz  # noqa: E402


class Iface:
    def __init__(self, akt=None):
        self.akt = akt

    def activeLayer(self):
        return self.akt


def warstwa(nazwa):
    return QgsVectorLayer(
        'Polygon?field=MUNICIP:string&field=COMMUNITY:string'
        '&field=ODDZ:string', nazwa, 'memory')


class TestWarstwaOddz(unittest.TestCase):
    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()

    def test_oddz_mimo_aktywnej_wydz(self):
        oddz, wydz = warstwa('ODDZ'), warstwa('WYDZ')
        QgsProject.instance().addMapLayers([oddz, wydz])
        lyr, blad = _warstwa_oddz(Iface(wydz))
        self.assertIsNone(blad)
        self.assertEqual(lyr.id(), oddz.id())

    def test_nazwa_dokladnie_oddz(self):
        inna, wydz = warstwa('ODDZ_stare'), warstwa('WYDZ')
        QgsProject.instance().addMapLayers([inna, wydz])
        lyr, blad = _warstwa_oddz(Iface(wydz))
        self.assertIsNone(blad)
        self.assertEqual(lyr.id(), wydz.id())  # bez ODDZ - aktywna

    def test_kilka_oddz_aktywna(self):
        a, b = warstwa('ODDZ'), warstwa('ODDZ')
        QgsProject.instance().addMapLayers([a, b])
        self.assertEqual(_warstwa_oddz(Iface(b))[0].id(), b.id())

    def test_kilka_oddz_bez_wskazania(self):
        a, b = warstwa('ODDZ'), warstwa('ODDZ')
        QgsProject.instance().addMapLayers([a, b])
        lyr, blad = _warstwa_oddz(Iface(None))
        self.assertIsNone(lyr)
        self.assertIn('zaznacz', blad)


if __name__ == '__main__':
    unittest.main(verbosity=2, exit=False)
    app.exitQgis()
