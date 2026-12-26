"""One-off channel clean-up. Usage:
  python channel_tools.py list              # show all videos on the connected channel
  python channel_tools.py private           # set every public/unlisted video to PRIVATE (reversible in Studio)
Note: the YouTube API cannot rename a channel. Rename it in YouTube Studio -> Customization -> Basic info."""
import sys

import youtube

yt = youtube._service()
ch = yt.channels().list(part="snippet,contentDetails", mine=True).execute()["items"][0]
print("Channel:", ch["snippet"]["title"])
pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
ids, tok = [], None
while True:
    r = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
    ids += [i["contentDetails"]["videoId"] for i in r["items"]]
    tok = r.get("nextPageToken")
    if not tok:
        break
vids = []
for i in range(0, len(ids), 50):
    vids += yt.videos().list(part="snippet,status", id=",".join(ids[i:i + 50])).execute()["items"]
for v in vids:
    print(f'{v["status"]["privacyStatus"]:9} {v["id"]}  {v["snippet"]["title"]}')
if sys.argv[1:] == ["private"]:
    n = 0
    for v in vids:
        if v["status"]["privacyStatus"] != "private":
            v["status"]["privacyStatus"] = "private"
            yt.videos().update(part="status", body={"id": v["id"], "status": v["status"]}).execute()
            n += 1
    print(f"Made {n} video(s) private.")
