from reportlab.pdfgen import canvas
from .branding import PRODUCT_CREDIT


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
        self.setFont("Helvetica", 8)
        self.setFillColorRGB(0.35, 0.40, 0.48)
        self.drawString(36, 18, PRODUCT_CREDIT)
        self.drawRightString(page_width - 36, 18, label)
        self.restoreState()
