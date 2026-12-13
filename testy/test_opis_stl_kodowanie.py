# -*- coding: utf-8 -*-
"""STL z WYDZ_POL_stare: złe kodowanie warstwy w projekcie przy dobrym .cpg
jest poprawiane na miejscu; brak .cpg -> osobna instancja i dawny komunikat.
    python-qgis-ltr.bat testy/test_opis_stl_kodowanie.py   (z katalogu wtyczki)"""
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
    QgsApplication, QgsCoordinateTransformContext, QgsFeature, QgsGeometry,
    QgsVectorFileWriter, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()

from lasr.skrypty import opis_stl  # noqa: E402

_STL = ['BMŚW', 'LŁ', 'BMWYŻŚW']


def _zapisz_shp(cpg=True):
    """WYDZ_POL_stare.shp w UTF-8 (z .cpg albo bez)."""
    mem = QgsVectorLayer('Polygon?crs=epsg:2180&field=STL:string(20)',
                         'm', 'memory')
    feats = []
    for i, stl in enumerate(_STL):
        f = QgsFeature(mem.fields())
        f.setGeometry(QgsGeometry.fromWkt(
            f'Polygon(({i * 20} 0, {i * 20 + 10} 0, {i * 20 + 10} 10, '
            f'{i * 20} 10, {i * 20} 0))'))
        f['STL'] = stl
        feats.append(f)
    mem.dataProvider().addFeatures(feats)
    sc = os.path.join(tempfile.mkdtemp(), 'WYDZ_POL_stare.shp')
    opcje = QgsVectorFileWriter.SaveVectorOptions()
    opcje.driverName = 'ESRI Shapefile'
    opcje.fileEncoding = 'UTF-8'
    QgsVectorFileWriter.writeAsVectorFormatV3(
        mem, sc, QgsCoordinateTransformContext(), opcje)
    if not cpg:
        os.remove(sc[:-4] + '.cpg')
    return sc


def _stl(lyr):
    return sorted(f['STL'] for f in lyr.getFeatures())


class TestKodowanie(unittest.TestCase):
    def test_norm(self):
        n = opis_stl._norm_kodowanie
        self.assertEqual(n('windows-1250'), n('1250'))
        self.assertEqual(n('ANSI 1250'), n('CP1250'))
        self.assertEqual(n('utf-8'), n('UTF8'))
        self.assertNotEqual(n('UTF-8'), n('windows-1250'))

    def test_dobry_cpg_zle_ustawienie_warstwy(self):
        lyr = QgsVectorLayer(_zapisz_shp(), 'WYDZ_POL_stare', 'ogr')
        lyr.setProviderEncoding('windows-1250')
        self.assertNotEqual(_stl(lyr), sorted(_STL))
        odczyt, kom = opis_stl.warstwa_do_odczytu(lyr)
        self.assertIs(odczyt, lyr)
        self.assertEqual(_stl(lyr), sorted(_STL))
        self.assertIn('Zapisz projekt', kom)
        self.assertNotIn('.cpg warstwy', kom)

    def test_dobry_cpg_warstwa_w_edycji(self):
        lyr = QgsVectorLayer(_zapisz_shp(), 'WYDZ_POL_stare', 'ogr')
        lyr.setProviderEncoding('windows-1250')
        lyr.startEditing()
        odczyt, kom = opis_stl.warstwa_do_odczytu(lyr)
        lyr.rollBack()
        self.assertIsNot(odczyt, lyr)
        self.assertEqual(_stl(odczyt), sorted(_STL))
        self.assertIn('Kodowanie danych', kom)

    def test_brak_cpg(self):
        lyr = QgsVectorLayer(_zapisz_shp(cpg=False), 'WYDZ_POL_stare', 'ogr')
        lyr.setProviderEncoding('windows-1250')
        odczyt, kom = opis_stl.warstwa_do_odczytu(lyr)
        self.assertIsNot(odczyt, lyr)
        self.assertEqual(_stl(odczyt), sorted(_STL))
        self.assertIn('Popraw .cpg', kom)

    def test_czysta_warstwa_bez_komunikatu(self):
        lyr = QgsVectorLayer(_zapisz_shp(), 'WYDZ_POL_stare', 'ogr')
        odczyt, kom = opis_stl.warstwa_do_odczytu(lyr)
        self.assertIs(odczyt, lyr)
        self.assertEqual(kom, '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
