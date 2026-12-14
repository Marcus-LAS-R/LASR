# -*- coding: utf-8 -*-
"""Wykonaj obliczenia końcowe (menu Rozliczenie powierzchni).

"Obliczenia końcowe" Taksatora PU dla wskazanych baz - bez otwierania
Taksatora (biblioteka Taksatora przez pomocnika tpu_raporty_pomocnik.cs,
polecenie "oblicz"). Wynik identyczny z Taksatorem.

Bezpieczeństwo (nieudane obliczenia Taksatora nie są wycofywane - baza
zostaje policzona w połowie i wygląda na policzoną):
- okno: lista baz i ustawienia wybranej bazy z F_PARAMETER - okres
  obowiązywania (rok od/do) i "Stan na ewidencji" (jedna data dla
  EWID_STATE i LAST_UPDATE, kalendarz); zmienione ustawienia są wpisywane
  do bazy przed obliczeniami (na kopii - podmiana razem z wynikiem);
- opcje "Kontrola ogólna przed obliczeniami" (domyślnie włączona) i
  "Kontroluj wg SULMN" (domyślnie wyłączona) - tpu_kontrola.py: defekty
  do edycji przed obliczeniami, wynik w raporcie;
- kontrola przed obliczeniami: baza otwarta gdzie indziej (.ldb, Edytor
  opisu), nazwy form ochrony dłuższe niż 30 znaków - przed startem okno
  "Za długie nazwy form ochrony" z tabelą do poprawy (licznik znaków na
  żywo, "Podpowiedz skróty"); "Zapisz nazwy i licz" - kopia do
  Kopie_manipulacyjne (nazwy_form_ochrony) i zapis do F_LAND_PROTECT,
  "Pomiń tę bazę" - baza bez zmian, błąd w raporcie;
- obliczenia na tymczasowej kopii (bez hasła), kontrola kompletności
  wyniku (F_GLOBAL, F_ETAT, F_TEMP_SUBAREA, udziały);
- dopiero po pełnym sukcesie: kopia w Kopie_manipulacyjne i podmiana bazy
  (hasło jak przed obliczeniami);
- każdy błąd - okno z opisem i "Do poprawy", raport obliczenia_koncowe_*.txt
  obok bazy, wpis w dzienniku Las-R; baza z błędem NIE jest zmieniana.
Część bez QGIS-a: tpu_obliczenia_pliki.py.
"""
import os
import platform
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import traceback

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDateEdit, QDialog,
    QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget,
    QListWidgetItem, QProgressDialog, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)
from qgis.core import Qgis, QgsMessageLog, QgsSettings

from . import tpu_raporty_pliki as tp
from . import tpu_obliczenia_pliki as top
from .baza_wrapper import Baza, baza_zajeta
from .kopie_manipulacyjne import zrob_kopie_manipulacyjna
from .przyciski import QDialogButtonBox, QMessageBox
from .rozdziel_upul_isl.core.rozdziel import _haslo_bazy
from .znacznik_czasu import znacznik

_TYTUL = 'Wykonaj obliczenia końcowe'
_KLUCZ_BAZY = 'lasr/tpu_obliczenia/baza'
_KLUCZ_OGOLNA = 'lasr/tpu_obliczenia/kontrola_ogolna'
_KLUCZ_SULMN = 'lasr/tpu_obliczenia/kontrola_sulmn'
_LIMIT_S = 3600  # jedna baza (Nowy Wiśnicz OW, 1200 wydz. - ok. 45 s)


class Przerwano(Exception):
    pass


class BladBazy(Exception):
    """Błąd jednej bazy: opis + co poprawić."""

    def __init__(self, opis, rada=None):
        super().__init__(opis)
        self.rada = rada or top.podpowiedz(opis)


def czytaj_ustawienia(baza):
    """Ustawienia bazy z F_PARAMETER ({od, do, stan, modern}) -> BladBazy,
    gdy nie da się ich odczytać."""
    b = Baza(baza, pomin_blokade=True)
    try:
        if not b.polacz():
            raise BladBazy('nie udało się połączyć z bazą')
        wiersze = b.pobierz(top.SQL_USTAWIENIA)
    except BladBazy:
        raise
    except Exception as e:
        raise BladBazy(f'nie udało się odczytać ustawień bazy: {e}')
    finally:
        b.zamknij()
    if not wiersze:
        raise BladBazy('brak ustawień bazy (tabela F_PARAMETER pusta albo '
                       'niedostępna)', 'Otwórz bazę w Taksatorze PU i '
                       'uzupełnij ustawienia bazy.')
    return top.ustawienia_z_wiersza(wiersze[0])


