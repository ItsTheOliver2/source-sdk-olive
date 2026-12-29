#!/usr/bin/env python3
"""Build the Windows DLLs listed in windows-build.txt. Used by GitHub Actions.
Needs no Steam or game content: it only compiles."""
import glob, os, shutil, sys

os.environ.setdefault('STEAM_COMMON', 'C:/no-steam-here')
os.environ['_CL_'] = '/WX-'
# src/public/typeinfo.h stands in for the header newer MSVC dropped.
import ultradll as u

def build(picks, out):
    merged = {}
    if '5' in picks:
        hl1 = u.hl1_module()
        hl1.fix_sources()
        hl1.fix_include_case()
        hl1.fix_old_code()
        for side in ('client', 'server'):
            merged[f'{u.SRC}/game/{side}/{side}_hl2.vpc'] = (
                hl1.project(side).replace('"mod_hl1"', '"mod_ultra"'))
    else:
        css = '4' in picks
        projects = list(dict.fromkeys(u.GAMES[p][1] for p in picks if p != '4')) or ['hl2']
        for side in ('client', 'server'):
            merged[f'{u.SRC}/game/{side}/{side}_hl2.vpc'] = u.merge(side, projects, css)[0]

    shutil.rmtree(u.MOD + '/bin', ignore_errors=True)
    os.makedirs(u.MOD + '/bin')
    saved = {path: open(path, 'rb').read() for path in merged}
    try:
        for path, text in merged.items():
            with open(path, 'w', encoding='latin1') as f:
                f.write(text)
        code, log = u.build_windows()
    finally:
        for path, body in saved.items():
            with open(path, 'wb') as f:
                f.write(body)

    os.makedirs(out, exist_ok=True)
    for dll in glob.glob(u.MOD + '/bin/*.dll'):
        shutil.copy(dll, out)
    if os.path.exists(log):
        shutil.copy(log, out)
    sln = u.SRC + '/ultradll.sln'
    if os.path.exists(sln):
        shutil.copy(sln, out)
    built = all(os.path.exists(f'{out}/{name}.dll') for name in ('client', 'server'))
    if code or not built:
        print(f'BUILD FAILED. The log is at {out}/{os.path.basename(log)}')
        lines = open(log, errors='replace').read().splitlines() if os.path.exists(log) else []
        errors = list(dict.fromkeys(l.strip() for l in lines if ' error ' in l))
        for line in errors[:10] or ['no compiler errors in the log; see the step output']:
            print(f'::error::[{" ".join(picks)}] {line[:400]}')
        return False
    return True

def register_vc_projects():
    """The bundled VPC needs this key to write a solution; VS2022 lacks it."""
    import winreg
    path = (r'SOFTWARE\Microsoft\VisualStudio\12.0\Projects'
            r'\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942}')
    access = winreg.KEY_WRITE | winreg.KEY_WOW64_32KEY  # vpc.exe is 32-bit
    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, path, 0, access) as key:
        winreg.SetValueEx(key, 'DefaultProjectExtension', 0, winreg.REG_SZ, 'vcxproj')

def main():
    register_vc_projects()
    with open(u.REPO + '/windows-build.txt') as f:
        builds = [line.split() for line in f if line.strip() and not line.startswith('#')]
    results = [build(picks, f'{u.REPO}/out/{"-".join(picks)}') for picks in builds]
    sys.exit(0 if all(results) else 1)

if __name__ == '__main__':
    main()
