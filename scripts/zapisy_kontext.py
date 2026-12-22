#!/usr/bin/env python3
"""Souvislosti k zápasům: co platilo před zápasem a co bylo na zápase výjimečné.

Čte docs/zapasy/<rok>.json a zapisuje docs/zapasy/kontext/<rok>.json ve tvaru {id zápasu: {"pred": …, "po": […]}}.
Zápasy se procházejí chronologicky přes všechny sezóny v databázi; vše se počítá jen z historie, kterou databáze má
(do zápasu včetně, u „před zápasem“ bez něj). Započítávají se jen zápasy extraligy (ZC, PO, OU), ne baráž a pohár.
Nic se nedopočítává: chybí-li údaj (hráči na ledě, čas brankáře), věc se pro daný zápas vynechá.
"po" navíc: "debut" gól při prvním zápase v extralize (n = kolikátý hráč klubu, nl = v lize), "debut_k" gól v prvním
zápase za klub (ne debut v lize), "max_g" / "max_b" nové nebo vyrovnané osobní maximum gólů (od 2) / bodů (od 3)
v zápase (vyrovnané od 3 gólů / 4 bodů; m = dosavadní maximum), "goly_k" klub dal aspoň 5 gólů (n = kolikátý takový
zápas klubu, p = předchozí s aspoň tolika góly; jen když klub tolik gólů nedal přes rok). Dále "ot_v" vítězný gól
v prodloužení (r = pořadí hráče v klubu, c = v kariéře; uvádí se pro první tři v klubu nebo od 3. v kariéře), "v60"
vyrovnání v poslední minutě základní doby, "m1" gól v první minutě, "ts" gól z trestného střílení, "vs_g" / "vs_v"
góly hráče / výhry brankáře za klub proti soupeři (rekord klubu v souboji, u gólů i 2.–3. místo od 8 gólů),
"nej" nejlepší hráč utkání podle zdroje (od 2008/09): n v databázi, nk za klub (r pořadí v klubu, top rekordman),
ns v sezóně, vs za klub proti soupeři, b brankář, bez hráč v poli bez bodu, pr tým prohrál, ser běžící série ocenění
v po sobě jdoucích zápasech za klub v sezóně; "nula" čisté konto (n v kariéře jen u brankářů, kteří začali po první sezóně databáze). Debut a osobní maxima jen u hráčů, kteří začali po první sezóně
databáze (u starších nelze poznat, co hráli dřív). Góly bez rozhodujícího nájezdu.
"""
import bisect
from datetime import date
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
    prvni_sez = min(z["_sez"] for z in zapasy)
    hral = {}                                                   # hráč -> sezóna prvního zápasu v databázi
    hral_klub = {}                                              # (hráč, klub) -> sezóna prvního zápasu za klub
    deb_gol = defaultdict(list)                                 # klub -> [ref] gól při debutu v extralize
    deb_gol_l = []                                              # celá liga
    debk_gol = defaultdict(list)                                # klub -> [ref] gól v prvním zápase za klub
    max_hrac = {}                                               # hráč -> [max G, ref, max body, ref]
    golu_klubu = defaultdict(list)                              # klub -> [(góly, ref)]
    ot_v = defaultdict(lambda: defaultdict(int))                # hráč -> klub -> vítězné góly v prodloužení
    v60 = defaultdict(list)                                     # klub -> [ref] vyrovnání v poslední minutě
    m1 = defaultdict(list)                                      # hráč -> [ref] gól v první minutě
    m1k = defaultdict(list)                                     # klub -> [ref]
    ts = defaultdict(list)                                      # hráč -> [ref] gól z trestného střílení
    tsk = defaultdict(list)                                     # klub -> [ref]
    vs_g = defaultdict(lambda: defaultdict(int))                # (klub, soupeř) -> hráč -> góly
    vs_v = defaultdict(lambda: defaultdict(int))                # (klub, soupeř) -> brankář -> výhry
    nuly = defaultdict(list)                                    # brankář -> [ref] čistá konta
    nej_n = defaultdict(int)                                    # hráč -> ocenění nejlepší hráč utkání
    nej_k = defaultdict(lambda: defaultdict(int))               # klub -> hráč -> ocenění
    nej_s = defaultdict(int)                                    # (hráč, rok) -> ocenění
    nej_vs = defaultdict(int)                                   # (hráč, klub, soupeř) -> ocenění
    nej_ser = defaultdict(int)                                  # (hráč, klub, rok) -> běžící série ocenění
    hral_b = {}                                                 # brankář -> sezóna prvního zápasu v databázi
    sez_ref = {}                                                # id zápasu -> sezóna
    ROZH = json.loads((OUT / "rozhodnuti.json").read_text("utf-8")) if (OUT / "rozhodnuti.json").exists() else {}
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
                moje = [j for j, g in enumerate(gl) if g[1] == s and g[2] == h]
                cisty = any(moje[j + 2] - moje[j] == 2 for j in range(len(moje) - 2))
                jen_pp = all(sila(gl[j][4]) == "PP" for j in moje)
                po.append({"t": "hattrick", "s": s, "h": h, "v": n_g, "u": tr, "c": 1 if cisty else 0, "pp": 1 if jen_pp else 0,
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

        # ---------- debut, osobní maxima, góly klubu ----------
        bod = defaultdict(lambda: [0, 0])                       # (strana, hráč) -> [G, A]
        for g in gl:
            if g[2] and g[2] not in BR[g[1]]:
                bod[(g[1], g[2])][0] += 1
            for a in g[3] or []:
                if a not in BR[g[1]]:
                    bod[(g[1], a)][1] += 1
        for s in (0, 1):
            for h in hraci[s]:
                pid = h[0]
                if not pid:
                    continue
                G, A = bod.get((s, pid), [0, 0])
                debut = pid not in hral
                debut_k = (pid, kod[s]) not in hral_klub
                if debut and z["_sez"] > prvni_sez and G:
                    deb_gol[kod[s]].append(r)
                    deb_gol_l.append(r)
                    po.append({"t": "debut", "s": s, "h": pid, "v": G, "a": A, "n": len(deb_gol[kod[s]]), "nl": len(deb_gol_l),
                               "p": next((x for x in reversed(deb_gol[kod[s]]) if x[0] != r[0]), None)})
                elif debut_k and not debut and hral[pid] > prvni_sez and z["_sez"] > prvni_sez and G:
                    debk_gol[kod[s]].append(r)
                    po.append({"t": "debut_k", "s": s, "h": pid, "v": G, "a": A, "n": len(debk_gol[kod[s]]),
                               "p": next((x for x in reversed(debk_gol[kod[s]]) if x[0] != r[0]), None)})
                if not debut and hral[pid] > prvni_sez:
                    m = max_hrac.get(pid, [0, None, 0, None])
                    rek_g = (G >= 2 and G > m[0]) or (G >= 3 and G == m[0])
                    if rek_g:
                        po.append({"t": "max_g", "s": s, "h": pid, "v": G, "m": m[0], "p": m[1] if m[0] >= 2 else None})
                    if ((G + A >= 3 and G + A > m[2]) or (G + A >= 4 and G + A == m[2])) and not (rek_g and A == 0):
                        po.append({"t": "max_b", "s": s, "h": pid, "v": G + A, "g": G, "a": A, "m": m[2], "p": m[3] if m[2] >= 2 else None})
                hral.setdefault(pid, z["_sez"])
                hral_klub.setdefault((pid, kod[s]), z["_sez"])
                m = max_hrac.setdefault(pid, [0, None, 0, None])
                if G > m[0] or (G == m[0] and G > 0):
                    m[0], m[1] = G, r
                if G + A > m[2] or (G + A == m[2] and G + A > 0):
                    m[2], m[3] = G + A, r
        if z["konec"] != "K":
            for s in (0, 1):
                n_g = sum(1 for g in gl if g[1] == s)
                if n_g >= 5:
                    dri = [x for x in golu_klubu[kod[s]] if x[0] >= n_g]
                    # jen když klub tolik gólů nedal přes rok (nebo nikdy)
                    if not dri or (z["dt"] and dri[-1][1][1] and (date.fromisoformat(z["dt"]) - date.fromisoformat(dri[-1][1][1])).days >= 365):
                        po.append({"t": "goly_k", "s": s, "v": n_g, "n": len(dri) + 1, "p": dri[-1][1] if dri else None})
                golu_klubu[kod[s]].append((n_g, r))

        # ---------- vybrané góly: prodloužení, poslední a první minuta, trestné střílení ----------
        ex = z["faze"] in ("ZC", "PO") and z["konec"] != "K"
        st_ = [0, 0]
        for g in gl:
            s = g[1]
            st_[s] += 1
            if not g[2] or g[2] in BR[s] or not ex:
                continue
            k = kod[s]
            if g[6] == "P" and z["konec"] == "P":
                ot_v[g[2]][k] += 1
                za_klub = sorted(((n, pid) for pid, kk in ot_v.items() for kl, n in kk.items() if kl == k), reverse=True)
                n_h = ot_v[g[2]][k]
                lepsi = sum(1 for n, _ in za_klub if n > n_h)
                if lepsi < 3 or sum(ot_v[g[2]].values()) >= 3:
                    po.append({"t": "ot_v", "s": s, "h": g[2], "v": n_h, "c": sum(ot_v[g[2]].values()), "r": lepsi + 1,
                               "st": sum(1 for n, _ in za_klub if n == n_h) - 1, "nk": len(za_klub),
                               "top": [[pid, n] for n, pid in za_klub if n > n_h][:3]})
            if g[6] == "3" and 3540 <= g[0] < 3600 and st_[0] == st_[1]:
                v60[k].append(r)
                po.append({"t": "v60", "s": s, "h": g[2], "v": g[0], "n": len(v60[k]), "p": v60[k][-2] if len(v60[k]) > 1 else None})
            if g[0] < 60:
                m1[g[2]].append(r)
                m1k[k].append(r)
                po.append({"t": "m1", "s": s, "h": g[2], "v": g[0], "n": len(m1[g[2]]), "nk": len(m1k[k]),
                           "p": m1k[k][-2] if len(m1k[k]) > 1 else None})
            if (g[4] or "").strip().upper() == "TS":
                ts[g[2]].append(r)
                tsk[k].append(r)
                po.append({"t": "ts", "s": s, "h": g[2], "n": len(ts[g[2]]), "nk": len(tsk[k]),
                           "p": tsk[k][-2] if len(tsk[k]) > 1 else None})

        # ---------- za klub proti soupeři: góly hráčů, výhry brankářů; čistá konta ----------
        if ex:
            for s in (0, 1):
                k, o = kod[s], kod[1 - s]
                D = vs_g[(k, o)]
                strelci = defaultdict(int)
                for g in z["goly"]:
                    if g[1] == s and g[2] and g[2] not in BR[s] and g[0] is not None and (g[6] != "SN" or z["_sez"] <= 2019):
                        strelci[g[2]] += 1
                for pid, n in strelci.items():
                    D[pid] += n
                for pid in strelci:
                    v = D[pid]
                    lepsi = sum(1 for x in D.values() if x > v)
                    if (lepsi == 0 and v >= 5) or (lepsi < 3 and v >= 8):
                        po.append({"t": "vs_g", "s": s, "h": pid, "v": v, "r": lepsi + 1, "st": sum(1 for x in D.values() if x == v) - 1,
                                   "nk": len(D), "top": sorted([[p_, x] for p_, x in D.items() if x > v], key=lambda t: -t[1])[:3]})
                chytali = [b for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0]
                rz = ROZH.get(f"{z['dt']}|{z['d'][0]}|{z['h'][0]}")
                vit = None
                if w == s:
                    if rz and rz.get("V"):
                        vit = rz["V"] if any(b[0] == rz["V"] for b in chytali) else None
                    elif not rz and len(chytali) == 1:
                        vit = chytali[0][0]
                if vit:
                    B = vs_v[(k, o)]
                    B[vit] += 1
                    v = B[vit]
                    lepsi = sum(1 for x in B.values() if x > v)
                    if lepsi == 0 and v >= 3:
                        po.append({"t": "vs_v", "s": s, "h": vit, "v": v, "r": lepsi + 1, "st": sum(1 for x in B.values() if x == v) - 1,
                                   "nk": len(B), "top": sorted([[p_, x] for p_, x in B.items() if x > v], key=lambda t: -t[1])[:3]})
                if len(chytali) == 1 and z["skore"][1 - s] == 0:
                    b = chytali[0][0]
                    nuly[b].append(r)
                    prvni = hral_b.get(b, z["_sez"]) > prvni_sez
                    po.append({"t": "nula", "s": s, "h": b, "n": len(nuly[b]) if prvni else None,
                               "nz": sum(1 for x in nuly[b] if sez_ref.get(x[0]) == z["_sez"]), "p": nuly[b][-2] if len(nuly[b]) > 1 else None})
        # ---------- nejlepší hráč utkání ----------
        NJ = z.get("nejlepsi") or [None, None]
        if ex:
            for s in (0, 1):
                k, o = kod[s], kod[1 - s]
                hrali = {h[0] for h in hraci[s]} | {b[0] for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0}
                for pid in hrali:
                    key = (pid, k, z["_sez"])
                    nej_ser[key] = nej_ser[key] + 1 if (any(NJ) and NJ[s] == pid) else 0
                pid = NJ[s]
                if not pid:
                    continue
                nej_n[pid] += 1
                nej_k[k][pid] += 1
                nej_s[(pid, z["_sez"])] += 1
                nej_vs[(pid, k, o)] += 1
                D = nej_k[k]
                v = D[pid]
                je_b = pid in BR[s]
                G, A = bod.get((s, pid), [0, 0])
                po.append({"t": "nej", "s": s, "h": pid, "n": nej_n[pid], "nk": v, "ns": nej_s[(pid, z["_sez"])],
                           "r": sum(1 for x in D.values() if x > v) + 1, "st": sum(1 for x in D.values() if x == v) - 1,
                           "top": sorted([[p_, x] for p_, x in D.items() if x > v], key=lambda t: -t[1])[:1],
                           "vs": nej_vs[(pid, k, o)], "b": 1 if je_b else 0, "bez": 1 if (not je_b and G + A == 0) else 0,
                           "pr": 1 if (w is not None and w != s) else 0, "ser": nej_ser[(pid, k, z["_sez"])]})
        for s in (0, 1):
            for b in (z["brankari"][s] if len(z["brankari"]) > s else []):
                if not b[7] and (b[2] or 0) > 0:
                    hral_b.setdefault(b[0], z["_sez"])
        sez_ref[z["id"]] = z["_sez"]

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