def zapisz_ustawienia(kopia, u):
    """Ustawienia z okna -> F_PARAMETER kopii (obie daty ewidencji =
    "Stan na ewidencji")."""
    b = Baza(kopia, pomin_blokade=True)
    try:
        if not b.polacz():
            raise BladBazy('nie udało się połączyć z kopią bazy')
        b.cur.execute(top.SQL_ZAPIS_USTAWIEN,
                      (u['od'], u['do'], u['stan'], u['stan']))
        if b.cur.rowcount == 0:
            raise BladBazy('brak wiersza w F_PARAMETER - nie zapisano '
                           'ustawień', 'Otwórz bazę w Taksatorze PU '
                           'i uzupełnij ustawienia bazy.')
        b.con.commit()
    finally:
        b.zamknij()


def _qdate(d):
    return QDate(d.year, d.month, d.day)


class ObliczeniaDialog(QDialog):
    """Lista baz + ustawienia wybranej bazy (z F_PARAMETER)."""
    _BRAK_ROKU = 1900
    _BRAK_DATY = QDate(1900, 1, 1)

    def __init__(self, parent=None, start=''):
        super().__init__(parent)
        self.setWindowTitle(_TYTUL)
        self.setMinimumWidth(560)
        self.start = start
        self.dane = {}  # baza -> {'odczyt': {...}, 'wpisane': {...}}
        self.biezaca = None
        uk = QVBoxLayout(self)
        uk.addWidget(QLabel(
            'Obliczenia końcowe Taksatora PU. Obliczenia idą na kopii; '
            'baza jest podmieniana dopiero po pełnym sukcesie (wcześniej '
            'kopia w Kopie_manipulacyjne). Zmienione ustawienia bazy są '
            'wpisywane do bazy przed obliczeniami.', wordWrap=True))
        self.lw = QListWidget()
        self.lw.currentItemChanged.connect(self._zmiana_bazy)
        uk.addWidget(self.lw)
        rz = QHBoxLayout()
        b_dodaj = QPushButton('Dodaj bazy...')
        b_dodaj.clicked.connect(self._dodaj)
        b_usun = QPushButton('Usuń z listy')
        b_usun.clicked.connect(self._usun)
        rz.addWidget(b_dodaj)
        rz.addWidget(b_usun)
        rz.addStretch(1)
        uk.addLayout(rz)

        self.gb = QGroupBox('Ustawienia bazy')
        form = QFormLayout(self.gb)
        okres = QHBoxLayout()
        self.sp_od, self.sp_do = QSpinBox(), QSpinBox()
        for sp in (self.sp_od, self.sp_do):
            sp.setRange(self._BRAK_ROKU, 2200)
            sp.setSpecialValueText('brak')
            sp.valueChanged.connect(self._zapamietaj)
        okres.addWidget(QLabel('od'))
        okres.addWidget(self.sp_od)
        okres.addWidget(QLabel('do'))
        okres.addWidget(self.sp_do)
        okres.addStretch(1)
        form.addRow('Okres obowiązywania:', okres)
        self.de_stan = QDateEdit()
        self.de_stan.setCalendarPopup(True)
        self.de_stan.setDisplayFormat('dd.MM.yyyy')
        self.de_stan.setMinimumDate(self._BRAK_DATY)
        self.de_stan.setSpecialValueText('brak')
        self.de_stan.dateChanged.connect(self._zapamietaj)
        form.addRow('Stan na ewidencji:', self.de_stan)
        self.lbl_info = QLabel(wordWrap=True)
        form.addRow(self.lbl_info)
        uk.addWidget(self.gb)

        gk = QGroupBox('Kontrole przed obliczeniami')
        lk = QVBoxLayout(gk)
        ust = QgsSettings()
        self.ch_ogolna = QCheckBox('Kontrola ogólna przed obliczeniami')
        self.ch_ogolna.setToolTip(
            'To, co psuje obliczenia Taksatora albo ich wynik: gatunek '
            'panujący z kodem > 5 znaków (wywrotka "field is too small"), '
            'kody, których Taksator nie dopasuje do słownika (literówki, '
            'spacje na początku, podwójne spacje, tabulatory, twarde '
            'spacje) - liczy wtedy źle bez komunikatu.')
        self.ch_ogolna.setChecked(
            ust.value(_KLUCZ_OGOLNA, True, type=bool))
        self.ch_sulmn = QCheckBox('Kontroluj wg SULMN')
        self.ch_sulmn.setToolTip(
            'Ścisła zgodność ze standardem (Taksatorowi nie przeszkadza): '
            'wielkość liter w kodach, spacje na końcu, rodzaje powierzchni '
            'i flagi spoza listy dopuszczonych, białe znaki w nazwach form '
            'ochrony i obrębów.')
        self.ch_sulmn.setChecked(ust.value(_KLUCZ_SULMN, False, type=bool))
        lk.addWidget(self.ch_ogolna)
        lk.addWidget(self.ch_sulmn)
        lk.addWidget(QLabel(
            'Po kontroli pytanie, czy wyświetlić defekty do edycji '
            '(Zapisz / Pomiń / Pomiń wszystko). Nazwy form ochrony > 30 '
            'znaków - zawsze osobne okno.', wordWrap=True))
        uk.addWidget(gk)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText('Zapisz i policz')
        bb.accepted.connect(self._akceptuj)
        bb.rejected.connect(self.reject)
        uk.addWidget(bb)
        self._ustaw_pola(None)

    # --- lista baz
    def _dodaj(self):
        bazy, _ = QFileDialog.getOpenFileNames(
            self, 'Wskaż bazy TPU do obliczeń końcowych', self.start,
            'Baza TPU (*.mdb)')
        for baza in (os.path.normpath(b) for b in bazy):
            if baza in self.dane:
                continue
            try:
                odczyt = czytaj_ustawienia(baza)
            except BladBazy as e:
                QMessageBox.warning(
                    self, _TYTUL, f'{baza}\n\nNie odczytano ustawień: {e}'
                    f'\n\nDo poprawy: {e.rada}')
                continue
            self.dane[baza] = {'odczyt': odczyt, 'wpisane': {
                'od': odczyt['od'], 'do': odczyt['do'],
                'stan': odczyt['stan']}}
            it = QListWidgetItem(os.path.basename(baza))
            it.setToolTip(baza)
            it.setData(Qt.UserRole, baza)
            self.lw.addItem(it)
            self.lw.setCurrentItem(it)
            self.start = baza

    def _usun(self):
        it = self.lw.currentItem()
        if it is None:
            return
        self.dane.pop(it.data(Qt.UserRole), None)
        self.lw.takeItem(self.lw.row(it))

    def _zmiana_bazy(self, it, _poprz=None):
        self.biezaca = it.data(Qt.UserRole) if it is not None else None
        self._ustaw_pola(self.biezaca)

    # --- ustawienia wybranej bazy
    def _ustaw_pola(self, baza):
        self.gb.setEnabled(baza is not None)
        if baza is None:
            self.gb.setTitle('Ustawienia bazy (wybierz bazę z listy)')
            self.lbl_info.setText('')
            return
        self.gb.setTitle(f'Ustawienia bazy: {os.path.basename(baza)}')
        wp, odczyt = self.dane[baza]['wpisane'], self.dane[baza]['odczyt']
        aktywna, self.biezaca = self.biezaca, None  # bez _zapamietaj
        self.sp_od.setValue(wp['od'] or self._BRAK_ROKU)
        self.sp_do.setValue(wp['do'] or self._BRAK_ROKU)
        self.de_stan.setDate(_qdate(wp['stan']) if wp['stan']
                             else self._BRAK_DATY)
        self.biezaca = aktywna
        info = ''
        if odczyt['stan'] != odczyt['modern']:
            d = odczyt['modern'].strftime('%d.%m.%Y') if odczyt['modern'] \
                else 'brak'
            info = (f'W bazie data ostatniej modernizacji ewidencji ({d}) '
                    'różni się od "stan na" - po zapisie obie = "Stan na '
                    'ewidencji".')
        self.lbl_info.setText(info)

    def _zapamietaj(self, *_):
        if self.biezaca is None:
            return
        od, do = self.sp_od.value(), self.sp_do.value()
        d = self.de_stan.date()
        self.dane[self.biezaca]['wpisane'] = {
            'od': None if od == self._BRAK_ROKU else od,
            'do': None if do == self._BRAK_ROKU else do,
            'stan': None if d == self._BRAK_DATY else d.toPyDate()}

    def _akceptuj(self):
        if not self.dane:
            QMessageBox.warning(self, _TYTUL, 'Dodaj co najmniej jedną bazę.')
            return
        for i in range(self.lw.count()):
            baza = self.lw.item(i).data(Qt.UserRole)
            blad = top.blad_ustawien(self.dane[baza]['wpisane'])
            if blad:
                self.lw.setCurrentRow(i)
                QMessageBox.warning(self, _TYTUL,
                                    f'{os.path.basename(baza)}:\n{blad}')
                return
        ust = QgsSettings()
        ust.setValue(_KLUCZ_OGOLNA, self.ch_ogolna.isChecked())
        ust.setValue(_KLUCZ_SULMN, self.ch_sulmn.isChecked())
        self.accept()

    def kontrole(self):
        """(ogólna, SULMN) - włączone kontrole przed obliczeniami."""
        return self.ch_ogolna.isChecked(), self.ch_sulmn.isChecked()

    def zadania(self):
        """[(baza, ustawienia do zapisu albo None)] w kolejności listy."""
        wynik = []
        for i in range(self.lw.count()):
            baza = self.lw.item(i).data(Qt.UserRole)
            d = self.dane[baza]
            wynik.append((baza, top.zmiany_ustawien(d['odczyt'],
                                                    d['wpisane'])))
        return wynik


