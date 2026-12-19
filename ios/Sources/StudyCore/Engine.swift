import Foundation

struct Source: Codable, Equatable, Sendable {
  let page: Int?
  let section: Int
  let heading: String
  let text: String
  var label: String {
    if let page { return "ص \(page) · مقطع \(section)" }
    return "المقطع \(section)"
  }
}

struct Point: Codable, Equatable, Sendable {
  let text: String
  let ref: Int
}

struct Card: Codable, Equatable, Sendable {
  let question: String
  let answer: String
  let ref: Int
}

struct Quiz: Codable, Equatable, Sendable {
  let question: String
  let choices: [String]
  let correct: Int
  let explanation: String
  let ref: Int
}

struct Lesson: Codable, Identifiable, Sendable {
  var id = UUID()
  var title: String
  var sources: [Source]
  var notes: [Point]
  var cards: [Card]
  var questions: [Quiz]
  var glossary: [Card]
  var cloud = false
  var skipped = 0
  var sampled = false

  var isValid: Bool {
    !sources.isEmpty && !notes.isEmpty && notes.allSatisfy { sources.indices.contains($0.ref) }
      && (cards + glossary).allSatisfy { sources.indices.contains($0.ref) }
      && questions.allSatisfy {
        sources.indices.contains($0.ref) && $0.choices.count == 4
          && $0.choices.indices.contains($0.correct)
      }
  }

  func markdown(only saved: Set<Int>? = nil) -> String {
    var rows = ["# " + title]
    for (i, note) in notes.enumerated() where saved?.contains(i) ?? true {
      rows.append("- \(note.text) [\(sources[note.ref].label)]")
    }
    if saved == nil {
      if !cards.isEmpty { rows.append("## البطاقات") }
      for c in cards { rows.append("\(c.question) — \(c.answer) [\(sources[c.ref].label)]") }
      if !questions.isEmpty { rows.append("## الاختبار") }
      for q in questions {
        rows.append(q.question + "\n" + q.choices.joined(separator: " · "))
        rows.append("الإجابة \(q.choices[q.correct]) — \(q.explanation) [\(sources[q.ref].label)]")
      }
    }
    return rows.joined(separator: "\n\n").replacingOccurrences(of: "<", with: "&lt;")
  }
}

enum StudyError: String, LocalizedError {
  case range = "تحقق من نطاق الصفحات / Invalid page range"
  case empty = "لم نجد نصًا مقروءًا. الملف المصوّر يحتاج إلى OCR / No readable text"
  case encrypted = "تعذّر فتح ملف PDF أو أنه محمي / Cannot open protected or invalid PDF"
  case size = "اختر ملفًا أصغر أو قلّل عدد الصفحات / File or selection too large"
  case file = "تعذّرت قراءة الملف. استخدم PDF نصيًا أو TXT أو MD بترميز UTF-8 / Check file format"
  case cloud = "تعذّر الاتصال بـ Groq. تحقّق من الشبكة والمفتاح / Check Groq connection and key"
  case model = "تعذّر التحقق من الإجابة والمراجع / Invalid model response"
  case limit = "تجاوزت حدّ طلبات Groq. حاول لاحقًا / Rate limited"
  case key = "تعذّر حفظ المفتاح أو قراءته / Keychain error"
  case storage = "تعذّر حفظ الدرس أو فتحه / Storage error"
  var errorDescription: String? { rawValue }
}

enum Arabic {
  static func digits(_ text: String) -> String {
    String(
      text.map { c in
        if let n = c.wholeNumberValue, (0...9).contains(n) { return Character(String(n)) }
        return c
      })
  }

  static func clean(_ text: String) -> String {
    text.replacingOccurrences(
      of: "[\\u061c\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u2069\\ufeff]", with: "",
      options: .regularExpression
    )
    .replacingOccurrences(
      of: "([ء-غف-ي])[-\\u00ad][ \\t]*\\r?\\n[ \\t]*([ء-غف-ي])", with: "$1$2",
      options: .regularExpression
    )
    .trimmingCharacters(in: .whitespacesAndNewlines)
  }

