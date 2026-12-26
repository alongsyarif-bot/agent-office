"""Agent Office server: Syarif (manager), Muiz (content creator), Daus (video maker)."""
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import daus
import muiz
import youtube

ROOT = Path(__file__).parent
DATA = ROOT / "data"
VIDEOS = DATA / "videos"
DB = DATA / "db.json"
DATA.mkdir(exist_ok=True)
VIDEOS.mkdir(exist_ok=True)

lock = threading.Lock()
S = {
    "agents": {
        "syarif": {"name": "Syarif", "role": "Manager", "status": "idle", "task": "Waiting for schedule", "bubble": ""},
        "muiz": {"name": "Muiz", "role": "Content Creator", "status": "idle", "task": "Waiting for brief", "bubble": ""},
        "daus": {"name": "Daus", "role": "Video Maker", "status": "idle", "task": "Waiting for script", "bubble": ""},
    },
    "log": [],
    "handoff": None,
    "running": False,
    "step": 0,
    "approval": False,
}
approval_event = threading.Event()
approval_result = {"ok": True}
DEFAULTS = {"schedule": "09:00", "auto_daily": True, "auto_upload": True, "require_approval": False, "privacy": "public", "last_run_date": ""}
db = {"videos": [], "settings": dict(DEFAULTS)}
if DB.exists():
    db.update(json.loads(DB.read_text()))
    db["settings"] = {**DEFAULTS, **db["settings"]}


def save():
    DB.write_text(json.dumps(db, indent=1, ensure_ascii=False))


