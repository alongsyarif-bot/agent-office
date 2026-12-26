"""Daus - the video maker. Renders a 1080x1920 vertical Short in a cute voxel-people style."""
import asyncio
import math
import random
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 8
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
VOICE = "id-ID-ArdiNeural"

SKINS = [(247, 190, 140), (235, 165, 115), (205, 140, 95), (250, 205, 165)]
HAIRS = [(40, 35, 40), (230, 120, 70), (120, 70, 40), (235, 200, 120), (60, 50, 70)]
SHIRTS = [(90, 170, 90), (240, 220, 90), (110, 120, 220), (230, 230, 240), (240, 130, 150), (70, 190, 190)]
PANTS = [(60, 70, 130), (90, 70, 140), (70, 70, 80), (150, 110, 80)]


def font(size):
    return ImageFont.truetype(FONT_BOLD, size)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def draw_person(d, cx, cy, s, skin, hair, shirt, pants, bob=0.0, cap=False, jacket=None):
    """Blocky person, feet at (cx, cy)."""
    y = cy - bob
    lw, lh = 12 * s, 16 * s
    for dx in (-10 * s, 10 * s):  # legs
        d.rectangle([cx + dx - lw / 2, y - lh, cx + dx + lw / 2, y], fill=pants)
    bw, bh = 44 * s, 34 * s
    body = jacket or shirt
    d.rectangle([cx - bw / 2, y - lh - bh, cx + bw / 2, y - lh], fill=body)
    d.rectangle([cx - bw / 2, y - lh - 6 * s, cx + bw / 2, y - lh], fill=shade(body, 0.8))
    for dx in (-bw / 2 - 7 * s, bw / 2 + 1 * s):  # arms
        d.rectangle([cx + dx, y - lh - bh + 3 * s, cx + dx + 6 * s, y - lh - 8 * s], fill=skin)
    hw = 50 * s
    top = y - lh - bh - hw
    d.rectangle([cx - hw / 2, top, cx + hw / 2, top + hw], fill=skin)
    d.rectangle([cx - hw / 2, top + hw * .82, cx + hw / 2, top + hw], fill=shade(skin, 0.9))
    d.rectangle([cx - hw / 2 - 2 * s, top - 4 * s, cx + hw / 2 + 2 * s, top + 14 * s], fill=hair)
    if cap:
        d.rectangle([cx - hw / 2 - 3 * s, top - 8 * s, cx + hw / 2 + 3 * s, top + 8 * s], fill=(30, 30, 30))
        d.rectangle([cx - hw / 2 - 3 * s, top + 4 * s, cx + hw / 2 + 10 * s, top + 10 * s], fill=(20, 20, 20))
    else:
        d.rectangle([cx - hw / 2 - 2 * s, top, cx - hw / 2 + 6 * s, top + 24 * s], fill=hair)
        d.rectangle([cx + hw / 2 - 6 * s, top, cx + hw / 2 + 2 * s, top + 24 * s], fill=hair)
    ey = top + hw * .5
    for dx in (-11 * s, 11 * s):
        d.rectangle([cx + dx - 3 * s, ey - 3 * s, cx + dx + 3 * s, ey + 3 * s], fill=(35, 30, 30))
    d.rectangle([cx - 5 * s, ey + 13 * s, cx + 5 * s, ey + 16 * s], fill=(150, 70, 60))


def crowd(seed, n=26):
    rnd = random.Random(seed)
    people = []
    for i in range(n):
        ang = rnd.random() * math.tau
        r = math.sqrt(rnd.random()) * 330
        people.append(dict(x=540 + math.cos(ang) * r * 1.15, y=640 + math.sin(ang) * r * 0.65,
                           skin=rnd.choice(SKINS), hair=rnd.choice(HAIRS), shirt=rnd.choice(SHIRTS),
                           pants=rnd.choice(PANTS), ph=rnd.random() * 6.28))
    people.sort(key=lambda p: p["y"])
    return people


def wrap_segments(text, fnt, max_w, d):
    """Split into lines of (word, highlighted) tuples, honouring *highlight* markers."""
    words = []
    for tok in re.split(r"(\*[^*]+\*)", text):
        if not tok:
            continue
        hl = tok.startswith("*")
        for w in tok.strip("*").split():
            words.append((w, hl))
    lines, cur, cw = [], [], 0
    sp = d.textlength(" ", font=fnt)
    for w, hl in words:
        ww = d.textlength(w, font=fnt)
        if cur and cw + sp + ww > max_w:
            lines.append(cur)
            cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append((w, hl))
    if cur:
        lines.append(cur)
    return lines


