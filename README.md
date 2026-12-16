# iCableMirror

English | [Polski](README.pl.md)

Your iPhone screen in a Windows window, controlled with your mouse and keyboard. Like scrcpy, but for iOS.
No jailbreak, no Mac, and nothing to install on the phone.

## Requirements

### iPhone

- **iOS 27 or later.** Older versions do not send the picture, and there is no way around it.
- **Developer Mode turned on:** Settings > Privacy & Security > Developer Mode. The phone restarts. There is no
  picture without it. iOS often hides this option: connect the phone and run the program, and it reveals the switch.
  Developer Mode lowers the phone's security, so turn it off when you are not using the program.
- **Trust This Computer** confirmed the first time you connect.
- The phone unlocked while connecting, with Camera and Voice Memos closed.

### PC

- Windows 10 or 11, 64-bit.
- **Apple Devices** from the Microsoft Store (or iTunes). It provides the USB driver.
- A USB cable that carries data, not only power.
- **Internet access on first use** and after each phone restart: the program downloads a developer disk image and has
  it signed by Apple's server.

You do not need administrator rights, an Apple developer account or the HEVC extension from the store.

## Getting started

1. Download the zip from [Releases](../../releases) and extract the whole folder.
2. Connect and unlock the iPhone.
3. Run `iCableMirror.exe`.

The program is not digitally signed, so Windows may show a warning. On a work computer, ask your IT department first.

When you finish, **close the window first, then unplug the cable**. Otherwise the iPhone may keep showing the screen
sharing icon; connecting again and closing the program, or restarting the phone, clears it.

## Controls

The bar above the picture has buttons for the Home Screen, App Switcher, sound, copying text, screenshots, locking the
phone, keeping the window on top and full screen. Point at a button to see what it does and its shortcut.

| Action | Result |
|---|---|
| Left button, drag | Touch, swipe |
| Wheel | Scroll |
| Right button, Alt+H | Home Screen |
| Middle button, Alt+S | App Switcher |
| Alt+P | Lock |
| Alt+↑ / Alt+↓ / Alt+M | Volume up / down / mute |
| Alt+I | Siri |
| Alt+C | Copy text from the iPhone clipboard to Windows |
| Alt+F, F11 | Full screen |
| Alt+A | Sound on the PC: on, off |
| Alt+T | Window always on top |
| F12 | Screenshot to `Pictures\iCableMirror` |
| Alt+Q | Quit |

Shortcuts use the left Alt key. The right one goes to the iPhone, for typing accented letters.

The clipboard works one way only, from the iPhone to Windows, for text, and only when you press Alt+C. The program has
no code that sends the Windows clipboard to the phone.

## Limits

- USB only, no Wi-Fi.
- When the picture is still, the phone lowers the frame rate by itself; in motion it reaches 60 fps.
- The program relies on unofficial access to Apple's services. An iOS update may require a newer version of
  `pymobiledevice3`.

## Problems

The window says why the phone is not visible. Logs are in `%LOCALAPPDATA%\iCableMirror`. They can contain your
computer's name and the phone's identifier, so check them before you share them.

## Running from source

1. Install Python 3.12 (64-bit) and run `install.bat` once.
2. Run `iCableMirror.bat`.

`build.bat` builds the portable folder in `dist\iCableMirror`. Tests, including a simulated phone that freezes and
disconnects: `.venv\Scripts\python.exe -m unittest discover -s tests -t .`

`tools\release.ps1` makes a full release from committed code: tests, clean build, a check of the finished program, packages.

## License

GPL-3.0. Licenses of all included libraries are in `THIRD-PARTY.txt` in the download. Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3). No warranty.

An independent project, not affiliated with Apple. iPhone and iOS are trademarks of Apple Inc.
