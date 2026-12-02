import SpriteKit
import SwiftUI

@main
struct FlappyTunkiApp: App {
    var body: some Scene {
        WindowGroup {
            GameView()
        }
    }
}

/// Hosts the game scene full screen; the scene resizes to fill the view.
struct GameView: View {
    @State private var scene: GameScene = {
        let scene = GameScene(size: CGSize(width: 390, height: 844))
        scene.scaleMode = .resizeFill
        return scene
    }()

    var body: some View {
        SpriteView(scene: scene, preferredFramesPerSecond: 120, options: [.ignoresSiblingOrder])
            .ignoresSafeArea()
            .statusBarHidden()
            .persistentSystemOverlays(.hidden)
            .onAppear { GameCenter.shared.authenticate() }
    }
}
