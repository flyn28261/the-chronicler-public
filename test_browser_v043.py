import os

if __name__ == "__main__":
    from pathlib import Path
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
        )
        page = browser.new_page()
        page.set_content(
            '<div class="application actor"><h1>Example Hero</h1><p>Health 46/46</p></div>'
        )
        page.evaluate(
            """window.sent=[];window.code=425; window.chrome={runtime:{id:'test',onMessage:{addListener(fn){window.listener=fn}},sendMessage:async m=>{sent.push(m);return {code:window.code}}}}"""
        )
        page.add_script_tag(path=str(Path("Foundry_Companion/capture.js").resolve()))
        page.evaluate(
            "listener({type:'start',config:{actor:'Example Hero',token:'test',chat:false,combat:false}},{id:'test'},()=>{})"
        )
        page.wait_for_function("sent.length>0")
        assert page.evaluate("sent.every(x=>x.type==='chronicler-ready')")
        page.evaluate("window.code=200")
        page.wait_for_function(
            "sent.some(x=>x.type==='chronicler-snapshot')", timeout=10000
        )
        page.evaluate("window.code=409")
        page.wait_for_timeout(4500)
        assert page.evaluate("sent.at(-1).type==='chronicler-ready'")
        page.evaluate("window.code=401")
        page.wait_for_timeout(4500)
        assert "Session ended" in page.evaluate(
            "new Promise(r=>listener({type:'status'},{id:'test'},r)).then(x=>x.status)"
        )
        popup = browser.new_page()
        popup.set_content(
            Path("Foundry_Companion/popup.html")
            .read_text(encoding="utf-8")
            .split("<script")[0]
        )
        popup.evaluate(
            """window.saved={'actor:http://example.test/game':'Example Hero'};window.chrome={runtime:{sendMessage:async()=>({})},storage:{local:{get:async()=>({...saved}),set:async v=>Object.assign(saved,v)}},tabs:{query:async()=>[{id:1,url:'http://example.test/game'}],sendMessage:async()=>({status:'OK'})},scripting:{executeScript:async()=>{}}}"""
        )
        popup.add_script_tag(path=str(Path("Foundry_Companion/popup.js").resolve()))
        popup.wait_for_function("document.querySelector('#actor').value==='Example Hero'")
        assert not popup.locator("#consent").is_checked()
        assert popup.locator("#token").input_value() == ""
        popup.locator("#actor").fill("New Character")
        popup.locator("#actor").press("Tab")
        popup.wait_for_function(
            "saved['actor:http://example.test/game']==='New Character'"
        )
        assert popup.evaluate("Object.keys(saved)") == [
            "actor:http://example.test/game"
        ]
        browser.close()
        print(
            "PASS: waiting before capture, recording gate, pause/stop, remembered character name only."
        )
