#!/usr/bin/env python3
"""Rozbor stránky zápasu z hokej.cz (/zapas/<id>) do slovníku.

Čte jen to, co na stránce je. Co chybí, zůstane None (neurčeno), nic se nedopočítává.
Použití jako modul: parse(html, id) -> dict
"""
import re
from bs4 import BeautifulSoup

RE_HRAC = re.compile(r"/hrac/([^/]+)/(\d+)")
RE_KLUB = re.compile(r"/klub/([^/]+)/(\d+)")
RE_CAS = re.compile(r"^(\d{1,3}):(\d{2})$")


def _t(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def _sec(s):
    """'57:51' -> 3471 s; prázdné -> None."""
    m = RE_CAS.match((s or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _int(s):
    s = (s or "").strip()
    return int(s) if re.fullmatch(r"-?\d+", s) else None


def _hrac(a):
    """<a href="/hrac/slug/id">Jméno PŘÍJMENÍ (n)</a> -> {'id', 'slug', 'jm'}"""
    if a is None:
        return None
    m = RE_HRAC.search(a.get("href", ""))
    jm = a.find(string=True, recursive=False) or a.get_text()
    return {"id": int(m.group(2)) if m else None, "slug": m.group(1) if m else None,
            "jm": re.sub(r"\s+", " ", str(jm)).strip()}


def _poradi(a):
    """číslo v závorce za jménem (pořadí gólu/asistence hráče v sezóně)"""
    sp = a.find("span")
    m = re.search(r"\((\d+)\)", sp.get_text()) if sp else None
    return int(m.group(1)) if m else None


def _par(s):
    """'4:3' -> [4, 3]"""
    m = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*", s or "")
    return [int(m.group(1)), int(m.group(2))] if m else None


def hlavicka(soup):
    z = {}
    m = soup.select_one(".container.match") or soup.select_one(".match")
    if not m:
        return None
    li = [_t(x) for x in m.select(".heading li")]
    z["heading"] = li
    z["soutez"] = li[0] if li else None
    z["datum"] = z["cas"] = None
    for x in li[1:]:
        dm = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}:\d{2}))?", x)
        if dm:
            z["datum"] = f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dm.group(1)):02d}"
            z["cas"] = dm.group(4)
    z["kolo"] = next((x for x in li[2:] if not re.match(r"\d{1,2}\.\d{1,2}\.\d{4}", x) and not x.startswith("stav série")), None)
    z["serie"] = next((x.replace("stav série", "").strip() for x in li if x.startswith("stav série")), None)
    for strana, sel in (("dom", ".team-home"), ("hos", ".team-visiting")):
        t = m.select_one(sel)
        a = t.select_one("a") if t else None
        km = RE_KLUB.search(a.get("href", "")) if a else None
        z[strana] = {"nazev": _t(t.select_one(".long")) if t else None,
                     "kratce": _t(t.select_one(".medium")) if t else None,
                     "kod": _t(t.select_one(".short")) if t else None,
                     "klub_id": int(km.group(2)) if km else None,
                     "klub_slug": km.group(1) if km else None}
    sc = m.select_one(".score")
    z["skore"] = [_int(_t(sc.select_one(".home"))), _int(_t(sc.select_one(".visiting")))] if sc else None
    dv = sc.find("div", recursive=False) if sc else None
    sp = [_t(x) for x in dv.find_all("span", recursive=False)] if dv else []
    z["stav"] = sp[0] if sp else None
    z["tretiny_text"] = sp[1] if len(sp) > 1 else None
    tr = []
    if z["tretiny_text"]:
        for cast in re.split(r"\s*-\s*", z["tretiny_text"]):
            tr.append([_par(x) for x in cast.split(",")])
    z["tretiny"] = tr[0] if tr else None
    z["tretiny_navic"] = tr[1:] if len(tr) > 1 else []
    return z


