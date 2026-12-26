"""YouTube upload + stats. Needs data/client_secret.json (OAuth client) and data/youtube_token.json.
Run `python youtube_auth.py` once (on a machine with a browser) to create the token."""
from pathlib import Path

DATA = Path(__file__).parent / "data"
TOKEN = DATA / "youtube_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def configured():
    return TOKEN.exists()


def _service():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def upload(video_path, thumb_path, title, description, tags, privacy="public"):
    from googleapiclient.http import MediaFileUpload
    yt = _service()
    body = {"snippet": {"title": title, "description": description, "tags": tags, "categoryId": "27",
                        "defaultLanguage": "id"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(video_path, chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb_path)).execute()
    except Exception:
        pass  # thumbnails need a verified channel
    return vid


def stats(video_ids):
    if not video_ids:
        return {}
    yt = _service()
    out = {}
    for i in range(0, len(video_ids), 50):
        r = yt.videos().list(part="statistics", id=",".join(video_ids[i:i + 50])).execute()
        for it in r.get("items", []):
            out[it["id"]] = int(it["statistics"].get("viewCount", 0))
    return out
