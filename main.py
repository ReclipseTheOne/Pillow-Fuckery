# TODO: MOVE TO RITES

import os
import json
import pathlib
from PIL import Image
from rites.rituals.printer import Printer
from rites.logger import get_tertiary_logger
from menu import traverse_menu, DynamicSelect
from table import Table, color_swatch, color_preview


# ===== GLOBALS =====
p = Printer()
p.add_style("option", "OPT", 255, 218, 117)
p.add_style("file", "FIL", 150, 200, 255)
p.add_style("color", "CLR", 200, 150, 255)
p.add_style("data", "DAT", 180, 180, 180)
p.add_style("header", "HDR", 100, 200, 255)

logger = get_tertiary_logger("Pillow")
logging_enabled = True

# ===== DEFAULT CONFIG =====
config = {
    "in_dir": "./input_textures",
    "out_dir": "./output_textures",
    "tolerance": 0,
    "extensions": [".png", ".jpg", ".jpeg", ".bmp", ".tga", ".webp"],
    "color_map_file": "color_map.png"
}

CONFIG_FILE = "config.json"
DEFAULT_COLOR_MAP = "color_map.png"
PALETTE = {}

# Runtime color map (it's loaded from a 2 tall PNG, above row is the color that is gonna be replaced, the row below is the target)
color_map = {}


# ===== LOGGING HELPERS =====
def log_info(msg):
    if logging_enabled:
        logger.info(msg)


def log_success(msg):
    if logging_enabled:
        logger.success(msg)


def log_error(msg):
    if logging_enabled:
        logger.error(msg)


def log_warning(msg):
    if logging_enabled:
        logger.warning(msg)


def log_debug(msg):
    if logging_enabled:
        logger.debug(msg)


# ===== HELPER FUNCTIONS =====
def clr_to_hex(r, g, b, a=255):
    return f"#{r:02X}{g:02X}{b:02X}" + (f"{a:02X}" if a < 255 else "")


def tclr_to_hex(clr):
    r, g, b, a = clr
    return f"#{r:02X}{g:02X}{b:02X}" + (f"{a:02X}" if a < 255 else "")


def get_images():
    """Get list of images and directories from input directory."""
    in_dir = pathlib.Path(config["in_dir"])
    if not in_dir.exists():
        return []
    exts = set(config["extensions"])
    items = []
    for f in in_dir.iterdir():
        if f.is_dir():
            items.append(f)
        elif f.suffix.lower() in exts:
            items.append(f)
    return items


def get_color_map_files():
    """Get list of color map PNGs."""
    maps = list(pathlib.Path(".").glob("*color*.png"))
    maps += [m for m in pathlib.Path(".").glob("*map*.png") if m not in maps]
    return maps


def get_config_files():
    """Get list of config JSON files."""
    return list(pathlib.Path(".").glob("*.json"))


def get_mappings_list():
    """Get color mappings as a list for selection."""
    return list(color_map.items())


# ===== COLOR MAP PNG FUNCTIONS =====
def load_color_map_png(path=None):
    """Load color map from a 2xN PNG image."""
    global color_map
    if path is None:
        path = config.get("color_map_file", DEFAULT_COLOR_MAP)

    try:
        img = Image.open(path).convert("RGBA")
        w, h = img.size

        if h != 2:
            log_error(f"Color map must be 2 pixels tall (got {h})")
            return False

        color_map = {}
        pixels = img.load()

        for x in range(w):
            src = pixels[x, 0]
            dst = pixels[x, 1]
            color_map[src] = dst

        log_success(f"Loaded {w} color mapping(s) from {path}")
        return True

    except FileNotFoundError:
        log_warning(f"Color map not found: {path}")
        return False
    except Exception as e:
        log_error(f"Failed to load color map: {e}")
        return False


def save_color_map_png(path=None):
    """Save color map to a 2xN PNG image."""
    if path is None:
        path = config.get("color_map_file", DEFAULT_COLOR_MAP)

    if not color_map:
        log_warning("No color mappings to save")
        return False

    w = len(color_map)
    img = Image.new("RGBA", (w, 2))
    pixels = img.load()

    for x, (src, dst) in enumerate(color_map.items()):
        pixels[x, 0] = src
        pixels[x, 1] = dst

    img.save(path)
    log_success(f"Saved {w} color mapping(s) to {path}")
    return True


def create_default_color_map():
    """Create a default color map PNG with example mappings."""
    global color_map
    color_map = {
        (0, 0, 0, 255): (255, 255, 255, 255),
        (255, 0, 0, 255): (0, 255, 0, 255),
        (0, 0, 255, 255): (255, 255, 0, 255),
    }
    save_color_map_png()


