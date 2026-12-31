# Actions 上的实测：渲染英文图片 → RapidOCR（中文模型/英文模型）→ 翻译程序 → 写结果
import json, os, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont
eng, rapid, res = sys.argv[1], sys.argv[2], sys.argv[3]
lines = ["The quick brown fox jumps over the lazy dog.", "Press any key to continue, or close this window", "to cancel the installation. Your progress will be saved."]
img = Image.new("RGB", (900, 160), "white")
d = ImageDraw.Draw(img)
font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 24)
for i, l in enumerate(lines):
    d.text((20, 20 + i * 40), l, fill="black", font=font)
img_path = os.path.abspath("test_en.png"); img.save(img_path)
report = []
def ocr(rec, keys, models):
    p = subprocess.run([os.path.join(rapid, "RapidOCR-json.exe"), "--models=" + models, "--det=ch_PP-OCRv4_det_infer.onnx",
                        "--cls=ch_ppocr_mobile_v2.0_cls_infer.onnx", "--rec=" + rec, "--keys=" + keys, "--ensureAscii=1",
                        "--doAngle=0", "--image=" + img_path], cwd=rapid, capture_output=True, text=True, timeout=120)
    js = [l for l in p.stdout.splitlines() if l.strip().startswith("{")]
    return json.loads(js[-1]) if js else {"raw": p.stdout[-2000:], "err": p.stderr[-2000:]}
r1 = ocr("rec_ch_PP-OCRv4_infer.onnx", "dict_chinese.txt", "models")
report.append("OCR ch: " + json.dumps([x["text"] for x in r1.get("data", [])] if isinstance(r1.get("data"), list) else r1, ensure_ascii=False))
r2 = ocr("en_PP-OCRv3_rec_infer.onnx", "en_dict.txt", "models")
report.append("OCR en: " + json.dumps([x["text"] for x in r2.get("data", [])] if isinstance(r2.get("data"), list) else r2, ensure_ascii=False))
t0 = time.time()
p = subprocess.Popen([os.path.join(eng, "zytranslate.exe")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
ready = p.stdout.readline(); report.append("ready: %s (%.1fs)" % (ready.strip(), time.time() - t0))
texts = ["Hello, world!", "The quick brown fox jumps over the lazy dog.",
         "Press any key to continue, or close this window to cancel the installation. Your progress will be saved."]
if isinstance(r2.get("data"), list):
    texts.append(" ".join(x["text"] for x in r2["data"]))
ok = False
for rid in (1, 2):
    t0 = time.time()
    p.stdin.write(json.dumps({"id": rid, "texts": texts}) + "\n"); p.stdin.flush()
    ans = json.loads(p.stdout.readline())
    report.append("req %d (%.2fs): %s" % (rid, time.time() - t0, json.dumps(ans, ensure_ascii=False)))
    ok = ans.get("ok") and all(any('\u4e00' <= c <= '\u9fff' for c in r) for r in ans["results"])
p.stdin.write('{"cmd":"quit"}\n'); p.stdin.flush(); p.wait(10)
report.append("PASS" if ok else "FAIL")
open(res, "w", encoding="utf-8").write("\n".join(report) + "\n")
print("\n".join(report).encode("ascii", "backslashreplace").decode())
sys.exit(0 if ok else 1)
