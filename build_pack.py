# Builds the common SPRmine resource pack (owner 17.12):
#   A = "SPR-Drink+SPR-Mine-ResourcePack.zip" (cooking, fishing, drinks, LuxDialogues tavern skin)
#   B = "spr (2).zip" (logo, TAB icons, statuses) - statuses moved U+E101..E111 -> U+E301..E311 (A uses E101.. for cooking),
#       broken path sprmine:font/statuses-v4.png fixed to minecraft:font/statuses-v4.png (the file lives there)
#   + LuxDialogues images (assets/luxdialogues/textures/luxdialogues/*)
#   + hub guide dialog frame in the LuxDialogues layout: own fonts sprhub:guide_* (no code points shared with other fonts)
# Usage: python build_pack.py A.zip B.zip LUX_PACK_DIR MC_FONT_DIR SKIN_PNG OUT_DIR [LUX_OUTPUT_DIR LUX_EXAMPLE_FONT_JSON LUX_LINES_YML]
# Writes OUT_DIR/pack/ (tree), OUT_DIR/SPRmine-pack.zip, OUT_DIR/guide_widths.txt (advances for the plugin), sha1.
import sys, os, json, zipfile, shutil, hashlib
from PIL import Image, ImageDraw

A, B, LUX, MCF, SKIN, OUT = sys.argv[1:7]
P = os.path.join(OUT, 'pack')
shutil.rmtree(P, ignore_errors=True); os.makedirs(P)

def unzip(z, dst):
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            if n.endswith('/') or '..' in n or n.startswith('/'): continue
            t = os.path.join(dst, n); os.makedirs(os.path.dirname(t), exist_ok=True)
            with open(t, 'wb') as o: o.write(f.read(n))

unzip(A, P)
tmpb = os.path.join(OUT, '_b'); shutil.rmtree(tmpb, ignore_errors=True); unzip(B, tmpb)
# B files (textures + ttf), not its pack.mcmeta/pack.png
for root, _, files in os.walk(os.path.join(tmpb, 'assets')):
    for fn in files:
        src = os.path.join(root, fn); rel = os.path.relpath(src, tmpb); dst = os.path.join(P, rel)
        if os.path.exists(dst) and not rel.endswith('default.json'): print('B overrides A?', rel)
        if rel.replace('\\', '/') == 'assets/minecraft/font/default.json': continue
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(src, dst)
fa = os.path.join(P, 'assets/minecraft/font/default.json')
da = json.load(open(fa, encoding='utf-8')); db = json.load(open(os.path.join(tmpb, 'assets/minecraft/font/default.json'), encoding='utf-8'))
used = set(ord(c) for p in da['providers'] for row in p.get('chars', []) for c in row)
for p in db['providers']:
    if p.get('file') == 'sprmine:font/statuses-v4.png':
        p['file'] = 'minecraft:font/statuses-v4.png'
        p['chars'] = [''.join(chr(ord(c) - 0xE101 + 0xE301) for c in row) for row in p['chars']]
    clash = [hex(ord(c)) for row in p.get('chars', []) for c in row if ord(c) in used]
    if clash: raise SystemExit('clash ' + str(clash))
    da['providers'].append(p)
# Pack A had include/default BEFORE include/space: the space then comes from ascii.png as an empty 1 px glyph and all text
# sticks together (owner's video 17.12). Vanilla order: include/space, then glyphs, include/default (not uniform), unifont.
refs = [p for p in da['providers'] if p.get('type') == 'reference']
rest = [p for p in da['providers'] if p.get('type') != 'reference']
da['providers'] = [{"type": "reference", "id": "minecraft:include/space"}] + rest + [
    {"type": "reference", "id": "minecraft:include/default", "filter": {"uniform": False}},
    {"type": "reference", "id": "minecraft:include/unifont"}]
