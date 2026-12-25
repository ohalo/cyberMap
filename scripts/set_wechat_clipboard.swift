import AppKit

guard CommandLine.arguments.count > 1 else {
    FileHandle.standardError.write("usage: set_wechat_clipboard <post.html>\n".data(using: .utf8)!)
    exit(1)
}

let path = CommandLine.arguments[1]
guard let html = try? String(contentsOfFile: path, encoding: .utf8) else {
    FileHandle.standardError.write("cannot read \(path)\n".data(using: .utf8)!)
    exit(2)
}

guard let attributed = try? NSAttributedString(
    html: html.data(using: .utf8)!,
    options: [
        .documentType: NSAttributedString.DocumentType.html,
        .characterEncoding: String.Encoding.utf8.rawValue,
    ],
    documentAttributes: nil
) else {
    FileHandle.standardError.write("cannot parse HTML\n".data(using: .utf8)!)
    exit(3)
}

let pasteboard = NSPasteboard.general
pasteboard.clearContents()
pasteboard.writeObjects([attributed])
print("clipboard ready: \(attributed.length) chars")
