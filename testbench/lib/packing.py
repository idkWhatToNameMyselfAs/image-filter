#unit test only
PIX_W = 8
RGB_W = 24
COEF_W = 5
SUM_W = 17

def mask(width):
    return (1 << width) - 1

def to_signed(value, width):
    #convert to 2 complement
    value &= mask(width)
    return value - (1 << width) if value >> (width - 1) else value

def to_unsigned(value, width):
    #two complement to unsigned, check if fits iwthtin bound
    lo, hi = -(1 << (width - 1)), (1 << width) - 1
    if not lo <= value <= hi:
        raise ValueError("{} does not fit in {} bits".format(value, width))
    return value & mask(width)

def pack_rgb(rgb):
    #pack rgb into 1 number
    r, g, b = (int(v) for v in rgb)
    return (r << 16) | (g << 8) | b

def unpack_rgb(word):
    #unpack rgb into word
    word = int(word)
    return (word >> 16) & 0xFF, (word >> 8) & 0xFF, word & 0xFF

def pack_window(win):
    word = 0
    for r in range(3):
        for c in range(3):
            word |= pack_rgb(win[r][c]) << ((r * 3 + c) * RGB_W)
    return word

def pack_kernel(K):
    word = 0
    for r in range(3):
        for c in range(3):
            word |= to_unsigned(int(K[r][c]), COEF_W) << ((r * 3 + c) * COEF_W)
    return word

def pack_sum3(sums):
    r, g, b = (int(v) for v in sums)
    return (to_unsigned(r, SUM_W) << (2 * SUM_W)) | (to_unsigned(g, SUM_W) << SUM_W) | to_unsigned(b, SUM_W)

def unpack_sum3(word):
    word = int(word)
    return (to_signed(word >> (2 * SUM_W), SUM_W),
            to_signed(word >> SUM_W, SUM_W),
            to_signed(word, SUM_W))
