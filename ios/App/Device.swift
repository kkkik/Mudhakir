import Foundation
import PDFKit
import Security
import SwiftUI

enum Device {
  static func read(
    file: URL?, text: String, title: String, pages: String, budget: Int, count: Int,
    report: @Sendable (Double) -> Void
  ) throws -> Lesson {
    var reader = Reader()
    var name = title.trimmingCharacters(in: .whitespacesAndNewlines)
    if let file {
      let scope = file.startAccessingSecurityScopedResource()
      defer { if scope { file.stopAccessingSecurityScopedResource() } }
      if name.isEmpty { name = file.deletingPathExtension().lastPathComponent }
      let pdf = file.pathExtension.lowercased() == "pdf"
      let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
      guard size <= (pdf ? 200 : 18) * 1024 * 1024 else { throw StudyError.size }
      if pdf {
        guard let document = PDFDocument(url: file), !document.isLocked else {
          throw StudyError.encrypted
        }
        let numbers = try Arabic.pages(pages, total: document.pageCount)
        for (i, number) in numbers.enumerated() {
          try Task.checkCancellation()
          let content = autoreleasepool { document.page(at: number - 1)?.string ?? "" }
          try reader.append(content, page: number)
          if i % 5 == 0 { report(Double(i + 1) / Double(numbers.count)) }
        }
      } else {
        guard let content = try? String(contentsOf: file, encoding: .utf8) else {
          throw StudyError.file
        }
        try reader.append(content)
      }
    } else {
      try reader.append(text)
    }
    return try Engine.study(
      reader, title: name.isEmpty ? "ملاحظاتي" : name, budget: budget, count: count)
  }
}

enum Vault {
  static var query: [String: Any] {
    [
      kSecClass as String: kSecClassGenericPassword, kSecAttrAccount as String: "groq",
      kSecAttrService as String: Bundle.main.bundleIdentifier ?? "Mudhakir",
    ]
  }

  static func key() -> String? {
    var request = query
    request[kSecReturnData as String] = true
    var value: CFTypeRef?
    guard SecItemCopyMatching(request as CFDictionary, &value) == errSecSuccess,
      let data = value as? Data
    else { return nil }
    return String(data: data, encoding: .utf8)
  }

  static func save(_ key: String) throws {
    let fields: [String: Any] = [
      kSecValueData as String: Data(key.utf8),
      kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
    ]
    let status = SecItemUpdate(query as CFDictionary, fields as CFDictionary)
    if status == errSecItemNotFound {
      let data = query.merging(fields) { _, new in new }
      guard SecItemAdd(data as CFDictionary, nil) == errSecSuccess else { throw StudyError.key }
    } else if status != errSecSuccess {
      throw StudyError.key
    }
  }

  static func clear() throws {
    let status = SecItemDelete(query as CFDictionary)
    if status != errSecSuccess && status != errSecItemNotFound { throw StudyError.key }
  }
}

struct Snapshot: Codable {
  let lesson: Lesson
  let learned: Set<Int>
  let bookmarks: Set<Int>
}

struct Entry: Identifiable {
  let id: UUID
  let title: String
}

enum Library {
  static func folder() throws -> URL {
    var folder = try FileManager.default.url(
      for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true
    ).appendingPathComponent("Lessons", isDirectory: true)
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
    var flags = URLResourceValues()
    flags.isExcludedFromBackup = true
    try folder.setResourceValues(flags)
    return folder
  }
  static func path(_ id: UUID) throws -> URL {
    try folder().appendingPathComponent(id.uuidString).appendingPathExtension("json")
  }
  static func save(_ value: Snapshot) throws {
    try JSONEncoder().encode(value).write(
      to: path(value.lesson.id), options: [.atomic, .completeFileProtection])
  }
  static func open(_ id: UUID) throws -> Snapshot {
    let value = try JSONDecoder().decode(Snapshot.self, from: Data(contentsOf: path(id)))
    guard value.lesson.id == id && value.lesson.isValid else { throw StudyError.storage }
    return value
  }
  static func entries() -> [Entry] {
    guard
      let urls = try? FileManager.default.contentsOfDirectory(
        at: folder(), includingPropertiesForKeys: nil)
    else { return [] }
    struct Header: Decodable {
      struct Name: Decodable { let title: String }
      let lesson: Name
    }
    return urls.compactMap { url -> Entry? in
      guard let id = UUID(uuidString: url.deletingPathExtension().lastPathComponent),
        let header = try? JSONDecoder().decode(Header.self, from: Data(contentsOf: url))
      else { return nil }
      return Entry(id: id, title: header.lesson.title)
    }.sorted { $0.title < $1.title }
  }
}

