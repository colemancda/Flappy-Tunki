public enum SKActionTimingMode: Sendable {
    case linear, easeIn, easeOut, easeInEaseOut
}

/// Something a node does over time: SpriteKit's actions, as far as the game
/// uses them. An action is a description; each `run` makes a fresh runner,
/// so one action can play on several nodes at once.
@MainActor
public final class SKAction {
    public let duration: TimeInterval
    public var timingMode = SKActionTimingMode.linear
    public var speed: CGFloat = 1

    private let makeRunner: (SKAction) -> ActionRunner
    private let makeReversed: (() -> SKAction)?

    private init(duration: TimeInterval,
                 reversed: (() -> SKAction)? = nil,
                 runner: @escaping (SKAction) -> ActionRunner) {
        self.duration = duration
        makeRunner = runner
        makeReversed = reversed
    }

    func runner() -> ActionRunner {
        let runner = makeRunner(self)
        return speed == 1 ? runner : ScaledRunner(runner, speed: speed)
    }

    /// The action played backwards, where that means something; otherwise
    /// the same action.
    public func reversed() -> SKAction {
        let action = makeReversed?() ?? self
        action.timingMode = timingMode
        action.speed = speed
        return action
    }

    /// An action that changes a node smoothly from start to end; `setUp` is
    /// called when it starts and returns how to apply a fraction from 0 to 1.
    private static func tween(_ duration: TimeInterval,
                              reversed: (() -> SKAction)? = nil,
                              setUp: @escaping (SKNode) -> (CGFloat) -> Void) -> SKAction {
        SKAction(duration: duration, reversed: reversed) { action in
            TweenRunner(duration: duration, timingMode: action.timingMode, setUp: setUp)
        }
    }

    // MARK: Moving

    public static func moveBy(x: CGFloat, y: CGFloat, duration: TimeInterval) -> SKAction {
        move(by: CGVector(dx: x, dy: y), duration: duration)
    }

    public static func move(by delta: CGVector, duration: TimeInterval) -> SKAction {
        tween(duration, reversed: { move(by: CGVector(dx: -delta.dx, dy: -delta.dy), duration: duration) }) { node in
            var done: CGFloat = 0
            return { fraction in
                let step = fraction - done
                done = fraction
                node.position.x += delta.dx * step
                node.position.y += delta.dy * step
            }
        }
    }

    public static func move(to point: CGPoint, duration: TimeInterval) -> SKAction {
        tween(duration) { node in
            let start = node.position
            return { fraction in
                node.position = CGPoint(x: start.x + (point.x - start.x) * fraction,
                                        y: start.y + (point.y - start.y) * fraction)
            }
        }
    }

    public static func moveTo(x: CGFloat, duration: TimeInterval) -> SKAction {
        tween(duration) { node in
            let start = node.position.x
            return { node.position.x = start + (x - start) * $0 }
        }
    }

    public static func moveTo(y: CGFloat, duration: TimeInterval) -> SKAction {
        tween(duration) { node in
            let start = node.position.y
            return { node.position.y = start + (y - start) * $0 }
        }
    }

    // MARK: Scaling and fading

    public static func scale(to scale: CGFloat, duration: TimeInterval) -> SKAction {
        tween(duration) { node in
            let startX = node.xScale, startY = node.yScale
            return { fraction in
                node.xScale = startX + (scale - startX) * fraction
                node.yScale = startY + (scale - startY) * fraction
            }
        }
    }

    public static func fadeAlpha(to alpha: CGFloat, duration: TimeInterval) -> SKAction {
        tween(duration) { node in
            let start = node.alpha
            return { node.alpha = start + (alpha - start) * $0 }
        }
    }

    public static func fadeIn(withDuration duration: TimeInterval) -> SKAction {
        fadeAlpha(to: 1, duration: duration)
    }

    public static func fadeOut(withDuration duration: TimeInterval) -> SKAction {
        fadeAlpha(to: 0, duration: duration)
    }

    // MARK: Textures

    public static func animate(with textures: [SKTexture], timePerFrame: TimeInterval) -> SKAction {
        tween(timePerFrame * Double(textures.count)) { node in
            let sprite = node as? SKSpriteNode
            return { fraction in
                guard !textures.isEmpty else { return }
                let index = min(textures.count - 1, Int(fraction * CGFloat(textures.count)))
                sprite?.texture = textures[index]
            }
        }
    }

    // MARK: Timing and structure

    public static func wait(forDuration duration: TimeInterval) -> SKAction {
        tween(duration) { _ in { _ in } }
    }

    public static func run(_ block: @escaping () -> Void) -> SKAction {
        SKAction(duration: 0) { _ in InstantRunner { _ in block() } }
    }

