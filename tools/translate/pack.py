# 打包：把 dist/ZhongyanTranslate 压成 zip，>90MB 分卷，写 translate.json
import hashlib, json, os, sys, zipfile, datetime
src, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
for f in os.listdir(outdir):
    if f.startswith("translate.zip"):
        os.remove(os.path.join(outdir, f))
zp = os.path.join(outdir, "translate.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, _, files in os.walk(src):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, src))
data = open(zp, "rb").read()
PART = 90 * 1024 * 1024
parts = []
if len(data) > 95 * 1024 * 1024:
    os.remove(zp)
    for i in range(0, len(data), PART):
        name = "translate.zip.%03d" % (i // PART + 1)
        open(os.path.join(outdir, name), "wb").write(data[i:i + PART])
        parts.append({"file": name, "size": len(data[i:i + PART]), "sha1": hashlib.sha1(data[i:i + PART]).hexdigest()})
else:
    parts.append({"file": "translate.zip", "size": len(data), "sha1": hashlib.sha1(data).hexdigest()})
j = {"name": "ZhongyanTranslate", "date": datetime.date.today().isoformat(), "size": len(data),
     "sha1": hashlib.sha1(data).hexdigest(), "parts": parts,
     "model": "Helsinki-NLP/opus-mt-en-zh (CC-BY 4.0) -> CTranslate2 int8",
     "ocr_en": "PaddleOCR en_PP-OCRv3_rec (Apache-2.0, ONNX from SWHL/RapidOCR)"}
open(os.path.join(outdir, "translate.json"), "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False, indent=2))
print(json.dumps(j, indent=2))
