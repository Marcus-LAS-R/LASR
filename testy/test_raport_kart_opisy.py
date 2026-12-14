# -*- coding: utf-8 -*-
"""Stwórz raport kart do klepania: klony z odcinków opis_klon trafiają do
KLON_po_klepaniu.txt, notatki z opis_notatki do raportu i NOTATKI_zmiany.txt.
    python-qgis-ltr.bat testy/test_raport_kart_opisy.py   (z katalogu wtyczki)"""
import os
import shutil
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
    QgsApplication, QgsFeature, QgsField, QgsGeometry, QgsPointXY,
    QgsProject, QgsVectorLayer)
from PyQt5.QtCore import QVariant  # noqa: E402

app = QgsApplication([], False)
app.initQgis()

import openpyxl  # noqa: E402

from lasr.skrypty import shp_sprawdz_ciecie as m  # noqa: E402


def _adr(wydz):
    return 'K010650002-101   -{:<3}-00'.format(wydz)


A, B, C, D, E = (_adr(x) for x in ('a', 'b', 'c', 'd', 'e'))


class _Bar:
    def __init__(self):
        self.komunikaty = []

    def __getattr__(self, nazwa):
        return lambda *a, **k: self.komunikaty.append((nazwa,) + a)


class _Iface:
    def __init__(self):
        self.bar = _Bar()

    def messageBar(self):
        return self.bar


class _Baza:
    def __init__(self, sc):
        pass

    def polacz(self):
        return True

    def pobierz_naglowek(self):
        # x[3] nazwa obrębu, x[4]+x[5] kod obrębu (ADR_LES[3:10])
        return [(None, None, None, 'Obręb', '065', '0002')]

    def zamknij(self):
        pass


def _kwadrat(x):
    return QgsGeometry.fromWkt(
        f'Polygon(({x} 0, {x + 10} 0, {x + 10} 10, {x} 10, {x} 0))')


def _pkt(x, y=5):
    return QgsGeometry.fromPointXY(QgsPointXY(x, y))


