# apt_compat.py - Compatibility shim providing apt module interface using pyalpm/pacman
# Maintainer: Natalie Spiva <natalie@acreetionos.org>
#
# This module provides drop-in replacements for python-apt's Cache, Package, and Version
# classes using pyalpm and pacman as backends. It allows Linux Mint Python applications
# to run on Arch Linux with minimal source changes.
#
# Usage: Place this file in the Python path, then `import apt` will load this shim.
#        Or: import apt_compat; apt_compat.install()  # patches sys.modules

import os
import subprocess
import sys
import re

try:
    import pyalpm
except ImportError:
    raise ImportError("pyalpm is required for apt_compat. Install it with: pacman -S python-pyalpm")

try:
    import pycman
except ImportError:
    pycman = None

try:
    import yay_manager
except ImportError:
    yay_manager = None


class Version:
    """Drop-in replacement for apt.package.Version"""

    def __init__(self, pkg, version_str, is_installed=False, is_candidate=False):
        self._package = pkg
        self.version = version_str
        self._is_installed = is_installed
        self._is_candidate = is_candidate

    @property
    def package(self):
        return self._package

    @property
    def summary(self):
        return self._package.summary

    def __str__(self):
        return self.version

    def __repr__(self):
        return f"<Version '{self.version}'>"


class Package:
    """Drop-in replacement for apt.package.Package"""

    def __init__(self, name, summary="", installed_version=None,
                 candidate_version=None, architecture="x86_64"):
        self.shortname = name
        self.name = name
        self.summary = summary
        self._installed_version = installed_version
        self._candidate_version = candidate_version
        self._architecture = architecture
        self.installed = Version(self, installed_version, is_installed=True) if installed_version else None
        self.candidate = Version(self, candidate_version, is_candidate=True) if candidate_version else None

    @property
    def is_installed(self):
        return self._installed_version is not None

    @property
    def architecture(self):
        return self._architecture

    def __repr__(self):
        return f"<Package '{self.name}'>"


class Cache(dict):
    """Drop-in replacement for apt.Cache using pyalpm and pacman"""

    def __init__(self):
        super().__init__()
        self._alpm = None
        self._db_local = None
        self._sync_dbs = []
        self._open()

    def _open(self):
        try:
            self._alpm = pyalpm.Handle("/", "/var/lib/pacman")
        except pyalpm.error:
            try:
                self._alpm = pyalpm.Handle("/", "/var/lib/pacman")
            except:
                self._alpm = None

        if self._alpm:
            self._db_local = self._alpm.get_localdb()
            self._sync_dbs = []
            for i in range(self._alpm.n_syncdbs()):
                try:
                    db = self._alpm.get_syncdb(i)
                    self._sync_dbs.append(db)
                except:
                    pass

    def _get_package_info(self, name):
        """Look up package info from local DB and sync DBs"""
        installed_version = None
        summary = ""
        arch = "x86_64"

        if self._db_local:
            local_pkg = self._db_local.get_pkg(name)
            if local_pkg:
                installed_version = local_pkg.version
                summary = local_pkg.desc or ""
                arch = local_pkg.arch or "x86_64"

        candidate_version = installed_version
        candidate_summary = summary

        for db in self._sync_dbs:
            pkg = db.get_pkg(name)
            if pkg:
                if candidate_version is None or pyalpm.vercmptest(pkg.version, candidate_version) > 0:
                    candidate_version = pkg.version
                    candidate_summary = pkg.desc or ""
                    arch = pkg.arch or "x86_64"
                if not summary:
                    summary = pkg.desc or ""

        return {
            'installed_version': installed_version,
            'candidate_version': candidate_version,
            'summary': summary or candidate_summary,
            'architecture': arch
        }

    def __getitem__(self, name):
        if isinstance(name, str):
            info = self._get_package_info(name)
            if info['candidate_version'] is None:
                raise KeyError(f"Package '{name}' not found in any repository")
            return Package(
                name=name,
                summary=info['summary'],
                installed_version=info['installed_version'],
                candidate_version=info['candidate_version'],
                architecture=info['architecture']
            )
        raise TypeError(f"Cache keys must be strings, not {type(name)}")

    def __contains__(self, name):
        try:
            self[name]
            return True
        except KeyError:
            return False

    def get(self, name, default=None):
        try:
            return self[name]
        except KeyError:
            return default

    def make_pkg_hash(self, pkg_type="apt"):
        """Compatibility method - returns a hash function for package identification"""
        def hash_func(pkg):
            return hash(pkg.name)
        return hash_func

    def update(self, fetch_progress=None, pulse_interval=0):
        """Update the package cache (equivalent to apt-get update / pacman -Sy)"""
        try:
            subprocess.run(["pacman", "-Sy", "--noconfirm"],
                         check=True, capture_output=True)
        except subprocess.CalledProcessError:
            pass
        self._open()

    def commit(self, fetch_progress=None, install_progress=None):
        """Commit any pending changes (not applicable for pacman - handled via PackageKit)"""
        pass

    def open(self, fetch_progress=None, pulse_interval=0):
        """Reopen/refresh the cache"""
        self._open()

    def close(self):
        """Close the cache"""
        pass


