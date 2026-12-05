"""Pictures pasted into a notebook's Markdown cells travel with the notebook, as data URIs."""

import base64
import json
from pathlib import Path

from latheport.converters import notebooks

PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d4944415478da63f8cfc0f01f0005000201a5f6e5"
    "3c0000000049454e44ae426082")).decode()
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>'


def _notebook(tmp_path: Path, cell: dict) -> Path:
    src = tmp_path / "pasted.ipynb"
    nb = {"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": [cell]}
    src.write_text(json.dumps(nb), encoding="utf-8")
    return src


def test_markdown_attachments_become_data_uris(tmp_path):
    src = _notebook(tmp_path, {"cell_type": "markdown", "metadata": {}, "attachments": {
        "diagram.png": {"image/png": PNG},
        "vector.svg": {"image/svg+xml": [SVG]},
        "my chart.png": {"image/png": PNG},
    }, "source": ["![diagram](attachment:diagram.png)\n",
                  "![vector](attachment:vector.svg)\n",
                  "![chart](attachment:my%20chart.png)\n"]})
    md = notebooks.notebook_markdown(src)
    assert md.count("data:") == 3
    assert "attachment:" not in md
    assert f"data:image/png;base64,{PNG}" in md
    assert "data:image/svg+xml;base64," in md


def test_html_src_and_unknown_name(tmp_path):
    src = _notebook(tmp_path, {"cell_type": "markdown", "metadata": {}, "attachments": {
        "my chart.png": {"image/png": PNG},
    }, "source": ['<img src="attachment:my%20chart.png">', "![missing](attachment:gone.png)"]})
    md = notebooks.notebook_markdown(src)
    assert f'<img src="data:image/png;base64,{PNG}">' in md
    assert "![missing](attachment:gone.png)" in md  # a name that isn't there stays as it was


def test_cell_without_attachments_is_unchanged(tmp_path):
    src = _notebook(tmp_path, {"cell_type": "markdown", "metadata": {},
                               "source": ["![remote](https://example.org/pic.png)"]})
    assert notebooks.notebook_markdown(src) == "![remote](https://example.org/pic.png)\n"


def test_html_page_embeds_the_attachment(tmp_path):
    src = _notebook(tmp_path, {"cell_type": "markdown", "metadata": {}, "attachments": {
        "diagram.png": {"image/png": PNG},
    }, "source": ["![diagram](attachment:diagram.png)"]})
    dst = tmp_path / "out.html"
    notebooks.ipynb_to_html(src, dst, "ipynb", "html")
    assert '<img alt="diagram" src="data:image/png;base64,' in dst.read_text(encoding="utf-8")


def test_multiline_svg_and_prefix_collision(tmp_path):
    multiline_svg = '<svg\nxmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>'
    expected_svg = "data:image/svg+xml;base64," + base64.b64encode(multiline_svg.encode()).decode()
    src = _notebook(tmp_path, {"cell_type": "markdown", "metadata": {}, "attachments": {
        "vector.svg": {"image/svg+xml": multiline_svg},
        "image.png": {"image/png": PNG},
        "a+b.png": {"image/png": PNG},
    }, "source": ["![v](attachment:vector.svg)\n",
                  "![exact](attachment:image.png)\n",
                  "![longer](attachment:image.png.extra)\n",
                  "![lower](attachment:a%2bb.png)\n",
                  "![upper](attachment:a%2Bb.png)\n"]})
    md = notebooks.notebook_markdown(src)
    assert f"![v]({expected_svg})" in md
    assert f"![exact](data:image/png;base64,{PNG})" in md
    assert "![longer](attachment:image.png.extra)" in md
    assert f"![lower](data:image/png;base64,{PNG})" in md
    assert f"![upper](data:image/png;base64,{PNG})" in md
