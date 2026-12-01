"""
Character and Reference Block Calibration Tool

Simple workflow:
1. Run script in terminal
2. Switch to game during countdown (terminal)
3. Auto-screenshot captures screen (terminal)
4. UI window opens - drag crop box for character
5. UI window opens - drag crop box for reference block
6. Done - both images saved (terminal output)
"""

import tkinter as tk
from PIL import Image, ImageTk
import mss
import time
from pathlib import Path


class SquareCropTool:
    def __init__(self, root, screenshot_image, crop_name, next_callback=None):
        self.root = root
        self.crop_name = crop_name
        self.next_callback = next_callback
        
        # Use the screenshot image directly
        self.original_image = screenshot_image
        self.display_scale = 1.0
        self.setup_display_image()
        
        # Crop state
        self.crop_size = 100  # Starting size
        self.crop_x = 50
        self.crop_y = 50
        self.dragging = False
        self.resizing = False
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.handle_size = 10
        
        self.setup_ui()
        
    def setup_display_image(self):
        """Scale image to fit screen while maintaining aspect ratio"""
        screen_width = self.root.winfo_screenwidth() - 100
        screen_height = self.root.winfo_screenheight() - 200
        
        img_width, img_height = self.original_image.size
        
        # Calculate scale to fit screen
        scale_x = screen_width / img_width
        scale_y = screen_height / img_height
        self.display_scale = min(scale_x, scale_y, 1.0)
        
        new_width = int(img_width * self.display_scale)
        new_height = int(img_height * self.display_scale)
        
        self.display_image = self.original_image.resize(
            (new_width, new_height), 
            Image.Resampling.LANCZOS
        )
        
    def setup_ui(self):
        """Create the UI components"""
        self.root.title(f"Calibrate: {self.crop_name}")
        
        # Instructions
        instructions = tk.Label(
            self.root,
            text=f"Crop {self.crop_name} - Drag box to move | Drag corner to resize",
            font=("Arial", 11),
            padx=10,
            pady=10
        )
        instructions.pack()
        
        # Canvas for image and crop overlay
        self.canvas = tk.Canvas(
            self.root,
            width=self.display_image.width,
            height=self.display_image.height,
            cursor="cross"
        )
        self.canvas.pack(padx=10, pady=10)
        
        # Display image
        self.photo = ImageTk.PhotoImage(self.display_image)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        
        # Crop rectangle and handles
        self.crop_rect = self.canvas.create_rectangle(
            0, 0, 0, 0,
            outline="red",
            width=2
        )
        self.resize_handle = self.canvas.create_rectangle(
            0, 0, 0, 0,
            fill="red",
            outline="white",
            width=1
        )
        
        # Initial crop position (centered)
        self.crop_x = (self.display_image.width - self.crop_size) // 2
        self.crop_y = (self.display_image.height - self.crop_size) // 2
        self.draw_crop()
        
        # Bind mouse events
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        
        # Buttons
        button_frame = tk.Frame(self.root)
        button_frame.pack(pady=10)
        
        save_btn = tk.Button(
            button_frame,
            text="Save & Continue",
            command=self.save_crop,
            font=("Arial", 12),
            bg="#4CAF50",
            fg="white",
            padx=20,
            pady=10,
            cursor="hand2"
        )
        save_btn.pack(side=tk.LEFT, padx=5)
        
        cancel_btn = tk.Button(
            button_frame,
            text="Cancel",
            command=lambda: (print("\n✗ Calibration cancelled"), self.root.destroy()),
            font=("Arial", 12),
            padx=20,
            pady=10,
            cursor="hand2"
        )
        cancel_btn.pack(side=tk.LEFT, padx=5)
        
        # Also bind Enter key to save
        self.root.bind('<Return>', lambda e: self.save_crop())
        
    def draw_crop(self):
        """Update the crop rectangle and resize handle"""
        x1 = self.crop_x
        y1 = self.crop_y
        x2 = x1 + self.crop_size
        y2 = y1 + self.crop_size
        
        self.canvas.coords(self.crop_rect, x1, y1, x2, y2)
        
        handle_x1 = x2 - self.handle_size
        handle_y1 = y2 - self.handle_size
        self.canvas.coords(
            self.resize_handle,
            handle_x1, handle_y1,
            x2, y2
        )
        
    def is_on_handle(self, x, y):
        """Check if mouse is on the resize handle"""
        handle_x = self.crop_x + self.crop_size
        handle_y = self.crop_y + self.crop_size
        
        return (abs(x - handle_x) <= self.handle_size and 
                abs(y - handle_y) <= self.handle_size)
    
    def is_in_crop(self, x, y):
        """Check if mouse is inside the crop area"""
        return (self.crop_x <= x <= self.crop_x + self.crop_size and
                self.crop_y <= y <= self.crop_y + self.crop_size)
    
    def on_mouse_down(self, event):
        """Handle mouse button press"""
        if self.is_on_handle(event.x, event.y):
            self.resizing = True
            self.canvas.config(cursor="sizing")
        elif self.is_in_crop(event.x, event.y):
            self.dragging = True
            self.drag_start_x = event.x - self.crop_x
            self.drag_start_y = event.y - self.crop_y
            self.canvas.config(cursor="fleur")
            
    def on_mouse_drag(self, event):
        """Handle mouse drag"""
        if self.resizing:
            new_size = min(
                event.x - self.crop_x,
                event.y - self.crop_y
            )
            max_size = min(
                self.display_image.width - self.crop_x,
                self.display_image.height - self.crop_y
            )
            self.crop_size = max(20, min(new_size, max_size))
            self.draw_crop()
            
        elif self.dragging:
            new_x = event.x - self.drag_start_x
            new_y = event.y - self.drag_start_y
            
            new_x = max(0, min(new_x, self.display_image.width - self.crop_size))
            new_y = max(0, min(new_y, self.display_image.height - self.crop_size))
            
            self.crop_x = new_x
            self.crop_y = new_y
            self.draw_crop()
            
    def on_mouse_up(self, event):
        """Handle mouse button release"""
        self.dragging = False
        self.resizing = False
        self.canvas.config(cursor="cross")
        
    def save_crop(self):
        """Save the cropped image"""
        try:
            scale_factor = 1.0 / self.display_scale
            
            orig_x = int(self.crop_x * scale_factor)
            orig_y = int(self.crop_y * scale_factor)
            orig_size = int(self.crop_size * scale_factor)
            
            cropped = self.original_image.crop((
                orig_x,
                orig_y,
                orig_x + orig_size,
                orig_y + orig_size
            ))
            
            assets_dir = Path(__file__).parent / "assets"
            assets_dir.mkdir(exist_ok=True)
            
            output_path = assets_dir / f"{self.crop_name.lower().replace(' ', '_')}_calibrated.png"
            cropped.save(output_path, "PNG")
            
            print(f"✓ Saved {self.crop_name}: {output_path}")
            print(f"  Size: {orig_size}x{orig_size} pixels | Position: X={orig_x}, Y={orig_y}")
            
            # Destroy window first
            self.root.quit()
            self.root.destroy()
            
            # Then call next callback
            if self.next_callback:
                self.next_callback()
                
        except Exception as e:
            print(f"✗ Error saving crop: {e}")
            import traceback
            traceback.print_exc()


