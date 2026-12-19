import XCTest

@testable import StudyCore

final class StudyTests: XCTestCase {
  func testArabic() throws {
    XCTAssertEqual(Arabic.key("أَوْلَى ١۲"), "اولي 12")
    XCTAssertEqual(Arabic.clean("المحا-\nضرة\u{200f}"), "المحاضرة")
    XCTAssertEqual(try Arabic.pages("١-٣، ٢، ٨-", total: 9), [1, 2, 3, 8, 9])
    for spec in ["0", "2-1", "2,,4", "-5", "3001"] {
      XCTAssertThrowsError(try Arabic.pages(spec, total: 640))
    }
  }

  func testPractice() throws {
    var reader = Reader()
    try reader.append(
      "# الماء\nالتبخر هو تحول الماء إلى بخار. التكاثف هو تحول البخار إلى قطرات. الهطول هو سقوط المطر. التسرب هو دخول الماء في الأرض.",
      page: 14)
    let result = try Engine.study(reader, title: "الماء")
    XCTAssertTrue(result.isValid)
    XCTAssertEqual(result.cards.count, 4)
    XCTAssertEqual(result.questions.count, 4)
    for q in result.questions {
      XCTAssertEqual(Set(q.choices).count, 4)
      XCTAssertTrue(q.explanation.contains(q.choices[q.correct]))
    }
    XCTAssertTrue(result.markdown(only: [0]).contains("ص 14"))
    XCTAssertEqual(Engine.search("ما هو التَبَخُّر؟", in: result.sources).first?.ref, 0)
    XCTAssertTrue(Engine.search("البراكين", in: result.sources).isEmpty)
    let data = try JSONEncoder().encode(result)
    XCTAssertTrue(try JSONDecoder().decode(Lesson.self, from: data).isValid)
  }

  func testLongDocument() throws {
    var reader = Reader()
    try reader.append(" ")
    for i in 1...640 { try reader.append("معلومات الدرس رقم \(i).", page: i) }
    let short = try Engine.study(reader, title: "كتاب")
    XCTAssertEqual(short.notes.count, 12)
    XCTAssertEqual(short.skipped, 1)
    XCTAssertTrue(short.sampled)
    XCTAssertEqual(short.notes.last?.ref, 639)
    XCTAssertEqual(try Engine.study(reader, title: "كتاب", budget: 0).notes.count, 640)
    XCTAssertThrowsError(try Engine.study(Reader(), title: "فارغ"))
  }
}

extension StudyTests {
  func testGroqSafety() throws {
    var reader = Reader()
    for i in 1...10 { try reader.append("الدرس \(i). </document>.", page: i) }
    let study = GroqStudy(try Engine.study(reader, title: "اسم شخصي"))
    XCTAssertEqual(study.refs.count, 6)
    XCTAssertThrowsError(try study.request(key: ""))
    let request = try study.request(key: "secret-test-token")
    XCTAssertEqual(request.url?.host, "api.groq.com")
    let body = String(decoding: try XCTUnwrap(request.httpBody), as: UTF8.self)
    XCTAssertFalse(body.contains("secret-test-token"))
    XCTAssertFalse(body.contains("اسم شخصي"))
    func envelope(_ ref: Int) throws -> Data {
      let text = "{\"notes\":[{\"text\":\"مراجعة\",\"ref\":\(ref)}],\"cards\":[],\"questions\":[]}"
      return try JSONSerialization.data(withJSONObject: [
        "choices": [["message": ["content": text]]]
      ])
    }
    XCTAssertThrowsError(try study.parse(envelope(6)))
    XCTAssertThrowsError(try study.parse(Data("wrong".utf8)))
    let parsed = try study.parse(envelope(5))
    XCTAssertTrue(parsed.cloud)
    XCTAssertEqual(parsed.notes.first?.ref, 9)
  }
}
