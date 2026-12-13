"""Professional black-and-purple native Windows gaming utility QSS theme for RunePilot."""

from __future__ import annotations

PALETTE = {
    "bg_main": "#101014",
    "bg_secondary": "#181820",
    "bg_card": "#211B2E",
    "bg_card_hover": "#2A223B",
    "border": "#322A44",
    "purple_primary": "#7C3AED",
    "purple_secondary": "#A855F7",
    "purple_dark": "#5B21B6",
    "text_primary": "#FFFFFF",
    "text_secondary": "#A1A1AA",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "error": "#EF4444",
}

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {PALETTE['bg_main']};
    color: {PALETTE['text_primary']};
    font-family: "Segoe UI", "Inter", "Roboto", sans-serif;
    font-size: 13px;
}}

QFrame#Sidebar {{
    background-color: {PALETTE['bg_secondary']};
    border-right: 1px solid {PALETTE['border']};
}}

QFrame#TopBar {{
    background-color: {PALETTE['bg_secondary']};
    border-bottom: 1px solid {PALETTE['border']};
}}

QFrame#Card {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid {PALETTE['border']};
    border-radius: 10px;
}}

QFrame#BannerWarning {{
    background-color: #2B2214;
    border: 1px solid {PALETTE['warning']};
    border-radius: 8px;
}}

QFrame#BannerSuccess {{
    background-color: #132A1C;
    border: 1px solid {PALETTE['success']};
    border-radius: 8px;
}}

QLabel#PageTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {PALETTE['text_primary']};
    background: transparent;
}}

QLabel#PageSubtitle {{
    font-size: 12px;
    color: {PALETTE['text_secondary']};
    background: transparent;
}}

QLabel#CardTitle {{
    font-size: 11px;
    font-weight: 600;
    color: {PALETTE['text_secondary']};
    text-transform: uppercase;
    letter-spacing: 0.6px;
    background: transparent;
}}

QLabel#StatValue {{
    font-size: 20px;
    font-weight: 700;
    color: {PALETTE['text_primary']};
    background: transparent;
}}

QLabel#StatUnavailable {{
    font-size: 13px;
    font-weight: 600;
    color: {PALETTE['text_secondary']};
    background: transparent;
}}

QPushButton {{
    background-color: {PALETTE['bg_card']};
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['border']};
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {PALETTE['bg_card_hover']};
    border-color: {PALETTE['purple_secondary']};
}}

QPushButton:disabled {{
    color: #6B6B76;
    background-color: #17171F;
    border-color: #262232;
}}

QPushButton#NavButton {{
    text-align: left;
    padding: 10px 14px;
    border: 1px solid transparent;
    border-radius: 8px;
    background-color: transparent;
    color: {PALETTE['text_secondary']};
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: {PALETTE['bg_card']};
    color: {PALETTE['text_primary']};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {PALETTE['purple_primary']};
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['purple_secondary']};
}}

QPushButton#PrimaryButton {{
    background-color: {PALETTE['purple_primary']};
    border: 1px solid {PALETTE['purple_secondary']};
    color: {PALETTE['text_primary']};
}}

QPushButton#PrimaryButton:hover {{
    background-color: {PALETTE['purple_secondary']};
}}

QPushButton#SuccessButton {{
    background-color: #15803D;
    border: 1px solid {PALETTE['success']};
    color: {PALETTE['text_primary']};
}}

QPushButton#SuccessButton:hover {{
    background-color: {PALETTE['success']};
    color: #08120B;
}}

QPushButton#WarningButton {{
    background-color: #B45309;
    border: 1px solid {PALETTE['warning']};
    color: {PALETTE['text_primary']};
}}

QPushButton#WarningButton:hover {{
    background-color: {PALETTE['warning']};
    color: #181004;
}}

QPushButton#DangerButton {{
    background-color: #B91C1C;
    border: 1px solid {PALETTE['error']};
    color: {PALETTE['text_primary']};
    font-weight: 700;
}}

QPushButton#DangerButton:hover {{
    background-color: {PALETTE['error']};
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
    background-color: {PALETTE['bg_secondary']};
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: {PALETTE['purple_primary']};
}}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {PALETTE['purple_secondary']};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {PALETTE['bg_secondary']};
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['purple_primary']};
    selection-background-color: {PALETTE['purple_primary']};
}}

QTableWidget, QListWidget {{
    background-color: {PALETTE['bg_secondary']};
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['border']};
    border-radius: 8px;
    gridline-color: {PALETTE['border']};
}}

QHeaderView::section {{
    background-color: {PALETTE['bg_card']};
    color: {PALETTE['text_secondary']};
    padding: 7px;
    border: none;
    border-bottom: 1px solid {PALETTE['border']};
    font-weight: 600;
}}

QCheckBox {{
    spacing: 8px;
    color: {PALETTE['text_primary']};
    background: transparent;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {PALETTE['border']};
    background-color: {PALETTE['bg_secondary']};
}}

QCheckBox::indicator:checked {{
    background-color: {PALETTE['purple_primary']};
    border-color: {PALETTE['purple_secondary']};
}}

QProgressBar {{
    background-color: {PALETTE['bg_secondary']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    text-align: center;
    color: {PALETTE['text_primary']};
    height: 18px;
}}

QProgressBar::chunk {{
    background-color: {PALETTE['purple_primary']};
    border-radius: 5px;
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollBar:vertical {{
    background-color: {PALETTE['bg_main']};
    width: 10px;
    margin: 0px;
}}

QScrollBar::handle:vertical {{
    background-color: {PALETTE['border']};
    border-radius: 5px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {PALETTE['purple_primary']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""
