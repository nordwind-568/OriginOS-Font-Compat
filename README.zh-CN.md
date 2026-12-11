[English](README.md) · [简体中文](README.zh-CN.md)

# OriginOS-Font-Compat

[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-CI_matrix-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)

面向 vivo / iQOO OriginOS 的轻量级第三方字体兼容性处理工具。使用 FontTools 转换、精简和检查字体，帮助改善系统界面的显示兼容性。

## 第一阶段 · SF Pro

本地清点了 **45 款静态 TrueType 字体**，每组 9 个字重，从 100 到 900。45 款均通过电脑端的结构、度量、字重、斜体标记和可打印 ASCII 检查。 [SF Pro 获取、解压、适配与安装教程](docs/sf-pro.zh-CN.md)

| 分类 | 款数 | 每款 Unicode 映射数 |
| --- | ---: | ---: |
| Text | 9 | 526 |
| Display | 9 | 526 |
| Rounded | 9 | 504 |
| Text Italic | 9 | 494 |
| Display Italic | 9 | 494 |

现有文件的内嵌版本均为 `22.3d1e4`。Text 和 Display 共 18 款正体共享 PostScript 名称 `SFPro-Regular`，18 款斜体共享 `SFPro-RegularItalic`。可用文件名和字重区分款式。现有子集未覆盖中日韩统一表意文字。

在 Text Semibold 600 个案中，作者先后尝试 FontForge 转换、直接使用可变字体及静态化，仍观察到部分布局异常。采用静态实例、Unicode 精简和字形边界重算后，观察到显示改善。

| 指标 | 原版 | 适配版 |
| --- | ---: | ---: |
| `head.yMax` | 2939 | 1972 |
| `head.yMin` | -1291 | -499 |
| 全局字形边界高度 | 4230 | 2471 |
| 字形数量 | 36,127 | 1,140 |

两份字体的 UPM 均为 2048。全局字形边界高度下降约 **41.58%**。作者报告 Text Semibold 600 初步通过 OriginOS 实机测试，测试中曾发生一次原因未确认的快速自动重启。其余款式尚未全部完成实机验证。以上是个案数据，适配前后对比截图待补。 [截图清单](assets/screenshots/README.md)

