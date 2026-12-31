# Relay's icon

"Switchback": a graphite panel with four jacks and an orange patch cable. To change it, edit
`relay.py` and render it with Blender 5.2 (`blender -b --factory-startup -P relay.py -- 1024 256 1`, and
`-- 256 128 1 tray` for the bolder small sizes), then run `python icons.py` (Pillow), which makes
`../relay.png`, `../relay.ico`, the small PNGs and the macOS menu bar template from the renders.
