# -*- coding: utf-8 -*-
"""中文轮廓：把文字拆成折线（用 Qt 的 QPainterPath 取字形轮廓）

原理（跟 pcbren 那篇《PCB Genesis增加轮廓字 实现原理》一致，只是换了个取轮廓的入口）：
    系统字体 → QPainterPath.addText（每个字的轮廓 = 若干封闭多边形，含贝塞尔曲线）
    → toSubpathPolygons（曲线按容差打散成折线，一条子路径一个多边形）
    → 逐段折线 → Genesis 的 add_line

为什么不用 GDI+/SharpDX：插件宿主本身就带 Qt，QPainterPath 直接出折线，
不用装 .NET、不用 PIL、不用字体解析库，系统里装了的字体（宋体/黑体/微软雅黑…）都能用。

用法：
    from cn_outline import text_to_outlines
    res = text_to_outlines("共赢加油", height_mm=3, font="Microsoft YaHei")
    for poly in res["polylines"]:
        ... poly = [(x_mm, y_mm), ...]   # 已闭合，yx 向上
"""
import math

from PyQt5.QtCore import QPointF
from PyQt5.QtGui import QFont, QFontMetricsF, QPainterPath

DEFAULT_FONT = "Microsoft YaHei"


def _make_font(family, em_px, bold=False):
    font = QFont(str(family or DEFAULT_FONT))
    font.setPixelSize(max(1, int(round(float(em_px)))))
    font.setBold(bool(bold))
    font.setStyleStrategy(QFont.PreferOutline)      # 只要轮廓，不要点阵
    return font


def _polygons_of(text, font, x, baseline_y):
    """一个字 → 若干闭合折线（px，y 向下；Qt 的坐标就是 y 向下）"""
    path = QPainterPath()
    path.addText(QPointF(float(x), float(baseline_y)), font, str(text))
    out = []
    for poly in path.toSubpathPolygons():
        pts = [(float(p.x()), float(p.y())) for p in poly]
        if len(pts) > 1:
            if pts[0] != pts[-1]:
                pts.append(pts[0])              # 轮廓要闭合，末段补回起点
            out.append(pts)
    return out


def glyph_polylines(text, font=DEFAULT_FONT, bold=False, em_px=1000.0,
                    spacing_pct=5.0, line_spacing=1.35):
    """文字 → 折线（单位 px，y 向下）

    逐字取轮廓再按字宽拼行：字距 = 字高 × spacing_pct%，行距 = 字高 × line_spacing。
    """
    family = str(font or DEFAULT_FONT)
    fnt = _make_font(family, em_px, bold)
    fm = QFontMetricsF(fnt)
    em = float(em_px)
    gap = em * max(0.0, float(spacing_pct)) / 100.0
    ascent = fm.ascent()
    line_step = em * float(line_spacing)
    polylines = []
    for row, line in enumerate(str(text).split("\n")):
        x = 0.0
        baseline = ascent + row * line_step
        for ch in line:
            if ch in (" ", "\t"):
                x += fm.horizontalAdvance(" ") + gap
                continue
            polys = _polygons_of(ch, fnt, x, baseline)
            polylines.extend(polys)
            x += fm.horizontalAdvance(ch) + gap
    return polylines


def _bbox(polylines):
    xs = [p[0] for poly in polylines for p in poly]
    ys = [p[1] for poly in polylines for p in poly]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def extent(polylines):
    """折线集合的包围盒 (minx,miny,maxx,maxy)，空的话全 0"""
    return _bbox(polylines) if polylines else (0.0, 0.0, 0.0, 0.0)


def _ref_ink_px(fnt):
    """字高基准：一个典型汉字（国）的字面像素高，用它把 mm 换算成 px

    用字面高而不是行高/em，这样「字高 3mm」出来的汉字就是 3mm 高，
    多行时每行各自 3mm，总高才是 3 + 行距×(行数-1)，符合直觉。
    """
    fm = QFontMetricsF(fnt)
    for ch in ("国", "口"):
        h = float(fm.tightBoundingRect(ch).height())
        if h > 1.0:
            return h
    return max(float(fm.height()) * 0.86, 1.0)


def text_to_outlines(text, height_mm=3.0, font=DEFAULT_FONT, bold=False,
                     spacing_pct=5.0, line_spacing=1.35, x_mm=0.0, y_mm=0.0,
                     angle_deg=0.0, mirror=False):
    """文字 → Genesis 用的折线（单位 mm，y 向上，左下角在 (x_mm, y_mm)）

    height_mm 是「一行汉字」的字面高（不是整段包围盒高）。
    返回 {"polylines": [[(x,y)…]], "segments": 段数, "points": 点数,
          "width"/"height": mm, "font": 实际字体}
    """
    raw = glyph_polylines(text, font=font, bold=bold, spacing_pct=spacing_pct,
                          line_spacing=line_spacing)
    if not raw:
        return {"polylines": [], "segments": 0, "points": 0, "width": 0.0,
                "height": 0.0, "font": font}

    minx, miny, maxx, maxy = _bbox(raw)
    span_y = max(maxy - miny, 1e-6)
    ref_px = _ref_ink_px(_make_font(font, 1000.0, bold))
    scale = float(height_mm) / ref_px if ref_px > 0 else float(height_mm) / span_y
    width = (maxx - minx) * scale
    height = span_y * scale

    ca = math.cos(math.radians(float(angle_deg)))
    sa = math.sin(math.radians(float(angle_deg)))
    out = []
    for poly in raw:
        pts = []
        for px, py in poly:
            mx = (px - minx) * scale            # 归到左下角原点
            my = (maxy - py) * scale            # y 翻成向上
            if mirror:
                mx = width - mx
            rx = mx * ca - my * sa              # 绕左下角旋转
            ry = mx * sa + my * ca
            pts.append((round(x_mm + rx, 6), round(y_mm + ry, 6)))
        if len(pts) > 1:
            out.append(pts)

    return {"polylines": out,
            "segments": sum(len(p) - 1 for p in out),
            "points": sum(len(p) for p in out),
            "width": width, "height": height, "font": font}


def preview_scale(width_mm, height_mm, box_w, box_h, margin=18):
    """预览用：mm → 像素的缩放比例（等比，装进 box）"""
    w = max(float(width_mm or 0), 1e-6)
    h = max(float(height_mm or 0), 1e-6)
    return min((box_w - margin * 2) / w, (box_h - margin * 2) / h)


def available():
    """这套实现只依赖 Qt，装了 PyQt5 就能用"""
    return True


def last_error():
    return ""