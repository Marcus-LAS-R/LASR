# -*- coding: utf-8 -*-
"""Kopie manipulacyjne jako ZIP-y - jedna kopia to jeden plik, także gdy
obejmuje bazę razem z warstwą. Bazy pakują się do ok. 10% rozmiaru w ułamku
sekundy (poziom 6: wyraźnie lepszy stosunek zysku do czasu niż 9 i LZMA, a ZIP
otworzy się w Eksploratorze na każdym komputerze). Bez QGIS-a."""
import os
import shutil
import zipfile

POZIOM = 6


def dluga_sciezka(sciezka):
    """Na Windows dokłada do ścieżki bezwzględnej przedrostek "\\\\?\\", który
    zdejmuje limit 260 znaków (MAX_PATH). Długie nazwy baz (np. spółek
    wspólnot) powtarzają się w katalogu i w nazwie kopii - ścieżka ZIP-a
    przekraczała limit, a Windows zgłaszał mylący FileNotFoundError."""
    if os.name != 'nt' or not sciezka:
        return sciezka
    sciezka = os.path.abspath(sciezka)
    if sciezka.startswith('\\\\?\\'):
        return sciezka
    if sciezka.startswith('\\\\'):
        return '\\\\?\\UNC\\' + sciezka[2:]
    return '\\\\?\\' + sciezka


def spakuj(sciezka_zip, pliki):
    """Tworzy ZIP z [(ścieżka źródła, nazwa w ZIP-ie)]. Przez plik tymczasowy
    i z kontrolą sum: na miejscu docelowym pojawia się tylko sprawdzony ZIP.
    Błąd leci do wywołującego - bez kopii operacja nie może ruszyć."""
    docelowy = dluga_sciezka(sciezka_zip)
    tymczasowy = docelowy + '.tmp'
    try:
        with zipfile.ZipFile(tymczasowy, 'w', zipfile.ZIP_DEFLATED,
                             compresslevel=POZIOM, allowZip64=True) as zf:
            for zrodlo, nazwa in pliki:
                zf.write(dluga_sciezka(zrodlo), nazwa)
        with zipfile.ZipFile(tymczasowy) as zf:
            zly = zf.testzip()
            if zly is not None:
                raise zipfile.BadZipFile(f'uszkodzony plik w kopii: {zly}')
        os.replace(tymczasowy, docelowy)
    except BaseException:
        if os.path.exists(tymczasowy):
            os.remove(tymczasowy)
        raise
    return sciezka_zip


def wypakuj_plik(sciezka_zip, nazwa, cel):
    """Przywraca jeden plik z kopii (nadpisuje cel)."""
    with zipfile.ZipFile(dluga_sciezka(sciezka_zip)) as zf, \
            zf.open(nazwa) as zr, open(dluga_sciezka(cel), 'wb') as doc:
        shutil.copyfileobj(zr, doc)
