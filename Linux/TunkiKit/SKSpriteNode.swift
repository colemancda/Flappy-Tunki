/// A node that draws a texture, or a plain coloured rectangle when it has
/// no texture. `anchorPoint` is the point of the sprite, in unit
/// coordinates from its bottom left, that sits at `position`.
@MainActor
open class SKSpriteNode: SKNode {
    public var texture: SKTexture?
    public var color: SKColor
    public var size: CGSize
    public var anchorPoint = CGPoint(x: 0.5, y: 0.5)

    public init(texture: SKTexture?, color: SKColor, size: CGSize) {
        self.texture = texture
        self.color = color
        self.size = size
        super.init()
    }

    public convenience init(texture: SKTexture?, size: CGSize) {
        self.init(texture: texture, color: .white, size: size)
    }

    public convenience init(texture: SKTexture) {
        self.init(texture: texture, color: .white, size: texture.size())
    }

    public convenience init(color: SKColor, size: CGSize) {
        self.init(texture: nil, color: color, size: size)
    }

    public required init?(coder: NSCoder) {
        fatalError("init(coder:) is not supported")
    }

    /// The sprite's box in its parent's coordinates (rotation is ignored).
    open override var frame: CGRect {
        let width = size.width * xScale, height = size.height * yScale
        return CGRect(x: position.x - anchorPoint.x * width,
                      y: position.y - anchorPoint.y * height,
                      width: width, height: height).standardized
    }
}
