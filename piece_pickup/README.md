# Piece pickup

This folder owns phase 2 of the chess-arm workflow: selecting one detected
piece, approaching it, grasping it, lifting it, and verifying that the grasp
succeeded.

See the complete design in
[`../CHESS_ARM_WORKFLOW.md`](../CHESS_ARM_WORKFLOW.md).

## Boundary

This phase begins with a validated board snapshot from `chess_detection` and
ends with the requested piece securely held above the board.

It does not:

- Detect or classify the full board itself.
- Choose silently between multiple matching pieces.
- Move the held piece to its final destination.
- Release the piece.

## Input

```json
{
  "selection": {
    "piece": "pawn",
    "color": "white",
    "source_square": "e2"
  },
  "board_snapshot": {
    "reference_frame": "world",
    "pieces": []
  }
}
```

An exact source square is required whenever more than one piece matches the
requested type and color.

## Output

Successful result:

```json
{
  "status": "holding",
  "piece": "pawn",
  "color": "white",
  "source_square": "e2",
  "grasp_verified": true
}
```

Failure result:

```json
{
  "status": "failed",
  "stage": "verify_grasp",
  "safe_to_retry": false,
  "message": "Source square is still occupied."
}
```

## Planned states

```text
VALIDATE_SELECTION
RESCAN_SOURCE
PLAN_PICK
MOVE_TO_PREGRASP
OPEN_GRIPPER
DESCEND
CLOSE_GRIPPER
LIFT
VERIFY_GRASP
```

## Verification gate

The placement phase may start only when:

- The selected piece was unambiguous.
- The source position was refreshed immediately before motion.
- The arm reached the lifted retreat pose.
- Gripper feedback indicates an object may be held.
- A post-pick scan shows the source square is empty.

## Safety behavior

- Use collision-aware motion to reach the pre-grasp pose.
- Use a slow vertical descent for the final approach.
- Lift vertically before any lateral transfer.
- Limit automatic grasp retries.
- Never repeat a command after a lost RPC acknowledgment without first reading
  the current arm and gripper state.
- On failure, retreat vertically when safe, open the gripper, and return control
  to the workflow coordinator.

## Expected future files

```text
piece_pickup/
├── README.md
├── selection.py
├── grasp_planner.py
├── pickup.py
└── tests/
```
