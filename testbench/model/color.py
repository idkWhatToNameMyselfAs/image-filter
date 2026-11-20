#in RGB mode, return the pixel unchanged. In gray mode, compute Y = (77*R + 150*G + 29*B + 128) >> 8 and return (Y, Y, Y)

from testbench.model.interface import Pixel

def color(pixel: Pixel) -> Pixel:
    if pixel.isRGB():
        return pixel
    else:
        y = (77 * pixel.RGB[0] + 150 * pixel.RGB[1] + 29 * pixel.RGB[2] + 128) >> 8
        return Pixel(rgb=[y, y, y], gray=[y])