def get_apt_cache():
    """Convenience function to get an apt.Cache() instance"""
    return Cache()


class OpProgress:
    """Stub for apt.progress.base.OpProgress"""
    def __init__(self):
        pass

    def update(self, percent=None):
        pass

    def done(self):
        pass


class AcquireProgress:
    """Stub for apt.progress.text.AcquireProgress"""
    def __init__(self):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def update(self, percent=None):
        pass

    def done(self, item=None):
        pass

    def fail(self, item=None):
        pass

    def fetch(self, item):
        pass

    def pulse(self, owner):
        return True

    def media_change(self, medium, drive):
        return False


class InstallProgress:
    """Stub for apt.progress.base.InstallProgress"""
    def __init__(self):
        pass

    def start_update(self):
        pass

    def finish_update(self):
        pass

    def update_interface(self):
        pass

    def status_change(self, pkg, percent, status):
        pass

    def error(self, pkg, msg):
        pass

    def conffile_prompt(self, pkg, msg):
        pass


class FetchFailedException(Exception):
    """Drop-in for apt.cache.FetchFailedException"""
    pass


class ConnectionFailedException(Exception):
    """Drop-in for apt.cache.ConnectionFailedException"""
    pass


# Module-level attributes that Mint apps check
config = type('Config', (), {
    'set': lambda self, *args: None,
    'get': lambda self, *args: '',
})()

package = type('PackageModule', (), {
    'Version': Version,
})()

progress = type('ProgressModule', (), {
    'base': type('Base', (), {
        'OpProgress': OpProgress,
        'InstallProgress': InstallProgress,
        'AcquireProgress': AcquireProgress,
    })(),
    'text': type('Text', (), {
        'OpProgress': OpProgress,
        'AcquireProgress': AcquireProgress,
    })(),
})()

debfile = type('DebfileModule', (), {})()

cache = type('CacheModule', (), {
    'Cache': Cache,
    'FetchFailedException': FetchFailedException,
    'ConnectionFailedException': ConnectionFailedException,
})()


def install():
    """Install this module as the 'apt' module in sys.modules,
    so that `import apt` will use our compatibility shim."""
    sys.modules['apt'] = sys.modules[__name__]
    sys.modules['apt.cache'] = sys.modules[__name__]
    sys.modules['apt.progress'] = sys.modules[__name__]
    sys.modules['apt.progress.base'] = sys.modules[__name__]
    sys.modules['apt.progress.text'] = sys.modules[__name__]
    sys.modules['apt.package'] = sys.modules[__name__]
    sys.modules['apt.debfile'] = sys.modules[__name__]
    sys.modules['apt_pkg'] = sys.modules[__name__]


# Auto-install if this module is imported directly
install()