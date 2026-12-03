import CSDL3
import TunkiKit

/// Flappy Tunki in an SDL window: a phone-shaped window that can be
/// resized, with the game scene filling it.
///
/// Options:
///   -autopilot N        (debug builds) fly through N pillars, then crash
///   -screenshot FILE    save a PNG of the window, then quit
///   -screenshot-after S seconds to wait before the screenshot (default 3)
@main
struct FlappyTunkiSDL {
    @MainActor
    static func main() {
        let options = Options(CommandLine.arguments)
        if let autopilot = options.autopilot {
            UserDefaults.standard.register(defaults: ["autopilot": autopilot])
        }

        guard SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMEPAD) else { fail("SDL_Init") }
        defer { SDL_Quit() }
        SDL_SetAppMetadata("Flappy Tunki", "1.0", "com.colemancda.FlappyTunki")

        guard let window = SDL_CreateWindow("Flappy Tunki", 390, 844,
                                            CSDL3_WINDOW_RESIZABLE | CSDL3_WINDOW_HIGH_PIXEL_DENSITY) else {
            fail("SDL_CreateWindow")
        }
        defer { SDL_DestroyWindow(window) }
        guard let renderer = SDL_CreateRenderer(window, nil) else { fail("SDL_CreateRenderer") }
        defer { SDL_DestroyRenderer(renderer) }
        SDL_SetRenderVSync(renderer, 1)

        let view = SKView(renderer: renderer)
        let scene = GameScene(size: pointSize(of: window))
        scene.scaleMode = .resizeFill
        view.displayScale = CGFloat(SDL_GetWindowPixelDensity(window))
        view.presentScene(scene)

        let start = SDL_GetTicksNS()
        var running = true
        while running {
            var event = SDL_Event()
            while SDL_PollEvent(&event) {
                switch event.type {
                case SDL_EVENT_QUIT.rawValue:
                    running = false
                case SDL_EVENT_WINDOW_RESIZED.rawValue,
                     SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED.rawValue,
                     SDL_EVENT_WINDOW_DISPLAY_SCALE_CHANGED.rawValue:
                    view.displayScale = CGFloat(SDL_GetWindowPixelDensity(window))
                    scene.size = pointSize(of: window)
                case SDL_EVENT_MOUSE_BUTTON_DOWN.rawValue:
                    // Touches arrive as mouse clicks too (SDL's default).
                    guard event.button.button == UInt8(SDL_BUTTON_LEFT) else { break }
                    scene.tapped(at: CGPoint(x: CGFloat(event.button.x),
                                             y: scene.size.height - CGFloat(event.button.y)))
                default:
                    ControllerInput.current?.handle(event)
                }
            }

            let seconds = Double(SDL_GetTicksNS() - start) / 1_000_000_000
            view.step(at: seconds)
            view.render()
            if let path = options.screenshot, seconds >= options.screenshotAfter {
                if !view.saveScreenshot(to: path) { fail("SDL_SavePNG") }
                running = false
            }
            SDL_RenderPresent(renderer)
        }
    }

    @MainActor
    private static func pointSize(of window: OpaquePointer) -> CGSize {
        var width: Int32 = 0, height: Int32 = 0
        SDL_GetWindowSize(window, &width, &height)
        return CGSize(width: CGFloat(width), height: CGFloat(height))
    }

    private static func fail(_ call: String) -> Never {
        let message = String(cString: SDL_GetError())
        FileHandle.standardError.write(Data("\(call) failed: \(message)\n".utf8))
        exit(1)
    }
}

/// Command-line options, given as `-name value` pairs.
private struct Options {
    var autopilot: Int?
    var screenshot: String?
    var screenshotAfter: Double = 3

    init(_ arguments: [String]) {
        var values: [String: String] = [:]
        var index = 1
        while index + 1 < arguments.count {
            if arguments[index].hasPrefix("-") {
                values[String(arguments[index].dropFirst())] = arguments[index + 1]
                index += 2
            } else {
                index += 1
            }
        }
        autopilot = values["autopilot"].flatMap(Int.init)
        screenshot = values["screenshot"]
        screenshotAfter = values["screenshot-after"].flatMap(Double.init) ?? 3
    }
}
