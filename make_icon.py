#!/usr/bin/env python3
import os, math
from PIL import Image, ImageDraw

def make_icon(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r = int(size * 0.22)  # corner radius

    # Background: deep green rounded rect
    def rounded_rect(draw, xy, r, fill):
        x0, y0, x1, y1 = xy
        draw.rectangle([x0 + r, y0, x1 - r, y1], fill=fill)
        draw.rectangle([x0, y0 + r, x1, y1 - r], fill=fill)
        draw.ellipse([x0, y0, x0 + 2*r, y0 + 2*r], fill=fill)
        draw.ellipse([x1 - 2*r, y0, x1, y0 + 2*r], fill=fill)
        draw.ellipse([x0, y1 - 2*r, x0 + 2*r, y1], fill=fill)
        draw.ellipse([x1 - 2*r, y1 - 2*r, x1, y1], fill=fill)

    # Main background gradient simulation (layered rects)
    for i in range(size):
        ratio = i / size
        R = int(15 + ratio * 10)
        G = int(60 + ratio * 30)
        B = int(30 + ratio * 10)
        draw.line([(0, i), (size, i)], fill=(R, G, B, 255))

    # Apply rounded mask
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    rounded_rect(mask_draw, [0, 0, size, size], r, 255)
    img.putalpha(mask)

    # Redraw background with gradient respecting mask
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bg_draw = ImageDraw.Draw(bg)
    for i in range(size):
        ratio = i / size
        R = int(15 + ratio * 10)
        G = int(65 + ratio * 35)
        B = int(25 + ratio * 10)
        bg_draw.line([(0, i), (size, i)], fill=(R, G, B, 255))
    bg.putalpha(mask)
    img = bg

    draw = ImageDraw.Draw(img)
    s = size / 256  # scale factor

    # Book body (white, slightly off center left for spine effect)
    bx0 = int(42 * s)
    by0 = int(38 * s)
    bx1 = int(214 * s)
    by1 = int(218 * s)
    br = int(10 * s)

    # Book shadow
    shadow_offset = int(4 * s)
    for i in range(int(8 * s), 0, -1):
        alpha = int(60 * i / (8 * s))
        rounded_rect(draw, [bx0 + shadow_offset, by0 + shadow_offset, bx1 + shadow_offset, by1 + shadow_offset], br, (0, 0, 0, alpha))

    # Book white body
    rounded_rect(draw, [bx0, by0, bx1, by1], br, (240, 250, 243, 255))

    # Spine (left strip)
    spine_w = int(22 * s)
    rounded_rect(draw, [bx0, by0, bx0 + spine_w, by1], br, (34, 139, 70, 255))
    draw.rectangle([bx0 + int(br * 0.8), by0, bx0 + spine_w, by1], fill=(34, 139, 70, 255))

    # Lines on pages
    line_color = (180, 220, 190, 200)
    lx0 = bx0 + spine_w + int(12 * s)
    lx1 = bx1 - int(14 * s)
    line_spacing = int(22 * s)
    start_y = by0 + int(28 * s)
    for i in range(5):
        ly = start_y + i * line_spacing
        lw = max(1, int(2 * s))
        draw.rectangle([lx0, ly, lx1, ly + lw], fill=line_color)

    # Medical cross (centered on right part of book)
    cx = int((bx0 + spine_w + bx1) / 2) + int(5 * s)
    cy = int((by0 + by1) / 2) + int(18 * s)
    cw = int(36 * s)
    ch = int(12 * s)
    cr = int(5 * s)
    cross_color = (34, 139, 70, 240)

    # Horizontal bar
    rounded_rect(draw, [cx - cw, cy - ch//2, cx + cw, cy + ch//2], cr, cross_color)
    # Vertical bar
    rounded_rect(draw, [cx - ch//2, cy - cw, cx + ch//2, cy + cw], cr, cross_color)

    # Sparkle / star top right corner
    star_x = int(190 * s)
    star_y = int(60 * s)
    star_r = int(6 * s)
    draw.ellipse([star_x - star_r, star_y - star_r, star_x + star_r, star_y + star_r], fill=(255, 220, 100, 220))

    return img

# Generate all required sizes
sizes = [16, 32, 64, 128, 256, 512, 1024]
iconset_path = "/tmp/CarnetErreurs.iconset"
os.makedirs(iconset_path, exist_ok=True)

for sz in sizes:
    img = make_icon(sz)
    img.save(f"{iconset_path}/icon_{sz}x{sz}.png")
    if sz <= 512:
        img2 = make_icon(sz * 2)
        img2.save(f"{iconset_path}/icon_{sz}x{sz}@2x.png")

print("Iconset generated")
