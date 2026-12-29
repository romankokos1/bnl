#!/usr/bin/env python3
"""Podklady pro záložky Týmy, Hráči, Kdy naposledy, Před zápasem a rozšíření Náběhu bodů a Brankářů.

Čte docs/zapasy/<rok>.json a docs/zapasy/rozhodnuti.json, zapisuje do docs/zapasy/extra/.
Počítají se zápasy extraligy: základní část (ZC) a play off (PO). Rozhodující nájezd se jako gól nepočítá.
Nic se nedopočítává: chybí-li údaj (hráči na ledě, typ gólu, čas brankáře), věc se vynechá.

extra/zapasy.json   [[id, rok, dt, fáze, dom, hos, skóre d, skóre h, konec, t1 d, t1 h, t2 d, t2 h,
                      manko vítěze, čas vyrovnání (s | null), čas vítězného gólu (s | null), kdo dal první gól 0/1/-1,
                      střelec prvního gólu, čas prvního gólu, konec pro body (u kontumace podle gólů),
                      kluby s prohrou podle rozhodnutí svazu (zapisy_korekce.json)], …]
                    konec "K" = kontumováno
                    seřazeno podle data a času; „manko vítěze“ = největší ztráta, kterou vítěz během zápasu otočil
extra/poradi.json   {rok: {"d": [data], kód: [pořadí po každém datu, null = ještě nehrál]}}  základní část
                    body podle systému té doby (do 1999/2000 výhra 2, remíza 1); pořadí: body, body ze vzájemných zápasů, rozdíl a vstřelené góly ze vzájemných zápasů,
                    celkový rozdíl skóre, celkem vstřelené góly
extra/tymy.json     {kód: {rok: {fáze: {
                      "c": vstřelené góly po pětiminutách [0–5, …, 55–60, prodloužení], "o": obdržené totéž,
                      "r": [vstřelené, odpověď do 2 min po obdrženém, obdržené, obdržel do 2 min po vstřeleném,
                            vstřelené v poslední minutě třetiny, obdržené v poslední minutě třetiny],
                      "t": [vlastní tresty, obdržené góly v oslabení během nich, tresty soupeře, vstřelené góly
                            v přesilovce během nich, góly v přesilovce celkem, obdržené góly soupeře hrajícího
                            v oslabení]}}}}
                    tresty = menší (2), dvojité menší (2+2) a větší (5) s konkrétním hráčem nebo lavicí;
                    gól v přesilovce během trestu = gól soupeře s typem přesilovky v čase trestu; menší trest gól ukončí
Rozhodující nájezd se v součtech hráčů (soupisky, vs, události, čísla dresů, série) počítá jako gól do sezóny
2019/20 – stejně jako oficiální statistiky; v rozborech gólů (stav, na ledě, profil) se nepočítá nikdy.
extra/hraci/<rok>.json  {fáze: {kód: {"t": tým, "h": {ID: hráč}, "p": {"ID|ID": [GF, GA, zápasy spolu]},
                                       "d": [[střelec, asistent, góly], …]}}}
                    hráč = pole H_* níže, tým = pole T_* níže; na ledě = rovnovážný stav 5/5 s oběma brankáři
                    "u": {"ID-ID-…": [vstřelené v přesilovce, obdržené v přesilovce]}  hráči na ledě v přesilovce
                    "o": {"ID-ID-…": [obdržené v oslabení, vstřelené v oslabení]}  hráči na ledě v oslabení
                    těsná koncovka (kgf/kga) = gól ve 3. třetině nebo prodloužení za remízy nebo rozdílu jednoho gólu
extra/toi/<rok>.json  {ID: [i, čas na ledě, v přesilovce, v oslabení, …]}  základní část, i = pořadí v hraci_body z
extra/rekordy.json  [[i, čas prvního gólu, nejrychlejší 2 góly týmu [strana, rozpětí, čas, [střelci]],
                      nejrychlejší 3 góly, nejvíc gólů týmu ve třetině [strana, třetina, góly, [střelci]], střely na branku [d, h], trestné minuty [d, h],
                      délka prodloužení do gólu (s), nejvíc zákroků brankáře [ID, zákroky, strana]], …]
extra/kontext_hracu.json  {"sezona", "od", "hraci": [{"id", "k", "poz" (Ú / O / B), "z", "f": [{"m", "v", "n",
                     "klub": [pořadí, počet, kolik stejně, [[ID, rok, kód, hodnota] – lepší předchůdci]], "liga": totéž}]}]}
                    hráči aktuální sezóny proti všem sezónám hráčů na stejném postu po stejném počtu zápasů za klub
                    (základní část); m: b body, g góly, a asistence, ppg góly v přesilovce, gwg vítězné góly,
                    pm bilance 5 na 5, sb / sg běžící bodová / gólová série; brankáři pc úspěšnost, so čistá konta, v výhry
extra/cisla.json    [[rok, fáze, kód, ID, číslo dresu ("" = neuvedeno), zápasy, G, A], …]  hráči v poli
extra/pust.json     {"t": [[kód, sekundy, od data, do data, od id, do id, běží 1/0], …],
                     "b": [[ID brankáře, kód, sekundy, od data, do data, běží 1/0], …]}  nejdelší doba bez gólu
                    týmu (vstřeleného) a brankáře (obdrženého), napříč zápasy; 150 nejdelších ukončených + běžící
tymy.json navíc "pp" / "sh": góly v přesilovce / obdržené v oslabení podle sekund od začátku trestu
                    [0–20, 20–40, 40–60, 60–80, 80–100, 100–120, 120+], "pt": {typ gólu: počet} v přesilovce
extra/soupisky.json {rok: {fáze: {kód: [[ID, zápasy, G, A], …]}}}
extra/vs.json       {ID hráče: {kód soupeře: [zápasy, G, A]}}
extra/sb.json       {ID brankáře: {ID střelce: góly}}   brankář v bráně při gólu podle seznamu hráčů na ledě
extra/serie.json    {rok: {ID: [bodová série, od, do, gólová série, od, do, bez gólu, od, do,
                             běžící bodová, běžící gólová, běžící bez gólu]}}  základní část, zápasy hráče
extra/udalosti/<rok>.json  {"u": [[i, ID, strana, G, A, příznaky], …], "z": {ID: [i*2+strana, …]},
                    "zb": {ID brankáře: [i*2+strana, …]}}  zb = zápasy, ve kterých brankář chytal
                    i = pořadí zápasu v extra/zapasy.json; příznaky: 1 gól v prodloužení, 2 v přesilovce,
                    4 v oslabení, 8 do prázdné branky, 16 vítězný, 32 trestné střílení
extra/presilovky.json  {"odhad": [sezóny], "z": [[[přesilovky, góly v přesilovce, čas v přesilovce s, góly v oslabení,
                      sled "o"/"g", vítězný gól z přesilovky 1/0] domácí, totéž hosté] | null, …]}  pořadí jako extra/zapasy.json;
                    u kontumace podle odehraných událostí (vítězný gól se neurčuje), null = bez trestů i gólů
                    přesilovka = vyloučení soupeře (menší, 2+2 jako dvě, větší a do konce utkání jako větší), které
                    se nezrušilo se současným stejným trestem druhého týmu – stejně počítá oficiální statistika;
                    čas v přesilovce = rekonstrukce průběhu trestů (nejvýš dva tresty naráz, menší trest ukončí gól);
                    góly podle typu v zápise, v sezónách "odhad" (zápis typ gólu neuvádí) podle rekonstrukce;
                    sled = přesilovky a góly v nich v pořadí, jak přišly
extra/stridani.json [[id, rok, dt, fáze, kód, strana, odešel, přišel, čas, stav, obdržel první, zákroky druhého,
                      obdržel druhý, výsledek V/P, další zápas odešlého: [dt, chytal od začátku 1/0/null, zákroky,
                      obdržel] | null], …]
Do docs/zapasy/hraci_body/<rok>.json přidává "b": {ID brankáře: [i, strana, čas, zákroky, obdržel, rozhodnutí, …]}
                    rozhodnutí 1 V, 2 P, 3 PP, 4 R (remíza), 0 bez rozhodnutí, 9 neurčeno (podle rozhodnuti.json)
Remízy (do sezóny 2005/06) jsou ve všech souborech; skóre je pak stejné, manko 0, vítězný gól není.
extra/brankari.json {ID brankáře: {rok: [kódy klubů, zápasy, zákroky, obdržel]}}  základní část
extra/klub_vs/<kód>.json  {"akt": [ID hráčů a brankářů klubu v aktuální sezóně],
                     kód soupeře: {"h": [[ID, Z, G, A, Z po, G po, A po], …],
                                   "b": [[ID, Z, V, čistá konta, Z po, V po, čistá konta po], …]}}
                    hráči a brankáři za klub proti soupeři v celé historii; první trojice základní část, druhá play off;
                    G a A stejně jako vs.json; brankář = zápas s časem v bráně, výhra podle rozhodnuti.json, jinak jediný
                    brankář vítěze; čisté konto = jediný brankář a soupeř bez gólu; kontumace se u brankářů nepočítají
extra/hattricky.json  [[i, ID, strana, G, v přesilovce, v oslabení, do prázdné branky, trestné střílení, typ neuveden,
                      čistý 1/0, třetina se třemi a více góly (1, 2, 3, 4 = prodloužení, 0 = žádná),
                      nejkratší rozpětí tří po sobě jdoucích gólů hráče v s, post Ú / O / null], …]
                    čistý hattrick = tři góly zápasu za sebou od jednoho hráče, mezi nimi žádný jiný gól
extra/udalosti_g.json  [[i, ID, strana, druh, čas v s], …]  vybrané góly: "ts" trestné střílení, "v60" vyrovnání
                    v poslední minutě základní doby (59:00–59:59), "m1" gól v první minutě zápasu, "ot" gól v prodloužení
extra/serie_dv.json  [[ID, kód, rok, doma 1 / venku 0, délka, od dt, do dt, běží 1/0], …]  série zápasů s gólem
                    v domácích / venkovních zápasech hráče za klub v základní části sezóny, od 3 zápasů
extra/bez_brankare.json  [[i, góly do prázdné branky, góly týmu hrajícího bez brankáře], …]  jen zápasy, kde něco padlo;
                    podle hráčů na ledě u gólu (bez rozhodujícího nájezdu)
extra/nejlepsi.json  [[i, ID, strana, brankář 1/0, G, A, výsledek týmu 1 výhra / 0 prohra / 2 remíza], …]  nejlepší hráči
                    utkání podle zdroje (od 2008/09, u části zápasů chybí); G a A jako v ostatních součtech hráčů
extra/nejlepsi_serie.json  [[ID, kód, rok, délka, od dt, do dt, běží 1/0], …]  ocenění v po sobě jdoucích zápasech
                    hráče za klub v sezóně (základní část i play off), od 2; zápas bez údaje o oceněních sérii přeruší
rekordy.json navíc poslední pole: [[ID, čas na ledě] domácí, [ID, čas na ledě] hosté] hráč s nejvíc časem (od 2013/14)
                    hráči s aspoň třemi góly v zápase (bez rozhodujícího nájezdu); přesilovka / oslabení podle typu gólu
                    (5/4, 4/3 … i zápisy PP / SH), do prázdné branky = soupeř bez brankáře na ledě
"""
import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

