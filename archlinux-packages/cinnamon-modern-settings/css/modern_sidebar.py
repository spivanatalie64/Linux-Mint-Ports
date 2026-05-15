#!/usr/bin/env python3
"""
Modern Settings Sidebar Patch for Cinnamon Settings
Maintainer: Natalie Spiva <natalie@acreetionos.org>

This patch replaces the icon-grid category view with a modern sidebar
navigation, similar to GNOME 45+ and Windows 11 Settings.

Apply this patch by:
1. Replacing the cinnamon-settings.ui with the modern version
2. Loading modern-settings.css as a theme override
3. The Python code in cinnamon-settings.py will auto-detect the sidebar layout

To enable, set the CINNAMON_MODERN_SETTINGS=1 environment variable,
or the patch will auto-enable if modern-settings.ui is found.
"""

import os
import sys
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('XApp', '1.0')
from gi.repository import Gio, GLib, Gtk, Pango, Gdk, XApp


# Modern color palette (Catppuccin Mocha - Dark)
MODERN_COLORS = {
    'bg_main': '#1e1e2e',
    'bg_sidebar': '#181825',
    'bg_card': '#313244',
    'bg_card_hover': '#45475a',
    'bg_card_active': '#585b70',
    'bg_search': '#313244',
    'text_primary': '#cdd6f4',
    'text_secondary': '#a6adc8',
    'text_dim': '#6c7086',
    'border_color': '#45475a',
    'accent': '#89b4fa',  # Blue accent - will be overridden by theme
}

# Modern color palette (Catppuccin Latte - Light)
MODERN_COLORS_LIGHT = {
    'bg_main': '#eff1f5',
    'bg_sidebar': '#e6e9ef',
    'bg_card': '#ffffff',
    'bg_card_hover': '#ccd0da',
    'bg_card_active': '#bac2de',
    'bg_search': '#ccd0da',
    'text_primary': '#4c4f69',
    'text_secondary': '#6c6f85',
    'text_dim': '#9ca0b0',
    'border_color': '#ccd0da',
    'accent': '#89b4fa',
}


def is_dark_theme():
    """Detect if the current GTK theme is dark."""
    settings = Gio.Settings.new('org.cinnamon.desktop.interface')
    theme = settings.get_string('gtk-theme')
    if theme:
        return any(x in theme.lower() for x in ['dark', 'adwaita-dark'])
    return False


