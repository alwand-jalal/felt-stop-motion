// swift play.swift film.mp4 ...      does QuickTime itself open it and give a picture at 10 s?
import AVFoundation
for p in CommandLine.arguments.dropFirst() {
  let a = AVURLAsset(url: URL(fileURLWithPath: p)); let n = (p as NSString).lastPathComponent
  let ok = try await a.load(.isPlayable)
  let g = AVAssetImageGenerator(asset: a); var frame = "no picture"
  if let r = try? await g.image(at: CMTime(seconds: 10, preferredTimescale: 600)) { frame = "picture \(r.image.width)x\(r.image.height)" }
  print(ok ? "PLAYABLE" : "NOT PLAYABLE", "|", frame, "|", n)
}
