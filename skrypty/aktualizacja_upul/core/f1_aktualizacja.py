"""F1 — Aktualizacja drzewostanu o N lat (postarzenie + przyrosty wymiarów).

Cel operacji
------------
Po N latach (domyślnie 10, pole „Dodaj lat" w oknie) od poprzedniego
pomiaru baza jest „przeterminowana". F1 robi:

1. Wiek (`SPECIES_AGE`, tylko gdy nie jest NULL):
   * wiek przed dodaniem ≤ 20 (`f1.round_above_age`) → `wiek + N` dokładnie
     (np. 5 + 12 = 17),
   * wiek > 20 → `wiek + N` zaokrąglone do najbliższej piątki
     (`f1.round_to`; np. 27 + 15 = 42 → 40, 42 + 15 = 57 → 55),
   * jeśli zaokrąglenie dałoby dubel w unikalnym indeksie
     (wydzielenie + piętro + gatunek + wiek), rekord dostaje wiek BEZ
     zaokrąglenia i trafia do osobnej sekcji raportu.
2. Wymiary (`HEIGHT`, `BHD`): przyrost wg tabeli klas wiekowych z
   `config/constants.json` (sekcja `f1.growth_table`) dla NOWEGO wieku —
   przedziały `11–20`, `21–40`, `41–60`, `61–80`, `81–100`, `>100`.
   Tabela jest na 10 lat — przyrost skalowany × N/10 (`przyrosty`);
   HEIGHT zaokrąglony do 0,1, BHD do pełnych cm.
3. Masa: `VOLUME`, `VOLUME_TEMP` × mnożnik proporcjonalny do N
   (`mnoznik_masy`: 1 + (1,1 − 1) × N/10, np. +13 lat → ×1,13).

Filtr
-----
* `SPECIES_AGE IS NOT NULL` — bez wieku nie ma jak liczyć przyrostów.
* D1.1 — domyślnie **NIE** filtrujemy `STOREY_CD='DRZEW'` (instrukcja
  nie wymaga; flaga w configu `f1.filter_storey_drzew` pozwala włączyć,
  jeśli klient kiedyś zażąda).
* Nalot, podrost i podsadzenia (`f1.skip_storeys`: NAL, PODR, PODRII,
  PODS) są pomijane
  w całości — wiek i wymiary zostają bez zmian.

Pomijanie NULL-i (D1.4)
-----------------------
Jeśli którakolwiek z kolumn `HEIGHT/BHD/VOLUME/VOLUME_TEMP` jest NULL —
zmieniamy **tylko** `SPECIES_AGE` i raportujemy rekord. Powód: `NULL + 4`
w SQL daje NULL, czyli bezmyślne UPDATE zniszczyłoby dotychczasowe wartości
(historyczna pułapka starego kodu, który robił UPDATE bez WHERE).

Zapis (unikalny indeks z wiekiem)
---------------------------------
Przy dowolnym N i zaokrąglaniu kolejność UPDATE nie wystarcza, żeby
uniknąć chwilowych kolizji w indeksie. Dlatego zapis jest dwufazowy
(jak w `opis_warstwy.plan_zapisu`): najpierw wszystkie zmieniane rekordy
dostają tymczasowy, unikalny wiek ujemny, potem wartości docelowe.
"""

import math
import os

from .db import table_exists
from .reporting import Report
from .versioning import VersionManager


def prior_run(conn, config):
    """Zwraca dict {timestamp, user_note} ostatniego committed F1, lub None."""
    cursor = conn.cursor()
    vtable = config.table("versions")
    if not table_exists(cursor, vtable):
        return None
    cursor.execute(
        f"SELECT TOP 1 [TIMESTAMP], USER_NOTE FROM {vtable} "
        f"WHERE OPERATION = 'F1' AND [STATUS] = 'committed' "
        f"ORDER BY VERSION_ID DESC"
    )
    row = cursor.fetchone()
    return {"timestamp": row[0], "user_note": row[1]} if row else None


def _os_username():
    return os.environ.get("USERNAME") or os.environ.get("USER") or "?"


OPERATION = "F1"
PK = "SPEC_STOR_INT_NUM"
AGE_INCREMENT = 10  # domyślne N, gdy nie podano `years` i brak w configu
VOLUME_COLUMNS = ("VOLUME", "VOLUME_TEMP")
DIMENSION_COLUMNS = ("HEIGHT", "BHD")


def zaokraglij(wartosc, krok):
    """Zaokrągla do najbliższej wielokrotności `krok` (połówki w górę)."""
    return int(math.floor(float(wartosc) / krok + 0.5)) * krok


def nowy_wiek(age, years, prog, krok):
    """Zwraca (wiek_dokładny, wiek_docelowy) po dodaniu `years` lat.

    Wiek ≤ `prog` (przed dodaniem) — bez zaokrąglenia; starszy —
    zaokrąglony do `krok`.
    """
    dokladny = age + years
    if age <= prog:
        return dokladny, dokladny
    return dokladny, zaokraglij(dokladny, krok)


