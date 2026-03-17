"""
YouTube İndirici - Railway Sunucusu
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
    return re.sub(r'[\\/*?:"<>|]', "_", name)


def build_ydl_opts(fmt: str, quality: str, output_path: str) -> dict:
    opts = {
        "outtmpl": output_path,
        "quiet": True,
        "no_warnings": True,
    }

    res_map = {"1080p": 1080, "720p": 720, "480p": 480, "360p": 360}

    if fmt == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]

    elif fmt == "webm":
        if quality in res_map:
            h = res_map[quality]
            opts["format"] = (
                f"bestvideo[ext=webm][height<={h}]+bestaudio[ext=webm]"
                f"/bestvideo[height<={h}]+bestaudio"
                f"/best[height<={h}]/best"
            )
        elif quality == "worst":
            opts["format"] = "worstvideo+worstaudio/worst"
        else:
            opts["format"] = "bestvideo[ext=webm]+bestaudio[ext=webm]/bestvideo+bestaudio/best"

    else:  # mp4
        if quality in res_map:
            h = res_map[quality]
            opts["format"] = (
                f"bestvideo[ext=mp4][height<={h}]+bestaudio[ext=m4a]"
                f"/bestvideo[height<={h}]+bestaudio"
                f"/best[height<={h}]/best"
            )
        elif quality == "worst":
            opts["format"] = "worstvideo[ext=mp4]+worstaudio/worstvideo+worstaudio/worst"
        else:
            opts["format"] = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        opts["merge_output_format"] = "mp4"

    return opts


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

    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as probe:
            info = probe.extract_info(url, download=False)
            title = sanitize_filename(info.get("title", "video"))
    except Exception as e:
        return jsonify({"error": f"Video bilgisi alınamadı: {e}"}), 400

    with tempfile.TemporaryDirectory() as tmp:
        tmp_template = os.path.join(tmp, f"{title}.%(ext)s")
        opts = build_ydl_opts(fmt, quality, tmp_template)

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except Exception as e:
            return jsonify({"error": f"İndirme hatası: {e}"}), 500

        files = os.listdir(tmp)
        if not files:
            return jsonify({"error": "Dosya oluşturulamadı."}), 500

        tmp_file = os.path.join(tmp, files[0])
        actual_ext = files[0].rsplit(".", 1)[-1]
        filename = f"{title}.{actual_ext}"

        final_path = os.path.join(tempfile.gettempdir(), filename)
        shutil.copy2(tmp_file, final_path)

    mime_map = {
        "mp4": "video/mp4", "webm": "video/webm",
        "mp3": "audio/mpeg", "m4a": "audio/mp4",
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
