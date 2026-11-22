import numpy as np
import math
from enum import Enum

class Mode(Enum):
    COLOR = 0
    GRAY = 1
COEF_BIT = 5

def clamp(v):
    if v < 0:
        return 0
    elif v > 255:
        return 255
    else: 
        return v
    #use the nearest edge if overflow
    
def color_image(img, mode): #pass entire image through color
    new_img = np.zeros((256, 256, 3), dtype=int)
    for r in img:
        for c in img[r]:
            new_img[r][c] = color(img[r][c], mode)
    return new_img
    
def color(pixel, mode): #make pixel into gray if mode
    return pixel if not mode else np.array([((77 * pixel[0] + 150 * pixel[1] + 29* pixel[2] + 128) >> 8), 0, 0], dtype=int)
    
    
def window(img, x, y): 
    w = np.zeros((3, 3, 3), dtype=int)
    for r in range(3):
        for c in range(3):
            w[r][c] = img[clamp(y + r - 1)][clamp(x + c - 1)]
    return w

def out_stage(v, invert):
    return 255 - v if invert else v

def combine(a, b, mode):
    #mode: 0 pass, return clamp a, 1 abs: return clamp abs a 2 abs sum: return sum clamp abs a b 3 sqrt
    if mode == 0:
        return clamp(a)
    elif mode == 1:
        return clamp(abs(a))
    elif mode == 2: 
        return clamp(abs(a) + abs(b))
    else:
        return clamp(math.isqrt(a*a + b*b))

def kernel(w, K, shift):
    S = 0
    for r in w:
        for c in w[r]:
            S += w[r][c] * K[r][c]
    if shift == 0: return S
    else: return (S + (1 << (shift -1 ))) >> shift
    
#regs
def decode_coef(field):
    if field & (1 << (COEF_BIT - 1)):
        field -= 1 << COEF_BIT
    return field

def encode_coef(field):
    return field & 0x1F

