import qrcode
import os

def generate_qr_code(short_url, short_code):

    folder = "static/qrcodes"

    os.makedirs(folder, exist_ok=True)

    file_path = f"{folder}/{short_code}.png"

    qr = qrcode.make(short_url)

    qr.save(file_path)

    return file_path