import numpy as np
class Pixel:
    #input as a list, stored as np array, does not allow storing both
    def __init__(self, rgb=None, gray=None):
        if(rgb is not None and gray is None):
            self.RGB = np.array(rgb, dtype=np.uint8)
        elif rgb is None and gray is not None:
            self.gray = np.array(gray, dtype=np.uint8)
        else:
            self.RGB = np.array([-1,-1,-1])
            self.gray = np.array([-1])
        
    def isGray(self):
        return np.array_equal(self.RGB, self.gray)
    
    def isRGB(self):
        return not self.isGray()