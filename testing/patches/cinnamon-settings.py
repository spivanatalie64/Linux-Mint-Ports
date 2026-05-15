#!/usr/bin/env python3
"""
Bootstrap for cinnamon-settings with modern sidebar layout.
Maintainer: Natalie Spiva <natalie@acreetionos.org>

This script replaces /usr/bin/cinnamon-settings to inject the modern
sidebar layout before the original cinnamon-settings.py runs.

It:
  1. Sets up the Python path
  2. Applies modern CSS theming
  3. Monkey-patches MainWindow with sidebar navigation
  4. Runs the original cinnamon-settings.py main()
"""

import os
import sys
import signal

# Detect modern layout preference
MODERN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modern")
CS_DIR = os.path.dirname(os.path.abspath(__file__))

USE_MODERN = os.environ.get("CINNAMON_MODERN_SETTINGS", "1") != "0"

if USE_MODERN and not os.path.exists(os.path.join(MODERN_DIR, "modern-settings.ui")):
    USE_MODERN = False

# Add paths
if MODERN_DIR not in sys.path:
    sys.path.insert(0, MODERN_DIR)
if CS_DIR not in sys.path:
    sys.path.insert(0, CS_DIR)

os.chdir(CS_DIR)

# Apply CSS and patch MainWindow before cinnamon-settings.py runs
if USE_MODERN:
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("XApp", "1.0")
    from gi.repository import Gdk

    # --- CSS theming ---
    CSS_FILE = os.path.join(MODERN_DIR, "modern-settings.css")
    if os.path.exists(CSS_FILE):
        from gi.repository import Gtk
        _css_provider = Gtk.CssProvider()
        try:
            _css_provider.load_from_path(CSS_FILE)
            _screen = Gdk.Screen.get_default()
            if _screen:
                Gtk.StyleContext.add_provider_for_screen(
                    _screen,
                    _css_provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
        except Exception as e:
            print(f"modern_bootstrap: CSS load failed: {e}", file=sys.stderr)

# --- Now import and patch MainWindow ---
from bin import util
util.strip_syspath_locals()

import argparse
from functools import cmp_to_key
import gettext
import glob
import locale
import subprocess
import time
import traceback
import typing
import unicodedata
import urllib.request as urllib
from pathlib import Path
from setproctitle import setproctitle

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("XApp", "1.0")
from gi.repository import Gio, GLib, Gtk, Pango, Gdk, XApp

from bin import capi, proxygsettings, SettingsWidgets
import config

gettext.install("cinnamon", "/usr/share/locale", names=["ngettext"])

menuName = _("System Settings")
menuComment = _("Control Center")


class SidePageData(typing.NamedTuple):
    sp: SettingsWidgets.SidePage
    name: str
    cat: str


WIN_WIDTH = 800
WIN_HEIGHT = 600
WIN_H_PADDING = 20

MIN_LABEL_WIDTH = 16
MAX_LABEL_WIDTH = 25
MIN_PIX_WIDTH = 100
MAX_PIX_WIDTH = 160

MOUSE_BACK_BUTTON = 8

CATEGORIES = [
    {"label": _("Appearance"),     "id": "appear",   "show": False, "icon": "cs-cat-appearance"},
    {"label": _("Preferences"),    "id": "prefs",    "show": False, "icon": "cs-cat-prefs"},
    {"label": _("Hardware"),       "id": "hardware", "show": False, "icon": "cs-cat-hardware"},
    {"label": _("Administration"),  "id": "admin",    "show": False, "icon": "cs-cat-admin"},
]

CONTROL_CENTER_MODULES = [
    [_("Network"),            "network",  "cs-network",  "hardware", _("network, wireless, wifi, ethernet, broadband, internet")],
    [_("Color"),              "color",    "cs-color",    "hardware", _("color, profile, display, printer, output")],
    [_("Graphics Tablet"),   "wacom",    "cs-tablet",   "hardware", _("wacom, digitize, tablet, graphics, calibrate, stylus")],
]

STANDALONE_MODULES = [
    [_("Printers"),          "system-config-printer",    "cs-printer",           "hardware", _("printers, laser, inkjet")],
    [_("Fingerprints"),      "fingwit",                  "fingwit",              "admin",    _("fingerprint")],
    [_("Firewall"),          "gufw",                     "cs-firewall",          "admin",    _("firewall, block, filter, programs")],
    [_("Firewall"),          "firewall-config",          "cs-firewall",          "admin",    _("firewall, block, filter, programs")],
    [_("Languages"),         "mintlocale",               "cs-language",          "prefs",    _("language, install, foreign")],
    [_("Input Method"),      "mintlocale-im",            "cs-input-method",      "prefs",    _("language, install, foreign, input, method, chinese, korean, japanese, typing")],
    [_("Account Details"),   "mintsysadm-settings-user",  "preferences-desktop-user", "prefs", _("user, account, password")],
    [_("System Information"),"mintreport",                "mintreport",           "hardware", _("info, usb, pci, gpu, bios, report, crash, system")],
    [_("System Administration"),"pkexec mintsysadm",     "mintsysadm",           "admin",    _("adminitration, grub, boot, system")],
    [_("Login Window"),      "pkexec lightdm-settings",  "cs-login",            "admin",    _("login, lightdm, mdm, gdm, manager, user, password, startup, switch")],
    [_("Login Window"),      "lightdm-gtk-greeter-settings-pkexec", "cs-login", "admin", _("login, lightdm, manager, settings, editor")],
    [_("Login Window"),      "gdm-settings",             "gdm-settings",        "admin",    _("login, gdm, manager, user, startup, switch")],
    [_("Driver Manager"),    "cinnamon-driver-manager",   "cs-drivers",          "admin",    _("video, driver, wifi, card, hardware, proprietary, nvidia, radeon, nouveau, fglrx")],
    [_("Nvidia Settings"),   "nvidia-settings",          "nvidia-settings",     "admin",     _("video, driver, proprietary, nvidia, settings")],
    [_("Software Sources"),  "pkexec mintsources",       "cs-sources",          "admin",    _("ppa, repository, package, source, download")],
    [_("Package Management"),"dnfdragora",               "dnfdragora",           "admin",    _("update, install, repository, package, source, download")],
    [_("Package Management"),"gpk-application",          "gpk-prefs",           "admin",    _("update, install, repository, package, source, download")],
    [_("Package Management"),"/usr/bin/octopi",          "octopi",              "admin",    _("update, install, repository, package, source, download")],
    [_("Package Management"),"pamac-manager",            "system-software-install","admin",   _("update, install, repository, package, source, download")],
    [_("Package Management"),"yumex",                    "yumex",                "admin",    _("update, install, repository, package, source, download")],
    [_("Users and Groups"),  "cinnamon-settings-users",  "cs-user-accounts",    "admin",     _("user, users, account, accounts, group, groups, password")],
    [_("Users"),             "mintsysadm --user",        "system-config-users",  "admin",     _("user, users, account, accounts, password")],
    [_("Bluetooth"),         "blueberry",                "cs-bluetooth",        "hardware",  _("bluetooth, dongle, transfer, mobile")],
    [_("Bluetooth"),         "blueman-manager",          "cs-bluetooth",        "hardware",  _("bluetooth, dongle, transfer, mobile")],
    [_("Manage Services"),   "systemd-manager-pkexec",    "cs-sources",          "admin",    _("systemd, units, services, systemctl, init")],
    [_("Disks"),            "gnome-disks",                "org.gnome.DiskUtility","hardware", _("disks, manage, hardware, management, hard, hdd, pendrive, format, erase, test, create, iso, ISO, disk, image")],
    [_("Online Accounts"),  "gnome-online-accounts-gtk", "gnome-online-accounts-gtk","prefs",_("google, microsoft, nextcloud, owncloud")],
]

ALTERNATE_MODULES = [
    [_("Software Sources"),  "software-properties-gtk", "software-properties-gtk","admin", _("ppa, repository, package, source, download, video, driver, wifi, card, hardware, proprietary, nvidia, radeon, nouveau, fglrx")],
    [_("Package Management"),"pkexec synaptic",          "synaptic",             "admin",    _("update, install, repository, package, source, download")],
]

TABS = {
    "accessibility": {"visual": 0, "keyboard": 1, "typing": 2, "mouse": 3},
    "applets":       {"installed": 0, "more": 1, "download": 1},
    "actions":       {"installed": 0, "more": 1, "download": 1, "layout": 2},
    "backgrounds":   {"images": 0, "settings": 1},
    "default":       {"preferred": 0, "removable": 1},
    "desklets":      {"installed": 0, "more": 1, "download": 1, "general": 2},
    "display":       {"layout": 0, "settings": 1},
    "effects":       {"default": 0},
    "extensions":    {"installed": 0, "more": 1, "download": 1},
    "gestures":      {"swipe": 0, "pinch": 1, "tap": 2, "settings": 3},
    "keyboard":      {"typing": 0, "shortcuts": 1, "layouts": 2},
    "mouse":         {"mouse": 0, "touchpad": 1},
    "power":         {"power": 0, "batteries": 1, "brightness": 2},
    "screensaver":   {"settings": 0, "customize": 1},
    "sound":         {"output": 0, "input": 1, "sounds": 2, "applications": 3},
    "themes":        {"simplified": 0, "themes": 1, "download": 2, "options": 3},
    "windows":       {"titlebar": 0, "behavior": 1, "alttab": 2, "tiling": 3},
    "workspaces":    {"osd": 0, "settings": 1},
}

CS_MODULE_ALIASES = {
    'universal-access': 'accessibility',
    'screen': 'display',
    'screens': 'display',
    'hotcorners': 'hotcorner',
    'colors': 'color',
    'me': 'user',
    'window': 'windows',
    'background': 'backgrounds',
    'infos': 'info',
    'networks': 'network',
    'panels': 'panel',
    'tablet': 'wacom',
}

SORT_CHOICES = {
    "name": "0", "score": "1", "date": "2", "installed": "3", "update": "4"
}

PYTHON_CS_MODULE_PATH = os.path.join(CS_DIR, "modules")
PYTHON_CS_MODULE_GLOB = os.path.join(PYTHON_CS_MODULE_PATH, "cs_*.py")
PYTHON_CS_MODULES = [Path(file).stem for file in glob.glob(PYTHON_CS_MODULE_GLOB)]
sys.path.append(PYTHON_CS_MODULE_PATH)


class MainWindow(Gio.Application):

    def side_view_nav(self, side_view, path, cat):
        if not USE_MODERN:
            selected_items = side_view.get_selected_items()
            if len(selected_items) > 0:
                self.deselect(cat)
                filtered_path = side_view.get_model().convert_path_to_child_path(selected_items[0])
                if filtered_path is not None:
                    iterator = self.store_by_cat[cat].get_iter(filtered_path)
                    sidePage = self.store_by_cat[cat].get_value(iterator, 2)
                    self.go_to_sidepage(sidePage, user_action=True)

    def _on_sidepage_hide_stack(self):
        self.stack_switcher.set_opacity(0)

    def _on_sidepage_show_stack(self):
        self.stack_switcher.set_opacity(1)

    def go_to_sidepage(self, sidePage, user_action=True):
        sidePage.build()
        if sidePage.is_standalone:
            return
        if not user_action:
            self.window.set_title(sidePage.name)
            self.window.set_icon_name(sidePage.icon)
        else:
            self.window.set_title(_("System Settings") + " > " + sidePage.name)

        if sidePage.stack:
            self.stack_switcher.set_stack(sidePage.stack)
            l = sidePage.stack.get_children()
            if len(l) > 0:
                if self.tab in range(len(l)):
                    sidePage.stack.set_visible_child(l[self.tab])
                    visible_child = sidePage.stack.get_visible_child()
                    if hasattr(visible_child, 'spices_sort_combo') and self.sort in range(5):
                        visible_child.spices_sort_combo.set_active(self.sort)
                        visible_child.sort_changed()
                else:
                    sidePage.stack.set_visible_child(l[0])
                if sidePage.stack.get_visible():
                    self.stack_switcher.set_opacity(1)
                else:
                    self.stack_switcher.set_opacity(0)
                if hasattr(sidePage, "connect_proxy"):
                    sidePage.connect_proxy("hide_stack", self._on_sidepage_hide_stack)
                    sidePage.connect_proxy("show_stack", self._on_sidepage_show_stack)
            else:
                self.stack_switcher.set_opacity(0)
        else:
            self.stack_switcher.set_opacity(0)

        if user_action:
            self.main_stack.set_visible_child_name("content_box_page")
            if hasattr(self, 'header_stack') and self.header_stack is not None:
                self.header_stack.set_visible_child_name("content_box")
        else:
            self.main_stack.set_visible_child_full("content_box_page", Gtk.StackTransitionType.NONE)
            if hasattr(self, 'header_stack') and self.header_stack is not None:
                self.header_stack.set_visible_child_full("content_box", Gtk.StackTransitionType.NONE)

        if USE_MODERN and hasattr(self, 'content_title_label') and self.content_title_label:
            self.content_title_label.set_text(sidePage.name)

        if USE_MODERN and hasattr(self, 'modern_sidebar'):
            self.modern_sidebar.select(sidePage.name)

        self.current_sidepage = sidePage
        width = 0
        for widget in self.top_bar:
            m, n = widget.get_preferred_width()
            width += n
        self.top_bar.set_size_request(width + 20, -1)
        self.calculate_bar_heights()
        self.maybe_resize(sidePage)

    def maybe_resize(self, sidePage):
        m, n = self.content_box.get_preferred_size()
        use_height = WIN_HEIGHT
        total_height = n.height + self.bar_heights + WIN_H_PADDING
        if not sidePage.size:
            if total_height > WIN_HEIGHT:
                use_height = total_height
        elif sidePage.size > 0:
            use_height = sidePage.size + self.bar_heights + WIN_H_PADDING
        elif sidePage.size == -1:
            use_height = total_height + self.bar_heights
        self.window.resize(WIN_WIDTH, use_height)

    def deselect(self, cat):
        if not USE_MODERN:
            for key in self.side_view:
                if key is not cat:
                    self.side_view[key].unselect_all()

    def __init__(self, parsed_args):
        Gio.Application.__init__(self,
                                 application_id=f"org.cinnamon.Settings_{os.getpid()}",
                                 flags=Gio.ApplicationFlags.NON_UNIQUE | Gio.ApplicationFlags.HANDLES_OPEN)
        self.builder = Gtk.Builder()
        self.builder.set_translation_domain('cinnamon')

        # Load modern or classic UI
        if USE_MODERN:
            modern_ui = os.path.join(MODERN_DIR, "modern-settings.ui")
            if os.path.exists(modern_ui):
                self.builder.add_from_file(modern_ui)
            else:
                self.builder.add_from_file(os.path.join(CS_DIR, "cinnamon-settings.ui"))
        else:
            self.builder.add_from_file(os.path.join(CS_DIR, "cinnamon-settings.ui"))

        self.window = XApp.GtkWindow(window_position=Gtk.WindowPosition.CENTER,
                                     default_width=800, default_height=600)

        main_box = self.builder.get_object("main_box")
        self.window.add(main_box)

        if USE_MODERN:
            main_box.get_style_context().add_class("cinnamon-settings-window")

        self.top_bar = self.builder.get_object("top_bar")
        self.side_view = {}
        self.main_stack = self.builder.get_object("main_stack")
        self.main_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.main_stack.set_transition_duration(150)

        self.header_stack = self.builder.get_object("header_stack")
        if self.header_stack:
            self.header_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
            self.header_stack.set_transition_duration(150)

        self.side_view_container = self.builder.get_object("category_box")
        self.side_view_sw = self.builder.get_object("side_view_sw")

        if self.side_view_sw:
            context = self.side_view_sw.get_style_context()
            context.add_class("cs-category-view")
            context.add_class("view")
            self.side_view_sw.show_all()

        self.content_box = self.builder.get_object("content_box")
        self.content_box_sw = self.builder.get_object("content_box_sw")
        if self.content_box_sw:
            self.content_box_sw.show_all()

        self.button_back = self.builder.get_object("button_back")
        if self.button_back:
            self.button_back.set_tooltip_text(_("Back to all settings"))
            button_image = self.builder.get_object("image1")
            if button_image:
                button_image.props.icon_size = Gtk.IconSize.MENU

        self.stack_switcher = self.builder.get_object("stack_switcher")

        self.search_entry = self.builder.get_object("search_box")
        if self.search_entry:
            self.search_entry.set_placeholder_text(_("Search"))
            self.search_entry.connect("changed", self.onSearchTextChanged)
            self.search_entry.connect("icon-press", self.onClearSearchBox)

        self.window.connect("destroy", self._quit)
        import signal as _sig
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, _sig.SIGTERM, self._quit)

        self.builder.connect_signals(self)
        self.sidePages = []
        self.settings = Gio.Settings.new("org.cinnamon")
        self.current_cat_widget = None
        self.current_sidepage = None
        self.c_manager = capi.CManager()
        self.content_box.c_manager = self.c_manager
        self.bar_heights = 0
        self.tab = -1
        self.sort = 1
        self.store_by_cat = {}
        self.storeFilter = {}

        # Modern sidebar state
        self.modern_sidebar_items = {}
        self.modern_category_labels = {}
        self.modern_current_selection = None

        self.load_ccc_modules()
        self.has_mintsources = False
        self.load_standalone_modules(STANDALONE_MODULES)
        if not self.has_mintsources:
            self.load_standalone_modules(ALTERNATE_MODULES)

        if parsed_args.module is not None:
            if self.load_sidepage_as_standalone(parsed_args):
                return

        self.init_settings_overview()

    def init_settings_overview(self):
        self.load_python_modules()
        localeStrKey = cmp_to_key(locale.strcoll)
        sidePagesKey = lambda m: localeStrKey(m[0].name)
        self.sidePages = sorted(self.sidePages, key=sidePagesKey)

        for sidepage in self.sidePages:
            sp, sp_id, sp_cat = sidepage
            if sidepage.cat not in self.store_by_cat:
                self.store_by_cat[sidepage.cat] = Gtk.ListStore(str, Gio.ThemedIcon, object, str)
                for category in CATEGORIES:
                    if category["id"] == sidepage.cat:
                        category["show"] = True
            name = sp.name
            if len(name) > 30:
                name = f"{name[:30]}..."
            self.store_by_cat[sp_cat].append([name, Gio.ThemedIcon.new(sp.icon), sp, sp_cat])

        self.min_label_length = 0
        self.min_pix_length = 0

        for cat in self.store_by_cat:
            char, pix = self.get_label_min_width(self.store_by_cat[cat])
            self.min_label_length = max(char, self.min_label_length)
            self.min_pix_length = max(pix, self.min_pix_length)
            self.storeFilter[cat] = self.store_by_cat[cat].filter_new()
            self.storeFilter[cat].set_visible_func(self.filter_visible_function)

        self.min_label_length += 2
        self.min_pix_length += 4
        self.min_label_length = max(self.min_label_length, MIN_LABEL_WIDTH)
        self.min_pix_length = max(self.min_pix_length, MIN_PIX_WIDTH)
        self.min_label_length = min(self.min_label_length, MAX_LABEL_WIDTH)
        self.min_pix_length = min(self.min_pix_length, MAX_PIX_WIDTH)

        self.displayCategories()

        self.window.set_title(_("System Settings"))
        if self.button_back:
            self.button_back.connect('clicked', self.back_to_icon_view)

        self.calculate_bar_heights()

        if self.search_entry:
            self.search_entry.grab_focus()

        self.window.connect("key-press-event", self.on_keypress)
        self.window.connect("button-press-event", self.on_buttonpress)
        self.window.show()

    def load_sidepage_as_standalone(self, args):
        if f"cs_{args.module}" in PYTHON_CS_MODULES:
            self.load_python_modules(only_module=args.module)

        if args.tab is not None:
            module_tabs = TABS.get(args.module, {"default": 0})
            if args.tab.isdecimal():
                self.tab = int(args.tab)
            elif args.tab in module_tabs.keys():
                self.tab = module_tabs[args.tab]

        if args.sort is not None:
            if args.sort.isdecimal():
                self.sort = int(args.sort)
            elif args.sort in SORT_CHOICES.keys():
                self.sort = int(SORT_CHOICES[args.sort])

        wm_class = f"cinnamon-settings {args.module}"
        self.window.set_wmclass(wm_class, wm_class)
        if self.button_back:
            self.button_back.hide()

        for sp_data in self.sidePages:
            if sp_data.name == args.module:
                self.go_to_sidepage(sp_data.sp, user_action=False)
                if sp_data.sp.is_standalone:
                    self.window.close()
                else:
                    self.window.show()
                return True
        return False

    def load_ccc_modules(self):
        for item in CONTROL_CENTER_MODULES:
            ccmodule = SettingsWidgets.CCModule(item[0], item[1], item[2], item[3], item[4], self.content_box)
            if ccmodule.process(self.c_manager):
                self.sidePages.append(SidePageData(ccmodule.sidePage, ccmodule.name, ccmodule.category))
            else:
                print("warning: failed to process CCC module", item[1])

    def load_standalone_modules(self, mods):
        for item in mods:
            samodule = SettingsWidgets.SAModule(item[0], item[1], item[2], item[3], item[4], self.content_box)
            if samodule.process():
                self.sidePages.append(SidePageData(samodule.sidePage, samodule.name, samodule.category))
                if 'mintsources' in samodule.name:
                    self.has_mintsources = True

    def load_python_modules(self, only_module=None):
        if only_module is not None:
            to_import = [f"cs_{only_module}"]
        else:
            to_import = PYTHON_CS_MODULES

        for module in map(__import__, to_import):
            try:
                mod = module.Module(self.content_box)
                if self.loadCheck(mod) and self.setParentRefs(mod):
                    self.sidePages.append(SidePageData(mod.sidePage, mod.name, mod.category))
            except:
                print(f"failed to load python module {module}", file=sys.stderr)
                traceback.print_exc()
        return True

    def do_activate(self):
        self.hold()

    def do_open(self, files, n_files, hint):
        self.hold()

    def on_keypress(self, widget, event):
        grab = False
        device = Gtk.get_current_event_device()
        if device.get_source() == Gdk.InputSource.KEYBOARD:
            grab = Gdk.Display.get_default().device_is_grabbed(device)
        if not grab and event.keyval == Gdk.KEY_BackSpace and (type(self.window.get_focus()) not in
                                                               (Gtk.TreeView, Gtk.Entry, Gtk.SpinButton, Gtk.TextView)):
            self.back_to_icon_view(None)
            return True
        return False

    def on_buttonpress(self, widget, event):
        if event.button == MOUSE_BACK_BUTTON:
            self.back_to_icon_view(None)
            return True
        return False

    def calculate_bar_heights(self):
        h = 0
        if self.top_bar:
            m, n = self.top_bar.get_preferred_size()
            h += n.height
        self.bar_heights = h

    def onSearchTextChanged(self, widget):
        if USE_MODERN:
            search_text = widget.get_text()
            self._modern_filter_sidebar(search_text)
        else:
            self.displayCategories()

    def onClearSearchBox(self, widget, position, event):
        if position == Gtk.EntryIconPosition.SECONDARY:
            if self.search_entry:
                self.search_entry.set_text("")

    def strip_accents(self, text):
        text = unicodedata.normalize('NFKD', text)
        return ''.join([c for c in text if not unicodedata.combining(c)])

    def filter_visible_function(self, model, iter, user_data=None):
        sidePage = model.get_value(iter, 2)
        if not self.search_entry:
            return True
        text = self.strip_accents(self.search_entry.get_text().lower())
        if self.strip_accents(sidePage.name.lower()).find(text) > -1 or \
           self.strip_accents(sidePage.keywords.lower()).find(text) > -1:
            return True
        return False

    # ========== MODERN SIDEBAR METHODS ==========
    def _modern_build_sidebar(self):
        """Build the sidebar navigation items, replacing the icon grid."""
        sidebar_content = self.builder.get_object("sidebar_content")
        if sidebar_content is None:
            return

        for child in sidebar_content.get_children():
            child.destroy()

        for category in CATEGORIES:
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
            self.modern_category_labels[category["id"]] = cat_label

            for sp_data in self.sidePages:
                if sp_data.cat == category["id"]:
                    item = self._modern_create_sidebar_item(sp_data)
                    sidebar_content.pack_start(item, False, False, 0)
                    self.modern_sidebar_items[sp_data.name] = item

        sidebar_content.show_all()

    def _modern_create_sidebar_item(self, sp_data):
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
        event_box.connect("button-press-event", self._modern_on_sidebar_click, sp_data)
        event_box.connect("enter-notify-event", self._modern_on_enter)
        event_box.connect("leave-notify-event", self._modern_on_leave)

        return event_box

    def _modern_on_sidebar_click(self, widget, event, sp_data):
        self._modern_select_sidebar(sp_data.name)
        self.go_to_sidepage(sp_data.sp, user_action=True)
        return True

    def _modern_on_enter(self, widget, event):
        widget.get_child().set_state_flags(Gtk.StateFlags.PRELIGHT, False)
        return False

    def _modern_on_leave(self, widget, event):
        widget.get_child().unset_state_flags(Gtk.StateFlags.PRELIGHT)
        return False

    def _modern_select_sidebar(self, name):
        for key, item in self.modern_sidebar_items.items():
            child = item.get_child()
            if key == name:
                child.set_state_flags(Gtk.StateFlags.SELECTED, True)
            else:
                child.unset_state_flags(Gtk.StateFlags.SELECTED | Gtk.StateFlags.ACTIVE)
        self.modern_current_selection = name

    def _modern_filter_sidebar(self, search_text):
        """Filter sidebar items based on search text."""
        search_text = search_text.lower()
        hidden_cats = set()

        for key, item in self.modern_sidebar_items.items():
            sp_data = None
            for s in self.sidePages:
                if s.name == key:
                    sp_data = s
                    break

            if sp_data and search_text:
                visible = (
                    self.strip_accents(search_text) in self.strip_accents(sp_data.sp.name.lower()) or
                    self.strip_accents(search_text) in self.strip_accents(sp_data.sp.keywords.lower())
                )
                item.set_visible(visible)
                if not visible:
                    hidden_cats.add(sp_data.cat)
            else:
                item.set_visible(True)

        for cat_id, label in self.modern_category_labels.items():
            if search_text:
                label.set_visible(cat_id not in hidden_cats)
            else:
                label.set_visible(True)

    # ========== END MODERN METHODS ==========

    def displayCategories(self):
        if USE_MODERN:
            self.modern_sidebar_items.clear()
            self.modern_category_labels.clear()
            self._modern_build_sidebar()
            side_view_sw = self.builder.get_object("side_view_sw")
            if side_view_sw:
                side_view_sw.show_all()
            return

        # Classic path
        widgets = self.side_view_container.get_children()
        for widget in widgets:
            widget.destroy()
        self.first_category_done = False
        for category in CATEGORIES:
            if category["show"] is True:
                self.prepCategory(category)
        self.side_view_container.show_all()

    def get_label_min_width(self, model):
        min_width_chars = 0
        min_width_pixels = 0
        icon_view = Gtk.IconView()
        iter = model.get_iter_first()
        while iter is not None:
            string = model.get_value(iter, 0)
            split_by_word = string.split(" ")
            for word in split_by_word:
                layout = icon_view.create_pango_layout(word)
                item_width, item_height = layout.get_pixel_size()
                if item_width > min_width_pixels:
                    min_width_pixels = item_width
                if len(word) > min_width_chars:
                    min_width_chars = len(word)
            iter = model.iter_next(iter)
        return min_width_chars, min_width_pixels

    def prepCategory(self, category):
        if USE_MODERN:
            return  # sidebar handles this

        self.storeFilter[category["id"]].refilter()
        if not self.anyVisibleInCategory(category):
            return
        if self.first_category_done:
            widget = Gtk.Separator.new(Gtk.Orientation.HORIZONTAL)
            self.side_view_container.pack_start(widget, False, False, 10)

        box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 4)
        img = Gtk.Image.new_from_icon_name(category["icon"], Gtk.IconSize.BUTTON)
        box.pack_start(img, False, False, 4)

        widget = Gtk.Label(yalign=0.5)
        widget.set_use_markup(True)
        widget.set_markup(f'<span size="12000">{category["label"]}</span>')
        box.pack_start(widget, False, False, 1)
        self.side_view_container.pack_start(box, False, False, 0)

        widget = Gtk.IconView.new_with_model(self.storeFilter[category["id"]])
        area = widget.get_area()
        widget.set_item_width(self.min_pix_length)
        widget.set_item_padding(0)
        widget.set_column_spacing(18)
        widget.set_row_spacing(18)
        widget.set_margin(20)

        pixbuf_renderer = Gtk.CellRendererPixbuf()
        text_renderer = Gtk.CellRendererText(
            ellipsize=Pango.EllipsizeMode.NONE,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
            wrap_width=0,
            width_chars=self.min_label_length,
            alignment=Pango.Alignment.CENTER,
            xalign=0.5
        )

        area.pack_start(pixbuf_renderer, True, True, False)
        area.pack_start(text_renderer, True, True, False)
        area.add_attribute(pixbuf_renderer, "gicon", 1)
        pixbuf_renderer.set_property("stock-size", Gtk.IconSize.DIALOG)
        pixbuf_renderer.set_property("follow-state", True)
        area.add_attribute(text_renderer, "text", 0)

        self.side_view[category["id"]] = widget
        self.side_view_container.pack_start(self.side_view[category["id"]], False, False, 0)
        self.first_category_done = True
        self.side_view[category["id"]].connect("item-activated", self.side_view_nav, category["id"])
        self.side_view[category["id"]].connect("button-release-event", self.button_press, category["id"])
        self.side_view[category["id"]].connect("keynav-failed", self.on_keynav_failed, category["id"])
        self.side_view[category["id"]].connect("selection-changed", self.on_selection_changed, category["id"])

    def button_press(self, widget, event, category):
        if event.button == 1:
            self.side_view_nav(widget, None, category)

    def anyVisibleInCategory(self, category):
        id = category["id"]
        iter = self.storeFilter[id].get_iter_first()
        visible = False
        while iter is not None:
            cat = self.storeFilter[id].get_value(iter, 3)
            visible = cat == category["id"]
            iter = self.storeFilter[id].iter_next(iter)
        return visible

    def setParentRefs(self, mod):
        try:
            mod._setParentRef(self.window)
        except AttributeError:
            pass
        return True

    def loadCheck(self, mod):
        try:
            return mod._loadCheck()
        except:
            return True

    def back_to_icon_view(self, widget):
        self.window.set_title(_("System Settings"))
        self.window.set_icon_name("preferences-desktop")
        self.window.resize(WIN_WIDTH, WIN_HEIGHT)

        children = self.content_box.get_children()
        for child in children:
            child.hide()
            if child.get_name() == "c_box":
                c_widgets = child.get_children()
                for c_widget in c_widgets:
                    c_widget.hide()

        if USE_MODERN:
            # In modern mode, return to sidebar overview
            self.modern_sidebar_items.clear()
            self.modern_category_labels.clear()
            self._modern_build_sidebar()
            self.main_stack.set_visible_child_name("side_view_page")
            if hasattr(self, 'header_stack') and self.header_stack:
                self.header_stack.set_visible_child_name("side_view")
        else:
            self.main_stack.set_visible_child_name("side_view_page")
            if hasattr(self, 'header_stack') and self.header_stack:
                self.header_stack.set_visible_child_name("side_view")

        if self.search_entry:
            self.search_entry.grab_focus()

        if self.current_sidepage and self.current_sidepage.module and hasattr(self.current_sidepage.module, "on_navigate_out_of_module"):
            self.current_sidepage.module.on_navigate_out_of_module()

        self.current_sidepage = None

    def _quit(self, *args):
        self.window.destroy()
        self.quit()