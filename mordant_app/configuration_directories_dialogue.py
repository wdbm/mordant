"""
Local directory selection for saving a temporary Mordant configuration

Copyright (C) 2026 William Breaden Madden
SPDX-License-Identifier: GPL-3.0-or-later
"""

import os
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk


class ConfigurationDirectoriesDialogue(Gtk.Dialog):
    """List local directories asynchronously without starting the desktop volume monitors."""

    def __init__(self, parent):
        super().__init__(
            title="Save temporary configuration as", transient_for=parent, modal=True,
            destroy_with_parent=True,
        )
        self.set_default_size(650, 440)
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.save = self.add_button("Save", Gtk.ResponseType.ACCEPT)
        self.save.add_css_class("suggested-action")

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=10,
            margin_top=12, margin_bottom=12, margin_start=12, margin_end=12,
        )
        self.get_content_area().append(box)
        box.append(Gtk.Label(
            label="Open a directory or enter a new directory path to create it when saving.",
            xalign=0, wrap=True,
        ))
        controls = Gtk.Box(spacing=6)
        box.append(controls)
        self.home = Gio.File.new_for_path(str(Path.home()))
        home = Gtk.Button(icon_name="user-home-symbolic", tooltip_text="Home directory")
        home.connect("clicked", lambda *_: self.set_current_directory(self.home))
        controls.append(home)
        self.up = Gtk.Button(icon_name="go-up-symbolic", tooltip_text="Parent directory")
        self.up.connect("clicked", lambda *_: self.set_current_directory(self.directory.get_parent()))
        controls.append(self.up)
        self.path = Gtk.Entry(hexpand=True, placeholder_text="Configuration directory")
        self.path.connect("changed", self._path_changed)
        self.path.connect("activate", self._open_path)
        controls.append(self.path)
        self.go = Gtk.Button(icon_name="go-next-symbolic", tooltip_text="Open directory")
        self.go.connect("clicked", self._open_path)
        controls.append(self.go)

        self.contents = Gtk.DirectoryList.new("standard::name,standard::display-name,standard::type", None)
        filtered = Gtk.FilterListModel.new(self.contents, Gtk.CustomFilter.new(
            lambda info: info.get_file_type() == Gio.FileType.DIRECTORY,
        ))
        self.directories = Gtk.SortListModel.new(filtered, Gtk.CustomSorter.new(self._compare))
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._setup_row)
        factory.connect("bind", self._bind_row)
        listing = Gtk.ListView.new(Gtk.NoSelection.new(self.directories), factory)
        listing.set_single_click_activate(True)
        listing.connect("activate", self._open_child)
        scroller = Gtk.ScrolledWindow(vexpand=True, has_frame=True)
        scroller.set_child(listing)
        box.append(scroller)
        self.status = Gtk.Label(xalign=0, wrap=True)
        box.append(self.status)
        self.contents.connect("notify::loading", self._update_status)
        self.connect("unrealize", lambda *_: self.contents.set_file(None))
        self.set_current_directory(self.home)

    @staticmethod
    def _compare(first, second, _data):
        a = first.get_display_name().casefold()
        b = second.get_display_name().casefold()
        return (a > b) - (a < b)

    @staticmethod
    def _setup_row(_factory, item):
        row = Gtk.Box(spacing=8, margin_start=6, margin_top=4, margin_bottom=4)
        row.append(Gtk.Image.new_from_icon_name("inode-directory-symbolic"))
        row.append(Gtk.Label(xalign=0))
        item.set_child(row)

    @staticmethod
    def _bind_row(_factory, item):
        item.get_child().get_last_child().set_text(item.get_item().get_display_name())

    def _update_status(self, *_):
        error = self.contents.get_error()
        if self.contents.is_loading():
            message = "Loading directories..."
        elif error:
            message = "Directory does not exist yet." if error.matches(
                Gio.io_error_quark(), Gio.IOErrorEnum.NOT_FOUND,
            ) else error.message
        else:
            message = "" if self.directories.get_n_items() else "No subdirectories."
        self.status.set_text(message)

    def _path_changed(self, *_):
        valid = bool(self.path.get_text().strip())
        self.save.set_sensitive(valid)
        self.go.set_sensitive(valid)

    def _open_path(self, *_):
        if self.go.get_sensitive():
            self.set_current_directory(self.get_file())

    def _open_child(self, _listing, position):
        name = self.directories.get_item(position).get_name()
        self.set_current_directory(self.directory.get_child(name))

    def set_current_directory(self, directory):
        self.directory = directory
        self.up.set_sensitive(directory.get_parent() is not None)
        self.path.set_text(directory.get_path())
        self.path.set_position(-1)
        self.contents.set_file(directory)

    def get_file(self):
        path = os.path.expanduser(self.path.get_text())
        return self.directory.resolve_relative_path(path)
