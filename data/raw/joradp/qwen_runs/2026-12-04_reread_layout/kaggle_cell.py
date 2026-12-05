# Re-read 4 pages with the layout cut, then zip them for download
import io, zipfile, time
from pathlib import Path
import pymupdf
from PIL import Image
from IPython.display import FileLink, display

REREAD_PAGES = {"A1988004.pdf": [3, 7], "A1990006.pdf": [20], "A1991068.pdf": [9]}
OUT = Path("/kaggle/working/reread")
OUT.mkdir(parents=True, exist_ok=True)

for pdf_name, pages in REREAD_PAGES.items():
    doc = pymupdf.open(pdf_paths[pdf_name])
    for page_no in pages:
        t0 = time.time()
        img = Image.open(io.BytesIO(doc[page_no - 1].get_pixmap(dpi=200).tobytes("png")))
        segments, layout = prepare_page(img)
        parts = []
        for seg_img, kind, _ in segments:
            prompt = PROMPT_FULL_PAGE if kind == "F" else PROMPT_SINGLE_COL
            text, _, _ = ocr_segment(seg_img, prompt)
            if text and not CHAT_REPLY.search(text):
                parts.append(text)
        name = f"{pdf_name[:-4]}_p{page_no:03d}.txt"
        (OUT / name).write_text("\n\n".join(parts), encoding="utf-8")
        print(f"{name}: layout {layout}, {len(segments)} images, {sum(map(len, parts))} chars, {time.time() - t0:.0f}s")
        torch.cuda.empty_cache()
    doc.close()

with zipfile.ZipFile("/kaggle/working/qwen_reread.zip", "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(OUT.glob("*.txt")):
        zf.write(f, f.name)
print(f"VRAM: {torch.cuda.memory_allocated() / 1e6:.0f} MB")
os.chdir("/kaggle/working")
display(FileLink("qwen_reread.zip"))
