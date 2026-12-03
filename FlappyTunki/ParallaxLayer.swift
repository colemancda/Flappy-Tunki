#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
#endif

/// A row of one horizontally tiling frame that scrolls to the left.
///
/// The layer's origin is its bottom-left corner. `factor` is how fast it
/// moves compared with the pillars and ground (1 is the same speed).
final class ParallaxLayer: SKNode {
    let tileSize: CGSize
    private let factor: CGFloat
    private var offset: CGFloat = 0

    init(frame name: String, width: CGFloat, factor: CGFloat) {
        let atlas = SpriteAtlas.shared
        tileSize = atlas.size(name)
        self.factor = factor
        super.init()
        let count = Int((width / tileSize.width).rounded(.up)) + 1
        for index in 0..<count {
            let tile = atlas.sprite(name)
            tile.anchorPoint = .zero
            tile.position = CGPoint(x: CGFloat(index) * tileSize.width, y: 0)
            addChild(tile)
        }
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) is not used")
    }

    /// Moves the layer by `distance` points of world travel, rounding to
    /// whole screen pixels so the pixel art doesn't shimmer.
    func scroll(by distance: CGFloat, pixelScale: CGFloat) {
        offset = (offset + distance * factor).truncatingRemainder(dividingBy: tileSize.width)
        position.x = -(offset * pixelScale).rounded() / pixelScale
    }
}
