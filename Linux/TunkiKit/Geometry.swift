@_exported import Foundation

// CGFloat, CGPoint, CGSize and CGRect come from CoreGraphics on Apple
// platforms and from Foundation on Linux, which has no CGVector.
#if canImport(CoreGraphics)
@_exported import CoreGraphics
#else
public struct CGVector: Equatable, Sendable {
    public var dx: CGFloat
    public var dy: CGFloat

    public init(dx: CGFloat, dy: CGFloat) {
        self.dx = dx
        self.dy = dy
    }

    public static let zero = CGVector(dx: 0, dy: 0)
}
#endif

/// A colour with components from 0 to 1.
public struct SKColor: Equatable, Sendable {
    public var red: CGFloat
    public var green: CGFloat
    public var blue: CGFloat
    public var alpha: CGFloat

    public init(red: CGFloat, green: CGFloat, blue: CGFloat, alpha: CGFloat) {
        self.red = red
        self.green = green
        self.blue = blue
        self.alpha = alpha
    }

    public static let white = SKColor(red: 1, green: 1, blue: 1, alpha: 1)
    public static let black = SKColor(red: 0, green: 0, blue: 0, alpha: 1)
    public static let clear = SKColor(red: 0, green: 0, blue: 0, alpha: 0)
}

/// Insets from the edges of the view, in points.
public struct SKEdgeInsets: Equatable, Sendable {
    public var top: CGFloat
    public var left: CGFloat
    public var bottom: CGFloat
    public var right: CGFloat

    public init(top: CGFloat = 0, left: CGFloat = 0, bottom: CGFloat = 0, right: CGFloat = 0) {
        self.top = top
        self.left = left
        self.bottom = bottom
        self.right = right
    }

    public static let zero = SKEdgeInsets()
}
