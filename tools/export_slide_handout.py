"""PDF handout of rendered slides; the companion PPTX keeps editable objects."""
from pathlib import Path
from reportlab.pdfgen import canvas
from PIL import Image, ImageOps, ImageDraw

root=Path(__file__).resolve().parents[1]
slides=sorted((root/"runtime/slides").glob("slide-*.png"))
if len(slides)!=16: raise ValueError("Expected 16 slide previews")
pdf=canvas.Canvas(str(root/"docs/SMART_DC_Presentation_v2.pdf"),pagesize=(960,540))
pdf.setTitle("SMART DC 2.0 — Présentation")
pdf.setAuthor("Équipe SMART DC — ISG Tunis")
contact=Image.new("RGB",(1280,4*215),"#dbe5df")
for i,slide in enumerate(slides):
    pdf.drawImage(str(slide),0,0,width=960,height=540)
    pdf.showPage()
    thumb=Image.open(slide).convert("RGB");thumb.thumbnail((310,175))
    x=(i%4)*320+5;y=(i//4)*215+5
    contact.paste(thumb,(x,y))
    ImageDraw.Draw(contact).text((x+5,y+180),f"Slide {i+1}",fill="#122c37")
pdf.save()
contact.save(root/"runtime/slides/contact.png")
print("Exported a 16-page slide handout and QA contact sheet")
