"""Islet Clicker —— 鼠标连点器 GUI 主程序（CustomTkinter 版）。

界面与功能升级点（相对 tkinter 版）：
1. 框架升级为 CustomTkinter，自带 DPI 自适应、圆角卡片与现代扁平风格。
2. 热键改为「按键捕获」：点击「设置热键」按钮后，临时挂一个 pynput 监听，
   捕获用户按下的单个键或组合键（Ctrl/Alt/Shift + 主键），转成与 clicker_core
   一致的规范 token 元组存入 self.combo，并即时美化显示。按 Esc 或再次点击可取消。
3. 统一设置区 / 状态区顺序：① 频率 ② 热键 ③ 鼠标按键。
4. 方案视觉（深蓝版）：深蓝主色、浅灰蓝背景、圆角卡片、窗口图标。
5. i18n：英文 / 简体中文，菜单切换后立即刷新全部可见文本。
6. 左上角菜单栏：设置→语言、帮助→使用说明、关于。
7. 配置持久化：语言 / 频率 / 热键 / 鼠标按键写入 config.json。

文件约定：
- 所有 GUI 构建与事件循环只在 main() 内执行；模块被 `import main` 时
  （例如冒烟测试 `python -c "import main"`）不会创建任何窗口，便于无头环境验证。
- 纯逻辑（频率 / 热键解析）仍来自 clicker_core，本文件只负责组装与 I/O。

线程模型：
- 主线程：CTk 事件循环 + 定时轮询刷新界面（避免后台线程直接写控件）。
- 全局热键监听线程：pynput.keyboard.Listener 内部自建的后台线程。
- 连点线程：独立后台线程，根据 running_flag / stop_event 循环点击鼠标。
"""

from __future__ import annotations

import json
import os
import sys
import threading
from typing import Optional

import customtkinter as ctk
import clicker_core
import tkinter as tk
from PIL import Image
from pynput.keyboard import Key, Listener as KbListener
from pynput.mouse import Button, Controller as MouseController

# ----------------------------- 常量 -----------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 状态枚举
STATE_IDLE = "idle"
STATE_RUNNING = "running"
STATE_PAUSED = "paused"

# 状态 -> i18n key
_STATE_I18N = {
    STATE_IDLE: "status_idle",
    STATE_RUNNING: "status_running",
    STATE_PAUSED: "status_paused",
}

# 品牌配色（深蓝版）
PRIMARY = "#1565C0"      # 主深蓝
PRIMARY_DARK = "#0D47A1"  # 深一档蓝色
BG = "#F0F4F8"           # 浅灰蓝背景，和深蓝 logo 协调
CARD = "#FFFFFF"
TEXT = "#2E3A39"
MUTED = "#6B7B79"
PAUSED_ORANGE = "#E08600"

# 修饰键规范 token（与 clicker_core 保持一致，用于捕获逻辑判断）
MODIFIER_TOKENS = frozenset({"ctrl", "alt", "shift", "win"})

APP_VERSION = "v1.1.0"

