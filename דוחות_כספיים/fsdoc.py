"""הפקת דוח כספי בוורד (בנוסח המשרד) מחוברת ניירות העבודה."""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from model import LINE, compute

FONT = "David"
HERE = os.path.dirname(os.path.abspath(__file__))
HEB_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]

def fmt(v):
    v = round(v or 0)
    if v == 0: return "-"
    return f"({abs(v):,})" if v < 0 else f"{v:,}"

def _rtl_par(p):
    pPr = p._p.get_or_add_pPr()
    if pPr.find(qn("w:bidi")) is None:
        b = OxmlElement("w:bidi"); pPr.insert(0, b)

def _run(p, text, size=12, bold=False, underline=False, color=None):
    r = p.add_run(text)
    r.font.name = FONT; r.font.size = Pt(size); r.bold = bold; r.underline = underline
    rPr = r._r.get_or_add_rPr()
    fonts = rPr.find(qn("w:rFonts"))
    if fonts is None: fonts = OxmlElement("w:rFonts"); rPr.insert(0, fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs"): fonts.set(qn(a), FONT)
    rtl = OxmlElement("w:rtl"); rPr.append(rtl)
    szcs = OxmlElement("w:szCs"); szcs.set(qn("w:val"), str(int(size * 2))); rPr.append(szcs)
    if bold:
        bcs = OxmlElement("w:bCs"); rPr.append(bcs)
    if color: r.font.color.rgb = RGBColor.from_string(color)
    return r

class Doc:
    def __init__(self):
        self.d = Document()
        s = self.d.sections[0]
        s.page_height, s.page_width = Cm(29.7), Cm(21)
        s.left_margin = s.right_margin = Cm(2.3); s.top_margin = s.bottom_margin = Cm(2)
        sect = s._sectPr
        bidi = OxmlElement("w:bidi"); sect.append(bidi)
        st = self.d.styles["Normal"]; st.font.name = FONT; st.font.size = Pt(12)
        self.first = True

    def p(self, text="", size=12, bold=False, underline=False, align="right", space_after=4, color=None):
        p = self.d.add_paragraph(); _rtl_par(p)
        p.alignment = {"right": WD_ALIGN_PARAGRAPH.RIGHT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                       "left": WD_ALIGN_PARAGRAPH.LEFT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}[align]
        p.paragraph_format.space_after = Pt(space_after)
        if text: _run(p, text, size, bold, underline, color)
        return p

    def page(self):
        p = self.d.add_paragraph(); p.add_run().add_break(WD_BREAK.PAGE)

    def header(self, company, title):
        self.p(company, 14, True, space_after=0)
        p = self.p(title, 13, True, space_after=10)
        pPr = p._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
        for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "4"), ("w:color", "000000")): b.set(qn(k), v)
        bdr.append(b); pPr.append(bdr)

    def table(self, rows, widths, num_cols=(), bold_rows=(), top_rule=(), double_rule=(), head_rows=0):
        t = self.d.add_table(rows=len(rows), cols=len(widths))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
        tblPr = t._tbl.tblPr; bv = OxmlElement("w:bidiVisual"); tblPr.append(bv)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths): gc.set(qn("w:w"), str(int(w * 567)))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                c = t.cell(i, j); c.width = Cm(widths[j])
                par = c.paragraphs[0]; _rtl_par(par); par.paragraph_format.space_after = Pt(1)
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER if (j in num_cols or i < head_rows) else WD_ALIGN_PARAGRAPH.RIGHT
                if val not in (None, ""):
                    _run(par, str(val), 11, bold=(i in bold_rows or i < head_rows))
                borders = []
                if j in num_cols and i in top_rule: borders.append(("top", "single"))
                if j in num_cols and i in double_rule: borders.append(("bottom", "double"))
                if i == head_rows - 1 and j in num_cols: borders.append(("bottom", "single"))
                if borders:
                    tcPr = c._tc.get_or_add_tcPr(); tb = OxmlElement("w:tcBorders")
                    for side, kind in borders:
                        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), kind); e.set(qn("w:sz"), "6"); tb.append(e)
                    tcPr.append(tb)
        return t

    def stamp(self, width_cm=5.5):
        path = os.path.join(HERE, "stamp.png")
        if os.path.exists(path):
            p = self.p(align="left", space_after=0)
            p.add_run().add_picture(path, width=Cm(width_cm))

