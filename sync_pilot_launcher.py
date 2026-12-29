"""SYNC-PILOT (ACSD44) Desktop Control Center GUI.

Modern PySide6 launcher uniting:
  1. One-click Simulator Launch (auto-starts JSBSim 120 Hz server -> opens Godot 4.8)
  2. AI Pilot Studio (Build Dataset -> Train BC on GPU -> Train PPO -> Validate / Ablation)
  3. Verification & Reports (QTG 13/13, Core Digital Twin tests, 32 Scenarios, Shadow Compare)
  4. Live non-blocking process console with clean shutdown

Run:
    pythonw sync_pilot_launcher.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import socket
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer
from PySide6.QtGui import QIcon, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QDoubleSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

REPO_ROOT = Path(__file__).resolve().parent
GODOT_PROJECT = REPO_ROOT / "sync_pilot_godot"
LOGS_DIR = REPO_ROOT / "logs"
POLICIES_DIR = REPO_ROOT / "ai" / "policies"
ICON_PATH = REPO_ROOT / "tools" / "sync_pilot.ico"
JSBSIM_HOST = "127.0.0.1"
JSBSIM_PORT = 8765


def _resolve_python_cli() -> str:
    """Prefer python.exe (not pythonw.exe) for child scripts so stdout/stderr stream cleanly."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        cand = exe.with_name("python.exe")
        if cand.exists():
            return str(cand)
    return str(exe)


def _find_godot_exe() -> str:
    for name in ("godot", "godot4", "Godot_v4.8-stable_win64.exe"):
        found = shutil.which(name)
        if found:
            return found
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        Path(local_app) / "Programs" / "Godot" / "Godot_v4.8-stable_win64.exe",
        Path("C:/Godot/Godot_v4.8-stable_win64.exe"),
        Path("C:/Program Files/Godot/Godot_v4.8-stable_win64.exe"),
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    godot_dir = Path(local_app) / "Programs" / "Godot"
    if godot_dir.exists():
        for exe in sorted(godot_dir.glob("Godot*.exe"), reverse=True):
            if "console" not in exe.name.lower():
                return str(exe)
    return ""


