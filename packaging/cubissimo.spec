# Version portable : Python, GTK 4 et libadwaita sont inclus.
from PyInstaller.utils.hooks import collect_submodules

a = Analysis(
    ["../src/cubissimo.py"],
    pathex=["../src"],
    datas=[("io.github.MrP1xel.Cubissimo.svg", "share/icons/hicolor/scalable/apps")],
    hiddenimports=["cairo", "gi._gi_cairo"]      # chargés par GTK au moment de dessiner
    + collect_submodules("bleak.backends.bluezdbus") + collect_submodules("dbus_fast"),
    hooksconfig={"gi": {"module-versions": {"Gtk": "4.0", "Gdk": "4.0", "Gsk": "4.0", "Adw": "1"},
                        "icons": ["Adwaita"], "themes": ["Adwaita"], "languages": ["fr"]}},
    excludes=["tkinter", "matplotlib", "PIL", "scipy", "pandas", "IPython", "pytest"],
)
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="cubissimo", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="cubissimo")
