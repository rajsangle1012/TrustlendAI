from reportlab.pdfgen.canvas import Canvas
from PIL import Image, ImageDraw,ImageFont
from pathlib import Path
import cv2,numpy as np
D=Path('samples')
def pdf(name,lines):
 c=Canvas(str(D/(name+'.pdf')))
 c.setFillColorRGB(.08,.2,.4);c.setFont('Helvetica-Bold',20)
 c.drawString(45,780,'TRUSTLEND   /   '+name.upper()+'   /   TEST ONLY')
 c.setFont('Courier',15)
 for i,line in enumerate(lines):c.drawString(45,710-i*35,line)
 c.save()
pdf('Registration',['Business name: Sample Tools','Owner: Asha Shah','Registered address: Thane','Site GPS: 19.2183, 72.9781','Registration: TEST-456'])
pdf('Aadhaar',['Name: Asha Shah','Masked ending: 1234','DOB: 1995-05-15'])
pdf('PAN',['Name: Asha Shah','PAN ending: 111A','DOB: 1995-05-15'])
pdf('Statement',['Account holder: Asha Shah','Account ending: 1234','Date | Direction | INR | Description','2026-01-04 | CR | 85000 | Settlement','2026-01-20 | DR | 53000 | Supplier','2026-02-05 | CR | 92000 | Settlement','2026-02-12 | DR | 61000 | Supplier','2026-03-04 | CR | 72000 | Settlement','2026-03-19 | DR | 78000 | Supplier'])
def frame(lines):
 img=Image.new('RGB',(960,540),'white')
 d=ImageDraw.Draw(img)
 for i,s in enumerate(lines):d.text((70,60+95*i),s,font=ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',44),fill='#10264a')
 return img
frame(['IDENTITY SAMPLE','Name: Asha Shah','PAN ending: 111A','DOB: 1995-05-15']).save(D/'Identity.jpg',quality=95)
frame(['SAMPLE TOOLS','Operating site: Mumbai','Training fixture']).save(D/'Sign.jpg')
out=cv2.VideoWriter(str(D/'Site.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),12,(960,540))
for i in range(48):
 img=frame(['SAMPLE TOOLS','Operating site: Mumbai','Bay '+str(i//16+1)])
 ImageDraw.Draw(img).rectangle((60,460,60+i*17,470),fill='blue')
 out.write(cv2.cvtColor(np.asarray(img),cv2.COLOR_RGB2BGR))
out.release()
