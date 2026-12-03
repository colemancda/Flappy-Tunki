/// The game's sound effects. The iOS sounds are AAC (.m4a), which SDL
/// can't decode, so the SDL build is silent for now.
@MainActor
final class SoundPlayer {
    enum Sound: String, CaseIterable {
        case flap, score, hit, fall, swoosh, best, button
    }

    static let shared = SoundPlayer()

    private init() {}

    func play(_ sound: Sound, volume: Float = 1) {}
}
