"""Run once on a computer with a browser:  python youtube_auth.py
Needs data/client_secret.json (OAuth client type "Desktop app" from Google Cloud Console,
YouTube Data API v3 enabled). Produces data/youtube_token.json - copy it to the server's data/ folder."""
from google_auth_oauthlib.flow import InstalledAppFlow

from youtube import DATA, SCOPES, TOKEN

flow = InstalledAppFlow.from_client_secrets_file(str(DATA / "client_secret.json"), SCOPES)
creds = flow.run_local_server(port=0)
TOKEN.write_text(creds.to_json())
print("Saved", TOKEN)
