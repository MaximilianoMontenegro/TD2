import fitz, sys
from PIL import Image
pdf, pref = sys.argv[1], sys.argv[2]; por = int(sys.argv[3]) if len(sys.argv) > 3 else 12
d = fitz.open(pdf); n = len(d)
ims = []
for i in range(n):
    pix = d[i].get_pixmap(dpi=45)
    ims.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
w, h = ims[0].size; cols = 6
for k in range(0, n, por):
    grp = ims[k:k + por]; rows = (len(grp) + cols - 1) // cols
    hoja = Image.new("RGB", (cols * w, rows * h), "gray")
    for j, im in enumerate(grp):
        hoja.paste(im, ((j % cols) * w, (j // cols) * h))
    hoja.save(f"{pref}_{k // por + 1}.jpg", quality=70)
print(n, "páginas")
