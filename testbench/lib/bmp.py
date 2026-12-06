#read/write bmp, used for both model and chip testing
#original image in tiff -> convert to bmp using pillow
#read bmp using pillow and return np array
#write bmp from img array to path
#to stream output eachp pixel one by one
#from stream takes in array and convert to image

from PIL import Image
import numpy as np
import pathlib

IMAGES = pathlib.Path("testbench/images")
OUT = IMAGES / "bmp"
RESULTS = pathlib.Path("testbench/results")
WIDTH = HEIGHT = 256
SIZE = (WIDTH, HEIGHT)  # Pillow order: (width, height)

def read_bmp(path):
    img = Image.open(path).convert("RGB")
    assert img.size == SIZE, f"Image {path}: {img.size}"
    return np.array(img)

def write_bmp(path, img):
    #convert top down image to 24 bit bmp
    img = np.asarray(img)
    assert img.shape == (HEIGHT, WIDTH, 3) and img.dtype == np.uint8, f"Expected ({HEIGHT}, {WIDTH}, 3) uint8, got {img.shape} {img.dtype}"
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(path)

def to_stream(img):
    for row in range(HEIGHT):
        for col in range(WIDTH):
            r, g, b = (int(v) for v in img[row, col])
            yield (r << 16) | (g << 8) | b, int(col == 0 and row == 0), int(col == WIDTH - 1)

def from_stream(words):
    words = np.asarray(list(words), dtype=np.uint32)
    assert words.size == WIDTH * HEIGHT, f"Expected {WIDTH * HEIGHT} pixels, got {words.size}"
    img = np.stack([(words >> 16) & 0xFF, (words >> 8) & 0xFF, words & 0xFF], axis=1)
    return img.reshape(HEIGHT, WIDTH, 3).astype(np.uint8)

def convert_image(src, dst, mode, size=SIZE):
    im = Image.open(src)
    im = im.convert(mode)
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    im.save(dst)
    
def png_to_bmp(png, bmp=None):
    #convert png to 256x256 24 bit bmp, only if the bmp hasnt been created yet
    #bmp goes next to the png unless a path is given, returns the bmp path
    png = pathlib.Path(png)
    bmp = pathlib.Path(bmp) if bmp else png.with_suffix(".bmp")
    if not bmp.exists():
        convert_image(png, bmp, "RGB")
    return bmp

def load_image(path):
    #png -> bmp first (only once), then read the bmp; any other file is read as a bmp
    path = pathlib.Path(path)
    if path.suffix.lower() == ".png":
        path = png_to_bmp(path)
    return read_bmp(path)

def write_png(path, img):
    #same checks as write_bmp, pillow picks the format from the .png suffix
    write_bmp(path, img)

def convert_folder(name, mode="RGB"):
    src = IMAGES / name
    dst = OUT / name
    dst.mkdir(parents=True, exist_ok=True)
    
    for tiff in src.glob("*.tiff"):
        bmp = dst / (tiff.stem + ".bmp")
        convert_image(tiff, bmp, mode)
        print(f"{tiff} -> {bmp}")
        
if __name__ == "__main__":
    convert_folder("color", "RGB")
    convert_folder("grayscale", "RGB")
