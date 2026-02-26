"""
StandX Bot — Современный GUI на PySide6.
Прямой ввод количества, управление базисными пунктами, градиенты, анимации.
"""
import os
import sys
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import (
    QPropertyAnimation, QEasingCurve, QProcess, QProcessEnvironment,
    QSettings, Qt, Signal, QTimer, QThread
)
from PySide6.QtGui import QFont, QLinearGradient, QColor, QPalette, QBrush
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QLabel, QMainWindow,
    QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QHBoxLayout,
    QWidget, QScrollArea, QGraphicsDropShadowEffect, QLineEdit, QSizePolicy,
    QGridLayout, QSpacerItem
)

# Корень проекта
APP_DIR = Path(__file__).resolve().parent
ENV_PATH = APP_DIR / ".env"


def load_env_key(key: str, default: str = "") -> str:
    if not ENV_PATH.exists():
        return default
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    return default


def save_env_keys(updates: dict[str, str]) -> None:
    """Обновить или добавить ключи в .env, остальное не трогать."""
    lines: list[str] = []
    done: set[str] = set()
    if ENV_PATH.exists():
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.strip().startswith("#"):
                    k = line.split("=")[0].strip()
                    if k in updates:
                        lines.append(f"{k}={updates[k]}\n")
                        done.add(k)
                        continue
                lines.append(line.rstrip("\n") + "\n" if not line.endswith("\n") else line)
    for k, v in updates.items():
        if k not in done:
            lines.append(f"{k}={v}\n")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)


# Современная цветовая палитра в темных тонах
COLORS = {
    "bg_primary": "#0d1117",
    "bg_secondary": "#161b22",
    "bg_tertiary": "#21262d",
    "bg_input": "#0d1117",
    "border": "#30363d",
    "border_focus": "#1f6feb",
    "text_primary": "#f0f6fc",
    "text_secondary": "#8b949e",
    "text_muted": "#6e7681",
    "accent_start": "#1f6feb",
    "accent_end": "#388bfd",
    "danger_start": "#da3633",
    "danger_end": "#f85149",
    "success": "#238636",
    "success_hover": "#2ea043",
    "points_bg": "#1c2128",
    "points_accent": "#a371f7",
}

