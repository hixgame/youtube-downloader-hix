"""
YouTube İndirici - Railway Sunucusu v3
"""

import os
import re
import tempfile
import shutil
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app)

def sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/*?:"<>|]', "_", name)
    return name[:200]  # çok uzun isimlerden kaçın


def get_ydl_base_opts() -> dict:
    """YouTube bot korumasını aşmak için temel ayarlar"""
    return {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "extractor_retries": 3,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
    }


def build_format_string(fmt: str, quality: str) -> str:
    res_map = {"1080p": 1080, "720p": 720, "480p": 480, "360p": 360}

    if fmt == "mp3":
        return "bestaudio/best"

    if quality in res_map:
        h = res_map[quality]
        return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
    elif quality == "worst":
        return "worstvideo+worstaudio/worst"
    else:
        return "bestvideo+bestaudio/best"


@app.route("/", methods=["GET"])
def index():
    return jsonify({"status": "YT İndirici çalışıyor ✓"})


@app.route("/download", methods=["POST"])
def download():
    data    = request.get_json(force=True)
    url     = (data.get("url") or "").strip()
    fmt     = (data.get("format") or "mp4").lower()
    quality = (data.get("quality") or "best").lower()

    if not url:
        return jsonify({"error": "URL boş olamaz."}), 400

    with tempfile.TemporaryDirectory() as tmp:
        tmp_template = os.path.join(tmp, "%(title)s.%(ext)s")

        opts = get_ydl_base_opts()
        opts["outtmpl"] = tmp_template
        opts["format"] = build_format_string(fmt, quality)

        # MP3 için ffmpeg dönüşümü
        if fmt == "mp3":
            opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }]
        else:
            opts["merge_output_format"] = "mp4"

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except Exception as e:
            return jsonify({"error": f"İndirme hatası: {str(e)}"}), 500

        files = os.listdir(tmp)
        if not files:
            return jsonify({"error": "Dosya oluşturulamadı."}), 500

        tmp_file = os.path.join(tmp, files[0])
        actual_ext = files[0].rsplit(".", 1)[-1]
        filename = sanitize_filename(files[0])

        final_path = os.path.join(tempfile.gettempdir(), filename)
        shutil.copy2(tmp_file, final_path)

    mime_map = {
        "mp4": "video/mp4",
        "webm": "video/webm",
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
        "mkv": "video/x-matroska",
    }
    mime = mime_map.get(actual_ext, "application/octet-stream")

    return send_file(
        final_path,
        mimetype=mime,
        as_attachment=True,
        download_name=filename
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Sunucu başlatılıyor → port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
