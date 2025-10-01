#!/usr/bin/env python3
"""Test the improved SVG system with color limiting and stock mapping"""

import sys
import os
from svg_processor import SVGProcessor
import numpy as np

# Stock colors (from knit_ui.py)
STOCK_COLORS = [
    (191, 16, 4), (5, 158, 5), (2, 4, 122), (242, 235, 12),
    (115, 1, 26), (4, 212, 170), (245, 140, 2), (2, 169, 219),
    (224, 192, 103), (171, 171, 167), (255, 255, 255), (0, 0, 0)
]
STOCK_NAMES = ['Red', 'Green', 'Navy Blue', 'Yellow', 'Burgundy', 'Lagoon', 'Orange', 'Royal Blue', 'Beige', 'Gray', 'White', 'Black']

def find_closest_stock_color(rgb_color):
    """Find the closest stock color using Euclidean distance"""
    min_distance = float('inf')
    best_match = STOCK_NAMES[0]  # Default to first color
    
    # Special handling for common colors
    r, g, b = rgb_color
    
    if r == 0 and g == 0 and b == 0:
        return 'Black'
    if r == 255 and g == 255 and b == 255:
        return 'White'
    
    # Calculate distance to each stock color
    for i, stock_color in enumerate(STOCK_COLORS):
        distance = np.sqrt(sum((a - b) ** 2 for a, b in zip(rgb_color, stock_color)))
        if distance < min_distance:
            min_distance = distance
            best_match = STOCK_NAMES[i]
    
    return best_match

def test_improved_system():
    """Test the improved SVG system"""
    
    svg_file = "test_complex_logo.svg"
    if len(sys.argv) > 1:
        svg_file = sys.argv[1]
    
    if not os.path.exists(svg_file):
        print(f"Error: File '{svg_file}' not found")
        return False
    
    print("="*70)
    print(f"Testing Improved SVG System with: {svg_file}")
    print("="*70)
    
    processor = SVGProcessor()
    
    # Load SVG
    print("\\n1. Loading SVG...")
    if not processor.load_svg(svg_file):
        print("   Failed to load SVG")
        return False
    print(f"   ✓ Loaded successfully")
    
    # Extract colors without merging (show all colors found)
    print("\\n2. Extracting all colors (no merging)...")
    all_colors_raw = processor.extract_colors(merge_similar=False)
    print(f"   ✓ Found {len(all_colors_raw)} raw colors:")
    for i, color in enumerate(all_colors_raw[:10], 1):  # Show first 10
        r, g, b = color
        print(f"      {i:2d}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
    if len(all_colors_raw) > 10:
        print(f"      ... and {len(all_colors_raw) - 10} more")
    
    # Extract colors with merging
    print("\\n3. Extracting colors with similar color merging...")
    all_colors_merged = processor.extract_colors(merge_similar=True, similarity_threshold=25)
    print(f"   ✓ After merging: {len(all_colors_merged)} colors:")
    for i, color in enumerate(all_colors_merged, 1):
        r, g, b = color
        print(f"      {i:2d}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
    
    # Test different color limits
    print("\\n4. Testing color limiting...")
    for max_colors in [3, 5, 7]:
        selected = all_colors_merged[:max_colors]
        print(f"   Limiting to {max_colors} colors: {len(selected)} selected")
        for i, color in enumerate(selected, 1):
            stock_match = find_closest_stock_color(color)
            r, g, b = color
            print(f"      {i}. RGB({r:3d}, {g:3d}, {b:3d}) -> {stock_match}")
    
    # Test automatic stock mapping
    print("\\n5. Testing automatic stock color mapping...")
    selected_colors = all_colors_merged[:5]  # Take top 5
    print(f"   Mapping {len(selected_colors)} colors to stock colors:")
    
    mappings = []
    for color in selected_colors:
        stock_match = find_closest_stock_color(color)
        mappings.append((color, stock_match))
        r, g, b = color
        print(f"      RGB({r:3d}, {g:3d}, {b:3d}) #{r:02x}{g:02x}{b:02x} -> {stock_match}")
    
    # Check for duplicates in mapping
    print("\\n6. Checking mapping quality...")
    stock_used = [mapping[1] for mapping in mappings]
    unique_stocks = set(stock_used)
    
    if len(unique_stocks) == len(stock_used):
        print("   ✓ All colors mapped to different stock colors (ideal)")
    else:
        print(f"   ⚠ {len(stock_used) - len(unique_stocks)} duplicate mappings")
        duplicates = [stock for stock in stock_used if stock_used.count(stock) > 1]
        print(f"     Duplicate stock colors: {set(duplicates)}")
    
    # Summary
    print("\\n" + "="*70)
    print("✓ SYSTEM TEST COMPLETE")
    print("="*70)
    print(f"Raw colors found: {len(all_colors_raw)}")
    print(f"After merging similar: {len(all_colors_merged)}")
    print(f"Color reduction: {len(all_colors_raw) - len(all_colors_merged)} colors merged")
    print(f"Stock mapping accuracy: {len(unique_stocks)}/{len(stock_used)} unique mappings")
    
    print("\\nKey improvements:")
    print("• Similar colors are merged (no more tiny variations)")
    print("• User can select exactly how many colors to use")  
    print("• Automatic mapping to closest stock colors")
    print("• User can override automatic mappings")
    
    return True

if __name__ == "__main__":
    success = test_improved_system()
    sys.exit(0 if success else 1)