MODERN_STYLE = f"""
/* === Глобальные стили === */
QMainWindow {{
    background-color: {COLORS["bg_primary"]};
}}
QWidget {{
    background-color: transparent;
    color: {COLORS["text_primary"]};
    font-size: 13px;
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
}}

/* === Сайдбар === */
QFrame#sidebar {{
    background-color: {COLORS["bg_secondary"]};
    border-right: 1px solid {COLORS["border"]};
}}

/* === Заголовки === */
QLabel#title {{
    font-size: 20px;
    font-weight: 700;
    color: {COLORS["text_primary"]};
    letter-spacing: 0.5px;
}}
QLabel#sectionTitle {{
    font-size: 10px;
    font-weight: 700;
    color: {COLORS["text_muted"]};
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-top: 8px;
}}
QLabel#hint {{
    color: {COLORS["text_muted"]};
    font-size: 11px;
    line-height: 1.4;
}}
QLabel#pointsTitle {{
    font-size: 14px;
    font-weight: 700;
    color: {COLORS["points_accent"]};
    letter-spacing: 0.5px;
}}
QLabel#pointsValue {{
    font-size: 24px;
    font-weight: 700;
    color: {COLORS["text_primary"]};
}}
QLabel#pointsSubValue {{
    font-size: 12px;
    color: {COLORS["text_muted"]};
}}
QLabel#logHeader {{
    font-size: 11px;
    font-weight: 700;
    color: {COLORS["text_muted"]};
    text-transform: uppercase;
    letter-spacing: 1px;
}}

/* === Поля ввода === */
QLineEdit {{
    background-color: {COLORS["bg_input"]};
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 13px;
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
}}
QLineEdit:hover {{
    border-color: {COLORS["border"]};
    background-color: {COLORS["bg_tertiary"]};
}}
QLineEdit:focus {{
    border: 1px solid {COLORS["border_focus"]};
    background-color: {COLORS["bg_tertiary"]};
}}
QLineEdit:disabled {{
    background-color: {COLORS["bg_secondary"]};
    color: {COLORS["text_muted"]};
}}

/* === Выпадающий список === */
QComboBox {{
    background-color: {COLORS["bg_input"]};
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    padding: 10px 14px;
    min-height: 20px;
    font-size: 13px;
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
}}
QComboBox:hover {{
    border-color: {COLORS["border"]};
    background-color: {COLORS["bg_tertiary"]};
}}
QComboBox:focus {{
    border: 1px solid {COLORS["border_focus"]};
}}
QComboBox:disabled {{
    background-color: {COLORS["bg_secondary"]};
    color: {COLORS["text_muted"]};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {COLORS["text_secondary"]};
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLORS["bg_secondary"]};
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    padding: 4px;
    selection-background-color: {COLORS["accent_start"]};
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
}}

/* === Кнопки === */
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {COLORS["accent_start"]}, stop:1 {COLORS["accent_end"]});
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 12px 24px;
    font-size: 14px;
    font-weight: 600;
    min-height: 44px;
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
}}
QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #2f81f7, stop:1 #58a6ff);
}}
QPushButton:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #1f6feb, stop:1 #388bfd);
}}
QPushButton:disabled {{
    background: {COLORS["bg_tertiary"]};
    color: {COLORS["text_muted"]};
}}

/* === Кнопка остановки === */
QPushButton#stopBtn {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {COLORS["danger_start"]}, stop:1 {COLORS["danger_end"]});
}}
QPushButton#stopBtn:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #f85149, stop:1 #ff7b72);
}}
QPushButton#stopBtn:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #da3633, stop:1 #f85149);
}}
QPushButton#stopBtn:disabled {{
    background: {COLORS["bg_tertiary"]};
    color: {COLORS["text_muted"]};
}}

/* === Лог === */
QPlainTextEdit {{
    background-color: {COLORS["bg_primary"]};
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 12px;
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
    padding: 12px;
}}
QPlainTextEdit:focus {{
    border: 1px solid {COLORS["border_focus"]};
}}

/* === Разделитель === */
QSplitter::handle {{
    background-color: {COLORS["border"]};
    width: 1px;
}}

/* === Скроллбар === */
QScrollBar:vertical {{
    background: {COLORS["bg_primary"]};
    width: 10px;
    border-radius: 5px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {COLORS["bg_tertiary"]};
    border-radius: 5px;
    min-height: 20px;
}}
QScrollBar::handle:vertical:hover {{
    background: #30363d;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

/* === Карточки === */
QFrame#card {{
    background-color: {COLORS["points_bg"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 12px;
}}
QFrame#pointsCard {{
    background-color: {COLORS["points_bg"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 12px;
}}
QFrame#inputGroup {{
    background-color: {COLORS["bg_input"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    padding: 4px;
}}
"""


class ProcessReader(QProcess):
    line_ready = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProcessChannelMode(QProcess.MergedChannels)
        self.readyReadStandardOutput.connect(self._read)
        self._buffer = ""

    def _read(self):
        raw = self.readAllStandardOutput()
        data = bytes(raw).decode("utf-8", errors="replace")
        self._buffer += data
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.rstrip("\r")
            if line:
                self.line_ready.emit(line)


class GradientButton(QPushButton):
    def __init__(self, text: str, parent=None, gradient_type: str = "accent"):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)


class ModernLineEdit(QLineEdit):
    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(44)


