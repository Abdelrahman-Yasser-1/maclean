class Maclean < Formula
  desc "Reclaim disk space on macOS: developer caches, simulators and app leftovers"
  homepage "https://github.com/Abdelrahman-Yasser-1/maclean"
  url "https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.1.0.tar.gz"
  sha256 "e664e6aa1909aa7ad8e6a1ef7512ce4489b38c1824311bc636a8b726f0c4c8fd"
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
