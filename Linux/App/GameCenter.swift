/// Game Center is Apple's, so the SDL build has none: this keeps the calls
/// the game makes and does nothing with them.
@MainActor
final class GameCenter {
    static let shared = GameCenter()

    private init() {}

    func authenticate() {}

    func showAccessPoint(_ visible: Bool) {}

    func roundEnded(score: Int) {}
}
