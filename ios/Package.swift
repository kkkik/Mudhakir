// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Mudhakir",
    platforms: [.iOS(.v17), .macOS(.v14)],
    targets: [
        .target(name: "StudyCore"),
        .testTarget(name: "StudyCoreTests", dependencies: ["StudyCore"])
    ]
)