def display_color_map():
    """Print the current color map to terminal."""
    if not color_map:
        p.print_warning("No color mappings loaded")
        return

    p.print_info(f"Color Map: {config.get('color_map_file', DEFAULT_COLOR_MAP)} ({len(color_map)} mappings)")

    t = Table(
        headers=["", "SOURCE", "→", "DEST", ""],
        align=["left", "left", "center", "left", "left"]
    )

    for src, dst in color_map.items():
        sr, sg, sb, sa = src
        dr, dg, db, da = dst
        src_hex = clr_to_hex(sr, sg, sb, sa)
        dst_hex = clr_to_hex(dr, dg, db, da)
        t.add_row([
            color_swatch(src),
            src_hex,
            "→",
            dst_hex,
            color_swatch(dst)
        ])

    t.print(p)


def display_palette():
    if not PALETTE:
        p.print_warning("No colors in palette")
        return
    p.print_info(f"Palette ({len(PALETTE)} colors)")
    t = Table(
        headers=["", "HEX"],
        align=["left", "left"]
    )
    for hex_color, count in PALETTE.items():
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        a = int(hex_color[7:9], 16) if len(hex_color) == 9 else 255
        clr = (r, g, b, a)
        t.add_row([
            color_swatch(clr),
            hex_color
        ])
    t.print(p)


def save_palette_png(path="palette.png"):
    """Save the current palette to a PNG image."""
    if not PALETTE:
        log_warning("No colors in palette to save")
        return False

    num_colors = len(PALETTE)
    cols = 16
    rows = (num_colors + cols - 1) // cols
    swatch_size = 32
    img_width = cols * swatch_size
    img_height = rows * swatch_size

    img = Image.new("RGBA", (img_width, img_height), (255, 255, 255, 0))
    pixels = img.load()

    for idx, hex_color in enumerate(PALETTE.keys()):
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        a = int(hex_color[7:9], 16) if len(hex_color) == 9 else 255
        clr = (r, g, b, a)

        col = idx % cols
        row = idx // cols

        for y in range(swatch_size):
            for x in range(swatch_size):
                pixels[col * swatch_size + x, row * swatch_size + y] = clr

    img.save(path)
    log_success(f"Saved palette with {num_colors} colors to {path}")
    return True


def add_palette_to_color_map():
    """Add all colors in the palette to the color map as identity mappings."""
    added = 0
    for hex_color in PALETTE.keys():
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        a = int(hex_color[7:9], 16) if len(hex_color) == 9 else 255
        clr = (r, g, b, a)
        if clr not in color_map:
            color_map[clr] = clr
            added += 1
    log_success(f"Added {added} colors from palette to color map")
    return True


# ===== CONFIG HELPERS =====
def load_config(path=CONFIG_FILE):
    """Load config from JSON file."""
    global config
    try:
        with open(path, "r") as f:
            config = json.load(f)
        log_success(f"Config loaded from {path}")
        load_color_map_png()
        return True
    except FileNotFoundError:
        log_error(f"Config file not found: {path}")
        return False
    except json.JSONDecodeError as e:
        log_error(f"Invalid JSON in config: {e}")
        return False


def save_config(path=CONFIG_FILE):
    """Save current config to JSON file."""
    with open(path, "w") as f:
        json.dump(config, f, indent=2)
    log_success(f"Config saved to {path}")


# ===== CORE FUNCTIONS =====
def within_tol(c, key, tol):
    """Check if color c is within tolerance of key."""
    if c[3] != key[3]:
        return False
    return (abs(c[0] - key[0]) <= tol and
            abs(c[1] - key[1]) <= tol and
            abs(c[2] - key[2]) <= tol)


def map_pixel(px, cmap, tol):
    """Map a pixel color using the color map."""
    if tol <= 0:
        return cmap.get(px, px)

    for src, dst in cmap.items():
        if within_tol(px, src, tol):
            return dst
    return px


