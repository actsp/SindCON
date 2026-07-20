from pathlib import Path
import cv2
import numpy as np

def analyze_image(path: str) -> dict:
    """Análise local e explicável. Pode ser substituída por YOLO customizado."""
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError("Imagem inválida")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    edges = cv2.Canny(gray, 80, 160)
    edge_ratio = float(np.count_nonzero(edges) / edges.size)
    brightness = float(gray.mean())
    findings=[]
    if blur < 80: findings.append("Imagem possivelmente desfocada; repetir captura.")
    if brightness < 55: findings.append("Baixa iluminação; usar flash ou melhorar a luz.")
    if edge_ratio > 0.18: findings.append("Alta densidade de bordas; possível fissura, grade ou superfície irregular.")
    risk = "alto" if edge_ratio > 0.22 else "medio" if edge_ratio > 0.12 else "baixo"
    return {
        "engine":"opencv-local-v1",
        "quality":{"focus_score":round(float(blur),2),"brightness":round(brightness,2),"edge_ratio":round(edge_ratio,4)},
        "risk_suggestion":risk,
        "findings":findings or ["Nenhuma anomalia visual simples detectada."],
        "disclaimer":"Triagem automatizada; requer validação humana."
    }
