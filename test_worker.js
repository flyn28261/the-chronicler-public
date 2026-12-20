// Run with node test_worker.js. No browser profile or network required.
const assert = require('node:assert/strict');
const storage = {};
let handler, stops = 0,
    requests = 0;
global.chrome = {
    runtime: {
        getURL: path => 'chrome-extension://test/' + path,
        onMessage: {
            addListener: f => handler = f
        }
    },
    tabs: {
        sendMessage: async () => {
            stops++
        },
        onRemoved: {
            addListener: () => {}
        }
    },
    storage: {
        session: {
            get: async () => ({
                ...storage
            }),
            set: async x => Object.assign(storage, x),
            remove: async k => delete storage[k]
        }
    }
};
global.fetch = async (url, opts) => {
    assert.equal(url, 'http://127.0.0.1:18743/capture');
    assert.equal(opts.credentials, 'omit');
    requests++;
    return {
        status: 200
    }
};
require('./Foundry_Companion/worker.js');
const popup = {
    url: chrome.runtime.getURL('popup.html')
};
const send = (m, sender = popup) => new Promise(resolve => handler(m, sender, resolve));
(async () => {
    const page = 'https://example.test/game',
        bind = {
            type: 'bind',
            target: 4,
            page
        };
    const origin = {
        tab: {
            id: 4
        },
        frameId: 0,
        url: page
    };
    const data = {
        type: 'chronicler-ready',
        token: 'x'.repeat(32)
    };
    assert.equal((await send(data, origin)).code, 401);
    assert.ok((await send(bind)).ok);
    assert.equal((await send(data, origin)).code, 200);
    assert.equal((await send(data, {
        ...origin,
        url: page + '2'
    })).code, 401);
    assert.equal((await send(data, {
        ...origin,
        frameId: 1
    })).code, 401);
    assert.ok((await send({
        ...bind,
        target: 5
    })).ok);
    assert.equal((await send(data, origin)).code, 401);
    await send({
        type: 'unbind'
    });
    assert.equal(stops, 2);
    assert.equal(requests, 1);
    assert.deepEqual(storage, {});
    console.log('PASS: worker binding, tab change, game path, subframe and stop all.');
})().catch(e => {
    console.error(e);
    process.exitCode = 1
});
