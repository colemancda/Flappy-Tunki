import CSDL3

public enum SKTextureFilteringMode: Sendable {
    case nearest, linear
}

/// An image, or a rectangle of one, ready to draw.
///
/// Like SpriteKit, a texture's `rect` is in unit coordinates of the whole
/// image with its origin at the bottom left. The image is loaded from a PNG
/// file straight away and sent to the GPU the first time it is drawn.
@MainActor
public final class SKTexture {
    @MainActor
    final class Image {
        let surface: UnsafeMutablePointer<SDL_Surface>
        let width: Int
        let height: Int
        private var texture: UnsafeMutablePointer<SDL_Texture>?
        private weak var owner: SKView?

        init(surface: UnsafeMutablePointer<SDL_Surface>) {
            self.surface = surface
            width = Int(surface.pointee.w)
            height = Int(surface.pointee.h)
        }

        isolated deinit {
            if let texture { SDL_DestroyTexture(texture) }
            SDL_DestroySurface(surface)
        }

        /// The GPU copy for a view's renderer, made on first use.
        func texture(for view: SKView) -> UnsafeMutablePointer<SDL_Texture>? {
            if let texture, owner === view { return texture }
            if let texture { SDL_DestroyTexture(texture) }
            texture = SDL_CreateTextureFromSurface(view.renderer, surface)
            owner = view
            return texture
        }
    }

    let image: Image
    public let textureRect: CGRect
    public var filteringMode = SKTextureFilteringMode.linear

    /// Loads a PNG file.
    public init?(contentsOfFile path: String) {
        guard let surface = SDL_LoadPNG(path) else { return nil }
        image = Image(surface: surface)
        textureRect = CGRect(x: 0, y: 0, width: 1, height: 1)
    }

    /// A part of another texture; `rect` is in that texture's unit space.
    public init(rect: CGRect, in texture: SKTexture) {
        image = texture.image
        let outer = texture.textureRect
        textureRect = CGRect(x: outer.minX + rect.minX * outer.width,
                             y: outer.minY + rect.minY * outer.height,
                             width: rect.width * outer.width,
                             height: rect.height * outer.height)
        filteringMode = texture.filteringMode
    }

    /// Size in pixels.
    public func size() -> CGSize {
        CGSize(width: textureRect.width * CGFloat(image.width),
               height: textureRect.height * CGFloat(image.height))
    }

    /// The rectangle to copy from the image, in pixels from the top left.
    var sourceRect: SDL_FRect {
        let w = CGFloat(image.width), h = CGFloat(image.height)
        return SDL_FRect(x: Float(textureRect.minX * w),
                         y: Float((1 - textureRect.maxY) * h),
                         w: Float(textureRect.width * w),
                         h: Float(textureRect.height * h))
    }
}
