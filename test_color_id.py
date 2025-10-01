#!/usr/bin/env python3
"""Test script for improved color identification"""

import sys
import os

# Check for required packages
try:
    import numpy as np
    import matplotlib.image as mpimg
    from color_identifier import ColorIdentifier
except ImportError as e:
    print(f"Missing required package: {e}")
    print("\nPlease install required packages:")
    print("pip install numpy matplotlib scipy scikit-learn")
    sys.exit(1)

def test_color_identification(image_path, output_prefix="test"):
    """Test color identification on an image"""
    
    print(f"Testing color identification on: {image_path}")
    
    # Load image
    img = mpimg.imread(image_path)
    if img.ndim == 2:  # Grayscale to RGB
        img = np.stack([img] * 3, axis=-1)
    elif img.ndim == 3 and img.shape[2] == 4:  # RGBA to RGB
        img = img[:, :, :3]
    
    # Handle different image value ranges
    if img.dtype == np.uint8:
        img_rgb = img[:, :, :3]
    else:
        img_rgb = (img[:, :, :3] * 255).astype(np.uint8)
    
    print(f"Image shape: {img_rgb.shape}")
    print(f"Image dtype: {img_rgb.dtype}")
    print(f"Value range: [{img_rgb.min()}, {img_rgb.max()}]")
    
    # Create color identifier
    identifier = ColorIdentifier(default_colors=5, min_color_distance=50)
    
    # Test different methods
    methods = ['logo_aggressive', 'logo', 'improved_kmeans', 'adaptive']
    
    for method in methods:
        print(f"\n{'='*50}")
        print(f"Testing method: {method}")
        print('='*50)
        
        try:
            # Identify colors
            colors = identifier.identify_colors(img_rgb, num_colors=5, method=method)
            
            print(f"Identified {len(colors)} colors:")
            for i, color in enumerate(colors):
                print(f"  Color {i+1}: RGB({color[0]:3d}, {color[1]:3d}, {color[2]:3d}) - "
                      f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}")
            
            # Check for color similarity (potential color casting issues)
            print("\nColor distance analysis:")
            for i in range(len(colors)):
                for j in range(i+1, len(colors)):
                    dist = np.linalg.norm(colors[i].astype(float) - colors[j].astype(float))
                    print(f"  Distance between color {i+1} and {j+1}: {dist:.2f}")
            
            # Analyze color distribution
            print("\nColor characteristics:")
            for i, color in enumerate(colors):
                brightness = np.mean(color)
                is_gray = np.std(color) < 10
                print(f"  Color {i+1}: brightness={brightness:.1f}, grayscale={is_gray}")
                
        except Exception as e:
            print(f"Error with method {method}: {e}")
    
    # Test auto-detection
    print(f"\n{'='*50}")
    print("Auto-detection results:")
    print('='*50)
    
    try:
        optimal_count = identifier.auto_detect_color_count(img_rgb)
        suggested_method = identifier.suggest_color_method(img_rgb)
        
        print(f"Auto-detected color count: {optimal_count}")
        print(f"Suggested method: {suggested_method}")
        
        # Run with auto-detected settings
        colors = identifier.identify_colors(img_rgb, num_colors=optimal_count, method=suggested_method)
        
        print(f"\nIdentified {len(colors)} colors with auto settings:")
        for i, color in enumerate(colors):
            print(f"  Color {i+1}: RGB({color[0]:3d}, {color[1]:3d}, {color[2]:3d}) - "
                  f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}")
            
    except Exception as e:
        print(f"Error in auto-detection: {e}")

if __name__ == "__main__":
    # Test with the Euphoria image if it exists
    test_image = "Euphoria.png"
    
    if os.path.exists(test_image):
        test_color_identification(test_image)
    else:
        print(f"Test image '{test_image}' not found.")
        print("Please provide an image file path as argument:")
        print(f"  python {sys.argv[0]} <image_path>")
        
        if len(sys.argv) > 1:
            test_color_identification(sys.argv[1])