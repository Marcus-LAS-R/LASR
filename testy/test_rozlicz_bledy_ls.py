# -*- coding: utf-8 -*-
"""Rozlicz powierzchnie: błędy rozliczenia Ls z dopiskiem, czego brakuje
(Brak DZKAT i Ls / Brak Ls / Brak DZKAT).
    python-qgis-ltr.bat testy/test_rozlicz_bledy_ls.py   (z katalogu wtyczki)"""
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

from lasr.skrypty.baza_rozlicz_pow_wydz import SprawdzRozliczenie  # noqa: E402

BLEDY = [['12010650002.1151.LsIV', 0, 0.05],
         ['12010650002.574/2.LsIV', 0, 0.03],
         ['12010650002.80.LsV', 0, 0.2],
         ['12010650002.90.LsV', 0.1, 0.2]]
BRAKI_LS = {'12010650002.1151.LSIV', '12010650002.80.LSV'}
BRAKI_DZKAT = {'12010650002.1151', '12010650002.574/2'}


class TestOpisBledowLs(unittest.TestCase):
    def test_dopiski(self):
        linie = SprawdzRozliczenie.opis_bledow_ls(
            BLEDY, ' ', BRAKI_LS, BRAKI_DZKAT).split('\n')
        self.assertEqual([x.split('\t')[1] if '\t' in x else ''
                          for x in linie],
                         ['Brak DZKAT i Ls', 'Brak DZKAT', 'Brak Ls', ''])

    def test_brak_raportow(self):
        linie = SprawdzRozliczenie.opis_bledow_ls(BLEDY, ' ', None, None).split('\n')
        self.assertEqual(linie[:2], ['brak raportu Ls', 'brak raportu DZKAT'])
        self.assertTrue(all('\t' not in x for x in linie))


if __name__ == '__main__':
    unittest.main(verbosity=2)
