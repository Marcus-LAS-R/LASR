import os
import glob
import platform
from collections import Counter

import openpyxl

from qgis.core import QgsProject, QgsSpatialIndex, QgsFeatureRequest, \
    QgsMessageLog, QgsWkbTypes, QgsVectorLayer, Qgis, QgsField, QgsFeature

from PyQt5.QtCore import QVariant
from PyQt5.QtWidgets import QFileDialog

from .baza_wrapper import Baza
from .funkcje import wybierz_warstwe_z_kandydatow
from .aktualizacja_upul.core.utworz_klon_txt import zapisz_plik, \
    wykonaj as klon_z_odcinkow, wykonaj_notatki
from .funkcje import aktywna_warstwa_wektorowa, katalog_startowy
from .edycja_atrybutow import zmien_atrybuty
from .funkcje import folder_obiektu
from .znacznik_czasu import znacznik
from . import waypointy

ZRODLO_WP = 'Sprawdź cięcie'

# warstwy grupy "opis" (warstwa_opisow_dock.py) - bez importu docka
NAZWA_KLON = 'opis_klon'
NAZWA_NOTATKI = 'opis_notatki'
FOLDER_OPIS = 'SHP_opis'
ZRODLO_OPIS_KLON = 'opis_klon'  # 3. kolumna KLON_po_klepaniu dla odcinków


def _adres(wartosc):
    """ADR_LES jako tekst; pusty, gdy brak pełnego adresu."""
    if _pusty(wartosc):
        return ''
    adr = str(wartosc)
    return adr if len(adr) > 20 else ''


def cele_opis_klon(pary):
    """Adresy docelowe odcinków opis_klon (z pełnym adresem źródła i celu)."""
    return {_adres(d) for z, d in pary if _adres(z) and _adres(d)}


def dolacz_klony_opisu(pary, do_klepania, wiersze, adm_baza):
    """Pary (adr_z, adr_do) z odcinków opis_klon -> wiersze arkusza Klony /
    KLON_po_klepaniu: (kolumny, adr_celu, adr_wzorca, baza, zrodlo).
    Wiersz wydzielenia źródłowego w do_klepania dostaje +1 w ILE_KLONOW.

    wiersze: adr_les -> (kolumny raportu, indeks w do_klepania albo None).
    adm_baza: kod obrębu (MUNICIP+COMMUNITY) -> ścieżka bazy.
    Zwraca (klony, ostrzezenia). Klonuj działa na jednej bazie - źródło
    i cel z różnych baz są pomijane z ostrzeżeniem."""
    klony, ostrz = [], []
    for adr_z, adr_do in pary:
        adr_z, adr_do = _adres(adr_z), _adres(adr_do)
        if not adr_z or not adr_do:
            ostrz.append('opis_klon: odcinek z wydzieleniem bez ADR_LES '
                         '({} -> {}) - pominięty'.format(adr_z or '?',
                                                         adr_do or '?'))
            continue
        baza = adm_baza.get(adr_do[3:10])
        if baza is None:
            ostrz.append('opis_klon: brak bazy dla celu {} - pominięty'
                         .format(adr_do))
            continue
        if adm_baza.get(adr_z[3:10]) != baza:
            ostrz.append('opis_klon: źródło {} i cel {} w różnych bazach '
                         '- pominięty'.format(adr_z, adr_do))
            continue
        kolumny, _idx = wiersze.get(adr_do, (None, None))
        if kolumny is None:
            kolumny = [adr_do[3:6], adr_do[6:10], adr_do[13:17],
                       adr_do[18:20], '---', '---']
        elif kolumny[4] != '---':
            ostrz.append('opis_klon: cel {} ma własną kartę {} - Klonuj '
                         'pominie go, jeśli będzie już miał opis'.format(
                             adr_do, kolumny[4]))
        _kol_z, idx_z = wiersze.get(adr_z, (None, None))
        if idx_z is not None:
            do_klepania[idx_z][1] = (do_klepania[idx_z][1] or 0) + 1
        klony.append((kolumny, adr_do, adr_z, baza, ZRODLO_OPIS_KLON))
    return klony, ostrz


