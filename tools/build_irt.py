"""Rebuild unhingedelfstuff.com/irt/ (IRT edition: Miles, Monica, Glass and Brandon) from the main site.
Run from the repo root:  python3 tools/build_irt.py
Miles takes Logan's role, Monica takes Ellie's, Brandon takes Valarie's, and Glass joins
as a fourth elf where a game has room for one. Monica is dark-skinned, so Ellie's sprites
and 3D models get a darker skin palette here."""
import os, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'irt')
DIRS = {  # source folder -> irt folder
    'logans-great-escape': 'great-escape',
    'logans-great-escape-2': 'great-escape-2',
    'shelf-of-doom': 'shelf-of-doom',
    'shelf-of-doom-remastered': 'shelf-of-doom-remastered',
    'valaries-present-stack': 'present-stack',
    'ellies-workshop': 'workshop',
    'grand-theft-sleigh': 'grand-theft-sleigh',
    'grand-theft-sleigh-v': 'grand-theft-sleigh-v',
    'elfnite': 'elfnite',
    'sleigh-kart-64': 'sleigh-kart-64',
    'five-nights-on-the-shelf': 'five-nights-on-the-shelf',
    'last-elf-standing': 'last-elf-standing',
    'elf-cam': 'elf-cam',
    'ransom-notes': 'ransom-notes',
}

# ---------- Monica's skin ----------
# 2D sprites: Ellie's rows get their skin letters swapped for dark-skin letters added to PAL.
DARK = {'s': '1', 'S': '2', 'F': '3', 'p': '4'}
DARK_PAL = "'1':'#8a5a3b','2':'#6b4128','3':'#a06a46','4':'#b4584c',"
# Which source lines hold Ellie-only sprite data (1-based, in the source file).
ELLIE_LINES = {
    'logans-great-escape': [102, 103, 104, 105],
    'logans-great-escape-2': [100],
    'valaries-present-stack': [79],
    'elf-cam': [70],
    'index.html': [129, 130, 131],
}
# 3D: recolor skin/cheek materials on Ellie's model (cloned so other elves keep theirs).
MONICA_FN = ("function monicaSkin(o){o.traverse(c=>{if(c.isMesh&&c.material&&/Skin|Cheek/.test(c.material.name)){"
             "c.material=c.material.clone();c.material.color.setHex(/Cheek/.test(c.material.name)?0x8e3f34:0x6b4128)}})}\n")


def darken_lines(text, lines):
    rows = text.split('\n')
    for n in lines:
        rows[n - 1] = re.sub(r'"[^"]*"', lambda m: m.group(0).translate(str.maketrans(DARK)), rows[n - 1])
    text = '\n'.join(rows)
    return text.replace('const PAL={', 'const PAL={' + DARK_PAL, 1)


def must(text, a, b, key):
    if a not in text:
        raise SystemExit(f'[{key}] pattern not found: {a[:70]!r}')
    return text.replace(a, b)


