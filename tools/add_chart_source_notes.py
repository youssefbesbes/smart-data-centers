"""Add readable provenance cells to newly authored embedded chart workbooks.

Preserves chart values, ranges and relationships. This is an authoring step before
PPTX validation, not a repair of a delivered file.
"""
import io
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import zipfile

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ET.register_namespace("x", NS)
def tag(name): return "{" + NS + "}" + name
SOURCES = [
    "artifacts/baseline.json; critical scenario; seeds 42-46; mean critical_server_min, in server-minutes; config f493720567d8.",
    "artifacts/baseline.json; critical scenario; seeds 42-46; mean energy_kwh; one shared 3.5 kW cooling unit; config f493720567d8.",
    "artifacts/forecast.json; test seed 46; model_scores.mae_c and persistence_scores.mae_c; one-minute synthetic-state forecast, degrees Celsius.",
]


def annotate(data, source):
    original = zipfile.ZipFile(io.BytesIO(data))
    sheet = ET.fromstring(original.read("xl/worksheets/sheet1.xml"))
    style = ET.fromstring(original.read("xl/styles.xml"))
    for font in style.find(tag("fonts")):
        for old in list(font):
            if old.tag in (tag("name"), tag("sz")): font.remove(old)
        ET.SubElement(font, tag("name"), {"val":"Times New Roman"})
        ET.SubElement(font, tag("sz"), {"val":"14"})
    cell_xfs = style.find(tag("cellXfs"))
    note_style = len(cell_xfs)
    xf = ET.SubElement(cell_xfs, tag("xf"), {"fontId":"0", "applyAlignment":"1"})
    ET.SubElement(xf, tag("alignment"), {"wrapText":"1", "vertical":"top"})
    cell_xfs.set("count", str(len(cell_xfs)))
    sd = sheet.find(tag("sheetData"))
    def text_cell(row, column, text, style_id=None):
        r = int(row.get("r"))
        attrs = {"r":f"{column}{r}", "t":"inlineStr"}
        if style_id is not None: attrs["s"]=str(style_id)
        cell = ET.SubElement(row, tag("c"), attrs)
        ET.SubElement(ET.SubElement(cell, tag("is")), tag("t")).text=text
    # Add the missing category header without changing plotted ranges.
    text_cell(sd[0], "A", "Comparaison")
    sd[0][:] = sorted(list(sd[0]), key=lambda c: c.get("r"))
    last = max(int(r.get("r")) for r in sd)
    row = ET.SubElement(sd, tag("row"), {"r":str(last+2)})
    text_cell(row, "A", "Source")
    row = ET.SubElement(sd, tag("row"), {"r":str(last+3),"ht":"60","customHeight":"1"})
    text_cell(row,"A",source,note_style)
    cols = ET.Element(tag("cols"))
    ET.SubElement(cols,tag("col"),{"min":"1","max":"1","width":"48","customWidth":"1"})
    ET.SubElement(cols,tag("col"),{"min":"2","max":"2","width":"52","customWidth":"1"})
    sheet.insert(list(sheet).index(sd),cols)
    merges=ET.SubElement(sheet,tag("mergeCells"),{"count":"1"})
    ET.SubElement(merges,tag("mergeCell"),{"ref":f"A{last+3}:B{last+3}"})
    target=io.BytesIO()
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for item in original.infolist():
            content=ET.tostring(sheet,encoding="utf-8",xml_declaration=True) if item.filename=="xl/worksheets/sheet1.xml" else ET.tostring(style,encoding="utf-8",xml_declaration=True) if item.filename=="xl/styles.xml" else original.read(item.filename)
            z.writestr(item,content)
    return target.getvalue()


if __name__ == "__main__":
    original=zipfile.ZipFile(sys.argv[1])
    count=0
    with zipfile.ZipFile(sys.argv[2],"w",zipfile.ZIP_DEFLATED) as z:
        for item in original.infolist():
            data=original.read(item.filename)
            if item.filename.endswith(".xlsx"):
                data=annotate(data,SOURCES[count]);count+=1
            z.writestr(item,data)
    if count!=3: raise ValueError(f"Expected three chart workbooks, found {count}")
    print("Added source notes to 3 embedded workbooks; plotted values unchanged")
