# Chess Arm Pick-and-Place Workflow

## Goal

Build a repeatable Viam workflow in which an arm:

1. Starts from a known home position.
2. Detects the chessboard and all visible pieces.
3. Accepts a user-selected piece, such as a pawn on `e2`.
4. Locates and safely picks up that piece.
5. Verifies that the piece is held.
6. Moves it to a designated destination.
7. Releases it and verifies placement.
8. Returns to the home position.

The first implementation should execute one piece move per run. Autonomous chess
rules and multi-move games can be added after this workflow is reliable.

## Core principle

Detection, pickup, and placement are separate phases with verification gates
between them. A failure stops the workflow safely; it must not cause the next
phase to run with uncertain state.

```text
Initialize
    |
    v
Move home -> Scan board -> Select piece -> Approach -> Pick -> Verify grasp
    ^                                                        |
    |                                                        v
Return home <- Verify placement <- Release <- Move to destination
```

## Required Viam resources

- Arm component: `arm-1`
- Gripper component: `gripper-1`
- Color and depth camera: `camera`
- Vision service: `piece-finder`
- Motion service: `builtin`
- Chess detection service: `chess-detector`
- A calibrated camera frame in the machine frame system
- Collision geometries for the table, board, walls, and other fixed obstacles

Resource names should be configurable rather than duplicated throughout the
code.

## Coordinate frames and calibration

Reliable picking requires every detected location to be expressed in a common
3D coordinate system.

Use these frames:

- `world`: stable root frame for the work cell
- `arm-1`: arm base frame
- `camera`: calibrated camera frame
- `chess-board`: board frame, with its origin at a documented board corner or
  center
- `gripper-1`: tool center point at the grasping location between the fingers
- `drop-zone`: optional frame for a location outside the board

Before autonomous motion:

1. Calibrate the camera's position and orientation relative to `world` or
   `arm-1`.
2. Calibrate the gripper tool center point.
3. Detect the board corners and calculate the board pose.
4. Confirm all 64 square centers transform correctly into the arm frame.
5. Measure the board surface height and representative piece heights.
6. Validate several coordinates using slow, non-contact arm motions above known
   squares.

Do not compensate for calibration errors with arbitrary coordinate offsets in
the pick code. Record deliberate calibration corrections as named parameters.

## Home-position contract

Every run starts and ends at a known joint-space home position.

The home pose must:

- Be within every joint limit.
- Keep the camera's view of the board unobstructed.
- Keep the arm and gripper clear of the board and obstacles.
- Be reachable from all supported pickup and placement locations.
- Be stored as measured joint positions in degrees.

Startup sequence:

1. Connect to the machine and resolve all required resources.
2. Check that the arm and gripper are responsive.
3. Confirm the configured home joint vector has the correct number of joints.
4. Open the gripper.
5. Move to home at a conservative speed.
6. Confirm the final joint positions are within tolerance of home.
7. Scan only after home is confirmed.

If the arm cannot reach home, stop the run and require operator intervention.
Do not begin perception from an unknown arm position.

## Phase 1: Detect and model the chess environment

### Inputs

- Color image
- Aligned depth data or 3D data from the camera
- Camera calibration
- Board geometry, including square size
- Current frame-system configuration

### Processing

1. Ask `piece-finder` to detect the 8-by-8 grid.
2. Require exactly 64 valid squares with consistent ordering.
3. Estimate the board plane, center, orientation, dimensions, and confidence.
4. Determine occupancy for every square.
5. Classify each occupied square by:
   - Piece type: pawn, knight, bishop, rook, queen, or king
   - Color: white or black
   - Confidence
6. Estimate each piece's 3D center and top height.
7. Transform board and piece positions from camera coordinates into `world` and
   arm coordinates.
8. Reject detections outside the board or with invalid depth.

### Output

Produce a structured board snapshot:

```json
{
  "board_pose": {
    "reference_frame": "world",
    "x_mm": 0,
    "y_mm": 0,
    "z_mm": 0
  },
  "pieces": [
    {
      "square": "e2",
      "type": "pawn",
      "color": "white",
      "confidence": 0.97,
      "position_mm": {
        "reference_frame": "world",
        "x": 0,
        "y": 0,
        "z": 0
      },
      "estimated_height_mm": 45
    }
  ]
}
```

### Acceptance gate

Continue only if:

- The complete board is detected.
- Board pose and scale are plausible.
- Required depth values are valid.
- Piece detections exceed a configured confidence threshold.
- The requested piece maps to one unambiguous board square.

The current detector reports occupancy and color. Piece-type classification is
a separate capability that must be added or trained before a request such as
“pick a pawn” can be resolved by type alone.

## Phase 2: Select and pick a piece

### User input

Prefer an exact square plus optional validation:

```json
{
  "piece": "pawn",
  "color": "white",
  "source_square": "e2"
}
```

`"pawn"` alone is ambiguous when several pawns are present. If multiple pieces
match, the program must ask the user to select a square; it must never choose
silently.

### Grasp planning

For the selected piece:

1. Reconfirm its location with a fresh scan.
2. Calculate the piece center in the arm's reference frame.
3. Choose a grasp pose appropriate to its shape and height.
4. Create a pre-grasp pose directly above the piece.
5. Add the board, table, remaining pieces, and work-cell boundaries to the
   motion-planning world state.
6. Plan and validate:
   - Home to pre-grasp
   - Pre-grasp to grasp
   - Grasp to lift/retreat

