"""Rebuild unhingedelfstuff.com/v2/ (Mr. Moose & Jack Frost edition) from the main site.
Run from the repo root:  python3 tools/build_v2.py
Jack Frost takes Logan's role; Mr. Moose takes Ellie's and Valarie's roles."""
import os, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'v2')
DIRS = {  # source folder -> v2 folder
    'logans-great-escape': 'great-escape',
    'logans-great-escape-2': 'great-escape-2',
    'shelf-of-doom': 'shelf-of-doom',
    'shelf-of-doom-remastered': 'shelf-of-doom-remastered',
    'valaries-present-stack': 'present-stack',
    'ellies-workshop': 'workshop',
    'last-elf-standing': 'last-elf-standing',
    'elf-cam': 'elf-cam',
    'ransom-notes': 'ransom-notes',
    'elfnite': 'elfnite',
}
# Specific sentences first (pronouns, story), then general name swaps.
SPECIFIC = {
    'valaries-present-stack': [
        ('Valarie is the newest elf, so she got present duty. She intends to build the tallest stack the North Pole has ever seen.',
         'Mr. Moose got present duty this year. He intends to build the tallest stack the North Pole has ever seen.'),
        ('Valarie wants at least five.', 'Mr. Moose wants at least five.'),
        # In this game Ellie is the critic; with two elves, Jack Frost heckles instead.
        ('Ellie', 'Jack Frost'),
    ],
    'elf-cam': [
        ('catch Ellie, Logan and Valarie on camera.', 'catch Mr. Moose and Jack Frost on camera.'),
        ('or "catch" Ellie, Logan and Valarie in your living room.', 'or "catch" Mr. Moose and Jack Frost in your living room.'),
    ],
    'ransom-notes': [
        ('["Valarie","V"],', ''), ('["All three","A"]', '["Both","A"]'),
        ('DO NOT TELL ELLIE. DO NOT TELL VALARIE. JUST', 'DO NOT TELL MR. MOOSE. JUST'),
    ],
    'elfnite': [
        ('   <button class="skin" data-s="2">VALARIE<small>Stacker</small></button>\n', ''),
        (" {name:'VALARIE',model:'valarie',hair:0x5e3418,scale:.95,floppy:false,bow:true},\n", ''),
    ],
    'index.html': [
        ('or "catch" Ellie, Logan and Valarie in your living room.', 'or "catch" Mr. Moose and Jack Frost in your living room.'),
        ('Meet Valarie, the newest elf. Stack wobbly presents', 'Mr. Moose is on present duty. Stack wobbly presents'),
    ],
}
GENERAL = [
    (r'\bVALARIE\b', 'MR. MOOSE'), (r'\bValarie\b', 'Mr. Moose'),
    (r'\bELLIE\b', 'MR. MOOSE'), (r'\bEllie\b', 'Mr. Moose'),
    (r'\bLOGAN\b', 'JACK FROST'), (r'\bLogan\b', 'Jack Frost'),
]
STORE_KEYS = ['loganBest', 'lge2best', 'vpsBest', 'sodq', 'ellies-workshop-v1']


def convert(text, key):
    if key == 'elf-cam':  # two elves on v2: drop the third sticker
        text = re.sub(r",\n \{n:'Valarie',s:pix\(\[.*?\]\)\}", '', text, flags=re.S)
    for a, b in SPECIFIC.get(key, []):
        text = text.replace(a, b)
    for pat, rep in GENERAL:
        text = re.sub(pat, rep, text)
    for k in STORE_KEYS:  # keep v2 scores and builds separate from the main site
        text = text.replace(f"'{k}'", f"'v2-{k}'")
    return text


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for src, dst in DIRS.items():
        shutil.copytree(os.path.join(ROOT, src), os.path.join(OUT, dst))
        p = os.path.join(OUT, dst, 'index.html')
        with open(p) as f:
            s = f.read()
        with open(p, 'w') as f:
            f.write(convert(s, src))
    with open(os.path.join(ROOT, 'index.html')) as f:
        hub = f.read()
    for src, dst in DIRS.items():
        hub = hub.replace(f'"{src}/', f'"{dst}/')
    hub = convert(hub, 'index.html')
    hub = hub.replace('<title>Unhinged Elf Stuff</title>', '<title>Unhinged Elf Stuff: Mr. Moose and Jack Frost</title>')
    hub = hub.replace('<p class="tag">', '<p class="tag"><b style="color:#f2c14e">The Mr. Moose and Jack Frost edition.</b> ', 1)
    with open(os.path.join(OUT, 'index.html'), 'w') as f:
        f.write(hub)
    print('built', OUT)


if __name__ == '__main__':
    main()
