#!/usr/bin/env python3
"""
Modern Settings Integration Patch for Cinnamon Settings
Maintainer: Natalie Spiva <natalie@acreetionos.org>

This module patches MainWindow at runtime to replace the icon-grid category
view with a modern sidebar navigation, similar to GNOME 46+ and macOS Settings.

Activate by setting CINNAMON_MODERN_SETTINGS=1 before launching cinnamon-settings.
The patch auto-detects modern-settings.ui presence as a fallback.

Integration:
  1. sys.path injects this module
  2. Monkey-patches MainWindow.__init__
  3. Replaces prepCategory/displayCategories with sidebar builder
  4. Loads modern-settings.css as a GTK theme override
  5. Uses modern-settings.ui layout (sidebar + content two-column)
"""

import os
import sys
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('XApp', '1.0')
from gi.repository import Gio, GLib, Gtk, Pango, Gdk, XApp

CURRENT_PATH = os.path.dirname(os.path.abspath(__file__))

MODERN_CSS_FILE = os.path.join(CURRENT_PATH, "modern-settings.css")
MODERN_UI_FILE = os.path.join(CURRENT_PATH, "modern-settings.ui")


def apply_modern_css():
    screen = Gdk.Screen.get_default()
    if screen is None:
        return False
    if not os.path.exists(MODERN_CSS_FILE):
        return False
    css_provider = Gtk.CssProvider()
    try:
        css_provider.load_from_path(MODERN_CSS_FILE)
        Gtk.StyleContext.add_provider_for_screen(
            screen,
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        return True
    except Exception as e:
        print(f"modern_settings: Failed to load CSS: {e}", file=sys.stderr)
        return False


def should_use_modern():
    env = os.environ.get('CINNAMON_MODERN_SETTINGS', '')
    if env == '1':
        return True
    if env == '0':
        return False
    return os.path.exists(MODERN_UI_FILE)


class ModernSidebarBuilder:
    """Builds and manages the sidebar navigation replacing the icon grid."""

    def __init__(self, main_window):
        self.main_window = main_window
        self.sidebar_items = {}
        self.category_widgets = {}
        self.current_selection = None

    def build_sidebar_content(self):
        """Populate the sidebar with category headers and setting items."""
        sidebar_content = self.main_window.builder.get_object("sidebar_content")
        if sidebar_content is None:
            return

        for child in sidebar_content.get_children():
            child.destroy()

        for category in self.main_window.CATEGORIES:
            if not category.get("show", False):
                continue

            cat_label = Gtk.Label()
            cat_label.set_text(category["label"])
            cat_label.set_xalign(0)
            cat_label.get_style_context().add_class("cs-sidebar-category")
            cat_label.set_margin_top(12)
            cat_label.set_margin_bottom(4)
            cat_label.set_margin_start(16)
            cat_label.set_margin_end(12)
            sidebar_content.pack_start(cat_label, False, False, 0)
            self.category_widgets[category["id"]] = cat_label

            for sp_data in self.main_window.sidePages:
                if sp_data.cat == category["id"]:
                    item = self._create_sidebar_item(sp_data)
                    sidebar_content.pack_start(item, False, False, 0)
                    self.sidebar_items[sp_data.name] = item

        sidebar_content.show_all()

    def _create_sidebar_item(self, sp_data):
        """Create a single sidebar navigation row."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.get_style_context().add_class("cs-sidebar-item")
        box.set_margin_start(8)
        box.set_margin_end(8)

        icon = Gtk.Image.new_from_icon_name(sp_data.sp.icon, Gtk.IconSize.MENU)
        icon.get_style_context().add_class("cs-sidebar-item-icon")
        box.pack_start(icon, False, False, 0)

        label = Gtk.Label(label=sp_data.sp.name, xalign=0)
        label.get_style_context().add_class("cs-sidebar-item-label")
        box.pack_start(label, True, True, 0)

        event_box = Gtk.EventBox()
        event_box.add(box)
        event_box.set_visible_window(False)
        event_box.connect("button-press-event", self._on_item_clicked, sp_data)
        event_box.connect("enter-notify-event", self._on_enter)
        event_box.connect("leave-notify-event", self._on_leave)

        return event_box

    def _on_item_clicked(self, widget, event, sp_data):
        self.select(sp_data.name)
        self.main_window.go_to_sidepage(sp_data.sp, user_action=True)
        return True

    def _on_enter(self, widget, event):
        widget.get_child().set_state_flags(Gtk.StateFlags.PRELIGHT, False)
        return False

    def _on_leave(self, widget, event):
        widget.get_child().unset_state_flags(Gtk.StateFlags.PRELIGHT)
        return False

    def select(self, name):
        for key, item in self.sidebar_items.items():
            child = item.get_child()
            if key == name:
                child.set_state_flags(Gtk.StateFlags.SELECTED, True)
            else:
                child.unset_state_flags(Gtk.StateFlags.SELECTED | Gtk.StateFlags.ACTIVE)
        self.current_selection = name

    def deselect_all(self):
        for item in self.sidebar_items.values():
            item.get_child().unset_state_flags(Gtk.StateFlags.SELECTED | Gtk.StateFlags.ACTIVE)
        self.current_selection = None

    def filter_search(self, search_text):
        """Filter sidebar items based on search text."""
        search_text = search_text.lower()
        hidden_cats = set()

        for key, item in self.sidebar_items.items():
            sp_data = None
            for s in self.main_window.sidePages:
                if s.name == key:
                    sp_data = s
                    break

            if search_text:
                visible = (
                    search_text in sp_data.sp.name.lower() or
                    (hasattr(sp_data.sp, 'keywords') and search_text in sp_data.sp.keywords.lower())
                )
                item.set_visible(visible)
                if not visible:
                    hidden_cats.add(sp_data.cat)
            else:
                item.set_visible(True)

        for cat_id, widget in self.category_widgets.items():
            widget.set_visible(cat_id not in hidden_cats if search_text else True)


_original_init = None
_original_init_settings_overview = None
_original_display_categories = None
_original_prep_category = None
_original_back_to_icon_view = None
_original_on_search_text_changed = None
_original_go_to_sidepage = None


def _patched_init(self, parsed_args):
    _original_init(self, parsed_args)

    self.modern_sidebar = ModernSidebarBuilder(self)

    content_title = self.builder.get_object("content_title")
    if content_title:
        self.content_title_label = content_title

    sidebar_box = self.builder.get_object("sidebar_box")
    if sidebar_box:
        sidebar_box.get_style_context().add_class("cs-sidebar")

    main_box = self.builder.get_object("main_box")
    if main_box:
        main_box.get_style_context().add_class("cinnamon-settings-window")


def _patched_init_settings_overview(self):
    _original_init_settings_overview(self)

    if not should_use_modern():
        return

    self.modern_sidebar.build_sidebar_content()
    content_title = self.builder.get_object("content_title")
    if content_title:
        self.content_title_label = content_title

    main_box = self.builder.get_object("main_box")
    if main_box:
        main_box.get_style_context().add_class("cinnamon-settings-window")

    self.main_stack.set_visible_child_name("side_view_page")


def _patched_display_categories(self):
    if not should_use_modern():
        _original_display_categories(self)
        return

    self.modern_sidebar.sidebar_items.clear()
    self.modern_sidebar.category_widgets.clear()
    self.modern_sidebar.build_sidebar_content()

    side_view_sw = self.builder.get_object("side_view_sw")
    if side_view_sw:
        side_view_sw.show_all()


def _patched_prep_category(self, category):
    if not should_use_modern():
        _original_prep_category(self, category)
        return


def _patched_back_to_icon_view(self, widget):
    if not should_use_modern():
        _original_back_to_icon_view(self, widget)
        return

    self.window.set_title(_("System Settings"))
    self.window.set_icon_name("preferences-desktop")
    self.window.resize(800, 600)

    children = self.content_box.get_children()
    for child in children:
        child.hide()
        if child.get_name() == "c_box":
            c_widgets = child.get_children()
            for c_widget in c_widgets:
                c_widget.hide()

    self.modern_sidebar.deselect_all()
    self.main_stack.set_visible_child_name("side_view_page")

    if hasattr(self, 'header_stack') and self.header_stack is not None:
        self.header_stack.set_visible_child_name("side_view")

    self.search_entry.grab_focus()

    if self.current_sidepage and self.current_sidepage.module and hasattr(self.current_sidepage.module, "on_navigate_out_of_module"):
        self.current_sidepage.module.on_navigate_out_of_module()

    self.current_sidepage = None


def _patched_on_search_text_changed(self, widget):
    if not should_use_modern():
        _original_on_search_text_changed(self, widget)
        return

    search_text = widget.get_text()
    self.modern_sidebar.filter_search(search_text)


def _patched_go_to_sidepage(self, sidePage, user_action=True):
    _original_go_to_sidepage(self, sidePage, user_action)

    if not should_use_modern():
        return

    if hasattr(self, 'content_title_label') and self.content_title_label is not None:
        self.content_title_label.set_text(sidePage.name)

    if sidePage.name in self.modern_sidebar.sidebar_items:
        self.modern_sidebar.select(sidePage.name)


def apply_patches():
    """Apply all modern settings patches to MainWindow."""
    if not should_use_modern():
        return False

    from cinnamon_settings import MainWindow

    global _original_init, _original_init_settings_overview, _original_display_categories
    global _original_prep_category, _original_back_to_icon_view
    global _original_on_search_text_changed, _original_go_to_sidepage

    _original_init = MainWindow.__init__
    _original_init_settings_overview = MainWindow.init_settings_overview
    _original_display_categories = MainWindow.displayCategories
    _original_prep_category = MainWindow.prepCategory
    _original_back_to_icon_view = MainWindow.back_to_icon_view
    _original_on_search_text_changed = MainWindow.onSearchTextChanged
    _original_go_to_sidepage = MainWindow.go_to_sidepage

    MainWindow.__init__ = _patched_init
    MainWindow.init_settings_overview = _patched_init_settings_overview
    MainWindow.displayCategories = _patched_display_categories
    MainWindow.prepCategory = _patched_prep_category
    MainWindow.back_to_icon_view = _patched_back_to_icon_view
    MainWindow.onSearchTextChanged = _patched_on_search_text_changed
    MainWindow.go_to_sidepage = _patched_go_to_sidepage

    GLib.idle_add(apply_modern_css)

    return True