def zapis(art):
    """Góly a tresty po třetinách."""
    goly, tresty, useky = [], [], []
    usek = None
    for el in art.find_all(["h3", "table"]):
        if el.find_parent(class_="row-soupisky"):
            break
        if el.name == "h3":
            usek = _t(el)
            useky.append(usek)
            continue
        hl = [_t(th) for th in el.select("thead th")]
        rows = el.select("tbody > tr")
        if "branky" in hl:
            posl = None
            for tr in rows:
                td = tr.find_all("td", recursive=False)
                if "row-plus-minus" in (tr.get("class") or []):
                    if posl is not None:
                        znam = "plus" if tr.select_one(".fa-plus") else "minus" if tr.select_one(".fa-minus") else "?"
                        posl[znam] = [_hrac(a) for a in tr.select("a[href*='/hrac/']")]
                    continue
                if len(td) < 5:
                    continue  # „Nebyla vstřelena žádná branka“
                a_g = td[2].select_one("a[href*='/hrac/']")
                znacky = [{"zkr": _t(x), "popis": x.get("data-content")} for x in td[2].select(".hasqtip")]
                posl = {"usek": usek, "cas": _t(td[0]), "cas_s": _sec(_t(td[0])), "tym": _t(td[1]),
                        "strelec": _hrac(a_g), "strelec_n": _poradi(a_g) if a_g else None,
                        "strelec_text": _t(td[2]) if not a_g else None,
                        "asistence": [dict(_hrac(a), n=_poradi(a)) for a in td[3].select("a[href*='/hrac/']")],
                        "asistence_text": _t(td[3]), "typ": _t(td[4]), "znacky": znacky}
                goly.append(posl)
        elif "vyloučení" in hl:
            for tr in rows:
                td = tr.find_all("td", recursive=False)
                if len(td) < 4:
                    continue
                a = td[2].select_one("a[href*='/hrac/']")
                txt = _t(td[3])
                mm = re.match(r"(\d+)\s*min\.?\s*(.*)", txt)
                tresty.append({"usek": usek, "cas": _t(td[0]), "cas_s": _sec(_t(td[0])), "tym": _t(td[1]),
                               "hrac": _hrac(a), "hrac_text": _t(td[2]) if not a else None,
                               "min": int(mm.group(1)) if mm else None, "duvod": mm.group(2) if mm else txt})
    return goly, tresty, useky


def soupisky(art):
    out = []
    rs = art.select_one(".row-soupisky")
    if not rs:
        return out
    for blok in rs.find_all("div", class_=re.compile(r"col-soupisky")):
        tym = {"nazev": _t(blok.find("h3")), "hraci": [], "brankari": [], "sloupce": [], "sloupce_b": []}
        for tab in blok.find_all("table"):
            hl = [_t(th) for th in tab.select("thead th")]
            brank = "ČAS" in hl and "Z" in hl
            (tym.__setitem__("sloupce_b", hl) if brank else tym.__setitem__("sloupce", hl))
            for tr in tab.select("tbody > tr"):
                td = tr.find_all("td", recursive=False)
                if len(td) < 3:
                    continue
                a = td[2].select_one("a[href*='/hrac/']")
                r = {"c": _t(td[0]), "poz": _t(td[1]), **(_hrac(a) or {"id": None, "slug": None, "jm": _t(td[2])}),
                     "nenastoupil": bool(td[2].find("del")), "hodnoty": [_t(x) for x in td[3:]]}
                (tym["brankari"] if brank else tym["hraci"]).append(r)
        out.append(tym)
    return out


def statistika(art):
    z = {}
    box = art.select_one(".col-additional-info")
    if not box:
        return z
    v = box.select_one(".box-count-visitors")
    z["divaci"] = _int(_t(v)) if v else None
    st = box.select_one(".box-heading-stadium")
    z["stadion"] = _t(st) or None if st else None
    k = box.select_one(".box-count-stadium")
    z["kapacita"] = _int(_t(k)) if k else None
    radky = {}
    for tr in box.select("table tr"):
        td = tr.find_all("td")
        if len(td) >= 2:
            klic = _t(td[0]).rstrip(":")
            ref = td[1].select(".referee")
            radky[klic] = [_t(x) for x in ref] if ref else _t(td[1])
    # „Stav statistik“ bývá mimo <tr>
    tds = box.select("table > td")
    for i in range(0, len(tds) - 1, 2):
        radky[_t(tds[i]).rstrip(":")] = _t(tds[i + 1])
    z["radky"] = radky
    z["nejlepsi"] = [_hrac(a) for a in box.select(".box-bestplayer a[href*='/hrac/']")]
    z["dalsi_zapasy_kola"] = []
    for d in box.select(".box-same-round .box-data"):
        a = d.select_one("a[href*='/zapas/']")
        mid = re.search(r"/zapas/(\d+)", a.get("href", "")) if a else None
        z["dalsi_zapasy_kola"].append({"datum": _t(d.select_one(".box-data__head")), "par": _t(d.select_one(".box-data__body")),
                                       "id": int(mid.group(1)) if mid else None, "vysledek": _t(a) if a else None})
    return z


def parse(html, zid=None):
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "svg", "noscript"]):
        t.decompose()
    art = soup.select_one(".article--match")
    z = {"id": zid, "hlavicka": hlavicka(soup), "ma_zapis": art is not None}
    if art is None:
        return z
    z["goly"], z["tresty"], z["useky"] = zapis(art)
    z["soupisky"] = soupisky(art)
    z["statistika"] = statistika(art)
    return z
