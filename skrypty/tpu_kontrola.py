# -*- coding: utf-8 -*-
"""Kontrole bazy przed obliczeniami końcowymi (Wykonaj obliczenia końcowe):
odczyt z bazy, okno edycji defektów i zapis poprawek. Logika bez QGIS-a:
tpu_kontrola_pliki.py (opis kontroli tamże).

Przebieg dla jednej bazy: kontrole włączone w oknie obliczeń -> komunikat
z liczbą defektów i pytaniem "Wyświetlić błędy do edycji?" (Nie - baza bez
zmian) -> okno defekt po defekcie: Zapisz (poprawka dla wszystkich
rekordów z tą wartością, przed pierwszym zapisem kopia bazy do
Kopie_manipulacyjne/kontrola_przed_obliczeniami_*.zip), Pomiń, Pomiń
wszystko.
"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)
from qgis.core import Qgis, QgsMessageLog

from . import tpu_kontrola_pliki as tk
from .baza_kontrola_slownikow_wgSULMN import (
    KONTROLE, KONTROLE_PARCEL, _WHITELIST_AREA_TYPE_CD,
    _WHITELIST_GOAL_TYPE_FL, _WHITELIST_SET_TYPE_FL, _WHITELIST_URGENCY,
    _parcelid,
)
from .baza_wrapper import Baza
from .kopie_manipulacyjne import zrob_kopie_manipulacyjna
from .przyciski import QMessageBox

_TYTUL = 'Kontrola przed obliczeniami'
_MAX_ADRESOW = 300  # w oknie edycji (całość i tak dostaje poprawkę)

_SQL_AROD = ('select a.ADRESS_FOREST, d.{pole} from F_ARODES a inner join '
             '{tab} d on a.ARODES_INT_NUM = d.ARODES_INT_NUM '
             'where d.{pole} is not null')
_SQL_PANUJACY = (
    'select FA.ADRESS_FOREST, FSS.SPEC_STOR_INT_NUM, FSS.SPECIES_CD '
    'from ((F_ARODES FA inner join F_AROD_STOREY FAS on '
    'FAS.ARODES_INT_NUM = FA.ARODES_INT_NUM) inner join F_STOREY_SPECIES FSS '
    'on FAS.ARODES_INT_NUM = FSS.ARODES_INT_NUM and '
    'FAS.STOREY_CD = FSS.STOREY_CD) where FAS.STOREY_RANK_ORDER = 1 and '
    f'FSS.SPECIES_RANK_ORDER = 1 and len(FSS.SPECIES_CD) > '
    f'{tk.MAX_GATUNEK_PANUJACY}')


def _log(tekst, poziom=Qgis.Info):
    QgsMessageLog.logMessage(f'{_TYTUL}: {tekst}', 'Las-R', poziom)


def _wiersze(b, sql):
    return [tuple(w) for w in b.cur.execute(sql).fetchall()]


def _zrodla(b):
    """[(zrodlo, wiersze)] - pola do kontroli z wartościami z bazy. Pole,
    którego nie da się odczytać (brak tabeli w starszej bazie) - log."""
    wyn = []

    def dodaj(zrodlo, sql_danych, slownik_sql=None):
        try:
            if slownik_sql:
                zrodlo['slownik'] = [w[0] for w in _wiersze(b, slownik_sql)]
            wyn.append((zrodlo, _wiersze(b, sql_danych)))
        except Exception as e:
            _log(f'pominięto {zrodlo["tabela"]}.{zrodlo["pole"]}: {e}',
                 Qgis.Warning)

    for tab, pole, tab_sl, pole_sl, opis in KONTROLE:
        dodaj({'tabela': tab, 'pole': pole, 'opis': opis},
              _SQL_AROD.format(tab=tab, pole=pole),
              f'select {pole_sl} from {tab_sl}')
    for tab, pole, tab_sl, pole_sl, opis in KONTROLE_PARCEL:
        try:
            dz = [(_parcelid(*w[:6]), w[6]) for w in _wiersze(
                b, 'select COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, '
                f'COMMUNITY_CD, REG_SHEET_NR2, PARCEL_NR, {pole} from {tab} '
                f'where {pole} is not null')]
            wyn.append(({'tabela': tab, 'pole': pole, 'opis': opis,
                         'slownik': [w[0] for w in _wiersze(
                             b, f'select {pole_sl} from {tab_sl}')]}, dz))
        except Exception as e:
            _log(f'pominięto {tab}.{pole}: {e}', Qgis.Warning)
    # kod formy ochrony - Taksator liczy formy wg F_ENV_PROTECT_DIC
    dodaj({'tabela': 'F_LAND_PROTECT', 'pole': 'PROTEC_AREA_CD',
           'opis': 'F_LAND_PROTECT.PROTEC_AREA_CD — rodzaj formy ochrony'},
          "select PROTEC_AREA_CD & ' nr ' & INT_NUM, PROTEC_AREA_CD "
          'from F_LAND_PROTECT', 'select PROTEC_AREA_CD from F_ENV_PROTECT_DIC')
    # listy dopuszczonych (SULMN)
    for tab, pole, lista, opis in (
            ('F_SUBAREA', 'AREA_TYPE_CD', _WHITELIST_AREA_TYPE_CD,
             'rodzaj powierzchni - lista dopuszczonych'),
            ('F_SET', 'SET_TYPE_FL', _WHITELIST_SET_TYPE_FL, 'typ zbioru'),
            ('F_AROD_CUE', 'URGENCY', _WHITELIST_URGENCY, 'pilność zabiegu'),
            ('F_AROD_GOAL', 'GOAL_TYPE_FL', _WHITELIST_GOAL_TYPE_FL,
             'typ celu (TD)')):
        dodaj({'tabela': tab, 'pole': pole, 'lista': lista,
               'opis': f'{tab}.{pole} — {opis}'},
              _SQL_AROD.format(tab=tab, pole=pole))
    # nazwy - białe znaki (SULMN)
    dodaj({'tabela': 'F_LAND_PROTECT', 'pole': 'LAND_PROTECT_NAME',
           'opis': 'F_LAND_PROTECT.LAND_PROTECT_NAME — nazwa formy ochrony',
           'tekst': True, 'max_dl': 30},
          "select PROTEC_AREA_CD & ' nr ' & INT_NUM, LAND_PROTECT_NAME "
          'from F_LAND_PROTECT')
    dodaj({'tabela': 'F_COMMUNITY', 'pole': 'COMMUNITY_NAME',
           'opis': 'F_COMMUNITY.COMMUNITY_NAME — nazwa obrębu',
           'tekst': True, 'max_dl': 30},
          "select MUNICIPALITY_CD & '/' & COMMUNITY_CD, COMMUNITY_NAME "
          'from F_COMMUNITY')
    return wyn


def kontroluj_baze(baza, ogolna=True, sulmn=False):
    """Defekty bazy (tpu_kontrola_pliki - słowniki defektów). Błąd
    połączenia -> RuntimeError."""
    b = Baza(baza, pomin_blokade=True)
    if not b.polacz():
        raise RuntimeError('nie udało się połączyć z bazą')
    try:
        defekty = []
        for zrodlo, wiersze in _zrodla(b):
            defekty += tk.defekty_pola(zrodlo, wiersze, ogolna, sulmn)
        if ogolna:
            try:
                defekty += tk.defekty_dlugich_kodow(
                    _wiersze(b, _SQL_PANUJACY),
                    [w[0] for w in _wiersze(
                        b, 'select SPECIES_CD from F_TREE_SPECIES')])
            except Exception as e:
                _log(f'pominięto kontrolę gatunku panującego: {e}',
                     Qgis.Warning)
        return tk.scal(defekty)
    finally:
        b.zamknij()


def zapisz_poprawke(baza, defekt, nowa):
    """Poprawka w jednej transakcji; zwraca liczbę zmienionych rekordów.
    Błąd -> RuntimeError (baza bez zmian)."""
    b = Baza(baza, pomin_blokade=True)
    if not b.polacz():
        raise RuntimeError('nie udało się połączyć z bazą')
    try:
        sql, parametry = tk.sql_poprawki(defekt, nowa)
        try:
            b.cur.execute(sql, parametry)
            ile = b.cur.rowcount
            b.con.commit()
            return ile
        except Exception as e:
            b.con.rollback()
            raise RuntimeError(str(e))
    finally:
        b.zamknij()


class DefektyDialog(QDialog):
    """Defekt po defekcie: Zapisz / Pomiń / Pomiń wszystko."""

    def __init__(self, parent, baza, defekty):
        super().__init__(parent)
        self.baza, self.defekty = baza, defekty
        self.i = 0
        self.zmiany = []         # linie do raportu
        self.kopia = False       # kopia bazy przed pierwszym zapisem
        self.setWindowTitle(f'{_TYTUL} - {os.path.basename(baza)}')
        self.setMinimumSize(640, 460)
        uk = QVBoxLayout(self)
        self.lbl_nr = QLabel()
        self.lbl_nr.setStyleSheet('font-weight: bold;')
        uk.addWidget(self.lbl_nr)
        form = QFormLayout()
        self.lbl_kontrola, self.lbl_pole = QLabel(), QLabel(wordWrap=True)
        self.lbl_wartosc = QLabel()
        self.lbl_wartosc.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_wartosc.setStyleSheet(
            'font-family: Consolas, monospace; background: #ffe0e0; '
            'padding: 2px;')
        form.addRow('Kontrola:', self.lbl_kontrola)
        form.addRow('Pole:', self.lbl_pole)
        form.addRow('Błędna wartość:', self.lbl_wartosc)
        self.cb = QComboBox()
        self.cb.setEditable(True)
        self.cb.setInsertPolicy(QComboBox.NoInsert)
        self.cb.setMaxVisibleItems(25)
        self.cb.editTextChanged.connect(self._sprawdz)
        form.addRow('Poprawna wartość:', self.cb)
        self.lbl_blad = QLabel(wordWrap=True)
        form.addRow('', self.lbl_blad)
        uk.addLayout(form)
        self.lbl_adresy = QLabel()
        uk.addWidget(self.lbl_adresy)
        self.adresy = QPlainTextEdit(readOnly=True)
        uk.addWidget(self.adresy, 1)
        uk.addWidget(QLabel(
            '"·" spacja, "⇥" tabulator, "↵" enter, "⍽" twarda spacja. '
            'Zapis zmienia wartość we wszystkich wymienionych obiektach; '
            'przed pierwszym zapisem kopia bazy w Kopie_manipulacyjne.',
            wordWrap=True))
        rz = QHBoxLayout()
        rz.addStretch(1)
        self.b_zapisz = QPushButton('Zapisz')
        self.b_zapisz.setDefault(True)
        self.b_zapisz.clicked.connect(self._zapisz)
        b_pomin = QPushButton('Pomiń')
        b_pomin.setToolTip('Następny defekt - ten bez zmian')
        b_pomin.clicked.connect(self._nastepny)
        b_wszystko = QPushButton('Pomiń wszystko')
        b_wszystko.setToolTip('Zamknij - pozostałe defekty bez zmian, '
                              'obliczenia idą dalej')
        b_wszystko.clicked.connect(self.reject)
        for b in (self.b_zapisz, b_pomin, b_wszystko):
            rz.addWidget(b)
        uk.addLayout(rz)
        self._pokaz()

    def _pokaz(self):
        d = self.defekty[self.i]
        self.lbl_nr.setText(f'Defekt {self.i + 1} z {len(self.defekty)}')
        self.lbl_kontrola.setText(
            ('Kontrola ogólna (wpływa na obliczenia)'
             if d['kontrola'] == tk.OGOLNA else 'Kontrola wg SULMN')
            + f' - {d["rodzaj"]}')
        self.lbl_pole.setText(d['opis'] or f'{d["tabela"]}.{d["pole"]}')
        self.lbl_wartosc.setText(tk.widoczne(d['wartosc']))
        self.cb.blockSignals(True)
        self.cb.clear()
        if d['dozwolone']:
            self.cb.addItems(d['dozwolone'])
        self.cb.setEditText(d['podpowiedz'] or '')
        self.cb.blockSignals(False)
        n = len(d['adresy'])
        self.lbl_adresy.setText(f'Obiekty z tą wartością: {n}'
                                + (f' (pokazane {_MAX_ADRESOW})'
                                   if n > _MAX_ADRESOW else ''))
        self.adresy.setPlainText('\n'.join(d['adresy'][:_MAX_ADRESOW]))
        self._sprawdz()
        self.cb.setFocus()

    def _sprawdz(self, *_):
        blad = tk.blad_poprawki(self.defekty[self.i], self.cb.currentText())
        self.b_zapisz.setEnabled(not blad)
        self.lbl_blad.setText(blad or 'OK - można zapisać')
        self.lbl_blad.setStyleSheet('color: #b00000;' if blad
                                    else 'color: #107010;')

    def _nastepny(self):
        if self.i + 1 >= len(self.defekty):
            self.accept()
            return
        self.i += 1
        self._pokaz()

    def _zapisz(self):
        d, nowa = self.defekty[self.i], self.cb.currentText()
        if tk.blad_poprawki(d, nowa):
            return
        if not self.kopia:
            if not zrob_kopie_manipulacyjna(self.baza, [],
                                            'kontrola_przed_obliczeniami'):
                QMessageBox.critical(
                    self, _TYTUL, 'Nie udało się zrobić kopii bazy - nic '
                    'nie zapisano.\n\nDo poprawy: sprawdź miejsce na dysku '
                    'i prawa zapisu w folderze bazy.')
                return
            self.kopia = True
        try:
            ile = zapisz_poprawke(self.baza, d, nowa)
        except RuntimeError as e:
            QMessageBox.critical(
                self, _TYTUL, f'Zapis nie powiódł się, baza bez zmian:\n{e}'
                '\n\nDo poprawy: popraw wartość w Taksatorze PU albo pomiń.')
            return
        linia = tk.opis_zmiany(d, nowa) + f', rekordów: {ile}'
        self.zmiany.append(linia)
        _log(f'{self.baza}: {linia}')
        self._nastepny()


def popraw_defekty(okno, bazy, ogolna, sulmn):
    """Kontrole przed obliczeniami dla baz. Zwraca {baza: [linie do
    raportu]}. Baza, której nie da się sprawdzić - linia z błędem (obliczenia
    zgłoszą resztę)."""
    wyniki = {}
    for baza in bazy:
        try:
            defekty = kontroluj_baze(baza, ogolna, sulmn)
        except Exception as e:
            wyniki[baza] = [f'kontrola przed obliczeniami nie wykonana: {e}']
            _log(f'{baza}: {e}', Qgis.Warning)
            continue
        if not defekty:
            wyniki[baza] = ['kontrola przed obliczeniami: bez defektów']
            continue
        nazwa = os.path.basename(baza)
        odp = QMessageBox.question(
            okno, _TYTUL,
            f'{nazwa}: znaleziono defektów: {len(defekty)}\n\n'
            f'{tk.podsumowanie(defekty)}\n\nWyświetlić błędy do edycji?\n\n'
            'Nie - baza zostaje bez zmian (obliczenia idą dalej).',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        linie = [f'kontrola przed obliczeniami: defektów {len(defekty)} - '
                 + tk.podsumowanie(defekty).replace('\n', '; ')]
        if odp == QMessageBox.Yes:
            dlg = DefektyDialog(okno, baza, defekty)
            dlg.exec_()
            linie += dlg.zmiany
            linie.append(f'poprawiono: {len(dlg.zmiany)}, bez zmian: '
                         f'{len(defekty) - len(dlg.zmiany)}')
        else:
            linie.append('defekty bez zmian (wybrano "Nie")')
        wyniki[baza] = linie
    return wyniki
