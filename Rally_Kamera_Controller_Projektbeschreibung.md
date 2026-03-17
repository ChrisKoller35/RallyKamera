# Rally PTZ Kamera Controller

## Das Problem

In unseren Klassenzimmern sind **Logitech Rally PTZ 4K Kameras** installiert. Diese Kameras aktivieren sich regelmässig von alleine und beginnen sich zu bewegen — sie fahren hoch, runter, schwenken hin und her — ohne dass jemand sie bedient.

Das stört den Unterricht und verunsichert Schüler und Lehrpersonen.

## Die bisherige Lösung (zu teuer)

Die ursprüngliche Idee war, in jedem Klassenzimmer einen **physischen Stromschalter** einzubauen, mit dem man die Kamera ein- und ausschalten kann. Das Problem: Die Umrüstung aller Zimmer wäre extrem kostenintensiv (Elektriker, Material, Arbeitszeit).

## Unsere Lösung: Ein Software-Tool

Statt teurer Hardware-Umrüstung entwickeln wir ein **kostenloses Programm für Windows**, das auf jedem Klassenzimmer-PC installiert werden kann.

### So funktioniert es

1. Die Kamera fängt an, sich von alleine zu bewegen
2. Die Lehrperson öffnet das Programm auf dem PC
3. Ein Klick auf **"STOPP"** — die Kamera hört sofort auf, sich zu bewegen
4. Optional: Mit **"Home"** fährt die Kamera zurück in die Ausgangsposition

### Technischer Hintergrund

Die Logitech Rally PTZ unterstützt das **UVC-Protokoll** (USB Video Class) über die USB-Verbindung. Das bedeutet, dass man der Kamera per Software standardisierte Steuerbefehle senden kann — zum Beispiel:

- **Pan stoppen** (horizontale Bewegung anhalten)
- **Tilt stoppen** (vertikale Bewegung anhalten)
- **Zoom stoppen**
- **Home-Position** anfahren

Das Programm nutzt genau diese Schnittstelle, um die Kamera direkt vom PC aus zu kontrollieren.

### Voraussetzungen

- **Betriebssystem:** Windows 10 oder 11
- **Kamera:** Logitech Rally PTZ 4K (per USB am PC angeschlossen)
- **Software:** Python 3.8 oder höher

### Vorteile gegenüber der Stromschalter-Lösung

| | Stromschalter | Software-Tool |
|---|---|---|
| **Kosten pro Zimmer** | Hoch (Elektriker + Material) | Kostenlos |
| **Installationszeit** | Stunden pro Raum | Minuten pro PC |
| **Bedienung** | Aufstehen, zum Schalter gehen | Direkt am PC, ein Klick |
| **Wartung** | Hardware-Verschleiss | Einfaches Software-Update |
| **Flexibilität** | Nur Ein/Aus | Stopp, Home, weitere Optionen |
