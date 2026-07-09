"""clicker_core — 鼠标连点器的纯逻辑模块（不依赖 tkinter / pynput）。

该模块与 UI 和输入设备完全解耦，便于单元测试。主要职责：
1. 频率（次/秒）与点击间隔（秒）的相互转换；
2. 用户可输入的快捷键文本（如 "F6"、"ctrl+f6"、"alt+g"）的解析与反向格式化；
3. pynput 物理按键名到规范 token 的归一化；
4. 其它输入校验小工具。
"""

from __future__ import annotations

__all__ = [
    "frequency_to_interval",
    "parse_frequency",
    "parse_hotkey",
    "hotkey_to_text",
    "format_hotkey_display",
    "normalize_key_name",
]

# 修饰键别名 -> 规范 token
MODIFIER_ALIASES: dict[str, str] = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "ctl": "ctrl",
    "alt": "alt",
    "shift": "shift",
    "win": "win",
    "windows": "win",
    "super": "win",
    "cmd": "win",
}
MODIFIERS = frozenset(MODIFIER_ALIASES.values())

# 主键别名 -> 规范 token
_KEY_ALIASES_RAW: dict[str, str] = {
    "esc": "esc",
    "escape": "esc",
    "enter": "enter",
    "return": "enter",
    "space": "space",
    "spacebar": "space",
    "tab": "tab",
    "backspace": "backspace",
    "bksp": "backspace",
    "delete": "delete",
    "del": "delete",
    "home": "home",
    "end": "end",
    "pageup": "pageup",
    "page_up": "pageup",
    "pgup": "pageup",
    "pagedown": "pagedown",
    "page_down": "pagedown",
    "pgdn": "pagedown",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "insert": "insert",
    "ins": "insert",
    "printscreen": "printscreen",
    "print_sc": "printscreen",
    "print_screen": "printscreen",
}
# 补充 F1..F12
for _i in range(1, 13):
    _KEY_ALIASES_RAW[f"f{_i}"] = f"f{_i}"
KEY_ALIASES: dict[str, str] = _KEY_ALIASES_RAW

# 显示用美化映射
_DISPLAY_MAP: dict[str, str] = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "win": "Win",
    "esc": "Esc",
    "enter": "Enter",
    "space": "Space",
    "tab": "Tab",
    "backspace": "Backspace",
    "delete": "Delete",
    "home": "Home",
    "end": "End",
    "pageup": "PageUp",
    "pagedown": "PageDown",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
    "insert": "Insert",
    "printscreen": "PrtSc",
}


def frequency_to_interval(cps: float) -> float:
    """将点击频率（次/秒）转换为点击间隔（秒）。

    Args:
        cps: 每秒点击次数，必须为正实数。

    Returns:
        点击间隔（秒），等于 1 / cps。

    Raises:
        ValueError: 当 cps 为 None、无法转换为数字或不是正数时。
    """
    if cps is None:
        raise ValueError("频率(cps)不能为 None")
    try:
        value = float(cps)
    except (TypeError, ValueError):
        raise ValueError(f"频率必须是数字，收到: {cps!r}")
    if value <= 0:
        raise ValueError("频率必须大于 0")
    return 1.0 / value


def parse_frequency(text: str) -> float:
    """解析用户输入的频率文本，返回校验后的正浮点数（次/秒）。

    Raises:
        ValueError: 文本为空、非数字或 <= 0。
    """
    raw = "" if text is None else str(text).strip()
    if not raw:
        raise ValueError("频率不能为空")
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"频率必须是数字，收到: {text!r}")
    if value <= 0:
        raise ValueError("频率必须大于 0")
    if value > 1000:
        raise ValueError("频率过大（建议不超过 1000 次/秒）")
    return value


def parse_hotkey(text: str) -> tuple[str, ...]:
    """将用户可输入的快捷键文本解析为规范化 token 元组。

    支持形如 "F6"、"ctrl+f6"、"alt+g"、"shift+ctrl+a" 的输入。
    返回值为 (修饰键..., 主键)，修饰键按字母序排列，主键在末尾。

    Raises:
        ValueError: 文本为空、含未识别按键、缺少主键或有多个主键。
    """
    raw = "" if text is None else str(text).strip()
    if not raw:
        raise ValueError("快捷键文本不能为空")
    parts = [p.strip().lower() for p in raw.split("+")]
    if any(p == "" for p in parts):
        raise ValueError("快捷键包含空的按键片段")

    modifiers: list[str] = []
    main: str | None = None
    seen: set[str] = set()

    for p in parts:
        if p in MODIFIER_ALIASES:
            token = MODIFIER_ALIASES[p]
            if token not in seen:
                modifiers.append(token)
                seen.add(token)
            continue
        canon = KEY_ALIASES.get(p)
        if canon is not None:
            if main is not None:
                raise ValueError("快捷键只能包含一个主键（非修饰键）")
            main = canon
            seen.add(canon)
            continue
        if len(p) == 1:
            if main is not None:
                raise ValueError("快捷键只能包含一个主键（非修饰键）")
            main = p
            seen.add(p)
            continue
        raise ValueError(f"无法识别的按键: {p!r}")

    if main is None:
        raise ValueError("快捷键必须包含一个主键（非修饰键）")
    return tuple(sorted(modifiers)) + (main,)


def hotkey_to_text(combo: tuple[str, ...]) -> str:
    """将规范化 token 元组反向转换为 '+' 连接的文本。"""
    combo = tuple(combo)
    if not combo:
        raise ValueError("组合键不能为空")
    return "+".join(combo)


def format_hotkey_display(combo: tuple[str, ...]) -> str:
    """将规范化 token 元组格式化为便于阅读的中文/符号显示文本。"""
    if not combo:
        return ""
    parts: list[str] = []
    for token in combo:
        if token in _DISPLAY_MAP:
            parts.append(_DISPLAY_MAP[token])
        elif token.startswith("f") and token[1:].isdigit():
            parts.append(token.upper())
        else:
            parts.append(token.upper())
    return "+".join(parts)


def normalize_key_name(name: str) -> str | None:
    """将 pynput 按键名（如 'page_up'、'ctrl_r'）归一化为规范 token。

    用于把后台监听线程捕获到的物理按键映射到与 parse_hotkey 一致的表示。
    返回 None 表示名称无效。
    """
    if not name:
        return None
    name = name.lower()
    if name.endswith("_l") or name.endswith("_r"):
        name = name[:-2]
    if name == "cmd":
        name = "win"
    return KEY_ALIASES.get(name, name)
