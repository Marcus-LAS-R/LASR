"""Podgląd/Edycja opisu taksacyjnego - zakotwiczony panel połączenia z
bazą (PanelOpisu) + pływające okno karty opisu wydzielenia (OknoOpisu) w
układzie jak w Taksatorze (Opis wydzielenia / Opis drzewostanu: warstwy +
gatunki / Wskazania gospodarcze / Informacje różne).

Panel otwarty = baza podłączona:
- w panelu wybór warstwy wydzieleń (domyślnie WYDZ, pole ADR_LES) i
  "Połącz bazę..." (jawny wybór .mdb); zamknięcie panelu albo "Rozłącz"
  zamyka kartę i rozłącza bazę; zamknięcie samej karty bazy nie rozłącza,
- plik blokady .ldb/.laccdb obok bazy (baza otwarta np. w Taksatorze) ->
  tryb tylko do podglądu (sprawdzane przed własnym połączeniem, które też
  tworzy .ldb),
- kontrola zgodności warstwa-baza (raport, praca możliwa dalej),
- zaznaczenie jednego wydzielenia na warstwie otwiera/przełącza kartę,
- edytowalne: "Opis wydzielenia" (F_SUBAREA, cechy F_AROD_STAND_PEC i TD =
  F_AROD_GOAL typ 'D' - jako osobne wiersze, jak w Taksatorze) i
  "Informacje różne" (SUBAREA_INFO); warstwy i gatunki (krok 3a: reguły,
  sortowanie i plan zapisu w opis_warstwy.py); zabiegi edytowalne (niżej),
- pola kodów: rozwijana lista albo wpisanie kodu lub numeru jak w
  Taksatorze (SO albo 1, D-STAN albo 92) - numery ze słowników TEJ bazy
  (kolumny *_NR, dla gatunków BUL_SPECIES_NR; numery rodzaju powierzchni
  różnią się między bazami),
- w DRZEW masa <-> zadrzewienie wzorem F3 Aktualizacji UPUL: wpisanie
  masy przelicza Zd, nadpisanie Zd przelicza masy, zmiana gatunku,
  udziału, wieku lub bonitacji - masę tego gatunku (Zd bez zmian);
  przyrost nie jest liczony (robi to Taksator PU),
- zapis pojedynczego wydzielenia w jednej transakcji; pakiet kopii (baza +
  pliki warstwy wydzieleń, Kopie_manipulacyjne/edycja_opisu_<czas>/) raz
  na połączenie i na żądanie ("Zapisz kopię bazy"), trzymane 5 ostatnich;
  pierwsza kopia sesji oznaczona PIERWOTNA, z osobnym limitem 5,
- dziennik zmian Raporty/<baza>_dziennik_edycji.csv (pole przed/po, a przy
  usunięciu wydzielenia pełna zawartość jego rekordów jako JSON),
- usuwanie wydzielenia z bazy (Baza.usun_rekordy; TD, cechy, PNSW,
  rozliczenie znikają kaskadowo) - geometria warstw bez zmian, poligon
  oznaczany na warstwie pamięci "Opis - usunięte z bazy",
- okno karty tylko rośnie (maks. 90% ekranu, powyżej - przewijanie),
- pasek adresu karty (opis_adres.py): edytowalne obręb / grupa / oddział /
  wydzielenie -> adres leśny na żywo (do skopiowania); zmiana =
  przeadresowanie w F_ARODES przy "Zapisz" (w tej samej transakcji,
  brakujący ODDZ dopisywany, pusty stary ODDZ/L-CTWO usuwany); adres
  istniejącego Lz oddziału (pole adresu na pomarańczowo) - "Zapisz"
  dołącza wydzielenie do tego Lz (wymaga rodzaju pow. LZ-Ł; pytanie z
  ostrzeżeniem, kopia sesji): powierzchnia i użytki na Lz, poligony z
  adresem wydzielenia dostają adres Lz, opis wydzielenia usuwany (migawka
  w dzienniku); przed dołączeniem kontrola, czy wszystkie poligony Lz
  (obecne i dołączane) leżą w jednym oddziale warstwy ODDZ - inaczej
  alert i brak zapisu; Lz tego oddziału w innej grupie - tylko
  ostrzeżenie,
- "Dodaj nowe wydzielenie" (panel): karta nowego wydzielenia dla
  zaznaczonego poligonu - gmina/obręb/oddział z położenia na warstwie ODDZ
  (>= 99% pow.), grupa z dotychczasowego adresu poligonu albo 10, następna
  wolna litera (pomija też litery z ADR_LES innych poligonów); poligon z
  adresem - pytanie Nadpisać?; zapis F_ARODES + F_SUBAREA + opis po
  "Zapisz", potem adres (ADR_LES + pola składowe) do poligonu w buforze
  edycji warstwy (bez zapisu warstwy); adres już na innym poligonie -
  ostrzeżenie; przeadresowanie - poligon bez zmian, adres do zaznaczonego
  poligonu przyciskiem "Zaadresuj poligon" (obok adresu w pasku: jeden
  zaznaczony poligon, adres zapisany w bazie; adres na innym poligonie -
  pytanie Tak/Nie),
- opis wydzielenia: podpowiedź TD z TSL (opis_warstwy.TD_DLA_TSL, Enter
  przyjmuje kolejne gatunki), ↓ w polu z listą otwiera listę,
- "Dodaj zabiegi" (+ "pozyskanie +X%"): generator jak "Dopisz/sprawdź
  zabiegi" w trybie Dopisz (bez Janczulewicza) na stanie karty
  (opis_zabiegi.py): zabiegi karty planowane od nowa, do bazy po "Zapisz",
- wskazania gospodarcze edytowalne (kod czynności, pilność, % pow. <-> pow.,
  % grub., ✕, nowy wiersz), zapis razem z opisem; masa liczona w TPU,
- "Pobierz opis BDL": krzyżyk na mapie, opis wskazanego wydzielenia z BDL
  zastępuje opis na karcie, wiek, wymiary i masa przeliczone ze stanu BDL na
  bieżący rok (opis_bdl.py); adres, pow., PNSW, zabiegi, Informacje różne
  bez zmian, do bazy po "Zapisz",
- "Lista wydzieleń" (panel, opis_lista.py): filtry, sortowanie, wczytanie
  do karty także wydzielenia bez poligonu,
- zakładka "Rozliczenie powierzchni" (opis_rozliczenie.py): użytki jak
  w Taksatorze, rozliczenie tylko użytków tego wydzielenia,
- zakładka "Ewidencja" (opis_ewidencja.py): działki, jednostki rejestrowe
  i właściciele wydzielenia, wyszukiwarka właściciela i działki; tylko odczyt,
  pasek funkcji wyszarzony,
- PNSW (F_AROD_SPEC_AREA + gatunki F_SPECIES_SPAREA, opis_pnsw.py): rodzaj,
  położenie, pow. wpisywana ręcznie, gatunki z wiekiem w osobnych wierszach
  pod PNSW (jak cechy/TD), ✕ usuwa PNSW; numery stałe (dziury po
  usuniętych, nowy = max + 1); kontrole tylko ostrzegają.
"""
import copy
import csv
import html
import json
import os
import re
import shutil
import textwrap
from collections import Counter
from datetime import datetime

from PyQt5 import sip
from PyQt5.QtCore import (
    QEvent, QPoint, QRegExp, QSettings, Qt, QTimer, pyqtSignal,
)
from PyQt5.QtGui import (
    QBrush, QColor, QCursor, QDoubleValidator, QFont, QFontDatabase,
    QFontMetrics, QIntValidator, QKeySequence, QRegExpValidator,
)
from PyQt5.QtWidgets import (
    QAbstractItemDelegate, QAbstractItemView, QApplication, QComboBox,
    QCompleter, QDialog, QDockWidget, QMenu, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QScrollArea, QShortcut, QSizePolicy, QSpinBox, QStyledItemDelegate,
    QTableWidget, QTableWidgetItem,
    QTabWidget, QToolButton, QVBoxLayout, QWidget,
)
from .przyciski import QDialogButtonBox, QMessageBox
from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsExpression,
    QgsFeature, QgsFeatureRequest,
    QgsField, QgsFillSymbol, QgsGeometry, QgsProject, QgsRectangle,
    QgsVectorLayer, QgsWkbTypes,
)
from qgis.gui import QgsMapTool
from PyQt5.QtCore import QVariant

from . import klepanie, waypointy
from . import kopie_manipulacyjne
from . import opis_adres as oa
from . import opis_bdl
from . import opis_lista
from . import opis_rozliczenie
from .opis_ewidencja import WidokEwidencji
from . import opis_pnsw as opn
from . import opis_warstwy as ow
from .baza_wrapper import Baza, zajmij_baze, zwolnij_baze
from .warstwa_opisow_dock import PRESETY_INF_ROZNE
from .baza_dopisz_opisy_taks import INFO_LZ
from .waypointy import katalog_raportow
from .funkcje import etykiety_warstw, indeks_domyslnej, katalog_startowy

# frazy Informacji różnych w Edytorze: wspólne z generatorem (INNE WYL,
# opis_stl.POKRYWA_INNE_WYL) + frazy tylko dla drzewostanów
FRAZY_INF_ROZNE = PRESETY_INF_ROZNE + [
    ('Lukowaty', 'Drzewostan miejscami lukowaty'),
]

# obramowanie panelu (format: nazwa obiektu ramki) - półprzezroczysty szary
# widoczny w jasnym i ciemnym motywie
RAMKA_PANELU = ('QFrame#{0} {{ border: 1px solid rgba(128, 128, 128, 170); '
                'border-radius: 3px; }}')

SZARY = QColor(225, 225, 225)
ZMIENIONE = QColor(214, 234, 255)   # zmienione, niezapisane
BLEDNE = QColor(255, 196, 196)      # reguła twarda - ostrzeżenie przy zapisie
OSTRZEGAWCZE = QColor(255, 240, 170)  # ostrzeżenie - zapis możliwy
MAX_INFO = 255  # F_SUBAREA.SUBAREA_INFO VARCHAR(255)
RODZAJ_INNE_WYL = 'INNE WYL'  # podgląd PPM pokazuje wtedy Informacje różne
RODZAJ_LZ = 'LZ-Ł'  # wpisanie dopisuje INFO_LZ do Informacji różnych
# Enter po tych rodzajach pow. przeskakuje od razu do TSL
RODZAJE_OD_RAZU_DO_TSL = {RODZAJ_INNE_WYL, 'SUKCESJA'}
ODSTEP_TYTULU = ' ' * 24  # paski tytułu nie zawijają ani nie skracają spacji

# pole -> (tabela słownika, kolumna kodu, kolumna nazwy, kolumna numeru)
SLOWNIKI = {
    'AREA_TYPE_CD': ('F_AREA_TYPE_DIC', 'area_type_cd', 'area_type_name',
                     'area_type_nr'),
    'FOREST_PEC_CD': ('F_FOREST_PEC_DIC', 'FOREST_PEC_CD', 'FOREST_PEC_NAME',
                      'FOREST_PEC_NR'),
    'STAND_STRUCT_CD': ('F_STAND_STRUCT_DIC', 'STAND_STRUCT_CD',
                        'STAND_STRUCT_NAME', 'STAND_STRUCT_NR'),
    'DAMAGE_DEGREE_CD': ('F_DAMAGE_DEGR_DIC', 'DAMAGE_DEGREE_CD',
                         'DAMAGE_DEGREE_NAME', 'DAMAGE_DEGREE_NR'),
    'CAUSE_CD': ('F_END_CAUSE_DIC', 'CAUSE_CD', 'CAUSE_NAME', 'CAUSE_NR'),
    'SITE_TYPE_CD': ('F_SITE_TYPE_DIC', 'SITE_TYPE_CD', 'SITE_TYPE_NAME',
                     'SITE_TYPE_NR'),
    'VEG_COVER_CD': ('F_VEG_COVER_DIC', 'VEG_COVER_CD', 'VEG_COVER_NAME',
                     'VEG_COVER_NR'),
    'SPECIES_CD': ('F_TREE_SPECIES', 'SPECIES_CD', 'SPECIES_NAME',
                   'BUL_SPECIES_NR'),
    'PART_CD': ('F_PART_DIC', 'PART_CD', 'PART_NAME', 'PART_NR'),
    'SITE_CLASS_CD': ('F_SITE_CLASS_DIC', 'SITE_CLASS_CD', 'SITE_CLASS_NAME',
                      'SITE_CLASS_NR'),
    'MIXTURE_CD': ('F_MIXTURE_DIC', 'MIXTURE_CD', 'MIXTURE_NAME',
                   'MIXTURE_NR'),
    'DENSITY_CD': ('F_DENSITY_DIC', 'DENSITY_CD', 'DENSITY_NAME',
                   'DENSITY_NR'),
    'STOREY_CD': ('F_STOREY_DIC', 'STOREY_CD', 'STOREY_NAME', 'STOREY_NR'),
    'MEASURE_CD': ('F_MEASURE', 'measure_cd', 'measure_name', 'measure_nr'),
    'SPECIAL_AREA_CD': ('F_SPECIALAREA_DIC', 'SPECIAL_AREA_CD',
                        'SPECIAL_AREA_NAME', 'SPECIAL_AREA_NR'),
    'LOCATION_CD': ('F_LOCATION_DIC', 'LOCATION_CD', 'LOCATION_NAME',
                    'LOCATION_NR'),
}

# górny wiersz: (nagłówek, pole, typ, słownik)
# typ: 'kod' - jeden kod, 'lista' - kilka kodów w osobnych wierszach,
# 'liczba'. Szerokości liczone z najdłuższego kodu (_szerokosci_opisu).
KOLUMNY_OPIS = [
    ('Rodz.\npow.', 'AREA_TYPE_CD', 'kod', 'AREA_TYPE_CD'),
    ('Cecha\ndrzewost.', 'FOREST_PEC_CD', 'lista', 'FOREST_PEC_CD'),
    ('Budowa\npion.', 'STAND_STRUCT_CD', 'kod', 'STAND_STRUCT_CD'),
    ('Stopień\nuszk.', 'DAMAGE_DEGREE_CD', 'kod', 'DAMAGE_DEGREE_CD'),
    ('Gł. przycz.\nzagr.', 'CAUSE_CD', 'kod', 'CAUSE_CD'),
    ('TSL', 'SITE_TYPE_CD', 'kod', 'SITE_TYPE_CD'),
    ('TD', 'TD', 'lista', 'SPECIES_CD'),
    ('Typ\npokrywy', 'VEG_COVER_CD', 'kod', 'VEG_COVER_CD'),
    ('Drewno\nmartwe', 'DEAD_WOOD', 'liczba', None),
]
POLA_SUBAREA = [
    'AREA_TYPE_CD', 'STAND_STRUCT_CD', 'DAMAGE_DEGREE_CD', 'CAUSE_CD',
    'SITE_TYPE_CD', 'VEG_COVER_CD', 'DEAD_WOOD', 'SUBAREA_INFO',
]

# warstwa i gatunki: (nagłówek, pole, typ edytora, słownik, miejsca po
# przecinku przy wyświetlaniu, szerokość); typ: 'kod', 'calk', 'liczba'.
# Zagęszczenie, lokalizacja, jakość techniczna i hodowlana pominięte - w
# danych Taksatora nieużywane (0%, krok 2).
KOLUMNY_WARSTWY = [
    ('Zmiesz.', 'MIXTURE_CD', 'kod', 'MIXTURE_CD', None, 62),
    ('Zwarcie', 'DENSITY_CD', 'kod', 'DENSITY_CD', None, 62),
    ('Zd.', 'STANDDENSITY_INDEX', 'liczba', None, 1, 46),
]
# pola gatunku, od których zależy masa z Zd (DRZEW) - Enter na nich przy
# pustej masie ją uzupełnia
POLA_WSKAZUJACE_MASE = ('SPECIES_CD', 'PART_CD', 'SPECIES_AGE',
                        'SITE_CLASS_CD')
KOLUMNY_GATUNKI = [
    ('Kod', 'SPECIES_CD', 'kod', 'SPECIES_CD', None, 72),
    ('Udział', 'PART_CD', 'kod', 'PART_CD', None, 58),
    ('Wiek', 'SPECIES_AGE', 'calk', None, 0, 42),
    ('D 13', 'BHD', 'calk', None, 0, 42),
    ('Wys.', 'HEIGHT', 'calk', None, 0, 42),
    ('Bonit.', 'SITE_CLASS_CD', 'kod', 'SITE_CLASS_CD', None, 54),
    ('Zasob.', 'VOLUME', 'liczba', None, 0, 55),
]
# wskazania gospodarcze: (nagłówek, pole, typ, słownik, miejsca, szerokość);
# typ: 'kod' (lista), 'calk', 'liczba', 'przelacz' (klik zmienia T/N),
# 'tylko' (masa liczona w TPU - bez edycji)
KOLUMNY_ZABIEGI = [
    ('Grupa\nczynności', 'MEASURE_CD', 'kod', 'MEASURE_CD', None, 80),
    ('Pilność\nzabiegu', 'URGENCY', 'przelacz', None, 'bool', 55),
    ('% pow.\nwydz.', 'PROC_AREA', 'calk', None, 0, 50),
    ('Pow.', 'CUTTING_AREA', 'liczba', None, 4, 60),
    ('% grub.', 'LARGE_TIMBER_PERC', 'calk', None, 0, 50),
    ('m3 grub.', 'LARGE_TIMBER_VALUE', 'tylko', None, 0, 60),
]
POLA_ZABIEGU = [k[1] for k in KOLUMNY_ZABIEGI]
EDYTOWALNE_ZABIEGU = [i for i, k in enumerate(KOLUMNY_ZABIEGI)
                      if k[2] in ('kod', 'calk', 'liczba')]
# PNSW: (nagłówek, pole, typ, słownik, miejsca, szerokość); pierwszy wiersz
# PNSW - jego pola i pierwszy gatunek, kolejne gatunki w wierszach pod nim
KOLUMNY_PNSW = [
    ('Nr', 'NR', 'tylko', None, 0, 28),
    ('Rodzaj', 'SPECIAL_AREA_CD', 'kod', 'SPECIAL_AREA_CD', None, 80),
    ('Położ.', 'LOCATION_CD', 'kod', 'LOCATION_CD', None, 52),
    ('Pow.', 'SPECIAL_AREA', 'liczba', None, 4, 60),
    ('Gatunek', 'SPECIES_CD', 'kod', 'SPECIES_CD', None, 72),
    ('Wiek', 'SP_AGE', 'calk', None, 0, 42),
]


NAZWA_KOPII = 'edycja_opisu'
ILE_KOPII = 5  # tyle ostatnich pakietów kopii Edytora zostaje na dysku
# pierwsza kopia sesji (od Połącz do Rozłącz): stan sprzed wszystkich zmian,
# poza rotacją zwykłych kopii, z własnym limitem
NAZWA_KOPII_PIERWOTNEJ = NAZWA_KOPII + '_PIERWOTNA'
ILE_KOPII_PIERWOTNYCH = 5
NAZWA_BEZ_OPISU = 'WYDZ bez opisu w bazie'
# nowe wydzielenie: część poligonu w jednym oddziale warstwy ODDZ (jak
# baza_przeliterkuj.PROG_W_ODDZ)
PROG_W_ODDZ = 0.99
# tabele z rekordami wydzielenia (V_TABLE_FIELD_KEY_RELATION) - do migawki
# w dzienniku przed usunięciem
TABELE_WYDZIELENIA = [
    'F_ARODES', 'F_SUBAREA', 'F_AROD_STOREY', 'F_STOREY_SPECIES',
    'F_AROD_CUE', 'F_AROD_GOAL', 'F_AROD_STAND_PEC', 'F_AROD_SPEC_AREA',
    'F_SPECIES_SPAREA', 'F_AROD_LAND_USE', 'F_AROD_CATEGORY',
    'F_AROD_DAMAGE', 'F_AROD_PHENOMENA', 'F_AROD_SOIL_SPEC', 'F_SET',
    'F_ERROR_HEAD',
]


# ---------------------------------------------------------------- pomocnicze

def _pusty(v):
    return v is None or str(v).strip() in ('', 'NULL', 'None')


def _txt(v):
    return '' if _pusty(v) else str(v).strip()


def skrot_klepania(event):
    """Alt+Enter / Alt+Backspace - zapisz kartę i dalej (klepanie). Pola
    tekstowe przejmują Alt+Backspace (cofnij w Windows) - dlatego filtry
    odrzucają dla nich ShortcutOverride."""
    return (event.modifiers() & ~Qt.KeypadModifier) == Qt.AltModifier and \
        event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Backspace)


def _fmt(v, miejsca):
    """Liczba po polsku (przecinek) z podaną liczbą miejsc po przecinku,
    tekst bez zmian, None -> ''."""
    if _pusty(v):
        return ''
    if miejsca is None:
        return str(v).strip()
    if miejsca == 'bool':
        # URGENCY w bazie: 'T' = pilny, 'N' = zwykły
        return '☑' if str(v).strip().upper() in ('T', '1', 'TRUE') else '☐'
    try:
        return f'{float(v):.{miejsca}f}'.replace('.', ',')
    except (TypeError, ValueError):
        return str(v)


def _nr_txt(nr):
    try:
        f = float(nr)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(nr).strip()


def sciezka_dziennika(baza_sc):
    """<folder bazy>/Raporty/<baza>_dziennik_edycji.csv."""
    katalog, plik = os.path.split(os.path.abspath(baza_sc))
    return os.path.join(katalog_raportow(katalog),
                        os.path.splitext(plik)[0] + '_dziennik_edycji.csv')


def _przenies_stary_dziennik(baza_sc, sc):
    """Dziennik sprzed przeniesienia do Raporty (leżał obok bazy) trafia tam
    przy pierwszym zapisie, żeby historia się nie rozdzieliła."""
    stary = os.path.splitext(baza_sc)[0] + '_dziennik_edycji.csv'
    if os.path.isfile(stary) and not os.path.isfile(sc):
        os.replace(stary, sc)


def _dziennik_txt(v):
    if isinstance(v, list):
        return ', '.join(v)
    return '' if v is None else str(v)


def dopisz_do_dziennika(baza_sc, wiersze):
    """wiersze: (adr_les, operacja, pole, przed, po). CSV ';' z BOM (Excel)
    w folderze Raporty obok bazy. Zwraca False przy błędzie zapisu (zapis do
    bazy już się odbył - to tylko ostrzeżenie)."""
    czas = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    uzytkownik = os.environ.get('USERNAME', '')
    try:
        sc = sciezka_dziennika(baza_sc)
        _przenies_stary_dziennik(os.path.abspath(baza_sc), sc)
        nowy = not os.path.isfile(sc)
        with open(sc, 'a', newline='',
                  encoding='utf-8-sig' if nowy else 'utf-8') as f:
            w = csv.writer(f, delimiter=';')
            if nowy:
                w.writerow(['czas', 'uzytkownik', 'adr_les', 'operacja',
                            'pole', 'przed', 'po'])
            for adr, operacja, pole, przed, po in wiersze:
                w.writerow([czas, uzytkownik, adr, operacja, pole,
                            _dziennik_txt(przed), _dziennik_txt(po)])
        return True
    except OSError:
        return False


def _plik_blokady(baza_sc):
    rdzen = os.path.splitext(baza_sc)[0]
    for ext in ('.ldb', '.laccdb'):
        if os.path.isfile(rdzen + ext):
            return rdzen + ext
    return None


class Slownik:
    """Kody słownika bazy z nazwami i numerami (jak w Taksatorze: SO=1).
    Numer jest wyłączany, jeśli któryś numer jest jednocześnie kodem innej
    pozycji tego słownika (np. stopień uszkodzeń '0'/'1') - wtedy
    wpisana liczba zawsze oznacza kod."""

    def __init__(self, wiersze):
        self.kody = []
        self.nazwy = {}
        self.nr_kod = {}
        self.kod_nr = {}
        for kod, nazwa, nr in wiersze:
            if _pusty(kod):
                continue
            kod = str(kod).strip()
            self.kody.append(kod)
            self.nazwy[kod] = _txt(nazwa)
            if not _pusty(nr):
                n = _nr_txt(nr)
                self.nr_kod[n] = kod
                self.kod_nr[kod] = n
        self.numery = not any(
            n in self.nazwy and k != n for n, k in self.nr_kod.items())
        self._upper = {}
        for k in self.kody:
            self._upper.setdefault(k.upper(), []).append(k)

    def rozwiaz(self, tekst):
        """Kod dla wpisanego tekstu (kod, kod małymi literami, numer albo
        pozycja z listy "KOD | nr") albo None."""
        t = str(tekst).split(' | ')[0].strip()
        if t in self.nazwy:
            return t
        kand = self._upper.get(t.upper(), [])
        if len(kand) == 1:
            return kand[0]
        if self.numery and t.isdigit() and t in self.nr_kod:
            return self.nr_kod[t]
        return None

    def pozycja(self, kod):
        """Tekst pozycji na liście/w podpowiedzi: "KOD | nr" (bez nazwy);
        numer równy kodowi (udziały: 9 | 9) - sam kod."""
        nr = self.kod_nr.get(kod) if self.numery else None
        return f'{kod} | {nr}' if nr and str(nr) != kod else kod

    def pozycje(self):
        return [self.pozycja(k) for k in self.kody]

    def opis(self, kod):
        if not kod:
            return ''
        nr = self.kod_nr.get(kod)
        dop = f' (nr {nr})' if nr and self.numery and str(nr) != kod else ''
        return f'{kod} - {self.nazwy.get(kod, "?")}{dop}'


def _int(v):
    return None if _pusty(v) else int(round(float(v)))


def _float(v, miejsca=None):
    if _pusty(v):
        return None
    f = float(v)
    return round(f, miejsca) if miejsca is not None else f


def _model_zabiegu(z):
    """Zabieg z F_AROD_CUE jako słownik karty; '_BAZA' - kod w bazie (None
    = nowy, dopisywany przy zapisie)."""
    kod = _txt(z.get('MEASURE_CD'))
    return {
        'MEASURE_CD': kod,
        'URGENCY': 'T' if _txt(z.get('URGENCY')).upper() == 'T' else 'N',
        'PROC_AREA': _int(z.get('PROC_AREA')),
        'CUTTING_AREA': _float(z.get('CUTTING_AREA'), 4),
        'LARGE_TIMBER_PERC': _int(z.get('LARGE_TIMBER_PERC')),
        'LARGE_TIMBER_VALUE': _int(z.get('LARGE_TIMBER_VALUE')),
        '_BAZA': kod,
    }


def plan_zapisu_zabiegow(aid, stare, nowe):
    """[(sql, parametry)] zmian F_AROD_CUE: najpierw usunięcia (usunięte
    zabiegi i stare wiersze zabiegów ze zmienionym kodem - kody tymczasowe
    łamią relację z F_MEASURE), potem pola i kolejność pozostałych
    (CUE_RANK_ORDER = pozycja na liście), na końcu dopisania (nowe i ze
    zmienionym kodem - zamiana A <-> B działa, bo usunięcia są wcześniej).
    Masa (LARGE_TIMBER_VALUE) nie jest przeliczana - liczy ją TPU."""
    plan = []
    bez_zmian_kodu = {z['_BAZA'] for z in nowe
                      if z['_BAZA'] and z['_BAZA'] == z['MEASURE_CD']}
    for z in stare:
        if z['_BAZA'] not in bez_zmian_kodu:
            plan.append(('delete from F_AROD_CUE where ARODES_INT_NUM = ? '
                         'and MEASURE_CD = ?', (aid, z['_BAZA'])))
    for rank, z in enumerate(nowe, 1):
        wart = (z['URGENCY'], z['CUTTING_AREA'], z['PROC_AREA'],
                z['LARGE_TIMBER_PERC'])
        if z['_BAZA'] in bez_zmian_kodu:
            plan.append(('update F_AROD_CUE set URGENCY = ?, CUTTING_AREA = '
                         '?, PROC_AREA = ?, LARGE_TIMBER_PERC = ?, '
                         'CUE_RANK_ORDER = ? where ARODES_INT_NUM = ? and '
                         'MEASURE_CD = ?',
                         (*wart, rank, aid, z['MEASURE_CD'])))
    for rank, z in enumerate(nowe, 1):
        if z['_BAZA'] not in bez_zmian_kodu:
            plan.append(('insert into F_AROD_CUE (ARODES_INT_NUM, '
                         'MEASURE_CD, URGENCY, CUTTING_AREA, PROC_AREA, '
                         'LARGE_TIMBER_PERC, LARGE_TIMBER_VALUE, '
                         'CUE_RANK_ORDER, SITE_NR) values '
                         '(?, ?, ?, ?, ?, ?, ?, ?, 0)',
                         (aid, z['MEASURE_CD'], z['URGENCY'],
                          z['CUTTING_AREA'], z['PROC_AREA'],
                          z['LARGE_TIMBER_PERC'], z['LARGE_TIMBER_VALUE'],
                          rank)))
    return plan


def _model_warstw(warstwy, gatunki):
    """Model warstw dla opis_warstwy (kody jako tekst, liczby int/float)."""
    wyn = []
    for w in warstwy:
        k = _txt(w.get('STOREY_CD'))
        gat = [{
            'SPEC_STOR_INT_NUM': g['SPEC_STOR_INT_NUM'],
            'SPECIES_CD': _txt(g.get('SPECIES_CD')),
            'PART_CD': _txt(g.get('PART_CD')),
            'SPECIES_AGE': _int(g.get('SPECIES_AGE')),
            'BHD': _int(g.get('BHD')),
            'HEIGHT': _int(g.get('HEIGHT')),
            'SITE_CLASS_CD': _txt(g.get('SITE_CLASS_CD')),
            # pusta VOLUME, masa tylko w VOLUME_TEMP (czyta ją TPU i
            # generator zabiegów) - karta pokazuje VOLUME_TEMP
            'VOLUME': _float(g.get('VOLUME')) if not _pusty(g.get('VOLUME'))
            else _float(g.get('VOLUME_TEMP')),
        } for g in gatunki if _txt(g.get('STOREY_CD')) == k]
        wyn.append({
            'STOREY_CD': k,
            'MIXTURE_CD': _txt(w.get('MIXTURE_CD')),
            'DENSITY_CD': _txt(w.get('DENSITY_CD')),
            # REAL w Accessie (0.100000001) - zaokrąglenie do 2 miejsc
            'STANDDENSITY_INDEX': _float(w.get('STANDDENSITY_INDEX'), 2),
            'gatunki': gat,
        })
    return wyn


def _liczby_uwag(walidacja, walidacja_pnsw, warstwy):
    """(błędy, ostrzeżenia) - te same liczby w tytule karty i na liście."""
    _b, ostrz = ow.policz(walidacja)
    return (len(ow.lista_bledow(walidacja, warstwy)),
            ostrz + opn.liczba_ostrzezen(walidacja_pnsw))


def _info_podgladu(sub):
    """Podgląd przy rodzaju pow. INNE WYL: Informacje różne kursywą, zawijane
    ręcznie (QLabel nie zawija tekstu i okienko by się rozciągało)."""
    if not sub or _txt(sub[0]) != RODZAJ_INNE_WYL or not _txt(sub[3]):
        return ''
    linie = textwrap.wrap(_txt(sub[3]), 50)
    return ('<div style="margin-top:4px"><i>'
            + '<br>'.join(html.escape(x) for x in linie) + '</i></div>')


def rozbij_adres(adr):
    """Czytelne części adresu leśnego UPUL
    (COUNTY_L[0] DISTRICT[1:3] MUNICIP[3:6] COMMUNITY[6:10] - GRP[11:13]
    ODDZ[13:17] - WYDZ[18:22] - SUFIKS): '0001    10    1-d' albo ''."""
    if not adr or len(adr) < 22:
        return ''
    obreb, grp = adr[6:10].strip(), adr[11:13].strip()
    oddz, wydz = adr[13:17].strip(), adr[18:22].strip()
    return f'{obreb}    {grp}    {oddz}-{wydz}'


def wczytaj_slowniki(baza):
    wyn = {}
    for pole, (tab, kod, nazwa, nr) in SLOWNIKI.items():
        wiersze = baza.pobierz(f'select {kod}, {nazwa}, {nr} from {tab};')
        if wiersze:
            wyn[pole] = Slownik(wiersze)
    return wyn


def _warstwy_poligonowe():
    return [
        lyr for lyr in QgsProject.instance().mapLayers().values()
        if isinstance(lyr, QgsVectorLayer)
        and lyr.geometryType() == QgsWkbTypes.PolygonGeometry
    ]


def sprawdz_zgodnosc(lyr, wydz_baza):
    """Porównanie ADR_LES warstwy z wydzieleniami bazy. Zwraca (czy_ok,
    krótkie podsumowanie, szczegóły, liczniki do statusu panelu)."""
    adr_warstwa = []
    puste = 0
    for f in lyr.getFeatures():
        v = f['ADR_LES']
        if _pusty(v):
            puste += 1
        else:
            adr_warstwa.append(str(v))
    zbior = set(adr_warstwa)
    duble = sorted(a for a, n in Counter(adr_warstwa).items() if n > 1)
    bez_opisu = sorted(zbior - set(wydz_baza))
    bez_poligonu = sorted(set(wydz_baza) - zbior)

    czesci, szczegoly, liczniki = [], [], []
    for opis, krotko, lista in (
            ('wydzielenia w warstwie bez opisu w bazie', 'bez opisu',
             bez_opisu),
            ('opisy w bazie bez poligonu w warstwie', 'bez poligonu',
             bez_poligonu),
            ('zdublowane ADR_LES w warstwie', 'duble', duble)):
        if lista:
            czesci.append(f'{len(lista)} - {opis}')
            liczniki.append(f'{krotko}: {len(lista)}')
            szczegoly.append(f'{opis.upper()} ({len(lista)}):\n'
                             + '\n'.join(lista[:300])
                             + ('\n...' if len(lista) > 300 else ''))
    if puste:
        czesci.append(f'{puste} - poligony z pustym ADR_LES')
        liczniki.append(f'pusty ADR_LES: {puste}')
    ok = not czesci
    podsum = (f'Warstwa: {len(zbior)} wydzieleń, baza: {len(wydz_baza)}.\n'
              + ('Warstwa i baza są zgodne.' if ok else
                 'Niezgodności:\n- ' + '\n- '.join(czesci)))
    return ok, podsum, '\n\n'.join(szczegoly), liczniki


