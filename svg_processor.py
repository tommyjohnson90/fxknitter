#!/usr/bin/env python3
"""
SVG Processor Module
Handles SVG file parsing, color extraction, and rasterization for the knit texture generator.
"""

import numpy as np
import re
from lxml import etree
from cairosvg import svg2png
from io import BytesIO
from PIL import Image
from collections import OrderedDict
import svgpathtools
from typing import List, Tuple, Dict, Optional


class SVGProcessor:
    """Process SVG files to extract colors and convert to raster images"""
    
    def __init__(self):
        self.colors = OrderedDict()
        self.svg_content = None
        self.width = None
        self.height = None
        
    def load_svg(self, filepath: str) -> bool:
        """Load and parse an SVG file"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                self.svg_content = f.read()
            
            # Parse SVG to get dimensions
            root = etree.fromstring(self.svg_content.encode('utf-8'))
            
            # Get viewBox or width/height
            viewbox = root.get('viewBox')
            if viewbox:
                _, _, w, h = viewbox.split()
                self.width = float(w)
                self.height = float(h)
            else:
                self.width = self._parse_dimension(root.get('width', '100'))
                self.height = self._parse_dimension(root.get('height', '100'))
            
            return True
        except Exception as e:
            print(f"Error loading SVG: {e}")
            return False
    
    def _parse_dimension(self, dim_str: str) -> float:
        """Parse SVG dimension string to float"""
        if not dim_str:
            return 100.0
        # Remove units (px, pt, etc)
        dim_str = re.sub(r'[a-zA-Z]+', '', dim_str)
        try:
            return float(dim_str)
        except:
            return 100.0
    
    def extract_colors(self, merge_similar=True, similarity_threshold=30, use_pixel_frequency=True, ignore_background=True) -> List[Tuple[int, int, int]]:
        """Extract all unique colors from SVG, optionally merging similar ones"""
        if not self.svg_content:
            return []
        
        self.colors.clear()
        
        # Parse SVG
        root = etree.fromstring(self.svg_content.encode('utf-8'))
        
        # Get canvas dimensions for background detection
        canvas_area = self.width * self.height if self.width and self.height else None
        
        # Find all elements with fill or stroke
        for elem in root.iter():
            # Make background elements transparent if requested
            if ignore_background and self._is_background_element(elem, canvas_area):
                # Set background elements to transparent instead of skipping them
                if elem.get('fill'):
                    elem.set('fill', 'transparent')
                if elem.get('stroke'):
                    elem.set('stroke', 'transparent')
                continue
                
            # Check fill attribute
            fill = elem.get('fill')
            if fill and fill != 'none' and fill != 'transparent':
                rgb = self._parse_color(fill)
                if rgb:
                    self.colors[rgb] = self.colors.get(rgb, 0) + 1
            
            # Check stroke attribute
            stroke = elem.get('stroke')
            if stroke and stroke != 'none' and stroke != 'transparent':
                rgb = self._parse_color(stroke)
                if rgb:
                    self.colors[rgb] = self.colors.get(rgb, 0) + 1
            
            # Check style attribute
            style = elem.get('style')
            if style:
                # Extract fill from style
                fill_match = re.search(r'fill:\s*([^;]+)', style)
                if fill_match:
                    fill = fill_match.group(1).strip()
                    if fill != 'none' and fill != 'transparent':
                        rgb = self._parse_color(fill)
                        if rgb:
                            self.colors[rgb] = self.colors.get(rgb, 0) + 1
                
                # Extract stroke from style
                stroke_match = re.search(r'stroke:\s*([^;]+)', style)
                if stroke_match:
                    stroke = stroke_match.group(1).strip()
                    if stroke != 'none' and stroke != 'transparent':
                        rgb = self._parse_color(stroke)
                        if rgb:
                            self.colors[rgb] = self.colors.get(rgb, 0) + 1
        
        # If requested, get actual pixel frequencies by rasterizing
        if use_pixel_frequency:
            try:
                # Rasterize SVG at medium resolution to count actual pixel frequencies
                raster = self.svg_to_raster(output_dpi=150)
                pixel_frequencies = self._count_pixel_frequencies(raster)
                
                # Update color frequencies with pixel counts, but only for colors we already extracted
                # This prevents background colors from being re-added via pixel analysis
                for color, pixel_count in pixel_frequencies.items():
                    if color in self.colors:
                        self.colors[color] = max(self.colors[color], pixel_count)  # Use higher count
                    elif not ignore_background:
                        # Only add new colors from pixels if we're not ignoring backgrounds
                        self.colors[color] = pixel_count
            except Exception as e:
                print(f"Warning: Could not count pixel frequencies: {e}")
        
        # Sort colors by frequency (most common first)
        sorted_colors = sorted(self.colors.items(), key=lambda x: x[1], reverse=True)
        
        # Get raw colors
        raw_colors = [color for color, count in sorted_colors]
        
        # Merge similar colors if requested
        if merge_similar and len(raw_colors) > 1:
            merged_colors = self._merge_similar_colors(raw_colors, similarity_threshold)
            return merged_colors
        
        return raw_colors
    
    def _count_pixel_frequencies(self, image: np.ndarray) -> Dict[Tuple[int, int, int], int]:
        """Count actual pixel frequencies in rasterized image"""
        # Handle both RGB and RGBA images
        if image.shape[2] == 4:  # RGBA
            # Only count non-transparent pixels and use RGB values
            alpha = image[:, :, 3]
            visible_mask = alpha > 0
            rgb_image = image[:, :, :3]
            visible_pixels = rgb_image[visible_mask]
            
            if len(visible_pixels) == 0:
                return {}
                
            # Count unique pixels
            unique_pixels, counts = np.unique(visible_pixels, axis=0, return_counts=True)
        else:  # RGB
            # Reshape image to list of pixels
            pixels = image.reshape(-1, 3)
            
            # Count unique pixels
            unique_pixels, counts = np.unique(pixels, axis=0, return_counts=True)
        
        # Convert to dictionary
        frequency_dict = {}
        for pixel, count in zip(unique_pixels, counts):
            frequency_dict[tuple(pixel)] = int(count)
        
        return frequency_dict
    
    def _merge_similar_colors(self, colors: List[Tuple[int, int, int]], threshold: int = 30) -> List[Tuple[int, int, int]]:
        """Merge colors that are very similar (for SVGs with slight variations)"""
        if len(colors) <= 1:
            return colors
        
        merged = []
        used = set()
        
        for i, color in enumerate(colors):
            if i in used:
                continue
                
            # Start a group with this color
            group = [color]
            used.add(i)
            
            # Find similar colors to merge
            for j, other_color in enumerate(colors):
                if j in used or j <= i:
                    continue
                    
                # Calculate color distance
                distance = np.sqrt(sum((a - b) ** 2 for a, b in zip(color, other_color)))
                
                if distance < threshold:
                    group.append(other_color)
                    used.add(j)
            
            # Use the most frequent color from the group as representative
            # (Since colors are already sorted by frequency, first is most frequent)
            merged.append(group[0])
        
        return merged
    
    def _is_background_element(self, element, canvas_area: Optional[float]) -> bool:
        """Detect if an element is likely a background element (covers most of the canvas)"""
        if not canvas_area or not element.tag.endswith('path'):
            return False
            
        # Get the path data
        path_data = element.get('d')
        if not path_data:
            return False
            
        try:
            # Extract numbers from path data - limit to first 50 for performance
            import re
            numbers = re.findall(r'[\d.]+', path_data)
            
            if len(numbers) >= 4:
                # Limit to first 50 numbers for performance (25 coordinate pairs)
                coords = [float(n) for n in numbers[:50]]
                x_coords = coords[::2]
                y_coords = coords[1::2]
                
                if len(x_coords) >= 2 and len(y_coords) >= 2:
                    # Check if coordinates span most of the canvas
                    min_x = min(x_coords)
                    max_x = max(x_coords)
                    min_y = min(y_coords)
                    max_y = max(y_coords)
                    
                    canvas_width = self.width
                    canvas_height = self.height
                    
                    # Consider it background if it spans > 90% of canvas in both dimensions
                    width_span = (max_x - min_x) / canvas_width if canvas_width > 0 else 0
                    height_span = (max_y - min_y) / canvas_height if canvas_height > 0 else 0
                    
                    if width_span > 0.9 and height_span > 0.9:
                        return True
                        
                    # Also check for paths that start/end near canvas edges 
                    # (within 2% tolerance for edge detection)
                    edge_tolerance = 0.02
                    near_left = min_x <= canvas_width * edge_tolerance
                    near_right = max_x >= canvas_width * (1 - edge_tolerance) 
                    near_top = min_y <= canvas_height * edge_tolerance
                    near_bottom = max_y >= canvas_height * (1 - edge_tolerance)
                    
                    # If it touches all four edges, it's likely background
                    if near_left and near_right and near_top and near_bottom:
                        return True
                    
        except (ValueError, ZeroDivisionError):
            pass
            
        return False
    
    def _parse_color(self, color_str: str) -> Optional[Tuple[int, int, int]]:
        """Parse color string to RGB tuple"""
        color_str = color_str.strip()
        
        # Hex color #RRGGBB or #RGB
        if color_str.startswith('#'):
            hex_str = color_str[1:]
            if len(hex_str) == 3:
                # Expand #RGB to #RRGGBB
                hex_str = ''.join([c*2 for c in hex_str])
            if len(hex_str) == 6:
                try:
                    r = int(hex_str[0:2], 16)
                    g = int(hex_str[2:4], 16)
                    b = int(hex_str[4:6], 16)
                    return (r, g, b)
                except:
                    pass
        
        # rgb(r, g, b) format
        rgb_match = re.match(r'rgb\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', color_str)
        if rgb_match:
            r = int(rgb_match.group(1))
            g = int(rgb_match.group(2))
            b = int(rgb_match.group(3))
            return (r, g, b)
        
        # Named colors
        named_colors = {
            'black': (0, 0, 0),
            'white': (255, 255, 255),
            'red': (255, 0, 0),
            'green': (0, 128, 0),
            'blue': (0, 0, 255),
            'yellow': (255, 255, 0),
            'cyan': (0, 255, 255),
            'magenta': (255, 0, 255),
            'silver': (192, 192, 192),
            'gray': (128, 128, 128),
            'grey': (128, 128, 128),
            'maroon': (128, 0, 0),
            'olive': (128, 128, 0),
            'lime': (0, 255, 0),
            'aqua': (0, 255, 255),
            'teal': (0, 128, 128),
            'navy': (0, 0, 128),
            'fuchsia': (255, 0, 255),
            'purple': (128, 0, 128),
            'orange': (255, 165, 0),
        }
        
        color_lower = color_str.lower()
        if color_lower in named_colors:
            return named_colors[color_lower]
        
        return None
    
    def svg_to_raster(self, output_dpi: int = 300, 
                     width_pixels: Optional[int] = None,
                     height_pixels: Optional[int] = None) -> np.ndarray:
        """
        Convert SVG to raster image with no anti-aliasing
        Returns RGB numpy array
        """
        if not self.svg_content:
            raise ValueError("No SVG loaded")
        
        # Calculate output dimensions
        if width_pixels is None and height_pixels is None:
            # Use DPI to calculate size
            width_pixels = int(self.width * output_dpi / 72)  # 72 points per inch
            height_pixels = int(self.height * output_dpi / 72)
        elif width_pixels is None:
            # Calculate width from height maintaining aspect ratio
            width_pixels = int(height_pixels * (self.width / self.height))
        elif height_pixels is None:
            # Calculate height from width maintaining aspect ratio
            height_pixels = int(width_pixels * (self.height / self.width))
        
        # Convert SVG to PNG bytes with CairoSVG - preserve transparency
        png_bytes = svg2png(
            bytestring=self.svg_content.encode('utf-8'),
            output_width=width_pixels,
            output_height=height_pixels,
            dpi=output_dpi,
            background_color=None  # Transparent background
        )
        
        # Load as PIL Image
        img = Image.open(BytesIO(png_bytes))
        
        # Handle transparency properly - return RGBA to preserve alpha channel
        if img.mode == 'RGBA':
            # Keep RGBA to preserve transparency
            return np.array(img)
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Convert to numpy array
        img_array = np.array(img)
        
        # Quantize to extracted colors to remove anti-aliasing
        if self.colors:
            img_array = self.quantize_to_colors(img_array, list(self.colors.keys()))
        
        return img_array
    
    def quantize_to_colors(self, image: np.ndarray, colors: List[Tuple[int, int, int]]) -> np.ndarray:
        """
        Quantize image to use only the specified colors
        This removes anti-aliasing by forcing each pixel to the nearest color
        """
        h, w = image.shape[:2]
        quantized = np.zeros_like(image)
        
        # Convert colors list to numpy array for faster computation
        color_array = np.array(colors, dtype=np.float32)
        
        # Process each pixel (can be optimized with vectorization)
        for y in range(h):
            for x in range(w):
                pixel = image[y, x].astype(np.float32)
                
                # Find nearest color
                distances = np.sum((color_array - pixel) ** 2, axis=1)
                nearest_idx = np.argmin(distances)
                quantized[y, x] = colors[nearest_idx]
        
        return quantized
    
    def get_color_histogram(self) -> Dict[Tuple[int, int, int], int]:
        """Get histogram of colors and their frequencies"""
        return dict(self.colors)
    
    def simplify_svg(self, target_colors: List[Tuple[int, int, int]] = None, max_colors: int = 8) -> str:
        """
        Simplify SVG by reducing colors to specific target colors or most common ones
        Returns modified SVG content
        """
        if not self.svg_content:
            return self.svg_content
        
        # Use provided target colors or get top colors
        if target_colors:
            top_colors = target_colors
        else:
            if not self.colors:
                return self.svg_content
            top_colors = list(self.colors.keys())[:max_colors]
        
        # Create color mapping (map each color to nearest top color)
        color_map = {}
        for color in self.colors.keys():
            if color in top_colors:
                color_map[color] = color
            else:
                # Find nearest top color
                min_dist = float('inf')
                nearest = top_colors[0]
                for top_color in top_colors:
                    dist = sum((a-b)**2 for a, b in zip(color, top_color))
                    if dist < min_dist:
                        min_dist = dist
                        nearest = top_color
                color_map[color] = nearest
        
        # Parse and modify SVG
        root = etree.fromstring(self.svg_content.encode('utf-8'))
        
        for elem in root.iter():
            # Update fill
            fill = elem.get('fill')
            if fill:
                rgb = self._parse_color(fill)
                if rgb and rgb in color_map:
                    new_color = color_map[rgb]
                    elem.set('fill', f'#{new_color[0]:02x}{new_color[1]:02x}{new_color[2]:02x}')
            
            # Update stroke
            stroke = elem.get('stroke')
            if stroke:
                rgb = self._parse_color(stroke)
                if rgb and rgb in color_map:
                    new_color = color_map[rgb]
                    elem.set('stroke', f'#{new_color[0]:02x}{new_color[1]:02x}{new_color[2]:02x}')
            
            # Update style
            style = elem.get('style')
            if style:
                new_style = style
                
                # Update fill in style
                fill_match = re.search(r'fill:\s*([^;]+)', style)
                if fill_match:
                    fill = fill_match.group(1).strip()
                    rgb = self._parse_color(fill)
                    if rgb and rgb in color_map:
                        new_color = color_map[rgb]
                        new_style = re.sub(
                            r'fill:\s*[^;]+',
                            f'fill:#{new_color[0]:02x}{new_color[1]:02x}{new_color[2]:02x}',
                            new_style
                        )
                
                # Update stroke in style
                stroke_match = re.search(r'stroke:\s*([^;]+)', style)
                if stroke_match:
                    stroke = stroke_match.group(1).strip()
                    rgb = self._parse_color(stroke)
                    if rgb and rgb in color_map:
                        new_color = color_map[rgb]
                        new_style = re.sub(
                            r'stroke:\s*[^;]+',
                            f'stroke:#{new_color[0]:02x}{new_color[1]:02x}{new_color[2]:02x}',
                            new_style
                        )
                
                elem.set('style', new_style)
        
        # Convert back to string
        return etree.tostring(root, encoding='unicode', pretty_print=True)


# Test function
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python svg_processor.py <svg_file>")
        sys.exit(1)
    
    processor = SVGProcessor()
    if processor.load_svg(sys.argv[1]):
        colors = processor.extract_colors()
        print(f"Extracted {len(colors)} colors from SVG:")
        for i, color in enumerate(colors, 1):
            print(f"  {i}. RGB{color} = #{color[0]:02x}{color[1]:02x}{color[2]:02x}")
        
        # Test rasterization
        raster = processor.svg_to_raster(output_dpi=150)
        print(f"Rasterized to {raster.shape[1]}x{raster.shape[0]} pixels")