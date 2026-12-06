import os
import glob
import platform
from .znacznik_czasu import znacznik
from collections import Counter, defaultdict
from PyQt5.QtWidgets import QDialog, QFileDialog
from .przyciski import QMessageBox
from PyQt5.QtCore import QVariant
from qgis.core import QgsSpatialIndex, QgsField, QgsFeature, Qgis, \
    QgsVectorLayer, QgsMessageLog, QgsProject, QgsWkbTypes, QgsFields, \
    QgsFeatureRequest, QgsVectorFileWriter, QgsCoordinateReferenceSystem, \
    QgsExpression

from .baza_wrapper import Baza
from .baza_przetworz import Przetworz
from .funkcje import usun_wasy, isNone, wyczysc_katalog_temp
from .funkcje import katalog_startowy
from .ui.ui_sprawdz_ls import Ui_Dialog
from .pw import PasekPostepu
from . import waypointy
from . import przygotuj_ls_bez_klasy as ls_bk
# import processing  # import przeniesiony do metody - pytest probemy!
# import subprocess  # import niezbedny przy wysietleniu raportu na maszynach
#                      bez windowsa


# sposob identyfikacji "Tylko AU - warstwa UZYTKI": indeks w oknie i typ
IDENT_UZYTKI = 3
TYP_UZYTKI = 'UZY'


def dodaj_plus(xx):
    if xx > 0:
        return '+'+str(xx)
    return str(xx)


class recursivedefaultdict(defaultdict):
    def __init__(self):
        self.default_factory = type(self)


class PrzygotujLs(object):
    def __init__(self, i):
        self.iface = i

    def sprawdz_warstwy(self):
        k = False  # klasouzytki - warstwa
        d = False  # dzialki - warstwa

        QgsMessageLog.logMessage(
            '\n-----[ SPRAWDZENIE LS ]-----', 'Las-R', Qgis.Info
        )

        for key, lyr in QgsProject.instance().mapLayers().items():
            if key[:5] == 'DZKAT':
                d = lyr
            if key[:3] == 'KLU':
                k = lyr

        self.a = AnalizujKlus(self.iface, k, d)
        return True

    def wczytaj(self):
        if not self.a.pobierz_dane_od_uzytkownika():
            return False
        self.postep = PasekPostepu(self.iface).stworz_pasek('Generowanie Ls')
        self.a.przetworz()
        self.postep.setValue(5)
        return True

    def sprawdz(self):
        if not self.a.sprawdz_warunki():
            return False
        return True

    def przygotuj(self):
        self.postep.setValue(10)
        self.a.przygotuj_tabele()
        self.a.przygotuj_do_analizy()
        if not self.a.geop_przetworz():
            return False
        self.a.zaladuj_strukture()
        self.postep.setValue(15)
        return True

    def przetworz(self):
        self.a.przetworz_strukture()
        self.postep.setValue(70)
        self.a.generuj_warstwy()
        self.postep.setValue(80)
        self.a.dodaj_ls_bez_klasy()
        self.postep.setValue(90)
        self.a.generuj_raport()
        self.postep.setValue(100)

        # zwolnij uchwyt do warstwy posredniej (plik w tempkat) przed
        # czyszczeniem - dane z niej sa juz przepisane do self.strukt
        if hasattr(self.a, 'singleparts'):
            del self.a.singleparts
        wyczysc_katalog_temp(getattr(self.a, 'tempkat', ''))

        self.iface.messageBar().clearWidgets()

        self.iface.messageBar().pushMessage(
            'OK', 'Przetworzono warstwę KLU!', Qgis.Success, 10
        )
        bez_klas = getattr(self.a, 'bez_klas_dzkat', [])
        if bez_klas:
            tresc = ('Działki bez klasoużytków w bazie (tylko pole ewid., '
                     'LS nie przygotowany): %d - %s' % (
                         len(bez_klas), ', '.join(bez_klas[:10]) +
                         (' ...' if len(bez_klas) > 10 else '')))
            self.iface.messageBar().pushWarning('Uwaga', tresc)
            QgsMessageLog.logMessage(tresc, 'Las-R', Qgis.Warning)

        QgsMessageLog.logMessage(
            '\n-----[ KONIEC ]-----', 'Las-R', Qgis.Info
        )

        message = QMessageBox()
        message.setIcon(QMessageBox.Information)
        message.setWindowTitle('Raport')
        message.setText('Czy wyświetlić raport z generowania Ls-ów?')
        message.addButton(u"Zamknij", QMessageBox.ActionRole)
        message.addButton(u"Zamknij i pokaż raport", QMessageBox.ActionRole)
        pok_rap = message.exec_()

        if pok_rap == 1:
            if platform.system()[:3] == 'Win':
                os.startfile(self.a.rap_sc)
            else:
                import subprocess
                subprocess.call(['kate', self.a.rap_sc])


