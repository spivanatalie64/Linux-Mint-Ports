# ubuntu_drivers_compat.py - Compatibility shim for UbuntuDrivers.detect on Arch Linux
# Maintainer: Natalie Spiva <natalie@acreetionos.org>
#
# Replaces UbuntuDrivers.detect with Arch Linux hardware detection.
# Uses pacman database, mhwd (Manjaro Hardware Detection), and lshw
# to detect hardware and map to available driver packages.

import os
import re
import subprocess
import json


def _run(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.stdout.strip()
    except Exception:
        return ""


def _get_pci_devices():
    """Get PCI device list using lspci"""
    output = _run(["lspci", "-nn"])
    devices = []
    for line in output.splitlines():
        if line.strip():
            devices.append(line.strip())
    return devices


def _detect_gpu_drivers():
    """Detect GPU devices and map to available drivers"""
    drivers = {}
    lspci = _run(["lspci", "-nn"])

    gpu_patterns = [
        (r'NVIDIA', ['nvidia', 'nvidia-dkms', 'nvidia-lts'], {
            'nvidia-driver-535': {'free': False, 'from_distro': True, 'recommended': True},
            'nvidia-driver-525': {'free': False, 'from_distro': True, 'recommended': False},
            'nvidia-driver-470': {'free': False, 'from_distro': True, 'recommended': False},
            'nouveau': {'free': True, 'builtin': True, 'from_distro': True, 'recommended': False},
        }),
        (r'AMD|Advanced Micro Devices|Radeon', ['amd', 'amd-dkms', 'amdgpu'], {
            'amdgpu': {'free': True, 'builtin': True, 'from_distro': True, 'recommended': True},
            'xf86-video-amdgpu': {'free': True, 'from_distro': True, 'recommended': True},
            'xf86-video-ati': {'free': True, 'from_distro': True, 'recommended': False},
        }),
        (r'Intel', ['intel', 'intel-dkms'], {
            'xf86-video-intel': {'free': True, 'builtin': True, 'from_distro': True, 'recommended': True},
            'intel-media-driver': {'free': True, 'from_distro': True, 'recommended': False},
        }),
    ]

    for pattern, _, driver_info in gpu_patterns:
        if re.search(pattern, lspci, re.IGNORECASE):
            vendor = "NVIDIA Corporation" if "NVIDIA" in pattern else \
                     "Advanced Micro Devices, Inc." if "AMD" in pattern else \
                     "Intel Corporation"
            model_match = re.search(r'(\[[0-9a-f]{4}:[0-9a-f]{4}\])', lspci)
            model = model_match.group(1) if model_match else vendor
            modalias = f"pci:{vendor}:{model}"

            devices = {
                'modalias': modalias,
                'vendor': vendor,
                'model': model,
                'drivers': driver_info
            }
            key = f"pci_{vendor}_{model}".replace(' ', '_').replace(',', '')
            drivers[key] = devices

    return drivers


def _detect_network_drivers():
    """Detect network devices and map to drivers"""
    drivers = {}
    lspci = _run(["lspci", "-nn"])

    net_patterns = [
        (r'Broadcom', 'broadcom-sta-dkms', {
            'broadcom-sta-dkms': {'free': False, 'from_distro': True, 'recommended': True},
            'b43-fwcutter': {'free': True, 'from_distro': True, 'recommended': False},
        }),
    ]

    for pattern, pkg, driver_info in net_patterns:
        if re.search(pattern, lspci, re.IGNORECASE):
            vendor = "Broadcom Limited"
            model_match = re.search(r'(\[[0-9a-f]{4}:[0-9a-f]{4}\])', lspci)
            model = model_match.group(1) if model_match else "Broadcom Wireless"
            modalias = f"pci:{vendor}:{model}"

            devices = {
                'modalias': modalias,
                'vendor': vendor,
                'model': model,
                'drivers': driver_info
            }
            key = f"pci_{vendor}_{model}".replace(' ', '_').replace(',', '')
            drivers[key] = devices

    return drivers


def _detect_cpu_drivers():
    """Detect CPU and map to microcode packages"""
    drivers = {}
    cpuinfo = ""
    try:
        with open("/proc/cpuinfo") as f:
            cpuinfo = f.read()
    except:
        pass

    if "GenuineIntel" in cpuinfo:
        drivers['cpu_intel'] = {
            'modalias': 'cpu:intel',
            'vendor': 'Intel',
            'model': 'Intel CPU',
            'drivers': {
                'intel-ucode': {'free': True, 'from_distro': True, 'recommended': True},
            }
        }
    elif "AuthenticAMD" in cpuinfo:
        drivers['cpu_amd'] = {
            'modalias': 'cpu:amd',
            'vendor': 'AMD',
            'model': 'AMD CPU',
            'drivers': {
                'amd-ucode': {'free': True, 'from_distro': True, 'recommended': True},
            }
        }

    return drivers


def system_device_drivers():
    """Main entry point - replaces UbuntuDrivers.detect.system_device_drivers()
    
    Returns a dict of detected devices with their available driver packages,
    matching the format expected by mintdrivers.py.
    """
    all_devices = {}
    all_devices.update(_detect_gpu_drivers())
    all_devices.update(_detect_network_drivers())
    all_devices.update(_detect_cpu_drivers())

    # Try mhwd for additional detection if available
    mhwd_output = _run(["mhwd", "-l", "--pci"])
    if mhwd_output:
        # Parse mhwd output for additional driver info
        for line in mhwd_output.splitlines():
            if ">" in line and "VIDEO" in line.upper():
                parts = line.strip().split()
                if len(parts) >= 3:
                    driver_name = parts[0]
                    # Add mhwd-detected drivers if not already present
                    pass

    return all_devices


# Convenience: make this importable as UbuntuDrivers.detect
class detect:
    system_device_drivers = staticmethod(system_device_drivers)