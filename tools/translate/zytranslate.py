# -*- coding: utf-8 -*-
"""十日终焉启动器 离线英译中辅助程序（常驻进程，stdin/stdout JSON 行协议）

模型：Helsinki-NLP/opus-mt-en-zh（CC-BY 4.0），已用 CTranslate2 转为 int8。
启动后输出一行 {"ready":true,...}；之后每读入一行
  {"id":1,"texts":["Hello world.","..."]}
就输出一行
  {"id":1,"ok":true,"results":["你好世界。","..."]}
出错时 {"id":1,"ok":false,"error":"..."}。输入 {"cmd":"quit"} 或关闭 stdin 即退出。
输出一律 ASCII 转义，避免控制台编码问题。
"""
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
MODEL = os.path.join(BASE, "model")
LANG_TOKEN = ">>cmn_Hans<<"


def out(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
    sys.stdout.flush()


SENT_RE = re.compile(r'(?:(?<=[.!?;])|(?<=[.!?;]["\')\]]))\s+(?=["\'(\[]?[A-Z0-9])')
HAS_LATIN = re.compile(r"[A-Za-z]{2,}")
# 简单的繁转简兜底（模型偶尔混入繁体）
T2S = str.maketrans(
    "們這個為來時會說對們裡麼還沒過們後點長開關門問間現發經東車馬見話語讀寫書學認識電腦網頁體驗應該機會國際錢買賣頭臉聽親愛給讓從無與號樣當實際覺得歡難題變遠進運動強權據導準備選擇處理請帶將嗎啊們隻雙種內務級複雜製觀邊幾區員場戰爭術結構廣義節輕鬆蘇聯條總統邏輯係統類態雖並範圍標誌記錄錯誤畫圖確認歷史線傳聲響顯示設計資訊訊息環境價値値衛星專業務氣勢產協議殺術藝傷獨島遊戲戲劇夠圓滿細節順稱讚嚴庫劃層軟硬碟鍵盤擊緊張廠飛龍鳥魚雲風熱氣候氧壓鐵銀銅黃藍綠紅紙張筆創財貨幣價",
    "们这个为来时会说对们里么还没过们后点长开关门问间现发经东车马见话语读写书学认识电脑网页体验应该机会国际钱买卖头脸听亲爱给让从无与号样当实际觉得欢难题变远进运动强权据导准备选择处理请带将吗啊们只双种内务级复杂制观边几区员场战争术结构广义节轻松苏联条总统逻辑系统类态虽并范围标志记录错误画图确认历史线传声响显示设计资讯讯息环境价值值卫星专业务气势产协议杀术艺伤独岛游戏戏剧够圆满细节顺称赞严库划层软硬碟键盘击紧张厂飞龙鸟鱼云风热气候氧压铁银铜黄蓝绿红纸张笔创财货币价",
)


def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = [p.strip() for p in SENT_RE.split(text) if p.strip()]
    res = []
    for p in parts:
        # 过长的句子按逗号再切，避免超出模型长度
        while len(p) > 400:
            cut = p.rfind(", ", 0, 400)
            if cut < 100:
                cut = p.rfind(" ", 0, 400)
            if cut < 50:
                cut = 400
            res.append(p[: cut + 1].strip())
            p = p[cut + 1 :].strip()
        if p:
            res.append(p)
    return res


def main():
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        import ctranslate2
        import sentencepiece as spm

        threads = max(1, min(4, (os.cpu_count() or 2) // 2))
        tr = ctranslate2.Translator(MODEL, device="cpu", compute_type="int8", inter_threads=1, intra_threads=threads)
        sp_src = spm.SentencePieceProcessor(model_file=os.path.join(MODEL, "source.spm"))
        sp_tgt = spm.SentencePieceProcessor(model_file=os.path.join(MODEL, "target.spm"))
    except Exception as e:
        out({"ready": False, "error": "%s: %s" % (type(e).__name__, e)})
        return 2
    out({"ready": True, "engine": "opus-mt-en-zh (CTranslate2 int8)", "threads": threads})

    cache = {}

    def translate_sents(sents):
        todo = [s for s in dict.fromkeys(sents) if s not in cache]
        if todo:
            batch = [[LANG_TOKEN] + sp_src.encode(s, out_type=str) + ["</s>"] for s in todo]
            rs = tr.translate_batch(batch, beam_size=2, max_batch_size=16, max_decoding_length=256,
                                    repetition_penalty=1.1, no_repeat_ngram_size=4)
            for s, r in zip(todo, rs):
                toks = [t for t in r.hypotheses[0] if not (t.startswith(">>") and t.endswith("<<")) and t not in ("</s>", "<unk>", "<pad>")]
                zh = sp_tgt.decode(toks).strip().translate(T2S)
                if len(cache) > 5000:
                    cache.clear()
                cache[s] = zh
        return [cache[s] for s in sents]

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        rid = None
        try:
            req = json.loads(line)
            rid = req.get("id")
            if req.get("cmd") == "quit":
                break
            if req.get("cmd") == "ping":
                out({"id": rid, "ok": True})
                continue
            texts = req.get("texts") or []
            results = []
            for t in texts:
                t = t if isinstance(t, str) else str(t)
                if not HAS_LATIN.search(t):
                    results.append(t)
                    continue
                sents = split_sentences(t)
                zh = translate_sents(sents)
                results.append("".join(zh))
            out({"id": rid, "ok": True, "results": results})
        except Exception as e:
            out({"id": rid, "ok": False, "error": "%s: %s" % (type(e).__name__, e)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
