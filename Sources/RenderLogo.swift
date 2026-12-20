import AppKit
let size = 512
let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size,
    bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
    colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
func color(_ hex: UInt32) -> NSColor {
    NSColor(deviceRed: CGFloat((hex >> 16) & 255)/255, green: CGFloat((hex >> 8) & 255)/255,
            blue: CGFloat(hex & 255)/255, alpha: 1)
}
func box(_ rect: NSRect, _ radius: CGFloat, _ fill: UInt32) {
    color(fill).setFill()
    NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius).fill()
}
let base = NSBezierPath(roundedRect: NSRect(x: 28, y: 28, width: 456, height: 456), xRadius: 108, yRadius: 108)
NSGradient(starting: color(0x176C70), ending: color(0x133B50))!.draw(in: base, angle: 45)
box(NSRect(x: 138, y: 130, width: 236, height: 272), 52, 0xEAF9F4)
box(NSRect(x: 160, y: 235, width: 192, height: 116), 20, 0x174A59)
box(NSRect(x: 206, y: 369, width: 100, height: 12), 6, 0x297D7B)
box(NSRect(x: 163, y: 157, width: 35, height: 35), 17, 0x177A76)
box(NSRect(x: 314, y: 157, width: 35, height: 35), 17, 0x177A76)
box(NSRect(x: 155, y: 106, width: 43, height: 36), 12, 0xEAF9F4)
box(NSRect(x: 314, y: 106, width: 43, height: 36), 12, 0xEAF9F4)
NSGraphicsContext.restoreGraphicsState()
try bitmap.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
