public enum SKSceneScaleMode: Sendable {
    case fill, aspectFill, aspectFit, resizeFill
}

/// The root of a node tree shown by an `SKView`. Its origin is the bottom
/// left of the view and y goes up. Only `.resizeFill` is supported: the
/// view sets the scene's size to its own.
@MainActor
open class SKScene: SKNode {
    public var scaleMode = SKSceneScaleMode.resizeFill
    public var backgroundColor = SKColor(red: 0.15, green: 0.15, blue: 0.15, alpha: 1)

    public var size: CGSize {
        didSet {
            if size != oldValue { didChangeSize(oldValue) }
        }
    }

    public internal(set) weak var view: SKView?

    public init(size: CGSize) {
        self.size = size
        super.init()
    }

    public required init?(coder: NSCoder) {
        fatalError("init(coder:) is not supported")
    }

    /// The scene's box: from the origin to its size.
    open override var frame: CGRect {
        CGRect(origin: .zero, size: size)
    }

    /// Called when a view starts showing the scene.
    open func didMove(to view: SKView) {}

    open func didChangeSize(_ oldSize: CGSize) {}

    /// Called once per frame, before actions run; `currentTime` is in seconds.
    open func update(_ currentTime: TimeInterval) {}
}
