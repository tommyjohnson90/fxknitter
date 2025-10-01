import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import pygame
import math
import time
from scipy.ndimage import median_filter, label, binary_opening, binary_closing
from scipy import ndimage
from svg_processor import SVGProcessor
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import multiprocessing as mp

# Constants (customize)
STOCK_COLORS = [  # RGB tuples (0-255)
    (191, 16, 4), (5, 158, 5), (2, 4, 122), (242, 235, 12),
    (115, 1, 26), (4, 212, 170), (245, 140, 2), (2, 169, 219),
    (224, 192, 103), (171, 171, 167), (255, 255, 255), (0, 0, 0)
]
STOCK_NAMES = ['Red', 'Green', 'Navy Blue', 'Yellow', 'Burgundy', 'Lagoon', 'Orange', 'Royal Blue', 'Beige', 'Gray', 'White', 'Black']
BACKGROUND_COLOR = (0, 0, 0)
TRANSPARENT_COLOR = None  # Will be represented as None in mapping, handled specially in processing
DISTANCE_THRESHOLD = 50  # For initial mapping suggestion (not enforced)
FENDER_MODELS = {'C62': (27.7, 14.9), 'C73': (32.4, 17.4), 'C84': (38.7, 19.4),'C104': (43.4, 25.9), 'C124': (45.0, 32.9), 'C145': (60.7, 35.9), 'C175': (70.1, 44.9), 'C207': (87.0, 51.5), 'C248': (118.8, 57.4),}  # width, height inches
STITCH_SIZE_INCH = 0.1
OUTPUT_DPI = 300
STITCH_PX = int(OUTPUT_DPI * STITCH_SIZE_INCH)  # ~30px
DEFAULT_N_COLORS = 5  # Default max groups to detect
CANVAS_PX_WIDTH = 800  # Display scale for UI canvas

