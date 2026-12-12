"""Exercise the integrated interface and preserved archive, locally or on Pages."""

import argparse
import functools
import http.server
import json
import threading
import subprocess
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url")
    p.add_argument("--media", type=Path)
    p.add_argument("--local-files", action="store_true")
    p.add_argument("--chromium", default="/usr/bin/chromium")
    p.add_argument("--screenshots", default="/tmp/drc-integrated")
    args = p.parse_args()
    server = None
    if args.local_files:
        url = "https://test.local/"
    elif args.url:
        url = args.url.rstrip("/") + "/"
    else:
        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0),
            functools.partial(QuietHandler, directory=str(ROOT / "_site")),
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=["--no-sandbox"],
                **({"executable_path": args.chromium} if args.chromium else {}),
            )
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            if args.local_files:
                from urllib.parse import urlsplit

                page.route(
                    "https://test.local/**",
                    lambda r: r.fulfill(
                        path=ROOT
                        / "_site"
                        / (urlsplit(r.request.url).path.strip("/") or "index.html")
                    ),
                )
            page.goto(url, wait_until="networkidle", timeout=120000)
            if args.url:
                import hashlib

                for path in [
                    "index.html",
                    "screens.js",
                    "research.css",
                    "archive-assimilation.html",
                    "assimilation.js",
                    "assimilation/scores.json",
                    "assimilation/standard.json",
                    "replay/catalog.json",
                    "replay.js",
                    "surface.js",
                    "replay/east.json",
                    "replay/2026-12.json",
                ]:
                    response = page.request.get(url + path)
                    assert (
                        response.ok
                        and hashlib.sha256(response.body()).digest()
                        == hashlib.sha256((ROOT / "_site" / path).read_bytes()).digest()
                    ), path

            def visit(name):
                page.locator(f'.top nav a[href="#{name}"]').click()
                page.locator("#" + name).wait_for(state="visible")

            assert page.locator("#evidence").is_hidden()
            page.locator("#studio").wait_for(state="visible", timeout=120000)
            assert page.locator(".top nav a").all_text_contents() == [
                "Outbreak Replay", "Virtual DRC", "Outbreak Library", "Data & Methods"
            ]
            assert page.locator("#research, #da-content, [data-open='2']").count() == 0
            assert page.locator("#outbreak option").count() == 2
            assert page.locator("#layers button:disabled").count() == 3
            assert "No reviewed" in page.inner_text("#availability")
            assert page.locator("#lab-tail,#experiment-summary").count() == 0
            assert page.locator("#time").get_attribute("max") == "76"
            assert "133" in page.inner_text("#numbers")
            assert page.locator("#layers button").nth(2).is_disabled()
            page.screenshot(path=args.screenshots + "-east.png")
            page.click("#reset")
            assert page.input_value("#jump") == "2018-08-05"
            page.click("#next")
            assert page.input_value("#jump") == "2018-08-12"
            page.click("#prev")
            page.select_option("#speed", "4×")
            page.click("#play")
            page.wait_for_function("document.querySelector('#time').valueAsNumber>=3")
            page.click("#play")
            assert "Play" in page.inner_text("#play")
            page.click("#curve", position={"x": 300, "y": 40})
            assert int(page.input_value("#time")) > 3
            page.fill("#jump", "2019-05-12")
            page.locator("#jump").dispatch_event("change")
            assert page.input_value("#time") == "40"
            page.click(
                "#scene",
                position={
                    "x": int(page.locator("#scene").bounding_box()["width"] * 0.48),
                    "y": int(page.locator("#scene").bounding_box()["height"] * 0.48),
                },
            )
            assert page.input_value("#region") != "COD"
            page.select_option("#region", "NK_OcgHFG6Hgf")
            assert "Beni" in page.inner_text("#series-label")
            assert "WorldPop" in page.inner_text("#profile")
            page.click("#profile a")
            assert page.inner_text("#area-name") == "Beni"
            page.locator("#map").wait_for()
            page.click('#topics a[href="#population"]')
            page.locator("#pyramid .age-row").first.wait_for()
            assert "Beni" in page.inner_text("#population-title")
            for topic, measure in [
                ("society", "rwi"),
                ("health", "facilities"),
                ("settlements", "settlements"),
            ]:
                page.click(f'#topics a[href="#{topic}"]')
                page.wait_for_function(
                    "m=>document.querySelector('#metric').value===m", arg=measure
                )
                assert page.inner_text("#area-name") == "Beni"
            visit("replay")
            assert page.input_value("#region") == "NK_OcgHFG6Hgf"
            assert page.input_value("#time") == "40"
            page.click("#country")
            page.click("#plus")
            page.click("#minus")
            page.click("#focus")
            page.select_option("#borders", "areas")
            assert page.locator("#region option").count() == 9721
            page.select_option("#region", index=1)
            assert "No value" in page.inner_text("#report-quality")
            page.select_option("#outbreak", "1")
            page.wait_for_function(
                "document.querySelector('#jump').value==='2026-12-09'"
            )
            assert "13,037" in page.inner_text(
                "#numbers"
            ) and "13,025" in page.inner_text("#report-quality")
            page.screenshot(path=args.screenshots + "-current.png")
            page.select_option("#indicator", "2")
            assert "81" in page.inner_text("#numbers")
            page.click("#reset")
            assert "—" in page.inner_text("#numbers")
            page.click("#save")
            for control in ["csv", "settings", "png", "plot"]:
                with page.expect_download() as info:
                    page.click("#" + control)
                assert info.value.path().stat().st_size > 150
            page.click("#save")
            root = ROOT / "_site/replay"
            manifest = root / "island.manifest.json"
            page.click("#open-import")
            page.set_input_files("#import-surface", manifest)
            page.get_by_text("Import rejected", exact=False).wait_for()
            page.set_input_files(
                "#import-surface", [manifest, *sorted(root.glob("island-*.json"))]
            )
            page.wait_for_function(
                "document.querySelector('#import-status').textContent.includes('Files checked')",
                timeout=60000,
            )
            assert page.input_value("#outbreak") == "3"
            page.locator('[data-layer="uncertainty"]').click()
            assert page.input_value("#field") == "width"
            page.click("#next")
            page.wait_for_function("document.querySelector('#time').value==='1'")
            assert page.input_value("#field") == "width"
            page.locator('[data-layer="uncertainty"]').click()
            assert page.input_value("#field") == "value"
            assert page.locator('#outbreak option[value="3"]').count() == 1
            page.select_option("#outbreak", "0")
            page.locator("#indicator").wait_for()
            assert page.locator('[data-layer="uncertainty"]').is_disabled()
            visit("methods")
            page.click('a[href="#validation"]')
            page.locator("#import-surface").wait_for()
            visit("methods")
            page.locator('#methods a[href="./technical-archive.html"]').first.click()
            page.click('a[href="./archive-assimilation.html"]')
            page.locator("#da-content").wait_for()
            assert page.locator("#da-fields canvas").count() == 6
            assert page.locator("#da-results tbody tr").count() == 4
            page.screenshot(path=args.screenshots + "-assimilation.png")
            if args.media:
                args.media.mkdir(exist_ok=True, parents=True)
                # Render only the isolated physics lab. One frame per native update.
                with subprocess.Popen(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-y",
                        "-f",
                        "image2pipe",
                        "-framerate",
                        "6",
                        "-i",
                        "-",
                        "-vcodec",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        str(args.media / "assimilation.mp4"),
                    ],
                    stdin=subprocess.PIPE,
                ) as movie:
                    for i in range(60):
                        page.locator("#da-time").evaluate(
                            "(e,i)=>{e.value=i;e.dispatchEvent(new Event('input'))}", i
                        )
                        movie.stdin.write(page.screenshot())
                    movie.stdin.close()
                    assert movie.wait() == 0
            page.click("#da-reset")
            frame = page.locator("#da-ring").evaluate("c=>c.toDataURL()")
            page.click("#da-play")
            page.wait_for_function(
                "document.querySelector('#da-time').valueAsNumber>=2"
            )
            page.click("#da-play")
            assert frame != page.locator("#da-ring").evaluate("c=>c.toDataURL()")
            page.click("#da-next")
            page.click("#da-prev")
            page.click("#da-chart", position={"x": 230, "y": 45})
            assert int(page.input_value("#da-time")) > 5
            page.locator("#da-fields canvas").first.click(position={"x": 80, "y": 25})
            page.select_option("#da-site", "9")
            assert "Held out" in page.inner_text("#da-values")
            for method in ["pf", "enks", "sda", "enkf"]:
                page.select_option("#da-method", method)
                assert page.input_value("#da-alt") != method
            page.select_option("#da-alt", "enks")
            for case in ["sparse", "noisy", "overconfident", "standard"]:
                page.select_option("#da-case", case)
                page.wait_for_function(
                    "c=>document.querySelector('#da-download').href.endsWith('/'+c+'.json')",
                    arg=case,
                )
            assert "0.57" in page.inner_text("#da-results")
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.click('a[href="./technical-archive.html"]')
            page.click('a[href="./?outbreak=2#replay"]')
            page.wait_for_function(
                "document.querySelector('#kind').textContent.includes('DEMO')"
            )
            assert page.locator("#region").is_hidden()
            page.screenshot(path=args.screenshots + "-surface.png")
            page.click("#options")
            page.check("#contours")
            page.uncheck("#fade")
            page.select_option("#model", "1")
            for key in [
                "lower_interval",
                "upper_interval",
                "width",
                "difference",
                "value",
            ]:
                page.select_option("#field", key)
                assert page.locator(
                    "#field option:checked"
                ).inner_text() in page.inner_text("#map-key")
            page.locator("#layers button").nth(2).click()
            page.wait_for_function(
                "document.querySelector('#kind').textContent.includes('Forecast')"
            )
            assert page.input_value("#jump") == "2000-01-25"
            page.click("#options")
            page.screenshot(path=args.screenshots + "-forecast.png")
            # Force each actual frame through the file reader, validation and render.
            perf = page.evaluate("""async () => {
                const input=document.querySelector('#time'), start=performance.now();
                for(let i=0;i<40;i++){
                  input.value=i; input.dispatchEvent(new Event('input'));
                  const goal=(i+1)+' / 40';
                  while(document.querySelector('#counter').textContent!==goal){
                    if(performance.now()-start>45000)throw Error('frame load timeout: '+i);
                    await new Promise(requestAnimationFrame);
                  }
                }
                return {frames:40,wall_ms:Math.round(performance.now()-start),heap_bytes:performance.memory?.usedJSHeapSize}
            }""")
            assert "0" in page.inner_text("#numbers")
            assert page.evaluate("""async () => {
                const m=await (await fetch('./replay/island.manifest.json')).json();
                const data=await (await fetch('./replay/'+m.frames[0].file)).json();
                let rejected=0;
                for(const mode of ['bounds','time','level','sum','mask']){
                   const a=structuredClone(m),b=structuredClone(data);
                   if(mode==='time')a.frames[2].reference_date=a.frames[0].reference_date;
                   if(mode==='level')a.interval_type='credible';
                   if(mode==='bounds')a.bounds=[20,0,1,0];
                   if(mode==='sum')a.frames[0].totals[0].value+=1;
                   if(mode==='mask')b[0].value[0]=1;
                   try{Surface.validate(a);Surface.check(a,a.frames[0],b)}catch{rejected++}
                }
                return rejected
            }""") == 5
            if args.media:
                args.media.mkdir(exist_ok=True, parents=True)
                for name in ("assimilation", "east", "current", "surface", "forecast"):
                    shutil.copyfile(
                        args.screenshots + "-" + name + ".png",
                        args.media / (name + ".png"),
                    )
                # The actual dashboard, synthetic island only, one frame per supplied day.
                page.select_option("#outbreak", "2")
                page.wait_for_function(
                    "document.querySelector('#jump').value==='2000-01-17'"
                )
                page.evaluate("scrollTo(0,0)")
                page.mouse.move(0, 0)
                with subprocess.Popen(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-y",
                        "-f",
                        "image2pipe",
                        "-framerate",
                        "5",
                        "-i",
                        "-",
                        "-vcodec",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        str(args.media / "island.mp4"),
                    ],
                    stdin=subprocess.PIPE,
                ) as pipe:
                    for i in range(40):
                        page.locator("#time").evaluate(
                            "(e,i)=>{e.value=i;e.dispatchEvent(new Event('input'))}", i
                        )
                        page.wait_for_function(
                            "i=>document.querySelector('#counter').textContent===(i+1)+' / 40'",
                            arg=i,
                        )
                        pipe.stdin.write(page.screenshot())
                    pipe.stdin.close()
                    assert pipe.wait() == 0
            page.select_option("#outbreak", "0")
            page.wait_for_function(
                "document.querySelector('#jump').value==='2019-05-12'"
            )
            visit("virtual-drc")
            page.select_option("#filter", "")

            page.select_option("#level", "zones")
            assert page.locator("#area option").count() == 519
            page.select_option("#area", index=10)
            region = page.locator("#area-name").get_attribute("data-region")
            page.select_option("#metric", "density")
            assert page.locator("#area-name").get_attribute("data-region") == region
            assert region in page.locator("#python-region").inner_text()
            assert "People / km²" in page.locator("#regional-profile").inner_text()
            page.select_option("#level", "areas")
            assert page.locator("#area option").count() == 9720
            assert "Unavailable" in page.locator("#regional-profile").inner_text()
            assert (
                "Parent Zone context" in page.locator("#regional-profile").inner_text()
            )
            page.select_option("#level", "provinces")
            page.locator("#virtual-drc").scroll_into_view_if_needed()
            page.screenshot(path=args.screenshots + "-atlas.png")
            visit("library")
            page.locator("#study-context button").wait_for()
            page.select_option("#ebola-outbreak", "COD-equateur-2020")
            assert page.locator("#study-reports tbody tr").count() == 3
            assert "unverified" in page.locator("#study-context").inner_text()
            page.locator("#study-context button").click()
            assert page.locator("#filter").input_value() == "Equateur"
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            ), "Mobile overflow"
            page.evaluate("scrollTo(0,0)")
            page.screenshot(path=args.screenshots + "-mobile.png")
            page.set_viewport_size({"width": 1440, "height": 1000})
            visit("methods")
            page.get_by_text("National annual context", exact=False).first.click()
            page.locator("#context-series tbody tr").first.wait_for()
            assert page.locator("#research").count() == 0
            assert page.evaluate(
                "!performance.getEntriesByType('resource').some(r=>r.name.endsWith('/assimilation.js'))"
            )
            page.goto(
                url + "technical-archive.html", wait_until="networkidle", timeout=120000
            )
            page.locator("#lab-content").wait_for(state="visible")
            page.select_option("#experiment-region", "SYN-3")
            page.select_option("#experiment-scenario", "beta-004")
            assert "400 hypothetical" in page.locator("#experiment-status").inner_text()
            assert "replay: pass" in page.locator("#experiment-meta").inner_text()
            page.locator("#laboratory").scroll_into_view_if_needed()
            page.screenshot(path=args.screenshots + "-laboratory.png")
            page.select_option("#lab-tail", "14")
            page.select_option("#lab-seed", "9")
            assert "5,713" in page.locator("#lab-run").inner_text()
            page.locator("#dynamic-run").click()
            assert "10 runs completed" in page.locator("#dynamic-message").inner_text()
            assert not errors, errors
            browser.close()
            print(
                json.dumps(
                    {
                        "url": url,
                        "replay": perf,
                        "integrated_atlas": "pass",
                        "assimilation": "pass",
                        "screen_routes": "pass",
                        "evidence_context": "pass",
                        "external_engine_results": "pass",
                        "technical_archive": "pass",
                        "mobile": "pass",
                        "javascript_errors": errors,
                    }
                )
            )
    finally:
        if server:
            server.shutdown()


if __name__ == "__main__":
    main()
