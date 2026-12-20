'use strict';
(() => {
    if (globalThis.__chroniclerCapture) return;
    globalThis.__chroniclerCapture = true;
    let timer = null,
        config = null,
        status = 'Stopped',
        busy = false,
        generation = 0,
        diagnostic = '';
    const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
    const blocked = 'script,style,template,noscript,input[type=password],input[type=hidden],.secret,[data-visibility="gm"],[data-visibility="private"],.gm-only,.private,.whisper,.blind,[contenteditable=true],.chat-form,#chat-form,#chat-message';

    function excluded(el) {
        return !!el.closest(blocked + ',textarea,[contenteditable]:not([contenteditable=false]),[role=dialog] [role=dialog],.journal-entry,.journal-sheet') || (!config?.notes && !!el.closest('.notes,.biography,[data-tab="biography"]:not(a),[data-tab="notes"]:not(a)'));
    }

    function visible(el) {
        if (!(el instanceof Element) || excluded(el)) return false;
        for (let p = el; p; p = p.parentElement) {
            let s = getComputedStyle(p);
            if (p.hidden || p.inert || p.getAttribute('aria-hidden') === 'true' || s.display === 'none' || s.visibility !== 'visible' || Number(s.opacity) === 0) return false;
        }
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
    }

    function onScreen(r, el) {
        let l = Math.max(0, r.left),
            t = Math.max(0, r.top),
            b = Math.min(innerHeight, r.bottom),
            right = Math.min(innerWidth, r.right);
        for (let p = el; p; p = p.parentElement) {
            const s = getComputedStyle(p),
                q = p.getBoundingClientRect();
            if (/hidden|clip|scroll|auto/.test(s.overflowX)) {
                l = Math.max(l, q.left);
                right = Math.min(right, q.right)
            }
            if (/hidden|clip|scroll|auto/.test(s.overflowY)) {
                t = Math.max(t, q.top);
                b = Math.min(b, q.bottom)
            }
        }
        if (right <= l || b <= t) return false;
        let hit = document.elementFromPoint((l + right) / 2, (t + b) / 2);
        return !!hit && (hit === el || el.contains(hit) || hit.contains(el));
    }

    function path(el, root) {
        const parts = [];
        while (el && el !== root) {
            let parent = el.parentElement;
            if (!parent) break;
            let i = Array.prototype.indexOf.call(parent.children, el);
            const stable = el.getAttribute('data-item-id') || el.getAttribute('data-document-id') || el.getAttribute('data-effect-id') || el.getAttribute('data-combatant-id');
            parts.push(el.tagName.toLowerCase() + ':' + (stable ? 'id=' + encodeURIComponent(stable).slice(0, 100) : i));
            el = parent;
        }
        return parts.reverse().join('/');
    }

    function fragments(root, inputs = false) {
        const out = [];
        const walk = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
        let n;
        while (n = walk.nextNode()) {
            if (out.length >= 280) { dropped++; break; }
            if (n.nodeType === Node.TEXT_NODE) {
                let el = n.parentElement,
                    t = norm(n.textContent);
                if (!t || !visible(el)) continue;
                let range = document.createRange();
                range.selectNodeContents(n);
                if (range.getClientRects().length && [...range.getClientRects()].every(r => onScreen(r, el))) out.push({
                    key: path(el, root) + '/text:' + Array.prototype.indexOf.call(el.childNodes, n),
                    text: t.slice(0, 1000)
                });
            } else if (visible(n) && onScreen(n.getBoundingClientRect(), n)) {
                if (inputs && !n.matches('textarea') && (n.matches('input[type=number],select,input[name="name"],input[name="actor.name"],input[name="system.name"]') || /^[-+]?\d+(?:\.\d+)?$/.test(n.value || '') || config.notes) && n.matches('input[type=number],input[type=text],input:not([type]),textarea,select')) {
                    if (/password|secret|token|api.?key|email|login|search/i.test([n.name, n.id, n.placeholder, n.getAttribute('autocomplete')].join(' '))) continue;
                    let v = n.tagName === 'SELECT' ? n.selectedOptions[0]?.textContent : n.value;
                    if (norm(v)) out.push({
                        key: path(n, root) + '/value',
                        text: norm(v).slice(0, 1000)
                    });
                }
                // Only visible semantic icon labels. Do not read data-tooltip or embedded JSON/HTML.
                if (n.matches('i,svg,img,[role=img]')) {
                    let v = norm(n.getAttribute('aria-label') || n.getAttribute('alt') || n.getAttribute('title'));
                    if (v && v.length <= 200 && !/[<>]/.test(v)) out.push({
                        key: path(n, root) + '/label',
                        text: '[Icon: ' + v + ']'
                    });
                }
            }
        }
        return out;
    }

    function section(el) {
        const active = [...el.querySelectorAll('nav [data-tab].active, nav [data-tab][aria-selected=true], [role=tab][aria-selected=true], .tabs [data-tab].active, .tab.active[data-tab], [data-action=tab][data-tab].active, [data-tab][aria-current=true]')].filter(visible);
        const map = {
            attributes: 'attributes',
            stats: 'attributes',
            skills: 'attributes',
            character: 'attributes',
            actions: 'actions',
            abilities: 'actions',
            talents: 'actions',
            inventory: 'inventory',
            equipment: 'inventory',
            items: 'inventory',
            goals: 'goals',
            connections: 'goals',
            biography: 'biography',
            bio: 'biography',
            description: 'biography',
            effects: 'effects',
            conditions: 'effects'
        };
        for (const a of active) {
            const id = norm(a.getAttribute('data-tab') || a.getAttribute('aria-controls') || a.id).toLowerCase();
            if (map[id]) return {
                kind: map[id],
                id
            };
        }
        return {
            kind: 'character',
            id: active.length ? norm(active[0].getAttribute('data-tab') || active[0].id).slice(0, 100) : 'unidentified'
        };
    }
    // Structured observations are derived only from rendered controls and rows.
    function structured(root, kind) {
        const rows = [],
            seen = new Set();
        const add = (group, label, value, extra = '', key = '') => {
            label = norm(label).slice(0, 180);
            value = norm(value).slice(0, 700);
            extra = norm(extra).slice(0, 700);
            key = (key || group + '/' + label).slice(0, 500);
            if (!label || !value || seen.has(key) || rows.length >= 100) return;
            seen.add(key);
            rows.push({
                group,
                label,
                value,
                extra,
                key
            });
        };
        const fs = el => fragments(el, kind !== 'chat' && kind !== 'combat').map(f => f.text).filter(t => !t.startsWith('[Icon:'));
        const shown = el => visible(el) && onScreen(el.getBoundingClientRect(), el);
        const number = v => /^[+-]?\d+(?:\.\d+)?$/.test(v);
        const fieldNames = {
            str: 'STR',
            spd: 'SPD',
            int: 'INT',
            wil: 'WIL',
            awa: 'AWA',
            pre: 'PRE',
            phy: 'Physical defense',
            cog: 'Cognitive defense',
            spi: 'Spiritual defense',
            hea: 'Health',
            foc: 'Focus',
            inv: 'Investiture'
        };
        const resource = {
            hea: {},
            foc: {},
            inv: {}
        };
        for (const el of root.querySelectorAll('input,select,textarea')) {
            if (!shown(el)) continue;
            const name = el.name || '';
            const v = norm(el.value);
            if (!number(v)) continue;
            let m = name.match(/^system\.resources\.(hea|foc|inv)\.(value|max(?:\.value)?)$/i);
            if (m) {
                resource[m[1]][m[2].startsWith('max') ? 'max' : 'current'] = v;
                continue;
            }
            m = name.match(/^system\.(attributes|defenses)\.(str|spd|int|wil|awa|pre|phy|cog|spi)(?:\.value)?$/i);
            if (m) add('Stats', fieldNames[m[2]], v);
            if (name === 'system.level' || name === 'system.level.value') add('Stats', 'Level', v);
        }
        for (const [k, v] of Object.entries(resource))
            if (v.current !== undefined && v.max !== undefined) add('Resources', fieldNames[k], v.current + '/' + v.max);
        // Label/value containers: never join unrelated numbers from a whole sheet.
        const labels = /^(STR|SPD|INT|WIL|AWA|PRE|Health|Focus|Investiture|Level|Deflect|Move(?:ment)?|Recover(?:y)?|Sense|Physical defense|Cognitive defense|Spiritual defense)$/i;
        for (const el of root.querySelectorAll('label,span,div,p,dt,h3,h4')) {
            if (!shown(el) || el.children.length > 0) continue;
            let label = norm(el.textContent);
            if (!labels.test(label)) continue;
            for (let p = el.parentElement, n = 0; p && p !== root && n < 2; p = p.parentElement, n++) {
                let parts = fs(p);
                if (parts.length > 5 || !parts.some(t => t.toLowerCase() === label.toLowerCase())) break;
                let nums = parts.filter(t => number(t)),
                    ratio = parts.find(t => /^\d+\s*\/\s*\d+$/.test(t));
                if (/^(health|focus|investiture)$/i.test(label)) {
                    if (ratio) add('Resources', label[0].toUpperCase() + label.slice(1).toLowerCase(), ratio.replace(/\s/g, ''));
                } else if (nums.length === 1) add('Stats', label.length === 3 ? label.toUpperCase() : label[0].toUpperCase() + label.slice(1), nums[0]);
            }
        }
        // Explicit inline labels, e.g. a rendered compact summary or accessible label.
        for (const f of fragments(root, true)) {
            let m = f.text.match(/^(Health|Focus|Investiture)\s*:?\s*(\d+)\s*\/\s*(\d+)$/i);
            if (m) add('Resources', m[1][0].toUpperCase() + m[1].slice(1).toLowerCase(), m[2] + '/' + m[3]);
        }
        // Prefer semantic rows, with stable rendered item IDs where available. Keep columns together.
        const groups = {
            inventory: 'Inventory',
            actions: 'Abilities',
            attributes: 'Skills',
            goals: 'Goals & connections',
            effects: 'Effects & injuries',
            biography: 'Biography',
            character: 'Character',
            chat: 'Chat',
            combat: 'Combat'
        };
        const selector = '[data-item-id],[data-effect-id],[data-goal-id],[data-connection-id],[data-combatant-id],tr,[role=row],.item,.skill,.goal,.connection,.effect,.combatant,.action-row,.item-row,.skill-row,.goal-row,.effect-row,.connection-row,.injury-row,.item-list-row,.action-list-row,.condition-row';
        const candidates = [...root.querySelectorAll(selector)].filter(shown);
        for (const el of candidates) {
            if (candidates.some(x => x !== el && el.contains(x))) continue;
            let parts = fs(el);
            if (!parts.length || parts.length > 30) continue;
            let nameEl = [...el.querySelectorAll('.item-name,.skill-name,.goal-name,.connection-name,.effect-name,.combatant-name,.name,.item-label,.skill-label,.goal-label,.effect-label,[data-field="name"]')].find(shown);
            let label = nameEl ? fs(nameEl).join(' ') : parts[0];
            if (!label || number(label)) continue;
            let cells = [...el.querySelectorAll('td,[role=cell],.quantity,.weight,.cost,.uses,.duration,.progress,.modifier')].filter(shown).map(x => fs(x).join(' ')).filter(Boolean);
            let rest = parts.slice(1).filter(t => t !== label).join(' · ');
            let detail = rest || cells.join(' | ');
            // Only an explicitly visible heading can identify an item category.
            let category = '';
            for (let a = el.parentElement, depth = 0; a && a !== root && depth < 4; a = a.parentElement, depth++) {
                const h = [...a.children].find(x => shown(x) && x.matches('h2,h3,h4,header,.section-header,.item-list-header,.list-header,.category-header'));
                if (h) {
                    let words = fs(h);
                    if (words.length && /^(Weapons|Armor|Equipment|Loot|Currency|Surges|Warrior Actions|Stoneward Actions|Stormlight Actions|Miscellaneous Actions|Goals|Connections|Injuries|Conditions|Temporary Effects|Passive Effects|Inactive Effects)$/i.test(words[0])) {
                        category = words[0];
                        break;
                    }
                }
            }
            if (category) detail = category + (detail ? ' | ' + detail : '');
            const quantity = [...el.querySelectorAll('input[name*="quantity"],input[data-field="quantity"],.quantity input,.quantity [contenteditable=false],.quantity,.item-quantity,.item-quantity input,[data-field=quantity]')].find(shown);
            let qty = quantity ? norm(quantity.value ?? fs(quantity).join(' ')) : '';
            if (!number(qty)) qty = '';
            let stable = el.getAttribute('data-item-id') || el.getAttribute('data-effect-id') || el.getAttribute('data-goal-id') || el.getAttribute('data-connection-id') || el.getAttribute('data-combatant-id');
            add(groups[kind] || 'Character', label, kind === 'inventory' ? (qty || 'Quantity unconfirmed') : (detail || 'Observed'), kind === 'inventory' ? detail : '', kind + '/' + (stable || path(el, root)));
        }
        if (kind === 'biography')
            for (const el of root.querySelectorAll('section,.biography,.appearance,.notes')) {
                if (!shown(el)) continue;
                const parts = fs(el);
                if (parts.length >= 2 && /^(Biography|Appearance|Notes)$/i.test(parts[0])) add('Biography', parts[0], parts.slice(1).join(' '));
            }
        if (kind === 'combat' || kind === 'chat') {
            // Keep a complete visible card as evidence; only explicitly labeled results are interpreted.
            const parts = fragments(root, false).map(f => f.text);
            if (parts.length) add(kind === 'chat' ? 'Chat' : 'Combat', kind === 'chat' ? 'Visible chat card' : 'Visible tracker', parts.join(' · ').slice(0, 700));
        }
        return rows;
    }

    function chatTime(card) {
        const t = [...card.querySelectorAll('time,.message-timestamp,.timestamp')].find(el => visible(el) && onScreen(el.getBoundingClientRect(), el));
        if (!t) return {};
        const raw = t.getAttribute('datetime');
        if (raw && Number.isFinite(Date.parse(raw))) return {
            event_time: new Date(raw).toISOString()
        };
        const age = norm(t.innerText);
        return age ? {
            event_age: age.slice(0, 100)
        } : {};
    }

    function snapshot(kind, fs, extra = {}) {
        let text = fs.map(f => f.text).join('\n').slice(0, 16000);
        return {
            kind,
            text,
            fragments: fs.slice(0, 280),
            ...extra
        };
    }

    function snapshots() {
        const out = [];
        if (!config) return out;
        // Only rendered DOM in the explicitly paired tab. Never use Foundry game objects, hidden state or network APIs.
        const windows = [...document.querySelectorAll('.application,.window-app,.actor.sheet,.sheet.actor,.actor-sheet,.character-sheet,app-actor-sheet')].filter(el => visible(el) && !el.matches('.journal,.journal-entry,.item') && (el.matches('.actor,.actor-sheet,.character-sheet,.cosmere.sheet,app-actor-sheet') || el.querySelector('app-actor-resource,app-actor-attributes,app-character-header,.actor-name')));
        const canonical = v => norm(v).normalize('NFKC').replace(/[“”]/g, '"').toLowerCase();
        const wanted = canonical(config.actor);
        const matches = windows.filter(el => {
            const inputs = [...el.querySelectorAll('input[name="name"],input[name="actor.name"],input[name="system.name"],header h1 input,.character-name input,.actor-name input')].filter(x => visible(x) && onScreen(x.getBoundingClientRect(), x));
            const names = inputs.length ? inputs.map(x => x.value) : [...el.querySelectorAll('.window-title,h1,.actor-name,.character-name,.charname')].filter(visible).flatMap(x => fragments(x).map(f => f.text));
            return names.some(name => {
                const v = canonical(name);
                return v === wanted || v.startsWith(wanted + ' "');
            });
        });
        diagnostic = 'Matching sheets: ' + matches.length + '. Open exactly one matching actor sheet.';
        if (matches.length === 1) {
            const el = matches[0],
                s = section(el);
            if (config.notes || s.kind !== 'biography') {
                const fs = fragments(el, true);
                if (fs.length) out.push(snapshot(s.kind, fs, {
                    actor: config.actor,
                    section: s.id,
                    structured: structured(el, s.kind)
                }));
            }
        } else if (!config.independent) return [];
        if (config.chat) {
            for (const root of document.querySelectorAll('#chat-log,#chat .chat-log,.chat-log')) {
                if (!visible(root)) continue;
                const cards = [...root.querySelectorAll('[data-message-id],.chat-message')].filter(visible);
                for (const card of cards) {
                    let fs = fragments(card);
                    if (!fs.length) continue;
                    let id = norm(card.getAttribute('data-message-id') || card.id).slice(0, 150);
                    out.push(snapshot('chat', fs, {
                        message_id: id,
                        structured: structured(card, "chat"),
                        ...chatTime(card)
                    }));
                }
                break;
            }
        }
        if (config.combat) {
            for (const root of document.querySelectorAll('#combat-tracker,#combat .combat-tracker,#combat,.combat-tracker')) {
                if (!visible(root)) continue;
                let fs = fragments(root);
                if (fs.length) {
                    out.push(snapshot('combat', fs, {
                        structured: structured(root, 'combat')
                    }));
                    break;
                }
            }
        }
        return out;
    }
    let dropped = 0,
        queue = [];

    function batches(items) {
        const groups = [];
        let group = [],
            bytes = 0;
        // Keep independent chat/tracker records moving even during a large sheet transfer.
        const parts = [...items];
        while (parts.length) {
            const item = parts.shift();
            const size = new TextEncoder().encode(JSON.stringify(item)).length + 1;
            if (size > 100000) {
                const fs = item.fragments || [], rows = item.structured || [];
                if (!['chat', 'combat'].includes(item.kind) && fs.length > 1) {
                    const mid = Math.ceil(fs.length / 2), half = Math.ceil(rows.length / 2);
                    const fragment = (f, r) => ({ ...item, fragments: f, structured: r, text: f.map(x => x.text).join('\n').slice(0,16000) });
                    parts.push(fragment(fs.slice(0,mid), rows.slice(0,half)), fragment(fs.slice(mid), rows.slice(half)));
                } else dropped++;
                continue;
            }
            if (group.length >= 10 || bytes + size > 100000) {
                groups.push(group);
                group = [];
                bytes = 0;
            }
            group.push(item);
            bytes += size;
        }
        if (group.length) groups.push(group);
        return groups;
    }

    function stop(message = 'Stopped') {
        generation++;
        queue = [];
        dropped = 0;
        clearInterval(timer);
        timer = null;
        config = null;
        status = message;
    }
    async function tick() {
        if (!config || busy) return;
        const g = generation;
        busy = true;
        try {
            const ready = await chrome.runtime.sendMessage({
                type: 'chronicler-ready',
                token: config.token
            });
            if (g !== generation) return;
            if (ready?.code !== 200) {
                if (ready?.code === 409) queue = [];
                if (ready?.code === 401) {
                    stop('Session ended or incorrect code. Pair again.');
                    return;
                }
                status = ready?.code === 425 ? 'Paired. Waiting for desktop Start new session.' : ready?.code === 409 ? 'Desktop paused.' : 'Desktop connection unavailable (' + (ready?.code || 'offline') + ').';
                return;
            }
            if (config.page && location.origin + location.pathname !== config.page) {
                stop('Game changed. Pair again.');
                return;
            }
            if (!queue.length) queue = batches(snapshots());
            if (!queue.length) {
                status = dropped ? 'Oversized records skipped: ' + dropped : 'Waiting. ' + diagnostic;
                return;
            }
            const kinds = new Set();
            for (let count = 0; queue.length && count < 6; count++) {
                const r = await chrome.runtime.sendMessage({
                    type: 'chronicler-snapshot',
                    token: config.token,
                    snapshots: queue[0]
                });
                if (g !== generation) return;
                if (r?.code === 401) {
                    stop('Pair again.');
                    return;
                }
                if (r?.code !== 200) {
                    if (r?.code === 409) queue = [];
                    if ([400,413].includes(r?.code)) { dropped += queue.shift().length; status = 'Rejected data. Skipped '+dropped+' records.'; return; }
                    status = r?.code === 507 ? 'Storage error. Retrying.' : 'Pending transfer (' + (r?.code || 'offline') + ').';
                    return;
                }
                queue.shift().forEach(x => kinds.add(x.kind));
            }
            status = 'Captured ' + [...kinds].join(', ') + ' at ' + new Date().toLocaleTimeString() + ' · queued ' + queue.length + ' · skipped ' + dropped;
        } catch (e) {
            if (g === generation) status = 'Capture error: ' + e.message;
        } finally {
            busy = false;
        }
    }
    chrome.runtime.onMessage.addListener((m, s, reply) => {
        if (s.id !== chrome.runtime.id) return;
        if (m.type === 'start') {
            stop();
            config = m.config;
            status = 'Monitoring paired tab (background best effort).';
            timer = setInterval(tick, 4000);
            reply({
                status
            });
            tick();
        } else if (m.type === 'stop') {
            stop();
            reply({
                status
            });
        } else if (m.type === 'status') {
            reply({
                status
            });
        }
    });
    window.addEventListener('pagehide', () => stop());
})();
