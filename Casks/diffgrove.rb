cask "diffgrove" do
  version "1.29.1,7048"
  sha256 "e9b86f1a72b2d2531ad1d457993010f03113a2e79a3bbe073575bd976eac3b63"

  url "https://diffgrove.dev/releases/#{version.csv.first}-#{version.csv.second}/Diffgrove_#{version.csv.first}-#{version.csv.second}_aarch64.dmg"
  name "Diffgrove"
  desc "Git client for reviewing what coding agents change across worktrees"
  homepage "https://diffgrove.dev/"

  livecheck do
    url "https://api.diffgrove.dev/v1/updates/stable/latest.json"
    strategy :json do |json|
      json["version"]&.tr("+", ",")
    end
  end

  auto_updates true
  depends_on arch: :arm64
  depends_on macos: :tahoe

  app "Diffgrove.app"

  zap trash: [
    "~/.diffgrove",
    "~/Library/Application Support/com.diffgrove.Diffgrove",
    "~/Library/Caches/com.diffgrove.Diffgrove",
    "~/Library/Preferences/com.diffgrove.Diffgrove.plist",
    "~/Library/WebKit/com.diffgrove.Diffgrove",
  ]
end
