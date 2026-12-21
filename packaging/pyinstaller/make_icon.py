"""Render the SVG icon to a multi-size .ico (Windows) / .png (AppImage) with Qt."""
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

svg, out = sys.argv[1], sys.argv[2]
size = int(sys.argv[3]) if len(sys.argv) > 3 else 256
app = QGuiApplication(["x", "-platform", "offscreen"])
img = QImage(size, size, QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img)
QSvgRenderer(svg).render(p)
p.end()
if not img.save(out):
    sys.exit("could not write " + out)
