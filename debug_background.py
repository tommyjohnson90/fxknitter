#!/usr/bin/env python3
"""Debug background detection"""

from svg_processor import SVGProcessor

def debug_background():
    processor = SVGProcessor()
    if not processor.load_svg("euphoria.svg"):
        print("Failed to load SVG")
        return
    
    print(f"Canvas dimensions: {processor.width} x {processor.height}")
    
    # Parse SVG and check first element
    from lxml import etree
    root = etree.fromstring(processor.svg_content.encode('utf-8'))
    
    path_count = 0
    for elem in root.iter():
        if elem.tag == 'path' and elem.get('fill'):
            fill = elem.get('fill')
            path_data = elem.get('d', '')
            
            print(f"\nPath {path_count}:")
            print(f"Fill: {fill}")
            print(f"Path data (first 200 chars): {path_data[:200]}...")
            
            # Test background detection
            canvas_area = processor.width * processor.height
            try:
                is_bg = processor._is_background_element(elem, canvas_area)
                print(f"Is background: {is_bg}")
            except Exception as e:
                print(f"Error in background detection: {e}")
            
            path_count += 1
            if path_count >= 3:  # Only check first few elements
                break

if __name__ == "__main__":
    debug_background()