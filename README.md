# FetchFlow

**Free Windows download manager by Muhammad Taha.**

FetchFlow combines multiconnection HTTP downloads, a persistent queue, social media extraction and a local video logo editor in one desktop app.

## Install

Download **FetchFlow-Setup.exe** from the GitHub Releases page, run the installer and launch FetchFlow from the Start menu. Windows 10 or 11 x64 is required. Python, FFmpeg and paid services are not required. Unsigned builds may trigger Windows SmartScreen.

## Features

- Parallel HTTP(S) transfers, pause and resume when the server supports stable byte ranges, per-download speed limits and concurrent jobs.
- Persistent queue, scheduled start, bulk URL import/export, categories, pause all, resume queue and transient-failure retries.
- Media quality selection, MP3 extraction, optional authorized browser sessions and local logo masking/interpolation.
- Browser integration for Chromium browsers through an optional extension with a local pairing code. The toolbar sends a detected media or page URL; context menus send links. Automatic forwarding is opt-in and leaves the browser's own download running.
- Per-user Windows installer, Start menu shortcut and uninstaller.

## Use

1. Select New download and enter an HTTP(S) URL.
2. Choose Auto, Direct file or Media, destination and optional connection/speed settings.
3. Queue the job and use the controls to pause, resume, inspect or open the result.
4. In Downloads > Browser integration, copy the pairing code. Open chrome://extensions or edge://extensions, enable Developer mode and load the installed browser-extension folder. Open the extension's options and enter the code. Keep FetchFlow running.
5. Use Video logo editor on an authorized local file, select the rectangle and export a new MP4.

## Compatibility

Direct downloads depend on server support. Media extractors can change with site updates; sign-in and private posts may be unsupported. DRM is not supported. Watermark-free sources vary, and interpolation can leave artifacts. Telegram public posts are not universally supported. Browser integration does not intercept every browser protocol or automatically replace the browser's transfer. The browser extension is unpacked and requires manual installation. FetchFlow is an independent application with its own interface.

## Build from source

Install Python 3.13, FFmpeg (ffmpeg.exe and ffprobe.exe on PATH) and Inno Setup 6. Run:

    python -m pip install -r requirements.txt
    python test_engine.py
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
| Chrome/Edge link sending and media detection | Implemented; manual extension setup |
| Automatic browser download forwarding | Optional; browser transfer continues |
| Local watermark editing | Implemented and tested |
| Native HTTP authentication for arbitrary protected downloads, FTP, automatic browser takeover, site-wide crawler, automatic application/extractor updates, proprietary protocol handling | Future work |

