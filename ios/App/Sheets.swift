import SwiftUI

struct SettingsView: View {
    @Binding var size: Double
    @Binding var sound: Bool
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section("Size") {
                    Picker("Size", selection: $size) {
                        Text("Small").tag(0.85)
                        Text("Normal").tag(1.1)
                        Text("Large").tag(1.45)
                    }
                    .pickerStyle(.segmented)
                }
                Section {
                    Toggle(isOn: $sound) { Row("Sounds", "Always quiet when your iPhone is on silent") }
                } footer: {
                    Text("The cat collects nothing about you and never uses the internet.")
                }
            }
            .tint(.accent)
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button("Done") { dismiss() } }
        }
        .fontDesign(.rounded)
        .presentationDetents([.medium, .large])
    }
}

/// How to put the cat in the places only the owner of the iPhone can put it.
struct PlacesView: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                guide("On top of other apps", "pip.enter", [
                    "Tap Float on top, then open any other app.",
                    "Drag the little window where you like. Pinch it to change the size.",
                    "Tap it and press pause: your cat naps. Press play and it walks on. The cross closes it.",
                ])
                guide("Home Screen", "apps.iphone", [
                    "Hold an empty place on your Home Screen.",
                    "Tap Edit, then Add Widget, and search for Desktop Cat.",
                    "Tap the cat to pet it. To pick another cat, hold it and tap Edit Widget.",
                ])
                guide("Lock Screen", "lock.iphone", [
                    "Hold your Lock Screen and tap Customize.",
                    "Tap the space under the clock and choose Desktop Cat.",
                ])
                guide("Stickers in Messages", "face.smiling", [
                    "Open a chat, tap +, then Stickers.",
                    "Choose Desktop Cat. Tap a sticker to send it, or drag it onto a message.",
                ])
            }
            .navigationTitle("Places for your cat")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button("Done") { dismiss() } }
        }
        .fontDesign(.rounded)
    }

    private func guide(_ title: String, _ symbol: String, _ steps: [String]) -> some View {
        Section {
            ForEach(Array(steps.enumerated()), id: \.offset) { i, step in
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text("\(i + 1)").bold().foregroundStyle(Color(hex: 0xC4B2FF))
                    Text(step)
                }
            }
        } header: {
            Label(title, systemImage: symbol).font(.headline).foregroundStyle(.white).textCase(nil)
        }
    }
}
