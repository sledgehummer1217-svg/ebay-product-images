#!/usr/bin/env python3
"""GSN 御朱印帳 × がま口 の組み合わせ画像（G01〜G08 × P01〜P09 = 72枚）を eBay 出品用にリサイズし、検算する。

入力 : images/gsn_sorted/02_御朱印帳別/Gxx_<品番>_<柄名>/NN_GxxxPyy_<柄名>.jpeg
出力 : images/gsn_sorted/03_eBay出品用/Gxx_<品番>_<柄名>/NN_GxxxPyy_<柄名>.jpg
        images/gsn_sorted/03_eBay出品用/P_pattern_list.csv / .md （P01〜P09 品番・柄名一覧）

元画像は読むだけで変更しない。重複（90_/91_）・単品画像・がま口画像は出力しない。
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parent / "images" / "gsn_sorted"
SRC = BASE / "02_御朱印帳別"
DST = BASE / "03_eBay出品用"

G_DIR_RE = re.compile(r"^(G\d{2})_(\d+)_(.+)$")
COMBO_RE = re.compile(r"^(\d{2})_(G\d{2})xP(\d{2})_(.+)\.jpe?g$", re.IGNORECASE)
POUCH_RE = re.compile(r"^\d{2}_がま口(P\d{2})_(.+)_(\d+)_\d+\.jpe?g$", re.IGNORECASE)

EXPECTED_G = 8
EXPECTED_P = 9


def resize(src: Path, dst: Path, long_side: int, quality: int) -> tuple[int, int]:
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        scale = long_side / max(w, h)
        if scale < 1:
            im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=quality, optimize=True, progressive=True)
        return im.size


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--long-side", type=int, default=1600, help="長辺 px（eBay 推奨 1600）")
    ap.add_argument("--quality", type=int, default=90)
    args = ap.parse_args()

    errors: list[str] = []
    combos: list[tuple[str, str, str, Path, Path]] = []  # G, P, 柄名, src, dst
    g_info: dict[str, tuple[str, str]] = {}
    pouch: dict[str, set[tuple[str, str]]] = defaultdict(set)  # P -> {(品番, 柄名)}
    combo_names: dict[str, set[str]] = defaultdict(set)  # P -> 組み合わせ画像側の柄名

    for gdir in sorted(p for p in SRC.iterdir() if p.is_dir()):
        m = G_DIR_RE.match(gdir.name)
        if not m:
            errors.append(f"想定外のフォルダ名: {gdir.name}")
            continue
        g, g_code, g_name = m.groups()
        g_info[g] = (g_code, g_name)
        for f in sorted(gdir.iterdir()):
            if mc := COMBO_RE.match(f.name):
                _, fg, p, pname = mc.groups()
                p = f"P{p}"
                if fg != g:
                    errors.append(f"{gdir.name}/{f.name}: フォルダ {g} とファイル名 {fg} が不一致")
                combo_names[p].add(pname)
                combos.append((g, p, pname, f, DST / gdir.name / (f.stem + ".jpg")))
            elif mp := POUCH_RE.match(f.name):
                p, pname, code = mp.groups()
                pouch[p].add((code, pname))

    # ---- リサイズ ----
    for g, p, pname, src, dst in combos:
        resize(src, dst, args.long_side, args.quality)

    # ---- 検算 ----
    per_g = defaultdict(set)
    per_p = defaultdict(set)
    for g, p, *_ in combos:
        per_g[g].add(p)
        per_p[p].add(g)
    if len(g_info) != EXPECTED_G:
        errors.append(f"G フォルダ数 {len(g_info)}（期待 {EXPECTED_G}）")
    if len(combos) != EXPECTED_G * EXPECTED_P:
        errors.append(f"組み合わせ画像 {len(combos)} 枚（期待 {EXPECTED_G * EXPECTED_P}）")
    all_p = {f"P{i:02d}" for i in range(1, EXPECTED_P + 1)}
    for g in sorted(g_info):
        if per_g[g] != all_p:
            errors.append(f"{g}: 欠け {sorted(all_p - per_g[g])} / 余分 {sorted(per_g[g] - all_p)}")
    for p in sorted(all_p):
        if len(per_p[p]) != EXPECTED_G:
            errors.append(f"{p}: {len(per_p[p])} 枚（期待 {EXPECTED_G}）")
        if len(combo_names[p]) != 1:
            errors.append(f"{p}: 組み合わせ画像の柄名が不統一 {sorted(combo_names[p])}")
        if len(pouch[p]) != 1:
            errors.append(f"{p}: がま口単品の品番・柄名が不統一または欠け {sorted(pouch[p])}")
        elif combo_names[p] and next(iter(pouch[p]))[1] not in combo_names[p]:
            errors.append(f"{p}: がま口単品の柄名 {next(iter(pouch[p]))[1]} と組み合わせ画像の柄名 {sorted(combo_names[p])} が不一致")

    out_files = sorted(DST.glob("G*/*.jpg"))
    if len(out_files) != len(combos):
        errors.append(f"出力ファイル {len(out_files)} 枚（作成 {len(combos)} 枚）")
    for f in out_files:
        with Image.open(f) as im:
            im.verify()
        with Image.open(f) as im:
            if max(im.size) != args.long_side:
                errors.append(f"{f.relative_to(DST)}: 長辺 {max(im.size)}px")

    # ---- P 一覧 ----
    rows = []
    for p in sorted(all_p):
        code, name = next(iter(pouch[p])) if len(pouch[p]) == 1 else ("?", "?")
        rows.append((p, code, name))
    with open(DST / "P_pattern_list.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["P", "品番", "柄名"])
        w.writerows(rows)
    md = ["| P | 品番 | 柄名 |", "| --- | --- | --- |"] + [f"| {p} | {c} | {n} |" for p, c, n in rows]
    (DST / "P_pattern_list.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"出力: {DST}")
    print(f"組み合わせ画像: {len(combos)} 枚 → 出力 {len(out_files)} 枚（長辺 {args.long_side}px, JPEG q{args.quality}）")
    for g in sorted(g_info):
        print(f"  {g} {g_info[g][0]} {g_info[g][1]}: {len(per_g[g])} 枚")
    print("\n".join(md))
    if errors:
        print("\n検算 NG:")
        for e in errors:
            print("  -", e)
        return 1
    print("\n検算 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