Recommended initial motion:

1. Move to a pre-grasp pose at a conservative clearance height.
2. Open the gripper.
3. Descend vertically and slowly.
4. Close the gripper with limited force.
5. Lift vertically before making lateral motion.

The final approach and initial retreat should be straight vertical moves to
reduce the chance of striking adjacent pieces.

### Verify the grasp

Use more than one signal where available:

- Gripper reports a non-fully-closed position.
- Gripper current, force, or pressure is consistent with holding an object.
- A new camera scan shows the source square is empty.
- The held object is visible near the gripper.

### Acceptance gate

Continue only when grasp verification passes. If it fails:

1. Stop arm motion.
2. Move vertically to the safe pre-grasp height if possible.
3. Open the gripper.
4. Rescan.
5. Retry only within a small configured retry limit.
6. Return home or request operator help after the retry limit.

## Phase 3: Move and place the piece

### Destination input

Support either a board square or a named off-board location:

```json
{
  "destination_square": "e4"
}
```

or:

```json
{
  "destination_frame": "drop-zone"
}
```

Before motion, verify that the destination is clear. If moving according to
chess rules, validate the requested move separately from the robot motion
logic.

### Placement sequence

1. Compute the destination center and placement height.
2. Plan from the lifted pickup pose to a pre-place pose above the destination.
3. Move to the pre-place pose while maintaining safe clearance.
4. Descend vertically and slowly.
5. Open the gripper.
6. Retreat vertically.
7. Return to home.

### Verify placement

After returning home, capture a fresh board snapshot and confirm:

- The source square is empty.
- The destination square is occupied by the expected piece/color, or the
  off-board drop zone contains the object.
- The gripper is open and no longer holding the piece.
- No unrelated pieces changed position.

Only then report the operation as successful.

## Complete state machine

Use explicit states so failures and retries are observable:

```text
CONNECT
HOME
SCAN
VALIDATE_SCENE
WAIT_FOR_USER_SELECTION
VALIDATE_SELECTION
PLAN_PICK
MOVE_TO_PREGRASP
DESCEND
CLOSE_GRIPPER
LIFT
VERIFY_GRASP
PLAN_PLACE
MOVE_TO_PREPLACE
DESCEND
OPEN_GRIPPER
RETREAT
RETURN_HOME
VERIFY_PLACEMENT
COMPLETE
```

Every state should record:

- Start and finish time
- Input parameters
- Result
- Error details
- Current arm and gripper state
- Relevant image or detection snapshot

## Failure and safety rules

- Keep the physical emergency stop accessible.
- Begin with low velocity and acceleration limits.
- Never move from stale detections; rescan immediately before pickup.
- Never retry a motion command merely because its RPC acknowledgment was lost.
  First read the arm's current position and determine whether it executed.
- Stop if the machine connection is lost.
- Stop if the camera, depth data, motion service, or frame transform is
  unavailable.
- Stop if a person or unknown object enters the work area.
- Do not descend unless the planned target is inside the calibrated board or
  drop-zone boundary.
- Limit automatic grasp retries.
- Treat returning home as a planned collision-aware motion, not an unconditional
  joint command.

## Recommended implementation order

### Milestone 1: Perception only

- Detect all 64 squares.
- Report occupied squares and piece colors.
- Add piece-type classification.
- Calculate 3D square and piece coordinates.
- Verify camera-to-arm transforms without touching the board.

Success criterion: repeated scans return stable square identities and positions
within an agreed millimeter tolerance.

### Milestone 2: Home and dry-run motion

- Store and verify the home joint vector.
- Move home reliably.
- Plan to positions above several empty squares.
- Keep the gripper well above the board.

Success criterion: the tool center point repeatedly reaches safe hover poses
without collision.

### Milestone 3: Single-piece pickup

- Start with an isolated pawn and empty neighboring squares.
- Pick it up and lift vertically.
- Verify the grasp.
- Return it to the original square.

Success criterion: repeated pickup-and-replace trials succeed without disturbing
other pieces.

### Milestone 4: Controlled placement

- Place the pawn in a designated empty square or drop zone.
- Verify the final board state.
- Return home.

Success criterion: the complete one-move workflow succeeds repeatedly.

### Milestone 5: Full board operation

- Add all piece types and shape-specific grasp parameters.
- Add collision geometry for detected pieces.
- Handle captures and occupied destinations.
- Add chess-rule validation if desired.

## Suggested program boundaries

The repository is split into the three physical phases:

```text
.
├── chess_detection/   # Phase 1: board and piece perception
├── piece_pickup/      # Phase 2: select, grasp, lift, verify
└── piece_placement/   # Phase 3: transfer, release, home, verify
```

Within those folders, keep responsibilities separate:

- `chess_detection`: board detection, piece classification, coordinate
  transforms, and calibration validation
- `piece_pickup`: user selection, grasp planning, pickup motion, and grasp
  verification
- `piece_placement`: destination calculation, transfer motion, release, return
  home, and placement verification

This separation allows perception and motion to be tested independently before
the full autonomous sequence is enabled.

## First next step

Complete Milestone 1 before issuing any chess-related arm motion:

1. Bring the machine and camera online reliably.
2. Run the existing `piece-finder` diagnostic.
3. Confirm 64 squares and stable occupancy.
4. Add per-piece type and 3D position output.
5. Calibrate and validate the camera-to-arm transform.

Only after these measurements are reliable should the arm attempt a pawn
pickup.
