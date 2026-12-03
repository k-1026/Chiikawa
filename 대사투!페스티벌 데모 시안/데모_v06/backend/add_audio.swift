// 만든 영상에 원본(따라 한) 영상의 소리를 붙여 MP4 로 내보낸다. 사용: swift add_audio.swift <만든 영상> <소리 원본> <결과>
// 화면은 만든 영상 그대로, 소리는 원본의 처음부터 만든 영상 길이만큼만 쓴다. macOS 의 AVFoundation 만 쓴다(추가 설치 없음).
// 끝 코드: 0 완료, 2 사용법, 3 만든 영상에 화면 없음, 6 원본에 소리 없음, 5 내보내기 실패
import AVFoundation

let a = CommandLine.arguments
guard a.count == 4 else {
    FileHandle.standardError.write("사용: add_audio.swift <만든 영상> <소리 원본> <결과>\n".data(using: .utf8)!)
    exit(2)
}
let video = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let sound = AVURLAsset(url: URL(fileURLWithPath: a[2]))
guard let picture = video.tracks(withMediaType: .video).first else { exit(3) }
guard let audio = sound.tracks(withMediaType: .audio).first else { exit(6) }

let mix = AVMutableComposition()
let length = video.duration
guard let v = mix.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid),
      let s = mix.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid) else { exit(5) }
do {
    try v.insertTimeRange(CMTimeRange(start: .zero, duration: length), of: picture, at: .zero)
    v.preferredTransform = picture.preferredTransform
    let soundLength = CMTimeMinimum(length, sound.duration)
    try s.insertTimeRange(CMTimeRange(start: .zero, duration: soundLength), of: audio, at: .zero)
} catch { exit(5) }

let output = URL(fileURLWithPath: a[3])
func export(_ preset: String) -> Bool {
    try? FileManager.default.removeItem(at: output)
    guard let exporter = AVAssetExportSession(asset: mix, presetName: preset) else { return false }
    exporter.outputURL = output
    exporter.outputFileType = .mp4
    let done = DispatchSemaphore(value: 0)
    exporter.exportAsynchronously { done.signal() }
    done.wait()
    return exporter.status == .completed
}
// 다시 압축하지 않고 그대로 담는다. 안 되면 화질 높게 다시 만든다.
exit(export(AVAssetExportPresetPassthrough) || export(AVAssetExportPresetHighestQuality) ? 0 : 5)
