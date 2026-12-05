pkgname=hyprvet
pkgver=0.1.0
pkgrel=1
pkgdesc="Check your Hyprland Lua config against the installed or upcoming version, with config snapshots on every update"
arch=('any')
url="https://github.com/realFelinora/hyprvet"
license=('MIT')
depends=('python' 'libarchive')
optdepends=('hyprland: the thing being checked')
source=("$pkgname-$pkgver.tar.gz::$url/archive/v$pkgver.tar.gz")
sha256sums=('8186830ba6cf899334dcec31f0793284b00dc0dd82ca74e58fe8916a5f21c7d7')

check() {
  cd "$pkgname-$pkgver"
  make test
}

package() {
  cd "$pkgname-$pkgver"
  make DESTDIR="$pkgdir" install
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
