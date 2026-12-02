import SpriteKit
import UIKit

/// The sprite sheets and frames described by Art/Sprites/sprites.json.
///
/// Frame rectangles in the manifest use a top-left origin; SpriteKit texture
/// rectangles start at the bottom left, so they are flipped here. Every sheet
/// says how many points one of its pixels covers.
@MainActor
final class SpriteAtlas {
    static let shared = SpriteAtlas()

    struct Frame: Decodable { let x, y, w, h: Int }
    struct Sheet: Decodable {
        let size: [Int]
        let pointsPerPixel: Double?
        let frames: [String: Frame]
    }
    struct Animation: Decodable {
        let frames: [String]
        let timePerFrame: Double
    }
    struct PillarInfo: Decodable {
        let shaftWidth: Double
        let capUpSolidTop: Double
        let capDownSolidBottom: Double
    }
    struct GroundInfo: Decodable { let solidTop: Double }
    struct Manifest: Decodable {
        let pointsPerPixel: Double
        let sheets: [String: Sheet]
        let animations: [String: Animation]
        let pillar: PillarInfo
        let ground: GroundInfo
    }

    let manifest: Manifest
    private var textures: [String: SKTexture] = [:]
    private var sizes: [String: CGSize] = [:]

    private init() {
        guard let url = Bundle.main.url(forResource: "sprites", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let manifest = try? JSONDecoder().decode(Manifest.self, from: data) else {
            fatalError("sprites.json is missing from the app bundle")
        }
        self.manifest = manifest
        for (file, sheet) in manifest.sheets {
            guard let path = Bundle.main.path(forResource: file, ofType: nil),
                  let image = UIImage(contentsOfFile: path) else {
                fatalError("\(file) is missing from the app bundle")
            }
            let texture = SKTexture(image: image)
            texture.filteringMode = .nearest
            let width = CGFloat(sheet.size[0]), height = CGFloat(sheet.size[1])
            let scale = CGFloat(sheet.pointsPerPixel ?? manifest.pointsPerPixel)
            for (name, frame) in sheet.frames {
                let rect = CGRect(x: CGFloat(frame.x) / width,
                                  y: 1 - CGFloat(frame.y + frame.h) / height,
                                  width: CGFloat(frame.w) / width,
                                  height: CGFloat(frame.h) / height)
                let sub = SKTexture(rect: rect, in: texture)
                sub.filteringMode = .nearest
                textures[name] = sub
                sizes[name] = CGSize(width: CGFloat(frame.w) * scale, height: CGFloat(frame.h) * scale)
            }
        }
    }

    func texture(_ name: String) -> SKTexture {
        guard let texture = textures[name] else { fatalError("no sprite frame named \(name)") }
        return texture
    }

    /// Size of a frame in points.
    func size(_ name: String) -> CGSize {
        guard let size = sizes[name] else { fatalError("no sprite frame named \(name)") }
        return size
    }

    func sprite(_ name: String) -> SKSpriteNode {
        SKSpriteNode(texture: texture(name), size: size(name))
    }

    func textures(forAnimation name: String) -> (textures: [SKTexture], timePerFrame: TimeInterval) {
        guard let animation = manifest.animations[name] else { fatalError("no animation named \(name)") }
        return (animation.frames.map(texture), animation.timePerFrame)
    }
}
