#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
#endif

/// The Andean cock-of-the-rock the player flies.
final class Tunki: SKSpriteNode {
    /// Centre of the round body relative to the sprite's centre, and the
    /// radius that collides (a little smaller than the body, to be fair).
    static let bodyOffset = CGPoint(x: 4.5, y: 0.5)
    static let hitRadius: CGFloat = 13

    var velocity: CGFloat = 0
    private let flap: (textures: [SKTexture], timePerFrame: TimeInterval)
    private let glideTexture: SKTexture
    private let hitTexture: SKTexture
    private(set) var isGliding = false

    init() {
        let atlas = SpriteAtlas.shared
        flap = atlas.textures(forAnimation: "tunki_flap")
        glideTexture = atlas.texture("tunki_glide")
        hitTexture = atlas.texture("tunki_hit")
        super.init(texture: flap.textures[0], color: .clear, size: atlas.size("tunki_flap_0"))
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) is not used")
    }

    /// Body centre in the parent's coordinates, turned with the bird.
    var bodyCenter: CGPoint {
        let c = cos(zRotation), s = sin(zRotation)
        let o = Self.bodyOffset
        return CGPoint(x: position.x + o.x * c - o.y * s, y: position.y + o.x * s + o.y * c)
    }

    /// Flaps on the spot, bobbing up and down, while the game waits.
    func hover(at point: CGPoint) {
        removeAllActions()
        position = point
        zRotation = 0
        velocity = 0
        isGliding = false
        flapContinuously(speed: 1.3)
        let bob = SKAction.moveBy(x: 0, y: 7, duration: 0.4)
        bob.timingMode = .easeInEaseOut
        run(.repeatForever(.sequence([bob, bob.reversed()])), withKey: "bob")
    }

    func stopHovering() {
        removeAction(forKey: "bob")
    }

    /// One wing beat, then the wings keep beating slowly.
    func beat() {
        isGliding = false
        let fast = SKAction.animate(with: flap.textures, timePerFrame: flap.timePerFrame * 0.75)
        removeAction(forKey: "flap")
        run(.sequence([fast, .run { [weak self] in self?.flapContinuously(speed: 1) }]), withKey: "flap")
    }

    /// Wings spread while dropping fast.
    func glide() {
        guard !isGliding else { return }
        isGliding = true
        removeAction(forKey: "flap")
        texture = glideTexture
    }

    func showHit() {
        removeAllActions()
        isGliding = false
        texture = hitTexture
    }

    private func flapContinuously(speed: CGFloat) {
        let loop = SKAction.repeatForever(.animate(with: flap.textures, timePerFrame: flap.timePerFrame))
        loop.speed = speed
        run(loop, withKey: "flap")
    }
}
