#!/usr/bin/env python3
"""Analytika napříč sezónami pro záložku Analytika v zapisy.html.

Čte docs/zapasy/<rok>.json, zapisuje docs/zapasy/analytika.json. Počítá se jen základní část (ZC) a play off (PO).
Rozhodující nájezd se do průběhu zápasu nepočítá. Výhra = výhra i po prodloužení a nájezdech.

analytika.json:
  sezony   [rok…]
  model    {"t|rozdíl|strana": [zápasy, výhry]}  t = 1 / 2 (po třetině), rozdíl −3…3 (krajní hodnoty i víc), strana 0 doma / 1 venku
           – z celé databáze; z toho se počítá očekávaný počet výher
  tymy     {kód: {rok: {fáze: ukazatele}}}, ukazatele viz TYM_NULA
  extremy  zápasy vyhrané s očekáváním pod 10 % po 2. třetině: [id, datum, rok, fáze, kód vítěze, kód soupeře, skóre, stav po 2. tř., očekávání]
  trojice  {"rok|fáze|kód|U|id,id,id" nebo "…|O|id,id": [góly pro, góly proti]}  hráči na ledě při hře 5 na 5
  rozhodci {jméno: {rok: {fáze: [zápasy, TM domácích, TM hostů]}}}  tresty do 5 minut; zápasy, kde je stejný člověk hlavní i čárový, vynechány

Zvlášť docs/zapasy/body.json – bodový náběh v základní části podle data odehrání:
  {kód: {rok: [[id, datum, body, vstřelené, obdržené, výsledek, soupeř, doma 1/0], …]}}
  body 3 výhra v základní hrací době, 2 výhra po prodloužení / nájezdech, 1 prohra po prodloužení / nájezdech, 0 prohra;
  do sezóny 1999/2000 výhra 2 (i v prodloužení), remíza 1, prohra 0
  výsledek V / VP / PP / P, R = remíza (1 bod; do sezóny 2005/06)

Zvlášť docs/zapasy/hraci_body/<rok>.json – bodový náběh hráčů v základní části (bez brankářů):
  z  [[id, datum, kód domácích, kód hostů, skóre d, skóre h, konec], …]  zápasy podle data a času
  h  {ID hráče: [i, strana, G, A, i, strana, G, A, …]}  jen zápasy, kde nastoupil; i = pořadí v z
  G a A z listiny gólů; rozhodující nájezd se počítá jako gól do sezóny 2019/20 (jako oficiální statistiky)
a docs/zapasy/hraci_body/index.json – {ID hráče: {rok: [kódy klubů, zápasy, G, A]}}
"""
import json
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).parent.parent / "docs" / "zapasy"
FAZE = ("ZC", "PO")
STAV_57 = 57 * 60
KONEC_OD = 55 * 60

TYM_NULA = {
    "z": 0, "v": 0,
    # po 2. třetině: zápasy / výhry / očekávané výhry podle modelu
    "p2z": 0, "p2v": 0, "p2e": 0,   # prohrával
    "r2z": 0, "r2v": 0, "r2e": 0,   # nerozhodně
    "v2z": 0, "v2v": 0, "v2e": 0,   # vedl
    "p1z": 0, "p1v": 0, "p1e": 0, "r1z": 0, "r1v": 0, "r1e": 0, "v1z": 0, "v1v": 0, "v1e": 0,
    "d1z": 0, "d1v": 0,             # dal první gól
    "o1z": 0, "o1v": 0,             # obdržel první gól
    "vg": 0, "vgd": 0,              # vedl o gól ve 3. třetině a padl další gól / další gól dal on
    "m57": 0, "m57v": 0,            # prohrával o gól v 57:00 / vyrovnal do 60:00
    "bez": 0, "bezvyr": 0, "enp": 0, "en": 0, "bezp": 0,   # závěr od 55:00: gól bez brankáře, z toho vyrovnání, obdržel do prázdné, dal do prázdné, obdržel od soupeře bez brankáře
}


def goly(z):
    g = [(x, i) for i, x in enumerate(z["goly"]) if x[6] != "SN" and x[1] is not None and x[0] is not None]
    return [x for x, _ in sorted(g, key=lambda t: (t[0][0], t[1]))]


def rozdil_po(z, n):
    tr = z.get("tretiny") or []
    if len(tr) < n or not all(tr[:n]):
        return None
    a = sum(t[0] for t in tr[:n])
    b = sum(t[1] for t in tr[:n])
    return a - b


def orez(d):
    return max(-3, min(3, d))



KOREKCE_SOUBOR = Path(__file__).parent / "zapisy_korekce.json"
KOREKCE = {int(k): v for k, v in json.loads(KOREKCE_SOUBOR.read_text("utf-8")).get("prohra", {}).items()} if KOREKCE_SOUBOR.exists() else {}


