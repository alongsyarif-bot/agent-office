# Agent Office — Syarif (Manager), Muiz (Content Creator), Daus (Video Maker)
Run: `pip install fastapi uvicorn pillow edge-tts google-api-python-client google-auth-oauthlib requests` and `python server.py` → http://localhost:8000
- Daily auto-run at the time set in the UI (default 09:00). Manual run via the button.
- Optional `GEMINI_API_KEY` env var: Muiz writes fresh scripts instead of using the topic bank.
- YouTube auto-upload: create OAuth "Desktop app" client in Google Cloud (YouTube Data API v3), save as `data/client_secret.json`,
  run `python youtube_auth.py` on a computer with a browser, copy `data/youtube_token.json` into `data/`.
- Finished videos are in `data/videos/<id>/video.mp4` (outbox) until YouTube is connected.

## UI
3D isometric office (Three.js, vendored in `static/vendor`): agents walk to their desks when working, rest in the lounge otherwise,
and wave when they need your approval (enable "Ask my approval before uploading"). Day/night toggle. `docs/` is a static demo for GitHub Pages
(keep `docs/index.html` in sync: `cp static/index.html docs/index.html`).
