#!/usr/bin/env python3
"""Vanta: an angular HD FPV OSD font. All geometry is original and generated here."""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon, box, Point
from shapely.ops import unary_union
from shapely import affinity

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
SS = 8                       # supersampling

# ---------------- letter skeletons, parametric in box w x h, stroke s ----------------
def glyph(ch, w, h, s, chamfer=None):
    l, r, t, b = s/2, w-s/2, s/2, h-s/2
    cx, m = w/2, h/2
    c = chamfer if chamfer is not None else w*0.27
    k = c*0.8
    P = []                                   # polylines
    X = []                                   # extra filled polygons
    def p(*pts): P.append(list(pts))
    def dot(x, y): X.append(box(x-s/2, y-s/2, x+s/2, y+s/2))
    O = [(l+c,t),(r-c,t),(r,t+c),(r,b-c),(r-c,b),(l+c,b),(l,b-c),(l,t+c),(l+c,t),(r-c,t)]
    if ch in "O0":
        p(*O)
        if ch == "0": p((cx-s*0.5, m+h*0.11), (cx+s*0.5, m-h*0.11))
    elif ch == "A": p((l,h+s),(l,t+c),(l+c,t),(r-c,t),(r,t+c),(r,h+s)); p((l,m+h*0.1),(r,m+h*0.1))
    elif ch == "B": p((l,t),(r-k-s*0.3,t),(r-s*0.3,t+k),(r-s*0.3,m-k*0.6),(r-k-s*0.3,m),(l,m)); p((r-k-s*0.3,m),(r,m+k*0.8),(r,b-k),(r-k,b),(l,b)); p((l,0),(l,h))
    elif ch == "C": p((r,t+c),(r-c,t),(l+c,t),(l,t+c),(l,b-c),(l+c,b),(r-c,b),(r,b-c))
    elif ch == "D": p((l,t),(r-c,t),(r,t+c),(r,b-c),(r-c,b),(l,b)); p((l,0),(l,h))
    elif ch == "E": p((w,t),(l+c*.4,t),(l,t+c*.4),(l,b-c*.4),(l+c*.4,b),(w,b)); p((l,m),(r-s*0.6,m))
    elif ch == "F": p((w,t),(l+c,t),(l,t+c),(l,h+s)); p((l,m),(r-s*0.6,m))
    elif ch == "G": p((r,t+c),(r-c,t),(l+c,t),(l,t+c),(l,b-c),(l+c,b),(r-c,b),(r,b-c),(r,m+s*0.2),(cx,m+s*0.2))
    elif ch == "H": p((l,0),(l,h)); p((r,0),(r,h)); p((l,m),(r,m))
    elif ch == "I": p((l+s*0.4,t),(r-s*0.4,t)); p((cx,t),(cx,b)); p((l+s*0.4,b),(r-s*0.4,b))
    elif ch == "J": p((l+s,t),(r,t),(r,b-c),(r-c,b),(l+c,b),(l,b-c),(l,m+h*0.14))
    elif ch == "K": p((l,0),(l,h)); p((r+s*0.5,-s*0.3),(r,t+s*0.3),(l+s*0.8,m),(r,b-s*0.3),(r+s*0.5,h+s*0.3))
    elif ch == "L": p((l,-s),(l,b-c),(l+c,b),(w,b))
    elif ch == "M": p((l,h+s),(l,t),(l+s*0.2,t),(cx,m),(r-s*0.2,t),(r,t),(r,h+s))
    elif ch == "N": p((l,h+s),(l,t),(l+s*0.3,t),(r-s*0.3,b),(r,b),(r,-s))
    elif ch == "P": p((l,t),(r-k,t),(r,t+k),(r,m+h*0.07-k),(r-k,m+h*0.07),(l,m+h*0.07)); p((l,0),(l,h))
    elif ch == "Q": p(*O); p((cx+s*0.2,b-h*0.22),(w+s*0.3,h+s*0.3))
    elif ch == "R": p((l,t),(r-k,t),(r,t+k),(r,m-k),(r-k,m),(l,m)); p((cx,m),(r,m+h*0.2),(r,h+s)); p((l,0),(l,h))
    elif ch == "S": p((r,t+c*0.8),(r-c,t),(l+c,t),(l,t+c),(l,m-c*0.6),(l+c*0.6,m),(r-c*0.6,m),(r,m+c*0.6),(r,b-c),(r-c,b),(l+c,b),(l,b-c*0.8))
    elif ch == "T": p((0,t),(w,t)); p((cx,t),(cx,h))
    elif ch == "U": p((l,-s),(l,b-c),(l+c,b),(r-c,b),(r,b-c),(r,-s))
    elif ch == "V": p((l,-s),(l,h*.34),(cx-s*.15,b),(cx+s*.15,b),(r,h*.34),(r,-s))
    elif ch == "W": p((l,-s),(l,b),(l+s*0.2,b),(cx,m+h*0.05),(r-s*0.2,b),(r,b),(r,-s))
    elif ch == "X": p((l-s*.3,-s*.5),(l,t),(r,b),(r+s*.3,h+s*.5)); p((r+s*.3,-s*.5),(r,t),(l,b),(l-s*.3,h+s*.5))
    elif ch == "Y": p((l,-s),(l,m-c),(cx,m+s*0.2),(r,m-c),(r,-s)); p((cx,m),(cx,h))
    elif ch == "Z": p((0,t),(r,t),(r,t+s*0.4),(l,b-s*0.4),(l,b),(w,b))
    elif ch == "1": p((l+s*0.4,t+h*0.17),(cx+s*0.2,t),(cx+s*0.2,b)); p((l+s*0.4,b),(r,b))
    elif ch == "2": p((l,t+c*0.8),(l+c,t),(r-c,t),(r,t+c),(r,m-k*0.7),(r-k,m),(l+k,m),(l,m+k),(l,b),(w,b))
    elif ch == "3": p((l,t),(r-c,t),(r,t+c),(r,m-k*0.7),(r-k,m),(cx-s,m)); p((r-k,m),(r,m+k*0.7),(r,b-c),(r-c,b),(l,b))
    elif ch == "4": p((r-s*0.5,h+s),(r-s*0.5,t),(r-s,t),(l,b-h*0.27),(w,b-h*0.27))
    elif ch == "5": p((r,t),(l,t),(l,m-s*0.2),(r-c,m-s*0.2),(r,m-s*0.2+c),(r,b-c),(r-c,b),(l,b))
    elif ch == "6": p((r,t),(l+c,t),(l,t+c),(l,b-c),(l+c,b),(r-c,b),(r,b-c),(r,m+k),(r-k,m),(l,m))
    elif ch == "7": p((0,t),(r,t),(r,t+h*0.16),(cx-s*0.3,m+h*0.12),(cx-s*0.3,h+s))
    elif ch == "8":
        i = s*0.3
        p((l+c*.7,t),(r-c*.7,t),(r-i,t+c*.7),(r-i,m-k*.7),(r-k-i,m),(l+k+i,m),(l+i,m-k*.7),(l+i,t+c*.7),(l+c*.7,t),(r-c*.7,t))
        p((l+k+i,m),(l,m+k),(l,b-k),(l+k,b),(r-k,b),(r,b-k),(r,m+k),(r-k-i,m),(l+k+i,m))
    elif ch == "9": p((l,b),(r-c,b),(r,b-c),(r,t+c),(r-c,t),(l+c,t),(l,t+c),(l,m-k),(l+k,m),(r,m))
    elif ch == "-": p((l+s*0.5,m),(r-s*0.5,m))
    elif ch == "+": p((l,m),(r,m)); p((cx,m-(r-l)/2),(cx,m+(r-l)/2))
    elif ch == "=": p((l,m-h*.13),(r,m-h*.13)); p((l,m+h*.13),(r,m+h*.13))
    elif ch == "_": p((l,b),(r,b))
    elif ch == ".": dot(cx,b)
    elif ch == ",": p((cx+s*.3,b-s*.8),(cx+s*.3,b),(cx-s*.7,h+s*.6))
    elif ch == ":": dot(cx,m-h*.17); dot(cx,m+h*.22)
    elif ch == ";": dot(cx,m-h*.17); p((cx+s*.2,m+h*.14),(cx+s*.2,m+h*.26),(cx-s*.8,m+h*.42))
    elif ch == "!": p((cx,0),(cx,b-h*.27)); dot(cx,b)
    elif ch == "?": p((l,t+c*.8),(l+c,t),(r-c,t),(r,t+c),(r,m-c),(cx,m+s*.2),(cx,b-h*.24)); dot(cx,b)
    elif ch == "'": p((cx,0),(cx,h*.27))
    elif ch == '"': p((cx-s,0),(cx-s,h*.27)); p((cx+s,0),(cx+s,h*.27))
    elif ch == "/": p((l-s*.3,h+s*.5),(l,b),(r,t),(r+s*.3,-s*.5))
    elif ch == "\\": p((l-s*.3,-s*.5),(l,t),(r,b),(r+s*.3,h+s*.5))
    elif ch == "(": p((cx+s,t),(cx-s*.8,t+c),(cx-s*.8,b-c),(cx+s,b))
    elif ch == ")": p((cx-s,t),(cx+s*.8,t+c),(cx+s*.8,b-c),(cx-s,b))
    elif ch == "[": p((cx+s,t),(cx-s*.7,t),(cx-s*.7,b),(cx+s,b))
    elif ch == "]": p((cx-s,t),(cx+s*.7,t),(cx+s*.7,b),(cx-s,b))
    elif ch == "<": p((r-s,t+h*.12),(l+s*.5,m),(r-s,b-h*.12))
    elif ch == ">": p((l+s,t+h*.12),(r-s*.5,m),(l+s,b-h*.12))
    elif ch == "^": p((l+s*.5,h*.34),(cx,t),(r-s*.5,h*.34))
    elif ch == "*":
        for a in (90,30,150):
            dx,dy = math.cos(math.radians(a))*w*.38, math.sin(math.radians(a))*w*.38
            p((cx-dx,m-dy),(cx+dx,m+dy))
    elif ch == "#": p((l,m-h*.14),(r,m-h*.14)); p((l,m+h*.14),(r,m+h*.14)); p((cx-w*.12,h*.12),(cx-w*.24,h*.88)); p((cx+w*.24,h*.12),(cx+w*.12,h*.88))
    elif ch == "%": p((l,b),(r,t)); X += [box(0,0,w*.34,w*.34), box(w*.66,h-w*.34,w,h)]
    elif ch == "&": p((r,b),(l+s,t+c),(l+s,t+s*.5),(l+s*2,t),(cx+s*.5,t),(cx+s*1.2,t+c*.8),(l,m+s),(l,b-c),(l+c,b),(cx+s*.5,b),(r,m+s))
    elif ch == "@": p((r-c,b),(l+c,b),(l,b-c),(l,t+c),(l+c,t),(r-c,t),(r,t+c),(r,m+h*.18),(cx,m+h*.18),(cx,m-h*.14),(r,m-h*.14))
    geo = [LineString(q).buffer(s/2, cap_style="square", join_style="mitre", mitre_limit=2.2) for q in P]
    clip = box(0, 0, w, h)
    if ch in ",;": clip = box(-s, 0, w, h+s)
    return unary_union(geo+X).intersection(clip)

