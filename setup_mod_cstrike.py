#!/usr/bin/env python3
"""Add Blixibon's CS:S weapons (github.com/Blixibon/css_weapons_in_hl2) to olive-sp
and build them into game/mod_cstrike. Nothing is committed or pushed."""
import io, os, re, shutil, struct, subprocess, sys, tempfile, urllib.request, zipfile

REPO = os.path.dirname(os.path.abspath(__file__))
STEAM = os.path.expanduser('~/.local/share/Steam/steamapps/common')
SDK = STEAM + '/Source SDK Base 2013 Singleplayer'
CSS = STEAM + '/counter-strike source/cstrike'
MOD = REPO + '/game/mod_cstrike'
PATCH = 'https://github.com/Blixibon/source-sdk-2013/compare/0d8dcee...cb81e51.diff'
ASSETS = ('https://github.com/Blixibon/css_weapons_in_hl2/releases/download/'
          'v1.1.1/css_weapons_in_hl2_v1-1-1.zip')
VPCS = [REPO + '/src/game/client/client_hl2.vpc', REPO + '/src/game/server/server_hl2.vpc']

def fetch(url):
    print('downloading', url)
    with urllib.request.urlopen(url) as r:
        return r.read()

def git_apply(patch, *flags):
    return subprocess.run(['git', '-C', REPO, 'apply', '-p2', *flags, '-'],
                          input=patch, capture_output=True)

def vpk_read(wanted):
    """Read one file from the SDK Base's HL2 VPKs."""
    loose = f'{SDK}/hl2/{wanted}'
    if os.path.exists(loose):
        return open(loose, 'rb').read()
    for pak in ('hl2_misc',):
        base = f'{SDK}/hl2/{pak}_'
        data = open(base + 'dir.vpk', 'rb').read()
        ver, tree = struct.unpack_from('<II', data, 4)
        head = pos = 12 if ver == 1 else 28

        def text():
            nonlocal pos
            end = data.index(b'\0', pos)
            value = data[pos:end].decode('latin1')
            pos = end + 1
            return value

        while ext := text():
            while folder := text():
                while name := text():
                    _, pre, arc, off, size, _ = struct.unpack_from('<IHHIIH', data, pos)
                    pos += 18
                    body = data[pos:pos + pre]
                    pos += pre
                    if f'{folder}/{name}.{ext}'.lower() != wanted:
                        continue
                    if arc == 0x7fff:
                        return body + data[head + tree + off:][:size]
                    with open('%s%03d.vpk' % (base, arc), 'rb') as f:
                        f.seek(off)
                        return body + f.read(size)
    sys.exit('not found in HL2 VPKs: ' + wanted)

def block_end(s, name):
    """Return (start, end) of the inside of the first  name { ... }  block."""
    m = re.search(r'(?mi)^[ \t]*"?%s"?[ \t]*(//.*)?\r?\n\s*\{' % name, s)
    depth, i = 1, m.end()
    while depth:
        if s.startswith('//', i):
            i = s.index('\n', i)
        depth += {'{': 1, '}': -1}.get(s[i], 0)
        i += 1
    return m.end(), i - 1

def write_new(path, data):
    """Write a file unless it already exists."""
    if os.path.exists(path):
        print('kept existing', path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)

# 0. Checks
for need in (REPO + '/src/buildhl2_32', CSS + '/cstrike_pak_dir.vpk',
             SDK + '/hl2/hl2_misc_dir.vpk', REPO + '/game/mod_hl2/gameinfo.txt'):
    if not os.path.exists(need):
        sys.exit('missing: ' + need)

# 1. Code
patch = fetch(PATCH)
if os.path.exists(REPO + '/src/game/shared/hl2/weapon_css_base.h'):
    print('weapon code is already applied')
else:
    check = git_apply(patch, '--check')
    if check.returncode:
        sys.exit('Patch does not apply, nothing changed:\n' + check.stderr.decode())
    result = git_apply(patch)
    if result.returncode:
        sys.exit(result.stderr.decode())
    print('weapon code applied')

