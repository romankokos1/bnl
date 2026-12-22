#!/usr/bin/env python3
"""Import zápisů o utkání (zapisy-stahovatko.js) do docs/zapasy/.

Vstup:  scripts/zapisy_raw/zapisy_<rok>.json.gz  (rok = začátek sezóny, 2025 = 2025/26)
Výstup: docs/zapasy/<rok>.json   zápasy sezóny
        docs/zapasy/hraci.json   ID hráče -> [jméno, slug]
        docs/zapasy/index.json   přehled sezón
        docs/zapasy/kontrola.md  kontrola úplnosti a součtů
        docs/zapasy/rozhodnuti.json  rozhodnutí brankářů pro BNL: "datum|DOM|HOS" -> {V, P, t, h}

Zápas v <rok>.json:
  id, dt, cas, soutez, faze (ZC základní část, PO play off, OU o umístění/udržení, BAR baráž, CUP pohár, ? neurčeno),
  kolo, serie, d/h = [kód, ID klubu, název], skore [d, h], konec ("" / "P" / "SN"),
  tretiny [[d, h] ×3], pr [d, h] | null, sn [d, h] | null,
  divaci, stadion, kapacita, rozhodci [], carovi [], stat {název: [d, h] nebo text},
  goly    [[čas_s, strana 0/1, střelec_id, [asistence_id], typ, [značky], úsek, plus_id[] | null, minus_id[] | null]]
          úsek: "1" "2" "3" "P" (prodloužení) "SN" (rozhodující nájezd, hokej.cz uvádí jen ten)
  tresty  [[čas_s, strana, hráč_id | null, minuty, důvod, text místo hráče | null]]
          trest lavice: hráč_id null, text „hráčská lavice“, kdo trest odpykal je v důvodu v závorce
  hraci   [[...domácí], [...hosté]], řádek: [id, číslo, pozice, toi_s, pp_s, sh_s, G, A, TM, +/-, hity, střely, bloky,
                                             buly_vyhrané, buly_celkem, RI, nenastoupil]
  brankari [[...], [...]], řádek: [id, číslo, čas_s, zákroky, inkasované, A, TM, nenastoupil]
  rozsirene  true = zdroj má TOI, střely, hity… (jinak jsou ty hodnoty null)
  nejlepsi   [ID domácí, ID hosté] nejlepší hráči utkání podle zdroje (od 2008/09; chybí-li, null)
Co zdroj neuvádí, je null. Nic se nedopočítává.
"""
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from zapisy_parse import parse  # noqa: E402

RAW_DIR = SCRIPT_DIR / "zapisy_raw"
OUT_DIR = SCRIPT_DIR.parent / "docs" / "zapasy"
ODKAZ = "https://www.hokej.cz/zapas/{}"
SN_CAS = 65 * 60


def faze(nazev):
    n = (nazev or "").lower()
    if not n:
        return "?"
    if "cup" in n:
        return "CUP"
    if "baráž" in n:
        return "BAR"
    if "umístění" in n or "udržení" in n:
        return "OU"
    if "play" in n:
        return "PO"
    if "extralig" in n:
        return "ZC"
    return "?"


def konec(stav):
    s = (stav or "").lower()
    if "s.n" in s or "nájezd" in s:
        return "SN"
    if "prodlou" in s:
        return "P"
    if s.strip() == "konec":
        return ""
    if "kontum" in s:
        return "K"   # kontumace: skóre je kontumační, góly v zápisu jsou odehrané
    return None  # neznámý stav


def cislo(s):
    s = (s or "").strip()
    return int(s) if re.fullmatch(r"-?\d+", s) else None


