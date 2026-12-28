#!/usr/bin/env python3
"""UltraDLL: pick game code, build one client.so/server.so into game/mod_ultra.
The first game you pick wins when two have a source file with the same name."""
import glob, os, re, shutil, struct, subprocess, sys, time

REPO = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == 'nt'

def steam_common():
    """steamapps/common; set STEAM_COMMON if your games are in another library."""
    if os.environ.get('STEAM_COMMON'):
        return os.environ['STEAM_COMMON'].replace('\\', '/')
    if WINDOWS:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
            return winreg.QueryValueEx(key, 'SteamPath')[0] + '/steamapps/common'
    return os.path.expanduser('~/.local/share/Steam/steamapps/common')

STEAM = steam_common()
SDK = STEAM + '/Source SDK Base 2013 Singleplayer'
SRC = REPO + '/src'
MOD = REPO + '/game/mod_ultra'

# key: (name, project it comes from, content folders to mount)
GAMES = {
    '1': ('Half-Life 2', 'hl2', [STEAM + '/Half-Life 2/hl2']),
    '2': ('Episodes', 'episodic', [STEAM + '/Half-Life 2/ep2', STEAM + '/Half-Life 2/episodic']),
    '3': ('Portal', 'portal', [STEAM + '/Portal/portal']),
    '4': ('CS:S weapons', 'hl2', [STEAM + '/counter-strike source/cstrike']),
    '5': ('Half-Life: Source (on its own)', 'hl1', [STEAM + '/Half-Life 2/hl1']),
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

def choose():
    print('UltraDLL\n')
    for key, (name, _, folders) in GAMES.items():
        note = '' if any(os.path.isdir(f) for f in folders) else '  (content not installed)'
        print(f'  {key}) {name}{note}')
    picks = input('\nNumbers in priority order (example: 3 1 4): ').split()
    picks = list(dict.fromkeys(p for p in picks if p in GAMES))
    if not picks:
        sys.exit('nothing selected')
    if '5' in picks and len(picks) > 1:
        sys.exit('Half-Life: Source cannot be combined yet: its classes, player and game rules '
                 'clash with the others. Pick 5 by itself.')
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

def choose_target():
    host = '2' if WINDOWS else '1'
    print('\nOutput:')
    for key, name in (('1', 'Linux (client.so, server.so)'), ('2', 'Windows (client.dll, server.dll)')):
        note = '' if key == host else '  (run this script on that system to build it)'
        print(f'  {key}) {name}{note}')
    if (input(f'\nWhich output? [{host}]: ').strip() or host) != host:
        sys.exit('That output cannot be built on this computer.')

def hl1_module():
    """The HL:S fixes and project files live in fix_hl1.py."""
    if not os.path.exists(REPO + '/fix_hl1.py'):
        sys.exit('fix_hl1.py must be next to ultradll.py')
    sys.path.insert(0, REPO)
    import fix_hl1
    fix_hl1.SRC, fix_hl1.MOD, fix_hl1.CONTENT = SRC, MOD, GAMES['5'][2][0]
    return fix_hl1

def reset_mod(picks):
    """Drop generated lists and set aside saves made by a different selection."""
    for folder in ('scripts', 'particles'):
        shutil.rmtree(f'{MOD}/{folder}', ignore_errors=True)
    os.makedirs(MOD + '/bin', exist_ok=True)
    record = MOD + '/ultradll.txt'
    old = read(record) if os.path.exists(record) else None
    if os.path.isdir(MOD + '/save') and old != ' '.join(picks):
        os.rename(MOD + '/save', f'{MOD}/save.old-{int(time.time())}')
    with open(record, 'w') as f:
        f.write(' '.join(picks))

def build_linux():
    code = subprocess.run(['./buildhl2_32'], cwd=SRC).returncode
    return code, SRC + '/buildhl2_32.log'

def add_solution_configs(sln):
    """VPC writes no Global section, so MSBuild would build none of the projects."""
    with open(sln, encoding='utf-8-sig', newline='') as f:
        text = f.read()
    if 'GlobalSection' in text:
        return
    guids = re.findall(r'(?m)^Project\(.*"(\{[0-9A-F-]+\})"\r?$', text)
    lines = ['Global', '\tGlobalSection(SolutionConfigurationPlatforms) = preSolution',
             '\t\tRelease|Win32 = Release|Win32', '\tEndGlobalSection',
             '\tGlobalSection(ProjectConfigurationPlatforms) = postSolution']
    for guid in guids:
        lines += [f'\t\t{guid}.Release|Win32.{key} = Release|Win32' for key in ('ActiveCfg', 'Build.0')]
    lines += ['\tEndGlobalSection', 'EndGlobal', '']
    with open(sln, 'a', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines))

def build_windows():
    vswhere = os.path.join(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)'),
                           'Microsoft Visual Studio/Installer/vswhere.exe')
    found = ''
    if os.path.exists(vswhere):
        found = subprocess.run([vswhere, '-latest', '-products', '*', '-find',
                                r'MSBuild\**\Bin\MSBuild.exe'],
                               capture_output=True, text=True).stdout.strip()
    if not found:
        sys.exit('Visual Studio with the C++ desktop tools was not found.')
    log = SRC + '/ultradll_windows.log'
    code = subprocess.run([SRC + '/devtools/bin/vpc.exe', '/hl2', '+game', '/mksln',
                           'ultradll.sln'], cwd=SRC).returncode
    if code == 0:
        add_solution_configs(SRC + '/ultradll.sln')
        code = subprocess.run([found.splitlines()[0], 'ultradll.sln', '/m', '/t:Rebuild',
                               '/p:Configuration=Release', '/p:PlatformToolset=v143', '/fl', f'/flp:logfile={log}'],
                              cwd=SRC).returncode
    return code, log

def main():
    picks = choose()
    choose_target()
    css = '4' in picks
    hl1 = hl1_module() if '5' in picks else None
    projects = list(dict.fromkeys(GAMES[p][1] for p in picks if p != '4')) or ['hl2']
    if css and not os.path.exists(SRC + '/game/shared/hl2/weapon_css_base.h'):
        sys.exit('run setup_mod_cstrike.py first')
    if not any(os.path.isdir(folder) for folder in GAMES[picks[0]][2]):
        sys.exit('content not installed for ' + GAMES[picks[0]][0])

    merged = {}
    if hl1:
        hl1.fix_sources()
        hl1.fix_include_case()
        hl1.fix_old_code()
    for side in ('client', 'server'):
        if hl1:
            text = hl1.project(side).replace('"mod_hl1"', '"mod_ultra"')
        else:
            text, added = merge(side, projects, css)
            print(f'{side}: {added} files added to {projects[0]}')
        merged[f'{SRC}/game/{side}/{side}_hl2.vpc'] = text

    reset_mod(picks)
    if hl1:
        hl1.write_mod()
    else:
        write_mod(picks)
    saved = {p: open(p, 'rb').read() for p in merged}
    try:
        for path, text in merged.items():
            with open(path, 'w', encoding='latin1') as f:
                f.write(text)
        clean_objects()
        code, log = build_windows() if WINDOWS else build_linux()
    finally:
        for path, body in saved.items():
            with open(path, 'wb') as f:
                f.write(body)
        clean_objects()  # so later mod_hl2 builds don't reuse these objects

    if code:
        sys.exit(f'BUILD FAILED. The log is at {log}')
    launch = f'"{SDK}/hl2.exe"' if WINDOWS else 'steam -applaunch 243730'
    print(f'\nDone. Run:\n{launch} -game "{MOD}" -console -condebug +maxplayers 1')

if __name__ == '__main__':
    main()