@MainActor final class Workspace: ObservableObject {
  @Published var lesson: Lesson
  @Published var bookmarks = Set<Int>()
  @Published var learned = Set<Int>()
  @Published var tab = 0
  @Published var entries: [Entry] = []
  @Published var message: String?
  @Published var busy = false
  @Published var progress: Double = 0
  @Published var source: Source?
  @Published var importing = false
  @Published var cloudBusy = false
  private var task: Task<Void, Never>?

  init() {
    let file = Bundle.main.url(forResource: "water", withExtension: "md")
    let sample =
      file.flatMap { try? String(contentsOf: $0, encoding: .utf8) }
      ?? "التبخر هو تحوّل الماء إلى بخار."
    var reader = Reader()
    try? reader.append(sample)
    lesson =
      (try? Engine.study(reader, title: "دورة الماء", budget: 6, count: 4))
      ?? Lesson(title: "ابدأ درسًا", sources: [], notes: [], cards: [], questions: [], glossary: [])
    entries = Library.entries()
  }

  func activate(_ new: Lesson) {
    bookmarks.removeAll()
    learned.removeAll()
    lesson = new
    tab = 0
  }

  func load(file: URL?, text: String, title: String, pages: String, budget: Int, count: Int) {
    guard !busy else { return }
    progress = 0
    busy = true
    task = Task {
      let read = Task.detached(priority: .userInitiated) { [weak self] in
        try Device.read(
          file: file, text: text, title: title, pages: pages, budget: budget, count: count
        ) { [weak self] value in
          Task { @MainActor in self?.progress = value }
        }
      }
      defer { busy = false }
      do {
        let result = try await withTaskCancellationHandler(
          operation: { try await read.value }, onCancel: { read.cancel() })
        try Task.checkCancellation()
        activate(result)
        importing = false
      } catch is CancellationError {} catch {
        message = (error as? StudyError ?? StudyError.file).localizedDescription
      }
    }
  }

  func cloud() {
    guard !busy, let key = Vault.key() else {
      message = StudyError.key.localizedDescription
      return
    }
    busy = true
    cloudBusy = true
    let job = GroqStudy(lesson)
    task = Task {
      defer {
        busy = false
        cloudBusy = false
      }
      do {
        let result = try await job.generate(key: key)
        try Task.checkCancellation()
        activate(result)
      } catch {
        if !Task.isCancelled {
          message = (error as? StudyError ?? StudyError.cloud).localizedDescription
        }
      }
    }
  }

  func cancel() { task?.cancel() }
  func save() {
    do {
      try Library.save(Snapshot(lesson: lesson, learned: learned, bookmarks: bookmarks))
      entries = Library.entries()
      message = "حُفظ الدرس وتقدّمك على هذا الجهاز."
    } catch { message = StudyError.storage.localizedDescription }
  }
  func open(_ id: UUID) {
    do {
      let stored = try Library.open(id)
      activate(stored.lesson)
      learned = stored.learned
      bookmarks = stored.bookmarks
    } catch { message = StudyError.storage.localizedDescription }
  }
  func remove(_ id: UUID) {
    do {
      try FileManager.default.removeItem(at: Library.path(id))
      entries = Library.entries()
    } catch { message = StudyError.storage.localizedDescription }
  }
}
