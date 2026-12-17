"""Review exports. User text is always literal in spreadsheet cells."""
from variance_flux import summary, money, pp, BASE, NEW, LOST


def direction(v):
    return "Favorable" if v > 0 else "Adverse" if v else "Flat"


def review(rows,i):
    return rows.comments.get(rows.keys[i], ("","",""))


def excel(rows,path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.worksheet.datavalidation import DataValidation
    from variance_flux import CLASSES
    book = Workbook()
    sheet = book.active
    sheet.title = "Profit bridge"
    detail = book.create_sheet("Item detail")
    meta = book.create_sheet("Audit & Metadata")
    s = summary(rows)
    m = rows.margin
    sheet.append(["VARIANCE BRIDGE","IMPACT","DIRECTION","RUNNING PROFIT","IMPACT (pp)","MARGIN (%)"])
    run, ratio = s["Budget"], m["Budget"] if m else 0
    sheet.append(["Budget",None,None,run/100,None,ratio/1000000 if m else "N/A"])
    for k in rows.drivers:
        run += s[k]
        ratio += m[k] if m else 0
        sheet.append([k,s[k]/100,direction(s[k]),run/100,m[k]/10000 if m else None,
                      ratio/1000000 if m else None])
    sheet.append(["Actual",(s["Actual"]-s["Budget"])/100,"Net change",s["Actual"]/100,
                  (m["Actual"]-m["Budget"])/10000 if m else None,m["Actual"]/1000000 if m else "N/A"])
    sheet.conditional_formatting.add(f"B3:B{sheet.max_row-1}", DataBarRule(
        start_type="min",end_type="max",color="8CDCD0"))
    fields = ("Budget",*BASE,"Actual",*rows.drivers[len(BASE):])
    detail.append(["Category","Item",*fields,"Change","Abs change %","Status","Materiality",
                   "Commentary","Classification","Owner","Budget category","Actual category",
                   "Currency","Budget FX","Actual FX",*sorted(rows.dimensions)])
    for i,(r,d) in enumerate(zip(rows,rows.details)):
        b,a = d["budget"],d["actual"]
        dims = {**b.get("dims",{}),**a.get("dims",{})}
        detail.append([r["Category"],r["Item"],*[r[k]/100 for k in fields],d["delta"]/100,
                       float(d["pct"]/100) if d["pct"] is not None else "N/A",d["status"] or "Comparable",
                       "Material (Flagged)" if d["flag"] else "Below threshold", *review(rows,i),
                       b.get("raw",""),a.get("raw",""),a.get("currency") or b.get("currency",""),
                       float(d["bf"]),float(d["af"]),*[dims.get(k,"") for k in sorted(rows.dimensions)]])
    detail.auto_filter.ref = detail.dimensions
    dv = DataValidation(type="list",formula1='"'+",".join(CLASSES)+'"',allow_blank=True)
    detail.add_data_validation(dv)
    col = get_column_letter(len(fields)+8)
    dv.add(f"{col}2:{col}{max(2,detail.max_row)}")
    meta.append(["AUDIT & METADATA","RUN SNAPSHOT"])
    for label,value in rows.audit():
        meta.append([label,value])
    for tab in book:
        tab.sheet_view.showGridLines = False
        tab.freeze_panes = "C2" if tab==detail else "B2"
        tab.sheet_properties.tabColor = "0C9382"
        for i,cell in enumerate(tab[1],1):
            tab.column_dimensions[get_column_letter(i)].width = (
                (32 if i==1 else 96) if tab==meta else 52 if cell.value=="Commentary"
                else 29 if i<=2 or len(cell.value)>14 else 22)
        for i,line in enumerate(tab.rows,1):
            dark = i==1 or (tab==sheet and i==sheet.max_row)
            tab.row_dimensions[i].height = 36 if tab!=detail or i==1 else 48
            for cell in line:
                v = cell.value
                if isinstance(v,str):
                    cell.data_type = "s"
                heading = tab.cell(1,cell.column).value
                color = "FFFFFF" if dark else "17354A"
                bg = "112C40" if dark else "EDF7F6" if i%2==0 else "FFFFFF"
                numeric = isinstance(v,(int,float))
                if numeric:
                    cell.number_format = '#,##0.00;(#,##0.00);"-"'
                    if heading in ("MARGIN (%)","Abs change %"):
                        cell.number_format = "0.0000%"
                    elif heading in ("Budget FX","Actual FX"):
                        cell.number_format = "0.0#######"
                    elif heading=="IMPACT (pp)":
                        cell.number_format = "0.0000"
                    if not dark and heading in (*rows.drivers,"Change","IMPACT","IMPACT (pp)"):
                        color = "087461" if v>0 else "B33835" if v<0 else "718290"
                if v=="Material (Flagged)" or str(v).startswith("FAIL "):
                    color,bg = "973610","FFE5CF"
                cell.font = Font(name="Calibri",size=11,bold=dark,color=color)
                cell.fill = PatternFill("solid",fgColor=bg)
                cell.alignment = Alignment(vertical="center",wrap_text=True,indent=1,
                                           horizontal="right" if numeric else "left")
    book.save(path)


def pdf(rows,path):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    from textwrap import wrap
    doc = Canvas(str(path),pagesize=(620,840))
    doc.setTitle("Variance Bridge | Flux review")
    s,m = summary(rows),rows.margin
    def page(title):
        doc.setFillColorRGB(.06,.14,.22)
        doc.rect(0,748,620,92,fill=1,stroke=0)
        doc.setFillColorRGB(.4,.92,.8)
        doc.setFont("Helvetica-Bold",10)
        doc.drawString(32,809,"VARIANCE BRIDGE    /    FINANCIAL REVIEW")
        doc.drawRightString(586,809,str(doc.getPageNumber()))
        doc.setFillColorRGB(1,1,1)
        doc.setFont("Helvetica-Bold",19)
        doc.drawString(32,773,title)
        doc.setFillColorRGB(.09,.18,.26)
        return 718
    y = page("Profit and margin reconciliation")
    doc.setFont("Helvetica-Bold",10)
    doc.drawString(32,y,"DRIVER")
    for x,name in zip((271,385,487,586),("IMPACT","PROFIT","IMPACT (pp)","MARGIN")):
        doc.drawRightString(x,y,name)
    run = s["Budget"]
    ratio = m["Budget"] if m else 0
    for key in ("Budget",*rows.drivers,"Actual"):
        y -= 42
        is_driver = key in rows.drivers
        if is_driver:
            run += s[key]
            ratio += m[key] if m else 0
        doc.setStrokeColorRGB(.83,.89,.91)
        doc.line(32,y-12,586,y-12)
        doc.drawString(32,y,key)
        doc.drawRightString(385,y,money(run))
        doc.drawRightString(586,y,pp(ratio)+"%" if m else "N/A")
        if is_driver:
            doc.drawRightString(271,y,money(s[key]))
            doc.drawRightString(487,y,pp(m[key]) if m else "N/A")
    doc.drawString(32,y-55,"Net change   "+money(s["Actual"]-s["Budget"]))
    doc.drawString(32,y-80,f"{sum(d['flag'] for d in rows.details)} flagged items out of {len(rows)}")
    def section(title,entries):
        doc.showPage()
        y = page(title)
        for label,value in entries:
            for raw in str(label+"\n"+value).splitlines():
                bold = raw==label
                font = "Helvetica-Bold" if bold else "Helvetica"
                for piece in wrap(raw,82,replace_whitespace=False) or [""]:
                    for line in simpleSplit(piece,font,10,548) or [""]:
                        if y<45:
                            doc.showPage()
                            y = page(title+" (continued)")
                        doc.setFont(font,10)
                        doc.drawString(32,y,line)
                        y -= 14
            y -= 9
    def notes():
        for i,(row,d) in enumerate(zip(rows,rows.details)):
            text,kind,owner = review(rows,i)
            dims = {**d["budget"].get("dims",{}),**d["actual"].get("dims",{})}
            tag = "Material (Flagged)" if d["flag"] else "Below threshold"
            yield (row["Category"]+" / "+row["Item"],
                   ", ".join(f"{k}={v}" for k,v in dims.items())+
                   f"\n{tag}   {d['status']}   Change {money(d['delta'])}\n"
                   f"Classification: {kind or '-'}    Owner: {owner or '-'}\n{text}")
    section("Audit & Metadata",rows.audit())
    section("Item review",notes())
    doc.save()
