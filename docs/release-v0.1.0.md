# OriginOS-Font-Compat v0.1.0

The initial release provides a desktop CLI for inspecting TrueType and OpenType fonts, pinning variable axes, converting CFF to TrueType, subsetting Unicode ranges, rebuilding outline bounds, and auditing metrics and coverage. Batch mode continues after individual failures and summarizes outcomes. JSON reports include em-normalized measurements.

初始版本提供字体检查、可变轴静态化、CFF 转 TrueType、Unicode 字形精简、轮廓边界重算、度量及字符覆盖检查。支持批量处理和 JSON 报告。

## Install and use / 安装与使用

Use Python 3.11+. Install the wheel in a virtual environment, or extract the source and run `python -m pip install .` inside it.

```console
python -m pip install ./originos_font_compat-0.1.0-py3-none-any.whl
originos-font-compat inspect "Source.ttf"
originos-font-compat adapt "Source.ttf" --output-dir "Adapted"
originos-font-compat validate "Adapted/Source.adapt.ttf" --json
```

The Latin preset is opt-in. Verify required codepoints before installing a subset. GC Tune and iTheme handle phone installation separately. [English guide](../README.md) · [简体中文指南](../README.zh-CN.md)

## Limits and rights / 限制与版权

Computer-side checks cover font structure, metrics, and requested Unicode mappings. OriginOS device results vary by model, system version, and font. The maintainer observed one unexplained automatic reboot in the earlier SF Pro case study. Back up before replacing fonts and restore the default font if problems occur. This release contains the original tool and its source distribution and wheel. Apple SF Pro fonts, other unauthorized fonts, and GC Tune APKs are excluded. The MIT license covers the project's original code. Only process fonts for which you have the necessary permission.

电脑端检查涵盖结构、度量及指定字符覆盖。手机兼容性因机型、系统版本和字体而异。此前 SF Pro 个案出现过一次原因未确认的自动重启。替换前请备份，出现异常时恢复默认字体。发行包只包含工具及其合法发行产物，排除 Apple SF Pro、其他未经授权字体及 GC Tune APK。MIT 仅适用于本项目原创代码。请确认具备处理和使用字体的相应权限。
