# Pillow Fuckery

A lightweigth CLI image manipulation tool based on Pillow.

The toolchain might or might not grow based on what I need of it.

## Installation

```bash
pip install -r requirements.txt
python main.py
```

## Features

- **Batch Process** - Apply color mappings to all images in input directory
- **Parse Colors** - Analyze unique colors in images
- **Color Map Editor** - Visual PNG-based color mapping (recommend editting the color map in any pixel art editor)
- **Config Management** - Save/load settings as JSON

## Color Map Format

Color mappings are stored as a 2-pixel tall PNG:

```
First Row: Source colors (what will be replaced)
Second Row: Destination colors (to what it will be replaced)
```

Each column = one mapping

## Config

```json
{
  "in_dir": "./input_textures",
  "out_dir": "./output_textures",
  "tolerance": 0,
  "extensions": [".png", ".jpg", ".jpeg", ".bmp", ".tga", ".webp"],
  "color_map_file": "color_map.png"
}
```
