"""
Automated Character Movement System

Integrates with the tracker to automatically move the character:
- A key = Move LEFT
- D key = Move RIGHT
- W key = JUMP
- Mouse Click = Click on block when CLOSE (within 150px)
- Holds each key for 1 second when moving
"""

import cv2
import numpy as np
import mss
from pathlib import Path
import time
from dataclasses import dataclass
from typing import Optional, List, Tuple
import math
import keyboard
import pyautogui


@dataclass
class Position:
    """Position with coordinates"""
    x: int
    y: int
    
    def distance_to(self, other: 'Position') -> float:
        """Calculate Euclidean distance to another position"""
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


class BlockTracker:
    """Tracks individual block detection state"""
    
    def __init__(self, position: Position):
        self.position = position
        self.last_seen = time.time()
        self.was_lost = False
        
    def update(self, position: Position):
        """Update block position"""
        self.position = position
        self.last_seen = time.time()


class AutoMoveTracker:
    """Real-time character tracker with automatic movement"""
    
    # Detection thresholds
    MATCH_THRESHOLD = 0.7
    LOST_TIMEOUT = 1.0
    
    # Movement guidance thresholds
    CLOSE_DISTANCE = 150
    HORIZONTAL_TOLERANCE = 20
    JUMP_HEIGHT_THRESHOLD = 50
    
    # Movement settings
    KEY_HOLD_DURATION = 0.2  # Hold keys for 1 second
    
    def __init__(self):
        self.assets_dir = Path(__file__).parent / "assets"
        
        # Load calibrated images
        self.character_left_template = self.load_template("character_left_calibrated.png")
        self.character_right_template = self.load_template("character_right_calibrated.png")
        self.block_template = self.load_template("reference_block_calibrated.png")
        
        # Detection state
        self.character_pos: Optional[Position] = None
        self.character_facing: str = "UNKNOWN"
        self.character_width: Optional[int] = None
        self.closest_block: Optional[BlockTracker] = None
        self.previous_distance: Optional[float] = None
        
        # Status tracking
        self.status = "SEARCHING"
        self.block_was_lost = False
        
        # Movement tracking
        self.current_direction = "---"
        self.last_move_time = 0
        self.last_click_time = 0
        self.click_cooldown = 0.5  # Wait 7 seconds between clicks (5s hold + 2s cooldown)
        
        # Screenshot tool
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[1]
        
        print("=" * 70)
        print("AUTOMATED CHARACTER MOVEMENT SYSTEM")
        print("=" * 70)
        print(f"Character LEFT template: {self.character_left_template.shape}")
        print(f"Character RIGHT template: {self.character_right_template.shape}")
        print(f"Block template: {self.block_template.shape}")
        print(f"Key hold duration: {self.KEY_HOLD_DURATION}s")
        print("=" * 70)
        print("\nControls:")
        print("  A = Move LEFT")
        print("  D = Move RIGHT")
        print("  W = JUMP")
        print("  MOUSE = Hold click on block for 5 seconds when CLOSE (< 150px)")
        print("\nPress Ctrl+C to stop")
        print("\n⚠️  IMPORTANT: Make sure your game window is active!")
        print("=" * 70)
        print("\nStarting in 3 seconds...")
        time.sleep(3)
        print("STARTING NOW!\n")
        
    def load_template(self, filename: str) -> np.ndarray:
        """Load calibrated template image"""
        path = self.assets_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}\nRun calibrate.py first!")
        
        img = cv2.imread(str(path))
        if img is None:
            raise ValueError(f"Failed to load image: {path}")
        
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    def capture_screen(self) -> np.ndarray:
        """Capture current screen"""
        screenshot = self.sct.grab(self.monitor)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    def detect_character(self, screen: np.ndarray) -> Tuple[Optional[Position], str, Optional[int]]:
        """Detect character and determine which direction they're facing"""
        
        left_results = self.detect_template_with_size(screen, self.character_left_template)
        right_results = self.detect_template_with_size(screen, self.character_right_template)
        
        if left_results and right_results:
            pos, width = left_results[0]
            return pos, "LEFT", width
        elif left_results:
            pos, width = left_results[0]
            return pos, "LEFT", width
        elif right_results:
            pos, width = right_results[0]
            return pos, "RIGHT", width
        else:
            return None, "UNKNOWN", None
    
    def detect_template_with_size(self, screen: np.ndarray, template: np.ndarray, 
                                  threshold: float = None) -> List[Tuple[Position, int]]:
        """Detect all instances of template and return position with template width"""
        if threshold is None:
            threshold = self.MATCH_THRESHOLD
        
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        
        h, w = template.shape
        results = []
        
        for pt in zip(*locations[::-1]):
            center_x = pt[0] + w // 2
            center_y = pt[1] + h // 2
            results.append((Position(center_x, center_y), w))
        
        return self.remove_duplicates_with_width(results, min_distance=w // 2)
    
    def remove_duplicates_with_width(self, results: List[Tuple[Position, int]], 
                                     min_distance: int = 20) -> List[Tuple[Position, int]]:
        """Remove duplicate detections that are too close"""
        if not results:
            return []
        
        filtered = []
        for pos, width in results:
            is_duplicate = False
            for existing_pos, _ in filtered:
                if pos.distance_to(existing_pos) < min_distance:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                filtered.append((pos, width))
        
        return filtered
    
    def detect_template(self, screen: np.ndarray, template: np.ndarray, 
                       threshold: float = None) -> List[Position]:
        """Detect all instances of template in screen"""
        if threshold is None:
            threshold = self.MATCH_THRESHOLD
        
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        
        h, w = template.shape
        positions = []
        
        for pt in zip(*locations[::-1]):
            center_x = pt[0] + w // 2
            center_y = pt[1] + h // 2
            positions.append(Position(center_x, center_y))
        
        return self.remove_duplicates(positions, min_distance=w // 2)
    
    def remove_duplicates(self, positions: List[Position], 
                         min_distance: int = 20) -> List[Position]:
        """Remove duplicate detections that are too close"""
        if not positions:
            return []
        
        filtered = []
        for pos in positions:
            is_duplicate = False
            for existing in filtered:
                if pos.distance_to(existing) < min_distance:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                filtered.append(pos)
        
        return filtered
    
    def find_closest_block(self, character_pos: Position, 
                          block_positions: List[Position]) -> Optional[Position]:
        """Find the closest block to the character"""
        if not block_positions:
            return None
        
        closest = min(block_positions, key=lambda b: character_pos.distance_to(b))
        return closest
    
    def calculate_movement_direction(self, character_pos: Position, 
                                     block_pos: Position, 
                                     distance: float) -> str:
        """Calculate recommended movement direction to reach the block"""
        
        if distance <= self.CLOSE_DISTANCE:
            return "CLOSE"
        
        horizontal_diff = block_pos.x - character_pos.x
        vertical_diff = character_pos.y - block_pos.y
        
        needs_jump = vertical_diff > self.JUMP_HEIGHT_THRESHOLD
        
        if abs(horizontal_diff) <= self.HORIZONTAL_TOLERANCE:
            horizontal_direction = None
        elif horizontal_diff > 0:
            horizontal_direction = "RIGHT"
        else:
            horizontal_direction = "LEFT"
        
        if needs_jump and horizontal_direction:
            return f"{horizontal_direction} + JUMP"
        elif needs_jump:
            return "JUMP"
        elif horizontal_direction:
            return horizontal_direction
        else:
            return "CLOSE"
    
    def execute_movement(self, direction: str):
        """Execute keyboard movement based on direction"""
        current_time = time.time()
        
        # Don't move if we just moved
        if current_time - self.last_move_time < self.KEY_HOLD_DURATION:
            return
        
        if direction == "CLOSE" or direction == "---":
            return
        
        try:
            if direction == "LEFT":
                print(f">>> MOVING: Pressing 'A' (LEFT) for {self.KEY_HOLD_DURATION}s")
                keyboard.press('a')
                time.sleep(self.KEY_HOLD_DURATION)
                keyboard.release('a')
                
            elif direction == "RIGHT":
                print(f">>> MOVING: Pressing 'D' (RIGHT) for {self.KEY_HOLD_DURATION}s")
                keyboard.press('d')
                time.sleep(self.KEY_HOLD_DURATION)
                keyboard.release('d')
                
            elif direction == "JUMP":
                print(f">>> MOVING: Pressing 'W' (JUMP) for {self.KEY_HOLD_DURATION}s")
                keyboard.press('w')
                time.sleep(self.KEY_HOLD_DURATION)
                keyboard.release('w')
                
            elif "LEFT + JUMP" in direction:
                print(f">>> MOVING: Pressing 'A+W' (LEFT+JUMP) for {self.KEY_HOLD_DURATION}s")
                keyboard.press('a')
                keyboard.press('w')
                time.sleep(self.KEY_HOLD_DURATION)
                keyboard.release('a')
                keyboard.release('w')
                
            elif "RIGHT + JUMP" in direction:
                print(f">>> MOVING: Pressing 'D+W' (RIGHT+JUMP) for {self.KEY_HOLD_DURATION}s")
                keyboard.press('d')
                keyboard.press('w')
                time.sleep(self.KEY_HOLD_DURATION)
                keyboard.release('d')
                keyboard.release('w')
            
            self.last_move_time = current_time
            
        except Exception as e:
            print(f"\n!!! ERROR pressing keys: {e} !!!")
            raise KeyboardInterrupt
    
    def click_on_block(self, block_pos: Position):
        """Click and hold mouse on the block position for 5 seconds"""
        current_time = time.time()
        
        # Don't click too frequently
        if current_time - self.last_click_time < self.click_cooldown:
            return
        
        try:
            print(f">>> CLICKING: Holding mouse at block position (X={block_pos.x}, Y={block_pos.y}) for 5 seconds...")
            
            # Move mouse to block position
            pyautogui.moveTo(block_pos.x, block_pos.y)
            
            # Hold mouse button down for 5 seconds
            pyautogui.mouseDown()
            time.sleep(2.5)
            pyautogui.mouseUp()
            
            print(f">>> Released mouse button")
            
            self.last_click_time = current_time
            
        except Exception as e:
            print(f"\n!!! ERROR clicking mouse: {e} !!!")
            # Make sure to release mouse button if error occurs
            try:
                pyautogui.mouseUp()
            except:
                pass
    
    def print_status(self, character_pos: Optional[Position],
                    block_pos: Optional[Position],
                    distance: Optional[float],
                    block_count: int,
                    direction: str):
        """Print current tracking status"""
        print("\033[F" * 12, end="")
        print("\033[K" * 12, end="")
        
        print("=" * 70)
        print(f"       AUTOMATED CHARACTER MOVEMENT SYSTEM")
        print("=" * 70)
        
        if character_pos:
            print(f"Character: FOUND ({self.character_facing})  (X={character_pos.x:4d}, Y={character_pos.y:4d})")
        else:
            print(f"Character: NOT DETECTED")
        
        if block_pos and distance is not None:
            print(f"Closest Block: FOUND  (X={block_pos.x:4d}, Y={block_pos.y:4d})")
            print(f"All Blocks Detected: {block_count}")
            print(f"Distance: {distance:.1f} px")
        else:
            print(f"Closest Block: NOT DETECTED")
            print(f"All Blocks Detected: {block_count}")
            print(f"Distance: ---")
        
        print("-" * 70)
        
        if character_pos and block_pos and distance is not None:
            if direction == "CLOSE":
                print(f"STATUS: CLOSE (Within {self.CLOSE_DISTANCE}px) - Clicking block!")
            else:
                print(f"DIRECTION: {direction}")
        else:
            if not character_pos:
                print(f"STATUS: SEARCHING (No character detected)")
            elif not block_pos:
                print(f"STATUS: SEARCHING (No blocks detected)")
        
        print("=" * 70)
        print()
    
    def run(self):
        """Main tracking and movement loop"""
        try:
            print("\n" * 11)
            
            while True:
                screen = self.capture_screen()
                
                # Detect character
                char_result = self.detect_character(screen)
                self.character_pos, self.character_facing, self.character_width = char_result
                character_found = self.character_pos is not None
                
                # Detect blocks
                block_positions = self.detect_template(screen, self.block_template)
                
                # Find closest block
                block_pos = None
                distance = None
                direction = "---"
                
                if self.character_pos and block_positions:
                    block_pos = self.find_closest_block(self.character_pos, block_positions)
                    distance = self.character_pos.distance_to(block_pos)
                    
                    if self.closest_block:
                        self.closest_block.update(block_pos)
                    else:
                        self.closest_block = BlockTracker(block_pos)
                    
                    # Calculate direction
                    direction = self.calculate_movement_direction(
                        self.character_pos, 
                        block_pos, 
                        distance
                    )
                    
                    # If close enough, click on the block instead of moving
                    if distance <= self.CLOSE_DISTANCE:
                        self.click_on_block(block_pos)
                    else:
                        # Execute movement
                        self.execute_movement(direction)
                
                # Print status
                self.print_status(
                    self.character_pos,
                    block_pos,
                    distance,
                    len(block_positions),
                    direction
                )
                
                # Small delay
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            print("\n\n" + "=" * 70)
            print("MOVEMENT SYSTEM STOPPED")
            print("=" * 70)
        finally:
            # Release all keys and mouse
            try:
                keyboard.release('a')
                keyboard.release('d')
                keyboard.release('w')
                pyautogui.mouseUp()  # Make sure mouse is released
            except:
                pass
            self.sct.close()


def main():
    """Run the automated movement system"""
    try:
        tracker = AutoMoveTracker()
        tracker.run()
    except FileNotFoundError as e:
        print(f"\n✗ Error: {e}")
        print("\nPlease run 'python calibrate.py' first to create calibrated images.")
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
