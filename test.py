import pytesseract
from PIL import Image
import base64
import io
import requests

# 指定 tesseract 可执行文件路径（根据你的实际路径修改）
pytesseract.pytesseract.tesseract_cmd = r'D:\PythonSoftware\Tesseract-OCR\tesseract.exe'

# 然后继续你的代码...
resp = requests.get("http://localhost:9321/user/captcha")
data = resp.json()
img_base64 = data["captcha"].split(",")[1]
img = Image.open(io.BytesIO(base64.b64decode(img_base64)))
code = pytesseract.image_to_string(img)
print("识别结果:", code)