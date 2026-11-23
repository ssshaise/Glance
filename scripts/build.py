"""One-click Production Packaging Script for Glance.

Builds the React frontend (Vite), runs PyInstaller to bundle the native Windows
executable, and optionally invokes Inno Setup compiler (ISCC.exe).
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
DIST_DIR = ROOT_DIR / "dist"
INSTALLER_DIR = ROOT_DIR / "dist-installer"


def step_build_web():
    print("\n📦 Step 1: Building React / Shadcn web frontend...")
    # Run npm run build
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    res = subprocess.run([npm_cmd, "run", "build"], cwd=WEB_DIR, shell=True)
    if res.returncode != 0:
        print("❌ Web build failed!")
        sys.exit(1)
    print("✅ Web bundle built successfully into web/dist")


def step_pyinstaller():
    print("\n🚀 Step 2: Running PyInstaller bundle...")
    spec_file = ROOT_DIR / "glance.spec"
    res = subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", str(spec_file)],
        cwd=ROOT_DIR,
    )
    if res.returncode != 0:
        print("❌ PyInstaller build failed!")
        sys.exit(1)
    print(f"✅ Executable bundle created at: {DIST_DIR / 'Glance' / 'Glance.exe'}")


def step_inno_setup():
    print("\n💿 Step 3: Checking for Inno Setup Compiler (ISCC)...")
    iscc_paths = [
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        shutil.which("ISCC.exe"),
    ]
    iscc_bin = next((p for p in iscc_paths if p and os.path.exists(p)), None)

    if iscc_bin:
        print(f"Found Inno Setup at: {iscc_bin}. Compiling installer...")
        iss_file = ROOT_DIR / "installer.iss"
        res = subprocess.run([iscc_bin, str(iss_file)], cwd=ROOT_DIR)
        if res.returncode == 0:
            print(f"🎉 Production Installer successfully generated in {INSTALLER_DIR}!")
        else:
            print("⚠️ Inno Setup returned non-zero exit code.")
    else:
        print("ℹ️ Inno Setup (ISCC.exe) not found on system path.")
        print(f"   The standalone folder is ready at: {DIST_DIR / 'Glance'}")
        print("   To generate the setup .exe, install Inno Setup 6 from https://jrsoftware.org/isdl.php and run:")
        print("   ISCC.exe installer.iss")


def main():
    print("==================================================")
    print("   ✦ Glance Production Packaging Pipeline ✦      ")
    print("==================================================")
    step_build_web()
    step_pyinstaller()
    step_inno_setup()
    print("\n✨ Packaging complete!")


if __name__ == "__main__":
    main()
