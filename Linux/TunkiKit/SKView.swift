import CSDL3

/// Shows a scene with an SDL renderer: runs the scene's frame update and
/// actions, then draws its sprites.
///
/// Drawing is in points. The renderer's scale turns points into the
/// window's pixels, `displayScale` of them per point.
@MainActor
public final class SKView {
    public let renderer: OpaquePointer
    public private(set) var scene: SKScene?
    /// Window pixels per point.
    public var displayScale: CGFloat = 1
    public var safeAreaInsets = SKEdgeInsets.zero
    /// Longest step the actions are moved on by in one frame, so a stall
    /// doesn't jump the animations.
    public var maximumFrameTime: TimeInterval = 0.1

    private var lastTime: TimeInterval?

    public init(renderer: OpaquePointer) {
        self.renderer = renderer
    }

    public func presentScene(_ scene: SKScene) {
        self.scene?.view = nil
        self.scene = scene
        scene.view = self
        lastTime = nil
        scene.didMove(to: self)
    }

    /// Runs one frame: the scene's update, then its actions.
    public func step(at time: TimeInterval) {
        guard let scene else { return }
        let elapsed = lastTime.map { min(max(time - $0, 0), maximumFrameTime) } ?? 0
        lastTime = time
        guard !scene.isPaused else { return }
        scene.update(time)
        scene.evaluateActions(elapsed)
    }

    // MARK: Drawing

    private struct Transform {
        var a: CGFloat = 1, b: CGFloat = 0, c: CGFloat = 0, d: CGFloat = 1
        var tx: CGFloat = 0, ty: CGFloat = 0

        /// This transform followed by a node's own position, rotation and scale.
        @MainActor
        func appending(_ node: SKNode) -> Transform {
            let cosine = cos(node.zRotation), sine = sin(node.zRotation)
            let la = cosine * node.xScale, lb = sine * node.xScale
            let lc = -sine * node.yScale, ld = cosine * node.yScale
            let lx = node.position.x, ly = node.position.y
            return Transform(a: a * la + c * lb, b: b * la + d * lb,
                             c: a * lc + c * ld, d: b * lc + d * ld,
                             tx: a * lx + c * ly + tx, ty: b * lx + d * ly + ty)
        }
    }

    private struct Item {
        let sprite: SKSpriteNode
        let transform: Transform
        let alpha: CGFloat
        let z: CGFloat
        let order: Int
    }

    /// Draws the scene. Call `SDL_RenderPresent` afterwards.
    public func render() {
        SDL_SetRenderScale(renderer, Float(displayScale), Float(displayScale))
        let background = scene?.backgroundColor ?? .black
        SDL_SetRenderDrawColorFloat(renderer, Float(background.red), Float(background.green),
                                    Float(background.blue), 1)
        SDL_RenderClear(renderer)
        guard let scene else { return }

        var items: [Item] = []
        collect(scene, transform: Transform(), alpha: 1, z: 0, into: &items)
        items.sort { $0.z != $1.z ? $0.z < $1.z : $0.order < $1.order }
        for item in items {
            draw(item, sceneHeight: scene.size.height)
        }
    }

    private func collect(_ node: SKNode, transform: Transform, alpha: CGFloat, z: CGFloat, into items: inout [Item]) {
        guard !node.isHidden else { return }
        let alpha = alpha * node.alpha
        guard alpha > 0 else { return }
        let transform = node is SKScene ? transform : transform.appending(node)
        let z = z + node.zPosition
        if let sprite = node as? SKSpriteNode {
            items.append(Item(sprite: sprite, transform: transform, alpha: alpha, z: z, order: items.count))
        }
        for child in node.children {
            collect(child, transform: transform, alpha: alpha, z: z, into: &items)
        }
    }

    private func draw(_ item: Item, sceneHeight: CGFloat) {
        let sprite = item.sprite, t = item.transform
        // Split the transform back into rotation and scale. A negative
        // determinant means one axis is mirrored: drawn as a vertical flip.
        let scaleX = hypot(t.a, t.b)
        guard scaleX > 0 else { return }
        let scaleY = (t.a * t.d - t.b * t.c) / scaleX
        let angle = atan2(t.b, t.a)
        let width = sprite.size.width * scaleX, height = sprite.size.height * abs(scaleY)
        guard width > 0, height > 0 else { return }

        let anchor = sprite.anchorPoint
        var destination = SDL_FRect(x: Float(t.tx - anchor.x * width),
                                    y: Float(sceneHeight - t.ty - (1 - anchor.y) * height),
                                    w: Float(width), h: Float(height))

        guard let texture = sprite.texture else {
            let color = sprite.color
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND)
            SDL_SetRenderDrawColorFloat(renderer, Float(color.red), Float(color.green), Float(color.blue),
                                        Float(color.alpha * item.alpha))
            SDL_RenderFillRect(renderer, &destination)
            return
        }
        guard let gpuTexture = texture.image.texture(for: self) else { return }
        var source = texture.sourceRect
        var center = SDL_FPoint(x: Float(anchor.x * width), y: Float((1 - anchor.y) * height))
        SDL_SetTextureAlphaModFloat(gpuTexture, Float(item.alpha))
        SDL_SetTextureScaleMode(gpuTexture, texture.filteringMode == .nearest ? SDL_SCALEMODE_NEAREST : SDL_SCALEMODE_LINEAR)
        SDL_RenderTextureRotated(renderer, gpuTexture, &source, &destination,
                                 Double(-angle * 180 / .pi), &center,
                                 scaleY < 0 ? SDL_FLIP_VERTICAL : SDL_FLIP_NONE)
    }

    /// Saves what the renderer has drawn so far as a PNG file.
    @discardableResult
    public func saveScreenshot(to path: String) -> Bool {
        guard let surface = SDL_RenderReadPixels(renderer, nil) else { return false }
        defer { SDL_DestroySurface(surface) }
        return SDL_SavePNG(surface, path)
    }
}
