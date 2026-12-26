#!/usr/bin/env python3
"""UltraDLL: pick game code, build DLL or SO outputs into game/mod_ultra.
The first game you pick wins when two have a source file with the same name."""
import glob, os, re, shutil, struct, subprocess, sys

REPO = os.path.dirname(os.path.abspath(__file__))
if os.name == 'nt':
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\\Valve\\Steam') as key:
            steam_root = winreg.QueryValueEx(key, 'SteamPath')[0]
    except OSError:
        steam_root = os.path.join(os.environ.get('PROGRAMFILES(X86)', r'C:\\Program Files (x86)'), 'Steam')
    STEAM = os.path.join(steam_root, 'steamapps', 'common')
else:
    STEAM = os.path.expanduser('~/.local/share/Steam/steamapps/common')
SDK = STEAM + '/Source SDK Base 2013 Singleplayer'
SRC = REPO + '/src'
MOD = REPO + '/game/mod_ultra'

# key: (name, project it comes from, content folders to mount)
GAMES = {
    '1': ('Half-Life 2', 'hl2', [STEAM + '/Half-Life 2/hl2']),
    '2': ('Episodes', 'episodic', [STEAM + '/Half-Life 2/ep2', STEAM + '/Half-Life 2/episodic']),
    '3': ('Portal', 'portal', [STEAM + '/Portal/portal']),
    '4': ('CS:S weapons', 'hl2', [STEAM + '/counter-strike source/cstrike']),
}

def read(path):
    with open(path, encoding='latin1', newline='') as f:
        return f.read().replace('\r\n', '\n')

def base_name(path):
    return path.replace('\\', '/').split('/')[-1].lower()

def files_in(vpc):
    """(path, condition) for every $File, plus names removed with -$File."""
    text = re.sub(r'//.*', '', vpc)
    found, removed = [], set()
    for m in re.finditer(r'(-?)\$File\s+((?:"[^"\n]+"[ \t]*(?:\\\s*)?)+)(\[[^\]\n]*\])?', text):
        for path in re.findall(r'"([^"]+)"', m.group(2)):
            if m.group(1):
                removed.add(base_name(path))
            else:
                found.append((path, m.group(3) or ''))
    return found, removed

# Different files that define the same things: only the first one can be linked.
RIVALS = [{'clientmode_hlnormal.cpp', 'clientmode_portal.cpp'},
          {'hl2_client.cpp', 'portal_client.cpp'},
          {'npc_alyx.cpp', 'npc_alyx_episodic.cpp'}]

def merge(side, projects, css):
    """One project file made from several, earlier projects first."""
    vpcs = [read(f'{SRC}/game/{side}/{side}_{p}.vpc') for p in projects]
    base = vpcs[0]
    keep = lambda item: css or not base_name(item).startswith('weapon_css')

    removed = set()
    for vpc in vpcs:
        removed |= files_in(vpc)[1]
    seen = {base_name(p) for p, _ in files_in(base)[0]}
    extra = []
    for vpc in vpcs[1:] + ([read(f'{SRC}/game/{side}/{side}_hl2.vpc')] if css else []):
        for path, cond in files_in(vpc)[0]:
            name = base_name(path)
            wanted = vpc in vpcs or name.startswith('weapon_css')
            if any(name in group and group & seen for group in RIVALS):
                continue
            if wanted and name not in seen and name not in removed and keep(path):
                seen.add(name)
                extra.append(f'\t\t$File\t"{path}" {cond}')

    for key in ('AdditionalIncludeDirectories', 'PreprocessorDefinitions'):
        values = []
        for vpc in vpcs:
            for line in re.findall(r'\$%s\s+"([^"]*)"' % key, vpc):
                for value in line.split(';'):
                    if value and value not in ('$BASE', 'CSS_WEAPONS_IN_HL2') and value not in values:
                        values.append(value)
        if key == 'PreprocessorDefinitions' and css:
            values.append('CSS_WEAPONS_IN_HL2')
        joined = f'${key}\t"$BASE;{";".join(values)}"'
        pattern = r'\$%s\s+"[^"]*"' % key
        first = re.search(pattern, base)
        head, tail = base[:first.start()], base[first.end():]
        base = head + joined + re.sub(pattern, '', tail)

    if not css:
        base = re.sub(r'(?mi)^.*\$File.*weapon_css.*\n', '', base)
    for vpc in vpcs[1:]:
        for line in re.findall(r'(?m)^\$Include.*$', vpc):
            if line not in base:
                base = base.replace('$Project', line + '\n\n$Project', 1)
    base = re.sub(r'"mod_\w+"(\s+\[\$SOURCESDK\])', r'"mod_ultra"\1', base)
    if extra:
        end = base.rindex('}')
        base = base[:end] + '\t$Folder\t"UltraDLL"\n\t{\n' + '\n'.join(extra) + '\n\t}\n' + base[end:]
    return base, len(extra)