  static func key(_ text: String) -> String {
    digits(text.lowercased()).replacingOccurrences(
      of: "[ـً-ٰٟ]", with: "", options: .regularExpression
    )
    .replacingOccurrences(of: "[أإآٱ]", with: "ا", options: .regularExpression)
    .replacingOccurrences(of: "ة", with: "ه")
    .replacingOccurrences(of: "ى", with: "ي")
    .replacingOccurrences(of: "ئ", with: "ي")
    .replacingOccurrences(of: "ؤ", with: "و")
  }

  static func pages(_ spec: String, total: Int) throws -> [Int] {
    guard total > 0 else { throw StudyError.range }
    var result = Set<Int>()
    let raw = digits(spec).replacingOccurrences(of: "،", with: ",")
      .replacingOccurrences(of: "–", with: "-").trimmingCharacters(in: .whitespaces)
    for group in (raw.isEmpty ? "1-" : raw).components(separatedBy: ",") {
      let pair = group.components(separatedBy: "-").map { $0.trimmingCharacters(in: .whitespaces) }
      guard pair.count <= 2, let first = Int(pair[0]), first >= 1 else { throw StudyError.range }
      let last = pair.count == 1 ? first : (pair[1].isEmpty ? total : Int(pair[1]) ?? 0)
      guard last >= first, last <= total else { throw StudyError.range }
      guard last - first < 3000 else { throw StudyError.size }
      result.formUnion(first...last)
      guard result.count <= 3000 else { throw StudyError.size }
    }
    return result.sorted()
  }

  static func sentences(_ text: String) -> [String] {
    text.replacingOccurrences(of: "([.!؟?؛])\\s+", with: "$1\n", options: .regularExpression)
      .split(whereSeparator: { $0.isNewline }).map(String.init)
  }

  static func words(_ text: String) -> Set<String> {
    let common: Set<String> = [
      "ما", "لماذا", "كيف", "هو", "هي", "عند", "مع", "من", "عن", "الي", "علي", "في", "ماذا", "هل",
      "اشرح", "عرف", "the", "what", "is", "of",
    ]
    let tokens = key(text).split(whereSeparator: { !$0.isLetter && !$0.isNumber })
    var result = Set<String>()
    for token in tokens {
      let word = String(token)
      if word.count > 1 && !common.contains(word) {
        result.insert(word.hasPrefix("ال") && word.count > 4 ? String(word.dropFirst(2)) : word)
      }
    }
    return result

  }
}

struct Reader {
  private(set) var sources: [Source] = []
  private var heading = ""
  private var length = 0
  private var previous = 0
  private(set) var skipped = 0

  mutating func append(_ text: String, page: Int? = nil) throws {
    length += text.utf8.count
    guard length <= 18_000_000 else { throw StudyError.size }
    let cleaned = Arabic.clean(text)
    guard !cleaned.isEmpty else {
      skipped += 1
      return
    }
    if let page {
      if page != previous + 1 { heading = "" }
      previous = page
    }
    var body: [String] = []
    for line in cleaned.components(separatedBy: .newlines) {
      let s = line.trimmingCharacters(in: .whitespaces)
      if s.isEmpty { continue }
      if s.hasPrefix("#") || (s.count < 80 && s.hasSuffix(":")) {
        flush(body, page: page)
        body.removeAll(keepingCapacity: true)
        heading = s.trimmingCharacters(in: CharacterSet(charactersIn: "#: "))
      } else {
        body.append(s)
      }
    }
    flush(body, page: page)
    guard sources.count <= 15000 else { throw StudyError.size }
  }

  private mutating func flush(_ lines: [String], page: Int?) {
    let words = lines.joined(separator: " ").split(whereSeparator: { $0.isWhitespace })
    var start = 0
    while start < words.count {
      let end = min(start + 320, words.count)
      sources.append(
        Source(
          page: page, section: sources.count + 1, heading: heading,
          text: words[start..<end].joined(separator: " ")))
      if end == words.count { break }
      start = end - 20
    }
  }
}

