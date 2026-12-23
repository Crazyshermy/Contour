"""Copies Contour into your user folder and makes shortcuts. No admin rights needed."""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.join(os.environ["LOCALAPPDATA"], "Contour")
ENV = os.path.join(HOME, "python")
with open(os.path.join(HERE, "version.json"), encoding="utf-8") as h:
    VERSION = json.load(h)["version"]
APP = os.path.join(HOME, "versions", VERSION)
LAUNCH = os.path.join(HOME, "launch.py")


def shortcut(folder, args=""):
    """folder is a Windows special folder name: Desktop or Startup."""
    q = lambda v: "'" + v.replace("'", "''") + "'"
    ps = (f"$d=[Environment]::GetFolderPath('{folder}');$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Contour.lnk'));"
          f"$s.TargetPath={q(os.path.join(ENV, 'Scripts', 'pythonw.exe'))};"
          f"$s.Arguments={q(chr(34) + LAUNCH + chr(34) + args)};"
          f"$s.WorkingDirectory={q(HOME)};$s.IconLocation={q(os.path.join(HOME, 'icon.ico'))};$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    if sys.version_info < (3, 9):
        sys.exit("Contour needs Python 3.9 or newer.")
    print("Copying Contour...")
    os.makedirs(HOME, exist_ok=True)
    shutil.copytree(HERE, APP, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(os.path.join(HERE, "launch.py"), LAUNCH)
    shutil.copy2(os.path.join(HERE, "web", "icon.ico"), os.path.join(HOME, "icon.ico"))
    with open(os.path.join(HOME, "state.json"), "w", encoding="utf-8") as h:
        json.dump({"current": VERSION, "previous": None, "good": VERSION}, h)
    print("Setting up its own Python (your other projects aren't touched)...")
    if not os.path.isfile(os.path.join(ENV, "Scripts", "pythonw.exe")):
        subprocess.run([sys.executable, "-m", "venv", ENV], check=True)
    print("Adding the tray icon...")
    got = subprocess.run([os.path.join(ENV, "Scripts", "python.exe"), "-m", "pip", "install", "--quiet",
                          "--disable-pip-version-check", "-r", os.path.join(HERE, "requirements.txt")])
    if got.returncode:
        print("The tray icon couldn't be added. Contour still works from its window.")
    shortcut("Desktop")
    if input("Start Contour when Windows starts? (y/n) ").strip().lower().startswith("y"):
        shortcut("Startup", " --quiet")
    subprocess.Popen([os.path.join(ENV, "Scripts", "pythonw.exe"), LAUNCH], cwd=HOME)
    print("\nDone. Contour is opening, and there's a shortcut on your desktop.\nFrom now on it updates itself, so you can delete this folder and the zip.")


if __name__ == "__main__":
    main()
