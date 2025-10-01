#!/usr/bin/env python3
"""Test background filtering specifically"""

from svg_processor import SVGProcessor

def test_background_filtering():
    processor = SVGProcessor()
    if not processor.load_svg("euphoria.svg"):
        print("Failed to load SVG")
        return
    
    print("Testing background filtering...")
    
    # Extract colors WITH background filtering, NO pixel frequency
    colors_filtered = processor.extract_colors(merge_similar=False, ignore_background=True, use_pixel_frequency=False)
    print(f"With background filtering (no pixel freq): {len(colors_filtered)} colors")
    print("First few colors:")
    for i, color in enumerate(colors_filtered[:5], 1):
        r, g, b = color
        print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
    
    # Extract colors WITH background filtering, WITH pixel frequency
    colors_filtered_px = processor.extract_colors(merge_similar=False, ignore_background=True, use_pixel_frequency=True)
    print(f"\nWith background filtering (with pixel freq): {len(colors_filtered_px)} colors")
    print("First few colors:")
    for i, color in enumerate(colors_filtered_px[:5], 1):
        r, g, b = color
        print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
        
    # Extract colors WITHOUT background filtering
    colors_unfiltered = processor.extract_colors(merge_similar=False, ignore_background=False, use_pixel_frequency=False)
    print(f"\nWithout background filtering: {len(colors_unfiltered)} colors")
    print("First few colors:")
    for i, color in enumerate(colors_unfiltered[:5], 1):
        r, g, b = color
        print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")

if __name__ == "__main__":
    test_background_filtering()