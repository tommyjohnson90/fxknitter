#!/usr/bin/env python3
"""Simple test of first path element"""

# The actual path data from the first element
path_data = """M616.000000,679.000000 
	C410.666718,679.000000 205.833450,679.000000 1.000137,679.000000 
	C1.000092,453.000122 1.000092,227.000259 1.000046,1.000289 
	C318.999786,1.000193 636.999573,1.000193 954.999512,1.000096 
	C954.999634,226.999710 954.999634,452.999420 954.999817,678.999573 
	C842.166687,679.000000 729.333313,679.000000 616.000000,679.000000"""

canvas_width = 954.0
canvas_height = 678.0

import re
numbers = re.findall(r'[\d.]+', path_data)
print(f"Found {len(numbers)} numbers in path data")

if len(numbers) >= 4:
    coords = [float(n) for n in numbers]
    x_coords = coords[::2]
    y_coords = coords[1::2]
    
    print(f"X coordinates: min={min(x_coords)}, max={max(x_coords)}")
    print(f"Y coordinates: min={min(y_coords)}, max={max(y_coords)}")
    
    # Check spans
    width_span = (max(x_coords) - min(x_coords)) / canvas_width
    height_span = (max(y_coords) - min(y_coords)) / canvas_height
    
    print(f"Width span: {width_span:.3f} ({width_span*100:.1f}%)")
    print(f"Height span: {height_span:.3f} ({height_span*100:.1f}%)")
    
    # Check edge proximity
    edge_tolerance = 0.05
    near_left = min(x_coords) <= canvas_width * edge_tolerance
    near_right = max(x_coords) >= canvas_width * (1 - edge_tolerance) 
    near_top = min(y_coords) <= canvas_height * edge_tolerance
    near_bottom = max(y_coords) >= canvas_height * (1 - edge_tolerance)
    
    print(f"Near edges - Left: {near_left}, Right: {near_right}, Top: {near_top}, Bottom: {near_bottom}")
    
    is_background = (width_span > 0.8 and height_span > 0.8) or (near_left and near_right and near_top and near_bottom)
    print(f"Should be detected as background: {is_background}")