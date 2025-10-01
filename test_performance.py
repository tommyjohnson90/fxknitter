#!/usr/bin/env python3
"""Performance test for the optimized knitting system"""

import time
import sys
import os
from svg_processor import SVGProcessor
import numpy as np

def test_performance():
    """Test the performance of various operations"""
    
    svg_file = "euphoria.svg" if os.path.exists("euphoria.svg") else "test_logo.svg"
    
    print("="*60)
    print(f"PERFORMANCE TEST - {svg_file}")
    print("="*60)
    
    processor = SVGProcessor()
    
    # Test 1: SVG Loading
    print("\\n1. Testing SVG loading...")
    start = time.time()
    success = processor.load_svg(svg_file)
    load_time = time.time() - start
    print(f"   ✓ Loaded in {load_time:.3f} seconds")
    
    if not success:
        print("   ✗ Failed to load SVG")
        return False
    
    # Test 2: Fast color extraction (no pixel frequency)
    print("\\n2. Testing fast color extraction...")
    start = time.time()
    colors_fast = processor.extract_colors(merge_similar=True, use_pixel_frequency=False)
    fast_time = time.time() - start
    print(f"   ✓ Found {len(colors_fast)} colors in {fast_time:.3f} seconds")
    
    # Test 3: Deep color extraction (with pixel frequency)
    print("\\n3. Testing deep color extraction...")
    start = time.time()
    colors_deep = processor.extract_colors(merge_similar=True, use_pixel_frequency=True)
    deep_time = time.time() - start
    print(f"   ✓ Found {len(colors_deep)} colors in {deep_time:.3f} seconds")
    print(f"   Speed improvement: {deep_time/fast_time:.1f}x faster without pixel frequency")
    
    # Test 4: SVG Rasterization
    print("\\n4. Testing SVG rasterization...")
    start = time.time()
    raster = processor.svg_to_raster(output_dpi=150)  # Lower DPI for speed test
    raster_time = time.time() - start
    print(f"   ✓ Rasterized to {raster.shape[1]}x{raster.shape[0]} in {raster_time:.3f} seconds")
    
    # Test 5: Vectorized color quantization
    print("\\n5. Testing vectorized color quantization...")
    allowed_colors = np.array([(0,0,0), (255,255,255), (255,0,0), (0,255,0), (0,0,255)])
    
    start = time.time()
    # Simulate the vectorized quantization from knit_ui.py
    pixels = raster.reshape(-1, 3).astype(np.float32)
    distances = np.linalg.norm(
        pixels[:, np.newaxis, :] - allowed_colors[np.newaxis, :, :], 
        axis=2
    )
    closest_indices = np.argmin(distances, axis=1)
    quantized_pixels = allowed_colors[closest_indices]
    quantized = quantized_pixels.reshape(raster.shape).astype(np.uint8)
    quant_time = time.time() - start
    
    total_pixels = raster.shape[0] * raster.shape[1]
    pixels_per_sec = total_pixels / quant_time
    print(f"   ✓ Quantized {total_pixels:,} pixels in {quant_time:.3f} seconds")
    print(f"   Performance: {pixels_per_sec:,.0f} pixels/second")
    
    # Performance Summary
    total_time = load_time + fast_time + raster_time + quant_time
    
    print("\\n" + "="*60)
    print("PERFORMANCE SUMMARY")
    print("="*60)
    print(f"SVG Loading:           {load_time:.3f}s")
    print(f"Fast Color Extraction: {fast_time:.3f}s")
    print(f"Deep Color Extraction: {deep_time:.3f}s")
    print(f"SVG Rasterization:     {raster_time:.3f}s")
    print(f"Color Quantization:    {quant_time:.3f}s")
    print(f"Total (fast path):     {total_time:.3f}s")
    print(f"Total (deep path):     {total_time - fast_time + deep_time:.3f}s")
    
    # Optimization recommendations
    print("\\n" + "="*60)
    print("OPTIMIZATION RECOMMENDATIONS")
    print("="*60)
    
    if deep_time > fast_time * 5:
        print("• Use fast color extraction by default")
        print("• Only use deep analysis for problematic images")
    
    if raster_time > 2.0:
        print("• Consider using lower DPI for previews")
        print("• Use high DPI only for final output")
    
    if total_time < 2.0:
        print("✓ Performance is excellent!")
    elif total_time < 5.0:
        print("✓ Performance is good")
    else:
        print("⚠ Performance could be improved")
    
    return True

if __name__ == "__main__":
    test_performance()