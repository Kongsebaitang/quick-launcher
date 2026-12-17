---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 0f81728a84d12e3e8ff896a2fb7baa6f_985adbc1f95811f191f5525400f8a581
    ReservedCode1: 0e8KnXRH2Bm5iqVF/D4LOS/ciOKQvw4qHnFahKWKvRu4ijpCe/y0DvHSz7ooX/cZ5VBXL0YqrvqT31U7IvkIhovYM8y9W/ZDoyKlUkVl8g3R4WXji0WmqtwDfaWxjmsklvx4w6Lef+WjJ+NAK9DAwlz/ZNgYkLjduXpY+UrszikeGnAHzBQvkWngWVk=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 0f81728a84d12e3e8ff896a2fb7baa6f_985adbc1f95811f191f5525400f8a581
    ReservedCode2: 0e8KnXRH2Bm5iqVF/D4LOS/ciOKQvw4qHnFahKWKvRu4ijpCe/y0DvHSz7ooX/cZ5VBXL0YqrvqT31U7IvkIhovYM8y9W/ZDoyKlUkVl8g3R4WXji0WmqtwDfaWxjmsklvx4w6Lef+WjJ+NAK9DAwlz/ZNgYkLjduXpY+UrszikeGnAHzBQvkWngWVk=
---

<p align="center">
  <img src="icon.png" width="180" alt="一键启动器图标">
</p>

<h1 align="center">一键启动器 QuickLauncher</h1>

<p align="center">Windows 桌面单文件启动器 · 分组建项 · 一键依次启动 · 免安装</p>

---

## 项目简介

**一键启动器（QuickLauncher）** 是一款面向 Windows 的轻量桌面启动工具，用 Python + Tkinter 编写，界面全部自绘，最终打包为**单个免安装 exe**。

它解决的是很具体的日常问题：每天开工要先打开 IDE、终端、浏览器、项目文件夹、几个常用网址，手动点一圈很繁琐。QuickLauncher 把这类启动目标统一登记成启动项，按分组管理，点一次「一键启动」就能按设定的间隔依次拉起全套环境。

程序不联网、不上传任何数据、不写注册表，所有配置保存在一个本地 JSON 文件里，删除目录即彻底移除，属于纯本地绿色工具。

## 功能特性

- **四种启动项类型**：应用（app）、文件（file）、文件夹（folder）、网址（url）。
- **网址智能补全**：输入 `www.xxx.com` 或 `xxx.com` 会自动补全为完整 `http(s)://` 地址，并可直接用默认浏览器打开。
- **分组管理**：左侧分组栏支持新建、重命名、删除分组；中栏为该分组下的启动项列表，支持多选（Ctrl/Shift）、双击启动、右键菜单操作、滚轮滚动与方向键上下移动。
- **一键启动**：按配置的间隔时间（0–10000 毫秒，默认 400 毫秒）依次启动当前分组的全部启动项，避免程序同时抢占系统资源；可选择启动完成后自动最小化到任务栏。
- **失效路径检测**：自动校验启动项目标是否存在，缺失项计入 `MISSING` 统计并在列表中红色标注「需修复」，一次就能看出哪些路径已经失效。
- **状态胶囊**：顶栏实时显示 `GROUPS`（分组数）、`ITEMS`（启动项数）、`ONLINE`（可用项）、`MISSING`（失效项）、`DELAY`（启动间隔）、`CONFIG`（配置状态），程序状态一眼可见。
- **配置导入导出**：可将全部配置导出为 JSON 备份或迁移到另一台机器，也可从备份文件导入还原。
- **键盘快捷键**：`F5` 刷新、`Ctrl+N` 新建分组、`Ctrl+O` 添加文件、`Delete` 删除所选、`F1` 打开帮助。
- **零依赖运行**：源码只使用 Python 标准库（`tkinter`、`json`、`subprocess`、`webbrowser` 等），无需安装任何第三方包。
- **图标风格统一**：程序图标、窗口标题栏图标、任务栏图标与界面顶栏徽标统一为「深黑圆角底 + 金色渐变电源启动环 + 细金描边」的同一套视觉。
- **拖放添加**：选中分组后，把程序、文件、文件夹直接从资源管理器拖进窗口即可加入启动项，支持多选拖入与自动去重，基于 Windows 原生 `WM_DROPFILES` 消息实现，不依赖任何第三方拖拽库。
- **紧凑布局适配**：最小支持 1024×700 窗口，窄窗口自动切换紧凑列宽与紧凑列布局（按钮命中区仍 ≥32px、提示文案自动折行、列表类型徽标按列宽钳制），1360×950 与 1024×700 两档均无溢出、无裁切、无文字压盖。

## 界面与字体说明

**色彩体系（纸感米色 + 金色主色）**

