"""סעיפי הדוח, מיפוי אוטומטי, חישוב הדוחות ובדיקות ביקורת."""
import re

# (מפתח, כותרת, צד, קבוצה) - צד: A=נכס (יתרת חובה חיובית), L=התחייבות/הון, R=הכנסה, E=הוצאה
LINES = [
    ("cash", "מזומנים ושווי מזומנים", "A", "רכוש שוטף"),
    ("deposits", "פקדונות", "A", "רכוש שוטף"),
    ("investments", "השקעות", "A", "רכוש שוטף"),
    ("customers", "לקוחות", "A", "רכוש שוטף"),
    ("other_rec", "חייבים ויתרות חובה", "A", "רכוש שוטף"),
    ("inventory", "מלאי", "A", "רכוש שוטף"),
    ("fixed", "רכוש קבוע, נטו", "A", "רכוש קבוע"),
    ("bank_credit", "אשראי מתאגידים בנקאיים", "L", "התחייבויות שוטפות"),
    ("checks", "המחאות לפירעון", "L", "התחייבויות שוטפות"),
    ("suppliers", "ספקים ונותני שירותים", "L", "התחייבויות שוטפות"),
    ("other_pay", "זכאים ויתרות זכות", "L", "התחייבויות שוטפות"),
    ("lt_loans", "הלוואות לזמן ארוך", "L", "התחייבויות לא שוטפות"),
    ("owner_loans", "הלוואות בעלים", "L", "התחייבויות לא שוטפות"),
    ("share_cap", "הון מניות", "L", "הון עצמי"),
    ("retained_open", "יתרת רווח (הפסד) לתחילת השנה", "L", "הון עצמי"),
    ("revenue", "הכנסות", "R", "רווח והפסד"),
    ("cogs", "עלות המכר", "E", "רווח והפסד"),
    ("ga", "הוצאות מכירה, הנהלה וכלליות", "E", "רווח והפסד"),
    ("finance", "הוצאות מימון, נטו", "E", "רווח והפסד"),
    ("other_exp", "הוצאות (הכנסות) אחרות", "E", "רווח והפסד"),
    ("tax", "מסים על הכנסה", "E", "רווח והפסד"),
]
LINE = {k: (lbl, side, grp) for k, lbl, side, grp in LINES}
LABEL_TO_KEY = {lbl: k for k, lbl, _, _ in LINES}
NOTE_LINES = ["customers", "other_rec", "fixed", "other_pay", "revenue", "cogs", "ga", "finance", "other_exp"]

def clean_name(n):
    return re.sub(r"\s{2,}.*$", "", n).strip() or n.strip()

def _cls(a):
    try: return int(a.get("class_code") or 0)
    except ValueError: return 0