OUT = Path(__file__).parent.parent / "docs" / "zapasy"
EX = OUT / "extra"
LIGA = ("ZC", "PO")
# Oficiální statistiky hráčů započítávaly rozhodující nájezd jako gól do sezóny 2019/20 (od 2020/21 už ne).
# Součty hráčů (soupisky, vs, události, čísla dresů, série) to kopírují; rozbory průběhu (stav, na ledě) nájezd nepočítají.
SN_GOL_DO = 2019

# hráč
H = ["z", "g", "a", "a1", "vyr", "ved", "nav", "sniz", "gwg", "t3", "z55", "ot", "pp", "sh", "en", "ts",
     "gf", "ga", "ppgf", "ppga", "shgf", "shga", "toi", "pptoi", "shtoi", "ztoi", "tr", "pim", "trga",
     "kgf", "kga", "otgf", "otga", "ota", "ppa", "sng"]
HI = {k: i for i, k in enumerate(H)}
# tým
T = ["z", "gf", "ga", "ppgf", "ppga", "shgf", "shga", "kgf", "kga", "otgf", "otga"]
TI = {k: i for i, k in enumerate(T)}


def goly(z):
    g = [(x, i) for i, x in enumerate(z["goly"]) if x[6] != "SN" and x[1] is not None and x[0] is not None]
    return [x for x, _ in sorted(g, key=lambda t: (t[0][0], t[1]))]


def sila(typ):
    """'5/4' -> 'PP', '4/5' -> 'SH', '5/5' -> 'EQ'; starší zápis slovem PP / SH / EQ ponechá. Jinak None."""
    t = (typ or "").strip().upper()
    m = re.fullmatch(r"(\d)/(\d)", t)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return "PP" if a > b else "SH" if a < b else "EQ"
    return t if t in ("PP", "SH", "EQ") else None


def pp_tresty(z):
    """Vyloučení ovlivňující počet hráčů po zrušení současných stejných trestů: [(čas, strana, 'm'/'M', délka, hráč)]."""
    by = defaultdict(lambda: [[], []])
    for p in z.get("tresty") or []:
        t, s_, pid, mi = p[0], p[1], p[2], p[3]
        if t is None or s_ not in (0, 1):
            continue
        L = [("m", 120)] if mi == 2 else [("m", 120), ("m", 120)] if mi == 4 else [("M", 300)] if mi in (5, 25) \
            else [("m", 120), ("M", 300)] if mi == 7 else []
        by[t][s_].extend((k, d, pid) for k, d in L)
    out = []
    for t in sorted(by):
        a, b = by[t]
        for k in ("m", "M"):
            A = [x for x in a if x[0] == k]
            B = [x for x in b if x[0] == k]
            for j in range(min(len(A), len(B))):
                a.remove(A[j])
                b.remove(B[j])
        for s_, L in ((0, a), (1, b)):
            out.extend((t, s_, k, d, pid) for k, d, pid in L)
    return out


def pp_prubeh(P, gl):
    """Rekonstrukce početních stavů. Vrací (intervaly [strana v přesilovce, od, do], {id gólu: výhoda střelce
    1 přesilovka / -1 oslabení / 0}). Nejvýš dva tresty týmu naráz snižují počet hráčů, další čekají;
    další trest téhož hráče (2+2) navazuje až po předchozím; menší trest ukončí gól soupeře v přesilovce."""
    akt, fronta = [[], []], [[], []]   # akt: {"e": konec, "k": m/M, "p": hráč, "d": délka, "w": čeká za trestem téhož hráče}
    useky, cur, adv_g = [], None, []
    konec = max([3600] + [g[0] for g in gl] + [p[0] for p in P])

    def vyhoda():
        n0, n1 = (sum(1 for a in akt[x] if not a["w"]) for x in (0, 1))
        return 0 if n1 > n0 else 1 if n0 > n1 else None

    def pust(t):
        for s_ in (0, 1):
            while sum(1 for a in akt[s_] if not a["w"]) < 2 and fronta[s_]:
                k, d, pid = fronta[s_].pop(0)
                pred = [a for a in akt[s_] if pid and a["p"] == pid]
                if pred:
                    st = max(a["e"] for a in pred)
                    akt[s_].append({"e": st + d, "k": k, "p": pid, "d": d, "w": True})
                else:
                    akt[s_].append({"e": t + d, "k": k, "p": pid, "d": d, "w": False})

    def odeber(s_, a, t, gol):
        akt[s_].remove(a)
        dalsi = sorted([x for x in akt[s_] if x["w"] and a["p"] and x["p"] == a["p"]], key=lambda x: x["e"])
        if dalsi:
            dalsi[0]["w"] = False
            if gol:   # trest ukončený gólem: navazující trest téhož hráče začíná hned
                posun = dalsi[0]["e"] - dalsi[0]["d"] - t
                for x in dalsi:
                    x["e"] -= posun

    def stav(t):
        nonlocal cur
        a = vyhoda()
        if cur and cur[0] != a:
            cur[2] = t
            useky.append(cur)
            cur = None
        if a is not None and cur is None:
            cur = [a, t, None]

    def tick(t):
        while True:
            e = [a["e"] for s_ in (0, 1) for a in akt[s_] if not a["w"] and a["e"] <= t]
            if not e:
                break
            m = min(e)
            for s_ in (0, 1):
                for a in [a for a in akt[s_] if not a["w"] and a["e"] == m]:
                    odeber(s_, a, m, False)
            pust(m)
            stav(m)

    casy = sorted(set([p[0] for p in P] + [g[0] for g in gl]))
    for t in casy:
        tick(t)
        for g in [g for g in gl if g[0] == t]:
            a = vyhoda()
            adv_g.append((id(g), 1 if a == g[1] else -1 if a == 1 - g[1] else 0))
            if a == g[1] and g[4] != "TS":
                mins = sorted([x for x in akt[1 - g[1]] if x["k"] == "m" and not x["w"]], key=lambda x: x["e"])
                if mins:
                    odeber(1 - g[1], mins[0], t, True)
                    pust(t)
                stav(t)
        for p in [p for p in P if p[0] == t]:
            fronta[p[1]].append((p[2], p[3], p[4]))
        pust(t)
        stav(t)
    tick(konec)
    if cur:
        cur[2] = konec
        useky.append(cur)
    return useky, dict(adv_g)