def przyrosty(config, new_age, years):
    """(przyrost HEIGHT, przyrost BHD) dla nowego wieku, przeskalowane
    z tabeli 10-letniej na `years` lat. HEIGHT do 0,1, BHD do jedności."""
    h, b = config.growth_delta(new_age)
    skala = years / 10.0
    return round(h * skala, 1), int(math.floor(b * skala + 0.5))


def mnoznik_masy(config, years):
    """Mnożnik VOLUME proporcjonalny do liczby lat (config = 10 lat)."""
    return 1 + (config.f1_volume_multiplier - 1) * years / 10.0


def _rozwiaz_duble(cursor, fss, wiek_plan):
    """Cofa zaokrąglenie tam, gdzie dałoby dubel w unikalnym indeksie.

    Args:
        cursor: Kursor bazy.
        fss: Nazwa tabeli F_STOREY_SPECIES.
        wiek_plan: dict pk -> {"dokladny", "docelowy"} — modyfikowany
            w miejscu (`docelowy` = `dokladny` dla cofniętych).

    Returns:
        Lista (pk, arodes, storey, species, dokladny, zaokraglony) rekordów,
        które zostały bez zaokrąglenia.

    Raises:
        RuntimeError: Gdy dubel zostaje mimo cofnięcia zaokrągleń (dane
            w bazie już niespójne) — nic nie jest zapisywane.
    """
    cursor.execute(
        f"SELECT {PK}, ARODES_INT_NUM, STOREY_CD, SPECIES_CD, SPECIES_AGE "
        f"FROM {fss}"
    )
    wszystkie = cursor.fetchall()
    cofniete = {}
    while True:
        grupy = {}
        for pk, aint, st, sp, age in wszystkie:
            plan = wiek_plan.get(pk)
            wiek = plan["docelowy"] if plan else age
            if wiek is None:
                continue
            grupy.setdefault((aint, st, sp, wiek), []).append((pk, aint, st, sp))
        zmiana = False
        konflikty = []
        for (aint, st, sp, wiek), lst in grupy.items():
            if len(lst) < 2:
                continue
            zaokr = [r for r in lst
                     if r[0] in wiek_plan
                     and wiek_plan[r[0]]["docelowy"] != wiek_plan[r[0]]["dokladny"]]
            if not zaokr:
                konflikty.append((aint, st, sp, wiek, [r[0] for r in lst]))
                continue
            for pk, a, s, g in zaokr:
                p = wiek_plan[pk]
                cofniete[pk] = (pk, a, s, g, p["dokladny"], p["docelowy"])
                p["docelowy"] = p["dokladny"]
                zmiana = True
        if not zmiana:
            if konflikty:
                opis = "; ".join(
                    f"ARODES_INT_NUM={a} {s}/{g} wiek {w} (SPEC_STOR_INT_NUM {pks})"
                    for a, s, g, w, pks in konflikty[:10])
                raise RuntimeError(
                    "Po aktualizacji wieku powstałyby duble gatunek+wiek "
                    f"w warstwie ({len(konflikty)}): {opis}. Nic nie zapisano.")
            return list(cofniete.values())


