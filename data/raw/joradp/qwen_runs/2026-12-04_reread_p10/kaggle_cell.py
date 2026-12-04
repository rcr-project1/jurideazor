# Re-read A1988004 page 10 in two ways (the first run invented text for its left column)
import io, zipfile
from pathlib import Path
import pymupdf
from PIL import Image
from IPython.display import FileLink, display

OUT = Path("/kaggle/working/reread2")
OUT.mkdir(parents=True, exist_ok=True)
doc = pymupdf.open(pdf_paths["A1988004.pdf"])
img = Image.open(io.BytesIO(doc[9].get_pixmap(dpi=200).tobytes("png")))
doc.close()

def read(images, label):
    parts = []
    for n, (seg_img, kind) in enumerate(images):
        text, n_tokens = ocr_image(seg_img, PROMPT_FULL_PAGE if kind == "F" else PROMPT_SINGLE_COL)
        text = postprocess(text)
        print(f"  {label} image {n} ({kind}, {seg_img.size}): {len(text)} chars, {n_tokens} tokens")
        parts.append(f"<<< {label} image {n} {kind} >>>\n{text}")
        torch.cuda.empty_cache()
    (OUT / f"A1988004_p010_{label}.txt").write_text("\n\n".join(parts), encoding="utf-8")

# 1. layout cut
segments, layout = prepare_page(img)
print("layout:", layout)
read([(s, k) for s, k, _ in segments], "layout")

# 2. middle cut, each column in a top half and a bottom half
halves = []
for col_img, kind, _ in split_middle(img)[0]:
    h = col_img.height
    halves.append((col_img.crop((0, 0, col_img.width, h // 2 + 40)), kind + "-top"))
    halves.append((col_img.crop((0, h // 2 - 40, col_img.width, h)), kind + "-bottom"))
read(halves, "halves")

with zipfile.ZipFile("/kaggle/working/qwen_reread2.zip", "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(OUT.glob("*.txt")):
        zf.write(f, f.name)
os.chdir("/kaggle/working")
display(FileLink("qwen_reread2.zip"))
