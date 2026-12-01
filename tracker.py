"""
Real-Time Character-to-Block Detection System

Continuously tracks:
- Character position using calibrated character image
- All visible blocks using calibrated reference block image
- Distance to closest block
- Status: FOUND, TRACKING, LOST, SEARCHING, REACQUIRED
"""

import cv2
import numpy as np
import mss
from pathlib import Path
import time
from dataclasses import dataclass
from typing import Optional, List, Tuple
import math


@dataclass
class Position:
    """Position with coordinates"""
    x: int
    y: int
    
    def distance_to(self, other: 'Position') -> float:
        """Calculate Euclidean distance to another position"""
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class DetectionResult:
    """Result of a detection operation"""
    found: bool
    position: Optional[Position]
    confidence: float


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
        

class RealtimeTracker:
    """Real-time character and block detection system"""
    
    # Detection thresholds
    MATCH_THRESHOLD = 0.7  # Minimum confidence for detection
    LOST_TIMEOUT = 1.0  # Seconds before marking as LOST
    
    # Movement guidance thresholds
    CLOSE_DISTANCE = 150  # Pixels - when to show CLOSE instead of direction
    HORIZONTAL_TOLERANCE = 20  # Pixels - tolerance to prevent direction flickering
    JUMP_HEIGHT_THRESHOLD = 50  # Pixels - vertical distance requiring jump (block above character)
    
    def __init__(self):
        self.assets_dir = Path(__file__).parent / "assets"
        
        # Load calibrated images
        self.character_left_template = self.load_template("character_left_calibrated.png")
        self.character_right_template = self.load_template("character_right_calibrated.png")
        self.block_template = self.load_template("reference_block_calibrated.png")
        
        # Detection state
        self.character_pos: Optional[Position] = None
        self.character_facing: str = "UNKNOWN"  # LEFT, RIGHT, or UNKNOWN
        self.character_width: Optional[int] = None  # Width of character template
        self.closest_block: Optional[BlockTracker] = None
        self.previous_distance: Optional[float] = None
        
        # Status tracking
        self.status = "SEARCHING"
        self.block_was_lost = False
        
        # Movement direction tracking
        self.current_direction = "---"
        self.previous_direction = "---"
        
        # Screenshot tool
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[1]  # Primary monitor
        
        print("=" * 70)
        print("REAL-TIME CHARACTER-TO-BLOCK DETECTION SYSTEM")
        print("=" * 70)
        print(f"Character LEFT template: {self.character_left_template.shape}")
        print(f"Character RIGHT template: {self.character_right_template.shape}")
        print(f"Block template: {self.block_template.shape}")
        print(f"Monitor: {self.monitor['width']}x{self.monitor['height']}")
        print(f"Match threshold: {self.MATCH_THRESHOLD}")
        print(f"Close distance: {self.CLOSE_DISTANCE} pixels")
        print(f"Jump threshold: {self.JUMP_HEIGHT_THRESHOLD} pixels")
        print("=" * 70)
        print("\nPress Ctrl+C to stop\n")
        
    def load_template(self, filename: str) -> np.ndarray:
        """Load calibrated template image"""
        path = self.assets_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}\nRun calibrate.py first!")
        
        img = cv2.imread(str(path))
        if img is None:
            raise ValueError(f"Failed to load image: {path}")
        
        # Convert to grayscale for matching
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    def capture_screen(self) -> np.ndarray:
        """Capture current screen"""
        screenshot = self.sct.grab(self.monitor)
        
        # Convert to numpy array
        img = np.array(screenshot)
        
        # Convert BGRA to BGR
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # Convert to grayscale for matching
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    def detect_character(self, screen: np.ndarray) -> Tuple[Optional[Position], str, Optional[int]]:
        """Detect character and determine which direction they're facing
        
        Returns: (Position, facing_direction, template_width)
        """
        
        # Try detecting character facing left
        left_results = self.detect_template_with_size(screen, self.character_left_template)
        
        # Try detecting character facing right
        right_results = self.detect_template_with_size(screen, self.character_right_template)
        
        # Determine which direction character is facing
        if left_results and right_results:
            # Both detected - shouldn't happen normally, take the one with better match
            # For now, prioritize left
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
        
        # Template matching
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        
        # Find all matches above threshold
        locations = np.where(result >= threshold)
        
        # Convert to positions (center of template) with width info
        h, w = template.shape
        results = []
        
        for pt in zip(*locations[::-1]):
            # Center of match
            center_x = pt[0] + w // 2
            center_y = pt[1] + h // 2
            results.append((Position(center_x, center_y), w))
        
        # Remove duplicates
        return self.remove_duplicates_with_width(results, min_distance=w // 2)
    
    def remove_duplicates_with_width(self, results: List[Tuple[Position, int]], 
                                     min_distance: int = 20) -> List[Tuple[Position, int]]:
        """Remove duplicate detections that are too close"""
        if not results:
            return []
        
        filtered = []
        for pos, width in results:
            # Check if too close to any already filtered position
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
        
        # Template matching
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        
        # Find all matches above threshold
        locations = np.where(result >= threshold)
        
        # Convert to positions (center of template)
        h, w = template.shape
        positions = []
        
        for pt in zip(*locations[::-1]):
            # Center of match
            center_x = pt[0] + w // 2
            center_y = pt[1] + h // 2
            positions.append(Position(center_x, center_y))
        
        # Remove duplicate detections (too close to each other)
        return self.remove_duplicates(positions, min_distance=w // 2)
    
    def remove_duplicates(self, positions: List[Position], 
                         min_distance: int = 20) -> List[Position]:
        """Remove duplicate detections that are too close"""
        if not positions:
            return []
        
        filtered = []
        for pos in positions:
            # Check if too close to any already filtered position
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
    
    def update_status(self, character_found: bool, block_found: bool, 
                     distance: Optional[float]):
        """Update tracking status"""
        if not character_found:
            self.status = "SEARCHING"
            return
        
        if not block_found:
            if self.closest_block and (time.time() - self.closest_block.last_seen) < self.LOST_TIMEOUT:
                self.status = "TRACKING"
            else:
                if self.status != "LOST":
                    self.block_was_lost = True
                self.status = "LOST"
            return
        
        # Character and block found
        if self.block_was_lost:
            self.status = "REACQUIRED"
            self.block_was_lost = False
        elif self.closest_block is None:
            self.status = "FOUND"
        else:
            self.status = "TRACKING"
    
    def get_direction(self, current_distance: Optional[float]) -> str:
        """Determine if block is getting closer or farther"""
        if current_distance is None or self.previous_distance is None:
            return "---"
        
        diff = current_distance - self.previous_distance
        
        if abs(diff) < 5:  # Threshold for "stable"
            return "STABLE"
        elif diff < 0:
            return "CLOSER"
        else:
            return "FARTHER"
    
    def calculate_movement_direction(self, character_pos: Position, 
                                     block_pos: Position, 
                                     distance: float) -> str:
        """Calculate recommended movement direction to reach the block"""
        
        # If already close enough, no movement needed
        if distance <= self.CLOSE_DISTANCE:
            return "CLOSE"
        
        # Calculate relative position
        horizontal_diff = block_pos.x - character_pos.x
        vertical_diff = character_pos.y - block_pos.y  # Positive = block is above
        
        # Determine if jump is needed (block is significantly above character)
        # Only recommend jump if block is both above AND far enough away horizontally
        needs_jump = vertical_diff > self.JUMP_HEIGHT_THRESHOLD
        
        # Determine horizontal direction (with tolerance to prevent flickering)
        if abs(horizontal_diff) <= self.HORIZONTAL_TOLERANCE:
            # Character is horizontally aligned with block
            horizontal_direction = None
        elif horizontal_diff > 0:
            horizontal_direction = "RIGHT"
        else:
            horizontal_direction = "LEFT"
        
        # Build direction string
        # Only show jump if there's also horizontal movement OR if only vertical movement needed
        if needs_jump and horizontal_direction:
            # Block is above and to the side
            return f"{horizontal_direction} + JUMP"
        elif needs_jump and not horizontal_direction:
            # Block is directly above
            return "JUMP"
        elif horizontal_direction:
            # Block is on same level or below
            return horizontal_direction
        else:
            # Horizontally aligned, not far above
            return "CLOSE"
    
    def print_status(self, character_pos: Optional[Position],
                    block_pos: Optional[Position],
                    distance: Optional[float],
                    block_count: int):
        """Print current tracking status with movement guidance"""
        # Clear previous lines (move cursor up and clear)
        print("\033[F" * 12, end="")
        print("\033[K" * 12, end="")
        
        print("=" * 70)
        print(f"       CHARACTER MOVEMENT GUIDANCE SYSTEM")
        print("=" * 70)
        
        # Character status
        if character_pos:
            print(f"Character: FOUND ({self.character_facing})  (X={character_pos.x:4d}, Y={character_pos.y:4d})")
        else:
            print(f"Character: NOT DETECTED")
        
        # Block status
        if block_pos and distance is not None:
            movement_trend = self.get_direction(distance)
            print(f"Closest Block: FOUND  (X={block_pos.x:4d}, Y={block_pos.y:4d})")
            print(f"All Blocks Detected: {block_count}")
            print(f"Distance: {distance:.1f} px ({movement_trend})")
        else:
            print(f"Closest Block: {self.status}")
            print(f"All Blocks Detected: {block_count}")
            print(f"Distance: ---")
        
        print("-" * 70)
        
        # Movement direction recommendation
        # Only show direction if BOTH character and block are found
        if character_pos and block_pos and distance is not None:
            direction = self.calculate_movement_direction(character_pos, block_pos, distance)
            self.current_direction = direction
            
            if direction == "CLOSE":
                print(f"STATUS: CLOSE (Within {self.CLOSE_DISTANCE}px)")
            else:
                print(f"DIRECTION: {direction}")
        else:
            # No valid detection - show status only
            if not character_pos:
                print(f"STATUS: SEARCHING (No character detected)")
            elif not block_pos:
                print(f"STATUS: SEARCHING (No blocks detected)")
            else:
                print(f"STATUS: {self.status}")
            self.current_direction = "---"
        
        print("=" * 70)
        print()
    
    def run(self):
        """Main tracking loop"""
        try:
            # Initial blank lines for status display
            print("\n" * 11)
            
            while True:
                # Capture screen
                screen = self.capture_screen()
                
                # Detect character (checks both left and right)
                char_result = self.detect_character(screen)
                self.character_pos, self.character_facing, self.character_width = char_result
                character_found = self.character_pos is not None
                
                # Detect blocks
                block_positions = self.detect_template(screen, self.block_template)
                
                # Find closest block
                block_pos = None
                distance = None
                
                if self.character_pos and block_positions:
                    block_pos = self.find_closest_block(self.character_pos, block_positions)
                    distance = self.character_pos.distance_to(block_pos)
                    
                    # Update or create tracker
                    if self.closest_block:
                        self.closest_block.update(block_pos)
                    else:
                        self.closest_block = BlockTracker(block_pos)
                elif not block_positions:
                    # No blocks detected
                    if self.closest_block:
                        # Check if lost
                        if (time.time() - self.closest_block.last_seen) >= self.LOST_TIMEOUT:
                            block_pos = None
                            distance = None
                        else:
                            # Still within timeout, use last known position
                            block_pos = self.closest_block.position
                            if self.character_pos:
                                distance = self.character_pos.distance_to(block_pos)
                
                # Update status
                self.update_status(
                    character_found,
                    block_pos is not None,
                    distance
                )
                
                # Print status with movement guidance
                self.print_status(
                    self.character_pos,
                    block_pos,
                    distance,
                    len(block_positions)
                )
                
                # Update previous distance
                if distance is not None:
                    self.previous_distance = distance
                
                # Small delay to prevent CPU overload
                time.sleep(0.01)  # 10 FPS
                
        except KeyboardInterrupt:
            print("\n\n" + "=" * 70)
            print("TRACKING STOPPED")
            print("=" * 70)
        finally:
            self.sct.close()


def main():
    """Run the real-time tracker"""
    try:
        tracker = RealtimeTracker()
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
