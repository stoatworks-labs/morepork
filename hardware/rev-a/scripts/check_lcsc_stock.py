#!/usr/bin/env python3
"""Resolve every LCSC part in a fab BOM against JLCPCB's live parts library.

    python3 -I hardware/rev-a/scripts/check_lcsc_stock.py hardware/rev-a/fab/morepork-rev-a-jlc-bom.csv [boards]

Answers, per line: does the code still exist, is the MPN still the one we
specified (parts.csv), is there stock for `boards` boards (default 5), and is
it a JLCPCB basic or extended part.

The stock is JLCPCB's own assembly stock, which is what an assembled order is
built from. It is not LCSC's: on 2026-10-24 C25804 (10k, a basic part) showed
0 at LCSC and 36 million at JLCPCB. It asks JLCPCB every run and caches nothing.

Copied from nanODE's (another Stoatworks board).
Changed here: JLC's BOM has no quantity column, so a line's quantity is its
designator count; the MPN to compare comes from parts.csv beside the BOM's
board; and the exit status is 1 when a line can't build `boards` boards.
"""
import csv, json, os, sys, time, urllib.request

PARTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parts.csv")
API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def query(q):
    body = json.dumps({"keyword": q, "currentPage": 1, "pageSize": 10}).encode()
    req = urllib.request.Request(API, data=body, headers={
        "User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r).get("data") or {}
                rows = (data.get("componentPageInfo") or {}).get("list") or []
                time.sleep(0.6)
                # the shape the rest of this script was written against
                return [{"lcsc": int(c["componentCode"][1:]), "mfr": c.get("componentModelEn"),
                         "stock": c.get("stockCount") or 0,
                         "is_basic": c.get("componentLibraryType") == "base"}
                        for c in rows if (c.get("componentCode") or "").startswith("C")]
        except Exception as e:
            if attempt == 2:
                return {"error": str(e)}
            time.sleep(2)


def pick(row, *names):
    for n in names:
        for k, v in row.items():
            if k and k.strip().lower() == n.lower() and (v or "").strip():
                return v.strip()
    return ""


def norm(s):
    return "".join(c for c in (s or "").upper() if c.isalnum())


def check(path, label):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    with open(PARTS, newline="", encoding="utf-8") as f:
        mpns = {r["LCSC"]: r["MPN"] for r in csv.DictReader(l for l in f if not l.startswith("#")) if r["LCSC"]}
    out = []
    for r in rows:
        code = pick(r, "LCSC Part #", "LCSC")
        mpn = pick(r, "Manufacturer Part Number", "MPN") or mpns.get(code, "")
        refs = pick(r, "Designator", "References", "Reference Designators")
        qty = pick(r, "Quantity", "Qty") or str(len([x for x in refs.split(",") if x.strip()]) or "?")
        if not code:
            out.append(dict(refs=refs, qty=qty, code="", mpn=mpn, status="NO LCSC CODE"))
            continue
        res = query(code)
        if isinstance(res, dict):
            out.append(dict(refs=refs, qty=qty, code=code, mpn=mpn, status=f"API ERROR {res['error']}"))
            continue
        hit = next((c for c in res if f"C{c['lcsc']}" == code.upper()), None)
        if not hit:
            out.append(dict(refs=refs, qty=qty, code=code, mpn=mpn, status="NOT FOUND"))
            continue
        stock = hit.get("stock") or 0
        basic = hit.get("is_basic")
        api_mpn = hit.get("mfr") or ""
        need = int(qty) if qty.isdigit() else 0
        flags = []
        if stock == 0:
            flags.append("ZERO STOCK")
        elif need and stock < need * 10:
            flags.append(f"LOW STOCK ({stock})")
        if mpn and api_mpn and norm(mpn) != norm(api_mpn):
            flags.append(f"MPN MISMATCH: BOM says {mpn}, LCSC says {api_mpn}")
        out.append(dict(refs=refs, qty=qty, code=code, mpn=mpn, api_mpn=api_mpn,
                        stock=stock, basic=basic, status="; ".join(flags) or "OK"))
    return out


if __name__ == "__main__":
    boards = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5
    if len(sys.argv) < 2:
        sys.exit("usage: check_lcsc_stock.py <bom.csv> [bom.csv ...]\n"
                 "  Resolves every LCSC part against JLCPCB's live parts library and\n"
                 "  reports stock, basic/extended, MPN drift, and how many boards\n"
                 "  the tightest line can currently build.")
    short = False
    for path in [a for a in sys.argv[1:] if not a.isdigit()]:
        print(f"\n{'='*104}\n{path}\n{'='*104}")
        rows = check(path, path)
        print(f"  {'refs':30s} {'lcsc':10s} {'qty':>4s} {'stock':>10s} {'type':9s} note")
        cap = []
        for r in rows:
            if r["status"] == "NO LCSC CODE":
                print(f"  {r['refs'][:29]:30s} {'-':10s} {r['qty']:>4s} {'-':>10s} {'-':9s} "
                      f"not an LCSC part ({r['mpn'] or 'no MPN'})")
                continue
            if "NOT FOUND" in r["status"] or "API ERROR" in r["status"]:
                print(f"  {r['refs'][:29]:30s} {r['code']:10s} {r['qty']:>4s} {'-':>10s} {'-':9s} {r['status']}")
                continue
            q = int(r["qty"]) if r["qty"].isdigit() else 1
            st = r.get("stock", 0)
            cap.append((st // max(q, 1), r["refs"]))
            note = "" if r["status"] == "OK" else r["status"]
            print(f"  {r['refs'][:29]:30s} {r['code']:10s} {r['qty']:>4s} {st:>10,d} "
                  f"{'basic' if r.get('basic') else 'extended':9s} {note}")
        if cap:
            cap.sort()
            print(f"\n  Tightest line: {cap[0][1].strip()} -> current JLCPCB stock builds "
                  f"{cap[0][0]:,} board(s)")
            short |= cap[0][0] < boards
        short |= any(r["status"] == "NOT FOUND" or r["status"].startswith("API ERROR") for r in rows)
    sys.exit(1 if short else 0)
