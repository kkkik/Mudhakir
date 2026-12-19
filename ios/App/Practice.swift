import SwiftUI

struct Practice: View {
  @EnvironmentObject var store: Workspace
  @State private var i = 0
  @State private var flipped = false
  var body: some View {
    let cards = store.lesson.cards
    NavigationStack {
      ScrollView {
        if cards.isEmpty {
          ContentUnavailableView(
            "لا توجد بطاقات", systemImage: "rectangle.stack",
            description: Text("جرّب نصًا أطول مع تعريفات واضحة."))
        } else if cards.indices.contains(i) {
          let card = cards[i]
          VStack(spacing: 20) {
            HStack {
              Text("\(i+1) من \(cards.count)")
              Spacer()
              Text("أتقنت \(store.learned.count)").foregroundStyle(.secondary)
            }
            ProgressView(value: Double(store.learned.count), total: Double(cards.count))
            Button {
              withAnimation(.easeOut(duration: 0.18)) { flipped.toggle() }
            } label: {
              VStack(spacing: 24) {
                Label(
                  flipped ? "الإجابة" : "السؤال",
                  systemImage: flipped ? "lightbulb.fill" : "questionmark.circle")
                Text(flipped ? card.answer : card.question).font(.title2.bold()).lineSpacing(8)
                  .multilineTextAlignment(.center)
                Label("اضغط لقلب البطاقة", systemImage: "arrow.triangle.2.circlepath").font(
                  .footnote)
              }.padding(22).frame(maxWidth: .infinity, minHeight: 260)
                .background(
                  flipped ? Color.teal.opacity(0.14) : Color.iris.opacity(0.10),
                  in: RoundedRectangle(cornerRadius: 26))
            }.buttonStyle(.plain)
            Reference(index: card.ref)
            HStack {
              Button("السابق") {
                i -= 1
                flipped = false
              }.disabled(i == 0)
              Spacer()
              Button(store.learned.contains(i) ? "✓ أتقنتها" : "تحديد الإتقان") {
                if !store.learned.insert(i).inserted { store.learned.remove(i) }
              }.buttonStyle(.borderedProminent)
              Spacer()
              Button("التالي") {
                i += 1
                flipped = false
              }.disabled(i + 1 >= cards.count)
            }
            if store.learned.count < cards.count {
              Button("انتقل لبطاقة لم تتقنها") {
                for n in 1...cards.count {
                  let next = (i + n) % cards.count
                  if !store.learned.contains(next) {
                    i = next
                    flipped = false
                    break
                  }
                }
              }
            }
          }.padding(20)
        }
      }.navigationTitle("بطاقات المراجعة")
        .toolbar { Button("حفظ التقدّم") { store.save() } }
    }
  }
}

struct TestView: View {
  @EnvironmentObject var store: Workspace
  @State private var retry: [Quiz]?
  @State private var answers: [Int] = []
  @State private var current = 0

  var body: some View {
    let all = retry ?? store.lesson.questions
    NavigationStack {
      ScrollView {
        VStack(alignment: .leading, spacing: 18) {
          if all.isEmpty {
            ContentUnavailableView(
              "لا توجد أسئلة كافية", systemImage: "checklist",
              description: Text("تحتاج المراجعة إلى أربعة خيارات مختلفة على الأقل."))
          } else if current >= all.count {
            let wrong = all.indices.filter {
              answers.indices.contains($0) && answers[$0] != all[$0].correct
            }
            Image(systemName: wrong.isEmpty ? "checkmark.seal.fill" : "chart.bar.fill").font(
              .largeTitle
            ).foregroundStyle(Color.iris)
            Text("نتيجتك \(all.count-wrong.count) من \(all.count)").font(.title.bold())
            if !wrong.isEmpty {
              Button("تدرّب على الأخطاء فقط") {
                retry = wrong.map { all[$0] }
                answers = []
                current = 0
              }.buttonStyle(.borderedProminent)
            }
            Button("إعادة الاختبار كاملًا") {
              retry = nil
              answers = []
              current = 0
            }
          } else {
            let q = all[current]
            let answered = answers.indices.contains(current)
            Text("السؤال \(current+1) من \(all.count)").foregroundStyle(.secondary)
            ProgressView(value: Double(answers.count), total: Double(all.count))
            Text(q.question).font(.title3.bold()).lineSpacing(6)
            ForEach(q.choices.indices, id: \.self) { i in
              let good = answered && i == q.correct
              let bad = answered && answers[current] == i && !good
              Button {
                if !answered { answers.append(i) }
              } label: {
                HStack {
                  Image(
                    systemName: good
                      ? "checkmark.circle.fill" : bad ? "xmark.circle.fill" : "circle"
                  )
                  .foregroundStyle(good ? Color.green : bad ? Color.red : Color.secondary)
                  Text(q.choices[i]).multilineTextAlignment(.leading)
                  Spacer()
                }.padding().background(
                  (good ? Color.green : bad ? Color.red : Color.secondary).opacity(0.1),
                  in: RoundedRectangle(cornerRadius: 14))
              }.buttonStyle(.plain).disabled(answered)
            }
            if answered {
              Text(
                answers[current] == q.correct ? "إجابة صحيحة" : "الصحيح هو \(q.choices[q.correct])"
              ).bold()
              Text(q.explanation).lineSpacing(5)
              Reference(index: q.ref)
              Button(current + 1 == all.count ? "اعرض النتيجة" : "السؤال التالي") { current += 1 }
                .buttonStyle(.borderedProminent)
            }
          }
        }.padding(20)
      }.navigationTitle(retry == nil ? "اختبر معلوماتك" : "مراجعة الأخطاء")
    }
  }
}

