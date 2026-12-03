/// A point in the scene tree: position, rotation, scale, transparency and
/// the actions it is running. Children are drawn on top of their parent,
/// sorted by the sum of `zPosition` down the tree.
@MainActor
open class SKNode {
    public var position = CGPoint.zero
    public var zPosition: CGFloat = 0
    public var zRotation: CGFloat = 0
    public var xScale: CGFloat = 1
    public var yScale: CGFloat = 1
    public var alpha: CGFloat = 1
    public var isHidden = false
    /// A paused node runs no actions, nor do its children.
    public var isPaused = false
    public var speed: CGFloat = 1
    public var name: String?

    public private(set) var children: [SKNode] = []
    public private(set) weak var parent: SKNode?

    @MainActor
    private final class Running {
        let key: String?
        let action: SKAction
        let runner: ActionRunner
        let completion: (() -> Void)?

        init(key: String?, action: SKAction, completion: (() -> Void)?) {
            self.key = key
            self.action = action
            self.completion = completion
            runner = action.runner()
        }
    }

    private var running: [Running] = []

    public init() {}

    public required init?(coder: NSCoder) {
        fatalError("init(coder:) is not supported")
    }

    public var scene: SKScene? {
        var node: SKNode? = self
        while let current = node {
            if let scene = current as? SKScene { return scene }
            node = current.parent
        }
        return nil
    }

    public func setScale(_ scale: CGFloat) {
        xScale = scale
        yScale = scale
    }

    /// The node's box in its parent's coordinates. A plain node has no size.
    open var frame: CGRect {
        CGRect(origin: position, size: .zero)
    }

    // MARK: Tree

    public func addChild(_ node: SKNode) {
        precondition(node.parent == nil, "the node already has a parent")
        node.parent = self
        children.append(node)
    }

    public func removeFromParent() {
        guard let parent else { return }
        parent.children.removeAll { $0 === self }
        self.parent = nil
    }

    public func removeAllChildren() {
        for child in children { child.parent = nil }
        children.removeAll()
    }

    // MARK: Actions

    public func run(_ action: SKAction) {
        running.append(Running(key: nil, action: action, completion: nil))
    }

    public func run(_ action: SKAction, completion: @escaping () -> Void) {
        running.append(Running(key: nil, action: action, completion: completion))
    }

    /// Runs an action under a key, replacing any action already using it.
    public func run(_ action: SKAction, withKey key: String) {
        removeAction(forKey: key)
        running.append(Running(key: key, action: action, completion: nil))
    }

    public func action(forKey key: String) -> SKAction? {
        running.first { $0.key == key }?.action
    }

    public func hasActions() -> Bool {
        !running.isEmpty
    }

    public func removeAction(forKey key: String) {
        running.removeAll { $0.key == key }
    }

    public func removeAllActions() {
        running.removeAll()
    }

    /// Moves this node's actions and its children's on by `time` seconds.
    func evaluateActions(_ time: TimeInterval) {
        guard !isPaused else { return }
        let time = time * Double(speed)
        for entry in running {
            // An earlier action may have removed this one.
            guard running.contains(where: { $0 === entry }) else { continue }
            if entry.runner.advance(self, by: time) != nil {
                running.removeAll { $0 === entry }
                entry.completion?()
            }
        }
        for child in children {
            child.evaluateActions(time)
        }
    }
}