# ---------------- helpers for icons (design space = 36x54 HD cell) ----------------
def line(*pts, s=4.0, cap="square"):
    return LineString(pts).buffer(s/2, cap_style=cap, join_style="mitre", mitre_limit=2.2)
def rect(a,b,c,d): return box(a,b,c,d)
def poly(*p): return Polygon(p)
def text(t, cx, y, cw=9, ch=13, s=3, gap=2, maxw=34):
    ws = [s if c in ".:'" else cw for c in t]
    tot = sum(ws)+gap*(len(t)-1)
    out, x = [], cx-tot/2
    for c, wd in zip(t, ws):
        out.append(affinity.translate(glyph(c, wd, ch, s), x, y)); x += wd+gap
    g = unary_union(out)
    return affinity.scale(g, maxw/tot, 1, origin=(cx, y)) if tot > maxw else g
def big(ch, x=7, y=12, w=22, h=30, s=5): return affinity.translate(glyph(ch,w,h,s), x, y)
def stacked(a, b): return unary_union([text(a,18,11,cw=10,ch=14,s=3), text(b,18,29,cw=10,ch=14,s=3)])
def ratio(a, b): return unary_union([text(a,18,9,cw=9.5,ch=14,s=3), rect(5,26,31,28.5), text(b,18,31.5,cw=9.5,ch=14,s=3)])

