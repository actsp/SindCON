from pathlib import Path
from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required
from werkzeug.utils import secure_filename
from uuid import uuid4
from .service import analyze_image

ai_bp=Blueprint("ai",__name__)

@ai_bp.post("/analisar-imagem")
@login_required
def analyze():
    f=request.files.get("image")
    if not f or not f.filename: return jsonify({"error":"Envie uma imagem."}),400
    ext=Path(secure_filename(f.filename)).suffix.lower()
    if ext not in {".jpg",".jpeg",".png",".webp"}: return jsonify({"error":"Formato não permitido."}),400
    name=f"ai_{uuid4().hex}{ext}"
    path=Path(current_app.config["UPLOAD_FOLDER"])/name
    f.save(path)
    try: return jsonify(analyze_image(path))
    except ValueError as e: return jsonify({"error":str(e)}),400