def _log(tekst, poziom=Qgis.Info):
    QgsMessageLog.logMessage(f'{_TYTUL}: {tekst}', 'Las-R', poziom)


def _plik_blokady(baza):
    return os.path.splitext(baza)[0] + '.ldb'


def sprawdz_blokade(baza):
    """Baza otwarta w Taksatorze/Accessie/Edytorze opisu -> BladBazy.
    Plik .ldb, którego nie da się usunąć, jest w użyciu; pozostałość po
    zamkniętym programie (da się usunąć) jest usuwana."""
    if baza_zajeta(baza):
        raise BladBazy('baza podłączona do Edytora opisu taksacyjnego',
                       'Zamknij panel Edytora opisu albo kliknij w nim '
                       '"Rozłącz" i policz ponownie.')
    ldb = _plik_blokady(baza)
    if os.path.exists(ldb):
        try:
            os.remove(ldb)
        except OSError:
            raise BladBazy('baza jest otwarta w innym programie (plik .ldb)',
                           'Zamknij bazę w Taksatorze PU, Accessie i innych '
                           'programach (także na innych komputerach w sieci) '
                           'i policz ponownie.')


def dlugie_nazwy(baza):
    """[(PROTEC_AREA_CD, INT_NUM, LAND_PROTECT_NAME)] z nazwą > 30 znaków;
    błąd odczytu -> BladBazy."""
    b = Baza(baza, pomin_blokade=True)
    try:
        if not b.polacz():
            raise BladBazy('nie udało się połączyć z bazą')
        wiersze = b.pobierz(top.SQL_FORMY)
    except BladBazy:
        raise
    except Exception as e:
        raise BladBazy(f'nie udało się odczytać bazy: {e}')
    finally:
        b.zamknij()
    return top.za_dlugie_nazwy([tuple(w) for w in wiersze or []])