def okno_zgodnosci(parent, podsum, szczegoly, z_wyborem):
    """Raport zgodności warstwa-baza: podsumowanie + przewijana lista
    szczegółów (ok. 25 wierszy, okno rozciągalne). z_wyborem=True ->
    przyciski Kontynuuj/Anuluj, zwraca True dla Kontynuuj."""
    dlg = QDialog(parent)
    dlg.setWindowTitle('Zgodność warstwy z bazą')
    lay = QVBoxLayout(dlg)
    lbl = QLabel(podsum + ('\n\nMożna pracować dalej - wydzielenia bez '
                           'opisu w bazie pokażą pustą kartę.'
                           if z_wyborem else ''))
    lbl.setWordWrap(True)
    lay.addWidget(lbl)
    pole = QPlainTextEdit(szczegoly)
    pole.setReadOnly(True)
    pole.setLineWrapMode(QPlainTextEdit.NoWrap)
    # stała szerokość znaków - adresy leśne układają się w kolumny
    pole.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
    fm = pole.fontMetrics()
    # szerokość wg najdłuższej linii (nagłówki sekcji, adresy), max 900 px
    najdl = max([fm.width(x) for x in szczegoly.split('\n')[:1000]] + [0])
    pole.setMinimumSize(min(max(najdl + 50, fm.width('W' * 30) + 40), 900),
                        fm.lineSpacing() * 25 + 12)
    lay.addWidget(pole, 1)
    if z_wyborem:
        przyciski = QDialogButtonBox()
        przyciski.addButton('Kontynuuj', QDialogButtonBox.AcceptRole)
        przyciski.addButton('Anuluj', QDialogButtonBox.RejectRole)
    else:
        przyciski = QDialogButtonBox(QDialogButtonBox.Close)
    przyciski.accepted.connect(dlg.accept)
    przyciski.rejected.connect(dlg.reject)
    lay.addWidget(przyciski)
    return dlg.exec_() == QDialog.Accepted


# ------------------------------------------------------------ delegat edycji

class _DelegatTabeli(QStyledItemDelegate):
    """Edytor komórki: 'kod' - rozwijana lista "KOD | nr" z możliwością
    wpisania kodu albo numeru (podpowiedzi); 'calk'/'liczba' - zwykła
    linia (kontrola wartości przy zatwierdzeniu). Zmiana trafia do
    callback(wiersz, kolumna, tekst) - odroczona, bo może przebudować
    tabelę (liczba wierszy)."""

    def __init__(self, okno, specyfikacja, callback, po_enter=None,
                 podpowiedz=None, po_strzalce=None, dol_otwiera_liste=False):
        super().__init__(okno)
        self.okno = okno
        # ↓ w polu z listą otwiera listę (opis wydzielenia) zamiast przejścia
        # niżej; wybór z tak otwartej listy Enterem - dalej jak po Enterze
        self.dol_otwiera_liste = dol_otwiera_liste
        self.spec = specyfikacja  # [(typ, słownik), ...] per kolumna
        self.callback = callback
        # podpowiedz(wiersz, kolumna) -> tekst wstawiany do PUSTEJ komórki,
        # zatwierdzany wyłącznie Enterem (np. bonitacja z tablic)
        self.podpowiedz = podpowiedz
        # po_strzalce(wiersz, kolumna, klawisz) - strzałki przechodzą między
        # komórkami (jak w Excelu), zamiast przewijać podpowiedzi/tekst
        self.po_strzalce = po_strzalce
        # po_enter(wiersz, kolumna, w_edycji) - nawigacja Enterem; None =
        # domyślne zachowanie Qt
        self.po_enter = po_enter

    def _strzalka(self, editor, klawisz):
        """Zatwierdź komórkę i przejdź do sąsiedniej (po_strzalce)."""
        wiersz = editor.property('wiersz')
        kolumna = editor.property('kolumna')
        self.commitData.emit(editor)
        self.closeEditor.emit(editor, QAbstractItemDelegate.NoHint)
        QTimer.singleShot(
            0, lambda: self.po_strzalce(wiersz, kolumna, klawisz))

    def eventFilter(self, editor, event):
        """Enter w edytorze: zatwierdź i przejdź dalej (po_enter); strzałki -
        sąsiednia komórka (w otwartej liście podpowiedzi ↑↓ chodzą po
        liście, ←/→ - komórki; rozwinięta pełna lista ▼/Alt+↓ - strzałki
        działają w liście); Esc - domyślnie: porzuć edycję komórki."""
        if event.type() == QEvent.ShortcutOverride and \
                skrot_klepania(event):
            event.ignore()  # skrót karty (zapisz i dalej), nie pola
            return True
        if self.po_strzalce is not None and event.type() == QEvent.KeyPress \
                and event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right) \
                and not event.modifiers() & Qt.AltModifier:
            ed = editor.property('edytor_komorki') or editor
            if isinstance(ed, QComboBox) and ed.view().isVisible():
                return super().eventFilter(editor, event)
            if ed is not editor and not isinstance(editor, QLineEdit):
                # lista podpowiedzi po wpisaniu początku kodu (np. "I"):
                # ↑↓ chodzą po liście (Enter wybiera podświetloną), ←/→
                # zamykają ją i przechodzą między komórkami
                if event.key() in (Qt.Key_Up, Qt.Key_Down) and \
                        editor.isVisible():
                    return False
                editor.hide()  # zdarzenie z listy podpowiedzi
            if self.dol_otwiera_liste and event.key() == Qt.Key_Down and \
                    isinstance(ed, QComboBox) and ed.count() > 1:
                self._otworz_liste(ed)
                return True
            self._strzalka(ed, event.key())
            return True
        enter = self.po_enter is not None and \
            event.type() == QEvent.KeyPress and \
            event.key() in (Qt.Key_Return, Qt.Key_Enter) and \
            not skrot_klepania(event)
        if editor.property('edytor_komorki') is not None:
            # pole tekstowe / lista podpowiedzi to NIE edytor komórki - inne
            # klawisze (Esc, Tab) obsługuje sam edytor (lista); Enter od
            # razu zatwierdza wpisany tekst (bez tego pierwszy Enter tylko
            # zamykał listę podpowiedzi), chyba że rozwinięto pełną listę
            ed = editor.property('edytor_komorki')
            if not enter or ed.view().isVisible():
                return False
            if editor is not ed.lineEdit():
                editor.hide()  # lista podpowiedzi
            self._enter_zatwierdz(ed)
            return True
        if enter:
            if isinstance(editor, QComboBox) and editor.view().isVisible():
                return super().eventFilter(editor, event)
            self._enter_zatwierdz(editor)
            return True
        return super().eventFilter(editor, event)

    def _enter_zatwierdz(self, editor):
        """Enter: zatwierdź komórkę i przejdź dalej (po_enter)."""
        wiersz = editor.property('wiersz')
        kolumna = editor.property('kolumna')
        editor.setProperty('enter', True)
        self.commitData.emit(editor)
        self.closeEditor.emit(editor, QAbstractItemDelegate.NoHint)
        # po odroczonym callback (ustaw_*) - kolejność kolejki zdarzeń
        QTimer.singleShot(0, lambda: self.po_enter(wiersz, kolumna, True))

    def createEditor(self, parent, option, index):
        typ, slow = self.spec[index.column()]
        if typ == 'usun':
            return None
        ed = self._edytor(parent, typ, slow)
        ed.setProperty('wiersz', index.row())
        ed.setProperty('kolumna', index.column())
        return ed

    def _edytor(self, parent, typ, slow):
        if typ != 'kod':
            return QLineEdit(parent)
        ed = QComboBox(parent)
        ed.setEditable(True)
        ed.setInsertPolicy(QComboBox.NoInsert)
        ed.setMaxVisibleItems(20)
        s = self.okno.slowniki.get(slow)
        if s is not None:
            ed.addItem('')
            ed.addItems(s.pozycje())
            comp = QCompleter(ed.model(), ed)
            comp.setCaseSensitivity(Qt.CaseInsensitive)
            comp.setFilterMode(Qt.MatchStartsWith)
            comp.setCompletionMode(QCompleter.PopupCompletion)
            ed.setCompleter(comp)
            if self.po_strzalce is not None:
                # lista podpowiedzi przechwytuje klawisze przed polem - strzałki
                # z niej też mają przechodzić między komórkami
                comp.popup().setProperty('edytor_komorki', ed)
                comp.popup().installEventFilter(self)
        if self.po_strzalce is not None:
            # pole tekstowe listy samo obsługuje ←/→ (kursor w tekście) i nie
            # przekazuje ich dalej - filtr musi siedzieć też na nim
            ed.lineEdit().setProperty('edytor_komorki', ed)
            ed.lineEdit().installEventFilter(self)
        # wybór z listy myszką od razu zatwierdza
        ed.activated.connect(lambda _i, e=ed: self._zatwierdz(e))
        return ed

    def _otworz_liste(self, ed):
        """Pełna lista z zaznaczoną bieżącą wartością (pierwsza pozycja
        listy jest pusta - start od niej, gdy pole puste)."""
        tekst = ed.currentText().strip()
        i = ed.findText(tekst, Qt.MatchStartsWith) if tekst else -1
        ed.setProperty('z_klawiatury', True)
        ed.setCurrentIndex(max(i, 0))
        ed.showPopup()

    def _zatwierdz(self, ed):
        if ed.property('z_klawiatury') and self.po_enter is not None:
            # lista otwarta strzałką - wybór Enterem prowadzi dalej
            self._enter_zatwierdz(ed)
            return
        self.commitData.emit(ed)
        self.closeEditor.emit(ed)

    def setEditorData(self, editor, index):
        tekst = index.data() or ''
        if not tekst and self.podpowiedz is not None:
            sugestia = self.podpowiedz(index.row(), index.column())
            if sugestia:
                tekst = sugestia
                editor.setProperty('podpowiedz', sugestia)
        if isinstance(editor, QComboBox):
            editor.setEditText(tekst)
            editor.lineEdit().selectAll()
        else:
            editor.setText(tekst)
            editor.selectAll()

    def setModelData(self, editor, model, index):
        tekst = editor.currentText() if isinstance(editor, QComboBox) \
            else editor.text()
        if tekst == (index.data() or ''):
            return  # bez zmian - nie przebudowuj tabeli
        if tekst == editor.property('podpowiedz') and \
                not editor.property('enter'):
            return  # podpowiedź przyjmowana tylko Enterem
        wiersz, kolumna = index.row(), index.column()
        QTimer.singleShot(0, lambda: self.callback(wiersz, kolumna, tekst))


def idz_do_komorki(tabela, r, c):
    """Przejście do komórki z otwarciem edytora (CurrentChanged). Enter,
    który zatwierdził podpowiedź listy, potrafi zamknąć świeżo otwarty
    edytor - dlatego po chwili sprawdzenie i ewentualnie ponowne otwarcie."""
    if sip.isdeleted(tabela):
        return
    tabela.setFocus()
    tabela.setCurrentCell(r, c)
    QTimer.singleShot(60, lambda: _otworz_edytor(tabela, r, c))


def _otworz_edytor(tabela, r, c):
    if sip.isdeleted(tabela) or \
            tabela.state() == QAbstractItemView.EditingState:
        return
    if (tabela.currentRow(), tabela.currentColumn()) != (r, c):
        return
    it = tabela.item(r, c)
    if it is not None and it.flags() & Qt.ItemIsEditable:
        tabela.setFocus()
        tabela.edit(tabela.model().index(r, c))


class _NowaWarstwaDialog(QDialog):
    """Szybkie dodanie warstwy z klawiatury: kod albo numer (NAL albo 6),
    Enter - dodaj, Esc - bez dodawania."""

    def __init__(self, okno, wolne):
        super().__init__(okno)
        self.setWindowTitle('Nowa warstwa')
        self.okno = okno
        self.wolne = wolne
        self.kod = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel('Kod albo numer nowej warstwy\n'
                             '(Enter - dodaj, Esc - bez dodawania):'))
        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.NoInsert)
        s = okno.slowniki.get('STOREY_CD')
        self.combo.addItems([s.pozycja(k) if s else k for k in wolne])
        comp = QCompleter(self.combo.model(), self.combo)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchStartsWith)
        self.combo.setCompleter(comp)
        self.combo.setCurrentIndex(-1)
        self.combo.lineEdit().clear()
        self.combo.lineEdit().returnPressed.connect(self._ok)
        lay.addWidget(self.combo)
        self.lbl = QLabel()
        self.lbl.setStyleSheet('color: #c00000;')
        lay.addWidget(self.lbl)

    def _ok(self):
        s = self.okno.slowniki.get('STOREY_CD')
        tekst = self.combo.currentText()
        kod = s.rozwiaz(tekst) if s else tekst.split(' | ')[0].strip()
        if kod not in self.wolne:
            self.lbl.setText(f'"{tekst}" - wybierz jedną z: '
                             + ', '.join(self.wolne))
            return
        self.kod = kod
        self.accept()

    def keyPressEvent(self, event):
        # Enter obsługuje pole (returnPressed), nie domyślny przycisk
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            return
        super().keyPressEvent(event)


def _tabela_edytowalna(kolumny, okno, callback, po_enter=None,
                       podpowiedz=None, po_strzalce=None):
    """Tabela warstwy/gatunków; kolumny: (nagłówek, pole, typ, słownik,
    miejsca, szerokość)."""
    t = _tabela([k[0] for k in kolumny], [k[5] for k in kolumny])
    # kolumna ✕ nie rośnie przy poszerzaniu okna
    t._stale = {i for i, k in enumerate(kolumny) if k[1] == '_USUN'}
    _ustaw_szerokosci(t, okno.wsp)
    if not okno.tylko_odczyt:
        t.setItemDelegate(_DelegatTabeli(
            okno, [(k[2], k[3]) for k in kolumny], callback, po_enter,
            podpowiedz, po_strzalce))
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(
            QAbstractItemView.CurrentChanged | QAbstractItemView.DoubleClicked
            | QAbstractItemView.SelectedClicked
            | QAbstractItemView.EditKeyPressed
            | QAbstractItemView.AnyKeyPressed)
    return t


# ----------------------------------------------------------- grupa warstwy

class _GrupaWarstwy(QWidget):
    """Zwijana grupa jednej warstwy: nagłówek (kod, liczba gatunków,
    uwagi reguł, "Usuń warstwę"), pod nim tabela parametrów warstwy (lewa)
    i gatunków (prawa) - jak w Taksatorze. Dane: okno.dane['WARSTWY'][wi]."""

    def __init__(self, okno, wi, parent=None):
        super().__init__(parent)
        self.okno = okno
        self.wi = wi
        self.kod = okno.dane['WARSTWY'][wi]['STOREY_CD']
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)

        naglowek = QHBoxLayout()
        naglowek.setContentsMargins(0, 0, 0, 0)
        self.btn = QToolButton()
        self.btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn.setCheckable(True)
        self.btn.setStyleSheet(
            'QToolButton { border: none; font-weight: bold; }')
        self.btn.toggled.connect(self._przelacz)
        naglowek.addWidget(self.btn)
        self.lbl_uwagi = QLabel()
        naglowek.addWidget(self.lbl_uwagi)
        naglowek.addStretch(1)
        if not okno.tylko_odczyt:
            usun = QToolButton()
            usun.setText('Usuń\nwarstwę')
            usun.setToolTip('Usuwa warstwę z gatunkami (do bazy po "Zapisz"; '
                            'Ctrl+Z - cofnij)')
            usun.setStyleSheet(
                'QToolButton { color: #c62828; border: none; padding: 0px; }')
            usun.clicked.connect(lambda: okno.usun_warstwe(self.wi))
            self._btn_usun = usun  # wstawiany niżej, na wysokość nagłówków tabel
            self._btn_zmien = self._przycisk_zmiany()
        lay.addLayout(naglowek)

        self.cialo = QWidget()
        hl = QHBoxLayout(self.cialo)
        hl.setContentsMargins(8, 0, 0, 0)
        hl.setSpacing(2)
        self.tw = _tabela_edytowalna(
            KOLUMNY_WARSTWY, okno,
            lambda r, c, t: okno.ustaw_warstwe(self.wi, KOLUMNY_WARSTWY[c][1], t),
            lambda r, c, e: self._enter('w', r, c, e),
            None, lambda r, c, k: self.strzalka('w', r, c, k))
        # zmieszania i zwarcia nie podaje się poza DRZEW (IP/IIP) - kolumny
        # ukryte, ale miejsce tabeli zostaje (tabele gatunków w jednej linii)
        # - szerokości tabel, miejsca i przycisków ustawia skaluj()
        if self.kod not in ow.JAK_DRZEW:
            for c, k in enumerate(KOLUMNY_WARSTWY):
                if k[1] in ('MIXTURE_CD', 'DENSITY_CD'):
                    self.tw.setColumnHidden(c, True)
        miejsce = QWidget()
        self.miejsce = miejsce
        self.hl = hl
        ml = QVBoxLayout(miejsce)
        ml.setContentsMargins(0, 0, 0, 0)
        # prawa krawędź - Zd. pod Zd. warstwy DRZEW
        ml.addWidget(self.tw, 0, Qt.AlignRight | Qt.AlignTop)
        ml.addStretch(1)
        hl.addWidget(miejsce, 0, Qt.AlignTop)
        self.tg = _tabela_edytowalna(
            KOLUMNY_GATUNKI + [KOLUMNA_USUN], okno,
            lambda r, c, t: okno.ustaw_gatunek(
                self.wi, r, KOLUMNY_GATUNKI[c][1], t),
            lambda r, c, e: self._enter('g', r, c, e),
            lambda r, c: okno.podpowiedz_gatunku(self.wi, r, c),
            lambda r, c, k: self.strzalka('g', r, c, k))
        self.tg.cellClicked.connect(self._klik_gatunku)
        hl.addWidget(self.tg, 0, Qt.AlignTop)
        if not okno.tylko_odczyt:
            # Enter bez otwartego edytora (drugi Enter na końcu wiersza)
            self.tw.installEventFilter(self)
            self.tg.installEventFilter(self)
        if getattr(self, '_btn_usun', None) is not None:
            # jeden pod drugim, tuż za tabelą gatunków - obok siebie
            # poszerzały okno (poziomy pasek przewijania)
            przyciski = QVBoxLayout()
            przyciski.setContentsMargins(0, 0, 0, 0)
            przyciski.setSpacing(2)
            przyciski.addWidget(self._btn_zmien, 0, Qt.AlignLeft)
            przyciski.addWidget(self._btn_usun, 0, Qt.AlignLeft)
            przyciski.addStretch(1)
            hl.addLayout(przyciski)
        hl.addStretch(1)
        lay.addWidget(self.cialo)
        self.skaluj(okno.wsp)
        self.odswiez()
        self.ustaw(True)

    def skaluj(self, wsp):
        """Szerokości wg współczynnika poszerzenia okna (1 = minimalne):
        tabela warstwy i gatunków rosną o ten sam procent, więc Zd. zostaje
        pod Zd. warstwy DRZEW; przyciski do prawej krawędzi Opisu."""
        pelna = _ustaw_szerokosci(self.tw, wsp)
        self.miejsce.setFixedWidth(pelna)
        _ustaw_szerokosci(self.tg, wsp)
        if getattr(self, '_btn_usun', None) is not None:
            # przyciski poszerzone do prawej krawędzi tabeli Opis wydzielenia
            m = self.hl.contentsMargins()
            zajete = (m.left() + pelna + self.tg.width()
                      + 2 * self.hl.spacing())
            szer = max(self._btn_zmien.sizeHint().width(),
                       self._btn_usun.sizeHint().width(),
                       self.okno.t_opis.width() - zajete)
            for b in (self._btn_zmien, self._btn_usun):
                b.setFixedWidth(szer)

    def _przycisk_zmiany(self):
        """Lista warstw, których nie ma jeszcze w wydzieleniu."""
        btn = QToolButton()
        btn.setText('Zmień\nwarstwę')
        btn.setToolTip('Zmienia kod warstwy, wpisane gatunki zostają. '
                       'Zostają tylko pola z profilu nowej warstwy (te, po '
                       'których przechodzi Enter), np. w NAL bez wysokości '
                       'i zwarcia - pozostałe są czyszczone. Do bazy po '
                       '"Zapisz"; Ctrl+Z - cofnij.')
        # padding z prawej - miejsce na strzałkę menu, żeby nie zachodziła
        # na tekst
        btn.setStyleSheet('QToolButton { border: none; padding: 0px; '
                          'padding-right: 10px; }')
        btn.setPopupMode(QToolButton.InstantPopup)
        wolne = ow.wolne_warstwy(self.okno.dane['WARSTWY'])
        btn.setEnabled(bool(wolne))
        menu = QMenu(btn)
        for k in wolne:
            menu.addAction(k, lambda k=k: self.okno.zmien_warstwe(self.wi, k))
        btn.setMenu(menu)
        return btn

    def odswiez(self):
        okno = self.okno
        w = okno.dane['WARSTWY'][self.wi]
        org = okno.oryginalna_warstwa(self.kod)
        wal = okno.walidacja

        self.tw.setRowCount(1)
        for c, (_n, pole, _t, slow, m, _s) in enumerate(KOLUMNY_WARSTWY):
            zm = org is None or org[pole] != w[pole]
            self.tw.setItem(0, c, okno.komorka(
                _fmt(w[pole], m), wal.get((self.wi, None, pole)), zm,
                slow, w[pole]))
        _dopasuj(self.tw)

        gat = w['gatunki']
        org_g = {g['SPEC_STOR_INT_NUM']: g for g in org['gatunki']} \
            if org else {}
        # dubel gatunek+wiek (GAT13) - cały wiersz na czerwono
        duble = {gi for (wi, gi, pole), lst in wal.items()
                 if wi == self.wi and pole == 'SPECIES_CD'
                 and any(k == 'GAT13' for _p, k, _t in lst)}
        n = len(gat) + (0 if okno.tylko_odczyt else 1)
        self.tg.setRowCount(n)
        kol_usun = len(KOLUMNY_GATUNKI)
        for r in range(n):
            g = gat[r] if r < len(gat) else None
            stary = org_g.get(g['SPEC_STOR_INT_NUM']) if g else None
            for c, (_n, pole, _t, slow, m, _s) in enumerate(KOLUMNY_GATUNKI):
                if g is None:
                    it = QTableWidgetItem('')
                    if c:  # nowy gatunek zaczyna się od kodu
                        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                    else:
                        it.setToolTip('Wpisz kod albo numer gatunku, żeby '
                                      'dodać gatunek')
                else:
                    zm = stary is None or stary[pole] != g[pole]
                    kom = list(wal.get((self.wi, r, pole), []))
                    if r in duble and not any(p == ow.BLAD for p, *_ in kom):
                        kom.append((ow.BLAD, 'GAT13', 'Ten sam gatunek w tym '
                                    'samym wieku w warstwie'))
                    it = okno.komorka(_fmt(g[pole], m), kom, zm, slow, g[pole])
                self.tg.setItem(r, c, it)
            it = QTableWidgetItem('✕' if g is not None and
                                  not okno.tylko_odczyt else '')
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(Qt.AlignCenter)
            it.setForeground(QBrush(QColor(198, 40, 40)))
            if g is not None:
                it.setToolTip('Usuń gatunek (do bazy po "Zapisz"; '
                              'Ctrl+Z - cofnij)')
            self.tg.setItem(r, kol_usun, it)
        _dopasuj(self.tg)

        self.btn.setText(f'{self.kod}   ({len(gat)} gat.)')
        uwagi = wal.get((self.wi, None, None), [])
        bledy = len(ow.lista_bledow(
            {k: v for k, v in wal.items() if k[0] == self.wi},
            okno.dane['WARSTWY']))
        if bledy:
            self.lbl_uwagi.setText(f'błędy: {bledy}')
            self.lbl_uwagi.setStyleSheet('color: #c00000;')
        else:
            self.lbl_uwagi.setText('')
        self.lbl_uwagi.setToolTip('\n'.join(tx for _p, _k, tx in uwagi))

    def _przelacz(self, rozwiniety):
        self.btn.setArrowType(Qt.DownArrow if rozwiniety else Qt.RightArrow)
        self.cialo.setVisible(rozwiniety)

    def ustaw(self, rozwiniety):
        self.btn.setChecked(rozwiniety)
        self._przelacz(rozwiniety)

    # ---------------------------------------------------- usuwanie wiersza

    def _klik_gatunku(self, r, c):
        if c == len(KOLUMNY_GATUNKI) and not self.okno.tylko_odczyt and \
                r < len(self.okno.dane['WARSTWY'][self.wi]['gatunki']):
            QTimer.singleShot(0, lambda: self.okno.usun_gatunek(self.wi, r))

    # ------------------------------------------------------ nawigacja Enter

    def eventFilter(self, obiekt, event):
        if event.type() == QEvent.KeyPress and \
                event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right) and \
                obiekt in (self.tw, self.tg) and \
                obiekt.state() != QAbstractItemView.EditingState:
            r, c = obiekt.currentRow(), obiekt.currentColumn()
            self.strzalka('w' if obiekt is self.tw else 'g',
                          max(r, 0), max(c, 0), event.key())
            return True
        if event.type() == QEvent.KeyPress and \
                event.key() == Qt.Key_Escape and \
                obiekt in (self.tw, self.tg) and \
                obiekt.state() != QAbstractItemView.EditingState:
            self.okno.close()  # pierwszy Esc porzucił edycję, drugi zamyka
            return True
        if event.type() == QEvent.KeyPress and \
                event.key() in (Qt.Key_Return, Qt.Key_Enter) and \
                obiekt in (self.tw, self.tg) and \
                obiekt.state() != QAbstractItemView.EditingState:
            r, c = obiekt.currentRow(), obiekt.currentColumn()
            if r >= 0 and c >= 0:
                self._enter('w' if obiekt is self.tw else 'g', r, c, False)
                return True
        return super().eventFilter(obiekt, event)

    def _idz(self, tabela, r, c):
        idz_do_komorki(tabela, r, c)

    def widoczne_parametry(self):
        return [i for i in range(self.tw.columnCount())
                if not self.tw.isColumnHidden(i)]

    def strzalka(self, tab, r, c, klawisz):
        """Strzałki po karcie: w obrębie tabeli; z parametrów warstwy w dół
        do gatunków, z ostatniego wiersza gatunków do następnej warstwy (w
        górę - do poprzedniej / opisu wydzielenia)."""
        okno = self.okno
        if sip.isdeleted(self):
            return
        widoczne = self.widoczne_parametry()
        ost_gat = len(KOLUMNY_GATUNKI) - 1  # bez kolumny ✕
        if tab == 'w':
            if klawisz == Qt.Key_Left:
                wczesniej = [i for i in widoczne if i < c]
                if wczesniej:
                    self._idz(self.tw, 0, wczesniej[-1])
            elif klawisz == Qt.Key_Right:
                dalej = [i for i in widoczne if i > c]
                if dalej:
                    self._idz(self.tw, 0, dalej[0])
                else:
                    self._idz(self.tg, 0, 0)
            elif klawisz == Qt.Key_Down:
                self._idz(self.tg, 0, 0)
            elif klawisz == Qt.Key_Up:
                okno.strzalka_przed_warstwa(self.wi)
            return
        n = self.tg.rowCount()
        if klawisz == Qt.Key_Left:
            if c > 0:
                self._idz(self.tg, r, c - 1)
            else:
                self._idz(self.tw, 0, widoczne[-1])
        elif klawisz == Qt.Key_Right:
            if c < ost_gat:
                self._idz(self.tg, r, c + 1)
        elif klawisz == Qt.Key_Up:
            if r > 0:
                self._idz(self.tg, r - 1, min(c, ost_gat))
            else:
                self._idz(self.tw, 0, widoczne[-1])
        elif klawisz == Qt.Key_Down:
            if r < n - 1:
                self._idz(self.tg, r + 1, min(c, ost_gat))
            else:
                okno.strzalka_za_warstwa(self.wi)

    def _enter(self, tab, r, c, w_edycji):
        """Enter: następna wymagana komórka wiersza (reguły warstwy); na
        ostatniej - pierwszy Enter zatwierdza, drugi przechodzi do gatunku
        w następnym wierszu (za ostatnim - nowy wiersz); gdy wymagany jest
        sam kod gatunku (PODSZ, ZAKRZEW) - od razu jeden Enter. Parametry
        warstwy -> dalej gatunki."""
        okno = self.okno
        if okno.dane is None or sip.isdeleted(self) or \
                self.wi >= len(okno.dane['WARSTWY']):
            return
        w = okno.dane['WARSTWY'][self.wi]
        gat = w['gatunki']
        if tab == 'w':
            pola = ow.pola_wymagane_warstwy(w['STOREY_CD'])
            kolumny = [k[1] for k in KOLUMNY_WARSTWY]
            dalej = [x for x in pola if kolumny.index(x) > c]
            if dalej:
                self._idz(self.tw, 0, kolumny.index(dalej[0]))
            else:
                self._idz(self.tg, 0, 0)
            return
        if r >= len(gat):
            # Enter na pustym wierszu (trzeci na końcu warstwy): następna
            # warstwa, a za ostatnią - okienko nowej warstwy
            okno.po_ostatnim_wierszu(self.wi)
            return
        if c < len(KOLUMNY_GATUNKI) and \
                KOLUMNY_GATUNKI[c][1] in POLA_WSKAZUJACE_MASE:
            # Enter na niezmienionej komórce przy pustej masie - masa z Zd
            # (zmieniona wartość liczy masę już w ustaw_gatunek)
            okno.uzupelnij_mase(self.wi, r)
            if sip.isdeleted(self) or self.wi >= len(okno.dane['WARSTWY']):
                return
            w = okno.dane['WARSTWY'][self.wi]
            gat = w['gatunki']
            if r >= len(gat):
                return
        pola =ow.pola_wymagane_gatunku(w['STOREY_CD'], gat[r])
        kolumny = [k[1] for k in KOLUMNY_GATUNKI]
        dalej = [x for x in pola if kolumny.index(x) > c]
        if dalej:
            self._idz(self.tg, r, kolumny.index(dalej[0]))
        elif not w_edycji or pola == ['SPECIES_CD']:
            # drugi Enter (sam kod gatunku - pierwszy) - gatunek w następnym
            # wierszu (za ostatnim: nowy)
            self._idz(self.tg, r + 1, 0)


# kolumna z przyciskiem usunięcia wiersza gatunku (✕)
KOLUMNA_USUN = ('', '_USUN', 'usun', None, None, 18)
SZEROKOSC_GRUPY = (8 + sum(k[5] for k in KOLUMNY_WARSTWY)
                   + sum(k[5] for k in KOLUMNY_GATUNKI) + KOLUMNA_USUN[5]
                   + 4 + 4 * 2)


def _tabela(naglowki, szerokosci):
    t = QTableWidget(0, len(naglowki))
    t.setHorizontalHeaderLabels(naglowki)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.NoSelection)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
    t.verticalHeader().setDefaultSectionSize(20)
    t._bazowe = list(szerokosci)
    t._stale = set()
    _ustaw_szerokosci(t, 1.0)
    _bez_przewijania(t)
    return t


def _ustaw_szerokosci(t, wsp):
    """Kolumny = szerokość bazowa (t._bazowe) * wsp - poszerzenie okna Edytora
    rozkłada się proporcjonalnie na kolumny; kolumny z t._stale (✕) bez
    zmian. Szerokość tabeli = suma widocznych kolumn (bez przewijania).
    Zaokrąglenie w dół - treść nie wychodzi poza okno (poziomy pasek).
    Zwraca szerokość tabeli z ukrytymi kolumnami (miejsce w grupie
    warstwy)."""
    szer = [s if i in t._stale else int(s * wsp)
            for i, s in enumerate(t._bazowe)]
    for i, s in enumerate(szer):
        t.setColumnWidth(i, s)
    ramka = 2 * t.frameWidth() + ZAPAS
    t.setFixedWidth(ramka + sum(s for i, s in enumerate(szer)
                                if not t.isColumnHidden(i)))
    return ramka + sum(szer)


# kilka pikseli zapasu na różnice stylu/skalowania ekranu - bez niego tabela
# bywa o włos węższa od sumy kolumn i daje się przewinąć
ZAPAS = 4


def _bez_przewijania(t):
    """Tabela zawsze pokazana w całości: bez autoprzewijania przy
    przytrzymaniu myszy przy krawędzi i bez przesunięcia widoku przez
    scrollTo (np. przy wejściu w skrajną komórkę)."""
    t.setAutoScroll(False)
    for pasek in (t.horizontalScrollBar(), t.verticalScrollBar()):
        pasek.valueChanged.connect(
            lambda v, p=pasek: p.setValue(0) if v else None)


def _item(tekst, szary=False):
    it = QTableWidgetItem(tekst)
    if szary:
        it.setBackground(QBrush(SZARY))
    return it


def _dopasuj(t):
    """Wysokość tabeli = nagłówek + wszystkie wiersze (bez przewijania)."""
    nag = t.horizontalHeader()
    h = max(nag.sizeHint().height(), nag.height() if nag.isVisible() else 0)
    h += 2 * t.frameWidth() + sum(t.rowHeight(r) for r in range(t.rowCount()))
    t.setFixedHeight(h + ZAPAS)


def _sekcja(tytul):
    lbl = QLabel(tytul)
    f = lbl.font()
    f.setBold(True)
    lbl.setFont(f)
    return lbl


# --------------------------------------------------------------- okno karty

