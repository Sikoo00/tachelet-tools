"""קריאת קובץ במבנה אחיד (BKMVDATA.TXT, גרסה 1.31) - חשבונות ותנועות יומן."""
import io, os, zipfile
ENC = "iso-8859-8"

def _fields(spec):
    out, pos = [], 0
    for name, ln in spec:
        out.append((name, pos, pos + ln)); pos += ln
    return out

B110 = _fields([("code",4),("rec",9),("vat",9),("acc",15),("name",50),("tb_code",15),("tb_desc",30),
    ("street",50),("house",10),("city",30),("zip",8),("country",30),("country_code",2),("parent",15),
    ("open",15),("debit",15),("credit",15),("class_code",4),("supp_vat",9),("branch",7),("open_fx",15),("cur",3)])
B100 = _fields([("code",4),("rec",9),("vat",9),("tx",10),("line",5),("batch",8),("tx_type",15),("ref",20),
    ("ref_type",3),("ref2",20),("ref2_type",3),("details",50),("date",8),("value_date",8),("acc",15),
    ("counter",15),("dc",1),("cur",3),("amount",15),("fx_amount",15),("qty",12),("match1",10),("match2",10),
    ("branch",7),("entry_date",8),("operator",9)])

def _num(s):
    s = s.strip()
    if not s: return 0.0
    sign = -1 if s.startswith("-") else 1
    s = s.lstrip("+-")
    return sign * int(s) / 100 if s.isdigit() else 0.0

def _parse(line, spec):
    t = line.decode(ENC, "replace")
    return {n: t[a:b].strip() for n, a, b in spec}

def read_bkmv(path):
    """path: BKMVDATA.TXT או קובץ ZIP שמכיל אותו. מחזיר (accounts, entries)."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        name = next(n for n in z.namelist() if n.replace("\\", "/").upper().endswith("BKMVDATA.TXT"))
        data = z.read(name)
    else:
        data = open(path, "rb").read()
    accounts, entries = {}, []
    for line in data.split(b"\r\n"):
        if line[:4] == b"B110":
            r = _parse(line, B110)
            for k in ("open", "debit", "credit", "open_fx"): r[k] = _num(r[k])
            accounts[r["acc"]] = r
        elif line[:4] == b"B100":
            r = _parse(line, B100)
            r["amount"] = _num(r["amount"]); r["fx_amount"] = _num(r["fx_amount"])
            r["signed"] = r["amount"] if r["dc"] == "1" else -r["amount"]
            entries.append(r)
    return accounts, entries

def trial_balance(accounts, entries, year=None):
    """מאזן בוחן: יתרת פתיחה + תנועות (חובה חיובי, זכות שלילי)."""
    tb = {}
    for k, a in accounts.items():
        tb[k] = {"acc": k, "name": a["name"], "tb_code": a["tb_code"], "tb_desc": a["tb_desc"],
                 "parent": a["parent"], "open": a["open"], "debit": 0.0, "credit": 0.0}
    for e in entries:
        if year and not e["date"].startswith(str(year)): continue
        row = tb.setdefault(e["acc"], {"acc": e["acc"], "name": "(לא מוגדר)", "tb_code": "", "tb_desc": "",
                                        "parent": "", "open": 0.0, "debit": 0.0, "credit": 0.0})
        if e["dc"] == "1": row["debit"] += e["amount"]
        else: row["credit"] += e["amount"]
    for r in tb.values():
        r["close"] = round(r["open"] + r["debit"] - r["credit"], 2)
    return [r for r in sorted(tb.values(), key=lambda r: (r["tb_code"], r["acc"]))
            if r["open"] or r["debit"] or r["credit"]]
