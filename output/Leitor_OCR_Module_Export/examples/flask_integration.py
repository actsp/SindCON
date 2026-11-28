from pathlib import Path

from flask import Flask

from leitor_ocr_module import create_leitor_ocr_blueprint


def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"

    project_root = Path(__file__).resolve().parents[1]
    app.config["LEITOR_OCR_PROJECT_ROOT"] = str(project_root)
    app.config["LEITOR_OCR_CONFIG_PATH"] = str(project_root / "leitor_ocr_variaveis.csv")
    app.config["CONTAS_FUNDOS_DB_PATH"] = str(project_root / "instance" / "Contas_e_Fundos.db")
    app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

    app.register_blueprint(create_leitor_ocr_blueprint(), url_prefix="/leitor-ocr")
    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
