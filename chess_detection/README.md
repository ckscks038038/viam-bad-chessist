# Chess detection module

This Python Viam module exposes one generic service command:

```json
{"scan": true}
```

It returns:

```json
{
  "board_relative_to_arm": {
    "reference_frame": "arm-1",
    "x_mm": 123.4,
    "y_mm": 56.7,
    "z_mm": 8.9
  },
  "piece_count": 12
}
```

The module delegates board-square and occupancy detection to the
`erh:viam-chess:piece-finder` vision service. It counts every square whose
`final_color` is nonzero, estimates the board center from the 64 detected
squares, and converts that point from the camera frame into the arm frame.

## Requirements

- `erh:viam-chess:piece-finder` configured as `piece-finder`
- A color and depth camera configured as `camera`
- The built-in motion service configured as `builtin`
- An arm configured as `arm-1`
- A calibrated frame-system transform for `camera`

The service does not move the arm.

## Local setup

```sh
cd chess_detection
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
chmod +x run.sh
```

Add the local module and the service configuration from
`example-config.json` to the machine.

## Client call

```python
from viam.services.generic import Generic

detector = Generic.from_robot(machine, "chess-detector")
result = await detector.do_command({"scan": True})
print(result)
```

If the camera does not have a calibrated frame, scanning fails instead of
returning incorrect arm-relative coordinates.

## Run occupancy detection before frame calibration

The diagnostic script calls the Go `piece-finder` directly. It verifies that
the board grid is detected and prints occupied squares without requiring a
camera-to-arm transform:

```sh
cd /home/yang/Documents/viam
.venv/bin/python chess_detection/tools/scan_piece_finder.py
```

`final_color` values from `piece-finder` are interpreted as:

- `0`: empty
- `1`: white piece
- `2`: black piece