# States for interaction
FREE_STATE = 0
MOVING = 1

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Knit Texture Generator")
        self.geometry("900x700")
        
        # Create main frame with scrollbar
        main_frame = tk.Frame(self)
        main_frame.pack(fill=tk.BOTH, expand=1)
        
        canvas = tk.Canvas(main_frame)
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        self.scrollable_frame = ttk.Frame(canvas)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bind mousewheel to canvas
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        # Model selection
        tk.Label(self.scrollable_frame, text="Fender Model:").pack(pady=5)
        self.model_var = tk.StringVar(value='C73')
        model_combo = ttk.Combobox(self.scrollable_frame, textvariable=self.model_var, values=list(FENDER_MODELS.keys()))
        model_combo.pack(pady=5)
        model_combo.bind('<<ComboboxSelected>>', self.on_model_change)

        # Fender and Cover Color Selection
        colors_frame = tk.Frame(self.scrollable_frame)
        colors_frame.pack(pady=10)
        
        # Fender color selection
        fender_color_frame = tk.Frame(colors_frame)
        fender_color_frame.pack(side='left', padx=10)
        tk.Label(fender_color_frame, text="Fender Color:", font=("Arial", 9, "bold")).pack()
        self.fender_color_var = tk.StringVar(value='Black')
        fender_combo = ttk.Combobox(fender_color_frame, textvariable=self.fender_color_var, 
                                   values=STOCK_NAMES, width=12, state="readonly")
        fender_combo.pack(pady=2)
        fender_combo.bind('<<ComboboxSelected>>', self.on_fender_color_change)
        
        # Cover color selection
        cover_color_frame = tk.Frame(colors_frame)
        cover_color_frame.pack(side='left', padx=10)
        tk.Label(cover_color_frame, text="Cover Color:", font=("Arial", 9, "bold")).pack()
        self.cover_color_var = tk.StringVar(value='Gray')
        cover_combo = ttk.Combobox(cover_color_frame, textvariable=self.cover_color_var, 
                                  values=STOCK_NAMES, width=12, state="readonly")
        cover_combo.pack(pady=2)
        cover_combo.bind('<<ComboboxSelected>>', self.on_cover_color_change)

        # Color count selection (back for SVG processing)
        color_frame = tk.Frame(self.scrollable_frame)
        color_frame.pack(pady=5)
        tk.Label(color_frame, text="Max Colors:").pack(side='left', padx=(0,5))
        self.color_count_var = tk.IntVar(value=DEFAULT_N_COLORS)
        color_spinbox = tk.Spinbox(color_frame, from_=2, to=12, textvariable=self.color_count_var, 
                                 width=5, command=self.on_color_count_change)
        color_spinbox.pack(side='left', padx=(0,10))
        # Also bind to Return key and focus out
        color_spinbox.bind('<Return>', self.on_color_count_change)
        color_spinbox.bind('<FocusOut>', self.on_color_count_change)
        
        # Single color mode checkbox
        single_color_frame = tk.Frame(self.scrollable_frame)
        single_color_frame.pack(pady=5)
        self.single_color_mode = tk.BooleanVar(value=False)
        single_color_checkbox = tk.Checkbutton(single_color_frame, 
                                             text="Single Color Mode (for transparent background SVGs)", 
                                             variable=self.single_color_mode,
                                             command=self.on_single_color_mode_change)
        single_color_checkbox.pack(side='left', padx=(0,10))
        
        # Target color selection (initially hidden)
        self.target_color_frame = tk.Frame(single_color_frame)
        tk.Label(self.target_color_frame, text="Target Color:").pack(side='left', padx=(10,5))
        self.target_color_var = tk.StringVar(value="")
        self.target_color_combo = ttk.Combobox(self.target_color_frame, textvariable=self.target_color_var, 
                                             width=15, state="readonly")
        self.target_color_combo.pack(side='left', padx=(0,10))
        self.target_color_combo.bind('<<ComboboxSelected>>', self.on_target_color_change)
        
        # Control buttons
        tk.Button(color_frame, text="Auto-Map to Stock", command=self.auto_map_to_stock, 
                 bg="lightyellow", font=("Arial", 8)).pack(side='left', padx=(0,5))
        tk.Button(color_frame, text="Deep Analysis", command=self.deep_color_analysis, 
                 bg="lightcoral", font=("Arial", 8)).pack(side='left', padx=(0,5))
        tk.Button(color_frame, text="Refresh", command=self.reprocess_colors, 
                 bg="lightblue", font=("Arial", 8)).pack(side='left')
        
        # Info label for vector files
        info_label = tk.Label(self.scrollable_frame, 
                            text="SVG files provide perfect color accuracy - no anti-aliasing!\nUse Single Color Mode for transparent background SVGs",
                            font=("Arial", 9, "italic"), fg="blue", justify="center")
        info_label.pack(pady=2)
        
        # Vector file info
        vector_info_frame = tk.Frame(self.scrollable_frame)
        vector_info_frame.pack(pady=5)
        tk.Label(vector_info_frame, text="Colors Found:", font=("Arial", 9, "bold")).pack(side='left', padx=(0,5))
        self.colors_found_label = tk.Label(vector_info_frame, text="No file loaded", font=("Arial", 9))
        self.colors_found_label.pack(side='left', padx=(0,10))
        
        tk.Label(vector_info_frame, text="Selected:", font=("Arial", 9, "bold")).pack(side='left', padx=(10,5))
        self.colors_selected_label = tk.Label(vector_info_frame, text="0", font=("Arial", 9))
        self.colors_selected_label.pack(side='left')

        # Upload button
        tk.Button(self.scrollable_frame, text="Upload Vector File (SVG)", command=self.upload_vector, 
                 bg="lightgreen", font=("Arial", 10, "bold")).pack(pady=10)

        # Color assignment frame (populated later)
        tk.Label(self.scrollable_frame, text="Color Assignments:", font=("Arial", 10, "bold")).pack(pady=(10,5))
        self.color_frame = tk.Frame(self.scrollable_frame)
        self.color_frame.pack(fill='x', padx=10)
        self.color_assignments = {}  # group_rgb: selected_rgb or None for remove

        # Canvas for textile preview (moved here - between Color Assignments and Logo Controls)
        self.canvas = tk.Canvas(self.scrollable_frame, width=CANVAS_PX_WIDTH, height=400, bg="gray")
        self.canvas.pack(pady=10)
        self.canvas.bind("<Button-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.state = FREE_STATE
        self.rect = None  # The box
        self.start_pos = None

        # Instructions
        instructions = tk.Label(self.scrollable_frame, 
                              text="Instructions: Click and drag logo to move • Use controls below to scale and rotate", 
                              font=("Arial", 9), fg="blue", wraplength=800)
        instructions.pack(pady=10)
        
        # Manipulation Controls Panel
        control_frame = tk.LabelFrame(self.scrollable_frame, text="Logo Controls", font=("Arial", 10, "bold"), padx=10, pady=10)
        control_frame.pack(pady=10, padx=20, fill="x")
        
        # Scale controls
        scale_frame = tk.Frame(control_frame)
        scale_frame.pack(side="left", padx=20)
        tk.Label(scale_frame, text="Scale:", font=("Arial", 9, "bold")).pack()
        self.scale_var = tk.DoubleVar(value=1.0)
        self.scale_slider = tk.Scale(scale_frame, from_=0.1, to=10.0, resolution=0.1, orient="horizontal", 
                                   variable=self.scale_var, command=self.on_scale_change, length=200)
        self.scale_slider.pack()
        self.scale_label = tk.Label(scale_frame, text="0.1x to 10.0x", font=("Arial", 8), fg="gray")
        self.scale_label.pack()
        
        # Rotation controls  
        rotation_frame = tk.Frame(control_frame)
        rotation_frame.pack(side="left", padx=20)
        tk.Label(rotation_frame, text="Rotation:", font=("Arial", 9, "bold")).pack()
        self.rotation_var = tk.DoubleVar(value=0.0)
        self.rotation_slider = tk.Scale(rotation_frame, from_=-180, to=180, resolution=5, orient="horizontal",
                                      variable=self.rotation_var, command=self.on_rotation_change, length=200)
        self.rotation_slider.pack()
        tk.Label(rotation_frame, text="-180° to 180°", font=("Arial", 8), fg="gray").pack()
        
        # Reset button
        reset_frame = tk.Frame(control_frame)
        reset_frame.pack(side="left", padx=20)
        tk.Label(reset_frame, text="Reset:", font=("Arial", 9, "bold")).pack()
        tk.Button(reset_frame, text="Reset to Original", command=self.reset_logo, 
                 bg="orange", fg="white", font=("Arial", 9)).pack(pady=(5,0))
        

        # Processing buttons frame
        process_buttons_frame = tk.Frame(self.scrollable_frame)
        process_buttons_frame.pack(pady=20)
        
        # 3D Preview button
        tk.Button(process_buttons_frame, text="Preview 3D Render", command=self.preview_3d_render, 
                 bg="royalblue", fg="white", font=("Arial", 11, "bold"), pady=8).pack(side="left", padx=10)
        
        # Process button (legacy Fusion export)
        tk.Button(process_buttons_frame, text="Export for Fusion 360", command=self.process, 
                 bg="green", fg="white", font=("Arial", 11, "bold"), pady=8).pack(side="left", padx=10)

        self.img_rgb = None  # Rasterized image as uint8 numpy
        self.vector_colors = None  # Colors extracted from vector file
        self.bg_color = None  # Auto-detected background color
        self.aspect_ratio = 1.0  # Track aspect ratio for proportional scaling
        self.original_rect_coords = None  # Store original rectangle size/position
        self.base_scale = 1.0  # Base scale factor
        self.svg_processor = SVGProcessor()  # Vector file processor
        self.svg_filepath = None  # Store path to loaded SVG
        self.all_vector_colors = None  # All colors found in SVG
        self.selected_vector_colors = None  # Colors selected for knitting
        self.single_color_target = None  # Target color for single color mode

    def upload_vector(self):
        """Upload and process vector file (SVG only)"""
        path = filedialog.askopenfilename(
            title="Select Vector File",
            filetypes=[
                ("SVG files", "*.svg"),
                ("All files", "*.*")
            ]
        )
        
        if not path:
            return
        
        if not path.lower().endswith('.svg'):
            messagebox.showerror("Invalid File Type", 
                               "Only SVG vector files are supported.\n\n"
                               "Please convert your logo to SVG format using:\n"
                               "• Adobe Illustrator (Save As → SVG)\n"
                               "• Inkscape (Save As → Plain SVG)\n"
                               "• Online converters (for simple logos)")
            return
        
        # Load and process SVG
        if not self.svg_processor.load_svg(path):
            messagebox.showerror("Error", "Failed to load SVG file. Please check the file format.")
            return
        
        self.svg_filepath = path
        
        # Extract colors from SVG (optimized - skip slow pixel frequency by default)
        print("Extracting colors from SVG...")
        self.all_vector_colors = self.svg_processor.extract_colors(
            merge_similar=True, 
            similarity_threshold=25, 
            use_pixel_frequency=False  # Disabled for speed - enable only if needed
        )
        
        # If we don't find key colors (black/dark background), then do pixel frequency analysis
        has_dark_bg = any(np.mean(color) < 20 for color in self.all_vector_colors[:3])
        if not has_dark_bg and len(self.all_vector_colors) > 5:
            print("Dark background not detected, running pixel frequency analysis...")
            self.all_vector_colors = self.svg_processor.extract_colors(
                merge_similar=True, 
                similarity_threshold=25, 
                use_pixel_frequency=True
            )
        
        if len(self.all_vector_colors) == 0:
            messagebox.showerror("Error", "No colors found in SVG. Please check the file.")
            return
        
        # Limit to specified number of colors and auto-map
        self.process_vector_colors()
        
        # Update UI with found colors
        self.colors_found_label.config(text=f"{len(self.all_vector_colors)} found")
        self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
        
        # Populate target color options if single color mode is enabled
        if self.single_color_mode.get():
            self.populate_target_color_options()
        
        # Rasterize SVG for preview using selected colors
        try:
            # Simplify SVG to selected colors only
            if self.single_color_mode.get():
                # In single color mode, only keep the target color
                simplified_svg = self.svg_processor.simplify_svg(target_colors=self.selected_vector_colors)
                print(f"Single color mode: Simplified SVG to target color only")
            else:
                # Normal mode: use all selected colors
                simplified_svg = self.svg_processor.simplify_svg(target_colors=self.selected_vector_colors)
            self.img_rgb = self.svg_processor.svg_to_raster(output_dpi=300)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to rasterize SVG: {str(e)}")
            return
        
        # Auto-detect background (most frequent color)
        if self.selected_vector_colors:
            if self.single_color_mode.get():
                # In single color mode, background is transparent
                self.bg_color = None  # Transparent background
                print(f"Single color mode - Target color: RGB{self.selected_vector_colors[0]}")
                print(f"Background: Transparent")
            else:
                # Normal mode - first color is most frequent, likely background
                self.bg_color = self.selected_vector_colors[0]  # First color is most frequent
                print(f"All colors in SVG: {len(self.all_vector_colors)}")
                print(f"Selected for knitting: {len(self.selected_vector_colors)}")
                for i, color in enumerate(self.selected_vector_colors, 1):
                    print(f"  {i}. RGB{color} = #{color[0]:02x}{color[1]:02x}{color[2]:02x}")
                print(f"Background color: RGB{self.bg_color}")
        
        self.show_color_ui()
        self.draw_initial_box()
    
    def process_vector_colors(self):
        """Process and limit vector colors, then auto-map to stock colors"""
        if self.single_color_mode.get() and self.single_color_target:
            # Single color mode - only use the target color
            self.selected_vector_colors = [list(self.single_color_target)]
            print(f"\nSingle color mode: Using target color RGB{self.single_color_target}")
        else:
            # Normal multi-color mode
            max_colors = self.color_count_var.get()
            self.selected_vector_colors = self.all_vector_colors[:max_colors]
            print(f"\nProcessing colors: {len(self.all_vector_colors)} found -> {len(self.selected_vector_colors)} selected")
    
    def auto_map_to_stock(self):
        """Automatically map selected colors to closest stock colors"""
        if not hasattr(self, 'selected_vector_colors') or not self.selected_vector_colors:
            messagebox.showwarning("No Colors", "Please load an SVG file first.")
            return
        
        print("\nAuto-mapping to stock colors:")
        
        # Clear existing assignments
        self.color_assignments.clear()
        
        for vector_color in self.selected_vector_colors:
            # Find closest stock color
            best_stock = self._find_closest_stock_color(vector_color)
            
            # Create assignment
            self.color_assignments[tuple(vector_color)] = tk.StringVar(value=best_stock)
            
            print(f"  RGB{vector_color} -> {best_stock}")
        
        # Refresh UI
        self.show_color_ui()
        
        messagebox.showinfo("Auto-Mapping Complete", 
                          f"Mapped {len(self.selected_vector_colors)} colors to closest stock colors.\n\n"
                          "You can manually adjust any mappings before processing.")
    
    def _find_closest_stock_color(self, rgb_color):
        """Find the closest stock color using Euclidean distance"""
        min_distance = float('inf')
        best_match = STOCK_NAMES[0]  # Default to first color
        
        # Special handling for common colors
        r, g, b = rgb_color
        
        # Check for pure black (common background)
        if r == 0 and g == 0 and b == 0:
            return 'Black'
        
        # Check for pure white
        if r == 255 and g == 255 and b == 255:
            return 'White'
        
        # Calculate distance to each stock color
        for i, stock_color in enumerate(STOCK_COLORS):
            # Euclidean distance in RGB space
            distance = np.sqrt(sum((a - b) ** 2 for a, b in zip(rgb_color, stock_color)))
            
            if distance < min_distance:
                min_distance = distance
                best_match = STOCK_NAMES[i]
        
        return best_match
    
    def update_color_preview(self):
        """Update the preview canvas to show current color assignments"""
        if not hasattr(self, 'img_rgb') or self.img_rgb is None:
            return
            
        try:
            # Get current color mappings
            mapping = {}
            for group, var in self.color_assignments.items():
                name = var.get()
                if name == 'Remove':
                    mapping[group] = None  # Transparent
                else:
                    try:
                        idx = STOCK_NAMES.index(name)
                        mapping[group] = STOCK_COLORS[idx]
                    except ValueError:
                        mapping[group] = BACKGROUND_COLOR
            
            # STEP 1: Apply automatic closest-color mapping (unless single color mode)
            preview_img = np.copy(self.img_rgb[:, :, :3])  # RGB only for preview
            
            if not self.single_color_mode.get():
                # First, map all pixels to their closest stock colors (existing behavior)
                auto_mapped_colors = []
                for vector_color in self.selected_vector_colors:
                    closest_stock = self._find_closest_stock_color(vector_color)
                    try:
                        idx = STOCK_NAMES.index(closest_stock)
                        auto_mapped_colors.append(STOCK_COLORS[idx])
                    except ValueError:
                        auto_mapped_colors.append(BACKGROUND_COLOR)
                
                if auto_mapped_colors:
                    auto_mapped_colors.append(BACKGROUND_COLOR)
                    preview_img = self._quantize_image_to_colors(preview_img, auto_mapped_colors)
            
            # STEP 2: Apply user's region conversions on top
            # For each detected color region, if user changed it from auto-mapping, convert that region
            if self.single_color_mode.get():
                # Single color mode - map vector colors directly
                for i, vector_color in enumerate(self.selected_vector_colors):
                    if tuple(vector_color) in mapping:
                        user_selected_color = mapping[tuple(vector_color)]
                        
                        # Find pixels matching the original vector color (with tolerance)
                        color_tolerance = 10
                        color_diff = np.abs(preview_img.astype(int) - np.array(vector_color).astype(int))
                        region_mask = np.all(color_diff <= color_tolerance, axis=-1)
                        
                        if user_selected_color is None:  # Transparent
                            # Mark transparent areas with light gray
                            preview_img[region_mask] = [200, 200, 200]
                        else:
                            # Convert to user's selected color
                            preview_img[region_mask] = user_selected_color
            else:
                # Normal multi-color mode
                for i, vector_color in enumerate(self.selected_vector_colors):
                    if tuple(vector_color) in mapping:
                        user_selected_color = mapping[tuple(vector_color)]
                        
                        # Get the auto-mapped color for this region
                        closest_stock = self._find_closest_stock_color(vector_color)
                        try:
                            idx = STOCK_NAMES.index(closest_stock)
                            auto_color = STOCK_COLORS[idx]
                        except ValueError:
                            auto_color = BACKGROUND_COLOR
                        
                        # If user changed from auto-mapping, convert the entire region
                        if user_selected_color != auto_color:
                            if user_selected_color is None:  # Transparent
                                # Mark transparent areas with light gray
                                region_mask = np.all(preview_img == auto_color, axis=-1)
                                preview_img[region_mask] = [200, 200, 200]
                            else:
                                # Convert all pixels of the auto-mapped color to user's choice
                                region_mask = np.all(preview_img == auto_color, axis=-1)
                                preview_img[region_mask] = user_selected_color
            
            # Convert to PIL and resize for preview
            from PIL import Image, ImageTk
            preview_pil = Image.fromarray(preview_img)
            
            # Calculate preview size maintaining aspect ratio
            max_size = 300
            w, h = preview_pil.size
            if w > h:
                new_w = max_size
                new_h = int(h * max_size / w)
            else:
                new_h = max_size
                new_w = int(w * max_size / h)
            
            preview_pil = preview_pil.resize((new_w, new_h), Image.NEAREST)
            preview_tk = ImageTk.PhotoImage(preview_pil)
            
            # Update canvas - center the preview
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()
            center_x = canvas_width // 2
            center_y = 100  # Position near top of canvas, below color boxes
            
            self.canvas.delete("preview")
            self.canvas.create_image(center_x, center_y, image=preview_tk, tags="preview")
            self.canvas.preview_image = preview_tk  # Keep reference to prevent garbage collection
            
            print(f"Preview updated with current color assignments")
            
        except Exception as e:
            print(f"Error updating preview: {e}")
    
    def on_color_assignment_change(self, event=None):
        """Called when user changes a color assignment - skip preview during positioning"""
        print("Color assignment changed - will be used in 3D render")
    
    def on_color_count_change(self, event=None):
        """Called when user changes the color count"""
        if hasattr(self, 'all_vector_colors') and self.all_vector_colors:
            # Reprocess with new color count
            self.process_vector_colors()
            self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
            self.show_color_ui()
            print(f"Color count changed to {self.color_count_var.get()}")
    
    def reprocess_colors(self):
        """Reprocess colors with current settings (fast)"""
        if hasattr(self, 'svg_filepath') and self.svg_filepath:
            # Quick re-processing without pixel frequency analysis
            print("Re-extracting colors (fast mode)...")
            self.all_vector_colors = self.svg_processor.extract_colors(
                merge_similar=True, 
                similarity_threshold=25, 
                use_pixel_frequency=False
            )
            self.process_vector_colors()
            self.colors_found_label.config(text=f"{len(self.all_vector_colors)} found")
            self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
            self.show_color_ui()
    
    def deep_color_analysis(self):
        """Perform deep color analysis with pixel frequency counting"""
        if hasattr(self, 'svg_filepath') and self.svg_filepath:
            print("Running deep color analysis (this may take a moment)...")
            self.all_vector_colors = self.svg_processor.extract_colors(
                merge_similar=True, 
                similarity_threshold=25, 
                use_pixel_frequency=True
            )
            self.process_vector_colors()
            self.colors_found_label.config(text=f"{len(self.all_vector_colors)} found")
            self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
            self.show_color_ui()
            messagebox.showinfo("Deep Analysis Complete", "Color analysis complete with pixel frequency data.")
    
    def on_single_color_mode_change(self):
        """Called when single color mode checkbox changes"""
        if self.single_color_mode.get():
            # Show target color selection
            self.target_color_frame.pack(side='left')
            # Populate target color options if SVG is loaded
            if hasattr(self, 'all_vector_colors') and self.all_vector_colors:
                self.populate_target_color_options()
        else:
            # Hide target color selection
            self.target_color_frame.pack_forget()
            self.single_color_target = None
        
        # Reprocess colors if SVG is loaded
        if hasattr(self, 'all_vector_colors') and self.all_vector_colors:
            self.process_vector_colors()
            self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
            self.show_color_ui()
    
    def populate_target_color_options(self):
        """Populate the target color dropdown with available colors"""
        if not hasattr(self, 'all_vector_colors') or not self.all_vector_colors:
            return
        
        # Create color descriptions for dropdown
        color_options = []
        for i, color in enumerate(self.all_vector_colors):
            hex_color = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'
            freq_indicator = "(Most common)" if i == 0 else f"(#{i+1})"
            color_options.append(f"{hex_color} {freq_indicator}")
        
        self.target_color_combo['values'] = color_options
        if color_options:
            # Default to second most common color (first is likely background)
            default_idx = 1 if len(color_options) > 1 else 0
            self.target_color_combo.set(color_options[default_idx])
            self.on_target_color_change()
    
    def on_target_color_change(self):
        """Called when target color selection changes"""
        if not self.single_color_mode.get():
            return
        
        selected = self.target_color_var.get()
        if not selected or not hasattr(self, 'all_vector_colors'):
            return
        
        # Extract color index from selection
        try:
            # Find which color was selected based on the dropdown text
            color_options = list(self.target_color_combo['values'])
            selected_idx = color_options.index(selected)
            self.single_color_target = tuple(self.all_vector_colors[selected_idx])
            
            print(f"Target color selected: RGB{self.single_color_target}")
            
            # Reprocess colors
            self.process_vector_colors()
            self.colors_selected_label.config(text=f"{len(self.selected_vector_colors)} selected")
            self.show_color_ui()
        except (ValueError, IndexError) as e:
            print(f"Error selecting target color: {e}")

    # Color detection methods removed - colors come directly from SVG
    
    # Auto-detect removed - SVG provides exact colors
    
    # Legacy processing methods removed (sharpening, etc.) - vector files are perfect

    def show_color_ui(self):
        """Display selected colors from SVG for mapping"""
        for widget in self.color_frame.winfo_children():
            widget.destroy()
        
        if not hasattr(self, 'selected_vector_colors') or self.selected_vector_colors is None:
            return
        
        # Show each selected color from the SVG
        for i, color in enumerate(self.selected_vector_colors):
            frame = tk.Frame(self.color_frame)
            frame.pack(side='left', padx=5)
            
            # Create color swatch
            hex_color = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'
            swatch = tk.Label(frame, bg=hex_color, width=4, height=2, relief="solid", borderwidth=1)
            swatch.pack()
            
            # Add color info label with frequency indicator
            freq_text = "(Most common)" if i == 0 else f"(#{i+1})"
            info_label = tk.Label(frame, text=f"{hex_color}\n{freq_text}", font=("Arial", 7), justify="center")
            info_label.pack()
            
            # Check if we already have an assignment (from auto-mapping)
            if tuple(color) in self.color_assignments:
                var = self.color_assignments[tuple(color)]
            else:
                # Handle single color mode vs multi-color mode differently
                if self.single_color_mode.get():
                    # In single color mode, default to a stock color (not Remove)
                    default_value = self._suggest_stock_color(color)
                else:
                    # Pre-select 'Remove' for background color (first/most frequent)
                    is_background = (i == 0)  # First color is most frequent, likely background
                    default_value = 'Remove' if is_background else self._suggest_stock_color(color)
                var = tk.StringVar(value=default_value)
                self.color_assignments[tuple(color)] = var
            
            combo = ttk.Combobox(frame, textvariable=var, values=STOCK_NAMES + ['Remove'], width=10)
            combo.bind('<<ComboboxSelected>>', self.on_color_assignment_change)
            combo.pack()
        
        # Skip color preview in positioning mode - only show white positioning box
    
    def _suggest_stock_color(self, rgb_color):
        """Suggest the closest stock color for an RGB color"""
        return self._find_closest_stock_color(rgb_color)

    def calculate_max_scale(self):
        """Calculate maximum scale that fits within fender boundaries"""
        if not hasattr(self, 'original_rect_coords') or self.original_rect_coords is None:
            return 10.0
        
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        canvas_w = CANVAS_PX_WIDTH
        canvas_h = int(phys_h * (CANVAS_PX_WIDTH / phys_w))
        
        orig_x1, orig_y1, orig_x2, orig_y2 = self.original_rect_coords
        orig_w = orig_x2 - orig_x1
        orig_h = orig_y2 - orig_y1
        
        # Calculate max scale that keeps logo within fender bounds
        max_scale_w = canvas_w / orig_w if orig_w > 0 else 10.0
        max_scale_h = canvas_h / orig_h if orig_h > 0 else 10.0
        
        # Use the smaller of the two to ensure it fits in both dimensions
        max_scale = min(max_scale_w, max_scale_h, 20.0)  # Cap at 20x for performance
        return max(max_scale, 1.0)  # At least 1.0x
    
    def update_scale_limits(self):
        """Update scale slider maximum based on current fender model"""
        if hasattr(self, 'scale_slider'):
            max_scale = self.calculate_max_scale()
            self.scale_slider.config(to=max_scale)
            self.scale_label.config(text=f"0.1x to {max_scale:.1f}x")
    
    def on_model_change(self, event=None):
        """Called when model selection changes"""
        if self.img_rgb is not None:
            self.draw_initial_box()
            self.update_scale_limits()

    def draw_initial_box(self):
        """Initialize 2D canvas for logo positioning (3D preview comes later)"""
        self.canvas.delete("all")
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        scale = CANVAS_PX_WIDTH / phys_w  # px per inch
        canvas_h = int(phys_h * scale)
        self.canvas.config(height=canvas_h)
        
        # Draw fender outline for positioning reference
        fender_rect = self.canvas.create_rectangle(2, 2, CANVAS_PX_WIDTH-2, canvas_h-2, outline="blue", width=2, dash=(5, 5))
        
        if self.img_rgb is not None:
            img_h, img_w = self.img_rgb.shape[:2]
            self.aspect_ratio = img_w / img_h
            dpi_assume = 300
            init_w_inch = min(img_w / dpi_assume, phys_w / 2)
            init_h_inch = init_w_inch / self.aspect_ratio
            init_w_px = init_w_inch * scale
            init_h_px = init_h_inch * scale
            x1 = (CANVAS_PX_WIDTH - init_w_px) / 2
            y1 = (canvas_h - init_h_px) / 2
            self.rect = self.canvas.create_rectangle(x1, y1, x1 + init_w_px, y1 + init_h_px, outline="white", width=2)
            
            # Store original coordinates for scaling/rotation reference
            self.original_rect_coords = (x1, y1, x1 + init_w_px, y1 + init_h_px)
            self.base_scale = 1.0
            
            # Update scale slider limits based on logo size and fender model
            self.update_scale_limits()
            
        self.scale = scale
        
        # Reset sliders to default
        if hasattr(self, 'scale_var'):
            self.scale_var.set(1.0)
        if hasattr(self, 'rotation_var'):
            self.rotation_var.set(0.0)

    def get_box_physical(self):
        if self.rect is None:
            return None
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        w_inch = abs(x2 - x1) / self.scale
        h_inch = abs(y2 - y1) / self.scale
        stitches_w = max(1, int(w_inch / STITCH_SIZE_INCH))
        stitches_h = max(1, int(h_inch / STITCH_SIZE_INCH))
        return stitches_w, stitches_h, (x1, y1, x2, y2)

    def on_scale_change(self, value):
        """Called when scale slider changes"""
        if self.rect is None or not hasattr(self, 'original_rect_coords'):
            return
        self.apply_transformations()
    
    def on_rotation_change(self, value):
        """Called when rotation slider changes"""
        if self.rect is None or not hasattr(self, 'original_rect_coords'):
            return
        self.apply_transformations()
    
    def reset_logo(self):
        """Reset logo to original size and rotation"""
        if self.rect is None:
            return
        self.scale_var.set(1.0)
        self.rotation_var.set(0.0)
        self.apply_transformations()
    
    def apply_transformations(self):
        """Apply current scale and rotation to the logo rectangle"""
        if not hasattr(self, 'original_rect_coords') or self.original_rect_coords is None:
            return
            
        orig_x1, orig_y1, orig_x2, orig_y2 = self.original_rect_coords
        center_x = (orig_x1 + orig_x2) / 2
        center_y = (orig_y1 + orig_y2) / 2
        
        # Apply scaling with bounds checking
        scale_factor = self.scale_var.get()
        orig_w = orig_x2 - orig_x1
        orig_h = orig_y2 - orig_y1
        
        new_w = orig_w * scale_factor
        new_h = orig_h * scale_factor
        
        # Get fender boundaries
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        canvas_w = CANVAS_PX_WIDTH
        canvas_h = int(phys_h * (CANVAS_PX_WIDTH / phys_w))
        
        # Constrain to fender boundaries
        new_x1 = max(0, center_x - new_w / 2)
        new_y1 = max(0, center_y - new_h / 2)
        new_x2 = min(canvas_w, center_x + new_w / 2)
        new_y2 = min(canvas_h, center_y + new_h / 2)
        
        # If constrained, adjust the center position
        if new_x2 - new_x1 < new_w or new_y2 - new_y1 < new_h:
            # Recalculate with constrained dimensions
            actual_w = min(new_w, canvas_w)
            actual_h = min(new_h, canvas_h)
            new_x1 = max(0, min(canvas_w - actual_w, center_x - actual_w / 2))
            new_y1 = max(0, min(canvas_h - actual_h, center_y - actual_h / 2))
            new_x2 = new_x1 + actual_w
            new_y2 = new_y1 + actual_h
        
        self.canvas.coords(self.rect, new_x1, new_y1, new_x2, new_y2)
        
        # Update rotation display (visual feedback only)
        rotation_angle = self.rotation_var.get()
        if rotation_angle != 0:
            self.canvas.delete("rotation_display")
            display_center_x = (new_x1 + new_x2) / 2
            display_center_y = (new_y1 + new_y2) / 2
            self.canvas.create_text(display_center_x, display_center_y + (new_y2 - new_y1)/2 + 20, 
                                  text=f"Rotated: {rotation_angle}°", 
                                  fill="yellow", font=("Arial", 10, "bold"), tags="rotation_display")
        else:
            self.canvas.delete("rotation_display")
    
    def on_press(self, event):
        if self.rect is None:
            return
            
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        
        # Only allow moving - no complex resize/rotate interactions
        if x1 <= event.x <= x2 and y1 <= event.y <= y2:
            self.state = MOVING
            self.start_pos = (event.x, event.y)
        else:
            self.state = FREE_STATE

    def on_drag(self, event):
        if self.rect is None or self.state != MOVING:
            return
            
        dx = event.x - self.start_pos[0]
        dy = event.y - self.start_pos[1]
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        
        # Simple move operation
        new_x1 = x1 + dx
        new_y1 = y1 + dy
        new_x2 = x2 + dx
        new_y2 = y2 + dy
        
        self.canvas.coords(self.rect, new_x1, new_y1, new_x2, new_y2)
        
        # Update original coordinates to maintain relative position
        if hasattr(self, 'original_rect_coords') and self.original_rect_coords:
            orig_x1, orig_y1, orig_x2, orig_y2 = self.original_rect_coords
            self.original_rect_coords = (orig_x1 + dx, orig_y1 + dy, orig_x2 + dx, orig_y2 + dy)
        
        # Move rotation display if it exists
        self.canvas.delete("rotation_display")
        rotation_angle = self.rotation_var.get() if hasattr(self, 'rotation_var') else 0
        if rotation_angle != 0:
            center_x = (new_x1 + new_x2) / 2
            center_y = (new_y1 + new_y2) / 2
            rect_h = new_y2 - new_y1
            self.canvas.create_text(center_x, center_y + rect_h/2 + 20, 
                                  text=f"Rotated: {rotation_angle}°", 
                                  fill="yellow", font=("Arial", 10, "bold"), tags="rotation_display")
        
        self.start_pos = (event.x, event.y)

    def on_release(self, event):
        self.state = FREE_STATE

    def process(self):
        if self.img_rgb is None or self.rect is None:
            print("Upload image and configure box first.")
            return
        
        # Start timing
        start_time = time.time()
        print("\n" + "="*50)
        print("STARTING KNIT TEXTURE GENERATION")
        print("="*50)
            
        # Get current fender model dimensions
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        
        # Calculate full fender dimensions in stitches
        full_fender_stitches_w = int(phys_w / STITCH_SIZE_INCH)
        full_fender_stitches_h = int(phys_h / STITCH_SIZE_INCH)
        
        # Get logo rectangle position and dimensions from UI
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        
        # Convert UI coordinates to physical position on fender
        canvas_w = CANVAS_PX_WIDTH
        canvas_h = int(phys_h * (CANVAS_PX_WIDTH / phys_w))
        
        # Logo position as fraction of fender
        logo_x_frac = x1 / canvas_w
        logo_y_frac = y1 / canvas_h
        logo_w_frac = (x2 - x1) / canvas_w
        logo_h_frac = (y2 - y1) / canvas_h
        
        # Convert to stitch positions
        logo_start_x = int(logo_x_frac * full_fender_stitches_w)
        logo_start_y = int(logo_y_frac * full_fender_stitches_h)
        logo_stitches_w = int(logo_w_frac * full_fender_stitches_w)
        logo_stitches_h = int(logo_h_frac * full_fender_stitches_h)
        
        print(f"Fender: {full_fender_stitches_w}x{full_fender_stitches_h} stitches")
        print(f"Logo: {logo_stitches_w}x{logo_stitches_h} stitches at ({logo_start_x},{logo_start_y})")
        
        # Get color mappings
        mapping = {}
        for group, var in self.color_assignments.items():
            name = var.get()
            if name == 'Remove':
                mapping[group] = TRANSPARENT_COLOR  # None for transparent
            else:
                try:
                    idx = STOCK_NAMES.index(name)
                    mapping[group] = STOCK_COLORS[idx]
                except ValueError:
                    mapping[group] = BACKGROUND_COLOR
        
        # Process the vector image
        if not hasattr(self, 'selected_vector_colors') or not self.selected_vector_colors:
            print("No selected vector colors found")
            return
        
        # Convert to RGBA to handle transparency properly
        h, w = self.img_rgb.shape[:2]
        
        # Check if we already have RGBA from SVG processing
        if self.img_rgb.shape[2] == 4:
            quantized_rgba = np.copy(self.img_rgb)
        else:
            # Convert RGB to RGBA (fully opaque initially)
            quantized_rgba = np.zeros((h, w, 4), dtype=np.uint8)
            quantized_rgba[:, :, :3] = self.img_rgb
            quantized_rgba[:, :, 3] = 255  # Full opacity initially
        
        # STEP 1: Apply automatic closest-color mapping to ALL pixels
        if self.single_color_mode.get():
            # In single color mode, preserve original transparency from SVG
            print("Single color mode: Preserving original SVG transparency")
            # Don't quantize - keep original colors and transparency from SVG
        else:
            # Normal multi-color mode - apply automatic mapping
            print("Step 1: Applying automatic closest-color mapping...")
            auto_mapped_colors = []
            for vector_color in self.selected_vector_colors:
                closest_stock = self._find_closest_stock_color(vector_color)
                try:
                    idx = STOCK_NAMES.index(closest_stock)
                    auto_mapped_colors.append(STOCK_COLORS[idx])
                except ValueError:
                    auto_mapped_colors.append(BACKGROUND_COLOR)
            
            if auto_mapped_colors:
                auto_mapped_colors.append(BACKGROUND_COLOR)
                # Quantize RGB channels to auto-mapped colors
                quantized_rgba[:, :, :3] = self._quantize_image_to_colors(quantized_rgba[:, :, :3], auto_mapped_colors)
        
        # STEP 2: Apply user's region conversions on top
        print("Step 2: Applying user color region conversions...")
        if self.single_color_mode.get():
            # In single color mode, map the target color directly
            for vector_color in self.selected_vector_colors:
                if tuple(vector_color) in mapping:
                    user_selected_color = mapping[tuple(vector_color)]
                    
                    # Find pixels matching the original vector color (with some tolerance)
                    color_tolerance = 10
                    color_diff = np.abs(quantized_rgba[:, :, :3].astype(int) - np.array(vector_color).astype(int))
                    region_mask = np.all(color_diff <= color_tolerance, axis=-1) & (quantized_rgba[:, :, 3] > 0)
                    
                    if user_selected_color is None:  # Transparent
                        quantized_rgba[region_mask] = [0, 0, 0, 0]  # Transparent black
                    else:
                        quantized_rgba[region_mask] = [*user_selected_color, 255]  # Solid color
        else:
            # Normal multi-color mode
            for vector_color in self.selected_vector_colors:
                if tuple(vector_color) in mapping:
                    user_selected_color = mapping[tuple(vector_color)]
                    
                    # Get the auto-mapped color for this region
                    closest_stock = self._find_closest_stock_color(vector_color)
                    try:
                        idx = STOCK_NAMES.index(closest_stock)
                        auto_color = STOCK_COLORS[idx]
                    except ValueError:
                        auto_color = BACKGROUND_COLOR
                    
                    # If user changed from auto-mapping, convert the entire region
                    if user_selected_color != auto_color:
                        region_mask = np.all(quantized_rgba[:, :, :3] == auto_color, axis=-1)
                        
                        if user_selected_color is None:  # Transparent
                            quantized_rgba[region_mask] = [0, 0, 0, 0]  # Transparent black
                        else:
                            quantized_rgba[region_mask] = [*user_selected_color, 255]  # Solid color
        
        # Apply optimized noise reduction (skip for RGBA for now)
        print("Skipping noise reduction for RGBA processing")
        
        # Apply rotation if needed
        rotation_angle = self.rotation_var.get() if hasattr(self, 'rotation_var') else 0
        if abs(rotation_angle) > 0.1:
            from scipy.ndimage import rotate
            quantized_rgba = rotate(quantized_rgba, rotation_angle, reshape=False, order=0, cval=0)
        
        # Resize logo to stitch grid
        from scipy.ndimage import zoom
        if logo_stitches_h > 0 and logo_stitches_w > 0:
            logo_resized = zoom(quantized_rgba, (logo_stitches_h / quantized_rgba.shape[0], logo_stitches_w / quantized_rgba.shape[1], 1), order=0)
        else:
            print("Invalid logo stitch dimensions")
            return
        
        # Create full fender canvas (RGBA to handle transparency)
        if self.single_color_mode.get():
            # In single color mode, start with transparent background
            full_canvas_rgba = np.full((full_fender_stitches_h, full_fender_stitches_w, 4), [0, 0, 0, 0], dtype=np.uint8)
            print("Single color mode: Using transparent background")
        else:
            # Normal mode: use solid background
            full_canvas_rgba = np.full((full_fender_stitches_h, full_fender_stitches_w, 4), [*BACKGROUND_COLOR, 255], dtype=np.uint8)
        
        # Place logo on full canvas with alpha blending
        end_x = min(logo_start_x + logo_stitches_w, full_fender_stitches_w)
        end_y = min(logo_start_y + logo_stitches_h, full_fender_stitches_h)
        actual_w = end_x - logo_start_x
        actual_h = end_y - logo_start_y
        
        if actual_w > 0 and actual_h > 0:
            logo_region = logo_resized[:actual_h, :actual_w]
            canvas_region = full_canvas_rgba[logo_start_y:end_y, logo_start_x:end_x]
            
            # Alpha blend: only overwrite where logo is not transparent
            logo_alpha = logo_region[:, :, 3] > 0  # Non-transparent pixels
            canvas_region[logo_alpha] = logo_region[logo_alpha]
        
        # Extract final color grid for stitch rendering (RGB only, alpha used for visibility)
        color_grid = full_canvas_rgba[:, :, :3]
        alpha_grid = full_canvas_rgba[:, :, 3]
        
        # Render with Pygame
        pygame.init()
        width_px = full_fender_stitches_w * STITCH_PX
        height_px = full_fender_stitches_h * STITCH_PX
        surface = pygame.Surface((width_px, height_px), pygame.SRCALPHA)  # Enable transparency
        surface.fill((0, 0, 0, 0))  # Transparent background instead of gray
        
        # Use new row-based yarn rendering system
        self.render_yarn_texture(surface, color_grid, alpha_grid)
        
        output_path = f"knit_texture_{model}.png"
        pygame.image.save(surface, output_path)
        pygame.quit()
        
        # End timing and report
        end_time = time.time()
        total_time = end_time - start_time
        
        print("\n" + "="*50)
        print("KNIT TEXTURE GENERATION COMPLETE")
        print("="*50)
        print(f"Output saved to: {output_path}")
        print(f"Full fender size: {phys_w:.1f}\" x {phys_h:.1f}\"")
        print(f"Processing time: {total_time:.2f} seconds")
        print(f"Total stitches: {full_fender_stitches_w * full_fender_stitches_h:,}")
        print("Import to Fusion 360 as texture.")
        
        # Show completion message
        messagebox.showinfo("Processing Complete!", 
                          f"Knit texture generated successfully!\n\n"
                          f"File: {output_path}\n"
                          f"Time: {total_time:.1f} seconds\n"
                          f"Size: {phys_w:.1f}\" x {phys_h:.1f}\"")

    def render_yarn_texture(self, surface, color_grid, alpha_grid=None):
        """
        Realistic knit stitch rendering system that creates individual loop-like stitches
        """
        height_st, width_st = color_grid.shape[:2]
        
        # Optimized rendering - use numpy for faster processing
        print(f"Rendering {height_st}x{width_st} stitches...")
        
        # Pre-calculate stitch positions - exclude background and transparent areas
        is_background = np.all(color_grid == BACKGROUND_COLOR, axis=2)
        
        if alpha_grid is not None:
            # Use alpha channel to detect transparent areas
            is_transparent = alpha_grid == 0
        else:
            # Fallback: no transparency
            is_transparent = np.zeros((height_st, width_st), dtype=bool)
        
        non_bg_positions = np.where(~(is_background | is_transparent))
        total_stitches = len(non_bg_positions[0])
        transparent_count = np.sum(is_transparent)
        print(f"Rendering {total_stitches} visible stitches (excluding {np.sum(is_background)} background and {transparent_count} transparent areas)")
        
        # Render with progress feedback for large images
        for idx, (i, j) in enumerate(zip(non_bg_positions[0], non_bg_positions[1])):
            if idx % 1000 == 0 and total_stitches > 5000:
                print(f"Progress: {idx}/{total_stitches} stitches ({idx/total_stitches*100:.1f}%)")
            
            color = tuple(color_grid[i, j])
            self.draw_knit_stitch(surface, j, i, color)
    
    def draw_knit_stitch(self, surface, col, row, color):
        """
        Draw a realistic knit stitch that looks like an interlocked loop
        """
        import random
        
        # Calculate position with slight row offset for realistic knit pattern
        x_base = col * STITCH_PX
        y_base = row * STITCH_PX
        
        # Add slight horizontal offset for alternating rows to create realistic knit pattern
        row_offset = (STITCH_PX // 6) if row % 2 == 1 else 0
        x_center = x_base + STITCH_PX // 2 + row_offset
        y_center = y_base + STITCH_PX // 2
        
        # Stitch dimensions - make them overlap slightly for continuous appearance
        stitch_width = int(STITCH_PX * 1.1)  # Slightly larger than grid for overlap
        stitch_height = int(STITCH_PX * 0.8)  # Taller for better coverage
        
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
        
        # 5. Draw connecting threads to adjacent stitches for interlocking effect
        thread_color = midtone_color
        thread_thickness = max(1, STITCH_PX // 15)
        
        # Horizontal connections (to left and right stitches) - reduced since stitches now overlap
        if col > 0:  # Connect to left stitch
            start_x = x_center - stitch_width//3  # Shorter connection due to overlap
            end_x = x_center - STITCH_PX//3
            thread_y = y_center
            pygame.draw.line(surface, thread_color, (start_x, thread_y), (end_x, thread_y), thread_thickness)

        # Add right-side connection for better horizontal continuity
        start_x = x_center + stitch_width//3
        end_x = x_center + STITCH_PX//3
        thread_y = y_center
        pygame.draw.line(surface, thread_color, (start_x, thread_y), (end_x, thread_y), thread_thickness)
        
        # Vertical interlocking with row above/below - enhanced for better continuity
        if row > 0:  # Connect to stitch above
            thread_start_y = y_center - stitch_height//3  # Start closer to center
            thread_end_y = y_center - STITCH_PX//4  # Shorter connection
            pygame.draw.line(surface, thread_color, (x_center, thread_start_y), (x_center, thread_end_y), thread_thickness)

        # Add connection to stitch below for better vertical continuity
        if row < 999:  # Arbitrary large number to avoid edge issues
            thread_start_y = y_center + stitch_height//3
            thread_end_y = y_center + STITCH_PX//4
            pygame.draw.line(surface, thread_color, (x_center, thread_start_y), (x_center, thread_end_y), thread_thickness)

    # Sharpening removed - vector files are already sharp
    
    # Pre-processing methods removed - not needed for vector files
    
    # Color enhancement removed - vector files have perfect colors

    def reduce_quantization_noise(self, quantized_img, color_mapping):
        """
        Optimized noise reduction using vectorized operations and morphological filters
        """
        print("Applying noise reduction (optimized)...")
        
        # Step 1: Fast median filter (vectorized)
        filtered = np.zeros_like(quantized_img)
        for channel in range(3):
            filtered[:, :, channel] = median_filter(quantized_img[:, :, channel], size=3)
        
        # Step 2: Vectorized color quantization
        allowed_colors = np.array(list(color_mapping.values()) + [BACKGROUND_COLOR, TRANSPARENT_COLOR])
        result = self._fast_color_quantization(filtered, allowed_colors)
        
        # Step 3: Fast morphological operations instead of slow connected components
        result = self._fast_morphological_cleanup(result, allowed_colors)
        
        print("Noise reduction complete.")
        return result
    
    def _fast_color_quantization(self, image, allowed_colors):
        """
        Vectorized color quantization - much faster than pixel-by-pixel
        """
        h, w = image.shape[:2]
        result = np.zeros_like(image)
        
        # Reshape for vectorized operations
        pixels = image.reshape(-1, 3).astype(np.float32)
        
        # Calculate distances to all allowed colors at once
        distances = np.linalg.norm(
            pixels[:, np.newaxis, :] - allowed_colors[np.newaxis, :, :], 
            axis=2
        )
        
        # Find closest color indices
        closest_indices = np.argmin(distances, axis=1)
        
        # Map to closest colors
        quantized_pixels = allowed_colors[closest_indices]
        
        return quantized_pixels.reshape(h, w, 3).astype(np.uint8)
    
    def _quantize_to_stock_colors_rgba(self, image_rgba, allowed_colors):
        """
        Quantize RGBA image so ALL pixels use only the exact allowed stock colors
        This eliminates any color variations and ensures perfect color accuracy
        """
        h, w = image_rgba.shape[:2]
        result = np.copy(image_rgba)
        
        # Convert allowed colors to numpy array for vectorized operations
        allowed_colors_array = np.array(allowed_colors, dtype=np.float32)
        
        # Get RGB channels (ignore alpha for now)
        rgb_pixels = image_rgba[:, :, :3].reshape(-1, 3).astype(np.float32)
        alpha_pixels = image_rgba[:, :, 3].reshape(-1)
        
        # Only quantize non-transparent pixels
        opaque_mask = alpha_pixels > 0
        if not np.any(opaque_mask):
            return result
            
        opaque_pixels = rgb_pixels[opaque_mask]
        
        # Calculate distances to all allowed colors at once
        distances = np.linalg.norm(
            opaque_pixels[:, np.newaxis, :] - allowed_colors_array[np.newaxis, :, :], 
            axis=2
        )
        
        # Find closest color indices
        closest_indices = np.argmin(distances, axis=1)
        
        # Map to closest allowed colors
        quantized_opaque = allowed_colors_array[closest_indices].astype(np.uint8)
        
        # Update only the opaque pixels
        rgb_pixels[opaque_mask] = quantized_opaque
        
        # Reshape back and update result
        result[:, :, :3] = rgb_pixels.reshape(h, w, 3)
        
        return result
    
    def _quantize_image_to_colors(self, image, allowed_colors):
        """Quantize RGB image to use only the specified colors"""
        h, w = image.shape[:2]
        
        # Convert allowed colors to numpy array for vectorized operations
        allowed_colors_array = np.array(allowed_colors, dtype=np.float32)
        
        # Reshape image for vectorized processing
        pixels = image.reshape(-1, 3).astype(np.float32)
        
        # Calculate distances to all allowed colors at once
        distances = np.linalg.norm(
            pixels[:, np.newaxis, :] - allowed_colors_array[np.newaxis, :, :], 
            axis=2
        )
        
        # Find closest color indices
        closest_indices = np.argmin(distances, axis=1)
        
        # Map to closest allowed colors
        quantized_pixels = allowed_colors_array[closest_indices].astype(np.uint8)
        
        return quantized_pixels.reshape(h, w, 3)
    
    def _fast_morphological_cleanup(self, image, allowed_colors):
        """
        Fast morphological operations to remove small regions
        """
        result = np.copy(image)
        
        # Apply morphological operations to each unique color separately
        for i, color in enumerate(allowed_colors):
            if i % 2 == 0:  # Progress for many colors
                print(f"Cleaning color {i+1}/{len(allowed_colors)}")
            
            # Create binary mask for this color
            mask = np.all(image == color, axis=-1)
            
            # Skip if color not present
            if not np.any(mask):
                continue
            
            # Apply morphological opening (removes small objects)
            # Then closing (fills small holes) - use smaller kernels for speed
            kernel = np.ones((2, 2))  # Smaller kernel for speed
            cleaned_mask = binary_opening(mask, structure=kernel)
            cleaned_mask = binary_closing(cleaned_mask, structure=kernel)
            
            # Apply the cleaned mask
            result[cleaned_mask] = color
        
        return result
    
    def draw_3d_fender_preview(self):
        """Draw 3D cylindrical fender preview with cover and fenders"""
        self.canvas.delete("all")
        
        # Get model dimensions
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]  # width=circumference, height=height
        
        # Get selected colors
        fender_color_name = self.fender_color_var.get()
        cover_color_name = self.cover_color_var.get()
        
        try:
            fender_color = STOCK_COLORS[STOCK_NAMES.index(fender_color_name)]
            cover_color = STOCK_COLORS[STOCK_NAMES.index(cover_color_name)]
        except ValueError:
            fender_color = (0, 0, 0)  # Default to black
            cover_color = (128, 128, 128)  # Default to gray
        
        # Calculate 3D dimensions
        cover_circumference = phys_w
        cover_height = phys_h
        cover_diameter = cover_circumference / math.pi
        cover_radius = cover_diameter / 2
        
        # Fender dimensions (0.125" less diameter)
        fender_diameter = cover_diameter - 0.125
        fender_radius = fender_diameter / 2
        
        # Canvas dimensions and scaling
        canvas_width = CANVAS_PX_WIDTH
        canvas_height = int(400)  # Fixed height for 3D view
        self.canvas.config(height=canvas_height)
        
        # 3D projection parameters
        scale_factor = min(canvas_width / (cover_diameter * 1.5), canvas_height / (cover_height * 1.5))
        center_x = canvas_width // 2
        center_y = canvas_height // 2
        
        # Draw the cylinder (cover) in 3D perspective
        self.draw_cylinder_3d(center_x, center_y, cover_radius * scale_factor, 
                             cover_height * scale_factor, cover_color)
        
        # Draw top fender (half-sphere)
        top_fender_y = center_y - (cover_height * scale_factor) // 2
        self.draw_hemisphere_3d(center_x, top_fender_y, fender_radius * scale_factor, 
                               fender_color, top=True)
        
        # Draw bottom fender (half-sphere) 
        bottom_fender_y = center_y + (cover_height * scale_factor) // 2
        self.draw_hemisphere_3d(center_x, bottom_fender_y, fender_radius * scale_factor, 
                               fender_color, top=False)
        
        # Draw logo positioning area if image is loaded
        if self.img_rgb is not None:
            self.draw_logo_preview_3d(center_x, center_y, cover_radius * scale_factor, 
                                     cover_height * scale_factor)
    
    def draw_cylinder_3d(self, center_x, center_y, radius, height, color):
        """Draw a 3D cylinder representing the cover"""
        # Convert RGB to hex for tkinter
        hex_color = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'
        
        # Draw cylinder body (rectangle with curved edges)
        rect_x1 = center_x - radius
        rect_y1 = center_y - height // 2
        rect_x2 = center_x + radius  
        rect_y2 = center_y + height // 2
        
        # Main cylinder body
        self.canvas.create_rectangle(rect_x1, rect_y1, rect_x2, rect_y2, 
                                   fill=hex_color, outline="black", width=2, tags="cover")
        
        # Top ellipse (3D perspective)
        ellipse_height = radius // 3  # Perspective foreshortening
        self.canvas.create_oval(center_x - radius, rect_y1 - ellipse_height//2,
                               center_x + radius, rect_y1 + ellipse_height//2,
                               fill=hex_color, outline="black", width=2, tags="cover")
        
        # Bottom ellipse (3D perspective) 
        self.canvas.create_oval(center_x - radius, rect_y2 - ellipse_height//2,
                               center_x + radius, rect_y2 + ellipse_height//2,
                               fill=hex_color, outline="black", width=2, tags="cover")
    
    def draw_hemisphere_3d(self, center_x, center_y, radius, color, top=True):
        """Draw a 3D hemisphere representing the fender"""
        # Convert RGB to hex for tkinter
        hex_color = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'
        
        # Create gradient effect for 3D appearance
        darker_color = tuple(max(0, int(c * 0.7)) for c in color)
        darker_hex = f'#{darker_color[0]:02x}{darker_color[1]:02x}{darker_color[2]:02x}'
        
        if top:
            # Top hemisphere - draw as partial ellipse
            self.canvas.create_arc(center_x - radius, center_y - radius,
                                 center_x + radius, center_y + radius,
                                 start=0, extent=180, fill=hex_color, 
                                 outline="black", width=2, tags="fender")
            # Add shading
            self.canvas.create_arc(center_x - radius//2, center_y - radius//2,
                                 center_x + radius//2, center_y + radius//2,
                                 start=45, extent=90, fill=darker_hex, 
                                 outline="", tags="fender")
        else:
            # Bottom hemisphere - draw as partial ellipse
            self.canvas.create_arc(center_x - radius, center_y - radius,
                                 center_x + radius, center_y + radius,
                                 start=180, extent=180, fill=hex_color,
                                 outline="black", width=2, tags="fender")
            # Add shading
            self.canvas.create_arc(center_x - radius//2, center_y - radius//2,
                                 center_x + radius//2, center_y + radius//2,
                                 start=225, extent=90, fill=darker_hex,
                                 outline="", tags="fender")
    
    def draw_logo_preview_3d(self, center_x, center_y, radius, height):
        """Draw logo positioning preview on the 3D cylinder surface"""
        if not hasattr(self, 'original_rect_coords') or not self.original_rect_coords:
            # Default logo size if not set
            logo_width = radius
            logo_height = height // 4
            x1 = center_x - logo_width // 2
            y1 = center_y - logo_height // 2
            x2 = center_x + logo_width // 2
            y2 = center_y + logo_height // 2
            
            self.rect = self.canvas.create_rectangle(x1, y1, x2, y2, 
                                                   outline="white", width=3, 
                                                   dash=(5, 3), tags="logo")
            self.original_rect_coords = (x1, y1, x2, y2)
        else:
            # Use existing coordinates but adjust for 3D view
            orig_x1, orig_y1, orig_x2, orig_y2 = self.original_rect_coords
            
            # Scale to fit on cylinder surface
            logo_w = orig_x2 - orig_x1
            logo_h = orig_y2 - orig_y1
            
            # Position on cylinder (adjust for perspective)
            surface_x = center_x
            surface_y = center_y
            
            # Apply current transformations
            scale_factor = self.scale_var.get() if hasattr(self, 'scale_var') else 1.0
            scaled_w = logo_w * scale_factor
            scaled_h = logo_h * scale_factor
            
            x1 = surface_x - scaled_w // 2
            y1 = surface_y - scaled_h // 2
            x2 = surface_x + scaled_w // 2
            y2 = surface_y + scaled_h // 2
            
            self.rect = self.canvas.create_rectangle(x1, y1, x2, y2,
                                                   outline="white", width=3,
                                                   dash=(5, 3), tags="logo")
    
    def preview_3d_render(self):
        """Generate high-quality 3D render preview in a new window"""
        if self.img_rgb is None or self.rect is None:
            messagebox.showwarning("No Design", "Please load an SVG file and position your logo first.")
            return
        
        # Check if color assignments are made
        if not hasattr(self, 'color_assignments') or not self.color_assignments:
            messagebox.showwarning("No Colors", "Please assign colors to your design first.")
            return
        
        # Create new window for 3D preview
        preview_window = tk.Toplevel(self)
        preview_window.title("3D Fender Cover Preview")
        preview_window.geometry("800x900")
        preview_window.configure(bg="lightgray")
        
        # Title
        title_label = tk.Label(preview_window, text="3D Rendered Fender Cover Preview", 
                              font=("Arial", 16, "bold"), bg="lightgray")
        title_label.pack(pady=10)
        
        # Model info
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        info_text = f"Model: {model} • Dimensions: {phys_w:.1f}\" × {phys_h:.1f}\" • Colors: {self.fender_color_var.get()} fender, {self.cover_color_var.get()} cover"
        info_label = tk.Label(preview_window, text=info_text, font=("Arial", 10), bg="lightgray")
        info_label.pack(pady=(0,10))
        
        # Create high-quality 3D render using pygame
        render_surface = self.create_high_quality_render()
        
        # Convert pygame surface to PIL Image for tkinter
        if render_surface:
            pygame_image = pygame.surfarray.array3d(render_surface)
            pygame_image = pygame_image.swapaxes(0, 1)  # Fix orientation
            
            from PIL import Image, ImageTk
            pil_image = Image.fromarray(pygame_image)
            tk_image = ImageTk.PhotoImage(pil_image)
            
            # Display the rendered image
            image_label = tk.Label(preview_window, image=tk_image, bg="lightgray")
            image_label.image = tk_image  # Keep reference
            image_label.pack(pady=10)
            
            # Save button
            def save_render():
                from tkinter import filedialog
                save_path = filedialog.asksaveasfilename(
                    defaultextension=".png",
                    filetypes=[("PNG files", "*.png"), ("All files", "*.*")],
                    title="Save 3D Render"
                )
                if save_path:
                    pygame.image.save(render_surface, save_path)
                    messagebox.showinfo("Saved", f"3D render saved to: {save_path}")
            
            save_button = tk.Button(preview_window, text="Save Render", command=save_render,
                                   bg="green", fg="white", font=("Arial", 10, "bold"))
            save_button.pack(pady=10)
        
        # Close button
        close_button = tk.Button(preview_window, text="Close", command=preview_window.destroy,
                                bg="gray", fg="white", font=("Arial", 10))
        close_button.pack(pady=10)
    
    def create_high_quality_render(self):
        """Create high-quality 3D render similar to Fusion 360 quality"""
        # Get model dimensions and colors
        model = self.model_var.get()
        phys_w, phys_h = FENDER_MODELS[model]
        
        try:
            fender_color = STOCK_COLORS[STOCK_NAMES.index(self.fender_color_var.get())]
            cover_color = STOCK_COLORS[STOCK_NAMES.index(self.cover_color_var.get())]
        except ValueError:
            fender_color = (0, 0, 0)
            cover_color = (128, 128, 128)
        
        # Calculate 3D dimensions
        cover_circumference = phys_w
        cover_diameter = cover_circumference / math.pi
        cover_radius = cover_diameter / 2
        cover_height = phys_h
        fender_radius = (cover_diameter - 0.125) / 2
        
        # High-resolution rendering (2x for quality)
        render_width = 600
        render_height = 800
        
        pygame.init()
        surface = pygame.Surface((render_width, render_height), pygame.SRCALPHA)
        
        # Set background to light gray like Fusion
        surface.fill((240, 240, 245))
        
        # 3D projection setup
        scale_factor = min(render_width / (cover_diameter * 1.5), render_height / (cover_height * 1.5))
        center_x = render_width // 2
        center_y = render_height // 2
        
        pixel_radius = cover_radius * scale_factor
        pixel_height = cover_height * scale_factor
        fender_pixel_radius = fender_radius * scale_factor
        
        # Debug info
        print(f"3D Render Debug:")
        print(f"  Cover: radius={pixel_radius:.1f}px, height={pixel_height:.1f}px")
        print(f"  Fender: radius={fender_pixel_radius:.1f}px")
        print(f"  Center: ({center_x}, {center_y})")
        
        # Draw realistic 3D fender cover
        self.draw_realistic_fender_cover(surface, center_x, center_y, 
                                       pixel_radius, pixel_height, fender_pixel_radius,
                                       cover_color, fender_color)
        
        # Add knit texture with logo
        self.add_knit_logo_to_render(surface, center_x, center_y, pixel_radius, pixel_height)
        
        return surface
    
    def draw_realistic_fender_cover(self, surface, center_x, center_y, radius, height, fender_radius, cover_color, fender_color):
        """Draw realistic 3D fender cover as cylinder with rounded caps (pill shape)"""
        
        # Create realistic color gradients
        def create_gradient_color(base_color, factor):
            return tuple(max(0, min(255, int(c * factor))) for c in base_color)
        
        # Cover colors (cylinder body)
        cover_light = create_gradient_color(cover_color, 1.3)
        cover_mid = cover_color
        cover_dark = create_gradient_color(cover_color, 0.7)
        cover_shadow = create_gradient_color(cover_color, 0.5)
        
        # Fender colors (end caps)  
        fender_light = create_gradient_color(fender_color, 1.3)
        fender_mid = fender_color
        fender_dark = create_gradient_color(fender_color, 0.7)
        fender_shadow = create_gradient_color(fender_color, 0.5)
        
        # Calculate dimensions
        cylinder_top = center_y - height // 2
        cylinder_bottom = center_y + height // 2
        
        # Draw the complete fender cover as one integrated shape
        self.draw_pill_shape(surface, center_x, center_y, radius, fender_radius, height,
                            cover_light, cover_mid, cover_dark, cover_shadow,
                            fender_light, fender_mid, fender_dark, fender_shadow)
    
    def draw_pill_shape(self, surface, center_x, center_y, cover_radius, fender_radius, height,
                       cover_light, cover_mid, cover_dark, cover_shadow,
                       fender_light, fender_mid, fender_dark, fender_shadow):
        """Draw a pill-shaped fender cover (cylinder with rounded caps)"""
        
        # Calculate positions
        cylinder_top = center_y - height // 2
        cylinder_bottom = center_y + height // 2
        
        # 1. Draw the main cylinder body (cover color)
        cylinder_rect = pygame.Rect(center_x - cover_radius, cylinder_top, 
                                   cover_radius * 2, height)
        
        # Draw cylinder with horizontal gradient (simulating cylindrical lighting)
        for x in range(int(cover_radius * 2)):
            # Calculate lighting based on horizontal position
            pos_ratio = x / (cover_radius * 2)  # 0 to 1
            light_factor = 0.5 + 0.4 * math.sin(pos_ratio * math.pi)  # Cylindrical lighting
            
            if light_factor > 0.8:
                color = cover_light
            elif light_factor > 0.6:
                blend = (light_factor - 0.6) / 0.2
                color = tuple(int(cover_light[j] * blend + cover_mid[j] * (1 - blend)) for j in range(3))
            elif light_factor > 0.3:
                blend = (light_factor - 0.3) / 0.3  
                color = tuple(int(cover_mid[j] * blend + cover_dark[j] * (1 - blend)) for j in range(3))
            else:
                color = cover_shadow
            
            # Draw vertical line for this x position
            line_x = center_x - cover_radius + x
            pygame.draw.line(surface, color, (line_x, cylinder_top), (line_x, cylinder_bottom), 2)
        
        # 2. Draw top fender cap (rounded end)
        top_cap_center = cylinder_top
        self.draw_rounded_cap(surface, center_x, top_cap_center, fender_radius,
                             fender_light, fender_mid, fender_dark, fender_shadow, 
                             facing_up=True)
        
        # 3. Draw bottom fender cap (rounded end)
        bottom_cap_center = cylinder_bottom
        self.draw_rounded_cap(surface, center_x, bottom_cap_center, fender_radius,
                             fender_light, fender_mid, fender_dark, fender_shadow,
                             facing_up=False)
        
        # 4. Add edge definition
        # Left and right edges of cylinder
        pygame.draw.line(surface, cover_shadow, 
                        (center_x - cover_radius, cylinder_top), 
                        (center_x - cover_radius, cylinder_bottom), 2)
        pygame.draw.line(surface, cover_shadow,
                        (center_x + cover_radius, cylinder_top),
                        (center_x + cover_radius, cylinder_bottom), 2)
    
    def draw_rounded_cap(self, surface, center_x, center_y, radius, 
                        light_color, mid_color, dark_color, shadow_color, facing_up=True):
        """Draw a rounded cap (hemisphere) that looks like the end of a pill"""
        
        # Draw the rounded cap using filled ellipses stacked vertically
        cap_height = int(radius * 0.6)  # Height of the rounded cap
        
        if facing_up:
            # Top cap - curves upward
            for i in range(cap_height):
                # Calculate ellipse width based on height (circular arc)
                height_ratio = i / cap_height
                ellipse_width = int(radius * math.sqrt(1 - (height_ratio * height_ratio)))
                
                # Calculate lighting (top is lighter)
                light_factor = 1.0 - (height_ratio * 0.6)  # Range from 1.0 to 0.4
                
                if light_factor > 0.8:
                    color = light_color
                elif light_factor > 0.6:
                    blend = (light_factor - 0.6) / 0.2
                    color = tuple(int(light_color[j] * blend + mid_color[j] * (1 - blend)) for j in range(3))
                elif light_factor > 0.4:
                    blend = (light_factor - 0.4) / 0.2
                    color = tuple(int(mid_color[j] * blend + dark_color[j] * (1 - blend)) for j in range(3))
                else:
                    color = shadow_color
                
                # Draw ellipse layer
                y_pos = center_y - i
                ellipse_rect = pygame.Rect(center_x - ellipse_width, y_pos - 1, 
                                         ellipse_width * 2, 3)
                pygame.draw.ellipse(surface, color, ellipse_rect)
        else:
            # Bottom cap - curves downward
            for i in range(cap_height):
                # Calculate ellipse width based on height (circular arc)
                height_ratio = i / cap_height
                ellipse_width = int(radius * math.sqrt(1 - (height_ratio * height_ratio)))
                
                # Calculate lighting (bottom gets darker)
                light_factor = 0.8 - (height_ratio * 0.4)  # Range from 0.8 to 0.4
                
                if light_factor > 0.7:
                    color = mid_color
                elif light_factor > 0.5:
                    blend = (light_factor - 0.5) / 0.2
                    color = tuple(int(mid_color[j] * blend + dark_color[j] * (1 - blend)) for j in range(3))
                else:
                    color = shadow_color
                
                # Draw ellipse layer
                y_pos = center_y + i
                ellipse_rect = pygame.Rect(center_x - ellipse_width, y_pos - 1,
                                         ellipse_width * 2, 3)
                pygame.draw.ellipse(surface, color, ellipse_rect)
    
    def add_knit_logo_to_render(self, surface, center_x, center_y, radius, height):
        """Add the knit texture logo to the 3D render"""
        if not self.rect or not self.img_rgb.size:
            return
        
        # Get logo positioning from UI
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        logo_width = x2 - x1
        logo_height = y2 - y1
        
        # Scale logo to fit on cylinder surface
        logo_scale = min(radius * 1.5 / logo_width, height * 0.8 / logo_height)
        scaled_width = int(logo_width * logo_scale)
        scaled_height = int(logo_height * logo_scale)
        
        # Position logo on cylinder center
        logo_x = center_x - scaled_width // 2
        logo_y = center_y - scaled_height // 2
        
        # Process the logo with current color assignments
        logo_surface = self.create_logo_surface(scaled_width, scaled_height)
        if logo_surface:
            surface.blit(logo_surface, (logo_x, logo_y))
    
    def create_logo_surface(self, width, height):
        """Create pygame surface with the processed logo"""
        try:
            # Process image similar to main process method but for preview
            processed_img = self.process_logo_for_preview()
            if processed_img is None:
                return None
            
            # Resize to target dimensions
            from scipy.ndimage import zoom
            zoom_factors = (height / processed_img.shape[0], width / processed_img.shape[1], 1)
            resized_img = zoom(processed_img, zoom_factors, order=0)
            
            # Create pygame surface
            logo_surface = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame_array = pygame.surfarray.pixels3d(logo_surface)
            pygame_array[:, :] = resized_img.swapaxes(0, 1)[:width, :height]
            del pygame_array
            
            return logo_surface
        except Exception as e:
            print(f"Error creating logo surface: {e}")
            return None
    
    def process_logo_for_preview(self):
        """Process the logo with current color assignments for preview"""
        if not hasattr(self, 'selected_vector_colors') or not self.selected_vector_colors:
            return None
        
        # Get color mappings
        mapping = {}
        for group, var in self.color_assignments.items():
            name = var.get()
            if name == 'Remove':
                mapping[group] = None
            else:
                try:
                    idx = STOCK_NAMES.index(name)
                    mapping[group] = STOCK_COLORS[idx]
                except ValueError:
                    mapping[group] = BACKGROUND_COLOR
        
        # Process image similar to main process method
        h, w = self.img_rgb.shape[:2]
        if self.img_rgb.shape[2] == 4:
            processed_rgba = np.copy(self.img_rgb)
        else:
            processed_rgba = np.zeros((h, w, 4), dtype=np.uint8)
            processed_rgba[:, :, :3] = self.img_rgb
            processed_rgba[:, :, 3] = 255
        
        # Apply color mappings
        for vector_color in self.selected_vector_colors:
            if tuple(vector_color) in mapping:
                user_selected_color = mapping[tuple(vector_color)]
                
                # Find pixels matching the vector color
                color_tolerance = 10
                color_diff = np.abs(processed_rgba[:, :, :3].astype(int) - np.array(vector_color).astype(int))
                region_mask = np.all(color_diff <= color_tolerance, axis=-1) & (processed_rgba[:, :, 3] > 0)
                
                if user_selected_color is None:
                    processed_rgba[region_mask] = [0, 0, 0, 0]  # Transparent
                else:
                    processed_rgba[region_mask] = [*user_selected_color, 255]
        
        return processed_rgba[:, :, :3]  # Return RGB only
    
    # Color change event handlers (removed 3D preview calls)
    def on_fender_color_change(self, event=None):
        """Called when fender color selection changes"""
        pass  # Colors will be used in 3D preview generation
    
    def on_cover_color_change(self, event=None):
        """Called when cover color selection changes"""
        pass  # Colors will be used in 3D preview generation
    
    # Old slow methods removed - replaced with optimized versions above
    
    # Legacy V-stitch methods removed - replaced with realistic knit stitch rendering

if __name__ == "__main__":
    App().mainloop()