项目公开工具和文档。SF Pro 请从 Apple 官方来源获取，并遵循适用的授权条款。Google Sans、Inter 和 Roboto 留待第二阶段。 [Apple 官方字体页面](https://developer.apple.com/fonts/)

## 项目背景

通过 GC Tune 和 iTheme 安装部分字体后，曾观察到抖音好友昵称和文字裁切、微信未读红点变成椭圆、Bilibili 部分文字显示异常、系统弹出菜单高度异常，以及中英文混排问题。可变字体还可能遇到额外的兼容性问题。

本工具在电脑上处理静态 TrueType 字体，支持识别和设置可变轴、将可变字体静态化、把 CFF 转换为 TrueType、按 Unicode 范围精简字形、比较度量、批量处理和结构验证。GC Tune 是独立项目，负责在手机上安装处理完成的字体。

## 兼容性处理原理

先用 `inspect` 查看字体支持的轴及其最小值、默认值和最大值。`adapt` 会固定所有可变轴，未指定的轴使用默认值。用户显式指定 Unicode 范围后，工具保留所选映射，以及复合字形和适用排版规则所依赖的字形。遇到 CFF 轮廓时会转换为二次曲线的 TrueType 轮廓。FontTools 根据保留的轮廓重算边界，工具再重新打开保存后的文件进行检查。TrueType 的字形边框包含轮廓控制点。

精简可能移除特别高或特别深的字形，从而缩小全局字形边界。边界来自轮廓计算，垂直行距度量沿用字体及所选可变实例的度量。报告同时提供字体原始单位和 **按 UPM 归一化的 em 数值**，用于比较不同 UPM 的字体。精简时尽可能保留适用的 GSUB、GPOS、GDEF 排版数据。

## 安装与快速开始

使用 Python 3.11 或更高版本。在源码目录中创建虚拟环境并安装。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\originos-font-compat.exe --help
```

macOS 或 Linux 可执行 `python3 -m venv .venv`、`.venv/bin/python -m pip install .` 和 `.venv/bin/originos-font-compat --help`。也可在已有环境中执行 `python -m pip install ./originos_font_compat-0.1.0-py3-none-any.whl` 安装发行包。以下示例需先激活相应环境，或使用可执行文件的完整路径。也可以使用 `python -m originos_font_compat`。

```console
originos-font-compat inspect "源 字体.ttf"
originos-font-compat adapt "源 字体.ttf" --output-dir "手机字体"
originos-font-compat validate "手机字体/源 字体.adapt.ttf" --json
```

### CLI 命令

| 命令 | 接在 `originos-font-compat` 后的用法示例 |
| --- | --- |
| `inspect` | `inspect "可变.ttf" --json` |
| `convert` | `convert "原始.otf" -o "转换.ttf"` |
| `instance` | `instance "可变.ttf" --axis wght=600 --axis wdth=100 --axis opsz=17` |
| `subset` | `subset "静态.ttf" --unicodes "U+0020-007E,U+4E00-9FFF"` |
| `adapt` | `adapt "可变.ttf" --axis wght=600 --preset latin -o "拉丁.ttf"` |
| `batch` | `batch "输入字体" --output-dir "适配字体" --suffix=-compat --json` |
| `validate` | `validate "适配.ttf" --unicodes "U+0041,U+4E00" --json` |

- 含空格的路径请加引号。用 `-o` 指定输出文件，或用 `--output-dir` 指定输出目录。单文件默认在源文件旁创建 `<原名>.<命令>.<扩展名>`。批量处理只扫描当前目录，默认写入其 `originos-output/` 子目录，单个文件失败后继续。如果为批量处理指定轴，每份输入字体都需支持所指定的轴。
- `--preset latin` 对应 `U+0020-024F,U+2000-206F,U+20A0-20CF`，覆盖常用拉丁字符、数字、标点和货币符号。处理中文、日文、韩文或其他文字时，可保留完整映射，或自定义范围后检查覆盖。排除的字符可能缺失或回退到其他字体。
- 用 `--verbose` 查看详细日志。进度、警告和错误写入 stderr，`--json` 可从 stdout 重定向保存。覆盖现有输出需显式使用 `--overwrite`，源文件始终受保护。
- 退出码 `0` 表示命令完成，`1` 表示处理失败、验证失败或批量处理中存在失败，`2` 表示命令参数有误。如果源字体本就缺少某些所选字符，精简仍可成功并输出警告。使用 `validate --unicodes …` 可检查指定覆盖范围，缺字时退出码为 `1`。

## 在 OriginOS 手机上安装字体

项目作者已初步使用过 ShadowxInk 汉化版。该版本提供中文界面和内置指引，本项目尚未对它完成安全审计。 [ShadowxInk 汉化项目](https://github.com/ShadowxInk/GCTUNE_CN) · [汉化版 Releases](https://github.com/ShadowxInk/GCTUNE_CN/releases) · [Bebrazui 原作者仓库](https://github.com/Bebrazui/GC-Tune) · [原版 Releases](https://github.com/Bebrazui/GC-Tune/releases)

1. 从 Releases 下载并安装 ShadowxInk 汉化版 GC Tune。
2. 打开 GC Tune，按内置指引将其添加至游戏魔盒。
3. 点击「打开 GC Tune」，确认出现游戏加速或游戏优化提示。
4. 打开手机系统自带的主题商店，搜索任意一款免费字体，下载并应用。
5. 返回 GC Tune，进入「个性化 → 字体」，选择通过本项目适配的 `.ttf`。
6. 安装前通过「个性化 → 备份」创建字体快照。
7. 点击「安装并打开 iTheme（不备份）」，随后立即呼出游戏魔盒侧边栏，等待自动跳转至系统主题商店。
8. 找到此前下载的字体并点击「应用」，完成字体替换。

<table>
  <thead>
    <tr>
      <th>游戏魔盒列表</th>
      <th>字体与备份</th>
      <th>安装并打开 iTheme</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><a href="assets/screenshots/gc-tune-game-list.png"><img src="assets/screenshots/gc-tune-game-list.png" width="220" alt="GC Tune 显示已添加至游戏魔盒列表"></a></td>
      <td><a href="assets/screenshots/gc-tune-personalization.png"><img src="assets/screenshots/gc-tune-personalization.png" width="220" alt="GC Tune 个性化页面中的字体和备份入口"></a></td>
      <td><a href="assets/screenshots/gc-tune-install-itheme.png"><img src="assets/screenshots/gc-tune-install-itheme.png" width="220" alt="GC Tune 中用于安装字体并打开 iTheme 的按钮"></a></td>
    </tr>
  </tbody>
</table>

ShadowxInk 汉化版已提供可变字体静态化、轴调节、字体快照和还原、本地字体库及字体清理。其静态化流程是否包含相同的兼容性处理，目前仍待确认。本项目提供可重复的电脑端字形精简、边界重算、度量分析、批量适配和结构验证流程。

## 已知限制、排查及恢复

- 兼容性会因 OriginOS 版本、vivo / iQOO 机型、应用和字体而异。替换字体可能导致文字裁切、控件布局异常、缺字或系统重启。
- 报告分别列出**结构解析、度量、指定字符覆盖和实机兼容性**。电脑端报告中的实机状态固定为 `not_checked`。覆盖检查针对 Unicode 映射，整形及显示效果需在手机上验证。
- 当前面向单独的 TTF 或 OTF 文件。字体集合、WOFF/WOFF2、扩展 TrueType 轮廓和 VARC 处理暂未支持。CFF 转换会近似曲线并移除 CFF hinting，可能影响依赖轮廓点的行为。遇到嵌入式位图或不支持的轮廓表会拒绝转换。可变实例可能继续显示原来的字体样式名。特殊彩色、位图和专有字体表的支持有限。
- 缺字时可验证所需字符，随后扩大范围或关闭子集化重跑。轴参数报错时用 `inspect` 查询范围。输出冲突时可换文件名或输出目录。
- 测试前保留系统默认字体的恢复路径，并用 GC Tune 创建快照。遇到布局异常或重启时停止测试，通过 iTheme 恢复系统默认字体。可用时也可使用 GC Tune 的还原功能恢复快照。

## 版权、许可证与致谢

MIT 仅适用于本项目原创代码。请只处理具备相应修改和使用权限的字体，并核查跨平台使用条款。自行下载字体并不会授予这些权限。重新分发需要相应的授权。仓库和发行产物均排除 Apple SF Pro 原始和修改字体、其他未经授权的商业字体及 GC Tune APK。测试字体由测试代码使用合成几何轮廓现场生成。

本工具在电脑上运行，无需关闭 Android 安全机制，且不含系统漏洞利用或手机端权限提升代码。本项目为独立社区项目，与 vivo、iQOO、Apple、Google 及 GC Tune 官方无隶属或合作关系。

感谢 FontTools 贡献者、GC Tune 原作者 Bebrazui，以及提供简体中文汉化版的 ShadowxInk。FontTools 是独立安装的 MIT 许可证依赖。 [FontTools](https://github.com/fonttools/fonttools) · [FontTools 许可证](https://github.com/fonttools/fonttools/blob/main/LICENSE) · [GC Tune 原版](https://github.com/Bebrazui/GC-Tune) · [GC Tune 汉化版](https://github.com/ShadowxInk/GCTUNE_CN)

[MIT 许可证](LICENSE) · [贡献指南](CONTRIBUTING.md) · [更新日志](CHANGELOG.md) · [安全问题报告](SECURITY.md)
