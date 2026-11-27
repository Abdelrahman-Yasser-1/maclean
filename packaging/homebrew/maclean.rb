class Maclean < Formula
  desc "Reclaim disk space on macOS: developer caches, simulators and app leftovers"
  homepage "https://github.com/Abdelrahman-Yasser-1/maclean"
  url "https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.0.0.tar.gz"
  sha256 "9987b2731df77b8e57bb2b2e41fa8ca135566dcb882886ae2202aecec4dc122f"
  license "MIT"

  depends_on :macos

  def install
    bin.install "maclean"
    man1.install "docs/maclean.1"
  end

  test do
    assert_match "maclean #{version}", shell_output("#{bin}/maclean version")
    assert_match "derived", shell_output("#{bin}/maclean list --no-color")
  end
end
