VANTA OSD - angular HD FPV font for TinkerGlass (DJI Goggles 3)

INSTALL (OSD Fonts mod 0.5 or newer, in the TinkerGlass app)
  Betaflight:  Betaflight overlay > Your own font > vanta_betaflight.dpf   (or vanta_cyan_...)
  INAV:        INAV overlay > Your own font > vanta_inav.dpf
  Goggle readouts (voltage, timer, bitrate): upload vanta_goggles.ofa in the goggles section

FILES
  *.dpf               native 36x54 (HD canvas) and 44x66 (default canvas)
  vanta*_bf_36x54.png 256-glyph source sheet (Betaflight code order)
  VantaOSD.ttf        letters only
  source/             generator scripts

REBUILD:  python3 vanta.py && node build_dpf.ts <tinkerglass-mod-osd-fonts clone>
          python3 build_ttf.py   (needs Pillow, shapely, fonttools; Node 24, tested on 22)

LICENCE NOTE: the INAV .dpf files keep INAV's stock symbols (GPL-3.0); only their letters and
numbers are Vanta. All Betaflight glyphs and symbols are original.
