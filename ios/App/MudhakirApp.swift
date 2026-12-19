import SwiftUI
import UniformTypeIdentifiers

@main struct MudhakirApp: App {
  @StateObject private var store = Workspace()
  var body: some Scene {
    WindowGroup {
      Home()
        .environmentObject(store)
        .environment(\.layoutDirection, .rightToLeft)
        .environment(\.locale, Locale(identifier: "ar"))
        .tint(.iris)
    }
  }
}

extension Color {
  static let iris = Color(red: 0.37, green: 0.30, blue: 0.86)
  static let paper = Color(uiColor: .secondarySystemGroupedBackground)
  static let canvas = Color(uiColor: .systemGroupedBackground)
}
extension Source: Identifiable { var id: Int { section } }

struct Home: View {
  @EnvironmentObject var store: Workspace
  var body: some View {
    TabView(selection: $store.tab) {
      Review().tabItem { Label("المراجعة", systemImage: "book.fill") }.tag(0)
      Practice().tabItem { Label("البطاقات", systemImage: "rectangle.stack.fill") }.tag(1)
      TestView().tabItem { Label("الاختبار", systemImage: "checkmark.square.fill") }.tag(2)
      AskView().tabItem { Label("اسأل", systemImage: "text.bubble.fill") }.tag(3)
      SettingsView().tabItem { Label("المكتبة", systemImage: "books.vertical.fill") }.tag(4)
    }
    .id(store.lesson.id)
    .sheet(isPresented: $store.importing) { ImportView() }
    .sheet(item: $store.source) { source in
      NavigationStack {
        ScrollView {
          VStack(alignment: .leading, spacing: 14) {
            if !source.heading.isEmpty { Text(source.heading).font(.title3.bold()) }
            Text(source.text).lineSpacing(8).textSelection(.enabled)
          }.frame(maxWidth: .infinity, alignment: .leading).padding(22)
        }
        .navigationTitle(source.label).navigationBarTitleDisplayMode(.inline)
        .toolbar { Button("تم") { store.source = nil } }
      }.presentationDetents([.medium, .large])
    }
    .alert(
      "مُذاكِر",
      isPresented: Binding(
        get: { store.message != nil && !store.importing }, set: { if !$0 { store.message = nil } })
    ) {
      Button("حسنًا") { store.message = nil }
    } message: {
      Text(store.message ?? "")
    }
    .overlay {
      if store.cloudBusy {
        ZStack {
          Color.black.opacity(0.3).ignoresSafeArea()
          VStack(spacing: 18) {
            ProgressView("جارٍ إعداد المراجعة عبر Groq…")
            Button("إلغاء", role: .cancel) { store.cancel() }
          }.padding(30).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 24))
        }
      }
    }
  }
}

struct Reference: View {
  @EnvironmentObject var store: Workspace
  let index: Int
  var body: some View {
    if store.lesson.sources.indices.contains(index) {
      let source = store.lesson.sources[index]
      Button {
        store.source = source
      } label: {
        Label(source.label, systemImage: "doc.text.magnifyingglass")
          .font(.caption.weight(.medium)).padding(.horizontal, 10).padding(.vertical, 6)
          .background(Color.iris.opacity(0.09), in: Capsule())
      }.buttonStyle(.borderless).foregroundStyle(Color.iris)
    }
  }
}