def dump(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "utf-8")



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

def poradi_sezony(zz):
    """zz: zápasy ZC jedné sezóny podle data. Vrací {"d": data, kód: [pořadí…]}."""
    tymy = sorted({z["d"][0] for z in zz} | {z["h"][0] for z in zz})
    st = {k: [0, 0, 0, 0] for k in tymy}         # body, vstřelené, obdržené, zápasy
    vz = defaultdict(lambda: [0, 0, 0])           # (a, b) -> body a, góly a, góly b
    data, out = [], {k: [] for k in tymy}

    def body(z, s):
        if [z["d"][0], z["h"][0]][s] in KOREKCE.get(z["id"], []):
            return 0   # rozhodnutí svazu (zapisy_korekce.json)
        if z["skore"][0] == z["skore"][1]:
            return 1   # remíza (do 2005/06)
        w = 0 if z["skore"][0] > z["skore"][1] else 1
        if z["_sez"] <= 1999:
            return 2 if s == w else 0   # do 1999/2000: výhra 2 body i v prodloužení
        pr = konec_ef(z) in ("P", "SN")
        return (2 if pr else 3) if s == w else (1 if pr else 0)

    def serad():
        def klic_skupiny(skup):
            mini = {}
            for a in skup:
                b_, gf, ga = 0, 0, 0
                for b in skup:
                    if a == b:
                        continue
                    x = vz[(a, b)]
                    b_ += x[0]
                    gf += x[1]
                    ga += x[2]
                mini[a] = (b_, gf - ga, gf)
            return mini

        hraly = [k for k in tymy if st[k][3] > 0]
        podle_bodu = defaultdict(list)
        for k in hraly:
            podle_bodu[st[k][0]].append(k)
        poradi = []
        for b in sorted(podle_bodu, reverse=True):
            skup = podle_bodu[b]
            if len(skup) == 1:
                poradi += skup
                continue
            mini = klic_skupiny(skup)
            poradi += sorted(skup, key=lambda k: (-mini[k][0], -mini[k][1], -mini[k][2],
                                                  -(st[k][1] - st[k][2]), -st[k][1], k))
        return {k: i + 1 for i, k in enumerate(poradi)}

    for i, z in enumerate(zz):
        d, h = z["d"][0], z["h"][0]
        for s, k, o in ((0, d, h), (1, h, d)):
            b = body(z, s)
            st[k][0] += b
            st[k][1] += z["skore"][s]
            st[k][2] += z["skore"][1 - s]
            st[k][3] += 1
            x = vz[(k, o)]
            x[0] += b
            x[1] += z["skore"][s]
            x[2] += z["skore"][1 - s]
        if i + 1 == len(zz) or zz[i + 1]["dt"] != z["dt"]:
            p = serad()
            data.append(z["dt"])
            for k in tymy:
                out[k].append(p.get(k))
    out["d"] = data
    return out



# ---------- Kontext hráčů: aktuální sezóna proti všem předchůdcům ----------
KX_METRIKY = [   # klíč, index v záznamu zápasu, jen pro
    ("b", None, "hraci"), ("g", 0, "hraci"), ("a", 1, "hraci"), ("ppg", 2, "hraci"), ("gwg", 3, "hraci"),
    ("pm", None, "hraci"),
]
KX_MIN_Z = 5          # nejméně odehraných zápasů, aby mělo srovnání smysl
KX_TOP_KLUB = 3       # zajímavé = do 3. místa v historii klubu
KX_TOP_LIGA = 10      # nebo do 10. místa v lize


def kontext_hracu(vse):
    """Pro hráče a brankáře aktuální sezóny (základní část) porovná součty po stejném počtu zápasů za klub
    se všemi sezónami všech hráčů na stejném postu od začátku databáze – v klubu i v lize."""
    zc = [z for z in vse if z["faze"] == "ZC"]
    akt = max(z["_sez"] for z in zc)
    rady = defaultdict(list)    # (rok, kód, ID) -> [[G, A, PPG, GWG, GF55, GA55, dt], …]
    pozice = {}
    brank = defaultdict(list)   # (rok, kód, ID) -> [[zákroky, obdržel, čisté konto 1/0, výhra 1/0, dt], …]
    for z in zc:
        gl = goly(z)
        kod = [z["d"][0], z["h"][0]]
        w = None if z["skore"][0] == z["skore"][1] else 0 if z["skore"][0] > z["skore"][1] else 1
        BR = [{b[0] for b in z["brankari"][s]} if len(z["brankari"]) > s else set() for s in (0, 1)]
        gwg = None
        if w is not None and z["konec"] != "K":
            wg = [g for g in gl if g[1] == w]
            if len(wg) > z["skore"][1 - w]:
                gwg = id(wg[z["skore"][1 - w]])
        per = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
        for g in gl:
            s = g[1]
            if g[2] and g[2] not in BR[s]:
                x = per[(s, g[2])]
                x[0] += 1
                if sila(g[4]) == "PP":
                    x[2] += 1
                if id(g) == gwg:
                    x[3] += 1
            for a in g[3] or []:
                if a not in BR[s]:
                    per[(s, a)][1] += 1
            if (g[4] or "").strip() == "5/5" and g[7] is not None and g[8] is not None \
                    and any(x in BR[s] for x in g[7]) and any(x in BR[1 - s] for x in g[8]):
                for x in g[7]:
                    if x not in BR[s]:
                        per[(s, x)][4] += 1
                for x in g[8]:
                    if x not in BR[1 - s]:
                        per[(1 - s, x)][5] += 1
        if z["_sez"] <= SN_GOL_DO:
            for g in z["goly"]:
                if g[6] == "SN" and g[1] is not None and g[2] and g[2] not in BR[g[1]]:
                    per[(g[1], g[2])][0] += 1
        for s in (0, 1):
            for h in (z["hraci"][s] if len(z["hraci"]) > s else []):
                if h[16] or not h[0]:
                    continue
                pozice[(z["_sez"], kod[s], h[0])] = h[2]
                rady[(z["_sez"], kod[s], h[0])].append(per[(s, h[0])][:6] + [z["dt"]])
            br = [b for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and ((b[2] or 0) > 0 or b[3])]
            for b in br:
                ga = b[4] or 0
                brank[(z["_sez"], kod[s], b[0])].append([b[3] or 0, ga, 1 if len(br) == 1 and ga == 0 else 0,
                                                       1 if w == s and len(br) == 1 else 0, z["dt"]])

    def hodnota(rows, n, m):
        r = rows[:n]
        if m == "b":
            return sum(x[0] + x[1] for x in r)
        if m == "pm":
            return sum(x[4] - x[5] for x in r)
        return sum(x[{"g": 0, "a": 1, "ppg": 2, "gwg": 3}[m]] for x in r)

    def serie(rows, cond, jen_bezici=False):
        best = cur = 0
        for x in rows:
            cur = cur + 1 if cond(x) else 0
            best = max(best, cur)
        return cur if jen_bezici else best

    def poradi(val, srovnani, kdo, vyssi_lepsi=True):
        lepsi = sorted([c for c in srovnani if (c[0] > val if vyssi_lepsi else c[0] < val)], key=lambda c: -c[0] if vyssi_lepsi else c[0])
        stejne = sum(1 for c in srovnani if c[0] == val)
        return [len(lepsi) + 1, len(srovnani) + 1, stejne, [[c[1][2], c[1][0], c[1][1], c[0]] for c in lepsi[:5]]]

    out = []
    aktualni = [k for k in rady if k[0] == akt]
    for key in aktualni:
        rows = rady[key]
        n = len(rows)
        if n < KX_MIN_Z:
            continue
        sez, kod_, pid = key
        poz = pozice.get(key)
        fakta = []
        hist = [k for k in rady if k != key and pozice.get(k) == poz and len(rady[k]) >= n]
        for m, _, _ in KX_METRIKY:
            v = hodnota(rows, n, m)
            if v <= 0 and m != "pm":
                continue
            sr_l = [(hodnota(rady[k], n, m), k) for k in hist]
            sr_k = [c for c in sr_l if c[1][1] == kod_]
            fakta.append({"m": m, "v": v, "n": n, "klub": poradi(v, sr_k, kod_), "liga": poradi(v, sr_l, None)})
        # běžící série proti nejdelším sériím předchůdců (celá sezóna, stejný post)
        for m, cond in (("sb", lambda x: x[0] + x[1] > 0), ("sg", lambda x: x[0] > 0)):
            v = serie(rows, cond, True)
            if v < 3:
                continue
            hist_s = [k for k in rady if k != key and pozice.get(k) == poz]
            sr_l = [(serie(rady[k], cond), k) for k in hist_s]
            sr_k = [c for c in sr_l if c[1][1] == kod_]
            fakta.append({"m": m, "v": v, "n": n, "od": rows[-v][6], "klub": poradi(v, sr_k, kod_), "liga": poradi(v, sr_l, None)})
        out.append({"id": pid, "k": kod_, "poz": poz, "z": n, "f": fakta})
    # brankáři
    for key in [k for k in brank if k[0] == akt]:
        rows = brank[key]
        n = len(rows)
        if n < KX_MIN_Z:
            continue
        sez, kod_, pid = key
        hist = [k for k in brank if k != key and len(brank[k]) >= n]
        fakta = []
        for m in ("pc", "so", "v"):
            def hb(r):
                r = r[:n]
                if m == "pc":
                    sv, ga = sum(x[0] for x in r), sum(x[1] for x in r)
                    return round(100 * sv / (sv + ga), 2) if sv + ga else None
                return sum(x[2 if m == "so" else 3] for x in r)
            v = hb(rows)
            if v is None or (m != "pc" and v <= 0):
                continue
            sr_l = [(hb(brank[k]), k) for k in hist]
            sr_l = [c for c in sr_l if c[0] is not None]
            sr_k = [c for c in sr_l if c[1][1] == kod_]
            fakta.append({"m": m, "v": v, "n": n, "klub": poradi(v, sr_k, kod_), "liga": poradi(v, sr_l, None)})
        out.append({"id": pid, "k": kod_, "poz": "B", "z": n, "f": fakta})
    return {"sezona": akt, "od": min(z["_sez"] for z in zc), "hraci": out}