def zapisz_nazwy(baza, zmiany):
    """zmiany [(kod, nr, stara, nowa)] -> F_LAND_PROTECT, po kopii do
    Kopie_manipulacyjne, w jednej transakcji. Błąd -> BladBazy (baza bez
    zmian)."""
    if not zrob_kopie_manipulacyjna(baza, [], 'nazwy_form_ochrony'):
        raise BladBazy('nie udało się zrobić kopii bazy przed zmianą nazw',
                       'Sprawdź miejsce na dysku i prawa zapisu w folderze '
                       'bazy - nazwy nie zostały zmienione.')
    b = Baza(baza, pomin_blokade=True)
    try:
        if not b.polacz():
            raise BladBazy('nie udało się połączyć z bazą')
        try:
            for kod, nr, _stara, nowa in zmiany:
                b.cur.execute(top.SQL_ZAPIS_NAZWY, (nowa, kod, nr))
            b.con.commit()
        except Exception as e:
            b.con.rollback()
            raise BladBazy(f'nie udało się zapisać nazw form ochrony: {e}',
                           'Nazwy nie zostały zmienione - popraw je w '
                           'Taksatorze PU (grupy powierzchni) i policz '
                           'ponownie.')
    finally:
        b.zamknij()


class NazwyFormDialog(QDialog):
    """Za długie nazwy form ochrony jednej bazy - tabela do poprawy:
    licznik znaków na żywo (czerwony > 30), "Podpowiedz skróty", zmiana
    nazwy podpowiadana w wierszach z tą samą starą nazwą."""
    _NAZWA, _ZNAKOW = 2, 3

    def __init__(self, parent, baza, dlugie):
        super().__init__(parent)
        self.dlugie = dlugie
        self.setWindowTitle('Za długie nazwy form ochrony - '
                            + os.path.basename(baza))
        self.setMinimumSize(720, 300)
        uk = QVBoxLayout(self)
        uk.addWidget(QLabel(
            f'Baza: {baza}\n\nNazwy form ochrony przyrody (grupy '
            f'powierzchni) dłuższe niż {top.MAX_NAZWA_FORMY} znaków - '
            'Taksator przerwałby obliczenia. Skróć nazwy (kolumna Nazwa) '
            'albo pomiń tę bazę.', wordWrap=True))
        t = self.t = QTableWidget(len(dlugie), 4)
        t.setHorizontalHeaderLabels(['Forma', 'Nr', 'Nazwa', 'Znaków'])
        t.verticalHeader().hide()
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.AllEditTriggers)
        h = t.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setSectionResizeMode(self._NAZWA, QHeaderView.Stretch)
        t.blockSignals(True)
        for r, (kod, nr, nazwa) in enumerate(dlugie):
            for c, w in enumerate((str(kod).strip(), str(nr))):
                it = QTableWidgetItem(w)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                t.setItem(r, c, it)
            stara = str(nazwa).strip()
            it = QTableWidgetItem(stara)
            it.setToolTip(f'W bazie: {stara}')
            t.setItem(r, self._NAZWA, it)
            it = QTableWidgetItem('')
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(Qt.AlignCenter)
            t.setItem(r, self._ZNAKOW, it)
        t.blockSignals(False)
        t.itemChanged.connect(self._zmiana)
        uk.addWidget(t)
        self.lbl = QLabel(wordWrap=True)
        uk.addWidget(self.lbl)

        rz = QHBoxLayout()
        b_skr = QPushButton('Podpowiedz skróty')
        b_skr.setToolTip('Park Krajobrazowy -> PK, Obszar Chronionego '
                         'Krajobrazu -> OChK, rezerwat przyrody -> rez. itd. '
                         '(potem można poprawić ręcznie)')
        b_skr.clicked.connect(self._skroty)
        rz.addWidget(b_skr)
        rz.addStretch(1)
        self.b_ok = QPushButton('Zapisz nazwy i licz')
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self.accept)
        b_pomin = QPushButton('Pomiń tę bazę')
        b_pomin.setToolTip('Baza bez zmian - nie zostanie policzona, błąd '
                           'trafi do raportu')
        b_pomin.clicked.connect(self.reject)
        rz.addWidget(self.b_ok)
        rz.addWidget(b_pomin)
        uk.addLayout(rz)
        self._odswiez()

    def _nazwa(self, r):
        return (self.t.item(r, self._NAZWA).text() or '').strip()

    def _zmiana(self, it):
        if it.column() != self._NAZWA:
            return
        r, nowa = it.row(), self._nazwa(it.row())
        stara = str(self.dlugie[r][2]).strip()
        self.t.blockSignals(True)
        # ta sama stara nazwa w innych grupach - podpowiedź tej samej
        # (tylko tam, gdzie jeszcze nie zmieniono)
        for i, (_k, _n, naz) in enumerate(self.dlugie):
            if i != r and str(naz).strip() == stara and \
                    self._nazwa(i) == stara:
                self.t.item(i, self._NAZWA).setText(nowa)
        self.t.blockSignals(False)
        self._odswiez()

    def _skroty(self):
        self.t.blockSignals(True)
        for r in range(self.t.rowCount()):
            self.t.item(r, self._NAZWA).setText(
                top.skroc_nazwe(self._nazwa(r)))
        self.t.blockSignals(False)
        self._odswiez()

    def _odswiez(self):
        zle = 0
        for r in range(self.t.rowCount()):
            nowa = self._nazwa(r)
            blad = top.blad_nazwy(nowa)
            it = self.t.item(r, self._ZNAKOW)
            it.setText(str(len(nowa)))
            kolor = QColor(255, 196, 196) if blad else QColor(200, 240, 200)
            for c in (self._NAZWA, self._ZNAKOW):
                self.t.item(r, c).setBackground(QBrush(kolor))
            it.setToolTip(blad or 'OK')
            zle += bool(blad)
        self.b_ok.setEnabled(not zle)
        self.lbl.setText(
            f'Do poprawy: {zle} z {self.t.rowCount()} '
            f'(maks. {top.MAX_NAZWA_FORMY} znaków, nazwa niepusta).'
            if zle else 'Wszystkie nazwy mieszczą się - "Zapisz nazwy '
            'i licz" zapisze je do bazy (wcześniej kopia w '
            'Kopie_manipulacyjne).')
        self.lbl.setStyleSheet('color: #b00000;' if zle else
                               'color: #107010;')

    def zmiany(self):
        """[(kod, nr, stara, nowa)] - tylko zmienione."""
        return [(kod, nr, nazwa, self._nazwa(r))
                for r, (kod, nr, nazwa) in enumerate(self.dlugie)
                if self._nazwa(r) != str(nazwa).strip()]


