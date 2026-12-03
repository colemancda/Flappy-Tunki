#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
import UIKit
#endif

/// Flappy Tunki: fly the cock-of-the-rock through the gaps between the
/// Inca pillars. Title → get ready → playing → crash → game over.
final class GameScene: SKScene {
    private enum State { case title, ready, playing, dying, gameOver }

    // Tuning, in points and seconds.
    private let gravity: CGFloat = -1500
    private let flapVelocity: CGFloat = 440
    private let maxFallSpeed: CGFloat = -650
    private let worldSpeed: CGFloat = 150
    private let pillarSpacing: CGFloat = 220
    private let gapHeight: CGFloat = 170
    private let maxGapShift: CGFloat = 150  // most a gap moves from one pillar to the next
    private static let bestKey = "bestScore"

    private var state = State.title
    private var builtSize = CGSize.zero
    private var lastUpdate: TimeInterval = 0
    private var pixelScale: CGFloat = 3

    private let world = SKNode()
    private let hud = SKNode()
    private let pillarLayer = SKNode()
    private var layers: [ParallaxLayer] = []
    private var groundTop: CGFloat = 0
    private var pillars: [PillarPair] = []
    private var bird: Tunki!

    private var score = 0
    private var best = UserDefaults.standard.integer(forKey: GameScene.bestKey)
    private var buttonsActive = false
    private var controller: ControllerInput?
    private var focusIndex = 1  // game-over button picked with a controller: 0 menu, 1 retry
    private var isGamePaused = false

    #if DEBUG
    /// Debug builds launched with `-autopilot N` fly themselves through N
    /// pillars, then crash; for checking the game without a player.
    private let autopilot = UserDefaults.standard.integer(forKey: "autopilot")
    #endif

    // HUD pieces, made in build()
    private var title: SKSpriteNode!
    private var startButton: SKSpriteNode!
    private var getReady: SKSpriteNode!
    private var tapHint: SKNode!
    private var scoreNumber: NumberNode!
    private var gameOverLabel: SKSpriteNode!
    private var board: GameOverBoard?
    private var menuButton: SKSpriteNode!
    private var retryButton: SKSpriteNode!

    private var titleBirdPosition: CGPoint { CGPoint(x: size.width / 2, y: (size.height * 0.53).rounded()) }
    private var readyBirdPosition: CGPoint { CGPoint(x: (size.width * 0.3).rounded(), y: (size.height * 0.55).rounded()) }

    // MARK: - Setup

    override func didMove(to view: SKView) {
        #if TUNKI_SDL
        let scale = view.displayScale
        #else
        let scale = view.traitCollection.displayScale
        #endif
        pixelScale = scale > 0 ? scale : 3
        _ = SoundPlayer.shared
        if controller == nil {
            let input = ControllerInput()
            input.onAction = { [weak self] action in self?.handle(action) }
            input.onConnectionChange = { [weak self] _ in self?.updateFocus() }
            controller = input
        }
        buildIfNeeded()
    }

    override func didChangeSize(_ oldSize: CGSize) {
        super.didChangeSize(oldSize)
        if view != nil { buildIfNeeded() }
    }

    private func buildIfNeeded() {
        guard size.width > 0, size.height > 0, size != builtSize else { return }
        builtSize = size
        build()
        showTitle()
    }

