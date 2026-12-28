# FetchFlow

**Free Windows download manager by Muhammad Taha.**

FetchFlow combines multiconnection HTTP downloads, a persistent queue, social media extraction and a local video logo editor in one desktop app.

## Install

Download **FetchFlow-Setup.exe** from the GitHub Releases page, run the installer and launch FetchFlow from the Start menu. Windows 10 or 11 x64 is required. Python, FFmpeg and paid services are not required. Unsigned builds may trigger Windows SmartScreen.

## Features

- Parallel HTTP(S), FTP and explicit FTPS transfers, pause and resume when the server supports stable byte ranges, per-download speed limits and concurrent jobs.
- Persistent queue, scheduled start, bulk URL import/export, categories, pause all, resume queue and transient-failure retries.
- Media quality selection, MP3 extraction, optional authorized browser sessions and local logo masking/interpolation.
- Browser integration for Chromium browsers through an optional extension with a local pairing code. The toolbar sends a detected media or page URL; context menus send links. Automatic browser takeover is opt-in: FetchFlow saves the job before the extension cancels the browser transfer. If handoff fails, the browser transfer resumes.
- Per-user Windows installer, Start menu shortcut and uninstaller.

## Use

1. Select New download and enter an HTTP(S) URL.
2. Choose Auto, Direct file or Media, destination and optional connection/speed settings.
3. Queue the job and use the controls to pause, resume, inspect or open the result.
4. In Downloads > Browser integration, copy the pairing code. Open chrome://extensions or edge://extensions, enable Developer mode and load the installed browser-extension folder. Open the extension's options and enter the code. Keep FetchFlow running.
5. Use Video logo editor on an authorized local file, select the rectangle and export a new MP4.

## Compatibility

Direct downloads depend on server support. Media extractors can change with site updates; sign-in and private posts may be unsupported. DRM is not supported. Watermark-free sources vary, and interpolation can leave artifacts. Telegram public posts are not universally supported. Browser takeover handles HTTP(S) downloads when the paired app is running. Browser-authenticated downloads may require a fresh authorized link. The Chrome/Edge/other Chromium browsers extension is unpacked and requires manual installation. FetchFlow is an independent application with its own interface.

## Browser extensions

The Releases page includes separate Chromium and Firefox ZIPs. Extract the ZIP before loading it. Chromium browsers (Chrome, Edge, Brave, Opera and Vivaldi) use the Chromium package through their extensions page and developer mode. Firefox uses the Firefox package through about:debugging > This Firefox > Load Temporary Add-on (select manifest.json). Temporary Firefox installation ends when the browser restarts. Pair the extension with FetchFlow from Downloads > Browser integration. Supported HTML video elements display a FetchFlow button. Browser support varies for protected sessions and streaming protocols.

## Protocols and independent queues

- Direct transfers support HTTP, HTTPS, FTP and explicit FTPS. Enter the username and password in the New download form for Basic, Digest or FTP authentication. Windows DPAPI protects saved credentials for the current Windows user. Prefer FTPS or HTTPS for credentials.
- Download queues have independent names, priorities, concurrent-job limits, per-job speed caps, weekday filters and start/stop windows. Overnight windows use the weekday on which they start. Use Downloads > Manage queues and Move selected to queue. The app must remain running for schedules.
- Drop HTTP(S) or FTP(S) links onto the window to open bulk import.

## Website grabber, synchronization and updates

- Downloads > Website grabber discovers matching file links within the starting website. It visits up to 25 pages and two levels deep, and lets you review URLs before downloading.
- Set Refresh interval in a direct-file download to check periodically. FetchFlow uses available server validators and replaces the old file only after a successful transfer. Keep the app running for scheduled work.
- FetchFlow checks GitHub Releases shortly after launch and on demand. A newer release can be downloaded and installed after confirmation. The installer is checked against the release SHA-256 digest and expected size.
- Optional browser takeover pauses an HTTP(S) browser download, sends it to the paired app, then cancels the browser transfer only after persistence is acknowledged. Failed handoffs resume in the browser. The extension can also send all common downloadable links from the current page.

## Build from source

Install Python 3.13, FFmpeg Essentials 8.1.2 (ffmpeg.exe and ffprobe.exe on PATH) and Inno Setup 6. Run:

    python -m pip install -r requirements.txt
    python -m unittest test_engine test_browser_bridge test_queue test_advanced test_capture
    python -m pip install pyftpdlib pyOpenSSL
    python -m unittest test_protocols
    node test_browser_extension.js
    python build.py
    iscc setup.iss

The resulting Windows installer is written to the configured output directory. Source and third-party license information are included. Use only media and files you are authorized to download or edit.

## License

MIT for FetchFlow source. See THIRD-PARTY.md for bundled libraries and tools.

## Capability matrix

| Capability | Status |
| --- | --- |
| HTTP(S) file transfers, segmented acceleration | Implemented and tested |
| Pause/resume, queue controls, per-job throttling | Implemented |
| Queue persistence, category filters, scheduling | Implemented |
| URL batch import/export, retry on transient failures | Implemented |
| Chrome/Edge/other Chromium browsers link sending and media detection | Implemented; manual extension setup |
| Automatic browser download takeover | Optional; paired Chrome/Edge/other Chromium browsers extension |
| Local watermark editing | Implemented and tested |
| Bounded website grabber, periodic direct-file synchronization, release update checks and verified installer download | Implemented |
| FTP/FTPS, HTTP Basic/Digest, multiple scheduled queues, dynamic range work allocation, drag-and-drop | Implemented |
| Firefox package and additional Chromium browsers | Available; Firefox runtime testing pending |
| Full native browser integration, unlimited offline mirroring, arbitrary protected-download authentication, automatic extractor patching, advanced antivirus integration and exact proprietary acceleration equivalence | Future work |



## Automatic browser startup

Install the latest Windows setup before loading the matching extension ZIP. The installer registers a local native messaging host for Chrome, Edge and Firefox. Right-click a link and select Download with FetchFlow; the browser can start the installed desktop app automatically. A manual pairing code remains available as a fallback for portable installations. Reload or remove and re-add older unpacked extensions after upgrading. For source builds, compile NativeHost.cs to FetchFlowHost.exe using the Windows .NET Framework C# compiler with System.Web.Extensions.dll before compiling setup.iss.
# Branding
The application icon, splash image, installer artwork and browser extension icons are stored in assets and each extension's icons folder. Run branding_assets.py with Pillow on Windows to regenerate the artwork. The application uses a branded Windows title-bar color where supported, and preserves native window controls.
