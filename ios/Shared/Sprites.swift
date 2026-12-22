import SwiftUI

/// Pictures from the shared assets folder (the same files as the Windows, Mac and Android cats).
enum Pictures {
    static func load(_ path: String) -> UIImage {
        guard let image = UIImage(contentsOfFile: Bundle.main.bundlePath + "/" + path) else {
            assertionFailure("Missing picture: \(path)")
            return UIImage()
        }
        return image
    }

    static func prop(_ name: String) -> UIImage { load("props/\(name).png") }

    /// One pose without the empty space around it, for widgets.
    static func pose(_ cat: CatKind, _ sheet: String, _ index: Int) -> UIImage {
        let image = load("cats/\(cat.rawValue)/\(sheet)_\(index).png")
        guard let cg = image.cgImage, let cut = cg.cropping(to: drawnArea(cg)) else { return image }
        return UIImage(cgImage: cut)
    }

    /// The rectangle that is not transparent, in pixels.
    static func drawnArea(_ image: CGImage) -> CGRect {
        let w = image.width, h = image.height
        var alpha = [UInt8](repeating: 0, count: w * h)
        let drawn = alpha.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(
                data: buffer.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w,
                space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.alphaOnly.rawValue
            ) else { return false }
            context.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
            return true
        }
        var left = w, top = h, right = 0, bottom = 0
        for y in 0..<h {
            for x in 0..<w where alpha[y * w + x] > 20 {
                left = min(left, x)
                right = max(right, x + 1)
                top = min(top, y)
                bottom = y + 1
            }
        }
        return drawn && right > left
            ? CGRect(x: left, y: top, width: right - left, height: bottom - top)
            : CGRect(x: 0, y: 0, width: w, height: h)
    }
}

/// All frames of one cat. Measurements are in cat-units (the desktop's pixels at scale 1).
final class Sprites {
    private struct Manifest: Decodable {
        struct Sheet: Decodable {
            let frames: [String]
            let grab_point: [Double]?
        }
        let frame_size: [Double]
        let ground_y: Double
        let size: Double?
        let animations: [String: Sheet]
    }

    private var frames: [String: [Image]] = [:]
    private var boxes: [String: [CGRect]] = [:]
    /// Where a whole frame picture goes, relative to the feet (x to the right, y down).
    let frame: CGRect
    /// From the cat's feet to the fingers holding it.
    let gripHeight: Double

    init(_ cat: CatKind) {
        let folder = "cats/\(cat.rawValue)"
        let url = URL(fileURLWithPath: Bundle.main.bundlePath + "/\(folder)/manifest.json")
        let info = try! JSONDecoder().decode(Manifest.self, from: Data(contentsOf: url))   // part of the app
        let size = info.size ?? 1
        let middle = info.frame_size[0] / 2
        frame = CGRect(x: -middle * size, y: -info.ground_y * size,
                       width: info.frame_size[0] * size, height: info.frame_size[1] * size)
        gripHeight = (info.ground_y - (info.animations["carry"]?.grab_point?[1] ?? 20)) * size
        for (sheet, value) in info.animations {
            let pictures = value.frames.map { Pictures.load("\(folder)/\($0)") }
            frames[sheet] = pictures.map { Image(uiImage: $0) }
            boxes[sheet] = pictures.map {
                let r = $0.cgImage.map(Pictures.drawnArea) ?? .zero
                return CGRect(x: (r.minX - middle) * size, y: (r.minY - info.ground_y) * size,
                              width: r.width * size, height: r.height * size)
            }
        }
    }

    func image(_ sheet: String, _ index: Int) -> Image { frames[sheet]![index] }

    /// Where the drawn cat is, relative to its feet, facing right.
    func box(_ sheet: String, _ index: Int) -> CGRect { boxes[sheet]![index] }
}
