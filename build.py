"""构建脚本：将项目打包为单个 Windows exe（CustomTkinter 版）。

用法（在隔离 venv 中）：
    python build.py

等价于 README 中给出的 pyinstaller 命令。关键变化：
- 增加 customtkinter 的资源收集（--collect-submodules / --collect-data-files /
  --hidden-import），确保主题 json 与内部资源被正确打包。
- 保留 pynput 的 win32 后端 hidden-import 与 --collect-submodules。
- 将 assets 目录作为数据文件打进 exe（--add-data "assets;assets"），
  代码中通过 sys._MEIPASS 解析（见 main.resource_path）。
- 用 assets/logo.ico 作为 exe 图标（--icon）。
"""

from __future__ import annotations

import PyInstaller.__main__


def main() -> None:
    PyInstaller.__main__.run(
        [
            "main.py",
            "--onefile",
            "--windowed",
            "--name",
            "连点器",
            "--icon",
            "assets/logo.ico",
            "--add-data",
            "assets;assets",
            # customtkinter 资源收集：--collect-all 兼容 PyInstaller 6/7，
            # 一次性收集子模块与主题 json 等数据文件
            "--collect-all",
            "customtkinter",
            "--hidden-import",
            "customtkinter",
            # pynput 资源收集（全局热键 / 鼠标点击依赖 win32 后端）
            "--hidden-import",
            "pynput.keyboard._win32",
            "--hidden-import",
            "pynput.mouse._win32",
            "--collect-all",
            "pynput",
            "--distpath",
            "dist",
            "--workpath",
            "build",
            "--clean",
        ]
    )


if __name__ == "__main__":
    main()
