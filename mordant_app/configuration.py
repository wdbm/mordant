"""
Mordant configurations and configuration directory history

Copyright (C) 2026 William Breaden Madden
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .json_storage import read_json, write_json_atomic
from .recent_directories import RecentDirectoryStore, SaveSession
from .transfers import TransferManager


MAX_RECENT_CONFIGURATIONS = 5
RECENTS_FILENAME = "recent_directories.json"


def configuration_label(directory: Path | None) -> str:
    return str(directory) if directory is not None else "Temporary (this session only)"


def default_configuration_directory() -> Path:
    configured = os.environ.get("XDG_CONFIG_HOME")
    base = Path(configured).expanduser() if configured else Path.home() / ".config"
    return base / "mordant"


def default_configuration_history_file() -> Path:
    return default_configuration_directory() / "recent_configuration_directories.json"


class Configuration:
    """Own profile setup and save state, retaining undo across profile switches"""

    def __init__(
        self,
        directory: str | Path | None = None,
        history_file: str | Path | None = None,
        max_recents: int | None = None,
    ):
        self.history = ConfigurationHistory(history_file)
        self.max_recents = max_recents
        self.directory = None
        self.store = None
        self.session = None
        self._temporary_session = None
        self.manager = TransferManager()
        self.history_error = None
        if directory is None:
            target = default_configuration_directory().resolve()
            target.mkdir(parents=True, exist_ok=True)
        else:
            target = Path(directory).expanduser().resolve()
        self.switch(target, require_history=False)

    def create(self, directory: str | Path) -> Path:
        """Initialise a new configuration without replacing existing destinations."""
        target = self._create_directory(directory, [])
        self._activate_directory(target)
        return target

    def save_temporary(self, directory: str | Path) -> Path:
        """Keep the active session and redirect future changes to the new directory."""
        if self._temporary_session is None or self.session is not self._temporary_session:
            raise ValueError("No temporary configuration is active.")
        target = self._create_directory(directory, self.store.stored_paths())
        self.session.recent_store = RecentDirectoryStore(
            target / RECENTS_FILENAME, max_recents=self.max_recents,
        )
        self._temporary_session = None
        self._activate(target, self.session)
        return target

    def _create_directory(self, directory: str | Path, destinations: list[str]) -> Path:
        target = Path(directory).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        recents_file = target / RECENTS_FILENAME
        try:
            descriptor = os.open(recents_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError as error:
            raise FileExistsError(
                f"{target} already contains {RECENTS_FILENAME}. "
                "Use “Select another...” to open it or choose a different directory."
            ) from error

        created = None
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                created = os.fstat(stream.fileno())
                json.dump(destinations, stream, indent=2)
                stream.write("\n")
            self.history.remember(target)
        except OSError:
            # A concurrent save may already have replaced the file we created.
            if created and recents_file.exists() and os.path.samestat(created, recents_file.stat()):
                recents_file.unlink(missing_ok=True)
            raise

        self.history_error = None
        return target

    def switch(self, directory: str | Path, *, require_history: bool = True) -> Path:
        target = Path(directory).expanduser().resolve()
        if not target.exists():
            raise FileNotFoundError(f"Configuration directory is unavailable: {target}")
        if not target.is_dir():
            raise NotADirectoryError(f"Configuration path is not a directory: {target}")
        try:
            self.history.remember(target)
        except OSError as error:
            if require_history:
                raise
            self.history_error = f"Could not remember configuration directory: {error}"
        else:
            self.history_error = None
        if target != self.directory:
            self._activate_directory(target)
        return target

    def _activate_directory(self, directory: Path) -> None:
        store = RecentDirectoryStore(directory / RECENTS_FILENAME, max_recents=self.max_recents)
        self._activate(directory, SaveSession(store))

    def use_temporary(self) -> None:
        """Resume a parked temporary session, or start fresh if it is already active."""
        if self._temporary_session is not None and self.session is self._temporary_session:
            self._temporary_session.clear_recents()
            self._temporary_session = None
        if self._temporary_session is None:
            store = RecentDirectoryStore(None, max_recents=self.max_recents)
            self._temporary_session = SaveSession(store)
        self.history_error = None
        self._activate(None, self._temporary_session)

    def _activate(self, directory: Path | None, session: SaveSession) -> None:
        self.directory = directory
        self.session = session
        self.store = session.recent_store
        self.manager.recent_store = self.store

    def close(self) -> None:
        if self._temporary_session is not None:
            self._temporary_session.clear_recents()
            self._temporary_session = None
        self.manager.close()


class ConfigurationHistory:
    """Maintain a small, ordered list independently of any selected profile."""

    def __init__(
        self,
        path: str | Path | None = None,
        max_items: int = MAX_RECENT_CONFIGURATIONS,
    ):
        self.path = Path(path or default_configuration_history_file()).expanduser()
        self.max_items = max(1, int(max_items))

    def load(self) -> list[Path]:
        payload = read_json(self.path, [])
        values = payload.get("recent", []) if isinstance(payload, dict) else payload
        if not isinstance(values, list):
            return []
        result = []
        for value in values:
            try:
                directory = Path(value).expanduser().resolve()
            except (OSError, TypeError, ValueError):
                continue
            if directory not in result:
                result.append(directory)
        return result[:self.max_items]

    def remember(self, directory: str | Path) -> list[Path]:
        directory = Path(directory).expanduser().resolve()
        recent = [item for item in self.load() if item != directory]
        recent.insert(0, directory)
        recent = recent[:self.max_items]
        write_json_atomic(
            self.path,
            {"version": 1, "recent": [str(item) for item in recent]},
        )
        return recent