def arrow(i):
    pts = [(18,12),(30,27),(22.5,25.5),(22.5,42),(13.5,42),(13.5,25.5),(6,27)]
    return affinity.rotate(poly(*pts), 180-22.5*i, origin=(18,27))

def battery(level):
    shell = poly((12,11),(24,11),(28,15),(28,42),(24,46),(12,46),(8,42),(8,15))
    hole = rect(11.5,15,24.5,42.5)
    g = shell.difference(hole).union(rect(14,7,22,11))
    if level:
        top = 42.5-27.5*level/6
        g = g.union(rect(13.5, max(top, 17) if level < 6 else 17, 22.5, 40.5))
    return g

def symbol(c):
    """Betaflight symbol codes (osd_symbols.h). Returns geometry in the 36x54 cell, or None."""
    if c == 0x01: return unary_union([rect(5+i*7, 36-i*7, 10+i*7, 42) for i in range(4)])
    if c == 0x02: return line((24,16),(12,27),(24,38), s=5)
    if c == 0x03: return line((12,16),(24,27),(12,38), s=5)
    if c == 0x04: return text("THR",18,19,cw=9,ch=16,s=3)
    if c == 0x05: return poly((18,13),(32,26),(28,26),(28,42),(8,42),(8,26),(4,26)).difference(rect(15,32,21,42))
    if c == 0x06: return big("V", x=8, w=20)
    if c == 0x07: return stacked("MA","H")
    if c in (0x08,0x09,0x0A):
        y = {0x08:12, 0x09:27, 0x0A:42}[c]
        return poly((18,y-5),(23,y),(18,y+5),(13,y))
    if c == 0x0B: return unary_union([rect(16,9,20,45), rect(3,25,33,29)])
    if c == 0x0C: return text("M",18,23,cw=17,ch=19,s=4)
    if c in (0x0D,0x0E):
        ring = rect(3,11,13,21).difference(rect(6,14,10,18))
        return ring.union(big("F" if c==0x0D else "C", x=16, y=18, w=17, h=24, s=4.5))
    if c == 0x0F: return text("FT",18,23,cw=13,ch=19,s=4)
    if c == 0x10: return unary_union([text("BB",18,7,cw=10,ch=15,s=3), poly((9,26),(22,26),(27,31),(27,46),(9,46))])
    if c == 0x11:
        pin = poly((11,8),(25,8),(32,16),(32,29),(18,47),(4,29),(4,16))
        return pin.difference(text("H",18,14,cw=13,ch=17,s=3.5))
    if c == 0x12: return unary_union([line((8,34),(8,18),(14,12),(22,12),(28,18),(28,34)), rect(5,28,13,42), rect(23,28,31,42)])
    if c == 0x13: return unary_union([rect(13,0,23,3), rect(11,25,25,29), rect(13,51,23,54)])
    if c == 0x14: return text("ROL",18,20,cw=9,ch=15,s=3)
    if c == 0x15: return text("PIT",18,20,cw=9,ch=15,s=3)
    if c == 0x16: return rect(16.5,0,19.5,54)
    if c == 0x17: return rect(0,25.5,36,28.5)
    if 0x18 <= c <= 0x1B: return big("NSEW"[c-0x18], x=8, y=12, w=20, h=30)
    if c == 0x1C: return rect(16,13,20,35)
    if c == 0x1D: return rect(16,13,20,23)
    if c in (0x1E,0x1F):                       # one satellite drawn across two cells (72 wide)
        def panel(x): return rect(x,19,x+13,35).difference(unary_union([rect(x+5,22,x+8,32)]))
        sat = unary_union([panel(12), panel(47), rect(25,25.5,47,28.5), poly((31,17),(41,17),(44,20),(44,34),(41,37),(31,37),(28,34),(28,20)),
                           line((36,37),(36,42),s=3), line((31,43),(41,43),s=3)])
        x0 = 0 if c == 0x1E else 36
        return affinity.translate(sat.intersection(rect(x0,0,x0+36,54)), -x0, 0)
    if 0x60 <= c <= 0x6F: return arrow(c-0x60)
    if c == 0x70: return text("SPD",18,20,cw=9,ch=15,s=3)
    if c == 0x71: return text("DST",18,20,cw=9,ch=15,s=3)
    if c == 0x72: return rect(10,25,32,29)
    if c == 0x73: return poly((18,21),(24,27),(18,33),(12,27)).difference(poly((18,25),(20,27),(18,29),(16,27))).union(unary_union([rect(1,25,7,29), rect(29,25,35,29)]))
    if c == 0x74: return rect(4,25,26,29)
    if c == 0x75: return line((10,31),(18,23),(26,31), s=4)
    if c == 0x76: return line((10,23),(18,31),(26,23), s=4)
    if c == 0x77: return line((14,19),(22,27),(14,35), s=4)
    if c == 0x78: return line((22,19),(14,27),(22,35), s=4)
    if c == 0x79: return unary_union([poly((5,27),(17,17),(17,37)), poly((18,27),(30,17),(30,37))])
    if c == 0x7A: return unary_union([line((18,11),(18,35), s=7), poly((14,31),(22,31),(26,35),(26,42),(22,46),(14,46),(10,42),(10,35)), rect(24,15,30,18), rect(24,22,28,25)])
    if c == 0x7B: return text("LQ",18,19,cw=13,ch=17,s=3.5)
    if c == 0x7C: return rect(16,11,20,43)
    if c == 0x7D: return text("KM",18,23,cw=14,ch=19,s=3.5)
    if c == 0x7E: return text("MI",18,23,cw=14,ch=19,s=3.5)
    if c == 0x7F: return text("ALT",18,20,cw=9,ch=15,s=3)
    if 0x80 <= c <= 0x88:
        y = (c-0x80)*6
        return poly((8,y+3),(10,y+1),(26,y+1),(28,y+3),(26,y+5),(10,y+5))
    if 0x8A <= c <= 0x8F:
        rails = unary_union([rect(0,14,36,17), rect(0,37,36,40)])
        if c == 0x8A: return unary_union([rect(25,14,29,40), rect(25,14,36,17), rect(25,37,36,40)])
        if c == 0x8B: return rails.union(rect(0,20,36,34))
        if c == 0x8C: return rails.union(poly((0,20),(21,20),(15,34),(0,34)))
        if c == 0x8D: return rails
        if c == 0x8E: return rails.union(rect(0,14,3,40))
        return unary_union([rect(7,14,11,40), rect(0,14,11,17), rect(0,37,11,40)])
    if 0x90 <= c <= 0x96: return battery(6-(c-0x90))
    if c == 0x97:
        return unary_union([rect(3,19,31,39).difference(rect(6,22,28,36)), rect(31,25,34,33), rect(9,25,14,33), rect(18,25,23,33)])
    if c == 0x89: return text("LAT",18,20,cw=9,ch=15,s=3)
    if c == 0x98: return text("LON",18,20,cw=9,ch=15,s=3)
    if c == 0x99: return ratio("FT","S")
    if c == 0x9A: return big("A", x=8, w=20)
    if c == 0x9B: return stacked("ON","MN")
    if c == 0x9C: return stacked("FLY","MN")
    if c == 0x9D: return ratio("MP","H")
    if c == 0x9E: return ratio("KM","H")
    if c == 0x9F: return ratio("M","S")
    return None

