"""Validate a single product's local handoff. No network or image changes."""
import argparse
import hashlib
import re
import sys
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

try:
    from PIL import Image
except ImportError:
    sys.exit("需要安装 Pillow 的 Python 环境，或按 web-studio.md 手动核查。")


PLATFORMS = {
    "jp": {"makuake.com": "Makuake"},
    "us": {"kickstarter.com": "Kickstarter", "indiegogo.com": "Indiegogo"},
}


def canonical(link, market):
    url = urlsplit(link.strip())
    host = re.sub(r"^www\.", "", url.netloc.lower())
    platforms = PLATFORMS[market]
    if url.scheme != "https" or host not in platforms:
        raise ValueError(f"{market} 仅接受 {'、'.join(platforms.values())} 的 HTTPS 项目链接：{link}")
    slug = r"[a-zA-Z0-9_-]+"
    rules = {
        "makuake.com": (rf"/project/({slug})/?", "/project/{}/"),
        "kickstarter.com": (rf"/projects/({slug})/({slug})(?:/description)?/?", "/projects/{}/{}"),
        "indiegogo.com": (rf"/(?:en/)?projects/({slug})/({slug})/?", "/en/projects/{}/{}"),
    }
    pattern, template = rules[host]
    match = re.fullmatch(pattern, url.path)
    if not match:
        raise ValueError(f"请从浏览器复制跳转后的项目详情页，核对路径：{link}")
    return platforms[host], "https://www." + host + template.format(*match.groups())


def prepare(args):
    if len(args.ref) != 5:
        raise ValueError("需要恰好五张参考图")
    target = args.out.expanduser().absolute()
    if target.exists() or target.is_symlink():
        raise ValueError("请为此次交接指定新的输出目录")
    urls, seen = set(), {}
    rows = []
    for n, path in enumerate(args.product, 1):
        rows.append((f"P{n}", path, "用户素材，按本次指定用途使用"))
    for n, (link, path, note) in enumerate(args.ref, 1):
        platform, url = canonical(link, args.market)
        if url in urls or not note.strip():
            raise ValueError(f"R{n} 项目重复或未填写借鉴点")
        urls.add(url)
        rows.append((f"R{n}", path, platform + "　" + url + "　" + " ".join(note.split())))

    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp) / "batch"
        folder.mkdir()
        lines = [f"{args.market.upper()} 附件清单（本地准备，尚未上传）", ""]
        for label, path, description in rows:
            data = Path(path).expanduser().read_bytes()
            try:
                source = Image.open(BytesIO(data))
            except (OSError, ValueError) as exc:
                raise ValueError(f"{label} 无法识别图像文件：{path}") from exc
            with source as image:
                ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp",
                       "GIF": "gif"}.get(image.format)
                if not ext or getattr(image, "is_animated", False):
                    raise ValueError(f"{label} 请提供静态 PNG、JPEG、WebP 或 GIF")
                image.load()
                size = f"{image.width}×{image.height}"
                key = (size, hashlib.sha256(image.convert("RGBA").tobytes()).digest())
            if key in seen:
                raise ValueError(f"{label} 与 {seen[key]} 是同一画面，请检查")
            seen[key] = label
            name = f"{label}.{ext}"
            (folder / name).write_bytes(data)
            lines.append(f"{name}　{size}　{description}")
        folder.rename(target)
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", choices=PLATFORMS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--product", action="append", required=True, metavar="FILE")
    parser.add_argument("--ref", nargs=3, action="append", required=True,
                        metavar=("URL", "FILE", "NOTE"))
    try:
        prepare(parser.parse_args())
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))