def notatki_wg_adresu(pary):
    """[(adr_les, treść)] z opis_notatki -> {adr_les: [treści]} (bez
    pustych notatek)."""
    wynik = {}
    for adr, tekst in pary:
        adr = _adres(adr)
        if adr and not _pusty(tekst):
            wynik.setdefault(adr, []).append(str(tekst).strip())
    return wynik


def _pusty(wartosc):
    """None, QGIS NULL (pusty QVariant - tak OGR oddaje puste pola SHP),
    pusty/bialy string albo literalne "None"/"NULL" (np. po wczesniejszym
    str() na NULL-u zapisanym z powrotem do pola)."""
    if wartosc is None:
        return True
    if isinstance(wartosc, QVariant):
        return wartosc.isNull()
    return str(wartosc).strip().upper() in ('', 'NONE', 'NULL')


def _bez_powtorzen(karty):
    """Kilka punktow z tym samym numerem (ODDZ i WYDZ) w jednym wydzieleniu
    to jedna karta. Karty bez pelnego numeru zostaja wszystkie - nie wiadomo,
    czy to ta sama karta."""
    wynik, byly = [], set()
    for karta in karty:
        nr = (karta[0], karta[1])
        if not karta[3]:
            if nr in byly:
                continue
            byly.add(nr)
        wynik.append(karta)
    return wynik


