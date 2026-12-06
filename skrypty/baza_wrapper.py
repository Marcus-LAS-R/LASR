import os
import glob
import platform
import pyodbc
import sqlite3
from PyQt5.QtWidgets import QFileDialog
from PyQt5.QtCore import QVariant
from qgis.core import Qgis, QgsMessageLog
from .kopie_zip import spakuj
from .znacznik_czasu import znacznik
from .funkcje import bazy_przy, katalog_startowy
from shutil import copyfile
from collections import Counter


# ---------------------------------------------------------------------------
# Blokada baz podłączonych do Edytora opisu taksacyjnego (opis_taksacyjny.
# PanelOpisu). Dopóki panel trzyma połączenie, ŻADEN inny skrypt wtyczki nie
# może otworzyć tej bazy (ani do zapisu, ani do odczytu) - równoległe
# połączenia do jednego .mdb grożą uszkodzeniem bazy. Sprawdzane we
# wszystkich wejściach: Baza.polacz, Baza.usun_kwerendy (DAO) i
# aktualizacja_upul.core.db.connect.
# ---------------------------------------------------------------------------
_BAZY_ZAJETE = set()


def tekst_arkusza(arkusz):
    """Arkusz w kluczu działki: brak (NULL, pusty tekst) to ''."""
    return '' if arkusz is None else str(arkusz).strip()


class BazaZajetaError(Exception):
    pass


def _klucz_bazy(sc):
    return os.path.normcase(os.path.abspath(str(sc)))


def zajmij_baze(sc):
    _BAZY_ZAJETE.add(_klucz_bazy(sc))


def zwolnij_baze(sc):
    _BAZY_ZAJETE.discard(_klucz_bazy(sc))


# kwerendy TPU, których nie usuwamy (Usuń kwerendy, Podmień kwerendy)
KWERENDY_CHRONIONE = frozenset({
    'VIEW_AROD_GOAL_RULE_SPECIES',
    'VIEW_AROD_LAND_USE',
    'VIEW_AROD_LAND_USE_LS',
    'VIEW_AROD_LAND_USE_NLS',
    'VIEW_AROD_STOREY_RULE_SPECIES',
    'VIEW_GAT_PAN',
    'VIEW_PREB_FL',
})


def baza_zajeta(sc):
    """Czy baza (dowolny zapis ścieżki tego samego pliku) jest podłączona do
    Edytora opisu taksacyjnego."""
    if not sc or not _BAZY_ZAJETE:
        return False
    if _klucz_bazy(sc) in _BAZY_ZAJETE:
        return True
    for zajeta in _BAZY_ZAJETE:
        try:
            if os.path.samefile(zajeta, sc):
                return True
        except OSError:
            continue
    return False


def komunikat_bazy_zajetej(sc):
    return (
        f'Baza:\n{sc}\n\njest podłączona do EDYTORA OPISU TAKSACYJNEGO.\n\n'
        'Zamknij panel "Edytor opisu taksacyjnego" (albo kliknij w nim '
        '"Rozłącz") i dopiero wtedy uruchom skrypt ponownie.\n\n'
        'Skrypt został PRZERWANY - w bazie nic nie zostało zmienione.')


def pokaz_blokade_bazy(sc):
    from PyQt5.QtWidgets import QApplication
    from .przyciski import QMessageBox
    QgsMessageLog.logMessage(
        f'Zablokowano połączenie z bazą podłączoną do Edytora opisu: {sc}',
        'Las-R', Qgis.Critical)
    QMessageBox.critical(
        QApplication.activeWindow(), 'Baza zajęta przez Edytor opisu',
        komunikat_bazy_zajetej(sc))


def znajdz_baze_do_wydz(iface, wydzlyr=False, poz=2, wskaz=False):
    """Baza taksatora dla warstwy (domyślnie aktywnej). Szuka jej najpierw
    na poziomie typowym dla warstwy (ODDZ albo poz=1: katalog wyżej,
    inaczej dwa wyżej), a potem kolejno w katalogu warstwy, poziom wyżej i
    dwa poziomy wyżej (funkcje.bazy_przy) - np. <obiekt>/SHP/WYDZ.shp
    z bazą w <obiekt>. Jedna baza - zwracana bez pytania; kilka albo żadnej
    - okno wyboru otwarte w katalogu, w którym są bazy (albo przy
    warstwie). wskaz=True - zawsze pyta."""
    if wydzlyr is not False:
        wydz = wydzlyr
    else:
        wydz = iface.activeLayer()

    bTemp = []
    kat = ""
    poziom = os.path.join("..", "..")
    rozsz = "*.mdb" if platform.system()[:3] == "Win" else "*.sqlite"

    if wydz is not None:
        try:
            wydz_sc = wydz.dataProvider().dataSourceUri().split("|")[0]
        except Exception:
            wydz_sc = ""
        kat = os.path.dirname(wydz_sc)

        if wydz.name() == "ODDZ" or poz == 1:
            poziom = ".."

    if kat:
        bTemp = glob.glob(os.path.join(kat, poziom, rozsz))
        if len(bTemp) != 1:
            bTemp = bazy_przy(kat, (rozsz,))
    kat_start = os.path.dirname(bTemp[0]) if bTemp else         katalog_startowy(kat, iface=iface)

    # ma byc wskazana baza przez uzytkownika - pytamy zawsze, a dialog
    # otwieramy przy bazach warstwy, a nie tam, gdzie po raz ostatni byla
    # otwierana jakakolwiek baza w tej sesji QGIS-a (natywny dialog Windows
    # z pustym katalogiem startowym sam wraca do ostatnio uzywanego
    # folderu, co wyglada jak "zapamietywanie" pierwotnej bazy)
    if wskaz or len(bTemp) != 1:
        bTemp = [
            QFileDialog().getOpenFileName(
                iface.mainWindow(),
                "Wskaż bazę Taksatora",
                kat_start,
                "Access MDB (*.mdb);;SQLite (*.sqlite)",
            )[0]
        ]

    if len(bTemp) == 1 and bTemp[0] != "":
        baza = Baza(bTemp[0])
        if baza.polacz():
            baza.zamknij()
            return os.path.abspath(bTemp[0])

    iface.messageBar().pushMessage(
        "Baza", "Nie udało się pobrać danych z bazy", Qgis.Critical, 10
    )
    return False