json.dump(da, open(fa, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
shutil.rmtree(tmpb)
# LuxDialogues generated pack (plugins/LuxDialogues/Output after "ld create-pack"), if given: its namespace wins
if len(sys.argv) > 7 and os.path.isdir(sys.argv[7]):
    src = os.path.join(sys.argv[7], 'assets', 'luxdialogues')
    for root, _, files in os.walk(src):
        for fn in files:
            f = os.path.join(root, fn); dst = os.path.join(P, 'assets', 'luxdialogues', os.path.relpath(f, src))
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(f, dst)
    print('merged LuxDialogues output')

# LuxDialogues images, merged as its own namespace (the plugin is not installed on the test: no ProtocolLib / licence)
ld = os.path.join(P, 'assets/luxdialogues/textures/luxdialogues'); os.makedirs(ld, exist_ok=True)
LUX_OUT = len(sys.argv) > 7 and os.path.isdir(sys.argv[7])
for fn in ([] if LUX_OUT else os.listdir(os.path.join(LUX, 'Images'))):
    if fn.endswith('.png'): shutil.copyfile(os.path.join(LUX, 'Images', fn), os.path.join(ld, fn))
snd = os.path.join(P, 'assets/luxdialogues/sounds'); os.makedirs(snd, exist_ok=True)
for fn in ([] if LUX_OUT else os.listdir(os.path.join(LUX, 'Sounds'))):
    if fn.endswith('.ogg'): shutil.copyfile(os.path.join(LUX, 'Sounds', fn), os.path.join(snd, fn))
if not LUX_OUT:
    json.dump({k: {"sounds": [f"luxdialogues:{k}"]} for k in ('beep', 'ding', 'selection', 'typing')},
              open(os.path.join(P, 'assets/luxdialogues/sounds.json'), 'w'), indent=1)

# ---------------- LuxDialogues line fonts. The plugin builds them in "ld create-pack" from textures it downloads from
# lobfile.com - that link is dead (404, 17.12), so the build stops after the image font. Same result made here:
# its own template Pack/Lines/example_font.json (ascent "x"/"x+n" per provider), glyph cells 86 px tall with the
# glyph on top (like its 256 px image canvases), glyphs from the vanilla bitmaps; unicode_page providers dropped.
if len(sys.argv) > 9 and os.path.isfile(sys.argv[8]) and os.path.isfile(sys.argv[9]):
    import re, yaml
    tpl = open(sys.argv[8], encoding='utf-8').read()
    lines_cfg = yaml.safe_load(open(sys.argv[9], encoding='utf-8'))
    vinc = json.load(open(os.path.join(MCF, 'assets/minecraft/font/include/default.json'), encoding='utf-8'))
    vglyph = {}
    for vp in vinc['providers']:
        im = Image.open(os.path.join(MCF, vp['file'].replace('minecraft:', 'assets/minecraft/textures/'))).convert('RGBA')
        cw = im.width // len(vp['chars'][0]); ch = im.height // len(vp['chars'])
        for r, row in enumerate(vp['chars']):
            for c, chh in enumerate(row):
                if chh not in vglyph: vglyph[chh] = im.crop((c * cw, r * ch, c * cw + cw, r * ch + ch))
    keep = []
    body = re.sub(r'"ascent"\s*:\s*(x(?:[+-]\d+)?)', lambda m: '"ascent": "' + m.group(1) + '"', tpl)
    for prov in json.loads(body)['providers']:
        f = prov.get('file', '')
        if 'unicode_page' in f: continue
        if prov['type'] == 'bitmap':
            rows = prov['chars']; cols = max(len(r) for r in rows)
            src = [vglyph.get(c) for r in rows for c in r if vglyph.get(c) is not None]
            cw = max(g.width for g in src); hc = prov['height']
            sheet = Image.new('RGBA', (cols * cw, len(rows) * hc), (0, 0, 0, 0))
            for r, row in enumerate(rows):
                for c, chh in enumerate(row):
                    g = vglyph.get(chh)
                    if g is not None: sheet.paste(g, (c * cw, r * hc))
            tp = os.path.join(P, 'assets/luxdialogues/textures', f.split(':', 1)[1]); os.makedirs(os.path.dirname(tp), exist_ok=True)
            sheet.save(tp)
        keep.append(prov)
    def font_for(asc):
        out = []
        for prov in keep:
            q = dict(prov)
            if 'ascent' in q:
                a = q['ascent']; q['ascent'] = asc + (int(a[1:]) if len(a) > 1 else 0)
            out.append(q)
        return {"providers": out}
    fdir = os.path.join(P, 'assets/luxdialogues/font'); os.makedirs(fdir, exist_ok=True)
    made = {'luxdialogues_line_name': lines_cfg['Character-Name']['ascent']}
    dl, al = lines_cfg['Dialogue-Lines'], lines_cfg['Answer-Lines']
    for i in range(1, dl['count'] + 1): made[f'luxdialogues_line_{i}'] = dl['ascent'] - (i - 1) * dl['space']
    for i in range(1, al['count'] + 1): made[f'luxdialogues_answer_{i}'] = al['ascent'] - (i - 1) * al['space']
    for n, a in made.items():
        json.dump(font_for(a), open(os.path.join(fdir, n + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('lux line fonts', made)

# ---------------- guide frame: text sheet (ASCII + Cyrillic from the vanilla bitmaps) with room to shift lines up
CELL_H = 176                     # 8 px glyph on top, transparent below: ascent can go up to 176 (answer buttons)
inc = json.load(open(os.path.join(MCF, 'assets/minecraft/font/include/default.json'), encoding='utf-8'))
glyph = {}   # char -> (image, rows above the ascii glyph top): accented glyphs (й, ё, ·) stand 3 px higher
for p in inc['providers']:
    im = Image.open(os.path.join(MCF, p['file'].replace('minecraft:', 'assets/minecraft/textures/'))).convert('RGBA')
    cw = im.width // len(p['chars'][0]); ch = im.height // len(p['chars'])
    lift = p.get('ascent', 7) - 7
    for r, row in enumerate(p['chars']):
        for c, chh in enumerate(row):
            if chh in ('\u0000', ' ') or chh in glyph: continue
            g = im.crop((c * cw, r * ch, c * cw + cw, r * ch + ch))
            if g.getbbox() is None: continue
            glyph[chh] = (g, lift)
want = [chr(i) for i in range(33, 127)] + [chr(i) for i in range(0x410, 0x450)] + list('ЁёЙй«»—–…·№')
chars = [c for c in want if c in glyph]
missing = [c for c in want if c not in glyph]
if missing: print('no glyph for', missing)
TOP = 3                                  # ascii glyphs sit 3 px down in the cell, accented ones start at the top
cols = 16; rows = (len(chars) + cols - 1) // cols; CW = 9
sheet = Image.new('RGBA', (cols * CW, rows * CELL_H), (0, 0, 0, 0))
widths = {' ': 4}
for i, c in enumerate(chars):
    g, lift = glyph[c]
    sheet.paste(g, ((i % cols) * CW, (i // cols) * CELL_H + TOP - lift))
    bb = g.getbbox(); widths[c] = (bb[2] if bb else 0) + 1
grid = [''.join(chars[r * cols:(r + 1) * cols]).ljust(cols, '\u0000') for r in range(rows)]
fd = os.path.join(P, 'assets/sprhub/font'); td = os.path.join(P, 'assets/sprhub/textures/guide'); os.makedirs(fd, exist_ok=True); os.makedirs(td, exist_ok=True)
sheet.save(os.path.join(td, 'text.png'))
# one font per line height (ascent = px of the glyph top above the action bar baseline)
# measured on dialogue_box_tavern.png (box top = ascent 42): tab fill rows 3-12 -> name caps at row 4; body fill from
# row 15 -> first line at row 21 (6 px pad), 10 px a line; hint 5 px under the box
ASCENTS = {'name': 38, 'd0': 21, 'd1': 11, 'd2': 1, 'd3': -9, 'hint': -42, **{f'a{k}': 56 + 24 * k - 7 for k in range(6)}}
for k, a in ASCENTS.items():
    json.dump({"providers": [{"type": "space", "advances": {" ": 4}},
                             {"type": "bitmap", "file": "sprhub:guide/text.png", "height": CELL_H, "ascent": a + TOP, "chars": grid}]},
              open(os.path.join(fd, f'guide_{k}.json'), 'w', encoding='utf-8'), ensure_ascii=False)

# ---------------- frame images: the SPR "tavern" LuxDialogues skin from pack A (owner 17.12, variant A), drawn by
# SPRHub2 itself (LuxDialogues' own click handler fails with the spectator camera). Box: ascent 32 (name tab on top);
# answer buttons stacked above the box on the right: slot k top at 46 + 24k, padded canvases so ascent <= height.
providers = [{"type": "space", "advances": {}}]
cp = 0xE000
names = {}
gui = os.path.join(P, 'assets/luxdialogues/textures/gui')
box = Image.open(os.path.join(gui, 'dialogue_box_tavern.png')).convert('RGBA')
providers.append({"type": "bitmap", "file": "luxdialogues:gui/dialogue_box_tavern.png", "height": box.height, "ascent": 42, "chars": [chr(cp)]})
names['box'] = cp; widths[chr(cp)] = box.getbbox()[2] + 1; cp += 1
for state, fn in (('btn', 'button_tavern.png'), ('btnsel', 'button_tavern_selected.png')):
    b = Image.open(os.path.join(gui, fn)).convert('RGBA')
    for k in range(6):
        asc = 56 + 24 * k
        can = Image.new('RGBA', (b.width, max(asc, b.height)), (0, 0, 0, 0)); can.paste(b, (0, 0))
        can.save(os.path.join(td, f'{state}{k}.png'))
        providers.append({"type": "bitmap", "file": f"sprhub:guide/{state}{k}.png", "height": can.height, "ascent": asc, "chars": [chr(cp)]})
        names[f'{state}{k}'] = cp; widths[chr(cp)] = b.getbbox()[2] + 1; cp += 1
# spaces: powers of two both ways
adv = {}
for i in range(10):
    adv[chr(0xE100 + i)] = 1 << i; adv[chr(0xE120 + i)] = -(1 << i)
providers[0]["advances"] = adv
json.dump({"providers": providers}, open(os.path.join(fd, 'guide_ui.json'), 'w', encoding='utf-8'), ensure_ascii=False)

with open(os.path.join(OUT, 'guide_widths.txt'), 'w', encoding='utf-8') as f:
    for k, v in names.items(): f.write(f"@{k} {v:X}\n")
    for c, w in sorted(widths.items()): f.write(f"{ord(c):X} {w}\n")

# ---------------- SPRmine logo floating over the login screen (SPRAuthScreen logo.*): one glyph U+E000 in fonts
# sprhub:logo_0..85, ascent 54 + 2*i (the logo's bottom from the action bar baseline up to 170 px above it)
LOGO = os.environ.get('SPR_LOGO', 'H:/SPR 2.0/docs/research/img/logo-sprmine.png')
if os.path.isfile(LOGO):
    # 17.12 (owner): smoother - the texture is 4x the on-screen size (the client scales it down), 80 px wide on screen
    Q = 4; lw = 80
    lg = Image.open(LOGO).convert('RGBA'); lg = lg.crop(lg.getbbox())
    lh = round(lg.height * lw / lg.width)
    lg = lg.resize((lw * Q, lh * Q), Image.LANCZOS)
    canvas = Image.new('RGBA', (lw * Q, 256 * Q), (0, 0, 0, 0)); canvas.paste(lg, (0, 0))
    canvas.save(os.path.join(td, 'logo.png'))
    for i in range(86):
        json.dump({"providers": [{"type": "bitmap", "file": "sprhub:guide/logo.png", "height": 256, "ascent": lh + 2 * i, "chars": ["\ue000"]}]},
                  open(os.path.join(fd, f'logo_{i}.json'), 'w', encoding='utf-8'))
    print('logo', lw, 'x', lh)

# pack.mcmeta from A (range 15..99), description mentions both
meta = json.load(open(os.path.join(P, 'pack.mcmeta'), encoding='utf-8'))
meta['pack']['description'] = "§6§lSPRmine§r §7| напитки, UI, рыбалка, диалоги, статусы"
json.dump(meta, open(os.path.join(P, 'pack.mcmeta'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

zp = os.path.join(OUT, 'SPRmine-pack.zip')
if os.path.exists(zp): os.remove(zp)
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(P):
        for fn in sorted(files):
            full = os.path.join(root, fn); z.write(full, os.path.relpath(full, P).replace('\\', '/'))
h = hashlib.sha1(open(zp, 'rb').read()).hexdigest()
open(os.path.join(OUT, 'SPRmine-pack.sha1'), 'w').write(h)
print('pack', os.path.getsize(zp), 'sha1', h, 'chars', len(chars))
