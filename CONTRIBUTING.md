# Contributing / 贡献指南

Use Python 3.11+ in a virtual environment. Run the following from the repository root. 请使用 Python 3.11 或更高版本的虚拟环境，在仓库根目录运行以下检查。

```console
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m build
python -m twine check --strict dist/*
```

Add reproduction cases using the synthetic FontTools fixtures in `tests/conftest.py`. For font issues, provide the command, tool version, redacted metadata, and the smallest synthetic reproduction. Keep actual phone results separate from desktop structure and coverage checks. Use the [screenshot inventory](assets/screenshots/README.md) for accepted screenshot topics.

字体问题请提供命令、工具版本、已脱敏的度量信息及最小合成复现。报告手机端结果时，请分别注明机型、OriginOS 版本和实际观察，并将它们与电脑端结构及覆盖检查区分。提交或上传前检查暂存区、提交历史和发行包，确保没有专有字体、APK 或个人信息。