def draw_caption(img, text):
    d = ImageDraw.Draw(img, "RGBA")
    fnt = font(66)
    lines = wrap_segments(text, fnt, 800, d)
    lh = 88
    bh = lh * len(lines) + 50
    top = 1370
    d.rounded_rectangle([90, top, W - 90, top + bh], 34, fill=(58, 38, 22, 235))
    sp = d.textlength(" ", font=fnt)
    for i, line in enumerate(lines):
        tw = sum(d.textlength(w, font=fnt) for w, _ in line) + sp * (len(line) - 1)
        x = (W - tw) / 2
        for w, hl in line:
            d.text((x, top + 25 + i * lh), w, font=fnt, fill=(255, 170, 55) if hl else (255, 255, 255))
            x += d.textlength(w, font=fnt) + sp


def draw_hud(img, label, counter):
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([110, 150, W - 110, 250], 50, fill=(58, 38, 22, 235))
    d.ellipse([125, 160, 205, 240], fill=(235, 150, 40))
    d.text((165, 200), "K", font=font(48), fill=(255, 235, 170), anchor="mm")
    d.text((235, 200), counter, font=font(54), fill=(255, 190, 60), anchor="lm")
    d.text((W - 140, 200), label, font=font(40), fill=(255, 255, 255), anchor="rm")


def render_frame(scene_text, label, counter, t, seed, host_pose=0):
    img = Image.new("RGB", (W, H), (150, 190, 80))
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(0, H, 6):  # subtle vertical gradient
        a = int(40 * y / H)
        d.rectangle([0, y, W, y + 6], fill=(30, 60, 20, a))
    d.polygon([(0, 80), (W, 0), (W, 60), (0, 140)], fill=(235, 235, 225))  # road line like the ref
    d.polygon([(W * .55, 0), (W, 0), (W, 120)], fill=(70, 75, 85))
    d.ellipse([60, 330, W - 60, 1120], fill=(130, 170, 70, 120))
    for p in crowd(seed):
        bob = abs(math.sin(t * 5 + p["ph"])) * 10
        draw_person(d, p["x"], p["y"], 1.25, p["skin"], p["hair"], p["shirt"], p["pants"], bob)
    # host: red jacket + black cap (the manager look)
    draw_person(d, 640, 1230, 1.7, SKINS[0], (30, 30, 30), (200, 60, 60), (40, 40, 50),
                bob=abs(math.sin(t * 4)) * 8, cap=True, jacket=(210, 55, 70))
    draw_hud(img, label, counter)
    draw_caption(img, scene_text)
    return img


async def _tts_edge(text, out):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate="+4%").save(str(out))


def synth(text, out_base: Path):
    """Return audio path. Tries natural edge-tts voice, falls back to espeak-ng."""
    clean = text.replace("*", "")
    mp3 = out_base.with_suffix(".mp3")
    try:
        asyncio.run(asyncio.wait_for(_tts_edge(clean, mp3), 25))
        if mp3.exists() and mp3.stat().st_size > 1000:
            return mp3, "edge-tts"
    except Exception:
        pass
    wav = out_base.with_suffix(".wav")
    subprocess.run(["espeak-ng", "-v", "id", "-s", "150", "-p", "55", "-w", str(wav), clean], check=True)
    return wav, "espeak-ng"


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def make_video(script, out_dir: Path, number: int, log=lambda m: None):
    """script: dict(hook, lines, outro). Returns dict(path, seconds, voice)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)
    scenes = [script["hook"]] + script["lines"] + [script["outro"]]
    voice_used, audios, durs = "", [], []
    for i, text in enumerate(scenes):
        log(f"Recording voice for scene {i + 1}/{len(scenes)}")
        a, voice_used = synth(text, work / f"a{i}")
        audios.append(a)
        durs.append(duration(a) + 0.35)
    # concat audio with padding
    lst = work / "audio.txt"
    padded = []
    for i, (a, dur) in enumerate(zip(audios, durs)):
        p = work / f"p{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-af", "apad", "-t", f"{dur:.3f}",
                        "-ar", "44100", "-ac", "1", str(p)], check=True)
        padded.append(p)
    lst.write_text("".join(f"file '{p.name}'\n" for p in padded))
    audio = work / "voice.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(audio)], check=True)
    total = sum(durs)
    # frames
    log("Drawing animation frames")
    idx = 0
    for si, (text, dur) in enumerate(zip(scenes, durs)):
        label = "FAKTA UNIK" if si not in (0,) else "TAHUKAH KAMU?"
        n = max(1, int(dur * FPS))
        for f in range(n):
            t = f / FPS + si * 0.7
            render_frame(text, label, f"{number:,}".replace(",", "."), t, seed=si * 7 + number).save(
                work / f"f{idx:05d}.jpg", quality=88)
            idx += 1
    out = out_dir / "video.mp4"
    log("Assembling video with ffmpeg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(work / "f%05d.jpg"),
                    "-i", str(audio), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    # thumbnail
    render_frame(script["hook"], "FAKTA UNIK", f"{number:,}".replace(",", "."), 0.2, seed=number).save(
        out_dir / "thumbnail.jpg", quality=90)
    for f in work.glob("f*.jpg"):
        f.unlink()
    return {"path": str(out), "seconds": round(total, 1), "voice": voice_used}
