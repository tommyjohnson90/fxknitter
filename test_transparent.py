#!/usr/bin/env python3
"""Test transparent background feature"""

from svg_processor import SVGProcessor
import numpy as np

def test_transparent():
    processor = SVGProcessor()
    if not processor.load_svg("euphoria.svg"):
        print("Failed to load SVG")
        return
    
    print("Testing transparent background feature...")
    
    # Extract colors with background filtering (makes backgrounds transparent)
    colors = processor.extract_colors(merge_similar=True, ignore_background=True, use_pixel_frequency=False)
    print(f"Found {len(colors)} non-background colors:")
    for i, color in enumerate(colors[:5], 1):
        r, g, b = color
        print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d}) = #{r:02x}{g:02x}{b:02x}")
    
    # Test rasterization - should have transparent areas
    print("\nTesting rasterization with transparency...")
    raster = processor.svg_to_raster(output_dpi=150)
    print(f"Raster dimensions: {raster.shape}")
    
    # Check for transparent color (254, 254, 254)
    transparent_color = (254, 254, 254)
    transparent_pixels = np.all(raster == transparent_color, axis=2)
    transparent_count = np.sum(transparent_pixels)
    total_pixels = raster.shape[0] * raster.shape[1]
    
    print(f"Transparent pixels: {transparent_count:,} / {total_pixels:,} ({transparent_count/total_pixels*100:.1f}%)")
    
    # Show unique colors in raster
    unique_colors = np.unique(raster.reshape(-1, 3), axis=0)
    print(f"\nUnique colors in raster: {len(unique_colors)}")
    
    # Check if transparent color is present
    has_transparent = np.any(np.all(unique_colors == transparent_color, axis=1))
    print(f"Contains transparent color: {has_transparent}")
    
    for i, color in enumerate(unique_colors[:10]):
        r, g, b = color
        if (r, g, b) == transparent_color:
            print(f"  {i+1}. RGB({r:3d}, {g:3d}, {b:3d}) = TRANSPARENT")
        else:
            print(f"  {i+1}. RGB({r:3d}, {g:3d}, {b:3d})")
            
    # Look specifically for the transparent color
    if has_transparent:
        transparent_idx = np.where(np.all(unique_colors == transparent_color, axis=1))[0][0]
        print(f"Transparent color found at index {transparent_idx}")
    else:
        print("Transparent color not found in unique colors!")
        
    # Show last few colors too (transparent might be at the end)
    print("Last few colors:")
    for i, color in enumerate(unique_colors[-5:], len(unique_colors)-4):
        r, g, b = color
        if (r, g, b) == transparent_color:
            print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d}) = TRANSPARENT")
        else:
            print(f"  {i}. RGB({r:3d}, {g:3d}, {b:3d})")

if __name__ == "__main__":
    test_transparent()