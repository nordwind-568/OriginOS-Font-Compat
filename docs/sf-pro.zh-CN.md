[English](sf-pro.md) · [简体中文](sf-pro.zh-CN.md)

# SF Pro 本地适配流程

SF Pro 是项目第一阶段的核心个案。Apple 的标准条款限制使用范围，并对复制、修改、派生作品和转让设有限制。只有在取得涵盖具体解包、修改及 OriginOS 使用的授权后，才执行相应步骤。 [Apple 官方下载及授权条款](https://developer.apple.com/fonts/)

## 获取并解压已获授权的输入

1. 在 Apple 开发者字体页面选择「Download SF Pro」，阅读安装包适用的授权条款。
2. Windows 可用 7-Zip 打开 `.dmg`，再打开其中的 `.pkg` 和 `Payload`。视版本而定，可能还需打开中间磁盘映像或压缩层。macOS 可先挂载磁盘映像，找到 `.pkg` 后执行 `pkgutil --expand-full "/path/to/SFProFonts.pkg" "./SFPro-expanded"`。
3. 在有效载荷中找到 `Library/Fonts`，必要时检查嵌套目录。批处理需要 `SF-Pro.ttf`、`SF-Pro-Italic.ttf` 和 9 款 `SF-Pro-Rounded-<样式>.otf`。解压后请核对文件名。 [7-Zip](https://7-zip.org/)

## 批量处理与检查

安装工具后，用同一个 Python 环境运行。Text 固定 `opsz=17`，Display 固定 `opsz=28`。存在 `wdth` 时取 100，其余轴取源字体默认值。两组斜体来自独立的可变斜体文件。Rounded 从静态 CFF 转为 TrueType。

```powershell
python -m originos_font_compat.sf_pro adapt "C:\SFPro-expanded\Library\Fonts" --output-dir "C:\Fonts\SF-Pro-adapted" > batch.json
python -m originos_font_compat.sf_pro inventory "C:\Fonts\SF-Pro-adapted" > inventory.json
```

输出按 `Text`、`Display`、`Rounded`、`Italic/Text` 和 `Italic/Display` 分类。只处理个案中的一款时，在处理命令末尾加 `--group Text --weight 600 --preset latin`。批处理默认保留字符覆盖。拉丁预设选择 `U+0020-024F,U+2000-206F,U+20A0-20CF`，可能移除需要的字符。可通过 `--unicodes` 自定义范围。遇到同名输出或单文件错误，批处理会报告并继续。完整重跑时请使用新的输出目录。

清单命令检查 45 款的文件名，并报告内嵌名称、PostScript 重名、字重、斜体标记和实际 Unicode 范围。默认检查可打印 ASCII，其他所需字符可通过 `--require-unicodes` 指定。部分款式共用内嵌 PostScript 名称，手机测试时请一次只选一款。

## 手机安装

确认已获授权在 OriginOS 上使用该字体后，按 [GC Tune 简明安装指引](../README.zh-CN.md#在-originos-手机上安装字体) 操作。使用 ShadowxInk 汉化版，安装前备份字体。遇到文字裁切、布局异常或重启时，停止测试并恢复默认字体。 [ShadowxInk 汉化版 Releases](https://github.com/ShadowxInk/GCTUNE_CN/releases)