# 2. Assets, scripts and resources
os.makedirs(MOD + '/bin', exist_ok=True)
with zipfile.ZipFile(io.BytesIO(fetch(ASSETS))) as z:
    for info in z.infolist():
        if not info.is_dir() and '..' not in info.filename:
            write_new(f'{MOD}/{info.filename}', z.read(info))

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(['git', 'clone', '-q', '--depth', '1',
                    'https://github.com/Blixibon/css_weapons_in_hl2', tmp], check=True)
    for name in os.listdir(tmp + '/scripts'):
        write_new(f'{MOD}/scripts/{name}', open(f'{tmp}/scripts/{name}', 'rb').read())
    write_new(MOD + '/resource/mod_cstrike_english.txt',
              open(tmp + '/resourcesrc/localization_english.txt', 'rb').read())
    fonts = open(tmp + '/resourcesrc/ClientScheme.res', encoding='latin1').read()

manifest = vpk_read('scripts/game_sounds_manifest.txt').decode('latin1')
end = manifest.rindex('}')
manifest = (manifest[:end] + '\t"precache_file"\t"scripts/game_sounds_weapons_css.txt"\n'
            + manifest[end:])
write_new(MOD + '/scripts/game_sounds_manifest.txt', manifest.encode('latin1'))

scheme = vpk_read('resource/clientscheme.res').decode('latin1')
a, b = block_end(fonts, 'Fonts')
pos = block_end(scheme, 'Fonts')[0]
scheme = scheme[:pos] + fonts[a:b] + scheme[pos:]
pos = block_end(scheme, 'CustomFontFiles')[0]
scheme = (scheme[:pos] + '\n\t\t"101"\t"resource/cs.ttf"\n\t\t"102"\t'
          '"resource/cs_hl2_custom.ttf"\n' + scheme[pos:])
write_new(MOD + '/resource/clientscheme.res', scheme.encode('latin1'))

# 3. gameinfo.txt, based on the working HL2 mod
info = open(REPO + '/game/mod_hl2/gameinfo.txt', encoding='latin1').read()
info = info.replace('"My First HL2 Mod"', '"Olive CS:S Weapons"')
info = info.replace('"HALF-LIFE\'"', '"OLIVE CS:S"')
info = re.sub(r'(?m)^\s*gamebin\s+hl2_mod/bin.*\n', '', info)
mounts = f'\t\t\tgame\t\t\t"{CSS}/cstrike_pak.vpk"\n\t\t\tgame\t\t\t"{CSS}"\n'
info, count = re.subn(r'(?m)^(\s*platform\s+\|all_source_engine_paths\|platform\s*\n)',
                      lambda m: mounts + m.group(1), info)
if count != 1:
    sys.exit('unexpected mod_hl2/gameinfo.txt layout; gameinfo not written')
write_new(MOD + '/gameinfo.txt', info.encode('latin1'))

# 4. Build the HL2 projects with mod_cstrike as the output folder
saved = {p: open(p, 'rb').read() for p in VPCS}
try:
    for path, body in saved.items():
        if b'"mod_hl2"' not in body:
            sys.exit('mod_hl2 not found in ' + path)
        open(path, 'wb').write(body.replace(b'"mod_hl2"', b'"mod_cstrike"'))
    # remove the linked libraries so they are linked and copied again
    for side in ('client', 'server'):
        for root, _, files in os.walk(f'{REPO}/src/game/{side}'):
            if f'obj_{side}_hl2' in root and side + '.so' in files:
                os.remove(f'{root}/{side}.so')
    code = subprocess.run(['./buildhl2_32'], cwd=REPO + '/src').returncode
finally:
    for path, body in saved.items():
        open(path, 'wb').write(body)

missing = [n for n in ('client.so', 'server.so') if not os.path.exists(f'{MOD}/bin/{n}')]
if code or missing:
    sys.exit(f'BUILD FAILED. The log is at {REPO}/src/buildhl2_32.log')
print('\nDone. Built into', MOD + '/bin')
