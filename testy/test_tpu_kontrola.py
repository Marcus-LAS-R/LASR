# -*- coding: utf-8 -*-
"""Kontrole przed obliczeniami końcowymi - część bez QGIS-a
(tpu_kontrola_pliki):
    py testy/test_tpu_kontrola.py   (z katalogu wtyczki)"""
import importlib.util
import os
import sqlite3
import unittest

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    'tpu_kontrola_pliki',
    os.path.join(KATALOG, 'skrypty', 'tpu_kontrola_pliki.py'))
tk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tk)

SLOWNIK = ['PLANT CH', 'LZ-Ł', 'D-STAN', 'OB KRAJ  ']


class TestKlasyfikacja(unittest.TestCase):
    def test_zgodna(self):
        self.assertIsNone(tk.klasyfikuj('LZ-Ł', SLOWNIK))
        # słownik dopełniony spacjami
        self.assertIsNone(tk.klasyfikuj('OB KRAJ', SLOWNIK))

    def test_sulmn(self):
        self.assertEqual(tk.klasyfikuj('lz-ł', SLOWNIK),
                         (tk.SULMN, tk.WIELKOSC_LITER, 'LZ-Ł'))
        self.assertEqual(tk.klasyfikuj('D-STAN ', SLOWNIK),
                         (tk.SULMN, tk.SPACJE_NA_KONCU, 'D-STAN'))

    def test_ogolna(self):
        for zla in (' D-STAN', 'PLANT  CH', 'PLANT\tCH', 'D-STAN\n',
                    'plant ch'):
            self.assertEqual(tk.klasyfikuj(zla, SLOWNIK)[:2],
                             (tk.OGOLNA, tk.BIALE_ZNAKI), repr(zla))
        self.assertEqual(tk.klasyfikuj('D-STN', SLOWNIK),
                         (tk.OGOLNA, tk.SPOZA_SLOWNIKA, ''))

    def test_lista_i_tekst(self):
        self.assertEqual(tk.klasyfikuj_liste('zrąb', ('ZRĄB', 'HAL')),
                         (tk.SULMN, tk.SPOZA_LISTY, 'ZRĄB'))
        self.assertIsNone(tk.klasyfikuj_liste('HAL', ('ZRĄB', 'HAL')))
        self.assertEqual(tk.klasyfikuj_tekst(' Nowy  Wiśnicz'),
                         (tk.SULMN, tk.BIALE_ZNAKI, 'Nowy Wiśnicz'))
        self.assertIsNone(tk.klasyfikuj_tekst('Nowy Wiśnicz'))

    def test_widoczne(self):
        self.assertEqual(tk.widoczne(' a\tb '), '·a⇥b⍽')


class TestDefekty(unittest.TestCase):
    ZRODLO = {'tabela': 'F_SUBAREA', 'pole': 'AREA_TYPE_CD',
              'opis': 'rodzaj', 'slownik': SLOWNIK}

    def test_grupowanie_po_wartosci(self):
        wiersze = [('1-a', 'lz-ł'), ('1-b', 'lz-ł'), ('1-b', 'lz-ł'),
                   ('2-a', ' D-STAN'), ('2-b', 'LZ-Ł'), ('3-a', None)]
        ds = tk.defekty_pola(self.ZRODLO, wiersze, ogolna=True, sulmn=True)
        self.assertEqual({d['wartosc']: d['adresy'] for d in ds},
                         {'lz-ł': ['1-a', '1-b'], ' D-STAN': ['2-a']})
        # tylko ogólna
        ds = tk.defekty_pola(self.ZRODLO, wiersze, ogolna=True, sulmn=False)
        self.assertEqual([d['wartosc'] for d in ds], [' D-STAN'])
        ds = tk.defekty_pola(self.ZRODLO, wiersze, ogolna=False, sulmn=True)
        self.assertEqual([d['wartosc'] for d in ds], ['lz-ł'])

    def test_scal_i_lista(self):
        lista = {'tabela': 'F_SUBAREA', 'pole': 'AREA_TYPE_CD',
                 'lista': ('LZ-Ł', 'D-STAN')}
        wiersze = [('1-a', 'PLANT  CH')]
        ds = tk.scal(tk.defekty_pola(self.ZRODLO, wiersze, True, True) +
                     tk.defekty_pola(lista, wiersze, True, True))
        self.assertEqual(len(ds), 1)
        self.assertEqual(ds[0]['kontrola'], tk.OGOLNA)
        self.assertIn(tk.SPOZA_LISTY, ds[0]['rodzaj'])
        # część wspólna słownika i listy; PLANT CH spoza listy - bez
        # podpowiedzi
        self.assertEqual(ds[0]['dozwolone'], ['D-STAN', 'LZ-Ł'])
        self.assertEqual(ds[0]['podpowiedz'], '')

    def test_dlugi_kod_panujacy(self):
        ds = tk.defekty_dlugich_kodow(
            [('1-a', 10, 'PRZ.CW'), ('1-b', 11, 'PRZ.CW'), ('2-a', 12, 'SO')],
            ['SO', 'PRZ.CW', 'BRZ'])
        self.assertEqual(len(ds), 1)
        self.assertEqual(ds[0]['dozwolone'], ['BRZ', 'SO'])
        self.assertEqual(ds[0]['gdzie'], ' and SPEC_STOR_INT_NUM in (10, 11)')
        self.assertIn('maks. 5', tk.blad_poprawki(ds[0], 'PRZ.CW'.lower()))
        self.assertEqual(tk.blad_poprawki(ds[0], 'BRZ'), '')

    def test_blad_poprawki(self):
        d = tk.defekty_pola(self.ZRODLO, [('1-a', 'lz-ł')], True, True)[0]
        self.assertEqual(tk.blad_poprawki(d, 'LZ-Ł'), '')
        self.assertEqual(tk.blad_poprawki(d, 'lz-ł'), 'bez zmian')
        self.assertIn('słowniku', tk.blad_poprawki(d, 'XX'))
        self.assertIn('białe', tk.blad_poprawki(d, 'LZ-Ł '))
        self.assertEqual(tk.blad_poprawki(d, ''), 'pusta wartość')

    def test_sql_poprawki_dokladnie_ta_wartosc(self):
        con = sqlite3.connect(':memory:')
        # StrComp(a, b, 0) z Accessa - w sqlite odpowiednik
        con.create_function('StrComp', 3,
                            lambda a, b, _t: 0 if a == b else 1)
        con.execute('create table F_SUBAREA (AREA_TYPE_CD)')
        con.executemany('insert into F_SUBAREA values (?)',
                        [('lz-ł',), ('LZ-Ł',), ('lz-ł ',), ('lz-ł',)])
        d = tk.defekty_pola(self.ZRODLO, [('1-a', 'lz-ł')], True, True)[0]
        con.execute(*tk.sql_poprawki(d, 'LZ-Ł'))
        self.assertEqual(sorted(r[0] for r in con.execute(
            'select AREA_TYPE_CD from F_SUBAREA')),
            ['LZ-Ł', 'LZ-Ł', 'LZ-Ł', 'lz-ł '])

    def test_podsumowanie(self):
        ds = tk.defekty_pola(self.ZRODLO, [('1-a', 'lz-ł'), ('2-a', 'X')],
                             True, True)
        tekst = tk.podsumowanie(ds)
        self.assertIn('Kontrola ogólna: 1 (spoza słownika: 1)', tekst)
        self.assertIn('Kontrola wg SULMN: 1 (wielkość liter: 1)', tekst)


if __name__ == '__main__':
    unittest.main()
