cask "diffgrove" do
  version "1.29.2,7073"
  sha256 "42b987f486ef02a915d79a04e2fd2d84e7c045ab58e69e6cdb0686a25d3b2bf5"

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
