import os
import platform
from .przyciski import QMessageBox
from qgis.core import Qgis

from .baza_wrapper import Baza, znajdz_baze_do_wydz
from .baza_przetworz import Przetworz
from .pw import PasekPostepu
from . import raporty, waypointy
from .edycja_atrybutow import zmien_atrybuty


class KontrolaLs:
    def __init__(self, iface):
        self.iface = iface
        self.ls = False
        self.baza = False
        self.kat = ''
        self.dopisane = 0
        self.waypointy_sc = None
        self.uzytki = []
        self.wlasnosci = []
        # {PARCELID: pole ewid.} - dzialki w bazie bez klasouzytkow
        self.bez_klasouzytkow = {}
        self.wl = 'OF'

        self.puste_lid = 0  # licz feat z pustymi landid
        self.zdublowane_lid = []  # poligony ze zdublowanym landid

        # slownik ls z warstwy w postaci landid: {pola wymagane w warstwie}
        self.d_ls = {}

        self.pola_ls = [
            'LANDID', 'PARCELID', 'AU', 'SQ', 'LAND_AR', 'LAND_POW',
            'COMMUNITY', 'MUNICIP', 'COUNTY', 'DISTRICT', 'PARCELNR', 'GRP',
            'PARCEL_AR', 'PARCEL_POW',
            'NIELES', 'ARK', 'SPRAWDZ',
        ]

    def dane_wejsciowe(self, ls=''):
        """Sprawdz czy uzytkownik podał warstwe ls na której chce działać,
        bądz czy zaznaczył ja w TOC oraz czy ta warstwa spełania kryteria
        Zwraca True
        """

        if ls != '':
            self.ls = ls
        else:
            try:
                self.ls = self.iface.activeLayer()
                if self.ls is None:
                    self.iface.messageBar().pushMessage(
                        'BŁĄD', 'Proszę zaznaczyć warstwę Ls', Qgis.Critical
                    )
                    return False
            except Exception:
                self.iface.messageBar().pushMessage(
                    'BŁĄD', 'Proszę zaznaczyć warstwę Ls', Qgis.Critical
                )
                return False

        pola_braki = [
            y for y in self.pola_ls
            if y not in [x.name() for x in self.ls.fields()]]
        if len(pola_braki) > 0:
            self.iface.messageBar().pushMessage(
                'BRAK WYMAGANYCH PÓL',
                'Brakuje pól we wskazanej warstwie: [' +
                ', '.join(pola_braki)+']',
                Qgis.Critical
            )
            return False

        # znajdz baze
        self.kat = os.path.dirname(
            self.ls.dataProvider().dataSourceUri().split("|")[0])

        baza_sc = znajdz_baze_do_wydz(self.iface, self.ls, 1)
        if baza_sc is False:
            return False

        self.baza = Baza(baza_sc)
        if self.baza.polacz():
            self.uzytki = self.baza.uzytki()
            self.wlasnosci = self.baza.wlasnosci()
            self.bez_klasouzytkow = self.baza.dzialki_bez_uzytkow()
        else:
            self.iface.messageBar().pushMessage(
                'BAZA', 'Nie udało połączyć się z: ' + baza_sc, Qgis.Warning)
            return False

        message = QMessageBox()
        message.setIcon(QMessageBox.Information)
        message.setWindowTitle('Własności')
        message.setText('Wybierz własności do analizy')
        message.addButton("OF", QMessageBox.ActionRole)
        message.addButton("OPiF", QMessageBox.ActionRole)
        wl = message.exec_()

        if wl == 0:
            self.wl = 'OF'
        else:
            self.wl = 'OP'

        self.postep = PasekPostepu(self.iface).stworz_pasek(
            'Sprawdzanie Ls-ów'
        )
        return True

    def przetworz_dane(self):
        # przetworz dane z bazy danych
        self.postep.setValue(5)
        self.p = Przetworz()
        self.p.dodaj_uzytki(self.uzytki)
        self.p.dodaj_wlasnosci(self.wlasnosci)
        self.postep.setValue(15)
        self.p.przetworz_dzialki()
        self.p.przetworz_uzytkowanie()

        uzup = {}
        for ft in self.ls.getFeatures():
            pomin = False
            if ft['LANDID'] in self.d_ls:
                self.zdublowane_lid.append(ft['LANDID'])

            if self.baza.isNone(ft['LANDID']) == '':
                self.puste_lid += 1
                pomin = True

            self.d_ls[ft['LANDID']] = {
                x: self.baza.isNone(ft[x]) for x in self.pola_ls
            }
            self.d_ls[ft['LANDID']]['id'] = ft.id()
            self.d_ls[ft['LANDID']]['feat'] = ft

            if not pomin:
                s = self.sprawdz_puste(ft['LANDID'])
                if len(s.keys()) > 0:
                    for k, v in s.items():
                        self.d_ls[ft['LANDID']][k] = v

                    uzup[ft.id()] = s

        self.dopisane = len(uzup)
        print(uzup)
        fnm = self.ls.dataProvider().fieldNameMap()
        dopis = {k: {fnm[x]: y for x, y in v.items()} for k, v in uzup.items()}
        zmien_atrybuty(self.ls, dopis)

    def sprawdz_puste(self, lid):  # noqa
        # metoda sprawdza czy wpis w sl o podanym landid posiada uzupelnione
        # informacje, jezeli nie dopisuj co potrzeba do sprawdzenia oraz
        # generuje slownik ktory na koncy sprawdzanaia zostanie dopisany do shp
        # z bazy
        if lid not in self.d_ls.keys():
            print('Brak w bazie, LANDID: '+lid)
            return {}

        if len(lid) < 14:
            print('za krótki LANDID: '+lid)
            return {}

        s = {}
        if self.d_ls[lid]['COUNTY'] != lid[:2]:
            s['COUNTY'] = lid[:2]
        if self.d_ls[lid]['DISTRICT'] != lid[2:4]:
            s['DISTRICT'] = lid[2:4]
        if self.d_ls[lid]['MUNICIP'] != lid[4:7]:
            s['MUNICIP'] = lid[4:7]
        if self.d_ls[lid]['COMMUNITY'] != lid[7:11]:
            s['COMMUNITY'] = lid[7:11]

        # LANDID = PARCELID + '.' + AU + SQ, a PARCELID to ADMIN[.ARK].NUMER
        # - numer działki jest zawsze PRZEDOSTATNIM segmentem, a PARCELID
        # wszystkim OPRÓCZ ostatniego (AU+SQ). Dawniej pozycję numeru
        # zgadywano z CAŁKOWITEJ liczby segmentów (4 = jest ARK, inaczej
        # numer na pozycji 1) - jeśli PARCELID był już wcześniej okaleczony
        # (np. przez tę samą metodę przy poprzednim uruchomieniu), dawało to
        # 3 segmenty zamiast 4 i błędnie brało ARK za numer działki,
        # obcinając PARCELID - błąd samopodtrzymujący się. Odporne na to
        # liczenie "od końca" (jak w baza_kontrola_dzkat.py) nie zależy od
        # tego, czy ARK jest obecny.
        czesci = lid.split('.')
        if len(czesci) < 3:
            print('Niepoprawny LANDID: '+lid)
            nr = lid
            parcelid_z_lid = lid
        else:
            nr = czesci[-2]
            parcelid_z_lid = '.'.join(czesci[:-1])
            if len(czesci) == 4 and self.d_ls[lid]['ARK'] != czesci[1]:
                s['ARK'] = czesci[1]

        if self.d_ls[lid]['PARCELNR'] != nr:
            s['PARCELNR'] = nr
        if self.d_ls[lid]['PARCELID'] != parcelid_z_lid:
            s['PARCELID'] = parcelid_z_lid
        pow_graf = round(
            self.d_ls[lid]['feat'].geometry().area()/10000, 4)
        if self.d_ls[lid]['LAND_POW'] != pow_graf:
            s['LAND_POW'] = pow_graf

        if lid in self.p.uzytki:
            if self.d_ls[lid]['AU'] != self.p.uzytki[lid][0]:
                s['AU'] = self.p.uzytki[lid][0]
            if self.d_ls[lid]['SQ'] != self.p.uzytki[lid][1]:
                s['SQ'] = self.p.uzytki[lid][1]
            if self.d_ls[lid]['LAND_AR'] != self.p.uzytki[lid][2]:
                s['LAND_AR'] = self.p.uzytki[lid][2]

            dzid = lid[4:11] + '.' + nr
            if dzid in self.p.sl_kody_wlasciceli_na_dzialce:
                wlas_set = set(self.p.sl_kody_wlasciceli_na_dzialce[dzid])
                if wlas_set == set(['OF']):
                    grp = '10'
                else:
                    grp = '99'

                if grp != self.d_ls[lid]['GRP']:
                    s['GRP'] = grp

            if self.p.uzytki[lid][3] in self.p.dzialki:
                parcar = self.p.dzialki[self.p.uzytki[lid][3]][3]
                if parcar != self.d_ls[lid]['PARCEL_AR']:
                    s['PARCEL_AR'] = parcar

        return s

    def zestawienia(self):
        self.postep.setValue(20)
        # metoda zbiorcza do wygenerowania zestawien
        self.ls_w_shp = [k for k, v in self.d_ls.items()
                         if v['AU'].upper() == 'LS']
        self.ls_w_bazie = []
        self.brakujace_ls_w_shp = []
        self.brakujace_ls_w_bazie = []
        self.pow_zerowe_baza = []
        self.rozb_pow = []
        self.dz_bez_klas = []  # [[PARCELID, pole ewid., [LANDID w SHP]]]

        self.zestaw_dane()

    def zestaw_dane(self):
        """Metoda zbiorcza do zestawienia wszystkich niezbednych tablic
        """
        self.zestaw_ile_ls_bazie()
        self.postep.setValue(30)
        self.zestaw_liste_brakujacych_ls_w_shp()
        self.postep.setValue(40)
        self.zestaw_liste_brakujacych_ls_w_bazie()
        self.postep.setValue(50)
        self.zestaw_liste_zerowych_ls_w_bazie()
        self.postep.setValue(60)
        self.zestaw_rozb_pow()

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
                if k not in self.ls_w_shp and
                self.p.uzytki[k][3][4:] not in self.p.dz_op
            ]
        else:
            self.brakujace_ls_w_shp = [
                [k, self.p.uzytki[k][2]] for k in self.p.ls
                if k not in self.ls_w_shp
            ]
        # LANDID = PARCELID + '.' + AU+SQ - naturalnie po LANDID to po
        # PARCELID, a w działce po użytku
        self.brakujace_ls_w_shp.sort(key=lambda x: waypointy.klucz_naturalny(x[0]))

    def zestaw_liste_brakujacych_ls_w_bazie(self):
        if self.wl == 'OF':
            self.brakujace_ls_w_bazie = [
                x for x in self.ls_w_shp
                if x not in self.p.ls and
                self.d_ls[x]['PARCELID'][4:] not in self.p.dz_op
            ]

        else:
            self.brakujace_ls_w_bazie = [
                x for x in self.ls_w_shp if x not in self.p.ls]
        self.brakujace_ls_w_bazie.sort(key=waypointy.klucz_naturalny)

        # dzialki z obiektami w SHP, ktore w bazie nie maja zadnego
        # klasouzytku (tylko pole ewid.) - osobna sekcja zamiast "brak Ls
        # w bazie", bo brakuje calej klasyfikacji, nie jednego Ls
        wg_dz = {}
        for lid, v in self.d_ls.items():
            if v['PARCELID'] in self.bez_klasouzytkow:
                wg_dz.setdefault(v['PARCELID'], []).append(lid)
        self.dz_bez_klas = [
            [pid, self.bez_klasouzytkow[pid],
             sorted(wg_dz[pid], key=waypointy.klucz_naturalny)]
            for pid in sorted(wg_dz, key=waypointy.klucz_naturalny)]
        bez = {lid for _, _, lidy in self.dz_bez_klas for lid in lidy}
        self.brakujace_ls_w_bazie = [
            x for x in self.brakujace_ls_w_bazie if x not in bez]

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
        self.pow_zerowe_baza.sort(key=waypointy.klucz_naturalny)

    def zestaw_rozb_pow(self):
        for k, v in self.d_ls.items():
            if k not in self.p.uzytki:
                pass
            elif abs(v['feat'].geometry().area()/10000 -
                     self.p.uzytki[k][2]) > 0.15:
                self.rozb_pow.append([
                    k,
                    round(v['feat'].geometry().area()/10000, 4),
                    round(self.p.uzytki[k][2], 4),
                    round(abs(v['feat'].geometry().area()/10000 -
                              self.p.uzytki[k][2]), 4),
                ])

        self.rozb_pow = sorted(
            self.rozb_pow, key=lambda x: waypointy.klucz_naturalny(x[0]))

    def _parcelid_z_landid(self, lid):
        """Wylicza PARCELID z LANDID wg tej samej reguły co sprawdz_puste()
        - potrzebne dla Ls-ów brakujących w SHP, dla których nie ma
        obiektu (a więc i pola PARCELID) do odczytania wprost. PARCELID to
        LANDID bez ostatniego segmentu (AU+SQ) - niezależnie od tego, czy
        ARK jest obecny (patrz sprawdz_puste)."""
        return '.'.join(lid.split('.')[:-1])

    def _zbierz_waypointy(self):
        """Buduje listę waypointów (do Nawigatora błędów) z zestawień
        policzonych w zestawienia()."""
        wiersze = []

        for k, pow_rej in self.brakujace_ls_w_shp:
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'BRAKUJĄCE LSy [W SHP]', 'PARCELID',
                self._parcelid_z_landid(k),
                f'LANDID={k} pow_rej={pow_rej}', do_skopiowania=k,
                obiekt=f'Ls {k}', blad='Brak Ls w grafice (jest w bazie)'))

        for x in self.brakujace_ls_w_bazie:
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'BRAKUJĄCE LSy [W BAZIE]', 'PARCELID',
                self.d_ls[x]['PARCELID'], f'LANDID={x}', do_skopiowania=x,
                obiekt=f'Ls {x}', blad='Brak Ls w bazie (jest w grafice)'))

        for pid, pole, lidy in self.dz_bez_klas:
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'DZIAŁKI BEZ KLASOUŻYTKÓW [W BAZIE]',
                'PARCELID', pid,
                f'pole ewid. {pole}, w SHP: {", ".join(lidy)}',
                do_skopiowania=pid, obiekt=f'Działka {pid}',
                blad='W bazie tylko pole ewid., brak powierzchni '
                'klasoużytków'))

        for k in sorted(self.p.ls_podwojne, key=waypointy.klucz_naturalny):
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'POWÓJNE LS [BAZA]', 'LANDID', k,
                'Ls występuje w bazie więcej niż raz na tej działce',
                obiekt=f'Ls {k}', blad='Ls podwójny w bazie'))

        for k in self.pow_zerowe_baza:
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'LSy z ZEROWĄ POW', 'LANDID', k,
                '', obiekt=f'Ls {k}', blad='Zerowa powierzchnia Ls w bazie'))

        for k, pow_graf, pow_rej, roznica in self.rozb_pow:
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'LS ZE ZNACZNĄ RÓŻNICĄ POW.', 'LANDID', k,
                f'pow. graficzna {pow_graf}, rejestrowa {pow_rej}, '
                f'różnica {roznica}', obiekt=f'Ls {k}',
                blad='Duża różnica pow. graficznej i rejestrowej'))

        # self.zdublowane_lid ma wpis za KAŻDY dodatkowy poligon ponad
        # pierwszy (więc przy 3 poligonach z tym samym LANDID pojawi się tu
        # 2 razy) - do nawigacji wystarczy raz na unikalny LANDID, bo
        # nawigator i tak pokazuje na mapie wszystkie obiekty pod danym
        # kluczem naraz (patrz nawigator_dock._pokaz_na_mapie).
        for k in sorted(set(self.zdublowane_lid), key=waypointy.klucz_naturalny):
            wiersze.append(waypointy.wiersz(
                'Kontrola Ls', 'ZDUBLOWANE LANDID [SHP]', 'LANDID', k,
                'Najprawdopodobniej niepołączone w multipoligony',
                obiekt=f'Ls {k}', blad='Ten sam LANDID w kilku obiektach '
                'grafiki'))

        return wiersze

    def generuj_raport(self):  # noqa
        """Metoda generuj raport zapisany w zmiennej self.wypis"""
        self.postep.setValue(80)
        self.wypis = '-----[ RAPORT ]------\n\n'
        self.wypis += 'Ls w shp: ' + str(len(self.ls_w_shp)) + '\n'
        self.wypis += 'Ls w bazie: ' + str(self.ls_w_bazie) + '\n\n'

        if len(self.p.ls_podwojne) > 0:
            self.wypis += '-->Dzkat ze zdublowanymi Ls w bazie: ' + \
                str(len(self.p.ls_podwojne)) + '\n'

        if len(self.pow_zerowe_baza) > 0:
            self.wypis += '-->Ls z zerową pow w bazie: ' + \
                str(len(self.pow_zerowe_baza)) + '\n'

        if self.puste_lid > 0:
            self.wypis += '\n-->Poligony z nieuzupełnionym LANDID: ' + \
                str(self.puste_lid) + '\n'

        if len(self.zdublowane_lid) > 0:
            self.wypis += '-->Poligony z powtórzonym LANDID: ' + \
                str(len(self.zdublowane_lid)) + '\n'

        self.wypis += '\nBrakujących Ls-ów w [w shp]: ' + \
            str(len(self.brakujace_ls_w_shp)) + '\n'

        self.wypis += 'Brakujących Ls-ów [w bazie]: ' + \
            str(len(self.brakujace_ls_w_bazie)) + '\n'

        if self.dz_bez_klas:
            self.wypis += '-->Działki bez klasoużytków w bazie: ' + \
                str(len(self.dz_bez_klas)) + '\n'

        self.wypis += '\n\n\n'

        if self.dz_bez_klas:
            self.wypis += '---DZIAŁKI BEZ KLASOUŻYTKÓW [W BAZIE]---\n'
            self.wypis += 'W bazie tylko pole ewidencyjne, brak ' + \
                'powierzchni użytków (zwykle GML bez klasoużytków): ' + \
                str(len(self.dz_bez_klas)) + '\n\n'
            self.wypis += 'PARCELID\tpole ewid.\tLANDID w SHP\n'
            self.wypis += '\n'.join(
                '%s\t%s\t%s' % (pid, pole, ', '.join(lidy))
                for pid, pole, lidy in self.dz_bez_klas)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.zdublowane_lid) > 0:
            self.wypis += '---ZDUBLOWANE LANDID [SHP]----------\n'
            self.wypis += '(Najprawdopodobniej niepołączone w multipoligony)\n'
            self.wypis += 'Zdublowane LANDID: ' + \
                str(len(self.zdublowane_lid)) + '\n\n'
            sort_temp = sorted(self.zdublowane_lid, key=waypointy.klucz_naturalny)
            self.wypis += '\n'.join(sort_temp)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.p.ls_podwojne) > 0:
            self.wypis += '---POWÓJNE LS [BAZA]----------\n'
            self.wypis += 'Podwójne Ls-y: ' + \
                str(len(self.p.ls_podwojne)) + '\n\n'
            sort_temp = sorted(self.p.ls_podwojne, key=waypointy.klucz_naturalny)
            self.wypis += '\n'.join(sort_temp)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.brakujace_ls_w_shp) > 0:
            self.wypis += '---BRAKUJĄCE LSy [W SHP]----------\n'
            self.wypis += 'Brakujących Ls-ów: ' + \
                str(len(self.brakujace_ls_w_shp)) + '\n\n'
            self.wypis += '\n'.join([
                '\t'.join([x[0], str(x[1])])
                for x in self.brakujace_ls_w_shp
            ])
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.brakujace_ls_w_bazie) > 0:
            self.wypis += '---BRAKUJĄCE LSy [W BAZIE]--------\n'
            self.wypis += 'Brakujących Ls-ów: ' + \
                str(len(self.brakujace_ls_w_bazie)) + '\n\n'
            self.wypis += '\n'.join(self.brakujace_ls_w_bazie)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.pow_zerowe_baza) > 0:
            self.wypis += '---LSy z ZEROWĄ POW---------------\n'
            self.wypis += 'Ls z zerową pow w bazie: ' + \
                str(len(self.pow_zerowe_baza)) + '\n\n'
            self.wypis += '\n'.join(self.pow_zerowe_baza)
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        if len(self.rozb_pow) > 0:
            self.wypis += '---LS ZE ZNACZNĄ RÓŻNICĄ POW.-----\n'
            self.wypis += 'Ls z dużą rozbieżnością powierzchni: ' + \
                str(len(self.rozb_pow)) + '\n\n'
            self.wypis += 'adr_adm\tpow_graf\tpow_rej\troznica\n'
            try:
                self.wypis += '\n'.join(
                    ["\t".join(map(str, x)) for x in self.rozb_pow])
            except Exception:  # nopep8
                self.wypis += 'Coś poszło nie tak jak powinno!'
            self.wypis += '\n' + 33 * '-' + '\n\n\n'

        self.wypis += '\n-----[ KONIEC RAPORTU ]------'

        self.postep.setValue(90)
        # raport obok bazy (starsze raporty Ls - przygotowanie i kontrola -
        # do Raporty/Archiwum), waypointy do Raporty
        kat_bazy = os.path.dirname(os.path.abspath(self.baza.baza))
        kat_rap = waypointy.katalog_raportow(kat_bazy)
        self.rap_sc = os.path.join(
            kat_bazy, "ls_kontrola_"+self.baza.czas+".txt")

        plik = open(self.rap_sc, 'w', encoding='cp1250')
        plik.write(self.wypis)
        plik.close()
        raporty.archiwizuj_starsze(self.rap_sc, 'LS', self.iface)

        wiersze_wp = self._zbierz_waypointy()
        if len(wiersze_wp) > 0:
            self.waypointy_sc = os.path.join(
                kat_rap, "ls_waypointy_"+self.baza.czas+".csv")
            waypointy.zapisz(self.waypointy_sc, wiersze_wp)

        self.iface.messageBar().clearWidgets()
        message = QMessageBox()
        message.setIcon(QMessageBox.Information)
        message.setWindowTitle('Raport')
        message.setText('Pokazać raport ze sprawdzania Ls?')
        message.addButton("Nie", QMessageBox.ActionRole)
        message.addButton("Tak", QMessageBox.ActionRole)
        pok_rap = message.exec_()

        if pok_rap == 1:
            if platform.system()[:3] == 'Win':
                os.startfile(self.rap_sc)
            else:
                import subprocess
                subprocess.call(['kate', self.rap_sc])

        ilosc = ' (Nic nie dopisywano w warstwie)'
        if self.dopisane > 0:
            ilosc = ' (dopisano informacje do '+str(self.dopisane)+' uż.)'
        self.iface.messageBar().pushMessage(
            'OK', 'Zakończone sprawdzanie Ls' + ilosc)
