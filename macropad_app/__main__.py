# -*- coding: utf-8 -*-
import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

INSTANCE_KEY = "MacroPadConfigurator"


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # друга копія лише просить першу показати вікно
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        return

    from .app import MainWindow

    QLocalServer.removeServer(INSTANCE_KEY)
    server = QLocalServer()
    server.listen(INSTANCE_KEY)
    w = MainWindow()
    w.server = server

    def _second():
        conn = server.nextPendingConnection()
        if conn:
            conn.readAll()
            conn.disconnectFromServer()
        w.show_window()

    server.newConnection.connect(_second)
    if not ("--minimized" in sys.argv and w.tray):
        w.show()
    app.aboutToQuit.connect(lambda: w.listener.stop())
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
