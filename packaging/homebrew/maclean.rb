class Maclean < Formula
  desc "Reclaim disk space on macOS: developer caches, simulators and app leftovers"
  homepage "https://github.com/Abdelrahman-Yasser-1/maclean"
  url "https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.2.2.tar.gz"
  sha256 "275e0d5d13aa07719774449038971625f126b7a40f91c60fc74236ba9b7ac103"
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
