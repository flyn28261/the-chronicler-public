'use strict';
async function handle(m, sender) {
    const {
        active
    } = await chrome.storage.session.get('active');
    if (sender.url === chrome.runtime.getURL('popup.html')) {
        if (m.type === 'current') return active || {};
        if (m.type === 'bind' || m.type === 'unbind') {
            await chrome.storage.session.remove('active');
            if (active) await chrome.tabs.sendMessage(active.target, {
                type: 'stop'
            }).catch(() => {});
            if (m.type === 'bind') await chrome.storage.session.set({
                active: {
                    target: m.target,
                    page: m.page
                }
            });
            return {
                ok: true
            };
        }
    }
    if (!active || !sender.tab || sender.tab.id !== active.target || sender.frameId !== 0 || !sender.url) return {
        code: 401
    };
    const url = new URL(sender.url);
    if (url.origin + url.pathname !== active.page) return {
        code: 401
    };
    if (!['chronicler-snapshot', 'chronicler-ready'].includes(m.type) || typeof m.token !== 'string' || !/^[-_A-Za-z0-9]{32}$/.test(m.token)) return {
        code: 400
    };
    const response = await fetch('http://127.0.0.1:18743/capture', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + m.token
        },
        body: JSON.stringify({
            snapshots: m.type === 'chronicler-ready' ? [] : m.snapshots
        }),
        cache: 'no-store',
        credentials: 'omit',
        redirect: 'error',
        signal: AbortSignal.timeout(5000)
    });
    return {
        code: response.status
    };
}
chrome.runtime.onMessage.addListener((m, sender, reply) => {
    handle(m, sender).then(reply).catch(() => reply({
        code: 0
    }));
    return true;
});
chrome.tabs.onRemoved.addListener(async id => {
    const {
        active
    } = await chrome.storage.session.get('active');
    if (active?.target === id) await chrome.storage.session.remove('active');
});
