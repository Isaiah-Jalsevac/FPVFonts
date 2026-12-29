from pathlib import Path
from shapely.geometry.polygon import orient
from shapely.geometry import box
from shapely.ops import unary_union
from shapely import affinity
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from vanta import glyph, polys, OUT
U = 700/30
chars = [chr(c) for c in range(0x21, 0x61)]
def geom(ch):
    narrow = ch in ".,:;!'"
    return glyph(ch, 12 if narrow else 22, 30, 5), (12 if narrow else 22)
extra = {"°": (box(0,0,12,12).difference(box(4,4,8,8)), 12), "·": (box(3,12.5,8,17.5),12),
         "–": (box(0,12.5,18,17.5),18), "—": (box(0,12.5,26,17.5),26),
         "…": (unary_union([box(x,25,x+5,30) for x in (0,9,18)]),23),
         "×": (affinity.rotate(unary_union([box(1,12.5,21,17.5),box(8.5,5,13.5,25)]),45,origin=(11,15)),22),
         "±": (unary_union([box(0,8,22,13),box(8.5,0,13.5,21),box(0,25,22,30)]),22)}
def draw(g):
    pen = TTGlyphPen(None)
    for q in polys(g):
        q = orient(q.simplify(0.01), sign=1.0)          # y flips below, giving TrueType winding
        for ring in [q.exterior, *q.interiors]:
            pts = [(round((x+2.5)*U), round((30-y)*U)) for x,y in ring.coords[:-1]]
            pen.moveTo(pts[0]); [pen.lineTo(p) for p in pts[1:]]; pen.closePath()
    return pen.glyph()
order, glyphs, adv, cmap = [".notdef","space"], {}, {}, {32:"space"}
for n in order: glyphs[n] = TTGlyphPen(None).glyph(); adv[n] = 17*U
for ch, (g,w) in [(c, geom(c)) for c in chars] + list(extra.items()):
    n = f"u{ord(ch):04X}"; order.append(n); glyphs[n] = draw(g); adv[n] = (w+5)*U; cmap[ord(ch)] = n
    if "A" <= ch <= "Z": cmap[ord(ch.lower())] = n
fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics({n:(round(adv[n]), getattr(fb.font["glyf"][n],"xMin",0)) for n in order})
fb.setupHorizontalHeader(ascent=850, descent=-200)
fb.setupNameTable({"familyName":"Vanta OSD","styleName":"Regular"})
fb.setupOS2(sTypoAscender=850, sTypoDescender=-200, usWinAscent=850, usWinDescent=200, sCapHeight=700)
fb.setupPost(); fb.save(OUT/"VantaOSD.ttf")
