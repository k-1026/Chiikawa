// 영상의 지정한 영역만 잘라 MP4 로 내보낸다. 사용: swift crop_vertical.swift <원본> <결과> <x> <y> <너비> <높이>
// 자르는 영역은 motion_v06.crop_box() 가 정한다(가운데, 9:16). macOS 의 AVFoundation 만 쓴다(추가 설치 없음).
import AVFoundation

let a = CommandLine.arguments
guard a.count == 7, let x = Int(a[3]), let y = Int(a[4]), let cw = Int(a[5]), let ch = Int(a[6]), cw > 0, ch > 0 else {
    FileHandle.standardError.write("사용: crop_vertical.swift <원본> <결과> <x> <y> <너비> <높이>\n".data(using: .utf8)!)
    exit(2)
}
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
guard let track = asset.tracks(withMediaType: .video).first else { exit(3) }
guard let composition = AVMutableVideoComposition(propertiesOf: asset) as AVMutableVideoComposition? else { exit(3) }
composition.renderSize = CGSize(width: cw, height: ch)
let instruction = AVMutableVideoCompositionInstruction()
instruction.timeRange = CMTimeRange(start: .zero, duration: asset.duration)
let layer = AVMutableVideoCompositionLayerInstruction(assetTrack: track)
// 회전 정보(preferredTransform)를 먼저 적용한 화면 기준으로 자른다
layer.setTransform(track.preferredTransform.concatenating(CGAffineTransform(translationX: CGFloat(-x), y: CGFloat(-y))), at: .zero)
instruction.layerInstructions = [layer]
composition.instructions = [instruction]

guard let exporter = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetHighestQuality) else { exit(4) }
let output = URL(fileURLWithPath: a[2])
try? FileManager.default.removeItem(at: output)
exporter.videoComposition = composition
exporter.outputURL = output
exporter.outputFileType = .mp4
let done = DispatchSemaphore(value: 0)
exporter.exportAsynchronously { done.signal() }
done.wait()
exit(exporter.status == .completed ? 0 : 5)
