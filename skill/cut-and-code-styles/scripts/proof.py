"""Render a versioned MP4 through the same canvas used for storyboarding."""

import base64, os, shutil, threading
from pathlib import Path
import studio as st


def chrome():
    if os.environ.get("CC_CHROME"):
        return os.environ["CC_CHROME"]
    import subprocess as sp

    for path in [
        shutil.which("google-chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        *[
            os.path.join(root, tail)
            for root in map(os.environ.get, ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"))
            if root
            for tail in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")
        ],
    ]:
        if path and Path(path).is_file():
            if os.name == "nt":  # chrome.exe --version opens a window on Windows
                return path
            try:
                if (
                    sp.run(
                        [path, "--version"], timeout=6, capture_output=True
                    ).returncode
                    == 0
                ):
                    return path
            except (OSError, sp.TimeoutExpired):
                pass
    return None


def render(width, approved=None):
    from playwright.sync_api import sync_playwright

    p = st.validate(st.read(st.base / "project.json"))
    rev = st.digest(p)
    if approved is not None:
        st.check(approved == rev, "Approval must match the current revision " + rev)
    server = st.ThreadingHTTPServer(("127.0.0.1", 0), st.API)
    server.host = "127.0.0.1:" + str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as w:
            b = w.chromium.launch(executable_path=chrome(), args=["--disable-gpu"])
            tab = b.new_page(viewport={"width": 1440, "height": 940})
            tab.on("pageerror", lambda e: print("Browser:", e, flush=True))
            tab.goto("http://" + server.host + "/")
            tab.wait_for_function(
                'typeof p!=="undefined" && window.ccReady===true', timeout=60000
            )
            st.check(tab.evaluate("rev") == rev, "Revision changed. Reread brief.")
            tab.evaluate(
                """async width=>{
                await document.fonts.ready;
                window.frame=document.createElement('canvas');
                frame.width=width;frame.height=width*16/9;
            }""",
                width,
            )
            r = st.Render(p, width, preview=approved is None)
            try:
                for n in range(r.n):
                    png = tab.evaluate(
                        """async n=>{
                        const v=n/24,i=locate(v),s=p.scenes[i];
                        const m=s.layers.some(l=>l.behind)?await depth(n):null;
                        paint(frame,s,v-starts[i],null,false,m);
                        return frame.toDataURL('image/png').split(',')[1]
                    }""",
                        n,
                    )
                    r.push(n, base64.b64decode(png))
                r.finish()
            except BaseException:
                r.cancel()
                raise
            b.close()
            print(st.dump(dict(revision=rev, frames=r.n, file=str(r.output))))
            return r.output
    finally:
        server.shutdown()
        server.server_close()
