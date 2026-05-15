#!/usr/bin/env python3
"""
PKGBUILD Checker Program
Maintainer: Natalie Spiva <natalie@acreetionos.org>

This program checks PKGBUILD files for common issues and best practices.
It can be used as a skill replacement for checking Arch Linux PKGBUILD files.
"""

import os
import sys
import re
from pathlib import Path


def check_pkgbuild(file_path):
    """Check a PKGBUILD file for common issues."""
    issues = []
    
    try:
        with open(file_path, 'r') as f:
            content = f.read()
    except Exception as e:
        return [f"Error reading file: {e}"]
    
    # Check for required fields
    required_fields = ['pkgname', 'pkgver', 'pkgrel', 'pkgdesc', 'arch', 'license']
    for field in required_fields:
        if field not in content:
            issues.append(f"Missing required field: {field}")
    
    # Check for common mistakes
    if 'pkgname=' not in content:
        issues.append("Missing pkgname assignment")
    
    if 'pkgver=' not in content:
        issues.append("Missing pkgver assignment")
    
    if 'pkgrel=' not in content:
        issues.append("Missing pkgrel assignment")
    
    # Check for source array
    if 'source=' not in content:
        issues.append("Missing source array")
    
    # Check for package() function
    if 'package()' not in content:
        issues.append("Missing package() function")
    
    # Check for sha256sums
    if 'sha256sums=' not in content:
        issues.append("Missing sha256sums array")
    
    # Check for proper indentation
    lines = content.split('\n')
    for i, line in enumerate(lines, 1):
        if line.startswith(' ') and not line.startswith('  ') and not line.strip().startswith('#'):
            issues.append(f"Line {i}: Improper indentation (should use 2 spaces)")
    
    # Check for trailing whitespace
    for i, line in enumerate(lines, 1):
        if line.rstrip() != line and not line.strip().startswith('#'):
            issues.append(f"Line {i}: Trailing whitespace detected")
    
    return issues


def main():
    """Main function to check PKGBUILD files."""
    if len(sys.argv) < 2:
        print("Usage: pkgbuild-checker <file or directory>")
        sys.exit(1)
    
    target = sys.argv[1]
    
    if os.path.isfile(target):
        # Check single file
        if target.endswith('PKGBUILD'):
            issues = check_pkgbuild(target)
            if issues:
                print(f"\nIssues found in {target}:")
                for issue in issues:
                    print(f"  - {issue}")
            else:
                print(f"\n{target}: No issues found!")
        else:
            print(f"Error: {target} is not a PKGBUILD file")
    elif os.path.isdir(target):
        # Check all PKGBUILD files in directory
        pkgbuild_files = []
        for root, dirs, files in os.walk(target):
            for file in files:
                if file == 'PKGBUILD':
                    pkgbuild_files.append(os.path.join(root, file))
        
        if not pkgbuild_files:
            print(f"No PKGBUILD files found in {target}")
            return
        
        print(f"\nFound {len(pkgbuild_files)} PKGBUILD file(s) to check:\n")
        
        for pkgbuild_file in pkgbuild_files:
            issues = check_pkgbuild(pkgbuild_file)
            if issues:
                print(f"\nIssues found in {pkgbuild_file}:")
                for issue in issues:
                    print(f"  - {issue}")
            else:
                print(f"{pkgbuild_file}: No issues found!")
    else:
        print(f"Error: {target} does not exist")


if __name__ == '__main__':
    main()