def vpk_file(vpk_dir, wanted):
    data = open(vpk_dir, 'rb').read()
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
                with open(vpk_dir.replace('_dir.vpk', '_%03d.vpk' % arc), 'rb') as f:
                    f.seek(off)
                    return body + f.read(size)
    return None

def manifest(folders, wanted, title, extra=()):
    """Every file any selected game lists in this manifest, without duplicates."""
    entries = []
    for folder in folders + [SDK + '/hl2']:
        texts = []
        if os.path.exists(f'{folder}/{wanted}'):
            texts.append(read(f'{folder}/{wanted}'))
        for pak in glob.glob(glob.escape(folder) + '/*_dir.vpk'):
            body = vpk_file(pak, wanted)
            if body:
                texts.append(body.decode('latin1'))
        for text in texts:
            for kind, path in re.findall(r'(?m)^\s*"(\w*file)"\s+"([^"]+)"', text):
                if (kind, path) not in entries:
                    entries.append((kind, path))
    for entry in extra:
        if os.path.exists(f'{MOD}/{entry[1]}') and entry not in entries:
            entries.append(entry)
    lines = ''.join(f'\t"{k}"\t"{p}"\n' for k, p in entries)
    return title + '\n{\n' + lines + '}\n'

def choose_build_mode():
    """Choose the native binary format for this platform."""
    print('\\nBuild format:')
    print('  1) DLL (Windows)')
    print('  2) SO  (Linux)')
    choice = input('Choose [1]: ').strip() or '1'
    if choice not in ('1', '2'):
        sys.exit('invalid build format')
    mode = 'dll' if choice == '1' else 'so'
    if mode == 'dll' and os.name != 'nt':
        sys.exit('DLL mode requires Windows. Run ultradll.py from Windows to use src/buildhl2_32.bat; choose SO mode on Linux.')
    if mode == 'so' and os.name == 'nt':
        sys.exit('SO mode requires Linux. Run ultradll.py on Linux to use src/buildhl2_32.')
    return mode

def choose():
    print('UltraDLL\n')
    for key, (name, _, folders) in GAMES.items():
        note = '' if any(os.path.isdir(f) for f in folders) else '  (content not installed)'
        print(f'  {key}) {name}{note}')
    picks = input('\nNumbers in priority order (example: 3 1 4): ').split()
    picks = list(dict.fromkeys(p for p in picks if p in GAMES))
    if not picks:
        sys.exit('nothing selected')
    print('Building:', ' > '.join(GAMES[p][0] for p in picks))
    if input('Go? [Y/n] ').strip().lower().startswith('n'):
        sys.exit('cancelled')
    return picks

