// Optional on-device OCR. Read up to five length-prefixed images from stdin.
// Return text lines only. Django applies receipt rules and validates each field.
import Foundation
import Vision

func recognize(_ data: Data, fast: Bool) throws -> [String] {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = fast ? .fast : .accurate
    request.recognitionLanguages = ["en-US"]
    request.usesLanguageCorrection = false
    try VNImageRequestHandler(data: data, options: [:]).perform([request])

    // Vision can split prices from labels. Join boxes on the same baseline.
    var rows: [[(CGRect, String)]] = []
    for observation in (request.results ?? []).sorted(by: { $0.boundingBox.midY > $1.boundingBox.midY }) {
        guard let text = observation.topCandidates(1).first, text.confidence >= 0.5 else { continue }
        let box = observation.boundingBox
        if let anchor = rows.last?.first?.0,
           abs(anchor.midY - box.midY) < min(anchor.height, box.height) * 0.5 {
            rows[rows.count - 1].append((box, text.string))
        } else {
            rows.append([(box, text.string)])
        }
    }
    return rows.map { row in
        row.sorted { $0.0.minX < $1.0.minX }.map { $0.1 }.joined(separator: " ")
    }
}

guard CommandLine.arguments.count == 2, ["accurate", "fast"].contains(CommandLine.arguments[1]) else {
    exit(2)
}
let input = FileHandle.standardInput.readDataToEndOfFile()
var offset = 0
var pages: [[String]] = []
do {
    while offset < input.count {
        guard pages.count < 5, offset + 4 <= input.count else { exit(2) }
        let size = input[offset..<(offset + 4)].reduce(0) { $0 * 256 + Int($1) }
        offset += 4
        guard size > 0, size <= 5 * 1024 * 1024, offset + size <= input.count else { exit(2) }
        let lines = try autoreleasepool {
            try recognize(input.subdata(in: offset..<(offset + size)), fast: CommandLine.arguments[1] == "fast")
        }
        pages.append(lines)
        offset += size
    }
    let output = try JSONEncoder().encode(pages)
    guard output.count <= 256_000 else { exit(2) }
    FileHandle.standardOutput.write(output)
} catch {
    exit(1)
}