def main():
    sezony, vse, ou = [], [], []
    for f in sorted(OUT.glob("[0-9][0-9][0-9][0-9].json")):
        d = json.loads(f.read_text("utf-8"))
        sezony.append(d["sezona"])
        for z in d["zapasy"]:
            if z["faze"] in LIGA and z["skore"] and None not in z["skore"]:
                z["_sez"] = d["sezona"]
                vse.append(z)
            elif z["faze"] == "OU" and z["skore"] and None not in z["skore"]:
                z["_sez"] = d["sezona"]
                ou.append(z)
    vse.sort(key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"]))
    rozh = json.loads((OUT / "rozhodnuti.json").read_text("utf-8")) if (OUT / "rozhodnuti.json").exists() else {}

    lite = []
    tymy = defaultdict(lambda: defaultdict(dict))
    hraci = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: {"t": [0] * len(T), "h": {}, "p": {}, "d": defaultdict(int),
                                                                              "u": defaultdict(lambda: [0, 0]), "o": defaultdict(lambda: [0, 0])})))
    cisla = defaultdict(lambda: [0, 0, 0])
    toi_rows = defaultdict(lambda: defaultdict(list))   # rok -> ID -> [(id zápasu, toi, pp, sh)] základní část
    rekordy = []
    soup = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    vs = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    sb = defaultdict(lambda: defaultdict(int))
    udal = defaultdict(lambda: {"u": [], "z": defaultdict(list), "zb": defaultdict(list)})
    zc_hrac = defaultdict(lambda: defaultdict(list))   # rok -> ID -> [(G, A, dt)] základní část
    brankari_zapasy = []                                  # pro střídání: (z, i)
    kvs = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0] * 6)))   # klub -> soupeř -> ID -> [Z, G, A, Z po, G po, A po]
    hattricky = []
    ug = []
    nej = []
    bb = []
    nej_rady = defaultdict(list)   # (ID, kód, rok) -> [(1 ocenění / 0 ne / None neznámo, dt)]
    dv = defaultdict(list)   # (rok, kód, ID, doma) -> [(G, dt)]
    pres = []                 # přesilovky po zápasech, viz extra/presilovky.json
    pres_typ = defaultdict(lambda: [0, 0])   # rok -> [góly v přesilovce podle zápisu, podle rekonstrukce]

    for i, z in enumerate(vse):
        sez, faze = z["_sez"], z["faze"]
        kod = [z["d"][0], z["h"][0]]
        gl = goly(z)
        w = None if z["skore"][0] == z["skore"][1] else 0 if z["skore"][0] > z["skore"][1] else 1   # None = remíza
        BR = [{b[0] for b in z["brankari"][s]} if len(z["brankari"]) > s else set() for s in (0, 1)]
        hr = [[h for h in z["hraci"][s] if not h[16] and h[0]] if len(z["hraci"]) > s else [] for s in (0, 1)]

        # ---------- průběh: manko, vyrovnání, vítězný gól ----------
        st = [0, 0]
        manko = 0
        cas_vyr, cas_gwg = None, None
        gwg_idx = None
        hrany = w is not None and z["konec"] != "K"   # u kontumace se průběh gólů neshoduje se skóre
        wg = [g for g in gl if g[1] == w] if hrany else []
        if hrany and len(wg) > z["skore"][1 - w]:
            gwg_idx = id(wg[z["skore"][1 - w]])
            cas_gwg = wg[z["skore"][1 - w]][0]
        stav_pred = []
        for g in gl:
            stav_pred.append((st[0], st[1]))
            st[g[1]] += 1
            if hrany:
                manko = max(manko, st[1 - w] - st[w])
            if st[0] == st[1] and cas_gwg is not None and g[0] <= cas_gwg:
                cas_vyr = g[0]
        if manko == 0:
            cas_vyr = None
        tr = z.get("tretiny") or []
        t1 = tr[0] if len(tr) > 0 and tr[0] else [None, None]
        t2 = tr[1] if len(tr) > 1 and tr[1] else [None, None]
        prvni = gl[0][1] if gl else -1
        lite.append([z["id"], sez, z["dt"], faze, kod[0], kod[1], z["skore"][0], z["skore"][1], z["konec"],
                     t1[0], t1[1], (t1[0] or 0) + t2[0] if t2[0] is not None and t1[0] is not None else None,
                     (t1[1] or 0) + t2[1] if t2[1] is not None and t1[1] is not None else None,
                     manko, cas_vyr, cas_gwg, prvni, gl[0][2] if gl else None, gl[0][0] if gl else None,
                     konec_ef(z), KOREKCE.get(z["id"], [])])

        # ---------- přesilovky a oslabení ----------
        if not z.get("tresty") and not gl:   # nehráno (např. kontumace bez utkání)
            pres.append(None)
        else:
            P_ = pp_tresty(z)
            useky, adv = pp_prubeh(P_, gl)
            row = []
            for s in (0, 1):
                ev = sorted([(p[0], 0, "o") for p in P_ if p[1] == 1 - s])
                gz = [g for g in gl if g[1] == s]
                row.append({"n": sum(1 for p in P_ if p[1] == 1 - s), "t": sum(u[2] - u[1] for u in useky if u[0] == s),
                            "z": [(g[0], sila(g[4]), id(g) == gwg_idx) for g in gz],
                            "r": [(g[0], "PP" if adv.get(id(g)) == 1 and g[4] != "TS" else "SH" if adv.get(id(g)) == -1 and g[4] != "TS" else "EQ",
                                   id(g) == gwg_idx) for g in gz], "ev": ev})
                pres_typ[sez][0] += sum(1 for g in gz if sila(g[4]) == "PP")
                pres_typ[sez][1] += sum(1 for g in gz if adv.get(id(g)) == 1 and g[4] != "TS")
            pres.append((sez, row))

        # ---------- rekordy zápasu ----------
        def nejrychlejsi(n):
            best = None
            for s in (0, 1):
                gg = [g for g in gl if g[1] == s]
                for j in range(len(gg) - n + 1):
                    span = gg[j + n - 1][0] - gg[j][0]
                    if best is None or span < best[1]:
                        best = [s, span, gg[j + n - 1][0], [g[2] for g in gg[j:j + n]]]
            return best
        tret = defaultdict(int)
        for g in gl:
            if g[6] in ("1", "2", "3"):
                tret[(g[1], g[6])] += 1
        mp = max(([k[0], int(k[1]), n] for k, n in tret.items()), key=lambda x: x[2], default=None)
        if mp:
            mp.append([g[2] for g in gl if g[1] == mp[0] and g[6] == str(mp[1])])
        bz = None
        for s_ in (0, 1):
            for b in (z["brankari"][s_] if len(z["brankari"]) > s_ else []):
                if not b[7] and b[3] is not None and (bz is None or b[3] > bz[1]):
                    bz = [b[0], b[3], s_]
        stat = z.get("stat") or {}
        sog = stat.get("Střely na branku")
        pim = stat.get("Trestné minuty")
        otg = [g for g in gl if g[6] == "P"]
        toi_max = []
        for s_ in (0, 1):
            tt = [(h[3], h[0]) for h in (z["hraci"][s_] if len(z["hraci"]) > s_ else []) if not h[16] and h[0] and h[3]]
            toi_max.append([max(tt)[1], max(tt)[0]] if tt else None)
        rekordy.append([i, gl[0][0] if gl else None, nejrychlejsi(2), nejrychlejsi(3), mp,
                        sog if isinstance(sog, list) else None, pim if isinstance(pim, list) else None,
                        otg[-1][0] - 3600 if z["konec"] == "P" and otg else None, bz, toi_max if any(toi_max) else None])

        # ---------- tým: časy gólů, reakce ----------
        for s in (0, 1):
            x = tymy[kod[s]][sez].setdefault(faze, {"c": [0] * 13, "o": [0] * 13, "r": [0] * 6, "t": [0] * 6,
                                                         "pp": [0] * 7, "sh": [0] * 7, "pt": defaultdict(int)})
            posl_v, posl_o = None, None
            for g in gl:
                if g[6] in ("1", "2", "3"):
                    per = int(g[6])
                    lok = g[0] - (per - 1) * 1200
                    b = (per - 1) * 4 + max(0, min(3, lok // 300))
                    posledni = 1140 <= lok <= 1200
                else:
                    b, posledni = 12, False
                if g[1] == s:
                    x["c"][b] += 1
                    x["r"][0] += 1
                    if posl_o is not None and g[0] - posl_o <= 120:
                        x["r"][1] += 1
                    posl_v = g[0]
                else:
                    x["o"][b] += 1
                    x["r"][2] += 1
                    if posl_v is not None and g[0] - posl_v <= 120:
                        x["r"][3] += 1
                    posl_o = g[0]
                if posledni:
                    x["r"][4 if g[1] == s else 5] += 1

        # ---------- tresty a góly v přesilovce ----------
        aktivni = []   # [strana, hráč, start, konec, typ]
        for t in sorted(z["tresty"], key=lambda t: (t[0] if t[0] is not None else 1e9)):
            if t[0] is None or t[1] is None or t[3] not in (2, 4, 5):
                continue
            aktivni.append([t[1], t[2], t[0], t[0] + t[3] * 60, t[3], 0])
        trga_hrac = defaultdict(int)
        for g in gl:
            sl = sila(g[4])
            if sl != "PP":
                continue
            o = 1 - g[1]
            kandidati = [a for a in aktivni if a[0] == o and a[2] < g[0] <= a[3] and a[5] < 9]
            if not kandidati:
                continue
            a = min(kandidati, key=lambda a: a[2])
            b_ = min(6, max(0, g[0] - a[2]) // 20)
            tymy[kod[g[1]]][sez][faze]["pp"][b_] += 1
            tymy[kod[o]][sez][faze]["sh"][b_] += 1
            tymy[kod[g[1]]][sez][faze]["pt"][g[4].strip()] += 1
            a[5] += 1
            if a[4] == 2 or (a[4] == 4 and (a[5] == 2 or g[0] >= a[2] + 120)):
                a[3] = g[0]
                a[5] = 9
            elif a[4] == 4:
                a[3] = g[0] + 120
            if a[1]:
                trga_hrac[(o, a[1])] += 1
            tymy[kod[o]][sez][faze]["t"][1] += 1
            tymy[kod[g[1]]][sez][faze]["t"][3] += 1
        for a in aktivni:
            tymy[kod[a[0]]][sez][faze]["t"][0] += 1
            tymy[kod[1 - a[0]]][sez][faze]["t"][2] += 1
        for g in gl:
            sl = sila(g[4])
            if sl == "PP":
                tymy[kod[g[1]]][sez][faze]["t"][4] += 1
            elif sl == "SH":
                tymy[kod[1 - g[1]]][sez][faze]["t"][5] += 1

        # ---------- hráči ----------
        for s in (0, 1):
            blok = hraci[sez][faze][kod[s]]
            blok["t"][TI["z"]] += 1
            for h in hr[s]:
                r = blok["h"].setdefault(h[0], [0] * len(H))
                r[HI["z"]] += 1
                if h[3] is not None:
                    r[HI["toi"]] += h[3]
                    r[HI["pptoi"]] += h[4] or 0
                    r[HI["shtoi"]] += h[5] or 0
                    r[HI["ztoi"]] += 1
                soup[sez][faze][kod[s]].setdefault(h[0], [0, 0, 0])[0] += 1
                v = vs[h[0]][kod[1 - s]]
                v[0] += 1
            for t in z["tresty"]:
                if t[1] == s and t[2] and t[3] in (2, 4, 5) and t[2] in blok["h"]:
                    blok["h"][t[2]][HI["tr"]] += 1
                    blok["h"][t[2]][HI["pim"]] += t[3]
            for (st_, pid), n in trga_hrac.items():
                if st_ == s and pid in blok["h"]:
                    blok["h"][pid][HI["trga"]] += n
            # dvojice spoluhráčů: zápasy spolu
            ids = sorted(h[0] for h in hr[s])
            for a_, b_ in combinations(ids, 2):
                blok["p"].setdefault(f"{a_}|{b_}", [0, 0, 0])[2] += 1

        gp = defaultdict(lambda: [0, 0, 0])   # hráč -> [G, A, příznaky] v zápase
        for j, g in enumerate(gl):
            s, o = g[1], 1 - g[1]
            pred = stav_pred[j]
            d = pred[s] - pred[o]
            sl = sila(g[4])
            en = g[8] is not None and not any(x in BR[o] for x in g[8])
            blok = hraci[sez][faze][kod[s]]
            blok_o = hraci[sez][faze][kod[o]]
            je_gwg = id(g) == gwg_idx
            if g[2] and g[2] not in BR[s]:
                r = blok["h"].setdefault(g[2], [0] * len(H))
                r[HI["g"]] += 1
                r[HI["vyr" if d == -1 else "ved" if d == 0 else "nav" if d > 0 else "sniz"]] += 1
                if je_gwg:
                    r[HI["gwg"]] += 1
                if g[6] == "3":
                    r[HI["t3"]] += 1
                if g[6] == "3" and g[0] >= 3300:
                    r[HI["z55"]] += 1
                if g[6] == "P":
                    r[HI["ot"]] += 1
                if sl == "PP":
                    r[HI["pp"]] += 1
                if sl == "SH":
                    r[HI["sh"]] += 1
                if en:
                    r[HI["en"]] += 1
                if (g[4] or "").strip().upper() == "TS":
                    r[HI["ts"]] += 1
                soup[sez][faze][kod[s]].setdefault(g[2], [0, 0, 0])[1] += 1
                vs[g[2]][kod[o]][1] += 1
                x = gp[(s, g[2])]
                x[0] += 1
                x[2] |= (1 if g[6] == "P" else 0) | (2 if sl == "PP" else 0) | (4 if sl == "SH" else 0) | (8 if en else 0) | (16 if je_gwg else 0) | (32 if (g[4] or "").strip().upper() == "TS" else 0)
                for a in g[3] or []:
                    blok["d"][(g[2], a)] += 1
                if g[8] is not None:
                    for x_ in g[8]:
                        if x_ in BR[o]:
                            sb[x_][g[2]] += 1
            for k, a in enumerate(g[3] or []):
                if a in BR[s]:
                    continue
                r = blok["h"].setdefault(a, [0] * len(H))
                r[HI["a"]] += 1
                if k == 0:
                    r[HI["a1"]] += 1
                if g[6] == "P":
                    r[HI["ota"]] += 1
                if sl == "PP":
                    r[HI["ppa"]] += 1
                soup[sez][faze][kod[s]].setdefault(a, [0, 0, 0])[2] += 1
                vs[a][kod[o]][2] += 1
                gp[(s, a)][1] += 1
            # na ledě
            if g[7] is None or g[8] is None:
                continue
            plus = [x for x in g[7] if x not in BR[s]]
            minus = [x for x in g[8] if x not in BR[o]]
            # těsná koncovka: 3. třetina nebo prodloužení, před gólem remíza nebo rozdíl jednoho gólu
            for cond, kf, ka in ((g[6] in ("3", "P") and abs(d) <= 1, "kgf", "kga"), (g[6] == "P", "otgf", "otga")):
                if not cond:
                    continue
                blok["t"][TI[kf]] += 1
                blok_o["t"][TI[ka]] += 1
                for x in plus:
                    blok["h"].setdefault(x, [0] * len(H))[HI[kf]] += 1
                for x in minus:
                    blok_o["h"].setdefault(x, [0] * len(H))[HI[ka]] += 1
            if sl == "EQ" and g[4].strip() == "5/5" and any(x in BR[s] for x in g[7]) and any(x in BR[o] for x in g[8]):
                blok["t"][TI["gf"]] += 1
                blok_o["t"][TI["ga"]] += 1
                for x in plus:
                    blok["h"].setdefault(x, [0] * len(H))[HI["gf"]] += 1
                for x in minus:
                    blok_o["h"].setdefault(x, [0] * len(H))[HI["ga"]] += 1
                for a_, b_ in combinations(sorted(plus), 2):
                    blok["p"].setdefault(f"{a_}|{b_}", [0, 0, 0])[0] += 1
                for a_, b_ in combinations(sorted(minus), 2):
                    blok_o["p"].setdefault(f"{a_}|{b_}", [0, 0, 0])[1] += 1
            elif sl == "PP":
                blok["t"][TI["ppgf"]] += 1
                blok_o["t"][TI["shga"]] += 1
                blok["u"]["-".join(str(x) for x in sorted(plus))][0] += 1
                blok_o["o"]["-".join(str(x) for x in sorted(minus))][0] += 1
                for x in plus:
                    blok["h"].setdefault(x, [0] * len(H))[HI["ppgf"]] += 1
                for x in minus:
                    blok_o["h"].setdefault(x, [0] * len(H))[HI["shga"]] += 1
            elif sl == "SH":
                blok["t"][TI["shgf"]] += 1
                blok_o["t"][TI["ppga"]] += 1
                blok["o"]["-".join(str(x) for x in sorted(plus))][1] += 1
                blok_o["u"]["-".join(str(x) for x in sorted(minus))][1] += 1
                for x in plus:
                    blok["h"].setdefault(x, [0] * len(H))[HI["shgf"]] += 1
                for x in minus:
                    blok_o["h"].setdefault(x, [0] * len(H))[HI["ppga"]] += 1

        # rozhodující nájezd: v H vždy zvlášť ("sng"), do součtů hráčů jen do sezóny 2019/20
        for g in z["goly"]:
            if g[6] != "SN" or g[1] is None or not g[2] or g[2] in BR[g[1]]:
                continue
            s, o = g[1], 1 - g[1]
            hraci[sez][faze][kod[s]]["h"].setdefault(g[2], [0] * len(H))[HI["sng"]] += 1
            if sez <= SN_GOL_DO:
                soup[sez][faze][kod[s]].setdefault(g[2], [0, 0, 0])[1] += 1
                vs[g[2]][kod[o]][1] += 1
                gp[(s, g[2])][0] += 1

        # ---------- události a zápasy hráčů ----------
        u = udal[sez]
        for (s, pid), x in gp.items():
            u["u"].append([i, pid, s, x[0], x[1], x[2]])
        for s in (0, 1):
            for b in (z["brankari"][s] if len(z["brankari"]) > s else []):
                if b[0] and not b[7] and (b[2] or 0) > 0:
                    u["zb"][b[0]].append(i * 2 + s)
            for h in hr[s]:
                u["z"][h[0]].append(i * 2 + s)
                x = gp.get((s, h[0]), [0, 0, 0])
                c_ = cisla[(sez, faze, kod[s], h[0], str(h[1] or "").strip())]
                c_[0] += 1
                c_[1] += x[0]
                c_[2] += x[1]
                if faze == "ZC":
                    if h[3] is not None:
                        toi_rows[sez][h[0]].append((z["id"], h[3], h[4] or 0, h[5] or 0))
                    x = gp.get((s, h[0]), [0, 0, 0])
                    zc_hrac[sez][h[0]].append((x[0], x[1], z["dt"]))
        brankari_zapasy.append((z, i))

        # ---------- za klub proti soupeři, hattricky ----------
        po = 3 if faze == "PO" else 0
        for s in (0, 1):
            for h in hr[s]:
                kvs[kod[s]][kod[1 - s]][h[0]][po] += 1
        for (s, pid), x in gp.items():
            r_ = kvs[kod[s]][kod[1 - s]][pid]
            r_[po + 1] += x[0]
            r_[po + 2] += x[1]
        # u play off do 2012/13 zdroj zapisuje rozhodující nájezd jako gól v prodloužení v čase 70:00 – zde se vynechá
        glh = [g for g in gl if not (g[6] == "P" and konec_ef(z) == "SN")]
        ht = defaultdict(lambda: [0] * 6)   # G, PP, SH, EN, TS, typ neuveden
        for g in glh:
            s = g[1]
            if not g[2] or g[2] in BR[s]:
                continue
            x = ht[(s, g[2])]
            x[0] += 1
            t_ = (g[4] or "").strip().upper()
            sl = sila(g[4])
            if sl == "PP":
                x[1] += 1
            elif sl == "SH":
                x[2] += 1
            if g[8] is not None and not any(y in BR[1 - s] for y in g[8]):
                x[3] += 1
            if t_ == "TS":
                x[4] += 1
            elif sl is None:
                x[5] += 1
        for (s, pid), x in ht.items():
            if x[0] >= 3:
                moje = [j for j, g in enumerate(glh) if g[1] == s and g[2] == pid]
                cisty = any(moje[j + 2] - moje[j] == 2 for j in range(len(moje) - 2))
                per = defaultdict(int)
                for j in moje:
                    per[glh[j][6]] += 1
                tret = max((({"1": 1, "2": 2, "3": 3, "P": 4}.get(k, 0), n) for k, n in per.items()), key=lambda t: t[1])
                rozpeti = min(glh[moje[j + 2]][0] - glh[moje[j]][0] for j in range(len(moje) - 2))
                poz = next((h[2] for h in hr[s] if h[0] == pid), None)
                hattricky.append([i, pid, s] + x + [1 if cisty else 0, tret[0] if tret[1] >= 3 else 0, rozpeti, poz])
        # vybrané góly
        st_ = [0, 0]
        for g in glh:
            st_[g[1]] += 1
            s = g[1]
            if not g[2] or g[2] in BR[s]:
                continue
            if (g[4] or "").strip().upper() == "TS":
                ug.append([i, g[2], s, "ts", g[0]])
            if g[6] == "3" and 3540 <= g[0] < 3600 and st_[0] == st_[1]:
                ug.append([i, g[2], s, "v60", g[0]])
            if g[0] < 60:
                ug.append([i, g[2], s, "m1", g[0]])
            if g[6] == "P" and konec_ef(z) == "P":
                ug.append([i, g[2], s, "ot", g[0]])
        # góly do prázdné branky a góly hrající šestky bez brankáře
        en_ = sum(1 for g in gl if g[8] is not None and not any(y in BR[1 - g[1]] for y in g[8]))
        ea_ = sum(1 for g in gl if g[7] is not None and not any(y in BR[g[1]] for y in g[7]))
        if en_ or ea_:
            bb.append([i, en_, ea_])
        # nejlepší hráči utkání
        NJ = z.get("nejlepsi") or [None, None]
        znamo = any(NJ)
        for s in (0, 1):
            vys = 2 if w is None else 1 if w == s else 0
            hrali = {h[0] for h in hr[s]} | {b[0] for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0}
            if NJ[s]:
                x = gp.get((s, NJ[s]), [0, 0])
                nej.append([i, NJ[s], s, 1 if NJ[s] in BR[s] else 0, x[0], x[1], vys])
            for pid in hrali:
                nej_rady[(pid, kod[s], sez)].append((None if not znamo else 1 if pid == NJ[s] else 0, z["dt"]))
        # série s gólem doma / venku (základní část)
        if faze == "ZC":
            for s in (0, 1):
                for h in hr[s]:
                    dv[(sez, kod[s], h[0], 1 - s)].append((gp.get((s, h[0]), [0])[0], z["dt"]))

    # ---------- zápis ----------
    dump(EX / "zapasy.json", lite)

    por = {}
    for sez in sezony:
        zz = [z for z in vse if z["_sez"] == sez and z["faze"] == "ZC"]
        if zz:
            por[sez] = poradi_sezony(zz)
    dump(EX / "poradi.json", por)
    dump(EX / "tymy.json", tymy)

    for sez, fz in hraci.items():
        out = {}
        for faze, kk in fz.items():
            out[faze] = {}
            for k, b in kk.items():
                p = {key: v for key, v in b["p"].items()}
                out[faze][k] = {"t": b["t"], "h": b["h"], "p": p, "d": sorted([[a, c, n] for (a, c), n in b["d"].items()], key=lambda x: -x[2]),
                                  "u": dict(b["u"]), "o": dict(b["o"])}
        out["sloupce"] = {"h": H, "t": T}
        dump(EX / "hraci" / f"{sez}.json", out)
    dump(EX / "soupisky.json", {s: {f: {k: [[pid] + v for pid, v in hh.items()] for k, hh in kk.items()} for f, kk in ff.items()} for s, ff in soup.items()})
    dump(EX / "vs.json", vs)
    dump(EX / "sb.json", sb)
    for sez, u in udal.items():
        dump(EX / "udalosti" / f"{sez}.json", u)

    # ---------- série hráčů (základní část) ----------
    serie = {}
    for sez, hh in zc_hrac.items():
        serie[sez] = {}
        for pid, rows in hh.items():
            def nejdelsi(podm):
                best, od, do, cur, cod = 0, None, None, 0, None
                for g, a, dt in rows:
                    if podm(g, a):
                        cur += 1
                        if cur == 1:
                            cod = dt
                        if cur > best:
                            best, od, do = cur, cod, dt
                    else:
                        cur = 0
                return best, od, do, cur
            b = nejdelsi(lambda g, a: g + a > 0)
            gs = nejdelsi(lambda g, a: g > 0)
            su = nejdelsi(lambda g, a: g == 0)
            if b[0] >= 2 or gs[0] >= 2 or su[0] >= 5:
                serie[sez][pid] = [b[0], b[1], b[2], gs[0], gs[1], gs[2], su[0], su[1], su[2], b[3], gs[3], su[3]]
    dump(EX / "serie.json", serie)

    # ---------- brankáři: zápasy a střídání ----------
    hb_b = defaultdict(lambda: defaultdict(list))
    zc_idx = defaultdict(dict)   # rok -> id zápasu -> pořadí v hraci_body z
    for f in (OUT / "hraci_body").glob("[0-9][0-9][0-9][0-9].json"):
        d = json.loads(f.read_text("utf-8"))
        zc_idx[int(f.stem)] = {x[0]: j for j, x in enumerate(d["z"])}
    brank_hist = defaultdict(list)   # brankář -> [(i, dt, od začátku, zákroky, obdržel)]
    kvb = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0] * 6)))   # klub -> soupeř -> brankář -> [Z, V, ČK, Z po, V po, ČK po]
    stridani = []
    for z, i in brankari_zapasy:
        r = rozh.get(f"{z['dt']}|{z['d'][0]}|{z['h'][0]}")
        gl = goly(z)
        for s in (0, 1):
            br = [b for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0]
            start = None
            if len(br) == 1:
                start = br[0][0]
            elif len(br) == 2:
                start = urci_start(br, gl, s)
            for b in br:
                rk = 0
                if z["skore"][0] == z["skore"][1]:
                    rk = 4 if len(br) == 1 else 9   # remíza; při střídání neurčeno
                elif r:
                    if b[0] == r.get("V"):
                        rk = 1
                    elif b[0] == r.get("P"):
                        rk = 2 if r.get("t") == "P" else 3
                    elif (r.get("V") is None and s == (0 if z["skore"][0] > z["skore"][1] else 1)) or (r.get("P") is None and s != (0 if z["skore"][0] > z["skore"][1] else 1)):
                        rk = 9
                if z["faze"] == "ZC" and z["id"] in zc_idx.get(z["_sez"], {}):
                    hb_b[z["_sez"]][b[0]] += [zc_idx[z["_sez"]][z["id"]], s, b[2], b[3], b[4], rk]
                if z["konec"] != "K":
                    vyhral = z["skore"][s] > z["skore"][1 - s]
                    q = kvb[z["d" if s == 0 else "h"][0]][z["h" if s == 0 else "d"][0]][b[0]]
                    o_ = 3 if z["faze"] == "PO" else 0
                    q[o_] += 1
                    if rk == 1 or (not r and vyhral and len(br) == 1):
                        q[o_ + 1] += 1
                    if len(br) == 1 and z["skore"][1 - s] == 0:
                        q[o_ + 2] += 1
                brank_hist[b[0]].append((i, z["dt"], 1 if start == b[0] else (0 if start is not None else None), b[3], b[4]))
            if len(br) == 2 and start is not None:
                prv = [b for b in br if b[0] == start][0]
                dru = [b for b in br if b[0] != start][0]
                t = prv[2]
                stav = [0, 0]
                for g in gl:
                    if g[0] <= t:
                        stav[g[1]] += 1
                w = None if z["skore"][0] == z["skore"][1] else 0 if z["skore"][0] > z["skore"][1] else 1
                stridani.append([z["id"], z["_sez"], z["dt"], z["faze"], z["d" if s == 0 else "h"][0], s, prv[0], dru[0], t,
                                 [stav[s], stav[1 - s]], prv[4], dru[3], dru[4], "R" if w is None else "V" if w == s else "P", i])
    # další zápas odešlého brankáře
    for x in stridani:
        hist = brank_hist[x[6]]
        dalsi = [h for h in hist if h[0] > x[14]]
        x[14] = [dalsi[0][1], dalsi[0][2], dalsi[0][3], dalsi[0][4]] if dalsi else None
    dump(EX / "stridani.json", stridani)
    b_index = defaultdict(dict)
    for sez, b in hb_b.items():
        p = OUT / "hraci_body" / f"{sez}.json"
        d = json.loads(p.read_text("utf-8"))
        d["b"] = b
        dump(p, d)
        for pid, v in b.items():
            kluby = []
            for j in range(0, len(v), 6):
                k = d["z"][v[j]][2 + v[j + 1]]
                if k not in kluby:
                    kluby.append(k)
            b_index[pid][sez] = [kluby, len(v) // 6, sum(v[3::6]), sum(v[4::6])]
    dump(EX / "brankari.json", b_index)
    for sez, hh in toi_rows.items():
        idx = zc_idx.get(sez, {})
        dump(EX / "toi" / f"{sez}.json", {pid: [v for r in rows if r[0] in idx for v in (idx[r[0]], r[1], r[2], r[3])] for pid, rows in hh.items()})
    dump(EX / "rekordy.json", rekordy)
    dump(EX / "cisla.json", [[k[0], k[1], k[2], k[3], k[4]] + v for k, v in cisla.items()])
    dump(EX / "pust.json", pust(sorted(vse + ou, key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"]))))

    dump(EX / "kontext_hracu.json", kontext_hracu(vse))
    akt = max(z["_sez"] for z in vse)
    aktualni = defaultdict(set)
    for z in vse:
        if z["_sez"] == akt:
            for s in (0, 1):
                k = z["d" if s == 0 else "h"][0]
                aktualni[k] |= {h[0] for h in (z["hraci"][s] if len(z["hraci"]) > s else []) if not h[16] and h[0]}
                aktualni[k] |= {b[0] for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0}
    for k in sorted(set(kvs) | set(kvb)):
        out = {"akt": sorted(aktualni.get(k, []))}
        for o in sorted(set(kvs[k]) | set(kvb[k])):
            out[o] = {"h": [[pid] + v for pid, v in kvs[k][o].items()],
                      "b": [[pid] + v for pid, v in kvb[k][o].items()]}
        dump(EX / "klub_vs" / f"{k}.json", out)
    dump(EX / "hattricky.json", hattricky)
    dump(EX / "udalosti_g.json", ug)
    sdv = []
    for (sez, k, pid, doma), rows in dv.items():
        cur, od = 0, None
        for j, (g, dt) in enumerate(rows):
            if g > 0:
                if cur == 0:
                    od = dt
                cur += 1
            if (g == 0 or j == len(rows) - 1) and cur >= 3:
                bezi = g > 0 and j == len(rows) - 1 and sez == akt
                sdv.append([pid, k, sez, doma, cur, od, dt if g > 0 else rows[j - 1][1], 1 if bezi else 0])
            if g == 0:
                cur = 0
    dump(EX / "serie_dv.json", sdv)
    dump(EX / "nejlepsi.json", nej)
    dump(EX / "bez_brankare.json", bb)
    # sezóny, kde zápis typ gólu v přesilovce téměř neuvádí -> góly podle rekonstrukce
    odhad = sorted(r for r, (a, b) in pres_typ.items() if b >= 50 and a < 0.3 * b)
    pz = []
    for x in pres:
        if x is None:
            pz.append(None)
            continue
        sez_, row = x
        o = []
        for r in row:
            gg = r["r"] if sez_ in odhad else r["z"]
            pg = [g for g in gg if g[1] == "PP"]
            ev = sorted(r["ev"] + [(g[0], 1, "g") for g in pg])
            o.append([r["n"], len(pg), r["t"], sum(1 for g in gg if g[1] == "SH"), "".join(e[2] for e in ev),
                      1 if any(g[2] for g in pg) else 0])
        pz.append(o)
    dump(EX / "presilovky.json", {"odhad": odhad, "z": pz})
    nser = []
    for (pid, k, sez), rows in nej_rady.items():
        cur, od, do = 0, None, None
        for j, (v, dt) in enumerate(rows + [(0, None)]):
            if v == 1:
                if cur == 0:
                    od = dt
                cur += 1
                do = dt
                continue
            if cur >= 2:
                nser.append([pid, k, sez, cur, od, do, 1 if j == len(rows) and sez == akt else 0])
            cur = 0
    dump(EX / "nejlepsi_serie.json", nser)
    print(f"Extra: {len(lite)} zápasů, {sum(len(v) for v in serie.values())} hráčských sezón v sériích, {len(stridani)} střídání brankářů")


def delka(z, gl):
    """Délka zápasu v sekundách bez nájezdů (stejně jako zapisy_kontext.py)."""
    if z["konec"] == "":
        return 3600
    if z["konec"] == "P" and z["skore"][0] == z["skore"][1]:
        return 3900   # remíza po prodloužení (do 2005/06)
    if z["konec"] == "P" and gl:
        return max(3600, gl[-1][0])
    if z["konec"] == "SN":
        return 3900
    return None


def pust(zapasy):
    """Nejdelší doba týmu bez vstřeleného gólu a brankáře bez obdrženého gólu, napříč zápasy (i sezónami).
    Brankář: jen zápasy, které odchytal sám; střídání nebo chybějící hráči na ledě sérii přeruší (neurčeno)."""
    tym, br = {}, {}          # klíč -> [sekundy | None, od dt, od id]
    hotove_t, hotove_b = [], []
    posl = {}
    for z in zapasy:
        gl = goly(z)
        kon = delka(z, gl)
        kod = [z["d"][0], z["h"][0]]
        for s in (0, 1):
            k = kod[s]
            posl[k] = (z["dt"], z["id"], z["_sez"])
            vl = [g[0] for g in gl if g[1] == s]
            st = tym.get(k)
            if kon is None:
                tym[k] = None
            elif vl:
                if st and st[0] is not None:
                    hotove_t.append([k, st[0] + vl[0], st[1], z["dt"], st[2], z["id"], 0])
                tym[k] = [kon - vl[-1], z["dt"], z["id"]]
            elif st and st[0] is not None:
                st[0] += kon
            else:
                tym[k] = None
            chytali = [b for b in (z["brankari"][s] if len(z["brankari"]) > s else []) if not b[7] and (b[2] or 0) > 0]
            if len(chytali) != 1 or any(g[8] is None for g in gl if g[1] == 1 - s):
                for b in chytali:
                    br[b[0]] = None
                continue
            b = chytali[0]
            ga = [g[0] for g in gl if g[1] == 1 - s and b[0] in g[8]]
            sb_ = br.get(b[0])
            if not ga:
                if sb_ is not None:
                    sb_[0] += b[2]
                    sb_[3] = k
                    sb_[4] = z["dt"]
                    sb_[5] = z["_sez"]
            else:
                if sb_ is not None:
                    hotove_b.append([b[0], k, sb_[0] + ga[0], sb_[1], z["dt"], 0])
                br[b[0]] = [max(0, b[2] - ga[-1]), z["dt"], z["id"], k, z["dt"], z["_sez"]]
    # běžící jen u týmů a brankářů, kteří hráli v poslední sezóně
    akt = max(z["_sez"] for z in zapasy)
    bezi_t = [[k, v[0], v[1], posl[k][0], v[2], posl[k][1], 1] for k, v in tym.items() if v and v[0] is not None and posl[k][2] == akt]
    bezi_b = [[p, v[3], v[0], v[1], v[4], 1] for p, v in br.items() if v and v[0] > 0 and v[5] == akt]
    hotove_t.sort(key=lambda x: -x[1])
    hotove_b.sort(key=lambda x: -x[2])
    return {"t": hotove_t[:150] + bezi_t, "b": hotove_b[:150] + bezi_b}


def urci_start(br, gl, s):
    """Který ze dvou brankářů začínal: podle hráčů na ledě u gólů. Nejde-li to určit, None."""
    a, b = br[0], br[1]
    moznosti = []
    for prv, dru in ((a, b), (b, a)):
        t = prv[2]
        ok, dukaz = True, 0
        for g in gl:
            seznam = g[8] if g[1] != s else g[7]
            if seznam is None:
                continue
            if prv[0] in seznam:
                if g[0] > t:
                    ok = False
                dukaz += 1
            if dru[0] in seznam:
                if g[0] < t:
                    ok = False
                dukaz += 1
        if ok and dukaz:
            moznosti.append(prv[0])
    return moznosti[0] if len(moznosti) == 1 else None


if __name__ == "__main__":
    main()
