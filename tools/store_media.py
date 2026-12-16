"""Zrzuty i film do Microsoft Store: samo okno programu na jednolitym tle 1920x1080, bez dźwięku.

Użycie: store_media.py run | store_media.py shot NAZWA | store_media.py film NAZWA SEKUNDY
"""

import ctypes
import sys
import time
from ctypes import wintypes
from fractions import Fraction
from pathlib import Path

import av
from av.filter import Graph

OUT = Path(__file__).parents[1] / "dist" / "store" / "media"
BACKGROUND = "0x1443dc"
FPS = 30
MARGIN = 30

user = ctypes.WinDLL("user32")
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def phone_window() -> int:
    """Okno programu: gotowego exe albo uruchomionego po angielsku przez `store_media.py run`."""
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(window, _):
        pid, size, path = wintypes.DWORD(), wintypes.DWORD(260), ctypes.create_unicode_buffer(260)
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
        process = wintypes.HANDLE(kernel.OpenProcess(0x1000, False, pid))
        kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
        kernel.CloseHandle(process)
        title = ctypes.create_unicode_buffer(64)
        user.GetWindowTextW(wintypes.HWND(window), title, 64)
        ours = path.value.endswith(("\\iCableMirror.exe", "\\python.exe")) and title.value.startswith("iPhone")
        if ours and user.IsWindowVisible(wintypes.HWND(window)):
            found.append(window)
        return True

    user.EnumWindows(visit, 0)
    if len(found) != 1:
        sys.exit("Uruchom iCableMirror i zostaw otwarte jego okno.")
    return found[0]


def capture() -> tuple[av.container.InputContainer, Graph]:
    window, frame = wintypes.HWND(phone_window()), wintypes.RECT()
    extended_frame_bounds = 9  # bez niewidocznej ramki i cienia
    ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(
        window, extended_frame_bounds, ctypes.byref(frame), ctypes.sizeof(frame)
    )
    user.SetForegroundWindow(window)
    # Ekran przycina okno wystające poza krawędź.
    left, top = max(frame.left, 0), max(frame.top, 0)
    right = min(frame.right, user.GetSystemMetrics(0))
    bottom = min(frame.bottom, user.GetSystemMetrics(1))
    screen = av.open("desktop", format="gdigrab", options={
        "framerate": str(FPS), "offset_x": str(left), "offset_y": str(top),
        "video_size": f"{(right - left) // 2 * 2}x{(bottom - top) // 2 * 2}",
    })
    graph = Graph()
    graph.link_nodes(
        graph.add_buffer(template=screen.streams.video[0]),
        graph.add("scale", f"{1920 - 2 * MARGIN}:{1080 - 2 * MARGIN}:force_original_aspect_ratio=decrease"
                           ":force_divisible_by=2:flags=lanczos"),
        graph.add("pad", f"1920:1080:(ow-iw)/2:(oh-ih)/2:color={BACKGROUND}"),
        graph.add("buffersink"),
    ).configure()
    return screen, graph


def shot(path: Path) -> None:
    screen, graph = capture()
    time.sleep(0.5)  # okno zdąży wyjść na wierzch
    with screen:
        frames = screen.decode(video=0)
        next(frames)  # pierwsza klatka mogła powstać przed przełączeniem okna
        graph.push(next(frames))
        picture = graph.pull().reformat(format="rgb24")
    encoder = av.CodecContext.create("png", "w")
    encoder.width, encoder.height, encoder.pix_fmt, encoder.time_base = 1920, 1080, "rgb24", Fraction(1)
    picture.pts, picture.time_base = 0, Fraction(1)
    path.write_bytes(b"".join(bytes(p) for p in [*encoder.encode(picture), *encoder.encode(None)]))


def run() -> None:
    """Program z napisami po angielsku, niezależnie od języka Windows."""
    sys.path.insert(0, str(Path(__file__).parents[1]))
    from icablemirror import i18n

    i18n._polish = False
    from icablemirror.__main__ import main

    main()


def film(path: Path, seconds: float) -> None:
    screen, graph = capture()
    with screen, av.open(str(path), "w", options={"movflags": "faststart"}) as output:
        stream = output.add_stream("libx264", rate=FPS, options={"crf": "16", "preset": "veryfast"})
        encoder = stream.codec_context
        encoder.width, encoder.height, encoder.pix_fmt = 1920, 1080, "yuv420p"
        stream.time_base = encoder.time_base = Fraction(1, 1000)
        start = None
        for frame in screen.decode(video=0):
            start = start or frame.time
            graph.push(frame)
            picture = graph.pull().reformat(format="yuv420p")
            picture.pts, picture.time_base = round((frame.time - start) * 1000), Fraction(1, 1000)
            output.mux(stream.encode(picture))
            if frame.time - start >= seconds:
                break
        output.mux(stream.encode(None))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "run":
        run()
    elif sys.argv[1] == "shot":
        shot(OUT / f"{sys.argv[2]}.png")
    else:
        film(OUT / f"{sys.argv[2]}.mp4", float(sys.argv[3]))