def parse_colors(image_path, tol=0):
    """Parse all unique colors in an image."""
    img = Image.open(image_path).convert("RGBA")
    pixels = list(img.get_flattened_data())

    if tol <= 0:
        color_counts = {}
        for px in pixels:
            color_counts[px] = color_counts.get(px, 0) + 1
    else:
        color_counts = {}
        for px in pixels:
            matched = False
            for existing in list(color_counts.keys()):
                if within_tol(px, existing, tol):
                    color_counts[existing] += 1
                    matched = True
                    break
            if not matched:
                color_counts[px] = 1

    sorted_colors = sorted(color_counts.items(), key=lambda x: x[1], reverse=True)
    total_pixels = len(pixels)

    p.print_info(f"Colors in: {os.path.basename(image_path)}")
    p.print_info(f"Image size: {img.size[0]}x{img.size[1]} ({total_pixels:,} pixels)")
    p.print_info(f"Unique colors: {len(sorted_colors)}" + (f" (tolerance: {tol})" if tol > 0 else ""))

    t = Table(
        headers=["", "HEX", "COUNT", "%"],
        align=["left", "left", "right", "right"]
    )

    for clr, count in sorted_colors:
        r, g, b, a = clr
        pct = (count / total_pixels) * 100
        hex_color = clr_to_hex(r, g, b, a)
        t.add_row([
            color_swatch(clr),
            hex_color,
            f"{count:,}",
            f"{pct:.2f}%"
        ])
        if (PALETTE.get(hex_color) is None):
            PALETTE[hex_color] = 1

    t.print(p)
    return sorted_colors


def process_image(in_path, out_path, cmap, tol):
    """Process a single image with color mapping."""
    img = Image.open(in_path).convert("RGBA")
    pixels = img.load()

    w, h = img.size
    for y in range(h):
        for x in range(w):
            pixels[x, y] = map_pixel(pixels[x, y], cmap, tol)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path)


def batch_process():
    """Process all images in input directory."""
    in_dir = os.path.abspath(config["in_dir"])
    out_dir = os.path.abspath(config["out_dir"])
    tol = config["tolerance"]
    exts = set(config["extensions"])

    if not color_map:
        log_error("No color mappings loaded. Load a color map first.")
        return

    if not os.path.exists(in_dir):
        log_error(f"Input directory not found: {in_dir}")
        return

    processed = 0
    for root, _, files in os.walk(in_dir):
        for file_name in files:
            ext = os.path.splitext(file_name)[1].lower()
            if ext not in exts:
                continue

            in_path = os.path.join(root, file_name)
            relative = os.path.relpath(in_path, in_dir)
            out_path = os.path.join(out_dir, relative)

            process_image(in_path, out_path, color_map, tol)
            log_success(f"Processed: {relative}")
            processed += 1

    if processed == 0:
        log_warning("No images found to process")
    else:
        log_info(f"Processed {processed} image(s)")


# ===== MENU ACTION FUNCTIONS =====
def action_batch_process():
    """Show info and run batch process."""
    p.print_info(f"Input:  {config['in_dir']}")
    p.print_info(f"Output: {config['out_dir']}")
    p.print_info(f"Tolerance: {config['tolerance']}")
    p.print_info(f"Color map: {config.get('color_map_file', DEFAULT_COLOR_MAP)} ({len(color_map)} mappings)")
    batch_process()


def action_parse_exact(img):
    """Parse colors with exact matching."""
    parse_colors(str(img), tol=0)


def action_parse_tolerant(img):
    """Parse colors with tolerance."""
    p.print_info("Enter tolerance (0-255):")
    try:
        tol = int(input("> "))
        if 0 <= tol <= 255:
            parse_colors(str(img), tol=tol)
        else:
            p.print_error("Tolerance must be 0-255")
    except ValueError:
        p.print_error("Invalid number")


def action_load_color_map(selected):
    """Load selected color map."""
    config["color_map_file"] = str(selected)
    load_color_map_png()


def action_save_color_map_current():
    """Save to current file."""
    save_color_map_png()


def action_save_color_map_new():
    """Save to new file."""
    p.print_info("Enter filename (without .png):")
    name = input("> ").strip()
    if name:
        new_path = f"{name}.png"
        save_color_map_png(new_path)
        config["color_map_file"] = new_path


def action_add_mapping():
    """Add a new color mapping."""
    p.print_info("Enter source color (R,G,B,A):")
    src_str = input("> ")
    p.print_info("Enter destination color (R,G,B,A):")
    dst_str = input("> ")

    try:
        src = tuple(int(x.strip()) for x in src_str.split(","))
        dst = tuple(int(x.strip()) for x in dst_str.split(","))

        if len(src) == 4 and len(dst) == 4:
            color_map[src] = dst
            log_success(f"Added: {src} -> {dst}")
        else:
            p.print_error("Must provide 4 values (R,G,B,A)")
    except ValueError:
        p.print_error("Invalid color format")


def action_remove_mapping(selected):
    """Remove selected mapping."""
    src, _ = selected
    del color_map[src]
    log_success("Mapping removed")


def action_clear_mappings():
    """Clear all mappings."""
    color_map.clear()
    log_success("All mappings cleared")


def action_load_config(selected):
    """Load selected config."""
    load_config(str(selected))