class AnalizujKlus(object):
    # pola DZKAT czytane przy skladaniu wyniku (dopisz_uwagi_pow)
    POLA_DZKAT = ['PARCELID', 'PARCELNR', 'GRP', 'ARK', 'NIELES', 'UWAGI',
                  'PARCEL_AR', 'PARCEL_POW']

    def __init__(self, i, k, d):
        self.iface = i
        self.klu = k
        self.dzkat = d

        # katalog gdzie bedą zapisywane wszystkie warstwy i raporty
        # uzupelniany w metodzie generuj_warstwy
        self.kat = ''

        # slownik z obiektami PrzetworzKlu dla każdego parcelid z warswy
        # działek, całość zestawiana jest w metodzie zaladuj_strukture
        self.strukt = {}

        # lista parcelid, dla ktorych PrzetworzKlu zwróciło False w metodzie
        # is_valid() - raportowanie dla użytkownia, brak przetworzenia
        self.bledne = []

        self.lyrw = False  # warstwa wyjsciowa
        self.bledy_topo = []  # lista feats, ktore przecinaja sie z innymi
        self.iatr = False  # indeks pól w warstwie wyjsciowej
        self.county = ''  # kod wojewodztwa
        self.district = ''  # kod powiatu
        self.dz_nieles = []  # lista dzialek nielesnych

        # self.indeks = QgsSpatialIndex()
        self.sf = {}  # slownik z singleparts features w postaci{id: feature, }
        self.sl_sf_na_dzkat = {}  # slownik {PARCELID: [id1, id2, ..]}

        # sl z wartosciami klu i odpowiadajacymi mu au sq w postaci tablicy
        # {'RV': ['R', 'V'], ...}
        self.sl_klu = {}

        self.czas = znacznik()

        # [[baza, baza, ile wspolnych dzialek], ...] - patrz wczytaj_bazy
        self.bazy_powtorzone = []

        # wynik kroku Ls bez klasy z UZYTKI (None - krok nie wykonany),
        # patrz dodaj_ls_bez_klasy
        self.ls_bk = None

        self.kolumny_dz = [
            QgsField("COUNTY", QVariant.String, len=2),
            QgsField("DISTRICT", QVariant.String, len=2),
            QgsField("MUNICIP", QVariant.String, len=3),
            QgsField("COMMUNITY", QVariant.String, len=4),
            QgsField("PARCELNR", QVariant.String, len=20),
            QgsField("PARCELID", QVariant.String, len=50),
            QgsField("GRP", QVariant.String, len=2),
            QgsField("ARK", QVariant.String, len=12),
            QgsField("NIELES", QVariant.String, len=3),
            QgsField("UWAGI", QVariant.String, len=150),
            QgsField("PARCEL_AR", QVariant.Double, "double", 10, 4),
            QgsField("PARCEL_POW", QVariant.Double, "double", 10, 4),
        ]

        self.kolumny_ls = [
            QgsField("AU", QVariant.String, len=10),
            QgsField("SQ", QVariant.String, len=10),
            QgsField("SPRAWDZ", QVariant.String, len=254),
            QgsField("LANDID", QVariant.String, len=50),
            QgsField("LAND_AR", QVariant.Double, "double", 10, 4),
            QgsField("LAND_POW", QVariant.Double, "double", 10, 4),
        ]

    def pobierz_dane_od_uzytkownika(self):
        self.dd = PobierzDane(self.klu, self.dzkat)
        self.dd.exec_()

        if self.dd.kontynuuj:
            return True
        return False

    def przetworz(self):
        self.klu = QgsVectorLayer(self.dd.ui.lineEdit_klu.text(), 'klu', 'ogr')
        self.dzkat = QgsVectorLayer(self.dd.ui.lineEdit_dzkat.text(),
                                    'dz', 'ogr')

        self.klu.dataProvider().setEncoding('UTF-8')
        # sprawdzenie czy warstwy sa poprawne znajduje sie w metodzie
        # sprawdz_warunki ponizej, ktora powinna byc uruchomiona po tej.

        # w zaleznosci od platformy znajdz odpowiednie bazy taksatora
        if platform.system()[:3] == 'Win':
            self.bazy = glob.glob(
                os.path.join(self.dd.ui.lineEdit_bazy.text(),
                             '*.mdb'))
        else:
            self.bazy = glob.glob(
                os.path.join(self.dd.ui.lineEdit_bazy.text(),
                             '*.sqlite'))

        self.typ = self.dd.ui.comboBox_ident.currentText()[:3]
        if self.dd.ui.comboBox_ident.currentIndex() == IDENT_UZYTKI:
            self.typ = TYP_UZYTKI
        self.wl = self.dd.ui.comboBox_wlas.currentText()[:2]
        self.landid = self.dd.ui.comboBox_landid.currentText()
        self.sq = self.dd.ui.comboBox_sq.currentText()
        self.au = self.dd.ui.comboBox_au.currentText()

        self.wczytaj_bazy()

    def wczytaj_bazy(self):
        """Pobiera uzytki i wlasnosci ze wszystkich self.bazy i zapamietuje,
        ktore dzialki powtarzaja sie w wiecej niz jednej bazie (np. kopia
        bazy w tym samym katalogu) - patrz sprawdz_warunki."""
        self.uzytki = []
        self.wlasnosci = []
        # {PARCELID: pole ewid.} - dzialki w bazie bez klasouzytkow
        self.bez_klasouzytkow = {}
        widziane = {}  # {PARCELID: nazwa pierwszej bazy}
        pary = Counter()

        QgsMessageLog.logMessage(
            'Znaleziono bazy: '+', '.join(self.bazy),
            "Las-R",
            Qgis.Info
        )
        for baza in self.bazy:
            b = Baza(baza)
            if b.polacz():
                b.kapitaliki_w_klasach()
                b.napraw_area_use_myslnik()
                uzytki = b.uzytki()
                self.uzytki += uzytki
                self.wlasnosci += b.wlasnosci()
                self.bez_klasouzytkow.update(b.dzialki_bez_uzytkow())

                nazwa = os.path.basename(baza)
                for pid in {x[12] for x in uzytki}:
                    if pid in widziane:
                        pary[(widziane[pid], nazwa)] += 1
                    else:
                        widziane[pid] = nazwa
            else:
                QgsMessageLog.logMessage(
                    'Nie udało połączyć się z: ' + baza,
                    "Las-R",
                    Qgis.Warning
                )
                self.iface.messageBar().pushWarning(
                    'Uwaga',
                    'Nie udało się odczytać bazy: ' + baza
                )

        self.bazy_powtorzone = [
            [a, b, ile] for (a, b), ile in pary.most_common()]

    def przygotuj_tabele(self):
        QgsMessageLog.logMessage(
            'Przetwarzam dane z bazy danych...', 'Las-R', Qgis.Info
        )
        self.p = Przetworz(wymagaj_wlasnosci=False)
        self.p.dodaj_uzytki(self.uzytki)
        self.p.dodaj_wlasnosci(self.wlasnosci)
        self.p.przetworz_dzialki()
        self.p.przetworz_uzytkowanie()
        # dla GenerujRaport - dzialki DZKAT z baza bez klasouzytkow
        self.p.bez_klasouzytkow = getattr(self, 'bez_klasouzytkow', {})

    def sprawdz_warunki(self):
        """Sprawdza warstwy i bazy przed przetwarzaniem. Kazdy powod
        przerwania jest komunikowany uzytkownikowi."""
        if not self.klu.isValid() or not self.dzkat.isValid():
            return self._przerwij(
                'Nie udało się wczytać warstwy KLU albo DZKAT - sprawdź '
                'wskazane pliki.')

        brak = [x for x in self.POLA_DZKAT
                if x not in self.dzkat.fields().names()]
        if brak:
            return self._przerwij(
                'W warstwie DZKAT brakuje pól: ' + ', '.join(brak) +
                '. Przygotuj warstwę działek przed generowaniem Ls.')

        if not self.sprawdz_kolumny_wejscia():
            return False

        if not self.uzytki:
            return self._przerwij(
                'Nie odczytano żadnych użytków z baz w katalogu: ' +
                (self.dd.ui.lineEdit_bazy.text() or '(nie wskazano katalogu)')
            )

        if not self.wlasnosci:
            QgsMessageLog.logMessage(
                'Brak danych o właścicielach (puste V_ADDRESS) - Ls zostaną '
                'wygenerowane, ale opcja pomijania działek OP nic nie zmieni.',
                'Las-R', Qgis.Warning)
            self.iface.messageBar().pushWarning(
                'Uwaga', 'Baza nie ma danych o właścicielach (V_ADDRESS).')

        if not self.pytaj_o_powtorzone_bazy():
            return self._przerwij('Przerwano - popraw zawartość katalogu z '
                                  'bazami.')

        # sprawdz czy w dzkat nie ma zdublowanych wartosci w parcelid
        request = QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry
                                               ).setSubsetOfAttributes(
                                                   ['PARCELID'],
                                                   self.dzkat.fields()
                                               )
        policz = Counter([x['PARCELID'] for x in
                          self.dzkat.getFeatures(request)]).most_common()
        # puste PARCELID to tez blad, nawet jesli jest tylko jedno
        nad = [isNone(x[0]) for x in policz if x[1] > 1 or not isNone(x[0])]

        if len(nad) > 0:
            self.iface.messageBar().clearWidgets()
            self.iface.messageBar().pushMessage(
                'Uwaga',
                'Znaleziono zdublowanych działek w wartwie DZKAT: \n' +
                str(len(nad)) + '    (patrz log LAS-R)',
                Qgis.Critical,
                0
            )
            QgsMessageLog.logMessage(
                '   Znaleziono zdublowanych działek w shp: \n' +
                '(puste lista poniżej oznacza, niewypełnioną kolumnę '
                'PARCELID)\n' +
                '\n'.join(nad) + '\n---------------------',
                'Las-R',
                Qgis.Critical
            )
            return False

        return True

    def _przerwij(self, tresc):
        """Komunikat o przerwaniu (czysci tez pasek postepu). Zwraca False."""
        self.iface.messageBar().clearWidgets()
        self.iface.messageBar().pushMessage(
            'Uwaga', tresc, Qgis.Critical, 0)
        QgsMessageLog.logMessage(tresc, 'Las-R', Qgis.Critical)
        return False

    def sprawdz_kolumny_wejscia(self):
        """Czy wskazano istniejace kolumny warstwy wejsciowej."""
        pola = self.klu.fields().names()
        if self.typ == 'LAN':
            wybrane = [self.landid]
        elif self.typ == TYP_UZYTKI:
            wybrane = [self.au]
        else:
            wybrane = [self.au, self.sq]
        if [x for x in wybrane if x not in pola]:
            return self._przerwij(
                'Nie wskazano kolumn warstwy KLU w oknie startowym.')
        return True

    def pytaj_o_powtorzone_bazy(self):
        """Te same dzialki w kilku bazach dubluja rekordy Ls (np. kopia bazy w
        katalogu). Zwraca True, gdy mozna kontynuowac."""
        if not self.bazy_powtorzone:
            return True

        opis = '\n'.join(
            '{} i {}: {} działek'.format(*x)
            for x in self.bazy_powtorzone[:10])
        QgsMessageLog.logMessage(
            'Te same działki w kilku bazach:\n' + opis, 'Las-R', Qgis.Warning)

        okno = QMessageBox()
        okno.setIcon(QMessageBox.Warning)
        okno.setWindowTitle('Te same działki w kilku bazach')
        okno.setText(
            'Te same działki występują w kilku bazach z katalogu:\n\n' + opis +
            '\n\nJeśli to kopia bazy, przenieś ją z katalogu - zdublowane '
            'rekordy psują dopasowanie Ls.')
        kontynuuj = okno.addButton('Kontynuuj', QMessageBox.AcceptRole)
        okno.addButton('Przerwij', QMessageBox.RejectRole)
        okno.exec_()
        return okno.clickedButton() == kontynuuj

    def przygotuj_do_analizy(self):
        """ W zaleznosci od wyboru uzytkownika robimy dissolve po au i sq albo
        LANDID. Warstwa zrodlowa zostaje nietknieta - AU, SQ i KLU trafiaja do
        roboczej kopii w pamieci, ktora zastepuje self.klu. Obiekty bez AU
        dostaja 'xxx' i trafiaja do warstwy LS z uwaga "Brak w bazie"."""

        self.ustal_katalog_roboczy()

        wkb = QgsWkbTypes.displayString(
            QgsWkbTypes.multiType(self.klu.wkbType()))
        robocza = QgsVectorLayer(
            wkb + '?crs=' + self.klu.crs().authid() +
            '&field=AU:string(50)&field=SQ:string(50)'
            '&field=KLU:string(100)&index=yes', 'klu_robocza', 'memory')
        robocza.setCrs(self.klu.crs())

        # jezeli wybrano LANDID
        if self.typ == 'LAN':
            self.sq = 'SQ'
            self.au = 'AU'

        nowe = []
        bez_au = 0
        for f in self.klu.getFeatures():
            zau, zsq = '', ''
            if self.typ == 'LAN':
                if f[self.landid] in self.p.uzytki:
                    zsq = isNone(self.p.uzytki[f[self.landid]][1])
                    zau = isNone(self.p.uzytki[f[self.landid]][0])
                else:
                    zsq = 'xxx'
                    zau = 'xxx'
            else:
                # UZYTKI nie maja klasy - SQ uzupelniane pozniej z bazy, per
                # dzialka (PrzetworzKluTest.uzupelnij_sq_z_bazy)
                zsq = ''
                if self.typ != TYP_UZYTKI:
                    zsq = isNone(f[self.sq]).upper()
                zau = isNone(f[self.au])
                if not zau:
                    bez_au += 1
                    zsq = 'xxx'
                    zau = 'xxx'

            val_klu = zau + zsq

            # slownik, na podstawie ktorego dopiszemy kolumny po dissolvie
            if val_klu not in self.sl_klu:
                self.sl_klu[val_klu] = [zau, zsq]

            g = f.geometry()
            g.convertToMultiType()
            nf = QgsFeature(robocza.fields())
            nf.setAttributes([zau, zsq, val_klu])
            nf.setGeometry(g)
            nowe.append(nf)

        if bez_au:
            QgsMessageLog.logMessage(
                'Obiekty KLU bez AU: ' + str(bez_au) + ' - w wynikach mają '
                'AU i SQ = xxx.', 'Las-R', Qgis.Warning)

        robocza.dataProvider().addFeatures(nowe)
        robocza.updateExtents()
        self.klu = robocza

    def ustal_katalog_roboczy(self):
        """Katalog temp obok warstwy zrodlowej. Wywolywac, dopoki self.klu
        wskazuje plik (przed podmiana na kopie robocza)."""
        if getattr(self, 'tempkat', ''):
            return
        sciezka = self.klu.dataProvider().dataSourceUri().split("|")[0][:-4]
        self.kat = os.path.dirname(sciezka)
        self.tempkat = os.path.join(self.kat, 'temp')
        if not os.path.isdir(self.tempkat):
            os.mkdir(self.tempkat)

    def geop_przetworz(self):  # noqa
        """metoda wykonuje dissolve na warstwie klu nastepnie intersect z
        dzialkami, a potem rozbija wynik na singleparts, gotowe do analizy
        porownawczej z baza. Nie zwraca żadnej wartości"""
        import processing

        # utworz katalog temp w katalogu z warstwa
        self.ustal_katalog_roboczy()

        # v.dissolve
        alg_params = {
            'GRASS_MIN_AREA_PARAMETER': 0.1,
            'GRASS_OUTPUT_TYPE_PARAMETER': 0,
            'GRASS_REGION_PARAMETER': None,
            'GRASS_SNAP_TOLERANCE_PARAMETER': 0.05,
            'GRASS_VECTOR_DSCO': '',
            'GRASS_VECTOR_EXPORT_NOCAT': False,
            'GRASS_VECTOR_LCO': '',
            'column': 'KLU',
            'input': self.klu,
            'output': os.path.join(self.tempkat,
                                   '__klu_dissolve_' +
                                   self.czas + '.gpkg')
        }
        processing.run('grass7:v.dissolve', alg_params)

        templyr1 = QgsVectorLayer(
            os.path.join(self.tempkat, '__klu_dissolve_' + self.czas+'.gpkg'),
            'templyr_diss',
            'ogr')

        # wykonaj przeciecie z warstwa dzialek a nastepnie kontynuuj analize
        alg_params = {
            '-t': False,
            'GRASS_MIN_AREA_PARAMETER': 0.1,
            'GRASS_OUTPUT_TYPE_PARAMETER': 0,
            'GRASS_REGION_PARAMETER': None,
            'GRASS_SNAP_TOLERANCE_PARAMETER': 0.05,
            'GRASS_VECTOR_DSCO': '',
            'GRASS_VECTOR_EXPORT_NOCAT': False,
            'GRASS_VECTOR_LCO': '',
            'ainput': templyr1,
            'atype': 0,
            'binput': self.dzkat,
            'btype': 0,
            'operator': 0,
            'snap': 0.05,
            'output': os.path.join(
                self.tempkat, '__LS_multiparts_'+self.czas+'.gpkg')
        }
        processing.run('grass7:v.overlay', alg_params)

        ovrlyr = QgsVectorLayer(
            os.path.join(self.tempkat, '__LS_multiparts_'+self.czas+'.gpkg'),
            'templyr_ovr',
            'ogr')

        ovrlyr.dataProvider().setEncoding('UTF-8')

        # sprawdz czy warstwy zostały wygenerowane poprawnie
        if not ovrlyr.isValid():
            self.iface.messageBar().pushMessage(
                'BŁĄD',
                'Nie udało się poprawnie przetworzyc warstw...'
                ' Sprawdź czy masz uruchomionego qgisa z grass\'em',
                Qgis.Critical, 10
            )
            return False

        fnm = ovrlyr.dataProvider().fieldNameMap()
        ovrlyr.startEditing()
        for old, id in fnm.items():
            if old[:2] in ['a_', 'b_', ]:
                ovrlyr.renameAttribute(id, old[2:])

        # dodaj COMMUNITY i przelicz grass nie dodaje za dlugich pol
        ovrlyr.commitChanges()

        # dodaj 2 potrzebne kolumny i rozkoduj do nich dane z dissolva
        pola = [x.name() for x in ovrlyr.dataProvider().fields()]
        pola_dodaj = []
        if 'SQ' not in pola:
            pola_dodaj.append(QgsField("SQ", QVariant.String, len=10))
        if 'AU' not in pola:
            pola_dodaj.append(QgsField("AU", QVariant.String, len=10))
        if 'COMMUNITY' not in pola:
            pola_dodaj.append(QgsField("COMMUNITY", QVariant.String, len=4))

        if len(pola_dodaj) > 0:
            ovrlyr.startEditing()
            ovrlyr.dataProvider().addAttributes(pola_dodaj)
            ovrlyr.updateFields()
            ovrlyr.commitChanges()

        klu_fnm = ovrlyr.dataProvider().fieldNameMap()
        iau = klu_fnm['AU']
        isq = klu_fnm['SQ']
        icom = klu_fnm['COMMUNITY']

        sl_podm = {}
        for f in ovrlyr.getFeatures():
            zsq = 'xxx'
            zau = 'xxx'
            it = isNone(f['KLU'])
            if it:
                it = it.replace('?', 'Ł')

            if it in self.sl_klu:
                val = self.sl_klu[it]
                zsq = val[1]
                zau = val[0]

            sl = {iau: zau, isq: zsq}
            if isNone(f['COMMUNITY']):
                if 'PARCELID' in pola:
                    sl[icom] = isNone(f['PARCELID'])[7:10]

            sl_podm[f.id()] = sl

        for fid, sl in sl_podm.items():
            ovrlyr.dataProvider().changeAttributeValues({fid: sl})

        # narazie pomijamy automatyczne rozbicie na singlepartsy, algorytm nie
        # uwzględnia samoprzecinających się poligonów i przez to generuj
        # problemy
        processing.run("native:multiparttosingleparts", {
                       'OUTPUT': os.path.join(
                           self.tempkat,
                           '__LS_singleparts_'+self.czas+'.shp'),
                       # 'INPUT': os.path.join(
                       # self.tempkat, '__LS_multiparts_'+self.czas+'.shp'),
                       'INPUT': ovrlyr
                       })

        self.singleparts = QgsVectorLayer(
            os.path.join(self.tempkat, '__LS_singleparts_'+self.czas+'.shp'),
            'Ls_singleparts',
            'ogr')

        return True

    def zaladuj_strukture(self):
        """Metoda zestawia do słownika obiekty PrzetworzKlu dla każdej z
        działek
        """
        sl_dzkat = {}
        for feat in self.dzkat.getFeatures():
            sl_dzkat[feat['PARCELID']] = feat

        sl_single = {}
        for feat in self.singleparts.getFeatures():
            if feat['PARCELID'] not in sl_single:
                sl_single[feat['PARCELID']] = []
            sl_single[feat['PARCELID']].append(feat)

        for key, val in sl_dzkat.items():
            k = []
            if key in sl_single:
                k = sl_single[key]

            self.strukt[key] = PrzetworzKlu(val, k, self.p, self.wl)

    def przetworz_strukture(self):
        """ Metoda przetwarza strukturę wg ścieżki dla każdej z działki
        generując niezbędne dane do raportów oraz wynikowe klu do ostatecznych
        warstw.
        """
        for key, val in self.strukt.items():
            # jezeli uzytki nie sa valid - pomijamy raportujemy uzyszkodnikowi
            if not val.is_valid():
                self.bledne.append(key)
                continue

            trig = 0  # trig, jezeli jest jeden ls na calosci, badz juz dopis.
            val.przetworz()
            val.sprawdz_topologie()
            if not val.s_czy_dz_w_bazie():
                continue

            if val.s_czy_ls_na_calosci():
                trig = 1  # jeden ls na calosci dzialki, skopiowany z geom dz.

            if trig == 0:
                if val.s_czy_jeden_ls():
                    trig = 2  # jeden ls na calej dzialce - zlokalizowany

            if trig in [0, 2]:
                val.s_dopisz_uzyt()
                val.sprawdz_mikro()

            val.polacz_ostateczne()
            val.dopisz_uwagi_pow()

    def generuj_warstwy(self):
        """Generuje 3 ostateczne warstwy: ostateczne, do sprawdzenia, bledy i
        dodaje je do mapy
        """
        sciezka = self.dzkat.dataProvider().dataSourceUri().split("|")[0][:-4]
        self.kat = os.path.dirname(sciezka)
        crs = QgsCoordinateReferenceSystem("epsg:2180")

        # tablice z odpowiednimi featurami
        poprawne = []
        do_spr = []
        bledne = []

        # przygotuj warstwe poprawnych LS
        self.lyrls = QgsVectorLayer("MultiPolygon?crs=epsg:2180&index=yes",
                                    "LS_"+self.czas,
                                    "memory"
                                    )

        self.lyrls.startEditing()
        self.lyrls.dataProvider().addAttributes(
            self.kolumny_dz + self.kolumny_ls
        )
        self.lyrls.updateFields()

        # przygotuj warstwe do_spr
        self.lyrspr = QgsVectorLayer("MultiPolygon?crs=epsg:2180&index=yes",
                                     "LS_DO_SPRAWDZENIA__"+self.czas,
                                     "memory"
                                     )
        self.lyrspr.startEditing()
        self.lyrspr.dataProvider().addAttributes(
            self.kolumny_dz + self.kolumny_ls
        )
        self.lyrspr.updateFields()

        # przygotuj warstwe bledow
        self.lyrbl = QgsVectorLayer("MultiPolygon?crs=epsg:2180&index=yes",
                                    "LS_BLEDY_"+self.czas,
                                    "memory"
                                    )
        self.lyrbl.startEditing()
        self.lyrbl.dataProvider().addAttributes(
            self.kolumny_dz + self.kolumny_ls)
        self.lyrbl.updateFields()

        # wyciagnij ostateczne featurki
        for sit in self.strukt.values():
            p, s, b = sit.zwroc_ostateczne()
            poprawne += [x for x in p.values()]
            bledne += b
            do_spr += s

        # oblicz powierzchnie poly w warstwach bledów i do_spr
        for x in bledne:
            x['LAND_POW'] = round(x.geometry().area() / 10000, 4)
        for x in do_spr:
            x['LAND_POW'] = round(x.geometry().area() / 10000, 4)

        # dodaj do warstw
        self.dodaj_do_warstwy(self.lyrbl, bledne)
        self.dodaj_do_warstwy(self.lyrspr, do_spr)
        self.dodaj_do_warstwy(self.lyrls, poprawne)

        # zapisz zmiany do warstw w pamieci
        self.lyrls.commitChanges()
        self.lyrbl.commitChanges()
        self.lyrspr.commitChanges()

        QgsVectorFileWriter.writeAsVectorFormat(
            self.lyrls,
            os.path.join(self.kat, "LS_"+self.czas+".shp"),
            "UTF-8",
            crs,
            "ESRI Shapefile")

        self.lyrls = QgsVectorLayer(
            os.path.join(self.kat, "LS_"+self.czas+".shp"),
            "LS_"+self.czas,
            "ogr"
        )

        # sprawdz czy zapisaly się nam wszystkie featurki
        if self.lyrls.featureCount() == len(poprawne):
            QgsMessageLog.logMessage(
                "Warstwa  ls zapisana! "
                "(i nawet nic nie oszukałem na brakujących Featurach)",
                "Las-R",
                Qgis.Info)
        else:
            QgsMessageLog.logMessage(
                "Warstwa  ls zapisana! "
                "(QGIS naciął użyszkodnika na "+str(abs(
                    self.lyrls.featureCount()-len(poprawne))) +
                ' Featury) - dodaję do ostatecznej warstwy'
                '\nPamiętaj, że pominięte mogą zostać poligony z xx w AU i SQ',
                "Las-R",
                Qgis.Warning)

            # request = QgsFeatureRequest().setFlags(
            #     QgsFeatureRequest.NoGeometry).setSubsetOfAttributes(
            #         ['LANDID'],
            #         self.lyrls.fields()
            #     )

            # spróbuj dopisać do warstwy brakujące featurki (limit prób -
            # warstwa, która odrzuca obiekty, nie może zawiesić QGIS-a)
            braki = []
            for _proba in range(3):
                if self.lyrls.featureCount() >= len(poprawne):
                    braki = []
                    break
                wpisane = {x['LANDID'] for x in self.lyrls.getFeatures()}
                braki = [x for x in poprawne if x['LANDID'] not in wpisane]
                if not braki:
                    break
                self.lyrls.startEditing()
                self.lyrls.dataProvider().addFeatures(braki)
                self.lyrls.commitChanges()

            if braki and self.lyrls.featureCount() < len(poprawne):
                QgsMessageLog.logMessage(
                    "Nie zapisano Ls: " +
                    '\n'.join([str(x['LANDID']) for x in braki]),
                    "Las-R",
                    Qgis.Critical)
                self.iface.messageBar().pushWarning(
                    'Uwaga',
                    'Nie zapisano wszystkich Ls w warstwie (patrz log LAS-R).')

        # Przelicz powierzchnie graficzna - zmienia sie ze wzg na uklad wsp
        self.lyrls.startEditing()
        pow_ind = self.lyrls.dataProvider().fieldNameIndex('LAND_POW')
        for feat in self.lyrls.getFeatures():
            self.lyrls.dataProvider().changeAttributeValues(
                {feat.id(): {pow_ind: feat.geometry().area()/10000}}
            )
            # gpopr = usun_wasy(gtemp)
            # self.lyrls.changeGeometry(feat.id(), gpopr)
        self.lyrls.commitChanges()

        # uzupelnij o dane z bazy
        self.__uzupelnij_inne_ls(self.lyrbl)
        self.__uzupelnij_inne_ls(self.lyrspr)

        # usun zbedne kolumny z warstwy z bledami i feat do spr
        # do_usun = [k for k, v in enumerate(self.kolumny_dz + self.kolumny_ls)
        #            if v.name() not in [
        #                'SQ', 'AU', 'PARCELID', 'SPRAWDZ', 'LAND_POW', ]
        #            ]
        # zostaw strukture rozbudowana w tabeli atrybutuw - MAREK
        # self.lyrspr.dataProvider().deleteAttributes(do_usun)
        # self.lyrbl.dataProvider().deleteAttributes(do_usun)

        QgsVectorFileWriter.writeAsVectorFormat(
            self.lyrbl,
            os.path.join(self.kat, "LS_BLEDY_"+self.czas+".shp"),
            "UTF-8",
            crs,
            "ESRI Shapefile")

        print("Warstwa błędów ls zapisana!")
        QgsMessageLog.logMessage("Warstwa błędów ls zapisana!", "Las-R",
                                 Qgis.Info)
        self.lyrbl = self.iface.addVectorLayer(
            os.path.join(self.kat,
                         "LS_BLEDY_"+self.czas+".shp"),
            "LS_BLEDY_"+self.czas,
            "ogr"
        )

        QgsVectorFileWriter.writeAsVectorFormat(
            self.lyrspr,
            os.path.join(self.kat, "LS_DO_SPRAWDZENIA_"+self.czas+".shp"),
            "UTF-8",
            crs,
            "ESRI Shapefile")

        print("Warstwa do sprawdzenia zapisana!")
        QgsMessageLog.logMessage("Warstwa do sprawdzenia zapisana!",
                                 "Las-R",
                                 Qgis.Info)
        self.lyrspr = self.iface.addVectorLayer(
            os.path.join(self.kat, "LS_DO_SPRAWDZENIA_"+self.czas+".shp"),
            "LS_DO_SPRAWDZENIA_"+self.czas,
            "ogr"
        )

        # dodaj warstwy do ramki
        QgsProject.instance().addMapLayer(self.lyrbl)
        QgsProject.instance().addMapLayer(self.lyrls)
        QgsProject.instance().addMapLayer(self.lyrspr)

        print("Warstwa Ls zapisana!")
        QgsMessageLog.logMessage("Warstwa Ls zapisana!",
                                 "Las-R",
                                 Qgis.Info)

    def generuj_raport(self):
        """Generuje raport na podstawie danych zebranych ze słowników uwagi
        dla każdej z działek, zapisuje go na dysku i pyta użytkownika czy chce
        go wyświetlić w jego edytorze tekstu.
        """
        raport = GenerujRaport(self.strukt, self.wl, self.p, self.bledne)
        raport.zestaw_dane()
        raport.dolacz_ls_bez_klasy(self.ls_bk)
        rap_out = raport.generuj_raport()
        self.bez_klas_dzkat = [pid for pid, _ in raport.bez_klasouzytkow]

        self.rap_sc = os.path.join(
            self.kat, '..', "ls_raport_"+self.czas+".txt")

        plik = open(self.rap_sc, 'w', encoding='cp1250')
        plik.write(rap_out)
        plik.close()

    def dodaj_ls_bez_klasy(self):
        """Ls bez klasy (w bazie PID.Ls, puste SQ) nie ma w KLU. Jesli sa w
        bazie i brak ich w LS_<czas> - pyta, czy przygotowac je z warstwy
        UZYTKI (przeciecie z DZKAT minus Ls z klasa z LS_<czas>, bez wasow i
        szumu), patrz przygotuj_ls_bez_klasy. Wynik w self.ls_bk do raportu."""
        if self.typ == TYP_UZYTKI:
            return  # Ls bez klasy przygotowane juz z UZYTKI w glownym kroku
        lyrls = getattr(self, 'lyrls', None)
        if lyrls is None or not lyrls.isValid():
            return
        w_ls = {x['LANDID'] for x in lyrls.getFeatures(
            QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry)
            .setSubsetOfAttributes(['LANDID'], lyrls.fields()))}
        cele = ls_bk.ls_bez_klasy_do_przygotowania(self.p, self.wl, w_ls)
        if not cele:
            return

        odp = QMessageBox.question(
            self.iface.mainWindow(), 'Ls bez klasy',
            'Wykryto również użytki Ls bez klasy: ' + str(len(cele)) +
            ' (są w bazie, nie ma ich w KLU).\n\n'
            'Przygotować je dodatkowo z warstwy UZYTKI?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if odp != QMessageBox.Yes:
            return

        kat_klu = os.path.dirname(self.dd.ui.lineEdit_klu.text() or '')
        uzytki, pole_au = ls_bk.znajdz_warstwe_uzytki(kat_klu)
        if uzytki is None:
            QgsMessageLog.logMessage(
                'Ls bez klasy: brak warstwy UZYTKI (z polem AU/G5OFU/OFU) w '
                'projekcie i pliku UZYTKI.shp obok KLU - krok pominięty.',
                'Las-R', Qgis.Warning)
            self.iface.messageBar().pushWarning(
                'Uwaga', 'Nie znaleziono warstwy UZYTKI - Ls bez klasy nie '
                'zostały przygotowane.')
            return

        QgsMessageLog.logMessage(
            'Ls bez klasy: warstwa ' + uzytki.name() + ' (pole ' + pole_au +
            ')', 'Las-R', Qgis.Info)
        self.ls_bk = ls_bk.przygotuj(cele, self.dzkat, lyrls, uzytki,
                                     pole_au, self.p)

    def dodaj_do_warstwy(self, lyr, feats):
        """Dodaje obiekty do warstwy w pamieci. Warstwa memory odrzuca obiekt
        ze zbyt dlugim tekstem, wiec tekst jest skracany do dlugosci pola (z
        wpisem do logu), a odrzucenie z innego powodu jest zglaszane."""
        dlugosci = {x.name(): x.length() for x in lyr.dataProvider().fields()
                    if x.type() == QVariant.String and x.length() > 0}
        for f in feats:
            for nazwa, dl in dlugosci.items():
                wart = f[nazwa]
                if isinstance(wart, str) and len(wart) > dl:
                    QgsMessageLog.logMessage(
                        lyr.name() + ': skrócono ' + nazwa + ' dla ' +
                        str(f['PARCELID']) + ': ' + wart,
                        'Las-R', Qgis.Warning)
                    f[nazwa] = wart[:dl]

        przed = lyr.dataProvider().featureCount()
        lyr.dataProvider().addFeatures(feats)
        odrzucone = len(feats) - (lyr.dataProvider().featureCount() - przed)
        if odrzucone > 0:
            QgsMessageLog.logMessage(
                lyr.name() + ': nie dodano obiektów: ' + str(odrzucone) + '\n' +
                '\n'.join(lyr.dataProvider().errors()),
                'Las-R', Qgis.Critical)
            self.iface.messageBar().pushWarning(
                'Uwaga',
                lyr.name() + ': nie dodano obiektów: ' + str(odrzucone) +
                ' (patrz log LAS-R).')

    def __uzupelnij_inne_ls(self, lyr):
        """Uzupełnia warstwy ls do sprawdzenia oraz bledow o dane z bazy danych
        i warstwy dzielk w celu latwego wkopiowania danych do wlasciwej
        warstwy Ls
        """

        lyr.startEditing()
        fnm = lyr.dataProvider().fieldNameMap()

        slg = {}
        for feat in lyr.getFeatures():
            lid = isNone(feat['PARCELID']) + '.' + \
                isNone(feat['AU']) + isNone(feat['SQ']).upper()

            # ADR_ADM
            sl = {fnm['LANDID']: lid,
                  fnm['COUNTY']: lid[:2],
                  fnm['DISTRICT']: lid[2:4],
                  fnm['MUNICIP']: lid[4:7],
                  fnm['COMMUNITY']: lid[7:11],
                  }

            # PARCELNR
            sl[fnm['PARCELNR']] = feat['PARCELID'].split('.')[-1]

            # LAND_AR
            if lid in self.p.uzytki:
                sl[fnm['LAND_AR']] = self.p.uzytki[lid][2]

            request = QgsFeatureRequest(QgsExpression(
                "PARCELID='"+str(feat['PARCELID'])+"'")).setFlags(
                QgsFeatureRequest.NoGeometry).setSubsetOfAttributes(
                    ['PARCELID', 'GRP', 'PARCEL_AR', 'PARCEL_POW', 'ARK', ],
                    self.dzkat.fields())
            dzs = {x['PARCELID']: [x['GRP'], x['PARCEL_AR'], x['PARCEL_POW'],
                                   x['ARK'],
                                   ]
                   for x in self.dzkat.getFeatures(request)}

            if len(dzs) > 0:
                sl[fnm['GRP']] = dzs[feat['PARCELID']][0]
                sl[fnm['PARCEL_AR']] = dzs[feat['PARCELID']][1]
                sl[fnm['PARCEL_POW']] = dzs[feat['PARCELID']][2]
                sl[fnm['ARK']] = dzs[feat['PARCELID']][3]

            slg[feat.id()] = sl

        # uaktualnij
        lyr.dataProvider().changeAttributeValues(slg)
        lyr.commitChanges()


class PrzetworzKlu(object):
    def __init__(self, d, k, p, wl='OF'):
        # d-feature z analizowana dzialka i struktura pol zgodna ze skryptem
        # k-tablica z featurami klu na tej dzialce, wszystkie musza byc
        # przykryte przez poligon dzialki, oraz byc singlepart
        # p - przetworzona baza przez klase Przetworz
        # wl - typ własności działek jaki interesuje uzytkownika ('OF', 'Ws')
        self.dz = d
        self.klus = k
        # wskaznik do slownikow na podstawie bazy
        self.p = p
        self.wl = wl

        # kolejnosc id w poszczegolnych warstwach w celu zapewnienia spojnosci
        # danych, wymagane przy tworzeniu nowych featurow
        self.fid = 0

        # nazwy pol przetrzymujacych uzytki
        self.sq = 'SQ'
        self.au = 'AU'

        # tablica z polami, ktore maja znajdowac sie w ostatecznych danych
        # zwracanych uzytkownikowi, dodaje sie je metodą add_fields
        self.fields_def = [
            # QgsField('PARCELID', QVariant.String, len=30),
            # QgsField('AU', QVariant.String, len=10),
            # QgsField('SQ', QVariant.String, len=10),
            # QgsField('SPRAWDZ', QVariant.String, len=230),
            QgsField("COUNTY", QVariant.String, len=2),
            QgsField("DISTRICT", QVariant.String, len=2),
            QgsField("MUNICIP", QVariant.String, len=3),
            QgsField("COMMUNITY", QVariant.String, len=4),
            QgsField("PARCELNR", QVariant.String, len=20),
            QgsField("PARCELID", QVariant.String, len=50),
            QgsField("GRP", QVariant.String, len=2),
            QgsField("ARK", QVariant.String, len=12),
            QgsField("NIELES", QVariant.String, len=3),
            QgsField("UWAGI", QVariant.String, len=150),
            QgsField("PARCEL_AR", QVariant.Double, "double", 10, 4),
            QgsField("PARCEL_POW", QVariant.Double, "double", 10, 4),
            QgsField("AU", QVariant.String, len=10),
            QgsField("SQ", QVariant.String, len=10),
            QgsField("SPRAWDZ", QVariant.String, len=254),
            QgsField("LANDID", QVariant.String, len=50),
            QgsField("LAND_AR", QVariant.Double, "double", 10, 4),
            QgsField("LAND_POW", QVariant.Double, "double", 10, 4),
        ]

        # PARCELID wyciagniety z dzialki w metodzie przetworz
        self.pid = ''

        # slownik z uzytkami na dzialce i zsumowanymi powierzchniami, obliczany
        # w metodzie przetworz
        # sl = {LANDID: 4,3222, LANDID: 0.0002, ....}
        self.sl_klus_pow = {}

        # slownik z featurami pogrupowanymi po LANDID, w postaci:
        # obliczany w metodzie przetworz
        # sl = {LANDID: [f1, f2, f3], LANDID2: [f4, f5,...],}
        self.sl_klus_grupy = {}

        # poprawne klu
        self.klus_popr = []  # KLU, wstępnie przetworzone, sprawdzone mikro,
        #                      dopisane z bazy
        self.klus_bledy = []  # tabel z featurami sklasyfikowanymi jako bledy
        self.klus_do_spr = []  # lista z featurami do sprawdzenia
        self.poprawne = {}  # ostateczne poprawne/przetworzone KLU do zwrotu
        #                     w postaci slownika { LANDID: feat, ...}

        # tabela z rozbieznosciam powierzchniowymi, w postaci [LANDID, LANDID]
        self.rozb_pow = []

        # tabela z brakujacymi ls na dzialce, wg bazy,
        # w postaci [LANDID, LANDID]
        self.braki_warstwa = []

        # tabela z przetworzonymi id klu
        # w postaci [1, 22, 11, ...]
        self.klus_id_przetworzone = []

        # tablica z uwagami do raportu, grupowana wg skrotow ponizej:
        # pow - rozbieznosc powierzchni miedzy baza a grafika   OK
        #      {  landid: [pow graf, pow bazy], ... }
        # podmsq - podmieniony SQ w Ls, dostosowany do bazy     OK
        #       {landid: [sq przed, sq po], ...}
        # podmau - podmieniony AU, dostosowany do bazy          OK
        #       landid: [au przed, au po]
        # brakb - brak uzytku w bazie, jest w grafice           OK
        #       [landid, landid]
        # brakg - brak uzytku w grafice, jest w bazie
        #       [landid, landid]
        # brakdzb - brak dzkat w bazie, jest w grafice          OK
        #       True/False
        # mikro - mikroluz do usuniecia przez uzytkownika,      OK
        #       generowane jako nowa warstwa z uwagami
        #       [landid, landid, ... ]
        # dubb - zdublowane ls, klu w bazie                     OK
        #       [landid, landid, ...]
        # podm - ls z podmieniona grafika na kontur z dzialki   OK
        #       (tylko przy 1 ls)
        #       True/False
        # op - dzialka z wlasnoscia OP                          OK
        #       True/False
        # opif - dzialka z wlasnoscia OPiF                      OK
        #       True/False
        #
        self.uwagi = recursivedefaultdict()

        # ustaw najistotniejsze tablic i wartości w uwagach
        self.uwagi['mikro'] = []
        self.uwagi['pow'] = {}
        self.uwagi['dubb'] = []
        self.uwagi['brakdzb'] = []
        self.uwagi['brakb'] = []
        self.uwagi['op'] = False
        self.uwagi['podm'] = False
        self.uwagi['opif'] = False

        # True jezeli na dzialce nie ma zadnych klu
        self.bez_uzytkow = False

    def nazwa_sq_au(self, s, a):
        self.sq = s
        self.au = a

    def is_valid(self):
        if self.dz.geometry().wkbType() not in [QgsWkbTypes.Polygon,
                                                QgsWkbTypes.MultiPolygon]:
            return False

        if 'PARCELID' not in [x.name() for x in
                              self.dz.fields().toList()]:
            return False

        # jezeli na dzialce sa zadeklarowane klus, sprawdz poprawnosc
        if len(self.klus) > 0:
            if len([y for y in ['PARCELID', self.sq, self.au] if y in
                    [x.name() for x in self.klus[0].fields().toList()]]) != 3:
                return False

            # jezeli na dzialce znajduja sie uzytki z innej dzialki
            if set([self.dz['PARCELID']]) != set([x['PARCELID']
                                                  for x in self.klus]):
                return False

        return True

    def przetworz(self):
        """ Ustawia self.pid w obiekcie oraz oblicza slowniki dla powierzchni i
        liczby uzytkow na dzialce, wykorzystywane potem w analizie mikro oraz
        usuwaniu niepotrzebnych urzytkow"""
        self.pid = self.dz['PARCELID']

        # klucze wlasnosci sa bez wojewodztwa i powiatu (GGGOOOO.NR)
        if self.pid[4:] in self.p.dz_op:
            self.uwagi['op'] = True

        if self.pid[4:] in self.p.dz_opif:
            self.uwagi['opif'] = True

        # oblicz sumaryczna powierzchnie dla uzytku na dzialce, sumujac
        # wszystkie multipoligony
        if len(self.klus) == 0:
            self.bez_uzytkow = True
            return False

        landids = [self.stworz_landid(x) for x in self.klus]
        self.sl_klus_pow = {lid: 0 for lid in landids}
        self.sl_klus_grupy = {lid: [] for lid in landids}
        for lid, f in zip(landids, self.klus):
            self.sl_klus_pow[lid] += round(f.geometry().area()/10000, 4)
            self.sl_klus_grupy[lid].append(f)

        # lista zdublowanych ls w bazie na tej dzialce
        self.uwagi['dubb'] = self.p.ls_podwojne_by_pid.get(self.pid, [])

        return True

    def sprawdz_topologie(self):
        """Metoda sprawdza czy klu nakladaja sie na siebie, w przypadku gdy
        jeden z poligonow jest przykryty przez inny wiekszy, ten mniejszy
        jest klasyfikowany jako blad i przerzucany do warstwy bledow i pomijany
        w dalszej obrobce. Jezeli dwa poligony nachodza na siebie tylko troche
        ich czesc wspolna jest dodana do warstwy bledow jako do sprawdzenia"""

        if len(self.klus) < 2:
            return

        self.do_usun = []

        idx = QgsSpatialIndex()
        fid_to_pos = {}
        for pos, f in enumerate(self.klus):
            idx.insertFeature(f)
            fid_to_pos[f.id()] = pos

        for i, klu_i in enumerate(self.klus):
            kandydaci = idx.intersects(klu_i.geometry().boundingBox())
            for fid in kandydaci:
                j = fid_to_pos[fid]
                if j <= i:
                    continue
                if klu_i.geometry().intersects(self.klus[j].geometry()):
                    inter = klu_i.geometry().intersection(
                        self.klus[j].geometry())
                    if round(inter.area(), 3) < 0.1:
                        pass
                    else:
                        try:
                            du, ds = self.s_topo_inter(i, j, inter)
                            self.klus_do_spr += ds
                        except:  # nopep8
                            QgsMessageLog.logMessage(
                                'Nieudane sprawdzenie topo: ' + self.pid,
                                'Las-R'
                            )

        self.s_do_usuniecia(self.do_usun)

    def s_do_usuniecia(self, do_usun, uw='przecina się z innym'):
        """Metoda usuwa z tabeli klus przekazane w tabeli f.id() i kopiuje
        je z odpowiednia struktura do tabeli klus_bledy, o ile uwaga nie
        jest rowna OK, wtedy dany featurek jest tylko usuwany z tabeli klus
        """

        # usun z listy klus featurki sklasyfikowane jako bledy
        self.do_usun = sorted(list(set(do_usun)), reverse=True)
        for i in self.do_usun:
            if uw != 'OK':
                f = self.new_feat(au=self.klus[i]['AU'],
                                  sq=self.isNone(self.klus[i]['SQ']),
                                  uw='nakłada się z innym')
                f.setGeometry(self.klus[i].geometry())
                self.klus_bledy.append(f)

            del self.klus[i]

    def s_topo_inter(self, i, j, inter):  # noqa
        """Metoda sprawdza, ktorego z idealnie nakladajacych sie poligonow
        wybrac do usuniecia z przyszlych analiz"""

        feat_do_spr = []  # tabela z przecieciem jako featurem do sprawdzenia
        inter_area = round(inter.area(), 3)

        # jezeli ktory z klus ma powierzchnie mniejsza niz 21 m2 zostawiamy
        # sprawdzanie nakladan, zajmie sie tym klasa sprawdzania mikrouzytkow
        if min([round(self.klus[i].geometry().area(), 3),
                round(self.klus[j].geometry().area(), 3)]) < 21:
            return

        landid_i = self.pid + '.' + \
            self.klus[i][self.au] + \
            self.isNone(self.klus[i][self.sq])
        landid_j = self.pid + '.' + \
            self.klus[j][self.au] + \
            self.isNone(self.klus[j][self.sq])

        # powierzchnia przeciecia jest taka sama jak
        # powierzchnia obu klu
        if round(self.klus[i].geometry().area(), 3) == \
                inter_area and \
                round(self.klus[j].geometry().area(), 3) == \
                inter_area:

            # jezeli oba sa w bazie wybieramy nielesnego
            if landid_i in self.p.uzytki and landid_j in \
                    self.p.uzytki:

                # jezeli tylko jeden z klu jest w bazie, to go
                # zostawiamy
                if self.klus[i][self.au] != 'Ls' and \
                        self.klus[j][self.au] == 'Ls':
                    self.do_usun.append(i)
                elif self.klus[j][self.au] != 'Ls' and \
                        self.klus[i][self.au] == 'Ls':
                    self.do_usun.append(j)

                # jezeli oba powyzsze sa ls-ami, niech uzytkownik zdecyduje
                else:
                    f = self.new_feat(
                        uw='nałożone poligony o tym samym kształcie')
                    f.setGeometry(inter)
                    feat_do_spr.append(f)

            elif landid_i in self.p.uzytki and landid_j not in \
                    self.p.uzytki:
                self.do_usun.append(j)

            elif landid_i not in self.p.uzytki and landid_j in \
                    self.p.uzytki:
                self.do_usun.append(i)

        # powierzchnia jednego badz drugiego jest taka sama jak przeciecia
        elif round(self.klus[i].geometry().area(), 3) == inter_area:
            # jezeli uzytek jest w bazie to usuwamy albo do sprawdzenia
            if landid_i in self.p.uzytki:
                if len(self.sl_klus_grupy[landid_i]) > 1:
                    self.do_usun.append(i)
                else:
                    f = self.new_feat(
                        uw='nałożona część poligonu, na inny cały')
                    f.setGeometry(inter)
                    feat_do_spr.append(f)

            # jak uzytku nie ma w bazie to do usuniecia
            else:
                self.do_usun.append(i)

        elif round(self.klus[j].geometry().area(), 3) == inter_area:
            # jezeli uzytek jest w bazie to usuwamy albo do sprawdzenia
            if landid_j in self.p.uzytki:
                if len(self.sl_klus_grupy[landid_j]) > 1:
                    self.do_usun.append(j)
                else:
                    f = self.new_feat(
                        uw='nałożona część poligonu, na inny cały')
                    f.setGeometry(inter)
                    feat_do_spr.append(f)

            # jak uzytku nie ma w bazie to do usuniecia
            else:
                self.do_usun.append(j)

        # oba poligony przecinaja sie na czesci swoich powierzchni, uzytkownik
        # musi zdecydowac ktora granica przebiegu jest właściwa
        else:
            f = self.new_feat(
                uw='nałożona część poligonów')
            f.setGeometry(inter)
            feat_do_spr.append(f)

        return self.do_usun, feat_do_spr

    def s_czy_dz_w_bazie(self):
        self.uwagi['brakdzb'] = False
        if self.pid in self.p.dzialki.keys():
            return True

        return False

    def s_czy_ls_na_calosci(self):
        """Metoda sprawdza czy uzytek znajduje sie na calej dzialce, jest jeden
        w zbiorze uzytkow w bazie, jezeli tak to podmienia jego grafike na
        kontur dzialki"""

        self.uwagi['podm'] = False
        if self.pid in self.p.sl_pow_ls_dzkat:
            if self.p.sl_pow_ls_dzkat[self.pid][0] == \
                    self.p.sl_pow_ls_dzkat[self.pid][1]:
                f = self.new_feat(au='Ls', sq=self.p.sl_ls_na_dz[self.pid][0])
                f.setGeometry(self.dz.geometry())
                self.klus_popr.append(f)
                self.uwagi['podm'] = True
                self.klus = []
                return True
        return False

    def s_czy_jeden_ls(self):  # noqa
        """Metoda sprawdza czy w bazie jest jeden ls, jezeli tak, sprawdza czy
        na dzialce znajduje sie jeden ls o tej samej klasie"""
        # sprawdz czy w bazie znajduje sie tylko jeden ls na dzewid
        if self.pid not in self.p.sl_ls_na_dz:
            return False
        if len(self.p.sl_ls_na_dz[self.pid]) > 1:
            return False

        # jeżeli na dzialce jest wiecej niz jedna klasa uzytkow w graf, ale
        # jeden ls - w ktorym sprawdzimy sq czy jest zgodny z baza
        if len(self.sl_klus_grupy.keys()) > 1 and \
                len(set([x.split('.')[-1] for x in self.sl_klus_grupy.keys()
                         if x.split('.')[-1][:2] == 'Ls'])) == 1:
            pass
        # jezeli na dzialce w graf jest jeden uzytek - niekoniecznie ls -
        # sprawdzimy czy przypadkiem nie jest to nieprzemianowany Ls
        elif len(self.sl_klus_grupy.keys()) == 1:
            pass
        else:
            return False

        self.do_usun = []
        for ii, klu in enumerate(self.klus):
            uw = ''  # uwagi do wpisania do warstwy
            trig = False  # czy dodać uzupelniony Ls

            # stworz landid poprawny i zgodny z baza
            landid = self.pid + '.Ls' + self.p.sl_ls_na_dz[self.pid][0]

            if len(set([x for x in self.sl_klus_pow.keys()
                        if x.split('.')[-1][:2] == 'Ls'])) == 1:
                # jezeli jest Ls ale ma inna klase - podmien SQ i dodaj do
                # raportu rozbieznosci
                if klu['AU'] == 'Ls' and \
                        klu['SQ'] != self.p.sl_ls_na_dz[self.pid][0]:

                    self.uwagi['podmsq'][landid] = [
                        self.isNone(klu['SQ']),
                        self.isNone(self.p.sl_ls_na_dz[self.pid][0]),
                    ]
                    # jedyny Ls w grafice (warunek wyzej)
                    stary = [x for x in self.sl_klus_pow.keys()
                             if x.split('.')[-1][:2] == 'Ls'][0]

                    # pow rejestrowa
                    dod = ''
                    if stary in self.p.uzytki:
                        dod = round(self.p.uzytki[stary][2], 4)
                    self.uwagi['podmsq'][landid].append(str(dod))

                    # pow graficzna z uzytku
                    dod = ''
                    if stary in self.sl_klus_pow:
                        dod = round(self.sl_klus_pow[stary], 4)
                    self.uwagi['podmsq'][landid].append(str(dod))

                    uw = 'Podmieniono SQ na zgodny z bazą; '
                    trig = True

            # jezeli na dzialce jest tylko jeden inny uzytek, podmien na
            # brakujacy ls, o ile nie jest bledem topo
            elif len(set([x for x in self.sl_klus_pow.keys()])) == 1:
                # nie przetwarzaj jeżeli na dz w bazie jest wiecej
                # niz 1 uzytek...
                if self.pid in self.p.sl_ile_uzytkow_na_dzialce:
                    if self.p.sl_ile_uzytkow_na_dzialce[self.pid] != 1:
                        continue

                self.uwagi['podmau'][landid] = [
                    klu['AU'] + self.isNone(klu['SQ']),
                    'Ls' + self.p.sl_ls_na_dz[self.pid][0]
                ]
                stary = list({x for x in self.sl_klus_pow.keys()})[0]

                # pow rejestrowa
                dod = ''
                if stary in self.p.uzytki:
                    dod = round(self.p.uzytki[stary][2], 4)
                self.uwagi['podmau'][landid].append(str(dod))

                # pow graficzna z uzytku
                dod = ''
                if stary in self.sl_klus_pow:
                    dod = round(self.sl_klus_pow[stary], 4)

                self.uwagi['podmau'][landid].append(str(dod))

                uw = 'Podmieniono AU i SQ na zgodny z bazą; '
                trig = True

            if trig:
                f = self.new_feat('Ls',
                                  self.p.sl_ls_na_dz[self.pid][0],
                                  uw=uw)
                f.setGeometry(klu.geometry())
                self.klus_popr.append(f)
                self.do_usun.append(ii)

                # pokaz userowi ze ma sprawdzic tego klu czy jest poprawny
                if uw == 'Podmieniono AU i SQ na zgodny z bazą; ':
                    self.klus_do_spr.append(f)

        self.s_do_usuniecia(self.do_usun, 'OK')
        return True

    def s_dopisz_uzyt(self):
        """Metoda dopisuje do wszystkich klu w tablicy klus, dane z bazy i
        uwagi, i przerzuca je do tablicy klus_popr, z odpowiednimi adnotacjami
        """

        self.do_usun = []
        for ii, klu in enumerate(self.klus):
            landid = self.pid + '.' + \
                klu['AU'] + \
                self.isNone(klu['SQ'])

            uw = ''
            dop1 = klu[self.au]
            dop2 = klu[self.sq]
            if landid not in self.p.uzytki:
                uw = 'Brak w bazie; '

                # dopisz landid do tablicy uwag
                if 'brakb' not in self.uwagi:
                    self.uwagi['brakb'] = []
                if landid not in self.uwagi['brakb']:
                    self.uwagi['brakb'].append(landid)

            else:
                dop1 = self.p.uzytki[landid][0]
                dop2 = self.p.uzytki[landid][1]

            f = self.new_feat(au=dop1, sq=dop2, uw=uw)
            f.setGeometry(klu.geometry())
            self.klus_popr.append(f)
            self.do_usun.append(ii)

        # usun dopisane uzytki z puli klu
        self.s_do_usuniecia(self.do_usun, 'OK')

    def add_fields(self, new_fields):
        """ Metoda dodająca pola, które mają się znaleźć w ostatecznej wersji
        każdego feat, zwracanego użytkownikowi. Jeżeli pola nie zostaną podane
        klasa będzie korzystała ze zdefiniowanych na początku niezbędnych pól,
        które są wymagane do działania: [AU, SQ, PARCELID, SPRAWDZ].

        Przekazywana tabela powinna wyglądać: [QgsField(), QgsField(), ...]
        """
        # sprawdz czy podne pola zawieraja niezbędne minimum:
        policz_niezb = len([x.name() for x in new_fields if x.name() in
                            [y.name() for y in self.fields_def]
                            ])

        if policz_niezb != len(self.fields_def):
            return False

        self.fields_def = new_fields

    def new_feat(self, au=False, sq=False, uw=False):
        f = QgsFeature(self.fid)
        self.fid += 1
        fds = QgsFields()
        for fi in self.fields_def:
            fds.append(fi)

        f.setFields(fds)
        f.setAttribute(f.fieldNameIndex('PARCELID'), self.pid)
        if au:
            f.setAttribute(f.fieldNameIndex('AU'), au)
        if sq:
            f.setAttribute(f.fieldNameIndex('SQ'), sq)
        if uw:
            f.setAttribute(f.fieldNameIndex('SPRAWDZ'), uw)
        return f

    def stworz_landid(self, f):
        """metoda tworzy LANDID na podstawie danych podanego feature'a"""
        return f['PARCELID'] + '.' + self.isNone(f['AU']) + \
            self.isNone(f['SQ'])

    def isNone(self, a):
        if isinstance(a, str):
            a = a.strip()
        if a in [None, 'NULL', '', ]:
            return ''
        elif isinstance(a, QVariant):
            if a.isNull():
                return ''
            else:
                return str(a).strip()
        else:
            return a

    def sprawdz_mikro(self):
        """ Metoda sprawdza czy w uzupełnionej tabeli klus_popr znajdują się
        jakieś mikroużytki a następnie sprawdza czy da się je usunąć automaty-
        cznie. Jeżeli nie zwracana jest tabela z featurami do sprawdzenia przez
        użytkownika.
        """
        if len(self.klus_popr) < 1:
            return

        d = SprawdzMikro(self.klus_popr)

        if d.przetworz():
            popr, spr, usun = d.zwroc_wyn()

            if len(popr) < len(self.klus_popr):
                self.klus_popr = popr

            self.klus_do_spr += spr
            self.klus_bledy += usun

    def polacz_ostateczne(self):  # noqa
        """Metoda zestawia klu z tablic z poprawnymi, blednymi i do sprawdzenia
        poligonami, łączy je na podstawie landid, uzupełnia tablice uwagi o
        info na temat obecnosci użytków w bazie, podwojnych użytkow w bazie,
        rozbieżności powierzchni międz bazą a grafiką, obecności mikrusów.
        """
        # najwiekszy kawalek pierwszy - mikrus nie moze byc baza scalania,
        # bo wynik zalezalby od kolejnosci obiektow
        self.klus_popr = sorted(self.klus_popr,
                                key=lambda x: x.geometry().area(),
                                reverse=True)
        spis_klu = [self.stworz_landid(x) for x in self.klus_popr]
        ile_klu = [x[0] for x in Counter(spis_klu).most_common() if x[1] > 1]

        # zmienna z uwagą do spradzenia geometrii, gdy przy laczeniu cos
        # pojdzie nie tak jak trzeba i nie dostaniemy kodu 0
        blad_lacz = \
            'geometria do sprawdzenia z w warstwą orginalną'
        # tablica z poprawnymi klu połącznymi w multipoly i posiadajace juz
        # poprawne, i niezdublowane uwagi
        self.poprawne = {}

        for i, y in enumerate(spis_klu):
            if y not in self.poprawne:
                self.poprawne[y] = self.klus_popr[i]
                continue

            # jezeli uzytek jest mikrusem dodaj uwage do slownika, ale jeżeli
            # nie jest jedynym poligonem z tego klu. Nie dolacza do Ls, ale
            # jego geometria zostaje w warstwie do sprawdzenia
            if self.klus_popr[i].geometry().area() < 21 and y in ile_klu:
                mikrus = self.klus_popr[i]
                mikrus['SPRAWDZ'] = \
                    self.isNone(mikrus['SPRAWDZ']) + 'Mikro do spr; '
                self.klus_do_spr.append(mikrus)

                if y not in self.uwagi['mikro']:
                    self.uwagi['mikro'].append(y)
                    try:
                        self.poprawne[y]['SPRAWDZ'] += 'Mikroużytek do spr.; '
                    except:  # nopep8
                        self.poprawne[y]['SPRAWDZ'] = 'Mikroużytek do spr.; '

            elif y in ile_klu:
                # dodaj nowa geometrie do bazy
                geom_baza = self.poprawne[y].geometry()
                geom_dolacz = self.klus_popr[i].geometry()

                # jezeli czesci sie stykaja - union, niestykaja - dodaj part
                result = ''
                if geom_baza.intersects(geom_dolacz):
                    new_geom = geom_baza.combine(geom_dolacz)
                else:
                    result = geom_baza.addPartGeometry(geom_dolacz)  # noqa
                    new_geom = geom_baza
                    # TODO: Obczaić kody do tych resultów, z tym że raczej nie
                    # występują, jeszcze się nie spotkałem...

                    # OK Spotkałem się, wygląda na to, że łaczenie jest
                    # poprawne, ale potem generuje geometrię która nie
                    # przechodzi kontroli geos.
                    # Dodałem informację dla usera o sprawdzeniu geometrii

                # TODO: Przetestować toto, fix na szybko dla Marka
                new_geom.convertToMultiType()
                if not new_geom.isNull():
                    try:
                        gpopr = usun_wasy(new_geom)
                    except:  # nopep8
                        gpopr = geom_baza
                        result = '9'
                else:
                    gpopr = geom_baza
                    result = '9'

                # usun powtarzajace sie wierzcholki i mikrowasy
                self.poprawne[y].clearGeometry()
                self.poprawne[y].setGeometry(gpopr)

                # sprawdz czy w tej czesci nie ma jakichs nowych uwag, jezeli
                # sa dodaj do wczesniejszych na koncu
                u_nowe = []
                u_stare = ''
                if isinstance(self.klus_popr[i]['SPRAWDZ'], str):
                    u_nowe = self.klus_popr[i]['SPRAWDZ'].split('; ')
                if isinstance(self.poprawne[y]['SPRAWDZ'], str):
                    u_stare = self.poprawne[y]['SPRAWDZ']

                if result not in ['', 0]:
                    u_nowe.append(blad_lacz)
                    QgsMessageLog.logMessage(
                        self.isNone(self.poprawne[y]['PARCELID']) +
                        ' - GEOMETRIA DO SPRAWDZENIA!',
                        'Las-R'
                    )

                # sprawdz czy sa jakies nowe uwagi, jezeli tak, dodaj
                trig_dopisz = False
                for u in u_nowe:
                    if u not in u_stare:
                        u_stare += u + '; '
                        trig_dopisz = True

                if trig_dopisz:
                    self.poprawne[y]['SPRAWDZ'] = u_stare

    def dopisz_uwagi_pow(self):  # noqa
        """Metoda sprawdza czy połączone klu w słowniku poprawne, nie odbiegają
        za bardzo od powierzchni rejestrowych zapisanych w bazie, oraz czy Ls
        na działce są napewno wycięte, a nie tylko skopiowane z kontury działki
        """

        # sprawdzenie czy powierzchnie nie roznia sie za bardzo
        for landid, item in self.poprawne.items():

            # dopisz landid i informacje wyciagniete z dzialki
            item.setAttribute(item.fieldNameIndex('LANDID'), landid)
            item.setAttribute(item.fieldNameIndex('COUNTY'), landid[:2])
            item.setAttribute(item.fieldNameIndex('DISTRICT'), landid[2:4])
            item.setAttribute(item.fieldNameIndex('MUNICIP'), landid[4:7])
            item.setAttribute(item.fieldNameIndex('COMMUNITY'), landid[7:11])

            for x in ['PARCELNR', 'PARCELID', 'GRP', 'ARK', 'NIELES', 'UWAGI',
                      'PARCEL_AR', 'PARCEL_POW']:
                item.setAttribute(item.fieldNameIndex(x), self.dz[x])

            # pow graf uzytku
            item.setAttribute(item.fieldNameIndex('LAND_POW'),
                              round(item.geometry().area()/10000, 4))

            # jezeli nie ma uzytku w bazie nie ma co sprawdzac
            if landid not in self.p.uzytki.keys():
                continue

            # dopisz dane z bazy
            item.setAttribute(item.fieldNameIndex('LAND_AR'),
                              self.p.uzytki[landid][2])

            # jezeli obie powierzchnie sa ponizej 20 ar - pomijamy uwagi
            if max(item.geometry().area(), self.p.uzytki[landid][2]) < 0.2:
                continue

            # sprawdzamy tylko i wyłącznie Ls
            if item['AU'] != 'Ls':
                continue

            if abs(item.geometry().area()/10000 -
                   self.p.uzytki[landid][2]) > 0.15:

                if 'pow' not in self.uwagi:
                    self.uwagi['pow'] = {}

                if landid not in self.uwagi['pow']:
                    self.uwagi['pow'][landid] = [
                        round(item.geometry().area()/10000, 4),
                        self.p.uzytki[landid][2]
                    ]

                    uw = self.isNone(item['SPRAWDZ'])

                    uw += 'Duża rozbieżność pow. rej/graf; '

                    # sprawdz czy pow graf uz==pow graf dz, a w bazie nie
                    if round(self.dz.geometry().area(), 3) == \
                            round(item.geometry().area(), 3):
                        powi = self.p.uzytki[landid]
                        if powi[2] < self.dz['PARCEL_AR']:
                            uw += 'Prawdopodobnie niewycięty Ls; '

                    item.setAttribute(item.fieldNameIndex('SPRAWDZ'), uw)

    def zwroc_ostateczne(self):
        """Metoda zwraca ostateczne wersje przetworzonych uzytków w postaci
        jednego słownika i dwóch tabel:
        1) poprawnych klu, (dict)
        2) poligonów oznaczających miejsca do sprawdzenia,
        3) blędne klu/mikro/inne, które zostały zakwalifikowane jako błędy i
        usunięte z warstwy poprawnych klu.
        """
        return self.poprawne, self.klus_do_spr, self.klus_bledy


class SprawdzMikro(object):
    def __init__(self, tab, baza_uz=[]):
        # tablica ze wszystkimi poprawnymi klu (duze i male razem, nieposort.)
        self.klus_popr = tab
        # tablica z uztykami wpisanymi do bazy
        self.baza_klu = baza_uz

        # tablica z przetworzonymi klu po poprawkach mikro
        self.feat_popr = []

        self.pid = ''
        if len(tab) > 0:
            self.pid = tab[0]['PARCELID']

        self.do_usun = []  # f.id() do usuniecia z klus_popr
        # [[f.id(), f.id()], ...] id laczonego, id bazowego
        self.do_polacz = []

        # tabele z przetworzonymi feat zwracanymi uzytkownikowi
        self.feat_do_usun = []
        self.feat_popr = []
        self.feat_do_spr = []

        # sl z sasiadami dla kazdego klu
        self.sl_sasiadow = {}

    def is_valid(self):  # noqa
        """Metoda sprawdza mikrouzytki i o ile takie istnieją w tablicy
        zwraca True"""

        # sprawdz czy na dzialce sa klu mniejsze niz 21 m2 jezeli nie, pomin
        # sprawdzanie mikrouzytkow na dzialce
        self.p_min_klu_pow = sorted([f.geometry().area()
                                     for f in self.klus_popr
                                     if f.geometry().area() < 21])
        if len(self.p_min_klu_pow) < 1:
            return False
        else:
            self.p_min_klu = [f for f in self.klus_popr
                              if f.geometry().area() < 21]

        # jeżeli na dzialce jest tylko jeden uzytek, poniechaj
        if len(self.klus_popr) < 2:
            return False

        return True

    def zbuduj_strukture(self):
        # Jezeli na dzialce sa mikrouzytki zbuduj indeks przestrzenny
        # poprawnych klus
        self.si = QgsSpatialIndex()
        self.slk = {}
        for k in self.klus_popr:
            if k.id() not in self.slk:
                self.slk[k.id()] = k
                self.si.addFeature(k)
            else:
                print('---BLAD---|powtorzony id:'+self.pid+str(k.id()))

        # oblicz powierzchnie sumaryczna dla wszystkich klu
        # {landid: 2.223, landid: 9.332, ...}
        self.sl_pow_popr_klu = {}
        # slownik z liczba poprawnych klu na dzialce
        # {landid: 2, landid: 6, ... }
        self.sl_ile_popr_klu = {}

        for klu in self.klus_popr:
            landid = self.pid + '.' + klu['AU'] + self.isNone(klu['SQ'])

            if landid not in self.sl_pow_popr_klu:
                self.sl_pow_popr_klu[landid] = 0.0
            self.sl_pow_popr_klu[landid] += klu.geometry().area() / 10000

            if landid not in self.sl_ile_popr_klu:
                self.sl_ile_popr_klu[landid] = 0
            self.sl_ile_popr_klu[landid] += 1

            self.sl_sasiadow[klu.id()] = []

    def isNone(self, a):
        if isinstance(a, str):
            a = a.strip()
        if a in [None, 'NULL', '', ]:
            return ''
        elif isinstance(a, QVariant):
            if a.isNull():
                return ''
            else:
                return str(a).strip()
        else:
            return a

    def przetworz_mikro(self):
        # sprawdz sasiedztwa wszystkich malych klus na dzialce
        for k in self.p_min_klu:
            landid = self.pid + '.' + k['AU'] + self.isNone(k['SQ'])
            polacz = False  # flaga do polaczenia lub usuniecia

            # jezeli uzytek jest w bazie
            if 'Brak w bazie; ' not in self.isNone(k['SPRAWDZ']):
                # jezeli uzytek ma mala pow w bazie - zostaw
                if self.sl_ile_popr_klu[landid] < 2 and \
                        self.sl_pow_popr_klu[landid] < 0.006:
                    # na dzialce jest zlokalizowany maly uzytek, olac
                    self.feat_popr.append(k)

                elif self.sl_ile_popr_klu[landid] > 1 and \
                        self.sl_pow_popr_klu[landid] > 0.006 and \
                        (k.geometry().area()/10000) / \
                        self.sl_pow_popr_klu[landid] < 0.05:
                    # mikrus jest < 5% pow calego uzytku - skasuj
                    polacz = True

                else:
                    # istotna czesc uzytku z bazy - zostaje
                    self.feat_popr.append(k)

            # jezeli mikrusa nie ma w bazie, skasuj/polacz
            else:
                polacz = True

            # jezeli oznaczony do usuniecia z poprawnej warstwy - usun
            if polacz:
                self.polacz_klu(k)

    def polacz_klu(self, k):  # noqa
        ids = self.si.intersects(k.geometry().boundingBox())

        # jezeli powierzchnia jest za mala, pomijamy - generuje bledy
        if k.geometry().area() < 0.0000001:
            self.do_usun.append(k.id())

        # znajdz sasiadow z ktorymi dzieli najwiecej miejsca
        p_area = []  # tablica z przecieciami powierzchniowymi[[id, pow], ...]
        p_line = []  # tablica z przecieciami liniowymi [[id, len], ...]
        for id in ids:
            if id == k.id():
                pass
            else:
                geom = self.slk[id].geometry()
                if geom.intersects(k.geometry()):
                    # informacje o przecieciu
                    inter = geom.intersection(k.geometry())
                    self.sl_sasiadow[k.id()].append(id)

                    # jezeli przeciecie jest powierzchniowe i nie calkowite do
                    # sprawdzenia przez uzyszkodnika
                    # jezeli przeciecie jest powierzchniowe
                    if round(inter.area(), 3) > 0.000:
                        p_area.append([id, round(inter.area(), 3)])

                    # jezeli tylko liniowe
                    else:
                        p_line.append([id, inter.length()])

        # jezeli przecina sie z jednym  dolacz do niego, niezaleznie od tego
        # czy stylka sie na wiekszej dlugosci z czym innym
        if len(p_area) == 1:
            # jezeli powierzchnia przeciecia jest taka sama jak pow
            # sprawdzanego klu, a pow 2 przecinajacego sie uzytku jest wieksza
            # to usun analizowany klu
            if round(k.geometry().area(), 3) == round(p_area[0][1], 3) and \
                    round(self.slk[p_area[0][0]].geometry().area(), 3) > \
                    p_area[0][1]:
                self.do_usun.append(k.id())

            # jezeli powierzchnia jest taka sama jak innego klu tzn ze jest to
            # blad nachodzenia 2 klu na siebie - do wyjasnienia!
            if round(self.slk[p_area[0][0]].geometry().area(), 3) >= \
                    round(p_area[0][1], 3):
                self.do_polacz.append([k.id(), p_area[0][0]])
            else:
                uw = self.isNone(k['SPRAWDZ'])
                k.setAttribute(k.fieldNameIndex('SPRAWDZ'),
                               uw+'Mikro do spr (wystaje poza jeden); ')
                self.feat_do_spr.append(k)

        # jezeli mikrus pokrywa sie z innymi uzytkami w 100%, usuwamy -
        # sprawdzilismy wczesniej czy aby nie jest niezbedny
        elif len(p_area) > 1:
            if sum([x[1] for x in p_area]) == round(k.geometry().area(), 3):
                self.do_usun.append(k.id())

        # jezeli mikrus z niczym sie nie przecina, dolacz do sasiada z ktorym
        # dzieli najwiecej wspolnego miejsca
        else:
            if len(p_line) > 0:
                p_line = sorted(p_line, key=lambda x: x[1], reverse=True)
                znikajace = self.do_usun + [x[0] for x in self.do_polacz]

                if p_line[0][0] not in znikajace:
                    # jezeli mikrus styka sie z innym uzytkiem na obwodzie
                    # mniejszym niz 5% usuwamy
                    if (p_line[0][1]/k.geometry().length()) < 0.05:
                        self.do_usun.append(k.id())
                    else:
                        self.do_polacz.append([k.id(), p_line[0][0]])

                else:
                    if len(p_line) == 2 and p_line[1][0] not in znikajace:
                        self.do_polacz.append([k.id(), p_line[1][0]])
                    elif len(p_line) == 1 and p_line[0][0] in znikajace:
                        self.do_usun.append(k.id())
                    else:
                        uw = self.isNone(k['SPRAWDZ'])
                        k.setAttribute(k.fieldNameIndex('SPRAWDZ'),
                                       uw+'Mikro do spr(stykanie liniowe); ')
                        self.feat_do_spr.append(k)

            else:
                self.do_usun.append(k.id())

        # jezeli z niczym nie sasiaduje - usuwamy
        if len(ids) == 1:
            self.do_usun.append(k.id())

    def process(self):
        """Metoda usuwa, bądź łączy mikrouzytki z warstwy klus_popr wg podanych
        tabel (generowanych w s_mikro). """

        poprawione = []
        # polacz geom featurow przeznaczonych do laczenia
        for it in self.do_polacz:
            # jezeli feature do laczenia znalazl sie jednak na liscie do
            # usuniecia przesun mikrusa na warstwe do sprawdzenia
            if it[1] in self.do_usun:
                # sprawdz czy wszyscy sasiedzi sa mikro, jezeli tak, usun.
                sas = [x for x in self.sl_sasiadow[it[0]]
                       if x not in [y.id() for y in self.p_min_klu]]
                if len(sas) == 0:
                    self.do_usun.append(it[0])
                else:
                    uw = self.isNone(self.slk[it[0]]['SPRAWDZ'])
                    self.slk[it[0]].setAttribute(
                        self.slk[it[0]].fieldNameIndex('SPRAWDZ'),
                        uw+'Mikro do spr (łączenie/usuwanie); ')
                    self.feat_do_spr.append(self.slk[it[0]])

            else:
                feat_baza = self.slk[it[1]]
                g_bazy = self.slk[it[1]].geometry()
                g_lacz = self.slk[it[0]].geometry()

                # geometria po union
                try:
                    g_union = g_bazy.combine(g_lacz)

                    zabezp = 0
                    while g_union.removeDuplicateNodes(0.0000001) and \
                            zabezp < 20:
                        zabezp += 1

                    if g_union.isGeosValid():

                        # wyczyść a potem ustaw nowa geometrie
                        feat_baza.clearGeometry()
                        feat_baza.setGeometry(g_union)

                        self.slk[it[1]].clearGeometry()
                        self.slk[it[1]].setGeometry(g_union)

                        # jezeli laczonego uzytku jeszcze nia ma w usunietych
                        # dodaj do usuniecia
                        if it[0] not in self.do_usun:
                            self.do_usun.append(it[0])

                    else:
                        uw = self.isNone(self.slk[it[0]]['SPRAWDZ'])
                        self.slk[it[0]].setAttribute(
                            self.slk[it[0]].fieldNameIndex('SPRAWDZ'),
                            uw+'Mikro do spr (niepopr geom po polaczeniu); ')
                        self.feat_do_spr.append(self.slk[it[0]])

                    if it[1] not in poprawione:
                        poprawione.append(it[1])

                except:  # noqa
                    # jezeli nie udało się przeprowadzić combine, zostawiamy
                    # baze nietknieta a laczony mikrus dodajemy do sprawdzenia
                    g_union = g_bazy

                    if it[1] not in poprawione:
                        poprawione.append(it[1])

                    uw = self.isNone(self.slk[it[0]]['SPRAWDZ'])
                    self.slk[it[0]].setAttribute(
                        self.slk[it[0]].fieldNameIndex('SPRAWDZ'),
                        uw+'Mikro do spr (błąd przy łączeniu); ')
                    self.feat_do_spr.append(self.slk[it[0]])

        for id in poprawione:
            self.feat_popr.append(self.slk[id])

    def zestaw_tablice(self):
        """Metoda ustawia ostateczne tablice ktore zostana zwrocone jako wynik
        z juz poprawionymi geometriami i pogrupowanymi danymi"""

        # id featurow juz dopisanych do poprawnej tabeli klu
        obecne = [f.id() for f in self.feat_popr]
        id_do_spr = [f.id() for f in self.feat_do_spr]
        id_mikrusow = [f.id() for f in self.p_min_klu]

        for feat in self.klus_popr:
            # jezeli feat jest juz w obecnych lub do spr - pomin
            if feat.id() in obecne + id_do_spr:
                pass

            elif feat.id() in self.do_usun:

                uw = self.isNone(feat['SPRAWDZ'])
                feat.setAttribute(feat.fieldNameIndex('SPRAWDZ'),
                                  uw+'Mikro do spr; ')
                # jezeli feat ma pow wiecej niz 1 m2, może okazać sie że jest
                # poprawną resztką Ls - użyszkodnik sprawdzi
                if feat.geometry().area() > 1:
                    if feat.id() not in id_do_spr:
                        self.feat_do_spr.append(feat)
                        id_do_spr.append(feat.id())
                else:
                    self.feat_do_usun.append(feat)

            elif feat.id() not in id_mikrusow:
                self.feat_popr.append(feat)

            else:
                # mikrus bez zadnej decyzji nie moze zniknac bez sladu
                uw = self.isNone(feat['SPRAWDZ'])
                feat.setAttribute(feat.fieldNameIndex('SPRAWDZ'),
                                  uw+'Mikro do spr; ')
                self.feat_do_spr.append(feat)
                id_do_spr.append(feat.id())

    def przetworz(self):
        """ Metoda zbiorcza przetwarza wczytane klu wg poprawnej kolejnosci
        zdarzen"""

        if not self.is_valid():
            return False

        self.zbuduj_strukture()
        self.przetworz_mikro()
        self.process()
        self.zestaw_tablice()
        return True

    def zwroc_wyn(self):
        """ Metoda zwraca 3 listy: poprawne klu, do sprawdzenia, i usuniete"""

        return self.feat_popr, self.feat_do_spr, self.feat_do_usun


class GenerujRaport():
    def __init__(self, struk, wl, p, bledne=None):
        """ konstruktor pobiera słownik z obiektami PrzetworzKlu w postaci:
            {parcelid: PrzetworzKlu, ...} już z przetworzonymi i ostatecznymi
            klu oraz uwagami do powyższych, oraz typ wlasnosci działek jaki
            wybrał użytkownik (OF - pryw i współwłasności, lub cokolwiek innego
            ). p - obiekt przetworzonej bazy danych. bledne - PARCELID
            dzialek pominietych przez niepoprawne dane.
            Klasa generuj wypis do pliku txt na podstawie danych z bazy i shp
            """

        self.s = struk
        self.wl = wl
        self.p = p

        self.wypis = 'RAPORT\n\n'

        # tablica ze wszystkimi poprawnymi uzytkami, z warstwy LS
        self.uzytki = []

        self.ls_w_shp = []
        self.ls_w_bazie = []
        self.brakujace_ls_w_shp = []
        self.brakujace_ls_w_bazie = []
        # Ls bez LANDID (dzialka z kilkoma klasami Ls w bazie, kontur do
        # recznego przeciecia - tryb UZYTKI / z wydzielen)
        # [[PARCELID, pow_graf, 'V, VI'], ...]
        self.do_przeciecia = []
        self.pow_zerowe_baza = []
        self.lista_mikro = []
        self.lista_zm_sq = []
        self.lista_zm_au = []
        self.lista_bez_uzytkow = []  # lista PARCELID bez uzytkow
        self.lista_podm_ls = []
        self.ile_podm_ls = 0
        self.rozb_pow = []
        self.bledne = sorted(bledne or [])
        # dzialki z Ls w KLU, ktorych nie ma w bazie - ten Ls nie trafia do
        # warstwy wynikowej
        self.ls_poza_baza = []
        # dzialki DZKAT obecne w bazie, ale bez klasouzytkow (tylko pole
        # ewid.) - LS z nich nie powstaje: [[PARCELID, pole ewid.], ...]
        self.bez_klasouzytkow = []
        # Ls bez klasy z UZYTKI (dolacz_ls_bez_klasy): dopisane do LS_<czas>
        # [[LANDID, pow_graf, pow_rej], ...] i nieprzygotowane
        # [[LANDID, powod, pow_rej], ...]; None - krok nie wykonany
        self.ls_bk_dodane = None
        self.ls_bk_nieudane = []

    def zestaw_dane(self):
        """Metoda zbiorcza do zestawienia wszystkich niezbednych tablic
        """
        self.zestaw_uzytki()
        self.zestaw_liste_ls_w_shp()
        self.zestaw_ile_ls_bazie()
        self.zestaw_liste_brakujacych_ls_w_shp()
        self.zestaw_liste_brakujacych_ls_w_bazie()
        self.zestaw_liste_zerowych_ls_w_bazie()
        self.zestaw_liste_mikro()
        self.zestaw_liste_zmienionych_sq()
        self.zestaw_liste_zmienionych_au()
        self.policz_podm_ls()
        self.zestaw_liste_bez_uzytkow()
        self.zestaw_liste_ls_poza_baza()
        self.uszereguj()

    def uszereguj(self):
        """Wszystkie listy raportu (i waypointów) naturalnie po PARCELID /
        LANDID (LANDID = PARCELID + '.' + AU+SQ, więc po LANDID to po
        działce, a w niej po użytku)."""
        nat = waypointy.klucz_naturalny
        pierwszy = lambda x: nat(x[0])  # noqa: E731
        self.bledne = sorted(self.bledne, key=nat)
        self.ls_poza_baza.sort(key=nat)
        self.brakujace_ls_w_shp.sort(key=pierwszy)
        self.brakujace_ls_w_bazie.sort(key=pierwszy)
        self.do_przeciecia.sort(key=pierwszy)
        self.pow_zerowe_baza.sort(key=nat)
        self.lista_mikro.sort(key=nat)
        self.lista_zm_sq.sort(key=pierwszy)
        self.lista_zm_au.sort(key=pierwszy)
        self.lista_bez_uzytkow.sort(key=nat)
        self.lista_podm_ls.sort(key=lambda x: nat(x.pid))
        self.rozb_pow.sort(key=pierwszy)

    def zestaw_uzytki(self):
        for ob in self.s.values():
            oki, do_spr, bl = ob.zwroc_ostateczne()
            self.uzytki += [x for x in oki.values()]

            # uwagi pow dla wydzielen
            self.rozb_pow += [[k, v[0], v[1]] for k, v in
                              ob.uwagi['pow'].items()]

    def zestaw_liste_ls_w_shp(self):
        if self.wl == 'OF':
            # ile ls w shp
            self.ls_w_shp = [x for x in self.uzytki
                             if x['AU'] == 'Ls' and
                             x['PARCELID'][4:] not in self.p.dz_op]

        else:
            # ile ls w shp
            self.ls_w_shp = [x for x in self.uzytki
                             if x['AU'] == 'Ls']

    def zestaw_ile_ls_bazie(self):
        if self.wl == 'OF':
            self.ls_w_bazie = len(
                [k for k in self.p.ls
                 if self.p.uzytki[k][3][4:] not in self.p.dz_op]
            ) + len(self.p.ls_podwojne)

        else:
            self.ls_w_bazie = len(self.p.ls) + len(self.p.ls_podwojne)

    def zestaw_liste_brakujacych_ls_w_shp(self):
        if self.wl == 'OF':
            self.brakujace_ls_w_shp = [
                [k, self.p.uzytki[k][2]] for k in self.p.ls
                if k not in [x['LANDID'] for x in self.ls_w_shp] and
                self.p.uzytki[k][3][4:] not in self.p.dz_op
            ]
        else:
            self.brakujace_ls_w_shp = [
                [k, self.p.uzytki[k][2]] for k in self.p.ls
                if k not in [x['LANDID'] for x in self.ls_w_shp]
            ]
            # [
            # [k, v[2]] for k, v in self.p.uzytki.items()
            # if k not in self.p.ls
            # ]

    def zestaw_liste_brakujacych_ls_w_bazie(self):
        # bez LANDID = do przeciecia, nie brak w bazie
        self.do_przeciecia = [
            [x['PARCELID'], str(round(x.geometry().area()/10000, 4)),
             ', '.join(self.p.sl_ls_na_dz.get(x['PARCELID'], []))]
            for x in self.ls_w_shp if not x['LANDID']]
        ls_w_shp = [x for x in self.ls_w_shp if x['LANDID']]
        if self.wl == 'OF':
            self.brakujace_ls_w_bazie = [
                [x['LANDID'], str(round(x.geometry().area()/10000, 4))]
                for x in ls_w_shp
                if x['LANDID'] not in self.p.ls and
                x['PARCELID'][4:] not in self.p.dz_op
            ]

        else:
            self.brakujace_ls_w_bazie = [
                [x['LANDID'], str(round(x.geometry().area()/10000, 4))]
                for x in ls_w_shp
                if x['LANDID'] not in self.p.ls
            ]

    def zestaw_liste_zerowych_ls_w_bazie(self):
        if self.wl == 'OF':
            # zestaw liste landid z powierzchniami zerowymi w bazie
            self.pow_zerowe_baza = [k for k in self.p.ls
                                    if self.p.uzytki[k][2] < 0.0001 and
                                    self.p.uzytki[k][3][4:]
                                    not in self.p.dz_op]

        else:
            # zestaw liste landid z powierzchniami zerowymi w bazie
            self.pow_zerowe_baza = [k for k in self.p.ls
                                    if self.p.uzytki[k][2] < 0.0001]

    def zestaw_liste_mikro(self):
        if self.wl == 'OF':
            mikro = [
                x.uwagi['mikro'] for x in self.s.values()
                if len(x.uwagi['mikro']) > 0 and
                x.uwagi['op'] is False
            ]
        else:
            mikro = [
                x.uwagi['mikro'] for x in self.s.values()
                if len(x.uwagi['mikro']) > 0
            ]

        for xx in mikro:
            self.lista_mikro += xx

    def zestaw_liste_zmienionych_sq(self):
        if self.wl == 'OF':
            sl = [
                x.uwagi['podmsq'] for x in self.s.values()
                if len(x.uwagi['podmsq']) > 0 and
                x.uwagi['op'] is False
            ]
        else:
            sl = [
                x.uwagi['podmsq'] for x in self.s.values()
                if len(x.uwagi['podmsq']) > 0
            ]
        for x in sl:
            self.lista_zm_sq += [[k]+v[:4] for k, v in x.items()]

    def zestaw_liste_zmienionych_au(self):
        if self.wl == 'OF':
            sl = [
                x.uwagi['podmau'] for x in self.s.values()
                if len(x.uwagi['podmau']) > 0 and
                x.uwagi['op'] is False
            ]
        else:
            sl = [
                x.uwagi['podmau'] for x in self.s.values()
                if len(x.uwagi['podmau']) > 0
            ]

        for x in sl:
            self.lista_zm_au += [[k] + v[:4] for k, v in x.items()]

    def policz_podm_ls(self):
        if self.wl == 'OF':
            self.lista_podm_ls = [
                x for x in self.s.values()
                if x.uwagi['podm'] is True and x.uwagi['op'] is False
            ]
            self.ile_podm_ls = len(self.lista_podm_ls)
        else:
            self.lista_podm_ls = [
                x for x in self.s.values() if x.uwagi['podm']
            ]
            self.ile_podm_ls = len(self.lista_podm_ls)

    def zestaw_liste_bez_uzytkow(self):
        if self.wl == 'OF':
            self.lista_bez_uzytkow = [x.pid for x in self.s.values()
                                      if x.bez_uzytkow and
                                      not x.uwagi['podm'] and
                                      x.pid in self.p.dzialki and
                                      not x.uwagi['op']]
        else:
            self.lista_bez_uzytkow = [x.pid for x in self.s.values()
                                      if x.bez_uzytkow and
                                      not x.uwagi['podm'] and
                                      x.pid in self.p.dzialki]

    def zestaw_liste_ls_poza_baza(self):
        bez_klas = getattr(self.p, 'bez_klasouzytkow', {})
        self.ls_poza_baza = sorted(
            x.pid for x in self.s.values()
            if x.pid and x.pid not in self.p.dzialki and
            x.pid not in bez_klas and
            [k for k in x.klus if k['AU'] == 'Ls'])
        self.bez_klasouzytkow = sorted(
            ([pid, bez_klas[pid]] for pid in self.s if pid in bez_klas),
            key=lambda x: waypointy.klucz_naturalny(x[0]))

    def dolacz_ls_bez_klasy(self, ls_bk_wynik):
        """Uwzglednia krok Ls bez klasy (wynik przygotuj_ls_bez_klasy.
        przygotuj): dopisane trafiaja do Ls w shp, a dopisane i nieudane
        wypadaja z BRAKUJACE LSy [W SHP] - maja wlasne sekcje."""
        if not ls_bk_wynik:
            return
        nat = waypointy.klucz_naturalny
        dodane = ls_bk_wynik['dodane']
        self.ls_w_shp += dodane
        self.ls_bk_dodane = sorted(
            [[f['LANDID'], round(f.geometry().area() / 10000, 4),
              f['LAND_AR']] for f in dodane], key=lambda x: nat(x[0]))
        self.ls_bk_nieudane = sorted(ls_bk_wynik['nieudane'],
                                     key=lambda x: nat(x[0]))
        obsluzone = {x[0] for x in self.ls_bk_dodane} | \
            {x[0] for x in self.ls_bk_nieudane}
        self.brakujace_ls_w_shp = [x for x in self.brakujace_ls_w_shp
                                   if x[0] not in obsluzone]

    def generuj_raport(self):  # noqa
        """Metoda generuj raport zapisany w zmiennej self.wypis"""
        self.wypis += 'Ls w shp: ' + str(len(self.ls_w_shp)) + '\n'
        self.wypis += 'Ls w bazie: ' + str(self.ls_w_bazie) + '\n\n'

        if len(self.p.ls_podwojne) > 0:
            self.wypis += '-->Dzkat ze zdublowanymi Ls w bazie: ' + \
                str(len(self.p.ls_podwojne)) + '\n'

        if len(self.pow_zerowe_baza) > 0:
            self.wypis += '-->Ls z zerową pow w bazie: ' + \
                str(len(self.pow_zerowe_baza)) + '\n'

        if len(self.lista_mikro) > 0:
            self.wypis += 'Ls z mikro pow po rozbiciu na poligony: ' + \
                str(len(self.lista_mikro)) + '\n'

        if self.ile_podm_ls > 0:
            self.wypis += 'Działki z zastąpionymi Ls-ami: ' + \
                str(self.ile_podm_ls) + '\n'

        if len(self.lista_bez_uzytkow) > 0:
            self.wypis += 'Działki bez Ls-ów: ' + \
                str(len(self.lista_bez_uzytkow)) + '\n'

        if self.bez_klasouzytkow:
            self.wypis += '-->Działki bez klasoużytków w bazie (LS nie ' + \
                'przygotowany): ' + str(len(self.bez_klasouzytkow)) + '\n'

        self.wypis += '\nBrakujących Ls-ów w [w shp]: ' + \
            str(len(self.brakujace_ls_w_shp)) + '\n'

        self.wypis += 'Brakujących Ls-ów [w bazie]: ' + \
            str(len(self.brakujace_ls_w_bazie)) + '\n'

        if self.do_przeciecia:
            self.wypis += 'Działek z Ls do ręcznego przecięcia: ' + \
                str(len(self.do_przeciecia)) + '\n'

        if self.ls_bk_dodane is not None:
            self.wypis += 'Ls bez klasy z UZYTKI dopisane: ' + \
                str(len(self.ls_bk_dodane)) + ', nieprzygotowane: ' + \
                str(len(self.ls_bk_nieudane)) + '\n'
        self.wypis += '\n'

        if self.ls_bk_dodane:
            self.wypis += '---LS BEZ KLASY Z UZYTKI [DOPISANE]---\n'
            self.wypis += 'Dopisane do warstwy Ls (sprawdź geometrię): ' + \
                str(len(self.ls_bk_dodane)) + '\n\n'
            self.wypis += 'landid\tpow.graf.\tpow.rej.\n'
            self.wypis += '\n'.join(
                '\t'.join(map(str, x)) for x in self.ls_bk_dodane)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if self.ls_bk_nieudane:
            self.wypis += '---LS BEZ KLASY Z UZYTKI [NIEPRZYGOTOWANE]---\n'
            self.wypis += 'Brak Ls w grafice (jest w bazie): ' + \
                str(len(self.ls_bk_nieudane)) + '\n\n'
            self.wypis += 'landid\tpow.rej.\tpowód\n'
            self.wypis += '\n'.join(
                '\t'.join([x[0], str(x[2]), x[1]])
                for x in self.ls_bk_nieudane)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if self.bez_klasouzytkow:
            self.wypis += '---DZIAŁKI BEZ KLASOUŻYTKÓW W BAZIE---\n'
            self.wypis += 'W bazie tylko pole ewidencyjne, brak ' + \
                'powierzchni użytków (zwykle GML bez klasoużytków) - LS ' + \
                'nie przygotowany, uzupełnij ręcznie wg KLU: ' + \
                str(len(self.bez_klasouzytkow)) + '\n\n'
            self.wypis += 'PARCELID\tpole ewid.\n'
            self.wypis += '\n'.join(
                '%s\t%s' % (pid, pole) for pid, pole in self.bez_klasouzytkow)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.ls_poza_baza) > 0:
            self.wypis += '---LSy Z KLU NA DZIAŁKACH SPOZA BAZY---\n'
            self.wypis += 'Działki pominięte (Ls nie trafił do warstwy): ' + \
                str(len(self.ls_poza_baza)) + '\n\n'
            self.wypis += '\n'.join(self.ls_poza_baza)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.bledne) > 0:
            self.wypis += '---DZIAŁKI Z NIEPOPRAWNYMI DANYMI--\n'
            self.wypis += 'Działki pominięte: ' + \
                str(len(self.bledne)) + '\n\n'
            self.wypis += '\n'.join(map(str, self.bledne))
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.p.ls_podwojne) > 0:
            self.wypis += '---POWÓJNE LS [BAZA]----------\n'
            self.wypis += 'Podwójne Ls-y: ' + \
                str(len(self.p.ls_podwojne)) + '\n\n'
            sort_temp = sorted(self.p.ls_podwojne,
                               key=waypointy.klucz_naturalny)
            self.wypis += '\n'.join(sort_temp)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.brakujace_ls_w_shp) > 0:
            self.wypis += '---BRAKUJĄCE LSy [W SHP]----------\n'
            self.wypis += 'Brakujących Ls-ów: ' + \
                str(len(self.brakujace_ls_w_shp)) + '\n\n'
            self.wypis += '\n'.join([
                '\t'.join(
                    [x[0],
                     str(x[1]),
                     '.'.join(x[0].split('.')[:-1]),
                     ]) for x in self.brakujace_ls_w_shp
            ])
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.brakujace_ls_w_bazie) > 0:
            self.wypis += '---BRAKUJĄCE LSy [W BAZIE]--------\n'
            self.wypis += 'Brakujących Ls-ów: ' + \
                str(len(self.brakujace_ls_w_bazie)) + '\n\n'
            # sort_temp = sorted(self.brakujace_ls_w_bazie, key=lambda x: x[0])
            self.wypis += '\n'.join([
                '\t'.join([
                    x[0],
                    str(x[1]),
                    '.'.join(x[0].split('.')[:-1]),
                ]) for x in self.brakujace_ls_w_bazie
            ])
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if self.do_przeciecia:
            self.wypis += '---LSy DO RĘCZNEGO PRZECIĘCIA-----\n'
            self.wypis += ('Działki z kilkoma klasami Ls w bazie - kontur Ls '
                           'bez LANDID (LS_DO_PRZECIECIA) trzeba przeciąć na '
                           'klasy. Ich Ls z bazy są w "BRAKUJĄCE LSy [W '
                           'SHP]".\n')
            self.wypis += 'Działek: ' + str(len(self.do_przeciecia)) + \
                '\n\n'
            self.wypis += '\n'.join(
                '\t'.join(x) for x in self.do_przeciecia)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.lista_bez_uzytkow) > 0:
            self.wypis += '---DZIALKI BEZ UŻYTKÓW------------\n'
            self.wypis += 'Dzialki z brakujacymi Ls-ami: ' + \
                str(len(self.lista_bez_uzytkow)) + '\n\n'
            self.wypis += '\n'.join(self.lista_bez_uzytkow)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if self.ile_podm_ls > 0:
            self.wypis += '---DZIALKI Z PODMIENIONYMI LSami--\n'
            self.wypis += 'Dzialki z zastąpionymi Ls-ami: ' + \
                str(self.ile_podm_ls) + '\n\n'
            self.wypis += '\n'.join(x.pid for x in self.lista_podm_ls)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.lista_zm_sq) > 0:
            self.wypis += '---PODMIENIONE KLASY LS [W SHP]---\n'
            self.wypis += 'Lsy w warstwie z podmienionymi SQ: ' + \
                str(len(self.lista_zm_sq)) + '\n\n'
            self.wypis += 'landid\tstary sq\tnowy sq\tpow.rej.\tpow.graf.\n'
            self.wypis += '\n'.join([
                '\t'.join(x) for x in self.lista_zm_sq
            ])
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.lista_zm_au) > 0:
            self.wypis += '---PRZEMIANOWANE NA LS [W SHP]----\n'
            self.wypis += 'Lsy w warstwie z podmienionymi AU/SQ: ' + \
                str(len(self.lista_zm_au)) + '\n\n'
            self.wypis += 'landid\tstary aU\tnowy au\tpow.rej.\tpow.graf.\n'
            self.wypis += '\n'.join([
                '\t'.join(x) for x in self.lista_zm_au
            ])
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.pow_zerowe_baza) > 0:
            self.wypis += '---LSy z ZEROWĄ POW---------------\n'
            self.wypis += 'Ls z zerową pow w bazie: ' + \
                str(len(self.pow_zerowe_baza)) + '\n\n'
            self.wypis += '\n'.join(self.pow_zerowe_baza)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.lista_mikro) > 0:
            self.wypis += '---MIKRO LSy (<21 m2)-------------\n'
            self.wypis += 'Mikro Ls, po rozbiciu Ls na poligony: ' + \
                str(len(self.lista_mikro)) + '\n\n'
            self.wypis += '\n'.join(self.lista_mikro)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.rozb_pow) > 0:
            self.wypis += '---LS ZE ZNACZNĄ RÓŻNICĄ POW.-----\n'
            self.wypis += 'Ls z dużą rozbieżnością powierzchni: ' + \
                str(len(self.rozb_pow)) + '\n\n'
            self.wypis += 'adr_adm\tpow_graf\tpow_rej\troznica\n'

            # roznica ze znakiem (na zlecenie wiceprezesa Marka); kolejnosc
            # po LANDID jak w pozostalych sekcjach (uszereguj)
            try:
                rr = [x + [dodaj_plus(round(x[1]-x[2], 4))]
                      for x in self.rozb_pow]
                self.wypis += '\n'.join(["\t".join(map(str, x[:4]))
                                         for x in rr])
            except Exception:
                self.wypis += 'Coś poszło nie tak jak powinno!'

            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        self.wypis += '\n-----[ KONIEC RAPORTU ]------'
        return self.wypis


