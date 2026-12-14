# -*- coding: utf-8 -*-
"""Adres leśny w Edytorze opisu: wydzielenie Lz. Bez QGIS-a:
    py testy/test_opis_adres.py   (z katalogu wtyczki)"""
import importlib.util
import os
import unittest

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    'opis_adres', os.path.join(KATALOG, 'skrypty', 'opis_adres.py'))
oa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(oa)

PREFIKS = 'T04025'
ADR_LZ = 'T040250024-101   -Lz  -00'
ADR_A = 'T040250024-101   -a   -00'


def docelowy(wydz, adresy=None, adres_bazy=None):
    cz = {'obreb': '0024', 'grp': '10', 'oddz': '1', 'wydz': wydz}
    return oa.docelowy(PREFIKS, cz, ['a', 'b'],
                       adresy if adresy is not None else {ADR_A: 'WYDZIEL'},
                       adres_bazy)


class TestWydzielenieLz(unittest.TestCase):
    def test_kazdy_zapis_to_lz(self):
        for wpis in ('Lz', 'lz', 'LZ', 'lZ', ' Lz '):
            self.assertEqual(oa.normalizuj('wydz', wpis), 'Lz', wpis)

    def test_inne_litery_male(self):
        self.assertEqual(oa.normalizuj('wydz', 'A'), 'a')
        self.assertEqual(oa.normalizuj('wydz', 'AX'), 'ax')
        self.assertEqual(oa.normalizuj('wydz', 'L'), 'l')

    def test_wpisanie_lz_daje_adres(self):
        for wpis in ('Lz', 'lz'):
            self.assertEqual(docelowy(wpis), (ADR_LZ, '', None))

    def test_adres_z_bazy_bez_zmian(self):
        """Zapis karty nie moze przeadresowac Lz na lz."""
        adresy = {ADR_LZ: 'WYDZIEL', ADR_A: 'WYDZIEL'}
        cz = oa.skladowe(ADR_LZ)
        self.assertEqual(cz['wydz'], 'Lz')
        wyn = oa.docelowy(PREFIKS, cz, ['a', 'b'], adresy, ADR_LZ)
        self.assertEqual(wyn, (ADR_LZ, '', None))

    def test_zajety_lz_to_dolaczenie(self):
        # istniejące Lz nie blokuje - zapis dołącza do niego (dolaczenie_lz)
        self.assertEqual(docelowy('lz', {ADR_LZ: 'WYDZIEL'}),
                         (ADR_LZ, '', None))

    def test_adres_lz_poziomu_nie_wydzielenia_zajety(self):
        adr, blad, _auto = docelowy('lz', {ADR_LZ: 'ODDZ'})
        self.assertIsNone(adr)
        self.assertIn('zajęty', blad)

    def test_niepoprawne_wydzielenie(self):
        adr, blad, _auto = docelowy('a1')
        self.assertIsNone(adr)
        self.assertIn('Lz', blad)

    def test_wolna_litera_pomija_zajete(self):
        self.assertEqual(docelowy('')[2], 'b')


ADR_LZ_99 = 'T040250024-991   -Lz  -00'


class TestDolaczenieLz(unittest.TestCase):
    def test_istniejace_lz_nie_blokuje(self):
        adresy = {ADR_A: 'WYDZIEL', ADR_LZ: 'WYDZIEL'}
        self.assertEqual(docelowy('Lz', adresy, ADR_A), (ADR_LZ, '', None))
        self.assertTrue(oa.dolaczenie_lz(ADR_LZ, ADR_A, adresy))
        self.assertFalse(oa.dolaczenie_lz(ADR_LZ, ADR_LZ, adresy))

    def test_zajeta_litera_dalej_blokuje(self):
        adres_b = 'T040250024-101   -b   -00'
        adresy = {ADR_A: 'WYDZIEL', adres_b: 'WYDZIEL'}
        adr, blad, _ = docelowy('b', adresy, ADR_A)
        self.assertIsNone(adr)
        self.assertIn('zajęty', blad)

    def test_lz_w_innej_grupie(self):
        adresy = {ADR_A: 'WYDZIEL', ADR_LZ_99: 'WYDZIEL',
                  'T040250024-992   -Lz  -00': 'WYDZIEL'}
        self.assertEqual(oa.lz_w_innej_grupie(ADR_LZ, adresy, ADR_A),
                         [ADR_LZ_99])
        self.assertEqual(oa.lz_w_innej_grupie(ADR_A, adresy), [])

    def test_plan_dolaczenia_na_bazie(self):
        import sqlite3
        con = sqlite3.connect(':memory:')
        cur = con.cursor()
        cur.execute('create table F_SUBAREA (ARODES_INT_NUM, SUB_AREA)')
        cur.execute('create table F_AROD_LAND_USE (PARCEL_INT_NUM, SHAPE_NR, '
                    'ARODES_INT_NUM, AROD_LAND_USE_AREA, LARGE_TIMBER_VALUE)')
        cur.execute('create table F_ARODES (ARODES_INT_NUM)')
        cur.executemany('insert into F_SUBAREA values (?, ?)',
                        [(1, 0.35), (2, 0.12)])
        cur.executemany('insert into F_ARODES values (?)', [(1,), (2,)])
        cur.executemany('insert into F_AROD_LAND_USE values (?, ?, ?, ?, ?)',
                        [(10, 1, 1, 0.3, None), (11, 1, 1, 0.05, None),
                         (10, 1, 2, 0.1, None), (12, 2, 2, 0.02, 1.5)])
        uz = ('select PARCEL_INT_NUM, SHAPE_NR, AROD_LAND_USE_AREA, '
              'LARGE_TIMBER_VALUE from F_AROD_LAND_USE '
              'where ARODES_INT_NUM = ?')
        ops = oa.plan_dolaczenia_lz(
            2, 1, 0.12, 0.35, cur.execute(uz, (2,)).fetchall(),
            cur.execute(uz, (1,)).fetchall(),
            ['F_AROD_LAND_USE', 'F_SUBAREA', 'F_ARODES'])
        for sql, par in ops:
            cur.execute(sql, par)
        self.assertEqual(cur.execute('select * from F_SUBAREA').fetchall(),
                         [(1, 0.47)])
        self.assertEqual(sorted(cur.execute(
            'select * from F_AROD_LAND_USE').fetchall()),
            [(10, 1, 1, 0.4, None), (11, 1, 1, 0.05, None),
             (12, 2, 1, 0.02, 1.5)])
        self.assertEqual(cur.execute('select * from F_ARODES').fetchall(),
                         [(1,)])
        # tylko tabele, które baza ma
        self.assertFalse(any('F_STOREY_SPECIES' in sql for sql, _p in ops))


if __name__ == '__main__':
    unittest.main()
