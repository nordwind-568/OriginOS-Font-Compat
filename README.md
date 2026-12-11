[English](README.md) · [简体中文](README.zh-CN.md)

# OriginOS-Font-Compat

[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-CI_matrix-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)

A lightweight font compatibility toolkit for OriginOS, powered by FontTools. Convert, subset, and optimize fonts for improved system UI compatibility.

## Phase 1 · SF Pro

The local SF Pro inventory contains **45 static TrueType fonts**, with nine weights from 100 to 900 in each group. All 45 passed desktop structure, metrics, weight, italic-flag and printable ASCII checks. [SF Pro local workflow](docs/sf-pro.md)

| Group | Faces | Unicode mappings per face |
| --- | ---: | ---: |
| Text | 9 | 526 |
| Display | 9 | 526 |
| Rounded | 9 | 504 |
| Text Italic | 9 | 494 |
| Display Italic | 9 | 494 |

The existing files report version `22.3d1e4`. Text and Display share the `SFPro-Regular` PostScript name across 18 files. Their 18 italic counterparts share `SFPro-RegularItalic`. Those files are distinguishable by filename and weight metadata. The tested subsets exclude CJK ideographs.

In the maintainer's Text Semibold 600 case study, conversion with FontForge, the original variable font, and static instancing each left layout issues. The maintainer observed improvement after combining a static instance, Unicode subsetting, and outline bounds recalculation.

| Measurement | Original | Adapted |
| --- | ---: | ---: |
| `head.yMax` | 2939 | 1972 |
| `head.yMin` | -1291 | -499 |
| Global bounds height | 4230 | 2471 |
| Glyphs | 36,127 | 1,140 |

Both fonts use 2048 UPM. Global bounds height decreased by **41.58%**. The maintainer reported a preliminary OriginOS pass for Text Semibold 600 and one rapid automatic reboot during testing, with the cause unresolved. Complete device testing for the other faces is pending. These results apply to this case. Before-and-after screenshots are pending. [Screenshot inventory](assets/screenshots/README.md)

