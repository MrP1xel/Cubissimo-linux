#!/bin/bash
# Fabrique dans dist/ le paquet .deb et l'archive portable. Usage : packaging/build.sh [deb|portable]
set -euo pipefail
cd "$(dirname "$0")/.."
ID=io.github.MrP1xel.Cubissimo
VERSION=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' src/cubissimo.py)
ARCH=$(dpkg --print-architecture)
mkdir -p build dist

deb() {
    local root=build/deb
    rm -rf "$root"
    install -d "$root/DEBIAN" "$root/usr/bin" "$root/usr/lib/cubissimo/vendor" "$root/usr/share/doc/cubissimo"
    install -m 644 src/*.py "$root/usr/lib/cubissimo/"
    install -Dm 644 -t "$root/usr/lib/cubissimo/icons" src/icons/*.svg
    # bleak est absent ou trop ancien dans les dépôts : il est livré avec l'application.
    python3 -m pip install --quiet --no-compile --target "$root/usr/lib/cubissimo/vendor" -r requirements.txt
    rm -rf "$root/usr/lib/cubissimo/vendor/bin"
    printf '%s\n' '#!/bin/sh' \
        'PYTHONPATH=/usr/lib/cubissimo/vendor PYTHONDONTWRITEBYTECODE=1 exec /usr/bin/python3 -s /usr/lib/cubissimo/cubissimo.py "$@"' \
        > "$root/usr/bin/cubissimo"
    chmod 755 "$root/usr/bin/cubissimo"
    install -Dm 644 "packaging/$ID.desktop" "$root/usr/share/applications/$ID.desktop"
    install -Dm 644 src/icons/cubissimo-principal.svg "$root/usr/share/icons/hicolor/scalable/apps/$ID.svg"
    install -m 644 README.md LICENSE "$root/usr/share/doc/cubissimo/"
    cat > "$root/DEBIAN/control" <<EOF
Package: cubissimo
Version: $VERSION
Architecture: $ARCH
Maintainer: MrP1xel <16755572+MrP1xel@users.noreply.github.com>
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Depends: python3 (>= 3.11), python3-gi, python3-gi-cairo, python3-numpy, gir1.2-gtk-4.0 (>= 4.12), gir1.2-adw-1 (>= 1.5), bluez
Section: games
Priority: optional
Homepage: https://github.com/MrP1xel/Cubissimo-linux
Description: Chronomètre pour Rubik's Cube connecté en Bluetooth
 Se connecte à un Rubik's Connected ou GoCube, affiche ses faces en direct
 et arrête le chronomètre dès que le cube est résolu.
EOF
    find "$root" -type d -exec chmod 755 {} +
    dpkg-deb --root-owner-group --build "$root" "dist/cubissimo_${VERSION}_${ARCH}.deb"
}

portable() {
    local name="cubissimo-$VERSION-linux-$(uname -m)"
    python3 -m PyInstaller --noconfirm --log-level WARN --workpath build/pyinstaller --distpath build/portable packaging/cubissimo.spec
    rm -rf "build/$name"
    mv build/portable/cubissimo "build/$name"
    cp README.md LICENSE "build/$name/"
    tar -C build -czf "dist/$name.tar.gz" "$name"
}

case "${1:-tout}" in
    deb) deb ;;
    portable) portable ;;
    tout) deb; portable ;;
    *) echo "Usage : $0 [deb|portable]" >&2; exit 2 ;;
esac
ls -lh dist