# ----------------------------- i18n -----------------------------
I18N: dict[str, dict[str, str]] = {
    "en": {
        "title": "Islet Clicker",
        "menu_settings": "Settings",
        "menu_language": "Language",
        "menu_help": "Help",
        "menu_howto": "How to use",
        "menu_about": "About",
        "lang_en": "English",
        "lang_zh": "简体中文",
        "card_settings": "Settings",
        "card_status": "Status",
        "lbl_frequency": "Clicks per second (0.1 ~ 1000):",
        "entry_freq_ph": "e.g. 10",
        "lbl_hotkey": "Start / Pause hotkey:",
        "btn_set_hotkey": "Set Hotkey",
        "lbl_button": "Mouse button:",
        "radio_left": "Left",
        "radio_right": "Right",
        "lbl_status": "Status:",
        "lbl_freq": "Frequency:",
        "lbl_hotkey_disp": "Hotkey:",
        "btn_toggle": "Start / Pause",
        "btn_exit": "Exit",
        "status_idle": "Idle",
        "status_running": "Clicking",
        "status_paused": "Paused",
        "capturing": "Press a key… (Esc to cancel)",
        "unit_cps": "clicks/s",
        "hint": "Tip: set frequency & hotkey, move mouse to target, press the hotkey to start/pause, close window to exit.",
        "err_freq": "Frequency must be a number between 0.1 and 1000.",
        "about_title": "About",
        "about_name": "Islet Clicker",
        "about_sub": "小岛连点器",
        "about_copy": "© Season Island",
        "howto_title": "How to use",
        "howto_text": (
            "1. Set the clicks-per-second (e.g. 10).\n"
            "2. Click 'Set Hotkey' and press a single key or a combo (Ctrl/Alt/Shift + key).\n"
            "3. Choose Left or Right mouse button.\n"
            "4. Move the mouse to the target position.\n"
            "5. Press the hotkey to start / pause auto-clicking.\n"
            "6. Close the window to stop and exit."
        ),
    },
    "zh_CN": {
        "title": "Islet Clicker",
        "menu_settings": "设置",
        "menu_language": "语言",
        "menu_help": "帮助",
        "menu_howto": "使用说明",
        "menu_about": "关于",
        "lang_en": "English",
        "lang_zh": "简体中文",
        "card_settings": "设置",
        "card_status": "状态",
        "lbl_frequency": "每秒点击次数 (0.1 ~ 1000):",
        "entry_freq_ph": "例如 10",
        "lbl_hotkey": "开始/暂停热键:",
        "btn_set_hotkey": "设置热键",
        "lbl_button": "鼠标按键:",
        "radio_left": "左键",
        "radio_right": "右键",
        "lbl_status": "当前状态:",
        "lbl_freq": "当前频率:",
        "lbl_hotkey_disp": "当前热键:",
        "btn_toggle": "开始/暂停",
        "btn_exit": "退出",
        "status_idle": "未开始",
        "status_running": "连点中",
        "status_paused": "已暂停",
        "capturing": "请按下按键…（Esc 取消）",
        "unit_cps": "次/秒",
        "hint": "提示：设好频率与热键，移动鼠标到目标位置，按热键开始/暂停，关闭窗口即退出。",
        "err_freq": "频率必须是 0.1 ~ 1000 之间的数字。",
        "about_title": "关于",
        "about_name": "Islet Clicker",
        "about_sub": "小岛连点器",
        "about_copy": "© Season Island",
        "howto_title": "使用说明",
        "howto_text": (
            "1. 设置每秒点击次数（例如 10）。\n"
            "2. 点击「设置热键」，按下单个键或组合键（Ctrl/Alt/Shift + 主键）。\n"
            "3. 选择左键或右键。\n"
            "4. 将鼠标移到目标位置。\n"
            "5. 按热键开始 / 暂停连点。\n"
            "6. 关闭窗口即停止并退出。"
        ),
    },
}


