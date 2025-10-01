#!/usr/bin/env python3
"""Verify color separation improvements for logo detection"""

import numpy as np
import matplotlib.image as mpimg
from color_identifier import ColorIdentifier

def verify_color_separation(image_path="Euphoria.png"):
    """Test if blue and green are properly separated"""
    
    print("="*60)
    print("TESTING COLOR SEPARATION IMPROVEMENTS")
    print("="*60)
    
    # Load image
    img = mpimg.imread(image_path)
    if img.ndim == 2:
        img = np.stack([img] * 3, axis=-1)
    elif img.ndim == 3 and img.shape[2] == 4:
        img = img[:, :, :3]
    
    if img.dtype != np.uint8:
        img = (img * 255).astype(np.uint8)
    
    print(f"\nImage: {image_path}")
    print(f"Shape: {img.shape}")
    
    # Test with logo method
    identifier = ColorIdentifier(default_colors=5, min_color_distance=50)
    
    # Test different color counts to see separation
    for num_colors in [4, 5, 6]:
        print(f"\n{'='*40}")
        print(f"Testing with {num_colors} colors using 'logo' method:")
        print('='*40)
        
        colors = identifier.identify_colors(img, num_colors=num_colors, method='logo')
        
        print(f"Detected {len(colors)} colors:")
        
        # Analyze each color
        for i, color in enumerate(colors):
            # Determine color type
            r, g, b = color
            
            # Calculate HSV for better color identification
            rgb_norm = color / 255.0
            max_val = max(rgb_norm)
            min_val = min(rgb_norm)
            diff = max_val - min_val
            
            # Saturation
            if max_val == 0:
                sat = 0
            else:
                sat = diff / max_val
            
            # Hue
            if diff == 0:
                hue = 0
            elif max_val == rgb_norm[0]:  # Red is max
                hue = 60 * ((rgb_norm[1] - rgb_norm[2]) / diff) % 360
            elif max_val == rgb_norm[1]:  # Green is max
                hue = 60 * ((rgb_norm[2] - rgb_norm[0]) / diff + 2)
            else:  # Blue is max
                hue = 60 * ((rgb_norm[0] - rgb_norm[1]) / diff + 4)
            
            # Identify color name based on HSV
            color_name = "Unknown"
            if sat < 0.1:  # Grayscale
                if max_val < 0.2:
                    color_name = "Black"
                elif max_val > 0.8:
                    color_name = "White"
                else:
                    color_name = "Gray"
            else:  # Colored
                if 80 <= hue <= 140:
                    color_name = "GREEN"  # Important!
                elif 200 <= hue <= 260:
                    color_name = "BLUE"   # Important!
                elif hue < 30 or hue > 330:
                    color_name = "Red"
                elif 30 <= hue < 80:
                    color_name = "Yellow/Orange"
                elif 140 <= hue < 200:
                    color_name = "Cyan"
                else:
                    color_name = "Purple/Magenta"
            
            print(f"  {i+1}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x} "
                  f"-> {color_name:12s} (H:{hue:3.0f}° S:{sat:.2f})")
    
    # Check for specific issue: Are blue and green separated?
    print("\n" + "="*60)
    print("VERIFICATION RESULTS:")
    print("="*60)
    
    colors = identifier.identify_colors(img, num_colors=5, method='logo')
    
    # Look for blue and green
    has_blue = False
    has_green = False
    
    for color in colors:
        r, g, b = color
        # Simple check: green has high G, low R&B
        if g > 100 and r < 100 and b < 100:
            has_green = True
        # Simple check: blue has high B, low R&G  
        elif b > 100 and r < 100 and g < 100:
            has_blue = True
    
    if has_blue and has_green:
        print("✓ SUCCESS: Blue and green are properly separated!")
    elif has_blue and not has_green:
        print("✗ ISSUE: Blue detected but green is missing")
    elif has_green and not has_blue:
        print("✗ ISSUE: Green detected but blue is missing")
    else:
        print("✗ ISSUE: Neither blue nor green properly detected")
    
    # Additional analysis
    print("\nColor Distance Analysis:")
    for i in range(len(colors)):
        for j in range(i+1, len(colors)):
            dist = np.linalg.norm(colors[i].astype(float) - colors[j].astype(float))
            
            # Calculate hue difference for colored pixels
            if np.std(colors[i]) > 10 and np.std(colors[j]) > 10:
                # Both are colored, check hue difference
                print(f"  Distance {i+1}-{j+1}: RGB={dist:5.1f}")
    
    return has_blue and has_green

if __name__ == "__main__":
    import sys
    import os
    
    if len(sys.argv) > 1:
        image_file = sys.argv[1]
    else:
        image_file = "Euphoria.png"
    
    if os.path.exists(image_file):
        success = verify_color_separation(image_file)
        sys.exit(0 if success else 1)
    else:
        print(f"Error: Image file '{image_file}' not found")
        sys.exit(1)