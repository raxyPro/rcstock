from pathlib import Path
from PIL import Image

chart_files = sorted(Path(r"C:\Users\Hp\ramsc-od\OneDrive\Data\output\chart\Daily").glob("*.png"))
batch_size = 500  # Stays safely under the 1,000-page and 50 MB API limits

for idx in range(0, len(chart_files), batch_size):
    batch = chart_files[idx : idx + batch_size]
    pages = [Image.open(p).convert("RGB") for p in batch]
    out_pdf = f"charts_batch_{idx // batch_size + 1}.pdf"
    pages[0].save(out_pdf, save_all=True, append_images=pages[1:])
    print(f"Saved {out_pdf} ({len(pages)} pages)")