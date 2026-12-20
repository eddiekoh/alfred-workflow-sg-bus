import AppKit
import CoreLocation
import Foundation

final class LocationDelegate: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private let output: URL
    private var finished = false

    init(output: URL) {
        self.output = output
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
    }

    func start() {
        DispatchQueue.main.asyncAfter(deadline: .now() + 90) { [weak self] in
            self?.finish(["error": "Location request timed out. Check Location Services or enter a stop code."])
        }
        handleAuthorization()
    }

    private func handleAuthorization() {
        guard !finished else { return }
        switch manager.authorizationStatus {
        case .notDetermined:
            NSApp.activate(ignoringOtherApps: true)
            manager.requestWhenInUseAuthorization()
        case .authorized, .authorizedAlways:
            manager.requestLocation()
        case .denied, .restricted:
            finish(["error": "Location access denied. Allow Location Helper in System Settings, or enter a stop code."])
        @unknown default:
            finish(["error": "Location access is unavailable. Enter a stop code instead."])
        }
    }

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        if manager.authorizationStatus != .notDetermined { handleAuthorization() }
    }

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let location = locations.last, location.horizontalAccuracy >= 0 else { return }
        finish(["latitude": location.coordinate.latitude, "longitude": location.coordinate.longitude])
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        finish(["error": "Could not get your location. Check Location Services or enter a stop code."])
    }

    private func finish(_ result: [String: Any]) {
        guard !finished else { return }
        finished = true
        manager.stopUpdatingLocation()
        if let data = try? JSONSerialization.data(withJSONObject: result) {
            try? data.write(to: output, options: .atomic)
        }
        NSApp.terminate(nil)
    }
}

guard CommandLine.arguments.count == 2 else { exit(2) }
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let delegate = LocationDelegate(output: URL(fileURLWithPath: CommandLine.arguments[1]))
DispatchQueue.main.async { delegate.start() }
app.run()
