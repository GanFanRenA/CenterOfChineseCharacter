#!/usr/bin/env python3
"""字心 —— 汉字墨迹重心查看器（本地服务）。

只使用 Python 标准库：启动一个本地 HTTP 服务，把 ``output/`` 里已算好的
重心数据与 ``assets/fonts/`` 里的字体文件提供给浏览器，由浏览器用
@font-face 渲染字形并在画布上叠加“字身框中心 (0.5, 0.5)”与“墨迹重心”。

用法：
    python viewer.py            # 启动并自动打开浏览器
    python viewer.py --no-open  # 只启动服务，不打开浏览器（测试用）
"""

from __future__ import annotations

import argparse
import csv
import json
import struct
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
ASSETS_FONTS = ROOT / "assets" / "fonts"
WEB_DIR = ROOT / "web"
INDEX_HTML = WEB_DIR / "index.html"

FONT_MIME = {
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}

# 字体 metrics 缺失时的默认值（CJK 常规字身框，Noto Sans SC 同款）。
DEFAULT_METRICS = {
    "units_per_em": 1000,
    "typo_ascender": 880,
    "typo_descender": -120,
}


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def build_fonts() -> list[dict]:
    """从 output/index.json + assets/fonts/<id>/font-manifest.json 组装字体列表。"""
    index_path = OUTPUT_DIR / "index.json"
    if not index_path.exists():
        return []
    try:
        index = load_json(index_path)
    except (OSError, json.JSONDecodeError):
        return []

    fonts: list[dict] = []
    for font_id, meta in index.items():
        if not isinstance(meta, dict):
            continue
        manifest = None
        manifest_path = ASSETS_FONTS / font_id / "font-manifest.json"
        if manifest_path.exists():
            try:
                manifest = load_json(manifest_path)
            except (OSError, json.JSONDecodeError):
                manifest = None
        manifest = manifest or {}
        metrics = manifest.get("metrics") or DEFAULT_METRICS
        axes = manifest.get("axes") or {}
        fonts.append(
            {
                "id": font_id,
                "family": meta.get("family") or manifest.get("family") or font_id,
                "style": meta.get("style") or manifest.get("style") or "Regular",
                "weight": meta.get("weight") or manifest.get("weight") or 400,
                "file": manifest.get("file"),
                "variable": bool(manifest.get("variable")),
                "axes": axes,
                "metrics": {
                    "units_per_em": metrics.get("units_per_em", 1000),
                    "typo_ascender": metrics.get("typo_ascender", 880),
                    "typo_descender": metrics.get("typo_descender", -120),
                },
            }
        )
    return fonts


def load_char_data() -> dict:
    """把每个字体的 centroids.csv 读入内存，组织成 {char: {font_id: row}}。"""
    fonts = build_fonts()
    chars: dict[str, dict[str, dict]] = {}
    for font in fonts:
        csv_path = OUTPUT_DIR / font["id"] / "centroids.csv"
        if not csv_path.exists():
            continue
        try:
            with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    ch = row.get("char")
                    if not ch:
                        continue
                    entry = {
                        "cp": row.get("codepoint") or "",
                        "adv": _as_float(row.get("advance_em")),
                        "x": _as_float(row.get("x_center_pct")),
                        "yc": _as_float(row.get("y_center_pct")),
                        "yb": _as_float(row.get("y_baseline_pct")),
                        "ink": _as_float(row.get("ink_area_em2")),
                    }
                    chars.setdefault(ch, {})[font["id"]] = entry
        except (OSError, csv.Error):
            continue
    return {"fonts": fonts, "chars": chars}


def _as_float(value: str | None) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


DATA = load_char_data()
FONT_FILES: dict[str, Path] = {}
for _font in DATA["fonts"]:
    if _font.get("file"):
        _path = (ASSETS_FONTS / _font["id"] / _font["file"]).resolve()
        if _path.is_file():
            FONT_FILES[f"{_font['id']}/{_font['file']}"] = _path


def make_font_web_safe(data: bytes) -> bytes:
    """在内存中修掉浏览器 OTS 拒绝的字体表，不改动磁盘上的原字体。

    Chromium/Edge 的 OpenType Sanitizer 会拒绝 ``vhea`` 版本号为
    0x00010001 的字体（部分用户字体如此），表现为 FontFace 加载报
    “A network error occurred”。这里把该版本号改成标准 1.0
    (0x00010000)；表长度与字段布局本就是 1.0 的 36 字节，所以只改
    4 个字节即可，原文件与 manifest 里的 SHA-256 保持不变。
    """
    if len(data) < 12 or data[:4] != b"\x00\x01\x00\x00":
        return data
    num_tables = struct.unpack_from(">H", data, 4)[0]
    for i in range(num_tables):
        rec = 12 + i * 16
        if rec + 16 > len(data):
            break
        if data[rec:rec + 4] != b"vhea":
            continue
        offset = struct.unpack_from(">I", data, rec + 8)[0]
        if offset + 4 > len(data):
            return data
        if struct.unpack_from(">I", data, offset)[0] != 0x00010001:
            return data
        patched = bytearray(data)
        struct.pack_into(">I", patched, offset, 0x00010000)
        return bytes(patched)
    return data


class ViewerHandler(BaseHTTPRequestHandler):
    server_version = "ZixinViewer/1.0"

    def _send(self, code: int, body: bytes, content_type: str):
        try:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError, OSError):
            # 客户端提前断开（例如浏览器关闭页面）——忽略即可。
            pass

    def _send_json(self, obj):
        self._send(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]

        if path == "/" or path == "/index.html":
            if INDEX_HTML.exists():
                self._send(200, INDEX_HTML.read_bytes(),
                           "text/html; charset=utf-8")
            else:
                self._send(404, b"index.html not found", "text/plain; charset=utf-8")
            return

        if path == "/api/data":
            self._send_json(DATA)
            return

        if path.startswith("/fonts/"):
            key = path[len("/fonts/"):]
            font_path = FONT_FILES.get(key)
            if font_path is None or ".." in key:
                self._send(404, b"font not found", "text/plain; charset=utf-8")
                return
            mime = FONT_MIME.get(font_path.suffix.lower(), "application/octet-stream")
            self._send(200, make_font_web_safe(font_path.read_bytes()), mime)
            return

        self._send(404, b"not found", "text/plain; charset=utf-8")

    def log_message(self, format, *args):  # noqa: A002
        sys.stderr.write("[viewer] %s\n" % (format % args))


def find_free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="汉字墨迹重心查看器")
    parser.add_argument("--no-open", action="store_true",
                        help="不自动打开浏览器")
    args = parser.parse_args()

    # 控制台编码兼容：避免个别字符导致 UnicodeEncodeError 崩溃。
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except Exception:
            pass

    if not DATA["fonts"]:
        print("未在 output/index.json 中找到任何字体，请先运行 `python -m char_centroid compute`。",
              file=sys.stderr)
        return 1

    port = find_free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), ViewerHandler)
    url = f"http://127.0.0.1:{port}/"
    print(f"字心查看器已启动：{url}", flush=True)
    print(f"已加载字体：{', '.join(f['family'] + ' ' + str(f['weight']) for f in DATA['fonts'])}", flush=True)
    print(f"已加载汉字数据：{sum(len(v) for v in DATA['chars'].values())} 条", flush=True)
    print("按 Ctrl+C 退出。", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出。")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