def write_mod(picks):
    folders = [f for p in picks for f in GAMES[p][2] if os.path.isdir(f)]
    os.makedirs(MOD + '/bin', exist_ok=True)
    os.makedirs(MOD + '/scripts', exist_ok=True)
    # bring over what the earlier setup steps made
    # Merge the selected games' assets into the shared UltraDLL output.
    copies = []
    if '4' in picks:
        copies += [('mod_cstrike', d) for d in ('maps', 'materials', 'models', 'resource', 'scripts', 'sound')]
    if '3' in picks:
        copies += [('mod_portal', 'sound'), ('mod_portal', 'scripts')]
    for mod, folder in copies:
        source = f'{REPO}/game/{mod}/{folder}'
        if os.path.isdir(source):
            shutil.copytree(source, f'{MOD}/{folder}', dirs_exist_ok=True)
    with open(MOD + '/scripts/game_sounds_manifest.txt', 'w', encoding='latin1') as f:
        f.write(manifest(folders, 'scripts/game_sounds_manifest.txt', 'game_sounds_manifest',
                         [('precache_file', 'scripts/game_sounds_weapons_css.txt')]))
    os.makedirs(MOD + '/particles', exist_ok=True)
    with open(MOD + '/particles/particles_manifest.txt', 'w', encoding='latin1') as f:
        f.write(manifest(folders, 'particles/particles_manifest.txt', 'particles_manifest'))

    info = read(REPO + '/game/mod_hl2/gameinfo.txt')
    info = info.replace('"My First HL2 Mod"', '"UltraDLL"').replace('"HALF-LIFE\'"', '"ULTRADLL"')
    info = re.sub(r'(?m)^\s*gamebin\s+hl2_mod/bin.*\n', '', info)
    mounts = ''
    for folder in folders:
        for pak in sorted(glob.glob(glob.escape(folder) + '/*_dir.vpk')):
            mounts += f'\t\t\tgame\t\t\t"{pak[:-8]}.vpk"\n'
        mounts += f'\t\t\tgame\t\t\t"{folder}"\n'
    # selected games go ahead of the SDK Base's own HL2 files
    info, count = re.subn(r'(?m)^([ \t]*game_lv[ \t]+hl2/hl2_lv\.vpk[ \t]*\n)',
                          lambda m: mounts + m.group(1), info)
    if count != 1:
        sys.exit('unexpected layout in mod_hl2/gameinfo.txt')
    with open(MOD + '/gameinfo.txt', 'w', encoding='latin1') as f:
        f.write(info)

def clean_objects():
    for side in ('client', 'server'):
        for path in glob.glob(f'{SRC}/game/{side}/obj_{side}_hl2*'):
            shutil.rmtree(path)

def main():
    picks = choose()
    build_mode = choose_build_mode()
    css = '4' in picks
    projects = list(dict.fromkeys(GAMES[p][1] for p in picks if p != '4')) or ['hl2']
    if css and not os.path.exists(SRC + '/game/shared/hl2/weapon_css_base.h'):
        sys.exit('run setup_mod_cstrike.py first')

    merged = {}
    for side in ('client', 'server'):
        text, added = merge(side, projects, css)
        print(f'{side}: {added} files added to {projects[0]}')
        merged[f'{SRC}/game/{side}/{side}_hl2.vpc'] = text

    write_mod(picks)
    saved = {p: open(p, 'rb').read() for p in merged}
    try:
        for path, text in merged.items():
            with open(path, 'w', encoding='latin1') as f:
                f.write(text)
        clean_objects()
        if build_mode == 'dll':
            code = subprocess.run(['cmd', '/c', 'buildhl2_32.bat'], cwd=SRC).returncode
        else:
            code = subprocess.run(['./buildhl2_32'], cwd=SRC).returncode
    finally:
        for path, body in saved.items():
            with open(path, 'wb') as f:
                f.write(body)
        clean_objects()  # so later mod_hl2 builds don't reuse these objects

    if code:
        log = 'src/buildhl2_32.log' if build_mode == 'so' else 'the MSBuild output above'
        sys.exit(f'BUILD FAILED. Check {log}.')
    print(f'\\nDone ({build_mode.upper()} build). Run:\\nsteam -applaunch 243730 -game "{MOD}" -console -condebug')

if __name__ == '__main__':
    main()