class ModernSidebar:
    """Sidebar navigation replacing the icon grid view.
    
    Creates a vertical list of navigation items organized by category,
    with icons, labels, and search filtering.
    """

    def __init__(self, main_window, categories, side_pages):
        self.main_window = main_window
        self.categories = categories
        self.side_pages = side_pages
        self.sidebar_buttons = {}
        self.category_labels = {}
        self.current_selection = None
        
    def create_sidebar(self):
        """Build the sidebar GTK widgets."""
        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sidebar_box.get_style_context().add_class('cs-sidebar')
        
        for category in self.categories:
            if not category.get('show', False):
                continue
                
            # Category header label
            label = Gtk.Label()
            label.set_text(category['label'].upper())
            label.set_xalign(0)
            label.get_style_context().add_class('cs-sidebar-category')
            label.set_margin_top(12)
            label.set_margin_bottom(4)
            label.set_margin_start(16)
            label.set_margin_end(12)
            sidebar_box.pack_start(label, False, False, 0)
            self.category_labels[category['id']] = label
            
            # Settings items under this category
            for sp_data in self.side_pages:
                if sp_data.cat == category['id']:
                    btn = self._create_sidebar_item(sp_data)
                    sidebar_box.pack_start(btn, False, False, 0)
                    self.sidebar_buttons[sp_data.name] = btn
        
        return sidebar_box
    
    def _create_sidebar_item(self, sp_data):
        """Create a single sidebar navigation item."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.get_style_context().add_class('cs-sidebar-item')
        box.set_margin_start(8)
        box.set_margin_end(8)
        
        # Icon
        icon = Gtk.Image.new_from_icon_name(sp_data.sp.icon, Gtk.IconSize.MENU)
        icon.get_style_context().add_class('cs-sidebar-item-icon')
        box.pack_start(icon, False, False, 0)
        
        # Label
        label = Gtk.Label(label=sp_data.sp.name, xalign=0)
        label.get_style_context().add_class('cs-sidebar-item-label')
        box.pack_start(label, True, True, 0)
        
        # Make it clickable
        event_box = Gtk.EventBox()
        event_box.add(box)
        event_box.set_visible_window(False)
        event_box.connect('button-press-event', self._on_item_clicked, sp_data)
        event_box.connect('enter-notify-event', self._on_item_hover)
        event_box.connect('leave-notify-event', self._on_item_unhover)
        
        return event_box
    
    def _on_item_clicked(self, widget, event, sp_data):
        """Handle sidebar item click."""
        self.select_item(sp_data.name)
        return True
    
    def _on_item_hover(self, widget, event):
        """Handle hover effect."""
        widget.get_child().set_state_flags(Gtk.StateFlags.PRELIGHT, False)
        return False
    
    def _on_item_unhover(self, widget, event):
        """Handle unhover effect."""
        widget.get_child().unset_state_flags(Gtk.StateFlags.PRELIGHT)
        return False
    
    def select_item(self, name):
        """Select a sidebar item and deselect others."""
        # Deselect all
        for key, btn in self.sidebar_buttons.items():
            if key != name:
                btn.get_child().unset_state_flags(Gtk.StateFlags.SELECTED)
                btn.get_child().unset_state_flags(Gtk.StateFlags.ACTIVE)
        
        # Select the target
        if name in self.sidebar_buttons:
            self.sidebar_buttons[name].get_child().set_state_flags(Gtk.StateFlags.SELECTED, True)
            self.current_selection = name
            
            # Navigate to the side page
            sp_data = None
            for s in self.side_pages:
                if s.name == name:
                    sp_data = s
                    break
            
            if sp_data and self.main_window:
                self.main_window.go_to_sidepage(sp_data.sp, user_action=True)
    
    def filter_by_search(self, search_text):
        """Filter sidebar items based on search text."""
        search_text = search_text.lower()
        hidden_categories = set()
        
        for key, btn in self.sidebar_buttons.items():
            label = btn.get_child().get_children()[1] if len(btn.get_child().get_children()) > 1 else None
            sp_data = None
            for s in self.side_pages:
                if s.name == key:
                    sp_data = s
                    break
            
            if sp_data and search_text:
                # Check name and keywords
                visible = (search_text in sp_data.sp.name.lower() or 
                          search_text in sp_data.sp.keywords.lower() if hasattr(sp_data.sp, 'keywords') else False)
                btn.set_visible(visible)
                if not visible:
                    hidden_categories.add(sp_data.cat)
            else:
                btn.set_visible(True)
        
        # Show/hide category labels
        for cat_id, label in self.category_labels.items():
            if search_text:
                label.set_visible(cat_id not in hidden_categories)
            else:
                label.set_visible(True)


def apply_modern_css():
    """Apply the modern CSS theme to the settings window."""
    css_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                            'modern-settings.css')
    
    if not os.path.exists(css_file):
        # Try system path
        css_file = '/usr/share/cinnamon/cinnamon-settings/modern-settings.css'
    
    if os.path.exists(css_file):
        css_provider = Gtk.CssProvider()
        try:
            css_provider.load_from_path(css_file)
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(),
                css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            return True
        except Exception as e:
            print(f"Failed to load modern CSS: {e}", file=sys.stderr)
    
    return False


def should_use_modern_layout():
    """Check if modern layout should be used."""
    # Check environment variable
    if os.environ.get('CINNAMON_MODERN_SETTINGS', '1') == '1':
        return True
    
    # Check if modern UI file exists
    ui_file = '/usr/share/cinnamon/cinnamon-settings/modern-settings.ui'
    if os.path.exists(ui_file):
        return True
    
    return False