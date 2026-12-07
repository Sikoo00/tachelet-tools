"""בניית חוברת ניירות עבודה מקובץ אחיד, וקריאתה חזרה."""
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment
from model import LINES, LINE, LABEL_TO_KEY, suggest, compute, review_checks, tax_suggestions, clean_name

F = "Arial"
BLUE = Font(name=F, color="0000FF"); BLACK = Font(name=F); BOLD = Font(name=F, bold=True)
GREEN = Font(name=F, color="008000"); HEAD = Font(name=F, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F3B6E"); YEL = PatternFill("solid", fgColor="FFF2CC")
NUM = '#,##0;(#,##0);"-"'
thin = Side(style="thin", color="BBBBBB")

def _sheet(wb, title, widths):
    ws = wb.create_sheet(title); ws.sheet_view.rightToLeft = True
    for col, w in widths.items(): ws.column_dimensions[col].width = w
    return ws

def _head(ws, row, vals):
    for i, v in enumerate(vals, 1):
        c = ws.cell(row, i, v); c.font = HEAD; c.fill = HFILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

def build(tb, accounts, entries, info, out_path):
    year = info["year"]
    wb = Workbook(); wb.remove(wb.active)
    labels = [lbl for _, lbl, _, _ in LINES]

    # --- הוראות
    ws = _sheet(wb, "הוראות", {"A": 110})
    for i, t in enumerate([
        "ניירות עבודה לדוח כספי - נוצר אוטומטית מקובץ במבנה אחיד",
        "תאים בצהוב ובכחול הם תאי הזנה. כל השאר מחושב בנוסחאות.",
        "1. 'פרטים' - פרטי החברה, תאריכים, יתרת עודפים לתחילת השנה ושיעור המס.",
        "2. 'מאזן בוחן' - בעמודה 'סעיף בדוח' הסיווג מוצע אוטומטית; אפשר לשנות מהרשימה. 'פירוט בבאור' קובע איך החשבון יופיע בבאורים.",
        "   אם בקובץ אין יתרות פתיחה, להזין אותן בעמודה 'יתרת פתיחה' (חובה בפלוס, זכות במינוס).",
        "3. 'פקודות נוספות' - פקודות התאמה (פחת, הוצאות לשלם, הפרשה למס וכו'). הן נכנסות אוטומטית למאזן הבוחן המתואם.",
        "4. 'דוחות' ו'באורים' - מאזן ורווח והפסד. עמודת השנה הקודמת היא הזנה ידנית (מתוך הדוח המבוקר הקודם).",
        "5. 'דוח התאמה למס' - תוספות מוצעות; לעדכן לפי הצורך.",
        "6. 'בדיקות ביקורת' - ממצאים שהופקו בזמן יצירת החוברת. אחרי שינויים, להריץ שוב את הפקת הדוח.",
        "7. בסיום - להפיק דוח כספי בוורד מהחוברת הזו.",
    ], 1):
        ws.cell(i, 1, t).font = BOLD if i == 1 else BLACK

    # --- פרטים
    ws = _sheet(wb, "פרטים", {"A": 34, "B": 40})
    fields = [("שם החברה", info.get("company", "")), ("ח.פ.", info.get("company_id", "")),
              ("שנת הדוח", year), ("תאריך המאזן", f"31.12.{year}"),
              ("עיסוק החברה", info.get("activity", "")), ("תאריך הקמה", info.get("founded", "")),
              ("עיר לחתימה", info.get("city", "תקוע")), ("תאריך חתימה", info.get("sign_date", "")),
              ("רואה החשבון", info.get("auditor", "וייסנר משה")), ("מנהל החברה (חתימה על המאזן)", info.get("manager", "")),
              ("שנה קודמת להשוואה", year - 1),
              ("עודפים (הפסד) לתחילת השנה - בנוסף לחשבונות במאזן הבוחן", info.get("retained_open", 0)),
              ("שיעור מס חברות", info.get("tax_rate", 0.23)),
              ("הפסד מועבר משנים קודמות", info.get("loss_cf", 0)),
              ("שנה ראשונה לפעילות (כן/לא)", info.get("first_year", "לא"))]
    for i, (k, v) in enumerate(fields, 1):
        ws.cell(i, 1, k).font = BOLD; c = ws.cell(i, 2, v); c.font = BLUE; c.fill = YEL
    ws["B12"].number_format = NUM; ws["B13"].number_format = "0%"; ws["B14"].number_format = NUM

    # --- מאזן בוחן
    ws = _sheet(wb, "מאזן בוחן", {"A": 10, "B": 34, "C": 9, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14, "J": 30, "K": 30})
    _head(ws, 1, ["חשבון", "שם החשבון", "קוד מיון", "יתרת פתיחה", "חובה", "זכות", "יתרה", "פקודות נוספות", "יתרה מתואמת", "סעיף בדוח", "פירוט בבאור"])
    ws.freeze_panes = "C2"
    dv = DataValidation(type="list", formula1="=רשימות!$A$1:$A$%d" % len(labels), allow_blank=True)
    ws.add_data_validation(dv)
    n = len(tb)
    for i, r in enumerate(tb, 2):
        k, lbl = suggest(r, accounts.get(r["acc"]))
        r["line"], r["label"] = k, lbl
        ws.cell(i, 1, r["acc"]); ws.cell(i, 2, clean_name(r["name"])); ws.cell(i, 3, accounts.get(r["acc"], {}).get("class_code", ""))
        for col, v in ((4, r["open"]), (5, r["debit"]), (6, r["credit"])):
            c = ws.cell(i, col, round(v, 2)); c.number_format = NUM
        ws.cell(i, 4).font = BLUE
        ws.cell(i, 7, f"=D{i}+E{i}-F{i}").number_format = NUM
        ws.cell(i, 8, f"=SUMIF('פקודות נוספות'!$B:$B,A{i},'פקודות נוספות'!$D:$D)-SUMIF('פקודות נוספות'!$B:$B,A{i},'פקודות נוספות'!$E:$E)").number_format = NUM
        ws.cell(i, 9, f"=G{i}+H{i}").number_format = NUM
        c = ws.cell(i, 10, LINE[k][0]); c.font = BLUE; c.fill = YEL; dv.add(c)
        c = ws.cell(i, 11, lbl); c.font = BLUE; c.fill = YEL
    t = n + 2
    ws.cell(t, 2, "סה\"כ (צריך להיות אפס)").font = BOLD
    for col in "DEFGHI":
        c = ws[f"{col}{t}"]; c.value = f"=SUM({col}2:{col}{n+1})"; c.number_format = NUM; c.font = BOLD
    TBR = f"$2:${n+1}"
    rng = lambda col: f"'מאזן בוחן'!${col}$2:${col}${n+1}"

    # --- רשימות (לרשימה הנפתחת)
    wl = wb.create_sheet("רשימות")
    for i, l in enumerate(labels, 1): wl.cell(i, 1, l)
    wl.sheet_state = "hidden"

    # --- פקודות נוספות
    ws = _sheet(wb, "פקודות נוספות", {"A": 10, "B": 12, "C": 30, "D": 14, "E": 14, "F": 50})
    _head(ws, 1, ["פקודה", "חשבון", "שם החשבון", "חובה", "זכות", "הסבר"])
    for i in range(2, 62):
        for col in "ABDEF":
            ws[f"{col}{i}"].font = BLUE; ws[f"{col}{i}"].fill = YEL
        ws[f"C{i}"] = f'=IF(B{i}="","",IFERROR(INDEX({rng("B")},MATCH(B{i},{rng("A")},0)),"חשבון לא קיים"))'
        ws[f"D{i}"].number_format = NUM; ws[f"E{i}"].number_format = NUM
    ws["C63"] = "סה\"כ"; ws["C63"].font = BOLD
    ws["D63"] = "=SUM(D2:D62)"; ws["E63"] = "=SUM(E2:E62)"
    ws["C64"] = "הפרש (צריך להיות אפס)"; ws["D64"] = "=D63-E63"
    for c in ("D63", "E63", "D64"): ws[c].number_format = NUM; ws[c].font = BOLD
    ws["F2"].comment = Comment("דוגמה: פקודה 1 - חשבון הוצאות פחת בחובה, פחת נצבר בזכות. חשבון חדש יש להוסיף קודם בגיליון 'מאזן בוחן'.", "מערכת")

    # --- דוחות
    ws = _sheet(wb, "דוחות", {"A": 40, "B": 16, "C": 16, "D": 4})
    ws["A1"] = "=פרטים!B1"; ws["A1"].font = Font(name=F, bold=True, size=14)
    _head(ws, 3, ["סעיף", "=\"31.12.\"&פרטים!B3", "=\"31.12.\"&פרטים!B11"])
    row = 4; ref = {}
    def put(label, formula=None, bold=False, prior_input=True, key=None):
        nonlocal row
        ws.cell(row, 1, label).font = BOLD if bold else BLACK
        if formula is not None:
            c = ws.cell(row, 2, formula); c.number_format = NUM; c.font = BOLD if bold else BLACK
            p = ws.cell(row, 3)
            if prior_input: p.font = BLUE; p.fill = YEL
            p.number_format = NUM
        if key: ref[key] = row
        row += 1
    def sumline(k):
        lbl, side, _ = LINE[k]
        s = f"SUMIF({rng('J')},\"{lbl}\",{rng('I')})"
        return f"={s}" if side in ("A", "E") else f"=-{s}"
    put("מאזן", bold=True); row += 0
    for grp, keys in (("רכוש שוטף", ["cash", "deposits", "investments", "customers", "other_rec", "inventory"]),):
        put(grp, bold=True)
        for k in keys: put(LINE[k][0], sumline(k), key=k)
        put("סה\"כ רכוש שוטף", "=SUM(B%d:B%d)" % (ref[keys[0]], ref[keys[-1]]), True, False, "cur_assets")
        ws.cell(ref["cur_assets"], 3, "=SUM(C%d:C%d)" % (ref[keys[0]], ref[keys[-1]])).number_format = NUM
    put(LINE["fixed"][0], sumline("fixed"), key="fixed")
    put("סה\"כ נכסים", f"=B{ref['cur_assets']}+B{ref['fixed']}", True, False, "assets")
    ws.cell(ref["assets"], 3, f"=C{ref['cur_assets']}+C{ref['fixed']}").number_format = NUM
    row += 1
    put("התחייבויות שוטפות", bold=True)
    cl = ["bank_credit", "checks", "suppliers", "other_pay"]
    for k in cl: put(LINE[k][0], sumline(k), key=k)
    put("סה\"כ התחייבויות שוטפות", "=SUM(B%d:B%d)" % (ref[cl[0]], ref[cl[-1]]), True, False, "cur_liab")
    ws.cell(ref["cur_liab"], 3, "=SUM(C%d:C%d)" % (ref[cl[0]], ref[cl[-1]])).number_format = NUM
    put("התחייבויות לא שוטפות", bold=True)
    for k in ("lt_loans", "owner_loans"): put(LINE[k][0], sumline(k), key=k)
    put("סה\"כ התחייבויות לא שוטפות", f"=B{ref['lt_loans']}+B{ref['owner_loans']}", True, False, "lt_liab")
    ws.cell(ref["lt_liab"], 3, f"=C{ref['lt_loans']}+C{ref['owner_loans']}").number_format = NUM
    put("הון עצמי", bold=True)
    put(LINE["share_cap"][0], sumline("share_cap"), key="share_cap")
    retained_row = row; put("יתרת רווח (הפסד)", None, key="retained")  # ימולא אחרי רווח והפסד
    put("סה\"כ הון עצמי", f"=B{ref['share_cap']}+B{retained_row}", True, False, "equity")
    ws.cell(ref["equity"], 3, f"=C{ref['share_cap']}+C{retained_row}").number_format = NUM
    put("סה\"כ התחייבויות והון", f"=B{ref['cur_liab']}+B{ref['lt_liab']}+B{ref['equity']}", True, False, "le")
    ws.cell(ref["le"], 3, f"=C{ref['cur_liab']}+C{ref['lt_liab']}+C{ref['equity']}").number_format = NUM
    put("בדיקה: נכסים פחות התחייבויות והון (צריך אפס)", f"=ROUND(B{ref['assets']}-B{ref['le']},0)", True, False, "bs_check")
    ws.cell(ref["bs_check"], 3, f"=ROUND(C{ref['assets']}-C{ref['le']},0)").number_format = NUM
    row += 1
    put("רווח והפסד", bold=True)
    put(LINE["revenue"][0], sumline("revenue"), key="revenue")
    put(LINE["cogs"][0], sumline("cogs"), key="cogs")
    put("רווח גולמי", f"=B{ref['revenue']}-B{ref['cogs']}", True, False, "gross")
    put(LINE["ga"][0], sumline("ga"), key="ga")
    put("רווח (הפסד) תפעולי", f"=B{ref['gross']}-B{ref['ga']}", True, False, "op")
    put(LINE["finance"][0], sumline("finance"), key="finance")
    put("רווח (הפסד) לאחר מימון", f"=B{ref['op']}-B{ref['finance']}", True, False, "after_fin")
    put(LINE["other_exp"][0], sumline("other_exp"), key="other_exp")
    put("רווח (הפסד) לפני מסים", f"=B{ref['after_fin']}-B{ref['other_exp']}", True, False, "pbt")
    put(LINE["tax"][0], sumline("tax"), key="tax")
    put("רווח (הפסד) נקי לשנה", f"=B{ref['pbt']}-B{ref['tax']}", True, False, "net")
    put("יתרת רווח (הפסד) לתחילת השנה", sumline("retained_open") + "+פרטים!B12", key="retained_open")
    put("יתרת רווח (הפסד) לסוף השנה", f"=B{ref['net']}+B{ref['retained_open']}", True, False, "retained_close")
    for k in ("gross", "op", "after_fin", "pbt", "net", "retained_close"):
        a, b = {"gross": ("revenue", "cogs"), "op": ("gross", "ga"), "after_fin": ("op", "finance"),
                "pbt": ("after_fin", "other_exp"), "net": ("pbt", "tax")}.get(k, (None, None))
        if k == "retained_close": ws.cell(ref[k], 3, f"=C{ref['net']}+C{ref['retained_open']}")
        else: ws.cell(ref[k], 3, f"=C{ref[a]}-C{ref[b]}")
        ws.cell(ref[k], 3).number_format = NUM
    c = ws.cell(retained_row, 2, f"=B{ref['retained_close']}"); c.number_format = NUM
    c = ws.cell(retained_row, 3, f"=C{ref['retained_close']}"); c.number_format = NUM
    ws.cell(2, 3, "עמודת השנה הקודמת - הזנה ידנית מהדוח הקודם").font = Font(name=F, italic=True, color="808080")
    DOC_ROWS = dict(ref)

    # --- באורים
    res = compute(tb, [], retained_open=info.get("retained_open", 0))
    ws = _sheet(wb, "באורים", {"A": 32, "B": 36, "C": 16})
    _head(ws, 1, ["סעיף בדוח", "פירוט", "סכום"])
    r = 2
    for k, (lbl, side, _) in ((k, LINE[k]) for k in ("customers", "other_rec", "fixed", "other_pay", "revenue", "cogs", "ga", "finance", "other_exp")):
        items = res["detail"][k]
        if not items: continue
        first = r
        for name in sorted(items, key=lambda x: -abs(items[x])):
            ws.cell(r, 1, lbl); ws.cell(r, 2, name)
            s = f"SUMIFS({rng('I')},{rng('J')},A{r},{rng('K')},B{r})"
            ws.cell(r, 3, f"={s}" if side in ("A", "E") else f"=-{s}").number_format = NUM
            r += 1
        ws.cell(r, 2, "סה\"כ").font = BOLD
        ws.cell(r, 3, f"=SUM(C{first}:C{r-1})").number_format = NUM; ws.cell(r, 3).font = BOLD
        r += 2
    ws.cell(r, 1, "הערה: אם משנים 'פירוט בבאור' לשם חדש, הוא יופיע בדוח הוורד גם אם אינו ברשימה כאן.").font = Font(name=F, italic=True, color="808080")

    # --- סקירה אנליטית
    ws = _sheet(wb, "סקירה אנליטית", {"A": 36, "B": 15, "C": 11, "D": 15, "E": 11, "F": 15, "G": 11})
    _head(ws, 1, ["סעיף", "השנה", "% מההכנסות", "שנה קודמת", "% מההכנסות", "שינוי בש\"ח", "שינוי ב-%"])
    rr = 2
    for k in ("revenue", "cogs", "gross", "ga", "op", "finance", "other_exp", "pbt", "tax", "net"):
        label = LINE[k][0] if k in LINE else {"gross": "רווח גולמי", "op": "רווח תפעולי", "pbt": "רווח לפני מסים", "net": "רווח נקי"}[k]
        d = DOC_ROWS[k]
        ws.cell(rr, 1, label)
        ws.cell(rr, 2, f"=דוחות!B{d}").font = GREEN
        ws.cell(rr, 3, f"=IF(דוחות!B{DOC_ROWS['revenue']}=0,0,B{rr}/דוחות!B{DOC_ROWS['revenue']})")
        ws.cell(rr, 4, f"=דוחות!C{d}").font = GREEN
        ws.cell(rr, 5, f"=IF(דוחות!C{DOC_ROWS['revenue']}=0,0,D{rr}/דוחות!C{DOC_ROWS['revenue']})")
        ws.cell(rr, 6, f"=B{rr}-D{rr}")
        ws.cell(rr, 7, f"=IF(D{rr}=0,0,(B{rr}-D{rr})/ABS(D{rr}))")
        for col in (2, 4, 6): ws.cell(rr, col).number_format = NUM
        for col in (3, 5, 7): ws.cell(rr, col).number_format = '0.0%;(0.0%);"-"'
        rr += 1

    # --- דוח התאמה למס
    ws = _sheet(wb, "דוח התאמה למס", {"A": 52, "B": 16})
    ws["A1"] = "דוח התאמה לצרכי מס הכנסה"; ws["A1"].font = Font(name=F, bold=True, size=13)
    ws["A3"] = "רווח (הפסד) לפני מסים לפי דוח רווח והפסד"; ws["B3"] = f"=דוחות!B{DOC_ROWS['pbt']}"; ws["B3"].font = GREEN
    ws["A5"] = "הוסף: הוצאות שאינן מותרות בניכוי / הפחת הכנסות פטורות"; ws["A5"].font = BOLD
    sug = tax_suggestions(tb, [])
    for i in range(6, 18):
        if i - 6 < len(sug):
            ws[f"A{i}"], ws[f"B{i}"] = sug[i - 6]
        for col in "AB": ws[f"{col}{i}"].font = BLUE; ws[f"{col}{i}"].fill = YEL
        ws[f"B{i}"].number_format = NUM
    ws["A18"] = "סה\"כ תיאומים"; ws["B18"] = "=SUM(B6:B17)"
    ws["A20"] = "הכנסה חייבת לפני קיזוז הפסדים"; ws["B20"] = "=B3+B18"
    ws["A21"] = "קיזוז הפסד מועבר"; ws["B21"] = "=-MIN(MAX(B20,0),פרטים!B14)"
    ws["A22"] = "הכנסה חייבת (הפסד לצורכי מס)"; ws["B22"] = "=B20+B21"
    ws["A23"] = "מס מחושב"; ws["B23"] = "=MAX(B22,0)*פרטים!B13"
    ws["A24"] = "הוצאות מס שנרשמו בדוח רווח והפסד"; ws["B24"] = f"=דוחות!B{DOC_ROWS['tax']}"; ws["B24"].font = GREEN
    ws["A25"] = "הפרש - לרשום כפקודה נוספת אם אינו אפס"; ws["B25"] = "=ROUND(B23-B24,0)"
    for c in ("B3", "B18", "B20", "B21", "B22", "B23", "B24", "B25"): ws[c].number_format = NUM
    for c in ("A18", "A22", "A23", "A25", "B18", "B22", "B23", "B25"): ws[c].font = BOLD

    # --- בדיקות ביקורת
    ws = _sheet(wb, "בדיקות ביקורת", {"A": 10, "B": 22, "C": 80, "D": 60, "E": 22})
    _head(ws, 1, ["חומרה", "נושא", "ממצא", "המלצה", "טיפול / הערות"])
    checks = review_checks(tb, accounts, entries, year, res)
    order = {"גבוהה": 0, "בינונית": 1, "נמוכה": 2}
    for i, (sev, topic, f, rec) in enumerate(sorted(checks, key=lambda x: order[x[0]]), 2):
        for j, v in enumerate((sev, topic, f, rec), 1):
            c = ws.cell(i, j, v); c.alignment = Alignment(wrap_text=True, vertical="top"); c.font = BLACK
        ws.cell(i, 1).font = Font(name=F, bold=True, color={"גבוהה": "C00000", "בינונית": "C55A11", "נמוכה": "2E75B6"}[sev])
        ws.cell(i, 5).fill = YEL
    if not checks: ws.cell(2, 3, "לא נמצאו ממצאים.")

    wb.move_sheet("רשימות", offset=10)
    wb.save(out_path)
    return res, checks

# ---------------- קריאה חזרה ----------------
def read_back(path):
    wb = load_workbook(path)
    p = wb["פרטים"]
    info = {"company": p["B1"].value or "", "company_id": str(p["B2"].value or ""), "year": int(p["B3"].value),
            "activity": p["B5"].value or "", "founded": p["B6"].value or "", "city": p["B7"].value or "",
            "sign_date": p["B8"].value or "", "auditor": p["B9"].value or "", "manager": p["B10"].value or "",
            "prior_year": p["B11"].value, "retained_open": float(p["B12"].value or 0),
            "tax_rate": float(p["B13"].value or 0.23), "loss_cf": float(p["B14"].value or 0),
            "first_year": (p["B15"].value or "לא") == "כן"}
    ws = wb["מאזן בוחן"]; rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] is None or (isinstance(r[1], str) and r[1].startswith("סה\"כ")): continue
        op, dr, cr = (float(x or 0) for x in r[3:6])
        rows.append({"acc": str(r[0]), "name": r[1] or "", "open": op, "debit": dr, "credit": cr,
                     "close": op + dr - cr, "line": LABEL_TO_KEY.get(r[9]), "label": r[10] or clean_name(r[1] or "")})
    adj = []
    for r in wb["פקודות נוספות"].iter_rows(min_row=2, max_row=62, values_only=True):
        if r[1] in (None, ""): continue
        adj.append({"no": r[0], "acc": str(r[1]), "debit": float(r[3] or 0), "credit": float(r[4] or 0), "desc": r[5] or ""})
    d = wb["דוחות"]; prior = {}
    for r in d.iter_rows(min_row=4, values_only=True):
        if r[0] and isinstance(r[2], (int, float)): prior[r[0]] = r[2]
    t = wb["דוח התאמה למס"]; tax_adds = []
    for i in range(6, 18):
        a, b = t[f"A{i}"].value, t[f"B{i}"].value
        if a and b: tax_adds.append((a, float(b)))
    return info, rows, adj, prior, tax_adds
