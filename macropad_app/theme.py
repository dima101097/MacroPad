# -*- coding: utf-8 -*-
"""Теми інтерфейсу (QSS): темна та світла."""

from PySide6.QtWidgets import QApplication

DARK_QSS = """
* { font-family: "Segoe UI", sans-serif; font-size: 10.5pt; }
QMainWindow, QWidget { background: #1b1e24; color: #e8eaf0; }
QTabWidget::pane { border: 1px solid #3a3f4d; border-radius: 6px; }
QTabBar::tab {
    background: #23262e; color: #9aa0b0; padding: 7px 16px;
    border-top-left-radius: 6px; border-top-right-radius: 6px;
}
QTabBar::tab:selected { background: #2f66cc; color: #ffffff; }
QGroupBox {
    border: 1px solid #3a3f4d; border-radius: 8px;
    margin-top: 10px; padding: 10px 8px 8px 8px; font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QPushButton {
    background: #3a3f4d; border: 1px solid #4a5062; border-radius: 6px;
    padding: 6px 12px;
}
QPushButton:hover { background: #464c5e; }
QPushButton:pressed { background: #2e323d; }
QPushButton#accent {
    background: #2f66cc; border-color: #4f8cff; font-weight: 600;
    padding: 9px 12px; color: #ffffff;
}
QPushButton#accent:hover { background: #3a75e0; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    background: #23262e; border: 1px solid #4a5062; border-radius: 6px;
    padding: 5px 8px;
}
QComboBox QAbstractItemView {
    background: #23262e; border: 1px solid #4a5062;
    selection-background-color: #2f66cc;
}
QListWidget, QTableWidget {
    background: #23262e; border: 1px solid #4a5062; border-radius: 6px;
    gridline-color: #3a3f4d;
}
QHeaderView::section {
    background: #2a2e38; color: #9aa0b0; border: none; padding: 5px;
}
QListWidget::item { padding: 4px 6px; }
QListWidget::item:selected { background: #2f66cc; }
QLabel#status { font-weight: 600; }
QLabel#hint { color: #9aa0b0; font-size: 9pt; }
QLabel#warn {
    color: #ffcc66; font-size: 9pt; background: rgba(255, 204, 102, 25);
    border: 1px solid rgba(255, 204, 102, 70); border-radius: 6px;
    padding: 6px 8px;
}
QLabel#section { font-weight: 600; color: #9aa0b0; }
QFrame#sep { background: #3a3f4d; max-height: 1px; border: none; }
QRadioButton, QCheckBox { spacing: 5px; }
QSlider::groove:horizontal {
    height: 5px; background: #3a3f4d; border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 14px; margin: -6px 0; border-radius: 7px; background: #4f8cff;
}
QStatusBar { background: #23262e; color: #9aa0b0; }
"""

LIGHT_QSS = """
* { font-family: "Segoe UI", sans-serif; font-size: 10.5pt; }
QMainWindow, QWidget { background: #f2f3f7; color: #23262c; }
QTabWidget::pane { border: 1px solid #c9cdd8; border-radius: 6px; }
QTabBar::tab {
    background: #e4e7ee; color: #5a6070; padding: 7px 16px;
    border-top-left-radius: 6px; border-top-right-radius: 6px;
}
QTabBar::tab:selected { background: #2f66cc; color: #ffffff; }
QGroupBox {
    border: 1px solid #c9cdd8; border-radius: 8px;
    margin-top: 10px; padding: 10px 8px 8px 8px; font-weight: 600;
    background: #fafbfd;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QPushButton {
    background: #ffffff; border: 1px solid #b9bfcc; border-radius: 6px;
    padding: 6px 12px;
}
QPushButton:hover { background: #eef1f7; }
QPushButton:pressed { background: #dde2ec; }
QPushButton#accent {
    background: #2f66cc; border-color: #2456b8; font-weight: 600;
    padding: 9px 12px; color: #ffffff;
}
QPushButton#accent:hover { background: #3a75e0; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    background: #ffffff; border: 1px solid #b9bfcc; border-radius: 6px;
    padding: 5px 8px;
}
QComboBox QAbstractItemView {
    background: #ffffff; border: 1px solid #b9bfcc;
    selection-background-color: #2f66cc; selection-color: #ffffff;
}
QListWidget, QTableWidget {
    background: #ffffff; border: 1px solid #b9bfcc; border-radius: 6px;
    gridline-color: #e2e5ec;
}
QHeaderView::section {
    background: #e9ecf2; color: #5a6070; border: none; padding: 5px;
}
QListWidget::item { padding: 4px 6px; }
QListWidget::item:selected { background: #2f66cc; color: #ffffff; }
QLabel#status { font-weight: 600; }
QLabel#hint { color: #6a7080; font-size: 9pt; }
QLabel#warn {
    color: #8a6414; font-size: 9pt; background: rgba(255, 190, 60, 40);
    border: 1px solid rgba(200, 150, 40, 110); border-radius: 6px;
    padding: 6px 8px;
}
QLabel#section { font-weight: 600; color: #5a6070; }
QFrame#sep { background: #c9cdd8; max-height: 1px; border: none; }
QRadioButton, QCheckBox { spacing: 5px; }
QSlider::groove:horizontal {
    height: 5px; background: #c9cdd8; border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 14px; margin: -6px 0; border-radius: 7px; background: #2f66cc;
}
QStatusBar { background: #e9ecf2; color: #5a6070; }
"""


def system_is_light() -> bool:
    """Чи ввімкнена світла тема застосунків у Windows."""
    try:
        import winreg
        key = (r"Software\Microsoft\Windows\CurrentVersion"
               r"\Themes\Personalize")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return bool(val)
    except OSError:
        return False


def resolve(theme: str) -> str:
    """'auto' -> фактична тема за налаштуваннями Windows."""
    if theme == "auto":
        return "light" if system_is_light() else "dark"
    return theme


def apply(theme: str):
    app = QApplication.instance()
    if app:
        t = resolve(theme)
        app.setStyleSheet(DARK_QSS if t != "light" else LIGHT_QSS)
