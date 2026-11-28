from pathlib import Path

from flask import current_app
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .branding import PRODUCT_CREDIT


def logo_path():
    return Path(current_app.static_folder) / "img" / "logo_SindCON_icon.png"


def draw_brand_logo(pdf, x, y, size=24):
    path = logo_path()
    if not path.is_file():
        return
    pdf.drawImage(
        ImageReader(str(path)),
        x,
        y,
        width=size,
        height=size,
        preserveAspectRatio=True,
        mask="auto",
    )


def pdf_logo_flowable(size=42):
    from reportlab.platypus import Image

    path = logo_path()
    if not path.is_file():
        return None
    image = Image(str(path), width=size, height=size)
    image.hAlign = "CENTER"
    return image


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        self._saved_page_states.append(dict(self.__dict__))
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(total_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, total_pages):
        page_width, _page_height = self._pagesize
        label = f"Página {self._pageNumber}/{total_pages}"
        self.saveState()
        draw_brand_logo(self, 36, 12, 18)
        self.setFont("Helvetica", 8)
        self.setFillColorRGB(0.35, 0.40, 0.48)
        self.drawString(60, 18, PRODUCT_CREDIT)
        self.drawRightString(page_width - 36, 18, label)
        self.restoreState()
