"""One-time helper: get a YouTube refresh token for the YT_REFRESH_TOKEN secret.

Usage: python yt_auth.py <client_id> <client_secret>
(OAuth client type "Desktop app" from Google Cloud Console.)
"""

import http.server
import sys
import urllib.parse
import webbrowser

import requests

PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def main() -> None:
    client_id, client_secret = sys.argv[1], sys.argv[2]
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    code = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            code["value"] = query.get("code", [None])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *args):
            pass

    print("Opening browser for consent...\n", url)
    webbrowser.open(url)
    http.server.HTTPServer(("127.0.0.1", PORT), Handler).handle_request()
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code["value"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    r.raise_for_status()
    print("\nYT_REFRESH_TOKEN =", r.json()["refresh_token"])


if __name__ == "__main__":
    main()
