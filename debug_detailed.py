#!/usr/bin/env python3
"""Debug detailed background filtering"""

from svg_processor import SVGProcessor
from lxml import etree

def debug_detailed():
    processor = SVGProcessor()
    if not processor.load_svg("euphoria.svg"):
        print("Failed to load SVG")
        return
    
    print(f"Canvas: {processor.width} x {processor.height}")
    
    # Parse SVG manually to see what happens
    root = etree.fromstring(processor.svg_content.encode('utf-8'))
    canvas_area = processor.width * processor.height
    
    dark_color = (5, 5, 3)  # The problematic background color
    
    # Check what elements we can find
    all_elements = list(root.iter())
    print(f"Found {len(all_elements)} total elements")
    
    # Look for specific elements
    for i, elem in enumerate(all_elements[:5]):
        print(f"Element {i}: tag={elem.tag}, fill={elem.get('fill')}")
        
        if elem.tag.endswith('path') and elem.get('fill'):
            fill = elem.get('fill')
            rgb = processor._parse_color(fill)
            print(f"  Parsed RGB: {rgb}")
            
            if rgb == dark_color:
                print("  *** This is the dark background color! ***")
                path_data = elem.get('d', '')
                print(f"  Path data (first 100): {path_data[:100]}...")
                
                # Test background detection
                is_bg = processor._is_background_element(elem, canvas_area)
                print(f"  Background detection result: {is_bg}")

if __name__ == "__main__":
    debug_detailed()