    private func build() {
        removeAllChildren()
        world.removeAllChildren()
        hud.removeAllChildren()
        pillarLayer.removeAllChildren()
        pillars.removeAll()
        layers.removeAll()

        let atlas = SpriteAtlas.shared
        backgroundColor = SKColor(red: 0.45, green: 0.72, blue: 0.92, alpha: 1)
        addChild(world)
        addChild(hud)
        hud.zPosition = 100

        // Sky: a vertical gradient strip, stretched to the screen's height.
        let sky = SKNode()
        sky.zPosition = -100
        var x: CGFloat = 0
        while x < size.width {
            let tile = atlas.sprite("sky")
            tile.anchorPoint = .zero
            tile.position = CGPoint(x: x, y: 0)
            sky.addChild(tile)
            x += tile.size.width
        }
        sky.yScale = size.height / atlas.size("sky").height
        world.addChild(sky)

        // Parallax layers, farthest first. Mountains and jungle stand on the
        // ground; the clouds hang a fixed distance below the top.
        let groundHeight = atlas.size("ground").height
        groundTop = groundHeight - CGFloat(atlas.manifest.ground.solidTop)
        let specs: [(String, CGFloat, CGFloat)] = [
            ("clouds", size.height - 300, 0.1),
            ("mountains_far", 254, 0.2),
            ("mountains_near", 184, 0.35),
            ("jungle", 64, 0.6),
        ]
        for (index, (name, bottom, factor)) in specs.enumerated() {
            let layer = ParallaxLayer(frame: name, width: size.width, factor: factor)
            layer.position.y = bottom
            layer.zPosition = -90 + CGFloat(index) * 10
            world.addChild(layer)
            layers.append(layer)
        }

        pillarLayer.zPosition = 0
        world.addChild(pillarLayer)

        let ground = ParallaxLayer(frame: "ground", width: size.width, factor: 1)
        ground.zPosition = 10
        world.addChild(ground)
        layers.append(ground)

        bird = Tunki()
        bird.zPosition = 20
        world.addChild(bird)

        buildHUD()
    }

    private func buildHUD() {
        let atlas = SpriteAtlas.shared
        let midX = (size.width / 2).rounded()
        let safeTop = max(view?.safeAreaInsets.top ?? 0, 20)

        title = atlas.sprite("title")
        title.position = CGPoint(x: midX, y: (size.height * 0.75).rounded())
        startButton = atlas.sprite("button_play")
        startButton.position = CGPoint(x: midX, y: (size.height * 0.36).rounded())
        getReady = atlas.sprite("label_get_ready")
        getReady.position = CGPoint(x: midX, y: (size.height * 0.72).rounded())

        tapHint = SKNode()
        let hand = atlas.sprite("hand")
        hand.position = CGPoint(x: 6, y: -70)
        hand.run(.repeatForever(.sequence([.moveBy(x: 0, y: 6, duration: 0.35),
                                           .moveBy(x: 0, y: -6, duration: 0.35)])))
        let tap = atlas.sprite("label_tap")
        tap.position = CGPoint(x: 62, y: -64)
        tapHint.addChild(hand)
        tapHint.addChild(tap)
        tapHint.position = readyBirdPosition

        scoreNumber = NumberNode()
        scoreNumber.position = CGPoint(x: midX, y: (size.height - safeTop - 40).rounded())

        gameOverLabel = atlas.sprite("label_game_over")
        gameOverLabel.position = CGPoint(x: midX, y: (size.height * 0.72).rounded())

        menuButton = atlas.sprite("button_play")
        retryButton = atlas.sprite("button_retry")
        let buttonY = (size.height * 0.5 - GameOverBoard.size.height / 2 - 48).rounded()
        menuButton.position = CGPoint(x: midX - 50, y: buttonY)
        retryButton.position = CGPoint(x: midX + 50, y: buttonY)

        for node in [title, startButton, getReady, tapHint, scoreNumber, gameOverLabel, menuButton, retryButton] as [SKNode] {
            node.alpha = 0
            node.isHidden = true
            hud.addChild(node)
        }
    }

    // MARK: - States

    private func showTitle() {
        state = .title
        resetRound()
        bird.hover(at: titleBirdPosition)
        show(title)
        show(startButton)
        title.setScale(1)
        title.run(.repeatForever(.sequence([.scale(to: 1.03, duration: 0.8), .scale(to: 1, duration: 0.8)])))
        GameCenter.shared.showAccessPoint(true)
        updateFocus()
    }

    private func showReady() {
        state = .ready
        resetRound()
        GameCenter.shared.showAccessPoint(false)
        hide(title)
        hide(startButton)
        bird.hover(at: readyBirdPosition)
        show(getReady)
        show(tapHint)
    }

    private func startPlaying() {
        state = .playing
        hide(getReady)
        hide(tapHint)
        scoreNumber.value = 0
        show(scoreNumber)
        bird.stopHovering()
        spawnPillar(at: size.width + 80)
    }