struct Hero: View {
  let lesson: Lesson
  var body: some View {
    VStack(alignment: .leading, spacing: 10) {
      Label(
        lesson.cloud ? "توليد Groq" : "دراسة محلية",
        systemImage: lesson.cloud ? "sparkles" : "lock.shield.fill"
      )
      .font(.caption.bold()).padding(.horizontal, 10).padding(.vertical, 6).background(
        .white.opacity(0.16), in: Capsule())
      Text(lesson.title).font(.title.bold()).lineLimit(2)
      Text(
        "\(lesson.sources.count) مقطع  ·  \(lesson.cards.count) بطاقة  ·  \(lesson.questions.count) سؤال"
      ).font(.subheadline)
    }.frame(maxWidth: .infinity, alignment: .leading).padding(22)
      .foregroundStyle(.white)
      .background {
        ZStack {
          LinearGradient(
            colors: [Color(red: 0.25, green: 0.18, blue: 0.60), .iris], startPoint: .topLeading,
            endPoint: .bottomTrailing)
          GeometryReader { proxy in
            let w = proxy.size.width
            let h = proxy.size.height
            Circle().fill(Color(red: 1, green: 0.85, blue: 0.52)).frame(width: 42, height: 42)
              .position(x: w * 0.76, y: h * 0.34)
            ForEach(0..<3, id: \.self) { i in
              Path { path in
                let bottom = h * CGFloat(i) * 0.12
                path.move(to: CGPoint(x: w * 0.29, y: h))
                path.addLine(to: CGPoint(x: w * 0.68, y: h * 0.36 + bottom))
                path.addLine(to: CGPoint(x: w * 0.81, y: h * 0.57 + bottom))
                path.addLine(to: CGPoint(x: w, y: h * 0.19 + bottom))
                path.addLine(to: CGPoint(x: w, y: h))
                path.closeSubpath()
              }.fill(
                [Color.white.opacity(0.19), Color.indigo.opacity(0.45), Color.black.opacity(0.18)][
                  i])
            }
          }.flipsForRightToLeftLayoutDirection(true)
        }
      }.clipShape(RoundedRectangle(cornerRadius: 24))
  }
}

struct Review: View {
  @EnvironmentObject var store: Workspace
  @State private var filter = ""
  @State private var onlySaved = false
  var body: some View {
    NavigationStack {
      ScrollView {
        LazyVStack(alignment: .leading, spacing: 14) {
          Hero(lesson: store.lesson)
          HStack {
            Button {
              store.importing = true
            } label: {
              Label("إضافة مادة", systemImage: "plus.circle.fill").frame(maxWidth: .infinity)
            }.buttonStyle(.borderedProminent)
            Button {
              store.save()
            } label: {
              Label("حفظ الدرس", systemImage: "tray.and.arrow.down").frame(maxWidth: .infinity)
            }.buttonStyle(.bordered)
          }.font(.subheadline.bold()).controlSize(.large)
          if store.lesson.skipped > 0 {
            Text("صفحات بلا نص تم تجاوزها · \(store.lesson.skipped)").font(.footnote)
              .foregroundStyle(.secondary)
          }
          if store.lesson.sampled {
            Text("ملخّص انتقائي. راجع المقاطع الأصلية للتفاصيل.").font(.footnote).foregroundStyle(
              .secondary)
          }
          HStack {
            Text("النقاط الرئيسية").font(.title3.bold())
            Spacer()
            Button {
              onlySaved.toggle()
            } label: {
              Label(
                "المحفوظة \(store.bookmarks.count)",
                systemImage: onlySaved ? "bookmark.fill" : "bookmark"
              )
              .font(.caption.bold())
            }
          }
          HStack {
            Image(systemName: "magnifyingglass")
            TextField("بحث في الملخّص", text: $filter)
            if !filter.isEmpty {
              Button {
                filter = ""
              } label: {
                Image(systemName: "xmark.circle.fill")
              }
            }
          }.padding(12).background(Color.paper, in: RoundedRectangle(cornerRadius: 14))
            .foregroundStyle(.secondary)
          let ids = store.lesson.notes.indices.filter { index in
            (!onlySaved || store.bookmarks.contains(index))
              && (filter.isEmpty
                || Arabic.key(store.lesson.notes[index].text).contains(Arabic.key(filter)))
          }
          if ids.isEmpty { Text("لا توجد نقاط مطابقة.").foregroundStyle(.secondary) }
          ForEach(ids, id: \.self) { i in
            let point = store.lesson.notes[i]
            VStack(alignment: .leading, spacing: 12) {
              HStack(alignment: .top, spacing: 12) {
                Text("\(i+1)").font(.subheadline.bold()).foregroundStyle(Color.iris)
                  .frame(width: 29, height: 29).background(
                    Color.iris.opacity(0.11), in: RoundedRectangle(cornerRadius: 9))
                Text(point.text).lineSpacing(5).frame(maxWidth: .infinity, alignment: .leading)
                  .textSelection(.enabled)
              }
              HStack {
                Reference(index: point.ref)
                Spacer()
                Button {
                  if !store.bookmarks.insert(i).inserted { store.bookmarks.remove(i) }
                } label: {
                  Image(systemName: store.bookmarks.contains(i) ? "bookmark.fill" : "bookmark")
                    .frame(width: 38, height: 32)
                }.accessibilityLabel("حفظ نقطة")
              }
            }.padding(16).background(Color.paper, in: RoundedRectangle(cornerRadius: 18))
          }
        }.padding(16)
      }.background(Color.canvas)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
          ToolbarItem(placement: .topBarLeading) {
            HStack {
              Image(systemName: "book.fill").foregroundStyle(Color.iris)
              Text("مُذاكِر").font(.title2.bold())
              Text("BETA").font(.caption2.bold()).padding(.horizontal, 7).padding(.vertical, 4)
                .foregroundStyle(Color.iris).background(Color.iris.opacity(0.11), in: Capsule())
            }
          }
          ToolbarItem(placement: .topBarTrailing) {
            ShareLink(item: store.lesson.markdown(only: onlySaved ? store.bookmarks : nil)) {
              Image(systemName: "square.and.arrow.up")
            }.accessibilityLabel("مشاركة الملخّص")
          }
        }
    }
  }
}

