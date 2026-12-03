#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
#endif

/// The stone panel shown after a crash: medal, score, best and NEW.
final class GameOverBoard: SKNode {
    /// The board frame: the panel lengthened by repeating its carved border.
    static var size: CGSize { SpriteAtlas.shared.size("board") }

    /// Medal earned by a score, if any.
    static func medal(for score: Int) -> String? {
        switch score {
        case 40...: "medal_sun"
        case 30...: "medal_gold"
        case 20...: "medal_silver"
        case 10...: "medal_bronze"
        default: nil
        }
    }

    private let scoreNumber = NumberNode(value: 0, alignment: .left)

    init(score: Int, best: Int, isNewBest: Bool) {
        super.init()
        let atlas = SpriteAtlas.shared
        let size = Self.size
        addChild(atlas.sprite("board"))

        // Lay out from the panel's top-left corner, y going down.
        func place(_ node: SKNode, x: CGFloat, y: CGFloat) {
            node.position = CGPoint(x: x - size.width / 2, y: size.height / 2 - y)
            addChild(node)
        }
        if let medalName = Self.medal(for: score) {
            let medal = atlas.sprite(medalName)
            medal.anchorPoint = CGPoint(x: 0, y: 1)
            place(medal, x: 34, y: ((size.height - medal.size.height) / 2).rounded())
            medal.setScale(0)
            medal.run(.sequence([.wait(forDuration: 0.6), .scale(to: 1, duration: 0.15)]))
        }
        let columnX: CGFloat = 116
        let digitHalf = (NumberNode.digitHeight / 2).rounded()
        for (row, (label, number)) in [("label_score", scoreNumber),
                                       ("label_best", NumberNode(value: best, alignment: .left))].enumerated() {
            let top = 18 + CGFloat(row) * 68
            let labelNode = atlas.sprite(label)
            labelNode.anchorPoint = CGPoint(x: 0, y: 1)
            place(labelNode, x: columnX, y: top)
            place(number, x: columnX, y: top + 26 + digitHalf)
            if row == 1 && isNewBest {
                let new = atlas.sprite("label_new")
                new.anchorPoint = CGPoint(x: 0, y: 1)
                place(new, x: columnX + labelNode.size.width + 10, y: top)
                new.alpha = 0
                new.run(.sequence([.wait(forDuration: 0.6), .fadeIn(withDuration: 0.1),
                                   .repeatForever(.sequence([.scale(to: 1.1, duration: 0.3),
                                                             .scale(to: 1, duration: 0.3)]))]))
            }
        }
        countUp(to: score)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) is not used")
    }

    /// The score ticks up from zero once the panel is in place.
    private func countUp(to score: Int) {
        guard score > 0 else { return }
        let step = min(0.05, 0.5 / Double(score))
        var actions: [SKAction] = [.wait(forDuration: 0.35)]
        for value in 1...score {
            actions.append(.run { [weak self] in self?.scoreNumber.value = value })
            actions.append(.wait(forDuration: step))
        }
        run(.sequence(actions))
    }
}
