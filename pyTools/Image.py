from PIL import Image
import os

path = r'C:\Users\Hp\Dropbox\Gwalior Trip 2023'

# Iterate over all files in the directory
for filename in os.listdir(path):
    if filename.endswith(".jpg") or filename.endswith(".jpeg") or filename.endswith(".png"):
        file_path = os.path.join(path, filename)
        print(file_path)
        # Open an image file
        with Image.open(file_path) as img:
            # Compress by resizing to 50% of the original size
            img = img.resize((img.width // 2, img.height // 2))

            # Save with reduced quality
            base, ext = os.path.splitext(filename)
            target_file = os.path.join(path, f"{base}_small{ext}")
            print(target_file)
            img.save(target_file, optimize=True, quality=85)


