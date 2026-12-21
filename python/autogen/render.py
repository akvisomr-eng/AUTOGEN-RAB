"""
autogen.render
--------------
Renderer PNG ringan (OpenCV) untuk denah - dua kegunaan:

1. Verifikasi cepat tanpa membuka CAD/SketchUp (`autogen render`).
2. Menghasilkan "denah tiruan" (mirip hasil scan/print) sebagai bahan uji
   pipeline image-ingest (`autogen ingest --input denah.png`), sehingga modul
   computer-vision bisa dites end-to-end tanpa menunggu file klien.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from . import geometry as G
from .spec import Spec


def render_plan(spec: Spec, path: str, level_id: Optional[str] = None,
                mm_per_px: float = 20.0, margin_mm: float = 900.0,
                noise: float = 0.0, rotate_deg: float = 0.0,
                show_dimension_text: bool = True) -> str:
    level_id = level_id or spec.levels[0]["id"]
    walls = spec.walls_of(level_id)

    xs, ys = [], []
    for w in walls:
        for p in (w["a"], w["b"]):
            xs += [float(p[0])]
            ys += [float(p[1])]
    x0, x1 = min(xs) - margin_mm, max(xs) + margin_mm
    y0, y1 = min(ys) - margin_mm, max(ys) + margin_mm
    w_px = int((x1 - x0) / mm_per_px)
    h_px = int((y1 - y0) / mm_per_px)
    img = np.full((h_px, w_px, 3), 255, np.uint8)

    def px(p) -> Tuple[int, int]:
        return (int(round((p[0] - x0) / mm_per_px)),
                int(round((y1 - p[1]) / mm_per_px)))   # Y dibalik agar utara di atas

    def px_xy(x: float, y: float) -> Tuple[int, int]:
        return px((x, y))

    def t_px(thickness_mm: float) -> int:
        return max(1, int(round(thickness_mm / mm_per_px)))

    # --- dinding terisi, dipotong pada pintu ------------------------------
    for wall in walls:
        _, _, u, length = G.wall_vector(wall)
        t = float(wall.get("thickness", 100))
        doors = [o for o in spec.openings_of(level_id, wall["id"])
                 if o.get("kind") == "door" and float(o.get("sill", 0)) < 1]
        breaks = sorted((float(o["offset"]), float(o["offset"]) + float(o["width"])) for o in doors)
        segs, cursor = [], 0.0
        for s, e in breaks:
            if s > cursor:
                segs.append((cursor, s))
            cursor = max(cursor, e)
        if cursor < length:
            segs.append((cursor, length))

        a = (float(wall["a"][0]), float(wall["a"][1]))
        for s, e in segs:
            p1 = (a[0] + u[0] * s, a[1] + u[1] * s)
            p2 = (a[0] + u[0] * e, a[1] + u[1] * e)
            cv2.line(img, px(p1), px(p2), (0, 0, 0), t_px(t), cv2.LINE_8)

        # busur pintu (tipis)
        for op in doors:
            p1 = (a[0] + u[0] * float(op["offset"]), a[1] + u[1] * float(op["offset"]))
            w = float(op["width"]) / mm_per_px
            cv2.ellipse(img, px(p1), (int(w), int(w)), 0, 0, 90, (0, 0, 0), 1)

        # jendela: garis tipis melintang
        for op in spec.openings_of(level_id, wall["id"]):
            if op.get("kind") != "window":
                continue
            p1 = (a[0] + u[0] * float(op["offset"]), a[1] + u[1] * float(op["offset"]))
            p2 = (a[0] + u[0] * (float(op["offset"]) + float(op["width"])),
                  a[1] + u[1] * (float(op["offset"]) + float(op["width"])))
            cv2.line(img, px(p1), px(p2), (0, 0, 0), 1)
            nx, ny = G.left_normal(u)
            for sign in (-0.3, 0.3):
                o = (nx * t * sign, ny * t * sign)
                cv2.line(img, px((p1[0] + o[0], p1[1] + o[1])),
                         px((p2[0] + o[0], p2[1] + o[1])), (60, 60, 60), 1)

    # --- furnitur (garis tipis) ------------------------------------------
    for fur in spec.furniture:
        room = spec.room(fur.get("room"))
        if room is None or room.get("level") != level_id:
            continue
        dx, dy, _ = [float(v) for v in fur["dims"]]
        cx, cy = fur.get("position", [0, 0])
        a = np.radians(float(fur.get("rotation", 0)))
        ca, sa = np.cos(a), np.sin(a)
        corners = [(-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)]
        pts = [px_xy(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in corners]
        cv2.polylines(img, [np.array(pts, np.int32)], True, (120, 120, 120), 1)

    # --- label ruang + teks dimensi --------------------------------------
    font = cv2.FONT_HERSHEY_SIMPLEX
    for room in spec.rooms_of(level_id):
        c = G.poly_centroid(room["_poly"])
        text = room.get("name", room["id"])
        size = 0.42
        (tw, th), _ = cv2.getTextSize(text, font, size, 1)
        org = px(c)
        cv2.putText(img, text, (org[0] - tw // 2, org[1]), font, size, (0, 0, 0), 1, cv2.LINE_AA)
        area_txt = f"{room['_area_m2']:.1f} m2"
        (aw, ah), _ = cv2.getTextSize(area_txt, font, 0.36, 1)
        cv2.putText(img, area_txt, (org[0] - aw // 2, org[1] + th + 4), font, 0.36,
                    (80, 80, 80), 1, cv2.LINE_AA)

    if show_dimension_text:
        total_x = max(xs) - min(xs)
        total_y = max(ys) - min(ys)
        cv2.putText(img, f"LEBAR {int(total_x)} mm", (int(w_px * 0.30), h_px - 12),
                    font, 0.4, (0, 0, 0), 1, cv2.LINE_AA)
        cv2.putText(img, f"PANJANG {int(total_y)} mm", (10, int(h_px * 0.5)),
                    font, 0.4, (0, 0, 0), 1, cv2.LINE_AA)

    if rotate_deg:
        h, w = img.shape[:2]
        m = cv2.getRotationMatrix2D((w / 2, h / 2), rotate_deg, 1.0)
        img = cv2.warpAffine(img, m, (w, h), borderValue=(255, 255, 255))
    if noise > 0:
        n = np.random.normal(0, noise, img.shape).astype(np.int16)
        img = np.clip(img.astype(np.int16) + n, 0, 255).astype(np.uint8)

    cv2.imwrite(path, img)
    return path