class _WskazWydzielenie(QgsMapTool):
    """Narzędzie mapy "Skopiuj opis z...": LPM - wskazanie wydzielenia
    (punkt ekranu do callbacku), Esc - anulowanie. PPM zabiera podgląd
    (filtr zdarzeń panelu), więc tu nie dociera."""

    def __init__(self, kanwa, po_kliknieciu, po_anulowaniu):
        super().__init__(kanwa)
        self._klik = po_kliknieciu
        self._anuluj = po_anulowaniu
        self.setCursor(QCursor(Qt.CrossCursor))

    def canvasReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._klik(e.pos())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._anuluj()


class OknoOpisu(QWidget):
    """Karta opisu - korzysta z połączenia panelu (PanelOpisu), sama nie
    łączy się z bazą i nie śledzi zaznaczenia (robi to panel)."""

    def __init__(self, panel):
        super().__init__(panel.iface.mainWindow(), Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.panel = panel
        self.iface = panel.iface
        self.lyr = panel.lyr
        self.baza = panel.baza
        self.baza_sc = panel.baza_sc
        self.tylko_odczyt = panel.tylko_odczyt
        self.slowniki = panel.slowniki
        self.wydz = panel.wydz
        self.adr = None          # ADR_LES zaznaczonego poligonu
        self.aint = None         # None przy nowym, jeszcze niezapisanym
        self.adres_bazy = None   # adres wydzielenia w F_ARODES
        self.pow_wydz = 0.0      # F_SUBAREA.SUB_AREA (zabiegi: % <-> ha)
        self.prefiks = ''        # adres[:6] - stały w pasku adresu
        self._adresy_cache = None  # {ADRESS_FOREST: ARODES_TYP_CD}
        self._nazwy_obr_cache = None  # {adres[:10]: COMMUNITY_NAME}
        self._adr_krok = False   # pisanie w jednym oknie adresu = 1 krok
        self.dane = None
        self.oryginal = None
        self.grupy = []
        self.walidacja = {}
        self.walidacja_pnsw = {}
        self._tekst_uwag = ''    # licznik błędów/ostrzeżeń w tytule okna
        # wiersze tabeli PNSW: [(indeks PNSW, indeks gatunku)], (None, None)
        # - pusty wiersz nowego PNSW
        self._wiersze_pnsw = []
        # historia zmian karty (Cofnij / Ctrl+Z, Ponów / Ctrl+Y):
        # [(opis kroku, stan danych sprzed kroku)]
        self._historia = []
        self._ponow = []
        self._info_krok = False  # ciągłe pisanie w "Informacjach" = 1 krok
        self._timer_info = QTimer(self)
        self._timer_info.setSingleShot(True)
        self._timer_info.setInterval(1000)
        self._timer_info.timeout.connect(self._zamknij_krok_info)
        # "Skopiuj opis z...": narzędzie wskazywania, narzędzie mapy sprzed
        # niego, stan podglądu PPM sprzed kopiowania (None - nic do
        # przywrócenia) i skopiowany, jeszcze niezapisany opis
        self._narzedzie = None
        self._narzedzie_przed = None
        self._podglad_przed = None
        self._kopia_czeka = False
        # nowe wydzielenie: fid poligonu, do którego po "Zapisz" trafi
        # adres, i ADR_LES pozostałych poligonów warstwy
        self._poligon = None
        self._adr_warstwy = set()
        # współczynnik poszerzenia okna ponad minimalną szerokość (1 -
        # minimalna); tabele i kolumna Informacji rosną proporcjonalnie
        self.wsp = 1.0
        self._szer_min = None
        # klepanie z raportu: (numer karty, ADR_LES bez spacji) - numer
        # widoczny w pasku adresu tylko na wydzieleniu tej karty
        self._karta_klepania = None

        self._ustaw_tytul()
        self._zbuduj()
        self.zmiana_zaznaczenia()

    def _ustaw_tytul(self):
        # adres (obręb/grupa/oddział/wydz.) jest w pasku adresu karty -
        # adres z bazy (edycja w pasku adresu - po "Zapisz") i powierzchnia,
        # wyraźnie odsunięta
        nazwa, czesci = 'Opis taksacyjny', []
        if self.dane is not None and self.aint is None:
            nazwa = 'NOWE WYDZIELENIE'
        elif self.dane is not None:
            nazwa = self.adres_bazy or nazwa
            czesci.append(f'pow. {_fmt(self.pow_wydz, 4)} ha'
                          if self.pow_wydz > 0 else 'Nierozliczona')
        if self._tekst_uwag:
            czesci.append(self._tekst_uwag)
        if self.tylko_odczyt:
            czesci.append('[TYLKO PODGLĄD]')
        self.setWindowTitle(
            nazwa + (ODSTEP_TYTULU + '   '.join(czesci) if czesci else ''))
        self._odswiez_nr_karty()

    def ustaw_karte_klepania(self, nr, adr):
        """Nawigator (klepanie): numer karty pomiarowej wczytywanego
        wydzielenia; pusty nr - koniec trybu klepania."""
        self._karta_klepania = (nr, re.sub(r'\s+', '', _txt(adr))) \
            if nr else None
        self._odswiez_nr_karty()

    def _odswiez_nr_karty(self):
        """Numer karty tylko na wydzieleniu karty klepania - po przejściu
        (kliknięciu) na inne wydzielenie pole puste."""
        if not hasattr(self, 'ed_nr_karty'):
            return
        nr = ''
        if self._karta_klepania and self.dane is not None:
            nr_k, adr_k = self._karta_klepania
            biezacy = re.sub(r'\s+', '', _txt(self.adres_bazy or self.adr))
            if biezacy == adr_k:
                nr = nr_k
        if self.ed_nr_karty.text() != nr:
            self.ed_nr_karty.setText(nr)

    def _wiersze(self, sql, parametry):
        """Lista słowników {kolumna: wartość}."""
        cur = self.baza.cur
        cur.execute(sql, parametry)
        kol = [d[0] for d in cur.description]
        return [dict(zip(kol, w)) for w in cur.fetchall()]

    def _wczytaj(self, aint):
        sub = self._wiersze(
            'select * from F_SUBAREA where ARODES_INT_NUM = ?', (aint,))
        if not sub:
            return None
        s = sub[0]
        adr = self._wiersze('select ADRESS_FOREST from F_ARODES where '
                            'ARODES_INT_NUM = ?', (aint,))
        # bez strip - klucz jak w panel.wydz (pobierz_wydzielenia)
        self.adres_bazy = str(adr[0]['ADRESS_FOREST']) \
            if adr and adr[0]['ADRESS_FOREST'] is not None else None
        self.prefiks = (self.adres_bazy or '')[:6]
        dane = {p: s.get(p) for p in POLA_SUBAREA}
        cz = oa.skladowe(self.adres_bazy)
        dane['ADRES_CZ'] = tuple(cz[k] for k in oa.CZESCI) if cz else None
        for p in POLA_SUBAREA:
            if p != 'DEAD_WOOD':
                dane[p] = _txt(dane[p])
        dane['FOREST_PEC_CD'] = [_txt(w['FOREST_PEC_CD']) for w in self._wiersze(
            'select FOREST_PEC_CD from F_AROD_STAND_PEC where '
            'ARODES_INT_NUM = ? order by PEC_RANK_ORDER', (aint,))]
        dane['TD'] = [_txt(w['SPECIES_CD']) for w in self._wiersze(
            "select SPECIES_CD from F_AROD_GOAL where ARODES_INT_NUM = ? "
            "and GOAL_TYPE_FL = 'D' order by GOAL_RANK_ORDER", (aint,))]
        warstwy = self._wiersze(
            'select * from F_AROD_STOREY where ARODES_INT_NUM = ? '
            'order by STOREY_RANK_ORDER', (aint,))
        gatunki = self._wiersze(
            'select * from F_STOREY_SPECIES where ARODES_INT_NUM = ? '
            'order by SPECIES_RANK_ORDER', (aint,))
        dane['WARSTWY'] = _model_warstw(warstwy, gatunki)
        zabiegi = self._wiersze(
            'select * from F_AROD_CUE where ARODES_INT_NUM = ? '
            'order by CUE_RANK_ORDER', (aint,))
        dane['ZABIEGI'] = [_model_zabiegu(z) for z in zabiegi]
        dane['PNSW'] = opn.model(
            self._wiersze('select * from F_AROD_SPEC_AREA where '
                          'ARODES_INT_NUM = ?', (aint,)),
            self._wiersze('select * from F_SPECIES_SPAREA where '
                          'ARODES_INT_NUM = ?', (aint,)))
        # powierzchnia wydzielenia - % pow. <-> Pow. zabiegu (jak generator)
        self.pow_wydz = _float(s.get('SUB_AREA')) or 0.0
        return dane, warstwy, gatunki, zabiegi

    # ----------------------------------------------------------------- UI

    def _szerokosci_opisu(self):
        """Szerokość kolumn opisu z najdłuższego kodu słownika / linii
        nagłówka (+ miejsce na strzałkę listy)."""
        fm = self.fontMetrics()
        wyn = []
        for nag, _pole, typ, slow in KOLUMNY_OPIS:
            w = max(fm.width(linia) for linia in nag.split('\n')) + 14
            s = self.slowniki.get(slow)
            if s is not None and s.kody:
                w = max(w, max(fm.width(k) for k in s.kody) + 32)
            elif typ == 'liczba':
                w = max(w, fm.width('0000') + 14)
            wyn.append(w)
        return wyn

    def _zbuduj(self):
        glowny = QVBoxLayout(self)
        glowny.setContentsMargins(6, 6, 6, 6)

        # pasek adresu: obręb / grupa / oddział / wydzielenie (edycja =
        # przeadresowanie albo adres nowego wydzielenia, zapis po "Zapisz")
        # + adres leśny do skopiowania
        self.pasek_adr = QWidget()
        gora = QHBoxLayout(self.pasek_adr)
        gora.setContentsMargins(0, 0, 0, 0)
        gora.setSpacing(4)
        f = QFont(self.font())
        f.setBold(True)
        f.setPointSize(f.pointSize() + 1)
        fm = QFontMetrics(f)
        # etykiety nad polami, małą czcionką - pasek mieści się w minimalnej
        # szerokości okna (etykiety obok pól zabierały ~150 px)
        f_etyk = QFont(self.font())
        f_etyk.setPointSize(max(6, self.font().pointSize() - 2))

        def kolumna(nag, pole):
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(0)
            lbl = QLabel(nag)
            lbl.setFont(f_etyk)
            v.addWidget(lbl, 0, Qt.AlignLeft)
            v.addWidget(pole)
            gora.addWidget(w, 0, Qt.AlignBottom)

        self.pola_adr = {}
        for czesc, nag, wzor, znaki, tip in (
                ('obreb', 'Obręb', r'\d{0,4}', 4, 'Obręb ewidencyjny '
                 '(4 cyfry, musi istnieć w bazie)'),
                ('grp', 'Gr.', r'\d{0,2}', 2, 'Grupa / forma własności '
                 '(10 - prywatni, 05 - gmina, 99 - współwłasność)'),
                ('oddz', 'Oddz.', r'\d{0,4}', 4, 'Oddział (1-9999)'),
                ('wydz', 'Wydz.', r'[a-zA-Z]{0,2}', 2, 'Litera wydzielenia '
                 'albo Lz; puste - następna wolna w oddziale')):
            e = QLineEdit()
            e.setFont(f)
            e.setMaxLength(znaki)
            e.setValidator(QRegExpValidator(QRegExp(wzor), e))
            e.setFixedWidth(fm.width('0' * znaki) + 14)
            e.setAlignment(Qt.AlignCenter)
            e.setToolTip(tip)
            e.textEdited.connect(
                lambda t, c=czesc: self._zmiana_adresu(c, t))
            e.editingFinished.connect(
                lambda c=czesc: self._koniec_adresu(c))
            self.pola_adr[czesc] = e
            kolumna(nag, e)
            if czesc == 'obreb':
                # nazwa obrębu z F_COMMUNITY - tylko do odczytu (zaznacz
                # i Ctrl+C), nic z tego okna nie trafia do bazy
                self.ed_nazwa_obr = QLineEdit()
                self.ed_nazwa_obr.setReadOnly(True)
                self.ed_nazwa_obr.setFont(f)
                self.ed_nazwa_obr.setFocusPolicy(Qt.ClickFocus)
                self.ed_nazwa_obr.setToolTip(
                    'Nazwa obrębu (F_COMMUNITY) - zaznacz i skopiuj (Ctrl+C); '
                    'tylko podgląd, bez zapisu do bazy')
                # pusta etykieta - pole w jednej linii z pozostałymi
                kolumna('', self.ed_nazwa_obr)
        gora.addSpacing(8)
        self.ed_adres = QLineEdit()
        self.ed_adres.setReadOnly(True)
        fa = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        fa.setBold(True)
        fa.setPointSize(f.pointSize())
        self.ed_adres.setFont(fa)
        self.ed_adres.setFixedWidth(QFontMetrics(fa).width('W' * 25) + 12)
        self.ed_adres.setToolTip('Adres leśny - zaznacz i skopiuj (Ctrl+C)')
        gora.addWidget(self.ed_adres, 0, Qt.AlignBottom)
        self.btn_zaadresuj = QToolButton()
        self.btn_zaadresuj.setText('Zaadresuj poligon')
        self.btn_zaadresuj.clicked.connect(self._zaadresuj_poligon)
        gora.addWidget(self.btn_zaadresuj, 0, Qt.AlignBottom)
        gora.addStretch(1)
        # numer karty pomiarowej (NR_ROBO, np. TK-269) - tylko w trybie
        # klepania z raportu (pokaz_karte_klepania), poza nim puste
        self.ed_nr_karty = QLineEdit()
        self.ed_nr_karty.setReadOnly(True)
        self.ed_nr_karty.setFocusPolicy(Qt.ClickFocus)
        fk = QFont(f)
        fk.setPointSize(f.pointSize() + 1)
        self.ed_nr_karty.setFont(fk)
        self.ed_nr_karty.setAlignment(Qt.AlignCenter)
        # 10 znaków numeru w postaci kod taksatora + liczba (TK-269)
        self.ed_nr_karty.setFixedWidth(
            QFontMetrics(fk).width('MM-0000000') + 12)
        self.ed_nr_karty.setToolTip(
            'Numer klepanej karty pomiarowej (raport kart do klepania) - '
            'zaznacz i skopiuj (Ctrl+C); poza klepaniem puste')
        kolumna('Karta', self.ed_nr_karty)
        glowny.addWidget(self.pasek_adr)

        self.przewijanie = QScrollArea()
        self.przewijanie.setWidgetResizable(True)
        self.przewijanie.setFrameShape(QFrame.NoFrame)
        self.tresc = QWidget()
        self.lay_tresc = QVBoxLayout(self.tresc)
        self.lay_tresc.setContentsMargins(0, 0, 0, 0)
        self.przewijanie.setWidget(self.tresc)
        # zakładki obejmują tylko środek: pasek adresu i pasek funkcji są
        # wspólne (pasek funkcji wyszarzony na Ewidencji)
        self.zakladki = QTabWidget()
        self.zakladki.setDocumentMode(True)
        self.zakladki.addTab(self.przewijanie, 'Opis wydzielenia')
        self.ewidencja = WidokEwidencji(self)
        self.zakladki.addTab(self.ewidencja, 'Ewidencja')
        self.rozliczenie = opis_rozliczenie.WidokRozliczenia(self)
        self.zakladki.addTab(self.rozliczenie, 'Rozliczenie powierzchni')
        glowny.addWidget(self.zakladki)

        # --- opis wydzielenia
        self.lay_tresc.addWidget(_sekcja('Opis wydzielenia'))
        self.t_opis = QTableWidget(1, len(KOLUMNY_OPIS))
        self.t_opis.setHorizontalHeaderLabels([k[0] for k in KOLUMNY_OPIS])
        self.t_opis.verticalHeader().setVisible(False)
        self.t_opis.verticalHeader().setDefaultSectionSize(22)
        self.t_opis.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.t_opis.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.t_opis.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.t_opis._bazowe = self._szerokosci_opisu()
        self.t_opis._stale = set()
        _ustaw_szerokosci(self.t_opis, 1.0)
        _bez_przewijania(self.t_opis)
        self.t_opis.setItemDelegate(_DelegatTabeli(
            self, [('kod' if k[2] in ('kod', 'lista') else 'liczba', k[3])
                   for k in KOLUMNY_OPIS],
            lambda r, c, t: self.ustaw_pole(KOLUMNY_OPIS[c][1], t, r),
            lambda r, c, e: self._enter_opis(r, c, e),
            self._podpowiedz_opis, lambda r, c, k: self._strzalka_opis(r, c, k),
            dol_otwiera_liste=True))
        if not self.tylko_odczyt:
            self.t_opis.installEventFilter(self)
        self.t_opis.setSelectionMode(QAbstractItemView.SingleSelection)
        self.t_opis.setEditTriggers(
            QAbstractItemView.NoEditTriggers if self.tylko_odczyt else
            QAbstractItemView.CurrentChanged | QAbstractItemView.DoubleClicked
            | QAbstractItemView.SelectedClicked
            | QAbstractItemView.EditKeyPressed
            | QAbstractItemView.AnyKeyPressed)
        _dopasuj(self.t_opis)
        self.lay_tresc.addWidget(self.t_opis)

        # --- opis drzewostanu (grupy warstw)
        self.lay_tresc.addWidget(_sekcja('Opis drzewostanu'))
        self.lbl_blad_wydz = QLabel()
        self.lbl_blad_wydz.setWordWrap(True)
        self.lbl_blad_wydz.setStyleSheet('color: #c00000; font-weight: bold;')
        self.lbl_blad_wydz.hide()
        self.lay_tresc.addWidget(self.lbl_blad_wydz)
        self.kontener_warstw = QWidget()
        self.lay_warstw = QVBoxLayout(self.kontener_warstw)
        self.lay_warstw.setContentsMargins(0, 0, 0, 0)
        self.lay_warstw.setSpacing(2)
        self.lay_tresc.addWidget(self.kontener_warstw)

        # --- wskazania + informacje różne
        dol = QHBoxLayout()
        dol.setSpacing(6)  # jawnie - liczona niżej szerokość prawej kolumny
        lewa_w = QWidget()
        lewa = QVBoxLayout(lewa_w)
        self._lewa_w, self._dol = lewa_w, dol
        lewa.setContentsMargins(0, 0, 0, 0)
        naglowek_zab = QHBoxLayout()
        naglowek_zab.addWidget(_sekcja('Wskazania gospodarcze'))
        naglowek_zab.addStretch(1)
        # generator zabiegów jak "Dopisz/sprawdź zabiegi" (tryb Dopisz, bez
        # Janczulewicza) dla bieżącego wydzielenia + modyfikator pozyskania
        self.lbl_mod_trzeb = QLabel('pozyskanie +')
        naglowek_zab.addWidget(self.lbl_mod_trzeb)
        self.spin_mod_trzeb = QSpinBox()
        self.spin_mod_trzeb.setRange(0, 30)
        self.spin_mod_trzeb.setSuffix(' %')
        self.spin_mod_trzeb.setToolTip(
            'Zwiększenie % pozyskania w trzebieżach i czyszczeniach późnych '
            '(TW, TP, CP-P) o podaną liczbę punktów procentowych - maks. 20% '
            '(jak "modyfikator trzebieży" w Dopisz/sprawdź zabiegi)')
        try:
            self.spin_mod_trzeb.setValue(int(QSettings('LasR', 'LasR').value(
                'opis_zabiegi_mod_trzeb', 0)))
        except (TypeError, ValueError):
            pass
        self.spin_mod_trzeb.valueChanged.connect(
            lambda v: QSettings('LasR', 'LasR').setValue(
                'opis_zabiegi_mod_trzeb', v))
        naglowek_zab.addWidget(self.spin_mod_trzeb)
        self.btn_dodaj_zab = QPushButton('Dodaj zabiegi')
        self.btn_dodaj_zab.setToolTip(
            'Czyści zabiegi na karcie i planuje je od nowa dla aktualnego '
            'stanu karty według logiki "Dopisz/sprawdź zabiegi" (tryb '
            'Dopisz, bez trybu Janczulewicza), uzupełnia uwagi. Zmiany '
            'trafiają do bazy dopiero po "Zapisz" (jedna transakcja); '
            'Ctrl+Z cofa całe generowanie.')
        self.btn_dodaj_zab.clicked.connect(self.dodaj_zabiegi)
        naglowek_zab.addWidget(self.btn_dodaj_zab)
        for w in (self.lbl_mod_trzeb, self.spin_mod_trzeb, self.btn_dodaj_zab):
            w.setVisible(not self.tylko_odczyt)
        lewa.addLayout(naglowek_zab)
        self.t_zab = _tabela_edytowalna(
            KOLUMNY_ZABIEGI + [KOLUMNA_USUN], self,
            lambda r, c, t: self.ustaw_zabieg(r, KOLUMNY_ZABIEGI[c][1], t),
            lambda r, c, e: self._enter_zabieg(r, c),
            None, lambda r, c, k: self._strzalka_zabieg(r, c, k))
        self.t_zab.cellClicked.connect(self._klik_zabiegu)
        lewa.addWidget(self.t_zab)
        lewa.addWidget(_sekcja('Powierzchnie nie tworzące wydzielenia (PNSW)'))
        self.t_pnsw = _tabela_edytowalna(
            KOLUMNY_PNSW + [KOLUMNA_USUN], self,
            lambda r, c, t: self.ustaw_pnsw(r, KOLUMNY_PNSW[c][1], t),
            lambda r, c, e: self._enter_pnsw(r, c),
            None, lambda r, c, k: self._strzalka_pnsw(r, c, k))
        self.t_pnsw.cellClicked.connect(self._klik_pnsw)
        lewa.addWidget(self.t_pnsw)
        lewa.addStretch(1)
        dol.addWidget(lewa_w)
        # prawa kolumna o stałej szerokości (z przycisków fraz) - pole nie
        # rozpycha się na całą wolną szerokość okna
        prawa_w = QWidget()
        prawa = QVBoxLayout(prawa_w)
        prawa.setContentsMargins(0, 0, 0, 0)
        naglowek_info = QHBoxLayout()
        naglowek_info.addWidget(_sekcja('Informacje różne'))
        self.lbl_licznik = QLabel()
        naglowek_info.addStretch(1)
        naglowek_info.addWidget(self.lbl_licznik)
        prawa.addLayout(naglowek_info)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(self.tylko_odczyt)
        self.info.setFixedHeight(100)
        self.info.textChanged.connect(self._zmiana_info)
        prawa.addWidget(self.info)
        # gotowe frazy - te same co w generatorze opisów (opis_pkt)
        # siatka, a nie rząd: przyciski nie mogą poszerzać kolumny (okno ma
        # stałą szerokość, wyszedłby poziomy pasek przewijania)
        self.btn_frazy = []
        siatka_fraz = QGridLayout()
        siatka_fraz.setSpacing(4)
        for etykieta, fraza in FRAZY_INF_ROZNE:
            btn = QPushButton(etykieta)
            btn.setToolTip(f'Dopisuje do Informacji różnych: {fraza}')
            btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            btn.clicked.connect(
                lambda _zazn, f=fraza: self.wstaw_fraze(f))
            self.btn_frazy.append(btn)
        # prawa krawędź równo z tabelą Opis wydzielenia; trzy kolumny
        # przycisków, gdy najdłuższa etykieta się mieści, inaczej dwie
        # (wtedy kolumna co najmniej na dwa przyciski)
        sp = siatka_fraz.spacing()
        szer_btn = max(QFontMetrics(b.font()).horizontalAdvance(b.text())
                       for b in self.btn_frazy) + 12
        szer_prawej = max(
            2 * szer_btn + sp,
            self.t_opis.width() - lewa_w.sizeHint().width() - dol.spacing())
        kolumny = 3 if 3 * szer_btn + 2 * sp <= szer_prawej else 2
        for nr, btn in enumerate(self.btn_frazy):
            siatka_fraz.addWidget(btn, nr // kolumny, nr % kolumny)
        prawa.addLayout(siatka_fraz)
        prawa.addStretch(1)
        prawa_w.setFixedWidth(szer_prawej)
        self._prawa_w, self._szer_prawej_min = prawa_w, 2 * szer_btn + sp
        dol.addWidget(prawa_w, 0, Qt.AlignTop)
        dol.addStretch(1)
        self.lay_tresc.addLayout(dol)
        self.lay_tresc.addStretch(1)

        # --- przyciski na dole okna (z dala od zamykania okna), cztery
        # grupy oddzielone kreskami: Usuń | Cofnij, Cofnij wszystko |
        # Skopiuj opis z... | status + Zapisz (usuwanie po przeciwnej
        # stronie niż Zapisz)
        self.pasek_funkcji = QWidget()
        self.pasek = QHBoxLayout(self.pasek_funkcji)
        self.pasek.setContentsMargins(0, 0, 0, 0)
        self.pasek.setSpacing(4)
        self._sep_paska = []

        def oddziel():
            linia = QFrame()
            linia.setFrameShape(QFrame.VLine)
            linia.setFrameShadow(QFrame.Sunken)
            self._sep_paska.append(linia)
            self.pasek.addSpacing(6)
            self.pasek.addWidget(linia)
            self.pasek.addSpacing(6)

        self.btn_usun = QPushButton('Usuń wydzielenie')
        self.btn_usun.setToolTip(
            'Usuwa z bazy wydzielenie z całym opisem - warstwy, gatunki, '
            'zabiegi, TD, cechy, PNSW (geometria na mapie zostaje). Przed '
            'usunięciem kopia bazy i zapis do dziennika.')
        self.btn_usun.setStyleSheet(
            'QPushButton { color: white; background: #c62828; '
            'padding: 3px 10px; } '
            'QPushButton:disabled { background: #e8b4b4; }')
        self.btn_usun.clicked.connect(self.usun_wydzielenie)
        self.pasek.addWidget(self.btn_usun)
        oddziel()
        self.btn_cofnij_krok = QPushButton('Cofnij')
        self.btn_cofnij_krok.clicked.connect(self.cofnij_krok)
        self.pasek.addWidget(self.btn_cofnij_krok)
        self.btn_cofnij = QPushButton('Cofnij wszystko')
        self.btn_cofnij.setToolTip(
            'Przywraca stan wydzielenia z bazy (odrzuca wszystkie niezapisane '
            'zmiany). Można to odwrócić przyciskiem "Cofnij" / Ctrl+Z.')
        self.btn_cofnij.clicked.connect(self._cofnij)
        self.pasek.addWidget(self.btn_cofnij)
        oddziel()
        self.btn_skopiuj = QPushButton('Skopiuj opis z...')
        self.btn_skopiuj.setCheckable(True)
        self.btn_skopiuj.setToolTip(
            'Wskaż LPM na mapie wydzielenie, z którego opis zastąpi opis na '
            'karcie (warstwy, gatunki, TD, cechy, zabiegi - pow. zabiegów '
            'przeliczona do pow. wydzielenia, masa do przeliczenia w TPU; '
            'adres i PNSW bez zmian). Podgląd PPM włącza się na czas '
            'kopiowania i wraca do poprzedniego ustawienia po "Zapisz". '
            'Esc - anuluj, Ctrl+Z - cofnij kopię.')
        self.btn_skopiuj.setStyleSheet(
            'QPushButton:checked { background: #1565c0; color: white; '
            'font-weight: bold; border: 1px solid #0d47a1; }')
        self.btn_skopiuj.toggled.connect(self._przelacz_kopiowanie)
        self.pasek.addWidget(self.btn_skopiuj)
        self.btn_bdl = QPushButton('Pobierz opis BDL')
        self.btn_bdl.setCheckable(True)
        self.btn_bdl.setToolTip(
            'Krzyżykiem wskaż LPM miejsce na mapie: opis wydzielenia BDL z '
            'tego miejsca zastąpi opis na karcie (warstwy, gatunki, TSL, TD '
            'z TSL). Wiek, pierśnica, wysokość i masa przeliczone ze stanu '
            'BDL na bieżący rok. Adres, powierzchnia, PNSW, zabiegi '
            'i Informacje różne bez zmian. Do bazy po "Zapisz"; Esc - anuluj, '
            'Ctrl+Z - cofnij.')
        self.btn_bdl.setStyleSheet(
            'QPushButton:checked { background: #1565c0; color: white; '
            'font-weight: bold; border: 1px solid #0d47a1; }')
        self.btn_bdl.toggled.connect(self._przelacz_bdl)
        self.pasek.addWidget(self.btn_bdl)
        oddziel()
        # status (wynik zabiegów, zapisu, błędy) - wolne miejsce przed
        # Zapisz, który zostaje dociśnięty do prawej
        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setAlignment(Qt.AlignCenter)
        self.pasek.addWidget(self.lbl_status, 1)
        self.btn_zapisz = QPushButton('Zapisz')
        self.btn_zapisz.setToolTip(
            'Zapisuje zmiany wydzielenia w bazie (jedna transakcja; przed '
            'pierwszą zmianą w sesji - kopia bazy). Przy błędach '
            '(czerwone) - ostrzeżenie z możliwością zapisu mimo błędów.')
        self.btn_zapisz.clicked.connect(self.zapisz)
        self.pasek.addWidget(self.btn_zapisz)
        glowny.addWidget(self.pasek_funkcji)
        self.zakladki.currentChanged.connect(self._zmiana_zakladki)

        QShortcut(QKeySequence('Ctrl+Z'), self, self.cofnij_krok,
                  context=Qt.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence('Ctrl+Y'), self, self.ponow_krok,
                  context=Qt.WidgetWithChildrenShortcut)
        # klepanie z raportu: zapisz i następna / poprzednia karta
        for klawisze, kierunek in (('Alt+Return', 1), ('Alt+Enter', 1),
                                   ('Alt+Backspace', -1)):
            QShortcut(QKeySequence(klawisze), self,
                      lambda k=kierunek: self.zapisz_i_dalej(k),
                      context=Qt.WidgetWithChildrenShortcut)
        self.info.installEventFilter(self)
        for pole in self.findChildren((QLineEdit, QPlainTextEdit)):
            if pole is not self.info:
                pole.installEventFilter(self)

        szer_okna = max(
            self.t_opis.width(), SZEROKOSC_GRUPY,
            sum(k[5] for k in KOLUMNY_ZABIEGI) + KOLUMNA_USUN[5] + 260,
        ) + 12 + 20  # marginesy + ewentualny pasek przewijania
        # pasek adresu (z numerem karty) musi zmieścić się w minimalnej
        # szerokości - nadmiar zabiera pole adresu leśnego (zapas ponad
        # długość ADR_LES), nazwa obrębu i tak się ściska
        nadmiar = self.pasek_adr.minimumSizeHint().width() - (szer_okna - 12)
        if nadmiar > 0:
            self.ed_adres.setFixedWidth(max(
                self.ed_adres.maximumWidth() - nadmiar,
                QFontMetrics(self.ed_adres.font()).width('W' * 22) + 12))
        # szerokość z układu = minimalna; okno można płynnie poszerzać
        # (resizeEvent -> _skaluj)
        self._szer_min = szer_okna
        self.setMinimumWidth(szer_okna)
        self.resize(szer_okna, self.height())

    # stała część szerokości okna (marginesy + pasek przewijania) - nie
    # skaluje się razem z treścią
    _MARGINES_OKNA = 12 + 20

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._szer_min:
            return
        wsp = max(1.0, (self.width() - self._MARGINES_OKNA)
                  / (self._szer_min - self._MARGINES_OKNA))
        if abs(wsp - self.wsp) > 0.001:
            self.wsp = wsp
            self._skaluj()

    def _skaluj(self):
        """Szerokości tabel karty i kolumny Informacji wg self.wsp
        (proporcjonalnie, minimum - szerokości z budowy okna)."""
        _ustaw_szerokosci(self.t_opis, self.wsp)
        _ustaw_szerokosci(self.t_zab, self.wsp)
        _ustaw_szerokosci(self.t_pnsw, self.wsp)
        for g in self.grupy:
            if not sip.isdeleted(g):
                g.skaluj(self.wsp)
        # Informacje różne - prawa krawędź równo z tabelą Opis wydzielenia
        self._lewa_w.layout().invalidate()
        self._prawa_w.setFixedWidth(max(
            self._szer_prawej_min,
            self.t_opis.width() - self._lewa_w.sizeHint().width()
            - self._dol.spacing()))

    def _pokaz(self, tekst_statusu):
        """Czyści kartę (brak/nieznane wydzielenie)."""
        self.dane = self.oryginal = None
        self.aint = None
        self.walidacja = {}
        self._historia, self._ponow = [], []
        self._tekst_uwag = ''
        self.lbl_blad_wydz.hide()
        self.t_opis.clearContents()
        self.t_opis.setRowCount(1)
        _dopasuj(self.t_opis)
        self._wyczysc_warstwy()
        self.t_zab.setRowCount(0)
        _dopasuj(self.t_zab)
        self.walidacja_pnsw = {}
        self._wypelnij_pnsw()
        self.info.blockSignals(True)
        self.info.setPlainText('')
        self.info.blockSignals(False)
        self.lbl_licznik.setText('')
        self.adres_bazy = None
        self._poligon, self._adr_warstwy = None, set()
        self._wypelnij_adres()
        self._status(tekst_statusu)
        self._ustaw_tytul()
        self._koniec_kopii()
        self._odswiez_przyciski()
        self._dopasuj_okno()

    def oryginalna_warstwa(self, kod):
        if self.oryginal is None:
            return None
        return next((w for w in self.oryginal['WARSTWY']
                     if w['STOREY_CD'] == kod), None)

    def komorka(self, tekst, komunikaty, zmienione, slow=None, wartosc=None):
        """Komórka z kolorem: błąd > ostrzeżenie > zmienione; podpowiedź -
        komunikaty reguł i opis kodu ze słownika."""
        it = QTableWidgetItem(tekst)
        komunikaty = komunikaty or []
        poziomy = {p for p, *_ in komunikaty}
        tlo = BLEDNE if ow.BLAD in poziomy else \
            OSTRZEGAWCZE if ow.OSTRZ in poziomy else \
            ZMIENIONE if zmienione else None
        if tlo is not None:
            it.setBackground(QBrush(tlo))
            # jasne tło - ciemny tekst (czytelne także w ciemnym motywie)
            it.setForeground(QBrush(QColor(20, 20, 20)))
        tip = [('BŁĄD' if p == ow.BLAD else 'Uwaga') +
               (f' {k}' if k else '') + f': {tx}' for p, k, tx in komunikaty]
        s = self.slowniki.get(slow) if slow else None
        if s is not None and wartosc:
            tip.append(s.opis(str(wartosc)))
        if tip:
            it.setToolTip('\n'.join(tip))
        if self.tylko_odczyt:
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        return it

    def _przelicz(self):
        self.walidacja = ow.waliduj(self.dane['WARSTWY'],
                                    self.dane['AREA_TYPE_CD'],
                                    self.panel.tablice_kontroli())
        self.walidacja_pnsw = opn.waliduj(self.dane['PNSW'], self.pow_wydz)
        bledy, ostrz = _liczby_uwag(self.walidacja, self.walidacja_pnsw,
                                    self.dane['WARSTWY'])
        tekst = []
        if bledy:
            tekst.append(f'błędy: {bledy}')
        if ostrz:
            tekst.append(f'ostrzeżenia: {ostrz}')
        self._tekst_uwag = '  '.join(tekst)
        self._ustaw_tytul()
        # uwagi bez własnej komórki (np. brak warstwy DRZEW)
        wydz = self.walidacja.get(('wydz', None, None), [])
        self.lbl_blad_wydz.setText('\n'.join(tx for _p, _k, tx in wydz))
        self.lbl_blad_wydz.setVisible(bool(wydz))

    def _odbuduj_grupy(self, rozwiniete=None):
        """Grupy warstw od nowa (po dodaniu/usunięciu warstwy albo
        wczytaniu). rozwiniete: {kod: bool} - stan do zachowania."""
        self._wyczysc_warstwy()
        for wi in range(len(self.dane['WARSTWY'])):
            grupa = _GrupaWarstwy(self, wi)
            if rozwiniete is not None:
                grupa.ustaw(rozwiniete.get(grupa.kod, True))
            grupa.btn.toggled.connect(
                lambda _r: QTimer.singleShot(0, self._dopasuj_okno))
            self.lay_warstw.addWidget(grupa)
            self.grupy.append(grupa)
        if not self.dane['WARSTWY']:
            self.lay_warstw.addWidget(QLabel('  (brak warstw)'))
        if not self.tylko_odczyt:
            obecne = {w['STOREY_CD'] for w in self.dane['WARSTWY']}
            wolne = [k for k in ow.PRAKTYCZNE if k not in obecne]
            if wolne:
                btn = QToolButton()
                btn.setText('+ Warstwa')
                btn.setToolTip('Dodaje warstwę (z klawiatury: trzeci Enter '
                               'na końcu ostatniej warstwy)')
                btn.setPopupMode(QToolButton.InstantPopup)
                menu = QMenu(btn)
                for k in wolne:
                    menu.addAction(k, lambda k=k: self.dodaj_warstwe(k))
                btn.setMenu(menu)
                wiersz = QHBoxLayout()
                wiersz.setContentsMargins(0, 0, 0, 0)
                wiersz.addWidget(btn)
                wiersz.addStretch(1)
                kontener = QWidget()
                kontener.setLayout(wiersz)
                self.lay_warstw.addWidget(kontener)

    def _stan_grup(self):
        return {g.kod: g.btn.isChecked() for g in self.grupy
                if not sip.isdeleted(g)}

    def _wyczysc_warstwy(self):
        self.grupy = []
        while self.lay_warstw.count():
            w = self.lay_warstw.takeAt(0).widget()
            if w is not None:
                w.deleteLater()

    def _wypelnij(self, dane, warstwy, gatunki, zabiegi):
        self.dane = dane
        self.oryginal = copy.deepcopy(dane)
        self._historia, self._ponow = [], []
        self._info_krok = False
        self._wypelnij_opis()

        self._przelicz()
        self._odbuduj_grupy()

        self._wypelnij_zabiegi()
        self._wypelnij_pnsw()

        self.info.blockSignals(True)
        self.info.setPlainText(dane['SUBAREA_INFO'])
        self.info.blockSignals(False)
        self._licznik()
        self._adr_krok = False
        self._wypelnij_adres()
        self._status('')
        # świeży stan z bazy (po "Zapisz" albo inne wydzielenie) - koniec
        # kopiowania opisu
        self._koniec_kopii()
        self._odswiez_przyciski()
        # rozmiary widgetów są wiarygodne dopiero po wyświetleniu/polerowaniu
        QTimer.singleShot(0, self._uloz_grupy)

    def _wypelnij_opis(self):
        """Opis wydzielenia: cechy i TD w osobnych wierszach (jak w
        Taksatorze), pozostałe pola w pierwszym wierszu. W trybie edycji
        pod ostatnią cechą/TD jest jeden pusty wiersz do dopisania."""
        dl = max(len(self.dane['FOREST_PEC_CD']), len(self.dane['TD']))
        wierszy = max(1, dl + (0 if self.tylko_odczyt else 1))
        self.t_opis.setRowCount(wierszy)
        for c, (_n, pole, typ, slow) in enumerate(KOLUMNY_OPIS):
            s = self.slowniki.get(slow)
            for r in range(wierszy):
                edytowalna = not self.tylko_odczyt
                zmienione = False
                if typ == 'lista':
                    lst, org = self.dane[pole], self.oryginal[pole]
                    tekst = lst[r] if r < len(lst) else ''
                    # dopisywać można tylko bezpośrednio pod ostatnim kodem
                    edytowalna = edytowalna and r <= len(lst)
                    zmienione = tekst != (org[r] if r < len(org) else '')
                    tip = s.opis(tekst) if s and tekst else ''
                elif r > 0:
                    tekst, tip, edytowalna = '', '', False
                elif typ == 'liczba':
                    v = self.dane[pole]
                    # drewno martwe w liczbach całkowitych; ułamek z bazy
                    # widoczny (bez cichego zaokrąglania)
                    tekst = '' if _pusty(v) else _fmt(
                        v, 0 if float(v).is_integer() else 2)
                    tip = ''
                    zmienione = v != self.oryginal[pole]
                else:
                    tekst = self.dane[pole]
                    tip = s.opis(tekst) if s and tekst else ''
                    zmienione = tekst != self.oryginal[pole]
                it = QTableWidgetItem(tekst)
                if tip:
                    it.setToolTip(tip)
                if not edytowalna:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if zmienione:
                    it.setBackground(QBrush(ZMIENIONE))
                    it.setForeground(QBrush(QColor(20, 20, 20)))
                self.t_opis.setItem(r, c, it)
        _dopasuj(self.t_opis)

    def _uloz_grupy(self):
        """DRZEW zawsze rozwinięte, pozostałe - dopóki okno mieści się na
        ekranie (bez przewijania)."""
        if sip.isdeleted(self):
            return
        ekran = QApplication.desktop().availableGeometry(self)
        limit = int(ekran.height() * 0.9)
        for g in self.grupy:
            g.ustaw(g.kod == 'DRZEW')
        for g in self.grupy:
            if g.kod == 'DRZEW':
                continue
            g.ustaw(True)
            if self._wysokosc_tresci() > limit:
                g.ustaw(False)
        self._dopasuj_okno()

    def _wysokosc_tresci(self):
        """Wysokość całego okna potrzebna, by pokazać treść bez
        przewijania."""
        self.tresc.setMinimumHeight(0)
        self.lay_tresc.activate()
        m = self.layout().contentsMargins()
        return (self.tresc.sizeHint().height()
                + self.pasek_adr.sizeHint().height()
                + self.zakladki.tabBar().sizeHint().height()
                + self.btn_zapisz.sizeHint().height()
                + m.top() + m.bottom() + 2 * self.layout().spacing() + 4)

    def _dopasuj_okno(self):
        """Okno dopasowane do treści (maks. 90% ekranu - dopiero wtedy
        przewijanie), tylko rośnie. Minimalna wysokość treści zapobiega jej
        zgniataniu przez obszar przewijania."""
        if sip.isdeleted(self):
            return
        ekran = QApplication.desktop().availableGeometry(self)
        # okno tylko rośnie (największa wysokość z tego połączenia), żeby
        # nie skakało przy przełączaniu wydzieleń; powyżej 90% - przewijanie
        h = min(max(self._wysokosc_tresci(), self.panel.max_h),
                int(ekran.height() * 0.9))
        # nigdy poniżej bieżącej wysokości (okno powiększone ręcznie albo
        # przez układ przy minimalnej wysokości treści)
        if self.isVisible():
            h = max(h, self.height())
        self.panel.max_h = h
        self.tresc.setMinimumHeight(self.tresc.sizeHint().height())
        self.resize(self.width(), h)

    # ------------------------------------------------------------ edycja

    def ustaw_pole(self, pole, tekst, wiersz=0):
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt:
            return
        przed = copy.deepcopy(self.dane)
        nag = next(k[0] for k in KOLUMNY_OPIS if k[1] == pole)
        self._ustaw_pole(pole, tekst, wiersz)
        if pole == 'AREA_TYPE_CD' and self.dane[pole] == RODZAJ_LZ and \
                przed[pole] != RODZAJ_LZ:
            self._dopisz_info_lz()  # ten sam krok historii co rodzaj
        self._do_historii(nag.replace('\n', ' '), przed)
        td = ow.TD_DLA_TSL.get(self.dane['SITE_TYPE_CD'])
        if pole == 'SITE_TYPE_CD' and td:
            self._status(f'TD dla {self.dane["SITE_TYPE_CD"]}: {td} - '
                         'podpowiedź w kolumnie TD, Enter przyjmuje',
                         '#1f5fa8')

    def _dopisz_info_lz(self):
        """Rodzaj pow. LZ-Ł: do Informacji różnych "LZ ze względu na
        powierzchnię" (jak Dopisz opisy taksacyjne), po spacji, bez
        dublowania i w limicie MAX_INFO; zmiana tylko w self.dane - krok
        historii zapisuje wywołujący razem z rodzajem."""
        obecny = (self.dane['SUBAREA_INFO'] or '').strip()
        if re.search(rf'(?<!\w){re.escape(INFO_LZ)}(?!\w)', obecny):
            return
        nowy = f'{obecny} {INFO_LZ}' if obecny else INFO_LZ
        if len(nowy) > MAX_INFO:
            self._blad(f'Informacje różne: "{INFO_LZ}" nie mieści się '
                       f'w limicie {MAX_INFO} znaków')
            return
        self.dane['SUBAREA_INFO'] = nowy
        self.info.blockSignals(True)
        self.info.setPlainText(nowy)
        self.info.blockSignals(False)
        self._info_krok = False
        self._licznik()

    def _ustaw_pole(self, pole, tekst, wiersz=0):
        _n, _p, typ, slow = next(k for k in KOLUMNY_OPIS if k[1] == pole)
        tekst = (tekst or '').strip()
        s = self.slowniki.get(slow)
        if typ == 'liczba':
            if not tekst:
                nowa = None
            else:
                try:
                    nowa = float(tekst.replace(',', '.'))
                except ValueError:
                    return self._blad(f'"{tekst}" to nie liczba')
                if nowa < 0:
                    return self._blad('Wartość nie może być ujemna')
            self.dane[pole] = nowa
        elif typ == 'lista':
            lst = list(self.dane[pole])
            if not tekst:
                if wiersz < len(lst):
                    del lst[wiersz]  # pusta komórka = usunięcie kodu
            else:
                kod = s.rozwiaz(tekst) if s else None
                if kod is None:
                    return self._blad(f'Nieznany kod/numer: "{tekst}"')
                inne = [k for i, k in enumerate(lst) if i != wiersz]
                if kod in inne:
                    return self._blad(f'Kod {kod} już jest na liście')
                if wiersz < len(lst):
                    lst[wiersz] = kod
                else:
                    lst.append(kod)
            self.dane[pole] = lst
        else:
            if not tekst:
                nowa = ''
            else:
                nowa = s.rozwiaz(tekst) if s else None
                if nowa is None:
                    return self._blad(f'Nieznany kod/numer: "{tekst}"')
            self.dane[pole] = nowa
        self._wypelnij_opis()
        if pole == 'AREA_TYPE_CD':  # WAR33 zależy od rodzaju powierzchni
            self._przelicz()
        self._status('')
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)

    def _podpowiedz_opis(self, r, c):
        """Podpowiedź do pustej komórki opisu wydzielenia: TD z TSL
        (kolejne gatunki typu drzewostanu, których jeszcze nie ma)."""
        if self.dane is None or KOLUMNY_OPIS[c][1] != 'TD' or \
                r != len(self.dane['TD']):
            return None
        return ow.podpowiedz_td(self.dane['SITE_TYPE_CD'], self.dane['TD'])

    def _wartosc(self, typ, slow, tekst):
        """(ok, wartość) z tekstu komórki; przy błędzie komunikat w statusie."""
        tekst = (tekst or '').strip()
        if not tekst:
            return True, ('' if typ == 'kod' else None)
        if typ == 'kod':
            s = self.slowniki.get(slow)
            kod = s.rozwiaz(tekst) if s else None
            if kod is None:
                self._blad(f'Nieznany kod/numer: "{tekst}"')
                return False, None
            return True, kod
        try:
            v = float(tekst.replace(',', '.'))
        except ValueError:
            self._blad(f'"{tekst}" to nie liczba')
            return False, None
        if v < 0:
            self._blad('Wartość nie może być ujemna')
            return False, None
        if typ == 'calk':
            if not v.is_integer():
                self._blad(f'"{tekst}" - wymagana liczba całkowita')
                return False, None
            return True, int(v)
        return True, v

    def _po_zmianie_warstwy(self, wi):
        self._przelicz()
        if 0 <= wi < len(self.grupy):
            self.grupy[wi].odswiez()
        self._status('')
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)

    def ustaw_warstwe(self, wi, pole, tekst):
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt:
            return
        _n, _p, typ, slow, _m, _s = next(
            k for k in KOLUMNY_WARSTWY if k[1] == pole)
        ok, v = self._wartosc(typ, slow, tekst)
        if not ok:
            return
        przed = copy.deepcopy(self.dane)
        self.dane['WARSTWY'][wi][pole] = v
        info = self._masy_z_zd(wi) if pole == 'STANDDENSITY_INDEX' else ''
        self._do_historii(
            f"{self.dane['WARSTWY'][wi]['STOREY_CD']} - {_n}", przed)
        self._po_zmianie_warstwy(wi)
        if info:
            self._status(info)

    def ustaw_gatunek(self, wi, gi, pole, tekst):
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt:
            return
        gat = self.dane['WARSTWY'][wi]['gatunki']
        _n, _p, typ, slow, _m, _s = next(
            k for k in KOLUMNY_GATUNKI if k[1] == pole)
        ok, v = self._wartosc(typ, slow, tekst)
        if not ok:
            return
        przed = copy.deepcopy(self.dane)
        kod_w = self.dane['WARSTWY'][wi]['STOREY_CD']
        kod_g = gat[gi]['SPECIES_CD'] if gi < len(gat) else v
        info = ''
        if gi >= len(gat):
            if pole != 'SPECIES_CD' or not v:
                return
            gat.append({'SPEC_STOR_INT_NUM': None, 'SPECIES_CD': v,
                        'PART_CD': '', 'SPECIES_AGE': None, 'BHD': None,
                        'HEIGHT': None, 'SITE_CLASS_CD': '', 'VOLUME': None})
        else:
            gat[gi][pole] = v
            # wiersz znika dopiero, gdy wyczyszczono wszystkie jego komórki
            if all(ow.pusty(gat[gi][p]) for p in ow.POLA_GATUNKU):
                del gat[gi]
            else:
                info = self._masa_po_zmianie_gatunku(wi, gi, pole)
        self._do_historii(f'{kod_w} / {kod_g or "?"} - {_n}', przed)
        self._po_zmianie_warstwy(wi)
        if info:
            self._status(info)

    # ------------------------------ masa <-> zadrzewienie (DRZEW, wzór F3)

    def _masy_z_zd(self, wi):
        """Nadpisane Zd w DRZEW -> masy wszystkich gatunków na udziale
        1-10; zwraca tekst statusu."""
        w = self.dane['WARSTWY'][wi]
        zd = w['STANDDENSITY_INDEX']
        if w['STOREY_CD'] != ow.WARSTWA_MASY or zd is None:
            return ''
        if not self.panel.tablica_mas:
            return 'masy nie przeliczone - brak tablicy mas'
        policzone, zera, pominiete = 0, 0, []
        for g in w['gatunki']:
            if ow.udzial_masy(g) is None:
                continue
            m = ow.masa_z_zd(self.panel.tablica_mas, self.panel.grupy_bonit,
                             g, zd)
            if m is None:
                pominiete.append(g['SPECIES_CD'] or '?')
                continue
            if not m:
                # wynik 0 po zaokrągleniu - masa pusta (NULL), nie 0
                g['VOLUME'] = None
                zera += 1
                continue
            g['VOLUME'] = m
            policzone += 1
        if not policzone and not zera and not pominiete:
            return ''
        return f'masy z Zd {_fmt(zd, 1)}: {policzone}' + \
            (f', puste (wynik 0): {zera}' if zera else '') + \
            self._tekst_pominietych(pominiete)

    def _masa_po_zmianie_gatunku(self, wi, gi, pole):
        """DRZEW: wpisana masa -> Zd z mas; zmiana gatunku, udziału, wieku
        lub bonitacji -> masa tego gatunku z obecnego Zd (Zd bez zmian);
        zwraca tekst statusu."""
        w = self.dane['WARSTWY'][wi]
        if w['STOREY_CD'] != ow.WARSTWA_MASY:
            return ''
        if not self.panel.tablica_mas:
            return 'Zd nie przeliczone - brak tablicy mas' \
                if pole == 'VOLUME' else ''
        g = w['gatunki'][gi]
        if pole == 'VOLUME':
            if g['VOLUME'] is not None and g['VOLUME'] == ow.masa_z_zd(
                    self.panel.tablica_mas, self.panel.grupy_bonit, g,
                    w['STANDDENSITY_INDEX']):
                return ''  # masa zgodna z Zd (np. przyjęta podpowiedź)
            zd, pominiete = ow.zd_z_mas(self.panel.tablica_mas,
                                        self.panel.grupy_bonit, w['gatunki'])
            if zd is None:
                return 'Zd nie przeliczone' + (
                    self._tekst_pominietych(pominiete) if pominiete else
                    ' (brak gatunków z udziałem 1-10)')
            w['STANDDENSITY_INDEX'] = zd
            return f'Zd z mas: {_fmt(zd, 1)}' + \
                self._tekst_pominietych(pominiete)
        if pole not in ('SPECIES_CD', 'PART_CD', 'SPECIES_AGE',
                        'SITE_CLASS_CD'):
            return ''
        if (g['PART_CD'] or '').strip() in ('PJD', 'MJS'):
            # GAT17: dla PJD/MJS zasobność musi być pusta
            if g['VOLUME'] is None:
                return ''
            g['VOLUME'] = None
            return f'{g["SPECIES_CD"]}: masa usunięta (PJD/MJS)'
        m = ow.masa_z_zd(self.panel.tablica_mas, self.panel.grupy_bonit, g,
                         w['STANDDENSITY_INDEX'])
        if m is None:
            return ''
        if not m:
            # wynik 0 po zaokrągleniu - masa pusta (NULL), nie 0
            if g['VOLUME'] is None:
                return ''
            g['VOLUME'] = None
            return f'{g["SPECIES_CD"]}: masa z Zd = 0 - pole puste'
        g['VOLUME'] = m
        return f'{g["SPECIES_CD"]}: masa z Zd {_fmt(w["STANDDENSITY_INDEX"], 1)}' \
            f' = {m}'

    @staticmethod
    def _tekst_pominietych(pominiete):
        return f' (pominięte, brak w tablicy lub bez masy: ' \
            f'{", ".join(pominiete)})' if pominiete else ''

    def podpowiedz_bonitacji(self, wi, gi):
        """Bonitacja z tablic (gatunek, wiek, wysokość) do pustej komórki."""
        if self.dane is None or wi >= len(self.dane['WARSTWY']):
            return None
        gat = self.dane['WARSTWY'][wi]['gatunki']
        if gi >= len(gat):
            return None
        g = gat[gi]
        return ow.sugeruj_bonitacje(
            self.panel.tablica_bonit, self.panel.grupy_bonit,
            g['SPECIES_CD'], g['SPECIES_AGE'], g['HEIGHT'])

    def podpowiedz_gatunku(self, wi, gi, c):
        """Podpowiedź do pustej komórki gatunku: bonitacja z tablic, masa
        z Zd (DRZEW)."""
        if c >= len(KOLUMNY_GATUNKI):
            return None
        pole = KOLUMNY_GATUNKI[c][1]
        if pole == 'SITE_CLASS_CD':
            return self.podpowiedz_bonitacji(wi, gi)
        if pole == 'VOLUME':
            m = self._masa_do_uzupelnienia(wi, gi)
            return None if m is None else _fmt(m, KOLUMNY_GATUNKI[c][4])
        return None

    def _masa_do_uzupelnienia(self, wi, gi):
        """Masa z Zd dla gatunku z pustą masą w DRZEW albo None (brak
        tablicy mas, Zd, udziału 1-10, wieku, bonitacji, wpisu w tablicy;
        PJD/MJS - udział poza 1-10)."""
        if self.dane is None or self.tylko_odczyt or \
                wi >= len(self.dane['WARSTWY']) or not self.panel.tablica_mas:
            return None
        w = self.dane['WARSTWY'][wi]
        if w['STOREY_CD'] != ow.WARSTWA_MASY or gi >= len(w['gatunki']):
            return None
        g = w['gatunki'][gi]
        if g['VOLUME'] is not None:
            return None
        # wynik 0 po zaokrągleniu - nie wpisywać (masa zostaje pusta)
        return ow.masa_z_zd(self.panel.tablica_mas, self.panel.grupy_bonit,
                            g, w['STANDDENSITY_INDEX']) or None

    def uzupelnij_mase(self, wi, gi):
        """Pusta masa gatunku DRZEW -> masa z Zd (krok historii); nic, gdy
        nie da się policzyć albo masa jest wpisana."""
        if sip.isdeleted(self):
            return
        m = self._masa_do_uzupelnienia(wi, gi)
        if m is None:
            return
        przed = copy.deepcopy(self.dane)
        w = self.dane['WARSTWY'][wi]
        g = w['gatunki'][gi]
        g['VOLUME'] = m
        self._do_historii(f"{w['STOREY_CD']} / {g['SPECIES_CD'] or '?'} - "
                          'Zasob.', przed)
        self._po_zmianie_warstwy(wi)
        self._status(f'{g["SPECIES_CD"]}: masa z Zd '
                     f'{_fmt(w["STANDDENSITY_INDEX"], 1)} = {m}')

    def usun_gatunek(self, wi, gi):
        """Przycisk ✕ w wierszu gatunku."""
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt:
            return
        gat = self.dane['WARSTWY'][wi]['gatunki']
        if 0 <= gi < len(gat):
            przed = copy.deepcopy(self.dane)
            kod = gat[gi]['SPECIES_CD']
            del gat[gi]
            self._do_historii(f"usunięcie gatunku {kod} "
                              f"({self.dane['WARSTWY'][wi]['STOREY_CD']})", przed)
            self._po_zmianie_warstwy(wi)

    def idz_do_warstwy(self, wi):
        """Pierwsze wymagane pole warstwy: parametr (Zmiesz./Zd.) albo, gdy
        warstwa nie ma parametrów (PRZES), kod pierwszego gatunku."""
        if wi >= len(self.grupy):
            return
        g = self.grupy[wi]
        g.ustaw(True)
        self.przewijanie.ensureWidgetVisible(g)
        pola = ow.pola_wymagane_warstwy(g.kod)
        if pola:
            kolumny = [k[1] for k in KOLUMNY_WARSTWY]
            idz_do_komorki(g.tw, 0, kolumny.index(pola[0]))
        else:
            idz_do_komorki(g.tg, 0, 0)

    def strzalka_za_warstwa(self, wi):
        """↓ z ostatniego wiersza gatunków: parametry następnej warstwy."""
        if wi + 1 >= len(self.grupy):
            return
        g = self.grupy[wi + 1]
        g.ustaw(True)
        self.przewijanie.ensureWidgetVisible(g)
        idz_do_komorki(g.tw, 0, g.widoczne_parametry()[0])

    def strzalka_przed_warstwa(self, wi):
        """↑ z parametrów warstwy: ostatni wiersz gatunków poprzedniej
        warstwy, a z pierwszej warstwy - opis wydzielenia."""
        if wi > 0:
            g = self.grupy[wi - 1]
            g.ustaw(True)
            self.przewijanie.ensureWidgetVisible(g)
            idz_do_komorki(g.tg, g.tg.rowCount() - 1, 0)
        else:
            self.przewijanie.ensureWidgetVisible(self.t_opis)
            idz_do_komorki(self.t_opis, 0, 0)

    def _strzalka_opis(self, r, c, klawisz):
        """Strzałki w opisie wydzielenia (komórki nieedytowalne - pod
        pojedynczymi polami - pomijane); ↓ na końcu - pierwsza warstwa."""
        t = self.t_opis

        def edytowalna(rr, cc):
            it = t.item(rr, cc)
            return it is not None and bool(it.flags() & Qt.ItemIsEditable)

        if klawisz in (Qt.Key_Left, Qt.Key_Right):
            cc = c - 1 if klawisz == Qt.Key_Left else c + 1
            if 0 <= cc < len(KOLUMNY_OPIS):
                idz_do_komorki(t, r if edytowalna(r, cc) else 0, cc)
        elif klawisz == Qt.Key_Up:
            if r > 0:
                idz_do_komorki(t, r - 1, c)
        elif klawisz == Qt.Key_Down:
            if r + 1 < t.rowCount() and edytowalna(r + 1, c):
                idz_do_komorki(t, r + 1, c)
            elif self.grupy:
                g = self.grupy[0]
                g.ustaw(True)
                self.przewijanie.ensureWidgetVisible(g)
                idz_do_komorki(g.tw, 0, g.widoczne_parametry()[0])

    def po_ostatnim_wierszu(self, wi):
        if wi + 1 < len(self.dane['WARSTWY']):
            self.idz_do_warstwy(wi + 1)
        else:
            self.nowa_warstwa_z_klawiatury(wi)

    def nowa_warstwa_z_klawiatury(self, wi=-1):
        obecne = {w['STOREY_CD'] for w in self.dane['WARSTWY']}
        wolne = [k for k in ow.PRAKTYCZNE if k not in obecne]
        if not wolne or self.tylko_odczyt:
            return
        dlg = _NowaWarstwaDialog(self, wolne)
        if 0 <= wi < len(self.grupy):
            tg = self.grupy[wi].tg
            dlg.move(tg.mapToGlobal(QPoint(0, tg.height())))
        if dlg.exec_() != QDialog.Accepted or not dlg.kod:
            return
        self.dodaj_warstwe(dlg.kod)

    # -------------------------------------------- Enter w opisie wydzielenia

    def _enter_opis(self, r, c, _w_edycji):
        """Opis wydzielenia: Enter - następna kolumna; w cechach/TD po
        wpisanym kodzie niżej (kolejny kod), na pustym - następna kolumna;
        po ostatniej kolumnie - pierwsza warstwa (albo nowa warstwa).
        Rodzaj pow. INNE WYL/SUKCESJA - od razu do TSL (bez cech
        drzewostanu, budowy, uszkodzeń)."""
        if self.dane is None or self.tylko_odczyt:
            return
        _n, pole, typ, _s = KOLUMNY_OPIS[c]
        if pole == 'AREA_TYPE_CD' and \
                _txt(self.dane[pole]) in RODZAJE_OD_RAZU_DO_TSL:
            idz_do_komorki(self.t_opis, 0, next(
                i for i, k in enumerate(KOLUMNY_OPIS)
                if k[1] == 'SITE_TYPE_CD'))
        elif typ == 'lista' and r < len(self.dane[pole]):
            idz_do_komorki(self.t_opis, r + 1, c)
        elif c + 1 < len(KOLUMNY_OPIS):
            idz_do_komorki(self.t_opis, 0, c + 1)
        elif self.dane['WARSTWY']:
            self.idz_do_warstwy(0)
        else:
            self.nowa_warstwa_z_klawiatury(-1)

    def keyPressEvent(self, event):
        # Esc poza edycją komórki - zamknięcie karty (z pytaniem o zmiany)
        if event.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def eventFilter(self, obiekt, event):
        if event.type() == QEvent.ShortcutOverride and \
                skrot_klepania(event):
            event.ignore()  # Alt+Backspace w polu tekstowym to nie "cofnij"
            return True
        if obiekt is getattr(self, 'info', None):
            if event.type() == QEvent.FocusOut:
                self._info_krok = False
            elif event.type() == QEvent.KeyPress and \
                    event.key() == Qt.Key_Escape:
                self.close()
                return True
            return super().eventFilter(obiekt, event)
        if obiekt is self.t_opis and event.type() == QEvent.KeyPress and \
                event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right) and \
                self.t_opis.state() != QAbstractItemView.EditingState:
            self._strzalka_opis(max(self.t_opis.currentRow(), 0),
                                max(self.t_opis.currentColumn(), 0),
                                event.key())
            return True
        if obiekt is self.t_opis and event.type() == QEvent.KeyPress and \
                event.key() == Qt.Key_Escape and \
                self.t_opis.state() != QAbstractItemView.EditingState:
            self.close()  # pierwszy Esc porzucił edycję, drugi zamyka
            return True
        if obiekt is self.t_opis and event.type() == QEvent.KeyPress and \
                event.key() in (Qt.Key_Return, Qt.Key_Enter) and \
                self.t_opis.state() != QAbstractItemView.EditingState:
            r, c = self.t_opis.currentRow(), self.t_opis.currentColumn()
            if r >= 0 and c >= 0:
                self._enter_opis(r, c, False)
                return True
        return super().eventFilter(obiekt, event)

    def _nr_warstw(self):
        s = self.slowniki.get('STOREY_CD')
        return {k: float(n) for k, n in (s.kod_nr.items() if s else [])}

    def dodaj_warstwe(self, kod):
        if self.dane is None or self.tylko_odczyt:
            return
        if any(w['STOREY_CD'] == kod for w in self.dane['WARSTWY']):
            self._blad(f'Warstwa {kod} już jest w tym wydzieleniu')
            return
        stan = self._stan_grup()
        przed = copy.deepcopy(self.dane)
        self.dane['WARSTWY'].append({
            'STOREY_CD': kod, 'MIXTURE_CD': '', 'DENSITY_CD': '',
            'STANDDENSITY_INDEX': None, 'gatunki': []})
        nr = self._nr_warstw()
        self.dane['WARSTWY'].sort(key=lambda w: ow.KOLEJNOSC_SPECJALNA.get(
            w['STOREY_CD'], nr.get(w['STOREY_CD'], 99.0)))
        stan[kod] = True
        self._do_historii(f'dodanie warstwy {kod}', przed)
        self._przelicz()
        self._odbuduj_grupy(stan)
        self._status(f'dodano warstwę {kod} - wpisz gatunki')
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)
        # od razu edycja pierwszego pola warstwy (DRZEW - Zmiesz.; PODSZ,
        # NAL, podrost - Zd.; pozostałe - kod gatunku), też po "+ Warstwa"
        nowy = next(i for i, w in enumerate(self.dane['WARSTWY'])
                    if w['STOREY_CD'] == kod)
        QTimer.singleShot(0, lambda: self.idz_do_warstwy(nowy))

    def usun_warstwe(self, wi):
        if self.dane is None or self.tylko_odczyt:
            return
        w = self.dane['WARSTWY'][wi]
        odp = QMessageBox.question(
            self, 'Usuń warstwę',
            f"Usunąć warstwę {w['STOREY_CD']} ({len(w['gatunki'])} gat.)?\n"
            'Zmiana trafi do bazy dopiero po "Zapisz".',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if odp != QMessageBox.Yes:
            return
        stan = self._stan_grup()
        przed = copy.deepcopy(self.dane)
        del self.dane['WARSTWY'][wi]
        self._do_historii(f"usunięcie warstwy {w['STOREY_CD']}", przed)
        self._przelicz()
        self._odbuduj_grupy(stan)
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)

    def zmien_warstwe(self, wi, kod):
        """Zmiana kodu warstwy z zachowaniem rekordów, jeden krok historii."""
        if self.dane is None or self.tylko_odczyt:
            return
        w = self.dane['WARSTWY'][wi]
        stary = w['STOREY_CD']
        if any(x['STOREY_CD'] == kod for x in self.dane['WARSTWY']):
            self._blad(f'Warstwa {kod} już jest w tym wydzieleniu')
            return
        stan = self._stan_grup()
        przed = copy.deepcopy(self.dane)
        wyczyszczone = ow.zmien_warstwe(w, kod)
        nr = self._nr_warstw()
        self.dane['WARSTWY'].sort(key=lambda x: ow.KOLEJNOSC_SPECJALNA.get(
            x['STOREY_CD'], nr.get(x['STOREY_CD'], 99.0)))
        stan[kod] = stan.pop(stary, True)
        self._do_historii(f'zmiana warstwy {stary} na {kod}', przed)
        self._przelicz()
        self._odbuduj_grupy(stan)
        self._odswiez_przyciski()
        tekst = f'zmieniono {stary} na {kod}'
        if wyczyszczone:
            tekst += ', wyczyszczono ' + ', '.join(wyczyszczone)
        self._status(tekst + ' - do bazy po "Zapisz" (Ctrl+Z - cofnij)',
                     '#107010')
        QTimer.singleShot(0, self._dopasuj_okno)

    def _lista_bledow(self):
        """Błędy twarde bez powtórzeń (do okna przy zapisie)."""
        return ow.lista_bledow(self.walidacja, self.dane['WARSTWY'])

    def _zmiana_info(self):
        if self.dane is None:
            return
        tekst = self.info.toPlainText()
        if len(tekst) > MAX_INFO:
            kursor = self.info.textCursor()
            self.info.blockSignals(True)
            self.info.setPlainText(tekst[:MAX_INFO])
            self.info.blockSignals(False)
            kursor.setPosition(MAX_INFO)
            self.info.setTextCursor(kursor)
            tekst = tekst[:MAX_INFO]
            self._blad(f'Informacje różne: maksymalnie {MAX_INFO} znaków')
        if not self._info_krok and self.dane['SUBAREA_INFO'] != tekst.strip():
            self._do_historii('Informacje różne', copy.deepcopy(self.dane),
                              wymus=True)
            self._info_krok = True
        self._timer_info.start()
        self.dane['SUBAREA_INFO'] = tekst.strip()
        self._licznik()
        self._odswiez_przyciski()

    def wstaw_fraze(self, fraza):
        """Przycisk gotowej frazy: dopisuje ją po spacji (puste pole - sama
        fraza), bez dublowania; jeden krok Ctrl+Z, do bazy po "Zapisz"."""
        if self.dane is None or self.tylko_odczyt:
            return
        obecny = self.info.toPlainText().strip()
        if re.search(rf'(?<!\w){re.escape(fraza)}(?!\w)', obecny):
            self._status(f'"{fraza}" jest już w Informacjach różnych')
            return
        nowy = f'{obecny} {fraza}' if obecny else fraza
        if len(nowy) > MAX_INFO:
            self._blad(f'Informacje różne: "{fraza}" nie mieści się w limicie '
                       f'{MAX_INFO} znaków')
            return
        # osobny krok historii, także po pisaniu chwilę wcześniej
        self._info_krok = False
        self.info.setPlainText(nowy)
        self._info_krok = False
        kursor = self.info.textCursor()
        kursor.movePosition(kursor.End)
        self.info.setTextCursor(kursor)

    def _licznik(self):
        n = len(self.info.toPlainText())
        self.lbl_licznik.setText(f'{n}/{MAX_INFO}')

    def _zmienione(self):
        """Niezapisane zmiany; nowe wydzielenie (bez aint) - zawsze."""
        return self.dane is not None and (
            self.aint is None or self.dane != self.oryginal)

    def _odswiez_przyciski(self):
        zm = self._zmienione() and not self.tylko_odczyt
        self.btn_zapisz.setEnabled(zm)
        self.btn_cofnij.setEnabled(zm)
        self.btn_zapisz.setVisible(not self.tylko_odczyt)
        self.btn_cofnij.setVisible(not self.tylko_odczyt)
        historia = getattr(self, '_historia', [])
        self.btn_cofnij_krok.setVisible(not self.tylko_odczyt)
        self.btn_cofnij_krok.setEnabled(bool(historia))
        self.btn_cofnij_krok.setToolTip(
            (f'Cofnij: {historia[-1][0]}' if historia else
             'Cofa po kolei ostatnie zmiany') + ' (Ctrl+Z; ponów - Ctrl+Y)')
        self.btn_usun.setVisible(not self.tylko_odczyt)
        self.btn_usun.setEnabled(self.dane is not None and self.aint is not None)
        self.btn_dodaj_zab.setEnabled(self.dane is not None)
        self.btn_skopiuj.setVisible(not self.tylko_odczyt)
        self.btn_bdl.setVisible(not self.tylko_odczyt)
        for linia in self._sep_paska:   # bez przycisków - same kreski
            linia.setVisible(not self.tylko_odczyt)
        self.btn_skopiuj.setEnabled(self.dane is not None)
        self.btn_bdl.setEnabled(self.dane is not None)
        for btn in self.btn_frazy:
            btn.setVisible(not self.tylko_odczyt)
            btn.setEnabled(self.dane is not None)
        self._odswiez_zaadresuj()
        if zm:
            self._status('zmiany niezapisane', '#b36b00')

    def _status(self, tekst, kolor='#555'):
        self.lbl_status.setText(tekst or '')
        self.lbl_status.setToolTip(tekst or '')
        self.lbl_status.setStyleSheet(f'color: {kolor};')

    def _blad(self, tekst):
        self._status(tekst, '#c00000')
        QApplication.beep()
        return False

    # ------------------------------------------------------ pasek adresu

    def _adresy(self, odswiez=False):
        """{ADRESS_FOREST: ARODES_TYP_CD} całej F_ARODES (pamiętane do
        zapisu / usunięcia / zmiany wydzielenia)."""
        if self._adresy_cache is None or odswiez:
            self._adresy_cache = {
                str(w['ADRESS_FOREST']): _txt(w['ARODES_TYP_CD'])
                for w in self._wiersze(
                    'select ADRESS_FOREST, ARODES_TYP_CD from F_ARODES', ())
                if w['ADRESS_FOREST'] is not None}
        return self._adresy_cache

    def _adres_docelowy(self):
        """(adres, błąd, litera_auto) z okien paska adresu."""
        if self.dane is None or self.dane.get('ADRES_CZ') is None:
            return self.adres_bazy, '', None
        from .shp_literkuj import LITERY
        return oa.docelowy(self.prefiks, dict(zip(oa.CZESCI,
                                                  self.dane['ADRES_CZ'])),
                           LITERY, self._adresy(), self.adres_bazy,
                           self._adr_warstwy)

    def _wypelnij_adres(self, pola=True):
        """Okna paska adresu z danych karty (pola=False - bez nadpisywania
        tekstu okien, w trakcie pisania), adres wynikowy i kolory."""
        edycja = self.dane is not None and not self.tylko_odczyt and \
            self.dane.get('ADRES_CZ') is not None
        if self.dane is not None and self.dane.get('ADRES_CZ') is not None:
            cz = dict(zip(oa.CZESCI, self.dane['ADRES_CZ']))
        else:
            cz = oa.skladowe(self.adres_bazy or self.adr) or {}
        org = self.oryginal.get('ADRES_CZ') if self.oryginal else None
        org = dict(zip(oa.CZESCI, org)) if org else {}
        adr, blad, auto = self._adres_docelowy() if edycja else \
            (self.adres_bazy or self.adr, '', None)
        for czesc, e in self.pola_adr.items():
            if pola:
                e.setText(cz.get(czesc, ''))
            e.setReadOnly(not edycja)
            e.setPlaceholderText((auto or '') if czesc == 'wydz' else '')
            zmienione = edycja and oa.normalizuj(
                czesc, cz.get(czesc, '')) != org.get(czesc)
            e.setStyleSheet('QLineEdit { background: #d6eaff; color: #141414; }'
                            if zmienione else '')
        self._wypelnij_nazwe_obrebu(cz.get('obreb', ''))
        self.ed_adres.setText(adr or '')
        if blad:
            self.ed_adres.setStyleSheet(
                'QLineEdit { background: #ffc4c4; color: #141414; }')
            self.ed_adres.setToolTip(f'BŁĄD adresu: {blad}')
        elif edycja and oa.dolaczenie_lz(adr, self.adres_bazy,
                                        self._adresy()):
            self.ed_adres.setStyleSheet(
                'QLineEdit { background: #ffe0a8; color: #141414; }')
            self.ed_adres.setToolTip(
                f'{adr} już jest - "Zapisz" dołączy to wydzielenie do Lz '
                f'(wymaga rodzaju powierzchni {RODZAJ_LZ}; opis tego '
                'wydzielenia zostanie usunięty)')
        else:
            zmieniony = edycja and adr != self.adres_bazy
            self.ed_adres.setStyleSheet(
                'QLineEdit { background: #d6eaff; color: #141414; }'
                if zmieniony else '')
            self.ed_adres.setToolTip(
                'Adres leśny - zaznacz i skopiuj (Ctrl+C)'
                + (f'\nw bazie: {self.adres_bazy}' if zmieniony and
                   self.adres_bazy else ''))
        return blad

    def _nazwy_obrebow(self):
        """{DISTRICT+MUNICIP+COMMUNITY (= adres[1:10]): nazwa} z
        F_COMMUNITY. Bez COUNTY_CD - w adresie województwo jest literą
        (W), w F_COMMUNITY kodem (14); w bazie jest jedno województwo."""
        if self._nazwy_obr_cache is None:
            try:
                self._nazwy_obr_cache = {
                    ''.join(_txt(w[k]) for k in (
                        'DISTRICT_CD', 'MUNICIPALITY_CD', 'COMMUNITY_CD')):
                    _txt(w['COMMUNITY_NAME'])
                    for w in self._wiersze(
                        'select DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD, '
                        'COMMUNITY_NAME from F_COMMUNITY', ())}
            except Exception:
                self._nazwy_obr_cache = {}  # brak tabeli - pole puste
        return self._nazwy_obr_cache

    def _wypelnij_nazwe_obrebu(self, obreb):
        # bez karty (brak opisu) prefiks z poprzedniego wydzielenia jest
        # nieaktualny - gmina z ADR_LES zaznaczonego poligonu
        prefiks = self.prefiks if self.dane is not None else \
            (self.adr or '')[:6]
        nazwa = self._nazwy_obrebow().get(prefiks[1:] + obreb, '') \
            if len(prefiks) == 6 and len(obreb) == 4 else ''
        e = self.ed_nazwa_obr
        e.setText(nazwa)
        e.setCursorPosition(0)
        e.setFixedWidth(max(QFontMetrics(e.font()).width(nazwa or 'W' * 8),
                            60) + 14)

    def _zmiana_adresu(self, czesc, tekst):
        if self.dane is None or self.tylko_odczyt or \
                self.dane.get('ADRES_CZ') is None:
            return
        przed = copy.deepcopy(self.dane)
        cz = dict(zip(oa.CZESCI, self.dane['ADRES_CZ']))
        cz[czesc] = oa.normalizuj(czesc, tekst) if czesc == 'wydz' \
            else tekst.strip()
        self.dane['ADRES_CZ'] = tuple(cz[k] for k in oa.CZESCI)
        if not self._adr_krok:
            self._do_historii('adres leśny', przed, wymus=True)
            self._adr_krok = True
        blad = self._wypelnij_adres(pola=False)
        self._odswiez_przyciski()
        if blad:
            self._status(f'adres: {blad}', '#c00000')

    def _koniec_adresu(self, czesc):
        """Koniec pisania w oknie: postać docelowa (zera wiodące itd.)."""
        self._adr_krok = False
        if self.dane is None or self.dane.get('ADRES_CZ') is None:
            return
        cz = dict(zip(oa.CZESCI, self.dane['ADRES_CZ']))
        cz[czesc] = oa.normalizuj(czesc, cz[czesc])
        self.dane['ADRES_CZ'] = tuple(cz[k] for k in oa.CZESCI)
        self._wypelnij_adres()
        self._odswiez_przyciski()

    def _blokada_zaadresowania(self):
        """Powód, dla którego nie da się zaadresować poligonu, albo ''."""
        if self.dane is None or self.tylko_odczyt or not self.adres_bazy \
                or self.aint is None:
            return 'najpierw Zapisz wydzielenie'
        if self.oryginal is not None and \
                self.dane.get('ADRES_CZ') != self.oryginal.get('ADRES_CZ'):
            return 'adres zmieniony w pasku - najpierw Zapisz'
        if sip.isdeleted(self.lyr):
            return 'brak warstwy wydzieleń'
        n = len(self.lyr.selectedFeatureIds())
        if n != 1:
            return f'zaznacz jeden poligon na warstwie {self.lyr.name()}' \
                + (f' (zaznaczono {n})' if n else '')
        return ''

    def _odswiez_zaadresuj(self):
        if not hasattr(self, 'btn_zaadresuj'):
            return
        blokada = self._blokada_zaadresowania()
        self.btn_zaadresuj.setVisible(not self.tylko_odczyt)
        self.btn_zaadresuj.setEnabled(not blokada)
        self.btn_zaadresuj.setToolTip(
            'Wpisuje adres leśny karty (ADR_LES i pola adresu) do '
            'zaznaczonego poligonu - w trybie edycji warstwy, zapis warstwy '
            'należy do Ciebie' + (f'\n\nNieaktywny: {blokada}'
                                  if blokada else ''))

    def _zaadresuj_poligon(self):
        """Adres karty (z bazy) do zaznaczonego poligonu - np. po
        przeadresowaniu 2-b na 2-Lz."""
        blokada = self._blokada_zaadresowania()
        if blokada:
            self._odswiez_zaadresuj()
            return self._blad(blokada)
        adr = self.adres_bazy
        fid = self.lyr.selectedFeatureIds()[0]
        if _txt(self.lyr.getFeature(fid)['ADR_LES']) == adr:
            self._status(f'poligon ma już adres {adr}')
            return
        inne = [x.id() for x in self.lyr.getFeatures(
            QgsFeatureRequest(QgsExpression(
                '"ADR_LES" = ' + QgsExpression.quotedValue(adr)))
            .setFlags(QgsFeatureRequest.NoGeometry)) if x.id() != fid]
        if inne and QMessageBox.warning(
                self, 'Adres na innym poligonie',
                f'Adres {adr} ma już {len(inne)} inny(ch) poligon(ów) na '
                f'warstwie {self.lyr.name()} - po zaadresowaniu będą dwa '
                'poligony z tym samym adresem.\n\nZaadresować mimo to?',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            self._status('poligon bez zmian', '#b36b00')
            return
        blad = self._wpisz_do_poligonu(fid, adr)
        if blad:
            self._blad(f'adres nie trafił do poligonu: {blad}')
            return
        self.adr = adr
        self.panel.przelicz_zgodnosc()
        self._status(f'poligon zaadresowany: {adr} (zapisz warstwę; '
                     'Ctrl+Z na warstwie - cofnij)', '#107010')

    def _oddzial_poligonu(self, f):
        """(obiekt warstwy ODDZ, w którym leży poligon, błąd). Oddział -
        ten, w którym jest co najmniej PROG_W_ODDZ powierzchni poligonu
        (jak w Przeliterkuj - inaczej poligon przecina granicę)."""
        oddz = self.panel.warstwa_oddz()
        if oddz is None:
            return None, 'brak warstwy ODDZ w projekcie (oddział nowego ' \
                'wydzielenia jest brany z położenia poligonu)'
        brak = [p for p in ('MUNICIP', 'COMMUNITY', 'ODDZ')
                if oddz.fields().indexOf(p) == -1]
        if brak:
            return None, f'warstwa {oddz.name()} nie ma pól: ' + \
                ', '.join(brak)
        if not f.hasGeometry() or f.geometry().area() <= 0:
            return None, 'zaznaczony poligon nie ma geometrii'
        g = QgsGeometry(f.geometry())
        if oddz.crs() != self.lyr.crs():
            g.transform(QgsCoordinateTransform(
                self.lyr.crs(), oddz.crs(), QgsProject.instance()))
        pow_g = g.area()
        czesci = []
        for fo in oddz.getFeatures(
                QgsFeatureRequest().setFilterRect(g.boundingBox())):
            if not fo.hasGeometry() or not g.intersects(fo.geometry()):
                continue
            frac = g.intersection(fo.geometry()).area() / pow_g
            if frac >= PROG_W_ODDZ:
                return fo, ''
            if frac > 0.01:
                czesci.append(f'{_txt(fo["COMMUNITY"])}/{_txt(fo["ODDZ"])} '
                              f'{frac:.0%}')
        if czesci:
            return None, 'poligon przecina granicę oddziałów: ' + \
                ', '.join(czesci)
        return None, f'poligon leży poza oddziałami warstwy {oddz.name()}'

    def nowe_wydzielenie(self):
        """Pusta karta nowego wydzielenia dla zaznaczonego poligonu (zapis
        do bazy dopiero po "Zapisz", wtedy też adres do poligonu): gmina,
        obręb i oddział z położenia poligonu na warstwie ODDZ, grupa z
        dotychczasowego adresu poligonu (np. po podziale) albo 10, następna
        wolna litera."""
        if self.tylko_odczyt:
            return self._blad('Baza tylko do podglądu')
        ids = self.lyr.selectedFeatureIds()
        if len(ids) != 1:
            return self._blad('Zaznacz na warstwie jeden poligon nowego '
                              'wydzielenia')
        f = self.lyr.getFeature(ids[0])
        fo, blad = self._oddzial_poligonu(f)
        if fo is None:
            QMessageBox.warning(self, 'Dodaj nowe wydzielenie',
                                blad[0].upper() + blad[1:] + '.')
            return self._blad(blad)
        obreb = oa.normalizuj('obreb', _txt(fo['COMMUNITY']))
        oddz = oa.normalizuj('oddz', _txt(fo['ODDZ']))
        prefiks = oa.prefiks_obrebu(self._adresy(odswiez=True),
                                    _txt(fo['MUNICIP']).zfill(3), obreb)
        if prefiks is None:
            return self._blad(f'obręb {_txt(fo["MUNICIP"])}/{obreb} z '
                              'warstwy ODDZ nie istnieje w bazie')
        adr_pol = _txt(f['ADR_LES'])
        if adr_pol and QMessageBox.question(
                self, 'Dodaj nowe wydzielenie',
                f'Poligon ma już adres leśny:\n{adr_pol}\n\nNadpisać?',
                QMessageBox.Yes | QMessageBox.Abort,
                QMessageBox.Abort) != QMessageBox.Yes:
            return False
        if not self._zapytaj_o_zmiany():
            return False
        cz_pol = oa.skladowe(adr_pol) or {}
        grp = cz_pol.get('grp') if re.fullmatch(
            r'\d{2}', cz_pol.get('grp') or '') else oa.GRUPA_NOWEGO
        cz = {'obreb': obreb, 'oddz': oddz}
        self.prefiks = prefiks
        self.adr = None
        self.aint = None
        self.adres_bazy = None
        # poligon, do którego po "Zapisz" trafi adres, i adresy innych
        # poligonów warstwy (ich litery też zajęte - bez dwóch poligonów z
        # tym samym adresem)
        self._poligon = f.id()
        self._adr_warstwy = {
            _txt(x['ADR_LES']) for x in self.lyr.getFeatures(
                QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry)
                .setSubsetOfAttributes(['ADR_LES'], self.lyr.fields()))
            if x.id() != f.id() and _txt(x['ADR_LES'])}
        pusty = {p: (None if p == 'DEAD_WOOD' else '') for p in POLA_SUBAREA}
        # stan wyjściowy z adresem startowym ("Cofnij wszystko" wraca do
        # niego); karta bez aint = nowe - zawsze do zapisu (_zmienione)
        self.pow_wydz = 0.0
        pusty.update({'FOREST_PEC_CD': [], 'TD': [], 'WARSTWY': [],
                      'ZABIEGI': [], 'PNSW': [],
                      'ADRES_CZ': (cz['obreb'], grp, cz['oddz'], '')})
        self._wypelnij(pusty, [], [], [])
        self._ustaw_tytul()
        self._odswiez_przyciski()
        self._status('nowe wydzielenie - do bazy i do poligonu trafi po '
                     '"Zapisz"', '#b36b00')
        self.przejdz_do_opisu()
        QTimer.singleShot(0, self._dopasuj_okno)
        return True

    def _cofnij(self):
        """Cofnij wszystko - stan z bazy (krok w historii, da się odwrócić)."""
        if self.oryginal is None or not self._zmienione():
            return
        self._do_historii('Cofnij wszystko', copy.deepcopy(self.dane))
        self._odtworz(copy.deepcopy(self.oryginal))
        self._status('przywrócono stan z bazy (Ctrl+Z - odwróć)')

    # ------------------------------------------------ historia (Ctrl+Z / Y)

    def _do_historii(self, opis, przed, wymus=False):
        """Krok historii, jeśli dane faktycznie się zmieniły (wymus - stan
        zapisywany PRZED zmianą, jak przy pisaniu w Informacjach różnych)."""
        if self.dane is None or (self.dane == przed and not wymus):
            return
        self._historia.append((opis, przed))
        del self._historia[:-200]
        self._ponow = []
        self._odswiez_przyciski()

    def _zamknij_krok_info(self):
        self._info_krok = False

    def _odtworz(self, dane):
        """Pokazuje podany stan danych w całej karcie."""
        stan = self._stan_grup()
        self.dane = dane
        self._info_krok = False
        self._wypelnij_opis()
        self._przelicz()
        self._odbuduj_grupy(stan)
        self.info.blockSignals(True)
        self.info.setPlainText(self.dane['SUBAREA_INFO'])
        self.info.blockSignals(False)
        self._licznik()
        self._adr_krok = False
        self._wypelnij_adres()
        self._wypelnij_zabiegi()
        self._wypelnij_pnsw()
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)

    def cofnij_krok(self):
        if self.tylko_odczyt or self.dane is None or not self._historia \
                or not self._na_opisie():
            return
        opis, przed = self._historia.pop()
        self._ponow.append((opis, copy.deepcopy(self.dane)))
        self._odtworz(przed)
        self._status(f'cofnięto: {opis}')

    def ponow_krok(self):
        if self.tylko_odczyt or self.dane is None or not self._ponow \
                or not self._na_opisie():
            return
        opis, po = self._ponow.pop()
        self._historia.append((opis, copy.deepcopy(self.dane)))
        self._odtworz(po)
        self._status(f'ponowiono: {opis}')

    # ------------------------------------------------------------- zapis

    def zapisz(self):
        if not self._zmienione() or self.tylko_odczyt:
            return True
        # plik .ldb tworzy też nasze własne połączenie, więc "cudza" blokada
        # jest sprawdzana tylko na starcie (uruchom)
        if not os.path.isfile(self.baza_sc):
            return self._blad('Plik bazy zniknął - nie zapisano')

        self._przelicz()
        nowy_adr, blad_adr, _auto = self._adres_docelowy()
        if blad_adr:
            QMessageBox.warning(self, 'Nie zapisano - błędny adres',
                                f'Popraw adres leśny i zapisz ponownie:\n\n'
                                f'{blad_adr}')
            return False
        if nowy_adr != self.adres_bazy and \
                not self._lz_w_innej_grupie(nowy_adr):
            return False
        if oa.dolaczenie_lz(nowy_adr, self.adres_bazy,
                            self._adresy(odswiez=True)):
            return self._dolacz_do_lz(nowy_adr)
        bledy = self._lista_bledow()
        if bledy and not self._zapisac_mimo_bledow(bledy):
            return False
        poligon = self._poligon_nowego() if self.aint is None else None
        if poligon is not None:
            inne = [x.id() for x in self.lyr.getFeatures(
                QgsFeatureRequest(QgsExpression(
                    '"ADR_LES" = ' + QgsExpression.quotedValue(nowy_adr)))
                .setFlags(QgsFeatureRequest.NoGeometry))
                if x.id() != poligon]
            if inne and QMessageBox.warning(
                    self, 'Adres na innym poligonie',
                    f'Adres {nowy_adr} ma już {len(inne)} inny(ch) '
                    f'poligon(ów) na warstwie {self.lyr.name()} - po zapisie '
                    'będą dwa poligony z tym samym adresem.\n\n'
                    'Zapisać mimo to?', QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                return False

        if not self.panel.kopia_sesji():
            return self._blad('Nie udało się zrobić kopii bazy - nie zapisano')

        d, o, aint = self.dane, self.oryginal, self.aint
        cur = self.baza.cur
        stary_adr = self.adres_bazy
        nowe_wydz = aint is None
        zmiana_adr = nowe_wydz or nowy_adr != stary_adr
        poziomy = []
        if zmiana_adr:
            # świeży stan F_ARODES - numery i brakujące poziomy hierarchii
            # (odczyt przed transakcją; zapis niżej w jednej transakcji)
            from .baza_dopisz_wydz import DopiszWydzielenia
            dopisz = DopiszWydzielenia(None)
            adresy = self._adresy(odswiez=True)
            if nowy_adr in adresy:
                return self._blad(f'Adres zajęty w bazie: {nowy_adr}')
            poziomy = oa.brakujace_poziomy(nowy_adr, adresy, dopisz)
            nast = (cur.execute('select max(ARODES_INT_NUM) from F_ARODES')
                    .fetchone()[0] or 0) + 1
            if nowe_wydz:
                aint = nast + len(poziomy)
            op_wydz = dopisz.stworz_ops_wydz(nowy_adr)
        plan_warstw, dziennik_warstw = [], []
        if d['WARSTWY'] != o['WARSTWY']:
            nowe = ow.posortuj(copy.deepcopy(d['WARSTWY']), self._nr_warstw())
            plan_warstw, dziennik_warstw = ow.plan_zapisu(
                aint, o['WARSTWY'], nowe)
        usuniete_poziomy = []
        try:
            if zmiana_adr:
                sql_arodes = (
                    'insert into F_ARODES (ARODES_INT_NUM, ADRESS_FOREST, '
                    'ARODES_TYP_CD, ORDER_KEY, ADRESS_VALID) '
                    'values (?, ?, ?, ?, ?)')
                for i, op in enumerate(poziomy):
                    cur.execute(sql_arodes, (nast + i, *op))
                if nowe_wydz:
                    cur.execute(sql_arodes, (aint, *op_wydz))
                    cur.execute('insert into F_SUBAREA (ARODES_INT_NUM, '
                                'SUB_AREA) values (?, 0)', (aint,))
                else:
                    cur.execute('update F_ARODES set ADRESS_FOREST = ?, '
                                'ORDER_KEY = ? where ARODES_INT_NUM = ?',
                                (nowy_adr, op_wydz[2], aint))
                    # oddział / leśnictwo starego adresu, które zostały puste
                    usuniete_poziomy = oa.puste_poziomy(
                        stary_adr, cur.execute(
                            'select ADRESS_FOREST, ARODES_INT_NUM, '
                            'ARODES_TYP_CD from F_ARODES').fetchall())
                    for numer in usuniete_poziomy:
                        for tabela in ('F_ERROR_HEAD', 'F_SET', 'F_ARODES'):
                            cur.execute(f'delete from {tabela} where '
                                        'ARODES_INT_NUM = ?', (numer,))
            zmiany = [p for p in POLA_SUBAREA if d[p] != o[p]]
            if zmiany:
                wart = [None if d[p] in ('', None) else d[p] for p in zmiany]
                cur.execute(
                    'update F_SUBAREA set '
                    + ', '.join(f'{p} = ?' for p in zmiany)
                    + ' where ARODES_INT_NUM = ?', (*wart, aint))
            if d['FOREST_PEC_CD'] != o['FOREST_PEC_CD']:
                cur.execute('delete from F_AROD_STAND_PEC where '
                            'ARODES_INT_NUM = ?', (aint,))
                for i, kod in enumerate(d['FOREST_PEC_CD'], 1):
                    cur.execute(
                        'insert into F_AROD_STAND_PEC (FOREST_PEC_CD, '
                        'ARODES_INT_NUM, PEC_RANK_ORDER) values (?, ?, ?)',
                        (kod, aint, i))
            if d['TD'] != o['TD']:
                cur.execute("delete from F_AROD_GOAL where ARODES_INT_NUM = ? "
                            "and GOAL_TYPE_FL = 'D'", (aint,))
                for i, kod in enumerate(d['TD'], 1):
                    cur.execute(
                        'insert into F_AROD_GOAL (GOAL_TYPE_FL, ARODES_INT_NUM, '
                        'SPECIES_CD, GOAL_RANK_ORDER) values (?, ?, ?, ?)',
                        ('D', aint, kod, i))
            for sql, parametry in plan_warstw:
                cur.execute(sql, parametry)
            if d['ZABIEGI'] != o['ZABIEGI']:
                for sql, parametry in plan_zapisu_zabiegow(
                        aint, o['ZABIEGI'], d['ZABIEGI']):
                    cur.execute(sql, parametry)
            if d['PNSW'] != o['PNSW']:
                for sql, parametry in opn.plan_zapisu(aint, o['PNSW'],
                                                     d['PNSW']):
                    cur.execute(sql, parametry)
            self.baza.con.commit()
        except Exception as e:
            try:
                self.baza.con.rollback()
            except Exception:
                pass
            QMessageBox.critical(
                self, 'Błąd zapisu',
                f'Zapis nie powiódł się, nic nie zostało zmienione:\n{e}')
            return False

        self._adresy_cache = None
        if zmiana_adr:
            if not nowe_wydz:
                self.wydz.pop(stary_adr, None)
            self.wydz[nowy_adr] = aint
            self.aint = aint
            self.adr = nowy_adr
            self.adres_bazy = nowy_adr

        pola = POLA_SUBAREA + ['FOREST_PEC_CD', 'TD']
        wpisy = []
        if nowe_wydz:
            wpisy.append((nowy_adr, 'NOWE', 'ADRESS_FOREST', '', nowy_adr))
        elif zmiana_adr:
            wpisy.append((nowy_adr, 'ADRES', 'ADRESS_FOREST', stary_adr,
                          nowy_adr))
        if d['ZABIEGI'] != o['ZABIEGI']:
            def _bez_baza(lista):
                return json.dumps([{k: v for k, v in z.items()
                                    if k != '_BAZA'} for z in lista],
                                  ensure_ascii=False, default=str)
            wpisy.append((self.adres_bazy, 'ZMIANA', 'F_AROD_CUE',
                          _bez_baza(o['ZABIEGI']), _bez_baza(d['ZABIEGI'])))
        if d['PNSW'] != o['PNSW']:
            wpisy.append((self.adres_bazy, 'ZMIANA', 'F_AROD_SPEC_AREA',
                          opn.do_dziennika(o['PNSW']),
                          opn.do_dziennika(d['PNSW'])))
        self._do_dziennika(
            wpisy
            + [(self.adres_bazy, 'ZMIANA', p, o[p], d[p])
               for p in pola if d[p] != o[p]]
            + [(self.adres_bazy, *w) for w in dziennik_warstw])

        wynik = self._wczytaj(aint)
        if wynik:
            self._wypelnij(*wynik)
        self._ustaw_tytul()
        self.panel.odswiez_liste()
        self._poligon, self._adr_warstwy = None, set()
        if poligon is not None:
            blad_pol = self._wpisz_do_poligonu(poligon, nowy_adr)
            if not blad_pol:
                self.adr = nowy_adr
                self.panel.przelicz_zgodnosc()
                self._status(f'dodano wydzielenie {nowy_adr} - adres wpisany '
                             'do poligonu (zapisz warstwę)', '#107010')
                self.iface.messageBar().pushSuccess(
                    'Opis taksacyjny',
                    f'Dodano wydzielenie {nowy_adr} - adres wpisany do '
                    f'poligonu warstwy {self.lyr.name()} (warstwa w trybie '
                    'edycji, zapisz ją, gdy zechcesz).')
                return True
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', f'Adres nie trafił do poligonu: {blad_pol}')
        if zmiana_adr:
            # baza ma adres, którego nie ma (jeszcze) na warstwie - status
            # zgodności w panelu i "Sprawdź zgodność" pokażą różnicę
            self.panel.przelicz_zgodnosc()
            self._odswiez_zaadresuj()
            co = 'dodano wydzielenie' if nowe_wydz else 'zmieniono adres'
            self._status(f'{co} {nowy_adr} - przenieś go do poligonu '
                         'przyciskiem "Zaadresuj poligon"', '#107010')
            self.iface.messageBar().pushSuccess(
                'Opis taksacyjny',
                f'{co.capitalize()}: {nowy_adr}'
                + (f', usunięte puste poziomy: {len(usuniete_poziomy)}'
                   if usuniete_poziomy else '')
                + '. Do czasu zaadresowania poligonu ("Zaadresuj poligon" '
                'w karcie) warstwa i baza są niezgodne.')
            return True
        if bledy:
            self._status(f'zapisano z błędami ({len(bledy)}) - popraw opis',
                         '#b00000')
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', f'Zapisano zmiany z błędami w opisie: '
                f'{self.adres_bazy} ({len(bledy)})')
            return True
        self._status('zapisano', '#107010')
        self.iface.messageBar().pushSuccess(
            'Opis taksacyjny', f'Zapisano zmiany: {self.adres_bazy}')
        return True

    def _lz_w_innej_grupie(self, nowy_adr):
        """Ostrzeżenie (bez blokady), gdy w oddziale jest już Lz w innej
        grupie. False - użytkownik zrezygnował z zapisu."""
        inne = oa.lz_w_innej_grupie(nowy_adr, self._adresy(odswiez=True),
                                    self.adres_bazy)
        if not inne:
            return True
        return QMessageBox.warning(
            self, 'Lz w innej grupie',
            f'W oddziale jest już Lz w innej grupie:\n' + '\n'.join(inne) +
            f'\n\nPo zapisie {nowy_adr} w oddziale będzie więcej niż jedno '
            'Lz (różne grupy). Zapisać?', QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes) == QMessageBox.Yes

    def _tabele_bazy(self, tabele):
        """Te z tabel, które baza ma (bazy starszych wersji nie mają
        wszystkich tabel obliczeń)."""
        wyn = []
        for t in tabele:
            try:
                self.baza.cur.execute(f'select * from {t} where 1 = 0')
                wyn.append(t)
            except Exception:
                pass
        return wyn

    def _dolacz_do_lz(self, cel_adr):
        """Wydzielenie (albo nowy poligon) dołączane do istniejącego Lz
        oddziału: rodzaj pow. musi być LZ-Ł; poligon(y) dostają adres Lz,
        powierzchnia i użytki przechodzą na Lz, opis wydzielenia jest
        usuwany z bazy (migawka w dzienniku, kopia sesji przed zapisem)."""
        if self.dane.get('AREA_TYPE_CD') != RODZAJ_LZ:
            QMessageBox.warning(
                self, 'Nie zapisano - Lz już jest',
                f'W oddziale jest już wydzielenie {cel_adr}.\n\n'
                f'Dołączyć do niego można tylko powierzchnię z rodzajem '
                f'{RODZAJ_LZ} - ustaw rodzaj powierzchni i zapisz ponownie '
                '(albo zmień adres).')
            return False
        cel = self._wiersze(
            'select a.ARODES_INT_NUM, s.SUB_AREA from F_ARODES a left join '
            'F_SUBAREA s on s.ARODES_INT_NUM = a.ARODES_INT_NUM '
            'where a.ADRESS_FOREST = ?', (cel_adr,))
        if not cel:
            return self._blad(f'Nie znaleziono {cel_adr} w bazie')
        cel_aint, pow_celu = cel[0]['ARODES_INT_NUM'], _float(
            cel[0]['SUB_AREA'])
        stary_adr, aint = self.adres_bazy, self.aint

        if aint is None:  # nowy poligon - tylko adres Lz do poligonu
            poligon = self._poligon_nowego()
            if poligon is None:
                return self._blad('Nie ma już poligonu nowego wydzielenia')
            if not self._lz_w_jednym_oddziale(cel_adr, [poligon]):
                return False
            if QMessageBox.question(
                    self, 'Dołącz do Lz',
                    f'W oddziale jest już {cel_adr} ({_fmt(pow_celu, 4)} '
                    f'ha).\n\nNie dodawać nowego wydzielenia, tylko wpisać '
                    f'poligonowi adres {cel_adr}? Opis z karty przepadnie.',
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                return False
            blad = self._wpisz_do_poligonu(poligon, cel_adr)
            if blad:
                return self._blad(f'Adres nie trafił do poligonu: {blad}')
            self._po_dolaczeniu(cel_aint, cel_adr, None, [])
            self.iface.messageBar().pushSuccess(
                'Opis taksacyjny', f'Poligon dołączony do {cel_adr} (adres '
                'w buforze edycji warstwy - zapisz ją, gdy zechcesz).')
            return True

        sub = self._wiersze(
            'select SUB_AREA from F_SUBAREA where ARODES_INT_NUM = ?', (aint,))
        pow_zrodla = _float(sub[0]['SUB_AREA']) if sub else None
        poligony = [x.id() for x in self.lyr.getFeatures(
            QgsFeatureRequest(QgsExpression(
                '"ADR_LES" = ' + QgsExpression.quotedValue(stary_adr)))
            .setFlags(QgsFeatureRequest.NoGeometry))]
        if not self._lz_w_jednym_oddziale(cel_adr, poligony):
            return False
        if QMessageBox.warning(
                self, 'Dołącz do Lz',
                f'W oddziale jest już {cel_adr} ({_fmt(pow_celu, 4)} ha).'
                f'\n\nDołączyć {stary_adr} ({_fmt(pow_zrodla, 4)} ha) do '
                f'{cel_adr}?\n\n'
                f'- powierzchnia i użytki (działki) przejdą na {cel_adr},\n'
                f'- poligony warstwy {self.lyr.name()} z adresem {stary_adr}: '
                f'{len(poligony)} - dostaną adres {cel_adr},\n'
                f'- UWAGA: opis {stary_adr} (warstwy, gatunki, zabiegi, TD, '
                'cechy, PNSW) zostanie usunięty z bazy.\n\n'
                'Przed zapisem robiona jest kopia bazy, opis trafia też do '
                'dziennika zmian.', QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return False
        if not self.panel.kopia_sesji():
            return self._blad('Nie udało się zrobić kopii bazy - nie zapisano')

        migawka = self._migawka(aint)
        cur = self.baza.cur
        uzytki = 'select PARCEL_INT_NUM, SHAPE_NR, AROD_LAND_USE_AREA, ' \
            'LARGE_TIMBER_VALUE from F_AROD_LAND_USE where ARODES_INT_NUM = ?'
        usuniete_poziomy = []
        try:
            ops = oa.plan_dolaczenia_lz(
                aint, cel_aint, pow_zrodla, pow_celu,
                [tuple(w) for w in cur.execute(uzytki, (aint,)).fetchall()],
                [tuple(w) for w in cur.execute(uzytki,
                                               (cel_aint,)).fetchall()],
                self._tabele_bazy(oa.TABELE_DOLACZANEGO))
            for sql, parametry in ops:
                cur.execute(sql, parametry)
            usuniete_poziomy = oa.puste_poziomy(stary_adr, cur.execute(
                'select ADRESS_FOREST, ARODES_INT_NUM, ARODES_TYP_CD '
                'from F_ARODES').fetchall())
            for numer in usuniete_poziomy:
                for tabela in ('F_ERROR_HEAD', 'F_SET', 'F_ARODES'):
                    cur.execute(f'delete from {tabela} where '
                                'ARODES_INT_NUM = ?', (numer,))
            self.baza.con.commit()
        except Exception as e:
            try:
                self.baza.con.rollback()
            except Exception:
                pass
            QMessageBox.critical(
                self, 'Błąd zapisu',
                f'Dołączenie nie powiodło się, nic nie zostało zmienione:\n'
                f'{e}')
            return False

        bledy_pol = [b for b in (self._wpisz_do_poligonu(fid, cel_adr)
                                 for fid in poligony) if b]
        self._po_dolaczeniu(
            cel_aint, cel_adr, stary_adr,
            [(stary_adr, 'DOLACZENIE_LZ', 'ADRESS_FOREST', stary_adr,
              cel_adr)] +
            [(stary_adr, 'USUNIECIE', t, d, '') for t, d in migawka])
        tekst = (f'Dołączono {stary_adr} do {cel_adr}'
                 + (f', usunięte puste poziomy: {len(usuniete_poziomy)}'
                    if usuniete_poziomy else '')
                 + (f'; poligony z nowym adresem: {len(poligony)} (bufor '
                    'edycji warstwy - zapisz ją, gdy zechcesz)'
                    if poligony else '; na warstwie nie było poligonu '
                    f'z adresem {stary_adr}'))
        if bledy_pol:
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', tekst + '. Adres nie trafił do '
                f'poligonów: {"; ".join(bledy_pol)}')
        else:
            self.iface.messageBar().pushSuccess('Opis taksacyjny', tekst)
        return True

    def _lz_w_jednym_oddziale(self, cel_adr, dolaczane):
        """Kontrola przed dołączeniem do Lz: wszystkie poligony Lz (już z
        adresem cel_adr i dołączane - fid-y) muszą leżeć w jednym obiekcie
        warstwy ODDZ (>= PROG_W_ODDZ powierzchni, jak przy nowym
        wydzieleniu). Inaczej alert i brak zapisu. True - można dołączać."""
        fidy = [x.id() for x in self.lyr.getFeatures(
            QgsFeatureRequest(QgsExpression(
                '"ADR_LES" = ' + QgsExpression.quotedValue(cel_adr)))
            .setFlags(QgsFeatureRequest.NoGeometry))]
        fidy += [f for f in dolaczane if f not in fidy]
        if not fidy:
            return True  # nic na warstwie - nie ma czego sprawdzać
        oddzialy, bledy = {}, []
        for fid in fidy:
            f = self.lyr.getFeature(fid)
            adr = _txt(f['ADR_LES']) or f'fid {fid}'
            kto = f'{adr} (fid {fid})' if fid in dolaczane else \
                f'{cel_adr} (fid {fid})'
            fo, blad = self._oddzial_poligonu(f)
            if fo is None:
                if 'brak warstwy ODDZ' in blad or 'nie ma pól' in blad:
                    bledy = [blad]
                    break
                bledy.append(f'{kto}: {blad}')
                continue
            oddzialy.setdefault(
                fo.id(), (f'{_txt(fo["COMMUNITY"])}/{_txt(fo["ODDZ"])}',
                          []))[1].append(kto)
        if not bledy and len(oddzialy) <= 1:
            return True
        tekst = '\n'.join(f'- {b}' for b in bledy)
        if len(oddzialy) > 1:
            tekst += ('\n' if tekst else '') + '\n'.join(
                f'- oddział {nr}: ' + ', '.join(kto)
                for nr, kto in oddzialy.values())
        QMessageBox.warning(
            self, 'Nie zapisano - Lz poza jednym oddziałem',
            f'Dołączyć do {cel_adr} można tylko poligony leżące w tym '
            'samym oddziale warstwy ODDZ co wszystkie poligony Lz '
            f'(co najmniej {PROG_W_ODDZ:.0%} powierzchni w oddziale).\n\n'
            f'{tekst}\n\nPopraw geometrię albo adres i zapisz ponownie.')
        return False

    def _po_dolaczeniu(self, cel_aint, cel_adr, stary_adr, dziennik):
        """Karta Lz po dołączeniu: dziennik, odświeżenie panelu i listy."""
        self._do_dziennika(dziennik)
        if stary_adr:
            self.wydz.pop(stary_adr, None)
        self._adresy_cache = None
        self._poligon, self._adr_warstwy = None, set()
        self.aint, self.adr = cel_aint, cel_adr
        wynik = self._wczytaj(cel_aint)
        if wynik:
            self._wypelnij(*wynik)
        self._ustaw_tytul()
        self.panel.przelicz_zgodnosc()
        self.panel.odswiez_liste()
        self._status(f'dołączono do {cel_adr} - karta Lz', '#107010')

    def _zapisac_mimo_bledow(self, bledy):
        """Błędy twarde (czerwone) nie blokują zapisu - ostrzeżenie z listą
        i wybór: wrócić i poprawić (domyślnie) albo zapisać mimo to."""
        okno = QMessageBox(
            QMessageBox.Warning, 'Błędy w opisie',
            'W opisie są błędy (czerwone komórki) - popraw je:\n\n- ' +
            '\n- '.join(bledy[:20]) + ('\n- ...' if len(bledy) > 20 else '') +
            '\n\nZapisać mimo błędów?', QMessageBox.NoButton, self)
        tak = okno.addButton('Zapisz mimo błędów', QMessageBox.AcceptRole)
        nie = okno.addButton('Wróć i popraw', QMessageBox.RejectRole)
        okno.setDefaultButton(nie)
        okno.setEscapeButton(nie)
        okno.exec_()
        return okno.clickedButton() is tak

    def _poligon_nowego(self):
        """fid poligonu nowego wydzielenia, jeśli nadal jest na warstwie
        (np. zapis warstwy zmienia fid poligonu dorysowanego w edycji)."""
        if self._poligon is None or sip.isdeleted(self.lyr):
            return None
        return self._poligon if self.lyr.getFeature(
            self._poligon).isValid() else None

    def _wpisz_do_poligonu(self, fid, adr):
        """Adres nowego wydzielenia (ADR_LES + składowe, które warstwa
        ma) do poligonu - w buforze edycji warstwy, zapis warstwy należy
        do użytkownika. Zwraca błąd albo ''."""
        from .aktualizacja_upul.core.shp_standard import SL_WOJ
        kod_woj = next((k for k, x in SL_WOJ.items() if x == adr[0]), '')
        pola = {self.lyr.fields().indexOf(p): w
                for p, w in oa.pola_warstwy(adr, kod_woj).items()
                if self.lyr.fields().indexOf(p) != -1}
        if not self.lyr.isEditable() and not self.lyr.startEditing():
            return f'nie da się włączyć edycji warstwy {self.lyr.name()}'
        self.lyr.beginEditCommand(f'Edytor opisu: adres {adr}')
        ok = all(self.lyr.changeAttributeValue(fid, i, w)
                 for i, w in pola.items())
        if not ok:
            self.lyr.destroyEditCommand()
            return 'warstwa odrzuciła zmianę atrybutów'
        self.lyr.endEditCommand()
        self.lyr.triggerRepaint()
        return ''

    def _do_dziennika(self, wiersze):
        if wiersze and not dopisz_do_dziennika(self.baza_sc, wiersze):
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', 'Nie udało się dopisać do dziennika '
                f'{sciezka_dziennika(self.baza_sc)} (zmiana w bazie zapisana)')

    def _migawka(self, aint):
        """Pełna zawartość rekordów wydzielenia - do dziennika przed
        usunięciem (odtworzenie ręczne bez sięgania do kopii bazy)."""
        wyn = []
        for tabela in TABELE_WYDZIELENIA:
            try:
                wiersze = self._wiersze(
                    f'select * from {tabela} where ARODES_INT_NUM = ?', (aint,))
            except Exception:
                continue
            if wiersze:
                wyn.append((tabela, json.dumps(
                    wiersze, ensure_ascii=False, default=str)))
        return wyn

    def usun_wydzielenie(self):
        if self.tylko_odczyt or self.aint is None or self.dane is None:
            return
        adr, aint = self.adres_bazy or self.adr, self.aint
        odp = QMessageBox.question(
            self, 'Usuń wydzielenie',
            f'Usunąć z bazy wydzielenie\n{adr}\nz całym opisem (warstwy, '
            'gatunki, zabiegi, TD, cechy, PNSW)?\n\nGeometria na warstwie '
            'zostaje bez zmian.',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if odp != QMessageBox.Yes:
            return
        if not self.panel.kopia_sesji():
            self._blad('Nie udało się zrobić kopii bazy - nic nie usunięto')
            return

        migawka = self._migawka(aint)
        if not self.baza.usun_rekordy([aint]):
            QMessageBox.critical(
                self, 'Błąd usuwania',
                'Usuwanie nie powiodło się - wycofano, w bazie nic się nie '
                'zmieniło (szczegóły w logu Las-R).')
            return

        self._do_dziennika(
            [(adr, 'USUNIECIE', tabela, dane, '') for tabela, dane in migawka])
        self.wydz.pop(adr, None)
        self._adresy_cache = None
        self.panel.przelicz_zgodnosc()  # też warstwa "WYDZ bez opisu"
        self.panel.odswiez_liste()
        self.dane = self.oryginal = None
        self._pokaz('wydzielenie usunięte z bazy (geometria bez zmian)')
        self.iface.messageBar().pushSuccess(
            'Opis taksacyjny', f'Usunięto z bazy: {adr}')

    # ------------------------------------------- zabiegi (edycja ręczna)

    def _wypelnij_zabiegi(self):
        """Tabela wskazań gospodarczych z dane['ZABIEGI']; zmienione komórki
        (względem bazy, po kodzie) na niebiesko; pod listą pusty wiersz do
        dopisania (kod albo numer czynności); ✕ - usunięcie."""
        t = self.t_zab
        if self.dane is None:
            t.setRowCount(0)
            _dopasuj(t)
            return
        zab = self.dane.get('ZABIEGI', [])
        org = {z['_BAZA']: z for z in (self.oryginal or {}).get('ZABIEGI', [])}
        n = len(zab) + (0 if self.tylko_odczyt else 1)
        t.setRowCount(n)
        kol_usun = len(KOLUMNY_ZABIEGI)
        for r in range(n):
            z = zab[r] if r < len(zab) else None
            stary = org.get(z['_BAZA']) if z and z['_BAZA'] else None
            for c, (_n, pole, typ, slow, m, _s) in enumerate(KOLUMNY_ZABIEGI):
                if z is None:
                    it = QTableWidgetItem('')
                    if c:
                        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                    else:
                        it.setToolTip('Wpisz kod albo numer czynności, żeby '
                                      'dodać zabieg')
                else:
                    zm = stary is None or stary[pole] != z[pole]
                    if typ == 'tylko':
                        it = _item(_fmt(z[pole], m), True)
                        it.setToolTip('Masa liczona w TPU - po zmianie '
                                      'zabiegu przelicz w Taksatorze')
                    else:
                        it = self.komorka(_fmt(z[pole], m), [], zm, slow,
                                          z[pole])
                        if typ == 'przelacz':
                            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                            it.setTextAlignment(Qt.AlignCenter)
                            if not self.tylko_odczyt:
                                it.setToolTip('Kliknij - pilny / zwykły')
                t.setItem(r, c, it)
            it = QTableWidgetItem('✕' if z is not None and
                                  not self.tylko_odczyt else '')
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(Qt.AlignCenter)
            it.setForeground(QBrush(QColor(198, 40, 40)))
            if z is not None:
                it.setToolTip('Usuń zabieg (do bazy po "Zapisz"; Ctrl+Z - '
                              'cofnij)')
            t.setItem(r, kol_usun, it)
        _dopasuj(t)

    def ustaw_zabieg(self, r, pole, tekst):
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt:
            return
        zab = self.dane['ZABIEGI']
        tekst = (tekst or '').strip()
        przed = copy.deepcopy(self.dane)
        if pole == 'MEASURE_CD':
            if not tekst:
                if r < len(zab):
                    return self._blad('Zabieg usuwa się przyciskiem ✕')
                return
            s = self.slowniki.get('MEASURE_CD')
            kod = s.rozwiaz(tekst) if s else tekst.upper()
            if kod is None:
                return self._blad(f'Nieznana czynność: "{tekst}"')
            if any(i != r and z['MEASURE_CD'] == kod
                   for i, z in enumerate(zab)):
                return self._blad(f'Zabieg {kod} już jest w wydzieleniu '
                                  '(kod tylko raz na wydzielenie)')
            if r >= len(zab):
                # nowy zabieg na całej powierzchni (jak dopisywane przez
                # generator), resztę poprawia się w wierszu
                zab.append({'MEASURE_CD': kod, 'URGENCY': 'N',
                            'PROC_AREA': 100,
                            'CUTTING_AREA': round(self.pow_wydz, 4) or None,
                            'LARGE_TIMBER_PERC': None,
                            'LARGE_TIMBER_VALUE': None, '_BAZA': None})
            else:
                zab[r]['MEASURE_CD'] = kod
        elif r < len(zab):
            z = zab[r]
            typ = next(k[2] for k in KOLUMNY_ZABIEGI if k[1] == pole)
            if not tekst:
                v = None
            else:
                try:
                    v = float(tekst.replace(',', '.'))
                except ValueError:
                    return self._blad(f'"{tekst}" to nie liczba')
                if v < 0:
                    return self._blad('Wartość nie może być ujemna')
                if typ == 'calk':
                    if v > 100:
                        return self._blad('Procent: 0-100')
                    v = int(round(v))
                else:
                    v = round(v, 4)
            z[pole] = v
            # % pow. wydz. <-> Pow. (powierzchnia wydzielenia z F_SUBAREA)
            if self.pow_wydz > 0 and v is not None:
                if pole == 'PROC_AREA':
                    z['CUTTING_AREA'] = round(self.pow_wydz * v / 100, 4)
                elif pole == 'CUTTING_AREA':
                    z['PROC_AREA'] = int(round(v * 100 / self.pow_wydz))
            if pole == 'CUTTING_AREA' and v is not None and \
                    self.pow_wydz > 0 and v > self.pow_wydz + 0.00005:
                self._do_historii('zabiegi', przed)
                self._wypelnij_zabiegi()
                return self._blad(f'Uwaga: powierzchnia zabiegu {v} ha > '
                                  f'powierzchni wydzielenia {self.pow_wydz}')
        else:
            return
        self._do_historii('zabiegi', przed)
        self._wypelnij_zabiegi()
        QTimer.singleShot(0, self._dopasuj_okno)

    def usun_zabieg(self, r):
        if self.dane is None or self.tylko_odczyt or \
                r >= len(self.dane['ZABIEGI']):
            return
        przed = copy.deepcopy(self.dane)
        kod = self.dane['ZABIEGI'][r]['MEASURE_CD']
        del self.dane['ZABIEGI'][r]
        self._do_historii(f'usunięcie zabiegu {kod}', przed)
        self._wypelnij_zabiegi()
        self._status(f'usunięto zabieg {kod} (do bazy po "Zapisz")')

    def _klik_zabiegu(self, r, c):
        if self.dane is None or self.tylko_odczyt or \
                r >= len(self.dane['ZABIEGI']):
            return
        if c == len(KOLUMNY_ZABIEGI):
            QTimer.singleShot(0, lambda: self.usun_zabieg(r))
        elif KOLUMNY_ZABIEGI[c][2] == 'przelacz':
            przed = copy.deepcopy(self.dane)
            z = self.dane['ZABIEGI'][r]
            z['URGENCY'] = 'N' if z['URGENCY'] == 'T' else 'T'
            self._do_historii('pilność zabiegu', przed)
            QTimer.singleShot(0, self._wypelnij_zabiegi)

    def _enter_zabieg(self, r, c):
        """Enter: następna edytowalna kolumna wiersza, po ostatniej - kod
        w następnym wierszu (pusty wiersz - koniec)."""
        if self.dane is None:
            return
        dalej = [i for i in EDYTOWALNE_ZABIEGU if i > c]
        if r < len(self.dane['ZABIEGI']) and dalej:
            idz_do_komorki(self.t_zab, r, dalej[0])
        elif r < len(self.dane['ZABIEGI']):
            idz_do_komorki(self.t_zab, r + 1, 0)

    def _strzalka_zabieg(self, r, c, klawisz):
        n = self.t_zab.rowCount()
        if klawisz in (Qt.Key_Left, Qt.Key_Right):
            krok = -1 if klawisz == Qt.Key_Left else 1
            kand = [i for i in EDYTOWALNE_ZABIEGU
                    if (i < c if krok < 0 else i > c)]
            if kand and r < len(self.dane['ZABIEGI']):
                idz_do_komorki(self.t_zab, r, kand[-1] if krok < 0
                               else kand[0])
        elif klawisz == Qt.Key_Up and r > 0:
            idz_do_komorki(self.t_zab, r - 1, c if r - 1 < len(
                self.dane['ZABIEGI']) else 0)
        elif klawisz == Qt.Key_Down and r + 1 < n:
            idz_do_komorki(self.t_zab, r + 1, c if r + 1 < len(
                self.dane['ZABIEGI']) else 0)

    # ------------------------------------------------------------ PNSW

    def _wypelnij_pnsw(self):
        """Tabela PNSW z dane['PNSW']: pierwszy wiersz PNSW - nr, rodzaj,
        położenie, pow. i pierwszy gatunek; kolejne gatunki w wierszach pod
        nim, pod ostatnim pusty wiersz do dopisania gatunku (jak cechy/TD
        w opisie wydzielenia); na końcu pusty wiersz nowego PNSW (rodzaj -
        kod albo numer); ✕ - usunięcie PNSW z gatunkami."""
        t = self.t_pnsw
        if self.dane is None:
            self._wiersze_pnsw = []
            t.setRowCount(0)
            _dopasuj(t)
            return
        edycja = not self.tylko_odczyt
        pnsw = self.dane.get('PNSW', [])
        org = {p['NR']: p for p in (self.oryginal or {}).get('PNSW', [])}
        mapa = []
        for pi, p in enumerate(pnsw):
            for gi in range(max(1, len(p['gatunki']) + (1 if edycja else 0))):
                mapa.append((pi, gi))
        if edycja:
            mapa.append((None, None))
        self._wiersze_pnsw = mapa
        t.setRowCount(len(mapa))
        kol_usun = len(KOLUMNY_PNSW)
        for r, (pi, gi) in enumerate(mapa):
            p = pnsw[pi] if pi is not None else None
            stary = org.get(p['NR']) if p and p['_BAZA'] else None
            for c, (_n, pole, _typ, slow, m, _s) in enumerate(KOLUMNY_PNSW):
                t.setItem(r, c, self._komorka_pnsw(p, stary, pi, gi, pole,
                                                   slow, m))
            it = QTableWidgetItem('✕' if p is not None and gi == 0 and
                                  edycja else '')
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(Qt.AlignCenter)
            it.setForeground(QBrush(QColor(198, 40, 40)))
            if it.text():
                it.setToolTip(f'Usuń PNSW {p["NR"]} z gatunkami (do bazy po '
                              '"Zapisz"; Ctrl+Z - cofnij)')
            t.setItem(r, kol_usun, it)
        _dopasuj(t)

    def _komorka_pnsw(self, p, stary, pi, gi, pole, slow, m):
        def pusta(tip=''):
            it = QTableWidgetItem('')
            if tip and not self.tylko_odczyt:
                it.setToolTip(tip)
            else:
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            return it

        if p is None:  # wiersz nowego PNSW
            return pusta('Wpisz rodzaj (kod albo numer), żeby dodać PNSW'
                         if pole == 'SPECIAL_AREA_CD' else '')
        if pole == 'NR':
            if gi:
                return pusta()
            it = _item(str(p['NR']), True)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(Qt.AlignCenter)
            it.setToolTip('Nr PNSW w wydzieleniu (stały - po usunięciu PNSW '
                          'numery się nie przesuwają)')
            return it
        if pole in opn.POLA_PNSW:
            if gi:
                return pusta()
            zm = stary is None or stary[pole] != p[pole]
            return self.komorka(_fmt(p[pole], m),
                                self.walidacja_pnsw.get((pi, pole)), zm,
                                slow, p[pole])
        gat = p['gatunki']
        kom = self.walidacja_pnsw.get((pi, (pole, gi)))
        if gi >= len(gat):  # wiersz dopisania gatunku
            it = self.komorka('', kom, False)
            if pole != 'SPECIES_CD':
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            elif not self.tylko_odczyt:
                it.setToolTip('\n'.join(filter(None, [
                    it.toolTip(), 'Wpisz kod albo numer gatunku, żeby dodać '
                    'gatunek PNSW'])))
            return it
        g = gat[gi]
        sg = stary['gatunki'][gi] if stary and gi < len(stary['gatunki']) \
            else None
        zm = sg is None or sg[pole] != g[pole]
        return self.komorka(_fmt(g[pole], m), kom, zm, slow, g[pole])

    def ustaw_pnsw(self, r, pole, tekst):
        if sip.isdeleted(self) or self.dane is None or self.tylko_odczyt or \
                r >= len(self._wiersze_pnsw):
            return
        pi, gi = self._wiersze_pnsw[r]
        pnsw = self.dane['PNSW']
        _n, _p, typ, slow, _m, _s = next(k for k in KOLUMNY_PNSW
                                         if k[1] == pole)
        przed = copy.deepcopy(self.dane)
        if pi is None:
            if pole != 'SPECIAL_AREA_CD' or not (tekst or '').strip():
                return
            ok, kod = self._wartosc('kod', slow, tekst)
            if not ok:
                return
            nr = opn.nastepny_nr(pnsw, self.oryginal['PNSW'])
            pnsw.append({'NR': nr, 'SPECIAL_AREA_CD': kod, 'LOCATION_CD': '',
                         'SPECIAL_AREA': None, 'gatunki': [], '_BAZA': False})
            opis = f'nowy PNSW {nr}'
        else:
            p = pnsw[pi]
            opis = f'PNSW {p["NR"]}'
            gat = p['gatunki']
            if pole == 'SPECIAL_AREA_CD' and not (tekst or '').strip():
                return self._blad('PNSW usuwa się przyciskiem ✕')
            ok, v = self._wartosc(typ, slow, tekst)
            if not ok:
                return
            if pole in opn.POLA_PNSW:
                p[pole] = round(v, 4) if pole == 'SPECIAL_AREA' and \
                    v is not None else v
            elif pole == 'SPECIES_CD':
                if not v:
                    if gi >= len(gat):
                        return
                    del gat[gi]  # pusta komórka = usunięcie gatunku
                elif any(i != gi and g['SPECIES_CD'] == v
                         for i, g in enumerate(gat)):
                    return self._blad(f'Gatunek {v} już jest w PNSW '
                                      f'{p["NR"]}')
                elif gi < len(gat):
                    gat[gi]['SPECIES_CD'] = v
                else:
                    gat.append({'SPECIES_CD': v, 'SP_AGE': None})
            else:  # SP_AGE
                if gi >= len(gat):
                    return
                if v is not None and v > opn.MAX_WIEK:
                    return self._blad(f'Wiek: 0-{opn.MAX_WIEK}')
                gat[gi]['SP_AGE'] = v
        self._do_historii(opis, przed)
        self._przelicz()
        self._wypelnij_pnsw()
        self._status('')
        self._odswiez_przyciski()
        QTimer.singleShot(0, self._dopasuj_okno)

    def usun_pnsw(self, r):
        if self.dane is None or self.tylko_odczyt or \
                r >= len(self._wiersze_pnsw):
            return
        pi, gi = self._wiersze_pnsw[r]
        if pi is None or gi:
            return
        przed = copy.deepcopy(self.dane)
        nr = self.dane['PNSW'][pi]['NR']
        del self.dane['PNSW'][pi]
        self._do_historii(f'usunięcie PNSW {nr}', przed)
        self._przelicz()
        self._wypelnij_pnsw()
        self._status(f'usunięto PNSW {nr} (do bazy po "Zapisz")')
        QTimer.singleShot(0, self._dopasuj_okno)

    def _klik_pnsw(self, r, c):
        if c == len(KOLUMNY_PNSW):
            QTimer.singleShot(0, lambda: self.usun_pnsw(r))

    def _edytowalne_pnsw(self):
        """[(wiersz, kolumna)] edytowalnych komórek PNSW wierszami."""
        t = self.t_pnsw
        return [(r, c) for r in range(t.rowCount())
                for c in range(len(KOLUMNY_PNSW))
                if t.item(r, c) is not None and
                t.item(r, c).flags() & Qt.ItemIsEditable]

    def _enter_pnsw(self, r, c):
        """Enter: następna edytowalna komórka (wierszami) - rodzaj ->
        położenie -> pow. -> gatunek -> wiek -> gatunek w wierszu niżej;
        Enter w pustym wierszu gatunku - następny PNSW / nowy PNSW."""
        if self.dane is None:
            return
        dalej = [k for k in self._edytowalne_pnsw() if k > (r, c)]
        if dalej:
            idz_do_komorki(self.t_pnsw, *dalej[0])

    def _strzalka_pnsw(self, r, c, klawisz):
        kom = self._edytowalne_pnsw()
        if klawisz in (Qt.Key_Left, Qt.Key_Right):
            w_wierszu = [k for k in kom if k[0] == r and
                         (k[1] < c if klawisz == Qt.Key_Left else k[1] > c)]
            if w_wierszu:
                idz_do_komorki(self.t_pnsw, *(w_wierszu[-1]
                               if klawisz == Qt.Key_Left else w_wierszu[0]))
            return
        wiersze = sorted({k[0] for k in kom if (k[0] < r if klawisz ==
                          Qt.Key_Up else k[0] > r)})
        if not wiersze:
            return
        rr = wiersze[-1] if klawisz == Qt.Key_Up else wiersze[0]
        cc = min((k[1] for k in kom if k[0] == rr), key=lambda x: abs(x - c))
        idz_do_komorki(self.t_pnsw, rr, cc)

    # --------------------------------------------- zabiegi (generator)

    def dodaj_zabiegi(self):
        """Generator zabiegów na stanie KARTY (opis_zabiegi.py - logika
        "Dopisz/sprawdź zabiegi" w trybie Dopisz, bez Janczulewicza):
        zabiegi karty są czyszczone i planowane od nowa dla aktualnego
        opisu, uwagi trafiają do Informacji różnych, zadrzewienie PRZES
        i masy PODR/PODSZ/NAL są czyszczone - wszystko jako niezapisane
        zmiany karty (do bazy po "Zapisz" w jednej transakcji, Ctrl+Z
        cofa całość). Działa też dla nowego, niezapisanego wydzielenia."""
        if self.tylko_odczyt or self.dane is None:
            return
        from . import opis_zabiegi as oz
        self._przelicz()
        ile_dzkat, cele_inne = 0, 0
        if self.aint is not None:
            ile_dzkat = self.baza.cur.execute(
                'select count(PARCEL_INT_NUM) from F_AROD_LAND_USE where '
                'ARODES_INT_NUM = ?', (self.aint,)).fetchone()[0] or 0
            cele_inne = self.baza.cur.execute(
                "select count(GOAL_TYPE_FL) from F_AROD_GOAL where "
                "ARODES_INT_NUM = ? and GOAL_TYPE_FL <> 'D'",
                (self.aint,)).fetchone()[0] or 0
        mod = int(self.spin_mod_trzeb.value())
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            wiersze, info, uwagi, dodano, zmieniono = oz.generuj(
                self.dane, self.pow_wydz, self._nr_warstw(), ile_dzkat,
                cele_inne, self.baza.pobierz_wiek_reb(), mod)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(
                self, 'Dodaj zabiegi',
                f'Generowanie zabiegów nie powiodło się:\n{e}\n\nKarta bez '
                'zmian.')
            return
        QApplication.restoreOverrideCursor()

        przed = copy.deepcopy(self.dane)
        nowe = copy.deepcopy(self.dane)
        oz.wyczysc_opis(nowe)
        # kod obecny w bazie - wiersz aktualizowany (porównanie z bazą
        # i kolor zmian po kodzie), pozostałe dopisywane przy "Zapisz"
        w_bazie = {z['_BAZA'] for z in (self.oryginal or {}).get(
            'ZABIEGI', []) if z['_BAZA']}
        nowe['ZABIEGI'] = []
        for w in wiersze:
            z = _model_zabiegu(w)
            z['_BAZA'] = z['MEASURE_CD'] if z['MEASURE_CD'] in w_bazie \
                else None
            nowe['ZABIEGI'].append(z)
        if info is not None:
            nowe['SUBAREA_INFO'] = info
        self._do_historii('Dodaj zabiegi', przed)
        self._odtworz(nowe)
        tekst = f'zabiegi: wygenerowano {dodano + zmieniono}' + \
            (f' (pozyskanie +{mod}%)' if mod else '') + \
            ' - do bazy po "Zapisz" (Ctrl+Z - cofnij)'
        self._status(tekst, '#107010')
        if uwagi:
            QMessageBox.information(
                self, 'Dodaj zabiegi - uwagi',
                tekst + '\n\n- ' + '\n- '.join(uwagi[:40])
                + ('\n- ...' if len(uwagi) > 40 else ''))

    # ------------------------------------------ "Skopiuj opis z..." (LPM)

    def _przelacz_kopiowanie(self, wlaczony):
        if wlaczony:
            self.btn_bdl.setChecked(False)
            self._zacznij_wskazywanie()
        else:
            self._zakoncz_wskazywanie()

    # ------------------------------------------------- "Pobierz opis BDL"

    def _przelacz_bdl(self, wlaczony):
        if wlaczony:
            self.btn_skopiuj.setChecked(False)
            self._zacznij_bdl()
        else:
            self._zakoncz_wskazywanie()

    def _zacznij_bdl(self):
        kanwa = self.panel._kanwa()
        if kanwa is None or self.dane is None or self.tylko_odczyt:
            self.btn_bdl.setChecked(False)
            return
        self._narzedzie_przed = kanwa.mapTool()
        self._narzedzie = _WskazWydzielenie(
            kanwa, self._wskazano_bdl, lambda: self.btn_bdl.setChecked(False))
        self._narzedzie.deactivated.connect(
            lambda: self.btn_bdl.setChecked(False))
        kanwa.setMapTool(self._narzedzie)
        self._status('wskaż LPM na mapie wydzielenie, z którego pobrać opis '
                     'BDL (Esc - anuluj)', '#1565c0')

    def _wskazano_bdl(self, pos):
        kanwa = self.panel._kanwa()
        if kanwa is None:
            return
        pt = kanwa.getCoordinateTransform().toMapCoordinates(pos)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pt = QgsCoordinateTransform(
                kanwa.mapSettings().destinationCrs(),
                QgsCoordinateReferenceSystem('EPSG:2180'),
                QgsProject.instance()).transform(pt)
            trafienia = opis_bdl.szukaj_w_punkcie(pt.x(), pt.y())
            if not trafienia:
                self._blad('w tym miejscu BDL nie ma wydzielenia - wskaż inne '
                           '(Esc - anuluj)')
                return
            odpowiedz = opis_bdl.pobierz_opis(trafienia[0])
            if self.wstaw_opis_bdl(odpowiedz, trafienia[0]):
                self.btn_bdl.setChecked(False)
        except opis_bdl.BladBDL as e:
            self._blad(f'{e} - karta bez zmian')
        except Exception as e:
            self._blad(f'nie udało się pobrać opisu BDL: {e} - karta bez zmian')
        finally:
            QApplication.restoreOverrideCursor()

    def wstaw_opis_bdl(self, odpowiedz, atrybuty, rok=None):
        """Opis BDL zastępuje opis na karcie (jeden krok historii, do bazy po
        "Zapisz"). Zostają: adres, powierzchnia, PNSW, zabiegi, Informacje
        różne, drewno martwe - BDL ich nie daje albo są nieaktualne."""
        stan_na = atrybuty.get('a_year')
        rok = rok or datetime.now().year
        lata = max(rok - stan_na, 0) if stan_na else 0
        pola, warstwy, gatunki = opis_bdl.opis_karty(
            odpowiedz, lata, *opis_bdl.parametry_wzrostu())

        przed = copy.deepcopy(self.dane)
        nowe = copy.deepcopy(self.dane)
        for pole, kod in pola.items():
            nowe[pole] = _txt(kod)
        nowe['WARSTWY'] = _model_warstw(warstwy, gatunki)
        td = ow.TD_DLA_TSL.get(nowe['SITE_TYPE_CD'], '').split()
        if td:
            nowe['TD'] = td
        # BDL nie podaje cechy - jak "Utwórz bazę z BDL", bez kasowania
        # cechy wpisanej na karcie
        if not nowe['FOREST_PEC_CD']:
            nowe['FOREST_PEC_CD'] = ['DRZ NAT']

        adr = _txt(atrybuty.get('adress_forest'))
        if nowe == przed:
            self._status(f'opis BDL {adr} jest taki sam jak na karcie')
            return True
        self._do_historii('Pobierz opis BDL', przed, wymus=True)
        self._odtworz(nowe)
        przeliczono = f', przeliczono o {lata} lat' if lata else ''
        self._status(f'opis BDL {rozbij_adres(adr) or adr} (stan na {stan_na}'
                     f'{przeliczono}) - do bazy po "Zapisz" (Ctrl+Z - cofnij)',
                     '#107010')
        return True

    def _zacznij_wskazywanie(self):
        kanwa = self.panel._kanwa()
        if kanwa is None or self.dane is None or self.tylko_odczyt:
            self.btn_skopiuj.setChecked(False)
            return
        # podgląd PPM do wybierania źródła; stan sprzed pierwszej kopii
        # wraca po "Zapisz"
        if self._podglad_przed is None:
            self._podglad_przed = self.panel.btn_podglad.isChecked()
        self.panel.btn_podglad.setChecked(True)
        self._narzedzie_przed = kanwa.mapTool()
        self._narzedzie = _WskazWydzielenie(
            kanwa, self._wskazano, lambda: self.btn_skopiuj.setChecked(False))
        # inne narzędzie wybrane w QGIS - koniec wskazywania
        self._narzedzie.deactivated.connect(
            lambda: self.btn_skopiuj.setChecked(False))
        kanwa.setMapTool(self._narzedzie)
        self._status('wskaż LPM wydzielenie, z którego skopiować opis '
                     '(PPM - podgląd, Esc - anuluj)', '#1565c0')

    def _zakoncz_wskazywanie(self):
        narz, self._narzedzie = self._narzedzie, None
        if narz is None:
            return
        kanwa = narz.canvas()
        if kanwa is not None and kanwa.mapTool() is narz:
            przed = self._narzedzie_przed
            if przed is not None and not sip.isdeleted(przed):
                kanwa.setMapTool(przed)
            else:
                kanwa.unsetMapTool(narz)
        self._narzedzie_przed = None
        narz.deleteLater()
        if not self._kopia_czeka:
            # anulowane bez kopiowania
            self._przywroc_podglad()
        if self.lbl_status.text().startswith('wskaż LPM'):
            self._status('')

    def _przywroc_podglad(self):
        przed, self._podglad_przed = self._podglad_przed, None
        if przed is None:
            return
        btn = self.panel.btn_podglad
        if not sip.isdeleted(btn) and btn.isEnabled():
            btn.setChecked(przed)

    def _koniec_kopii(self):
        """Zapisane / porzucone (inne wydzielenie, zamknięcie karty) -
        narzędzie wskazywania wyłączone, podgląd PPM jak przed kopiowaniem."""
        self._kopia_czeka = False
        if self.btn_skopiuj.isChecked():
            self.btn_skopiuj.setChecked(False)
        if self.btn_bdl.isChecked():
            self.btn_bdl.setChecked(False)
        self._przywroc_podglad()

    def _wskazano(self, pos):
        adr = self.panel._wydzielenie_pod(pos)
        if not adr:
            self._blad('w tym miejscu nie ma wydzielenia z ADR_LES - wskaż '
                       'inne (Esc - anuluj)')
            return
        aint = self.wydz.get(adr)
        if aint is None:
            self._blad(f'brak opisu {adr} w bazie - wskaż inne wydzielenie')
            return
        if self.aint is not None and aint == self.aint:
            self._blad('to wydzielenie jest otwarte w karcie - wskaż inne')
            return
        if self.skopiuj_opis(adr, aint):
            self.btn_skopiuj.setChecked(False)

    def skopiuj_opis(self, adr, aint):
        """Opis wydzielenia `aint` zastępuje opis na karcie (jeden krok
        historii, do bazy po "Zapisz"). Zostają: adres, powierzchnia
        i PNSW wydzielenia z karty. Zabiegi jak w "Klonuj opisy": pow.
        przeliczona proporcjonalnie do pow. wydzieleń, masa czyszczona
        (TPU), wszystkie dopisywane od nowa."""
        # _wczytaj ustawia stan karty (adres, prefiks, pow.) - odtwarzany
        stan = (self.adres_bazy, self.prefiks, self.pow_wydz)
        try:
            wynik = self._wczytaj(aint)
            pow_zr = self.pow_wydz
        except Exception as e:
            return self._blad(f'nie udało się odczytać opisu {adr}: {e}')
        finally:
            self.adres_bazy, self.prefiks, self.pow_wydz = stan
        if wynik is None:
            return self._blad(f'brak rekordu F_SUBAREA wydzielenia {adr}')
        zr = wynik[0]

        przed = copy.deepcopy(self.dane)
        nowe = copy.deepcopy(self.dane)
        # także puste SUBAREA_INFO źródła
        for p in POLA_SUBAREA + ['FOREST_PEC_CD', 'TD']:
            nowe[p] = zr[p]
        # gatunki jako nowe rekordy - numery SPEC_STOR_INT_NUM należą do
        # źródła, gatunki z karty usuwa plan zapisu
        for w in zr['WARSTWY']:
            for g in w['gatunki']:
                g['SPEC_STOR_INT_NUM'] = None
        nowe['WARSTWY'] = zr['WARSTWY']
        skala = self.pow_wydz / pow_zr \
            if self.pow_wydz > 0 and pow_zr > 0 else 1.0
        for z in zr['ZABIEGI']:
            if z['CUTTING_AREA'] is not None:
                z['CUTTING_AREA'] = round(z['CUTTING_AREA'] * skala, 4)
            z['LARGE_TIMBER_VALUE'] = None
            z['_BAZA'] = None
        nowe['ZABIEGI'] = zr['ZABIEGI']

        if nowe == przed:
            self._status(f'opis {adr} jest taki sam jak na karcie')
            return True
        # karta jeszcze bez zmian (dane == przed) - krok wymuszony
        self._do_historii(f'Skopiuj opis z {adr}', przed, wymus=True)
        self._odtworz(nowe)
        self._kopia_czeka = True
        self._status(f'skopiowano opis z {rozbij_adres(adr) or adr} - do '
                     'bazy po "Zapisz" (Ctrl+Z - cofnij)', '#107010')
        return True

    def _zapytaj_o_zmiany(self):
        """True - można przejść dalej (zapisane albo odrzucone)."""
        if not self._zmienione() or self.tylko_odczyt:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle('Niezapisane zmiany')
        kto = 'Nowe wydzielenie (jeszcze nie w bazie)' \
            if self.aint is None else f'Wydzielenie {self.adres_bazy}'
        box.setText(f'{kto} ma niezapisane zmiany.\n'
                    'Zapisać je czy odrzucić wszystko?')
        zapisz = box.addButton('Zapisz', QMessageBox.AcceptRole)
        odrzuc = box.addButton('Odrzuć wszystko', QMessageBox.DestructiveRole)
        box.addButton('Anuluj', QMessageBox.RejectRole)
        box.setDefaultButton(zapisz)
        box.exec_()
        if box.clickedButton() is zapisz:
            return self.zapisz()
        return box.clickedButton() is odrzuc

    # ------------------------------------------------------ zaznaczenie

    def zmiana_zaznaczenia(self, *_args):
        """Wołane przez panel przy zmianie zaznaczenia na warstwie."""
        if sip.isdeleted(self.lyr):
            return
        self._odswiez_zaadresuj()
        ids = self.lyr.selectedFeatureIds()
        if len(ids) != 1:
            if self.dane is None:
                self._pokaz('zaznacz jedno wydzielenie na warstwie '
                            f'{self.lyr.name()}' if not ids else
                            f'zaznaczono {len(ids)} - zaznacz jedno')
            return
        f = self.lyr.getFeature(ids[0])
        adr = _txt(f['ADR_LES'])
        if adr == self.adr and self.dane is not None:
            return
        if not self._zapytaj_o_zmiany():
            self._status(f'zostaję przy {self.adr} (niezapisane zmiany)',
                         '#b36b00')
            return
        self._laduj_adres(adr)
        self._odswiez_ewidencje()

    def wczytaj_adres(self, adr):
        """Wydzielenie z listy, bez zaznaczania pojedynczego poligonu (nie
        ma go na warstwie albo jest ich kilka). False - użytkownik został
        przy niezapisanych zmianach."""
        if adr == self.adr and self.dane is not None:
            return True
        if not self._zapytaj_o_zmiany():
            self._status(f'zostaję przy {self.adr} (niezapisane zmiany)',
                         '#b36b00')
            return False
        self._laduj_adres(adr)
        self._odswiez_ewidencje()
        return True

    # ------------------------------------------------- zakładka Ewidencja

    def _na_opisie(self):
        return self.zakladki.currentWidget() is self.przewijanie

    def _na_ewidencji(self):
        return self.zakladki.currentWidget() is self.ewidencja

    def _zmiana_zakladki(self, _indeks):
        self.pasek_funkcji.setEnabled(self._na_opisie())
        if not self._na_opisie():
            # narzędzia mapy należą do paska funkcji
            self.btn_skopiuj.setChecked(False)
            self.btn_bdl.setChecked(False)
        if self._na_ewidencji():
            self.ewidencja.aktywuj(self.aint)
        elif self.zakladki.currentWidget() is self.rozliczenie:
            self.rozliczenie.aktywuj(self.aint)

    def _odswiez_ewidencje(self):
        if self._na_ewidencji():
            self.ewidencja.pokaz(self.aint)
        elif self.zakladki.currentWidget() is self.rozliczenie:
            self.rozliczenie.aktywuj(self.aint)

    # --------------------------------------- rozliczenie użytków wydzielenia

    def rozlicz_uzytki(self):
        """Rozliczenie użytków tego wydzielenia: niezapisane zmiany, plan,
        krótkie pytanie, kopia, zapis w jednej transakcji, odświeżenie."""
        if self.tylko_odczyt or self.aint is None:
            return
        if not self._zapytaj_o_zmiany():
            return
        if self.aint is None:
            return
        if self._zmienione():  # "Odrzuć wszystko" - karta jak w bazie
            self._przeladuj()
        lyr_ls = self.panel.warstwa_ls()
        if lyr_ls is None:
            QMessageBox.warning(self, 'Rozlicz powierzchnię użytków',
                                'Dodaj do projektu warstwę Ls z polem LANDID.')
            return
        adr = self.adres_bazy
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            plan = opis_rozliczenie.zaplanuj(
                self.lyr, lyr_ls, self.baza, adr, self.wydz)
        except Exception as e:
            plan = opis_rozliczenie.Plan()
            plan.blad = f'Nie udało się policzyć rozliczenia: {e}'
        finally:
            QApplication.restoreOverrideCursor()
        if plan.blad:
            QMessageBox.warning(self, 'Rozlicz powierzchnię użytków', plan.blad)
            return
        zgodne, _p, _s, liczniki = sprawdz_zgodnosc(self.lyr, self.wydz)
        if QMessageBox.question(
                self, 'Rozlicz powierzchnię użytków',
                opis_rozliczenie.tresc_pytania(
                    plan, lambda a: rozbij_adres(a) or a,
                    '' if zgodne else ', '.join(liczniki)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes) != QMessageBox.Yes:
            return
        if self.panel.zrob_kopie() is None:
            return
        try:
            opis_rozliczenie.wykonaj(plan, self.baza)
        except Exception as e:
            QMessageBox.critical(
                self, 'Błąd rozliczenia',
                'Rozliczenie nie powiodło się - wycofano, w bazie nic się nie '
                f'zmieniło.\n\n{e}')
            return
        self._do_dziennika(
            [(a, 'ROZLICZENIE', 'SUB_AREA', s, n)
             for a, _i, s, n in plan.zmiany if s != n] +
            [(a, 'ROZLICZENIE', f'ZABIEG {kod}', '', pow_ha)
             for a, i, _s, _n in plan.zmiany
             for kod, pow_ha in plan.zabiegi.get(i, [])])
        self._przeladuj()
        self.panel.odswiez_liste()
        self._odswiez_ewidencje()
        self.iface.messageBar().pushSuccess(
            'Opis taksacyjny',
            f'Rozliczono wydzielenia: {len(plan.zmiany)}. Przed oddaniem '
            'potrzebne jest pełne rozliczenie.')

    def _zatwierdz_komorke(self):
        """Otwarta komórka tabeli - zatwierdzona jak Enterem (także
        podpowiedź bonitacji), żeby wpisana wartość trafiła do zapisu."""
        w = QApplication.focusWidget()
        if w is None:
            return
        ed = w.property('edytor_komorki') or w
        t = ed.parentWidget()
        while t is not None and not isinstance(t, QAbstractItemView):
            t = t.parentWidget()
        if t is None or not self.isAncestorOf(t) or \
                t.state() != QAbstractItemView.EditingState:
            return
        deleg = t.itemDelegate()
        if not isinstance(deleg, _DelegatTabeli):
            return
        ed.setProperty('enter', True)
        deleg.commitData.emit(ed)
        deleg.closeEditor.emit(ed, QAbstractItemDelegate.NoHint)

    def zapisz_i_dalej(self, kierunek):
        """Alt+Enter (1) / Alt+Backspace (-1): zapisz kartę i przejdź w
        Nawigatorze do następnej / poprzedniej karty raportu do klepania.
        Błędy w opisie - zapis odrzucony, zostajemy na karcie."""
        self._zatwierdz_komorke()
        # zmiana z komórki trafia do danych odroczona (callback delegata) -
        # zapis po niej
        QTimer.singleShot(0, lambda: self._zapisz_i_dalej(kierunek))

    def _zapisz_i_dalej(self, kierunek):
        if sip.isdeleted(self):
            return
        adr = self.adr or ''
        if self.dane is not None and not self.zapisz():
            return
        self.panel.krokKlepania.emit(kierunek, adr)

    def _przeladuj(self):
        """Karta od nowa ze stanu bazy."""
        wynik = self._wczytaj(self.aint)
        if wynik:
            self._wypelnij(*wynik)
        self._ustaw_tytul()

    def przejdz_do_opisu(self):
        self.zakladki.setCurrentWidget(self.przewijanie)
        self._fokus_na_opis()

    def _fokus_na_opis(self):
        """Edycja startuje od pola Rodzaj powierzchni (bez aktywowania okna -
        wybór na mapie nie zabiera fokusu mapie)."""
        def ustaw():
            if sip.isdeleted(self) or self.dane is None \
                    or not self._na_opisie():
                return
            kol = next(i for i, k in enumerate(KOLUMNY_OPIS)
                       if k[1] == 'AREA_TYPE_CD')
            self.t_opis.setCurrentCell(0, kol)
            self.t_opis.setFocus()
        QTimer.singleShot(0, ustaw)

    def _laduj_adres(self, adr):
        self.adr = adr
        self._adresy_cache = None
        self._poligon, self._adr_warstwy = None, set()
        if adr not in self.wydz:
            self._pokaz('brak opisu tego wydzielenia w bazie' if adr else
                        'poligon z pustym ADR_LES - "Dodaj nowe wydzielenie" '
                        'w panelu utworzy dla niego opis')
            self._ustaw_tytul()
            return
        self.aint = self.wydz[adr]
        wynik = self._wczytaj(self.aint)
        if wynik is None:
            self._pokaz('brak rekordu F_SUBAREA dla tego wydzielenia')
            self._ustaw_tytul()
            return
        self._wypelnij(*wynik)
        self._ustaw_tytul()
        self._fokus_na_opis()

    # -------------------------------------------------------- zamknięcie

    def porzuc_zmiany(self):
        if self.oryginal is not None:
            self.dane = copy.deepcopy(self.oryginal)

    def closeEvent(self, event):
        """Zamknięcie karty nie rozłącza bazy (połączenie trzyma panel)."""
        if not self._zapytaj_o_zmiany():
            event.ignore()
            return
        self._koniec_kopii()
        event.accept()


# ------------------------------------------------------------------- panel

class PanelOpisu(QDockWidget):
    """Zakotwiczony panel: warstwa wydzieleń + połączenie z bazą + status.
    Panel otwarty = baza podłączona (zamknięcie panelu rozłącza). Poniżej
    statusu wolne miejsce na kolejne funkcje."""

    TYTUL = 'Edytor opisu taksacyjnego'

    # ścieżka pliku waypointów z "Pokaż puste opisy" - las_r wczytuje go do
    # Nawigatora błędów (panel nie zależy od Nawigatora)
    waypointyGotowe = pyqtSignal(str)
    # "Załaduj do Nawigatora" z listy wydzieleń: ścieżka pliku + warstwa,
    # na którą Nawigator ma się ustawić
    listaDoNawigatora = pyqtSignal(str, object)
    # klepanie: karta zapisana skrótem - (kierunek 1/-1, ADR_LES karty)
    krokKlepania = pyqtSignal(int, str)

    def __init__(self, iface):
        super().__init__(self.TYTUL, iface.mainWindow())
        # nowa nazwa - stara ('LasR_PanelOpisuTaks') mogła zostać w
        # zapamiętanym przez QGIS układzie w rozbitym miejscu (splitDockWidget
        # z Layers w pierwszej wersji)
        self.setObjectName('LasR_EdytorOpisuTaks')
        self.iface = iface
        self.lyr = None
        self.baza = None
        self.baza_sc = ''
        self.tylko_odczyt = False
        self.slowniki = {}
        self.wydz = {}
        self.karta = None
        self.tablica_bonit, self.tablica_mas, self.grupy_bonit = {}, {}, {}
        self.tablica_piersnic = {}
        self.zrodlo_tablicy = None
        self._podglad = None
        self.max_h = 0
        self.kopia_zrobiona = False
        self._szczegoly = ''
        self._liczniki = []
        self._warstwy = []
        self._oddz = None  # warstwa ODDZ wybrana przy nowym wydzieleniu
        self.lista = None  # okno "Lista wydzieleń"
        self._ls = None  # warstwa Ls wybrana przy rozliczeniu użytków
        # przeliczenie zgodności po zmianach na warstwie - z opóźnieniem,
        # żeby seryjne kasowanie poligonów nie liczyło jej przy każdym
        self._timer_zgodnosci = QTimer(self)
        self._timer_zgodnosci.setSingleShot(True)
        self._timer_zgodnosci.setInterval(500)
        self._timer_zgodnosci.timeout.connect(self.przelicz_zgodnosc)
        self._zbuduj()
        self._odswiez()
        QgsProject.instance().layerWillBeRemoved.connect(self._usuwana_warstwa)

    # ----------------------------------------------------------------- UI

    @staticmethod
    def _separator():
        linia = QFrame()
        linia.setFrameShape(QFrame.HLine)
        linia.setFrameShadow(QFrame.Sunken)
        return linia

    def _zbuduj(self):
        # ramka - granica panelu widoczna przy sąsiednich panelach (także
        # w ciemnym motywie); selektor po nazwie, żeby nie dziedziczyły jej
        # ramki elementów w środku
        w = QFrame()
        w.setObjectName('ramkaPaneluOpisu')
        w.setStyleSheet(RAMKA_PANELU.format('ramkaPaneluOpisu'))
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        # --- funkcje (aktywne po podłączeniu bazy)
        self.btn_podglad = QPushButton('Podglądnij opis: wył.')
        self.btn_podglad.setCheckable(True)
        self.btn_podglad.setToolTip(
            'Podgląd pod prawym przyciskiem myszy (PPM): po włączeniu '
            'przytrzymanie PPM na wydzieleniu pokazuje przy kursorze skrót '
            'opisu z bazy')
        # stan przełącznika wyraźnie widoczny (także w ciemnym motywie)
        self.btn_podglad.setStyleSheet(
            'QPushButton:checked { background: #2e7d32; color: white; '
            'font-weight: bold; border: 1px solid #1b5e20; }')
        self.btn_podglad.toggled.connect(self._przelacz_podglad)
        self.btn_podglad.toggled.connect(
            lambda wl: self.btn_podglad.setText(
                'Podglądnij opis: ' + ('WŁ.' if wl else 'wył.')))
        lay.addWidget(self.btn_podglad)

        lay.addWidget(self._separator())

        self.btn_nowe = QPushButton('Dodaj nowe wydzielenie')
        self.btn_nowe.setToolTip(
            'Karta nowego, pustego wydzielenia dla zaznaczonego poligonu: '
            'gmina, obręb i oddział z położenia na warstwie ODDZ, grupa z '
            'dotychczasowego adresu poligonu albo 10, następna wolna litera '
            '(adres do zmiany w pasku adresu karty). Po "Zapisz" opis trafia '
            'do bazy, a adres do poligonu (ADR_LES i pola adresu, w trybie '
            'edycji warstwy - zapis warstwy należy do Ciebie). Poligon z '
            'adresem - pytanie o nadpisanie.')
        self.btn_nowe.setStyleSheet(
            'QPushButton { background: #2e7d32; color: white; '
            'font-weight: bold; padding: 4px; border: 1px solid #1b5e20; } '
            'QPushButton:hover { background: #388e3c; } '
            'QPushButton:disabled { background: #b7d3b9; color: #eef5ee; '
            'border: 1px solid #a5c4a7; }')
        self.btn_nowe.clicked.connect(self.nowe_wydzielenie)
        lay.addWidget(self.btn_nowe)

        self.btn_lista = QPushButton('Lista wydzieleń')
        self.btn_lista.setToolTip(
            'Lista wydzieleń bazy w osobnym oknie: filtry, sortowanie, '
            'wczytanie wybranego do karty - także bez poligonu na warstwie, '
            'żeby można je było usunąć.')
        self.btn_lista.clicked.connect(self.pokaz_liste)
        lay.addWidget(self.btn_lista)

        self.btn_klepanie = QPushButton('Wczytaj raport\ndo klepania...')
        self.btn_klepanie.setToolTip(
            'Raport kart do klepania (raport_nr_robocze.xlsx) do Nawigatora: '
            'karty po kolei (kod taksatora, numer), każda otwiera swoje '
            'wydzielenie w karcie opisu.\n'
            'Alt+Enter - zapisz i następna karta, Alt+Backspace - zapisz i '
            'poprzednia. Postęp zapamiętany obok raportu - ponowne wczytanie '
            'wraca do pierwszej niewklepanej karty.')
        self.btn_klepanie.clicked.connect(self.wczytaj_raport_klepania)

        # dwa przyciski po pół szerokości, tekst w dwóch liniach - wąski
        # panel nie obetnie napisu
        wiersz = QHBoxLayout()
        self.btn_puste = QPushButton('Pokaż\npuste opisy')
        self.btn_puste.setToolTip(
            'Wydzielenia warstwy bez rodzaju powierzchni w podłączonej bazie '
            '(brak F_SUBAREA albo pusty AREA_TYPE_CD) - warstwa "WYDZ z pustym '
            'opisem", raport TXT i waypointy obok bazy')
        self.btn_puste.clicked.connect(self.pokaz_puste)
        self.btn_szczegoly = QPushButton('Sprawdź\nzgodność')
        self.btn_szczegoly.setToolTip('Szczegóły zgodności warstwy z bazą')
        self.btn_szczegoly.clicked.connect(self._pokaz_szczegoly)
        for btn in (self.btn_puste, self.btn_szczegoly):
            btn.setMinimumHeight(44)
            wiersz.addWidget(btn, 1)
        lay.addLayout(wiersz)

        self.btn_kopia = QPushButton('Zapisz kopię\nbazy')
        self.btn_kopia.setToolTip(
            'Kopia bazy i plików warstwy wydzieleń do Kopie_manipulacyjne '
            f'(zostaje {ILE_KOPII} ostatnich kopii Edytora i pierwsze kopie '
            f'{ILE_KOPII_PIERWOTNYCH} ostatnich sesji)')
        self.btn_kopia.clicked.connect(self.zrob_kopie)
        wiersz = QHBoxLayout()
        for btn in (self.btn_klepanie, self.btn_kopia):
            btn.setMinimumHeight(44)
            wiersz.addWidget(btn, 1)
        lay.addLayout(wiersz)

        # miejsce na kolejne funkcje panelu
        self.lay_dodatki = QVBoxLayout()
        lay.addLayout(self.lay_dodatki)

        lay.addWidget(self._separator())

        # --- warstwa, baza i status
        lay.addWidget(QLabel('Warstwa wydzieleń:'))
        wiersz = QHBoxLayout()
        self.combo = QComboBox()
        # wąski panel - lista nie może wymuszać szerokości nazwą warstwy
        self.combo.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(6)
        # activated - tylko wybór użytkownika, nie odświeżanie listy
        self.combo.activated.connect(lambda _i: self._ustaw_aktywna_warstwe())
        wiersz.addWidget(self.combo, 1)
        self.btn_warstwy = QToolButton()
        self.btn_warstwy.setText('⟳')
        self.btn_warstwy.setToolTip('Odśwież listę warstw')
        self.btn_warstwy.clicked.connect(self._wczytaj_warstwy)
        wiersz.addWidget(self.btn_warstwy)
        lay.addLayout(wiersz)

        wiersz = QHBoxLayout()
        self.btn_polacz = QPushButton('Połącz...')
        self.btn_polacz.setToolTip('Połącz bazę Taksatora (.mdb)')
        self.btn_polacz.clicked.connect(self.polacz)
        self.btn_rozlacz = QPushButton('Rozłącz')
        self.btn_rozlacz.clicked.connect(lambda: self.rozlacz())
        wiersz.addWidget(self.btn_polacz)
        wiersz.addWidget(self.btn_rozlacz)
        lay.addLayout(wiersz)

        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_status)

        lay.addStretch(1)
        self.setWidget(w)
        self._wczytaj_warstwy()

    def _wczytaj_warstwy(self):
        if self.polaczona():
            return
        self._warstwy = _warstwy_poligonowe()
        self.combo.clear()
        for lyr, etykieta in zip(self._warstwy,
                                 etykiety_warstw(self._warstwy)):
            self.combo.addItem(etykieta)
            sc = lyr.dataProvider().dataSourceUri().split('|')[0]
            self.combo.setItemData(self.combo.count() - 1, sc, Qt.ToolTipRole)
        # WYDZ aktywna albo z obiektu aktywnej warstwy (funkcje.
        # indeks_domyslnej), a nie pierwsza z brzegu przy kilku obiektach
        i = indeks_domyslnej(
            self._warstwy, lambda lyr: lyr.name().upper() == 'WYDZ')
        if self._warstwy:
            self.combo.setCurrentIndex(i)

    def showEvent(self, event):
        super().showEvent(event)
        self._wczytaj_warstwy()

    def polaczona(self):
        return self.baza is not None

    def _odswiez(self):
        pol = self.polaczona()
        self.combo.setEnabled(not pol)
        self.btn_warstwy.setEnabled(not pol)
        self.btn_polacz.setEnabled(not pol)
        self.btn_rozlacz.setEnabled(pol)
        self.btn_kopia.setEnabled(pol)
        self.btn_puste.setEnabled(pol)
        self.btn_szczegoly.setEnabled(pol)
        self.btn_nowe.setEnabled(pol and not self.tylko_odczyt)
        self.btn_lista.setEnabled(pol)
        self.btn_klepanie.setEnabled(pol)
        self.btn_podglad.setEnabled(pol)
        if not pol and self.btn_podglad.isChecked():
            self.btn_podglad.setChecked(False)
        if not pol:
            self.lbl_status.setText('<i>Baza niepodłączona</i>')
            self.lbl_status.setToolTip('')
            return
        tryb = ('<span style="color:#c00000"><b>PODGLĄD</b> (.ldb)</span>'
                if self.tylko_odczyt else
                '<span style="color:#107010"><b>EDYCJA</b></span>')
        zg = ('<span style="color:#107010">zgodna z warstwą</span>'
              if not self._szczegoly else
              '<span style="color:#b36b00">niezgodności z warstwą</span>')
        # liczniki niezgodności (np. nowe / przeadresowane wydzielenie przed
        # wklejeniem adresu do warstwy) - szczegóły w "Sprawdź zgodność"
        if self._szczegoly:
            zg += ''.join(f'<br><span style="color:#b36b00">&nbsp;&nbsp;{x}'
                          '</span>' for x in self._liczniki)
        # krótkie linie - wąski panel ucina zawinięty tekst; opis w podpowiedzi
        if self.zrodlo_tablicy == ow.TABLICA_Z_BAZY:
            tab, tab_opis = '', ''
        elif self.zrodlo_tablicy == ow.TABLICA_Z_WTYCZKI:
            tab = '<br><span style="color:#b36b00">tablica mas z wtyczki</span>'
            tab_opis = ('\n\nBaza nie ma F_TABLICA_ROZSZERZONA - masa/Zd i '
                        'podpowiedź bonitacji z tablicy dołączonej do wtyczki.')
        else:
            tab = '<br><span style="color:#c00000">brak tablicy mas</span>'
            tab_opis = ('\n\nBrak F_TABLICA_ROZSZERZONA - masa/Zd i '
                        'podpowiedź bonitacji nie są przeliczane.')
        self.lbl_status.setText(
            f'<b>{os.path.basename(self.baza_sc)}</b><br>'
            f'{self.lyr.name()} | {tryb}<br>'
            f'wydzieleń: {len(self.wydz)}<br>{zg}{tab}')
        self.lbl_status.setToolTip(self.baza_sc + tab_opis)

    # ------------------------------------------------------- połączenie

    def _zapytaj_o_blokade(self, baza_sc):
        """Plik blokady .ldb/.laccdb obok bazy (np. otwarta w Taksatorze):
        okno z wyborem "Sprawdź ponownie" (po zamknięciu bazy w innym
        programie - bez blokady łączy do edycji) / "Tylko podgląd" /
        "Anuluj". Zwraca '' - brak blokady (edycja), ścieżkę pliku blokady
        - tryb tylko do podglądu, None - anulowano połączenie."""
        blokada = _plik_blokady(baza_sc)
        ponownie = False
        while blokada:
            okno = QMessageBox(self)
            okno.setIcon(QMessageBox.Warning)
            okno.setWindowTitle('Baza zablokowana')
            okno.setText(
                ('Blokada nadal istnieje.\n\n' if ponownie else '') +
                f'Obok bazy jest plik blokady:\n{blokada}\n\nBaza jest '
                'prawdopodobnie otwarta w innym programie (np. Taksatorze). '
                'Zamknij ją tam i kliknij "Sprawdź ponownie" albo otwórz '
                'kartę TYLKO DO PODGLĄDU.\n\nJeśli żaden program nie używa '
                'bazy, plik mógł zostać po awarii - usuń go ręcznie.')
            btn_ponownie = okno.addButton('Sprawdź ponownie',
                                          QMessageBox.AcceptRole)
            btn_podglad = okno.addButton('Tylko podgląd',
                                         QMessageBox.ActionRole)
            okno.addButton('Anuluj', QMessageBox.RejectRole)
            okno.setDefaultButton(btn_ponownie)
            okno.exec_()
            klik = okno.clickedButton()
            if klik is btn_podglad:
                return blokada
            if klik is not btn_ponownie:
                return None
            ponownie = True
            blokada = _plik_blokady(baza_sc)
        return ''

    def polacz(self):
        i = self.combo.currentIndex()
        if not (0 <= i < len(self._warstwy)) or sip.isdeleted(self._warstwy[i]):
            QMessageBox.warning(self, 'Brak warstwy',
                                'Wybierz warstwę wydzieleń.')
            return
        lyr = self._warstwy[i]
        if 'ADR_LES' not in [f.name() for f in lyr.fields()]:
            QMessageBox.warning(self, 'Brak pola',
                                f'Warstwa "{lyr.name()}" nie ma pola ADR_LES.')
            return

        start = ''
        sc = lyr.dataProvider().dataSourceUri().split('|')[0]
        if os.path.isfile(sc):
            start = os.path.dirname(os.path.dirname(sc))
        baza_sc, _ = QFileDialog.getOpenFileName(
            self, 'Wskaż bazę Taksatora', start, 'Access MDB (*.mdb)')
        if not baza_sc:
            return
        baza_sc = os.path.normpath(baza_sc)

        # blokada sprawdzana PRZED własnym połączeniem (które też tworzy .ldb)
        blokada = self._zapytaj_o_blokade(baza_sc)
        if blokada is None:
            return

        baza = Baza(baza_sc, pomin_blokade=True)
        try:
            baza.polacz()
            slowniki = wczytaj_slowniki(baza)
            wydz = baza.pobierz_wydzielenia() or {}
        except Exception as e:
            baza.zamknij()
            QMessageBox.critical(self, 'Błąd bazy',
                                 f'Nie udało się połączyć z bazą:\n{e}')
            return

        ok, podsum, szczegoly, liczniki = sprawdz_zgodnosc(lyr, wydz)
        if not ok and not okno_zgodnosci(self, podsum, szczegoly, True):
            baza.zamknij()
            return

        self.lyr = lyr
        self.baza = baza
        self.baza_sc = baza_sc
        # od tej chwili inne skrypty wtyczki nie połączą się z tą bazą
        zajmij_baze(baza_sc)
        self.tylko_odczyt = bool(blokada)
        self.slowniki = slowniki
        self.tablica_bonit, self.tablica_mas, self.grupy_bonit, \
            self.zrodlo_tablicy, self.tablica_piersnic = \
            ow.wczytaj_tablice_bonitacji(baza.cur)
        self.wydz = wydz
        self._szczegoly = '' if ok else podsum + '\n\n' + szczegoly
        self._liczniki = liczniki
        self.max_h = 0
        self.kopia_zrobiona = False
        self.lyr.selectionChanged.connect(self._zaznaczenie)
        for sygnal in self._sygnaly_warstwy():
            sygnal.connect(self._zmiana_warstwy)
        self._odswiez()
        self.odswiez_bez_opisu()
        self._ustaw_aktywna_warstwe()
        self.iface.messageBar().pushSuccess(
            'Opis taksacyjny', f'Podłączono bazę {os.path.basename(baza_sc)}')
        if self.zrodlo_tablicy == ow.TABLICA_Z_WTYCZKI:
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', 'Baza nie ma tabeli F_TABLICA_ROZSZERZONA '
                '- masa/Zd i podpowiedź bonitacji liczone z tablicy '
                'dołączonej do wtyczki.')
        elif self.zrodlo_tablicy is None:
            self.iface.messageBar().pushCritical(
                'Opis taksacyjny', 'Brak tablicy mas (F_TABLICA_ROZSZERZONA) '
                '- masa/Zd i podpowiedź bonitacji nie będą liczone.')
        self._zaznaczenie()

    def _sygnaly_warstwy(self):
        """Zmiany warstwy wydzieleń wpływające na zgodność z bazą (także
        w buforze edycji, przed zapisem warstwy)."""
        return (self.lyr.featureAdded, self.lyr.featureDeleted,
                self.lyr.attributeValueChanged, self.lyr.afterCommitChanges,
                self.lyr.afterRollBack)

    def _zmiana_warstwy(self, *_args):
        self._timer_zgodnosci.start()

    def przelicz_zgodnosc(self):
        """Zgodność warstwa-baza na bieżącym stanie warstwy i liście
        wydzieleń bazy (aktualizowanej przy usuwaniu w Edytorze)."""
        if not self.polaczona() or sip.isdeleted(self.lyr):
            return
        ok, podsum, szczegoly, self._liczniki = sprawdz_zgodnosc(
            self.lyr, self.wydz)
        self._szczegoly = '' if ok else podsum + '\n\n' + szczegoly
        self._odswiez()
        self.odswiez_bez_opisu()

    def zrob_kopie(self):
        """Pakiet ZIP: baza + pliki warstwy wydzieleń. Zwraca ścieżkę ZIP-a
        albo None. Liczy się też jako kopia sesji; pierwsza w sesji to kopia
        pierwotna."""
        if not self.polaczona():
            return None
        folder = kopie_manipulacyjne.zrob_kopie_manipulacyjna(
            self.baza_sc, [self.lyr], NAZWA_KOPII if self.kopia_zrobiona
            else NAZWA_KOPII_PIERWOTNEJ)
        if folder is None:
            QMessageBox.critical(
                self, 'Kopia bazy',
                'Nie udało się zrobić kopii bazy (szczegóły w logu Las-R).')
            return None
        self.kopia_zrobiona = True
        self._rotuj_kopie(os.path.dirname(folder))
        self.iface.messageBar().pushSuccess(
            'Opis taksacyjny', f'Kopia bazy: {folder}')
        return folder

    def kopia_sesji(self):
        """Automatyczny pakiet kopii raz na połączenie (przed pierwszą
        zmianą). False - kopia się nie udała, nie wolno zapisywać."""
        return self.kopia_zrobiona or self.zrob_kopie() is not None

    @staticmethod
    def _rotuj_kopie(kat_kopii):
        """Zostawia ILE_KOPII najnowszych pakietów Edytora (ZIP-y i starsze
        foldery razem) i osobno ILE_KOPII_PIERWOTNYCH kopii pierwotnych. Nazwy
        sortują się chronologicznie, także starsze RRRR-MM-DD_... przed
        nowszymi RR-MM-DD_T_...; kopie innych skryptów nietknięte."""
        try:
            wpisy = sorted(
                d for d in os.listdir(kat_kopii)
                if d.startswith(NAZWA_KOPII + '_')
                and (d.lower().endswith('.zip')
                     or os.path.isdir(os.path.join(kat_kopii, d))))
        except OSError:
            return
        pierwotne = [d for d in wpisy
                     if d.startswith(NAZWA_KOPII_PIERWOTNEJ + '_')]
        zwykle = [d for d in wpisy if d not in pierwotne]
        for d in zwykle[:-ILE_KOPII] + pierwotne[:-ILE_KOPII_PIERWOTNYCH]:
            sc = os.path.join(kat_kopii, d)
            if os.path.isdir(sc):
                shutil.rmtree(sc, ignore_errors=True)
            else:
                try:
                    os.remove(sc)
                except OSError:
                    pass

    def pokaz_puste(self):
        """Pokaż puste wydzielenia na podłączonej bazie i wybranej warstwie
        (import w funkcji - moduł kontroli nie zależy od Edytora)."""
        from . import shp_pokaz_puste_wydz
        wp_sc = shp_pokaz_puste_wydz.uruchom_z_panelu(self)
        if wp_sc:
            self.waypointyGotowe.emit(wp_sc)
        return wp_sc

    def odswiez_bez_opisu(self):
        """Warstwa pamięci z poligonami wydzieleń, których ADR_LES nie ma w
        bazie (w tym usuniętych w Edytorze) - czerwone kreskowanie,
        odświeżana razem ze zgodnością. Warstwa wydzieleń bez zmian."""
        if not self.polaczona() or sip.isdeleted(self.lyr):
            return
        prj = QgsProject.instance()
        nowe = []
        for f in self.lyr.getFeatures():
            adr = _txt(f['ADR_LES'])
            if adr and adr not in self.wydz and f.hasGeometry():
                g = QgsGeometry(f.geometry())
                g.convertToMultiType()
                nowe.append((adr, g))
        lyr = getattr(self, '_lyr_bez_opisu', None)
        zywa = lyr is not None and not sip.isdeleted(lyr) and \
            prj.mapLayer(lyr.id()) is not None
        if not nowe and not zywa:
            return
        if not zywa:
            lyr = QgsVectorLayer(
                f'MultiPolygon?crs={self.lyr.crs().authid()}',
                NAZWA_BEZ_OPISU, 'memory')
            lyr.dataProvider().addAttributes(
                [QgsField('ADR_LES', QVariant.String, '', 25)])
            lyr.updateFields()
            lyr.renderer().setSymbol(QgsFillSymbol.createSimple({
                'color': '230,0,0,60', 'style': 'b_diagonal',
                'outline_color': '230,0,0,255', 'outline_width': '0.8'}))
            prj.addMapLayer(lyr)
            self._lyr_bez_opisu = lyr
        lyr.dataProvider().truncate()
        obiekty = []
        for adr, g in nowe:
            nf = QgsFeature(lyr.fields())
            nf.setGeometry(g)
            nf['ADR_LES'] = adr
            obiekty.append(nf)
        lyr.dataProvider().addFeatures(obiekty)
        lyr.updateExtents()
        lyr.triggerRepaint()

    def _usun_warstwe_bez_opisu(self):
        lyr = getattr(self, '_lyr_bez_opisu', None)
        if lyr is not None and not sip.isdeleted(lyr) and \
                QgsProject.instance().mapLayer(lyr.id()) is not None:
            QgsProject.instance().removeMapLayer(lyr.id())
        self._lyr_bez_opisu = None

    # --------------------------------------------------- podgląd pod PPM

    def _kanwa(self):
        try:
            return self.iface.mapCanvas()
        except AttributeError:
            return None

    def _przelacz_podglad(self, wlaczony):
        kanwa = self._kanwa()
        if kanwa is None:
            return
        if wlaczony:
            kanwa.viewport().installEventFilter(self)
        else:
            kanwa.viewport().removeEventFilter(self)
            self._schowaj_podglad()

    def eventFilter(self, obiekt, event):
        """Przy włączonym podglądzie prawy przycisk mapy należy do podglądu
        (menu kontekstowe mapy wyłączone); lewy - bez zmian."""
        if not self.btn_podglad.isChecked():
            return super().eventFilter(obiekt, event)
        typ = event.type()
        if typ == QEvent.MouseButtonPress and event.button() == Qt.RightButton:
            self._pokaz_podglad(event.pos())
            return True
        if typ == QEvent.MouseButtonRelease and \
                event.button() == Qt.RightButton:
            self._schowaj_podglad()
            return True
        if typ == QEvent.ContextMenu:
            return True
        return super().eventFilter(obiekt, event)

    def _wydzielenie_pod(self, pos):
        """ADR_LES poligonu warstwy wydzieleń pod punktem ekranu."""
        kanwa = self._kanwa()
        if kanwa is None or not self.polaczona() or sip.isdeleted(self.lyr):
            return None
        pt = kanwa.getCoordinateTransform().toMapCoordinates(pos)
        tr = QgsCoordinateTransform(kanwa.mapSettings().destinationCrs(),
                                    self.lyr.crs(), QgsProject.instance())
        try:
            pt = tr.transform(pt)
        except Exception:
            return None
        g = QgsGeometry.fromPointXY(pt)
        zapytanie = QgsFeatureRequest().setFilterRect(
            QgsRectangle(pt.x(), pt.y(), pt.x(), pt.y()))
        for f in self.lyr.getFeatures(zapytanie):
            if f.hasGeometry() and f.geometry().contains(g):
                return _txt(f['ADR_LES'])
        return None

    def _tresc_podgladu(self, adr):
        """HTML okienka podglądu: adres, rodzaj pow., TSL, warstwa główna
        (DRZEW albo ZADRZEW) z gatunkami na udziale + domieszki MJS/PJD
        (PJD na czerwono), pod spodem jeden wiersz na każdą inną warstwę."""
        naglowek = f'<b>{rozbij_adres(adr) or adr}</b>'
        if adr not in self.wydz:
            return naglowek + '<br><i>brak opisu w bazie</i>'
        aint = self.wydz[adr]
        cur = self.baza.cur
        sub = cur.execute('select AREA_TYPE_CD, SITE_TYPE_CD, SUB_AREA, '
                          'SUBAREA_INFO from F_SUBAREA where '
                          'ARODES_INT_NUM = ?', (aint,)).fetchone()
        if sub and sub[2] is not None:
            # powierzchnia w tej samej linii co adres, dosunięta do prawej
            # (tabela na całą szerokość - okienko się nie poszerza)
            pow_ha = f'{float(sub[2]):.2f}'.replace('.', ',')
            naglowek = (
                '<table width="100%" cellspacing="0" cellpadding="0"><tr>'
                f'<td>{naglowek}</td><td align="right">&nbsp;&nbsp;'
                f'<b>{pow_ha} ha</b></td></tr></table>')
        else:
            naglowek += '<br>'
        warstwy = [(_txt(r[0]), r[1], r[2]) for r in cur.execute(
            'select STOREY_CD, DENSITY_CD, STANDDENSITY_INDEX from '
            'F_AROD_STOREY where ARODES_INT_NUM = ? order by '
            'STOREY_RANK_ORDER', (aint,)).fetchall()]
        gatunki = {}
        for g in cur.execute(
                'select STOREY_CD, SPECIES_CD, PART_CD, SPECIES_AGE from '
                'F_STOREY_SPECIES where ARODES_INT_NUM = ? order by '
                'SPECIES_RANK_ORDER', (aint,)).fetchall():
            gatunki.setdefault(_txt(g[0]), []).append(
                (_txt(g[1]), _txt(g[2]), g[3]))
        kody = [w[0] for w in warstwy]
        glowna = 'DRZEW' if 'DRZEW' in kody else \
            'ZADRZEW' if 'ZADRZEW' in kody else None

        linie = []
        if sub:
            linie.append(f'Rodz. pow.: <b>{_txt(sub[0])}</b> &nbsp; '
                         f'TSL: <b>{_txt(sub[1])}</b>')
        tabela = ''
        if glowna is None:
            linie.append('<i>brak warstwy DRZEW / ZADRZEW</i>')
        else:
            w = next(x for x in warstwy if x[0] == glowna)
            linie.append(f'{glowna}: zwarcie <b>{_txt(w[1]) or "-"}</b> '
                         f'&nbsp; zadrz. <b>{_fmt(w[2], 1) or "-"}</b>')
            gat = gatunki.get(glowna, [])
            na_udziale = [g for g in gat if g[1].isdigit()] if \
                glowna == 'DRZEW' else gat
            wiersze = ''.join(
                f'<tr><td>{g[0]}</td><td>{g[1]}</td>'
                f'<td align="right">{_fmt(g[2], 0)}</td></tr>'
                for g in na_udziale[:15])
            if len(na_udziale) > 15:
                wiersze += (f'<tr><td colspan="3">+{len(na_udziale) - 15} '
                            'dalszych</td></tr>')
            domieszki = []
            mjs = sum(1 for g in gat if g[1] == 'MJS')
            pjd = sum(1 for g in gat if g[1] == 'PJD')
            if mjs:
                # 5 najczęstszych gatunków domieszek (bez wieku), liczba
                # wystąpień tylko gdy > 1: "JD (4), ŚW (2), BRZ, LP, MD"
                kody = [g[0] for g in gat if g[1] == 'MJS']
                czestosc = Counter(kody)
                kolejnosc = sorted(czestosc, key=lambda x: (-czestosc[x],
                                                            kody.index(x)))
                lista = ', '.join(f'{x} ({czestosc[x]})' if czestosc[x] > 1
                                  else x for x in kolejnosc[:5])
                if len(kolejnosc) > 5:
                    lista += ', ...'
                domieszki.append(f'<i>+{mjs} inne MJS</i> ({lista})')
            if pjd:
                domieszki.append(f'<i>+{pjd} inne PJD</i>')
            tabela = (
                '<table cellspacing="0" cellpadding="1" style="margin-top:3px">'
                '<tr><th align="left">Kod&nbsp;</th><th align="left">Udział'
                '&nbsp;</th><th align="right">Wiek</th></tr>' + wiersze +
                '</table>')
            if domieszki:  # pod tabelką - długi tekst nie rozciąga kolumn
                tabela += ', '.join(domieszki)

        inne = ''
        for kod, _zw, zd in warstwy:
            if kod == glowna:
                continue
            gat = gatunki.get(kod, [])
            na_udziale = [g for g in gat if g[1].isdigit()] or \
                [g for g in gat if not g[1]]
            pokazane = na_udziale[:4]
            reszta = len(gat) - len(pokazane)
            if kod == 'PRZES':  # przestoje - gatunek z wiekiem
                tekst = ', '.join(f'{g[0]} {_fmt(g[2], 0)}'.strip()
                                  for g in pokazane)
            else:
                tekst = ', '.join(g[0] for g in pokazane)
            if reszta > 0:
                tekst += f' <i>+ {reszta} inne</i>'
            inne += (f'<tr><td><b>{kod}</b>&nbsp;</td>'
                     f'<td>{_fmt(zd, 1)}&nbsp;</td><td>{tekst}</td></tr>')
        if inne:
            inne = ('<table cellspacing="0" cellpadding="1" '
                    'style="margin-top:4px">' + inne + '</table>')
        return naglowek + '<br>'.join(linie) + tabela + inne + \
            _info_podgladu(sub)

    def _pokaz_podglad(self, pos):
        adr = self._wydzielenie_pod(pos)
        if adr is None:
            return
        try:
            tresc = self._tresc_podgladu(adr)
        except Exception as e:
            tresc = f'<b>{adr}</b><br><i>błąd odczytu: {e}</i>'
        if self._podglad is None or sip.isdeleted(self._podglad):
            self._podglad = QLabel(None, Qt.ToolTip)
            self._podglad.setTextFormat(Qt.RichText)
            self._podglad.setMargin(6)
            self._podglad.setStyleSheet(
                'QLabel { background: #fffdf0; color: #1a1a1a; '
                'border: 1px solid #8a8a8a; }')
        self._podglad.setText(tresc)
        self._podglad.adjustSize()
        punkt = QCursor.pos() + QPoint(18, 12)
        ekran = QApplication.desktop().availableGeometry(punkt)
        punkt.setX(min(punkt.x(), ekran.right() - self._podglad.width()))
        punkt.setY(min(punkt.y(), ekran.bottom() - self._podglad.height()))
        self._podglad.move(punkt)
        self._podglad.show()

    def _schowaj_podglad(self):
        if self._podglad is not None and not sip.isdeleted(self._podglad):
            self._podglad.hide()

    def _karta_otwarta(self):
        return (self.karta is not None and not sip.isdeleted(self.karta)
                and self.karta.isVisible())

    def rozlacz(self, wymus=False):
        """False, gdy użytkownik anulował zamknięcie karty z niezapisanymi
        zmianami. wymus=True porzuca zmiany (np. usunięta warstwa)."""
        if self._karta_otwarta():
            if wymus:
                self.karta.porzuc_zmiany()
            if not self.karta.close():
                return False
        self.karta = None
        if self._lista_otwarta():
            self.lista.close()
        self.lista = None
        self._timer_zgodnosci.stop()
        if self.lyr is not None and not sip.isdeleted(self.lyr):
            try:
                self.lyr.selectionChanged.disconnect(self._zaznaczenie)
            except (TypeError, RuntimeError):
                pass
            for sygnal in self._sygnaly_warstwy():
                try:
                    sygnal.disconnect(self._zmiana_warstwy)
                except (TypeError, RuntimeError):
                    pass
        self._usun_warstwe_bez_opisu()
        if self.btn_podglad.isChecked():
            self.btn_podglad.setChecked(False)
        if self.baza is not None:
            self.baza.zamknij()
        if self.baza_sc:
            zwolnij_baze(self.baza_sc)
        self.lyr = None
        self._oddz = None
        self._ls = None
        self.baza = None
        self.baza_sc = ''
        self.tylko_odczyt = False
        self.slowniki = {}
        self.wydz = {}
        self._szczegoly = ''
        self._liczniki = []
        self._odswiez()
        self._wczytaj_warstwy()
        return True

    def _usuwana_warstwa(self, layer_id):
        if self.lyr is not None and not sip.isdeleted(self.lyr) \
                and self.lyr.id() == layer_id:
            self.rozlacz(wymus=True)
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny', 'Warstwa wydzieleń została usunięta - '
                'baza rozłączona (niezapisane zmiany porzucone).')

    # ------------------------------------------------------------ karta

    def _zaznaczenie(self, *_args):
        if not self.polaczona():
            return
        if self._karta_otwarta():
            self.karta.zmiana_zaznaczenia()
        elif len(self.lyr.selectedFeatureIds()) == 1:
            self.pokaz_karte()

    def pokaz_karte(self):
        if not self.polaczona():
            return
        if self._karta_otwarta():
            self.karta.raise_()
            self.karta.activateWindow()
            return
        self.karta = OknoOpisu(self)
        self.karta.show()

    # ---------------------------------------------------- lista wydzieleń

    def _lista_otwarta(self):
        return self.lista is not None and not sip.isdeleted(self.lista)

    def pokaz_liste(self):
        if not self.polaczona():
            return
        if self._lista_otwarta():
            self.lista.odswiez()
        else:
            self.lista = opis_lista.ListaWydzielen(self)
        self.lista.show()
        self.lista.raise_()
        self.lista.activateWindow()

    def odswiez_liste(self):
        """Po usunięciu/zapisie na karcie - lista pokazuje stan bazy."""
        if self._lista_otwarta():
            self.lista.odswiez()

    def tablice_kontroli(self):
        """Tablice do kontroli pierśnicy/wysokości (ow.kontrola_tablicowa);
        None - brak tablicy, kontrola pominięta."""
        if not self.tablica_bonit and not self.tablica_piersnic:
            return None
        return {'BHD': self.tablica_piersnic, 'HEIGHT': self.tablica_bonit,
                'grupy': self.grupy_bonit}

    def uwagi_wydzielen(self):
        """{ARODES_INT_NUM: (błędy, ostrzeżenia)} wg reguł karty, dla całej
        bazy naraz. Bez rekordu F_SUBAREA karta nie ma czego sprawdzać -
        takich wydzieleń nie ma w wyniku."""
        def po_aint(sql):
            cur = self.baza.cur
            cur.execute(sql)
            kol = [d[0] for d in cur.description]
            wyn = {}
            for w in cur.fetchall():
                r = dict(zip(kol, w))
                wyn.setdefault(r['ARODES_INT_NUM'], []).append(r)
            return wyn

        tablice = self.tablice_kontroli()
        try:
            warstwy = po_aint('select * from F_AROD_STOREY '
                              'order by STOREY_RANK_ORDER')
            gatunki = po_aint('select * from F_STOREY_SPECIES '
                              'order by SPECIES_RANK_ORDER')
            pnsw = po_aint('select * from F_AROD_SPEC_AREA')
            pnsw_gat = po_aint('select * from F_SPECIES_SPAREA')
            wyn = {}
            for s in self.baza.cur.execute(
                    'select ARODES_INT_NUM, AREA_TYPE_CD, SUB_AREA '
                    'from F_SUBAREA').fetchall():
                a = s[0]
                model = _model_warstw(warstwy.get(a, []), gatunki.get(a, []))
                wyn[a] = _liczby_uwag(
                    ow.waliduj(model, _txt(s[1]), tablice),
                    opn.waliduj(opn.model(pnsw.get(a, []), pnsw_gat.get(a, [])),
                                _float(s[2]) or 0.0),
                    model)
            return wyn
        except Exception as e:
            self.iface.messageBar().pushWarning(
                'Opis taksacyjny',
                f'Nie udało się policzyć błędów na liście wydzieleń: {e}')
            return {}

    def poligony_adresow(self):
        """{ADR_LES: [fid, ...]} poligonów warstwy (z buforem edycji)."""
        wyn = {}
        if self.lyr is None or sip.isdeleted(self.lyr):
            return wyn
        zapytanie = QgsFeatureRequest().setFlags(
            QgsFeatureRequest.NoGeometry).setSubsetOfAttributes(
                ['ADR_LES'], self.lyr.fields())
        for f in self.lyr.getFeatures(zapytanie):
            adr = _txt(f['ADR_LES'])
            if adr:
                wyn.setdefault(adr, []).append(f.id())
        return wyn

    def pokaz_wydzielenie(self, adr):
        """Wydzielenie z listy na karcie i na mapie. Jeden poligon -
        zaznaczenie (kartę ustawia sygnał zaznaczenia, jak przy klikaniu na
        mapie); bez poligonu albo z kilkoma - wprost z bazy."""
        if not self.polaczona():
            return
        fidy = self.poligony_adresow().get(adr.strip(), [])
        self.pokaz_karte()
        if fidy:
            kanwa = self._kanwa()
            if kanwa is not None:
                kanwa.zoomToFeatureIds(self.lyr, fidy)
                kanwa.refresh()
        if len(fidy) == 1:
            if self.lyr.selectedFeatureIds() == fidy:
                self.karta.wczytaj_adres(adr)
            else:
                self.lyr.selectByIds(fidy)
        else:
            if fidy:
                self.lyr.selectByIds(fidy)
            else:
                self.lyr.removeSelection()
            self.karta.wczytaj_adres(adr)

    # ------------------------------------------------- klepanie z raportu

    def wczytaj_raport_klepania(self):
        """Raport kart do klepania -> plik postępu obok raportu -> Nawigator
        (ustawiony na warstwę Edytora)."""
        if not self.polaczona():
            return
        sc = QFileDialog.getOpenFileName(
            self, 'Wskaż raport kart do klepania',
            katalog_startowy(self.baza_sc), 'Raport kart (*.xlsx)')[0]
        if not sc:
            return
        try:
            karty = klepanie.czytaj_raport(sc)
        except Exception as e:
            QMessageBox.warning(self, 'Raport do klepania',
                                f'Nie udało się wczytać raportu:\n{e}')
            return
        karty, bez_adresu = klepanie.dopasuj_adresy(
            karty, self.poligony_adresow())
        if not karty:
            QMessageBox.warning(
                self, 'Raport do klepania',
                'W raporcie nie ma kart z adresem wydzielenia warstwy '
                f'{self.lyr.name()}.')
            return
        w_bazie = {_txt(a) for a in self.wydz}
        poza = [k for k in karty if _txt(k['adr']) not in w_bazie]
        if len(poza) == len(karty):
            QMessageBox.warning(
                self, 'Raport do klepania',
                'Żadne wydzielenie z raportu nie ma opisu w podłączonej '
                f'bazie {os.path.basename(self.baza_sc)} - raport z innej '
                'bazy?')
            return
        sciezka = klepanie.sciezka_postepu(sc)
        stare = []
        if os.path.isfile(sciezka):
            try:
                stare = waypointy.wczytaj(sciezka)
            except Exception:
                stare = []
        wiersze = klepanie.wiersze_waypointow(karty, stare)
        try:
            waypointy.zapisz(sciezka, wiersze, szereguj=False)
        except Exception as e:
            QMessageBox.warning(self, 'Raport do klepania',
                                f'Nie udało się zapisać pliku postępu:\n{e}')
            return
        self.listaDoNawigatora.emit(sciezka, self.lyr)
        zrobione = sum(1 for w in wiersze
                       if w['status'] == klepanie.STATUS_ZROBIONE)
        tekst = (f'Karty do klepania: {len(wiersze)} (wklepane: {zrobione}). '
                 'Alt+Enter - zapisz i następna, Alt+Backspace - zapisz i '
                 'poprzednia.')
        if bez_adresu:
            tekst += (f' Pominięto {len(bez_adresu)} kart bez adresu na '
                      'warstwie: ' +
                      ', '.join(k['nr'] for k in bez_adresu[:10]) +
                      (' ...' if len(bez_adresu) > 10 else ''))
        if poza:
            tekst += (f' {len(poza)} wydz. bez opisu w bazie: ' +
                      ', '.join(k['nr'] for k in poza[:10]) +
                      (' ...' if len(poza) > 10 else ''))
        self.iface.messageBar().pushMessage(
            'Edytor opisu', tekst,
            Qgis.Warning if bez_adresu or poza else Qgis.Info, 10)

    def pokaz_do_klepania(self, adr, nr=''):
        """Nawigator (klepanie): wydzielenie karty w karcie opisu, przed
        zaznaczeniem poligonu; nr - numer karty pomiarowej (pasek adresu).
        False - karta została przy niezapisanych zmianach."""
        if not self.polaczona():
            return True
        self.pokaz_karte()
        if not self._karta_otwarta():
            return True
        ok = self.karta.wczytaj_adres(_txt(adr))
        if ok:
            self.karta.ustaw_karte_klepania(nr, adr)
        return ok

    def nowe_wydzielenie(self):
        """Karta nowego wydzielenia (zapis po "Zapisz" w karcie)."""
        if not self.polaczona() or self.tylko_odczyt:
            return
        if not self._karta_otwarta():
            QMessageBox.information(
                self, 'Dodaj nowe wydzielenie',
                'Zaznacz na warstwie poligon nowego wydzielenia - otworzy '
                'się karta, potem kliknij ponownie.')
            return
        self.karta.raise_()
        self.karta.activateWindow()
        self.karta.nowe_wydzielenie()

    def warstwa_ls(self):
        """Warstwa użytków z TOC (nazwa zaczyna się od LS, pole LANDID; przy
        kilku - wybór, pamiętany do rozłączenia) albo None."""
        prj = QgsProject.instance()
        if self._ls is not None and not sip.isdeleted(self._ls) and \
                prj.mapLayer(self._ls.id()) is not None:
            return self._ls
        from .funkcje import wybierz_warstwe_z_kandydatow
        kandydaci = [x for x in prj.mapLayers().values()
                     if isinstance(x, QgsVectorLayer)
                     and x.geometryType() == QgsWkbTypes.PolygonGeometry
                     and x.name()[:2].upper() == 'LS'
                     and x.fields().lookupField('LANDID') >= 0]
        self._ls = wybierz_warstwe_z_kandydatow(self.iface, kandydaci, 'LS')
        return self._ls

    def warstwa_oddz(self):
        """Warstwa oddziałów z TOC (nazwa zaczyna się od ODDZ; przy kilku -
        wybór, pamiętany do rozłączenia) albo None."""
        prj = QgsProject.instance()
        if self._oddz is not None and not sip.isdeleted(self._oddz) and                 prj.mapLayer(self._oddz.id()) is not None:
            return self._oddz
        from .funkcje import wybierz_warstwe_z_kandydatow
        kandydaci = [x for x in prj.mapLayers().values()
                     if isinstance(x, QgsVectorLayer)
                     and x.geometryType() == QgsWkbTypes.PolygonGeometry
                     and x.name()[:4].upper() == 'ODDZ' and x is not self.lyr]
        self._oddz = wybierz_warstwe_z_kandydatow(self.iface, kandydaci,
                                                  'ODDZ')
        return self._oddz

    def _pokaz_szczegoly(self):
        """Przeliczenie zgodności (i warstwy "WYDZ bez opisu") na żądanie."""
        self.przelicz_zgodnosc()
        if not self._szczegoly:
            QMessageBox.information(self, 'Zgodność warstwy z bazą',
                                    'Warstwa i baza są zgodne.')
            return
        podsum, _, szczegoly = self._szczegoly.partition('\n\n')
        okno_zgodnosci(self, podsum, szczegoly, False)

    # ------------------------------------------------------- zamknięcie

    def closeEvent(self, event):
        """Zamknięcie panelu = rozłączenie bazy (i zamknięcie karty)."""
        if self.polaczona() and not self.rozlacz():
            event.ignore()
            return
        event.accept()

    def zadokuj(self):
        """Dołożenie na dół lewej kolumny paneli - bez dzielenia/wyciągania
        innych paneli (Layers, Browser, ich zakładek). Wołane raz, przy
        starcie wtyczki (panel ukryty) - dzięki temu QGIS odtwarza panel w
        zapamiętanym miejscu i nie zostawia pustego miejsca w układzie."""
        self.iface.mainWindow().addDockWidget(Qt.LeftDockWidgetArea, self)
        self.hide()

    def pokaz(self):
        """Pokazanie panelu z menu: zadokowany panel jest za każdym razem
        wkładany na nowo na dół lewej kolumny (nie trafi w martwe miejsce
        odtworzonego układu), pływający zostaje tam, gdzie jest. Wysokość
        tylko taka, jakiej potrzebuje zawartość."""
        okno = self.iface.mainWindow()
        if not self.isFloating():
            okno.removeDockWidget(self)
            okno.addDockWidget(Qt.LeftDockWidgetArea, self)
        self.show()
        self.raise_()
        self._ustaw_aktywna_warstwe()
        QTimer.singleShot(0, self._dopasuj_wysokosc)

    def _ustaw_aktywna_warstwe(self):
        """Warstwa wydzieleń Edytora (podłączona albo wybrana na liście)
        aktywna w QGIS. Tylko przy otwarciu z menu, wyborze na liście
        i połączeniu - samo pokazanie panelu (przełączanie zakładek paneli)
        nie może zabierać aktywnej warstwy."""
        lyr = self.lyr
        if lyr is None:
            i = self.combo.currentIndex()
            lyr = self._warstwy[i] if 0 <= i < len(self._warstwy) else None
        if lyr is not None and not sip.isdeleted(lyr):
            self.iface.setActiveLayer(lyr)

    def _dopasuj_wysokosc(self):
        if sip.isdeleted(self) or self.isFloating() or not self.isVisible():
            return
        h = self.widget().sizeHint().height() + 30
        self.iface.mainWindow().resizeDocks([self], [h], Qt.Vertical)

    def sprzataj(self):
        """Przy wyładowaniu wtyczki."""
        self.rozlacz(wymus=True)
        try:
            QgsProject.instance().layerWillBeRemoved.disconnect(
                self._usuwana_warstwa)
        except (TypeError, RuntimeError):
            pass