class Baza(object):
    def __init__(self, b, pomin_blokade=False):
        # otworz podana baze danych
        self.con = False
        self.cur = False
        self.ok = False
        self.baza = b  # sciezka do bazy, bez normalizacji sciezki...
        # tylko Edytor opisu taksacyjnego (właściciel blokady) - patrz
        # baza_zajeta()
        self.pomin_blokade = pomin_blokade
        self._blokada_zgloszona = False

        self.czas = znacznik()

        # sprawdź czy baza jest poprawna i mozna sie do niej podlaczyc
        # self.polacz(b)

    def polacz(self):
        """Metoda sprawdzajaca i laczaca sie z bazą"""

        # jezeli juz jestesmy polaczeni, nic ni rob
        if self.con and self.cur:
            return True

        if self._zablokowana():
            return False

        if self.baza[-3:] == "mdb":
            MDB = self.baza
            DRV = "{Microsoft Access Driver (*.mdb, *.accdb)}"
            PWD = "pw"
            # polacz
            self.con = pyodbc.connect("DRIVER={};DBQ={};PWD={}".format(DRV, MDB, PWD))
            self.cur = self.con.cursor()
            self.ok = True
            return True

        elif self.baza[-6:] == "sqlite":
            self.con = sqlite3.connect(self.baza)
            self.cur = self.con.cursor()
            self.ok = True
            return True

        return False

    def _zablokowana(self):
        """Baza podłączona do Edytora opisu - komunikat (raz na obiekt) i
        odmowa połączenia."""
        if self.pomin_blokade or not baza_zajeta(self.baza):
            return False
        if not self._blokada_zgloszona:
            self._blokada_zgloszona = True
            pokaz_blokade_bazy(self.baza)
        return True

    def zamknij(self):
        try:
            self.cur.close()
            self.con.close()
            self.con = False
            self.cur = False
        except Exception:
            pass

    def wpisz(self, sql):
        """Metoda dopisuje do bazy podanego sql"""
        try:
            self.cur.execute(sql)
            self.con.commit()
        except Exception:
            return False
        return True

    def wpisz_tab(self, tab):
        """Metoda dopisuje do bazy podaną tabele, uprzednio ja rozpakowujac"""
        try:
            self.cur.execute(*tab)
            self.con.commit()
        except:  # nopep8
            return False
        return True

    def pobierz(self, sql):
        """Metoda pobiera z bazy podanego sql"""
        try:
            return self.cur.execute(sql).fetchall()
        except:  # nopep8
            return False

    def usun_obreby_bez_dzialek(self):
        """Usuwa z F_COMMUNITY obręby bez żadnej działki w F_PARCEL (po
        kasowaniu działek). Klucz pełny: COUNTY+DISTRICT+MUNICIPALITY+
        COMMUNITY - same gmina+obręb powtarzają się w różnych powiatach.
        Zwraca (usunięte, błędy) - listy kluczy 'CC.DD.MMM.OOOO'."""
        kolumny = 'COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD'

        def klucz(w):
            return tuple('' if x is None else str(x).strip() for x in w)

        dzialki = {klucz(w) for w in
                   (self.pobierz(f'select {kolumny} from F_PARCEL;') or [])}
        usuniete, bledy = [], []
        for w in self.pobierz(f'select {kolumny} from F_COMMUNITY;') or []:
            k = klucz(w)
            if k in dzialki:
                continue
            ok = self.wpisz_tab((
                'delete * from F_COMMUNITY where COUNTY_CD = ? and '
                'DISTRICT_CD = ? and MUNICIPALITY_CD = ? and COMMUNITY_CD = ?',
                tuple(w)))
            (usuniete if ok else bledy).append('.'.join(k))
        return usuniete, bledy

    def utworz_kopie(self, wpis="", debug=False):
        """Metoda tworzy kopie bezpieczenstwa bazy (ZIP ze znacznikiem czasu
        oraz ew. podanym wpisem) w folderze Kopie_manipulacyjne, w katalogu
        z podana baza - folder jest tworzony, jesli jeszcze nie istnieje.
        debug - zwykla kopia, na ktora przelacza sie obiekt."""
        katalog, plik = os.path.split(self.baza)
        kat_kopii = os.path.join(katalog, 'Kopie_manipulacyjne')
        if not os.path.isdir(kat_kopii):
            os.mkdir(kat_kopii)

        if self.baza[-3:].upper() == "MDB":
            plikn = plik[:-4] + "_" + wpis + "_" + self.czas + ".mdb"
        else:
            plikn = plik[:-7] + "_" + wpis + "_" + self.czas + ".sqlite"

        if debug:
            copyfile(self.baza, os.path.join(kat_kopii, plikn))
            self.baza = os.path.join(kat_kopii, plikn)
        else:
            spakuj(os.path.join(kat_kopii, os.path.splitext(plikn)[0] + '.zip'),
                   [(self.baza, plikn)])

        self.zamknij()
        self.polacz()

    def isNone(self, a):
        if a in [
            None,
            "NULL",
            "",
        ]:
            return ""
        elif isinstance(a, QVariant):
            if a.isNull():
                return ""
            else:
                return str(a)
        else:
            return a

    def uzytki(self):
        # kwer1
        sql = """
        SELECT
                  F_PARCEL.COUNTY_CD
                , F_PARCEL.DISTRICT_CD
                , F_PARCEL.MUNICIPALITY_CD
                , F_PARCEL.COMMUNITY_CD
                , F_PARCEL.REG_SHEET_NR2
                , F_PARCEL.PARCEL_NR
                , F_PARCEL.PARCEL_INT_NUM
                , F_PARCEL.PARCEL_AREA
                , F_PARCEL_LAND_USE.SHAPE_NR
                , F_PARCEL_LAND_USE.AREA_USE_CD
        """
        if self.baza[-6:] == "sqlite":
            sql += """, UPPER(F_PARCEL_LAND_USE.SOIL_QUALITY_CD) """
        else:
            sql += """, UCASE(F_PARCEL_LAND_USE.SOIL_QUALITY_CD) """

        sql += """
                , F_PARCEL_LAND_USE.LAND_USE_AREA
        """
        if self.baza[-6:] == "sqlite":
            sql += """
                , F_PARCEL.COUNTY_CD ||
                F_PARCEL.DISTRICT_CD ||
                F_PARCEL.MUNICIPALITY_CD ||
                F_PARCEL.COMMUNITY_CD ||
                '.' || coalesce(F_PARCEL.REG_SHEET_NR2, '') ||
                CASE WHEN
                coalesce(F_PARCEL.REG_SHEET_NR2, '')  = ''
                then ''
                ELSE '.'
                END  ||
                F_PARCEL.PARCEL_NR AS Wyr1 """
        else:
            sql += """
            , [COUNTY_CD] &
            [DISTRICT_CD] &
            [MUNICIPALITY_CD] &
            [COMMUNITY_CD] & \'.\' &
            [REG_SHEET_NR2] &
            IIF (ISNULL(F_PARCEL.REG_SHEET_NR2),\'\', \'.\') &
            [PARCEL_NR] AS Wyr1"""

        sql += """
        FROM
                  F_PARCEL
                  INNER JOIN
                    F_PARCEL_LAND_USE
                  ON
                    F_PARCEL.PARCEL_INT_NUM = F_PARCEL_LAND_USE.PARCEL_INT_NUM
        ;
        """
        return self.cur.execute(sql).fetchall()

    def dzialki_bez_uzytkow(self):
        """Działki z F_PARCEL bez żadnego wpisu w F_PARCEL_LAND_USE - w bazie
        jest tylko pole ewidencyjne, brak powierzchni klasoużytków (np.
        GML bez EGB_Klasouzytek, Krempachy 5805). uzytki() łączy tabele
        INNER JOIN, więc takie działki wyglądały jak "brak w bazie".
        Zwraca {PARCELID: PARCEL_AREA}, PARCELID jak Wyr1 w uzytki()."""
        sql = """
        SELECT COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD,
               REG_SHEET_NR2, PARCEL_NR, PARCEL_AREA
        FROM F_PARCEL
        WHERE PARCEL_INT_NUM NOT IN
            (SELECT PARCEL_INT_NUM FROM F_PARCEL_LAND_USE
             WHERE PARCEL_INT_NUM IS NOT NULL)
        """
        wynik = {}
        for c, d, m, o, ark, nr, pole in self.cur.execute(sql).fetchall():
            ark = (ark or '').strip() if isinstance(ark, str) else (ark or '')
            pid = '%s%s%s%s.%s%s' % (c, d, m, o,
                                     str(ark) + '.' if ark else '', nr)
            wynik[pid] = pole
        return wynik

    def wlasnosci(self):
        # kwer2
        sql = """
        SELECT
                  F_PARCEL_LAND_USE.PARCEL_INT_NUM
                , V_ADDRESS.name_1
                , V_ADDRESS.addr_grp_fl
                , F_PARCEL.COUNTY_CD
                , F_PARCEL.DISTRICT_CD
                , F_PARCEL.MUNICIPALITY_CD
                , F_PARCEL.COMMUNITY_CD
                , F_PARCEL.REG_SHEET_NR2
                , F_PARCEL.PARCEL_NR
        FROM
                  F_PARCEL
                  INNER JOIN
                    ((V_ADDRESS
                    INNER JOIN
                        V_PARCEL_PARTICIPATION
                    ON
                        V_ADDRESS.ADDR_NR = V_PARCEL_PARTICIPATION.addr_nr)
                    INNER JOIN
                        F_PARCEL_LAND_USE
                    ON
                        V_PARCEL_PARTICIPATION.parcel_int_num =
                        F_PARCEL_LAND_USE.PARCEL_INT_NUM)
                  ON
                    (
                        V_PARCEL_PARTICIPATION.parcel_int_num =
                        F_PARCEL.PARCEL_INT_NUM
                    )
                    AND
                    (
                        F_PARCEL.PARCEL_INT_NUM =
                        F_PARCEL_LAND_USE.PARCEL_INT_NUM
                    )
        GROUP BY
                  F_PARCEL_LAND_USE.PARCEL_INT_NUM
                , V_ADDRESS.name_1
                , V_ADDRESS.addr_grp_fl
                , F_PARCEL_LAND_USE.AREA_USE_CD
                , F_PARCEL.COUNTY_CD
                , F_PARCEL.DISTRICT_CD
                , F_PARCEL.MUNICIPALITY_CD
                , F_PARCEL.COMMUNITY_CD
                , F_PARCEL.REG_SHEET_NR2
                , F_PARCEL.PARCEL_NR
                ;
        """
        return self.cur.execute(sql).fetchall()

    def dopisane_fo(self):
        """Metoda sprawdza czy w bazie są wpisane jakiekolwiek formy ochrony,
        jeżeli tak, zwraca True"""

        sql = "select count(*) from F_SET;"
        ile_wydz = self.cur.execute(sql).fetchall()

        sql = "select count(*) from F_LAND_PROTECT;"
        ile_obsz = self.cur.execute(sql).fetchall()

        if ile_wydz[0][0] == 0 and ile_obsz[0][0] == 0:
            return False
        return True

    def wyczysc_fo(self):
        """Czyści wcześniej dopisane formy ochrony przyrody (tabele F_SET
        i F_LAND_PROTECT), przed ponownym dopisaniem danych od zera"""
        self.cur.execute("DELETE FROM F_SET;")
        self.cur.execute("DELETE FROM F_LAND_PROTECT;")
        self.con.commit()

    def pobierz_sl_fo(self):
        """Metoda pobiera słownik form ochrony z bazy i zwraca je w postaci
        słownika typ formy: id"""

        sql = """select
                    PROTEC_AREA_CD,
                    PROTEC_AREA_NR
                from
                    F_PROT_AREA_DIC
                ;
                """
        pob = self.cur.execute(sql).fetchall()
        if len(pob) > 0:
            return {x[0]: x[1] for x in pob}
        return False

    def pobierz_klucze_dzialek(self):
        """Zwraca listę krotek (COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD,
        COMMUNITY_CD, PARCEL_NR) do kontroli duplikatów działek przed
        łączeniem, albo False przy błędzie/pustej tabeli."""
        sql = ('select COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD, '
               'PARCEL_NR from F_PARCEL;')
        dz = self.pobierz(sql)
        if dz is False or len(dz) == 0:
            return False
        return [tuple(x) for x in dz]

    def pobierz_klucze_dzialek_z_arkuszem(self):
        """Pełny klucz działki: (COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD,
        COMMUNITY_CD, arkusz, PARCEL_NR). Ten sam numer na innym arkuszu to
        inna działka. Arkusz z REG_SHEET_NR2 (jak w LANDID), pusty = ''.
        False przy błędzie/pustej tabeli."""
        sql = ('select COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD, '
               'REG_SHEET_NR2, PARCEL_NR from F_PARCEL;')
        dz = self.pobierz(sql)
        if dz is False or len(dz) == 0:
            return False
        return [(x[0], x[1], x[2], x[3], tekst_arkusza(x[4]), x[5]) for x in dz]

    def pobierz_obreby(self):
        """Zwraca listę krotek (COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD,
        COMMUNITY_CD, COMMUNITY_NAME) z F_COMMUNITY - do wypełnienia listy
        wyboru obrębów przed łączeniem baz TPU. False przy błędzie/pustej
        tabeli."""
        sql = ('select COUNTY_CD, DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD, '
               'COMMUNITY_NAME from F_COMMUNITY order by COUNTY_CD, '
               'DISTRICT_CD, MUNICIPALITY_CD, COMMUNITY_CD;')
        ob = self.pobierz(sql)
        if ob is False or len(ob) == 0:
            return False
        return [tuple(x) for x in ob]

    def pobierz_wydzielenia(self):
        """Metoda pobiera z bazy wsystkie wpisane wydzielenia wraz z
        odpowiadającymi im arodes_int_num'ami i zwraca je w postaci slownika"""

        sql = """select
                    ADRESS_FOREST,
                    ARODES_INT_NUM
                from
                    F_ARODES
                where
                    ARODES_TYP_CD = 'WYDZIEL'
                ;
                """
        wydz = self.cur.execute(sql).fetchall()
        if len(wydz) > 0:
            return {x[0]: x[1] for x in wydz}
        return False

    def kolumny_tabeli(self, tabela):
        """Zwraca zbiór nazw kolumn realnie istniejących w podanej tabeli
        tej bazy (do porównywania struktury między starą a nową bazą przy
        aktualizacji struktury), albo False przy błędzie."""
        try:
            self.cur.execute('SELECT * FROM ' + tabela + ' WHERE 1=0')
            return {kol[0] for kol in self.cur.description}
        except Exception:
            return False

    def pobierz_do_mapy(self):
        """Metoda pobiera z bazy tabele na podstawie ktorej generowane beda
        odpowiednie kody i opisy na mapach"""

        sql = """
        SELECT
        rodz_pow.ADRESS_FOREST,
        rodz_pow.AREA_TYPE_CD,
        rodz_pow.SITE_TYPE_CD,
        rodz_pow.SUB_AREA,
        do_lacz.PART_CD,
        """

        if self.baza[-3:] == "mdb":
            sql += """
        do_lacz.SPECIES_CD & hal.gtd AS SPECIES_CD,
            """
        elif self.baza[-6:] == "sqlite":
            sql += """
        IFNULL(do_lacz.SPECIES_CD, '') || IFNULL(hal.gtd, '') AS SPECIES_CD,
            """

        sql += """
        do_lacz.SPECIES_AGE,
        do_lacz.STANDDENSITY_INDEX,
        do_lacz.STOREY_CD,
        do_lacz.STAND_STRUCT_CD,
        rodz_pow.veg_cover_cd

        FROM

        (
        (SELECT
        F_ARODES.ADRESS_FOREST,
        F_SUBAREA.SUB_AREA,
        F_SUBAREA.AREA_TYPE_CD,
        F_SUBAREA.SITE_TYPE_CD,
        F_SUBAREA.veg_cover_cd
        FROM
        F_ARODES
        INNER JOIN F_SUBAREA
        ON
        F_ARODES.ARODES_INT_NUM = F_SUBAREA.ARODES_INT_NUM) as rodz_pow

        LEFT JOIN

        (SELECT
        F_ARODES.ADRESS_FOREST,
        F_STOREY_SPECIES.SPECIES_RANK_ORDER,
        F_STOREY_SPECIES.PART_CD,
        F_STOREY_SPECIES.SPECIES_CD,
        F_STOREY_SPECIES.SPECIES_AGE,
        F_STOREY_SPECIES.SITE_CLASS_CD,
        F_STOREY_SPECIES.STOREY_CD,
        F_SUBAREA.AREA_TYPE_CD,
        F_SUBAREA.STAND_STRUCT_CD,
        F_AROD_STOREY.STANDDENSITY_INDEX
        FROM
        (F_ARODES
        INNER JOIN
        (F_STOREY_SPECIES
        INNER JOIN
        F_SUBAREA
        ON F_STOREY_SPECIES.ARODES_INT_NUM = F_SUBAREA.ARODES_INT_NUM)
        ON F_ARODES.ARODES_INT_NUM = F_SUBAREA.ARODES_INT_NUM)
        INNER JOIN
        F_AROD_STOREY
        ON F_SUBAREA.ARODES_INT_NUM = F_AROD_STOREY.ARODES_INT_NUM

        WHERE
        (((F_STOREY_SPECIES.SPECIES_RANK_ORDER)=1) AND
        ((F_STOREY_SPECIES.STOREY_CD)=\'DRZEW\' Or
        (F_STOREY_SPECIES.STOREY_CD)=\'IP\') AND
        ((F_AROD_STOREY.STOREY_CD)=\'DRZEW\' Or
        (F_AROD_STOREY.STOREY_CD)=\'IP\'))
        ) as do_lacz

        ON

        rodz_pow.ADRESS_FOREST = do_lacz.ADRESS_FOREST)

        LEFT JOIN

        (SELECT
        wyb.adr_first,
        wyb.kol_max,
        sel.gtd

        FROM

        (SELECT
        F_ARODES.ADRESS_FOREST as adr,
        F_AROD_GOAL.GOAL_RANK_ORDER as kol,
        F_AROD_GOAL.SPECIES_CD as gtd

        FROM
        (F_ARODES INNER JOIN F_SUBAREA
        ON
        F_ARODES.ARODES_INT_NUM=F_SUBAREA.ARODES_INT_NUM)
        LEFT JOIN F_AROD_GOAL
        ON F_AROD_GOAL.ARODES_INT_NUM=F_ARODES.ARODES_INT_NUM

        GROUP BY
        F_ARODES.ADRESS_FOREST,
        F_SUBAREA.SUB_AREA,
        F_SUBAREA.AREA_TYPE_CD,
        F_AROD_GOAL.GOAL_RANK_ORDER,
        F_AROD_GOAL.SPECIES_CD

        HAVING
        (((F_SUBAREA.AREA_TYPE_CD)=\'HAL\'))
        ) as sel

        inner JOIN

        (SELECT
        """

        if self.baza[-3:] == "mdb":
            sql += """
            FIRST(F_ARODES.ADRESS_FOREST) as adr_first,
            """
        elif self.baza[-6:] == "sqlite":
            sql += """
            F_ARODES.ADRESS_FOREST as adr_first,
            """

        sql += """
        MAX(F_AROD_GOAL.GOAL_RANK_ORDER) as kol_max

        FROM
        (F_ARODES
        INNER JOIN
        F_SUBAREA
        ON F_ARODES.ARODES_INT_NUM=F_SUBAREA.ARODES_INT_NUM)
        LEFT JOIN F_AROD_GOAL
        ON F_AROD_GOAL.ARODES_INT_NUM=F_ARODES.ARODES_INT_NUM

        GROUP BY
        F_ARODES.ADRESS_FOREST,
        F_SUBAREA.AREA_TYPE_CD

        HAVING
        (((F_SUBAREA.AREA_TYPE_CD)=\'HAL\'))

        ) as wyb

        ON

        (sel.adr = wyb.adr_first and sel.kol >= wyb.kol_max)

        ) as hal

        ON

        rodz_pow.ADRESS_FOREST = hal.adr_first
        ;

        """
        return self.cur.execute(sql).fetchall()

    def pobierz_zab_do_mapy(self):
        sql = """
            SELECT
                F_ARODES.ADRESS_FOREST,
                F_AROD_CUE.MEASURE_CD,
                F_AROD_CUE.CUTTING_AREA
            FROM
                F_AROD_CUE INNER JOIN F_ARODES
                ON F_AROD_CUE.ARODES_INT_NUM=F_ARODES.ARODES_INT_NUM
                ORDER BY F_ARODES.ADRESS_FOREST, F_AROD_CUE.CUE_RANK_ORDER;
        """
        return self.cur.execute(sql).fetchall()

    def pobierz_pnsw(self):
        """Metoda pobiera tabele z pnsw"""
        sql = """
            SELECT
                ARODES_INT_NUM,
                AROD_SPAREA_ORDER,
                SPECIAL_AREA_CD,
                LOCATION_CD
            FROM
                F_AROD_SPEC_AREA;
        """
        return self.cur.execute(sql).fetchall()

    def pobierz_naglowek(self):
        """Metoda pobiera dane naglowkowe, nazwy i kody administracyjne, dla
        wpisanych obrebow w bazie"""

        sql = """
            SELECT
                F_COUNTY.COUNTY_NAME,
                F_DISTRICT.DISTRICT_NAME,
                F_MUNICIPALITY.MUNICIPALITY_NAME,
                F_COMMUNITY.COMMUNITY_NAME,
                F_COMMUNITY.MUNICIPALITY_CD,
                F_COMMUNITY.COMMUNITY_CD
            FROM
                F_COUNTY INNER JOIN
                ((F_DISTRICT INNER JOIN F_MUNICIPALITY
                ON (F_DISTRICT.DISTRICT_CD = F_MUNICIPALITY.DISTRICT_CD)
                AND (F_DISTRICT.COUNTY_CD = F_MUNICIPALITY.COUNTY_CD))
                INNER JOIN F_COMMUNITY ON
                (F_MUNICIPALITY.MUNICIPALITY_CD = F_COMMUNITY.MUNICIPALITY_CD)
                AND (F_MUNICIPALITY.DISTRICT_CD = F_COMMUNITY.DISTRICT_CD)
                AND
                (F_MUNICIPALITY.COUNTY_CD = F_COMMUNITY.COUNTY_CD))
                ON F_COUNTY.COUNTY_CD = F_DISTRICT.COUNTY_CD
                ;
            """
        return self.cur.execute(sql).fetchall()

    def pobierz_pow_oprac(self):
        """Metoda pobiera powierzchnie opracowania z rozbiciem dla kazdego
        obrebu ewid"""

        if self.baza[-3:] == "mdb":
            sql = """
            select * from [TABELA 1 POW z pkt 1 , 3 i 4_POW_LS_WPISANE];"""
            return self.cur.execute(sql).fetchall()

        elif self.baza[-6:] == "sqlite":
            sql = "select * from POW_suma;"
            tab = self.cur.execute(sql).fetchall()
            return [list(t) + [sum(t[2:4]) - t[4]] for t in tab]

        return False

    def pobierz_daty_waznosci(self):
        """Metoda pobiera datę ostatniej modyfikacji geodezji oraz okres
        obowiązywania planu z tabeli F_PARAMETER"""

        sql = """
            select
                DbValidityYearFrom,
                DbValidityYearTo,
                EWID_STATE
            from F_PARAMETER;
        """
        return self.cur.execute(sql).fetchall()

    def pobierz_wydz_na_innych_uz(self):
        """Metoda pobiera z bazy adresy les z wydzielen które nie są D-STANami
        a występują na użytkacj innych niż Ls.
        Zwracana tabela ma kształt :
            adr_les,
            area_type_cd,
            land_use_cd,

        """

        sql = """
        SELECT
            F_ARODES.ADRESS_FOREST,
            F_SUBAREA.AREA_TYPE_CD,
            F_PARCEL_LAND_USE.AREA_USE_CD,
            F_PARCEL_LAND_USE.LAND_USE_AREA
        FROM F_PARCEL_LAND_USE
        INNER JOIN ((F_ARODES
                    INNER JOIN F_SUBAREA ON
                        F_ARODES.ARODES_INT_NUM = F_SUBAREA.ARODES_INT_NUM)
                    INNER JOIN F_AROD_LAND_USE ON
                    F_ARODES.ARODES_INT_NUM = F_AROD_LAND_USE.ARODES_INT_NUM)
            ON (F_PARCEL_LAND_USE.SHAPE_NR = F_AROD_LAND_USE.SHAPE_NR)
        AND (F_PARCEL_LAND_USE.PARCEL_INT_NUM = F_AROD_LAND_USE.PARCEL_INT_NUM)
        WHERE (((F_PARCEL_LAND_USE.AREA_USE_CD) NOT LIKE \'Ls\')
            AND ((F_SUBAREA.AREA_TYPE_CD) NOT LIKE \'D-STAN\'));
        """

        return self.cur.execute(sql).fetchall()

    def pobierz_rozliczenie_wydz(self):
        """Metoda pobiera zawartość tabeli F_ARDOD_LAND_USE i zwraca tabele"""
        sql = """
            select
                arodes_int_num,
                parcel_int_num,
                shape_nr,
                arod_land_use_area
            from F_AROD_LAND_USE;
        """
        return self.cur.execute(sql).fetchall()

    def wpisz_rozliczenie_wydz(self, tab):
        """Metoda wpisuje do tabeli F_AROD_LAND_USE  podany wiersz i zwraca
        True/False w zależności od powodzenia"""

        try:
            self.cur.execute(
                "insert into F_AROD_LAND_USE " + "(PARCEL_INT_NUM, SHAPE_NR, "
                "ARODES_INT_NUM, "
                "AROD_LAND_USE_AREA, "
                "LARGE_TIMBER_VALUE) values("
                + str(tab[0])
                + ", "
                + str(tab[1])
                + ", "
                + str(tab[2])
                + ", "
                + str(tab[3])
                + ", 0);"
            )
            self.con.commit()
            return True
        except:  # nopep8
            return False

    def pobierz_do_zab(self, aid):
        """Metoda pobiera z bazy z rozynych tabel niezbedne dane do obliczenia
        zabiegów dla konkretnego wydzielenia.
        """
        # sprawdz czy posadany aid(arodes_int_num) jest w bazie, jezeli nie
        # zwroc false
        if aid not in self.pobierz_wydzielenia().values():
            return False

        # wyciagamy dane na temat podrostu i nalotu wraz z udzialem
        sql = (
            """
        SELECT
            fs.arodes_int_num,
            fs.storey_cd,
            fs.standdensity_index,
            fs.storey_rank_order,
            fs.density_cd
        FROM
            f_arod_storey AS fs
        WHERE
            fs.arodes_int_num = """
            + str(aid)
            + ";"
        )

        podNal_kwer = self.cur.execute(sql).fetchall()

        # dane dotyczace rebni wpisanych przez taksatorow
        SQL = (
            """
        select
            f.arodes_int_num,
            f.measure_cd,
            f.cutting_area,
            f.cue_rank_order,
            f.proc_area,
            f.large_timber_perc,
            f.large_timber_value
        from
            f_arod_cue as f
        where
            f.arodes_int_num = """
            + str(aid)
            + ";"
        )
        reb_kwer = self.cur.execute(SQL).fetchall()

        SQL = (
            """
        select
            f.ARODES_INT_NUM,
            f.SPECIES_CD,
            f.SPECIES_RANK_ORDER,
            f.SPECIES_AGE,
            f.BHD,
            f.VOLUME_TEMP
        FROM
            F_STOREY_SPECIES AS f
        WHERE
            f.STOREY_CD = 'DRZEW' AND f.SPECIES_RANK_ORDER = 1 AND
            f.ARODES_INT_NUM = """
            + str(aid)
            + ";"
        )
        gatGl_kwer = self.cur.execute(SQL).fetchall()

        # dane dotyczace przest i plaz
        sql = """
        select
            f.ARODES_INT_NUM,
            sum(f.VOLUME_TEMP),"""
        if self.baza[-6:] == "sqlite":
            sql += """f.storey_cd """
        else:
            sql += """first(f.storey_cd) """

        sql += (
            """
        FROM
            F_STOREY_SPECIES AS f
        WHERE
            f.STOREY_CD in ('PŁAZ', 'PRZES') and
            f.ARODES_INT_NUM = """
            + str(aid)
            + """
        GROUP BY
            f.ARODES_INT_NUM;"""
        )
        pp_kwer = self.cur.execute(sql).fetchall()

        # sprawdzenie gatunków w wydzieleniu
        sql = (
            "select species_cd, site_class_cd, part_cd, species_age, "
            + "bhd, height, volume_temp from F_STOREY_SPECIES "
            + f"where arodes_int_num = {aid} and STOREY_CD in "
            + "('DRZEW', 'IP', 'IIP');"
        )
        gat_opisy = self.cur.execute(sql).fetchall()

        # szczegolowe dane o wydzieleniach
        SQL = (
            """
        select
            f.ARODES_INT_NUM,
            f.AREA_TYPE_CD,
            f.SITE_TYPE_CD,
            f.SUB_AREA,
            f.SUBAREA_INFO,
            f.STAND_STRUCT_CD,
            f.DAMAGE_DEGREE_CD,
            f.SUBAREA_INFO,
            f.VEG_COVER_CD
        FROM
            F_SUBAREA AS f
        WHERE
            f.ARODES_INT_NUM = """
            + str(aid)
            + ";"
        )
        wydzSzczeg_kwer = self.cur.execute(SQL).fetchall()

        # dane o przestojach
        SQL = (
            """
        select
            f.ARODES_INT_NUM,
            f.SPECIES_CD,
            f.PART_CD,
            f.SPECIES_AGE,
            f.BHD,
            f.VOLUME,
            f.storey_cd
        FROM
            F_STOREY_SPECIES AS f
        WHERE
            f.STOREY_CD = 'PRZES' AND
            f.ARODES_INT_NUM = """
            + str(aid)
            + ";"
        )
        przest_kwer = self.cur.execute(SQL).fetchall()

        # pobierz dane dotyczace luk
        if self.baza[-6:] == "sqlite":
            sql = """
            SELECT
                f.arodes_int_num,
                f.special_area_cd,
                """
        else:
            sql = """
            SELECT
                first(f.arodes_int_num),
                first(f.special_area_cd),
                """

        sql += (
            """
            sum(f.special_area)
        from
            f_arod_spec_area as f
        where
            f.special_area_cd = 'LUKA' and
            f.ARODES_INT_NUM = """
            + str(aid)
            + """
        group by
            f.special_area_cd ;
        """
        )
        luki_kwer = self.cur.execute(sql).fetchall()

        # dzialki na ktorych lezy wydzielenie
        sql = (
            "select count(parcel_int_num) from F_AROD_LAND_USE where "
            + f"arodes_int_num = {aid};"
        )
        wydz_dzkat = self.cur.execute(sql).fetchall()

        sql = (
            "select count(goal_type_fl) from f_arod_goal where "
            + f"arodes_int_num={aid}"
        )
        cel_hod = self.cur.execute(sql).fetchall()

        tab = [
            podNal_kwer,
            reb_kwer,
            gatGl_kwer,
            pp_kwer,
            wydzSzczeg_kwer,
            przest_kwer,
            luki_kwer,
            wydz_dzkat,
            cel_hod,
            gat_opisy,
        ]

        return tab

    def anonimizuj_vaddress(self):
        sql = (
            "update v_address set name_1='NAZWISKO', name_2='IMIE', "
            + "place='MIEJSCOWOSC', street='ULICA d:0 l:0', "
            + "post_cd='00-000', post='POCZTA', stat_info='00000000000'"
            + ", tax_nr='000-000-00-00', phone_nr=null;"
        )

        self.cur.execute(sql)
        self.con.commit()

    def usun_tabele(self, nazwy) -> list:
        """Usuwa podane tabele z bazy, jeśli istnieją.
        Zwraca listę faktycznie usuniętych tabel.
        """
        usuniete = []
        for nazwa in nazwy:
            try:
                self.cur.execute('DROP TABLE ' + nazwa + ';')
            except (pyodbc.Error, sqlite3.Error):
                continue
            usuniete.append(nazwa)
        self.con.commit()
        return usuniete

    def wyczysc_tabele(self, nazwy) -> list:
        """Usuwa wszystkie rekordy z podanych tabel (struktura zostaje),
        jeśli tabele istnieją. Zwraca listę faktycznie wyczyszczonych.
        """
        wyczyszczone = []
        for nazwa in nazwy:
            try:
                self.cur.execute('DELETE FROM ' + nazwa + ';')
            except (pyodbc.Error, sqlite3.Error):
                continue
            wyczyszczone.append(nazwa)
        self.con.commit()
        return wyczyszczone

    def usun_kwerendy(self) -> list:
        """Usuwa wszystkie kwerendy z bazy MDB z wyjątkiem whitelisty.
        Zwraca listę nazw usuniętych kwerend.
        Działa tylko dla plików .mdb (DAO/COM), dla sqlite zwraca [].
        """
        WHITELIST = KWERENDY_CHRONIONE

        if not self.baza.endswith('.mdb'):
            return []

        if self._zablokowana():
            return []

        # Jet/ACE nie znosi rownoczesnego otwarcia tego samego pliku .mdb
        # przez ODBC (self.con) i DAO/COM - grozi to access violation.
        # Zamykamy polaczenie ODBC na czas operacji DAO.
        self.zamknij()

        import win32com.client
        # dynamic.Dispatch zamiast Dispatch - omija cache gen_py, ktory
        # bywa nieaktualny wzgledem zainstalowanej wersji Access Database
        # Engine i tez potrafi wywolac access violation.
        dao = win32com.client.dynamic.Dispatch('DAO.DBEngine.120')
        db = dao.OpenDatabase(self.baza)

        do_usuniecia = [
            q.Name for q in db.QueryDefs
            if q.Name not in WHITELIST
        ]
        for nazwa in do_usuniecia:
            db.QueryDefs.Delete(nazwa)

        db.Close()

        self.polacz()
        self.usun_tabele(['F_TABLICA', 'F_TABLICA_ROZSZERZONA'])

        return do_usuniecia
        # cxn.close()

    def pobierz_wiek_reb(self):
        # dane o wieku rebnosci pobranych z bazy
        SQL = """
        select
            f.SPECIES_CD,
            f.AVG_CUT_AGE
        FROM
            F_TREE_SPECIES AS f;
        """
        wr = {x[0]: x[1] for x in self.cur.execute(SQL).fetchall()}
        return wr

    def kapitaliki_w_klasach(self):
        """Metoda uaktualnia użytki w klasach IVa, IVb, VIz do dużych liter,
        należy uruchomić przy przygotowaniu Lsów
        """
        tab = [
            ["IVb", "IVB"],
            ["IVa", "IVA"],
            ["VIz", "VIZ"],
        ]

        for tt in tab:
            sql = (
                "update f_parcel_land_use set soil_quality_cd='"
                + tt[1]
                + "' where soil_quality_cd='"
                + tt[0]
                + "';"
            )

            self.cur.execute(sql)
            self.con.commit()

    def napraw_area_use_myslnik(self):
        """Niektóre bazy mają w AREA_USE_CD wiodący myślnik (np. "-Ls"
        zamiast "Ls") - artefakt importu z GML (wariant/błąd źródła), przez
        który taki użytek nigdy nie dopasuje się do warstwy graficznej ani
        nie zostanie rozpoznany jako Ls przez resztę wtyczki. Należy
        uruchomić przy przygotowaniu Lsów, tak jak kapitaliki_w_klasach()
        """
        kody = self.cur.execute(
            "select distinct area_use_cd from f_parcel_land_use "
            "where area_use_cd like '-%';"
        ).fetchall()

        for (kod,) in kody:
            if not kod:
                continue
            self.cur.execute(
                "update f_parcel_land_use set area_use_cd=? "
                "where area_use_cd=?;",
                (kod.lstrip('-'), kod)
            )
        self.con.commit()

    def pobierz_wyk_wlasc(self):
        """Zwraca slownik wszystkich wlascicieli wpisanych do planu w postaci:
        sl = {addr_nr: {'opis': { tutaj nazwy kolumn z v_address},
                       'grej':  [lista grej dla tego wlasciciela],
                       'udzial': {gggoooo.grej: '12/212',},
                       }}
        sl_grej = {
        gggoooo: {'grej': {'pint': [parcel_int_num, …],
                           'wl': [addr, …],
                           }
                 }
        }
        sl_pint = {pint: 'gggoooo.ark.dznr', 'gggoooo.dznr', …}

        """

        sl = {}
        sl_grej = {}
        sl_pint = {}

        sql = """
        SELECT distinct V_ADDRESS.ADDR_NR,
            V_ADDRESS.NAME_1,
            V_ADDRESS.NAME_2,
            V_ADDRESS.PLACE,
            V_ADDRESS.STREET,
            V_ADDRESS.POST,
            V_ADDRESS.post_cd,
            V_ADDRESS.addr_grp_fl,
            v_parcel_participation.second_addr_nr
        FROM
            (F_AROD_LAND_USE
            INNER JOIN F_PARCEL ON
                F_AROD_LAND_USE.PARCEL_INT_NUM = F_PARCEL.PARCEL_INT_NUM)
        INNER JOIN
            (V_ADDRESS
            INNER JOIN
                V_PARCEL_PARTICIPATION ON
                V_ADDRESS.ADDR_NR = V_PARCEL_PARTICIPATION.addr_nr)
        ON F_PARCEL.PARCEL_INT_NUM = V_PARCEL_PARTICIPATION.parcel_int_num;
            """

        dw = self.cur.execute(sql).fetchall()

        sl = {
            x[0]: {
                "opis": {
                    "nazwisko": x[1] if x[1] is not None else "",
                    "imie": x[2] if x[2] is not None else "",
                    "miejscowosc": x[3] if x[3] is not None else "",
                    "ulica": x[4] if x[4] is not None else "",
                    "poczta": x[5] if x[5] is not None else "",
                    "kod": x[6] if x[6] is not None else "",
                    "wspl": x[8] if x[8] is not None else "",
                },
                "grej": [],
                "udzial": {},
            }
            for x in dw
        }

        sql = """
        SELECT V_ADDRESS.ADDR_NR,
        F_PARCEL.MUNICIPALITY_CD,
        F_PARCEL.COMMUNITY_CD,
        F_PARCEL.REG_SHEET_NR2,
        F_PARCEL.PARCEL_NR,
        F_PARCEL.LAND_REGISTER_NR,
        F_PARCEL.PARCEL_INT_NUM,
        v_parcel_participation.part_numerator,
        v_parcel_participation.part_denominator
        FROM
            ((V_PARCEL_PARTICIPATION
                    INNER JOIN V_ADDRESS ON
                    V_PARCEL_PARTICIPATION.addr_nr = V_ADDRESS.ADDR_NR)
            INNER JOIN F_PARCEL ON
                V_PARCEL_PARTICIPATION.parcel_int_num=F_PARCEL.PARCEL_INT_NUM)
            INNER JOIN F_AROD_LAND_USE ON
                F_PARCEL.PARCEL_INT_NUM = F_AROD_LAND_USE.PARCEL_INT_NUM;
        """
        dd = self.cur.execute(sql).fetchall()

        for di in dd:
            if di[0] not in sl:
                continue

            # dodaj grej do slownika wlasc
            if di[1] + di[2] + "." + di[5] not in sl[di[0]]["grej"]:
                sl[di[0]]["grej"].append(di[1] + di[2] + "." + di[5])
                sl[di[0]]["udzial"][di[1] + di[2] + "." + di[5]] = (
                    str(int(di[7])) + "/" + str(int(di[8]))
                )

            # sprawdz czy mamy strukture w sl_grej dla obrebu
            if di[1] + di[2] not in sl_grej:
                sl_grej[di[1] + di[2]] = {}

            # sprawdz czy jest struktura dla grej
            if di[5] not in sl_grej[di[1] + di[2]]:
                sl_grej[di[1] + di[2]][di[5]] = {"dz": [di[6]], "wl": [di[0]]}
            else:
                if di[6] not in sl_grej[di[1] + di[2]][di[5]]["dz"]:
                    sl_grej[di[1] + di[2]][di[5]]["dz"].append(di[6])
                if di[0] not in sl_grej[di[1] + di[2]][di[5]]["wl"]:
                    sl_grej[di[1] + di[2]][di[5]]["wl"].append(di[0])

            if di[6] not in sl_pint:
                adr = di[1] + di[2]
                adr += "." if di[3] is None else "." + di[3] + "."
                adr += di[4]
                sl_pint[di[6]] = adr

        return sl, sl_grej, sl_pint

    def pobierz_obr_w_gm(self):
        """Zwraca slowniki
        sl = {'obreb nazwa': 'nazwa gminy'}
        {'GGGOOOO': 'nazwa obrebu'}
        """
        sql = """
        SELECT F_COMMUNITY.COMMUNITY_NAME,
            F_MUNICIPALITY.MUNICIPALITY_NAME,
            F_MUNICIPALITY.MUNICIPALITY_CD,
            F_COMMUNITY.COMMUNITY_CD
        FROM F_MUNICIPALITY
        INNER JOIN
        F_COMMUNITY ON
        (F_MUNICIPALITY.MUNICIPALITY_CD = F_COMMUNITY.MUNICIPALITY_CD)
        AND (F_MUNICIPALITY.DISTRICT_CD = F_COMMUNITY.DISTRICT_CD)
        AND (F_MUNICIPALITY.COUNTY_CD = F_COMMUNITY.COUNTY_CD);
        """

        obr = self.cur.execute(sql).fetchall()
        # .strip() - pola tekstowe w Access bywają wypełnione spacjami na
        # końcu; te nazwy trafiają wprost jako nazwy katalogów
        # (raport_wyciagi.py), a Windows przy tworzeniu katalogu ucina
        # końcowe spacje, co potem psuje kolejne os.mkdir na dziecku
        # (FileNotFoundError, bo ścieżka ze spacjami już nie pasuje).
        return {x[0].strip().upper(): x[1].strip().upper() for x in obr}, {
            x[2] + x[3]: x[0].strip() for x in obr
        }

    def pobierz_wyk_zalec(self):
        """Pobiera zalecenia zabiegow dla wszystkich wydzielen
        zwraca slownik w postaci
        {aint: {'rpow': 'DSTAN',
                'gat': 'xx',
                'wiek': 22,
                'bhd': 'x',
                'pow': 2.22, # (powierzchnia całego wydzielenia)
                'miazsz': 333, # (dla calego wydzielenia)
                'zab': [['zab', %pow, %timber, brutto, netto], …]
                        # (dla calego wydz)
                }
        """

        sql = """
        SELECT
            f_subarea.ARODES_INT_NUM,
            F_SUBAREA.AREA_TYPE_CD,
            F_SUBAREA.SUB_AREA,
            g.SPECIES_CD,
            g.SPECIES_AGE,
            g.site_class_cd,
            h.sum_vol
        FROM ((F_SUBAREA
        LEFT JOIN
        (SELECT F_STOREY_SPECIES.ARODES_INT_NUM,
                F_STOREY_SPECIES.SPECIES_CD,
                F_STOREY_SPECIES.SPECIES_AGE,
                F_STOREY_SPECIES.site_class_cd,
                F_STOREY_SPECIES.VOLUME
        FROM F_STOREY_SPECIES
        WHERE (((F_STOREY_SPECIES.[STOREY_CD])='DRZEW')
                AND ((F_STOREY_SPECIES.[species_rank_order])=1)) ) AS g
        ON F_SUBAREA.ARODES_INT_NUM = g.ARODES_INT_NUM)
        left join
        (select arodes_int_num, sum(volume) as sum_vol
        from f_storey_species
        group by arodes_int_num) as h
        on f_subarea.arodes_int_num = h.arodes_int_num
        )
        ;
        """
        sarea = self.cur.execute(sql).fetchall()

        sql = """
        SELECT
            F_AROD_CUE.ARODES_INT_NUM,
            F_AROD_CUE.MEASURE_CD,
            F_AROD_CUE.PROC_AREA,
            F_AROD_CUE.LARGE_TIMBER_PERC,
            F_AROD_CUE.LARGE_TIMBER_VALUE,
            F_AROD_CUE.LARGE_TIMBER_VALUE_NET
        FROM F_AROD_CUE
        order by arodes_int_num asc, cue_rank_order asc;
        """
        scue = self.cur.execute(sql).fetchall()

        sl = {
            x[0]: {
                "rpow": x[1],
                "pow": x[2],
                "gat": x[3] if x[3] not in [None, ""] else "",
                "wiek": x[4] if x[4] not in [None, ""] else "",
                "bhd": x[5] if x[5] not in [None, ""] else "",
                "miazsz": x[6] if x[6] not in [None, ""] else "",
                "zab": [],
            }
            for x in sarea
        }

        for si in scue:
            if si[0] not in sl:
                continue
            sl[si[0]]["zab"].append(si[1:])

        return sl

    def pobierz_wlascicieli_all(self):
        """pobiera wszystkich wlascicieli z tabeli v_address"""
        sql = "select addr_nr, name_1, name_2 from v_address;"
        return self.cur.execute(sql).fetchall()

    def pobierz_wyk_slowniki(self):
        """Zwraca 2 slowniki z gatunkami i zabiegami"""

        sql = "select measure_cd, measure_name from f_measure;"
        slz = {x[0]: x[1] for x in self.cur.execute(sql).fetchall()}

        sql = "select species_cd, species_name from f_tree_species;"
        slg = {x[0]: x[1] for x in self.cur.execute(sql).fetchall()}

        return slg, slz

    def usun_zadrzew_w_przes(self):
        """Usuwa z wszystkich warstw PRZES w tabeli f_arod_storey zadrzewienie"""
        sql = """
        update f_arod_storey set standdensity_index = NULL where
        storey_cd='PRZES';
        """
        return self.wpisz(sql)

    def usun_mase_z_podr_podsz_nal(self):
        """Usuwa z wszystkich warstw PODR, PODSZ, NAL w tabeli f_storey_species
        miazszosc
        """
        sql = """
        update f_storey_species set volume = NULL, volume_temp=NULL where
        storey_cd in ('PODSZ', 'PODR', 'NAL');
        """
        return self.wpisz(sql)

    def policz_zabiegi(self):
        """Zwraca liczbe rekordow w tabeli F_AROD_CUE (False przy bledzie)"""
        wyn = self.pobierz("select count(*) from F_AROD_CUE;")
        if not wyn:
            return False
        return wyn[0][0]

    def usun_zabiegi(self):
        """Usuwa wszystkie rekordy z tabeli F_AROD_CUE (zadna inna tabela
        nie odwoluje sie do niej kluczem obcym)"""
        return self.wpisz("delete from F_AROD_CUE;")

    def dopisz_ownership(self):
        """Dopisuje 7.1 w kolumniw ownership_cd w tabeli f_parcel o ile pole
        puste
        """
        sql = "update f_parcel set ownership_cd='7.1' " + "where isnull(ownership_cd);"
        return self.wpisz(sql)

    def pobierz_wydzielenia_nielesne(self):
        """Pobierz adr_les z wydzieleniami nielesnymi"""

        sql = """
            SELECT distinct F_ARODES.ADRESS_FOREST
            FROM F_PARCEL_LAND_USE INNER JOIN
            (F_ARODES INNER JOIN F_AROD_LAND_USE ON
            F_ARODES.ARODES_INT_NUM = F_AROD_LAND_USE.ARODES_INT_NUM) ON
            (F_PARCEL_LAND_USE.SHAPE_NR = F_AROD_LAND_USE.SHAPE_NR) AND
            (F_PARCEL_LAND_USE.PARCEL_INT_NUM = F_AROD_LAND_USE.PARCEL_INT_NUM)
            GROUP BY F_ARODES.ADRESS_FOREST, F_PARCEL_LAND_USE.AREA_USE_CD
            HAVING (((F_PARCEL_LAND_USE.AREA_USE_CD) Not Like "Ls"));
        """
        return self.pobierz(sql)

    def pobierz_wydzielenia_z_przes(self):
        """Pobierz adr_les wydzielen, ktore maja pietro PRZES w
        F_AROD_STOREY (uzywane przez Przygotuj Dotaks - DOTAKS_rb_nielas)"""

        sql = """
            SELECT DISTINCT F_ARODES.ADRESS_FOREST
            FROM F_AROD_STOREY INNER JOIN F_ARODES ON
            F_AROD_STOREY.ARODES_INT_NUM = F_ARODES.ARODES_INT_NUM
            WHERE F_AROD_STOREY.STOREY_CD = 'PRZES';
        """
        return self.pobierz(sql)

    def usun_rekordy(self, do_usun: list) -> bool:
        """ Usuwa z bazy wskazane wydzielenia (po ARODES_INT_NUM), a
        nastepnie kaskadowo usuwa oddzialy i lesnictwa, ktore przez to
        zostaly puste (zostal po nich tylko sam rekord adresowy, bez
        zadnego nizej polozonego wpisu). Cala operacja to JEDNA transakcja
        - blad w jakiejkolwiek fazie wycofuje wszystkie zmiany (commit
        tylko raz, na koncu, po powodzeniu wszystkich faz). """
        if not do_usun:
            QgsMessageLog.logMessage(
                'usun_rekordy: brak rekordów do usunięcia', 'Las-R',
                Qgis.Warning
            )
            return False

        tabele_wydz = [
            "F_STOREY_SPECIES",
            "F_AROD_CUE",
            "F_AROD_STOREY",
            "F_SUBAREA",
            "F_ERROR_HEAD",
            "F_SET",
            "F_ARODES",
        ]
        tabele_oddz_les = [
            "F_ERROR_HEAD",
            "F_SET",
            "F_ARODES",
        ]

        try:
            for tabela in tabele_wydz:
                sql_usun = f"DELETE FROM {tabela} WHERE ARODES_INT_NUM = ?"
                for numer in do_usun:
                    self.cur.execute(sql_usun, (numer,))

            # usun oddzialy, ktore przez usuniecie wydzielen zostaly puste
            # (prefiks adresu - 16 pierwszych znakow - grupuje ODDZ z jego
            # WYDZIEL-ami; jezeli pod danym prefiksem zostal tylko 1
            # rekord, MOZE to byc sam ODDZ bez zadnego WYDZIEL - ale rowna
            # sie tez sytuacji, gdy dany oddzial nigdy nie mial wlasnego
            # wiersza ODDZ, a to jedyny WYDZIEL pod nim wciaz zyje (np.
            # nietypowa forma wlasnosci, patrz [[project_grp_forma_wlasnosci]])
            # - dlatego trzeba jawnie sprawdzic typ tego jedynego wiersza,
            # zamiast zakladac po samej liczbie)
            tab = self.cur.execute(
                "select ADRESS_FOREST, ARODES_INT_NUM, ARODES_TYP_CD "
                "from F_ARODES "
                "where ARODES_TYP_CD = 'ODDZ' or ARODES_TYP_CD = 'WYDZIEL'"
            ).fetchall()
            oddz = Counter([x[0][:16] for x in tab])
            oddz_puste = {kk for kk, vv in oddz.items() if vv == 1}
            usun_oddz = [
                vi for ki, vi, typ in tab
                if ki[:16] in oddz_puste and typ == 'ODDZ'
            ]

            for tabela in tabele_oddz_les:
                sql_usun = f"DELETE FROM {tabela} WHERE ARODES_INT_NUM = ?"
                for numer in usun_oddz:
                    self.cur.execute(sql_usun, (numer,))

            # usun lesnictwa, ktore przez to zostaly puste (prefiks 10
            # znakow, ta sama logika co dla oddzialow, ale o poziom wyzej;
            # ten sam typ-check co wyzej, zeby nie skasowac przypadkiem
            # zywego ODDZ/WYDZIEL, gdyby byl jedynym rekordem pod tym
            # krotszym prefiksem)
            tab = self.cur.execute(
                "select ADRESS_FOREST, ARODES_INT_NUM, ARODES_TYP_CD "
                "from F_ARODES"
            ).fetchall()
            les = Counter([x[0][:10] for x in tab])
            les_puste = {kk for kk, vv in les.items() if vv == 1}
            usun_les = [
                vi for ki, vi, typ in tab
                if ki[:10] in les_puste and typ == 'L-CTWO'
            ]

            for tabela in tabele_oddz_les:
                sql_usun = f"DELETE FROM {tabela} WHERE ARODES_INT_NUM = ?"
                for numer in usun_les:
                    self.cur.execute(sql_usun, (numer,))

            self.con.commit()
        except Exception as e:
            self.con.rollback()
            QgsMessageLog.logMessage(
                f'usun_rekordy: błąd, wycofano wszystkie zmiany: {e}',
                'Las-R', Qgis.Critical
            )
            return False

        QgsMessageLog.logMessage(
            f'usun_rekordy: usunięto {len(do_usun)} wydzieleń, '
            f'{len(usun_oddz)} opróżnionych oddziałów, '
            f'{len(usun_les)} opróżnionych leśnictw',
            'Las-R', Qgis.Info
        )
        return True

    def zmien_adresy(self, zmiany: dict) -> bool:
        """ Nadpisuje ADRESS_FOREST w F_ARODES dla wskazanych rekordów (po
        ARODES_INT_NUM) - używane do korekty adresu leśnego, gdy różni się
        on wyłącznie grupą (patrz baza_synchronizuj_wydz.py). Jedna
        transakcja - błąd wycofuje wszystkie zmiany. `zmiany` to słownik
        {ARODES_INT_NUM: nowy_adres}. """
        if not zmiany:
            QgsMessageLog.logMessage(
                'zmien_adresy: brak adresów do zmiany', 'Las-R', Qgis.Warning
            )
            return False

        try:
            sql = "UPDATE F_ARODES SET ADRESS_FOREST = ? WHERE ARODES_INT_NUM = ?"
            for numer, nowy_adres in zmiany.items():
                self.cur.execute(sql, (nowy_adres, numer))
            self.con.commit()
        except Exception as e:
            self.con.rollback()
            QgsMessageLog.logMessage(
                f'zmien_adresy: błąd, wycofano wszystkie zmiany: {e}',
                'Las-R', Qgis.Critical
            )
            return False

        QgsMessageLog.logMessage(
            f'zmien_adresy: poprawiono adres (grupę) w {len(zmiany)} rekordach',
            'Las-R', Qgis.Info
        )
        return True