    private func resetRound() {
        setPaused(false)
        score = 0
        buttonsActive = false
        pillarLayer.removeAllChildren()
        pillars.removeAll()
        board?.removeFromParent()
        board = nil
        for node in [getReady, tapHint, scoreNumber, gameOverLabel, menuButton, retryButton] as [SKNode] {
            hide(node, fade: false)
        }
    }

    private func crash(onGround: Bool) {
        state = .dying
        SoundPlayer.shared.play(.hit)
        #if !TUNKI_SDL
        UIImpactFeedbackGenerator(style: .heavy).impactOccurred()
        #endif
        flash()
        shake()
        bird.showHit()
        if onGround {
            landed()
        } else {
            bird.velocity = min(bird.velocity, 0)
            run(.sequence([.wait(forDuration: 0.15), .run { SoundPlayer.shared.play(.fall, volume: 0.7) }]),
                withKey: "fall")
        }
    }

    private func landed() {
        state = .gameOver
        bird.velocity = 0
        let isNewBest = score > best
        if isNewBest {
            best = score
            UserDefaults.standard.set(best, forKey: Self.bestKey)
        }
        GameCenter.shared.roundEnded(score: score)
        run(.sequence([.wait(forDuration: 0.5), .run { [weak self] in self?.showGameOver(isNewBest: isNewBest) }]))
    }

    private func showGameOver(isNewBest: Bool) {
        let midX = (size.width / 2).rounded()
        hide(scoreNumber)
        SoundPlayer.shared.play(.swoosh, volume: 0.8)

        gameOverLabel.isHidden = false
        gameOverLabel.alpha = 0
        let labelY = (size.height * 0.72).rounded()
        gameOverLabel.position.y = labelY + 24
        let drop = SKAction.moveTo(y: labelY, duration: 0.25)
        drop.timingMode = .easeOut
        gameOverLabel.run(.group([.fadeIn(withDuration: 0.2), drop]))

        let board = GameOverBoard(score: score, best: best, isNewBest: isNewBest)
        board.position = CGPoint(x: midX, y: -GameOverBoard.size.height)
        hud.addChild(board)
        self.board = board
        let rise = SKAction.move(to: CGPoint(x: midX, y: (size.height * 0.5).rounded()), duration: 0.4)
        rise.timingMode = .easeOut
        board.run(.sequence([.wait(forDuration: 0.2), rise]))
        if isNewBest {
            run(.sequence([.wait(forDuration: 1.0), .run { SoundPlayer.shared.play(.best, volume: 0.6) }]))
        }
        run(.sequence([.wait(forDuration: 1.0), .run { [weak self] in
            guard let self else { return }
            self.show(self.menuButton)
            self.show(self.retryButton)
            self.buttonsActive = true
            self.focusIndex = 1
            self.updateFocus()
        }]))
    }

    // MARK: - Input

