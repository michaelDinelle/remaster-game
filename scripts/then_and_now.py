"""The first picture of a remaster's page: the same instant then and now, side by side and labelled, going round for ever.
Usage: then_and_now.py OLD.mkv NEW.mkv 1998 OUT.webp [START SECONDS ["Now, with ..." [FFMPEG-FILTER]]]
Both films must show the same moment at the same time. The filter, for instance eq=gamma=1.3, is laid over both sides alike.
Also writes OUT.png: the first, middle and last picture, to look at. Needs ffmpeg and pillow."""

import subprocess, sys
from PIL import Image, ImageDraw, ImageFont

old, new, year, out, start, seconds, label, light = (sys.argv[1:] + ['0', '4', 'Now', 'null'][len(sys.argv) - 5 :])[:8]
H, OLD, GAP, NEW, FPS, GOLD = 432, 576, 8, 768, 30, (255, 214, 120)


def film(path, w):
    cut = ['-ss', start, '-t', seconds, '-i', path, '-vf', f'fps={FPS},scale={w}:{H}:flags=lanczos:force_original_aspect_ratio=decrease,pad={w}:{H}:-1:-1,{light}']
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', *cut, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], check=True, capture_output=True)
    n = w * H * 3
    return [Image.frombytes('RGB', (w, H), raw.stdout[i : i + n]) for i in range(0, len(raw.stdout) - n + 1, n)]


try:
    font = ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', 26, index=2)
except OSError:
    font = ImageFont.load_default(26)


def tag(d, x, text):
    d.rounded_rectangle((x, 12, x + d.textlength(text, font=font) + 28, 52), 20, fill=(16, 16, 20))
    d.text((x + 14, 32), text, font=font, fill=GOLD, anchor='lm')


pictures = []
for a, b in zip(film(old, OLD), film(new, NEW)):
    im = Image.new('RGB', (OLD + GAP + NEW, H), GOLD)
    im.paste(a, (0, 0))
    im.paste(b, (OLD + GAP, 0))
    tag(ImageDraw.Draw(im), 14, year)
    tag(ImageDraw.Draw(im), OLD + GAP + 14, label)
    pictures.append(im)
assert pictures, 'no pictures: is START beyond the end of a film?'
pictures[0].save(out, save_all=True, append_images=pictures[1:], duration=round(1000 / FPS), loop=0, quality=66, method=4)
sheet = Image.new('RGB', (OLD + GAP + NEW, 3 * H))
for i, k in enumerate((0, len(pictures) // 2, -1)):
    sheet.paste(pictures[k], (0, i * H))
sheet.save(out.rsplit('.', 1)[0] + '.png')
print(len(pictures), 'pictures', out)