def suggest(row, acc):
    """מחזיר (מפתח סעיף, תווית פירוט) מוצעים לחשבון."""
    n = row["name"]; c = _cls(acc or {}); bal = row["close"]
    tb = row.get("tb_desc", "")
    has = lambda *w: any(x in n for x in w)
    is_bs = ("מאזן" in tb) or (c >= 7000)
    if has("ריבית", "עמלות", "עמלה", "הפרשי שער") and not has("לשלם", "לקבל", "מראש"): is_bs = False; tb = tb or "מימון"
    if not is_bs and tb:
        if "הכנס" in tb or has("הכנסות", "הכנסה"): return "revenue", clean_name(n)
        if has("ריבית", "עמלות", "עמלה", "הפרשי שער", "הצמדה", "מימון"): return "finance", clean_name(n)
        if has("מס הכנסה", "מסים על הכנסה", "הפרשה למס"): return "tax", clean_name(n)
        if "עלות" in tb or has("קניות", "קבלני משנה", "חומרי גלם"): return "cogs", clean_name(n)
        if has("הון", "רווח הון", "הפסד הון"): return "other_exp", clean_name(n)
        return "ga", clean_name(n)
    # מאזן
    if has("הון מניות"): return "share_cap", "הון מניות"
    if has("עודפים", "יתרת רווח", "יתרת הפסד", "רווח והפסד מצטבר"): return "retained_open", "עודפים"
    if has("פקדון", "פיקדון"): return "deposits", clean_name(n)
    if has("ניירות ערך", "השקעות", "תיק השקעות"): return "investments", clean_name(n)
    if has("מלאי"): return "inventory", "מלאי"
    if has("המחאות לפרעון", "המחאות לפירעון", "שיקים לפרעון"): return "checks", "המחאות לפירעון"
    if has("הלוואה", "הלוואות") and not has("בעלים", "בעל מניות", "בעלי עניין"):
        return ("lt_loans" if bal <= 0 else "other_rec"), clean_name(n)
    if has("בעלים", "בעל מניות", "בעלי מניות", "בעלי עניין", "חו\"ז בעל"):
        return ("owner_loans", "בעלי עניין") if bal <= 0 else ("other_rec", "בעלי עניין")
    if has("מע\"מ", "מעמ", "מס ערך מוסף"):
        return ("other_rec", "מס ערך מוסף") if bal > 0 else ("other_pay", "מס ערך מוסף")
    if has("מס הכנסה", "פקיד שומה", "מקדמות"):
        return ("other_rec", "מס הכנסה - מקדמות") if bal > 0 else ("other_pay", "מס הכנסה")
    if has("ביטוח לאומי", "שכר לשלם", "עובדים", "ניכויים"): return "other_pay", "שכר ונלוות לשלם"
    if has("הוצאות לשלם", "הוצ' לשלם"): return "other_pay", "הוצאות לשלם"
    if has("הכנסות מראש"): return "other_pay", "הכנסות מראש"
    if has("קופה", "בנק") or 7100 <= c < 7200 or 9100 <= c < 9200:
        return ("cash", "מזומנים") if bal >= 0 else ("bank_credit", clean_name(n))
    if has("כרטיס", "כ.א", "אשראי", "ישראכרט", "ויזה", "מקס", "אמריקן"):
        return ("other_rec", "חברות כרטיסי אשראי") if bal >= 0 else ("other_pay", "חברות כרטיסי אשראי")
    if 8000 <= c < 9000 or has("רכוש קבוע", "פחת נצבר", "ציוד", "ריהוט", "מחשבים"):
        return "fixed", clean_name(n)
    if 7300 <= c < 7400: return ("customers", "לקוחות") if bal >= 0 else ("other_pay", "מקדמות מלקוחות")
    if 7400 <= c < 7500 or 9200 <= c < 9300:
        return ("other_rec", "מקדמות לספקים") if bal > 0 else ("suppliers", "ספקים")
    if 9300 <= c < 9600: return ("other_pay", clean_name(n)) if bal <= 0 else ("other_rec", clean_name(n))
    if bal >= 0: return "other_rec", clean_name(n)
    return "other_pay", clean_name(n)

def compute(rows, adjustments, prior=None, retained_open=None):
    """rows: [{acc,name,close,line,label}] ; adjustments: [{acc,debit,credit}].
    מחזיר מילון עם סכומי סעיפים, פירוט לבאורים ורווח."""
    adj = {}
    for a in adjustments:
        adj[a["acc"]] = adj.get(a["acc"], 0) + (a.get("debit") or 0) - (a.get("credit") or 0)
    lines = {k: 0.0 for k in LINE}; detail = {k: {} for k in LINE}; unmapped = []
    seen = set()
    for r in rows:
        bal = r["close"] + adj.get(r["acc"], 0); seen.add(r["acc"])
        k = r.get("line")
        if k not in LINE:
            if abs(bal) > 0.004: unmapped.append(r)
            continue
        side = LINE[k][1]
        v = bal if side in ("A", "E") else -bal
        lines[k] += v
        lbl = r.get("label") or clean_name(r["name"])
        detail[k][lbl] = detail[k].get(lbl, 0) + v
    for acc in adj:
        if acc not in seen and abs(adj[acc]) > 0.004:
            unmapped.append({"acc": acc, "name": "חשבון בפקודה נוספת שלא קיים במאזן הבוחן", "close": adj[acc]})
    if retained_open:
        lines["retained_open"] += retained_open
    gross = lines["revenue"] - lines["cogs"]
    op = gross - lines["ga"]
    after_fin = op - lines["finance"]
    pbt = after_fin - lines["other_exp"]
    net = pbt - lines["tax"]
    retained_close = lines["retained_open"] + net
    cur_assets = sum(lines[k] for k in ("cash", "deposits", "investments", "customers", "other_rec", "inventory"))
    assets = cur_assets + lines["fixed"]
    cur_liab = sum(lines[k] for k in ("bank_credit", "checks", "suppliers", "other_pay"))
    lt_liab = lines["lt_loans"] + lines["owner_loans"]
    equity = lines["share_cap"] + retained_close
    return dict(lines=lines, detail=detail, unmapped=unmapped, gross=gross, op=op, after_fin=after_fin,
                pbt=pbt, net=net, retained_close=retained_close, cur_assets=cur_assets, assets=assets,
                cur_liab=cur_liab, lt_liab=lt_liab, equity=equity, liab_equity=cur_liab + lt_liab + equity,
                diff=round(assets - (cur_liab + lt_liab + equity), 2))

