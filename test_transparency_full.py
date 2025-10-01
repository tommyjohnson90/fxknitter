#!/usr/bin/env python3
"""Test full transparency pipeline"""

from svg_processor import SVGProcessor
import numpy as np

def test_transparency_full():
    processor = SVGProcessor()
    if not processor.load_svg("euphoria.svg"):
        print("Failed to load SVG")
        return
    
    print("Testing full transparency pipeline...")
    
    # Extract colors with background elements made transparent
    colors = processor.extract_colors(merge_similar=True, ignore_background=True, use_pixel_frequency=False)
    print(f"Found {len(colors)} non-background colors")
    
    # Test rasterization - should return RGBA with transparency
    print("\nTesting RGBA rasterization...")
    raster = processor.svg_to_raster(output_dpi=150)
    print(f"Raster shape: {raster.shape}")
    print(f"Raster dtype: {raster.dtype}")
    
    if raster.shape[2] == 4:  # RGBA
        alpha_channel = raster[:, :, 3]
        transparent_pixels = np.sum(alpha_channel == 0)
        semi_transparent = np.sum((alpha_channel > 0) & (alpha_channel < 255))
        opaque_pixels = np.sum(alpha_channel == 255)
        total_pixels = raster.shape[0] * raster.shape[1]
        
        print(f"Transparent pixels (alpha=0): {transparent_pixels:,} ({transparent_pixels/total_pixels*100:.1f}%)")
        print(f"Semi-transparent pixels: {semi_transparent:,} ({semi_transparent/total_pixels*100:.1f}%)")
        print(f"Opaque pixels (alpha=255): {opaque_pixels:,} ({opaque_pixels/total_pixels*100:.1f}%)")
        
        if transparent_pixels > 0:
            print("✓ Transparency is working!")
        else:
            print("✗ No transparent pixels found")
    else:
        print(f"✗ Expected RGBA, got shape {raster.shape}")

if __name__ == "__main__":
    test_transparency_full()