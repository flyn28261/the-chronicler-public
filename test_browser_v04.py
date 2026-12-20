import os

if __name__ == "__main__":
    """Rendered browser fixture for structured extraction; no access to user's server."""
    from pathlib import Path
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
        )
        page = browser.new_page(viewport={"width": 1100, "height": 900})
        page.set_content(
            """<div class="application actor" style="width:650px"><header><input name="name" value="Example Hero “Hero”"></header><nav class="tabs"><a data-tab="inventory" class="active">Inventory</a></nav>
        <div><label>Health</label><input name="system.resources.hea.value" type="number" value="46"><input name="system.resources.hea.max" type="number" value="46"></div>
        <div><label>Focus</label><input name="system.resources.foc.value" type="number" value="4"><input name="system.resources.foc.max" type="number" value="6"></div>
        <div><label>Investiture</label><input name="system.resources.inv.value" type="number" value="7"><input name="system.resources.inv.max" type="number" value="7"></div>
        <div><label>STR</label><input name="system.attributes.str.value" type="number" value="7"></div>
        <div class="item" data-item-id="sword"><span class="item-name">Shardblade</span><input name="quantity" type="number" value="0"><span class="weight">4</span></div>
        <div class="item" data-item-id="hammer"><span class="item-name">Hammer</span><input name="quantity" type="number" value="1"></div>
        <div class="item secret" data-item-id="secret"><span class="item-name">SECRET BLADE</span><input name="quantity" value="9"></div>
        <div style="display:none"><input name="system.attributes.pre.value" value="99"></div></div>
        <div id="chat-log"><div class="chat-message" data-message-id="old"><time datetime="2026-01-01T00:00:00Z">7d ago</time><p>Roll 20</p><p class="secret">SECRET ROLL</p></div><div class="chat-message" data-message-id="new"><time>now</time><p>Roll 20</p></div></div>"""
        )
        page.evaluate(
            """window.sent=[]; window.chrome={runtime:{id:'test',onMessage:{addListener(fn){window.listener=fn}},sendMessage:async m=>{if(m.type==='chronicler-snapshot')sent.push(m);return {code:200}}}}"""
        )
        page.add_script_tag(path=str(Path("Foundry_Companion/capture.js").resolve()))
        page.evaluate(
            "listener({type:'start',config:{actor:'Example Hero',token:'test',chat:true,combat:true}},{id:'test'},()=>{})"
        )
        page.wait_for_function("sent.length>0", timeout=12000)
        data = page.evaluate("sent[0].snapshots")
        sheet = next(x for x in data if x["kind"] == "inventory")
        rows = sheet["structured"]
        values = {(x["group"], x["label"]): x["value"] for x in rows}
        print(values)
        assert (
            values["Resources", "Health"] == "46/46"
            and values["Resources", "Focus"] == "4/6"
            and values["Resources", "Investiture"] == "7/7"
        ), data
        assert (
            values["Stats", "STR"] == "7"
            and values["Inventory", "Shardblade"] == "0"
            and values["Inventory", "Hammer"] == "1"
        ), data
        assert "SECRET" not in str(data) and ("Stats", "PRE") not in values, data
        chat = [x for x in data if x["kind"] == "chat"]
        assert (
            len(chat) == 2 and chat[0]["event_time"] == "2026-01-01T00:00:00.000Z"
        ), data
        page.evaluate(
            "document.querySelector('input[name=\"system.resources.foc.value\"]').value='2'; document.querySelector('[data-item-id=hammer] input').value='0'"
        )
        page.wait_for_function("sent.length>1", timeout=12000)
        data = page.evaluate("sent[1].snapshots")
        vals = {
            (x["group"], x["label"]): x["value"]
            for x in next(x for x in data if x["kind"] == "inventory")["structured"]
        }
        assert (
            vals["Resources", "Focus"] == "2/6" and vals["Inventory", "Hammer"] == "0"
        ), vals
        page.evaluate(
            """document.querySelector('nav a').dataset.tab='goals'; document.querySelector('[data-item-id=sword]').remove(); document.querySelector('[data-item-id=hammer]').remove(); let g=document.createElement('div');g.className='goal-row';g.dataset.goalId='goal1';g.innerHTML='<span class="goal-name">Help Example Ally</span><span class="progress">2/3</span>';document.querySelector('.actor').append(g);"""
        )
        page.wait_for_function("sent.length>2", timeout=12000)
        goals = next(
            x for x in page.evaluate("sent[2].snapshots") if x["kind"] == "goals"
        )["structured"]
        assert any(
            x["label"] == "Help Example Ally" and "2/3" in x["value"] for x in goals
        ), goals
        page.evaluate(
            """document.querySelector('nav a').dataset.tab='effects';document.querySelector('.goal-row').remove();let g=document.createElement('div');g.className='effect-row';g.dataset.effectId='injury1';g.innerHTML='<span class="effect-name">Shallow Injury</span><span class="duration">4 days</span>';document.querySelector('.actor').append(g);"""
        )
        page.wait_for_function("sent.length>3", timeout=12000)
        effects = next(
            x for x in page.evaluate("sent[3].snapshots") if x["kind"] == "effects"
        )["structured"]
        assert any(
            x["label"] == "Shallow Injury" and "4 days" in x["value"] for x in effects
        ), effects
        browser.close()
        print(
            "PASS: editable nickname header, three resources, attribute pairing, inventory quantities including zero, update, hidden exclusion, chat datetime, goal progress and injury duration."
        )