def heb_date(s):
    """'16.5.2023' -> '16 במאי 2023'"""
    try:
        d, m, y = [int(x) for x in str(s).replace("/", ".").split(".")]
        return f"{d} ב{HEB_MONTHS[m-1]} {y}"
    except Exception:
        return str(s or "")

def build_docx(info, rows, adj, prior, tax_adds, out_path, with_stamp=True):
    res = compute(rows, adj, retained_open=info["retained_open"])
    L, D = res["lines"], res["detail"]
    co, y = info["company"], info["year"]; py = info.get("prior_year") or y - 1
    has_prior = any(abs(v or 0) > 0.5 for v in prior.values())
    P = lambda label: prior.get(label, 0) or 0
    doc = Doc()
    # ---- שער
    for _ in range(10): doc.p()
    doc.p(co, 22, True, align="center"); doc.p()
    doc.p("דוחות כספיים", 18, True, align="center")
    doc.p(f"ליום 31 בדצמבר {y}", 16, align="center")
    doc.page()
    # ---- תוכן עניינים
    doc.header(co, f"דוחות כספיים ליום 31 בדצמבר {y}")
    doc.p("תוכן העניינים", 13, True, align="center", space_after=12)
    toc = [("", "עמוד"), ("דוח רואה החשבון המבקר", "2"), ("מאזן", "3"), ("דוח רווח והפסד", "4"), ("באורים לדוחות הכספיים", "5")]
    doc.table(toc, [12, 3], num_cols=(1,), head_rows=1)
    doc.page()
    # ---- דוח רואה החשבון
    sd = info.get("sign_date") or ""
    doc.p("דוח רואה החשבון המבקר", 14, True, align="center", space_after=2)
    doc.p("לבעלי המניות של", 12, align="center", space_after=0)
    doc.p(co, 13, True, align="center", space_after=14)
    rep = "הדוח רווח והפסד לתקופה שהסתיימה" if info.get("first_year") else "הדוח רווח והפסד לשנה שהסתיימה"
    doc.p(f"ביקרתי את המאזן המצורף של {co} (להלן - החברה) ליום 31 בדצמבר {y} ואת {rep} באותו תאריך. דוחות כספיים אלה הינם באחריות הדירקטוריון וההנהלה של החברה. אחריותי היא לחוות דעה על דוחות כספיים אלה בהתבסס על ביקורתי.", align="justify", space_after=10)
    doc.p("ערכתי את ביקורתי בהתאם לתקני ביקורת מקובלים בישראל, לרבות תקנים שנקבעו בתקנות רואי חשבון (דרך פעולתו של רואה חשבון), התשל\"ג-1973. על-פי תקנים אלה נדרש ממני לתכנן את הביקורת ולבצעה במטרה להשיג מידה סבירה של ביטחון שאין בדוחות הכספיים הצגה מוטעית מהותית. ביקורת כוללת בדיקה מדגמית של ראיות התומכות בסכומים ובמידע שבדוחות הכספיים. ביקורת כוללת גם בחינה של כללי החשבונאות שיושמו ושל האומדנים המשמעותיים שנעשו על ידי הדירקטוריון וההנהלה של החברה וכן הערכת נאותות ההצגה בדוחות הכספיים בכללותה. אני סבור שביקורתי מספקת בסיס נאות לחוות דעתי.", align="justify", space_after=10)
    doc.p(f"לדעתי, הדוחות הכספיים הנ\"ל משקפים באופן נאות, מכל הבחינות המהותיות, את המצב הכספי של החברה ליום 31 בדצמבר {y} ואת תוצאות פעולותיה לשנה שהסתיימה באותו תאריך, בהתאם לכללי חשבונאות מקובלים בישראל (Israeli GAAP).", align="justify", space_after=24)
    doc.p(f"{info.get('city','')}, {heb_date(sd)}", space_after=0)
    if with_stamp: doc.stamp()
    else:
        doc.p(info.get("auditor", ""), align="left", space_after=0); doc.p("רואה חשבון", align="left")
    doc.page()
    # ---- מאזן
    doc.header(co, "מאזן")
    hdr = [("", "באור", f"ליום 31 בדצמבר", ""), ("", "", str(y), str(py) if has_prior else ""), ("", "", "ש\"ח", "ש\"ח" if has_prior else "")]
    notes = {}; nno = [3]
    def note_no(k):
        if k not in notes and D[k] and abs(L[k]) > 0.5: notes[k] = nno[0]; nno[0] += 1
        return notes.get(k, "")
    rows_bs, bold, top, dbl = list(hdr), set(), set(), set()
    def line(k, show_zero=False):
        lbl = LINE[k][0]; v = L[k]; pv = P(lbl)
        if abs(v) < 0.5 and abs(pv) < 0.5 and not show_zero: return False
        n = note_no(k) if k in ("customers", "other_rec", "fixed", "other_pay") else ""
        rows_bs.append((lbl, n, fmt(v), fmt(pv) if has_prior else "")); return True
    def subtotal(v, pv, label="", double=False):
        rows_bs.append((label, "", fmt(v), fmt(pv) if has_prior else ""))
        top.add(len(rows_bs) - 1); bold.add(len(rows_bs) - 1)
        if double: dbl.add(len(rows_bs) - 1)
    def title(t): rows_bs.append((t, "", "", "")); bold.add(len(rows_bs) - 1)
    title("רכוש שוטף")
    for k in ("cash", "deposits", "investments", "customers", "other_rec", "inventory"): line(k)
    psum = lambda ks: sum(P(LINE[k][0]) for k in ks)
    ca = ("cash", "deposits", "investments", "customers", "other_rec", "inventory")
    if abs(L["fixed"]) > 0.5 or P(LINE["fixed"][0]):
        subtotal(res["cur_assets"], psum(ca))
        rows_bs.append(("", "", "", "")); line("fixed")
    subtotal(res["assets"], psum(ca) + P(LINE["fixed"][0]), "", True)
    rows_bs.append(("", "", "", ""))
    title("התחייבויות שוטפות")
    cl = ("bank_credit", "checks", "suppliers", "other_pay")
    for k in cl: line(k)
    subtotal(res["cur_liab"], psum(cl))
    if abs(res["lt_liab"]) > 0.5 or psum(("lt_loans", "owner_loans")):
        rows_bs.append(("", "", "", "")); title("התחייבויות לא שוטפות")
        for k in ("lt_loans", "owner_loans"): line(k)
        subtotal(res["lt_liab"], psum(("lt_loans", "owner_loans")))
    rows_bs.append(("", "", "", "")); title("הון עצמי")
    rows_bs.append(("הון מניות", "", fmt(L["share_cap"]), fmt(P("הון מניות")) if has_prior else ""))
    rows_bs.append(("יתרת רווח (הפסד)", "", fmt(res["retained_close"]), fmt(P("יתרת רווח (הפסד)")) if has_prior else ""))
    subtotal(res["equity"], P("סה\"כ הון עצמי"))
    rows_bs.append(("", "", "", ""))
    subtotal(res["liab_equity"], P("סה\"כ התחייבויות והון"), "", True)
    W = [9, 1.5, 3.2, 3.2] if has_prior else [10.5, 1.5, 3.5]
    if not has_prior: rows_bs = [r[:3] for r in rows_bs]
    doc.table(rows_bs, W, num_cols=(1, 2, 3), bold_rows=bold, top_rule=top, double_rule=dbl, head_rows=3)
    doc.p(); doc.p("הבאורים המצורפים לדוחות הכספיים מהווים חלק בלתי נפרד מהם.", 11)
    doc.p(); doc.p(); doc.p("__________________", align="left", space_after=0)
    doc.p(f"{info.get('manager','')} - מנהל", align="left")
    doc.page()
    # ---- רווח והפסד
    doc.header(co, "דוח רווח והפסד")
    per = "לתקופה שהסתיימה ביום" if info.get("first_year") else "לשנה שהסתיימה ביום"
    rows_pl = [("", "באור", per, ""), ("", "", f"31.12.{y}", f"31.12.{py}" if has_prior else ""), ("", "", "ש\"ח", "ש\"ח" if has_prior else "")]
    b2, t2, d2 = set(), set(), set()
    def pl(lbl, v, pv, n="", neg=False, total=False, double=False):
        rows_pl.append((lbl, n, fmt(-v if neg else v), (fmt(-pv if neg else pv) if has_prior else "")))
        i = len(rows_pl) - 1
        if total: b2.add(i); t2.add(i)
        if double: d2.add(i)
    pl("הכנסות", L["revenue"], P("הכנסות"), note_no("revenue") if len(D["revenue"]) > 1 else "")
    if abs(L["cogs"]) > 0.5 or P("עלות המכר"):
        pl("עלות המכר", L["cogs"], P("עלות המכר"), note_no("cogs"), neg=True)
        pl("רווח גולמי", res["gross"], P("רווח גולמי"), total=True)
    pl("הוצאות מכירה, הנהלה וכלליות", L["ga"], P(LINE["ga"][0]), note_no("ga"), neg=True)
    pl("רווח (הפסד) תפעולי", res["op"], P("רווח (הפסד) תפעולי"), total=True)
    if abs(L["finance"]) > 0.5 or P(LINE["finance"][0]):
        pl("הוצאות מימון, נטו" if L["finance"] >= 0 else "הכנסות מימון, נטו", L["finance"], P(LINE["finance"][0]), note_no("finance") if len(D["finance"]) > 1 else "", neg=True)
    if abs(L["other_exp"]) > 0.5 or P(LINE["other_exp"][0]):
        pl("רווח (הפסד) לאחר מימון", res["after_fin"], P("רווח (הפסד) לאחר מימון"), total=True)
        pl("הוצאות אחרות, נטו" if L["other_exp"] >= 0 else "הכנסות אחרות, נטו", L["other_exp"], P(LINE["other_exp"][0]), note_no("other_exp"), neg=True)
    pl("רווח (הפסד) לפני מסים", res["pbt"], P("רווח (הפסד) לפני מסים"), total=True)
    if abs(L["tax"]) > 0.5 or P("מסים על הכנסה"):
        pl("מסים על הכנסה", L["tax"], P("מסים על הכנסה"), neg=True)
    pl("רווח (הפסד) נקי לשנה", res["net"], P("רווח (הפסד) נקי לשנה"), total=True)
    pl("יתרת רווח (הפסד) לתחילת השנה", L["retained_open"], P("יתרת רווח (הפסד) לתחילת השנה"))
    pl("יתרת רווח (הפסד) לסוף השנה, עוברת למאזן", res["retained_close"], P("יתרת רווח (הפסד) לסוף השנה"), total=True, double=True)
    if not has_prior: rows_pl = [r[:3] for r in rows_pl]
    doc.table(rows_pl, W, num_cols=(1, 2, 3), bold_rows=b2, top_rule=t2, double_rule=d2, head_rows=3)
    doc.p(); doc.p("הבאורים המצורפים לדוחות הכספיים מהווים חלק בלתי נפרד מהם.", 11)
    doc.page()
    # ---- באורים
    doc.header(co, "באורים לדוחות הכספיים")
    doc.p("באור 1 – כללי", 12, True, underline=True)
    gen = f"{co} (להלן – \"החברה\")" + (f" ח.פ. {info['company_id']}" if info.get("company_id") else "")
    if info.get("founded"): gen += f", נוסדה והחלה את פעולתה ב-{info['founded']}"
    doc.p(gen + ".", space_after=0)
    if info.get("activity"): doc.p(f"החברה עוסקת ב{info['activity']}.")
    doc.p()
    doc.p("באור 2 – עיקרי המדיניות החשבונאית", 12, True, underline=True)
    doc.p("הדוחות הכספיים נערכו בהתאם לכללי חשבונאות מקובלים בישראל, על בסיס העלות ההיסטורית.", space_after=0)
    if abs(L["fixed"]) > 0.5: doc.p("רכוש קבוע מוצג לפי העלות בניכוי פחת שנצבר. הפחת מחושב בשיטת הקו הישר על בסיס שיעורים הנחשבים כמספיקים להפחתת הנכסים על פני תקופת השימוש בהם.")
    doc.p()
    for k in sorted(notes, key=lambda x: notes[x]):
        items = {a: v for a, v in D[k].items() if abs(v) > 0.5}
        if not items: continue
        doc.p(f"באור {notes[k]} – {LINE[k][0]}", 12, True, underline=True)
        rws = [("", f"31.12.{y}"), ("", "ש\"ח")]
        for a in sorted(items, key=lambda x: -abs(items[x])): rws.append((a, fmt(items[a])))
        rws.append(("", fmt(sum(items.values()))))
        doc.table(rws, [9, 3.5], num_cols=(1,), head_rows=2, bold_rows={len(rws) - 1}, top_rule={len(rws) - 1}, double_rule={len(rws) - 1})
        doc.p()
    if adj:
        pass  # פקודות נוספות נשארות בחוברת, לא בדוח
    doc.page()
    # ---- דוח התאמה
    doc.p("דוח רואה החשבון המבקר", 14, True, align="center", space_after=2)
    doc.p("על דוח ההתאמה לצורכי מס", 12, align="center", space_after=14)
    doc.p(f"בדקתי את דוח ההתאמה של {co} (אליו צורפו המסמכים המסומנים בחותמתנו לשם זיהוי) המתאם את הרווח של החברה לפי דוח רווח והפסד לשנה שהסתיימה ביום 31 בדצמבר {y} לרווח שהוצהר על ידה לצורכי מס הכנסה. דוח ההתאמה הנ\"ל הינו באחריות הדירקטוריון וההנהלה של החברה. אחריותי היא לחוות דעה על דוח ההתאמה בהתבסס על ביקורתי.", align="justify", space_after=10)
    doc.p("בדיקת ההוצאות המפורטות בדבר \"תנאים לניכוי הוצאות מסוימות\", החישובים הדרושים לפי סעיף 3(י) לפקודת מס הכנסה והתקיימות התנאים המפורטים בסעיף 32א' לפקודה, נעשו בהיקף שסוכם בין נציבות מס הכנסה לבין לשכת רואי החשבון בישראל.", align="justify", space_after=10)
    doc.p("לדעתי, בכפיפות לאמור בפסקה הקודמת, דוח ההתאמה הנ\"ל נערך בהתאם לפקודת מס הכנסה ולחוק מס הכנסה (תיאומים בשל אינפלציה), התשמ\"ה-1985.", align="justify", space_after=24)
    doc.p(f"{info.get('city','')}, {heb_date(sd)}", space_after=0)
    if with_stamp: doc.stamp()
    doc.page()
    doc.p("דוח התאמה לצורכי מס הכנסה", 14, True, align="center", space_after=0)
    doc.p(f"לשנת המס {y}", 12, align="center", space_after=0)
    doc.p(co, 12, True, align="center", space_after=12)
    adds = sum(v for _, v in tax_adds)
    taxable = res["pbt"] + adds
    loss_used = min(max(taxable, 0), info.get("loss_cf", 0))
    rt = [("", "", "ש\"ח"), ("רווח (הפסד) לפי דוח רווח והפסד המצורף", "", fmt(res["pbt"]))]
    if tax_adds:
        rt.append(("הוסף: הוצאות שאינן מותרות בניכוי והכנסות שאינן חייבות", "", ""))
        for a, v in tax_adds: rt.append((a, fmt(v), ""))
        rt.append(("", "", fmt(adds)))
    if loss_used: rt.append(("בניכוי: הפסד מועבר משנים קודמות", "", fmt(-loss_used)))
    rate = info.get("tax_rate", 0.23)
    rt.append((f"הכנסה חייבת (הפסד לצורכי מס) - מס חברות {rate:.0%}", "", fmt(taxable - loss_used)))
    doc.table(rt, [9.5, 3, 3], num_cols=(1, 2), head_rows=1, bold_rows={len(rt) - 1}, top_rule={len(rt) - 1}, double_rule={len(rt) - 1})
    doc.d.save(out_path)
    return res

def build_cover_letter(info, out_path, phone="054-4201445"):
    """מכתב נלווה לטופס 1214 (הצהרת נספחים)."""
    doc = Doc()
    doc.p(f"{info.get('city','')}, {heb_date(info.get('sign_date',''))}", align="left")
    doc.p("לכבוד", space_after=0); doc.p("מס הכנסה", space_after=0); doc.p("א.ג.נ.,", space_after=12)
    doc.p(f"הנדון: {info['company']}", bold=True, underline=True, space_after=0)
    if info.get("company_id"): doc.p(f"ח.פ. {info['company_id']}", bold=True, space_after=12)
    doc.p(f"מצ\"ב טופס 1214 לשנת {info['year']} על נספחיו:", space_after=4)
    for i, t in enumerate(("דוחות כספיים.", "דוח התאמה לצורכי מס.", "טופס יא'.", "טופס 6111.", "אישורים על ניכוי מס במקור."), 1):
        doc.p(f"{i}. {t}", space_after=0)
    doc.p(); doc.p(f"לפרטים נוספים ניתן לפנות ל-{phone}.")
    doc.p("בכבוד רב,", align="left", space_after=0); doc.p("רו\"ח משה וייסנר", align="left")
    doc.d.save(out_path)