class PointsFetcher(QThread):
    """Фоновый поток для получения поинтов."""
    points_updated = Signal(dict)

    def __init__(self, api_token: str, session_id: str):
        super().__init__()
        self.api_token = api_token
        self.session_id = session_id
        self.running = True

    def run(self):
        import httpx
        # Первая загрузка сразу
        try:
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "x-session-id": self.session_id,
                "Accept": "application/json"
            }
            with httpx.Client() as client:
                resp = client.get(
                    "https://api.standx.com/v1/offchain/campaign/points",
                    headers=headers,
                    timeout=10.0
                )
                if resp.status_code == 200:
                    data = resp.json()
                    self.points_updated.emit(data)
        except Exception as e:
            print(f"Points fetch error: {e}")

        # Обновление каждый час
        while self.running:
            for _ in range(3600):
                if not self.running:
                    break
                self.msleep(1000)
            
            if self.running:
                try:
                    headers = {
                        "Authorization": f"Bearer {self.api_token}",
                        "x-session-id": self.session_id,
                        "Accept": "application/json"
                    }
                    with httpx.Client() as client:
                        resp = client.get(
                            "https://api.standx.com/v1/offchain/campaign/points",
                            headers=headers,
                            timeout=10.0
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            self.points_updated.emit(data)
                except Exception as e:
                    print(f"Points fetch error: {e}")
    
    def stop(self):
        self.running = False
        self.wait(1000)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("StandX Bot")
        self.setMinimumSize(1000, 650)
        self.resize(1100, 720)
        self.setStyleSheet(MODERN_STYLE)

        self._process: QProcess | None = None
        self._points_fetcher: PointsFetcher | None = None
        # session_id читаем из .env или генерируем новый
        self._session_id = load_env_key("SESSION_ID", f"session-{os.urandom(8).hex()}")

        # Центральный виджет
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)

        # === ЛЕВАЯ ПАНЕЛЬ ===
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(320)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(20, 24, 20, 20)
        sidebar_layout.setSpacing(16)

        # Заголовок
        title = QLabel("StandX Bot")
        title.setObjectName("title")
        sidebar_layout.addWidget(title)

        # Торговая пара
        section_label = QLabel("ТОРГОВАЯ ПАРА")
        section_label.setObjectName("sectionTitle")
        sidebar_layout.addWidget(section_label)

        self.symbol_combo = QComboBox()
        self.symbol_combo.addItems(["XAU-USD", "XAG-USD", "ETH-USD", "BTC-USD"])
        self.symbol_combo.setCurrentText(load_env_key("SYMBOL", "XAU-USD"))
        self.symbol_combo.setFixedHeight(44)
        sidebar_layout.addWidget(self.symbol_combo)

        # Базисные пункты
        section_bps = QLabel("БАЗИСНЫЕ ПУНКТЫ")
        section_bps.setObjectName("sectionTitle")
        sidebar_layout.addWidget(section_bps)

        target_bps_label = QLabel("Целевое расстояние")
        target_bps_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        sidebar_layout.addWidget(target_bps_label)

        self.target_bps_input = ModernLineEdit()
        self.target_bps_input.setText(load_env_key("BASIS_POINTS", "20"))
        self.target_bps_input.setPlaceholderText("20")
        sidebar_layout.addWidget(self.target_bps_input)

        # Мин/Макс
        minmax_layout = QHBoxLayout()
        minmax_layout.setSpacing(14)
        minmax_layout.setContentsMargins(0, 0, 0, 0)

        min_container = QWidget()
        min_container_layout = QVBoxLayout(min_container)
        min_container_layout.setContentsMargins(0, 0, 0, 0)
        min_container_layout.setSpacing(6)
        min_bps_label = QLabel("Минимум")
        min_bps_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.min_bps_input = ModernLineEdit()
        self.min_bps_input.setText(load_env_key("MIN_BPS", "10"))
        self.min_bps_input.setPlaceholderText("10")
        min_container_layout.addWidget(min_bps_label)
        min_container_layout.addWidget(self.min_bps_input)

        max_container = QWidget()
        max_container_layout = QVBoxLayout(max_container)
        max_container_layout.setContentsMargins(0, 0, 0, 0)
        max_container_layout.setSpacing(6)
        max_bps_label = QLabel("Максимум")
        max_bps_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.max_bps_input = ModernLineEdit()
        self.max_bps_input.setText(load_env_key("MAX_BPS", "30"))
        self.max_bps_input.setPlaceholderText("30")
        max_container_layout.addWidget(max_bps_label)
        max_container_layout.addWidget(self.max_bps_input)

        minmax_layout.addWidget(min_container, 1)
        minmax_layout.addWidget(max_container, 1)
        sidebar_layout.addLayout(minmax_layout)

        bps_hint = QLabel("Перестановка при выходе за диапазон")
        bps_hint.setObjectName("hint")
        bps_hint.setWordWrap(True)
        sidebar_layout.addWidget(bps_hint)

        # Сторона торговли
        section_side = QLabel("СТОРОНА ТОРГОВЛИ")
        section_side.setObjectName("sectionTitle")
        sidebar_layout.addWidget(section_side)

        self.side_combo = QComboBox()
        self.side_combo.addItems(["В обе стороны", "Только Long", "Только Short"])
        dual_side = load_env_key("DUAL_SIDE", "true").lower() == "true"
        order_side = load_env_key("ORDER_SIDE", "buy")
        if dual_side:
            self.side_combo.setCurrentIndex(0)
        elif order_side.lower() == "buy":
            self.side_combo.setCurrentIndex(1)
        else:
            self.side_combo.setCurrentIndex(2)
        self.side_combo.setFixedHeight(44)
        sidebar_layout.addWidget(self.side_combo)

        side_hint = QLabel("В обе стороны — одинаковое кол-во в Long и Short")
        side_hint.setObjectName("hint")
        side_hint.setWordWrap(True)
        sidebar_layout.addWidget(side_hint)

        # Количество монет
        section_qty = QLabel("КОЛИЧЕСТВО МОНЕТ")
        section_qty.setObjectName("sectionTitle")
        sidebar_layout.addWidget(section_qty)

        qty_label = QLabel("Фиксированный лот")
        qty_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        sidebar_layout.addWidget(qty_label)

        self.fixed_qty_input = ModernLineEdit()
        fq = load_env_key("FIXED_ORDER_QTY", "").strip() or load_env_key("FIXED_QTY_XAU", "").strip()
        self.fixed_qty_input.setText(fq if fq else "0.03")
        self.fixed_qty_input.setPlaceholderText("0.03 (пусто = по балансу)")
        sidebar_layout.addWidget(self.fixed_qty_input)

        qty_hint = QLabel("Пусто = автоматический расчёт по балансу")
        qty_hint.setObjectName("hint")
        qty_hint.setWordWrap(True)
        sidebar_layout.addWidget(qty_hint)

        sidebar_layout.addSpacing(8)

        # Кнопки
        self.start_btn = GradientButton("▶ Запустить")
        self.start_btn.clicked.connect(self._on_start)
        sidebar_layout.addWidget(self.start_btn)

        self.stop_btn = GradientButton("⏹ Остановить")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop)
        sidebar_layout.addWidget(self.stop_btn)

        sidebar_layout.addStretch()

        # Версия
        version_label = QLabel("v2.1 • Modern UI")
        version_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10px;")
        version_label.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(version_label)

        splitter.addWidget(sidebar)

        # === ПРАВАЯ ЧАСТЬ ===
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(12)

        # Карточка поинтов
        points_card = QFrame()
        points_card.setObjectName("pointsCard")
        points_layout = QVBoxLayout(points_card)
        points_layout.setContentsMargins(16, 16, 16, 16)
        points_layout.setSpacing(8)

        points_header = QHBoxLayout()
        points_title = QLabel("🏆 TOTAL POINTS")
        points_title.setObjectName("pointsTitle")
        points_header.addWidget(points_title)
        self.points_last_update = QLabel("")
        self.points_last_update.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.points_last_update.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        points_header.addWidget(self.points_last_update)
        points_layout.addLayout(points_header)

        # Значения поинтов - Total крупно
        self.points_total_value = QLabel("—")
        self.points_total_value.setObjectName("pointsValue")
        self.points_total_value.setAlignment(Qt.AlignCenter)
        points_layout.addWidget(self.points_total_value)

        self.points_total_label = QLabel("Total Points")
        self.points_total_label.setObjectName("pointsSubValue")
        self.points_total_label.setAlignment(Qt.AlignCenter)
        points_layout.addWidget(self.points_total_label)

        points_layout.addSpacing(4)

        # Дополнительные поинты
        points_grid = QGridLayout()
        points_grid.setSpacing(8)

        self.points_maker_label = QLabel("Maker Points")
        self.points_maker_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.points_maker_value = QLabel("—")
        self.points_maker_value.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 14px; font-weight: 600;")
        self.points_maker_value.setAlignment(Qt.AlignRight)

        self.points_perps_label = QLabel("Perps Points")
        self.points_perps_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.points_perps_value = QLabel("—")
        self.points_perps_value.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 14px; font-weight: 600;")
        self.points_perps_value.setAlignment(Qt.AlignRight)

        self.points_trading_label = QLabel("Trading Points")
        self.points_trading_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        self.points_trading_value = QLabel("—")
        self.points_trading_value.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 14px; font-weight: 600;")
        self.points_trading_value.setAlignment(Qt.AlignRight)

        self.points_rank_label = QLabel("🥇 Maker Rank")
        self.points_rank_label.setStyleSheet(f"color: {COLORS['points_accent']}; font-size: 11px; font-weight: 600;")
        self.points_rank_value = QLabel("—")
        self.points_rank_value.setStyleSheet(f"color: {COLORS['points_accent']}; font-size: 16px; font-weight: 700;")
        self.points_rank_value.setAlignment(Qt.AlignRight)

        points_grid.addWidget(self.points_maker_label, 0, 0)
        points_grid.addWidget(self.points_maker_value, 0, 1)
        points_grid.addWidget(self.points_perps_label, 1, 0)
        points_grid.addWidget(self.points_perps_value, 1, 1)
        points_grid.addWidget(self.points_trading_label, 2, 0)
        points_grid.addWidget(self.points_trading_value, 2, 1)
        points_grid.addWidget(self.points_rank_label, 3, 0)
        points_grid.addWidget(self.points_rank_value, 3, 1)
        points_layout.addLayout(points_grid)

        right_layout.addWidget(points_card)

        # Лог
        log_header = QLabel("📊 СОБЫТИЯ")
        log_header.setObjectName("logHeader")
        right_layout.addWidget(log_header)

        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setPlaceholderText("Нажмите «Запустить» для начала работы…")
        right_layout.addWidget(self.log_text)

        splitter.addWidget(right_container)
        splitter.setSizes([320, 780])

        layout.addWidget(splitter)

        # Сохранение размеров
        self.settings = QSettings("StandX", "StandXBot")
        geom = self.settings.value("geometry")
        if geom:
            self.restoreGeometry(geom)
        sizes = self.settings.value("splitterSizes")
        if sizes:
            splitter.setSizes([int(x) for x in sizes])

        # Запуск получения поинтов сразу при старте
        self._start_points_fetcher()

    def closeEvent(self, event):
        if self._process and self._process.state() == QProcess.Running:
            self._process.terminate()
            self._process.waitForFinished(2000)
        if self._points_fetcher:
            self._points_fetcher.stop()
        self.settings.setValue("geometry", self.saveGeometry())
        splitter = self.centralWidget().findChild(QSplitter)
        if splitter:
            self.settings.setValue("splitterSizes", splitter.sizes())
        event.accept()

    def _get_bps_values(self) -> tuple[int, int, int]:
        try:
            target = int(self.target_bps_input.text().strip() or "20")
        except ValueError:
            target = 20
        try:
            min_bps = int(self.min_bps_input.text().strip() or "10")
        except ValueError:
            min_bps = 10
        try:
            max_bps = int(self.max_bps_input.text().strip() or "30")
        except ValueError:
            max_bps = 30
        if min_bps >= target:
            min_bps = max(1, target - 5)
        if max_bps <= target:
            max_bps = target + 10
        return target, min_bps, max_bps

    def _get_fixed_qty(self) -> float | None:
        qty_str = self.fixed_qty_input.text().strip()
        if not qty_str:
            return None
        try:
            return float(qty_str)
        except ValueError:
            return 0.03

    def _update_points(self, data: dict):
        """Обновление отображения поинтов."""
        try:
            maker = data.get("maker", {})
            perps = data.get("perps", {})
            trading = data.get("trading", {})

            maker_pts = int(maker.get("total_point", "0")) / 1_000_000
            perps_pts = int(perps.get("total_point", "0")) / 1_000_000
            trading_pts = int(trading.get("total_point", "0")) / 1_000_000
            total = maker_pts + perps_pts + trading_pts
            
            # Rank из maker
            maker_rank = maker.get("rank", "—")

            self.points_total_value.setText(f"{total:,.0f}")
            self.points_maker_value.setText(f"{maker_pts:,.0f}")
            self.points_perps_value.setText(f"{perps_pts:,.0f}")
            self.points_trading_value.setText(f"{trading_pts:,.0f}")
            self.points_rank_value.setText(f"#{int(maker_rank):,}" if maker_rank and maker_rank != "—" else "—")
            self.points_last_update.setText(datetime.now().strftime("%H:%M"))
        except Exception:
            pass

    def _start_points_fetcher(self):
        """Запуск фонового получения поинтов."""
        if self._points_fetcher:
            self._points_fetcher.stop()

        api_token = load_env_key("API_TOKEN", "")
        if api_token:
            self._points_fetcher = PointsFetcher(api_token, self._session_id)
            self._points_fetcher.points_updated.connect(self._update_points)
            self._points_fetcher.start()

    def _on_start(self):
        symbol = self.symbol_combo.currentText()
        fixed = self._get_fixed_qty()
        target_bps, min_bps, max_bps = self._get_bps_values()

        side_index = self.side_combo.currentIndex()
        if side_index == 0:
            dual_side = True
            order_side = "buy"
            side_display = "В обе стороны"
        elif side_index == 1:
            dual_side = False
            order_side = "buy"
            side_display = "Long"
        else:
            dual_side = False
            order_side = "sell"
            side_display = "Short"

        save_env_keys({
            "SYMBOL": symbol,
            "BASIS_POINTS": str(target_bps),
            "MIN_BPS": str(min_bps),
            "MAX_BPS": str(max_bps),
            "DUAL_SIDE": str(dual_side).lower(),
            "ORDER_SIDE": order_side,
            "FIXED_ORDER_QTY": str(fixed) if fixed else "",
        })

        self.log_text.clear()
        qty_display = f"{fixed}" if fixed else "по балансу"
        self._append_log(f"╔══════════════════════════════════════════════════╗")
        self._append_log(f"║  ЗАПУСК БОТА                                      ║")
        self._append_log(f"╠══════════════════════════════════════════════════╣")
        self._append_log(f"║  Пара: {symbol:<8} Сторона: {side_display:<12} ║")
        self._append_log(f"║  Лот: {qty_display:<18} Б.П.: {target_bps} ({min_bps}-{max_bps}) ║")
        self._append_log(f"╚══════════════════════════════════════════════════╝")

        env = os.environ.copy()
        env["SYMBOL"] = symbol
        env["BASIS_POINTS"] = str(target_bps)
        env["MIN_BPS"] = str(min_bps)
        env["MAX_BPS"] = str(max_bps)
        env["DUAL_SIDE"] = str(dual_side).lower()
        env["ORDER_SIDE"] = order_side
        api_token = load_env_key("API_TOKEN", "")
        ed25519_key = load_env_key("ED25519_PRIVATE_KEY", "")
        if api_token:
            env["API_TOKEN"] = api_token
        if ed25519_key:
            env["ED25519_PRIVATE_KEY"] = ed25519_key
        if fixed:
            env["FIXED_ORDER_QTY"] = str(fixed)
        elif "FIXED_ORDER_QTY" in env:
            del env["FIXED_ORDER_QTY"]

        self._process = ProcessReader(self)
        self._process.line_ready.connect(self._append_log)
        self._process.finished.connect(self._on_process_finished)
        self._process.setWorkingDirectory(str(APP_DIR))

        penv = QProcessEnvironment.systemEnvironment()
        for k, v in env.items():
            penv.insert(k, v)
        if not fixed:
            penv.remove("FIXED_ORDER_QTY")
        self._process.setProcessEnvironment(penv)

        self._process.start(sys.executable, ["main.py"])

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.symbol_combo.setEnabled(False)
        self.side_combo.setEnabled(False)
        self.target_bps_input.setEnabled(False)
        self.min_bps_input.setEnabled(False)
        self.max_bps_input.setEnabled(False)
        self.fixed_qty_input.setEnabled(False)

        # Запуск получения поинтов
        self._start_points_fetcher()

    def _on_stop(self):
        self._append_log("")
        self._append_log("⏹ Остановка бота…")

        if self._process and self._process.state() == QProcess.Running:
            try:
                self._process.finished.disconnect(self._on_process_finished)
            except Exception:
                pass
            self._process.kill()
            self._process = None

        self._set_stopped_state()

        symbol = self.symbol_combo.currentText()
        penv = QProcessEnvironment.systemEnvironment()
        penv.insert("SYMBOL", symbol)
        cancel_proc = QProcess(self)
        cancel_proc.finished.connect(lambda *a: self._on_cancel_finished(cancel_proc))
        cancel_proc.setWorkingDirectory(str(APP_DIR))
        cancel_proc.setProcessEnvironment(penv)
        cancel_proc.start(sys.executable, [str(APP_DIR / "cancel_all_orders.py")])

    def _on_cancel_finished(self, proc: QProcess):
        if proc.exitStatus() == QProcess.NormalExit and proc.exitCode() == 0:
            self._append_log("✓ Все ордера сняты")
        else:
            err = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip() or "ошибка"
            self._append_log(f"⚠ Снятие ордеров: {err}")
        proc.deleteLater()

    def _on_process_finished(self, code: int, status):
        self._append_log("")
        self._append_log(f"ℹ Бот завершил работу (код: {code})")
        self._process = None
        self._set_stopped_state()

    def _set_stopped_state(self):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.symbol_combo.setEnabled(True)
        self.side_combo.setEnabled(True)
        self.target_bps_input.setEnabled(True)
        self.min_bps_input.setEnabled(True)
        self.max_bps_input.setEnabled(True)
        self.fixed_qty_input.setEnabled(True)

    def _append_log(self, line: str):
        self.log_text.appendPlainText(line)
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())


def main():
    app = QApplication([])
    app.setApplicationName("StandX Bot")
    app.setOrganizationName("StandX")

    font = QFont("JetBrains Mono", 11)
    if not QFont(font).exactMatch():
        font = QFont("Cascadia Code", 11)
    if not QFont(font).exactMatch():
        font = QFont("Consolas", 11)
    app.setFont(font)

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(COLORS["bg_primary"]))
    palette.setColor(QPalette.WindowText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Base, QColor(COLORS["bg_primary"]))
    palette.setColor(QPalette.AlternateBase, QColor(COLORS["bg_secondary"]))
    palette.setColor(QPalette.Text, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Button, QColor(COLORS["bg_secondary"]))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(COLORS["text_muted"]))
    app.setPalette(palette)

    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
