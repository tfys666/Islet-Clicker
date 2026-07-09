# Islet Clicker · 小岛连点器

> A lightweight single-file Windows auto-clicker. / 一个开箱即用的 Windows 单文件鼠标连点器。

[![platform](https://img.shields.io/badge/platform-Windows-blue)](https://www.microsoft.com/windows)
[![language](https://img.shields.io/badge/language-Python%203.13-3776AB)](https://www.python.org)
[![license](https://img.shields.io/badge/license-See%20LICENSE-green)](#许可证与版权)

**Islet Clicker（小岛连点器）** 是一款面向 Windows 桌面的轻量鼠标连点工具。它以单个 `exe` 文件交付，下载后双击即可运行，无需安装任何依赖。界面采用现代扁平设计、支持高分屏 DPI 自适应、中英文一键切换，并通过「按键捕获」方式设置全局热键，即使在窗口失焦时也能随时开始或暂停连点。

## ✨ 特性

- **单文件即用**：打包为单个 `exe`，双击运行，无安装、无外部依赖。
- **按键捕获设置热键**：点击「设置热键」后，按一下任意单键或组合键（Ctrl / Alt / Shift / Win + 主键），系统自动识别并记录。
- **全局热键生效**：开始 / 暂停热键在窗口失焦时依然有效（例如 `F6`、`Ctrl+F6`、`Alt+G`），方便在任意程序中操作。
- **可调连点频率**：支持「每秒点击次数」，范围 `0.1 ~ 1000`，并支持小数（如 `0.5` 即每 2 秒点击 1 次）。
- **左键 / 右键可选**：默认左键，可按需切换。
- **实时状态显示**：界面实时展示当前状态（未开始 / 连点中 / 已暂停）、当前频率与当前热键。
- **中 / 英 双语界面**：通过菜单「设置 → 语言」一键切换，界面即时刷新，配置自动记忆。
- **DPI 自适应**：窗口与控件随系统缩放自适应，高分屏下不模糊、不过大或过小。
- **配置持久化**：语言、频率、热键、鼠标按键写入 `config.json`，下次启动自动恢复。
- **菜单栏**：设置 → 语言、帮助 → 使用说明、关于。

## 🚀 快速开始（从源码构建）

本仓库仅包含源代码，不直接提供预编译的 `exe`。若想直接拿到可运行程序，请从下方「下载预编译版本」的网盘获取。

```bash
python -m venv venv
venv\Scripts\pip install -r requirements.txt
python build.py
```

构建产物为 `连点器.exe`，位于项目根目录。

## 💾 下载预编译版本（外部）

不想自己构建？预编译好的 `连点器.exe` 放在阿里云盘（提取码 `h95y`），下载后双击即可运行，无需安装：

- 网盘链接：https://www.alipan.com/s/5pqHo3sY4q9
- 提取码：`h95y`

## 📖 使用说明

1. **设置频率**：在输入框填写「每秒点击次数」（例如 `10`），支持小数。
2. **设置热键**：点击「设置热键」按钮，然后按下单个键或组合键（如 `Ctrl+F6`），系统自动记录；按 `Esc` 或再次点击可取消。
3. **选择鼠标按键**：选择「左键」或「右键」。
4. **开始连点**：将鼠标移动到目标位置，按下所设热键即可开始；再次按下同一热键可暂停 / 继续。
5. **菜单功能**：左上角菜单可切换中英文（设置 → 语言）、查看使用说明（帮助 → 使用说明）与关于信息（关于）。
6. **退出**：关闭窗口即停止连点并退出程序。

> **热键示例**：`F6`、`Ctrl+F6`、`Alt+G`、`Shift+Ctrl+A`。  
> 修饰键支持 `Ctrl / Alt / Shift / Win`；主键支持 `F1~F12`、字母、数字及常见特殊键（`Esc`、`Enter`、`Space`、`Tab`、`Delete` 等）。  
> 语言、频率、热键与鼠标按键会写入 `config.json`（与 exe 同级目录），下次启动自动加载。

## 🛠 技术栈

- **Python 3.13**
- **CustomTkinter** — 现代扁平 UI，支持 DPI 自适应与主题
- **pynput** — 全局热键监听与鼠标点击（依赖 win32 后端）
- **PyInstaller** — 单文件 `exe` 打包

## 📁 目录结构

所有文件均位于项目根目录（无二级目录）：

| 文件 | 说明 |
| --- | --- |
| `main.py` | CustomTkinter GUI、全局热键监听线程与连点循环线程；含按键捕获、i18n、菜单、图标与配置持久化 |
| `clicker_core.py` | 纯逻辑模块（频率 ⇄ 间隔转换、热键解析与格式化、输入校验），不依赖 tkinter / pynput，可独立单元测试 |
| `build.py` | PyInstaller 单文件打包脚本 |
| `requirements.txt` | 运行与打包依赖清单 |
| `test_clicker_core.py` | 纯逻辑模块的单元测试（共 71 项用例） |
| `logo.ico` | 应用与 exe 图标 |

## 🔧 从源码构建

建议使用独立的虚拟环境进行构建，在项目根目录执行：

```bash
python -m venv venv
venv\Scripts\pip install -r requirements.txt
python build.py
```

`build.py` 等价于以下 PyInstaller 命令（已内置 customtkinter 与 pynput 的资源收集）：

```bash
pyinstaller --onefile --windowed --name 连点器 ^
  --icon logo.ico ^
  --add-data "logo.ico;assets" ^
  --collect-all customtkinter ^
  --hidden-import customtkinter ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  --collect-all pynput ^
  --distpath . --workpath build main.py
```

构建完成后，单文件 `exe` 位于项目根目录 `连点器.exe`。

## 🧪 测试

项目使用 `pytest` 对 `clicker_core.py` 纯逻辑模块进行单元测试（频率解析、热键解析与格式化、输入校验等），共 **71 项用例**：

```bash
pip install pytest
pytest
```

## ⚠️ 已知限制

- 仅支持 Windows 平台（依赖 pynput 的 win32 后端）。
- 连点位置固定为「当前鼠标位置」，不支持指定屏幕坐标。
- 极高频率（如 > 200 次/秒）受系统消息队列限制，实际速率可能低于设定值。
- 在无图形界面的无头环境中无法实机验证交互，仅可对纯逻辑模块进行导入冒烟测试与单元测试。

## 📄 许可证与版权

© Season Island. Islet Clicker 小岛连点器。

