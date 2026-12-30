cask "diffgrove" do
  version "1.28.1,6992"
  sha256 "8973b83d2efe3629440597d92d72e51d974f11391c8a65e9ce60796e2eb93b27"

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
