"""Makes a realistic sample form: text, notes, ticks, a list and a radio group."""
import pymupdf as fitz
def make(path):
    d=fitz.open(); p=d.new_page()
    p.insert_text((72,70),"Club membership form",fontsize=22)
    def lab(y,t): p.insert_text((72,y),t,fontsize=11)
    for y,t in ((114,"Full name"),(148,"Email"),(182,"State"),(216,"Plan"),(250,"Newsletter"),(284,"Notes"),(420,"Signature")): lab(y,t)
    p.insert_text((190,216),"Monthly",fontsize=11); p.insert_text((290,216),"Yearly",fontsize=11)
    p.insert_text((72,520),"I agree to the club rules and the yearly fee of 40 dollars.",fontsize=11)
    p.draw_line((165,440),(400,440))
    def add(t,name,r,**k):
        w=fitz.Widget(); w.field_type=t; w.field_name=name; w.rect=fitz.Rect(r)
        w.border_width=1; w.border_color=(.6,.6,.6)
        for a,b in k.items(): setattr(w,a,b)
        p.add_widget(w); return w
    T=fitz.PDF_WIDGET_TYPE_TEXT
    add(T,"name",(165,98,400,120)); add(T,"email",(165,132,400,154))
    add(fitz.PDF_WIDGET_TYPE_COMBOBOX,"state",(165,166,300,188),choice_values=["California","New York","Texas"])
    add(fitz.PDF_WIDGET_TYPE_CHECKBOX,"news",(165,238,181,254))
    add(T,"notes",(165,270,400,350),field_flags=4096)
    # radio group by hand: parent + two kids
    par=d.get_new_xref(); d.update_object(par,"<</FT/Btn/Ff 49152/T(plan)/V/Off/Kids[]>>")
    kids=[]
    for i,nm in enumerate(("Monthly","Yearly")):
        x0=165+i*100; r=fitz.Rect(x0,203,x0+16,219)*p.transformation_matrix; r.normalize()
        aps=[]
        for on in (1,0):
            x=d.get_new_xref(); d.update_object(x,"<</Type/XObject/Subtype/Form/BBox[0 0 16 16]>>")
            d.update_stream(x,("1 w 1 1 14 14 re S "+("4 4 8 8 re f" if on else "")).encode(),new=True); aps.append(x)
        k=d.get_new_xref(); kids.append(k)
        d.update_object(k,f"<</Type/Annot/Subtype/Widget/F 4/Parent {par} 0 R/Rect[{r.x0} {r.y0} {r.x1} {r.y1}]/AS/Off/AP<</N<</{nm} {aps[0]} 0 R/Off {aps[1]} 0 R>>>>>>")
    d.xref_set_key(par,"Kids","[%d 0 R %d 0 R]"%tuple(kids))
    an=d.xref_get_key(p.xref,"Annots")[1]
    ks=" ".join(f"{k} 0 R" for k in kids)
    if an.startswith("["): d.xref_set_key(p.xref,"Annots",an[:-1]+" "+ks+"]")
    else:
        x=int(an.split()[0]); d.update_object(x,d.xref_object(x)[:-1]+" "+ks+"]")
    f=d.xref_get_key(d.pdf_catalog(),"AcroForm/Fields")
    if f[0]=="array": d.xref_set_key(d.pdf_catalog(),"AcroForm/Fields",f[1][:-1]+f" {par} 0 R]")
    q=d.new_page(); q.insert_text((72,90),"Second page, turned on its side.",fontsize=14); q.set_rotation(90)
    d.save(path)
if __name__=="__main__":
    make("form.pdf"); d=fitz.open("form.pdf"); p=d[0]
    print(d.xref_get_key(d.pdf_catalog(),"AcroForm"))
    for w in p.widgets(): print(w.xref,w.field_type_string,w.field_name,repr(w.field_value),w.field_flags,d.xref_get_key(w.xref,"AP/N"),d.xref_get_key(w.xref,"Parent"))
    p.get_pixmap().save("form.png")
