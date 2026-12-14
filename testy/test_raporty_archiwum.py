# -*- coding: utf-8 -*-
"""Raporty rozliczenia/zabiegów/naprawy F_STOREY_SPECIES w Raporty obok
bazy - archiwizacja starszych (raporty.archiwizuj_starsze).
    python-qgis-ltr.bat testy/test_raporty_archiwum.py   (z katalogu wtyczki)"""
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

from lasr.skrypty import raporty  # noqa: E402


def _plik(katalog, nazwa, kiedy):
    os.makedirs(katalog, exist_ok=True)
    sc = os.path.join(katalog, nazwa)
    open(sc, 'w').close()
    os.utime(sc, (kiedy, kiedy))
    return sc


class TestArchiwum(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.baza = self.tmp.name
        self.rap = os.path.join(self.baza, 'Raporty')
        self.arch = os.path.join(self.rap, 'Archiwum')

    def tearDown(self):
        self.tmp.cleanup()

    def test_nowy_w_raporty_archiwizuje_tez_spod_bazy(self):
        _plik(self.baza, 'raport_rozliczPow_a.txt', 1000)
        _plik(self.rap, 'raport_spr_rozliczPow_b.txt', 2000)
        _plik(self.baza, 'raport_zabiegi_x.txt', 1000)  # inna rodzina
        nowy = _plik(self.rap, 'raport_rozliczPow_c.txt', 3000)
        self.assertEqual(raporty.archiwizuj_starsze(nowy, 'ROZLICZENIE'), [])
        self.assertEqual(sorted(os.listdir(self.arch)),
                         ['raport_rozliczPow_a.txt',
                          'raport_spr_rozliczPow_b.txt'])
        self.assertTrue(os.path.isfile(nowy))
        self.assertTrue(os.path.isfile(
            os.path.join(self.baza, 'raport_zabiegi_x.txt')))
        self.assertFalse(os.path.isdir(os.path.join(self.rap, 'Raporty')))

    def test_naprawa_f_storey_species(self):
        _plik(self.baza, 'raport_naprawa_FStoreySpecies_a.txt', 1000)
        nowy = _plik(self.rap, 'raport_naprawa_FStoreySpecies_b.txt', 2000)
        raporty.archiwizuj_starsze(nowy, 'F_STOREY_SPECIES')
        self.assertEqual(os.listdir(self.arch),
                         ['raport_naprawa_FStoreySpecies_a.txt'])

    def test_raport_obok_bazy_jak_dotad(self):
        _plik(self.baza, 'ls_raport_a.txt', 1000)
        nowy = _plik(self.baza, 'ls_kontrola_b.txt', 2000)
        raporty.archiwizuj_starsze(nowy, 'LS')
        self.assertEqual(os.listdir(self.arch), ['ls_raport_a.txt'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
