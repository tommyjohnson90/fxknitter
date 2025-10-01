#!/usr/bin/env python3
"""
Test script with OLD stitch spacing for comparison
"""
import pygame
import numpy as np

# Constants from knit_ui.py
STITCH_SIZE_INCH = 0.1
OUTPUT_DPI = 300
STITCH_PX = int(OUTPUT_DPI * STITCH_SIZE_INCH)  # ~30px
STOCK_COLORS = [
    (191, 16, 4), (5, 158, 5), (2, 4, 122), (242, 235, 12),
    (115, 1, 26), (4, 212, 170), (245, 140, 2), (2, 169, 219),
    (224, 192, 103), (171, 171, 167), (255, 255, 255), (0, 0, 0)
]

def draw_knit_stitch_old(surface, col, row, color):
    """
    Draw a realistic knit stitch with OLD spacing (for comparison)
    """
    # Calculate position with slight row offset for realistic knit pattern
    x_base = col * STITCH_PX
    y_base = row * STITCH_PX
    
    # Add slight horizontal offset for alternating rows to create realistic knit pattern
    row_offset = (STITCH_PX // 6) if row % 2 == 1 else 0
    x_center = x_base + STITCH_PX // 2 + row_offset
    y_center = y_base + STITCH_PX // 2
    
    # OLD stitch dimensions - smaller with gaps
    stitch_width = int(STITCH_PX * 0.8)  # OLD: 80% width
    stitch_height = int(STITCH_PX * 0.6)  # OLD: 60% height
    
    # Create color variations for 3D effect
    mean_brightness = np.mean(color)
    
    # Base stitch color
    base_color = color
    
    # Highlight color (lighter)
    if mean_brightness < 200:
        highlight_color = tuple(min(255, int(c * 1.4)) for c in color)
    else:
        highlight_color = tuple(max(200, int(c * 0.9)) for c in color)
    
    # Shadow color (darker) 
    shadow_color = tuple(max(0, int(c * 0.6)) for c in color)
    
    # Mid-tone color
    midtone_color = tuple(max(0, int(c * 0.8)) for c in color)
    
    # Draw the main stitch body as an oval with multiple layers for depth
    
    # 1. Draw shadow (bottom layer) - slightly offset
    shadow_rect = pygame.Rect(
        x_center - stitch_width//2 + 1, 
        y_center - stitch_height//2 + 1, 
        stitch_width, 
        stitch_height
    )
    pygame.draw.ellipse(surface, shadow_color, shadow_rect)
    
    # 2. Draw main body
    main_rect = pygame.Rect(
        x_center - stitch_width//2, 
        y_center - stitch_height//2, 
        stitch_width, 
        stitch_height
    )
    pygame.draw.ellipse(surface, base_color, main_rect)
    
    # 3. Draw inner loop (creates the characteristic knit stitch hole)
    inner_width = stitch_width // 3
    inner_height = stitch_height // 3
    inner_rect = pygame.Rect(
        x_center - inner_width//2,
        y_center - inner_height//2,
        inner_width,
        inner_height
    )
    pygame.draw.ellipse(surface, shadow_color, inner_rect)
    
    # 4. Draw highlight on top part of stitch
    highlight_width = stitch_width // 2
    highlight_height = stitch_height // 4
    highlight_rect = pygame.Rect(
        x_center - highlight_width//2,
        y_center - stitch_height//2,
        highlight_width,
        highlight_height
    )
    pygame.draw.ellipse(surface, highlight_color, highlight_rect)
    
    # 5. OLD connecting threads
    thread_color = midtone_color
    thread_thickness = max(1, STITCH_PX // 15)
    
    # OLD horizontal connections
    if col > 0:  # Connect to left stitch
        start_x = x_center - stitch_width//2
        end_x = x_center - STITCH_PX//2
        thread_y = y_center
        pygame.draw.line(surface, thread_color, (start_x, thread_y), (end_x, thread_y), thread_thickness)
    
    # OLD vertical interlocking
    if row > 0:  # Connect to stitch above
        thread_start_y = y_center - stitch_height//2
        thread_end_y = y_center - STITCH_PX//3
        pygame.draw.line(surface, thread_color, (x_center, thread_start_y), (x_center, thread_end_y), thread_thickness)

def test_old_stitch_spacing():
    """Test the OLD stitch spacing for comparison"""
    pygame.init()
    
    # Create a small test grid (10x8 stitches)
    grid_width = 10
    grid_height = 8
    
    width_px = grid_width * STITCH_PX
    height_px = grid_height * STITCH_PX
    
    surface = pygame.Surface((width_px, height_px), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))  # Transparent background
    
    print(f"Creating OLD spacing test pattern: {grid_width}x{grid_height} stitches")
    print(f"Stitch size: {STITCH_PX}px ({STITCH_SIZE_INCH}\" at {OUTPUT_DPI} DPI)")
    print(f"Output size: {width_px}x{height_px} pixels")
    
    # Create a simple pattern with different colors
    colors = [STOCK_COLORS[0], STOCK_COLORS[1], STOCK_COLORS[2]]  # Red, Green, Blue
    
    for row in range(grid_height):
        for col in range(grid_width):
            # Create a simple pattern
            if (row + col) % 3 == 0:
                color = colors[0]  # Red
            elif (row + col) % 3 == 1:
                color = colors[1]  # Green
            else:
                color = colors[2]  # Blue
            
            draw_knit_stitch_old(surface, col, row, color)
    
    # Save the test image
    output_path = "test_stitch_spacing_old.png"
    pygame.image.save(surface, output_path)
    pygame.quit()
    
    print(f"OLD spacing test pattern saved to: {output_path}")
    print("Compare this with test_stitch_spacing_improved.png to see the difference!")

if __name__ == "__main__":
    test_old_stitch_spacing()
