# Microsoft Store listing (English)

Each section below is pasted into the field of the same name in Partner Center. `tools/check_listing.py` checks the limits.

## Product name

iCableMirror

## Short description

See and control your iPhone in a window on your PC, over a USB cable. Requires an iPhone with iOS 27 or later, Developer Mode, and the free Apple Devices app.

## Description

Before you install: iCableMirror needs the free Apple Devices app from the Microsoft Store. It provides Apple's USB driver and service, and iCableMirror cannot reach the iPhone without them. You also need an iPhone with iOS 27 or later, with Developer Mode turned on, and a USB cable that carries data.

iCableMirror shows your iPhone screen in a window on your PC and lets you control the phone with your mouse and keyboard. Connect the cable, unlock the phone, and the picture appears. There is nothing to install on the iPhone.

WHAT YOU CAN DO
Tap, swipe and scroll with the mouse, and type with your PC keyboard. Hear the phone's sound on your computer. Save a screenshot with one key. Copy text from the iPhone to Windows. Go full screen, or keep the phone's window on top while you work.

HOW TO START
1. Install Apple Devices from the Microsoft Store.
2. Connect the iPhone with a USB cable, unlock it and tap Trust.
3. Start iCableMirror.
4. Turn on Developer Mode on the iPhone: Settings > Privacy & Security > Developer Mode. If the option is missing, iCableMirror makes it visible. The phone restarts.

Developer Mode lowers the protection of your iPhone. Turn it off when you are not using iCableMirror.

GOOD TO KNOW
iCableMirror works over USB only, not over Wi-Fi.
The internet is needed when the phone is prepared for the first time, and sometimes again after it restarts or is updated.
Some apps may hide protected content, such as films.
A future iOS update may stop the picture until iCableMirror is updated.
When you finish, close the window first and then unplug the cable.

PRIVACY
The picture, sound and everything you type stay between your phone and your computer. There are no accounts, ads or analytics.

UNINSTALLING
Remove iCableMirror in Windows Settings > Apps. Your screenshots stay in Pictures\iCableMirror, and the phone preparation files stay in the .pymobiledevice3 folder in your user folder. You can delete both.

iCableMirror is free, open-source software under the GPL-3.0 license. The source code is at https://github.com/icablemirror/icablemirror

iCableMirror is an independent project. It is not made, endorsed or sponsored by Apple. iPhone and iOS are trademarks of Apple Inc.

## Product features

- Live iPhone screen in a window, up to 60 frames per second
- Control with your mouse: tap, swipe and scroll
- Type on the iPhone with your PC keyboard
- Phone sound on your computer, with a button to turn it off
- Screenshots saved to your Pictures folder with F12
- Copy text from the iPhone clipboard to Windows
- Full screen and always-on-top window
- The picture turns when you rotate the phone
- No accounts, ads or analytics

## Search terms

- screen mirroring
- phone mirror
- phone screen on PC
- USB mirroring
- control phone from PC
- phone presentation

## Additional system requirements

- iPhone with iOS 27 or later and Developer Mode turned on
- Apple Devices app from the Microsoft Store
- USB cable that carries data
- Internet connection for preparing the iPhone

## Copyright and trademark info

iCableMirror contributors. Licensed under GPL-3.0. iPhone and iOS are trademarks of Apple Inc.

## Category

Utilities & tools

## Website

https://icablemirror.web.app/en.html

## Support contact

https://github.com/icablemirror/icablemirror/issues

## Privacy policy URL

https://icablemirror.web.app/privacy-en.html

## Restricted capability: runFullTrust

iCableMirror is a classic Win32 desktop program written in Python and packaged as MSIX. It needs full trust to talk to the Apple Mobile Device service on 127.0.0.1:27015, to start its own helper process that receives the picture from the iPhone, and to decode the video. It always runs as a standard user, never asks for administrator rights, and installs no drivers, services or startup entries.

## Notes for certification

DRIVER AND SERVICE DEPENDENCY (policy 10.2.4)
iCableMirror needs Apple's USB driver and the Apple Mobile Device service. Both come with Apple Devices by Apple in the Microsoft Store (product ID 9NP83LWLPZ9K). The driver (AppleUSB, 538.0.0.0) is signed by Microsoft Windows Hardware Compatibility Publisher. Our package contains and installs no driver or service. The dependency is stated first in the description. If Apple Devices is missing, the program says so and opens its Store page when you press Enter.

YOU NEED
An iPhone with iOS 27 or later, a USB data cable and internet access. No account or password is needed.

STEPS
1. Install Apple Devices.
2. Connect and unlock the iPhone, tap Trust.
3. Start iCableMirror.
4. On the iPhone open Settings > Privacy & Security > Developer Mode, turn it on and let the phone restart. Unlock it and confirm.
5. The screen appears in the window, usually within 15 seconds. The first time may take longer.
6. Click to tap, drag to swipe, type text, press F12 for a screenshot. Right-click opens the Home Screen.
7. Close the window, then unplug the cable.

WITHOUT AN IPHONE
The window opens and asks you to connect one. This is expected. A video shows the program with a real iPhone: {{VIDEO}}

NETWORK
To prepare the phone, the program downloads Apple's developer disk image from github.com/doronz88/DeveloperDiskImage (a third-party repository, not run by Apple) and has it signed by Apple at gs.apple.com over HTTPS. These files are installed on the iPhone only. Nothing downloaded is run on Windows.

PROCESS LAUNCH
The program starts only its own executable as a helper. Links open Microsoft Store or Apple Devices.

Source code: https://github.com/icablemirror/icablemirror