def action_save_config_default():
    """Save to default config."""
    save_config()


def action_save_config_custom():
    """Save to custom file."""
    p.print_info("Enter filename (without .json):")
    name = input("> ").strip()
    if name:
        save_config(f"{name}.json")


def action_set_input_dir():
    """Set input directory."""
    p.print_info(f"Current: {config['in_dir']}")
    p.print_info("Enter new input directory:")
    config["in_dir"] = input("> ").strip() or config["in_dir"]


def action_set_output_dir():
    """Set output directory."""
    p.print_info(f"Current: {config['out_dir']}")
    p.print_info("Enter new output directory:")
    config["out_dir"] = input("> ").strip() or config["out_dir"]


def action_set_tolerance():
    """Set tolerance."""
    p.print_info(f"Current: {config['tolerance']}")
    p.print_info("Enter new tolerance (0-255):")
    try:
        val = int(input("> "))
        if 0 <= val <= 255:
            config["tolerance"] = val
        else:
            p.print_error("Tolerance must be 0-255")
    except ValueError:
        p.print_error("Invalid number")


def action_set_extensions():
    """Set extensions."""
    p.print_info(f"Current: {', '.join(config['extensions'])}")
    p.print_info("Enter extensions (comma-separated, e.g. .png,.jpg):")
    exts = input("> ").strip()
    if exts:
        config["extensions"] = [e.strip() for e in exts.split(",")]


def action_set_color_map_file():
    """Set color map file."""
    p.print_info(f"Current: {config.get('color_map_file', DEFAULT_COLOR_MAP)}")
    p.print_info("Enter new color map file:")
    new_file = input("> ").strip()
    if new_file:
        config["color_map_file"] = new_file
        load_color_map_png()


def action_toggle_logging():
    """Toggle logging."""
    global logging_enabled
    logging_enabled = not logging_enabled
    status = "ON" if logging_enabled else "OFF"
    p.print_info(f"Logging is now {status}")


def format_mapping(item):
    """Format a color mapping for display."""
    src, dst = item
    return f"{src} -> {dst}"


# ===== MAIN =====
def main():
    """Main entry point."""
    p.print_info("PILLOW FUCKERY")

    if os.path.exists(CONFIG_FILE):
        load_config()
    else:
        load_color_map_png()

    # Define menu structure
    main_menu = [
        "",
        ("Batch Process", action_batch_process),
        ("Parse Colors", [
            "Parse Colors",
            ("Exact match", DynamicSelect(
                items_func=get_images,
                display_func=lambda f: f.name,
                on_select=action_parse_exact,
                empty_msg="No images in input directory",
            )),
            ("With tolerance", DynamicSelect(
                items_func=get_images,
                display_func=lambda f: f.name,
                on_select=action_parse_tolerant,
                empty_msg="No images in input directory"
            )),
        ]),
        ("Color Map", [
            "Color Map",
            ("View mappings", display_color_map),
            ("View palette (all parsed colors)", display_palette),
            ("Save palette to PNG", save_palette_png),
            ("Add palette colors to map", add_palette_to_color_map),
            ("Load mappings from PNG", DynamicSelect(
                items_func=get_color_map_files,
                display_func=lambda f: f.name,
                on_select=action_load_color_map,
                empty_msg="No color map PNGs found"
            )),
            ("Save mappings as PNG", [
                "Save Color Map",
                ("Save to current file", action_save_color_map_current),
                ("Save to new file", action_save_color_map_new),
            ]),
            ("Add mapping", action_add_mapping),
            ("Remove mapping", DynamicSelect(
                items_func=get_mappings_list,
                display_func=format_mapping,
                on_select=action_remove_mapping,
                style="color",
                empty_msg="No mappings to remove"
            )),
            ("Clear all", action_clear_mappings),
            ("Create default", create_default_color_map),
        ]),
        ("Config", [
            "Config",
            ("Edit", [
                "Edit Config",
                ("Input directory", action_set_input_dir),
                ("Output directory", action_set_output_dir),
                ("Tolerance", action_set_tolerance),
                ("Extensions", action_set_extensions),
                ("Color map file", action_set_color_map_file),
            ]),
            ("Load", DynamicSelect(
                items_func=get_config_files,
                display_func=lambda f: f.name,
                on_select=action_load_config,
                empty_msg="No config files found"
            )),
            ("Save", [
                "Save Config",
                ("Save to default (config.json)", action_save_config_default),
                ("Save to custom file", action_save_config_custom),
            ]),
        ]),
        ("Toggle Logging", action_toggle_logging),
    ]

    traverse_menu(main_menu, printer=p)


if __name__ == "__main__":
    main()
