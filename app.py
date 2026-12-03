import os
import tempfile
from urllib.parse import urlparse

from flask import Flask, request, send_file, render_template_string, after_this_request
import shutil
import yt_dlp

app = Flask(__name__)
ALLOWED = ("tiktok.com", "twitter.com", "x.com")

PAGE = """<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ভিডিও ডাউনলোডার</title>
<style>
body{font-family:sans-serif;background:#0f172a;color:#f1f5f9;margin:0;padding:48px 16px}
main{max-width:480px;margin:auto;text-align:center}
input,button{box-sizing:border-box;width:100%;padding:14px;border-radius:10px;border:0;font-size:16px;margin-top:12px}
button{background:#38bdf8;font-weight:bold;cursor:pointer}
.err{color:#fca5a5}
small{color:#94a3b8;display:block;margin-top:24px}
</style>
</head>
<body>
<main>
<h1>ভিডিও ডাউনলোডার</h1>
<p>TikTok বা Twitter (X) ভিডিওর লিংক দিন</p>
<form method="post" action="/download">
<input type="url" name="url" placeholder="https://..." required>
<button>ডাউনলোড করুন</button>
</form>
{% if error %}<p class="err">{{ error }}</p>{% endif %}
<small>শুধু নিজের ভিডিও বা মালিকের অনুমতি আছে এমন ভিডিও ডাউনলোড করুন।</small>
</main>
</body>
</html>"""


def allowed(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and any(
        host == d or host.endswith("." + d) for d in ALLOWED
    )


def fail(message, code):
    return render_template_string(PAGE, error=message), code


@app.get("/")
def home():
    return render_template_string(PAGE)


@app.post("/download")
def download():
    url = request.form.get("url", "").strip()
    if not allowed(url):
        return fail("শুধু TikTok বা Twitter (X) এর লিংক দিন।", 400)

    folder = tempfile.mkdtemp()
    is_tiktok = "tiktok.com" in urlparse(url).hostname
    options = {
        # TikTok-এর "download" ফরম্যাটে ওয়াটারমার্ক থাকে, তাই সেটা বাদ
        "format": "b[format_id!=download][vcodec^=h264]/b[format_id!=download]" if is_tiktok else "b",
        "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
        "noplaylist": True,
        "playlist_items": "1",
        "max_filesize": 200 * 1024 * 1024,
        "quiet": True,
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([url])
        path = os.path.join(folder, os.listdir(folder)[0])
    except Exception:
        app.logger.exception("download failed")
        shutil.rmtree(folder, ignore_errors=True)
        return fail("ভিডিওটি নামানো যায়নি। লিংকটি পাবলিক কিনা দেখুন।", 502)

    @after_this_request
    def cleanup(response):
        response.call_on_close(lambda: shutil.rmtree(folder, ignore_errors=True))
        return response

    return send_file(path, as_attachment=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
