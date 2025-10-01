import numpy as np
from scipy.cluster.vq import kmeans, vq
try:
    from sklearn.cluster import KMeans, DBSCAN
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    print("sklearn not available - DBSCAN clustering disabled")
from collections import Counter


class ColorIdentifier:
    def __init__(self, default_colors=5, min_color_distance=50):
        self.default_colors = default_colors
        self.min_color_distance = min_color_distance
        self.perceptual_threshold = 25  # For perceptual color difference
    
    def identify_colors_from_vector(self, vector_colors):
        """
        Direct method for vector files - just return the extracted colors
        No clustering or detection needed!
        
        Args:
            vector_colors: List of RGB tuples extracted from SVG
        
        Returns:
            numpy array of colors as RGB tuples
        """
        import numpy as np
        return np.array(vector_colors, dtype=np.uint8)
    
    def identify_colors(self, image_rgb, num_colors=None, method='improved_kmeans'):
        """
        Identify dominant colors in an image using various methods.
        
        Args:
            image_rgb: numpy array of RGB image (H, W, 3) with values 0-255
            num_colors: number of colors to identify (None = auto-detect)
            method: 'kmeans', 'improved_kmeans', 'dbscan', 'histogram', 'adaptive', 'logo', 'logo_aggressive'
        
        Returns:
            numpy array of color groups as RGB tuples
        """
        if num_colors is None:
            num_colors = self.default_colors
            
        # Reshape image to list of pixels
        pixels = image_rgb.reshape(-1, 3).astype(np.float32)
        
        # Remove duplicate pixels for faster processing
        unique_pixels, counts = np.unique(pixels, axis=0, return_counts=True)
        
        if method == 'improved_kmeans':
            return self._improved_kmeans(unique_pixels, counts, num_colors)
        elif method == 'dbscan':
            return self._dbscan_clustering(unique_pixels, counts, num_colors)
        elif method == 'histogram':
            return self._histogram_based(unique_pixels, counts, num_colors)
        elif method == 'adaptive':
            return self._adaptive_method(unique_pixels, counts, num_colors)
        elif method == 'logo':
            return self._logo_method(unique_pixels, counts, num_colors)
        elif method == 'logo_aggressive':
            return self._logo_aggressive_method(unique_pixels, counts, num_colors)
        else:  # default kmeans
            return self._basic_kmeans(pixels, num_colors)
    
    def _improved_kmeans(self, unique_pixels, counts, num_colors):
        """
        Improved K-means that considers pixel frequency and uses perceptual color difference
        """
        if len(unique_pixels) <= 1:
            return unique_pixels.astype(np.uint8)
        
        # Use perceptual color filtering for better color separation
        filtered_colors = self._filter_similar_colors_perceptual(unique_pixels, counts)
        
        # If we already have few enough distinct colors, use them directly
        if len(filtered_colors) <= num_colors:
            # Sort by frequency (approximate from original counts)
            color_frequencies = []
            for color in filtered_colors:
                # Find closest original color and use its count
                distances = np.linalg.norm(unique_pixels - color, axis=1)
                closest_idx = np.argmin(distances)
                color_frequencies.append((color, counts[closest_idx]))
            
            # Sort by frequency (descending)
            color_frequencies.sort(key=lambda x: x[1], reverse=True)
            return np.array([cf[0] for cf in color_frequencies], dtype=np.uint8)
        
        # Use K-means on filtered colors
        try:
            # Weight the clustering by pixel frequency
            weighted_pixels = []
            weights = []
            
            for color in filtered_colors:
                # Find closest original color for weight
                distances = np.linalg.norm(unique_pixels - color, axis=1)
                closest_idx = np.argmin(distances)
                weight = max(1, int(np.sqrt(counts[closest_idx])))  # Square root to reduce extreme weights
                
                weighted_pixels.extend([color] * weight)
                weights.append(counts[closest_idx])
            
            weighted_pixels = np.array(weighted_pixels)
            
            # Perform K-means
            centroids, _ = kmeans(weighted_pixels.astype(np.float32), num_colors)
            
            # Sort centroids by their representation in the image
            centroid_weights = []
            for centroid in centroids:
                distances = np.linalg.norm(filtered_colors - centroid, axis=1)
                closest_idx = np.argmin(distances)
                weight = weights[closest_idx] if closest_idx < len(weights) else 1
                centroid_weights.append(weight)
            
            # Sort by weight (frequency)
            sorted_indices = np.argsort(centroid_weights)[::-1]
            return centroids[sorted_indices].astype(np.uint8)
            
        except Exception as e:
            print(f"Error in improved K-means: {e}")
            # Fallback to top frequent colors
            sorted_indices = np.argsort(counts)[::-1]
            return unique_pixels[sorted_indices[:num_colors]].astype(np.uint8)
    
    def _filter_similar_colors(self, unique_pixels, counts):
        """
        Filter out colors that are too similar to each other, keeping the most frequent ones
        """
        if len(unique_pixels) <= 1:
            return unique_pixels
        
        # Sort by frequency (descending)
        sorted_indices = np.argsort(counts)[::-1]
        sorted_pixels = unique_pixels[sorted_indices]
        
        filtered = [sorted_pixels[0]]  # Start with most frequent color
        
        for pixel in sorted_pixels[1:]:
            is_distinct = True
            for existing in filtered:
                # Use Euclidean distance in RGB space
                distance = np.linalg.norm(pixel - existing)
                if distance < self.min_color_distance:
                    is_distinct = False
                    break
            
            if is_distinct:
                filtered.append(pixel)
        
        return np.array(filtered)
    
    def _filter_similar_colors_perceptual(self, unique_pixels, counts):
        """
        Filter similar colors using perceptual color difference (Delta E)
        """
        if len(unique_pixels) <= 1:
            return unique_pixels
        
        # Convert to LAB color space for perceptual difference
        lab_pixels = self._rgb_to_lab_batch(unique_pixels)
        
        # Sort by frequency (descending)
        sorted_indices = np.argsort(counts)[::-1]
        sorted_pixels = unique_pixels[sorted_indices]
        sorted_lab = lab_pixels[sorted_indices]
        
        filtered = [sorted_pixels[0]]
        filtered_lab = [sorted_lab[0]]
        
        for i, pixel in enumerate(sorted_pixels[1:], 1):
            is_distinct = True
            for j, existing_lab in enumerate(filtered_lab):
                # Calculate Delta E (CIE76) - perceptual color difference
                delta_e = np.linalg.norm(sorted_lab[i] - existing_lab)
                
                # Use adaptive threshold based on color properties
                threshold = self._get_adaptive_threshold(sorted_pixels[i], filtered[j])
                
                if delta_e < threshold:
                    is_distinct = False
                    break
            
            if is_distinct:
                filtered.append(pixel)
                filtered_lab.append(sorted_lab[i])
        
        return np.array(filtered)
    
    def _get_adaptive_threshold(self, color1, color2):
        """
        Get adaptive threshold based on color properties
        """
        # Check if colors are grayscale
        is_gray1 = np.std(color1) < 10
        is_gray2 = np.std(color2) < 10
        
        # For grayscale colors, use stricter threshold
        if is_gray1 and is_gray2:
            return self.perceptual_threshold * 0.8
        
        # Check if one is very dark or very bright
        brightness1 = np.mean(color1)
        brightness2 = np.mean(color2)
        
        # For very dark colors (near black)
        if brightness1 < 30 and brightness2 < 30:
            return self.perceptual_threshold * 0.5
        
        # For very bright colors (near white)
        if brightness1 > 225 and brightness2 > 225:
            return self.perceptual_threshold * 0.7
        
        # For colored pixels, use standard threshold
        return self.perceptual_threshold
    
    def _rgb_to_lab_batch(self, rgb_array):
        """
        Convert RGB array to LAB color space for perceptual color comparison
        """
        # Normalize RGB to [0, 1]
        rgb_normalized = rgb_array / 255.0
        
        # Convert to XYZ color space first
        # Using sRGB to XYZ transformation matrix
        transform_matrix = np.array([
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041]
        ])
        
        # Apply gamma correction
        rgb_linear = np.where(
            rgb_normalized <= 0.04045,
            rgb_normalized / 12.92,
            ((rgb_normalized + 0.055) / 1.055) ** 2.4
        )
        
        # Convert to XYZ
        xyz = np.dot(rgb_linear, transform_matrix.T)
        
        # Reference white (D65)
        xn, yn, zn = 0.95047, 1.00000, 1.08883
        
        # Normalize by reference white
        x_norm = xyz[:, 0] / xn
        y_norm = xyz[:, 1] / yn
        z_norm = xyz[:, 2] / zn
        
        # Apply transformation to LAB
        def f(t):
            delta = 6/29
            return np.where(
                t > delta**3,
                t**(1/3),
                t / (3 * delta**2) + 4/29
            )
        
        fx = f(x_norm)
        fy = f(y_norm)
        fz = f(z_norm)
        
        # Calculate LAB values
        L = 116 * fy - 16
        a = 500 * (fx - fy)
        b = 200 * (fy - fz)
        
        return np.stack([L, a, b], axis=1)
    
    def _dbscan_clustering(self, unique_pixels, counts, num_colors):
        """
        Use DBSCAN for density-based clustering
        """
        if not SKLEARN_AVAILABLE:
            print("DBSCAN not available, falling back to improved K-means")
            return self._improved_kmeans(unique_pixels, counts, num_colors)
            
        if len(unique_pixels) <= 1:
            return unique_pixels.astype(np.uint8)
        
        try:
            # DBSCAN clustering
            eps = self.min_color_distance * 1.5  # Slightly larger epsilon
            min_samples = max(2, len(unique_pixels) // 20)  # Adaptive minimum samples
            
            clustering = DBSCAN(eps=eps, min_samples=min_samples).fit(unique_pixels)
            labels = clustering.labels_
            
            # Get cluster centers weighted by frequency
            cluster_colors = []
            unique_labels = set(labels)
            
            for label in unique_labels:
                if label == -1:  # Noise points
                    continue
                
                cluster_mask = labels == label
                cluster_pixels = unique_pixels[cluster_mask]
                cluster_counts = counts[cluster_mask]
                
                # Weighted average of cluster
                weighted_color = np.average(cluster_pixels, axis=0, weights=cluster_counts)
                total_count = np.sum(cluster_counts)
                cluster_colors.append((weighted_color, total_count))
            
            # Handle noise points as individual colors if few clusters
            if len(cluster_colors) < num_colors:
                noise_mask = labels == -1
                noise_pixels = unique_pixels[noise_mask]
                noise_counts = counts[noise_mask]
                
                # Add most frequent noise points
                sorted_noise_idx = np.argsort(noise_counts)[::-1]
                remaining_slots = num_colors - len(cluster_colors)
                
                for i in range(min(remaining_slots, len(sorted_noise_idx))):
                    idx = sorted_noise_idx[i]
                    cluster_colors.append((noise_pixels[idx], noise_counts[idx]))
            
            # Sort by frequency and return top colors
            cluster_colors.sort(key=lambda x: x[1], reverse=True)
            result_colors = [cc[0] for cc in cluster_colors[:num_colors]]
            
            return np.array(result_colors, dtype=np.uint8)
            
        except Exception as e:
            print(f"Error in DBSCAN clustering: {e}")
            return self._improved_kmeans(unique_pixels, counts, num_colors)
    
    def _histogram_based(self, unique_pixels, counts, num_colors):
        """
        Histogram-based color quantization
        """
        # Sort by frequency and take top colors
        sorted_indices = np.argsort(counts)[::-1]
        top_colors = unique_pixels[sorted_indices[:num_colors * 2]]  # Take more than needed
        top_counts = counts[sorted_indices[:num_colors * 2]]
        
        # Filter similar colors among top colors
        filtered = self._filter_similar_colors(top_colors, top_counts)
        
        return filtered[:num_colors].astype(np.uint8)
    
    def _adaptive_method(self, unique_pixels, counts, num_colors):
        """
        Adaptive method that chooses the best approach based on image characteristics
        """
        total_pixels = np.sum(counts)
        unique_colors = len(unique_pixels)
        
        # If very few unique colors, use them directly
        if unique_colors <= num_colors:
            sorted_indices = np.argsort(counts)[::-1]
            return unique_pixels[sorted_indices].astype(np.uint8)
        
        # If many unique colors with even distribution, use DBSCAN
        color_entropy = self._calculate_color_entropy(counts)
        if color_entropy > 0.8 and unique_colors > num_colors * 3:
            return self._dbscan_clustering(unique_pixels, counts, num_colors)
        
        # For logos and graphics with distinct colors, use logo method
        if unique_colors < num_colors * 2:  # Relatively few colors suggests logo/graphic
            return self._logo_method(unique_pixels, counts, num_colors)
            
        # Otherwise use improved K-means
        return self._improved_kmeans(unique_pixels, counts, num_colors)
    
    def _logo_method(self, unique_pixels, counts, num_colors):
        """
        Logo-optimized method using HSV-based color separation for distinct colors
        """
        if len(unique_pixels) <= 1:
            return unique_pixels.astype(np.uint8)
        
        # Convert to HSV for better color separation
        hsv_pixels = self._rgb_to_hsv_batch(unique_pixels)
        
        # Use HSV-based filtering specifically for logos
        filtered_colors = self._filter_logo_colors_hsv(unique_pixels, hsv_pixels, counts)
        
        if len(filtered_colors) <= num_colors:
            return filtered_colors.astype(np.uint8)
        
        # Apply hierarchical clustering to group remaining colors
        logo_threshold = 15  # Tighter threshold for logos
        
        # Sort by frequency
        sorted_indices = np.argsort(counts)[::-1]
        sorted_pixels = unique_pixels[sorted_indices]
        sorted_counts = counts[sorted_indices]
        
        # Group only very similar colors (anti-aliasing artifacts)
        grouped_colors = []
        grouped_counts = []
        used = np.zeros(len(sorted_pixels), dtype=bool)
        
        for i in range(len(sorted_pixels)):
            if used[i]:
                continue
                
            # Start new group with this color
            group = [sorted_pixels[i]]
            group_count = sorted_counts[i]
            used[i] = True
            
            # Find similar colors to merge
            for j in range(i + 1, len(sorted_pixels)):
                if used[j]:
                    continue
                    
                # Check if colors are similar enough to merge
                rgb_dist = np.linalg.norm(sorted_pixels[i].astype(float) - sorted_pixels[j].astype(float))
                
                if rgb_dist < logo_threshold:
                    group.append(sorted_pixels[j])
                    group_count += sorted_counts[j]
                    used[j] = True
            
            # Use the most frequent color in the group as representative
            if len(group) == 1:
                grouped_colors.append(sorted_pixels[i])
            else:
                # Find the color in group with highest original count
                group_array = np.array(group)
                best_idx = 0
                best_count = 0
                for g_idx, g_color in enumerate(group):
                    orig_idx = np.where((sorted_pixels == g_color).all(axis=1))[0][0]
                    if sorted_counts[orig_idx] > best_count:
                        best_count = sorted_counts[orig_idx]
                        best_idx = g_idx
                grouped_colors.append(group[best_idx])
            grouped_counts.append(group_count)
        
        # Sort by total count and return top N
        if len(grouped_colors) > num_colors:
            count_indices = np.argsort(grouped_counts)[::-1][:num_colors]
            return np.array([grouped_colors[i] for i in count_indices], dtype=np.uint8)
        
        return np.array(grouped_colors, dtype=np.uint8)
    
    def _filter_logo_colors_hsv(self, rgb_pixels, hsv_pixels, counts):
        """
        Filter colors for logos using HSV-based separation to distinguish different hues
        """
        if len(rgb_pixels) <= 1:
            return rgb_pixels
        
        # Sort by frequency
        sorted_indices = np.argsort(counts)[::-1]
        sorted_rgb = rgb_pixels[sorted_indices]
        sorted_hsv = hsv_pixels[sorted_indices]
        
        filtered = [sorted_rgb[0]]
        filtered_hsv = [sorted_hsv[0]]
        
        for i in range(1, len(sorted_rgb)):
            rgb = sorted_rgb[i]
            hsv = sorted_hsv[i]
            is_distinct = True
            
            for j, existing_hsv in enumerate(filtered_hsv):
                existing_rgb = filtered[j]
                
                # Special handling for blue vs green distinction
                # Blue: high B, low G  |  Green: high G, low B
                is_blue = rgb[2] > 100 and rgb[1] < 100 and rgb[0] < 100
                is_green = rgb[1] > 100 and rgb[2] < 100 and rgb[0] < 100
                existing_is_blue = existing_rgb[2] > 100 and existing_rgb[1] < 100 and existing_rgb[0] < 100
                existing_is_green = existing_rgb[1] > 100 and existing_rgb[2] < 100 and existing_rgb[0] < 100
                
                # Always keep blue and green separate
                if (is_blue and existing_is_green) or (is_green and existing_is_blue):
                    continue  # They're definitely distinct
                
                # Check if this is a grayscale color (low saturation)
                if hsv[1] < 0.15 and existing_hsv[1] < 0.15:
                    # Both are grayscale - use value difference
                    val_diff = abs(hsv[2] - existing_hsv[2])
                    if val_diff < 0.15:  # 15% brightness difference for grays
                        is_distinct = False
                        break
                elif hsv[1] < 0.15 or existing_hsv[1] < 0.15:
                    # One is gray, one is colored - they're distinct
                    continue
                else:
                    # Both are colored - check hue difference
                    hue_diff = min(abs(hsv[0] - existing_hsv[0]), 360 - abs(hsv[0] - existing_hsv[0]))
                    sat_diff = abs(hsv[1] - existing_hsv[1])
                    val_diff = abs(hsv[2] - existing_hsv[2])
                    
                    # Use stricter hue threshold for better color separation
                    # Blue (200-260°) and Green (80-140°) have ~80-120° difference
                    if hue_diff < 50:  # Only merge if hues are very close
                        # Additional check for similar saturation and value
                        if sat_diff < 0.25 and val_diff < 0.25:
                            is_distinct = False
                            break
            
            if is_distinct:
                filtered.append(rgb)
                filtered_hsv.append(hsv)
        
        return np.array(filtered)
    
    def _logo_aggressive_method(self, unique_pixels, counts, num_colors):
        """
        Very aggressive logo method for heavily anti-aliased images with thousands of similar colors
        """
        if len(unique_pixels) <= 1:
            return unique_pixels.astype(np.uint8)
        
        # For heavily anti-aliased logos, we need to be much more aggressive
        # Step 1: Group colors into broad categories first
        broad_groups = self._create_broad_color_groups(unique_pixels, counts)
        
        # Step 2: Find the most representative color in each group
        if len(broad_groups) <= num_colors:
            result_colors = []
            for group_colors, group_counts in broad_groups:
                # Use the most frequent color in this group as representative
                max_count_idx = np.argmax(group_counts)
                result_colors.append(group_colors[max_count_idx])
            return np.array(result_colors, dtype=np.uint8)
        
        # Step 3: If still too many groups, take the most frequent ones
        group_totals = [(np.sum(counts), colors[np.argmax(counts)]) 
                       for colors, counts in broad_groups]
        group_totals.sort(key=lambda x: x[0], reverse=True)
        
        return np.array([gt[1] for gt in group_totals[:num_colors]], dtype=np.uint8)
    
    def _create_broad_color_groups(self, unique_pixels, counts):
        """
        Create broad color groups using HSV space and intensity for better logo color separation
        """
        # Convert to HSV for better color grouping
        hsv_pixels = self._rgb_to_hsv_batch(unique_pixels)
        
        groups = []
        used_indices = set()
        
        # Sort by frequency - start with most common colors
        sorted_indices = np.argsort(counts)[::-1]
        
        for i in sorted_indices:
            if i in used_indices:
                continue
                
            # Start a new group with this color
            group_colors = [unique_pixels[i]]
            group_counts = [counts[i]]
            used_indices.add(i)
            
            # Find all similar colors to group with this one
            for j in sorted_indices:
                if j in used_indices:
                    continue
                    
                # Check if this color should be grouped with the current group
                if self._should_group_colors_aggressive(
                    unique_pixels[i], unique_pixels[j], 
                    hsv_pixels[i], hsv_pixels[j]
                ):
                    group_colors.append(unique_pixels[j])
                    group_counts.append(counts[j])
                    used_indices.add(j)
            
            groups.append((np.array(group_colors), np.array(group_counts)))
        
        return groups
    
    def _should_group_colors_aggressive(self, rgb1, rgb2, hsv1, hsv2):
        """
        Determine if two colors should be grouped together using multiple criteria
        """
        # Very dark colors (near black) - group by intensity only
        if np.max(rgb1) < 20 and np.max(rgb2) < 20:
            return True
        
        # Very light colors (near white) - group by intensity 
        if np.min(rgb1) > 200 and np.min(rgb2) > 200:
            intensity_diff = abs(np.mean(rgb1) - np.mean(rgb2))
            return intensity_diff < 30
        
        # For colored pixels, use HSV distance
        # Hue difference (handle wrap-around at 0/360)
        hue_diff = min(abs(hsv1[0] - hsv2[0]), 360 - abs(hsv1[0] - hsv2[0]))
        
        # Saturation and Value differences
        sat_diff = abs(hsv1[1] - hsv2[1])
        val_diff = abs(hsv1[2] - hsv2[2])
        
        # Group if colors are similar in HSV space
        if hue_diff < 45 and sat_diff < 0.4 and val_diff < 0.4:
            return True
        
        # Also group if RGB distance is small (for anti-aliasing)
        rgb_distance = np.linalg.norm(rgb1.astype(float) - rgb2.astype(float))
        return rgb_distance < 60
    
    def _rgb_to_hsv_batch(self, rgb_array):
        """
        Convert RGB array to HSV array
        """
        hsv_array = np.zeros_like(rgb_array, dtype=float)
        
        for i, rgb in enumerate(rgb_array):
            r, g, b = rgb / 255.0
            max_val = max(r, g, b)
            min_val = min(r, g, b)
            diff = max_val - min_val
            
            # Value
            v = max_val
            
            # Saturation
            s = 0 if max_val == 0 else diff / max_val
            
            # Hue
            if diff == 0:
                h = 0
            elif max_val == r:
                h = (60 * ((g - b) / diff) + 360) % 360
            elif max_val == g:
                h = (60 * ((b - r) / diff) + 120) % 360
            else:
                h = (60 * ((r - g) / diff) + 240) % 360
            
            hsv_array[i] = [h, s, v]
        
        return hsv_array
    
    def _basic_kmeans(self, pixels, num_colors):
        """
        Original basic K-means method for compatibility
        """
        try:
            if len(pixels) == 0:
                return np.array([]).astype(np.uint8)
            
            centroids, _ = kmeans(pixels, num_colors)
            labels, _ = vq(pixels, centroids)
            
            # Sort by frequency
            unique_labels, counts = np.unique(labels, return_counts=True)
            sorted_idx = np.argsort(-counts)
            
            return centroids[sorted_idx].astype(np.uint8)
        except Exception as e:
            print(f"Error in basic K-means: {e}")
            unique_pixels = np.unique(pixels.reshape(-1, 3), axis=0)
            return unique_pixels[:num_colors].astype(np.uint8)
    
    def _calculate_color_entropy(self, counts):
        """
        Calculate color distribution entropy
        """
        total = np.sum(counts)
        probabilities = counts / total
        entropy = -np.sum(probabilities * np.log2(probabilities + 1e-10))
        max_entropy = np.log2(len(counts))
        return entropy / max_entropy if max_entropy > 0 else 0
    
    def auto_detect_color_count(self, image_rgb, max_colors=10, min_colors=2):
        """
        Automatically detect the optimal number of colors in an image
        """
        pixels = image_rgb.reshape(-1, 3).astype(np.float32)
        unique_pixels, counts = np.unique(pixels, axis=0, return_counts=True)
        
        if len(unique_pixels) <= min_colors:
            return len(unique_pixels)
        
        # Filter similar colors to get a more accurate count
        filtered = self._filter_similar_colors(unique_pixels, counts)
        detected_count = len(filtered)
        
        # Clamp to reasonable range
        return max(min_colors, min(detected_count, max_colors))
    
    def suggest_color_method(self, image_rgb):
        """
        Suggest the best color identification method based on image characteristics
        """
        pixels = image_rgb.reshape(-1, 3).astype(np.float32)
        unique_pixels, counts = np.unique(pixels, axis=0, return_counts=True)
        
        unique_colors = len(unique_pixels)
        total_pixels = np.sum(counts)
        
        # Calculate some statistics
        color_variance = np.var(counts)
        color_entropy = self._calculate_color_entropy(counts)
        
        # Decision logic
        if unique_colors <= 6:
            return 'histogram'  # Few distinct colors, use histogram
        elif color_entropy < 0.3:  # Low entropy = few dominant colors
            return 'improved_kmeans'  # Good for logos/graphics
        elif color_variance > total_pixels ** 2 / (unique_colors * 10):
            return 'dbscan'  # High variance = complex color distribution
        else:
            return 'adaptive'  # Let adaptive method decide