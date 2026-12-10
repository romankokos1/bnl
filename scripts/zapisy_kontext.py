#!/usr/bin/env python3
"""Souvislosti k zápasům: co platilo před zápasem a co bylo na zápase výjimečné.

Čte docs/zapasy/<rok>.json a zapisuje docs/zapasy/kontext/<rok>.json ve tvaru {id zápasu: {"pred": …, "po": […]}}.
Zápasy se procházejí chronologicky přes všechny sezóny v databázi; vše se počítá jen z historie, kterou databáze má
(do zápasu včetně, u „před zápasem“ bez něj). Započítávají se jen zápasy extraligy (ZC, PO, OU), ne baráž a pohár.
Nic se nedopočítává: chybí-li údaj (hráči na ledě, čas brankáře), věc se pro daný zápas vynechá.
"""
import bisect
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).parent.parent / "docs" / "zapasy"
LIGA = ("ZC", "PO", "OU")
MIN_SERIE = 120 * 60          # série brankáře, která stojí za zmínku (s)
MIN_SERIE_PRED = 60 * 60
RYCHLY_GOL = 40               # gól do 40 s od začátku třetiny
RYCHLE_DVA = 30               # dva góly jednoho týmu do 30 s
MIN_ZAKROKU = 40
MIN_GOLU = 10
MAX_PORADI = 20             # rekordní věci se uvádějí, jen když patří mezi 20 nejlepších v databázi


def goly(z):
    """Góly bez rozhodujícího nájezdu, s časem a stranou, chronologicky."""
    g = [(x, i) for i, x in enumerate(z["goly"]) if x[6] != "SN" and x[1] is not None and x[0] is not None]
    return [x for x, _ in sorted(g, key=lambda t: (t[0][0], t[1]))]


def delka(z, gl):
    """Délka zápasu v sekundách (bez nájezdů). Prodloužení bez gólu: 5 min v základní části, jinak neurčeno."""
    if z["konec"] == "":
        return 3600
    if z["konec"] == "P" and z["skore"][0] == z["skore"][1]:
        return 3900   # remíza po prodloužení (do 2005/06)
    if z["konec"] == "P" and gl:
        return max(3600, gl[-1][0])
    if z["konec"] == "SN":
        return 3900
    return None


def sila(typ):
    """'5/4' -> 'PP', '4/5' -> 'SH', '5/5' -> 'EQ'; starší zápis EQ/PP/SH ponechá. Jinak None."""
    t = (typ or "").strip().upper()
    m = re.fullmatch(r"(\d)/(\d)", t)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return "PP" if a > b else "SH" if a < b else "EQ"
    if t in ("PP", "SH", "EQ"):
        return t
    if t in ("OS", "SHG"):
        return "SH"
    return None


def ref(z):
    return [z["id"], z["dt"], z["d"][0], z["h"][0]]


class Poradi:
    """Seřazené hodnoty pro pořadí („kolikátý nejlepší v databázi“)."""

    def __init__(self, mensi_lepsi):
        self.v = []
        self.ml = mensi_lepsi
        self.posl = []   # (hodnota, ref) v pořadí výskytu

    def pridej(self, hodnota, r):
        bisect.insort(self.v, hodnota)
        self.posl.append((hodnota, r))
        if self.ml:
            lepsich = bisect.bisect_left(self.v, hodnota)
        else:
            lepsich = len(self.v) - bisect.bisect_right(self.v, hodnota)
        return lepsich + 1, len(self.v)

    def predchozi(self, hodnota):
        """Poslední dřívější výskyt stejné nebo lepší hodnoty (bez právě přidaného)."""
        for h, r in reversed(self.posl[:-1]):
            if (h <= hodnota) if self.ml else (h >= hodnota):
                return r
        return None


