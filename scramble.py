from flask import Blueprint, request, send_file
from detect import is_suspected_bot

image_bp = Blueprint("images", __name__)
@image_bp.route("ai-images/<filename>")

def serve_image(filename):
    if is_suspected_bot:
        return send_file(
            f"scrambled/{filename}"
        )
    else:
        print("sending somth")
        return send_file(
            f"../protected/IMG_0170.JPG"
        )