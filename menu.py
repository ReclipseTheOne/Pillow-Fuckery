from rites.rituals.printer import Printer
from typing import Callable, Union, List, Tuple, Any, Optional, Dict
from enum import Enum, auto

MenuItem = Tuple[str, Union[Callable, List, "DynamicSelect", "GoTo"]]
MenuStructure = List[Union[str, MenuItem]]

# Global menu registry for go_to functionality
_menu_registry: Dict[str, MenuStructure] = {}
_active_printer: Optional[Printer] = None
_menu_stack: List[str] = []


class Actions(Enum):
    ACTION_RAN_IN_MENU = auto()


class GoTo:
    """Jump to another menu by title.

    Usage:
        ("Go to Settings", GoTo("Settings"))
    """
    def __init__(self, menu_title: str):
        self.menu_title = menu_title


class _Processed:
    """Marker to indicate on_select was already called for these items."""
    def __init__(self, items):
        self.items = items


class DynamicSelect:
    """Dynamic selection from a list of items with navigable item support.

    Usage:
        # Single select
        ("Select item", DynamicSelect(
            items_func=lambda: list(Path(".").glob("*.png")),
            display_func=lambda f: f.name,
            on_select=process_item
        ))

        # Multi select
        ("Select items", DynamicSelect(
            items_func=get_all_items,
            display_func=lambda f: f.name,
            on_select=process_items,
            multi=True
        ))

        # With navigable items (directories, categories, etc.):
        #   - Tuples: (name, sub_items) where sub_items is list or callable
        #   - Path objects that are directories (auto-detected)
        ("Select item", DynamicSelect(
            items_func=get_items_and_categories,
            display_func=lambda f: f.name,
            on_select=process_item,
            dir_style="option"
        ))

    Features:
        - "0" to filter items by search string
        - Navigable items sorted first, then alphabetically
        - Navigate into items containing sub-items
        - ".." to go back up
        - "a" selects all leaf items at current level
        - "ar" selects all leaf items recursively
    """

    def __init__(
        self,
        items_func: Callable[[], List[Any]],
        on_select: Optional[Callable[[Any], Any]] = None,
        display_func: Callable[[Any], str] = str,
        multi: bool = False,
        style: str = "file",
        dir_style: str = "option",
        empty_msg: str = "No items available",
        filter: Optional[Callable[[Any], Any]] = None
    ):
        self.items_func = items_func
        self.on_select = on_select
        self.display_func = display_func
        self.multi = multi
        self.style = style
        self.dir_style = dir_style
        self.empty_msg = empty_msg

    def _is_item_navigable(self, item: Any) -> bool:
        """Check if item contains sub-items that can be navigated into."""
        if isinstance(item, (list, tuple)) and len(item) == 2:
            _, sub = item
            return isinstance(sub, (list, Callable))
        if hasattr(item, 'is_dir') and callable(item.is_dir):
            try:
                return item.is_dir()
            except:
                return False
        return False

    def _get_item_children(self, item: Any) -> List[Any]:
        """Get child items from a navigable item."""
        if isinstance(item, (list, tuple)) and len(item) == 2:
            _, sub = item
            if callable(sub):
                return sub()
            return sub
        if hasattr(item, 'iterdir'):
            try:
                return list(item.iterdir())
            except:
                return []
        return []

    def _get_items_recursive(self, items: List[Any]) -> List[Any]:
        """Collect all leaf items recursively."""
        result = []
        for item in items:
            if self._is_item_navigable(item):
                sub_items = self._get_item_children(item)
                result.extend(self._get_items_recursive(sub_items))
            else:
                result.append(item)
        return result

    def _get_item_display(self, item: Any) -> str:
        """Get display text for an item."""
        if isinstance(item, (list, tuple)) and len(item) == 2:
            name, _ = item
            return f"[{name}]/"
        if self._is_item_navigable(item):
            return f"[{self.display_func(item)}]/"
        return self.display_func(item)

    def _sort_items(self, items: List[Any]) -> List[Any]:
        """Sort items: navigable first, then alphabetically."""
        navigable = [i for i in items if self._is_item_navigable(i)]
        leaves = [i for i in items if not self._is_item_navigable(i)]
        navigable.sort(key=lambda x: self._get_item_display(x).lower())
        leaves.sort(key=lambda x: self._get_item_display(x).lower())
        return navigable + leaves


    def run(self, printer: Printer, _items: List[Any] = None, _depth: int = 0) -> Optional[Any]:
        """Execute the selection and return selected item(s)."""
        if _items is None:
            items = self.items_func()
        else:
            items = _items

        if not items:
            printer.print_warning(self.empty_msg)
            return None

        items = self._sort_items(items)
        current_filter = ""

        while True:
            if current_filter:
                filtered_items = [
                    item for item in items
                    if current_filter.lower() in self._get_item_display(item).lower()
                ]
                printer.print_info(f"Filter: '{current_filter}' ({len(filtered_items)}/{len(items)} items)")
            else:
                filtered_items = items

            if not filtered_items:
                printer.print_warning("No items match filter")
                current_filter = ""
                continue

            printer.print_custom("option", "0. Filter")

            for idx, item in enumerate(filtered_items):
                display_text = self._get_item_display(item)
                item_style = self.dir_style if self._is_item_navigable(item) else self.style
                printer.print_custom(item_style, f"{idx + 1}. {display_text}")

            leaf_items = [i for i in filtered_items if not self._is_item_navigable(i)]
            navigable_items = [i for i in filtered_items if self._is_item_navigable(i)]
            if len(leaf_items) > 1:
                printer.print_custom("option", "a. [All]")
            if navigable_items:
                printer.print_custom("option", "ar. [All Recursive]")

            if _depth > 0:
                printer.print_custom("option", f"{len(filtered_items) + 1}. ..")

            if self.multi:
                max_idx = len(filtered_items) + (1 if _depth > 0 else 0)
                has_navigable = len(navigable_items) > 0
                result = self._get_multi_input(printer, filtered_items, max_idx, _depth > 0, leaf_items, has_navigable)
                if result == "filter":
                    current_filter = self._get_filter_input(printer)
                    continue
                elif result == "back":
                    return None
                elif result == "all_recursive":
                    all_recursive_items = self._get_items_recursive(filtered_items)
                    if all_recursive_items:
                        selected_items = all_recursive_items
                    else:
                        printer.print_warning("No items found recursively")
                        continue
                elif result is None:
                    return None
                else:
                    for item in result:
                        if self._is_item_navigable(item):
                            printer.print_warning("Cannot multi-select navigable items. Use single select to navigate.")
                            result = None
                            break
                    if result:
                        selected_items = result
                    else:
                        continue
            else:
                max_idx = len(filtered_items) + (1 if _depth > 0 else 0)
                has_navigable = len(navigable_items) > 0
                choice = self._get_single_input(printer, len(filtered_items), _depth > 0, has_navigable)
                if choice == "filter":
                    current_filter = self._get_filter_input(printer)
                    continue
                elif choice == "back":
                    return None
                elif choice == "all_recursive":
                    all_recursive_items = self._get_items_recursive(filtered_items)
                    if all_recursive_items:
                        if self.on_select:
                            for item in all_recursive_items:
                                self.on_select(item)
                            return Actions.ACTION_RAN_IN_MENU
                        return all_recursive_items
                    else:
                        printer.print_warning("No items found recursively")
                        continue
                elif choice == "all":
                    if leaf_items:
                        if self.on_select:
                            for item in leaf_items:
                                self.on_select(item)
                            return Actions.ACTION_RAN_IN_MENU
                        return leaf_items
                    else:
                        printer.print_warning("No items to select")
                        continue
                elif choice is None:
                    return None
                else:
                    selected = filtered_items[choice]
                    if self._is_item_navigable(selected):
                        sub_items = self._get_item_children(selected)
                        sub_result = self.run(printer, _items=sub_items, _depth=_depth + 1)
                        if sub_result is not None:
                            if sub_result == Actions.ACTION_RAN_IN_MENU:
                                return Actions.ACTION_RAN_IN_MENU
                            if self.on_select:
                                return self.on_select(sub_result)
                            return sub_result
                        continue
                    selected_items = selected

            if selected_items is not None and self.on_select:
                return self.on_select(selected_items)

            return selected_items

    def _get_filter_input(self, printer: Printer) -> str:
        """Get filter string from user."""
        printer.print_info("Enter filter (empty to clear):")
        return input("> ").strip()

    def _get_single_input(self, printer: Printer, max_idx: int, has_back: bool, has_navigable: bool = False) -> Optional[Union[int, str]]:
        """Returns 'filter', 'all', 'all_recursive', 'back', 0-indexed int, or None."""
        back_idx = max_idx + 1 if has_back else -1
        while True:
            try:
                raw = input("> ").strip()
                if raw.lower() in ('', 'q', 'quit'):
                    return None
                if raw.lower() == 'back':
                    return "back" if has_back else None
                if raw.lower() == 'ar':
                    return "all_recursive"
                if raw.lower() in ('a', 'all'):
                    return "all"
                value = int(raw)
                if value == 0:
                    return "filter"
                if has_back and value == back_idx:
                    return "back"
                if 1 <= value <= max_idx:
                    return value - 1
                printer.print_error(f"Enter 0 to filter, 1-{max_idx} to select, a for all" + (", ar for all recursive" if has_navigable else "") + (f", {back_idx} to go back" if has_back else "") + ", or empty to cancel")
            except ValueError:
                printer.print_error("Invalid input. Enter a number, 'a' for all" + (", or 'ar' for all recursive" if has_navigable else "") + ".")

    def _get_multi_input(self, printer: Printer, filtered_items: List, max_idx: int, has_back: bool, leaf_items: List = None, has_navigable: bool = False) -> Optional[Union[List[Any], str]]:
        """Returns list of selected items, 'filter', 'all_recursive', 'back', or None."""
        back_idx = len(filtered_items) + 1 if has_back else -1
        printer.print_info(f"Enter selections (e.g., 1,3,5 or 2-6 or 'a' for all" + (", 'ar' for all recursive" if has_navigable else "") + "). 0=filter" + (f", {back_idx}=back" if has_back else "") + ", empty=cancel.")

        while True:
            try:
                raw = input("> ").strip()
                if raw.lower() in ('', 'q', 'quit'):
                    return None
                if raw.lower() == 'back':
                    return "back" if has_back else None
                if raw.lower() == 'ar':
                    return "all_recursive"
                if raw.lower() in ('a', 'all'):
                    if leaf_items:
                        return leaf_items
                    printer.print_warning("No items to select")
                    continue

                if raw == "0":
                    return "filter"

                if has_back and raw == str(back_idx):
                    return "back"

                selected = set()
                parts = raw.replace(' ', '').split(',')

                for part in parts:
                    if '-' in part:
                        start, end = part.split('-', 1)
                        for i in range(int(start), int(end) + 1):
                            if 1 <= i <= len(filtered_items):
                                selected.add(i - 1)
                    else:
                        i = int(part)
                        if i == 0:
                            return "filter"
                        if has_back and i == back_idx:
                            return "back"
                        if 1 <= i <= len(filtered_items):
                            selected.add(i - 1)

                if selected:
                    return [filtered_items[i] for i in sorted(selected)]
                printer.print_error("No valid selections. Try again.")

            except ValueError:
                printer.print_error("Invalid format. Use: 1,2,3 or 1-5 or 1,3-5 or 'a' for all" + (" or 'ar' for all recursive" if has_navigable else ""))


