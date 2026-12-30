# -*- coding: utf-8 -*-
"""
ご挨拶専用のリール（1080x1920・9:16・20秒・BGM付き）。ニュースの型（ラベル・箇条書き・体験予約バナー）は使わず、
中央ぞろえの明朝体の文章が1行ずつゆっくり現れる、落ち着いた演出にする（2026-12-30 依頼者指示「もっと動画で丁寧に」）。

使い方: cd images && python3 reel_greeting.py spec.json out/greeting_MMDD.mp4 [out/greeting_MMDD_cover.png]

spec:
{
  "date": "2026-12-31",
  "title": ["本年も", "大変お世話に", "なりました"],              # 場面2：主題（明朝・大）
  "message": ["本年も格別のご愛顧を賜り、", "心より御礼申し上げます。"],  # 場面2：本文
  "info_label": "年始の営業のご案内", "info_main": "1月5日（月）10:00より", "info_sub": "新年のご予約も承っております",  # 場面3
  "closing": ["どうぞ良いお年を", "お迎えください。"], "signature": "GOLF GUTS スタッフ一同",   # 場面4
  "bgm": "bgm_02_connectedness.mp3"   # 任意。無ければ日付でローテーション
}
構成（20秒）: 0-4s ロゴ → 4-10.5s 主題＋本文 → 10.5-15.5s 営業のご案内 → 15.5-20s 結び＋署名＋ロゴ
配色は現行5色のみ。写真・イラスト・肖像は使わない。
"""
import json, os, sys, subprocess, importlib.util, glob
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sm = importlib.util.spec_from_file_location("m", os.path.join(HERE, "make_post_images.py"))
m = importlib.util.module_from_spec(sm); sm.loader.exec_module(m)
W, H, FPS, SEC = 1080, 1920, 30, 20
BG, CARD, INK, SUB, SAGE, LINE = m.BG, m.CARD, m.INK, m.SUB, m.SAGE, m.LINE
LOGO_FULL = os.path.join(HERE, "..", "photos", "logo", "golfguts_logo_brown.png")
LOGO_WORD = os.path.join(HERE, "..", "photos", "logo", "golfguts_wordmark_brown.png")
BGM_DIR = os.path.join(HERE, "..", "photos", "audio")
BGM_GAIN_DB = -14

def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def rgb(c):
    return Image.new("RGB", (1, 1), c).getpixel((0, 0))

def blend(a, b, t):
    a, b = rgb(a), rgb(b); return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def logo(path, h):
    lg = Image.open(path).convert("RGBA"); lg = lg.crop(lg.getbbox())
    return lg.resize((round(lg.width * h / lg.height), h), Image.LANCZOS)

def paste_alpha(im, lg, x, y, a):
    if a <= 0: return
    l = lg.copy(); al = l.getchannel("A").point(lambda v: int(v * a)); l.putalpha(al); im.paste(l, (int(x), int(y)), l)

def center_text(d, y, text, f, fill):
    tw = d.textlength(text, font=f); d.text(((W - tw) / 2, y), text, font=f, fill=fill)

def backdrop(w=W, h=H):
    """ベージュ地に、やわらかい円を2つ（サンドベージュ）。静止。"""
    im = Image.new("RGB", (w, h), BG); d = ImageDraw.Draw(im)
    d.ellipse([w - 520, -260, w + 300, 560], fill=CARD)
    d.ellipse([-340, h - 420, 380, h + 300], fill=CARD)
    return im

def rise(d, y, text, f, t, color=INK, dy=28):
    """t: 0→1 でフェードしながら少し上がる（中央ぞろえ）"""
    if t <= 0: return
    center_text(d, y + (1 - t) * dy, text, f, blend(BG, color, t))

def scene_logo(d, im, s, a):
    lg = logo(LOGO_FULL, 150)
    t = ease((s - 0.4) / 1.2)
    paste_alpha(im, lg, (W - lg.width) / 2, 880 - lg.height / 2 + (1 - t) * 20, t * a)
    tl = ease((s - 1.6) / 0.8)
    if tl > 0:
        d.line([W / 2 - 60 * tl, 1000, W / 2 + 60 * tl, 1000], fill=blend(BG, SAGE, a), width=3)

def scene_main(spec, d, s, a):
    title = spec["title"]; msg = spec.get("message", [])
    size = 104 if max(len(x) for x in title) <= 6 else 92
    f = m.serif(size, "Bold"); lh = size + 34
    total = len(title) * lh + 110 + len(msg) * 62
    y = (H - total) / 2 - 40
    for i, ln in enumerate(title):
        t = ease((s - 0.3 - i * 0.7) / 0.9) * a
        rise(d, y, ln, f, t); y += lh
    tl = ease((s - 0.3 - len(title) * 0.7) / 0.6) * a
    if tl > 0: d.line([W / 2 - 70 * tl, y + 36, W / 2 + 70 * tl, y + 36], fill=blend(BG, SAGE, tl), width=3)
    y += 110
    for i, ln in enumerate(msg):
        t = ease((s - 1.2 - len(title) * 0.7 - i * 0.5) / 0.8) * a
        rise(d, y, ln, m.sans(42), t, INK, 18); y += 62

