# Playtopia Bot - Real-Time Character & Block Tracker

## Overview
Real-time detection system that tracks your character and identifies the closest block to it.

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Calibrate (First Time)
```bash
python calibrate.py
```
- Countdown appears (5 seconds to switch to game)
- **Step 1:** UI window opens - drag red box to crop character **FACING LEFT**
- Click "Save & Continue"
- **Step 2:** UI window opens - drag red box to crop character **FACING RIGHT**
- Click "Save & Continue"
- **Step 3:** UI window opens - drag red box to crop reference block
- Click "Save & Continue"
- Done! Templates saved to `assets/` folder

### 3. Run Tracker
```bash
python tracker.py
```

### 4. Run Automated Movement (Optional)
```bash
python move.py
```
Automatically moves your character toward the closest block using keyboard controls.

## Features

### Real-Time Detection
- **Character tracking**: Continuously detects character position
- **Block detection**: Finds all visible blocks on screen
- **Closest block**: Automatically identifies nearest block
- **Distance calculation**: Measures pixels between character and block
- **Direction tracking**: Shows if block is getting CLOSER, FARTHER, or STABLE

### Movement Guidance System
- **LEFT**: Block is to the left of your character
- **RIGHT**: Block is to the right of your character
- **JUMP**: Block requires jumping to reach
- **LEFT + JUMP** or **RIGHT + JUMP**: Combined movements needed
- **CLOSE**: Character is within range (default: 50 pixels)

### Status Types
- **SEARCHING**: Looking for character
- **FOUND**: Character and block detected
- **TRACKING**: Actively tracking closest block
- **LOST**: Block disappeared from screen
- **REACQUIRED**: Previously lost block found again

### Live Display
```
======================================================================
       CHARACTER MOVEMENT GUIDANCE SYSTEM
======================================================================
Character: FOUND  (X= 500, Y= 300)
Closest Block: FOUND  (X= 650, Y= 420)
All Blocks Detected: 3
Distance: 180.3 px (CLOSER)
----------------------------------------------------------------------
DIRECTION: RIGHT
======================================================================
```

When close to block:
```
======================================================================
       CHARACTER MOVEMENT GUIDANCE SYSTEM
======================================================================
Character: FOUND  (X= 500, Y= 300)
Closest Block: FOUND  (X= 530, Y= 310)
All Blocks Detected: 3
Distance: 32.0 px (CLOSER)
----------------------------------------------------------------------
STATUS: CLOSE (Within 50px)
======================================================================
```

## Usage

### Tracker Mode (Manual Control)
1. **Start your game** - Make sure character and blocks are visible
2. **Run tracker** - `python tracker.py`
3. **Monitor status** - Terminal shows real-time direction guidance
4. **Manual control** - You press the keys based on guidance
5. **Stop tracker** - Press `Ctrl+C`

### Automated Mode (Auto Movement)
1. **Start your game** - Make sure character and blocks are visible
2. **Run auto-mover** - `python move.py`
3. **Bot takes over** - Automatically presses A/W/D keys and clicks blocks
4. **Emergency stop** - Press `Ctrl+C`

**Keyboard Controls (Automated):**
- **A key** = Move LEFT (hold 1 second)
- **D key** = Move RIGHT (hold 1 second)
- **W key** = JUMP (hold 1 second)
- **A+W** = Move LEFT + JUMP (hold 1 second)
- **D+W** = Move RIGHT + JUMP (hold 1 second)
- **Mouse Click** = Click on block when distance < 150px (every 2 seconds)

## Recalibration

If detection isn't working well:
```bash
python calibrate.py
```
This will overwrite the existing calibrated images.

## Files

- `calibrate.py` - Calibration tool (3 steps: LEFT character, RIGHT character, block)
- `tracker.py` - Real-time tracking system with direction detection (manual mode)
- `move.py` - Automated movement system (bot mode)
- `assets/character_left_calibrated.png` - Character facing LEFT template
- `assets/character_right_calibrated.png` - Character facing RIGHT template
- `assets/reference_block_calibrated.png` - Block template

## Troubleshooting

**"Template not found" error**
- Run `python calibrate.py` first

**Character/blocks not detected**
- Recalibrate with better crops
- Check game lighting/visibility
- Adjust `MATCH_THRESHOLD` in tracker.py (line 48)

**False detections**
- Use tighter crops during calibration
- Increase `MATCH_THRESHOLD` for stricter matching

**Performance issues**
- Adjust `time.sleep(0.1)` in tracker.py for lower FPS

**Direction flickering**
- Increase `HORIZONTAL_TOLERANCE` in tracker.py (line 51)
- Default is 20 pixels

**Wrong "CLOSE" distance**
- Adjust `CLOSE_DISTANCE` in tracker.py (line 50)
- Default is 150 pixels

**Jump not recommended when needed**
- Adjust `JUMP_HEIGHT_THRESHOLD` in tracker.py (line 52)
- Default is 50 pixels vertical difference
- Only shows JUMP when block is significantly above character
