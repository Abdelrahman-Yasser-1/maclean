class Maclean < Formula
  desc "Reclaim disk space on macOS: developer caches, simulators and app leftovers"
  homepage "https://github.com/Abdelrahman-Yasser-1/maclean"
  url "https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.2.0.tar.gz"
  sha256 "a6fd80f0e02f8d04c3577de2ce024bd10dc37344ac33a4177a600ae56c360773"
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