def run(conn, config, mdb_path, dry_run, user_note="", years=None,
        arodes=None):
    """Wykonuje operację F1 — pełen cykl: filtruj, oblicz, zapisz, zaraportuj.

    Algorytm
    --------
    1. **SELECT** rekordów z `F_STOREY_SPECIES` spełniających filtr:
       `SPECIES_AGE IS NOT NULL`, bez nalotu/podrostu (opcjonalnie
       + `STOREY_CD='DRZEW'`).
    2. **Nowy wiek** każdego rekordu (`nowy_wiek`), potem `_rozwiaz_duble`
       cofa zaokrąglenie tam, gdzie powstałby dubel w indeksie.
    3. **Plan** `[{pk, changes: [(col, old, new), ...]}, ...]`:
       * NULL w wymiarach → tylko `SPECIES_AGE` (+ wpis `skip`),
       * inaczej przyrosty `config.growth_delta(nowy_wiek)` i mnożnik masy.
    4. **Dry-run**: tylko liczniki + plik raportu.
    5. **Commit**: faza A (wiek tymczasowy ujemny), faza B (wartości
       docelowe), snapshoty w `VersionManager`.

    Args:
        conn: Otwarte połączenie do MDB.
        config: Instancja `Config` (mnożniki, growth_table, nazwy tabel).
        mdb_path: Ścieżka pliku MDB — do umieszczenia raportu obok bazy.
        dry_run: True → tylko symulacja, False → faktyczny commit + snapshot.
        user_note: Opcjonalna notatka — ląduje w `_LRT_VERSIONS.USER_NOTE`
            (dopisywana jest liczba lat).
        years: Liczba dodawanych lat (None → `config.f1_default_years`).
        arodes: Opcjonalny zbiór ARODES_INT_NUM — aktualizowane tylko te
            wydzielenia (None = cała tabela). Kontrola dubli i tak bierze
            pod uwagę wszystkie rekordy.

    Returns:
        Instancja `Report` (liczniki, pominięcia, wiek bez zaokrąglenia,
        `version_id` przy commit). Plik raportu .txt jest już zapisany.
    """
    if years is None:
        years = config.f1_default_years
    years = int(years)
    if years < 1:
        raise ValueError(f"Liczba lat musi być dodatnia (podano {years}).")
    if not user_note:
        user_note = _os_username()
    user_note = f"{user_note}, +{years} lat"

    report = Report(OPERATION, mdb_path, dry_run)
    report.years = years
    fss = config.table("fss")
    prog = config.f1_round_above_age
    krok = config.f1_round_to

    where = "SPECIES_AGE IS NOT NULL"
    if config.f1_filter_storey_drzew:
        where += f" AND STOREY_CD = '{config.storey_drzew}'"
    skip_storeys = config.f1_skip_storeys
    if skip_storeys:
        # Nalot i podrost zostają bez zmian (wiek też) - pomijamy je w SELECT.
        lista = ", ".join(f"'{s}'" for s in skip_storeys)
        where += f" AND (STOREY_CD IS NULL OR STOREY_CD NOT IN ({lista}))"

    cursor = conn.cursor()
    cursor.execute(
        f"SELECT {PK}, SPECIES_AGE, HEIGHT, BHD, VOLUME, VOLUME_TEMP "
        f"FROM {fss} WHERE {where}"
    )
    rows = cursor.fetchall()
    if arodes is not None:
        arodes = set(arodes)
        cursor.execute(f"SELECT {PK}, ARODES_INT_NUM FROM {fss}")
        w_zakresie = {pk for pk, aint in cursor.fetchall() if aint in arodes}
        rows = [r for r in rows if r[0] in w_zakresie]

    wiek_plan = {}
    for pk, age, *_rest in rows:
        dokladny, docelowy = nowy_wiek(age, years, prog, krok)
        wiek_plan[pk] = {"dokladny": dokladny, "docelowy": docelowy}

    for pk, aint, st, sp, dokladny, zaokr in _rozwiaz_duble(cursor, fss, wiek_plan):
        report.age_not_rounded.append({
            "pk_value": pk, "arodes_int_num": aint, "storey": st,
            "species": sp, "age": dokladny, "rounded": zaokr,
        })

    plan = []
    multiplier = mnoznik_masy(config, years)

    for pk, age, height, bhd, volume, volume_temp in rows:
        report.processed += 1
        new_age = wiek_plan[pk]["docelowy"]

        if any(v is None for v in (height, bhd, volume, volume_temp)):
            # NULL w wymiarach — chronimy istniejące wartości (D1.4):
            # zmieniamy tylko wiek, resztę pomijamy z odpowiednim wpisem w raporcie.
            report.skip(pk, "HEIGHT/BHD/VOLUME/VOLUME_TEMP", "NULL w jednej z kolumn — pomijam wymiary")
            changes = []
            if new_age != age:
                changes.append(("SPECIES_AGE", age, new_age))
            plan.append({"pk": pk, "changes": changes})
            continue

        h_delta, b_delta = przyrosty(config, new_age, years)
        changes = []
        if new_age != age:
            changes.append(("SPECIES_AGE", age, new_age))
        changes += [
            ("HEIGHT", height, round(height + h_delta, 1)),
            ("BHD", bhd, bhd + b_delta),
            ("VOLUME", volume, volume * multiplier),
            ("VOLUME_TEMP", volume_temp, volume_temp * multiplier),
        ]
        plan.append({"pk": pk, "changes": changes})

    plan = [p for p in plan if p["changes"]]

    if dry_run:
        report.changed = len(plan)
        report.write()
        return report

    # Faza A — tymczasowy, unikalny wiek ujemny dla wszystkich rekordów,
    # którym zmienia się wiek. Chroni przed chwilowymi kolizjami w unikalnym
    # indeksie (wydzielenie + piętro + gatunek + wiek) w fazie B.
    tymczasowe = [e["pk"] for e in plan
                  if any(col == "SPECIES_AGE" for col, _o, _n in e["changes"])]
    for i, pk in enumerate(tymczasowe):
        cursor.execute(
            f"UPDATE {fss} SET SPECIES_AGE = ? WHERE {PK} = ?", (-1000 - i, pk))

    # Faza B — wartości docelowe.
    versions = VersionManager(conn, config)
    session = versions.open(OPERATION, user_note=user_note)
    for entry in plan:
        pk = entry["pk"]
        changes = entry["changes"]
        # Dynamicznie składamy UPDATE — kolumny zależą od tego, czy rekord miał
        # NULL-e (wtedy tylko SPECIES_AGE) czy pełny zestaw pól.
        sets = ", ".join(f"{col} = ?" for col, _old, _new in changes)
        params = [new for _col, _old, new in changes] + [pk]
        cursor.execute(f"UPDATE {fss} SET {sets} WHERE {PK} = ?", params)
        for col, old, new in changes:
            session.record_change(
                table=fss, pk_field=PK, pk_value=pk,
                column=col, old_value=old, new_value=new,
            )
        report.changed += 1

    session.commit(affected_rows=report.changed)
    report.version_id = session.version_id
    report.write()
    return report