    #if !TUNKI_SDL
    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let touch = touches.first else { return }
        tapped(at: touch.location(in: hud))
    }
    #endif

    /// A tap or click at a point in the scene (the HUD shares its origin).
    func tapped(at point: CGPoint) {
        if isGamePaused {
            setPaused(false)
            return
        }
        switch state {
        case .title:
            if hitTest(startButton, point) {
                press(startButton) { [weak self] in self?.showReady() }
            }
        case .ready:
            startPlaying()
            flap()
        case .playing:
            flap()
        case .dying:
            break
        case .gameOver:
            guard buttonsActive else { return }
            if hitTest(retryButton, point) {
                buttonsActive = false
                press(retryButton) { [weak self] in self?.showReady() }
            } else if hitTest(menuButton, point) {
                buttonsActive = false
                press(menuButton) { [weak self] in self?.showTitle() }
            }
        }
    }

    // MARK: - Game controller

    private func handle(_ action: ControllerInput.Action) {
        if isGamePaused {
            if action == .confirm || action == .pause { setPaused(false) }
            return
        }
        switch (state, action) {
        case (.title, .confirm):
            press(startButton) { [weak self] in self?.showReady() }
        case (.ready, .confirm):
            startPlaying()
            flap()
        case (.playing, .confirm):
            flap()
        case (.playing, .pause):
            setPaused(true)
        case (.gameOver, .left), (.gameOver, .right):
            guard buttonsActive else { return }
            focusIndex = action == .left ? 0 : 1
            SoundPlayer.shared.play(.button, volume: 0.4)
            updateFocus()
        case (.gameOver, .confirm):
            guard buttonsActive else { return }
            buttonsActive = false
            if focusIndex == 0 {
                press(menuButton) { [weak self] in self?.showTitle() }
            } else {
                press(retryButton) { [weak self] in self?.showReady() }
            }
        case (.gameOver, .back):
            guard buttonsActive else { return }
            buttonsActive = false
            press(menuButton) { [weak self] in self?.showTitle() }
        default:
            break
        }
    }

    /// With a controller connected, the button that A would press pulses.
    private func updateFocus() {
        let focused: SKNode?
        switch state {
        case .title: focused = startButton
        case .gameOver where buttonsActive: focused = focusIndex == 0 ? menuButton : retryButton
        default: focused = nil
        }
        for button in [startButton, menuButton, retryButton] as [SKNode] {
            guard button.action(forKey: "focus") != nil else { continue }
            button.removeAction(forKey: "focus")
            button.setScale(1)
        }
        guard let focused, controller?.isConnected == true else { return }
        let pulse = SKAction.sequence([.scale(to: 1.15, duration: 0.35), .scale(to: 1, duration: 0.35)])
        focused.run(.repeatForever(pulse), withKey: "focus")
    }

    /// Menu on a controller pauses the flight; the get-ready label shows
    /// while paused, and A, Menu or a tap carries on.
    private func setPaused(_ paused: Bool) {
        guard paused != isGamePaused else { return }
        isGamePaused = paused
        world.isPaused = paused
        if paused {
            getReady.removeAction(forKey: "fade")
            getReady.isHidden = false
            getReady.alpha = 1
        } else {
            hide(getReady, fade: false)
            lastUpdate = 0
        }
    }

    private func flap() {
        bird.velocity = flapVelocity
        bird.beat()
        SoundPlayer.shared.play(.flap, volume: 0.5)
    }

    private func hitTest(_ node: SKNode, _ point: CGPoint) -> Bool {
        !node.isHidden && node.alpha > 0.5 && node.frame.insetBy(dx: -10, dy: -10).contains(point)
    }

    private func press(_ button: SKNode, then action: @escaping () -> Void) {
        button.removeAction(forKey: "focus")
        SoundPlayer.shared.play(.button)
        button.run(.sequence([.scale(to: 0.9, duration: 0.05), .scale(to: 1, duration: 0.08), .run(action)]))
    }

    // MARK: - Frame update

    override func update(_ currentTime: TimeInterval) {
        guard !isGamePaused else { return }
        let dt = lastUpdate == 0 ? 0 : CGFloat(min(currentTime - lastUpdate, 1.0 / 30))
        lastUpdate = currentTime
        #if DEBUG
        if autopilot > 0 { steerAutopilot() }
        #endif
        switch state {
        case .title, .ready:
            scrollWorld(dt)
        case .playing:
            scrollWorld(dt)
            movePillars(dt)
            stepBird(dt)
            updateScore()
            if pillars.contains(where: { $0.hits(center: bird.bodyCenter, radius: Tunki.hitRadius) }) {
                crash(onGround: false)
            } else if birdTouchesGround() {
                restOnGround()
                crash(onGround: true)
            }
        case .dying:
            stepBird(dt)
            if birdTouchesGround() {
                restOnGround()
                landed()
            }
        case .gameOver:
            break
        }
    }

    private func scrollWorld(_ dt: CGFloat) {
        for layer in layers {
            layer.scroll(by: worldSpeed * dt, pixelScale: pixelScale)
        }
    }

    private func stepBird(_ dt: CGFloat) {
        bird.velocity = max(bird.velocity + gravity * dt, maxFallSpeed)
        bird.position.y += bird.velocity * dt
        let ceiling = size.height - 10
        if bird.position.y > ceiling {
            bird.position.y = ceiling
            bird.velocity = min(bird.velocity, 0)
        }
        // Nose up while rising, tipping down as the fall speeds up.
        let target: CGFloat
        if state == .dying {
            target = -1.4
        } else {
            target = bird.velocity > -160 ? 0.35 : max(-1.4, 0.35 + (bird.velocity + 160) * 0.0045)
            if bird.velocity < -320 { bird.glide() }
        }
        let rate: CGFloat = target > bird.zRotation ? 18 : 5
        bird.zRotation += (target - bird.zRotation) * min(1, rate * dt)
    }

    private func birdTouchesGround() -> Bool {
        bird.bodyCenter.y - Tunki.hitRadius <= groundTop
    }

    private func restOnGround() {
        bird.position.y += groundTop - (bird.bodyCenter.y - Tunki.hitRadius)
    }

    #if DEBUG
    private func steerAutopilot() {
        switch state {
        case .title where startButton.action(forKey: "fade") == nil:
            showReady()
        case .ready where getReady.alpha == 1:
            startPlaying()
            flap()
        case .playing where score < autopilot:
            let next = pillars.first { $0.centerX + $0.halfWidth > bird.position.x - 20 }
            let target = (next?.gapBottom ?? size.height / 2) + 30
            if bird.position.y < target && bird.velocity < 100 { flap() }
        default:
            break
        }
    }
    #endif

    // MARK: - Pillars and score

    private func spawnPillar(at x: CGFloat) {
        let lowest = groundTop + 70
        let highest = max(lowest, size.height - 100 - gapHeight)
        var range = lowest...highest
        if let previous = pillars.last?.gapBottom {
            range = max(lowest, previous - maxGapShift)...min(highest, previous + maxGapShift)
        }
        let gapBottom = CGFloat.random(in: range).rounded()
        let pair = PillarPair(centerX: x, gapBottom: gapBottom, gapTop: gapBottom + gapHeight,
                              groundTop: groundTop, sceneHeight: size.height)
        pair.position.x = x
        pillarLayer.addChild(pair)
        pillars.append(pair)
    }

    private func movePillars(_ dt: CGFloat) {
        for pair in pillars {
            pair.centerX -= worldSpeed * dt
            pair.position.x = (pair.centerX * pixelScale).rounded() / pixelScale
        }
        while let first = pillars.first, first.centerX + first.halfWidth < -10 {
            first.removeFromParent()
            pillars.removeFirst()
        }
        if let last = pillars.last, last.centerX <= size.width + 80 - pillarSpacing {
            spawnPillar(at: last.centerX + pillarSpacing)
        }
    }

    private func updateScore() {
        for pair in pillars where !pair.scored && pair.centerX < bird.position.x {
            pair.scored = true
            score += 1
            scoreNumber.value = score
            scoreNumber.run(.sequence([.scale(to: 1.15, duration: 0.05), .scale(to: 1, duration: 0.1)]))
            SoundPlayer.shared.play(.score, volume: 0.6)
        }
    }

    // MARK: - Effects

    private func show(_ node: SKNode) {
        node.removeAction(forKey: "fade")
        node.isHidden = false
        node.run(.fadeIn(withDuration: 0.2), withKey: "fade")
    }

    private func hide(_ node: SKNode, fade: Bool = true) {
        node.removeAction(forKey: "fade")
        guard fade else {
            node.alpha = 0
            node.isHidden = true
            return
        }
        node.run(.sequence([.fadeOut(withDuration: 0.15), .hide()]), withKey: "fade")
    }

    private func flash() {
        let white = SKSpriteNode(color: .white, size: size)
        white.anchorPoint = .zero
        white.zPosition = 200
        white.alpha = 0
        addChild(white)
        white.run(.sequence([.fadeAlpha(to: 0.8, duration: 0.04), .fadeOut(withDuration: 0.3), .removeFromParent()]))
    }

    private func shake() {
        let offsets: [CGVector] = [CGVector(dx: 6, dy: -4), CGVector(dx: -9, dy: 6), CGVector(dx: 7, dy: -5),
                                   CGVector(dx: -5, dy: 4), CGVector(dx: 3, dy: -2)]
        let moves = offsets.map { SKAction.move(by: $0, duration: 0.035) }
        world.run(.sequence(moves + [.move(to: .zero, duration: 0.03)]))
    }
}
