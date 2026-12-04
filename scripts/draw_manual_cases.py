"""Rebuild the original, clearly labelled PNG illustrations for manual fixtures."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'fixtures/manual-cases'


def draw_item(case, detail=False):
    image = Image.new('RGB', (960, 600), '#f3f1e9')
    d = ImageDraw.Draw(image)
    c, edge = case['color'], '#34454f'
    def box(xy, fill=c, radius=18, width=5):
        d.rounded_rectangle(xy, radius=radius, fill=fill, outline=edge, width=width)
    def line(points, width=7, fill=edge):
        d.line(points, fill=fill, width=width, joint='curve')
    kind = case['visual']
    if kind == 'umbrella':
        d.pieslice((270, 70, 690, 390), 180, 360, fill=c, outline=edge, width=6)
        line([(480, 72), (480, 380), (460, 405), (424, 405), (410, 380)])
        d.arc((340, 70, 620, 390), 185, 355, fill=edge, width=5)
    elif kind in ('cup', 'flask', 'bottle'):
        if kind == 'flask':
            d.rounded_rectangle((520, 145, 655, 325), radius=35, outline=edge, width=17)
        if kind == 'cup':
            d.rounded_rectangle((520, 170, 640, 300), radius=35, outline=edge, width=15)
        box((355, 140, 555, 410), radius=35)
        box((350, 110, 560, 165), '#52616c', 15)
        if kind == 'bottle':
            box((410, 65, 500, 120), '#bfcbd1', 12)
        line([(380, 190), (380, 350)], 8, '#c6d7d8')
    elif kind == 'card':
        box((255, 130, 705, 390), radius=25)
        box((290, 170, 400, 310), '#f3ede1', 10)
        d.ellipse((320, 190, 370, 240), fill='#c1cccf')
        d.arc((300, 235, 390, 320), 180, 360, fill=edge, width=8)
        for y in (195, 245, 295):
            line([(445, y), (650, y)], 9, '#e9e8db')
    elif kind.startswith('earbud'):
        left = kind.endswith('left')
        x = 400 if left else 490
        box((x, 180, x + 65, 395), radius=26)
        d.ellipse((x - 65, 100, x + 95, 245), fill=c, outline=edge, width=6)
        d.ellipse((x - 40 if left else x + 35, 148, x + 10 if left else x + 80, 193), fill='#65757b')
        d.text((x + 10, 315), 'L' if left else 'R', fill=edge, font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 36))
    elif kind == 'case':
        box((290, 155, 670, 365), radius=70)
        line([(300, 225), (660, 225)], 6)
        d.ellipse((470, 280, 490, 300), fill='#6eaa78')
    elif kind == 'headphones':
        d.arc((310, 70, 650, 390), 180, 360, fill=edge, width=35)
        box((285, 210, 365, 370), radius=30)
        box((595, 210, 675, 370), radius=30)
        line([(325, 365), (325, 415), (620, 415), (650, 440)], 5)
    elif kind in ('charger', 'powerbank', 'usb', 'adapter'):
        if kind == 'charger':
            box((355, 175, 565, 380), radius=26)
            for x in (395, 485):
                box((x, 100, x + 25, 180), '#aebbc1', 5)
        elif kind == 'powerbank':
            box((350, 100, 600, 410), radius=26)
            for x in range(390, 550, 40):
                d.ellipse((x, 145, x + 14, 159), fill='#a7c8b4')
            box((430, 360, 510, 380), '#aebbc1', 3)
        else:
            box((300, 175, 560, 325), radius=20)
            box((560, 195, 675, 305), '#d2d9da', 4)
            for x in (590, 630):
                box((x, 225, x + 17, 250), edge, 1, 1)
    elif kind == 'cable':
        d.arc((280, 90, 660, 410), 30, 325, fill=c, width=18)
        box((270, 120, 345, 215), radius=12)
        box((260, 85, 355, 130), '#bfcad0', 4)
        box((610, 270, 670, 365), radius=12)
        box((620, 360, 660, 400), '#c3cbd0', 5)
    elif kind in ('phone', 'laptop'):
        if kind == 'phone':
            box((350, 75, 600, 430), radius=35)
            if '华为' in case['title']:
                d.ellipse((400, 105, 550, 255), fill='#5d6e77', outline=edge, width=6)
            else:
                for y in (110, 175):
                    d.ellipse((385, y, 435, y + 50), fill='#52616f', outline=edge, width=4)
        else:
            box((270, 90, 690, 340), radius=18)
            box((290, 110, 670, 315), '#afc8cb', 4)
            d.polygon([(270, 340), (690, 340), (745, 410), (215, 410)], fill=c, outline=edge, width=6)
            line([(325, 366), (635, 366)], 10)
    elif kind == 'mouse':
        box((370, 90, 590, 420), radius=105)
        line([(480, 95), (480, 235)], 5)
        box((465, 140, 495, 210), '#b9c6c8', 12)
    elif kind in ('backpack', 'satchel', 'wallet', 'lunchbox'):
        if kind == 'backpack':
            d.arc((400, 45, 560, 170), 180, 360, fill=edge, width=15)
            box((330, 95, 630, 415), radius=65)
            box((370, 265, 590, 375), '#657883', 18)
            line([(385, 290), (575, 290)], 6, '#c5ced0')
        elif kind == 'satchel':
            d.arc((305, 60, 655, 355), 180, 360, fill=edge, width=15)
            box((290, 205, 670, 410), radius=25)
            box((290, 205, 670, 290), radius=15)
            box((455, 260, 505, 315), '#d8c7a1', 6)
        else:
            box((270, 155, 690, 365), radius=28)
            line([(285, 210), (675, 210)], 6)
            box((615, 230, 715, 290), '#9eafb2', 8)
    elif kind == 'keys':
        d.ellipse((360, 70, 590, 260), outline=edge, width=15)
        for x, y in ((360, 240), (460, 265), (560, 240)):
            d.ellipse((x - 32, y - 32, x + 32, y + 32), fill=c, outline=edge, width=5)
            box((x - 13, y + 24, x + 13, y + 145), radius=2)
            line([(x + 5, y + 105), (x + 40, y + 105), (x + 40, y + 125)], 12, c)
    elif kind == 'hat':
        d.pieslice((300, 110, 650, 430), 180, 360, fill=c, outline=edge, width=6)
        d.ellipse((250, 265, 720, 350), fill=c, outline=edge, width=6)
    elif kind == 'scarf':
        box((340, 80, 465, 410), radius=25)
        box((440, 80, 610, 200), radius=25)
        box((525, 140, 650, 350), radius=25)
        for x in range(350, 460, 20):
            line([(x, 400), (x, 440)], 7, c)
    elif kind == 'gloves':
        for x in (300, 510):
            box((x, 175, x + 135, 365), radius=50)
            for offset in range(0, 132, 33):
                box((x + offset, 110 + abs(offset - 50) // 2, x + offset + 35, 230), radius=17)
            box((x - 40, 235, x + 15, 315), radius=25)
            box((x - 5, 340, x + 140, 390), radius=8)
    elif kind in ('book', 'notebook'):
        box((315, 80, 645, 420), radius=12)
        line([(355, 85), (355, 415)], 8, '#dacaa8')
        if kind == 'notebook':
            line([(590, 85), (590, 415)], 16, '#544d42')
        else:
            line([(400, 185), (585, 185)], 13, '#e7e4cd')
            line([(400, 225), (550, 225)], 9, '#e7e4cd')
    elif kind == 'calculator':
        box((350, 65, 610, 430), radius=20)
        box((380, 95, 580, 175), '#acbfa8', 5)
        for y in range(205, 385, 55):
            for x in range(380, 575, 55):
                box((x, y, x + 38, y + 35), '#c6cdd0', 5, 2)
    elif kind == 'glasses':
        for x in (250, 520):
            box((x, 180, x + 200, 320), '#cbdcda', 40, 10)
        line([(450, 215), (485, 205), (520, 215)], 10)
        line([(250, 200), (210, 130)], 9)
        line([(720, 200), (755, 135)], 9)
    elif kind == 'racket':
        d.ellipse((345, 60, 615, 330), fill='#d5e3da', outline=edge, width=13)
        for x in range(390, 590, 35):
            line([(x, 110), (x, 280)], 2, '#728888')
        for y in range(110, 285, 35):
            line([(385, y), (575, y)], 2, '#728888')
        box((462, 320, 498, 445), '#44545a', 5)
    elif kind in ('basketball', 'football'):
        d.ellipse((315, 80, 645, 410), fill=c, outline=edge, width=7)
        if kind == 'basketball':
            line([(480, 85), (480, 405)], 7)
            line([(320, 245), (640, 245)], 7)
            d.arc((375, 80, 580, 410), 0, 360, fill=edge, width=6)
        else:
            d.regular_polygon((480, 245, 80), 5, rotation=18, fill=edge)
            for p in ((380, 140), (580, 140), (390, 345), (570, 345)):
                d.ellipse((p[0]-20, p[1]-20, p[0]+20, p[1]+20), fill=edge)
    elif kind == 'keyboard':
        box((150, 150, 810, 350), radius=18)
        for y in range(180, 290, 45):
            for x in range(180, 770, 45):
                box((x, y, x + 30, y + 28), '#b6c2c5', 3, 2)
        box((355, 310, 600, 330), '#b6c2c5', 3, 2)
    else:
        raise ValueError('Missing visual: ' + kind)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 29)
    small = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 22)
    d.text((40, 32), case['key'] + (' / 细节示意' if detail else ' / 物品示意'), fill='#52616a', font=small)
    if detail:
        d.rounded_rectangle((650, 335, 895, 425), radius=12, fill='#fffdfa', outline='#ba9166', width=3)
        d.text((670, 358), '核验贴标 ' + case['key'], font=small, fill=edge)
    d.text((480, 495), case['title'], font=font, fill=edge, anchor='mm')
    d.text((480, 550), '虚构手测样本 · 示意图，非真实拾物照片', font=small, fill='#68756e', anchor='mm')
    return image


def main():
    fixture = json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8-sig'))
    records = []
    for case in fixture['items']:
        for index, name in enumerate(case['images']):
            path = FIXTURES / name
            path.parent.mkdir(parents=True, exist_ok=True)
            draw_item(case, index > 0).save(path, optimize=True)
            records.append({'path': name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    (FIXTURES / 'images.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Created {len(records)} original PNG illustrations.')


if __name__ == '__main__':
    main()
