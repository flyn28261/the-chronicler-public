import os

if __name__ == "__main__":
    """Chromium rendered DOM regression; no Foundry server or paid API required."""
    from pathlib import Path
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
        )
        ctx = browser.new_context(viewport={"width": 1000, "height": 800})
        page = ctx.new_page()
        page.set_content("""
        <div class="application actor" style="width:500px"><h1>Example Hero</h1>
        <nav class="tabs"><a data-tab="actions" class="active">Actions</a><a data-tab="inventory">Inventory</a></nav>
        <p>Health 46/46</p><p>Focus 4/6</p><p>Investiture 7/7</p>
        <div id="scroll" style="height:100px;overflow:auto"><p>First ability</p><p style="height:140px">Equipment</p><p>Last ability</p></div>
        <i role="img" title="Enhanced speed" style="display:inline-block;width:20px;height:20px;background:blue"></i>
        <p hidden>SECRET</p><p class="secret">HIDDEN GM</p><input type="hidden" value="SECRET INPUT"></div>
        <div id="chat-log"><div class="chat-message" data-message-id="r1"><p>Shardblade damage 20</p><p style="display:none">SECRET CHAT</p></div><div class="chat-message" data-message-id="r2">Same roll 20</div></div>
        <div id="combat" style="display:none">SECRET COMBAT</div>""")
        page.bring_to_front()
        page.evaluate(
            """window.sent=[]; window.chrome={runtime:{id:'test',onMessage:{addListener(fn){window.listener=fn}},sendMessage:async m=>{if(m.type==='chronicler-snapshot')sent.push(m);return {code:200}}}}"""
        )
        page.add_script_tag(path=str(Path("Foundry_Companion/capture.js").resolve()))
        page.evaluate(
            "listener({type:'start',config:{actor:'Example Hero',token:'test',chat:true,combat:true}},{id:'test'},()=>{})"
        )
        page.wait_for_function("sent.length > 0", timeout=9000)
        data = page.evaluate("sent[0].snapshots")
        assert {x["kind"] for x in data} == {"actions", "chat"}, data
        assert "SECRET" not in str(data) and "HIDDEN GM" not in str(data), data
        assert (
            "46/46" in str(data)
            and "Shardblade damage 20" in str(data)
            and "Enhanced speed" in str(data)
        ), data
        assert "First ability" in str(data) and "Last ability" not in str(data), data
        assert {x["message_id"] for x in data if x["kind"] == "chat"} == {
            "r1",
            "r2",
        }, data
        page.evaluate("document.getElementById('scroll').scrollTop=300")
        page.wait_for_function("sent.length > 1", timeout=9000)
        data2 = page.evaluate("sent[1].snapshots")
        assert "Last ability" in str(data2) and "First ability" not in str(data2), data2
        assert next(x for x in data2 if x["kind"] == "actions")["section"] == "actions"
        # Loss of focus does not explicitly disable capture; Chromium may throttle timers.
        other = page.context.new_page()
        other.bring_to_front()
        page.wait_for_function("sent.length > 2", timeout=12000)
        page.bring_to_front()
        page.evaluate("listener({type:'stop'},{id:'test'},()=>{})")
        count = page.evaluate("sent.length")
        page.wait_for_timeout(4300)
        assert page.evaluate("sent.length") == count
        browser.close()
        print(
            "PASS: Chromium active tab IDs, scroll fragments, message IDs, icon labels, hidden exclusion, background fixture and stop."
        )