def cell_geometry(code):
    """(geometry in 36x54 design space, is_icon)"""
    if code == 0x24:                                     # checkered flag
        sq = [rect(10+i*6, 13+j*6, 16+i*6, 19+j*6) for i in range(4) for j in range(3) if (i+j)%2 == 0]
        frame = rect(8,11,36,33).difference(rect(10,13,34,31))
        return unary_union(sq+[frame, rect(5,11,8,44)]), True
    if 0x21 <= code <= 0x5F:
        ch = chr(code)
        if ch in ".,:;!'": return big(ch, x=12, w=12), False
        return big(ch), False
    return symbol(code), True

# ---------------- rasteriser ----------------
WHITE, INK, ACCENT = (255,255,255), (6,9,14), (80,232,255)

def polys(g):
    if g.is_empty: return []
    if g.geom_type == "Polygon": return [g]
    return [q for x in g.geoms for q in polys(x)]

def mask(g, cw, ch):
    """coverage mask of geometry given in final pixel coords"""
    m = Image.new("L", (cw*SS, ch*SS), 0)
    for q in polys(g):
        one = Image.new("L", m.size, 0); d = ImageDraw.Draw(one)
        d.polygon([(x*SS, y*SS) for x,y in q.exterior.coords], fill=255)
        for hole in q.interiors: d.polygon([(x*SS, y*SS) for x,y in hole.coords], fill=0)
        m.paste(255, (0,0), one)
    return m.resize((cw,ch), Image.BOX)

