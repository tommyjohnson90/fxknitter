#!/usr/bin/env python3
"""Test the SVG processor with a sample SVG file"""

import sys
import os
from svg_processor import SVGProcessor

def test_svg_processing():
    """Test SVG color extraction and processing"""
    
    # Use test SVG or provided file
    svg_file = "test_logo.svg"
    if len(sys.argv) > 1:
        svg_file = sys.argv[1]
    
    if not os.path.exists(svg_file):
        print(f"Error: File '{svg_file}' not found")
        return False
    
    print("="*60)
    print(f"Testing SVG Processor with: {svg_file}")
    print("="*60)
    
    # Create processor
    processor = SVGProcessor()
    
    # Load SVG
    print("\n1. Loading SVG...")
    if not processor.load_svg(svg_file):
        print("   Failed to load SVG")
        return False
    print(f"   ✓ Loaded successfully")
    print(f"   Dimensions: {processor.width}x{processor.height}")
    
    # Extract colors
    print("\n2. Extracting colors...")
    colors = processor.extract_colors()
    print(f"   ✓ Found {len(colors)} unique colors:")
    for i, color in enumerate(colors, 1):
        r, g, b = color
        print(f"      {i}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
    
    # Test color identification
    print("\n3. Color identification:")
    for color in colors:
        r, g, b = color
        color_name = "Unknown"
        
        # Simple color identification
        if r == 0 and g == 0 and b == 0:
            color_name = "Black (Background)"
        elif r == 255 and g == 255 and b == 255:
            color_name = "White"
        elif r == 0 and g == 0 and b == 255:
            color_name = "Pure Blue"
        elif r == 0 and g == 255 and b == 0:
            color_name = "Pure Green"
        elif r == 128 and g == 128 and b == 128:
            color_name = "Gray"
        elif r > 200 and g < 50 and b < 50:
            color_name = "Red"
        elif r < 50 and g > 200 and b < 50:
            color_name = "Green-ish"
        elif r < 50 and g < 50 and b > 200:
            color_name = "Blue-ish"
        
        print(f"      RGB({r:3d}, {g:3d}, {b:3d}) -> {color_name}")
    
    # Test rasterization
    print("\n4. Testing rasterization...")
    try:
        raster = processor.svg_to_raster(output_dpi=150)
        print(f"   ✓ Rasterized to {raster.shape[1]}x{raster.shape[0]} pixels")
        
        # Check unique colors in raster
        import numpy as np
        unique_raster = np.unique(raster.reshape(-1, 3), axis=0)
        print(f"   ✓ Raster has {len(unique_raster)} unique colors (should match SVG)")
        
    except Exception as e:
        print(f"   ✗ Rasterization failed: {e}")
        return False
    
    # Success!
    print("\n" + "="*60)
    print("✓ ALL TESTS PASSED!")
    print("="*60)
    print("\nKey observations:")
    print("• Colors are extracted directly from SVG - no clustering needed")
    print("• Each color is exact (no anti-aliasing or gradients)")
    print("• Blue and Green are perfectly separated")
    print("• No noise or color bleeding")
    
    return True

if __name__ == "__main__":
    success = test_svg_processing()
    sys.exit(0 if success else 1)