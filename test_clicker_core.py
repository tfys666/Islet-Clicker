"""点击测试：纯逻辑核心模块 clicker_core 的单元测试。

覆盖：
- 频率(次/秒) <-> 间隔(秒) 转换
- 频率文本解析
- 快捷键文本解析 / 反向格式化 / 美化显示
- pynput 键名归一化

运行方式（在项目根目录）：
    python -m pytest tests/test_clicker_core.py -v
"""

import os
import sys

import pytest

# 将项目根目录加入搜索路径，使 clicker_core 可被直接导入
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from clicker_core import (
    frequency_to_interval,
    parse_frequency,
    parse_hotkey,
    hotkey_to_text,
    format_hotkey_display,
    normalize_key_name,
)


class TestFrequencyToInterval:
    """frequency_to_interval: 频率(次/秒) -> 间隔(秒) = 1 / cps。"""

    def test_normal_10_to_0_1(self):
        # Arrange / Act / Assert
        assert frequency_to_interval(10) == pytest.approx(0.1)

    def test_normal_0_5_to_2_0(self):
        assert frequency_to_interval(0.5) == pytest.approx(2.0)

    def test_fractional_cps(self):
        assert frequency_to_interval(4) == pytest.approx(0.25)

    def test_string_cps_accepted(self):
        # 源码内部会 float() 转换，字符串数字也算合法输入
        assert frequency_to_interval("8") == pytest.approx(0.125)

    @pytest.mark.parametrize("bad", [None, 0, 0.0, -1, -0.5])
    def test_rejects_none_zero_negative(self, bad):
        with pytest.raises(ValueError):
            frequency_to_interval(bad)

    @pytest.mark.parametrize("bad", ["abc", "1.2.3", "x"])
    def test_rejects_non_numeric(self, bad):
        with pytest.raises(ValueError):
            frequency_to_interval(bad)


class TestParseFrequency:
    """parse_frequency: 解析频率文本，返回正数；异常路径覆盖空/负/>1000/非数字。"""

    @pytest.mark.parametrize("text, expected", [
        ("10", 10.0),
        ("0.5", 0.5),
        (" 20 ", 20.0),
        ("1000", 1000.0),
    ])
    def test_normal(self, text, expected):
        assert parse_frequency(text) == pytest.approx(expected)

    @pytest.mark.parametrize("bad", ["", "   ", None])
    def test_empty(self, bad):
        with pytest.raises(ValueError):
            parse_frequency(bad)

    @pytest.mark.parametrize("bad", ["-1", "-0.5", "0", "0.0", "-10"])
    def test_non_positive(self, bad):
        with pytest.raises(ValueError):
            parse_frequency(bad)

    def test_boundary_too_large(self):
        # 1000 合法，1001 超限
        parse_frequency("1000")
        with pytest.raises(ValueError):
            parse_frequency("1001")

    @pytest.mark.parametrize("bad", ["abc", "10x", "1,000"])
    def test_non_numeric(self, bad):
        with pytest.raises(ValueError):
            parse_frequency(bad)


class TestParseHotkey:
    """parse_hotkey: 文本 -> (修饰键..., 主键)，修饰键按字母序。"""

    @pytest.mark.parametrize("text, expected", [
        ("F6", ("f6",)),
        ("g", ("g",)),
        ("ctrl+f6", ("ctrl", "f6")),
        ("shift+ctrl+a", ("ctrl", "shift", "a")),
        ("CTRL+F6", ("ctrl", "f6")),          # 大小写不敏感
        ("Alt+G", ("alt", "g")),
        ("ctrl + f6", ("ctrl", "f6")),        # 空格容错
        ("  shift + ctrl + a  ", ("ctrl", "shift", "a")),
    ])
    def test_normal(self, text, expected):
        assert parse_hotkey(text) == expected

    @pytest.mark.parametrize("bad", ["", "   ", None])
    def test_empty(self, bad):
        with pytest.raises(ValueError):
            parse_hotkey(bad)

    def test_empty_segment(self):
        # "ctrl+" 含空片段
        with pytest.raises(ValueError):
            parse_hotkey("ctrl+")

    def test_two_modifiers_no_main(self):
        # "ctrl+ctrl"：重复修饰可接受，但无主键应报错
        with pytest.raises(ValueError):
            parse_hotkey("ctrl+ctrl")

    def test_multiple_main_keys(self):
        # "ctrl+f6+x"：多主键报错
        with pytest.raises(ValueError):
            parse_hotkey("ctrl+f6+x")

    def test_multi_main_letters(self):
        # "a+b"：两个字母主键报错
        with pytest.raises(ValueError):
            parse_hotkey("a+b")

    def test_unknown_key(self):
        # "abc"：无法识别的键报错
        with pytest.raises(ValueError):
            parse_hotkey("abc")


class TestHotkeyToText:
    """hotkey_to_text: token 元组 -> '+' 文本，要求与 parse_hotkey 往返一致。"""

    @pytest.mark.parametrize("combo, expected", [
        (("ctrl", "f6"), "ctrl+f6"),
        (("alt", "g"), "alt+g"),
        (("f6",), "f6"),
    ])
    def test_basic(self, combo, expected):
        assert hotkey_to_text(combo) == expected

    def test_round_trip_single(self):
        combo = parse_hotkey("ctrl+f6")
        assert hotkey_to_text(combo) == "ctrl+f6"

    def test_round_trip_multi_modifier(self):
        combo = parse_hotkey("shift+ctrl+a")
        assert combo == ("ctrl", "shift", "a")
        assert hotkey_to_text(combo) == "ctrl+shift+a"

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            hotkey_to_text(())


class TestFormatHotkeyDisplay:
    """format_hotkey_display: 美化显示，方向键映射为箭头。"""

    @pytest.mark.parametrize("combo, expected", [
        (("ctrl", "f6"), "Ctrl+F6"),
        (("f6",), "F6"),
        (("alt", "g"), "Alt+G"),
        (("up",), "↑"),
        (("down",), "↓"),
        (("left",), "←"),
        (("right",), "→"),
        (("ctrl", "shift", "a"), "Ctrl+Shift+A"),
        (("win", "f6"), "Win+F6"),
    ])
    def test_normal(self, combo, expected):
        assert format_hotkey_display(combo) == expected

    def test_empty_returns_empty(self):
        assert format_hotkey_display(()) == ""


class TestNormalizeKeyName:
    """normalize_key_name: pynput 键名归一化。"""

    @pytest.mark.parametrize("name, expected", [
        ("page_up", "pageup"),
        ("ctrl_r", "ctrl"),
        ("ctrl_l", "ctrl"),
        ("alt_r", "alt"),
        ("cmd", "win"),
        ("", None),
        ("f6", "f6"),
        ("F6", "f6"),
        ("PageUp", "pageup"),
        ("xyz", "xyz"),          # 未知名返回原值（小写）
    ])
    def test_normal(self, name, expected):
        assert normalize_key_name(name) == expected

    def test_none(self):
        assert normalize_key_name(None) is None
