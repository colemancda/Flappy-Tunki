import GameController

/// Game controller input, turned into a few game actions: A (or the right
/// trigger) flaps and confirms, B goes back, the d-pad or left stick moves
/// between buttons and Menu pauses. Controllers can connect at any time.
@MainActor
final class ControllerInput {
    enum Action { case confirm, back, left, right, pause }

    var onAction: ((Action) -> Void)?
    /// Called with whether any controller is still connected.
    var onConnectionChange: ((Bool) -> Void)?

    var isConnected: Bool { !GCController.controllers().isEmpty }

    private var observers: [NSObjectProtocol] = []
    private var stickDirection = 0

    init() {
        let center = NotificationCenter.default
        observers.append(center.addObserver(forName: .GCControllerDidConnect, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                GCController.controllers().forEach(self.attach)  // binding again is harmless
                self.onConnectionChange?(true)
            }
        })
        observers.append(center.addObserver(forName: .GCControllerDidDisconnect, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                self.onConnectionChange?(self.isConnected)
            }
        })
        GCController.controllers().forEach(attach)
    }

    private func attach(_ controller: GCController) {
        controller.handlerQueue = .main
        if let pad = controller.extendedGamepad {
            bind(pad.buttonA, to: .confirm)
            bind(pad.rightTrigger, to: .confirm)
            bind(pad.buttonB, to: .back)
            bind(pad.buttonMenu, to: .pause)
            bind(pad.dpad.left, to: .left)
            bind(pad.dpad.right, to: .right)
            pad.leftThumbstick.xAxis.valueChangedHandler = { [weak self] _, value in
                MainActor.assumeIsolated { self?.stickMoved(value) }
            }
        } else if let pad = controller.microGamepad {  // e.g. the Siri Remote
            pad.reportsAbsoluteDpadValues = false
            bind(pad.buttonA, to: .confirm)
            bind(pad.buttonX, to: .back)
            bind(pad.buttonMenu, to: .pause)
            bind(pad.dpad.left, to: .left)
            bind(pad.dpad.right, to: .right)
        }
    }

    private func bind(_ button: GCControllerButtonInput, to action: Action) {
        button.pressedChangedHandler = { [weak self] _, _, pressed in
            guard pressed else { return }
            MainActor.assumeIsolated { self?.onAction?(action) }
        }
    }

    /// A stick push counts once, until the stick comes back to the middle.
    private func stickMoved(_ value: Float) {
        if abs(value) < 0.3 {
            stickDirection = 0
        } else if value > 0.6, stickDirection != 1 {
            stickDirection = 1
            onAction?(.right)
        } else if value < -0.6, stickDirection != -1 {
            stickDirection = -1
            onAction?(.left)
        }
    }
}
