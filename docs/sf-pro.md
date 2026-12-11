[English](sf-pro.md) · [简体中文](sf-pro.zh-CN.md)

# SF Pro local workflow

SF Pro is the first case study for this project. Apple's standard terms limit use and restrict copying, modification, derivatives, and transfer. Follow the workflow only to the extent your authorization covers the specific extraction, adaptation, and OriginOS use you intend. [Apple download and license](https://developer.apple.com/fonts/)

## Obtain and unpack authorized inputs

1. Select **Download SF Pro** on the Apple Developer fonts page and review the terms applicable to the package.
2. On Windows, open the `.dmg` with 7-Zip, then open the enclosed `.pkg` and its `Payload` archive. Some versions have an intermediate filesystem image or compression layer. On macOS, mount the disk image, locate its package, and use `pkgutil --expand-full "/path/to/SFProFonts.pkg" "./SFPro-expanded"` to expand it locally.
3. Look for `Library/Fonts` in the payload, including any nested package directory. This profile expects `SF-Pro.ttf`, `SF-Pro-Italic.ttf`, and nine `SF-Pro-Rounded-<style>.otf` files. Check the filenames after extraction. [7-Zip](https://7-zip.org/)

## Run and check the batch

Install the project and use the same Python environment. Text uses `opsz=17` and Display uses `opsz=28`. The profile uses `wdth=100` when available and source defaults for other axes. The separate italic input supplies both italic groups. Rounded starts from static CFF and converts to TrueType.

```powershell
python -m originos_font_compat.sf_pro adapt "C:\SFPro-expanded\Library\Fonts" --output-dir "C:\Fonts\SF-Pro-adapted" > batch.json
python -m originos_font_compat.sf_pro inventory "C:\Fonts\SF-Pro-adapted" > inventory.json
```

Results go into `Text`, `Display`, `Rounded`, `Italic/Text`, and `Italic/Display`. For just the case-study face, add `--group Text --weight 600 --preset latin` to the adaptation command. The batch preserves character coverage by default. The Latin preset selects `U+0020-024F,U+2000-206F,U+20A0-20CF` and may remove needed characters. Use `--unicodes` to choose different ranges. Existing destinations and other file-level errors are reported as the batch continues. Use a fresh output directory for a full rerun.

The inventory expects 45 filenames and reports embedded names, PostScript name collisions, weights, italic flags, and actual Unicode ranges. The default coverage check is printable ASCII. Use `--require-unicodes` for other required characters. Some styles share embedded PostScript names. Select one face at a time for phone tests.

## Install on a phone

For a font you are authorized to use on OriginOS, follow the [GC Tune install guide](../README.md#install-on-an-originos-phone). Use the ShadowxInk Simplified Chinese build, create a snapshot first, and restore the default system font if clipping, unexpected layouts, or a restart occurs. [ShadowxInk releases](https://github.com/ShadowxInk/GCTUNE_CN/releases)