def popraw_nazwy(okno, bazy):
    """Przed obliczeniami: dla baz z za długimi nazwami form ochrony okno
    do poprawy. Zwraca {baza: [linie zmian do raportu]}. Błędy odczytu i
    bazy otwarte gdzie indziej - pomijane tu (zgłosi je policz_baze)."""
    zmienione = {}
    for baza in bazy:
        try:
            sprawdz_blokade(baza)
            dlugie = dlugie_nazwy(baza)
        except BladBazy:
            continue
        if not dlugie:
            continue
        dlg = NazwyFormDialog(okno, baza, dlugie)
        if dlg.exec_() != QDialog.Accepted:
            _log(f'{baza}: pominięto poprawę za długich nazw form ochrony',
                 Qgis.Warning)
            continue
        zmiany = dlg.zmiany()
        try:
            zapisz_nazwy(baza, zmiany)
        except BladBazy as e:
            QMessageBox.critical(
                okno, _TYTUL, f'{os.path.basename(baza)}: {e}\n\nDo '
                f'poprawy: {e.rada}')
            continue
        zmienione[baza] = top.opis_zmian_nazw(zmiany)
        _log(f'{baza}: ' + '; '.join(zmienione[baza]))
    return zmienione


def kontrola_nazw(baza):
    """Nazwy form ochrony > 30 znaków -> BladBazy (Taksator przerwałby
    obliczenia w połowie)."""
    dlugie = dlugie_nazwy(baza)
    if dlugie:
        raise BladBazy('za długie nazwy form ochrony przyrody',
                       top.opis_dlugich_nazw(dlugie))


