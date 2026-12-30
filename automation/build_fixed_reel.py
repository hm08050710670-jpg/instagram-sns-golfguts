# -*- coding: utf-8 -*-
"""
日付指定の「固定投稿」リール（挨拶・営業案内など、ニュースに差し替えない投稿）を生成して schedule.json に登録する。

  python3 automation/build_fixed_reel.py automation/fixed_specs.json [id ...]

- spec の形式は stock_specs.json と同じ ＋ "date"（投稿日 YYYY-MM-DD）。画像内の日付は date から入れる
- docs/posts/<id>.mp4 と <id>_cover.jpg に書き出し、schedule.json の同 id の記録を置き換える（posted 済みは触らない）
- approved は True、approved_by は spec["approved_by"]（依頼者の指示日時を書く）。指紋（integrity）も記録する
- レコードに "fixed": true を付ける。news_job.py はこの日のニュース draft／approve を拒否する
  （2026-12-30 依頼者指示：12/31 は年末の挨拶、1/1 は新年の挨拶＋「営業は1月5日10時から」。1/2 以降はニュースに戻す）
"""
import json, os, sys, subprocess, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHED = os.path.join(ROOT, "automation", "schedule.json")
IMG = os.path.join(ROOT, "images")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import integrity

def build_greeting(spec):
    """template: "greeting" → images/reel_greeting.py（中央ぞろえ・20秒・バナーなし。2026-12-30 依頼者指示「もっと動画で丁寧に」）"""
    sid, d = spec["id"], spec["date"]
    os.chdir(IMG)
    g = dict(spec["greeting"], date=d)
    json.dump(g, open("_fixed_greeting.json", "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "reel_greeting.py", "_fixed_greeting.json", f"out/{sid}.mp4", f"out/{sid}_cover.png"], check=True)
    os.remove("_fixed_greeting.json")
    from PIL import Image
    Image.open(f"out/{sid}_cover.png").convert("RGB").save(f"../docs/posts/{sid}_cover.jpg", quality=90)
    shutil.copy(f"out/{sid}.mp4", f"../docs/posts/{sid}.mp4")

def build(spec):
    sid, d = spec["id"], spec["date"]
    if spec.get("template") == "greeting":
        build_greeting(spec)
        rec = {"date": d, "kind": "reel", "label": spec["title_label"], "images": [f"{sid}.mp4", f"{sid}_cover.jpg"],
               "caption": spec["caption"], "hashtags": spec["hashtags"], "needs_hori": False, "approved": True,
               "approved_by": spec.get("approved_by", "依頼者指示"), "status": "pending", "ig_media_id": "", "posted_at": "",
               "fixed": True}
        integrity.stamp_approval(rec, "依頼者", spec.get("approved_by", "依頼者指示"))
        return rec
    os.chdir(IMG)
    card = dict(spec["card"], eyebrow=d.replace("-", "."))
    cover = dict(card, type="newscard", file=f"{sid}_cover.png", label=spec["label"])
    json.dump([cover], open("_fixed_cover.json", "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "hero.py", "_fixed_cover.json"], check=True); os.remove("_fixed_cover.json")
    from PIL import Image
    Image.open(f"out/{sid}_cover.png").convert("RGB").save(f"../docs/posts/{sid}_cover.jpg", quality=90)
    reel_spec = {"date": d, "label": spec["label"], "card": card, "detail": spec["detail"],
                 "cta_pill": spec.get("cta_pill", "初回スイングdock｜目安60分")}
    if spec.get("banner"): reel_spec["banner"] = spec["banner"]
    json.dump(reel_spec, open("_fixed_reel.json", "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "reel_news.py", "_fixed_reel.json", f"out/{sid}.mp4"], check=True); os.remove("_fixed_reel.json")
    shutil.copy(f"out/{sid}.mp4", f"../docs/posts/{sid}.mp4")
    rec = {"date": d, "kind": "reel", "label": spec["title_label"], "images": [f"{sid}.mp4", f"{sid}_cover.jpg"],
           "caption": spec["caption"], "hashtags": spec["hashtags"], "needs_hori": False, "approved": True,
           "approved_by": spec.get("approved_by", "依頼者指示"), "status": "pending", "ig_media_id": "", "posted_at": "",
           "fixed": True}
    integrity.stamp_approval(rec, "依頼者", spec.get("approved_by", "依頼者指示"))
    return rec

if __name__ == "__main__":
    specs = json.load(open(sys.argv[1], encoding="utf-8"))
    only = set(sys.argv[2:])
    S = json.load(open(SCHED, encoding="utf-8"))
    for sp in specs:
        if only and sp["id"] not in only: continue
        rec = build(sp)
        S = [r for r in S if not (r["images"] and r["images"][0] == rec["images"][0] and r["status"] != "posted")] + [rec]
        print("registered:", rec["date"], rec["label"])
    S.sort(key=lambda r: (r["date"] == "stock", r["date"], r.get("slot", "noon")))
    json.dump(S, open(SCHED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