The published project provides the tool and documentation. Use the official package under the applicable Apple terms. Google Sans, Inter, and Roboto are planned for phase 2. [Apple Developer Fonts](https://developer.apple.com/fonts/)

## Why this exists

Some third-party fonts installed through GC Tune and iTheme on vivo and iQOO phones have been observed to clip Douyin nicknames, stretch WeChat unread badges into ovals, render some Bilibili text incorrectly, change system popup menu heights, or disrupt mixed CJK and Latin typography. Variable fonts can present additional compatibility issues.

The CLI supports static TrueType, full instancing of variable fonts at user-selected axis coordinates, CFF-to-TrueType conversion, Unicode subsetting, metrics analysis, batch processing, and independent verification. It runs on a computer. GC Tune is an independent project that handles font installation on the phone.

## How it works

Use `inspect` to identify axis tags and their minimum, default, and maximum values. `adapt` pins every variable axis, using defaults for omitted axes, and converts CFF outlines into quadratic TrueType outlines when needed. With an explicit Unicode selection, it first reduces the character map and keeps the glyphs needed by composites and applicable layout rules. It asks FontTools to recalculate outline bounds and reopens the saved result for checks. In TrueType, the enclosing glyph boxes include control points.

Subsetting can remove tall or deep glyphs and reduce the global bounds. This workflow derives the bounds from the retained outlines and leaves vertical line metrics to the font and its selected variable instance. Reports expose raw font units and **em-normalized metrics** for comparisons across different UPM values. During subsetting FontTools retains applicable GSUB, GPOS, and GDEF data where supported.

## Install and try it

Use Python 3.11 or later. From the source folder, install in a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\originos-font-compat.exe --help
```

On macOS or Linux, use `python3 -m venv .venv`, then run `.venv/bin/python -m pip install .` and `.venv/bin/originos-font-compat --help`. For an existing environment, install the release wheel with `python -m pip install ./originos_font_compat-0.1.0-py3-none-any.whl`. In the examples below, activate that environment or use the full path to its executable. You can also run `python -m originos_font_compat`.

```console
originos-font-compat inspect "Source Font.ttf"
originos-font-compat adapt "Source Font.ttf" --output-dir "Ready for phone"
originos-font-compat validate "Ready for phone/Source Font.adapt.ttf" --json
```

### CLI reference

| Command | Example after `originos-font-compat` |
| --- | --- |
| `inspect` | `inspect "Variable.ttf" --json` |
| `convert` | `convert "Source.otf" -o "Converted.ttf"` |
| `instance` | `instance "Variable.ttf" --axis wght=600 --axis wdth=100 --axis opsz=17` |
| `subset` | `subset "Static.ttf" --unicodes "U+0020-007E,U+4E00-9FFF"` |
| `adapt` | `adapt "Variable.ttf" --axis wght=600 --preset latin -o "Latin.ttf"` |
| `batch` | `batch "Input fonts" --output-dir "Adapted fonts" --suffix=-compat --json` |
| `validate` | `validate "Adapted.ttf" --unicodes "U+0041,U+4E00" --json` |

- Quote paths containing spaces. Use `-o` for a specific file or `--output-dir` for generated names. Single-file outputs default to `<stem>.<command>.<ext>` beside the source. Batch scans one directory level, defaults to its `originos-output/` subdirectory, and continues after file-level errors. With batch axes specified, each file must support those axes.
- Use `--preset latin` to opt into `U+0020-024F,U+2000-206F,U+20A0-20CF`. It covers common Latin characters, digits, punctuation, and currency symbols. For Chinese, Japanese, Korean, or other scripts, omit subsetting or define and verify your own ranges. Excluded characters can disappear or fall back to another font.
- Use `--verbose` to troubleshoot. Progress, warnings, and errors go to stderr, so `--json` can be redirected from stdout. Source paths are protected even with `--overwrite`. Existing outputs require explicit consent via that flag.
- Exit status `0` means the command completed, `1` means an operational error, a failed validation check, or a batch with failures, and `2` means invalid CLI usage. Subset operations can succeed with a coverage warning when requested codepoints were already missing from the source. Run `validate --unicodes …` to require coverage and receive a failing exit status if any requested codepoint is absent.

## Install on an OriginOS phone

The maintainer tried the ShadowxInk Simplified Chinese build. It has a Chinese interface and an in-app guide. A full security audit of that build has yet to be performed by this project. [ShadowxInk repository](https://github.com/ShadowxInk/GCTUNE_CN) · [ShadowxInk Releases](https://github.com/ShadowxInk/GCTUNE_CN/releases) · [Bebrazui original repository](https://github.com/Bebrazui/GC-Tune) · [Original Releases](https://github.com/Bebrazui/GC-Tune/releases)

1. Download and install the ShadowxInk GC Tune build from its Releases page.
2. Open GC Tune and follow its guide to add it to the phone's Game Box.
3. Tap **打开 GC Tune** and confirm the game acceleration or optimization notification appears.
4. Open the built-in Theme Store, find a free font, then download and apply it.
5. Return to GC Tune. Under **个性化 → 字体** (Personalization → Font), select the adapted `.ttf`.
6. Create a font snapshot through **个性化 → 备份** (Personalization → Backup) before installing.
7. Tap **安装并打开 iTheme（不备份）** and immediately open the Game Box sidebar. Wait for the system Theme Store to open.
8. Find the font you previously downloaded and tap **Apply** to replace it.

<table>
  <thead>
    <tr>
      <th>Game Box list</th>
      <th>Font and backup</th>
      <th>Install and open iTheme</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><a href="assets/screenshots/gc-tune-game-list.png"><img src="assets/screenshots/gc-tune-game-list.png" width="220" alt="GC Tune confirms that it is in the Game Box list"></a></td>
      <td><a href="assets/screenshots/gc-tune-personalization.png"><img src="assets/screenshots/gc-tune-personalization.png" width="220" alt="Font and Backup entries in GC Tune Personalization"></a></td>
      <td><a href="assets/screenshots/gc-tune-install-itheme.png"><img src="assets/screenshots/gc-tune-install-itheme.png" width="220" alt="GC Tune button to install the font and open iTheme"></a></td>
    </tr>
  </tbody>
</table>

The ShadowxInk build also provides variable-font instancing and axis controls, snapshots and restoration, a local font library, and font cleanup. Whether it performs the same compatibility processing remains unverified. This project provides a reproducible desktop workflow for glyph subsetting, bounds recalculation, metric analysis, batch adaptation, and structural checks.

## Limits, troubleshooting, and recovery

- Compatibility varies by OriginOS version, vivo or iQOO model, app, and font. Font replacement may cause clipping, control layout problems, missing characters, or a system reboot.
- The CLI reports **structure**, **metrics**, **requested coverage**, and **device** checks separately. On a computer, the device check is always `not_checked`. Coverage measures Unicode mappings, with phone rendering and shaping checked separately on a device.
- Use individual TTF/OTF files. Collections, WOFF/WOFF2, extended TrueType outlines, and VARC processing are outside the supported workflow. CFF conversion approximates curves, removes CFF hints, and can change point-dependent behavior. It rejects embedded bitmap strikes and unsupported outline tables. Variable instance names can keep the source style labels. Support for specialized color, bitmap, and font-specific tables is limited.
- If text disappears, validate the missing codepoints and rerun without subsetting or widen the Unicode selection. If an axis value is rejected, run `inspect` and check the axis range. If an output name collides, choose a different filename or directory.
- Keep access to the default system font and a GC Tune snapshot before testing. If a layout issue or reboot occurs, stop testing and restore the default system font through iTheme. GC Tune's restoration feature can restore a saved snapshot where available.

## License and credits

The MIT license covers this project's original code. Use fonts only with permission for the intended modification and use, including cross-platform use where applicable. Downloading a font does not grant those rights. Redistribution requires its own permission. The repository and release assets exclude Apple SF Pro originals and derivatives, other unauthorized commercial fonts, and GC Tune APKs. Test fonts are generated from synthetic geometry by the tests.

The toolkit runs on a computer and works with Android security settings in place. It contains no system exploit or phone privilege escalation code. This is an independent community project with no affiliation with vivo, iQOO, Apple, Google, or GC Tune.

Thanks to the FontTools contributors, Bebrazui for GC Tune, and ShadowxInk for the Simplified Chinese build. FontTools is an independently installed MIT-licensed dependency. [FontTools](https://github.com/fonttools/fonttools) · [FontTools license](https://github.com/fonttools/fonttools/blob/main/LICENSE) · [GC Tune](https://github.com/Bebrazui/GC-Tune) · [GC Tune Simplified Chinese](https://github.com/ShadowxInk/GCTUNE_CN)

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)
