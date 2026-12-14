# -*- coding: utf-8 -*-
"""Dopisz/sprawdź zabiegi - zdania generatora w Informacjach różnych
(zabiegi/wygeneruj.py, zabiegi/wpisz.py). Bez QGIS-a:
    py testy/test_zabiegi_uwagi.py   (z katalogu wtyczki)"""
import importlib.util
import os
import sqlite3
import unittest

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _modul(nazwa, plik):
    spec = importlib.util.spec_from_file_location(nazwa, plik)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


wyg = _modul('wygeneruj', os.path.join(KATALOG, 'skrypty', 'zabiegi',
                                       'wygeneruj.py'))
wpi = _modul('wpisz', os.path.join(KATALOG, 'skrypty', 'zabiegi',
                                   'wpisz.py'))

# słownik zdań jak w baza_zabiegi_sl (fragment)
UW_SL = {
    'uszk': {'c': ' D-stan do przebudowy ze wzg. na uszkodzenia.',
             's': ' Dstan do przeb. ze wzg. na uszk.', 'r': 'r'},
    'przebud': {'c': ' D-stan przeznaczony do przebudowy,',
                's': ' D-stan do przebud.,', 'r': 'r'},
    'nastepstwo': {'c': ' Dz. ewid. traktować jako dz. zrębowe. Stosować '
                        'następstwa cięć, pojedynczy zrąb na pow. mniejszej '
                        'niż 4 ha.',
                   's': ' Dz. ewid. traktować jako dz. zrębowe. Stosować '
                        'następstwa cięć, pojedynczy zrąb na pow. mniejszej '
                        'niż 4 ha.', 'r': 'r'},
    'reb_zup': {'c': ' Dz. ewid. traktować jak dz. zręb.',
                's': ' Dz. ewid. traktować jak dz. zręb.', 'r': 'r'},
}


class Wydz(wyg.Generuj, wpi.Wpisz):
    def __init__(self, uwagi):
        self.uw_sl = UW_SL
        self.uwagi = self.uwagi_org = uwagi
        self.uwagi_typy = set()
        self.uw_raport, self.uw_baza = [], []


class TestZdania(unittest.TestCase):
    def test_reczna_poprawka_nie_dubluje(self):
        w = Wydz('Opis. d-stan  PRZEZNACZONY do przebudowy,')
        w.wygeneruj_uwagi_do_dopisania('przebud')
        self.assertEqual(w.uwagi, 'Opis. d-stan  PRZEZNACZONY do przebudowy,')
        self.assertEqual(w.uwagi_typy, {'przebud'})

    def test_dopisuje_brakujace(self):
        w = Wydz('Opis.')
        w.wygeneruj_uwagi_do_dopisania('przebud')
        self.assertEqual(w.uwagi, 'Opis. D-stan przeznaczony do przebudowy,')

    def test_krotka_nie_lapie_innego_zdania(self):
        # "D-stan do przebud.," to nie "D-stan do przebudowy ze wzg..."
        self.assertFalse(wyg.ma_zdanie(UW_SL['uszk']['c'],
                                       UW_SL['przebud']['s']))
        self.assertFalse(wyg.ma_zdanie(UW_SL['nastepstwo']['c'],
                                       UW_SL['reb_zup']['c']))

    def test_usuwa_nieaktualne_zostawia_reszte(self):
        w = Wydz('Opis własny. D-stan przeznaczony do przebudowy, Dz. ewid. '
                 'traktować jak dz. zręb. Koniec.')
        w.wygeneruj_uwagi_do_dopisania('reb_zup')   # nadal wymagane
        usuniete = w.usun_nieaktualne_uwagi()
        self.assertEqual(usuniete, ['D-stan przeznaczony do przebudowy,'])
        self.assertEqual(w.uwagi, 'Opis własny. Dz. ewid. traktować jak dz. '
                                  'zręb. Koniec.')

    def test_usuwa_wersje_skrocona_i_poprawiona(self):
        w = Wydz(' dstan do przeb.  ze wzg. na uszk.')
        self.assertEqual(w.usun_nieaktualne_uwagi(),
                         ['Dstan do przeb. ze wzg. na uszk.'])
        self.assertEqual(w.uwagi, '')

    def test_zapis_z_apostrofem_i_pusty(self):
        con = sqlite3.connect(':memory:')
        con.execute('create table f_subarea (arodes_int_num, subarea_info)')
        con.execute("insert into f_subarea values (7, 'x')")

        class Baza:
            def wpisz_tab(self, tab):
                con.execute(*tab)
                return True
        for tekst, oczek in (("Gat. 'SO' do przebudowy", "Gat. 'SO' do "
                              "przebudowy"), ('', None)):
            w = Wydz('x')
            w.baza, w.aid, w.uwagi = Baza(), 7, tekst
            w.uzupelnij_uwagi()
            self.assertEqual(con.execute(
                'select subarea_info from f_subarea').fetchone()[0], oczek)
            self.assertEqual(w.uw_baza, [])


if __name__ == '__main__':
    unittest.main()
