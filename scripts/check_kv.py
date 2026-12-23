"""Read-only check of three submitted KV files. Does not assess copy or design."""
import argparse
from hashlib import sha256
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    raise SystemExit("请使用带 Pillow 的 Python，或按 web-studio.md 用系统属性和实图检查。")


def inspect_file(path):
    with Image.open(path) as im:
        if im.format != "PNG" or path.suffix.lower() != ".png":
            raise ValueError("需要真实 PNG 文件及 .png 后缀")
        if im.size != (1920, 1080):
            raise ValueError(f"实际为 {im.width}×{im.height}，要求 1920×1080")
        if getattr(im, "is_animated", False):
            raise ValueError("需要静态成稿")
        im.verify()
    with Image.open(path) as im:
        im.load()
        rgba = im.convert("RGBA")
        if not rgba.getbbox() or all(lo == hi for lo, hi in rgba.getextrema()):
            raise ValueError("全透明或单色画面")
        return sha256(rgba.tobytes()).digest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs=3, metavar="PNG")
    seen = {}
    failed = False
    for label, path in zip("ABC", parser.parse_args().images):
        try:
            digest = inspect_file(path)
            if digest in seen:
                raise ValueError(f"与 {seen[digest]} 的像素完全相同")
            seen[digest] = label
            print(f"{label} {path.name}  1920×1080 PNG  {path.stat().st_size} bytes")
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            print(f"{label} {path.name}  未通过，{exc}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