def scene_info(spec, d, s, a):
    t1 = ease((s - 0.2) / 0.8) * a; t2 = ease((s - 0.9) / 0.9) * a; t3 = ease((s - 1.7) / 0.8) * a
    rise(d, 760, spec.get("info_label", ""), m.sans(38, "Bold"), t1, SAGE, 16)
    rise(d, 850, spec.get("info_main", ""), m.serif(96, "Bold"), t2, INK, 24)
    if t2 > 0: d.line([W / 2 - 70 * t2, 1016, W / 2 + 70 * t2, 1016], fill=blend(BG, SAGE, t2), width=3)
    rise(d, 1062, spec.get("info_sub", ""), m.sans(40), t3, SUB, 16)

def scene_close(spec, d, im, s, a):
    lines = spec.get("closing", []); f = m.serif(72, "Bold"); lh = 110
    y = 720
    for i, ln in enumerate(lines):
        t = ease((s - 0.3 - i * 0.7) / 0.9) * a
        rise(d, y, ln, f, t); y += lh
    ts = ease((s - 0.3 - len(lines) * 0.7) / 0.8) * a
    rise(d, y + 40, spec.get("signature", ""), m.sans(38), ts, SUB, 14)
    lg = logo(LOGO_WORD, 44)
    tl = ease((s - 1.0 - len(lines) * 0.7) / 0.8) * a
    paste_alpha(im, lg, (W - lg.width) / 2, H - 230, tl)

# 場面の区切り（秒）とクロスフェード幅
CUTS = [(0, 4.0), (4.0, 10.5), (10.5, 15.5), (15.5, SEC)]
XF = 0.7

def alpha_in_scene(s, start, end, first=False, last=False):
    a = 1.0
    if not first: a = min(a, ease((s - start) / XF))
    if not last: a = min(a, ease((end - s) / XF))
    return max(0.0, a)

def frame(spec, s):
    im = backdrop(); d = ImageDraw.Draw(im)
    for k, (st, en) in enumerate(CUTS):
        if st - XF <= s <= en + XF:
            a = alpha_in_scene(s, st, en, first=(k == 0), last=(k == len(CUTS) - 1))
            if a <= 0: continue
            ls = s - st
            if k == 0: scene_logo(d, im, ls, a)
            elif k == 1: scene_main(spec, d, ls, a)
            elif k == 2: scene_info(spec, d, ls, a)
            else: scene_close(spec, d, im, ls, a)
    return im

def cover(spec, out):
    """カバー（1080x1350・4:5）。ロゴ＋主題＋本文＋営業のご案内を中央ぞろえで"""
    CW, CH = 1080, 1350
    im = backdrop(CW, CH); d = ImageDraw.Draw(im)
    lg = logo(LOGO_FULL, 96); im.paste(lg, (int((CW - lg.width) / 2), 120), lg)
    title = spec["title"]; size = 104 if max(len(x) for x in title) <= 6 else 92
    f = m.serif(size, "Bold"); lh = size + 30
    y = 330
    for ln in title:
        tw = d.textlength(ln, font=f); d.text(((CW - tw) / 2, y), ln, font=f, fill=INK); y += lh
    d.line([CW / 2 - 70, y + 30, CW / 2 + 70, y + 30], fill=SAGE, width=3); y += 90
    for ln in spec.get("message", []):
        tw = d.textlength(ln, font=m.sans(40)); d.text(((CW - tw) / 2, y), ln, font=m.sans(40), fill=INK); y += 60
    # 営業のご案内
    y = CH - 300
    for txt, fnt, col in [(spec.get("info_label", ""), m.sans(32, "Bold"), SAGE), (spec.get("info_main", ""), m.serif(64, "Bold"), INK)]:
        tw = d.textlength(txt, font=fnt); d.text(((CW - tw) / 2, y), txt, font=fnt, fill=col); y += 54 if col == SAGE else 90
    d.text((64, CH - 70), spec.get("date", "").replace("-", "."), font=m.sans(28), fill=SUB)
    im.save(out, optimize=True); return out

def pick_bgm(spec):
    if spec.get("bgm"): return os.path.join(BGM_DIR, spec["bgm"])
    files = sorted(glob.glob(os.path.join(BGM_DIR, "*.mp3")))
    return files[sum(map(ord, spec.get("date", ""))) % len(files)] if files else None

def render(spec, out, bgm=None, seconds=SEC):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if bgm:
        cmd += ["-stream_loop", "-1", "-i", bgm,
                "-filter_complex", f"[1:a]volume={BGM_GAIN_DB}dB,afade=t=in:st=0:d=1.5,afade=t=out:st={seconds-2.5}:d=2.5[a]",
                "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "128k", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1", "-movflags", "+faststart", "-r", str(FPS), "-t", str(seconds), out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(seconds * FPS):
        s = i / FPS; im = frame(spec, s)
        if s > seconds - 0.8:
            k = (seconds - s) / 0.8; im = Image.blend(Image.new("RGB", (W, H), BG), im, k)
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]
    bgm = pick_bgm(spec)
    render(spec, out, bgm=bgm)
    if len(sys.argv) > 3: cover(spec, sys.argv[3])
    print("wrote", out, "bgm:", os.path.basename(bgm) if bgm else "none")