def render(code, cw, ch, accent=False):
    out = Image.new("RGBA", (cw,ch), (0,0,0,0))
    g, icon = cell_geometry(code) if code != 0x20 else (None, False)
    if g is None: return out
    k = ch/54.0
    # map the 36x54 design onto the cell; baseline 42 -> 42 (HD) or 51 (Auto)
    g = affinity.scale(g, k, k, origin=(0,0))
    g = affinity.translate(g, (cw-36*k)/2, {54:0, 66:51-42*k}[ch])
    tiles = 0x80 <= code <= 0x8F or code in (0x13,0x16,0x17,0x1E,0x1F)
    if tiles:                      # elements that join up must reach the cell edges exactly
        g = affinity.scale(g, cw/(36*k), 1, origin=(cw/2,0))
    edge = 2.0*k
    halo = g.buffer(edge, join_style="mitre", mitre_limit=2.0)
    fg = ACCENT if accent and icon else WHITE
    a_fill, a_halo = mask(g,cw,ch), mask(halo,cw,ch)
    base = Image.new("RGBA", (cw,ch), INK+(0,)); base.putalpha(a_halo.point(lambda v: v*230//255))
    top = Image.new("RGBA", (cw,ch), fg+(0,)); top.putalpha(a_fill)
    base.alpha_composite(top)
    px = base.load()
    for y in range(ch):
        for x in range(cw):
            if px[x,y][3] == 0: px[x,y] = (0,0,0,0)
    return base

def sheet(cw, ch, rows, accent):
    im = Image.new("RGBA", (cw*16, ch*rows), (0,0,0,0))
    for c in range(1, 16*rows):
        im.paste(render(c,cw,ch,accent), ((c%16)*cw, (c//16)*ch))
    return im

def main():
    for name, accent in (("vanta", False), ("vanta_cyan", True)):
        for cw,ch in ((36,54),(44,66)):
            sheet(cw,ch,10,accent).save(OUT/f"{name}_atlas_{cw}x{ch}.png")
        col = Image.new("RGBA", (36, 54*256), (0,0,0,0))     # msp-osd style sheet, 256 in one column
        for c in range(1,160): col.paste(render(c,36,54,accent), (0,c*54))
        col.save(OUT/f"{name}_bf_36x54.png")

if __name__ == "__main__":
    main()
