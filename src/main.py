"""TarkovNav - Einstiegspunkt."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt, QUrl
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QIcon, QImage, QImageReader, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

import data_fetch
from extras import Extras

APP_NAME = "Tarkov Navi"


class IconProvider(QQuickImageProvider):
    """image://icon/<name>/<rrggbb>: Liniensymbole (Lucide) in beliebiger Farbe."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.dir = data_fetch.resource_dir() / "assets" / "icons"

    def requestImage(self, ident, size, requested):  # noqa: N802
        name, _, color = ident.partition("/")
        side = requested.width() if requested.width() > 0 else 48
        img = QImage(QSize(side, side), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        path = self.dir / f"{Path(name).name}.svg"
        if path.exists():
            svg = path.read_text(encoding="utf-8").replace("currentColor", f"#{color or 'ffffff'}")
            p = QPainter(img)
            QSvgRenderer(QByteArray(svg.encode())).render(p)
            p.end()
        return img


def windows_chrome(window, dark: bool) -> None:
    """Dunkle bzw. helle Titelleiste unter Windows 10/11."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        v = ctypes.c_int(int(dark))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(window.winId())), 20, ctypes.byref(v), 4)
    except (OSError, AttributeError):
        pass


def create(argv, autoload=True):
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("deadcliff.tarkovnavi")
        except (OSError, AttributeError):
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QGuiApplication(argv)
    app.setApplicationName(APP_NAME)
    QImageReader.setAllocationLimit(512)
    res = data_fetch.resource_dir()
    app.setWindowIcon(QIcon(str(res / "assets" / "TarkovNav.ico")))
    for f in sorted((res / "assets" / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    app.setFont(QFont("Inter"))

    backend = Extras(autoload=autoload)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", IconProvider())
    engine.rootContext().setContextProperty("App", backend)
    engine.rootContext().setContextProperty("Guns", backend.guns)
    engine.rootContext().setContextProperty("assets", QUrl.fromLocalFile(str(res / "assets")).toString() + "/")
    qml = res / "qml" if (res / "qml").exists() else Path(__file__).resolve().parent / "qml"
    engine.load(QUrl.fromLocalFile(str(qml / "Main.qml")))
    if not engine.rootObjects():
        raise SystemExit("Oberfläche konnte nicht geladen werden")
    window = engine.rootObjects()[0]
    windows_chrome(window, backend.property("dark"))
    backend.themeChanged.connect(lambda: windows_chrome(window, backend.property("dark")))
    app.aboutToQuit.connect(backend.shutdown)
    return app, engine, backend, window


def main():
    app, _engine, _backend, _window = create(sys.argv)
    code = app.exec()
    sys.stdout and sys.stdout.flush()
    os._exit(code)  # laufende Downloads nicht abwarten; Einstellungen sind bereits gespeichert


if __name__ == "__main__":
    main()