class TestRaportKartOpisy(unittest.TestCase):
    def setUp(self):
        self.kat = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.kat, 'SHP'))
        open(os.path.join(self.kat, 'baza.mdb'), 'w').close()
        QgsProject.instance().clear()

        wydz = QgsVectorLayer('MultiPolygon?crs=epsg:2180', 'WYDZ', 'memory')
        wydz.dataProvider().addAttributes([
            QgsField('ADR_LES', QVariant.String), QgsField('ID', QVariant.Int)])
        wydz.updateFields()
        for i, adr in enumerate((A, B, C, D, E)):
            f = QgsFeature(wydz.fields())
            f.setGeometry(_kwadrat(i * 10))
            f['ADR_LES'] = adr
            wydz.dataProvider().addFeatures([f])
        for f in wydz.getFeatures():
            wydz.dataProvider().changeAttributeValues({f.id(): {1: f.id()}})

        karty = QgsVectorLayer('Point?crs=epsg:2180', 'karty', 'memory')
        karty.dataProvider().addAttributes([
            QgsField('ODDZ', QVariant.String), QgsField('WYDZ', QVariant.String)])
        karty.updateFields()
        # A, B, D - ta sama karta SS-1; E - SS-2; C bez karty
        for x, (oddz, wydz_nr) in ((5, ('SS', '1')), (15, ('SS', '1')),
                                   (35, ('SS', '1')), (45, ('SS', '2'))):
            f = QgsFeature(karty.fields())
            f.setGeometry(_pkt(x))
            f['ODDZ'], f['WYDZ'] = oddz, wydz_nr
            karty.dataProvider().addFeatures([f])

        klon = QgsVectorLayer('LineString?crs=epsg:2180', 'opis_klon',
                              'memory')
        klon.dataProvider().addAttributes([
            QgsField('ADR_Z', QVariant.String),
            QgsField('ADR_DO', QVariant.String)])
        klon.updateFields()
        for x1, x2 in ((5, 25), (45, 35)):  # A -> C, E -> D
            f = QgsFeature(klon.fields())
            f.setGeometry(QgsGeometry.fromPolylineXY(
                [QgsPointXY(x1, 5), QgsPointXY(x2, 5)]))
            klon.dataProvider().addFeatures([f])

        notatki = QgsVectorLayer('Point?crs=epsg:2180', 'opis_notatki',
                                 'memory')
        notatki.dataProvider().addAttributes(
            [QgsField('NOTATKA', QVariant.String)])
        notatki.updateFields()
        for x, tekst in ((25, 'brak PNSW'), (5, 'Os, Brz')):
            f = QgsFeature(notatki.fields())
            f.setGeometry(_pkt(x, 7))
            f['NOTATKA'] = tekst
            notatki.dataProvider().addFeatures([f])

        QgsProject.instance().addMapLayers([wydz, karty, klon, notatki])
        self.warstwy = (wydz, karty, klon, notatki)

        m.Baza = _Baza
        m.QFileDialog = type('FD', (), {
            '__call__': lambda s: s,
            'getExistingDirectory': lambda s, *a: self.kat})

        self.sp = m.SprawdzCiecie(_Iface())
        self.sp.wydz, self.sp.akt = wydz, karty
        self.sp.kat = os.path.join(self.kat, 'SHP')

    def tearDown(self):
        QgsProject.instance().clear()
        shutil.rmtree(self.kat, ignore_errors=True)

    def _uruchom(self):
        self.assertTrue(self.sp.zbuduj_strukture())
        self.sp.przetworz()
        self.sp.raport_spis_kart()

    def test_klony_z_opis_klon_i_notatki(self):
        self._uruchom()
        with open(os.path.join(self.kat, 'KLON_po_klepaniu.txt'),
                  encoding='utf-8') as f:
            linie = sorted(x.rstrip('\n').split('\t') for x in f)
        self.assertEqual(linie, sorted([
            [A, B, 'SS-1'], [A, C, 'opis_klon'], [E, D, 'opis_klon']]))

        with open(os.path.join(self.kat, 'NOTATKI_zmiany.txt'),
                  encoding='utf-8') as f:
            self.assertEqual(sorted(x.rstrip('\n') for x in f),
                             sorted([f'{C}\tbrak PNSW', f'{A}\tOs, Brz']))

        wb = openpyxl.load_workbook(
            os.path.join(self.kat, 'raport_nr_robocze.xlsx'))
        ws = wb['Raport kart']
        nagl = [c.value for c in ws[1]]
        wiersze = {r[nagl.index('ADR_LES')]: r
                   for r in ws.iter_rows(min_row=2, values_only=True)}
        # A: klon z karty (B) + opis_klon (C); D z karty pominięty
        self.assertEqual(wiersze[A][nagl.index('ILE_KLONOW')], 2)
        self.assertEqual(wiersze[E][nagl.index('ILE_KLONOW')], 1)
        self.assertEqual(wiersze[A][nagl.index('NOTATKI')], 'Os, Brz')
        self.assertEqual(wiersze[C][nagl.index('NOTATKI')], 'brak PNSW')
        self.assertNotIn(D, wiersze)

        # odcinki dostały adresy jak w "Utwórz raporty KLON i NOTATKI"
        klon = self.warstwy[2]
        self.assertEqual(sorted((f['ADR_Z'], f['ADR_DO'])
                                for f in klon.getFeatures()),
                         sorted([(A, C), (E, D)]))
        ostrz = [k for k in self.sp.iface.bar.komunikaty
                 if k[0] == 'pushWarning']
        self.assertEqual(len(ostrz), 1)  # D: klon z karty pominięty

    def test_odcinek_poza_wydz_przerywa_raport(self):
        klon = self.warstwy[2]
        f = QgsFeature(klon.fields())
        f.setGeometry(QgsGeometry.fromPolylineXY(
            [QgsPointXY(5, 5), QgsPointXY(500, 5)]))
        klon.dataProvider().addFeatures([f])
        self._uruchom()
        self.assertFalse(os.path.exists(
            os.path.join(self.kat, 'raport_nr_robocze.xlsx')))
        self.assertTrue(any(k[0] == 'pushCritical'
                            for k in self.sp.iface.bar.komunikaty))

    def test_bez_warstw_opisu_jak_dotad(self):
        QgsProject.instance().removeMapLayers(
            [self.warstwy[2].id(), self.warstwy[3].id()])
        self.warstwy = self.warstwy[:2] + (None, None)
        self._uruchom()
        with open(os.path.join(self.kat, 'KLON_po_klepaniu.txt'),
                  encoding='utf-8') as f:
            linie = sorted(x.rstrip('\n').split('\t') for x in f)
        self.assertEqual(linie, sorted([[A, B, 'SS-1'], [A, D, 'SS-1']]))
        self.assertFalse(os.path.exists(
            os.path.join(self.kat, 'NOTATKI_zmiany.txt')))


class TestDolaczKlonyOpisu(unittest.TestCase):
    def test_rozne_bazy_pominiete(self):
        inny = 'K010650003-101   -a  -00'
        klony, ostrz = m.dolacz_klony_opisu(
            [(A, inny)], [], {}, {'0650002': 'b1', '0650003': 'b2'})
        self.assertEqual(klony, [])
        self.assertEqual(len(ostrz), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