def sekundy(s):
    m = re.fullmatch(r"(\d{1,3}):(\d{2})", (s or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def par(s):
    m = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*", s or "")
    return [int(m.group(1)), int(m.group(2))] if m else None


def buly(s):
    """'42% (5/12)' -> (5, 12); '' -> (None, None); '0' -> (0, 0)"""
    s = (s or "").strip()
    m = re.search(r"\((\d+)/(\d+)\)", s)
    if m:
        return int(m.group(1)), int(m.group(2))
    if s == "0":
        return 0, 0
    return None, None


def radek_hrace(h, sloupce, rozsirene):
    hod = h["hodnoty"]

    def sl(nazev, kolikaty=1):
        idx = [i for i, x in enumerate(sloupce) if x == nazev]
        if len(idx) < kolikaty:
            return None
        i = idx[kolikaty - 1] - 3
        return hod[i] if 0 <= i < len(hod) else None

    bv, bc = buly(sl("BULY"))
    ext = (lambda v: v) if rozsirene else (lambda v: None)
    return [h["id"], h["c"], h["poz"],
            ext(sekundy(sl("TOI"))), ext(sekundy(sl("PP TOI"))), ext(sekundy(sl("SH TOI"))),
            cislo(sl("G")), cislo(sl("A")), cislo(sl("T")), cislo(sl("+/-")),
            ext(cislo(sl("H"))), ext(cislo(sl("S"))), ext(cislo(sl("B", 2))),
            ext(bv), ext(bc), ext(cislo(sl("RI"))), 1 if h["nenastoupil"] else 0]


def radek_brankare(b, sloupce):
    hod = b["hodnoty"]

    def sl(nazev):
        if nazev not in sloupce:
            return None
        i = sloupce.index(nazev) - 3
        return hod[i] if 0 <= i < len(hod) else None

    return [b["id"], b["c"], sekundy(sl("ČAS")), cislo(sl("Z")), cislo(sl("G")), cislo(sl("A")), cislo(sl("T")),
            1 if b["nenastoupil"] else 0]


def prevod(zaznam, hraci_jmena):
    """Jeden stažený zápas -> (kompaktní zápas, seznam problémů)."""
    zid = zaznam["id"]
    p = parse("<html><body>" + (zaznam.get("hlavicka") or "") + (zaznam.get("zapis") or "") + "</body></html>", zid)
    h = p["hlavicka"]
    probl = []
    if not h:
        return None, ["hlavička zápasu nenalezena"]
    kody = [h["dom"]["kod"], h["hos"]["kod"]]
    kon = konec(h["stav"])
    if kon is None:
        probl.append(f"neznámý stav zápasu „{h['stav']}“")

    def strana(kod):
        return kody.index(kod) if kod in kody else None

    # jména hráčů: přednost má zápis z hráčů na ledě (běžná velikost písmen)
    def zapis_jmeno(x, prednost):
        if not x or not x.get("id"):
            return
        if prednost or x["id"] not in hraci_jmena:
            hraci_jmena[x["id"]] = [x["jm"], x["slug"]]

    goly = []
    for g in p["goly"]:
        s = strana(g["tym"])
        if s is None:
            probl.append(f"gól v {g['cas']}: neznámý tým „{g['tym']}“")
        cas = g["cas_s"]
        usek = {"1. třetina": "1", "2. třetina": "2", "3. třetina": "3", "Prodloužení": "P", "Nájezdy": "SN"}.get(g["usek"], g["usek"])
        if kon == "SN" and (cas == SN_CAS or (usek == "P" and cas == 70 * 60)):
            # u play off a baráže do 2012/13 zdroj zapisuje rozhodující nájezd jako gól v prodloužení v čase 70:00
            # (konec desetiminutového prodloužení)
            usek = "SN"
        for x in (g.get("plus") or []) + (g.get("minus") or []):
            zapis_jmeno(x, True)
        zapis_jmeno(g["strelec"], False)
        for a in g["asistence"]:
            zapis_jmeno(a, False)
        goly.append([cas, s, g["strelec"]["id"] if g["strelec"] else None, [a["id"] for a in g["asistence"]],
                     g["typ"] or None, [z["zkr"] for z in g["znacky"]], usek,
                     [x["id"] for x in g["plus"]] if "plus" in g else None,
                     [x["id"] for x in g["minus"]] if "minus" in g else None])

    tresty = []
    for t in p["tresty"]:
        zapis_jmeno(t["hrac"], False)
        tresty.append([t["cas_s"], strana(t["tym"]), t["hrac"]["id"] if t["hrac"] else None, t["min"], t["duvod"],
                       t["hrac_text"] if not t["hrac"] else None])

    soup = p["soupisky"]
    if len(soup) != 2:
        probl.append(f"soupisky: nalezeno {len(soup)} týmů")
    toi_i = None
    rozsirene = False
    for t in soup:
        if "TOI" in t["sloupce"]:
            toi_i = t["sloupce"].index("TOI") - 3
            if any(x["hodnoty"][toi_i].strip() for x in t["hraci"] if toi_i < len(x["hodnoty"])):
                rozsirene = True
    hraci, brankari = [], []
    for t in soup:
        for x in t["hraci"] + t["brankari"]:
            zapis_jmeno(x, False)
        hraci.append([radek_hrace(x, t["sloupce"], rozsirene) for x in t["hraci"]])
        brankari.append([radek_brankare(x, t["sloupce_b"]) for x in t["brankari"]])

    st = p["statistika"]
    stat = {}
    for k, v in (st.get("radky") or {}).items():
        if k in ("Hlavní rozhodčí", "Čároví rozhodčí"):
            continue
        if isinstance(v, str) and "," in v:
            casti = [par(x) for x in v.split(",")]
            stat[k] = casti if all(casti) else v
        else:
            stat[k] = par(v) if isinstance(v, str) and par(v) else v
    ref = st.get("radky") or {}

    navic = h["tretiny_navic"] or []
    z = {
        "id": zid, "dt": h["datum"], "cas": h["cas"],
        "soutez": zaznam.get("soutez") or h["soutez"], "faze": faze(zaznam.get("soutez") or h["soutez"]),
        "kolo": h["kolo"], "serie": h["serie"] or None,
        "d": [h["dom"]["kod"], h["dom"]["klub_id"], h["dom"]["nazev"]],
        "h": [h["hos"]["kod"], h["hos"]["klub_id"], h["hos"]["nazev"]],
        "skore": h["skore"], "konec": kon,
        "tretiny": h["tretiny"],
        "pr": navic[0][0] if len(navic) >= 1 and navic[0] else None,
        "sn": navic[1][0] if len(navic) >= 2 and navic[1] else None,
        "divaci": st.get("divaci"), "stadion": st.get("stadion"), "kapacita": st.get("kapacita"),
        "rozhodci": ref.get("Hlavní rozhodčí") if isinstance(ref.get("Hlavní rozhodčí"), list) else [],
        "carovi": ref.get("Čároví rozhodčí") if isinstance(ref.get("Čároví rozhodčí"), list) else [],
        "stat": stat, "goly": goly, "tresty": tresty, "hraci": hraci, "brankari": brankari,
        "rozsirene": rozsirene,
        "nejlepsi": nejlepsi_hraci(st.get("nejlepsi") or [], hraci, brankari),
    }
    return z, probl


def nejlepsi_hraci(seznam, hraci, brankari):
    """Nejlepší hráči utkání (zdroj uvádí jednoho za každý tým) -> [ID domácí, ID hosté]; strana podle soupisky."""
    out = [None, None]
    for j, x in enumerate(seznam[:2]):
        if not x or not x.get("id"):
            continue
        s = next((s for s in (0, 1) if any(r[0] == x["id"] for r in (hraci[s] if len(hraci) > s else []) + (brankari[s] if len(brankari) > s else []))), j)
        out[s] = x["id"]
    return out


def kontroly(z, rozpis):
    """Součtové kontroly jednoho zápasu. Vrací dict název -> None (sedí) / text (nesedí)."""
    k = {}
    sk = z["skore"]
    if not sk or None in sk:
        return {"skóre uvedeno": "zápis neuvádí skóre"}
    if rozpis and rozpis.get("skore"):
        k["skóre = rozpis"] = None if rozpis["skore"] == f"{sk[0]}:{sk[1]}" else f"rozpis {rozpis['skore']}, zápis {sk[0]}:{sk[1]}"
    if rozpis and rozpis.get("dom"):
        k["týmy = rozpis"] = None if [rozpis["dom"], rozpis["hos"]] == [z["d"][0], z["h"][0]] else f"rozpis {rozpis['dom']}-{rozpis['hos']}"
    g = [sum(1 for x in z["goly"] if x[1] == s) for s in (0, 1)]
    if z["konec"] == "K":
        k["kontumace"] = f"kontumováno {sk[0]}:{sk[1]}" + ("" if g == sk else f", odehráno {g[0]}:{g[1]}")
        return k
    k["góly = skóre"] = None if g == sk else f"góly {g[0]}:{g[1]}, skóre {sk[0]}:{sk[1]}"
    if z["tretiny"] and all(t and None not in t for t in z["tretiny"]):
        soucet = [sum(t[s] for t in z["tretiny"]) + ((z["pr"][s] or 0) if z["pr"] else 0) + ((z["sn"][s] or 0) if z["sn"] else 0) for s in (0, 1)]
        if soucet != sk and z["konec"] in ("P", "SN") and sk[0] != sk[1]:
            # zdroj někdy neuvádí gól z prodloužení / rozhodující nájezd v hlavičce, je jen ve skóre
            sw = 0 if sk[0] > sk[1] else 1
            if soucet[sw] + 1 == sk[sw] and soucet[1 - sw] == sk[1 - sw]:
                soucet[sw] += 1
        konce = [x for x in z["goly"] if x[0] in (1200, 2400, 3600) and x[6] != "SN"]
        k["třetiny = skóre"] = None if soucet == sk else f"třetiny {soucet[0]}:{soucet[1]}" + (
            f" (gól v čase {konce[0][0] // 60}:00, konec třetiny – zdroj ho do skóre třetin nezapočítal)" if konce and len(konce) == sum(sk) - sum(soucet) else "")
    else:
        k["třetiny = skóre"] = "třetiny neuvedeny"
    for s in (0, 1):
        # rozhodující nájezd má hráč v soupisce někdy započtený (starší sezóny), jindy ne – platí obojí;
        # gól brankáře (do prázdné branky) soupiska hráčů v poli neobsahuje
        brankari = {r[0] for r in z["brankari"][s]} if len(z["brankari"]) > s else set()
        bez_sn = sum(1 for x in z["goly"] if x[1] == s and x[6] != "SN" and x[2] not in brankari)
        se_sn = sum(1 for x in z["goly"] if x[1] == s and x[2] not in brankari)
        gs = sum(r[6] or 0 for r in z["hraci"][s]) if len(z["hraci"]) > s else None
        k[f"G hráčů = zápis ({'dom' if s == 0 else 'hos'})"] = None if gs in (bez_sn, se_sn) else f"soupiska {gs}, zápis {bez_sn}"
        asist = sum(len(x[3]) for x in z["goly"] if x[1] == s)
        a = (sum(r[7] or 0 for r in z["hraci"][s]) + sum(r[5] or 0 for r in (z["brankari"][s] if len(z["brankari"]) > s else []))) if len(z["hraci"]) > s else None
        k[f"A hráčů = zápis ({'dom' if s == 0 else 'hos'})"] = None if a == asist else f"soupiska {a}, zápis {asist}"
    bez_id = sum(1 for x in z["goly"] if not x[2])
    k["střelec s ID"] = None if not bez_id else f"{bez_id} gólů bez ID střelce"
    return k


def brankar_pri_golech(z):
    """Počty inkasovaných gólů (bez nájezdu): brankář na ledě / bez brankáře / seznam chybí."""
    br = [{r[0] for r in z["brankari"][s]} if len(z["brankari"]) > s else set() for s in (0, 1)]
    c = Counter()
    for x in z["goly"]:
        if x[6] == "SN" or x[1] is None:
            continue
        if x[8] is None:
            c["neurčeno"] += 1
        elif any(i in br[1 - x[1]] for i in x[8]):
            c["v bráně"] += 1
        else:
            c["bez brankáře"] += 1
    return c


def rozhodnuti(z):
    """Brankář s výhrou a prohrou podle oficiálního pravidla (v bráně při vítězném gólu).
    Stejný postup jako na stránce zapisy.html. Vrací {"V": id|None, "P": id|None, "t": "P"|"PP", "h": [[id…], [id…]]}."""
    sk = z["skore"]
    if not sk or sk[0] == sk[1]:
        return None
    w = 0 if sk[0] > sk[1] else 1
    l = 1 - w
    poradi = sorted(enumerate(z["goly"]), key=lambda t: (t[1][0] if t[1][0] is not None else 10 ** 9, t[0]))
    vitez = [g for _, g in poradi if g[1] == w]
    gwg = vitez[sk[l]] if len(vitez) > sk[l] else None
    na_lede = set()
    for g in z["goly"]:
        for seznam in (g[7], g[8]):
            na_lede.update(seznam or [])
    hral = [[r[0] for r in z["brankari"][s] if not r[7] and ((r[2] or 0) > 0 or r[0] in na_lede)]
            if len(z["brankari"]) > s else [] for s in (0, 1)]

    def kdo(strana, seznam):
        if len(hral[strana]) == 1:
            return hral[strana][0]
        if z["konec"] == "SN" or gwg is None or seznam is None:
            return None
        ids = {r[0] for r in z["brankari"][strana]}
        c = [i for i in seznam if i in ids]
        return c[0] if len(c) == 1 else None

    return {"V": kdo(w, gwg[7] if gwg else None), "P": kdo(l, gwg[8] if gwg else None),
            "t": "P" if z["konec"] == "" else "PP", "h": hral}


def main():
    soubory = sorted(RAW_DIR.glob("zapisy_*.json.gz"))
    if not soubory:
        print("Žádné soubory ve scripts/zapisy_raw/")
        return
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hraci_f = OUT_DIR / "hraci.json"
    hraci_jmena = {int(k): v for k, v in json.loads(hraci_f.read_text("utf-8")).items()} if hraci_f.exists() else {}
    prehled, problemy, videno, rozh = [], defaultdict(list), {}, {}
    for f in soubory:
        raw = json.loads(gzip.open(f, "rt", encoding="utf-8").read())
        sez = raw["sezona"]
        zapasy, stat = [], Counter()
        stat["v rozpisu"] = raw.get("pocet", 0)
        stat["neodehráno"] = len(raw.get("neodehrane") or [])
        for zaznam in raw["zapasy"]:
            zid = zaznam["id"]
            if zid in videno:
                problemy[sez].append((zid, f"ID už je v sezóně {videno[zid]}"))
                continue
            videno[zid] = sez
            if zaznam.get("chyba"):
                stat["chyba stažení"] += 1
                problemy[sez].append((zid, f"stažení: {zaznam['chyba']}"))
                continue
            try:
                z, probl = prevod(zaznam, hraci_jmena)
            except Exception as e:  # rozbor jedné stránky nesmí shodit celý import
                stat["chyba rozboru"] += 1
                problemy[sez].append((zid, f"rozbor: {type(e).__name__}: {e}"))
                continue
            if z is None:
                stat["chyba rozboru"] += 1
                problemy[sez].append((zid, "; ".join(probl)))
                continue
            for t in probl:
                problemy[sez].append((zid, t))
            try:
                k = kontroly(z, zaznam.get("rozpis"))
            except Exception as e:  # kontrola jednoho zápasu nesmí shodit celý import
                k = {"kontrola proběhla": f"{type(e).__name__}: {e}"}
            z["kontrola"] = sorted(n for n, v in k.items() if v)  # názvy nesedících kontrol
            for n, v in k.items():
                stat[f"ok:{n}"] += v is None
                stat[f"n:{n}"] += 1
                if v:
                    problemy[sez].append((zid, f"{n}: {v}"))
            b = brankar_pri_golech(z)
            for n, v in b.items():
                stat[f"br:{n}"] += v
            stat["zápasů"] += 1
            stat["rozšířené"] += z["rozsirene"]
            stat["gólů"] += sum(1 for x in z["goly"] if x[6] != "SN")
            stat["góly s hráči na ledě"] += sum(1 for x in z["goly"] if x[6] != "SN" and x[7] is not None and x[8] is not None)
            stat[f"faze:{z['faze']}"] += 1
            r = rozhodnuti(z)
            if r and (r["V"] or r["P"]) and z["dt"]:
                rozh[f"{z['dt']}|{z['d'][0]}|{z['h'][0]}"] = r
            zapasy.append(z)
        zapasy.sort(key=lambda z: (z["dt"] or "", z["cas"] or "", z["id"]))
        (OUT_DIR / f"{sez}.json").write_text(json.dumps({"sezona": sez, "zapasy": zapasy}, ensure_ascii=False, separators=(",", ":")), "utf-8")
        prehled.append((sez, stat))
        print(f"{sez}/{sez + 1}: {stat['zápasů']} zápasů, problémů {len(problemy[sez])}")

    (OUT_DIR / "rozhodnuti.json").write_text(json.dumps(rozh, ensure_ascii=False, separators=(",", ":")), "utf-8")
    hraci_f.write_text(json.dumps({str(k): v for k, v in sorted(hraci_jmena.items())}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    ted = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    (OUT_DIR / "index.json").write_text(json.dumps({"vygenerovano": ted, "sezony": [
        {"sezona": s, "zapasu": st["zápasů"], "rozsirene": st["rozšířené"]} for s, st in sorted(prehled)]}, ensure_ascii=False), "utf-8")
    zapis_kontrolu(prehled, problemy, ted)


def pct(a, b):
    return "–" if not b else f"{100 * a / b:.0f} %" if a != b else "100 %"


def zapis_kontrolu(prehled, problemy, ted):
    r = [f"# Kontrola zápisů\n", f"Vygenerováno {ted[:16].replace('T', ' ')} UTC.\n",
         "Sezóna = rok začátku. „Brankář při gólu“: podle seznamu hráčů na ledě u inkasovaného gólu "
         "(bez rozhodujícího nájezdu). „Bez brankáře“ = na ledě nebyl žádný brankář soupisky (prázdná branka), "
         "„neurčeno“ = zdroj seznam neuvádí.\n",
         "## Přehled\n",
         "| Sezóna | V rozpisu | Neodehráno | Zápasů | Chyby | Góly = skóre | Třetiny = skóre | G = zápis | A = zápis | Na ledě | Brankář v bráně | Bez brankáře | Neurčeno | TOI apod. |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s, st in sorted(prehled, reverse=True):
        n = st["zápasů"]
        g_ok = min(st["ok:G hráčů = zápis (dom)"], st["ok:G hráčů = zápis (hos)"])
        a_ok = min(st["ok:A hráčů = zápis (dom)"], st["ok:A hráčů = zápis (hos)"])
        r.append(f"| {s}/{str(s + 1)[2:]} | {st['v rozpisu']} | {st['neodehráno']} | {n} | {st['chyba stažení'] + st['chyba rozboru']} | "
                 f"{pct(st['ok:góly = skóre'], n)} | {pct(st['ok:třetiny = skóre'], n)} | {pct(g_ok, n)} | {pct(a_ok, n)} | "
                 f"{pct(st['góly s hráči na ledě'], st['gólů'])} | {st['br:v bráně']} | {st['br:bez brankáře']} | {st['br:neurčeno']} | "
                 f"{pct(st['rozšířené'], n)} |")
    r.append("\n## Fáze soutěže podle sezón\n")
    r.append("| Sezóna | ZC | PO | OU | BAR | CUP | ? |\n|---|---|---|---|---|---|---|")
    for s, st in sorted(prehled, reverse=True):
        r.append(f"| {s}/{str(s + 1)[2:]} | " + " | ".join(str(st[f'faze:{f}']) for f in ("ZC", "PO", "OU", "BAR", "CUP", "?")) + " |")
    r.append("\n## Zápasy, které nesedí\n")
    if not any(problemy.values()):
        r.append("Žádné.")
    for s in sorted(problemy, reverse=True):
        if not problemy[s]:
            continue
        r.append(f"\n### {s}/{str(s + 1)[2:]} ({len(problemy[s])})\n")
        for zid, t in problemy[s]:
            r.append(f"- [{zid}]({ODKAZ.format(zid)}) {t}")
    (OUT_DIR / "kontrola.md").write_text("\n".join(r) + "\n", "utf-8")


if __name__ == "__main__":
    main()