struct ImportView: View {
  @EnvironmentObject var store: Workspace
  @State private var file: URL?
  @State private var text = ""
  @State private var title = ""
  @State private var pages = ""
  @State private var budget = 12
  @State private var count = 8
  @State private var picking = false
  var body: some View {
    NavigationStack {
      Form {
        Section("المادة الدراسية") {
          TextField("عنوان الدرس (اختياري)", text: $title)
          Button {
            picking = true
          } label: {
            Label(file?.lastPathComponent ?? "اختيار PDF أو TXT أو MD", systemImage: "folder")
          }
          if let file {
            if file.pathExtension.lowercased() == "pdf" {
              TextField("الصفحات مثل 1-20,35", text: $pages)
              Text("اترك النطاق فارغًا لقراءة الملف كاملًا. حتى 3000 صفحة و200 ميبيبايت للملف النصّي.")
                .font(.footnote)
            }
            Button("إزالة الملف", role: .destructive) { self.file = nil }
          } else {
            TextField("أو الصق نصّ المحاضرة هنا…", text: $text, axis: .vertical).lineLimit(5...12)
          }
        }
        Section("خيارات المراجعة") {
          Picker("التغطية", selection: $budget) {
            Text("قصير · 4").tag(4)
            Text("متوسط · 12").tag(12)
            Text("مفصّل · 60").tag(60)
            Text("كل المقاطع").tag(0)
          }
          Stepper("البطاقات والأسئلة · \(count)", value: $count, in: 1...30)
          Text("تُعالج المادة على جهازك. عدد التمارين يعتمد على كمية النص والتعريفات.").font(
            .footnote)
        }
        Button("إعداد المراجعة") {
          store.load(
            file: file, text: text, title: title, pages: pages, budget: budget, count: count)
        }.disabled(file == nil && text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
      }.disabled(store.busy)
        .overlay {
          if store.busy {
            VStack(spacing: 20) {
              if store.progress > 0 { ProgressView(value: store.progress) } else { ProgressView() }
              Text("جارٍ إعداد الدرس…")
              Button("إلغاء") { store.cancel() }
            }.frame(width: 200).padding().background(
              .regularMaterial, in: RoundedRectangle(cornerRadius: 18))
          }
        }
        .fileImporter(
          isPresented: $picking,
          allowedContentTypes: [.pdf, .plainText, UTType(filenameExtension: "md") ?? .text]
        ) { result in
          if case .success(let url) = result {
            file = url
            pages = ""
          }
        }
        .interactiveDismissDisabled(store.busy)
        .navigationTitle("مادة جديدة").navigationBarTitleDisplayMode(.inline)
        .toolbar { Button("إغلاق") { store.importing = false }.disabled(store.busy) }
        .alert(
          "مُذاكِر",
          isPresented: Binding(
            get: { store.message != nil }, set: { if !$0 { store.message = nil } })
        ) {
          Button("حسنًا") { store.message = nil }
        } message: {
          Text(store.message ?? "")
        }
    }
  }
}
