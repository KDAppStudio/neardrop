# ImageTransfer

Transfer photos and videos from your phone to your laptop over WiFi — no cables, no cloud.

## Apps

| App | Platform | Location |
|-----|----------|----------|
| Mobile App | Android | [mobile/](mobile/) |
| Desktop App | Windows | [desktop/](desktop/) |

## How It Works

1. Run the desktop app on your laptop — it starts a local WiFi server and shows a QR code
2. Open the mobile app on your phone — scan the QR code or enter the IP manually
3. Select photos/videos and tap Send

## Project Structure

```
ImageTransfer/
├── mobile/       # Android app (React Native / Expo)
├── desktop/      # Windows app (PyQt6 + Python server)
├── shared/       # Common branding assets (icons, screenshots)
├── docs/         # Store listing content
└── .github/      # CI/CD workflows
```

## Development

### Mobile (Android)
```bash
cd mobile
npm install
npx expo start
```

### Desktop (Windows)
```bash
cd desktop
pip install -r requirements.txt
python main.py
```

## Versioning

Both apps follow the same version number (e.g., v1.0.0) so releases stay in sync.

## Roadmap

### v1
- Phone to laptop transfer
- Images and videos
- QR code connection
- Manual IP fallback

### v2
- Any file type
- Laptop to phone transfer
- Auto-start on Windows boot
- Microsoft Store release
