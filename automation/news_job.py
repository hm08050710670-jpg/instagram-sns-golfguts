# -*- coding: utf-8 -*-
"""
毎朝のニュース投稿ジョブの補助スクリプト。

  python3 news_job.py draft candidate.json   # 候補（下書き）を登録：画像生成＋ docs/posts へ書き出し＋ news_candidate.json 保存
  python3 news_job.py approve                # 候補を当日の投稿として承認（既存の当日分：承認済みは同日 18:00 枠 slot:"evening" へ、未承認はストックへ退避）
  python3 news_job.py approve auto           # 同上（依頼者の OK なしの自動承認。2026-11-26 依頼者決定。approved_by に「自動承認」と記録）
  python3 news_job.py discard                # 候補（未承認）を破棄
  python3 news_job.py cancel                 # 承認済みの当日ニュースを取り消す（レコード削除。18:00 枠／保留に動かした当日分があれば 12:00 枠に戻す）

candidate.json の形式:
{
  "date": "2026-10-23",
  "label": "ニュース｜...",
  "card": {  # 1枚目（newscard）
    "eyebrow": "2026.10.23", "title": "見出し（\\nで改行）", "sub": "1〜2文", "source": "媒体名 日付", "cta": "続きは→"
  },
  "detail": {  # 2枚目（list）
    "head": "見出し", "sub": "説明", "bullets": ["事実1","事実2","事実3"], "cta": "一言"
  },
  "caption": "...（出典URLを含む）", "hashtags": "#..."
}
"""
import json, os, sys, subprocess, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHED = os.path.join(ROOT, "automation", "schedule.json")
CAND = os.path.join(ROOT, "automation", "news_candidate.json")

