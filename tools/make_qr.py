"""QR code of the app address (icons/qr.png): navy modules on white, brand mark in the centre."""
import json, qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw
url = json.load(open('data/config.json'))['url']
q = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=12, border=3); q.add_data(url); q.make(fit=True)
img = q.make_image(fill_color='#0b1b3a', back_color='white').convert('RGB')
W = img.size[0]; ic = Image.open('icons/icon-192.png').convert('RGBA').resize((W // 5, W // 5))
pad = Image.new('RGB', (ic.size[0] + 16, ic.size[1] + 16), 'white'); img.paste(pad, ((W - pad.size[0]) // 2,) * 2)
img.paste(ic, ((W - ic.size[0]) // 2,) * 2, ic); img.save('icons/qr.png'); print(url, img.size)
