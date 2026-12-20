'use strict';
const $ = id => document.getElementById(id);
const msg = s => $('status').textContent = s;
let target, page, key;
const ready = (async () => {
    $('actor').disabled = true;
    const [tab] = await chrome.tabs.query({
        active: true,
        currentWindow: true
    });
    if (!tab?.id || !/^https?:/.test(tab.url || '')) throw Error('Open the Foundry game first.');
    target = tab.id;
    const url = new URL(tab.url);
    page = url.origin + url.pathname;
    key = 'actor:' + page;
    $('site').textContent = page;
    const saved = await chrome.storage.local.get(key);
    $('actor').value = String(saved[key] || '').slice(0, 100);
    $('actor').disabled = false;
})().catch(() => msg('Open your Foundry game tab first.'));
$('actor').onchange = () => {
    if (key) chrome.storage.local.set({
        [key]: $('actor').value.trim()
    });
};
$('forget').onclick = async () => {
    await ready;
    if (key) {
        await chrome.storage.local.remove([key, 'characterName']);
        $('actor').value = '';
    }
};
$('start').onclick = async () => {
    try {
        await ready;
        const actor = $('actor').value.trim(),
            token = $('token').value.trim();
        if (!key || !$('consent').checked || !actor || !/^[-_A-Za-z0-9]{32}$/.test(token)) return msg('Check game, approval, character and pairing code.');
        const [{
            result
        }] = await chrome.scripting.executeScript({
            target: {
                tabId: target
            },
            func: () => ({
                page: location.origin + location.pathname,
                game: !!document.querySelector('#game,#board,#interface #sidebar,body.game,body.vtt')
            })
        });
        if (!result.game || result.page !== page) return msg('Cannot confirm Foundry. Open the loaded game tab.');
        await chrome.storage.local.set({
            [key]: actor
        });
        await chrome.scripting.executeScript({
            target: {
                tabId: target
            },
            files: ['capture.js']
        });
        const reply = await chrome.runtime.sendMessage({
            type: 'bind',
            target,
            page
        });
        if (!reply?.ok) throw Error();
        const config = {
            actor,
            token,
            page,
            chat: $('chat').checked,
            combat: $('combat').checked,
            notes: $('notes').checked,
            independent: $('independent').checked
        };
        const r = await chrome.tabs.sendMessage(target, {
            type: 'start',
            config
        });
        $('token').value = '';
        msg(r.status);
    } catch {
        msg('Could not pair. Reload Foundry and try again.');
    }
};
$('stop').onclick = async () => {
    await chrome.runtime.sendMessage({
        type: 'unbind'
    });
    msg('Stopped all tabs.');
};
$('refresh').onclick = async () => {
    try {
        const state = await chrome.runtime.sendMessage({
            type: 'current'
        });
        if (!state?.target) return msg('No active game.');
        const r = await chrome.tabs.sendMessage(state.target, {
            type: 'status'
        });
        msg(state.page + ' — ' + r.status);
    } catch {
        msg('Game disconnected. Pair again.');
    }
};
$('refresh').click();
