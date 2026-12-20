"""Render Markdown locally in a Tk Text widget, without executing HTML or links."""
from markdown_it import MarkdownIt
from tkinter import font

PARSER = MarkdownIt('commonmark', {'html': False}).enable('table').enable('strikethrough')


def configure(widget, palette):
    base = font.Font(root=widget, font=widget.cget('font'))
    fonts = {'base': base}
    for name, opts in {
        'bold': {'weight': 'bold'}, 'italic': {'slant': 'italic'},
        'bolditalic': {'weight': 'bold', 'slant': 'italic'},
        'strike': {'overstrike': True}, 'code': {'family': 'Consolas'},
        'h1': {'family': 'Georgia', 'size': 18, 'weight': 'bold'},
        'h2': {'family': 'Georgia', 'size': 15, 'weight': 'bold'},
        'h3': {'family': 'Segoe UI', 'size': 12, 'weight': 'bold'},
    }.items():
        f = base.copy(); f.configure(**opts); fonts[name] = f
        widget.tag_configure(name, font=f)
    widget._journal_fonts = fonts  # keep Tk font handles alive
    for tag in ('h1', 'h2', 'h3'):
        widget.tag_configure(tag, foreground=palette['gold'], spacing1=8, spacing3=4)
    widget.tag_configure('code', background=palette['panel'], foreground=palette['gold'])
    widget.tag_configure('quote', foreground=palette['muted'], lmargin1=16, lmargin2=16)
    widget.tag_configure('list', lmargin1=12, lmargin2=26)
    widget.tag_configure('link', foreground=palette['green'], underline=True)
    widget.tag_raise('bolditalic', 'italic')
    for tag in ('h1','h2','h3','code'):
        widget.tag_raise(tag, 'bolditalic')


def render(widget, value):
    """Render headings, emphasis, lists, quotations, tables and code as text tags."""
    widget.configure(state='normal')
    try:
        widget.delete('1.0', 'end')
        blocks = PARSER.parse(value)
        lists = []; quote = 0; heading = None; table_head = False; cell_count = 0
        def add(text, extra=()):
            tags = list(extra)
            if heading: tags.append(heading)
            if quote: tags.append('quote')
            if lists: tags.append('list')
            if table_head: tags.append('bold')
            if 'bold' in tags and 'italic' in tags: tags.append('bolditalic')
            widget.insert('end', text, tuple(tags))
        def inline(children):
            active = []
            styles = {'strong':'bold','em':'italic','s':'strike','link':'link'}
            for t in children or []:
                if t.type.endswith('_open') and t.type[:-5] in styles:
                    active.append(styles[t.type[:-5]])
                elif t.type.endswith('_close') and t.type[:-6] in styles:
                    style = styles[t.type[:-6]]
                    if style in active: active.remove(style)
                elif t.type == 'code_inline': add(t.content, (*active, 'code'))
                elif t.type in ('softbreak','hardbreak'): add('\n', active)
                elif t.type == 'image': add(t.content or '[Image]', active)
                else: add(t.content, active)
        for t in blocks:
            typ = t.type
            if typ == 'heading_open': heading = 'h'+str(min(int(t.tag[1:]),3))
            elif typ == 'heading_close': add('\n'); heading = None
            elif typ == 'inline': inline(t.children)
            elif typ == 'paragraph_close': add('\n' if lists or t.hidden else '\n\n')
            elif typ in ('bullet_list_open','ordered_list_open'):
                lists.append([typ, int(t.attrGet('start') or 1)])
            elif typ in ('bullet_list_close','ordered_list_close'):
                lists.pop()
                if not lists: add('\n')
            elif typ == 'list_item_open':
                kind, num = lists[-1]
                add('    '*(len(lists)-1) + (f'{num}. ' if kind=='ordered_list_open' else '• '))
                lists[-1][1] += 1
            elif typ == 'blockquote_open': quote += 1
            elif typ == 'blockquote_close': quote -= 1
            elif typ in ('fence','code_block'): add(t.content, ('code',)); add('\n')
            elif typ == 'hr': add('────────────────────\n\n', ('quote',))
            elif typ == 'thead_open': table_head = True
            elif typ == 'thead_close': table_head = False
            elif typ == 'tr_open': cell_count = 0
            elif typ in ('th_open','td_open'):
                if cell_count: add('   │   ')
                cell_count += 1
            elif typ == 'tr_close': add('\n')
            elif typ == 'table_close': add('\n')
    except Exception:
        # Keep notes readable even if rendering fails unexpectedly.
        widget.delete('1.0', 'end'); widget.insert('1.0', value)
    finally:
        widget.configure(state='disabled')
