#!/usr/bin/env python3
"""Fix the imported Half-Life: Source code and build it as its own mod (game/mod_hl1).
Run from the repo root. Source fixes are left uncommitted for review."""
import glob, os, re, shutil, subprocess, sys

REPO = os.path.dirname(os.path.abspath(__file__))
SRC = REPO + '/src'
MOD = REPO + '/game/mod_hl1'
STEAM = os.path.expanduser('~/.local/share/Steam/steamapps/common')
CONTENT = STEAM + '/Half-Life 2/hl1'

def read(path):
    with open(path, encoding='latin1', newline='') as f:
        return f.read()

def write(path, text):
    with open(path, 'w', encoding='latin1', newline='') as f:
        f.write(text)

def hl1_files(side):
    return sorted(glob.glob(f'{SRC}/game/{side}/hl1/*'))

def fix_sources():
    changed = 0
    for path in hl1_files('client') + hl1_files('server') + hl1_files('shared'):
        old = read(path)
        # original entity names, which the HL:S maps and weapon scripts use
        new = re.sub(r'\bweapon_hl1_(\w+)', r'weapon_\1', old)
        new = re.sub(r'\b((?!weapon_)[a-z]\w*?)_hl1\b', r'\1', new)
        # Linux: forward slashes and exact capitalisation in includes
        new = re.sub(r'(#include\s+")([^"]+)',
                     lambda m: m.group(1) + m.group(2).replace('.\\', '').replace('\\', '/')
                     .replace('hl1_ClientScoreBoard', 'hl1_clientscoreboard'), new)
        if new != old:
            write(path, new)
            changed += 1
    print('fixed', changed, 'source files')

def fix_old_code():
    """Two things this older code does that the 2013 SDK no longer allows."""
    path = SRC + '/game/shared/hl1/hl1_gamemovement.cpp'
    text = read(path)
    text = re.sub(r'for \( i = 0; i < 3; i\+\+ \)\s*\{\s*mv->m_vecAbsOrigin\[i\] -= [^;]*;\s*\}',
                  'mv->SetAbsOrigin( mv->GetAbsOrigin() - ( VEC_DUCK_HULL_MIN - VEC_HULL_MIN ) );', text)
    text = text.replace('VectorAdd( mv->m_vecAbsOrigin, viewDelta, mv->m_vecAbsOrigin );',
                        'mv->SetAbsOrigin( mv->GetAbsOrigin() + viewDelta );')
    text = text.replace('VectorCopy( newOrigin, mv->m_vecAbsOrigin );', 'mv->SetAbsOrigin( newOrigin );')
    text = text.replace('PlayStepSound( mv->m_vecAbsOrigin,',
                        'PlayStepSound( const_cast<Vector &>( mv->GetAbsOrigin() ),')
    text = text.replace('mv->m_vecAbsOrigin', 'mv->GetAbsOrigin()')
    write(path, text)
    path = SRC + '/game/server/hl1/hl1_npc_turret.cpp'
    write(path, re.sub(r'[ \t]*typedef CAI_BaseNPC BaseClass;\r?\n', '', read(path)))

    # min/max macros break <set> on the Scout compiler
    for name in ('hl1_ai_basenpc.h', 'hl1_npc_talker.h'):
        path = SRC + '/game/server/hl1/' + name
        text = read(path)
        if 'push_macro' not in text:
            eol = '\r\n' if '\r\n' in text else '\n'
            guarded = eol.join(['#pragma push_macro("min")', '#pragma push_macro("max")',
                                '#undef min', '#undef max', '#include <set>',
                                '#pragma pop_macro("max")', '#pragma pop_macro("min")'])
            write(path, text.replace('#include <set>', guarded))
    # HL2's NPC maker has the same class name
    for path in glob.glob(SRC + '/game/server/hl1/hl1_monstermaker.*'):
        write(path, re.sub(r'\bCNPCMaker\b', 'CHL1NPCMaker', read(path)))

def fix_include_case():
    """Windows ignores the case of header names; Linux does not."""
    headers = []
    for top in ('public', 'common', 'game'):
        for root, dirs, files in os.walk(f'{SRC}/{top}'):
            dirs[:] = [d for d in dirs if not d.startswith('obj_')]
            headers += [os.path.relpath(os.path.join(root, f), SRC).replace(os.sep, '/')
                        for f in files if f.lower().endswith('.h')]
    index = {}
    for h in headers:
        index.setdefault(h.split('/')[-1].lower(), []).append(h)

    def correct(match):
        prefix = re.match(r'(?:\.\./|\./)*', match.group(2)).group(0)
        name = match.group(2)[len(prefix):]
        parts = name.split('/')
        found = [h.split('/')[-len(parts):] for h in index.get(parts[-1].lower(), [])]
        found = [f for f in found if '/'.join(f).lower() == name.lower()]
        if not found or parts in found:
            return match.group(0)
        return match.group(1) + prefix + '/'.join(sorted(found)[-1])

    changed = 0
    for path in hl1_files('client') + hl1_files('server') + hl1_files('shared'):
        old = read(path)
        new = re.sub(r'(#include\s+["<])([^">\r\n]+)', correct, old)
        if new != old:
            write(path, new)
            changed += 1
    print('fixed include capitalisation in', changed, 'files')

