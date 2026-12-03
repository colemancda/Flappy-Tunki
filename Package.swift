// swift-tools-version: 6.0
import PackageDescription

// Flappy Tunki for Linux (and any other desktop SDL3 runs on).
//
// The iOS app is built from FlappyTunki.xcodeproj with SpriteKit. This
// package builds the same game code against TunkiKit, a small part of the
// SpriteKit API drawn with SDL3. Shared files pick their backend with
// `#if TUNKI_SDL`.
let package = Package(
    name: "FlappyTunki",
    platforms: [.macOS(.v14)],
    products: [
        .executable(name: "flappy-tunki", targets: ["FlappyTunkiSDL"]),
    ],
    targets: [
        .systemLibrary(
            name: "CSDL3",
            path: "Linux/CSDL3",
            pkgConfig: "sdl3",
            providers: [.apt(["libsdl3-dev"]), .brew(["sdl3"])]
        ),
        .target(
            name: "TunkiKit",
            dependencies: ["CSDL3"],
            path: "Linux/TunkiKit"
        ),
        .executableTarget(
            name: "FlappyTunkiSDL",
            dependencies: ["TunkiKit", "CSDL3"],
            // Shared/ links to the game files in FlappyTunki/ and Sprites to
            // Art/Sprites, so both builds use the same code and art.
            path: "Linux/App",
            resources: [
                .copy("Sprites"),
            ],
            swiftSettings: [
                .define("TUNKI_SDL"),
            ]
        ),
    ]
)
