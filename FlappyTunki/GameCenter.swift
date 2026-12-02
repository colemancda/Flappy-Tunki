import GameKit
import UIKit

/// Game Center sign-in and achievements.
///
/// Progress is kept on the device (best score, rounds played, pillars
/// passed) and reported whenever it grows, so achievements earned before
/// signing in are awarded once the player signs in.
@MainActor
final class GameCenter {
    static let shared = GameCenter()

    /// Achievement IDs as set up in App Store Connect; see
    /// Art/Achievements/achievements.json for titles, text and points.
    enum Achievement: String, CaseIterable {
        case firstFlight = "first_flight"
        case bronzeMedal = "bronze_medal"
        case silverMedal = "silver_medal"
        case goldMedal = "gold_medal"
        case sunMedal = "sun_medal"
        case pillars500 = "pillars_500"
        case rounds50 = "rounds_50"

        var identifier: String { "com.colemancda.FlappyTunki." + rawValue }
    }

    /// The all-time best score leaderboard, as set up in App Store Connect.
    static let bestScoreLeaderboard = "com.colemancda.FlappyTunki.best_score"

    private enum Key {
        static let best = "bestScore"
        static let rounds = "roundsPlayed"
        static let pillars = "pillarsPassed"
        static let reported = "reportedAchievements"
        static let submittedBest = "submittedBestScore"
    }

    private let defaults = UserDefaults.standard
    private(set) var isAuthenticated = false

    private init() {}

    /// Signs the player in, showing Game Center's sheet if it needs one.
    func authenticate() {
        GKLocalPlayer.local.authenticateHandler = { [weak self] viewController, _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                if let viewController {
                    Self.topViewController()?.present(viewController, animated: true)
                    return
                }
                self.isAuthenticated = GKLocalPlayer.local.isAuthenticated
                if self.isAuthenticated {
                    GKAccessPoint.shared.location = .topLeading
                    self.reportProgress()
                    self.submitBestScore()
                }
            }
        }
    }

    /// The Game Center button in the corner, shown on the title screen only.
    func showAccessPoint(_ visible: Bool) {
        GKAccessPoint.shared.isActive = visible && isAuthenticated
    }

    /// Counts a finished round, after the best score has been saved.
    func roundEnded(score: Int) {
        defaults.set(defaults.integer(forKey: Key.rounds) + 1, forKey: Key.rounds)
        defaults.set(defaults.integer(forKey: Key.pillars) + score, forKey: Key.pillars)
        reportProgress()
        submit(score: score)
    }

    /// Sends a round's score to the leaderboard, which keeps each player's best.
    private func submit(score: Int) {
        guard isAuthenticated, score > 0 else { return }
        let best = defaults.integer(forKey: Key.best)
        Task {
            do {
                try await GKLeaderboard.submitScore(score, context: 0, player: GKLocalPlayer.local,
                                                    leaderboardIDs: [Self.bestScoreLeaderboard])
                if score >= best { self.defaults.set(best, forKey: Key.submittedBest) }
            } catch {
                // The best score is sent again at the next sign-in.
            }
        }
    }

    /// Sends the saved best score if the leaderboard hasn't had it yet, such
    /// as one set while signed out.
    private func submitBestScore() {
        let best = defaults.integer(forKey: Key.best)
        guard best > defaults.integer(forKey: Key.submittedBest) else { return }
        submit(score: best)
    }

    /// Percent complete of every achievement, from what's stored.
    private func progress() -> [Achievement: Double] {
        let best = defaults.integer(forKey: Key.best)
        let medal: (Int) -> Double = { best >= $0 ? 100 : 0 }
        return [
            .firstFlight: medal(1),
            .bronzeMedal: medal(10),
            .silverMedal: medal(20),
            .goldMedal: medal(30),
            .sunMedal: medal(40),
            .pillars500: min(100, Double(defaults.integer(forKey: Key.pillars)) / 5),
            .rounds50: min(100, Double(defaults.integer(forKey: Key.rounds)) * 2),
        ]
    }

    /// Reports the achievements whose progress grew since the last report.
    private func reportProgress() {
        guard isAuthenticated else { return }
        let reported = defaults.dictionary(forKey: Key.reported) as? [String: Double] ?? [:]
        let grown = progress().filter { $0.value > (reported[$0.key.rawValue] ?? 0) }
        guard !grown.isEmpty else { return }
        let achievements = grown.map { achievement, percent in
            let entry = GKAchievement(identifier: achievement.identifier)
            entry.percentComplete = percent
            entry.showsCompletionBanner = true
            return entry
        }
        Task {
            do {
                try await GKAchievement.report(achievements)
                var updated = self.defaults.dictionary(forKey: Key.reported) as? [String: Double] ?? [:]
                for (achievement, percent) in grown {
                    updated[achievement.rawValue] = max(percent, updated[achievement.rawValue] ?? 0)
                }
                self.defaults.set(updated, forKey: Key.reported)
            } catch {
                // Not reported: tried again after the next round or sign-in.
            }
        }
    }

    private static func topViewController() -> UIViewController? {
        let window = UIApplication.shared.connectedScenes
            .compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows)
            .first(where: \.isKeyWindow)
        var top = window?.rootViewController
        while let presented = top?.presentedViewController { top = presented }
        return top
    }
}
