class Maclean < Formula
  desc "Reclaim disk space on macOS: developer caches, simulators and app leftovers"
  homepage "https://github.com/Abdelrahman-Yasser-1/maclean"
  url "https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.2.1.tar.gz"
  sha256 "de54d295224fc693f67cbbfe64ce15f65795e14b1f0d22a9891bae4e85b54e8a"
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