# ----------------------------- 资源路径 -----------------------------
def resource_path(relative: str) -> str:
    """返回打包内只读资源的绝对路径。

    开发态用脚本所在目录；打包态（PyInstaller --onefile）用 sys._MEIPASS 临时解压目录。
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
    else:
        base = BASE_DIR
    return os.path.join(base, relative)


def config_path() -> str:
    """返回可写配置文件 config.json 的路径。

    开发态位于项目根目录；打包态位于 exe 同级目录（_MEIPASS 只读，不能写配置）。
    """
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), "config.json")
    return os.path.join(BASE_DIR, "config.json")


# ----------------------------- 主应用 -----------------------------
class ClickerApp:
    """连点器应用：组合 CustomTkinter GUI 与后台线程。"""

    def __init__(self, root: ctk.CTk) -> None:
        self.root = root
        self.root.title(I18N["zh_CN"]["title"])
        self.root.resizable(False, False)

        # 窗口图标（打包后从 _MEIPASS 解析）
        try:
            self.root.iconbitmap(resource_path(os.path.join("assets", "logo.ico")))
        except Exception:
            pass

        # ---- 共享状态（被后台线程读写，主线程通过轮询刷新 GUI）----
        self.state = STATE_IDLE
        self.frequency_cps = 10.0
        self.interval = clicker_core.frequency_to_interval(10.0)
        self.button = "left"  # left / right
        self.combo = ("f6",)  # 规范 token 元组，由 clicker_core.parse_hotkey 产出
        self.language = "zh_CN"

        # ---- 捕获状态 ----
        self.capturing = False
        self.capture_keys: set[str] = set()
        self.capture_combo: Optional[tuple[str, ...]] = None
        self.capture_listener: Optional[KbListener] = None

        # ---- 线程控制 ----
        self.running_flag = threading.Event()  # 置位 = 正在连点
        self.stop_event = threading.Event()  # 置位 = 退出
        self.pressed: set[str] = set()  # 当前按下的 key token
        self.combo_active = False  # 组合键是否处于按下状态

        self._load_config()
        self._build_ui()
        self._build_menubar()
        self._start_threads()
        self._poll_status()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # -------------------- 资源 / 配置 --------------------
    def _t(self, key: str) -> str:
        """按当前语言取文本，缺失时回退到 key 本身。"""
        return I18N.get(self.language, I18N["zh_CN"]).get(key, key)

    def _load_config(self) -> None:
        """从 config.json 读取语言 / 频率 / 热键 / 鼠标按键；缺失或非法则使用默认值。"""
        path = config_path()
        data: dict = {}
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            data = {}

        lang = data.get("language", "zh_CN")
        self.language = lang if lang in I18N else "zh_CN"

        try:
            cps = clicker_core.parse_frequency(str(data.get("frequency", "10")))
        except Exception:
            cps = 10.0
        self.frequency_cps = cps
        self.interval = clicker_core.frequency_to_interval(cps)

        self.button = data.get("button", "left")
        if self.button not in ("left", "right"):
            self.button = "left"

        hotkey_text = data.get("hotkey", "f6")
        try:
            self.combo = clicker_core.parse_hotkey(str(hotkey_text))
        except Exception:
            self.combo = ("f6",)

    def _save_config(self) -> None:
        """将语言 / 频率 / 热键 / 鼠标按键写入 config.json。"""
        data = {
            "language": self.language,
            "frequency": f"{self.frequency_cps:g}",
            "hotkey": clicker_core.hotkey_to_text(self.combo),
            "button": self.button,
        }
        try:
            with open(config_path(), "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # -------------------- UI 构建 --------------------
    def _build_ui(self) -> None:
        self.root.configure(fg_color=BG)

        pad = 14
        # ===== 设置卡片 =====
        settings_card = ctk.CTkFrame(
            self.root, fg_color=CARD, corner_radius=14, border_width=0
        )
        settings_card.pack(fill="x", padx=pad, pady=(pad, 8))

        self.lbl_card_settings = ctk.CTkLabel(
            settings_card,
            text=self._t("card_settings"),
            font=("Segoe UI", 13, "bold"),
            text_color=PRIMARY_DARK,
            anchor="w",
        )
        self.lbl_card_settings.pack(anchor="w", padx=14, pady=(12, 6))

        # ① 频率
        freq_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        freq_row.pack(fill="x", padx=14, pady=4)
        self.lbl_frequency = ctk.CTkLabel(
            freq_row,
            text=self._t("lbl_frequency"),
            font=("Segoe UI", 12),
            text_color=TEXT,
            width=220,
            anchor="w",
        )
        self.lbl_frequency.pack(side="left")
        self.cps_var = tk.StringVar(value=f"{self.frequency_cps:g}")
        self.entry_freq = ctk.CTkEntry(
            freq_row,
            textvariable=self.cps_var,
            width=110,
            placeholder_text=self._t("entry_freq_ph"),
            border_color=PRIMARY,
            corner_radius=8,
        )
        self.entry_freq.pack(side="right")
        self.entry_freq.bind("<Return>", lambda _e: self.apply_frequency())
        self.entry_freq.bind("<FocusOut>", lambda _e: self.apply_frequency())

        # ② 热键（捕获）
        hk_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        hk_row.pack(fill="x", padx=14, pady=4)
        self.lbl_hotkey = ctk.CTkLabel(
            hk_row,
            text=self._t("lbl_hotkey"),
            font=("Segoe UI", 12),
            text_color=TEXT,
            width=220,
            anchor="w",
        )
        self.lbl_hotkey.pack(side="left")
        self.btn_set_hotkey = ctk.CTkButton(
            hk_row,
            text=self._t("btn_set_hotkey"),
            command=self.start_capture,
            fg_color=PRIMARY,
            hover_color=PRIMARY_DARK,
            text_color="#FFFFFF",
            corner_radius=8,
            width=110,
        )
        self.btn_set_hotkey.pack(side="right")

        self.lbl_hotkey_val = ctk.CTkLabel(
            settings_card,
            text=clicker_core.format_hotkey_display(self.combo) or "—",
            font=("Segoe UI", 12, "bold"),
            text_color=PRIMARY_DARK,
            anchor="e",
        )
        self.lbl_hotkey_val.pack(anchor="e", padx=14, pady=(0, 6))

        # ③ 鼠标按键
        btn_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(2, 12))
        self.lbl_button = ctk.CTkLabel(
            btn_row,
            text=self._t("lbl_button"),
            font=("Segoe UI", 12),
            text_color=TEXT,
            width=220,
            anchor="w",
        )
        self.lbl_button.pack(side="left")
        self.btn_var = tk.StringVar(value=self.button)
        self.radio_left = ctk.CTkRadioButton(
            btn_row,
            text=self._t("radio_left"),
            variable=self.btn_var,
            value="left",
            command=self.on_button_change,
            fg_color=PRIMARY,
            border_color=PRIMARY_DARK,
            hover_color=PRIMARY,
        )
        self.radio_left.pack(side="left", padx=(0, 12))
        self.radio_right = ctk.CTkRadioButton(
            btn_row,
            text=self._t("radio_right"),
            variable=self.btn_var,
            value="right",
            command=self.on_button_change,
            fg_color=PRIMARY,
            border_color=PRIMARY_DARK,
            hover_color=PRIMARY,
        )
        self.radio_right.pack(side="left")

        # ===== 状态卡片 =====
        status_card = ctk.CTkFrame(
            self.root, fg_color=CARD, corner_radius=14, border_width=0
        )
        status_card.pack(fill="x", padx=pad, pady=(0, 8))

        self.lbl_card_status = ctk.CTkLabel(
            status_card,
            text=self._t("card_status"),
            font=("Segoe UI", 13, "bold"),
            text_color=PRIMARY_DARK,
            anchor="w",
        )
        self.lbl_card_status.pack(anchor="w", padx=14, pady=(12, 6))

        # ① 状态
        s1 = ctk.CTkFrame(status_card, fg_color="transparent")
        s1.pack(fill="x", padx=14, pady=3)
        self.lbl_status = ctk.CTkLabel(
            s1, text=self._t("lbl_status"), font=("Segoe UI", 12),
            text_color=TEXT, width=120, anchor="w",
        )
        self.lbl_status.pack(side="left")
        self.lbl_status_val = ctk.CTkLabel(
            s1, text=self._t(_STATE_I18N[self.state]), font=("Segoe UI", 12, "bold"),
            text_color=MUTED, anchor="w",
        )
        self.lbl_status_val.pack(side="left")

        # ② 频率
        s2 = ctk.CTkFrame(status_card, fg_color="transparent")
        s2.pack(fill="x", padx=14, pady=3)
        self.lbl_freq = ctk.CTkLabel(
            s2, text=self._t("lbl_freq"), font=("Segoe UI", 12),
            text_color=TEXT, width=120, anchor="w",
        )
        self.lbl_freq.pack(side="left")
        self.lbl_freq_val = ctk.CTkLabel(
            s2, text="", font=("Segoe UI", 12, "bold"),
            text_color=PRIMARY_DARK, anchor="w",
        )
        self.lbl_freq_val.pack(side="left")

        # ③ 热键
        s3 = ctk.CTkFrame(status_card, fg_color="transparent")
        s3.pack(fill="x", padx=14, pady=(3, 12))
        self.lbl_hotkey_disp = ctk.CTkLabel(
            s3, text=self._t("lbl_hotkey_disp"), font=("Segoe UI", 12),
            text_color=TEXT, width=120, anchor="w",
        )
        self.lbl_hotkey_disp.pack(side="left")
        self.lbl_hotkey_disp_val = ctk.CTkLabel(
            s3, text=clicker_core.format_hotkey_display(self.combo) or "—",
            font=("Segoe UI", 12, "bold"), text_color=PRIMARY_DARK, anchor="w",
        )
        self.lbl_hotkey_disp_val.pack(side="left")

        # ===== 操作按钮 =====
        action_row = ctk.CTkFrame(self.root, fg_color="transparent")
        action_row.pack(fill="x", padx=pad, pady=(0, 6))
        self.btn_toggle = ctk.CTkButton(
            action_row,
            text=self._t("btn_toggle"),
            command=self.toggle,
            fg_color=PRIMARY,
            hover_color=PRIMARY_DARK,
            text_color="#FFFFFF",
            corner_radius=10,
        )
        self.btn_toggle.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.btn_exit = ctk.CTkButton(
            action_row,
            text=self._t("btn_exit"),
            command=self.on_close,
            fg_color="#E3E8EF",
            hover_color="#CBD3DD",
            text_color=TEXT,
            corner_radius=10,
        )
        self.btn_exit.pack(side="left", expand=True, fill="x", padx=(6, 0))

        # 错误提示
        self.error_var = tk.StringVar(value="")
        self.lbl_error = ctk.CTkLabel(
            self.root, textvariable=self.error_var, font=("Segoe UI", 11),
            text_color="#D64545", anchor="w",
        )
        self.lbl_error.pack(fill="x", padx=pad, pady=(2, 0))

        # 底部提示
        self.lbl_hint = ctk.CTkLabel(
            self.root, text=self._t("hint"), font=("Segoe UI", 10),
            text_color=MUTED, anchor="w", wraplength=400,
        )
        self.lbl_hint.pack(fill="x", padx=pad, pady=(6, pad))

    def _build_menubar(self) -> None:
        """构建左上角菜单栏（标准 tkinter Menu 挂到 CTk 窗口）。"""
        menubar = tk.Menu(self.root)

        # 设置 -> 语言
        settings_menu = tk.Menu(menubar, tearoff=0)
        lang_menu = tk.Menu(settings_menu, tearoff=0)
        self.lang_var = tk.StringVar(value=self.language)
        lang_menu.add_radiobutton(
            label=self._t("lang_en"), variable=self.lang_var, value="en",
            command=lambda: self.set_language("en"),
        )
        lang_menu.add_radiobutton(
            label=self._t("lang_zh"), variable=self.lang_var, value="zh_CN",
            command=lambda: self.set_language("zh_CN"),
        )
        settings_menu.add_cascade(label=self._t("menu_language"), menu=lang_menu)
        menubar.add_cascade(label=self._t("menu_settings"), menu=settings_menu)

        # 帮助 -> 使用说明
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(
            label=self._t("menu_howto"), command=self._show_help
        )
        menubar.add_cascade(label=self._t("menu_help"), menu=help_menu)

        # 关于
        menubar.add_command(label=self._t("menu_about"), command=self._show_about)

        self.root.configure(menu=menubar)

    # -------------------- i18n 刷新 --------------------
    def refresh_texts(self) -> None:
        """遍历保存的控件引用，按当前语言刷新全部可见文本。"""
        self.root.title(self._t("title"))

        # 刷新所有静态文本标签（卡片标题 / 字段标签 / 状态前缀 / 底部提示）
        self.lbl_card_settings.configure(text=self._t("card_settings"))
        self.lbl_card_status.configure(text=self._t("card_status"))
        self.lbl_frequency.configure(text=self._t("lbl_frequency"))
        self.lbl_hotkey.configure(text=self._t("lbl_hotkey"))
        self.lbl_button.configure(text=self._t("lbl_button"))
        self.lbl_status.configure(text=self._t("lbl_status"))
        self.lbl_freq.configure(text=self._t("lbl_freq"))
        self.lbl_hotkey_disp.configure(text=self._t("lbl_hotkey_disp"))
        self.lbl_hint.configure(text=self._t("hint"))

        self.btn_set_hotkey.configure(
            text=self._t("capturing") if self.capturing else self._t("btn_set_hotkey")
        )
        self.entry_freq.configure(placeholder_text=self._t("entry_freq_ph"))
        self.radio_left.configure(text=self._t("radio_left"))
        self.radio_right.configure(text=self._t("radio_right"))
        self.btn_toggle.configure(text=self._t("btn_toggle"))
        self.btn_exit.configure(text=self._t("btn_exit"))
        self.lbl_error.configure(text=self.error_var.get())

        # 重新构建菜单以刷新菜单项文本
        self._build_menubar()
        # 刷新状态区数值（状态值需翻译）
        self._refresh_status()

    def set_language(self, lang: str) -> None:
        if lang not in I18N:
            return
        self.language = lang
        self.lang_var.set(lang)
        self.refresh_texts()
        self._save_config()

    # -------------------- 设置应用 --------------------
    def apply_frequency(self) -> None:
        """读取并校验频率输入，更新运行参数；失败时在界面提示错误。"""
        self.error_var.set("")
        try:
            cps = clicker_core.parse_frequency(self.cps_var.get())
        except ValueError:
            self.error_var.set(self._t("err_freq"))
            self.cps_var.set(f"{self.frequency_cps:g}")
            return
        self.frequency_cps = cps
        self.interval = clicker_core.frequency_to_interval(cps)
        self._save_config()
        self._refresh_status()

    def on_button_change(self) -> None:
        """鼠标按键切换：更新运行参数并持久化。"""
        self.button = self.btn_var.get() or "left"
        self._save_config()

    # -------------------- 热键捕获 --------------------
    def start_capture(self) -> None:
        """进入 / 退出热键捕获模式。

        再次点击按钮可取消当前捕获；捕获期间主热键监听被临时停用，避免冲突。
        """
        if self.capturing:
            self.cancel_capture()
            return

        # 停用主热键监听，仅保留临时捕获监听，避免重复处理按键
        self._stop_main_listener()

        self.capturing = True
        self.capture_keys = set()
        self.capture_combo = None
        self._update_capture_ui()
        self.capture_listener = KbListener(
            on_press=self._on_capture_press,
            on_release=self._on_capture_release,
        )
        self.capture_listener.start()

    def _on_capture_press(self, key) -> None:
        token = self._key_to_token(key)
        if token is None:
            return
        if token == "esc":
            # Esc 取消捕获
            self.root.after(0, self.cancel_capture)
            return
        self.capture_keys.add(token)
        if token in MODIFIER_TOKENS:
            # 仅修饰键，继续等待主键
            return
        # 捕获到主键：组合 = 已按下的修饰键(字母序) + 主键
        modifiers = sorted(k for k in self.capture_keys if k in MODIFIER_TOKENS)
        self.capture_combo = tuple(modifiers) + (token,)
        self.root.after(0, self.finish_capture)

    def _on_capture_release(self, key) -> None:
        token = self._key_to_token(key)
        if token is not None:
            self.capture_keys.discard(token)

    def finish_capture(self) -> None:
        """捕获完成：写入 self.combo、恢复主监听、刷新 UI 与配置。

        守卫：若已不在捕获态（如 OS 按键自动重复导致 root.after 重复调度），
        直接返回，避免重复启动主热键监听造成一次热键被 toggle 两次。
        """
        if not self.capturing:
            return
        if self.capture_combo is not None:
            self.combo = self.capture_combo
        self.capturing = False
        self._stop_capture_listener()
        self._start_main_listener()
        self._update_capture_ui()
        self._refresh_status()
        self._save_config()

    def cancel_capture(self) -> None:
        """取消捕获：恢复原状，重启主监听。"""
        self.capturing = False
        self._stop_capture_listener()
        self._start_main_listener()
        self._update_capture_ui()

    def _update_capture_ui(self) -> None:
        """根据捕获状态刷新按钮文案与热键显示。"""
        if self.capturing:
            self.btn_set_hotkey.configure(text=self._t("capturing"), fg_color=PAUSED_ORANGE)
        else:
            self.btn_set_hotkey.configure(text=self._t("btn_set_hotkey"), fg_color=PRIMARY)
        self.lbl_hotkey_val.configure(text=clicker_core.format_hotkey_display(self.combo) or "—")
        self.lbl_hotkey_disp_val.configure(text=clicker_core.format_hotkey_display(self.combo) or "—")

    def _stop_capture_listener(self) -> None:
        if self.capture_listener is not None:
            try:
                self.capture_listener.stop()
            except Exception:
                pass
            self.capture_listener = None

    # -------------------- 状态切换 --------------------
    def toggle(self) -> None:
        """在 未开始 / 连点中 / 已暂停 之间切换。仅修改共享状态与 Event。"""
        if self.state == STATE_IDLE:
            self.state = STATE_RUNNING
            self.running_flag.set()
        elif self.state == STATE_RUNNING:
            self.state = STATE_PAUSED
            self.running_flag.clear()
        elif self.state == STATE_PAUSED:
            self.state = STATE_RUNNING
            self.running_flag.set()

    # -------------------- 后台线程 --------------------
    def _start_threads(self) -> None:
        self.mouse = MouseController()
        # 连点循环线程
        self.click_thread = threading.Thread(target=self._click_loop, daemon=True)
        self.click_thread.start()
        # 全局热键监听线程
        self._start_main_listener()

    def _start_main_listener(self) -> None:
        """（重新）启动主热键监听。每次都新建 Listener 对象，确保可重复启动。"""
        self.pressed.clear()
        self.combo_active = False
        self.key_listener = KbListener(
            on_press=self._on_press, on_release=self._on_release
        )
        self.key_listener.start()

    def _stop_main_listener(self) -> None:
        if getattr(self, "key_listener", None) is not None:
            try:
                self.key_listener.stop()
            except Exception:
                pass

    def _on_press(self, key) -> None:
        if self.capturing:
            return  # 捕获期间主监听不触发连点
        token = self._key_to_token(key)
        if token is None:
            return
        self.pressed.add(token)
        if self._combo_fully_pressed() and not self.combo_active:
            self.combo_active = True
            self.toggle()

    def _on_release(self, key) -> None:
        token = self._key_to_token(key)
        if token is None:
            return
        self.pressed.discard(token)
        if not self._combo_fully_pressed():
            self.combo_active = False

    def _combo_fully_pressed(self) -> bool:
        return all(t in self.pressed for t in self.combo)

    @staticmethod
    def _key_to_token(key) -> Optional[str]:
        """将 pynput 的 Key 对象转换为与 clicker_core.parse_hotkey 一致的规范 token。"""
        try:
            if getattr(key, "char", None) is not None:
                return key.char.lower()
            name = getattr(key, "name", None)
            if not name:
                return None
            return clicker_core.normalize_key_name(name)
        except Exception:
            return None

    def _click_loop(self) -> None:
        """连点循环：running_flag 置位时按 interval 点击，否则短暂等待。"""
        while not self.stop_event.is_set():
            if self.running_flag.is_set():
                try:
                    btn = Button.left if self.button == "left" else Button.right
                    self.mouse.click(btn)
                except Exception:
                    pass
                self.stop_event.wait(self.interval)
            else:
                self.stop_event.wait(0.1)

    # -------------------- 界面刷新（仅主线程调用）--------------------
    def _refresh_status(self) -> None:
        state_key = _STATE_I18N.get(self.state, self.state)
        self.lbl_status_val.configure(text=self._t(state_key))
        color = {
            STATE_IDLE: MUTED,
            STATE_RUNNING: PRIMARY_DARK,
            STATE_PAUSED: PAUSED_ORANGE,
        }.get(self.state, MUTED)
        self.lbl_status_val.configure(text_color=color)
        self.lbl_freq_val.configure(text=f"{self.frequency_cps:g} {self._t('unit_cps')}")
        self.lbl_hotkey_disp_val.configure(
            text=clicker_core.format_hotkey_display(self.combo) or "—"
        )

    def _poll_status(self) -> None:
        """主线程定时轮询，把后台线程改写的共享状态同步到界面。"""
        self._refresh_status()
        self.root.after(200, self._poll_status)

    # -------------------- 弹窗 --------------------
    def _show_help(self) -> None:
        win = ctk.CTkToplevel(self.root)
        win.title(self._t("howto_title"))
        win.geometry("460x300")
        win.resizable(False, False)
        win.configure(fg_color=BG)
        try:
            win.iconbitmap(resource_path(os.path.join("assets", "logo.ico")))
        except Exception:
            pass
        ctk.CTkLabel(
            win, text=self._t("howto_title"), font=("Segoe UI", 14, "bold"),
            text_color=PRIMARY_DARK,
        ).pack(pady=(16, 8))
        ctk.CTkLabel(
            win, text=self._t("howto_text"), font=("Segoe UI", 12),
            text_color=TEXT, justify="left", wraplength=420,
        ).pack(padx=20, pady=6)
        ctk.CTkButton(
            win, text="OK", command=win.destroy, fg_color=PRIMARY,
            hover_color=PRIMARY_DARK, text_color="#FFFFFF", width=100,
        ).pack(pady=14)

    def _show_about(self) -> None:
        win = ctk.CTkToplevel(self.root)
        win.title(self._t("about_title"))
        win.geometry("320x340")
        win.resizable(False, False)
        win.configure(fg_color=BG)
        try:
            win.iconbitmap(resource_path(os.path.join("assets", "logo.ico")))
        except Exception:
            pass

        try:
            img = Image.open(resource_path(os.path.join("assets", "logo.ico"))).convert("RGBA")
            ctk_img = ctk.CTkImage(light_image=img, size=(96, 96))
            logo_lbl = ctk.CTkLabel(win, image=ctk_img, text="")
            logo_lbl.image = ctk_img  # 保持引用，避免被回收
            logo_lbl.pack(pady=(18, 4))
        except Exception:
            pass

        ctk.CTkLabel(
            win, text=self._t("about_name"), font=("Segoe UI", 16, "bold"),
            text_color=PRIMARY_DARK,
        ).pack(pady=2)
        ctk.CTkLabel(
            win, text=self._t("about_sub"), font=("Segoe UI", 12), text_color=MUTED,
        ).pack()
        ctk.CTkLabel(
            win, text=APP_VERSION, font=("Segoe UI", 12), text_color=MUTED,
        ).pack(pady=4)
        ctk.CTkLabel(
            win, text=self._t("about_copy"), font=("Segoe UI", 11), text_color=MUTED,
        ).pack(pady=(2, 14))
        ctk.CTkButton(
            win, text="OK", command=win.destroy, fg_color=PRIMARY,
            hover_color=PRIMARY_DARK, text_color="#FFFFFF", width=100,
        ).pack(pady=8)

    # -------------------- 退出 --------------------
    def on_close(self) -> None:
        self.stop_event.set()
        self._stop_main_listener()
        self._stop_capture_listener()
        self._save_config()
        try:
            self.root.destroy()
        except Exception:
            pass


def main() -> None:
    """程序入口：初始化 DPI 缩放、创建窗口并启动事件循环。"""
    # 让进程感知系统 DPI，配合 CustomTkinter 自动缩放，保证高分屏清晰不糊
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except Exception:
        pass

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")  # 仅作为兜底主题，配色由控件显式指定

    root = ctk.CTk()
    root.geometry("460x600")

    # DPI 自适应：读取 CustomTkinter 自动推算的缩放，并限制在合理区间，避免过大/过小
    try:
        scaling = ctk.get_window_scaling()
    except Exception:
        scaling = 1.0
    scaling = max(0.8, min(scaling, 1.6))
    try:
        ctk.set_window_scaling(scaling)
        ctk.set_widget_scaling(scaling)
    except Exception:
        pass

    ClickerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
