#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
#endif

/// A top and a bottom Inca pillar with a gap between them.
///
/// The node's x is the pillars' centre line; its y is the scene's, so the
/// gap edges and hit rectangles are in scene coordinates vertically and
/// relative to the centre line horizontally.
final class PillarPair: SKNode {
    /// Scene x of the centre line, before rounding to screen pixels.
    var centerX: CGFloat
    let gapBottom: CGFloat
    var scored = false
    private(set) var hitRects: [CGRect] = []

    init(centerX: CGFloat, gapBottom: CGFloat, gapTop: CGFloat, groundTop: CGFloat, sceneHeight: CGFloat) {
        self.centerX = centerX
        self.gapBottom = gapBottom
        super.init()
        let atlas = SpriteAtlas.shared
        let info = atlas.manifest.pillar
        let body = atlas.size("pillar_body")
        let shaftX = -(body.width / 2).rounded(.down)

        // Bottom pillar: the up cap's first stone row sits on the gap's lower
        // edge (plants grow above it); its shaft continues in body tiles.
        let capUp = atlas.sprite("pillar_cap_up")
        capUp.anchorPoint = CGPoint(x: 0, y: 1)
        let capUpX = -(capUp.size.width / 2).rounded(.down)
        capUp.position = CGPoint(x: capUpX, y: gapBottom + CGFloat(info.capUpSolidTop))
        addChild(capUp)
        var top = capUp.position.y - capUp.size.height
        while top > groundTop - body.height {
            let tile = atlas.sprite("pillar_body")
            tile.anchorPoint = CGPoint(x: 0, y: 1)
            tile.position = CGPoint(x: shaftX, y: top)
            addChild(tile)
            top -= body.height
        }

        // Top pillar: the down cap's last stone row ends at the gap's upper
        // edge (vines hang below it, in the gap); body tiles go up from it.
        let capDown = atlas.sprite("pillar_cap_down")
        capDown.anchorPoint = CGPoint(x: 0, y: 1)
        let capDownX = -(capDown.size.width / 2).rounded(.down)
        let capDownTop = gapTop + CGFloat(info.capDownSolidBottom) + 1
        capDown.position = CGPoint(x: capDownX, y: capDownTop)
        addChild(capDown)
        var bottom = capDownTop
        while bottom < sceneHeight {
            let tile = atlas.sprite("pillar_body")
            tile.anchorPoint = .zero
            tile.position = CGPoint(x: shaftX, y: bottom)
            addChild(tile)
            bottom += body.height
        }

        // Solid stone only: plants and vines don't collide. The capital of
        // the up cap is about 38 points deep below its first stone row.
        let far: CGFloat = 10_000
        hitRects = [
            CGRect(x: shaftX, y: -far, width: body.width, height: gapBottom + far),
            CGRect(x: capUpX + 3, y: gapBottom - 38, width: capUp.size.width - 6, height: 38),
            CGRect(x: capDownX + 1, y: gapTop, width: capDown.size.width - 2, height: capDownTop - gapTop),
            CGRect(x: shaftX, y: gapTop, width: body.width, height: far),
        ]
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) is not used")
    }

    /// Whether a circle in scene coordinates touches the stone.
    func hits(center: CGPoint, radius: CGFloat) -> Bool {
        let local = CGPoint(x: center.x - centerX, y: center.y)
        return hitRects.contains { rect in
            let nearest = CGPoint(x: min(max(local.x, rect.minX), rect.maxX),
                                  y: min(max(local.y, rect.minY), rect.maxY))
            let dx = local.x - nearest.x, dy = local.y - nearest.y
            return dx * dx + dy * dy < radius * radius
        }
    }

    /// Right edge of the widest part, relative to the centre line.
    var halfWidth: CGFloat { hitRects.map(\.maxX).max() ?? 0 }
}