enum Engine {
  static func spread(_ total: Int, _ count: Int) -> [Int] {
    guard count > 0 && count < total else { return Array(0..<total) }
    if count == 1 { return [0] }
    return (0..<count).map { $0 * (total - 1) / (count - 1) }
  }

  static func study(_ reader: Reader, title: String, budget: Int = 12, count: Int = 8) throws
    -> Lesson
  {
    let sources = reader.sources
    guard !sources.isEmpty else { throw StudyError.empty }
    let selected = Set(spread(sources.count, budget))
    let each = budget == 0 ? 5 : min(5, max(1, budget / sources.count))
    var notes: [Point] = []
    var definitions: [Card] = []
    var gaps: [Card] = []
    var glossary: [Card] = []
    var seen = Set<String>()
    var terms = Set<String>()
    for (ref, source) in sources.enumerated() {
      try Task.checkCancellation()
      var taken = 0
      for line in Arabic.sentences(source.text) {
        let sentence = String(line.prefix(900))
        if selected.contains(ref), taken < each, seen.insert(Arabic.key(sentence)).inserted {
          notes.append(Point(text: sentence, ref: ref))
          taken += 1
        }
        var defined = false
        for link in [" هو ", " هي ", " يعني ", " تعني ", " is "] {
          guard let range = sentence.range(of: link) else { continue }
          let term = String(sentence[..<range.lowerBound])
          let answer = String(sentence[range.upperBound...])
          guard (2...50).contains(term.count), !answer.isEmpty else { continue }
          defined = true
          if terms.insert(Arabic.key(term)).inserted {
            definitions.append(Card(question: "____" + link + answer, answer: term, ref: ref))
            glossary.append(Card(question: term, answer: answer, ref: ref))
          }
          break
        }
        if !defined && gaps.count < 500 {
          let tokens = sentence.split(whereSeparator: { !$0.isLetter })
          if let longest = tokens.max(by: { $0.count < $1.count }), longest.count >= 4,
            terms.insert(Arabic.key(String(longest))).inserted
          {
            gaps.append(
              Card(
                question: sentence.replacingOccurrences(of: longest, with: "____"),
                answer: String(longest), ref: ref))
          }
        }
      }
    }
    guard !notes.isEmpty else { throw StudyError.empty }
    let pool = definitions + gaps
    let cards = spread(pool.count, count).map { pool[$0] }
    var questions: [Quiz] = []
    for (index, card) in cards.enumerated() {
      let stem = Arabic.key(card.question)
      let other = pool.lazy.filter {
        $0.answer != card.answer && !stem.contains(Arabic.key($0.answer))
      }.prefix(3)
      var choices = Array(other.map { $0.answer })
      guard choices.count == 3 else { continue }
      let correct = (index * 3 + 1) % 4
      choices.insert(card.answer, at: correct)
      questions.append(
        Quiz(
          question: card.question, choices: choices, correct: correct,
          explanation: card.question.replacingOccurrences(of: "____", with: card.answer),
          ref: card.ref))
    }
    return Lesson(
      title: title, sources: sources, notes: notes, cards: cards, questions: questions,
      glossary: glossary, skipped: reader.skipped, sampled: selected.count < sources.count)
  }

  static func search(_ query: String, in sources: [Source]) -> [Point] {
    let words = Arabic.words(query)
    guard !words.isEmpty else { return [] }
    var hits: [(Double, Point)] = []
    for (ref, source) in sources.enumerated() {
      if Task.isCancelled { return [] }
      for line in Arabic.sentences(source.text) {
        let tokens = Arabic.words(line)
        let overlap = tokens.intersection(words).count
        if overlap == 0 { continue }
        let score = Double(overlap) / sqrt(Double(tokens.count))
        hits.append((score, Point(text: line, ref: ref)))
      }
    }
    return hits.sorted { $0.0 > $1.0 }.prefix(3).map { $0.1 }
  }
}
