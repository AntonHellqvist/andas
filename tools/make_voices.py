#!/usr/bin/env python3
"""Skapar röstpaket till Andas med ElevenLabs.

API-nyckeln läses från miljövariabeln ELEVENLABS_API_KEY eller från filen
~/.config/andas/elevenlabs_key (lägg den aldrig i repot).

  python3 tools/make_voices.py list                       # visa röster på ditt konto
  python3 tools/make_voices.py make <voice_id> <namn> [beskrivning]
  python3 tools/make_voices.py remove <namn>
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.error, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICES = os.path.join(ROOT, 'voices')
MANIFEST = os.path.join(VOICES, 'voices.json')
API = 'https://api.elevenlabs.io/v1'


def key():
    k = os.environ.get('ELEVENLABS_API_KEY')
    if not k:
        f = os.path.expanduser('~/.config/andas/elevenlabs_key')
        if os.path.exists(f):
            k = open(f).read().strip()
    if not k:
        sys.exit('Ingen API-nyckel. Sätt ELEVENLABS_API_KEY eller skapa ~/.config/andas/elevenlabs_key')
    return k


def req(path, body=None, raw=False):
    r = urllib.request.Request(API + path, method='POST' if body else 'GET',
                               headers={'xi-api-key': key(), 'Content-Type': 'application/json',
                                        'Accept': 'audio/mpeg' if raw else 'application/json'},
                               data=json.dumps(body).encode() if body else None)
    try:
        with urllib.request.urlopen(r, timeout=60) as res:
            data = res.read()
    except urllib.error.HTTPError as e:
        sys.exit(f'ElevenLabs svarade {e.code}: {e.read().decode(errors="replace")[:300]}')
    return data if raw else json.loads(data)


def phrases():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    m = re.search(r'/\*P\*/(\[.*?\])/\*P\*/', html, re.S)
    return json.loads(m.group(1))


def phash(t):
    x = 0x811c9dc5
    for b in t.encode('utf-8'):
        x ^= b
        x = (x * 0x01000193) & 0xffffffff
    return format(x, '08x')


def slug(name):
    s = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'rost'


def load_manifest():
    return json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else []


def save_manifest(m):
    os.makedirs(VOICES, exist_ok=True)
    json.dump(m, open(MANIFEST, 'w'), ensure_ascii=False, indent=1)


def cmd_list():
    for v in req('/voices')['voices']:
        lab = v.get('labels') or {}
        extra = ', '.join(f'{k}: {val}' for k, val in lab.items() if val)
        print(f"{v['voice_id']}  {v['name']}  ({extra})")


def cmd_make(voice_id, name, desc=''):
    vid = slug(name)
    out = os.path.join(VOICES, vid)
    os.makedirs(out, exist_ok=True)
    ph = phrases()
    for i, t in enumerate(ph, 1):
        f = os.path.join(out, phash(t) + '.mp3')
        if os.path.exists(f):
            continue
        audio = req(f'/text-to-speech/{voice_id}?output_format=mp3_44100_128', {
            'text': t, 'model_id': 'eleven_multilingual_v2',
            'voice_settings': {'stability': 0.6, 'similarity_boost': 0.8, 'style': 0.1, 'speed': 0.9}}, raw=True)
        open(f, 'wb').write(audio)
        print(f'{i}/{len(ph)}  {t}')
        time.sleep(0.3)
    m = [x for x in load_manifest() if x['id'] != vid]
    m.append({'id': vid, 'name': name, 'desc': desc, 'voice_id': voice_id})
    save_manifest(m)
    print(f'Klart: röstpaketet "{name}" ligger i voices/{vid}/')


def cmd_remove(name):
    vid = slug(name)
    shutil.rmtree(os.path.join(VOICES, vid), ignore_errors=True)
    save_manifest([x for x in load_manifest() if x['id'] != vid])
    print('Borttaget:', vid)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['list']:
        cmd_list()
    elif a[:1] == ['make'] and len(a) >= 3:
        cmd_make(a[1], a[2], a[3] if len(a) > 3 else '')
    elif a[:1] == ['remove'] and len(a) == 2:
        cmd_remove(a[1])
    else:
        print(__doc__)
