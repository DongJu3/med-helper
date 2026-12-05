"""Flask app for the medicine-label easy explanation helper."""
import logging

from flask import Flask, jsonify, render_template, request

from analyzer import AnalyzeError, analyze_image, analyze_text, detect_image_type

MAX_INPUT_CHARS = 5000
MAX_IMAGE_BYTES = 5 * 1024 * 1024

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES + 64 * 1024


@app.errorhandler(413)
def too_large(_err):
    return error_response("사진 용량이 너무 큽니다. 5MB 이하 사진을 올려 주세요.", 413)


def error_response(message, status):
    return jsonify({"medicines": [], "unreadable": True, "message": message}), status


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return error_response("약 봉지에 적힌 글자를 입력해 주세요.", 400)
    if len(text) > MAX_INPUT_CHARS:
        return error_response(f"글이 너무 깁니다. {MAX_INPUT_CHARS}자 이하로 입력해 주세요.", 400)

    try:
        return jsonify(analyze_text(text.strip()))
    except AnalyzeError as exc:
        return error_response(str(exc), 502)


@app.post("/api/analyze-image")
def analyze_image_route():
    upload = request.files.get("image")
    if upload is None:
        return error_response("사진을 선택해 주세요.", 400)

    # Read into memory only; the photo is never saved to disk or logged.
    image_bytes = upload.read()
    if not image_bytes:
        return error_response("사진을 선택해 주세요.", 400)
    if len(image_bytes) > MAX_IMAGE_BYTES:
        return error_response("사진 용량이 너무 큽니다. 5MB 이하 사진을 올려 주세요.", 413)
    media_type = detect_image_type(image_bytes)
    if media_type is None:
        return error_response("JPG, PNG, WEBP, GIF 사진만 올릴 수 있습니다.", 400)

    try:
        return jsonify(analyze_image(image_bytes, media_type))
    except AnalyzeError as exc:
        return error_response(str(exc), 502)
    finally:
        del image_bytes


if __name__ == "__main__":
    app.run(debug=True, port=5000)
