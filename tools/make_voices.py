#!/usr/bin/env python3
"""Skapar röstpaket till Andas med ElevenLabs.

API-nyckeln läses från miljövariabeln ELEVENLABS_API_KEY eller från filen
~/.config/andas/elevenlabs_key (lägg den aldrig i repot).

  python3 tools/make_voices.py list                       # visa röster på ditt konto
  python3 tools/make_voices.py make <voice_id> <namn> [beskrivning] [--en]
  python3 tools/make_voices.py remove <namn>
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.error, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICES = os.path.join(ROOT, 'voices')
MANIFEST = os.path.join(VOICES, 'voices.json')
API = 'https://api.elevenlabs.io/v1'



EN = {
 'Gör dig redo': 'Get ready.', 'Andas in': 'Breathe in.', 'Lite till': 'A little more.', 'Andas ut': 'Breathe out.',
 'Håll': 'Hold.', 'Bra jobbat': 'Well done.', 'Andas in. Andas ut.': 'Breathe in. Breathe out.',
 'Sätt i munstycket. Trettio kraftfulla andetag.': 'Put in the mouthpiece. Thirty powerful breaths.',
 'Fem': 'Five.', 'Tio': 'Ten.', 'Femton': 'Fifteen.', 'Tjugo': 'Twenty.', 'Sista fem': 'Last five.',
 'Hög ton, andas in på tre steg. Låg ton, andas ut på tre.': 'High tone, breathe in for three steps. Low tone, breathe out for three.',
 'Hög ton, andas in på tre steg. Låg ton, andas ut på två.': 'High tone, breathe in for three steps. Low tone, breathe out for two.',
 'Hög ton, andas in på två steg. Låg ton, andas ut på två.': 'High tone, breathe in for two steps. Low tone, breathe out for two.',
 'Hög ton, andas in på två steg. Låg ton, andas ut på ett.': 'High tone, breathe in for two steps. Low tone, breathe out for one.',
 'Börja gå i lugn takt och andas lugnt genom näsan.': 'Start walking at an easy pace, and breathe calmly through your nose.',
 'Andas lugnt genom näsan': 'Breathe calmly through your nose.', 'Andas ut lugnt': 'Breathe out gently.',
 'Håll för näsan och gå': 'Pinch your nose, and keep walking.', 'Andas': 'Breathe.', 'Andas lugnt. Bra jobbat.': 'Breathe calmly. Well done.',
 'Sitt eller stå rakt. Lägg händerna på magen.': 'Sit or stand tall. Place your hands on your belly.',
 'Lägg händerna på revbenen och andas ut åt sidorna.': 'Place your hands on your ribs, and breathe into your sides.',
 'Nu full andning. Fyll magen, revbenen och bröstet.': 'Now, full breathing. Fill your belly, your ribs, and your chest.',
 'Armarna över huvudet. Luta dig åt vänster.': 'Arms overhead. Lean to the left.', 'Byt sida och luta dig åt höger.': 'Switch sides, and lean to the right.',
 'Armarna ner. Andas lugnt.': 'Arms down. Breathe calmly.', 'In i magen': 'Into your belly.', 'Långsamt ut': 'Slowly out.',
 'Vidga revbenen': 'Expand your ribs.', 'Fyll hela vägen': 'Fill all the way up.', 'Töm helt': 'Empty completely.',
 'Andas in i höger sida': 'Breathe into your right side.', 'Ut och luta mer': 'Out, and lean a little further.',
 'Andas in i vänster sida': 'Breathe into your left side.',
}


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
    # Systemets curl används (har macOS certifikat); nyckeln skickas via stdin, inte som argument.
    import subprocess, tempfile
    cfg = f'header = "xi-api-key: {key()}"\nheader = "Content-Type: application/json"\n'
    cfg += f'header = "Accept: {"audio/mpeg" if raw else "application/json"}"\n'
    args = ['curl', '-sS', '--max-time', '90', '-K', '-', '-w', '\n%{http_code}', API + path]
    tmp = None
    if body:
        tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        json.dump(body, tmp); tmp.close()
        args[1:1] = ['-X', 'POST', '--data-binary', '@' + tmp.name]
    try:
        res = subprocess.run(args, input=cfg.encode(), capture_output=True)
    finally:
        if tmp: os.unlink(tmp.name)
    if res.returncode:
        sys.exit('curl misslyckades: ' + res.stderr.decode(errors='replace'))
    data, _, code = res.stdout.rpartition(b'\n')
    if code != b'200':
        sys.exit(f'ElevenLabs svarade {code.decode()}: {data.decode(errors="replace")[:300]}')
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


def cmd_make(voice_id, name, desc='', lang='sv'):
    vid = slug(name)
    out = os.path.join(VOICES, vid)
    os.makedirs(out, exist_ok=True)
    ph = phrases()
    if lang == 'en':
        miss = [t for t in ph if t not in EN]
        if miss: sys.exit('Saknar engelsk översättning: ' + ', '.join(miss))
    for i, t in enumerate(ph, 1):
        f = os.path.join(out, phash(t) + '.mp3')
        if os.path.exists(f):
            continue
        audio = req(f'/text-to-speech/{voice_id}?output_format=mp3_44100_128', {
            'text': EN[t] if lang == 'en' else t, 'model_id': 'eleven_multilingual_v2',
            'voice_settings': {'stability': 0.6, 'similarity_boost': 0.8, 'style': 0.1, 'speed': 0.9}}, raw=True)
        open(f, 'wb').write(audio)
        print(f'{i}/{len(ph)}  {t}')
        time.sleep(0.3)
    m = [x for x in load_manifest() if x['id'] != vid]
    m.append({'id': vid, 'name': name, 'desc': desc, 'lang': lang, 'voice_id': voice_id})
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
        lang = 'en' if '--en' in a else 'sv'
        a = [x for x in a if x != '--en']
        cmd_make(a[1], a[2], a[3] if len(a) > 3 else '', lang)
    elif a[:1] == ['remove'] and len(a) == 2:
        cmd_remove(a[1])
    else:
        print(__doc__)
