import AVFoundation

/// Plays the game's sound effects (FlappyTunki/Sounds, from Kenney's CC0
/// audio packs). Each sound has a few players so rapid repeats overlap.
@MainActor
final class SoundPlayer {
    enum Sound: String, CaseIterable {
        case flap, score, hit, fall, swoosh, best, button
    }

    static let shared = SoundPlayer()

    private var players: [Sound: [AVAudioPlayer]] = [:]
    private var next: [Sound: Int] = [:]

    private init() {
        // Ambient: mixes with the player's music and respects the silent switch.
        try? AVAudioSession.sharedInstance().setCategory(.ambient)
        for sound in Sound.allCases {
            guard let url = Bundle.main.url(forResource: sound.rawValue, withExtension: "m4a") else { continue }
            let voices = sound == .flap || sound == .score ? 3 : 1
            players[sound] = (0..<voices).compactMap { _ in
                let player = try? AVAudioPlayer(contentsOf: url)
                player?.prepareToPlay()
                return player
            }
        }
    }

    func play(_ sound: Sound, volume: Float = 1) {
        guard let voices = players[sound], !voices.isEmpty else { return }
        let index = next[sound, default: 0]
        next[sound] = (index + 1) % voices.count
        let player = voices[index]
        player.volume = volume
        player.currentTime = 0
        player.play()
    }
}
