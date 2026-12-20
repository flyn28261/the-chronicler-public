"""Synthetic DOM scope and batching tests."""

import os
from pathlib import Path

if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
        )

        def snapshots(html):
            page = browser.new_page(viewport={"width": 14000, "height": 3100})
            page.set_content(html)
            page.evaluate(
                """window.sent=[];window.chrome={runtime:{id:'t',onMessage:{addListener(fn){window.listener=fn}},sendMessage:async m=>{if(m.snapshots)sent.push(...m.snapshots);return {code:200}}}}"""
            )
            page.add_script_tag(
                path=str(Path("Foundry_Companion/capture.js").resolve())
            )
            page.evaluate(
                "listener({type:'start',config:{actor:'Hero',token:'test',chat:true,combat:true}},{id:'t'},()=>{})"
            )
            result = page.evaluate("sent")
            page.close()
            return result

        hero = '<div class="actor application"><h1>Hero</h1><p>Health 8/10</p><textarea>PRIVATE</textarea></div>'
        assert not snapshots(
            '<div role="dialog"><h2>Hero Notes</h2><p>PRIVATE</p></div>'
        )
        assert not snapshots(hero + hero)
        assert "PRIVATE" not in str(snapshots(hero))
        assert (
            len(
                snapshots(
                    hero
                    + '<div id="chat-log">'
                    + "".join(
                        f'<div data-message-id="{i}" class="chat-message">Message {i}</div>'
                        for i in range(21)
                    )
                    + "</div>"
                )
            )
            == 22
        )
        big = (
            hero[:-6]
            + "<div>"
            + ('<span style="display:block">' + "z" * 990 + "</span>") * 110
            + "</div></div>"
        )
        result=snapshots(big + '<div id="combat">Round 2</div>')
        assert result[0]['kind']=='combat'
        assert sum(len(x['fragments']) for x in result if x['kind']=='character')==112
        browser.close()
        print(
            "PASS: dialog, duplicate actors, textarea, 21 chat cards and oversized sheet."
        )