def _dao():
    import win32com.client
    return win32com.client.dynamic.Dispatch('DAO.DBEngine.120')


def kopia_robocza(baza, katalog):
    """Kopia bazy bez hasła w katalogu tymczasowym. Zwraca (kopia, hasło)."""
    kopia = os.path.join(katalog, 'baza.mdb')
    shutil.copy2(baza, kopia)
    silnik = _dao()
    haslo = _haslo_bazy(silnik, kopia)
    if haslo:
        db = silnik.OpenDatabase(kopia, True, False, f';pwd={haslo}')
        try:
            db.NewPassword(haslo, '')
        finally:
            db.Close()
    return kopia, haslo


def przywroc_haslo(kopia, haslo):
    if not haslo:
        return
    db = _dao().OpenDatabase(kopia, True, False)
    try:
        db.NewPassword('', haslo)
    finally:
        db.Close()


def _czytaj(strumien, kolejka):
    for linia in iter(strumien.readline, b''):
        kolejka.put(linia)
    kolejka.put(None)


def oblicz(exe, taksator, kopia, przerwij):
    """Pomocnik "oblicz" na kopii. przerwij() -> True zabija proces
    (Przerwano). Zwraca (status, uwagi, błędy, kod wyjścia)."""
    proc = tp._start(subprocess.Popen, [exe, taksator, 'oblicz', kopia],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    kolejka = queue.Queue()
    threading.Thread(target=_czytaj, args=(proc.stdout, kolejka),
                     daemon=True).start()
    linie, start = [], time.time()
    while True:
        try:
            linia = kolejka.get(timeout=0.2)
        except queue.Empty:
            linia = ''
        if linia is None:
            break
        if linia:
            linie.append(tp._tekst(linia))
        if przerwij():
            tp.zakoncz(proc)
            raise Przerwano()
        if time.time() - start > _LIMIT_S:
            tp.zakoncz(proc)
            raise BladBazy(f'obliczenia trwały ponad {_LIMIT_S // 60} min '
                           '- przerwane')
    proc.wait()
    status, uwagi, bledy = top.parsuj_wyjscie(linie)
    if not status and not bledy:
        # pomocnik padł bez komunikatu - ostatnie linie do dziennika
        _log('wyjście pomocnika:\n' + ''.join(linie[-30:]), Qgis.Critical)
    return status, uwagi, bledy, proc.returncode


def kontrola_wyniku(kopia):
    """Kompletność obliczeń na kopii -> (info, braki)."""
    b = Baza(kopia, pomin_blokade=True)
    try:
        if not b.polacz():
            return '', ['nie udało się otworzyć policzonej kopii']
        liczby = {}
        for tabela, _ in top.WYMAGANE:
            w = b.pobierz(f'select count(*) from [{tabela}]')
            liczby[tabela] = w[0][0] if w else 0
        w = b.pobierz('select count(*) from F_SUBAREA')
        wydzielen = w[0][0] if w else 0
        g = b.pobierz('select ETAT_OKW, ETAT_PKW, V_SZAC from F_GLOBAL')
    finally:
        b.zamknij()
    info = ''
    if g:
        info = (f'etat OKW {g[0][0]} m3, etat PKW {g[0][1]} m3, zapas '
                f'{g[0][2]} m3, etaty obrębów: {liczby.get("F_ETAT", 0)}')
    return info, top.braki_wyniku(liczby, wydzielen)


def podmien(baza, kopia):
    """Kopia policzona -> w miejsce bazy (przez plik obok + os.replace,
    żeby przerwane kopiowanie nie uszkodziło bazy)."""
    sprawdz_blokade(baza)
    obok = baza + '.obliczenia.tmp'
    shutil.copy2(kopia, obok)
    try:
        os.replace(obok, baza)
    except OSError as e:
        try:
            os.remove(obok)
        except OSError:
            pass
        raise BladBazy(f'nie udało się podmienić bazy: {e}',
                       'Zamknij bazę we wszystkich programach i policz '
                       'ponownie (baza nie została zmieniona).')


def policz_baze(baza, exe, taksator, okno, etap, przerwij, ustawienia=None):
    """Jedna baza; wynik {baza, ok, blad, rada, uwagi, info}. ustawienia
    (z okna, różne od bazy) - wpisywane do kopii przed obliczeniami."""
    w = {'baza': baza, 'ok': False, 'blad': '', 'rada': '', 'uwagi': [],
         'info': ''}
    tmp = tempfile.mkdtemp(prefix='lasr_obl_')
    try:
        etap('kontrola bazy')
        sprawdz_blokade(baza)
        kontrola_nazw(baza)
        etap('kopia robocza')
        kopia, haslo = kopia_robocza(baza, tmp)
        wersja, wymagana = tp.wersja_bazy(exe, taksator, kopia)
        if wersja > wymagana:
            raise BladBazy(
                f'baza ma nowszą strukturę ({wersja}) niż obsługuje '
                f'zainstalowany Taksator ({wymagana})',
                'Zaktualizuj Taksatora PU i policz ponownie.')
        if wersja < wymagana:
            if QMessageBox.question(
                    okno, _TYTUL,
                    f'Baza:\n{baza}\n\nma strukturę {wersja}, a Taksator '
                    f'PU wymaga {wymagana}. Obliczenia wymagają '
                    'aktualizacji struktury - po niej baza otworzy się '
                    'tylko w Taksatorze PU w tej lub nowszej wersji.\n\n'
                    'Zaktualizować strukturę i policzyć?',
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes) != QMessageBox.Yes:
                raise BladBazy(
                    f'struktura bazy {wersja} starsza niż wymaga Taksator '
                    f'({wymagana}) - aktualizacja odrzucona',
                    'Otwórz bazę w Taksatorze PU (zaktualizuje strukturę) '
                    'albo zgódź się na aktualizację przy obliczeniach.')
            etap(f'aktualizacja struktury {wersja} -> {wymagana}')
            przed, po = tp.aktualizuj_baze(exe, taksator, kopia)
            if po < wymagana:
                raise BladBazy(f'nie udało się zaktualizować struktury '
                               f'bazy ({przed} -> {po})')
            w['uwagi'].append(f'struktura bazy zaktualizowana {przed} -> '
                              f'{po}')
        if ustawienia:
            etap('zapis ustawień bazy')
            zapisz_ustawienia(kopia, ustawienia)
            w['uwagi'].append('zapisano ustawienia bazy: ' +
                              top.opis_ustawien(ustawienia))
        etap('obliczenia Taksatora (ok. 1 min)')
        status, uwagi, bledy, kod = oblicz(exe, taksator, kopia, przerwij)
        w['uwagi'] += uwagi
        if bledy:
            raise BladBazy('; '.join(bledy))
        if status != 'Success' or kod != 0:
            raise BladBazy(f'obliczenia zakończone statusem {status or "?"}'
                           f' (kod {kod})' +
                           (': ' + '; '.join(uwagi) if uwagi else ''))
        etap('kontrola wyniku')
        w['info'], braki = kontrola_wyniku(kopia)
        if braki:
            raise BladBazy('obliczenia niepełne: ' + ', '.join(braki))
        przywroc_haslo(kopia, haslo)
        etap('kopia bezpieczeństwa i zapis')
        if not zrob_kopie_manipulacyjna(baza, [], 'obliczenia_koncowe'):
            raise BladBazy('nie udało się zrobić kopii bezpieczeństwa bazy',
                           'Sprawdź miejsce na dysku i prawa zapisu w '
                           'folderze bazy (Kopie_manipulacyjne).')
        podmien(baza, kopia)
        w['ok'] = True
    except Przerwano:
        raise
    except BladBazy as e:
        w['blad'], w['rada'] = str(e), e.rada
    except tp.BladPomocnika as e:
        w['blad'], w['rada'] = str(e), top.podpowiedz(str(e))
    except Exception as e:
        _log(f'{baza}: {e}\n' + traceback.format_exc(), Qgis.Critical)
        w['blad'], w['rada'] = str(e), top.podpowiedz(str(e))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if w['blad']:
        _log(f'BŁĄD {baza}: {w["blad"]} | Do poprawy: {w["rada"]}',
             Qgis.Critical)
    else:
        _log(f'OK {baza}: {w["info"]}')
    return w


def _pokaz_koniec(iface, wyniki, raport):
    zle = [w for w in wyniki if not w['ok']]
    uwagi = [w for w in wyniki if w['ok'] and w['uwagi']]
    czesci = []
    if zle:
        czesci.append(f'NIE POLICZONO {len(zle)} z {len(wyniki)} baz - '
                      'te bazy NIE zostały zmienione:')
        for w in zle:
            czesci.append(f'\n{os.path.basename(w["baza"])}\n  Błąd: '
                          f'{w["blad"]}\n  Do poprawy: {w["rada"]}')
    ok = [w for w in wyniki if w['ok']]
    if ok:
        czesci.append(f'\nPoliczono {len(ok)} z {len(wyniki)} baz:')
        for w in ok:
            czesci.append(f'  {os.path.basename(w["baza"])}: {w["info"]}')
    if uwagi:
        czesci.append('\nUwagi Taksatora (bazy policzone) - szczegóły '
                      'w raporcie.')
    msg = QMessageBox(iface.mainWindow())
    msg.setIcon(QMessageBox.Critical if zle else
                QMessageBox.Warning if uwagi else QMessageBox.Information)
    msg.setWindowTitle(_TYTUL)
    msg.setText('\n'.join(czesci))
    msg.addButton('Zamknij', QMessageBox.RejectRole)
    pokaz = msg.addButton('Pokaż raport', QMessageBox.AcceptRole)
    msg.exec_()
    if msg.clickedButton() == pokaz and platform.system()[:3] == 'Win':
        os.startfile(raport)
    if zle:
        iface.messageBar().pushMessage(
            _TYTUL, f'NIE POLICZONO {len(zle)} z {len(wyniki)} baz - '
            f'patrz raport {raport}', Qgis.Critical, 0)
    else:
        iface.messageBar().pushSuccess(
            _TYTUL, f'Policzono bazy: {len(ok)}')


def uruchom(iface):  # noqa
    okno = iface.mainWindow()
    dlg = ObliczeniaDialog(okno, QgsSettings().value(_KLUCZ_BAZY, '') or '')
    if dlg.exec_() != QDialog.Accepted:
        return
    zadania = dlg.zadania()
    bazy = [b for b, _ in zadania]
    QgsSettings().setValue(_KLUCZ_BAZY, bazy[0])

    zmiany_nazw = popraw_nazwy(okno, bazy)
    ogolna, sulmn = dlg.kontrole()
    kontrola = {}
    if ogolna or sulmn:
        from . import tpu_kontrola
        kontrola = tpu_kontrola.popraw_defekty(okno, bazy, ogolna, sulmn)

    taksator = tp.katalog_taksatora()
    if not taksator:
        QMessageBox.critical(
            okno, _TYTUL, 'Nie znaleziono zainstalowanego Taksatora PU '
            '(ReportsHelper.dll).\n\nDo poprawy: zainstaluj Taksatora PU '
            '(2.0.56 lub nowszy) i uruchom ponownie. Bazy nie zostały '
            'zmienione.')
        return

    pd = QProgressDialog('', 'Przerwij', 0, 0, okno)
    pd.setWindowTitle(_TYTUL)
    pd.setWindowModality(Qt.WindowModal)
    pd.setMinimumDuration(0)
    pd.show()
    QApplication.processEvents()

    def przerwij():
        QApplication.processEvents()
        return pd.wasCanceled()

    start = time.time()
    wyniki = []
    try:
        pd.setLabelText('Przygotowanie pomocnika Taksatora...')
        QApplication.processEvents()
        try:
            exe = tp.kompiluj_pomocnika()
        except tp.BladPomocnika as e:
            pd.close()
            QMessageBox.critical(
                okno, _TYTUL, f'Nie udało się przygotować pomocnika '
                f'Taksatora:\n{e}\n\nDo poprawy: sprawdź, czy jest .NET '
                'Framework 4 (csc.exe), i uruchom ponownie. Bazy nie zostały '
                'zmienione.')
            return
        for i, (baza, ustawienia) in enumerate(zadania, 1):
            def etap(tekst, i=i, baza=baza):
                pd.setLabelText(f'Baza {i}/{len(bazy)}: '
                                f'{os.path.basename(baza)}\n{tekst}...')
                if przerwij():
                    raise Przerwano()
            wyniki.append(policz_baze(baza, exe, taksator, pd, etap,
                                      przerwij, ustawienia))
            wyniki[-1]['kontrola'] = kontrola.get(baza, [])
            if baza in zmiany_nazw:
                wyniki[-1]['info'] = '; '.join(
                    x for x in [wyniki[-1].get('info')] +
                    zmiany_nazw[baza] if x)
    except Przerwano:
        pass
    pd.close()
    przerwane = len(wyniki) < len(bazy)
    for baza in bazy[len(wyniki):]:
        wyniki.append({'baza': baza, 'ok': False, 'uwagi': [], 'info': '',
                       'blad': 'przerwano przez użytkownika',
                       'rada': 'Uruchom obliczenia ponownie dla tej bazy.'})

    tekst = top.tekst_raportu(wyniki, taksator, time.time() - start)
    raport = os.path.join(os.path.dirname(bazy[0]),
                          f'obliczenia_koncowe_{znacznik()}.txt')
    try:
        with open(raport, 'w', encoding='utf-8') as f:
            f.write(tekst)
    except OSError as e:
        _log(f'nie zapisano raportu {raport}: {e}', Qgis.Warning)
    if przerwane:
        _log('przerwano przez użytkownika', Qgis.Warning)
    _pokaz_koniec(iface, wyniki, raport)