def load(): return json.load(open(SCHED, encoding="utf-8"))
def save(S): json.dump(S, open(SCHED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def fixed_block(d):
    """その日に固定投稿（fixed: true。挨拶・営業案内など、build_fixed_reel.py で登録）があればそのレコードを返す。
    固定投稿の日はニュースを作らない（2026-12-30 依頼者指示：12/31 年末挨拶・1/1 新年挨拶。1/2 以降は通常どおりニュース）"""
    for r in load():
        if r["date"] == d and r.get("fixed") and r["status"] != "posted" and r.get("slot", "noon") == "noon":
            return r
    return None

def draft(path):
    c = json.load(open(path, encoding="utf-8"))
    d = c["date"]; tag = "news_" + d.replace("-", "")[4:]
    fx = fixed_block(d)
    if fx: raise SystemExit(f"中止: {d} は固定投稿の日（{fx['label']}）。ニュースは作らない（依頼者指示）")
    # 同じ日付のファイル名が、既に承認済み（指紋記録あり）の投稿に使われていたら別名にする。
    # 上書きすると承認済み投稿の指紋照合（integrity）が失敗し、昼の投稿が止まる（2026-10-23 確認：10/23 は事前承認済みのニュースが同名だった）
    used = {f for r in load() for f in r.get("images", [])}
    base = tag; n = 0
    while any(x in used for x in (f"{tag}_reel.mp4", f"{tag}_01.jpg", f"{tag}.jpg")):
        n += 1; tag = base + "bcdefg"[n - 1]
    if tag != base: print("ファイル名の衝突を回避:", base, "→", tag)
    # 画像内の日付は必ず投稿日（c["date"]）から生成する（原稿側の eyebrow は無視）
    card = dict(c["card"], type="newscard", file=f"{tag}_01.png", label="ゴルフニュース", page=1, total=2, eyebrow=d.replace("-", "."))
    detail = dict(c["detail"], type="list", file=f"{tag}.png", label="ゴルフニュース", page=2, total=2)
    os.chdir(os.path.join(ROOT, "images"))
    json.dump([card], open("_cand_hero.json", "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "hero.py", "_cand_hero.json"], check=True)
    import importlib.util
    sm = importlib.util.spec_from_file_location("m", "make_post_images.py"); m = importlib.util.module_from_spec(sm); sm.loader.exec_module(m)
    im = m.RENDER["list"](detail); im.save("out/" + detail["file"], optimize=True)
    im.convert("RGB").save("../docs/posts/" + detail["file"].replace(".png", ".jpg"), quality=90)
    # リール版（BGM付き）も生成
    reel_out = f"out/{tag}_reel.mp4"
    # 左上のピルは短い「ゴルフニュース」固定（長い label だと右上のロゴと重なる。2026-10-22 確認）。schedule 側の label は c["label"] のまま
    json.dump(dict(c, date=d, label=c.get("pill_label", "ゴルフニュース")), open("_cand_reel.json", "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, "reel_news.py", "_cand_reel.json", reel_out], check=True)
    os.remove("_cand_reel.json")
    import shutil; shutil.copy(reel_out, "../docs/posts/" + os.path.basename(reel_out))
    P = json.load(open("posts.json", encoding="utf-8"))
    P = [p for p in P if p["file"] not in (card["file"], detail["file"])] + [card, detail]
    json.dump(P, open("posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.remove("_cand_hero.json")
    rec = {"date": d, "kind": "carousel", "label": c["label"], "images": [f"{tag}_01.jpg", f"{tag}.jpg"],
           "caption": c["caption"], "hashtags": c["hashtags"], "needs_hori": False, "approved": False,
           "approved_by": "", "status": "pending", "ig_media_id": "", "posted_at": "", "sources": c.get("sources", [])}
    # 依頼者決定（2026-10-20 20:57）：ニュースはリールのみ（カルーセルは出さない）。12:00 枠に1本
    reel = dict(rec, kind="reel", label=c["label"] + "（リール）", images=[f"{tag}_reel.mp4", f"{tag}_01.jpg"])
    json.dump(reel, open(CAND, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("候補を保存:", CAND); print("リール:", reel["images"], "（カバー画像 =", reel["images"][1], "）")

def approve(auto=False):
    c = json.load(open(CAND, encoding="utf-8")); S = load()
    recs = [c["carousel"], c["reel"]] if "carousel" in c else [c]
    d = recs[0]["date"]
    fx = fixed_block(d)
    if fx: raise SystemExit(f"中止: {d} は固定投稿の日（{fx['label']}）。ニュースで上書きしない（依頼者指示）。候補は discard で破棄")
    for r in S:
        # 当日の昼枠の既存投稿はすべて当日から外す（全投稿がリール化された 2026-10-20 以降、kind による除外は行わない。
        # 除外すると下の絞り込みで承認済みの当日分が消えてしまう）
        if r["date"] == d and r["status"] != "posted" and r.get("slot", "noon") == "noon":
            if r.get("approved"):
                # 承認済みの予定リール（依頼者が日付を指定したもの）は同じ日の 18:00 枠（slot:"evening"）へ。
                # ニュースは 12:00、指定リールは 18:00 で、その日は2本出す（2026-11-26 依頼者決定「その日は2こ出す設定で大丈夫」）。
                # 18:00 枠が既に埋まっている場合だけ保留（date:"hold"）へ（2026-11-09 の扱い。自動では出ない）
                if not any(x["date"] == d and x.get("slot") == "evening" and x["status"] != "posted" for x in S):
                    r["slot"] = "evening"; r["evening_from_news"] = d
                    print("既存の当日分（承認済み）を 18:00 枠へ:", r["label"])
                else:
                    r["held_from"] = d; r["date"] = "hold"
                    print("既存の当日分（承認済み）を保留へ（18:00 枠も埋まっているため）:", r["label"])
                continue
            r["date"] = "stock"; r["label"] = "【ストック】" + r["label"].replace("【ストック】", "")
            print("既存の当日分をストックへ退避:", r["label"])
    now = dt.datetime.now().strftime('%Y-%m-%d %H:%M')
    stamp = f"自動承認（定期タスク {now}。2026-11-26 依頼者決定）" if auto else f"依頼者（{now} OK）"
    for r in recs: r["approved"] = True; r["approved_by"] = stamp
    # Instagram 2.0 段階1：承認したファイルの指紋を記録（投稿直前に照合される）
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import integrity
    for r in recs: integrity.stamp_approval(r, "定期タスク" if auto else "依頼者", "毎朝の定期タスクが自動承認（2026-11-26 依頼者決定）" if auto else "Claude定期タスクのチャットで「OK」")
    # 当日 12:00 枠の残り（未承認→上でストックへ移動済みのはず）を外してニュースを入れる。18:00 枠へ移した指定リールは残す
    S = [r for r in S if not (r["date"] == d and r["status"] != "posted" and r.get("slot", "noon") == "noon")] + recs
    S.sort(key=lambda r: (r["date"] == "stock", r["date"], r.get("slot", "noon")))
    save(S); os.remove(CAND); print("承認:", d, [r["label"] for r in recs])

def discard():
    if os.path.exists(CAND): os.remove(CAND)
    print("候補を破棄")

def cancel(d=None):
    """承認済みの当日ニュースを取り消す（依頼者が 11:45 までに「今日はなし」と返した場合）。
    当日のニュースレコードを削除し、approve で保留（hold）に入れた当日分があれば当日に戻す。残りは publish.py のフォールバック（ストック）が出る"""
    d = d or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d")  # JST
    S = load(); gone = [r for r in S if r["date"] == d and r["status"] != "posted" and r["label"].startswith("ニュース｜")]
    if not gone: print("取り消す当日ニュースなし:", d); return
    S = [r for r in S if r not in gone]
    for r in S:
        if r["date"] == "hold" and r.get("held_from") == d:
            r["date"] = d; r.pop("held_from", None); print("保留から当日に戻す:", r["label"])
        if r["date"] == d and r.get("evening_from_news") == d and r["status"] != "posted":
            r.pop("slot", None); r.pop("evening_from_news", None); print("18:00 枠から 12:00 枠に戻す:", r["label"])
    save(S); print("取り消し:", d, [r["label"] for r in gone])

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "draft": draft(sys.argv[2])
    elif cmd == "approve": approve(auto=(len(sys.argv) > 2 and sys.argv[2] == "auto"))
    elif cmd == "discard": discard()
    elif cmd == "cancel": cancel(sys.argv[2] if len(sys.argv) > 2 else None)
    else: raise SystemExit("usage: draft <json> | approve [auto] | discard | cancel [date]")
