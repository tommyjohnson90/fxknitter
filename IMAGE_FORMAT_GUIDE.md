# Image Format Guide for Knit Texture Generator

## Best Image Formats (Ranked by Quality)

### 1. **SVG (Scalable Vector Graphics) - BEST**
- **Pros**: Perfect color separation, no anti-aliasing issues, infinite scalability
- **Cons**: Requires conversion to raster format
- **Recommendation**: Convert SVG to PNG with specific settings before processing

### 2. **Indexed PNG (PNG-8) - EXCELLENT**
- **Pros**: Limited color palette (256 colors max), no gradients, clean edges
- **Cons**: May lose some detail in complex images
- **How to create**: Use image editor to reduce colors before saving

### 3. **BMP with Reduced Colors - VERY GOOD**  
- **Pros**: Uncompressed, exact pixel data, no artifacts
- **Cons**: Large file size
- **Recommendation**: Use 16-color or 256-color BMP

### 4. **Standard PNG (PNG-24) - GOOD WITH PRE-PROCESSING**
- **Pros**: Lossless compression, transparency support
- **Cons**: Anti-aliasing creates thousands of intermediate colors
- **Solution**: The app now includes aggressive pre-processing to clean these images

### 5. **JPEG - NOT RECOMMENDED**
- **Pros**: Small file size
- **Cons**: Lossy compression creates artifacts, color bleeding, poor for logos
- **Never use for**: Logos, text, or graphics with sharp edges

## Pre-Processing Tips for Better Results

### For Existing PNG Files:
1. **Reduce Anti-Aliasing Before Upload**:
   - Use image editor (GIMP, Photoshop, Paint.NET)
   - Apply "Posterize" effect (4-8 levels)
   - Or use "Indexed Color" mode

2. **Sharpen Edges**:
   - Set Sharpening slider to 3.0-4.0 in the app
   - This helps separate color boundaries

3. **Use Logo Method**:
   - Select "logo" or "logo_aggressive" in Detection Method
   - These are optimized for graphics with distinct colors

### Creating Optimal Source Images:

#### From Adobe Illustrator/Inkscape:
```
1. Export as PNG
2. Settings:
   - Anti-aliasing: OFF or "Art Optimized"
   - Color Mode: Indexed (256 colors)
   - Resolution: 300 DPI
```

#### From Photoshop/GIMP:
```
1. Image → Mode → Indexed Color
2. Settings:
   - Maximum colors: 8-16
   - Dithering: None
   - Forced colors: Black and White
3. Export as PNG-8
```

## Automatic Pre-Processing in App

The app now includes automatic pre-processing that:
1. **Bilateral Filtering**: Preserves edges while smoothing gradients
2. **Posterization**: Reduces color variations to distinct levels
3. **Aggressive Quantization**: Forces colors into distinct groups
4. **Noise Reduction**: Removes salt-and-pepper artifacts

## Recommended Workflow

### For New Designs:
1. Create design in vector software (Illustrator, Inkscape)
2. Export as SVG (keep for future)
3. Convert to Indexed PNG-8 for processing
4. Use "logo" detection method
5. Set 4-6 colors maximum

### For Existing Logos:
1. If possible, obtain vector version (SVG, AI, EPS)
2. Otherwise, use the pre-processing features:
   - Upload PNG
   - Set sharpening to 3.0+
   - Use "logo_aggressive" method
   - Adjust color count (usually 4-6 for logos)

## Color Settings Guide

| Image Type | Recommended Colors | Detection Method | Sharpening |
|------------|-------------------|------------------|------------|
| Simple Logo | 3-5 | logo | 2.0-3.0 |
| Complex Logo | 5-8 | logo_aggressive | 3.0-4.0 |
| Photo/Natural | 8-12 | adaptive | 1.0-2.0 |
| Text/Typography | 2-4 | improved_kmeans | 3.0-5.0 |

## Troubleshooting

### Problem: Colors bleeding together
**Solution**: Increase sharpening, use "logo_aggressive" method, reduce color count

### Problem: Missing colors (e.g., blue and green merged)
**Solution**: Increase color count by 1-2, ensure source image has good color separation

### Problem: Noisy/speckled output
**Solution**: The app now includes automatic noise reduction. If still noisy, try reducing colors

### Problem: Wrong colors detected
**Solution**: Check "Auto-Detect" button first, then manually adjust if needed

## Technical Details

The algorithm now uses HSV color space for better hue separation, specifically:
- Blue: Hue 200-260°, High B channel, Low G
- Green: Hue 80-140°, High G channel, Low B
- Minimum hue difference: 50° to keep colors separate
- Grayscale threshold: Saturation < 15%

This ensures blue and green are never merged, even when they have similar brightness levels.