def konec_ef(z):
    """Konec zápasu pro body: u kontumace s odehraným skóre podle gólů (nájezdy / prodloužení / základní doba)."""
    if z["konec"] != "K":
        return z["konec"]
    if sorted(z["skore"]) == [0, 5]:
        return ""
    if any(g[6] == "SN" for g in z["goly"]):
        return "SN"
    if any(g[0] is not None and g[0] > 3600 for g in z["goly"]):
        return "P"
    return ""

def body_za(sez, vysl):
    """Body podle systému té doby: do 1999/2000 výhra 2 (i v prodloužení), remíza 1, prohra 0;
    od 2000/01 výhra 3, výhra v prodloužení / na nájezdy 2, remíza 1, prohra v prodloužení / na nájezdy 1."""
    if sez <= 1999:
        return {"V": 2, "VP": 2, "R": 1, "PP": 0, "P": 0}[vysl]
    return {"V": 3, "VP": 2, "R": 1, "PP": 1, "P": 0}[vysl]


def main():
    zapasy = []
    zc_vse = []       # základní část včetně remíz (sezóny do 2005/06) – pro bodový náběh
    sezony = []
    for f in sorted(OUT.glob("[0-9][0-9][0-9][0-9].json")):
        d = json.loads(f.read_text("utf-8"))
        sezony.append(d["sezona"])
        for z in d["zapasy"]:
            if z["faze"] in FAZE and z["skore"] and z["skore"][0] != z["skore"][1] and z["konec"] != "K":
                z["_sez"] = d["sezona"]
                zapasy.append(z)
            if z["faze"] == "ZC" and z["skore"] and None not in z["skore"]:
                z["_sez"] = d["sezona"]
                zc_vse.append(z)

    # model: stav po třetině -> výhra
    model = defaultdict(lambda: [0, 0])
    for z in zapasy:
        w = 0 if z["skore"][0] > z["skore"][1] else 1
        for n in (1, 2):
            d = rozdil_po(z, n)
            if d is None:
                continue
            for s, dd in ((0, d), (1, -d)):
                m = model[f"{n}|{orez(dd)}|{s}"]
                m[0] += 1
                m[1] += s == w

    def p(n, dd, s):
        m = model.get(f"{n}|{orez(dd)}|{s}")
        return m[1] / m[0] if m and m[0] else None

    tymy = defaultdict(lambda: defaultdict(dict))
    extremy = []
    trojice = defaultdict(lambda: [0, 0])
    rozh = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0, 0])))

    for z in zapasy:
        sez, faze = z["_sez"], z["faze"]
        kod = [z["d"][0], z["h"][0]]
        w = 0 if z["skore"][0] > z["skore"][1] else 1
        T = []
        for s in (0, 1):
            t = tymy[kod[s]][sez].setdefault(faze, dict(TYM_NULA))
            t["z"] += 1
            t["v"] += s == w
            T.append(t)
        for n in (1, 2):
            d = rozdil_po(z, n)
            if d is None:
                continue
            for s, dd in ((0, d), (1, -d)):
                k = ("p" if dd < 0 else "r" if dd == 0 else "v") + str(n)
                e = p(n, dd, s)
                T[s][k + "z"] += 1
                T[s][k + "v"] += s == w
                T[s][k + "e"] += e
            if n == 2:
                dw = d if w == 0 else -d
                e = p(2, dw, w)
                if dw < 0 and e is not None and e < 0.10:
                    extremy.append([z["id"], z["dt"], sez, faze, kod[w], kod[1 - w], z["skore"], [abs(dw), z["konec"]], round(e, 3)])

        gl = goly(z)
        BR = [{b[0] for b in z["brankari"][s]} if len(z["brankari"]) > s else set() for s in (0, 1)]
        POZ = {}
        for s in (0, 1):
            for h in z["hraci"][s] if len(z["hraci"]) > s else []:
                POZ[h[0]] = h[2]
        if gl:
            f = gl[0][1]
            T[f]["d1z"] += 1
            T[f]["d1v"] += f == w
            T[1 - f]["o1z"] += 1
            T[1 - f]["o1v"] += (1 - f) == w
        st = [0, 0]
        st57 = None
        for i, g in enumerate(gl):
            s, o = g[1], 1 - g[1]
            if st57 is None and g[0] >= STAV_57:
                st57 = st[:]
            st[s] += 1
            # vedení o gól ve 3. třetině: kdo dá další gól
            if g[6] == "3" and abs(st[0] - st[1]) == 1 and i + 1 < len(gl):   # 3. třetina včetně gólu v čase 60:00
                vede = 0 if st[0] > st[1] else 1
                T[vede]["vg"] += 1
                T[vede]["vgd"] += gl[i + 1][1] == vede
            # závěr bez brankáře
            if g[6] == "3" and g[0] >= KONEC_OD and g[7] is not None and g[8] is not None:
                if not any(x in BR[s] for x in g[7]):
                    T[s]["bez"] += 1
                    T[o]["bezp"] += 1
                    if st[s] == st[o]:
                        T[s]["bezvyr"] += 1
                if not any(x in BR[o] for x in g[8]):
                    T[s]["en"] += 1
                    T[o]["enp"] += 1
            # trojice a dvojice při hře 5 na 5
            if (g[4] or "").strip() == "5/5" and g[7] is not None and g[8] is not None:
                for lst, idx, side in ((g[7], 0, s), (g[8], 1, o)):
                    for pz, pocet in (("U", 3), ("O", 2)):
                        ids = sorted(x for x in lst if POZ.get(x) == ("Ú" if pz == "U" else "O"))
                        if len(ids) == pocet:
                            trojice[f"{sez}|{faze}|{kod[side]}|{pz}|{','.join(map(str, ids))}"][idx] += 1
        if st57 is None:
            st57 = st[:]
        if abs(st57[0] - st57[1]) == 1:
            pr = 0 if st57[0] < st57[1] else 1
            T[pr]["m57"] += 1
            s2 = st57[:]
            for g in gl:
                if g[0] >= STAV_57 and g[6] == "3":
                    s2[g[1]] += 1
                    if s2[0] == s2[1]:
                        T[pr]["m57v"] += 1
                        break

        if z["rozhodci"] and not set(z["rozhodci"]) & set(z["carovi"]):
            pim = [sum(t[3] or 0 for t in z["tresty"] if t[1] == s and t[3] is not None and t[3] <= 5) for s in (0, 1)]
            for jm in z["rozhodci"]:
                x = rozh[jm][sez][faze]
                x[0] += 1
                x[1] += pim[0]
                x[2] += pim[1]

    for t in tymy.values():
        for x in t.values():
            for u in x.values():
                for k in u:
                    if isinstance(u[k], float):
                        u[k] = round(u[k], 4)
    extremy.sort(key=lambda x: x[1])
    # bodový náběh (jen základní část, pořadí podle data a času zápasu)
    body = defaultdict(lambda: defaultdict(list))
    for z in sorted(zc_vse, key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"])):
        w = None if z["skore"][0] == z["skore"][1] else 0 if z["skore"][0] > z["skore"][1] else 1
        for s in (0, 1):
            vyhra = s == w
            prodl = konec_ef(z) in ("P", "SN")
            vysl = "R" if w is None else ("VP" if prodl else "V") if vyhra else ("PP" if prodl else "P")
            kod = z["d" if s == 0 else "h"][0]
            if kod in KOREKCE.get(z["id"], []):
                vysl = "P"   # rozhodnutí svazu (zapisy_korekce.json)
            b = body_za(z["_sez"], vysl)
            souper = z["h" if s == 0 else "d"][0]
            body[kod][z["_sez"]].append([z["id"], z["dt"], b, z["skore"][s], z["skore"][1 - s], vysl, souper, 1 if s == 0 else 0])
    (OUT / "body.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")

    # bodový náběh hráčů
    hb_dir = OUT / "hraci_body"
    hb_dir.mkdir(exist_ok=True)
    hb_index = defaultdict(dict)
    po_sez = defaultdict(list)
    for z in sorted(zc_vse, key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"])):
        po_sez[z["_sez"]].append(z)
    for sez, zz in po_sez.items():
        hz, hh = [], defaultdict(list)
        for i, z in enumerate(zz):
            hz.append([z["id"], z["dt"], z["d"][0], z["h"][0], z["skore"][0], z["skore"][1], z["konec"]])
            g, a = defaultdict(int), defaultdict(int)
            for x in z["goly"]:
                if x[6] == "SN":
                    # oficiální statistiky do 2019/20 počítaly rozhodující nájezd jako gól
                    if x[2] and z["_sez"] <= 2019:
                        g[(x[1], x[2])] += 1
                    continue
                if x[2]:
                    g[(x[1], x[2])] += 1   # podle strany: zdroj má výjimečně hráče v obou soupiskách
                for y in x[3] or []:
                    a[(x[1], y)] += 1
            for st in (0, 1):
                if len(z["hraci"]) <= st:
                    continue
                for r in z["hraci"][st]:
                    if r[16] or not r[0]:
                        continue
                    hh[r[0]] += [i, st, g[(st, r[0])], a[(st, r[0])]]
        for pid, v in hh.items():
            kluby = []
            for j in range(0, len(v), 4):
                k = hz[v[j]][2 + v[j + 1]]
                if k not in kluby:
                    kluby.append(k)
            hb_index[pid][sez] = [kluby, len(v) // 4, sum(v[2::4]), sum(v[3::4])]
        (hb_dir / f"{sez}.json").write_text(json.dumps({"z": hz, "h": hh}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (hb_dir / "index.json").write_text(json.dumps(hb_index, ensure_ascii=False, separators=(",", ":")), "utf-8")

    out = {"sezony": sezony, "model": model, "tymy": tymy, "extremy": extremy, "trojice": trojice, "rozhodci": rozh}
    (OUT / "analytika.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"Analytika: {len(zapasy)} zápasů, {len(trojice)} kombinací hráčů, {len(extremy)} obratů proti očekávání")


if __name__ == "__main__":
    main()