def countdown(seconds=5):
    """Terminal countdown"""
    print("\n" + "=" * 60)
    print("⏱  SWITCH TO YOUR GAME NOW!")
    print("=" * 60)
    print("\nMake sure both character and reference block are visible.")
    print(f"Auto-screenshot in: ", end="", flush=True)
    
    for i in range(seconds, 0, -1):
        print(f"{i}...", end="", flush=True)
        time.sleep(1)
    print("NOW!\n")


def capture_screenshot():
    """Capture the entire screen"""
    print("📸 Capturing screenshot...")
    
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        screenshot = sct.grab(monitor)
        
        img = Image.frombytes(
            "RGB",
            (screenshot.width, screenshot.height),
            screenshot.rgb
        )
        
        print(f"✓ Screenshot captured: {img.width}x{img.height} pixels\n")
        return img


class CalibrationWizard:
    def __init__(self):
        self.screenshot_left = None
        self.screenshot_right = None
        self.screenshot_block = None
        
    def start(self):
        """Start calibration"""
        print("=" * 60)
        print("CHARACTER & REFERENCE BLOCK CALIBRATION")
        print("=" * 60)
        
        # Step 1: Character LEFT
        print("\n[STEP 1/3] Character facing LEFT")
        print("Position your character facing LEFT in the game...")
        countdown(5)
        self.screenshot_left = capture_screenshot()
        
        if not self.screenshot_left:
            print("✗ Failed to capture screenshot.")
            return
        
        self.crop_character_left()
        
    def crop_character_left(self):
        """Open character LEFT crop UI"""
        print("[Step 1/3] Opening crop UI for Character FACING LEFT...")
        root = tk.Tk()
        SquareCropTool(
            root,
            self.screenshot_left,
            "Character Left",
            next_callback=self.prepare_character_right
        )
        root.mainloop()
        
    def prepare_character_right(self):
        """Prepare for character RIGHT screenshot"""
        print("\n" + "=" * 60)
        print("[STEP 2/3] Character facing RIGHT")
        print("=" * 60)
        print("\nNow turn your character to face RIGHT in the game...")
        countdown(5)
        self.screenshot_right = capture_screenshot()
        
        if not self.screenshot_right:
            print("✗ Failed to capture screenshot.")
            return
            
        self.crop_character_right()
        
    def crop_character_right(self):
        """Open character RIGHT crop UI"""
        print("[Step 2/3] Opening crop UI for Character FACING RIGHT...")
        root = tk.Tk()
        SquareCropTool(
            root,
            self.screenshot_right,
            "Character Right",
            next_callback=self.prepare_reference_block
        )
        root.mainloop()
        
    def prepare_reference_block(self):
        """Prepare for reference block screenshot"""
        print("\n" + "=" * 60)
        print("[STEP 3/3] Reference Block")
        print("=" * 60)
        print("\nMake sure the reference block is visible...")
        countdown(5)
        self.screenshot_block = capture_screenshot()
        
        if not self.screenshot_block:
            print("✗ Failed to capture screenshot.")
            return
            
        self.crop_reference()
        
    def crop_reference(self):
        """Open reference block crop UI"""
        print("[Step 3/3] Opening crop UI for Reference Block...")
        root = tk.Tk()
        SquareCropTool(
            root,
            self.screenshot_block,
            "Reference Block",
            next_callback=self.finish
        )
        root.mainloop()
        
    def finish(self):
        """Complete"""
        print("\n" + "=" * 60)
        print("✓ CALIBRATION COMPLETE!")
        print("=" * 60)
        print("\nSaved files:")
        print("  • assets/character_left_calibrated.png")
        print("  • assets/character_right_calibrated.png")
        print("  • assets/reference_block_calibrated.png")
        print("\nRun again anytime to overwrite.")
        print("=" * 60)


def main():
    """Run calibration wizard"""
    wizard = CalibrationWizard()
    wizard.start()


if __name__ == "__main__":
    main()
