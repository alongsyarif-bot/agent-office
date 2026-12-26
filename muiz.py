"""Muiz - the content creator. Writes the Indonesian script, title, description and tags."""
import json
import os
import re

import requests

from topics import TOPICS

TAGS = ["fakta unik", "fakta menarik", "tahukah kamu", "shorts", "edukasi", "trivia", "fakta"]


def _bank(used):
    for t in TOPICS:
        if t["topic"] not in used:
            return t
    return TOPICS[len(used) % len(TOPICS)]  # all used: recycle


def _gemini(used):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    prompt = (
        "Kamu penulis konten YouTube Shorts berbahasa Indonesia, niche fakta unik/edukasi, tanpa wajah. "
        "Buat SATU naskah fakta yang akurat dan belum pernah dibahas: " + "; ".join(used[-30:]) + ". "
        "Total narasi maksimal 45 detik (sekitar 90 kata). Tandai 1-2 kata penting dengan *tanda bintang*. "
        'Balas HANYA JSON: {"topic":"","hook":"","lines":["",""],"outro":"Follow untuk fakta unik setiap hari!"} '
        "dengan 3-4 elemen lines."
    )
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            params={"key": key}, timeout=40,
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json"}})
        r.raise_for_status()
        data = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        if data.get("hook") and data.get("lines"):
            return data
    except Exception:
        return None
    return None


def write(used):
    t = _gemini(used)
    source = "gemini"
    if not t:
        t, source = _bank(used), "topic-bank"
    plain_hook = t["hook"].replace("*", "")
    title = (plain_hook if len(plain_hook) <= 85 else t["topic"]) + " #shorts"
    body = " ".join(l.replace("*", "") for l in t["lines"])
    desc = (f"{plain_hook}\n\n{body}\n\nFollow untuk fakta unik setiap hari!\n\n"
            "#shorts #faktaunik #tahukahkamu #edukasi")
    return {"topic": t["topic"], "script": {"hook": t["hook"], "lines": t["lines"], "outro": t["outro"]},
            "title": title[:100], "description": desc, "tags": TAGS, "source": source}