    public static func removeFromParent() -> SKAction {
        SKAction(duration: 0) { _ in InstantRunner { $0.removeFromParent() } }
    }

    public static func hide() -> SKAction {
        SKAction(duration: 0) { _ in InstantRunner { $0.isHidden = true } }
    }

    public static func unhide() -> SKAction {
        SKAction(duration: 0) { _ in InstantRunner { $0.isHidden = false } }
    }

    public static func sequence(_ actions: [SKAction]) -> SKAction {
        SKAction(duration: actions.reduce(0) { $0 + $1.duration },
                 reversed: { sequence(actions.reversed().map { $0.reversed() }) }) { _ in
            SequenceRunner(actions)
        }
    }

    public static func group(_ actions: [SKAction]) -> SKAction {
        SKAction(duration: actions.map(\.duration).max() ?? 0,
                 reversed: { group(actions.map { $0.reversed() }) }) { _ in
            GroupRunner(actions)
        }
    }

    public static func repeatForever(_ action: SKAction) -> SKAction {
        SKAction(duration: .infinity, reversed: { repeatForever(action.reversed()) }) { _ in
            RepeatForeverRunner(action)
        }
    }
}

// MARK: - Runners

/// One playing of an action on one node.
@MainActor
class ActionRunner {
    /// Moves the action on by `time` seconds. Returns the time left over
    /// once it has finished, or nil while it is still running.
    func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? { 0 }
}

private final class ScaledRunner: ActionRunner {
    let inner: ActionRunner
    let speed: CGFloat

    init(_ inner: ActionRunner, speed: CGFloat) {
        self.inner = inner
        self.speed = speed
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        guard speed > 0 else { return nil }
        return inner.advance(node, by: time * Double(speed)).map { $0 / Double(speed) }
    }
}

private final class TweenRunner: ActionRunner {
    let duration: TimeInterval
    let timingMode: SKActionTimingMode
    let setUp: (SKNode) -> (CGFloat) -> Void
    var apply: ((CGFloat) -> Void)?
    var elapsed: TimeInterval = 0

    init(duration: TimeInterval, timingMode: SKActionTimingMode, setUp: @escaping (SKNode) -> (CGFloat) -> Void) {
        self.duration = duration
        self.timingMode = timingMode
        self.setUp = setUp
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        if apply == nil { apply = setUp(node) }
        elapsed += time
        let t = duration > 0 ? CGFloat(min(1, elapsed / duration)) : 1
        apply?(eased(t))
        return elapsed >= duration ? elapsed - duration : nil
    }

    private func eased(_ t: CGFloat) -> CGFloat {
        switch timingMode {
        case .linear: t
        case .easeIn: t * t
        case .easeOut: 1 - (1 - t) * (1 - t)
        case .easeInEaseOut: t * t * (3 - 2 * t)
        }
    }
}

private final class InstantRunner: ActionRunner {
    let perform: (SKNode) -> Void

    init(_ perform: @escaping (SKNode) -> Void) {
        self.perform = perform
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        perform(node)
        return time
    }
}

private final class SequenceRunner: ActionRunner {
    let actions: [SKAction]
    var index = 0
    var current: ActionRunner?

    init(_ actions: [SKAction]) {
        self.actions = actions
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        var left = time
        while index < actions.count {
            let runner = current ?? actions[index].runner()
            current = runner
            guard let rest = runner.advance(node, by: left) else { return nil }
            left = rest
            current = nil
            index += 1
        }
        return left
    }
}

private final class GroupRunner: ActionRunner {
    var running: [ActionRunner?]
    var leftovers: [TimeInterval] = []

    init(_ actions: [SKAction]) {
        running = actions.map { $0.runner() }
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        for index in running.indices {
            guard let runner = running[index] else { continue }
            if let rest = runner.advance(node, by: time) {
                running[index] = nil
                leftovers.append(rest)
            }
        }
        guard running.allSatisfy({ $0 == nil }) else { return nil }
        return leftovers.min() ?? time
    }
}

private final class RepeatForeverRunner: ActionRunner {
    let action: SKAction
    var current: ActionRunner?

    init(_ action: SKAction) {
        self.action = action
    }

    override func advance(_ node: SKNode, by time: TimeInterval) -> TimeInterval? {
        var left = time
        while true {
            let runner = current ?? action.runner()
            current = runner
            guard let rest = runner.advance(node, by: left) else { return nil }
            current = nil
            // A loop that takes no time would spin forever: once per frame.
            if rest >= left || rest <= 0 { return nil }
            left = rest
        }
    }
}