NON_DEDUCT = [("תרומות", "תרומות (זיכוי לפי סעיף 46, לא הוצאה)", 1.0),
              ("קנסות", "קנסות", 1.0), ("ארוחות", "ארוחות", 1.0), ("מתנות", "מתנות (מעל התקרה)", 1.0)]

def tax_suggestions(rows, adjustments):
    adj = {}
    for a in adjustments:
        adj[a["acc"]] = adj.get(a["acc"], 0) + (a.get("debit") or 0) - (a.get("credit") or 0)
    out = []
    for r in rows:
        if r.get("line") not in ("ga", "cogs", "other_exp", "finance"): continue
        bal = r["close"] + adj.get(r["acc"], 0)
        for w, lbl, pct in NON_DEDUCT:
            if w in r["name"] and bal > 0:
                out.append((lbl + " - " + clean_name(r["name"]), round(bal * pct, 2)))
    return out

def review_checks(rows, accounts, entries, year, res):
    """בדיקות ביקורת אוטומטיות. מחזיר [(חומרה, נושא, ממצא, המלצה)]."""
    out = []
    add = lambda sev, t, f, r: out.append((sev, t, f, r))
    fmt = lambda v: f"{v:,.0f}"
    tot = round(sum(r["close"] for r in rows), 2)
    if abs(tot) > 1: add("גבוהה", "מאזן בוחן", f"מאזן הבוחן אינו מאוזן, הפרש {fmt(tot)} ש\"ח.", "לבדוק את קובץ המבנה האחיד מול התוכנה.")
    if res["diff"]: add("גבוהה", "מאזן", f"המאזן אינו מאוזן, הפרש {fmt(res['diff'])} ש\"ח.", "לבדוק חשבונות ללא סיווג ואת יתרת הפתיחה של העודפים.")
    if res["unmapped"]:
        add("גבוהה", "סיווג", f"{len(res['unmapped'])} חשבונות עם יתרה ללא סעיף בדוח: " + ", ".join(f"{r['acc']} {clean_name(r['name'])}" for r in res["unmapped"][:8]), "להשלים סעיף בגיליון 'מאזן בוחן'.")
    if all(abs(r["open"]) < 0.01 for r in rows):
        add("גבוהה", "יתרות פתיחה", "לכל החשבונות אין יתרת פתיחה. סעיפי המאזן מציגים רק את תנועות השנה.", "לקלוט יתרות פתיחה מהשנה הקודמת (עמודת 'יתרת פתיחה') או לוודא שזו שנת הפעילות הראשונה.")
    dates = sorted(e["date"] for e in entries if e["date"].startswith(str(year)))
    if dates and dates[-1][4:6] != "12":
        add("גבוהה", "תקופה", f"התנועה האחרונה בקובץ היא מתאריך {dates[-1][6:8]}/{dates[-1][4:6]}/{dates[-1][:4]}. ייתכן שהקובץ אינו כולל את כל השנה.", "לבקש קובץ מעודכן עד סוף השנה.")
    for r in rows:
        k, b, n = r.get("line"), r["close"], clean_name(r["name"])
        a = accounts.get(r["acc"], {}); c = _cls(a)
        if (7400 <= c < 7500 or 9200 <= c < 9300) and b > 5000:
            add("בינונית", "ספקים ביתרת חובה", f"{r['acc']} {n}: יתרת חובה {fmt(b)}.", "לבדוק אם מדובר במקדמה, בחשבונית חסרה או בטעות רישום.")
        if 7300 <= c < 7400 and b < -1000:
            add("בינונית", "לקוחות ביתרת זכות", f"{r['acc']} {n}: יתרת זכות {fmt(-b)}.", "לבדוק מקדמות מלקוחות או תקבול שלא שויך.")
        if ("בנק" in n) and b < -1000:
            add("נמוכה", "בנק ביתרת זכות", f"{r['acc']} {n}: יתרת זכות {fmt(-b)} (סווג כאשראי מבנקים).", "לוודא מול אישור יתרה/דף בנק לסוף השנה. ייתכן שחסרה יתרת פתיחה.")
        if any(w in r["name"] for w in ("מע\"מ עסקאות", "מע\"מ תשומות")) and abs(b) > 100:
            add("בינונית", "מע\"מ", f"{r['acc']} {n}: יתרה {fmt(b)} - חשבון שאמור להתאפס בהעברה לחו\"ז מע\"מ.", "לבדוק את פקודות סגירת המע\"מ.")
        if any(w in r["name"] for w in ("בעלים", "בעל מניות", "בעלי עניין")) and b > 0:
            add("בינונית", "משיכות בעלים", f"{r['acc']} {n}: יתרת חובה {fmt(b)} של בעל מניות.", "לשקול זקיפת ריבית לפי סעיף 3(ט) ואת סעיף 3(ט1) לפקודה.")
    lines = res["lines"]; exp = lines["ga"] + lines["cogs"]
    if exp > 0:
        for lbl, v in res["detail"]["ga"].items():
            if v > 0.4 * exp and v > 20000:
                add("בינונית", "ריכוז הוצאה", f"ההוצאה '{lbl}' היא {v/exp:.0%} מכלל ההוצאות ({fmt(v)} ש\"ח).", "לעבור על הכרטסת ולוודא שההוצאה שייכת לעסק ולשנה.")
    if lines["revenue"] > 0 and lines["customers"] > 0.5 * lines["revenue"]:
        add("בינונית", "לקוחות", f"יתרת הלקוחות ({fmt(lines['customers'])}) היא {lines['customers']/lines['revenue']:.0%} מההכנסות.", "לבדוק גבייה לאחר תאריך המאזן וצורך בהפרשה לחובות מסופקים.")
    # התאמת מע"מ: עסקאות מול הכנסות חייבות
    vat_out = sum(e["amount"] for e in entries if e["dc"] == "2"
                  for _ in [0] if e["date"].startswith(str(year)) and "עסקאות" in accounts.get(e["acc"], {}).get("name", "") and "מע" in accounts.get(e["acc"], {}).get("name", ""))
    taxable = sum(-r["close"] for r in rows if r.get("line") == "revenue" and "פטור" not in r["name"])
    if taxable > 0 and vat_out:
        implied = vat_out / taxable
        if not (0.16 <= implied <= 0.19):
            add("בינונית", "התאמת הכנסות למע\"מ", f"מע\"מ עסקאות {fmt(vat_out)} מול הכנסות חייבות {fmt(taxable)} = {implied:.1%}.", "להתאים את ההכנסות לדיווחי המע\"מ (שיעור 18%) ולבדוק הכנסות פטורות ותיקונים.")
    if res["net"] < 0 and lines["tax"] > 0:
        add("נמוכה", "מס", "נרשמה הוצאת מס למרות הפסד בדוח.", "לבדוק את דוח ההתאמה ואת ההפסדים המועברים.")
    return out
