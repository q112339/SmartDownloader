
import struct

def create_simple_icon():
    icon_header = struct.pack('<HIHH', 0, 1, 1, 32)
    
    entry = struct.pack('<BBBBHHIHII', 
                        32, 32, 0, 0, 1, 32, 
                        32 * 32 * 4 + 40, 40, 
                        32 * 32, 0, 0, 0)
    
    bmp_header = struct.pack('<IIIHHIIIIII', 
                             40, 32, 64, 1, 32, 
                             0, 32 * 32 * 4, 2835, 2835, 0, 0)
    
    pixels = []
    for y in range(31, -1, -1):
        for x in range(32):
            cx, cy = 16, 16
            dist = ((x - cx)**2 + (y - cy)**2)**0.5
            
            if dist < 8:
                r, g, b, a = 33, 150, 243, 255
            elif dist < 10:
                r, g, b, a = 13, 71, 161, 255
            else:
                r, g, b, a = 0, 0, 0, 0
            
            pixels.append(b)
            pixels.append(g)
            pixels.append(r)
            pixels.append(a)
    
    pixel_data = bytes(pixels)
    
    with open('rocket.ico', 'wb') as f:
        f.write(icon_header)
        f.write(entry)
        f.write(bmp_header)
        f.write(pixel_data)
    
    print('✅ 成功创建 rocket.ico！')

create_simple_icon()
