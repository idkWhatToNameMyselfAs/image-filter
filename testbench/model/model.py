import numpy as np
import math
from testbench.lib import regmap
from testbench.model.presets import PRESETS
#TODO: CONVERT RAW CONSTS TO MODES

PASS, ABS, ABS_SUM, SQRT = 0, 1, 2, 3
COEF_BIT = 5

def clamp(v, hi=255):
    if v < 0:
        return 0
    elif v > hi:
        return hi
    else: 
        return v
    #use the nearest edge if overflow
    
def color_image(img, gray): #pass entire image through color
    h, w, _ = img.shape
    new_img = np.zeros((h, w, 3), dtype=int)
    for r in range(0, h):
        for c in range(0, w):
            new_img[r][c] = color(img[r][c], gray)
    return new_img
    
def color(pixel, gray): #make pixel into gray if mode
    if not gray: return pixel
    else:
        y = (77 * pixel[0] + 150 * pixel[1] + 29* pixel[2] + 128) >> 8
        return np.array([y,y,y], dtype=int)
    
    
def window(img, x, y): 
    h, w, _ = img.shape
    win = np.zeros((3, 3, 3), dtype=int)
    for r in range(3):
        for c in range(3):
            win[r][c] = img[clamp(y + r - 1, h-1)][clamp(x + c - 1, w-1)]
    return win

def out_stage(v, invert):
    return 255 - v if invert else v

def _isqrt_array(v):
    v = np.array(v, dtype=np.int64) #apparently float64 is more correct, convert to array to make calculations easier with np
    return np.floor(np.sqrt(v.astype(np.float64))).astype(int)

def combine(a, b, mode):
    #mode: 0 pass, return clamp a, 1 abs: return clamp abs a 2 abs sum: return sum clamp abs a b 3 sqrt
    if mode == PASS:
        return clamp(a)
    elif mode == ABS:
        return clamp(abs(a))
    elif mode == ABS_SUM: 
        return clamp(abs(a) + abs(b))
    elif mode == SQRT:
        return clamp(_isqrt_array(a*a + b*b))
    else:
        raise ValueError("Invalide mode {}".format(mode))

def kernel(w, K, shift):
    S = 0
    for r in range(3):
        for c in range(3):
            S += w[r][c] * K[r][c]
    if shift == 0: return S
    else: return (S + (1 << (shift -1 ))) >> shift
    
#regs
def decode_coef(field):
    if field & (1 << (COEF_BIT - 1)):
        field -= 1 << COEF_BIT
    return field

def encode_coef(field):
    lo, hi = -(1 << (COEF_BIT - 1)), (1 << (COEF_BIT - 1)) - 1   # -16, 15
    if not lo <= field <= hi:
        raise ValueError("coefficient {} outside {}-{}".format(field, lo, hi))
    return field & ((1 << COEF_BIT) - 1)

def slice_bit(value, msb, lsb):
    width = msb - lsb + 1
    mask = (1 << width) - 1
    return (value >> lsb) & mask

def decode_row(value):
    return [
    decode_coef(slice_bit(value, 4, 0)),
    decode_coef(slice_bit(value, 12, 8)),
    decode_coef(slice_bit(value, 20, 16)),
    ]

def encode_row(row):
    return encode_coef(row[0]) | (encode_coef(row[1]) << 8) | (encode_coef(row[2]) << 16)
   
def decode_regs(regs):
    r = dict(regmap.RESET) #reset from regmap, not yet implemented
    r.update(regs)
    return {
        "gray": bool(r["COLOR"] & 0x1), 
        "mode" : r["COMBINE"] & 0x3,
        "invert" : bool((r["COMBINE"] >> 4) & 0x1),
        "k1":[decode_row(r[f"K1_ROW{i}"]) for i in range(3)],
        "k1_shift": r["K1_SHIFT"] & 0x7,
        "k2": [decode_row(r[f"K2_ROW{i}"]) for i in range(3)],
        "k2_shift": r["K2_SHIFT"] & 0x7
    }

#process reference: parse entire image with register settings, use block-block functions
def process_reference(img, regs):
    img = np.array(img, dtype=np.int64)
    config = decode_regs(regs)
    h, w, _ = img.shape
    c = color_image(img, config["gray"])
    out = np.zeros((h, w, 3), dtype=np.uint8) #to be close to actual rtl
    for y in range(h):
        for x in range(w):
            win = window(c, x, y)
            for lane in range(3):
                a = kernel(win[:,:,lane], config["k1"], config["k1_shift"])
                b = kernel(win[:,:,lane], config["k2"], config["k2_shift"])
                v = combine(a, b, config["mode"])
                out[y][x][lane] = out_stage(v, config["invert"])
    return out

#vectorised kernel to caculate everything faster
def _kernel_image(p, K, shift, h, w):
    #p is padded image, every border + 2 elements
    s = np.zeros((h, w, 3), dtype=int)
    for r in range(3):
        for c in range(3):
            s += int(K[r][c]) * p[r:r+h, c:c+w]
    if shift > 0:
        s = (s + (1 << (shift - 1))) >> shift
    return s

def process(img, regs):
    config = decode_regs(regs)
    img = np.array(img, dtype=np.int64)
    h, w, _ = img.shape
    c = img
    if config["gray"]:
        y = (77 * c[...,0] + 150 * c[...,1] + 29 * c[...,2] + 128) >> 8
        c = np.stack([y, y, y], axis=-1)
    p = np.pad(c, ((1,1), (1,1), (0,0)), mode="edge")
    a = _kernel_image(p, config["k1"], config["k1_shift"], h, w)
    b = _kernel_image(p, config["k2"], config["k2_shift"], h, w)
    mode = config["mode"]
    if mode == PASS:
        v = a
    elif mode == ABS:
        v = np.abs(a)
    elif mode == ABS_SUM:
        v = np.abs(a) + np.abs(b)
    else:
        v = _isqrt_array(a * a + b * b)
    v = np.clip(v, 0, 255)
    if config["invert"]:
        v = 255 - v
    return v.astype(np.uint8)

def run_preset(img, name):
    return process(img, PRESETS[name])
    
            