| 用途 | 色值 |
| --- | --- |
| 页面底色 | `#EFE6D4` |
| 卡片底色 | `#FFFCF5`（顶部渐变 `#FAF3E5`） |
| 内容块底色 | `#FBF5E8` |
| 输入框填充 | `#EEE6D5` |
| 主色（金） | `#9A7B2D` |
| 主按钮渐变 | `#7C5F1C` → `#6B5216`，描边 `#5C4713`，文字 `#FFF8E6` |
| 正文墨色 | `#15181D` / 次级 `#423D35` / 弱化 `#5A5347` |
| 状态色 | 红 `#B23A32`、绿 `#1E7A58`、蓝 `#2E5E8C` |

**三层字体体系**

| 层级 | 字体 | 用途 |
| --- | --- | --- |
| 正文层 | `Microsoft YaHei UI` 13px bold | 标题栏文字、按钮、列表、对话框正文 |
| 标题层 | `Georgia` 等衬线字体 | 程序名、分组名、区块标题等需要气质的文字 |
| 数据层 | `Consolas` 等宽字体 | 状态胶囊数值、启动项路径、表头、时钟数字 |

**布局结构**：顶栏（品牌徽标 + 程序名 + 状态胶囊 + 时钟）／左栏（分组列表）／中栏（启动项列表）／右栏（启动项配置、帮助与一键启动按钮），所有控件均为 Canvas/Frame 自绘，不使用系统原生主题控件外观。

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `QuickLauncher.exe` | 打包好的免安装主程序（Windows 64 位，双击即用） |
| `quick_launcher.py` | 完整源码，单文件实现，仅依赖 Python 标准库 |
| `icon.ico` | 程序图标（ICO，内含 16/24/32/48/64/128/256 多尺寸） |
| `icon.png` | README 展示用图标（PNG，512×512，透明底） |
| `USAGE.txt` | 中文使用说明：功能、操作方式、配置说明、更新记录 |
| `README.md` | 本文件 |
| `LICENSE` | MIT 开源许可证 |

## 使用方式

1. 下载 `QuickLauncher.exe`，放到任意目录（**无需安装**）。
2. 双击运行。首次启动时配置为空，界面会引导新建第一个分组。
3. 在分组中添加启动项，类型选择「应用 / 文件 / 文件夹 / 网址」，填写名称与路径（网址可直接粘贴链接）。
4. 需要批量开工时，点「一键启动」，程序会按设定的间隔依次打开该分组下所有启动项。
5. 配置自动保存到 `%APPDATA%\QuickLauncher\config.json`；换机时可先「导出配置」，在新机器上「导入配置」还原。

> 程序为绿色免安装设计：删除 exe 与上述配置目录即完全卸载，不留注册表项和残留文件。

## 从源码运行

环境要求：Windows + Python 3.10 及以上（`tkinter` 随官方安装包自带，无需额外安装第三方依赖）。

```bash
python quick_launcher.py
```

源码为单文件结构，图标按以下顺序回退加载，缺图不影响运行（程序内置 64×64 PNG 兜底）：

1. 打包模式下的 `sys._MEIPASS/icon.ico`
2. 源码同目录的 `icon.ico`
3. 源码内嵌的 base64 PNG

## 使用 PyInstaller 打包

```bash
pip install pyinstaller

pyinstaller --noconfirm --clean --onefile --windowed ^
  --name QuickLauncher ^
  --icon icon.ico ^
  --add-data "icon.ico;." ^
  quick_launcher.py
```

- `--onefile`：单文件模式，产物在 `dist\QuickLauncher.exe`。
- `--windowed`：不弹出控制台窗口。
- `--add-data "icon.ico;."`：把图标打进包内，运行时从 `sys._MEIPASS` 读取；Windows 下分隔符为 `;`，macOS/Linux 为 `:`。
- 若需要中文文件名，可在打包完成后把 `QuickLauncher.exe` 重命名为中文名；**打包命令中的 `--name` 建议保持 ASCII**，避免单文件模式下的资源路径编码问题。

> 首次运行时 Windows SmartScreen 可能提示「未知发布者」，这是因为 exe 未做代码签名，选择「更多信息 → 仍要运行」即可；如需消除提示请自行购买代码签名证书签名。

## 系统要求

- 操作系统：Windows 10 / Windows 11（64 位）
- 运行 exe：无需安装 Python 或任何运行库
- 运行源码：Python 3.10 及以上 + Tkinter（标准库）
- 配置体积：单个 JSON 文件，通常小于 50 KB

## 许可证

本项目基于 [MIT License](LICENSE) 开源，版权归 **Kongsebaitang**（2026）所有。

你可以自由使用、修改、分发本软件及其源代码，包括商业用途，唯一要求是在副本中保留原始版权声明与许可证文本。

## 免责声明

- 本软件按「现状」提供，不附带任何明示或暗示的担保，包括但不限于适销性、特定用途适用性与非侵权担保。
- 本软件会按你的配置启动本地程序并打开网址，请在添加启动项前确认目标路径与链接可信；因误配、第三方程序行为或系统环境差异造成的任何直接或间接损失，作者不承担责任。
- 使用本软件即表示你已阅读并同意上述条款；如不同意，请停止使用并删除本软件。
*（内容由AI生成，仅供参考）*
