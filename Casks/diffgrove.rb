cask "diffgrove" do
  version "1.30.0,7094"
  sha256 "fc9e1c61107562b82b895f5de3e0f6c739aca2639123a52ebba7343f6db96530"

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
