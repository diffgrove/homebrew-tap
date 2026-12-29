cask "diffgrove" do
  version "1.28.0,6984"
  sha256 "2321b65a21c7a701023936ac5e02633cb9b118bdd4f4e2853ee178449ffbb798"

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
