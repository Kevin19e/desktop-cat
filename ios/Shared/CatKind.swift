/// The five cats. The names match assets/cats/skins.json.
enum CatKind: String, CaseIterable, Identifiable, Codable {
    case tabby, orange, tuxedo, siamese, fluffy

    var id: String { rawValue }

    var name: String {
        switch self {
        case .tabby: "Grey Tabby"
        case .orange: "Orange Tabby"
        case .tuxedo: "Tuxedo"
        case .siamese: "Siamese"
        case .fluffy: "Fluffy Grey"
        }
    }

    var motto: String {
        switch self {
        case .tabby: "Curious explorer"
        case .orange: "Pure chaos"
        case .tuxedo: "Very dignified"
        case .siamese: "Never stops talking"
        case .fluffy: "Professional napper"
        }
    }
}
