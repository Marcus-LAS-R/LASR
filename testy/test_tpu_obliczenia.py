# -*- coding: utf-8 -*-
"""Wykonaj obliczenia końcowe - część bez QGIS-a (tpu_obliczenia_pliki):
    py testy/test_tpu_obliczenia.py   (z katalogu wtyczki)"""
import importlib.util
import os
import unittest

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    'tpu_obliczenia_pliki',
    os.path.join(KATALOG, 'skrypty', 'tpu_obliczenia_pliki.py'))
top = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(top)

PARK = 'Wiśnicko-Lipnicki Park Krajobrazowy'


class TestKontrole(unittest.TestCase):
    def test_za_dlugie_nazwy(self):
        wiersze = [('PARK KRAJ', 1, PARK), ('N2000 SOO', 0,
                                             'PLH120048 Nowy Wiśnicz'),
                   ('REZ', 2, None), ('X', 3, 30 * 'a' + '  ')]
        dlugie = top.za_dlugie_nazwy(wiersze)
        self.assertEqual(dlugie, [('PARK KRAJ', 1, PARK)])
        opis = top.opis_dlugich_nazw(dlugie)
        self.assertIn('(35 znaków)', opis)
        self.assertIn('Do poprawy', opis)

    def test_skroc_nazwe(self):
        self.assertEqual(top.skroc_nazwe(PARK), 'Wiśnicko-Lipnicki PK')
        self.assertEqual(top.skroc_nazwe(
            'Obszar Chronionego  Krajobrazu Pogórza Wiśnickiego'),
            'OChK Pogórza Wiśnickiego')
        self.assertEqual(top.skroc_nazwe(
            'Specjalny Obszar Ochrony Siedlisk Pogórze Wiśnickie'),
            'SOO Pogórze Wiśnickie')
        self.assertEqual(top.skroc_nazwe('rezerwat przyrody Kamień '
                                         'Grzyb pod Lipnicą'),
                         'rez. Kamień Grzyb pod Lipnicą')
        # krótkiej nie rusza (poza spacjami)
        self.assertEqual(top.skroc_nazwe(' Park  Krajobrazowy '),
                         'Park Krajobrazowy')

    def test_blad_nazwy(self):
        self.assertEqual(top.blad_nazwy(30 * 'a'), '')
        self.assertIn('31 znaków', top.blad_nazwy(31 * 'a'))
        self.assertEqual(top.blad_nazwy('  '), 'pusta nazwa')

    def test_opis_zmian_nazw(self):
        self.assertEqual(
            top.opis_zmian_nazw([('PARK KRAJ ', 1, PARK + ' ',
                                  'Wiśnicko-Lipnicki PK')]),
            [f'nazwa formy PARK KRAJ nr 1: "{PARK}" -> '
             '"Wiśnicko-Lipnicki PK"'])

    def test_podpowiedz_pole_za_male(self):
        rada = top.podpowiedz('OleDbException: The field is too small to '
                              'accept the amount of data you attempted to '
                              'add.')
        self.assertIn('LAND_PROTECT_NAME', rada)

    def test_podpowiedz_ogolna(self):
        self.assertEqual(top.podpowiedz('coś dziwnego'),
                         top.PODPOWIEDZ_OGOLNA)

    def test_braki_wyniku(self):
        pelne = {t: 5 for t, _ in top.WYMAGANE}
        self.assertEqual(top.braki_wyniku(pelne, 100), [])
        # obliczenia przerwane po F_GLOBAL: etaty obrębów i udziały puste
        niepelne = dict(pelne, F_ETAT=0,
                        V_ARODES_PARTICIPATION_AREA_SUB_OWNER=0)
        braki = top.braki_wyniku(niepelne, 100)
        self.assertEqual(len(braki), 2)
        self.assertTrue(braki[0].startswith('F_ETAT'))
        self.assertEqual(top.braki_wyniku({}, 0), [])

    def test_parsuj_wyjscie_pomija_linie_biblioteki(self):
        linie = ['Wykonano zapytanie: SELECT x\tINTO _tab1\n',
                 'UWAGA\t-\tWydzielenie K01 bez gatunku\n',
                 'WYNIK\tSuccess\t1\n']
        self.assertEqual(top.parsuj_wyjscie(linie),
                         ('Success', ['Wydzielenie K01 bez gatunku'], []))
        self.assertEqual(
            top.parsuj_wyjscie(['BLAD\t-\tOleDbException: too small\n']),
            (None, [], ['OleDbException: too small']))

    def test_raport(self):
        tekst = top.tekst_raportu(
            [{'baza': 'a.mdb', 'ok': True, 'info': 'etat', 'uwagi': []},
             {'baza': 'b.mdb', 'ok': False, 'blad': 'x', 'rada': 'popraw',
              'uwagi': []}], 'C:/TPU', 65)
        self.assertIn('Policzone bazy: 1/2', tekst)
        self.assertIn('Do poprawy: popraw', tekst)
        self.assertIn('NIE została zmieniona', tekst)


class TestUstawienia(unittest.TestCase):
    def setUp(self):
        from datetime import date, datetime
        self.date = date
        self.odczyt = top.ustawienia_z_wiersza(
            (2027, 2036, datetime(2025, 1, 1), datetime(2025, 1, 1)))

    def _wpisane(self, **kw):
        w = {'od': 2027, 'do': 2036, 'stan': self.date(2025, 1, 1)}
        w.update(kw)
        return w

    def test_odczyt(self):
        self.assertEqual(self.odczyt, {'od': 2027, 'do': 2036,
                                       'stan': self.date(2025, 1, 1),
                                       'modern': self.date(2025, 1, 1)})

    def test_bez_zmian(self):
        self.assertIsNone(top.zmiany_ustawien(self.odczyt, self._wpisane()))

    def test_zmiana_roku_i_daty(self):
        self.assertEqual(top.zmiany_ustawien(self.odczyt,
                                             self._wpisane(do=2035))['do'],
                         2035)
        nowe = top.zmiany_ustawien(
            self.odczyt, self._wpisane(stan=self.date(2025, 6, 30)))
        self.assertEqual(nowe['stan'], self.date(2025, 6, 30))

    def test_rozne_daty_w_bazie_ujednolicane(self):
        odczyt = dict(self.odczyt, modern=self.date(2024, 3, 1))
        self.assertIsNotNone(top.zmiany_ustawien(odczyt, self._wpisane()))

    def test_bledy(self):
        self.assertEqual(top.blad_ustawien(self._wpisane()), '')
        self.assertIn('późniejszy', top.blad_ustawien(
            self._wpisane(od=2037)))
        self.assertTrue(top.blad_ustawien(self._wpisane(od=None)))
        self.assertTrue(top.blad_ustawien(self._wpisane(stan=None)))


if __name__ == '__main__':
    unittest.main()