def _port_open(host: str, port: int, timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


DARK_QSS = """
QMainWindow, QWidget#central {
    background-color: #0b1220;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QWidget {
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QLabel, QCheckBox {
    background-color: transparent;
}
QTabWidget::pane {
    border: 1px solid #22324c;
    border-radius: 10px;
    background-color: #0f192b;
    top: -1px;
}
QTabWidget > QWidget {
    background-color: #0f192b;
}
QTabBar::tab {
    background: #131f33;
    color: #94a3b8;
    border: 1px solid #22324c;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 9px 18px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #0f192b;
    color: #38bdf8;
    border-color: #38bdf8;
}
QTabBar::tab:hover:!selected {
    background: #182740;
    color: #e2e8f0;
}
QGroupBox {
    background-color: #111c2e;
    border: 1px solid #22344f;
    border-radius: 10px;
    margin-top: 14px;
    padding: 18px 14px 12px 14px;
    font-weight: 600;
    color: #7dd3fc;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 0 6px;
    background-color: #0f192b;
}
QPushButton {
    background-color: #192942;
    color: #e2e8f0;
    border: 1px solid #2c4364;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #213759;
    border-color: #38bdf8;
}
QPushButton:pressed {
    background-color: #122036;
}
QPushButton:disabled {
    background-color: #111827;
    color: #64748b;
    border-color: #1f2937;
}
QPushButton#primaryBtn {
    background-color: #d97706;
    color: #ffffff;
    border: 1px solid #fbbf24;
    border-radius: 9px;
    padding: 10px 22px;
    min-height: 24px;
    font-size: 14.5px;
    font-weight: 700;
}
QPushButton#primaryBtn:hover {
    background-color: #f59e0b;
    color: #0b1220;
}
QPushButton#dangerBtn {
    background-color: #451a1f;
    color: #fca5a5;
    border: 1px solid #7f1d1d;
}
QPushButton#dangerBtn:hover {
    background-color: #7f1d1d;
    color: #ffffff;
}
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #0b1322;
    color: #f1f5f9;
    border: 1px solid #2d4466;
    border-radius: 6px;
    padding: 4px 8px;
    min-height: 22px;
}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #38bdf8;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #0f192b;
    color: #f1f5f9;
    border: 1px solid #38bdf8;
    selection-background-color: #1d4ed8;
}
QTableWidget {
    background-color: #0b1322;
    alternate-background-color: #0f192b;
    gridline-color: #1e2f47;
    border: 1px solid #22344f;
    border-radius: 6px;
    color: #e2e8f0;
}
QHeaderView::section {
    background-color: #16243a;
    color: #7dd3fc;
    border: none;
    border-bottom: 1px solid #2c4364;
    padding: 5px 8px;
    font-weight: 600;
}
QTableWidget::item:selected {
    background-color: #1e3a5f;
    color: #ffffff;
}
QTextEdit#console {
    background-color: #060b14;
    color: #cbd5e1;
    border: 1px solid #1e2f47;
    border-radius: 8px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 11.5px;
}
QCheckBox {
    spacing: 7px;
    color: #cbd5e1;
}
QLabel#titleLbl {
    font-size: 22px;
    font-weight: 800;
    color: #f8fafc;
    letter-spacing: 1px;
}
QLabel#subLbl {
    font-size: 12px;
    color: #94a3b8;
}
"""


class SyncPilotLauncher(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SYNC-PILOT  •  Digital Twin Flight Simulator & AI Studio")
        self.resize(1120, 820)
        self.setMinimumSize(980, 740)
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))

        self.python_exe = _resolve_python_cli()
        self.godot_exe = _find_godot_exe()

        # Managed child processes
        self.jsbsim_proc: QProcess | None = None
        self.godot_proc: QProcess | None = None
        self.task_proc: QProcess | None = None
        self._cuda_proc: QProcess | None = None
        self._closing = False
        self.task_label = ""
        self.task_queue: list[tuple[str, list[str]]] = []
        self.pending_godot_launch = False
        self.wait_server_ticks = 0

        self._build_ui()
        self._refresh_logs_table()
        self._refresh_policies_table()
        self._log("INFO", f"Workspace: {REPO_ROOT}")
        self._log("INFO", f"Python CLI: {self.python_exe}")
        if self.godot_exe:
            self._log("OK", f"Godot detected: {self.godot_exe}")
        else:
            self._log("ERR", "Godot 4.8 executable not found. Use 'Browse Godot...' in Fly tab.")

        # Periodic non-blocking status monitor (1.5 s)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._poll_status)
        self.status_timer.start(1500)
        self._poll_status()

        # Fast poll while waiting for JSBSim port 8765 before launching Godot
        self.launch_timer = QTimer(self)
        self.launch_timer.timeout.connect(self._check_server_ready_for_godot)

        # Defer CUDA probe slightly so window appears instantaneously
        QTimer.singleShot(250, self._probe_cuda)

    def _make_env(self) -> QProcessEnvironment:
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        return env

    def _make_pill(self, text: str, fg: str, bg: str, border: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"QLabel {{ color: {fg}; background-color: {bg}; border: 1px solid {border};"
            " border-radius: 11px; padding: 4px 11px; font-size: 11.5px; font-weight: 700; }"
        )
        return lbl

    def _set_pill(self, lbl: QLabel, text: str, level: str) -> None:
        palette = {
            "ok": ("#6ee7b7", "#0a2a22", "#10b981"),
            "warn": ("#fcd34d", "#2c1f07", "#f59e0b"),
            "info": ("#7dd3fc", "#0c243d", "#38bdf8"),
            "off": ("#94a3b8", "#151f2f", "#334155"),
        }
        fg, bg, border = palette.get(level, palette["off"])
        lbl.setText(text)
        lbl.setStyleSheet(
            f"QLabel {{ color: {fg}; background-color: {bg}; border: 1px solid {border};"
            " border-radius: 11px; padding: 4px 11px; font-size: 11.5px; font-weight: 700; }"
        )

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # --- Header ---
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        if ICON_PATH.exists():
            logo = QLabel()
            logo.setPixmap(QIcon(str(ICON_PATH)).pixmap(44, 44))
            hdr.addWidget(logo)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        t_lbl = QLabel("SYNC-PILOT")
        t_lbl.setObjectName("titleLbl")
        s_lbl = QLabel("ACSD44  •  Digital Twin Flight Simulator & AI Pilot Studio")
        s_lbl.setObjectName("subLbl")
        title_box.addWidget(t_lbl)
        title_box.addWidget(s_lbl)
        hdr.addLayout(title_box)
        hdr.addStretch(1)

        self.pill_jsb = self._make_pill("JSBSim: CHECK", "#94a3b8", "#151f2f", "#334155")
        self.pill_godot = self._make_pill("Godot: IDLE", "#94a3b8", "#151f2f", "#334155")
        self.pill_gpu = self._make_pill("GPU: ...", "#94a3b8", "#151f2f", "#334155")
        self.pill_logs = self._make_pill("Logs: 0", "#7dd3fc", "#0c243d", "#38bdf8")
        for p in (self.pill_jsb, self.pill_godot, self.pill_gpu, self.pill_logs):
            hdr.addWidget(p)
        root.addLayout(hdr)

        # --- Tabs ---
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_fly_tab(), "  ✈  Fly && Record  ")
        self.tabs.addTab(self._build_ai_tab(), "  AI Pilot Studio  ")
        self.tabs.addTab(self._build_verify_tab(), "  ✓  Verify && Reports  ")
        root.addWidget(self.tabs, stretch=4)

        # --- Bottom Console ---
        con_box = QGroupBox("Live Console Output")
        con_lay = QVBoxLayout(con_box)
        con_lay.setContentsMargins(10, 8, 10, 8)
        con_lay.setSpacing(6)
        self.console = QTextEdit()
        self.console.setObjectName("console")
        self.console.setReadOnly(True)
        self.console.setMinimumHeight(110)
        self.console.setMaximumHeight(180)
        con_lay.addWidget(self.console)

        con_bar = QHBoxLayout()
        self.task_status_lbl = QLabel("Ready.")
        self.task_status_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        self.keep_srv_chk = QCheckBox("Keep JSBSim server running on close")
        self.stop_task_btn = QPushButton("Stop Task")
        self.stop_task_btn.setObjectName("dangerBtn")
        self.stop_task_btn.setEnabled(False)
        self.stop_task_btn.clicked.connect(self._stop_active_task)
        clr_btn = QPushButton("Clear")
        clr_btn.clicked.connect(self.console.clear)
        con_bar.addWidget(self.task_status_lbl)
        con_bar.addStretch(1)
        con_bar.addWidget(self.keep_srv_chk)
        con_bar.addWidget(self.stop_task_btn)
        con_bar.addWidget(clr_btn)
        con_lay.addLayout(con_bar)
        root.addWidget(con_box, stretch=1)

    # ---------------- Tab 1: Fly & Record ----------------
    def _build_fly_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        # Launch settings card
        launch_box = QGroupBox("Flight Launch Configuration")
        gl = QGridLayout(launch_box)
        gl.setHorizontalSpacing(12)
        gl.setVerticalSpacing(10)

        self.ac_combo = QComboBox()
        self.ac_combo.addItem("Diamond DA40 NG (1,310 kg Calibrated)", "da40")
        self.ac_combo.addItem("Airbus A320neo (LEAP-1A26 + FBW)", "a320neo")
        self.ac_combo.addItem("Airbus A320-200 (Legacy CFM56)", "a320")
        self.ac_combo.addItem("F-16C Block 50 (JSBSim F110)", "f16")

        self.light_combo = QComboBox()
        self.light_combo.addItem("Daylight", 0)
        self.light_combo.addItem("Golden Hour", 1)
        self.light_combo.addItem("Night", 2)

        self.cam_combo = QComboBox()
        self.cam_combo.addItem("Chase", "chase")
        self.cam_combo.addItem("Cockpit POV", "cockpit")
        self.cam_combo.addItem("Orbit", "orbit")
        self.cam_combo.addItem("ATC Tower", "atc")

        self.open_panel_chk = QCheckBox("Open Sim Panel on start")
        self.open_input_chk = QCheckBox("Show Input Visualizer")

        gl.addWidget(QLabel("Aircraft:"), 0, 0)
        gl.addWidget(self.ac_combo, 0, 1, 1, 2)
        gl.addWidget(QLabel("Lighting:"), 1, 0)
        gl.addWidget(self.light_combo, 1, 1)
        gl.addWidget(QLabel("Camera:"), 2, 0)
        gl.addWidget(self.cam_combo, 2, 1)
        gl.addWidget(self.open_panel_chk, 1, 2)
        gl.addWidget(self.open_input_chk, 2, 2)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.launch_btn = QPushButton("▶   Launch Simulator")
        self.launch_btn.setObjectName("primaryBtn")
        self.launch_btn.clicked.connect(self._launch_simulator)
        self.srv_btn = QPushButton("Start JSBSim Server")
        self.srv_btn.clicked.connect(self._toggle_jsbsim_server)
        self.stop_all_btn = QPushButton("Stop All")
        self.stop_all_btn.setObjectName("dangerBtn")
        self.stop_all_btn.clicked.connect(self._stop_all)
        browse_btn = QPushButton("Browse Godot...")
        browse_btn.clicked.connect(self._browse_godot)
        btn_row.addWidget(self.launch_btn, stretch=2)
        btn_row.addWidget(self.srv_btn)
        btn_row.addWidget(browse_btn)
        btn_row.addWidget(self.stop_all_btn)
        gl.addLayout(btn_row, 3, 0, 1, 3)

        top_row.addWidget(launch_box, stretch=3)

        # Controls card
        keys_box = QGroupBox("Quick Flight Controls")
        kl = QVBoxLayout(keys_box)
        kl.setSpacing(4)
        cheats = [
            "<b>W / S</b>  Pitch   •   <b>A / D</b>  Roll",
            "<b>, / .</b>  Rudder / Steer   •   <b>Q / E</b>  Throttle",
            "<b>F</b>  Flaps (0/15/30/40°)   •   <b>G</b>  Gear",
            "<b>Space</b>  Brakes   •   <b>Z / X</b>  L / R Toe Brake",
            "<b>U</b>  AP / Shared Autonomy cycle",
            "<b>C</b>  Camera   •   <b>P</b>  2D PFD   •   <b>M / Tab</b>  Map   •   <b>N</b>  Mute",
            "<b>R</b>  Reset Aircraft   •   <b>REC</b>  Auto-logs 20 Hz",
        ]
        for line in cheats:
            lb = QLabel(line)
            lb.setStyleSheet("color: #cbd5e1; font-size: 11.8px;")
            kl.addWidget(lb)
        top_row.addWidget(keys_box, stretch=2)
        lay.addLayout(top_row)

        # Recorded flights table
        logs_box = QGroupBox("Recorded Flight Logs (logs/flight_*.jsonl — 20 Hz Digital Twin Data)")
        ll = QVBoxLayout(logs_box)
        ll.setSpacing(6)
        self.logs_table = QTableWidget(0, 4)
        self.logs_table.setHorizontalHeaderLabels(["File", "Aircraft", "Size", "Modified"])
        self.logs_table.setAlternatingRowColors(True)
        self.logs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.logs_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.logs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.logs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.logs_table.setMinimumHeight(105)
        ll.addWidget(self.logs_table, stretch=1)

        lbar = QHBoxLayout()
        ref_logs_btn = QPushButton("Refresh Logs")
        ref_logs_btn.clicked.connect(self._refresh_logs_table)
        open_logs_btn = QPushButton("Open logs/ Folder")
        open_logs_btn.clicked.connect(lambda: self._open_path(LOGS_DIR))
        open_scen_btn = QPushButton("Open scenarios/ Folder")
        open_scen_btn.clicked.connect(lambda: self._open_path(REPO_ROOT / "scenarios"))
        lbar.addWidget(ref_logs_btn)
        lbar.addWidget(open_logs_btn)
        lbar.addWidget(open_scen_btn)
        lbar.addStretch(1)
        ll.addLayout(lbar)
        lay.addWidget(logs_box, stretch=1)
        return w

    # ---------------- Tab 2: AI Pilot Studio ----------------
    def _build_ai_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)

        # Step 1 & 2: Human Data -> BC
        bc_box = QGroupBox("1. Human Data  →  2. Behavioral Cloning (GPU)")
        bl = QGridLayout(bc_box)
        bl.setVerticalSpacing(8)
        self.ai_ac_combo = QComboBox()
        self.ai_ac_combo.addItem("da40", "da40")
        self.ai_ac_combo.addItem("a320neo", "a320neo")
        self.ai_ac_combo.addItem("a320", "a320")
        self.ai_src_combo = QComboBox()
        self.ai_src_combo.addItem("applied", "applied")
        self.ai_src_combo.addItem("human", "human")
        self.ai_inc_ai = QCheckBox("Include AI frames")
        self.ai_inc_gnd = QCheckBox("Include ground")
        self.bc_epochs = QSpinBox()
        self.bc_epochs.setRange(5, 500)
        self.bc_epochs.setValue(80)
        self.bc_tag = QLineEdit("bc_v1")

        bl.addWidget(QLabel("Aircraft:"), 0, 0)
        bl.addWidget(self.ai_ac_combo, 0, 1)
        bl.addWidget(QLabel("Action:"), 0, 2)
        bl.addWidget(self.ai_src_combo, 0, 3)
        bl.addWidget(self.ai_inc_ai, 1, 0, 1, 2)
        bl.addWidget(self.ai_inc_gnd, 1, 2, 1, 2)
        bl.addWidget(QLabel("BC Epochs:"), 2, 0)
        bl.addWidget(self.bc_epochs, 2, 1)
        bl.addWidget(QLabel("Tag:"), 2, 2)
        bl.addWidget(self.bc_tag, 2, 3)

        b_ds = QPushButton("Build Dataset")
        b_ds.clicked.connect(self._run_build_dataset)
        b_bc = QPushButton("Train BC Pilot (CUDA)")
        b_bc.clicked.connect(self._run_train_bc)
        bl.addWidget(b_ds, 3, 0, 1, 2)
        bl.addWidget(b_bc, 3, 2, 1, 2)
        top.addWidget(bc_box, stretch=1)

        # Step 3: RL PPO
        rl_box = QGroupBox("3. Headless RL Training (PPO on JSBSim)")
        rl = QGridLayout(rl_box)
        rl.setVerticalSpacing(8)
        self.rl_task = QComboBox()
        self.rl_task.addItems(["ils_approach", "heading_hold", "attitude_hold"])
        self.rl_steps = QSpinBox()
        self.rl_steps.setRange(10_000, 2_000_000)
        self.rl_steps.setSingleStep(50_000)
        self.rl_steps.setValue(400_000)
        self.rl_cw = QDoubleSpinBox()
        self.rl_cw.setRange(0.0, 10.0)
        self.rl_cw.setSingleStep(0.5)
        self.rl_cw.setValue(3.5)
        self.rl_slew = QCheckBox("Slew-limited actuators")
        self.rl_slew.setChecked(True)
        self.rl_tag = QLineEdit("cw")

        rl.addWidget(QLabel("Task:"), 0, 0)
        rl.addWidget(self.rl_task, 0, 1)
        rl.addWidget(QLabel("Timesteps:"), 0, 2)
        rl.addWidget(self.rl_steps, 0, 3)
        rl.addWidget(QLabel("Crosswind ±(m/s):"), 1, 0)
        rl.addWidget(self.rl_cw, 1, 1)
        rl.addWidget(QLabel("Tag:"), 1, 2)
        rl.addWidget(self.rl_tag, 1, 3)
        rl.addWidget(self.rl_slew, 2, 0, 1, 2)

        b_ppo = QPushButton("Train PPO Policy")
        b_ppo.clicked.connect(self._run_train_ppo)
        rl.addWidget(b_ppo, 3, 0, 1, 4)
        top.addWidget(rl_box, stretch=1)
        lay.addLayout(top)

        # Policies table + Validation
        pol_box = QGroupBox("Saved Policies (ai/policies/)  —  Select a row to validate")
        pl = QVBoxLayout(pol_box)
        self.pol_table = QTableWidget(0, 5)
        self.pol_table.setHorizontalHeaderLabels(["Policy Directory", "Aircraft", "Task", "Model", "VecNorm"])
        self.pol_table.setAlternatingRowColors(True)
        self.pol_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.pol_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.pol_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3, 4):
            self.pol_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.pol_table.setMinimumHeight(120)
        pl.addWidget(self.pol_table, stretch=1)

        pbar = QHBoxLayout()
        b_ref_p = QPushButton("Refresh Policies")
        b_ref_p.clicked.connect(self._refresh_policies_table)
        b_val = QPushButton("Validate Selected (7-Cond Matrix)")
        b_val.clicked.connect(self._run_validate_selected)
        b_abl = QPushButton("Run Ablation Study (10 eps)")
        b_abl.clicked.connect(lambda: self._enqueue_tasks([("Ablation (10 eps)", ["ai/ablation.py", "--episodes", "10"])]))
        b_open_p = QPushButton("Open ai/policies/")
        b_open_p.clicked.connect(lambda: self._open_path(POLICIES_DIR))
        pbar.addWidget(b_ref_p)
        pbar.addWidget(b_val)
        pbar.addWidget(b_abl)
        pbar.addStretch(1)
        pbar.addWidget(b_open_p)
        pl.addLayout(pbar)
        lay.addWidget(pol_box, stretch=1)
        return w

    # ---------------- Tab 3: Verify & Reports ----------------
    def _build_verify_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(12)

        tests_box = QGroupBox("Automated Digital Twin Verification Suites")
        tg = QGridLayout(tests_box)
        tg.setSpacing(10)

        b_qtg = QPushButton("Run QTG Validator (13 checks)")
        b_qtg.clicked.connect(lambda: self._enqueue_tasks([("QTG Validator", ["tests/qtg_validator.py"])]))
        b_core = QPushButton("Run Core Twin Tests (Protocol, DT-0/2/3/5)")
        b_core.clicked.connect(lambda: self._enqueue_tasks([
            ("Protocol Test", ["shared/test_protocol.py"]),
            ("DT-0 Twin Replay", ["sim_core/test_dt0_twin.py"]),
            ("DT-2 Sensors & Faults", ["tests/test_dt2_sensors_faults.py"]),
            ("DT-3 World & METAR", ["tests/test_dt3_world_shadow.py"]),
            ("DT-5 Residual Twin", ["tests/test_dt5_residual_twin.py"]),
        ]))
        b_32 = QPushButton("Run 32-Scenario Sweep")
        b_32.clicked.connect(lambda: self._enqueue_tasks([("32 Scenarios", ["sync_pilot_v1/test_32_scenarios.py"])]))
        b_flt = QPushButton("Run Flight Trim Checks")
        b_flt.clicked.connect(lambda: self._enqueue_tasks([("Flight Checks", ["sync_pilot_v1/test_flight_checks.py"])]))
        b_sa = QPushButton("Run Shared Autonomy + HITL Test")
        b_sa.clicked.connect(lambda: self._enqueue_tasks([("Shared Autonomy Test", ["ai/test_shared_autonomy.py"])]))
        b_shd = QPushButton("Shadow Compare (Latest Log)")
        b_shd.clicked.connect(self._run_shadow_latest)

        tg.addWidget(b_qtg, 0, 0)
        tg.addWidget(b_core, 0, 1)
        tg.addWidget(b_32, 0, 2)
        tg.addWidget(b_flt, 1, 0)
        tg.addWidget(b_sa, 1, 1)
        tg.addWidget(b_shd, 1, 2)
        lay.addWidget(tests_box)

        rep_box = QGroupBox("Reports && Plots")
        rg = QGridLayout(rep_box)
        rg.setSpacing(10)
        items = [
            ("QTG Report (MD)", LOGS_DIR / "qtg" / "qtg_report.md", 0, 0),
            ("Validation Summary (MD)", LOGS_DIR / "validation" / "master_val_summary.md", 0, 1),
            ("Ablation Plot (PNG)", LOGS_DIR / "ablation" / "ablation_comparison.png", 1, 0),
            ("HITL Gate Plot (PNG)", LOGS_DIR / "ablation" / "ablation_hitl_gate.png", 1, 1),
            ("Shadow Residuals (PNG)", LOGS_DIR / "shadow" / "shadow_residuals.png", 2, 0),
            ("Open logs/ Folder", LOGS_DIR, 2, 1),
        ]
        for label, path, r, c in items:
            btn = QPushButton(label)
            btn.clicked.connect(lambda _=False, p=path: self._open_path(p))
            rg.addWidget(btn, r, c)
        lay.addWidget(rep_box)
        lay.addStretch(1)
        return w

    # ---------------- Logging & Helpers ----------------
    def _log(self, tag: str, msg: str) -> None:
        if self._closing:
            return
        colors = {
            "OK": "#34d399",
            "ERR": "#f87171",
            "WARN": "#fbbf24",
            "JSBSIM": "#38bdf8",
            "GODOT": "#a78bfa",
            "TASK": "#67e8f9",
            "INFO": "#94a3b8",
        }
        col = colors.get(tag, "#cbd5e1")
        ts = dt.datetime.now().strftime("%H:%M:%S")
        esc = msg.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.console.append(f'<span style="color:#475569">[{ts}]</span> <b style="color:{col}">[{tag}]</b> {esc}')
        self.console.moveCursor(QTextCursor.MoveOperation.End)

    def _open_path(self, path: Path) -> None:
        if not path.exists():
            QMessageBox.information(self, "Not Found", f"File or folder does not exist yet:\n{path}")
            return
        os.startfile(str(path))

    def _probe_cuda(self) -> None:
        if self._closing:
            return
        proc = QProcess(self)
        self._cuda_proc = proc
        proc.finished.connect(self._on_cuda_probe)
        proc.start(
            self.python_exe,
            ["-c", "import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"],
        )

    def _on_cuda_probe(self, _code: int, _status) -> None:
        proc = self._cuda_proc
        self._cuda_proc = None
        if self._closing or proc is None:
            return
        out = bytes(proc.readAllStandardOutput()).decode("utf-8", "replace").strip()
        if out and out != "CPU":
            short = out.replace("NVIDIA GeForce ", "").replace(" Laptop GPU", "")
            self._set_pill(self.pill_gpu, f"GPU: {short}", "ok")
        else:
            self._set_pill(self.pill_gpu, "GPU: CPU only", "off")
        proc.deleteLater()

    # ---------------- Status Polling & Tables ----------------
    def _poll_status(self) -> None:
        if self._closing:
            return
        srv_live = _port_open(JSBSIM_HOST, JSBSIM_PORT)
        if srv_live:
            self._set_pill(self.pill_jsb, f"JSBSim: :{JSBSIM_PORT} LIVE", "ok")
            self.srv_btn.setText("Stop JSBSim Server")
        elif self.jsbsim_proc and self.jsbsim_proc.state() != QProcess.ProcessState.NotRunning:
            self._set_pill(self.pill_jsb, "JSBSim: STARTING", "warn")
            self.srv_btn.setText("Stop JSBSim Server")
        else:
            self._set_pill(self.pill_jsb, "JSBSim: OFFLINE", "off")
            self.srv_btn.setText("Start JSBSim Server")

        if self.godot_proc and self.godot_proc.state() != QProcess.ProcessState.NotRunning:
            self._set_pill(self.pill_godot, "Godot: RUNNING", "info")
        else:
            self._set_pill(self.pill_godot, "Godot: IDLE", "off")

        n_logs = len(list(LOGS_DIR.glob("flight_*.jsonl"))) if LOGS_DIR.exists() else 0
        self._set_pill(self.pill_logs, f"Logs: {n_logs}", "info" if n_logs > 0 else "off")

    def _refresh_logs_table(self) -> None:
        files = sorted(LOGS_DIR.glob("flight_*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True) if LOGS_DIR.exists() else []
        self.logs_table.setRowCount(len(files))
        for r, fp in enumerate(files):
            st = fp.stat()
            parts = fp.stem.split("_")
            ac = parts[1].upper() if len(parts) > 1 else "?"
            mtime = dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            self.logs_table.setItem(r, 0, QTableWidgetItem(fp.name))
            self.logs_table.setItem(r, 1, QTableWidgetItem(ac))
            self.logs_table.setItem(r, 2, QTableWidgetItem(_fmt_size(st.st_size)))
            self.logs_table.setItem(r, 3, QTableWidgetItem(mtime))
        self._poll_status()

    def _refresh_policies_table(self) -> None:
        dirs = sorted([d for d in POLICIES_DIR.iterdir() if d.is_dir() and d.name != "hitl_history"]) if POLICIES_DIR.exists() else []
        self.pol_table.setRowCount(len(dirs))
        for r, d in enumerate(dirs):
            ac, task = "?", "?"
            meta_p = d / "meta.json"
            if meta_p.exists():
                try:
                    m = json.loads(meta_p.read_text(encoding="utf-8"))
                    ac = str(m.get("aircraft", "?"))
                    task = str(m.get("task", "?"))
                except Exception:
                    pass
            mdl = "best" if (d / "best_model.zip").exists() else ("final" if (d / "final_model.zip").exists() else "missing")
            vn = "best_vecnorm" if (d / "best_vecnorm.pkl").exists() else ("vecnorm" if (d / "vecnorm.pkl").exists() else "none")
            self.pol_table.setItem(r, 0, QTableWidgetItem(d.name))
            self.pol_table.setItem(r, 1, QTableWidgetItem(ac))
            self.pol_table.setItem(r, 2, QTableWidgetItem(task))
            self.pol_table.setItem(r, 3, QTableWidgetItem(mdl))
            self.pol_table.setItem(r, 4, QTableWidgetItem(vn))
        self.pol_table.resizeColumnsToContents()
        self.pol_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

    # ---------------- JSBSim & Godot Launching ----------------
    def _browse_godot(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Godot 4.8 Executable", "", "Executables (*.exe);;All Files (*)")
        if path:
            self.godot_exe = path
            self._log("OK", f"Godot path set: {path}")

    def _stream_proc(self, proc: QProcess, tag: str) -> None:
        if self._closing:
            return
        for raw in (proc.readAllStandardOutput(), proc.readAllStandardError()):
            txt = bytes(raw).decode("utf-8", "replace")
            for line in txt.splitlines():
                if line.strip():
                    self._log(tag, line.rstrip())

    def _start_jsbsim_server(self) -> None:
        if _port_open(JSBSIM_HOST, JSBSIM_PORT):
            self._log("INFO", f"JSBSim already listening on :{JSBSIM_PORT}.")
            return
        if self.jsbsim_proc and self.jsbsim_proc.state() != QProcess.ProcessState.NotRunning:
            return
        p = QProcess(self)
        p.setWorkingDirectory(str(REPO_ROOT))
        p.setProcessEnvironment(self._make_env())
        p.readyReadStandardOutput.connect(lambda: self._stream_proc(p, "JSBSIM"))
        p.readyReadStandardError.connect(lambda: self._stream_proc(p, "JSBSIM"))
        p.finished.connect(lambda code, _st: (self._log("INFO", f"JSBSim server exited (code={code})."), self._poll_status()))
        p.start(self.python_exe, [str(REPO_ROOT / "sync_pilot_v1" / "physics_server.py")])
        self.jsbsim_proc = p
        self._log("JSBSIM", "Starting 120 Hz JSBSim WebSocket server...")
        self._poll_status()

    def _kill_proc(self, proc: QProcess | None, wait_ms: int = 1200) -> None:
        if proc is None:
            return
        if proc.state() != QProcess.ProcessState.NotRunning:
            proc.terminate()
            if not proc.waitForFinished(wait_ms):
                proc.kill()
                proc.waitForFinished(1000)

    def _toggle_jsbsim_server(self) -> None:
        if self.jsbsim_proc and self.jsbsim_proc.state() != QProcess.ProcessState.NotRunning:
            self._kill_proc(self.jsbsim_proc)
            self._log("INFO", "JSBSim server stopped.")
        elif _port_open(JSBSIM_HOST, JSBSIM_PORT):
            QMessageBox.information(self, "External Server", f"Port {JSBSIM_PORT} is held by an external process started outside this launcher.")
        else:
            self._start_jsbsim_server()
        self._poll_status()

    def _launch_simulator(self) -> None:
        if not self.godot_exe or not Path(self.godot_exe).exists():
            QMessageBox.warning(self, "Godot Not Found", "Please select Godot_v4.8-stable_win64.exe via 'Browse Godot...'.")
            return
        if self.godot_proc and self.godot_proc.state() != QProcess.ProcessState.NotRunning:
            self._log("WARN", "Godot simulator is already running.")
            return
        if _port_open(JSBSIM_HOST, JSBSIM_PORT):
            self._spawn_godot()
        else:
            self._start_jsbsim_server()
            self.pending_godot_launch = True
            self.wait_server_ticks = 0
            self.launch_timer.start(250)
            self._log("INFO", "Waiting for JSBSim :8765 before opening Godot 4.8...")

    def _check_server_ready_for_godot(self) -> None:
        if not self.pending_godot_launch:
            self.launch_timer.stop()
            return
        self.wait_server_ticks += 1
        if _port_open(JSBSIM_HOST, JSBSIM_PORT):
            self.launch_timer.stop()
            self.pending_godot_launch = False
            self._spawn_godot()
        elif self.wait_server_ticks >= 32:  # 8 s timeout -> open Godot anyway in offline fallback
            self.launch_timer.stop()
            self.pending_godot_launch = False
            self._log("WARN", "JSBSim did not bind within 8 s — launching Godot anyway.")
            self._spawn_godot()

    def _spawn_godot(self) -> None:
        ac = self.ac_combo.currentData()
        lt = self.light_combo.currentData()
        cam = self.cam_combo.currentData()
        args = ["--path", str(GODOT_PROJECT), "--", f"--aircraft={ac}", f"--lighting={lt}", f"--camera={cam}"]
        if self.open_panel_chk.isChecked():
            args.append("--panel=1")
        if self.open_input_chk.isChecked():
            args.append("--input_vis=1")

        p = QProcess(self)
        p.setWorkingDirectory(str(GODOT_PROJECT))
        p.readyReadStandardOutput.connect(lambda: self._stream_proc(p, "GODOT"))
        p.readyReadStandardError.connect(lambda: self._stream_proc(p, "GODOT"))
        p.finished.connect(self._on_godot_finished)
        p.start(self.godot_exe, args)
        self.godot_proc = p
        self._log("GODOT", f"Launched {ac.upper()} | lighting={lt} | camera={cam}")
        self._poll_status()

    def _on_godot_finished(self, code: int, _status) -> None:
        self._log("INFO", f"Godot closed (code={code}).")
        self._refresh_logs_table()
        self._poll_status()

    def _stop_all(self) -> None:
        self.pending_godot_launch = False
        self.launch_timer.stop()
        self._stop_active_task()
        self._kill_proc(self.godot_proc)
        self._kill_proc(self.jsbsim_proc)
        self._log("INFO", "Stopped all launcher-managed processes.")
        self._poll_status()

    # ---------------- AI & Verification Task Runner ----------------
    def _enqueue_tasks(self, jobs: list[tuple[str, list[str]]]) -> None:
        if self.task_proc and self.task_proc.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(self, "Task Running", f"'{self.task_label}' is currently running. Stop it or wait for it to finish.")
            return
        self.task_queue = list(jobs)
        self._run_next_task()

    def _run_next_task(self) -> None:
        if not self.task_queue:
            self.task_label = ""
            self.task_status_lbl.setText("Ready.")
            self.stop_task_btn.setEnabled(False)
            self._refresh_logs_table()
            self._refresh_policies_table()
            return
        label, script_args = self.task_queue.pop(0)
        self.task_label = label
        self.task_status_lbl.setText(f"Running: {label}...")
        self.stop_task_btn.setEnabled(True)

        p = QProcess(self)
        p.setWorkingDirectory(str(REPO_ROOT))
        p.setProcessEnvironment(self._make_env())
        p.readyReadStandardOutput.connect(lambda: self._stream_proc(p, "TASK"))
        p.readyReadStandardError.connect(lambda: self._stream_proc(p, "TASK"))
        p.finished.connect(self._on_task_finished)
        full_args = [str(REPO_ROOT / script_args[0])] + script_args[1:]
        self._log("TASK", f"▶ Starting {label}: python {' '.join(script_args)}")
        p.start(self.python_exe, full_args)
        self.task_proc = p

    def _on_task_finished(self, code: int, _status) -> None:
        if code == 0:
            self._log("OK", f"{self.task_label} PASSED (exit=0)")
            self._run_next_task()
        else:
            self._log("ERR", f"{self.task_label} FAILED (exit={code})")
            self.task_queue.clear()
            self.task_label = ""
            self.task_status_lbl.setText(f"Failed (exit={code}). Check console.")
            self.stop_task_btn.setEnabled(False)
            self._refresh_logs_table()
            self._refresh_policies_table()

    def _stop_active_task(self) -> None:
        self.task_queue.clear()
        if self.task_proc and self.task_proc.state() != QProcess.ProcessState.NotRunning:
            self.task_proc.terminate()
            if not self.task_proc.waitForFinished(2000):
                self.task_proc.kill()
            self._log("WARN", f"Stopped task: {self.task_label}")
        self.task_status_lbl.setText("Stopped.")
        self.stop_task_btn.setEnabled(False)

    def _run_build_dataset(self) -> None:
        ac = self.ai_ac_combo.currentData()
        out_dir = f"data/{ac}_bc"
        args = ["ai/build_dataset.py", "--input-dir", "logs", "--out-dir", out_dir, "--aircraft", ac, "--action-source", self.ai_src_combo.currentData()]
        if self.ai_inc_ai.isChecked():
            args.append("--include-ai")
        if self.ai_inc_gnd.isChecked():
            args.append("--include-ground")
        self._enqueue_tasks([(f"Build Dataset ({ac})", args)])

    def _run_train_bc(self) -> None:
        ac = self.ai_ac_combo.currentData()
        ds_dir = REPO_ROOT / "data" / f"{ac}_bc"
        if not (ds_dir / "stats.json").exists():
            QMessageBox.information(self, "Dataset Missing", f"No dataset found at:\n{ds_dir}\n\nClick 'Build Dataset' first after recording flights.")
            return
        tag = self.bc_tag.text().strip() or "bc_v1"
        args = ["ai/train_bc.py", "--dataset-dir", f"data/{ac}_bc", "--tag", tag, "--epochs", str(self.bc_epochs.value()), "--device", "auto"]
        self._enqueue_tasks([(f"Train BC ({ac}/{tag})", args)])

    def _run_train_ppo(self) -> None:
        ac = self.ai_ac_combo.currentData()
        task = self.rl_task.currentText()
        tag = self.rl_tag.text().strip()
        args = [
            "ai/train.py", "--aircraft", ac, "--task", task,
            "--timesteps", str(self.rl_steps.value()),
            "--crosswind-range", f"{self.rl_cw.value():.2f}",
        ]
        if self.rl_slew.isChecked():
            args.append("--slew-limited")
        if tag:
            args += ["--tag", tag]
        self._enqueue_tasks([(f"Train PPO ({ac}/{task})", args)])

    def _run_validate_selected(self) -> None:
        row = self.pol_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select Policy", "Click a policy row in the table first.")
            return
        name = self.pol_table.item(row, 0).text()
        self._enqueue_tasks([(f"Validate {name}", ["tests/master_validation_suite.py", "--run-dirs", f"ai/policies/{name}", "--episodes", "5"])])

    def _run_shadow_latest(self) -> None:
        files = sorted(LOGS_DIR.glob("flight_*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True) if LOGS_DIR.exists() else []
        if not files:
            QMessageBox.information(self, "No Flight Logs", "Record at least one flight in Godot first so logs/flight_*.jsonl exists.")
            return
        latest = files[0]
        self._enqueue_tasks([("Shadow Compare", ["tools/shadow_compare.py", "--log", str(latest), "--out", "logs/shadow", "--mode", "human_sas"])])

    def closeEvent(self, event) -> None:
        self._closing = True
        self.launch_timer.stop()
        self.status_timer.stop()
        if self._cuda_proc is not None:
            cp = self._cuda_proc
            self._cuda_proc = None
            try:
                cp.finished.disconnect(self._on_cuda_probe)
            except Exception:
                pass
            if cp.state() != QProcess.ProcessState.NotRunning:
                cp.kill()
                cp.waitForFinished(1000)
        self._stop_active_task()
        self._kill_proc(self.godot_proc)
        if not self.keep_srv_chk.isChecked():
            self._kill_proc(self.jsbsim_proc)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SYNC-PILOT")
    app.setStyleSheet(DARK_QSS)
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    win = SyncPilotLauncher()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
