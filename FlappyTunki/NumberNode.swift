#if TUNKI_SDL
import TunkiKit
#else
import SpriteKit
#endif

/// A number drawn with the digit sprites.
final class NumberNode: SKNode {
    enum Alignment { case left, center }

    private let alignment: Alignment
    private let spacing: CGFloat = 1

    var value: Int = -1 {
        didSet { if value != oldValue { rebuild() } }
    }

    init(value: Int = 0, alignment: Alignment = .center) {
        self.alignment = alignment
        super.init()
        self.value = value
        rebuild()
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) is not used")
    }

    /// Height of a digit in points.
    static var digitHeight: CGFloat { SpriteAtlas.shared.size("digit_0").height }

    private func rebuild() {
        removeAllChildren()
        let atlas = SpriteAtlas.shared
        let digits = String(max(value, 0)).map { atlas.sprite("digit_\($0)") }
        let width = digits.reduce(0) { $0 + $1.size.width } + spacing * CGFloat(digits.count - 1)
        var x = alignment == .center ? -(width / 2).rounded(.down) : 0
        for digit in digits {
            digit.anchorPoint = CGPoint(x: 0, y: 0.5)
            digit.position = CGPoint(x: x, y: 0)
            addChild(digit)
            x += digit.size.width + spacing
        }
    }
}
