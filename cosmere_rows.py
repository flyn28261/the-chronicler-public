"""Read only rendered fragments; never infer icon state or unobserved values."""
import re
from collections import defaultdict

def row(group,label,value,key,extra=''):
    return dict(group=group,label=label,value=value,key=key,extra=extra)

def normalize(s):
    return ' '.join(s.casefold().split())

def header_name(record):
    names={f['text'].strip() for f in record.get('fragments',[]) if re.search(r'/header:\d+/div:\d+/h1:\d+/input:\d+/value$',f.get('key','')) and f.get('text','').strip()}
    return next(iter(names)) if len(names)==1 else None

def actor_names(items):
    # Only link a search alias to a full name when a rendered header establishes it.
    # Ambiguous aliases remain separate, even within one campaign.
    links=defaultdict(set); displays={}
    for r in items:
        name=header_name(r); a=r.get('actor','Unknown character')
        if name:
            k=normalize(name); displays[k]=name; links[normalize(a)].add(k)
    def identify(r):
        a=r.get('actor','Unknown character'); n=normalize(a); h=header_name(r)
        if h:return displays.get(normalize(h),h)
        if n in displays:return displays[n]
        matches=links.get(n,set())
        if len(matches)==1:return displays[next(iter(matches))]
        return a
    return identify

def recover(record):
    fs=record.get('fragments',[]); found=[]; replaced=set()
    buckets=defaultdict(list)
    for f in fs:
        k=f.get('key',''); v=f.get('text','').strip()
        m=re.search(r'(app-(?:actor-equipment-list|actor-actions-list|character-goals-list|character-connections-list|actor-injuries-list|actor-effects-list):\d+/ul:\d+)/li:([^/]+)/(.*)',k)
        if m:buckets[(m.group(1),m.group(2))].append((m.group(3),v))
    headers={p:dict(vals).get('section:0/span:0/text:0','') for (p,i),vals in buckets.items() if i=='0'}
    for (p,i),pairs in buckets.items():
        d=dict(pairs); cat=headers.get(p,''); ident=p+'/li:'+i
        def get(k):return d.get(k,'')
        if i=='0':continue
        if 'equipment-list' in p:
            name=get('section:0/div:1/span:0/text:0'); qty=get('section:0/div:2/span:1/text:0'); weight=get('section:0/div:3/span:1/text:0')
            if name:
                traits=', '.join(v for k,v in pairs if k.startswith('section:0/div:1/span:1/') and v!=',')
                extra=' · '.join(x for x in [cat, 'Displayed weight: '+weight if weight else '',traits] if x)
                key='inventory/'+(i[3:] if i.startswith('id=') else ident)
                found.append(row('Inventory',name,qty if re.fullmatch(r'\d+(?:\.\d+)?',qty) else 'Quantity unconfirmed',key,extra)); replaced.add(('Inventory',key))
        elif 'actions-list' in p:
            name=get('section:0/span:1/text:0')
            if name and i.startswith('id='):
                action=get('section:0/div:2/i:0/text:0'); cost=get('section:0/div:3/span:0/text:0'); uses=' '.join(v for k,v in pairs if k.startswith('section:0/div:4/') and v)
                parts=['Action: '+(action or 'Unconfirmed'),'Cost: '+(cost or 'Unconfirmed'),'Uses: '+(uses or 'Unconfirmed')]
                key='actions/'+i[3:];found.append(row('Abilities',name,' · '.join(parts),key,cat));replaced.add(('Abilities',key))
        elif 'goals-list' in p or 'connections-list' in p:
            name=get('section:0/input:1/value')
            if name:
                isgoal='goals-list' in p; typ='Goal' if isgoal else 'Connection'
                found.append(row('Goals & connections',name,'Progress unconfirmed' if isgoal else 'Relationship details unconfirmed',typ+'/'+normalize(name),typ))
        elif 'injuries-list' in p or 'effects-list' in p:
            name=get('section:0/div:1/span:0/text:0')
            if not name:continue
            if 'injuries-list' in p:
                val=get('section:0/div:2/span:1/text:0') or 'Duration unconfirmed'; category='Injury'
            else:
                val='Source: '+get('section:0/div:2/span:0/text:0') if get('section:0/div:2/span:0/text:0') else 'Source unconfirmed';category=cat or 'Effect category unconfirmed'
            found.append(row('Effects & injuries',name,val,'effects/'+(i[3:] if i.startswith('id=') else ident),category))
    # Individual notes sections are separate DOM components; do not guess at collapsed sections.
    notes=defaultdict(list); skills=defaultdict(list)
    for f in fs:
        k=f.get('key','');v=f.get('text','').strip()
        m=re.search(r'(app-actor-notes-fields:\d+/div:\d+/div:\d+)/(.*)',k)
        if m:notes[m.group(1)].append((m.group(2),v))
        m=re.search(r'(.*/app-actor-skill:\d+)/(.*)',k)
        if m:skills[m.group(1)].append((m.group(2),v))
        if v in ('Ancestry','Culture','Heroic Path','Radiant Path') and re.search(r'app-character-(?:ancestry|culture|paths-list):',k) and k.endswith('/span:1/text:0'):
            peer=k.removesuffix('/span:1/text:0')+'/span:0/text:0'; match=next((g['text'] for g in fs if g['key']==peer),None)
            if match:found.append(row('Stats',v,match,'Stats/'+v))
    for p,pairs in notes.items():
        name=dict(pairs).get('h2:0/span:0/text:0'); body='\n'.join(v for k,v in pairs if k.startswith('div:1/') and v)
        if name and body:found.append(row('Biography',name,body,'Biography/'+name))
    for p,pairs in skills.items():
        d=dict(pairs); name=d.get('a:1/span:0/text:0'); num=d.get('div:0/span:1/text:0'); sign=d.get('div:0/span:0/text:0'); attr=d.get('div:2/span:0/text:0')
        if name and num and re.fullmatch(r'\d+',num) and sign in ('+','-','−') and attr in ('STR','SPD','INT','WIL','AWA','PRE'):
            found.append(row('Skills',name,sign+num,'Skills/'+name,attr))
    return found,replaced
