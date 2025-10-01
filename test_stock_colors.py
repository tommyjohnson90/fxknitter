#!/usr/bin/env python3
"""Test that all colors are quantized to exact stock colors"""

import numpy as np
from PIL import Image

# Stock colors from knit_ui.py
STOCK_COLORS = [
    (191, 16, 4), (5, 158, 5), (2, 4, 122), (242, 235, 12),
    (115, 1, 26), (4, 212, 170), (245, 140, 2), (2, 169, 219),
    (224, 192, 103), (171, 171, 167), (255, 255, 255), (0, 0, 0)
]

def test_stock_colors():
    # Load the generated knit texture
    try:
        img = Image.open("knit_texture_C104.png")
        img_array = np.array(img)
        print(f"Loaded image: {img_array.shape}, dtype: {img_array.dtype}")
        
        # Handle different image formats
        if img_array.shape[2] == 4:  # RGBA
            rgb_array = img_array[:, :, :3]
        else:  # RGB
            rgb_array = img_array
        
        # Find all unique colors in the image
        unique_colors = np.unique(rgb_array.reshape(-1, 3), axis=0)
        print(f"\nFound {len(unique_colors)} unique colors in the knit texture:")
        
        # Check if each unique color is in the stock colors
        stock_colors_set = set(tuple(color) for color in STOCK_COLORS)
        
        valid_colors = []
        invalid_colors = []
        
        for color in unique_colors:
            color_tuple = tuple(color)
            if color_tuple in stock_colors_set:
                valid_colors.append(color_tuple)
            else:
                invalid_colors.append(color_tuple)
        
        print(f"\n✅ Valid stock colors found: {len(valid_colors)}")
        for i, color in enumerate(valid_colors, 1):
            r, g, b = color
            print(f"  {i:2d}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
        
        if invalid_colors:
            print(f"\n❌ Invalid colors found: {len(invalid_colors)}")
            for i, color in enumerate(invalid_colors[:10], 1):  # Show first 10
                r, g, b = color
                print(f"  {i:2d}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
            if len(invalid_colors) > 10:
                print(f"  ... and {len(invalid_colors) - 10} more")
        else:
            print(f"\n🎉 Perfect! All colors are exact stock colors!")
            
        return len(invalid_colors) == 0
        
    except FileNotFoundError:
        print("Error: knit_texture_C104.png not found. Run the knit UI first.")
        return False

if __name__ == "__main__":
    success = test_stock_colors()
    print(f"\nResult: {'SUCCESS' if success else 'NEEDS FIXING'}")