def main():
    zapasy = []
    for f in sorted(OUT.glob("[0-9][0-9][0-9][0-9].json")):
        d = json.loads(f.read_text("utf-8"))
        for z in d["zapasy"]:
            z["_sez"] = d["sezona"]
            zapasy.append(z)
    zapasy.sort(key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"]))

    # stav napříč zápasy
    sb = defaultdict(lambda: defaultdict(lambda: [0, None]))   # brankář -> střelec -> [góly, poslední zápas]
    klic = defaultdict(lambda: [0, 0, None])                    # hráč -> [vyrovnávací, na vedení, poslední zápas]
    rozh = defaultdict(lambda: [0, 0, 0])                       # (rozhodčí, tým) -> [zápasy, výhry, trestné minuty]
    tym_tm = defaultdict(lambda: [0, 0])                        # tým -> [zápasy, trestné minuty]
    serie_b = {}                                                # brankář -> sekundy bez gólu (None = neurčeno)
    sucho = {}                                                  # tým -> sekundy bez vstřeleného gólu (None = neurčeno)
    P = {k: Poradi(ml) for k, ml in (("rychly", True), ("dva", True), ("serie_konec", False), ("zakroky", False), ("goly", False))}
    obraty = []                                                 # (manko, ref, tým)
    hattricky = []                                              # (hráč, tým, ref, ve třetině)
    vyr_bez = []                                                # (čas, ref, tým)
    pp_sh = []                                                  # (hráč, ref)
    gol_br = []                                                 # (brankář, ref)
    vystup = defaultdict(dict)

    for z in zapasy:
        if z["faze"] not in LIGA or not z["skore"] or None in z["skore"]:
            continue
        kod = [z["d"][0], z["h"][0]]
        r = ref(z)
        gl = goly(z)
        w = None if z["skore"][0] == z["skore"][1] else 0 if z["skore"][0] > z["skore"][1] else 1   # None = remíza
        BR = [{b[0] for b in z["brankari"][s]} if len(z["brankari"]) > s else set() for s in (0, 1)]
        hraci = [[h for h in z["hraci"][s] if not h[16]] if len(z["hraci"]) > s else [] for s in (0, 1)]
        hraci_id = [{h[0] for h in hraci[s]} for s in (0, 1)]
        konec_s = delka(z, gl)

        # ---------- před zápasem ----------
        pred = {"sb": [], "serieB": [], "sucho": [], "klic": [], "rozh": []}
        for s in (0, 1):
            for b in z["brankari"][s] if len(z["brankari"]) > s else []:
                proti = [(sc, v[0], v[1]) for sc, v in sb[b[0]].items() if sc in hraci_id[1 - s] and v[0] >= 2]
                proti.sort(key=lambda t: -t[1])
                if proti:
                    pred["sb"].append([b[0], s, [[a, n, p] for a, n, p in proti[:3]]])
                st = serie_b.get(b[0])
                if st is not None and st >= MIN_SERIE_PRED:
                    pred["serieB"].append([b[0], s, st])
            pred["sucho"].append(sucho.get(kod[s]))
            k = [(h[0], klic[h[0]]) for h in hraci[s] if h[0] in klic and klic[h[0]][0] + klic[h[0]][1] > 0]
            k.sort(key=lambda t: -(t[1][0] + t[1][1]))
            pred["klic"] += [[hid, s, v[0], v[1], v[2]] for hid, v in k[:3]]
            for jm in z["rozhodci"]:
                x = rozh[(jm, kod[s])]
                t = tym_tm[kod[s]]
                if x[0]:
                    pred["rozh"].append([jm, s, x[0], x[1], round(x[2] / x[0], 1), round(t[1] / t[0], 1) if t[0] else None])

        # ---------- průběh zápasu ----------
        po = []
        st = [0, 0]
        manko = [0, 0]
        posledni = [None, None]
        golu_hrace = defaultdict(int)
        golu_hrace_tr = defaultdict(int)
        sily = defaultdict(set)
        for i, g in enumerate(gl):
            s, o = g[1], 1 - g[1]
            pred_stav = st[s] - st[o]
            st[s] += 1
            manko[o] = max(manko[o], st[s] - st[o])
            # nejrychlejší gól od začátku třetiny (prodloužení od 60:00)
            zac = {"1": 0, "2": 1200, "3": 2400, "P": 3600}.get(g[6])
            if zac is not None and g[0] >= zac:
                sec = g[0] - zac
                rk, n = P["rychly"].pridej(sec, r)
                if sec <= RYCHLY_GOL and rk <= MAX_PORADI:
                    po.append({"t": "rychly", "s": s, "h": g[2], "v": sec, "u": g[6], "r": rk, "n": n, "p": P["rychly"].predchozi(sec)})
            # dva góly jednoho týmu rychle po sobě
            if posledni[s] is not None:
                gap = g[0] - posledni[s]
                rk, n = P["dva"].pridej(gap, r)
                if gap <= RYCHLE_DVA and rk <= MAX_PORADI:
                    po.append({"t": "dva", "s": s, "v": gap, "c": g[0], "r": rk, "n": n, "p": P["dva"].predchozi(gap)})
            posledni[s] = g[0]
            if g[2]:
                golu_hrace[(g[2], s)] += 1
                golu_hrace_tr[(g[2], s, g[6])] += 1
                sl = sila(g[4])
                if sl:
                    sily[(g[2], s)].add(sl)
            # gól brankáře
            if g[2] and g[2] in BR[s]:
                gol_br.append((g[2], r))
                po.append({"t": "gol_br", "s": s, "h": g[2], "v": g[0], "n": len(gol_br),
                           "p": gol_br[-2][1] if len(gol_br) > 1 else None})
            # klíčové góly ve 3. třetině a prodloužení
            if g[6] in ("3", "P") and g[2] and pred_stav in (-1, 0):
                kk = klic[g[2]]
                kk[0 if pred_stav == -1 else 1] += 1
                kk[2] = r
            # vyrovnání bez brankáře v posledních 2 minutách
            if g[6] == "3" and g[0] >= 3480 and st[s] == st[o] and g[7] is not None and not any(x in BR[s] for x in g[7]):
                vyr_bez.append((g[0], r, kod[s]))
                po.append({"t": "vyr_bez", "s": s, "h": g[2], "v": g[0], "n": len(vyr_bez),
                           "p": vyr_bez[-2][1] if len(vyr_bez) > 1 else None})
        # obrat
        if w is not None and z["konec"] != "K" and manko[w] >= 2:
            k = manko[w]
            obraty.append((k, r, kod[w]))
            n = sum(1 for x in obraty if x[0] >= k)
            p = next((x[1] for x in reversed(obraty[:-1]) if x[0] >= k), None)
            pt = next((x[1] for x in reversed(obraty[:-1]) if x[2] == kod[w] and x[0] >= k), None)
            po.append({"t": "obrat", "s": w, "v": k, "n": n, "p": p, "pt": pt})
        # hattricky
        for (h, s), n_g in golu_hrace.items():
            if n_g >= 3:
                tr = next((u for (hh, ss, u), c in golu_hrace_tr.items() if hh == h and ss == s and c >= 3), None)
                hattricky.append((h, kod[s], r, tr))
                po.append({"t": "hattrick", "s": s, "h": h, "v": n_g, "u": tr,
                           "n": sum(1 for x in hattricky if x[0] == h),
                           "pt": next((x[2] for x in reversed(hattricky[:-1]) if x[1] == kod[s]), None)})
        # gól v přesilovce i v oslabení
        for (h, s), sl in sily.items():
            if "PP" in sl and "SH" in sl:
                pp_sh.append((h, r))
                po.append({"t": "pp_sh", "s": s, "h": h, "n": len(pp_sh), "p": pp_sh[-2][1] if len(pp_sh) > 1 else None})
        # počet gólů v zápase
        celkem = sum(z["skore"]) - (1 if z["konec"] == "SN" else 0)
        rk, n = P["goly"].pridej(celkem, r)
        if celkem >= MIN_GOLU and rk <= MAX_PORADI:
            po.append({"t": "goly", "v": celkem, "r": rk, "n": n, "p": P["goly"].predchozi(celkem)})

        # ---------- brankáři: zákroky a série bez gólu ----------
        for s in (0, 1):
            chytali = [b for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0]
            for b in chytali:
                if b[3] is not None:
                    rk, n = P["zakroky"].pridej(b[3], r)
                    if b[3] >= MIN_ZAKROKU and rk <= MAX_PORADI:
                        po.append({"t": "zakroky", "s": s, "h": b[0], "v": b[3], "r": rk, "n": n, "p": P["zakroky"].predchozi(b[3])})
            if len(chytali) != 1 or chytali[0][2] is None:
                for b in chytali:
                    serie_b[b[0]] = None          # střídání brankářů: časy v bráně neznáme, série se neurčí
                continue
            b = chytali[0]
            if any(g[8] is None for g in gl if g[1] == 1 - s):
                serie_b[b[0]] = None          # u některého obdrženého gólu chybí hráči na ledě
                continue
            ga = [g[0] for g in gl if g[1] == 1 - s and b[0] in g[8]]
            pred_s = serie_b.get(b[0])        # None = neznámo (první zápas v databázi nebo přerušené určení)
            if not ga:
                serie_b[b[0]] = None if pred_s is None else pred_s + b[2]
                if serie_b[b[0]] is not None and serie_b[b[0]] >= MIN_SERIE:
                    po.append({"t": "serie_bezi", "s": s, "h": b[0], "v": serie_b[b[0]]})
            else:
                if pred_s is not None:
                    celk = pred_s + ga[0]
                    rk, n = P["serie_konec"].pridej(celk, r)
                    if celk >= MIN_SERIE:
                        po.append({"t": "serie_konec", "s": s, "h": b[0], "v": celk, "r": rk, "n": n})
                serie_b[b[0]] = max(0, b[2] - ga[-1])
        # sucho týmů (sekundy bez vstřeleného gólu)
        for s in (0, 1):
            vlastni = [g[0] for g in gl if g[1] == s]
            if konec_s is None:
                sucho[kod[s]] = None
            elif vlastni:
                sucho[kod[s]] = konec_s - vlastni[-1]
            else:
                sucho[kod[s]] = None if sucho.get(kod[s]) is None else sucho[kod[s]] + konec_s

        # ---------- zápis do historie ----------
        for g in gl:
            if g[8] is None or not g[2]:
                continue
            for x in g[8]:
                if x in BR[1 - g[1]]:
                    v = sb[x][g[2]]
                    v[0] += 1
                    v[1] = r
        pim = [sum(t[3] or 0 for t in z["tresty"] if t[1] == s and t[3] is not None and t[3] <= 5) for s in (0, 1)]
        for s in (0, 1):
            tym_tm[kod[s]][0] += 1
            tym_tm[kod[s]][1] += pim[s]
            if z["rozhodci"] and not set(z["rozhodci"]) & set(z["carovi"]):
                for jm in z["rozhodci"]:
                    x = rozh[(jm, kod[s])]
                    x[0] += 1
                    x[1] += s == w
                    x[2] += pim[s]
        vystup[z["_sez"]][str(z["id"])] = {"pred": pred, "po": po}

    (OUT / "kontext").mkdir(exist_ok=True)
    for sez, d in vystup.items():
        (OUT / "kontext" / f"{sez}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"Souvislosti: {sum(len(d) for d in vystup.values())} zápasů")


if __name__ == "__main__":
    main()
