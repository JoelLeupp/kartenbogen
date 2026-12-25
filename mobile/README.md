# Kartenbogen für Android

Die Handy-Version von Kartenbogen. Die Oberfläche ist eine Web-App in `src/`, die Android-App in `android/` zeigt sie an und kümmert sich um Dateien, Teilen und Drucken. Sie hat keine Berechtigung für das Internet.

## Entwickeln

Nötig ist Node.js 22.

```bash
npm install
npm run dev     # im Browser öffnen, am besten mit schmalem Fenster
npm test
```

Im Browser liegen die Karten im Speicher der Seite. Drucken und Sichern gibt es nur in der Android-App.

## App-Datei bauen

Nötig sind zusätzlich Java 17 und das Android SDK.

```bash
npm run build
cd android && ./gradlew assembleDebug
```

## Neue Version veröffentlichen

1. `version` in `package.json` erhöhen.
2. Einen Tag wie `android-v0.1.0` hochladen. GitHub prüft die App auf einem simulierten Handy und legt einen Entwurf mit `unsigned.apk` und Bildern des Probelaufs (`pictures.zip`) an.
3. Die Datei mit `apksigner` signieren, immer mit demselben Schlüssel. Er gehört nicht ins Repository.
4. Im Entwurf beide Dateien durch die signierte Datei `Kartenbogen-<Version>-Android.apk` ersetzen und veröffentlichen.
