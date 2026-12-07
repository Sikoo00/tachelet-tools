"""כלי דוחות כספיים מקובץ אחיד.
שימוש:
  python make_fs.py workbook <BKMVDATA.TXT|ZIP> --year 2026 --company "שם" --id 512345678 [--out file.xlsx]
  python make_fs.py report <ניירות_עבודה.xlsx> [--out file.docx] [--no-stamp] [--letter]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bkmv import read_bkmv, trial_balance
from workbook import build, read_back
from fsdoc import build_docx, build_cover_letter

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("workbook"); w.add_argument("bkmv"); w.add_argument("--year", type=int, required=True)
    w.add_argument("--company", default=""); w.add_argument("--id", default=""); w.add_argument("--city", default="תקוע")
    w.add_argument("--retained-open", type=float, default=0); w.add_argument("--out")
    r = sub.add_parser("report"); r.add_argument("xlsx"); r.add_argument("--out"); r.add_argument("--no-stamp", action="store_true")
    r.add_argument("--letter", action="store_true")
    a = ap.parse_args()
    if a.cmd == "workbook":
        acc, ent = read_bkmv(a.bkmv)
        tb = trial_balance(acc, ent, a.year)
        info = dict(year=a.year, company=a.company, company_id=a.id, city=a.city, retained_open=a.retained_open)
        out = a.out or f"ניירות עבודה - {a.company or 'חברה'} {a.year}.xlsx"
        res, checks = build(tb, acc, ent, info, out)
        print(f"נוצר: {out} | חשבונות: {len(tb)} | תנועות: {len(ent)} | רווח (הפסד): {res['net']:,.0f} | ממצאים: {len(checks)}")
    else:
        info, rows, adj, prior, tax_adds = read_back(a.xlsx)
        out = a.out or f"דוחות כספיים - {info['company']} {info['year']}.docx"
        res = build_docx(info, rows, adj, prior, tax_adds, out, with_stamp=not a.no_stamp)
        print(f"נוצר: {out} | רווח (הפסד) נקי: {res['net']:,.0f} | הפרש מאזן: {res['diff']:,.0f}")
        if res["unmapped"]: print("אזהרה: חשבונות ללא סעיף:", ", ".join(r["acc"] for r in res["unmapped"]))
        if a.letter:
            lo = os.path.splitext(out)[0] + " - מכתב נלווה.docx"; build_cover_letter(info, lo); print("נוצר:", lo)

if __name__ == "__main__":
    main()
