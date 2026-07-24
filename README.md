# viam-bad-chessist

## Go to home position

Move the arm to its saved home position (clears the camera's view of the whole board) using the `home` switch component:

```python
from viam.components.switch import Switch

home = Switch.from_robot(machine, "home")
await home.set_position(2)
```
