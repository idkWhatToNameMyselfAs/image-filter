#starting address of each register, each 32-bit
ADDR = {
    "ID":           0x00,
    "VERSION":      0x04,
    "CTRL":         0x08,
    "STATUS":       0x0C,
    "IRQ_ENABLE":   0x10,
    "COLOR":        0x14,
    "COMBINE":      0x18,
    "K1_SHIFT":     0x1C,
    "K1_ROW0":      0x20,
    "K1_ROW1":      0x24,
    "K1_ROW2":      0x28,
    "K2_SHIFT":     0x2C,
    "K2_ROW0":      0x30,
    "K2_ROW1":      0x34,
    "K2_ROW2":      0x38,
    "FRAME_COUNT":  0x40,
    "LATENCY":      0x44,
    "FRAME_CYCLES": 0x48,
    "STALL_CYCLES": 0x4C,
    "SCRATCH":      0x50,
}

#reset value
RESET = {name: 0 for name in ADDR}
RESET.update({
    "ID":      0x494D4750, 
    "VERSION": 0x00000100,
    "K1_ROW1": 0x00000100
})

#print all addr name
NAME_BY_ADDR = {addr: name for name, addr in ADDR.items()}

#register write cannot change
READ_ONLY = {"ID", "VERSION", "FRAME_COUNT", "LATENCY", "FRAME_CYCLES", "STALL_CYCLES"}