class SprawdzCiecie:
    def __init__(self, iface):
        self.iface = iface
        self.si = QgsSpatialIndex()  # si pkt
        self.wydz = False  # wastwa wydz
        self.akt = False  # warstwa pkt z nr kart
        self.slpkt = {}
        self.slwydz = {}  # {f.id(): feat, }
        self.slkart = {}  # {adr: [[oddz, wydz], [oddz, wydz]],
        self.zdublowane_adr = []
        self.l_pkt_przec = []  # lista z pkt ktore przecinaja sie z wydz
        self.wiersze_wp = []  # pozycje dla Nawigatora błędów (klucz XY)
        self.waypointy_sc = None

    def _dodaj_wp(self, sekcja, geom, crs, opis_wp, do_skopiowania='',
                  obiekt='', blad=''):
        self.wiersze_wp.append(waypointy.wiersz(
            ZRODLO_WP, sekcja, waypointy.TYP_XY,
            waypointy.klucz_xy(geom.boundingBox(), crs.authid()),
            opis_wp, do_skopiowania, obiekt=obiekt, blad=blad,
            ksztalt=waypointy.ksztalt_wkt(geom)))

    def zapisz_waypointy(self):
        """Wyniki raport_rozbieznosci/sprawdz_pnsw jako plik dla Nawigatora
        błędów (Raporty w folderze obiektu, przy bazie). Zwraca ścieżkę
        albo None, gdy nie ma czego zapisać."""
        if not self.wiersze_wp or not self.wydz:
            return None
        kat = folder_obiektu(self.wydz)
        if not kat:
            return None
        try:
            sc = os.path.join(waypointy.katalog_raportow(kat),
                              'kontrola_ciecia_' + znacznik() + '.csv')
            waypointy.zapisz(sc, self.wiersze_wp)
            self.waypointy_sc = sc
        except Exception as e:
            self.iface.messageBar().pushWarning(
                'Nawigator', 'Nie udało się zapisać pliku waypointów: ' +
                str(e))
        return self.waypointy_sc

    def zalozenia_poczatkowe(self):
        lyrs = [x for x in QgsProject.instance().mapLayers().values()]
        kandydaci = [x for x in lyrs if x.name().upper() == 'WYDZ']
        self.wydz = wybierz_warstwe_z_kandydatow(self.iface, kandydaci, 'WYDZ')
        if self.wydz is None:
            self.iface.messageBar().pushWarning(
                'Wydzielenia',
                'Tylko jedna warstwa w TOC powinna nazywać '
                'się WYDZ'
            )
            return False
        self.kat = os.path.dirname(self.wydz.dataProvider().dataSourceUri(
            ).split("|")[0])

        self.akt = aktywna_warstwa_wektorowa(self.iface)
        if self.akt is None:
            return False
        # typ z warstwy, nie z pierwszego obiektu - pusta warstwa
        # punktowa nie konczy sie wyjatkiem
        if QgsWkbTypes.geometryType(self.akt.wkbType()) != \
                QgsWkbTypes.PointGeometry:
            self.iface.messageBar().pushWarning(
                'Aktywna warstwa', 'Zaznacz warstwę punktową z nr kart')
            return False

        # sprawdz czy w warstwie jest kolumna z ID
        if 'ID' not in [x.name() for x in
                        self.wydz.dataProvider().fields().toList()]:
            self.wydz.startEditing()
            self.wydz.dataProvider().addAttributes(
                [QgsField("ID", QVariant.Int)]
            )
            self.wydz.updateFields()
            self.wydz.commitChanges()

        # uaktualnij na nowo kolumn ID
        request = QgsFeatureRequest().setFlags(
            QgsFeatureRequest.NoGeometry).setSubsetOfAttributes(
                ['ID'], self.wydz.fields()
            )
        sl = {}
        fnm = self.wydz.dataProvider().fieldNameMap()
        for feat in self.wydz.getFeatures(request):
            sl[feat.id()] = {fnm['ID']: feat.id()}
        zmien_atrybuty(self.wydz, sl)

        if len([x.name() for x in self.akt.dataProvider().fields().toList()
                if x.name().upper() in ['ODDZ', 'WYDZ']]) != 2:
            self.iface.messageBar().pushWarning(
                'Brak kolumn', 'Warstwa z nr kart powinna zawierać kolumny '
                '[WYDZ, ODDZ]')
            return False
        return True

    def zbuduj_strukture(self):
        if not self.wydz.isValid() or not self.akt.isValid():
            self.iface.messageBar().pushWarning(
                'Poprawność warstw', 'Czy warstwy na pewno są poprawne?')
            return False

        for feat in self.akt.getFeatures():
            self.si.insertFeature(feat)
            self.slpkt[feat.id()] = feat

        wydz = []
        for feat in self.wydz.getFeatures():
            aa = feat['ID']
            self.slwydz[aa] = feat
            self.slkart[aa] = []
            wydz.append(aa)
            if aa in ['', None, 'NULL']:
                self.iface.messageBar().pushWarning(
                    'Błędny ID', 'Niezakodowana kolumna ID w WYDZ')
                return False

        # sprawdz czy adr_les nie pokrywa się w jakims wydzieleniu
        duble = Counter(wydz).most_common(30)
        if duble[0][1] > 1:
            self.iface.messageBar().pushWarning(
                'Zdublowane adresy leśne',
                'W warstwie znajdują się zdublowane adresy leśne '
                '- raporty mogą być nieprawdziwe! (Patrz Log LAS-R)')
            QgsMessageLog.logMessage(
                'Zdublowane adresy leśne: (pierwsze 30)', 'Las-R', Qgis.Warning
            )
            for it in duble:
                if it[1] == 1:
                    break
                QgsMessageLog.logMessage(
                    it[0]+' - '+str(it[1]), 'Las-R', Qgis.Warning
                )
                self.zdublowane_adr.append(str(it[0])+'(x'+str(it[1])+')')
        return True

    def przetworz(self):
        for feat in self.slwydz.values():
            rext = feat.geometry().boundingBox()
            ids = self.si.intersects(rext)

            for it in ids:
                fk = self.slpkt[it]
                if feat.geometry().intersects(fk.geometry()):
                    self.l_pkt_przec.append(it)
                    # 4. element: karta bez pelnego numeru (puste ODDZ
                    # lub WYDZ) - raport kart do klepania ja pomija
                    self.slkart[feat.id()] += [[str(fk['oddz']).strip(),
                                                str(fk['wydz']).strip(),
                                                str(feat['ADR_LES']),
                                                _pusty(fk['oddz']) or
                                                _pusty(fk['wydz']),
                                                ]]
            self.slkart[feat.id()] = _bez_powtorzen(self.slkart[feat.id()])

    def _warstwa_opisu(self, nazwa, typ_geom):
        """Warstwa grupy "opis" z projektu (po nazwie i typie geometrii),
        a gdy jej nie ma - plik SHP_opis\\<nazwa>.shp obok folderu SHP
        warstwy WYDZ (bez dodawania do projektu). None, gdy nie ma żadnej."""
        for lyr in QgsProject.instance().mapLayers().values():
            if isinstance(lyr, QgsVectorLayer) and \
                    lyr.name().upper() == nazwa.upper() and \
                    lyr.geometryType() == typ_geom:
                return lyr
        sc = os.path.join(self.kat, '..', FOLDER_OPIS, nazwa + '.shp')
        if os.path.isfile(sc):
            lyr = QgsVectorLayer(os.path.normpath(sc), nazwa, 'ogr')
            if lyr.isValid():
                return lyr
        return None

    def wczytaj_opisy(self):
        """Odcinki opis_klon i punkty opis_notatki względem WYDZ (te same
        kontrole co "Utwórz raporty KLON i NOTATKI"). Błąd w którejkolwiek
        warstwie przerywa raport - warstwa błędów jest już w projekcie.
        Ustawia self.pary_klon [(adr_z, adr_do)] i self.notatki
        {adr_les: [treści]}."""
        self.pary_klon, self.notatki = [], {}
        klon = self._warstwa_opisu(NAZWA_KLON, QgsWkbTypes.LineGeometry)
        if klon is not None and klon.featureCount() > 0:
            pola = [x.name().upper() for x in klon.fields()]
            if 'ADR_Z' not in pola or 'ADR_DO' not in pola:
                self.iface.messageBar().pushCritical(
                    NAZWA_KLON, 'Warstwa nie ma pól ADR_Z/ADR_DO - raport '
                    'kart nie został utworzony')
                return False
            wynik = klon_z_odcinkow(klon, self.wydz)
            if not wynik['ok']:
                self.iface.messageBar().pushCritical(
                    NAZWA_KLON, wynik['komunikat'] +
                    ' Raport kart nie został utworzony.')
                return False
            self.pary_klon = wynik['pary']
        notatki = self._warstwa_opisu(NAZWA_NOTATKI,
                                      QgsWkbTypes.PointGeometry)
        if notatki is not None and notatki.featureCount() > 0:
            if 'NOTATKA' not in [x.name().upper() for x in notatki.fields()]:
                self.iface.messageBar().pushCritical(
                    NAZWA_NOTATKI, 'Warstwa nie ma pola NOTATKA - raport '
                    'kart nie został utworzony')
                return False
            wynik = wykonaj_notatki(notatki, self.wydz)
            if not wynik['ok']:
                self.iface.messageBar().pushCritical(
                    NAZWA_NOTATKI, wynik['komunikat'] +
                    ' Raport kart nie został utworzony.')
                return False
            self.notatki = notatki_wg_adresu(wynik['pary'])
        return True

    def raport_spis_kart(self):
        if not self.wczytaj_opisy():
            return
        rozszerzenie ='*.mdb' if platform.system()[:3] == 'Win' \
            else '*.sqlite'
        bazy_kat = QFileDialog().getExistingDirectory(
            None,
            "Katalog z bazami danych",
            katalog_startowy(self.kat, szukaj_bazy=True))
        if not bazy_kat:
            return

        bazy = glob.glob(os.path.join(bazy_kat, rozszerzenie))
        self.ile_baz = len(bazy)

        if self.ile_baz == 0:
            self.iface.messageBar().pushCritical(
                'BLAD', 'Nie znalazłem baz TPU!'
            )
            return

        adm = {}  # slownik z kodami administracyjnymi
        adm_baza = {}  # kod obrebu (MUNICIP+COMMUNITY) -> sciezka bazy

        for sc in bazy:
            b = Baza(sc)
            pob = []
            if b.polacz():
                pob = b.pobierz_naglowek()
                pob = [] if pob is False else pob
                b.zamknij()
            adm.update({x[4]+x[5]: x[3] for x in pob})
            adm_baza.update({x[4]+x[5]: sc for x in pob})

        naglowki = ['MUNICIP', 'COMMUNITY', 'ODDZ', 'WYDZ', 'NR_ROBO', 'OBR']
        # wiersz: (kolumny raportu, ADR_LES, czy_do_klonowania)
        tab = []

        for k, val in self.slkart.items():
            # karty z pustym ODDZ lub WYDZ (NULL albo pusty tekst) nie
            # istnieja dla raportu - inaczej wszystkie "NULL-NULL" z bazy
            # tworzyly jedna grupe i trafialy do KLON_po_klepaniu
            val = [x for x in val if not x[3]]
            key = '---------------------'
            if len(val) > 0:
                if len(val[0][2]) > 20:
                    key = val[0][2]
            else:
                if k in self.slwydz and \
                        not _pusty(self.slwydz[k]['ADR_LES']) and \
                        len(str(self.slwydz[k]['ADR_LES'])) > 20:
                    key = str(self.slwydz[k]['ADR_LES'])

            tp = [key[3:6], key[6:10], key[13:17], key[18:20], ]

            # nazwa obrebu adm
            obr = '---'
            if key[3:10] in adm:
                obr = adm[key[3:10]]

            # klonowac mozna tylko wydzielenie z jedna karta i poprawnym
            # adresem - kilka kart w jednym wydzieleniu to blad do wyjasnienia
            klonowalne = len(val) == 1 and len(key) > 20 \
                and key[3:10] in adm_baza
            t = [(tp+['-'.join(x[:2])]+[obr], key, klonowalne) for x in val]
            if len(val) == 0:
                t = [(tp + ['---', obr], key, False)]
            tab += t
        tout = sorted(tab, key=lambda x: ''.join(x[0][:3])+x[0][3][::-1])

        # powtarzajace sie karty: pierwsze wydzielenie (wg sortowania raportu)
        # jest wzorcem do klepania, pozostale ida do KLON_po_klepaniu - osobno
        # dla kazdej bazy, bo Klonuj odrzuca plik z adresami spoza bazy
        # cel odcinka opis_klon dostaje opis wskazany odcinkiem - nie jest
        # klonem wzorca karty (Klonuj przyjąłby tylko pierwszą parę celu)
        cele_opisu = cele_opis_klon(self.pary_klon)
        ostrzezenia = []

        wzorce = {}  # (baza, nr_robo) -> indeks wiersza wzorca w do_klepania
        do_klepania = []  # [kolumny, ile_klonow, adr_les]
        # (kolumny, adr_celu, adr_wzorca, baza, zrodlo: NR_ROBO / opis_klon)
        klony = []
        wiersze = {}  # adr_les -> (kolumny, indeks w do_klepania / None)
        for kolumny, adr, klonowalne in tout:
            # ADR_LES w raporcie - Edytor opisu prowadzi po nim klepanie
            adr_rap = adr if len(adr) > 20 else ''
            if not klonowalne:
                if adr_rap and adr_rap not in wiersze:
                    wiersze[adr_rap] = (kolumny, len(do_klepania))
                do_klepania.append([kolumny, '', adr_rap])
                continue
            grupa = (adm_baza[adr[3:10]], kolumny[4])
            if grupa not in wzorce:
                wzorce[grupa] = (len(do_klepania), adr)
                wiersze.setdefault(adr, (kolumny, len(do_klepania)))
                do_klepania.append([kolumny, 0, adr_rap])
                continue
            wiersze.setdefault(adr, (kolumny, None))
            if adr in cele_opisu:
                ostrzezenia.append(
                    'karta {}: {} ma odcinek opis_klon - klon z karty '
                    'pominięty'.format(kolumny[4], adr))
                continue
            idx, adr_wzorca = wzorce[grupa]
            do_klepania[idx][1] += 1
            klony.append((kolumny, adr, adr_wzorca, grupa[0], kolumny[4]))

        klony_opisu, ostrz = dolacz_klony_opisu(
            self.pary_klon, do_klepania, wiersze, adm_baza)
        klony += klony_opisu
        ostrzezenia += ostrz

        kat_wyj = os.path.normpath(os.path.join(self.kat, '..'))

        def notatki(adr):
            return ' | '.join(self.notatki.get(adr, []))

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Raport kart'
        ws.append(naglowki + ['ILE_KLONOW', 'ADR_LES', 'NOTATKI'])
        for kolumny, ile, adr_rap in do_klepania:
            ws.append(kolumny + [ile or '', adr_rap, notatki(adr_rap)])
        ws_kl = wb.create_sheet('Klony')
        ws_kl.append(naglowki + ['ADR_LES', 'ADR_WZORCA', 'BAZA', 'ZRODLO',
                                 'NOTATKI'])
        for kolumny, adr, adr_wzorca, baza, zrodlo in klony:
            ws_kl.append(
                kolumny + [adr, adr_wzorca, os.path.basename(baza),
                           'karta' if zrodlo != ZRODLO_OPIS_KLON else zrodlo,
                           notatki(adr)])
        wb.save(os.path.join(kat_wyj, 'raport_nr_robocze.xlsx'))

        # trzecia kolumna = numer klonowanego opisu (NR_ROBO) albo
        # "opis_klon" - tylko informacyjnie, Klonuj ja pomija
        pary_baz = {}  # baza -> [(adr_wzorca, adr_celu, nr_robo/opis_klon)]
        for kolumny, adr, adr_wzorca, baza, zrodlo in klony:
            pary_baz.setdefault(baza, []).append((adr_wzorca, adr, zrodlo))
        pliki = []
        for baza, pary in pary_baz.items():
            nazwa = 'KLON_po_klepaniu.txt'
            if len(pary_baz) > 1:
                nazwa = 'KLON_po_klepaniu_{}.txt'.format(
                    os.path.splitext(os.path.basename(baza))[0])
            zapisz_plik(pary, os.path.join(kat_wyj, nazwa))
            pliki.append(nazwa)

        # notatki do przeniesienia do opisów - ten sam format co
        # "Utwórz raporty KLON i NOTATKI"
        if self.notatki:
            zapisz_plik([(adr, t) for adr, teksty in self.notatki.items()
                         for t in teksty],
                        os.path.join(kat_wyj, 'NOTATKI_zmiany.txt'))
            pliki.append('NOTATKI_zmiany.txt')

        for o in ostrzezenia:
            QgsMessageLog.logMessage(o, 'Las-R', Qgis.Warning)

        kom = 'Zapisano raport z kartami'
        if klony:
            kom += ' ({} wydz. do klonowania po klepaniu, w tym {} z {})' \
                .format(len(klony), len(klony_opisu), NAZWA_KLON)
        if self.notatki:
            kom += ', notatki: {}'.format(
                sum(len(x) for x in self.notatki.values()))
        if pliki:
            kom += ' - ' + ', '.join(pliki)
        if ostrzezenia:
            self.iface.messageBar().pushWarning(
                'Raport kart', kom + '. Uwagi: {} (patrz Log LAS-R)'.format(
                    len(ostrzezenia)))
        else:
            self.iface.messageBar().pushSuccess('OK', kom)

    def raport_rozbieznosci(self):
        wydz_bez = [str(k) for k, v in self.slkart.items() if len(v) == 0]
        wydz_wiela = [str(k) for k, v in self.slkart.items() if len(v) > 1]
        lpoz = [v for k, v in self.slpkt.items()
                if k not in self.l_pkt_przec]

        plug = os.path.dirname(__file__)
        if len(wydz_bez) > 0:
            lyrbez = QgsVectorLayer(
                "MultiPolygon?crs=epsg:2180",
                "WYDZ_bez_kart",
                "memory")
            lyrbez_dp = lyrbez.dataProvider()
            lyrbez.startEditing()
            lyrbez_dp.addAttributes(self.wydz.dataProvider().fields().toList())
            lyrbez.updateFields()
            lyrbez_dp.addFeatures([x for k, x in self.slwydz.items()
                                   if str(k) in wydz_bez])
            lyrbez.commitChanges()
            lyrb = QgsProject.instance().addMapLayer(lyrbez)
            lyrb.loadNamedStyle(os.path.join(
                plug, '..', 'qml', 'WYDZ_bez_kart.qml'))

        if len(wydz_wiela) > 0:
            lyrwiela = QgsVectorLayer(
                "MultiPolygon?crs=epsg:2180",
                "WYDZ_z_wieloma_kartami",
                "memory")
            lyrwiela_dp = lyrwiela.dataProvider()
            lyrwiela.startEditing()
            lyrwiela_dp.addAttributes(
                self.wydz.dataProvider().fields().toList())
            lyrwiela.updateFields()
            lyrwiela_dp.addFeatures([x for k, x in self.slwydz.items()
                                     if str(k) in wydz_wiela])
            lyrwiela.commitChanges()
            lyrw = QgsProject.instance().addMapLayer(lyrwiela)
            lyrw.loadNamedStyle(os.path.join(
                plug, '..', 'qml', 'WYDZ_z_wieloma_kartami.qml'))

        if len(lpoz) > 0:
            lyrpkt = QgsVectorLayer(
                "MultiPoint?crs=epsg:2180",
                "Pkt_poza_wydz",
                "memory")
            lyrpkt_dp = lyrpkt.dataProvider()
            lyrpkt.startEditing()
            lyrpkt_dp.addAttributes(
                self.akt.dataProvider().fields().toList())
            lyrpkt.updateFields()
            lyrpkt_dp.addFeatures(lpoz)
            lyrpkt.commitChanges()
            lyrp = QgsProject.instance().addMapLayer(lyrpkt)
            lyrp.loadNamedStyle(os.path.join(
                plug, '..', 'qml', 'point_drop_shadow_red.qml'))

        # pozycje dla Nawigatora błędów
        crs = self.wydz.crs()
        for k in wydz_bez:
            wf = self.slwydz[int(k)]
            self._dodaj_wp(
                'WYDZ bez kart', wf.geometry(), crs,
                f'pow. {wf.geometry().area() / 10000:.2f} ha',
                obiekt=f'WYDZ ID {k}', blad='Brak karty pomiarowej')
        for k in wydz_wiela:
            wf = self.slwydz[int(k)]
            karty = ['-'.join(x[:2]) for x in self.slkart[int(k)]]
            self._dodaj_wp(
                'WYDZ z wieloma kartami', wf.geometry(), crs,
                f'pow. {wf.geometry().area() / 10000:.2f} ha',
                obiekt=f'WYDZ ID {k}',
                blad=f'Kilka kart pomiarowych: {", ".join(karty)}')
        for f in lpoz:
            karta = f'{f["oddz"]}-{f["wydz"]}' \
                if 'oddz' in [x.lower() for x in f.fields().names()] else ''
            self._dodaj_wp(
                'Karty poza WYDZ', f.geometry(), self.akt.crs(), '',
                obiekt=f'karta {karta or "fid " + str(f.id())}',
                blad='Karta poza wydzieleniami')

        self.iface.messageBar().pushSuccess(
            'OK', 'Sprawdzanie kart zakończone, znaleziono wydz bez kart: ' +
            str(len(wydz_bez)) + ', wydz z wieloma kartami: ' +
            str(len(wydz_wiela)) + ', pkt poza wydz: ' + str(len(lpoz))
        )

    def sprawdz_pnsw(self):
        """Kontrola wrysowania pnsw: dla kazdej geometrii pnsw wrysowanej
        przez taksatora (pomiary/pnsw.shp) sprawdza, czy operator przeniosl
        ja do warstwy PNSW w folderze SHP. Geometrie nie musza byc idealnie
        zgodne (recznie przerysowywane), wiec test to punkt-na-powierzchni
        (gwarantowanie lezacy wewnatrz wielokata) w wielokacie docelowym,
        zamiast porownania geometrii."""
        plug = os.path.dirname(__file__)
        pnsw_pomiary_path = os.path.join(self.kat, '..', 'pomiary', 'pnsw.shp')

        if not os.path.exists(pnsw_pomiary_path):
            return  # brak pnsw wrysowanych przez taksatorow - nic do sprawdzenia

        pnsw_pomiary = QgsVectorLayer(pnsw_pomiary_path, 'pnsw_pomiary', 'ogr')
        if not pnsw_pomiary.isValid():
            self.iface.messageBar().pushWarning(
                'PNSW', 'Nie udało się wczytać ' + pnsw_pomiary_path)
            return

        pnsw_shp_path = os.path.join(self.kat, 'PNSW.shp')
        pnsw_shp = QgsVectorLayer(pnsw_shp_path, 'PNSW', 'ogr')

        si_pnsw = QgsSpatialIndex()
        sl_pnsw = {}
        if pnsw_shp.isValid():
            for feat in pnsw_shp.getFeatures():
                si_pnsw.insertFeature(feat)
                sl_pnsw[feat.id()] = feat

        brak = []
        for feat in pnsw_pomiary.getFeatures():
            pkt = feat.geometry().pointOnSurface()
            ids = si_pnsw.intersects(pkt.boundingBox())
            if not any(sl_pnsw[it].geometry().intersects(pkt) for it in ids):
                brak.append(feat)
                self._dodaj_wp(
                    'PNSW niewrysowane w SHP', pkt, pnsw_pomiary.crs(), '',
                    obiekt=f'pnsw z terenu fid {feat.id()}',
                    blad='Nie wrysowane do SHP\\PNSW')

        if len(brak) > 0:
            lyr = QgsVectorLayer(
                "MultiPoint?crs=epsg:2180",
                "PNSW_niewrysowane_w_SHP",
                "memory")
            dp = lyr.dataProvider()
            lyr.startEditing()
            dp.addAttributes(pnsw_pomiary.dataProvider().fields().toList())
            lyr.updateFields()
            nowe = []
            for feat in brak:
                nf = QgsFeature(lyr.fields())
                nf.setGeometry(feat.geometry().pointOnSurface())
                nf.setAttributes(feat.attributes())
                nowe.append(nf)
            dp.addFeatures(nowe)
            lyr.commitChanges()
            l = QgsProject.instance().addMapLayer(lyr)
            l.loadNamedStyle(os.path.join(
                plug, '..', 'qml', 'point_drop_shadow_red.qml'))

        self.iface.messageBar().pushSuccess(
            'OK', 'Sprawdzanie PNSW zakończone, brak w SHP\\PNSW: ' +
            str(len(brak)) + ' z ' + str(pnsw_pomiary.featureCount())
        )
