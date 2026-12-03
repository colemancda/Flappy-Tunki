import CSDL3

/// Keyboard and game controller input, turned into the same game actions
/// as on iOS: A (or the right trigger), Space, Up or Return flap and
/// confirm; B or Backspace go back; the d-pad, left stick or arrow keys move
/// between buttons; Start, Escape or P pause.
///
/// The app passes every SDL event to `handle(_:)`; gamepads are opened as
/// SDL reports them, including those connected before launch.
@MainActor
final class ControllerInput {
    enum Action { case confirm, back, left, right, pause }

    var onAction: ((Action) -> Void)?
    /// Called with whether any controller is still connected.
    var onConnectionChange: ((Bool) -> Void)?

    /// The input the scene made, for the app to pass events to.
    private(set) static weak var current: ControllerInput?

    /// Whether to show which button A would press: with a gamepad connected,
    /// or once the keyboard has been used.
    var isConnected: Bool { !gamepads.isEmpty || usedKeyboard }

    private var gamepads: [SDL_JoystickID: OpaquePointer] = [:]
    private var usedKeyboard = false
    private var stickDirection = 0
    private var triggerDown = false

    init() {
        Self.current = self
    }

    func handle(_ event: SDL_Event) {
        switch event.type {
        case SDL_EVENT_GAMEPAD_ADDED.rawValue:
            let id = event.gdevice.which
            if gamepads[id] == nil, let pad = SDL_OpenGamepad(id) {
                gamepads[id] = pad
                onConnectionChange?(true)
            }
        case SDL_EVENT_GAMEPAD_REMOVED.rawValue:
            if let pad = gamepads.removeValue(forKey: event.gdevice.which) {
                SDL_CloseGamepad(pad)
                onConnectionChange?(isConnected)
            }
        case SDL_EVENT_GAMEPAD_BUTTON_DOWN.rawValue:
            if let action = action(forButton: Int32(event.gbutton.button)) { onAction?(action) }
        case SDL_EVENT_GAMEPAD_AXIS_MOTION.rawValue:
            axisMoved(Int32(event.gaxis.axis), value: Float(event.gaxis.value) / 32767)
        case SDL_EVENT_KEY_DOWN.rawValue:
            guard !event.key.repeat, let action = action(forKey: event.key.key) else { return }
            if !usedKeyboard {
                usedKeyboard = true
                onConnectionChange?(true)
            }
            onAction?(action)
        default:
            break
        }
    }

    private func action(forButton button: Int32) -> Action? {
        switch button {
        case SDL_GAMEPAD_BUTTON_SOUTH.rawValue: .confirm
        case SDL_GAMEPAD_BUTTON_EAST.rawValue: .back
        case SDL_GAMEPAD_BUTTON_START.rawValue: .pause
        case SDL_GAMEPAD_BUTTON_DPAD_LEFT.rawValue: .left
        case SDL_GAMEPAD_BUTTON_DPAD_RIGHT.rawValue: .right
        default: nil
        }
    }

    private func action(forKey key: SDL_Keycode) -> Action? {
        switch key {
        case SDL_Keycode(SDLK_SPACE), SDL_Keycode(SDLK_UP), SDL_Keycode(SDLK_RETURN), SDL_Keycode(SDLK_W): .confirm
        case SDL_Keycode(SDLK_BACKSPACE): .back
        case SDL_Keycode(SDLK_ESCAPE), SDL_Keycode(SDLK_P): .pause
        case SDL_Keycode(SDLK_LEFT), SDL_Keycode(SDLK_A): .left
        case SDL_Keycode(SDLK_RIGHT), SDL_Keycode(SDLK_D): .right
        default: nil
        }
    }

    private func axisMoved(_ axis: Int32, value: Float) {
        switch axis {
        case SDL_GAMEPAD_AXIS_LEFTX.rawValue:
            // A stick push counts once, until the stick comes back to the middle.
            if abs(value) < 0.3 {
                stickDirection = 0
            } else if value > 0.6, stickDirection != 1 {
                stickDirection = 1
                onAction?(.right)
            } else if value < -0.6, stickDirection != -1 {
                stickDirection = -1
                onAction?(.left)
            }
        case SDL_GAMEPAD_AXIS_RIGHT_TRIGGER.rawValue:
            if value > 0.5, !triggerDown {
                triggerDown = true
                onAction?(.confirm)
            } else if value < 0.2 {
                triggerDown = false
            }
        default:
            break
        }
    }
}
