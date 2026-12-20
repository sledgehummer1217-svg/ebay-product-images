#!/usr/bin/env python3
"""02_御朱印帳別/ から eBay 用の追加画像を 03_eBay出品用/ へコピーする（元画像は変更しない）。

  common/        集合写真・中面・説明バナー縦・横（全 G フォルダで同一のため G01 から1枚）
  G_front_back/  Gxx_<品番>_表面.jpg / Gxx_<品番>_裏面.jpg
  P_closeup/     Pxx_<品番>_<柄名>.jpg（がま口アップ）

長辺 1600px 超は縮小、それ以下はそのままコピー（拡大しない）。サブ画像（31〜33）は使わない。
"""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "images" / "gsn_sorted" / "02_御朱印帳別"
DST = ROOT / "images" / "gsn_sorted" / "03_eBay出品用"
LONG = 1600

COMMON = {  # 元ファイル名の先頭 -> 出力名
    "11_集合写真": "11_集合写真.jpg",
    "13_中面": "13_中面.jpg",
    "14_説明バナー縦": "14_説明バナー縦.jpg",
    "15_説明バナー横": "15_説明バナー横.jpg",
}
POUCH_RE = re.compile(r"^2\d_がま口(P\d{2})_(.+)_(\d+)_0\.jpg$")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def put(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        if max(im.size) <= LONG:
            shutil.copy2(src, dst)
            return
        im = ImageOps.exif_transpose(im).convert("RGB")
        s = LONG / max(im.size)
        im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).save(
            dst, "JPEG", quality=90, optimize=True, progressive=True)


def main() -> int:
    gdirs = sorted(d for d in SRC.iterdir() if d.is_dir())
    errors: list[str] = []
    out: list[Path] = []

    # 共通画像: 全 G フォルダで同一であることを確かめてから1枚だけ
    for prefix, name in COMMON.items():
        files = [f for d in gdirs for f in d.iterdir() if nfc(f.name).startswith(prefix)]
        if len(files) != len(gdirs) or len({md5(f) for f in files}) != 1:
            errors.append(f"{prefix}: {len(files)} 枚・同一でない")
            continue
        put(files[0], DST / "common" / name)
        out.append(DST / "common" / name)

    # G 表面・裏面
    for d in gdirs:
        g, code = nfc(d.name).split("_")[:2]
        for prefix, side in (("12_表面", "表面"), ("10_裏面", "裏面")):
            f = [x for x in d.iterdir() if nfc(x.name).startswith(prefix)]
            if len(f) != 1:
                errors.append(f"{d.name}: {prefix} が {len(f)} 枚")
                continue
            dst = DST / "G_front_back" / f"{g}_{code}_{side}.jpg"
            put(f[0], dst)
            out.append(dst)

    # P がま口アップ（全 G フォルダで同一であることを確認）
    pouch: dict[str, list[Path]] = {}
    for d in gdirs:
        for f in d.iterdir():
            if m := POUCH_RE.match(nfc(f.name)):
                pouch.setdefault(m[1], []).append(f)
    for p in sorted(pouch):
        files = pouch[p]
        if len(files) != len(gdirs) or len({md5(f) for f in files}) != 1:
            errors.append(f"{p}: {len(files)} 枚・同一でない")
            continue
        _, pname, code = POUCH_RE.match(nfc(files[0].name)).groups()
        dst = DST / "P_closeup" / f"{p}_{code}_{pname}.jpg"
        put(files[0], dst)
        out.append(dst)
    if len(pouch) != 9:
        errors.append(f"がま口アップ {len(pouch)} 種（期待 9）")

    for f in out:
        with Image.open(f) as im:
            print(f"{im.width}x{im.height}\t{f.relative_to(DST)}")
    print(f"計 {len(out)} 枚（期待 4 + 16 + 9 = 29）")
    if errors or len(out) != 29:
        print("NG:", *errors, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
