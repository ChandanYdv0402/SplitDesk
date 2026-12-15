# Shipping SplitDesk

## Build a release

```powershell
cd <this folder>
.\build-release.ps1                      # unsigned (for testing)
.\build-release.ps1 -CertThumbprint <..> # signed with a certificate in your Windows certificate store
.\build-release.ps1 -PfxPath cert.pfx -PfxPassword <..>
.\build-release.ps1 -SignCommand '<cloud signing command using {file}>'
```

The script compiles the app with the C# compiler built into Windows, runs the self-test (about 50
checks; test windows flash for ~15 s), signs the files when a certificate is given, and writes:

| File | What it is |
|---|---|
| `dist\SplitDesk-<version>-Setup.exe` | Installer: per-user, no admin rights, Start Menu shortcut, Settings > Apps entry with uninstaller, optional autostart and touchpad swipes. Updates close the running copy cleanly first. |
| `dist\SplitDesk-<version>-portable.zip` | `SplitDesk.exe` + README + LICENSE, no installer. |
| `dist\SHA256SUMS.txt` | Checksums to publish next to the downloads. |

Installer command line: `/S` silent install; `"Uninstall SplitDesk.exe" /uninstall [/S] [/purge]`
(`/purge` also deletes the user's settings). Silent-install errors go to `%TEMP%\SplitDesk-setup-error.txt`.

## Before every release

1. Bump `version.txt` (for example `1.0.1`). The app, installer, Apps entry and file names follow it.
2. Check `product.txt` (name, publisher, description, website shown in Settings > Apps and About).
3. `LICENSE.txt` is the MIT licence; it is bundled with the installer and the portable zip.
4. Run `.\build-release.ps1` with your signing option, then test the installer on a clean PC or VM:
   install, swipe/shortcuts, update over the previous version, uninstall.

## Code signing (needed for real users)

Unsigned, SplitDesk is **blocked outright on PCs with Smart App Control on** (it was blocked on the
development PC) and gets a **"Windows protected your PC" SmartScreen warning** everywhere else.

- Smart App Control accepts apps signed with a certificate from a CA in the Microsoft Root
  Certificate Program - a normal **OV code-signing certificate** works (Sectigo, DigiCert,
  SSL.com, Certum, ...). Since 2023 these come on a hardware token or a cloud signing service.
  Microsoft guide: https://learn.microsoft.com/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control
- **Azure Artifact Signing** (formerly Trusted Signing), $9.99/month, is the cheapest route, but
  individual developers must be in the USA or Canada; organisations are accepted in more regions.
  Use it through `-SignCommand`.
- **EV certificates no longer give instant SmartScreen reputation** (changed in 2024). With any
  certificate the warning fades as the signed app gets downloads; keep signing with the same identity.
- Install the Windows SDK "Signing Tools for Desktop Apps" to get `signtool.exe`.
- Always timestamp (the script does: `-TimestampUrl`, default DigiCert) so signatures stay valid
  after the certificate expires.

Another route is the **Microsoft Store**, which signs packages for you, but that needs an MSIX
package and SplitDesk's touchpad-gesture and autostart registry writes would need rework for the
MSIX sandbox.

## Development

- `build.bat` - quick build of `SplitDesk.exe` only.
- `SplitDesk.exe --selftest <log>` - automated tests (uses only its own test windows).
- `SplitDesk.exe --exit` - ask a running SplitDesk to quit cleanly.
- `SplitDesk.exe --restore` - show windows left hidden by a crashed session.

## Source files

| File | Contents |
|---|---|
| `SplitDesk.cs` | Settings, desktop/window management, tray app, hotkeys, self-test, entry point |
| `SplitDesk.Visuals.cs` | Screen capture, slide animation, remembered desktop pictures |
| `SplitDesk.Overview.cs` | Overview of every display (wallpaper, background, live previews, drag & drop) |
| `SplitDesk.Gestures.cs` | Touchpad swipe setup / restore (shared with the installer) |
| `Setup.cs` | Installer and uninstaller |
| `VersionInfo.cs` | Generated from `version.txt` / `product.txt` by the release script |
| `app.manifest`, `SplitDesk.ico` | Windows manifest (Win10/11, DPI aware, no elevation) and icon |