def project(side):
    """The HL2 project with HL2's own files swapped for the HL1 ones."""
    text = read(f'{SRC}/game/{side}/{side}_hl2.vpc').replace('\r\n', '\n')
    text = re.sub(r'(?mi)^[ \t]*\$File[ \t]+"[^"\n]*(hl2|episodic|weapon_css)[^"\n]*".*\n'
                  r'([ \t]*\{(?:[^{}]|\{[^{}]*\})*\}[ \t]*\n)?', '', text)
    text = re.sub(r'\b(HL2_CLIENT_DLL|HL2_DLL|HL2_EPISODIC|CSS_WEAPONS_IN_HL2)\b',
                  lambda m: {'HL2_CLIENT_DLL': 'HL1_CLIENT_DLL', 'HL2_DLL': 'HL1_DLL'}.get(m.group(1), ''),
                  text)
    text = re.sub(r'"mod_\w+"(\s+\[\$SOURCESDK\])', r'"mod_hl1"\1', text)
    text = re.sub(r'(\$AdditionalIncludeDirectories\s+")', r'\1.\\hl1;..\\shared\\hl1;', text, count=1)
    lines = []
    for folder, prefix in ((side, 'hl1\\'), ('shared', '..\\shared\\hl1\\')):
        lines += [f'\t\t$File\t"{prefix}{os.path.basename(p)}"' for p in hl1_files(folder)
                  if p.endswith('.cpp') and os.path.basename(p) != 'hl1mp_gameinterface.cpp']
    # base SDK files that HL1 replaces with its own versions
    swapped = {'client': ('death.cpp', 'geiger.cpp', 'history_resource.cpp', 'train.cpp'),
               'server': ('basebludgeonweapon.cpp',
                          'weapon_cubemap.cpp')}[side]
    lines += [f'\t\t-$File\t"{name}"' for name in swapped]
    # pieces of HL2 and the base SDK that the HL1 code still relies on
    needed = {'client': ('hl2\\hl_in_main.cpp', 'hl2\\hl_prediction.cpp', 'hl2\\vgui_rootpanel_hl2.cpp',
                         'hl2\\c_basehelicopter.cpp', 'hl2\\c_corpse.cpp',
                         '..\\shared\\predicted_viewmodel.cpp'),
              'server': ('actanimating.cpp', 'hl2\\grenade_beam.cpp', 'hl2\\grenade_homer.cpp',
                         '..\\shared\\predicted_viewmodel.cpp',
                         '..\\shared\\hl2\\basehlcombatweapon_shared.cpp')}[side]
    lines += [f'\t\t$File\t"{name}"' for name in needed]
    end = text.rindex('}')
    return text[:end] + '\t$Folder\t"HL1"\n\t{\n' + '\n'.join(lines) + '\n\t}\n' + text[end:]

def write_mod():
    os.makedirs(MOD + '/bin', exist_ok=True)
    info = read(REPO + '/game/mod_hl2/gameinfo.txt').replace('\r\n', '\n')
    info = info.replace('"My First HL2 Mod"', '"Half-Life: Source (Olive)"')
    info = info.replace('"HALF-LIFE\'"', '"HALF-LIFE"')
    info = re.sub(r'(?m)^\s*gamebin\s+hl2_mod/bin.*\n', '', info)
    mounts = ''.join(f'\t\t\tgame\t\t\t"{p[:-8]}.vpk"\n'
                     for p in sorted(glob.glob(glob.escape(CONTENT) + '/*_dir.vpk')))
    mounts += f'\t\t\tgame\t\t\t"{CONTENT}"\n'
    info, count = re.subn(r'(?m)^([ \t]*game_lv[ \t]+hl2/hl2_lv\.vpk[ \t]*\n)',
                          lambda m: mounts + m.group(1), info)
    if count != 1:
        sys.exit('unexpected layout in mod_hl2/gameinfo.txt')
    if 'singleplayer_only' not in info:
        info = info.replace('{', '{\n\ttype\t\tsingleplayer_only', 1)
    write(MOD + '/gameinfo.txt', info)

def clean_objects():
    for side in ('client', 'server'):
        for path in glob.glob(f'{SRC}/game/{side}/obj_{side}_hl2*'):
            shutil.rmtree(path)

def main():
    if not os.path.isdir(CONTENT):
        sys.exit('Half-Life: Source content not found at ' + CONTENT)
    fix_sources()
    fix_include_case()
    fix_old_code()
    write_mod()
    vpcs = {f'{SRC}/game/{s}/{s}_hl2.vpc': project(s) for s in ('client', 'server')}
    saved = {p: read(p) for p in vpcs}
    try:
        for path, text in vpcs.items():
            write(path, text)
        clean_objects()
        code = subprocess.run(['./buildhl2_32'], cwd=SRC).returncode
    finally:
        for path, text in saved.items():
            write(path, text)
        clean_objects()
    if code:
        sys.exit(f'BUILD FAILED. The log is at {SRC}/buildhl2_32.log')
    print(f'Done. Run:\nsteam -applaunch 243730 -game "{MOD}" -console -condebug')

if __name__ == '__main__':
    main()
