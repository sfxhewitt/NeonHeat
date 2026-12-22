"""Contact sheet: python3 tools/sheet.py out.png cols img1 img2 ... (scales every image to the first one's size / shrink)."""
import sys
from PIL import Image
out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f).convert('RGB') for f in files]
w, h = ims[0].size
k = min(1.0, 1900 / (w * cols))
w, h = int(w * k), int(h * k)
rows = -(-len(ims) // cols)
s = Image.new('RGB', (w * cols, h * rows))
for i, im in enumerate(ims):
    s.paste(im.resize((w, h), Image.LANCZOS), ((i % cols) * w, (i // cols) * h))
s.save(out)