struct AskView: View {
  @EnvironmentObject var store: Workspace
  @State private var query = ""
  @State private var hits: [Point] = []
  @State private var searched = false
  @State private var working = false
  @State private var searchTask: Task<Void, Never>?
  private func search() {
    let input = query
    let refs = store.lesson.sources
    working = true
    searched = false
    searchTask = Task {
      let job = Task.detached(priority: .userInitiated) { Engine.search(input, in: refs) }
      let result = await withTaskCancellationHandler(
        operation: { await job.value }, onCancel: { job.cancel() })
      if !Task.isCancelled {
        hits = result
        searched = true
        working = false
      }
    }
  }
  var body: some View {
    NavigationStack {
      List {
        Section {
          TextField("مثلاً، ما هو التبخّر؟", text: $query, axis: .vertical).lineLimit(2...5)
            .onChange(of: query) { _, _ in
              searchTask?.cancel()
              working = false
              searched = false
              hits = []
            }
          Button("ابحث في الدرس") { search() }.disabled(
            query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || working)
          if working { ProgressView() }
        } header: {
          Text(store.lesson.title)
        } footer: {
          Text("بحث محلي يعرض المقتطفات المطابقة من الدرس الحالي.")
        }
        if searched {
          Section("من النص الأصلي") {
            if hits.isEmpty { Text("لم أجد دليلًا كافيًا. جرّب صياغة أقرب للنص.") }
            ForEach(hits.indices, id: \.self) { i in
              VStack(alignment: .leading, spacing: 12) {
                Text(hits[i].text).lineSpacing(6)
                Reference(index: hits[i].ref)
              }
            }
          }
        }
        if !store.lesson.glossary.isEmpty {
          Section("مصطلحات الدرس") {
            ForEach(store.lesson.glossary.indices, id: \.self) { i in
              let term = store.lesson.glossary[i]
              DisclosureGroup(term.question) {
                Text(term.answer)
                Reference(index: term.ref)
              }
            }
          }
        }
      }.navigationTitle("اسأل درسك")
    }
  }
}

struct SettingsView: View {
  @EnvironmentObject var store: Workspace
  @State private var hasKey = Vault.key() != nil
  @State private var key = ""
  @State private var confirm = false
  @State private var deleting: Entry?
  var body: some View {
    NavigationStack {
      List {
        Section {
          Button {
            store.importing = true
          } label: {
            Label("إضافة مادة", systemImage: "plus.circle.fill")
          }
          Button {
            store.save()
          } label: {
            Label("حفظ الدرس والتقدّم", systemImage: "tray.and.arrow.down")
          }
          ForEach(store.entries) { entry in
            Button(entry.title) { store.open(entry.id) }
              .swipeActions { Button("حذف", role: .destructive) { deleting = entry } }
          }
        } header: {
          Text("دروسي")
        } footer: {
          Text("اضغط على الحفظ قبل تبديل الدرس. تبقى النسخ المحفوظة على جهازك. اسحب لحذف نسخة.")
        }
        Section {
          if hasKey {
            Label("المفتاح محفوظ على الجهاز", systemImage: "lock.shield.fill").foregroundStyle(
              .secondary)
            Button("إنشاء مراجعة عبر Groq") { confirm = true }.disabled(
              store.lesson.sources.isEmpty)
            Button("حذف المفتاح", role: .destructive) {
              do {
                try Vault.clear()
                hasKey = false
              } catch { store.message = StudyError.key.localizedDescription }
            }
          } else {
            SecureField("مفتاح Groq API", text: $key).autocorrectionDisabled()
              .textInputAutocapitalization(.never)
            Button("حفظ في Keychain") {
              do {
                try Vault.save(key.trimmingCharacters(in: .whitespacesAndNewlines))
                key = ""
                hasKey = true
              } catch { store.message = StudyError.key.localizedDescription }
            }.disabled(key.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
          }
        } header: {
          Text("Groq AI · اختياري")
        } footer: {
          Text(
            "يعمل التطبيق محليًا حتى تطلب التوليد. نرسل مقتطفات نصية محدودة عند الموافقة فقط. راجع النتائج مع مصادرها."
          )
        }
        Section("حول التطبيق") {
          Text("Mudhakir Beta · 0.3.0")
          Text("صُمّم للمراجعة بالعربية. لا يجمع بيانات استخدام.")
        }
      }.navigationTitle("مكتبتي")
        .alert("إرسال مقتطفات إلى Groq؟", isPresented: $confirm) {
          Button("أوافق لهذه المرّة") { store.cloud() }
          Button("إلغاء", role: .cancel) {}
        } message: {
          Text(
            "ستغادر الجهاز حتى ستة مقاطع من الدرس، بحد 1600 حرف لكل مقطع. قد تُحتسب تكلفة. ستستبدل النتيجة المراجعة الحالية وتعيد ضبط تقدّمها. احفظ نسختك أولًا."
          )
        }
        .alert(
          "حذف النسخة المحفوظة؟",
          isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
          presenting: deleting
        ) { item in
          Button("حذف", role: .destructive) { store.remove(item.id) }
          Button("إلغاء", role: .cancel) {}
        }
        .onDisappear { key = "" }
    }
  }
}
