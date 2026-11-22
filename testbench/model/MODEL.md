model how the image pipline works. In later phase cocotb tests run the same input through RTL and this model to compare the outputs pixel by pixel

input image: 
    numpy array shape (256, 256, 3), type int

flow: color -> window -> kernel k1 and k2 -> combine -> out_stage
    color: in RGB mode, stay the same. In gray mode, all three lanes are set to gray value
    window: slice 3x3 neighbor around a pixel. Edge pixels are repeated
    kernel: weighted sum of the 3x3 window for each lane with rounded shift
    combine: merge k1 and k2 then clamp the result
    out_stage: invert the value if invert is on

register:
    decode_coef/row/regs turn register values into the settings in flow, unused settings given reset values otherwise

helper:
    clamp:
        clamp result to between 0 and 255
    slice_bit:
        index individual bits