def log(who, msg):
    with lock:
        S["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "who": who, "msg": msg})
        del S["log"][:-80]


def agent(key, status=None, task=None, bubble=None):
    a = S["agents"][key]
    if status is not None:
        a["status"] = status
    if task is not None:
        a["task"] = task
    if bubble is not None:
        a["bubble"] = bubble
    if task:
        log(a["name"], task)


def handoff(frm, to):
    S["handoff"] = {"from": frm, "to": to, "ts": time.time()}


def run_daily(trigger="manual"):
    if S["running"]:
        return False
    S["running"] = True
    threading.Thread(target=_pipeline, args=(trigger,), daemon=True).start()
    return True


def _pipeline(trigger):
    number = len(db["videos"]) + 1
    entry = {"id": f"v{int(time.time())}", "number": number, "created": datetime.now().isoformat(timespec="seconds"),
             "status": "working", "views": 0, "youtube_id": None}
    try:
        S["step"] = 1
        agent("syarif", "working", f"Morning meeting: setting the target for video #{number}", "Team, today's video has to go viral! 🚀")
        time.sleep(2.5)
        used = [v["topic"] for v in db["videos"]]
        agent("syarif", "working", "Briefing Muiz: Indonesian fun-fact Short", "Muiz, please write the script.")
        handoff("syarif", "muiz")
        time.sleep(1.5)

        S["step"] = 2
        agent("muiz", "working", "Researching ideas & writing the script", "Hmm... which fact is cool today?")
        time.sleep(1.5)
        piece = muiz.write(used)
        entry.update(topic=piece["topic"], title=piece["title"], description=piece["description"],
                     tags=piece["tags"], script=piece["script"])
        agent("muiz", "working", f"Script done: \u201c{piece['topic']}\u201d (source: {piece['source']})",
              "Script ready! Sending it to Daus.")
        handoff("muiz", "daus")
        agent("syarif", "idle", "Monitoring team progress", "")
        time.sleep(1.5)

        S["step"] = 3
        agent("muiz", "idle", "Script handed off, taking a short break", "")
        agent("daus", "working", "Making the 1080x1920 Short", "On it! Recording & rendering 🎬")
        out = VIDEOS / entry["id"]
        res = daus.make_video(piece["script"], out, number, log=lambda m: agent("daus", task=m))
        entry.update(path=res["path"], seconds=res["seconds"], voice=res["voice"],
                     file=f"/videos/{entry['id']}/video.mp4", thumb=f"/videos/{entry['id']}/thumbnail.jpg")
        agent("daus", "working", f"Render done ({res['seconds']} s, voice: {res['voice']})", "Video's done! ✅")
        handoff("daus", "syarif")
        time.sleep(1.5)

        S["step"] = 4
        agent("daus", "idle", "Render done, waiting for the next task", "")
        agent("syarif", "working", "Reviewing video quality", "Let's check the result...")
        time.sleep(2)
        if res["seconds"] > 59:
            log("Syarif", "Warning: over 59 s, may not count as a Short")
        s = db["settings"]
        approved = True
        if s.get("require_approval"):
            approval_event.clear()
            S["approval"] = True
            agent("syarif", "waiting", "Waiting for your approval to upload", "Boss, can I upload this one? 👋")
            approval_event.wait(timeout=12 * 3600)
            S["approval"] = False
            approved = approval_result["ok"]
            agent("syarif", "working", "Approved by the boss" if approved else "Upload skipped by the boss",
                  "Thanks, boss! 🙌" if approved else "Okay, I'll keep it in the outbox.")
        if approved and s["auto_upload"] and youtube.configured():
            agent("syarif", "working", "Uploading to YouTube...", "Uploading now!")
            entry["youtube_id"] = youtube.upload(res["path"], out / "thumbnail.jpg", entry["title"],
                                                 entry["description"], entry["tags"], s["privacy"])
            entry["status"] = "uploaded"
            agent("syarif", "working", f"Uploaded: youtube.com/shorts/{entry['youtube_id']}", "It's live! 🎉")
        else:
            entry["status"] = "ready"
            why = ("not approved" if not approved else
                   "YouTube not connected" if not youtube.configured() else "auto-upload is off")
            agent("syarif", "working", f"Video saved to outbox ({why})", "Ready to upload once YouTube is connected.")
        db["videos"].append(entry)
        db["settings"]["last_run_date"] = datetime.now().strftime("%Y-%m-%d")
        save()
    except Exception as e:  # noqa
        entry["status"] = "failed"
        entry["error"] = str(e)
        db["videos"].append(entry)
        save()
        agent("syarif", "working", f"Error: {e}", "Something went wrong, checking!")
    finally:
        time.sleep(2)
        for k in S["agents"]:
            agent(k, "idle", {"syarif": "Waiting for schedule", "muiz": "Waiting for brief", "daus": "Waiting for script"}[k], "")
        S["step"] = 0
        S["running"] = False


def scheduler():
    while True:
        try:
            s = db["settings"]
            now = datetime.now()
            if (s["auto_daily"] and not S["running"] and now.strftime("%H:%M") >= s["schedule"]
                    and s["last_run_date"] != now.strftime("%Y-%m-%d")):
                log("Syarif", "Daily schedule reached, starting production")
                run_daily("schedule")
            if youtube.configured() and int(time.time()) % 600 < 30:
                ids = [v["youtube_id"] for v in db["videos"] if v.get("youtube_id")]
                st = youtube.stats(ids)
                for v in db["videos"]:
                    if v.get("youtube_id") in st:
                        v["views"] = st[v["youtube_id"]]
                save()
        except Exception as e:  # noqa
            log("Syarif", f"Scheduler error: {e}")
        time.sleep(30)


app = FastAPI()


@app.get("/api/state")
def state():
    views = sum(v.get("views", 0) for v in db["videos"])
    return {**S, "videos": db["videos"][::-1][:20], "settings": db["settings"],
            "stats": {"videos": len(db["videos"]), "views": views, "est_usd": round(views / 1000 * 0.04, 2),
                      "youtube": youtube.configured(), "gemini": bool(__import__("os").environ.get("GEMINI_API_KEY"))}}


@app.post("/api/run")
def run():
    return {"started": run_daily()}


class Settings(BaseModel):
    schedule: str | None = None
    auto_daily: bool | None = None
    auto_upload: bool | None = None
    require_approval: bool | None = None


@app.post("/api/settings")
def settings(s: Settings):
    for k, v in s.model_dump().items():
        if v is not None:
            db["settings"][k] = v
    save()
    return db["settings"]


@app.post("/api/approve")
def approve(ok: bool = True):
    approval_result["ok"] = ok
    approval_event.set()
    return {"ok": ok}


app.mount("/vendor", StaticFiles(directory=ROOT / "static" / "vendor"), name="vendor")
app.mount("/videos", StaticFiles(directory=VIDEOS), name="videos")


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


if __name__ == "__main__":
    threading.Thread(target=scheduler, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
