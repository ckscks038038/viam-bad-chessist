# Piece placement

This folder owns phase 3 of the chess-arm workflow: moving a verified held piece
to a destination, releasing it, retreating, returning home, and verifying the
result.

See the complete design in
[`../CHESS_ARM_WORKFLOW.md`](../CHESS_ARM_WORKFLOW.md).

## Boundary

This phase starts only after `piece_pickup` reports `grasp_verified: true`. It
ends after the arm returns home and a new scan confirms the final board state.

It does not:

- Select or pick a piece.
- Assume that an RPC response proves the gripper is holding an object.
- Release over a destination that has not been checked for occupancy.

## Input

For a board destination:

```json
{
  "held_piece": {
    "piece": "pawn",
    "color": "white",
    "source_square": "e2",
    "grasp_verified": true
  },
  "destination": {
    "square": "e4"
  }
}
```

For an off-board destination:

```json
{
  "held_piece": {
    "piece": "pawn",
    "color": "white",
    "source_square": "e2",
    "grasp_verified": true
  },
  "destination": {
    "frame": "drop-zone"
  }
}
```

## Output

```json
{
  "status": "complete",
  "source_square": "e2",
  "destination_square": "e4",
  "release_verified": true,
  "placement_verified": true,
  "arm_at_home": true
}
```

## Planned states

```text
VALIDATE_HELD_PIECE
VALIDATE_DESTINATION
PLAN_PLACE
MOVE_TO_PREPLACE
DESCEND
OPEN_GRIPPER
RETREAT
RETURN_HOME
VERIFY_PLACEMENT
```

## Verification gate

Report success only when:

- The destination was clear before placement.
- The gripper opened successfully.
- The arm retreated without contacting the board.
- The arm returned to its verified home joint position.
- A fresh scan shows the source empty and destination occupied.
- No unrelated piece moved unexpectedly.

## Safety behavior

- Keep the piece above the configured clearance height during lateral motion.
- Use a slow vertical descent at the destination.
- Never open the gripper until the destination pose is reached.
- Stop if grasp confidence is lost during transfer.
- Treat the return home as collision-aware planned motion.
- If placement verification fails, do not attempt another move automatically.

## Expected future files

```text
piece_placement/
├── README.md
├── destination.py
├── placement.py
├── verification.py
└── tests/
```