def specific(text, key):
    """Per-game edits that must happen before the general name swap."""
    if key in ELLIE_LINES:
        text = darken_lines(text, ELLIE_LINES[key])
    if key == 'valaries-present-stack':
        text = must(text, 'Valarie is the newest elf, so she got present duty. She intends',
                    'Brandon got present duty this year. He intends', key)
    if key == 'five-nights-on-the-shelf':
        text = must(text, 'slam Door R [D] when she peeks in!', 'slam Door R [D] when he peeks in!', key)
        text = must(text, "const found=sc.getObjectByName('Char_'+k);",
                    "const found=sc.getObjectByName('Char_'+k);if(found&&k==='ellie')monicaSkin(found);", key)
        text = must(text, '<script type="module">', '<script type="module">\n' + MONICA_FN, key)
    if key in ('elfnite', 'sleigh-kart-64'):
        text = must(text, 'ASSETS[key]=gltf.scene;', "ASSETS[key]=gltf.scene;if(key==='ellie')monicaSkin(gltf.scene);", key)
        text = must(text, '<script type="module">', '<script type="module">\n' + MONICA_FN, key)
    if key == 'elfnite':
        text = must(text, '<small>Gold Bow</small>', '<small>Present Duty</small>', key)
        text = must(text, '   <button class="skin" data-s="2"><span>VALARIE<small>Present Duty</small></span></button>\n',
                    '   <button class="skin" data-s="2"><span>VALARIE<small>Present Duty</small></span></button>\n'
                    '   <button class="skin" data-s="3"><span>GLASS<small>Incident Commander</small></span></button>\n', key)
        text = must(text, " {name:'VALARIE',key:'valarie'},\n", " {name:'VALARIE',key:'valarie'},\n {name:'GLASS',key:'logan'},\n", key)
        text = must(text, '.skins{display:grid;grid-template-columns:repeat(3,1fr)', '.skins{display:grid;grid-template-columns:repeat(2,1fr)', key)
    if key == 'sleigh-kart-64':
        # Glass races Logan's kart model with a gold paint job.
        roomba_btn = '   <button class="pick" data-r="3"><strong>ROOMBA KING</strong><small>Crowned Turbo Vac</small></button>\n'
        text = must(text, roomba_btn, roomba_btn + '   <button class="pick" data-r="4"><strong>GLASS</strong><small>Incident Command Cruiser</small></button>\n', key)
        roomba = " {name:'ROOMBA KING', key:'roomba',  top:58, acc:33, hand:.96,  drift:1.02, kartCol:0x64748b},\n"
        text = must(text, roomba, roomba + " {name:'GLASS',       key:'logan',   top:56, acc:36, hand:1.08, drift:1.1,  kartCol:0xf2c14e, paint:0xf2c14e},\n", key)
        text = must(text, "g.add(src?enableShadows(src.clone(true)):",
                    "const body=src?enableShadows(src.clone(true)):null;if(body&&r.paint)body.traverse(c=>{if(c.isMesh&&c.material&&c.material.name==='KartBody'){c.material=c.material.clone();c.material.color.setHex(r.paint)}});\n g.add(body?body:", key)
        text = must(text, "[0,1,2,3].filter(i=>i!==pickedRacer)", "RACERS.map((_,i)=>i).filter(i=>i!==pickedRacer)", key)
        text = must(text, "ord=['1ST','2ND','3RD','4TH']", "ord=['1ST','2ND','3RD','4TH','5TH']", key)
        text = must(text, "suf=['ST','ND','RD','TH']", "suf=['ST','ND','RD','TH','TH']", key)
    if key == 'grand-theft-sleigh-v':
        val_btn = '  <button class="wbtn" data-i="2">3 VALARIE<small>Stacker</small></button>\n'
        text = must(text, val_btn, val_btn + '  <button class="wbtn" data-i="3">4 GLASS<small>Commander</small></button>\n', key)
        text = must(text, 'TAB / 1-3: SKY-ZOOM SWITCH', 'TAB / 1-4: SKY-ZOOM SWITCH', key)
        val = "quip:'Valarie was measuring a present stack in traffic.'},\n"
        text = must(text, val, val + " {name:'GLASS',color:'#f2c14e',hair:0x381e14,scale:.9,floppy:false,bow:false,spawn:[-22,18],quip:'Glass was writing up an incident report on the Roomba.'},\n", key)
        text = must(text, "switchElf((S.active+1)%3)", "switchElf((S.active+1)%S.elves.length)", key)
        d3 = " if(e.code==='Digit3'){switchElf(2);return}\n"
        text = must(text, d3, d3 + " if(e.code==='Digit4'){switchElf(3);return}\n", key)
    if key == 'grand-theft-sleigh-v':
        text = must(text, 'skinM=MAT({color:0xf5c6b0,', 'skinM=MAT({color:cfg.skin||0xf5c6b0,', key)
        text = must(text, "{name:'ELLIE',color:'#ff8a96',hair:0x381e14,", "{name:'ELLIE',color:'#ff8a96',hair:0x1a0e08,skin:0x6b4128,", key)
    if key == 'grand-theft-sleigh':
        a = "}else if(pd.kind==='ellie'){"
        i = text.index(a)
        j = text.index("x.fillStyle='#f5c6b0'", i)
        text = text[:j] + "x.fillStyle='#6b4128'" + text[j + len("x.fillStyle='#f5c6b0'"):]
    if key == 'elf-cam':
        logan = re.search(r"\n \{n:'Logan',s:pix\(\[.*?\]\)\}", text, flags=re.S).group(0)
        text = text.replace(logan, logan + ',' + logan.replace("{n:'Logan'", "{n:'Glass'"), 1)
        text = must(text, 'catch Ellie, Logan and Valarie on camera.', 'catch Monica, Miles, Brandon and Glass on camera.', key)
    if key == 'ransom-notes':
        text = must(text, '["Valarie","V"],', '["Valarie","V"],["Glass","G"],', key)
        text = must(text, '["All three","A"]', '["All four","A"]', key)
        text = must(text, 'V:"- VALARIE",', 'V:"- VALARIE",G:"- GLASS",', key)
        text = must(text, 'A:"- THE ELVES"', 'A:"- THE IRT ELVES"', key)
        text = must(text, ' "THIS IS NOT LOGAN.',
                    ' "WE HAVE QUARANTINED YOUR STAPLER. RELEASE REQUIRES ONE (1) DONUT AND A ROOT CAUSE ANALYSIS",\n'
                    ' "YOUR COFFEE MUG HAS BEEN ISOLATED FROM THE NETWORK. GLASS IS INCIDENT COMMANDER NOW",\n'
                    ' "WE PIVOTED TO YOUR DESK DRAWER. SNACKS EXFILTRATED. LESSONS LEARNED MEETING AT NOON",\n'
                    ' "THIS IS NOT LOGAN.', key)
        text = must(text, 'DO NOT TELL ELLIE. DO NOT TELL VALARIE. JUST', 'DO NOT TELL ELLIE. DO NOT TELL VALARIE. DO NOT TELL GLASS. JUST', key)
    if key == 'last-elf-standing':
        text = must(text, "const NAMES=['Logan','Pip',", "const NAMES=['Logan','Glass',", key)
    if key == 'index.html':
        text = must(text, 'or "catch" Ellie, Logan and Valarie in your living room.', 'or "catch" Monica, Miles, Brandon and Glass in the SOC.', key)
        text = must(text, 'Meet Valarie, the newest elf. Stack wobbly presents', 'Brandon is on present duty. Stack wobbly presents', key)
        text = must(text, 'Sky-zoom switch between Logan, Ellie and Valarie,', 'Sky-zoom switch between Logan, Ellie, Valarie and Glass,', key)
        text = must(text, '<p>North Pole Battle Royale!', '<p>North Pole Battle Royale as Logan, Ellie, Valarie or Glass!', key)
        text = must(text, '<p>3D North Pole Grand Prix!', '<p>3D North Pole Grand Prix! Race Glass, Logan, Ellie, Valarie and the Roomba King.', key)
        text = must(text, 'outlast 19 elves (and Logan)', 'outlast 19 elves (Logan and Glass among them)', key)
        text = must(text, 'print it and leave it next to the hostage.', 'print it and leave it next to the hostage. Sign it as Glass, or as the whole IRT.', key)
        text = re.sub(r'\n <a class="cab" href="elf-alarm/".*?</a>', '', text, flags=re.S)  # Lila's alarm stays on the main site
        text = must(text, '<title>Unhinged Elf Stuff</title>', '<title>Unhinged Elf Stuff: IRT Edition</title>', key)
        text = must(text, '<p class="tag">', '<p class="tag"><b style="color:#f2c14e">The IRT edition, starring Miles, Monica, Glass and Brandon.</b> ', key)
        text = must(text, 'Made at the North Pole, against medical advice.', 'Made at the North Pole SOC, against medical advice. Severity: festive.', key)
    return text