def _register_menus(menu: MenuStructure, parent_path: str = ""):
    """Recursively register all menus by their titles."""
    title = None

    # Error if dupe (menus should have something kinda like an ID, used for GoTo)
    for item in menu:
        if isinstance(item, str):
            title = item.lstrip("_") if item else None
            if title:
                if title in _menu_registry:
                    raise ValueError(f"Duplicate menu title: '{title}'")
                _menu_registry[title] = menu

    for item in menu:
        if isinstance(item, tuple) and len(item) == 2:
            _, action = item
            if isinstance(action, list):
                _register_menus(action, title or parent_path)


def go_to_menu(menu_title: str) -> Callable:
    """Create a function that jumps to a specific menu.

    Usage:
        ("Jump to Settings", go_to_menu("Settings"))
    """
    def _jump():
        if menu_title not in _menu_registry:
            if _active_printer:
                _active_printer.print_error(f"Menu not found: '{menu_title}'")
            return

        target_menu = _menu_registry[menu_title]
        traverse_menu(
            target_menu,
            printer=_active_printer,
            is_root=False,
            _skip_register=True
        )

    return _jump


def traverse_menu(
    menu: MenuStructure,
    printer: Optional[Printer] = None,
    option_style: str = "option",
    back_text: str = "Back",
    exit_text: str = "Exit",
    is_root: bool = True,
    _skip_register: bool = False
) -> None:
    """Traverse a declarative menu structure.

    Args:
        menu: List containing menu items:
            - str: Menu title/header (prefix with _ to hide)
            - tuple[str, callable]: Option that runs a function
            - tuple[str, list]: Submenu (nested menu structure)
            - tuple[str, DynamicSelect]: Dynamic item selection
            - tuple[str, GoTo]: Jump to another menu
        printer: Printer instance (creates default if None)
        option_style: Style name for options (default "option")
        back_text: Text for back option in submenus
        exit_text: Text for exit option in root menu
        is_root: Whether this is the root menu (auto-set for recursion)

    Menu titles:
        - Regular title: "Settings" - displayed normally
        - Hidden title: "_Settings" - not displayed but used for go_to_menu()
        - Titles must be unique across all menus

    Example:
        traverse_menu([
            "Main Menu",
            ("Process Images", process_func),
            ("Select File", DynamicSelect(get_files, on_select=handle_file)),
            ("Settings", [
                "_Settings",  # Hidden title
                ("Change tolerance", change_tol_func),
                ("Back to Main", go_to_menu("Main Menu")),
            ]),
        ])
    """
    global _active_printer, _menu_registry

    if printer is None:
        printer = Printer()
        if option_style == "option" and "option" not in printer.Styles:
            printer.add_style("option", "OPT", 255, 218, 117)

    _active_printer = printer

    if is_root and not _skip_register:
        _menu_registry.clear()
        _register_menus(menu)

    while True:
        title = None
        title_hidden = False
        options = []

        for item in menu:
            if isinstance(item, str):
                if item.startswith("_"):
                    title = item[1:]
                    title_hidden = True
                else:
                    title = item
                    title_hidden = False
            elif isinstance(item, tuple) and len(item) == 2:
                options.append(item)

        if title and not title_hidden:
            printer.print_info(title)

        for idx, (text, _) in enumerate(options):
            printer.print_custom(option_style, f"{idx + 1}. {text}")

        exit_idx = len(options) + 1
        exit_label = exit_text if is_root else back_text
        printer.print_custom(option_style, f"{exit_idx}. {exit_label}")

        choice = _get_menu_input(printer, exit_idx)

        if choice == exit_idx:
            break

        _, action = options[choice - 1]

        if isinstance(action, list):
            traverse_menu(
                action,
                printer=printer,
                option_style=option_style,
                back_text=back_text,
                exit_text=exit_text,
                is_root=False,
                _skip_register=True
            )
        elif isinstance(action, GoTo):
            if action.menu_title not in _menu_registry:
                printer.print_error(f"Menu not found: '{action.menu_title}'")
            else:
                target_menu = _menu_registry[action.menu_title]
                traverse_menu(
                    target_menu,
                    printer=printer,
                    option_style=option_style,
                    back_text=back_text,
                    exit_text=exit_text,
                    is_root=False,
                    _skip_register=True
                )
        elif isinstance(action, DynamicSelect):
            action.run(printer)
        elif callable(action):
            result = action()
            if result is False:
                break


def _get_menu_input(printer: Printer, max_val: int) -> int:
    """Get validated integer input for menu selection."""
    while True:
        try:
            value = int(input("> "))
            if 1 <= value <= max_val:
                return value
            else:
                printer.print_error("Invalid option. Please try again.")
        except ValueError:
            printer.print_error("Invalid input. Please enter a number.")
