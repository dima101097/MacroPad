# -*- coding: utf-8 -*-
import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import theme
from .main_window import MainWindow

INSTANCE_KEY = "MacroPadConfigurator"


def _already_running() -> bool:
    """Якщо програма вже запущена — попросити її показати вікно."""
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main():
    app = QApplication(sys.argv)

    if _already_running():
        sys.exit(0)  # програма вже працює — їй передано команду «показатись»

    # стаємо єдиним екземпляром
    QLocalServer.removeServer(INSTANCE_KEY)  # залишок після аварії
    server = QLocalServer()
    server.listen(INSTANCE_KEY)

    theme.apply("dark")  # початкова; MainWindow застосує збережену тему
    w = MainWindow()
    w.resize(1010, 700)

    def _on_second_instance():
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.readAll()
            conn.disconnectFromServer()
        w._tray_show()

    server.newConnection.connect(_on_second_instance)

    if "--minimized" in sys.argv and w.tray is not None:
        pass  # старт у треї: вікно не показуємо, фоновий режим уже працює
    else:
        w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