GENERAL = [
    (r'\bVALARIE\b', 'BRANDON'), (r'\bValarie\b', 'Brandon'),
    (r'\bELLIE\b', 'MONICA'), (r'\bEllie\b', 'Monica'),
    (r'\bLOGAN\b', 'MILES'), (r'\bLogan\b', 'Miles'),
]
STORE_KEYS = ['loganBest', 'lge2best', 'vpsBest', 'sodq', 'ellies-workshop-v1', 'gtsBest', 'gtsvQ', 'gtsvBest',
              'sk64Q', 'fnotsQ', 'fnotsNight', 'elfniteQ', 'elfniteWins', 'elfniteBest']


def convert(text, key):
    text = specific(text, key)
    for pat, rep in GENERAL:
        text = re.sub(pat, rep, text)
    for k in STORE_KEYS:  # keep IRT scores and settings separate from the main site
        text = text.replace(f"'{k}'", f"'irt-{k}'").replace(f"\\'{k}\\'", f"\\'irt-{k}\\'")
    return text


def main():
    os.makedirs(OUT, exist_ok=True)  # overwrite in place
    for src, dst in DIRS.items():
        shutil.copytree(os.path.join(ROOT, src), os.path.join(OUT, dst), dirs_exist_ok=True)
        p = os.path.join(OUT, dst, 'index.html')
        with open(p) as f:
            s = f.read()
        with open(p, 'w') as f:
            f.write(convert(s, src))
    with open(os.path.join(ROOT, 'index.html')) as f:
        hub = f.read()
    hub = convert(hub, 'index.html')
    for src, dst in DIRS.items():
        hub = hub.replace(f'"{src}/', f'"{dst}/')
    with open(os.path.join(OUT, 'index.html'), 'w') as f:
        f.write(hub)
    print('built', OUT)


if __name__ == '__main__':
    main()