# podpowiadane kolumny wejscia "Przygotuj Lsy" (kolejnosc = priorytet):
# KLU po przygotowaniu ma AU/SQ, surowe KLU z GML OZU/OZK, stary standard
# G5OZU/G5OZK; UZYTKI ma AU, OFU albo G5OFU
KANDYDACI_AU = ['AU', 'OZU', 'G5OZU', 'OFU', 'G5OFU']
KANDYDACI_SQ = ['SQ', 'OZK', 'G5OZK']
KANDYDACI_LANDID = ['LANDID', 'LAND_ID']


class PobierzDane(QDialog):
    def __init__(self, k=False, d=False):
        super(PobierzDane, self).__init__()

        self.kontynuuj = False
        self.kat = ''
        self.ui = Ui_Dialog()
        self.ui.setupUi(self)
        self.lyrk = k
        self.lyrd = d
        self.pola = []
        self.ile_baz = 0
        self.ui.comboBox_ident.setDisabled(True)

        # Jezeli jest warstwa klu, odczytaj jej dane
        if self.lyrk is not False:
            if self.lyrk.isValid():
                self.ui.lineEdit_klu.setText(
                    self.lyrk.dataProvider().dataSourceUri().split("|")[0])
                self.ui.comboBox_ident.setDisabled(False)
                self.wczytaj_pola()

        # Jezeli jest warstwa dzkat, odczytaj jej dane
        if self.lyrd is not False:
            if self.lyrd.isValid():
                self.ui.lineEdit_dzkat.setText(
                    self.lyrd.dataProvider().dataSourceUri().split("|")[0])

        self.ui.pushButton_klu.clicked.connect(self.pobierz_klu)
        self.ui.pushButton_dzkat.clicked.connect(self.pobierz_dzkat)
        self.ui.pushButton_bazy.clicked.connect(self.pobierz_bazy)
        self.ui.comboBox_ident.currentTextChanged.connect(self.identyfikuj)
        self.ui.pushButton_ok.clicked.connect(self.zatwierdz)
        # sposob podpowiedziany w wczytaj_pola() przed podlaczeniem sygnalu
        if self.ui.comboBox_ident.currentIndex() > 0:
            self.identyfikuj()

    def zatwierdz(self):
        self.kontynuuj = True

    def wczytaj_pola(self):
        """Metoda uzupelnia comboboxy na podstawie podanej warstwy"""
        # wybierz nazwy pol z warstwy, ktore nie sa numeryczne
        self.pola = ['---'] + [x.name() for x in self.lyrk.dataProvider(
                                    ).fields().toList() if not x.isNumeric()]

        # wyczysc wszystkie comboboxy z kolumnami
        comboboxy = [
            self.ui.comboBox_sq,
            self.ui.comboBox_au,
            self.ui.comboBox_landid,
        ]

        # wyczysc i dodaj przetworzone pola do comboboxow
        for x in comboboxy:
            x.clear()
            x.addItems(self.pola)

        self.podpowiedz_pola()

    def podpowiedz_pola(self):
        """Podpowiada kolumny (pierwsza pasujaca nazwa z listy kandydatow,
        bez wzgledu na wielkosc liter) i sposob identyfikacji
        wg kolumn warstwy. Uzytkownik moze wszystko zmienic."""
        def znajdz(kandydaci):
            male = {p.lower(): p for p in self.pola[1:]}
            for k in kandydaci:
                if k.lower() in male:
                    return male[k.lower()]
            return None

        au = znajdz(KANDYDACI_AU)
        sq = znajdz(KANDYDACI_SQ)
        landid = znajdz(KANDYDACI_LANDID)
        for combo, pole in ((self.ui.comboBox_au, au),
                            (self.ui.comboBox_sq, sq),
                            (self.ui.comboBox_landid, landid)):
            if pole:
                combo.setCurrentText(pole)

        # sposob identyfikacji wg kolumn nowo wybranej warstwy (np. UZYTKI
        # po KLU przelacza na "Tylko AU")
        if au and sq:
            self.ui.comboBox_ident.setCurrentIndex(1)  # AU i SQ
        elif landid:
            self.ui.comboBox_ident.setCurrentIndex(2)  # LANDID
        elif au:
            self.ui.comboBox_ident.setCurrentIndex(IDENT_UZYTKI)

    def pobierz_klu(self):
        """Metoda pobiera wskazaną przez użytkownika warstwę i ją przetwarza"""
        if self.lyrd:
            self.kat = os.path.dirname(
                self.lyrd.dataProvider().dataSourceUri().split("|")[0])

        warstwa = QFileDialog().getOpenFileName(self,
                                                'Wskaż warstwę',
                                                katalog_startowy(self.kat),
                                                "ESRI shp (*.shp)")[0]
        try:
            self.lyrk = QgsVectorLayer(warstwa, "klu", "ogr")
            self.ui.lineEdit_klu.setText(
                self.lyrk.dataProvider().dataSourceUri().split("|")[0])
            self.ui.comboBox_ident.setDisabled(False)
            self.wczytaj_pola()
        except:  # nopep8
            message = QMessageBox()
            message.setIcon(QMessageBox.Information)
            message.setWindowTitle('Błąd')
            message.setText(
                'Nie udało się odnaleźć podanej warstwy')
            message.addButton(u"Zamknij", QMessageBox.ActionRole)
            message.exec_()

            self.lyrk = False
            self.ui.comboBox_ident.setDisabled(True)

    def pobierz_dzkat(self):
        """Metoda pobiera wskazaną przez użytkownika warstwę i ją przetwarza"""

        if self.lyrk:
            self.kat = os.path.dirname(
                self.lyrk.dataProvider().dataSourceUri().split("|")[0])
        warstwa = QFileDialog().getOpenFileName(self,
                                                'Wskaż warstwę',
                                                katalog_startowy(self.kat),
                                                "ESRI shp (*.shp)")[0]
        try:
            self.lyrd = QgsVectorLayer(warstwa, "dz", "ogr")
            self.ui.lineEdit_dzkat.setText(
                self.lyrd.dataProvider().dataSourceUri().split("|")[0])
        except:  # nopep8
            message = QMessageBox()
            message.setIcon(QMessageBox.Information)
            message.setWindowTitle('Błąd')
            message.setText(
                'Nie udało się odnaleźć podanej warstwy')
            message.addButton(u"Zamknij", QMessageBox.ActionRole)
            message.exec_()

            self.lyrd = False

    def pobierz_bazy(self):
        """Metoda pobiera wskazany przez użytkownika katalog"""
        if self.lyrk:
            self.kat = os.path.dirname(self.lyrk.dataProvider().dataSourceUri(
                ).split("|")[0])
        bazy_kat = QFileDialog().getExistingDirectory(
            self,
            "Katalog z bazami danych",
            katalog_startowy(self.kat, szukaj_bazy=True))

        if platform.system()[:3] == 'Win':
            self.ile_baz = len(glob.glob(os.path.join(bazy_kat, '*.mdb')))
        else:
            self.ile_baz = len(glob.glob(os.path.join(bazy_kat, '*.sqlite')))
        # self.ile_baz = len(glob.glob(os.path.join(bazy_kat, '*.mdb')))

        if self.ile_baz > 0:
            self.ui.label_bazy.setText("Znalazałem baz: "+str(self.ile_baz))
            self.ui.lineEdit_bazy.setText(bazy_kat)

        else:
            self.ui.label_bazy.setText("Nie znaleziono baz danych")

    def identyfikuj(self):
        """ Metoda sprawdza wybór uzytkownika i
            udostepnia odpowiednie pola do wyboru"""
        # klasa tylko przy "AU i SQ" (UZYTKI nie maja klasy - SQ z bazy)
        self.ui.comboBox_sq.setEnabled(
            self.ui.comboBox_ident.currentIndex() != IDENT_UZYTKI)
        if self.ui.comboBox_ident.currentIndex() == IDENT_UZYTKI:
            self.ui.groupBox_adradm.setDisabled(True)
            self.ui.pushButton_ok.setDisabled(False)
            self.ui.groupBox_kol.setDisabled(False)
            return
        if self.ui.comboBox_ident.currentText() == '---':
            self.ui.groupBox_adradm.setDisabled(True)
            self.ui.groupBox_kol.setDisabled(True)
            self.ui.pushButton_ok.setDisabled(True)
        elif self.ui.comboBox_ident.currentText()[:3] == 'AU ':
            self.ui.groupBox_adradm.setDisabled(True)
            self.ui.pushButton_ok.setDisabled(False)
            self.ui.groupBox_kol.setDisabled(False)
        elif self.ui.comboBox_ident.currentText()[:3] == 'LAN':
            self.ui.groupBox_adradm.setDisabled(False)
            self.ui.pushButton_ok.setDisabled(False)
            self.ui.groupBox_kol.setDisabled(True)
