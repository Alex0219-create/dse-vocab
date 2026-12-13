#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 deploy.zip 變成可部署嘅網站目錄。

用途：
  1) GitHub Actions：push deploy.zip → 解壓到 dist/ → upload-pages-artifact
  2) 本機：python3 deploy_from_zip.py --zip deploy.zip --out dist --repo . --commit

安全：拒絕 zip slip（../ 或絕對路徑）、只接受白名單副檔名。
快取：自動 bump sw.js（改內容 + 改 CACHE 常數），避免 PWA 食舊版。
"""
import argparse
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

REQUIRED = ['index.html', 'dse_vocab_enhance.js', 'dse_vocab_supplement.js']
ALLOWED_EXT = {'.html', '.js', '.css', '.json', '.png', '.jpg', '.jpeg',
               '.svg', '.ico', '.webmanifest', '.txt', '.md', '.woff2', '.map'}
MARK = '/* dse-vocab deploy:'
CACHE_RE = re.compile(
    r"(?m)^(\s*(?:const|let|var)\s+(?:CACHE_NAME|CACHE_VERSION|CACHE|CACHE_PREFIX)\s*=\s*)(['\"`])([^'\"`]*)(['\"`])"
)
# repo 根原有、但 deploy.zip 唔包含嘅靜態檔：自動帶入 dist，唔使刪、唔使人手搬
STATIC_KEEP = ['sw.js', 'manifest.json', 'manifest.webmanifest', '.nojekyll',
               'robots.txt', 'favicon.ico', 'apple-touch-icon.png',
               'icon-192.png', 'icon-512.png', 'icon.png', 'logo.png']


def copy_static(out, repo):
    """由 repo 根補回 PWA／圖示檔；zip 已有嘅同名檔優先，唔覆蓋。"""
    got = []
    if not repo or os.path.abspath(out) == os.path.abspath(repo):
        return got
    for name in STATIC_KEEP:
        src = os.path.join(repo, name)
        dst = os.path.join(out, name)
        if os.path.isfile(src) and not os.path.isfile(dst):
            shutil.copyfile(src, dst)
            got.append(name)
    return got


def log(msg):
    print('[deploy] ' + msg, flush=True)


def safe_name(name):
    """拒絕路徑遍歷同絕對路徑。"""
    n = name.replace('\\', '/')
    p = os.path.normpath(n)
    if p.startswith('/') or p.startswith('..') or '..' in p.split('/'):
        raise ValueError('不安全嘅 zip 路徑：' + name)
    # Windows 盤符
    if re.match(r'^[A-Za-z]:', p):
        raise ValueError('不安全嘅 zip 路徑：' + name)
    return p


def extract(zpath, out, clean=True):
    if not os.path.isfile(zpath):
        raise FileNotFoundError('搵唔到 ' + zpath)
    with zipfile.ZipFile(zpath) as z:
        members = []
        for m in z.infolist():
            if m.is_dir():
                continue
            p = safe_name(m.filename)
            ext = os.path.splitext(p)[1].lower()
            if ext not in ALLOWED_EXT:
                log('略過（副檔名唔允許）：' + p)
                continue
            members.append((m, p))
        if clean and os.path.isdir(out):
            shutil.rmtree(out)
        os.makedirs(out, exist_ok=True)
        for m, p in members:
            dest = os.path.join(out, p)
            os.makedirs(os.path.dirname(dest) or out, exist_ok=True)
            with z.open(m) as src, open(dest, 'wb') as dst:
                shutil.copyfileobj(src, dst, 64 * 1024)
    return [p for _, p in members]


def read_version(out):
    html = io.open(os.path.join(out, 'index.html'), encoding='utf-8', errors='replace').read()
    m = re.search(r"APP_VERSION\s*=\s*['\"]([^'\"]+)['\"]", html)
    return m.group(1) if m else 'unknown'


def bump_sw(out, repo, version):
    """有 sw.js 就 bump；冇就明確報告，唔會亂生成。"""
    slug = re.sub(r'[^0-9A-Za-z]+', '-', version).strip('-').lower() or 'build'
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    src = os.path.join(out, 'sw.js')
    if not os.path.isfile(src) and repo:
        cand = os.path.join(repo, 'sw.js')
        if os.path.isfile(cand):
            shutil.copyfile(cand, src)
            log('由 repo 根複製 sw.js 入 dist')
    if not os.path.isfile(src):
        return {'bumped': False, 'why': '搵唔到 sw.js，跳過（網站若冇註冊 SW 就唔使 bump）'}
    txt = io.open(src, encoding='utf-8', errors='replace').read()
    # 清舊標記
    txt = re.sub(r'(?m)^/\* dse-vocab deploy:.*?\*/\s*$', '', txt).rstrip() + '\n'

    def sub_cache(m):
        prefix, q, val, q2 = m.group(1), m.group(2), m.group(3), m.group(4)
        base = re.sub(r'[-_]?v?\d+(?:\.\d+)*$', '', val).rstrip('-_')
        newval = (base + '-' if base else '') + 'v' + slug.lstrip('v')
        return prefix + q + newval + q2

    txt, n = CACHE_RE.subn(sub_cache, txt)
    # 就算冇 CACHE 常數，加 deploy 標記都令 sw.js byte 改變 → 觸發 browser 更新
    txt += '\n' + MARK + ' ' + version + ' · ' + stamp + ' */\n'
    io.open(src, 'w', encoding='utf-8').write(txt)
    return {'bumped': True, 'cacheConstChanged': n, 'version': version,
            'why': 'sw.js 內容已變 → 瀏覽器會裝新 SW；CACHE 常數改咗 %d 處' % n}


def validate(out, files):
    missing = [f for f in REQUIRED if not os.path.isfile(os.path.join(out, f))]
    if 'index.html' in missing:
        raise RuntimeError('zip 入面冇 index.html，唔會部署一個打唔開嘅網站')
    return missing


def git_commit(repo, version):
    def run(*a):
        return subprocess.check_output(a, cwd=repo, stderr=subprocess.STDOUT).decode().strip()
    run('git', 'add', '-A')
    # [skip ci] 防止「push → workflow → push → workflow」無限循環
    msg = 'Deploy %s from deploy.zip [skip ci]' % version
    try:
        run('git', 'commit', '-m', msg)
    except subprocess.CalledProcessError as e:
        if 'nothing to commit' in str(e.output):
            return {'pushed': False, 'why': '冇檔案變動'}
        raise
    run('git', 'push')
    return {'pushed': True, 'msg': msg}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zip', default='deploy.zip')
    ap.add_argument('--out', default='dist')
    ap.add_argument('--repo', default='.')
    ap.add_argument('--no-sw-bump', action='store_true')
    ap.add_argument('--commit', action='store_true', help='本機模式：解壓回 repo 根並 git push')
    a = ap.parse_args()

    if a.commit:
        # 本機模式：直接覆蓋 repo 根嘅同名檔，但絶唔會剷走 .git / 其他檔案
        a.out = a.repo

    # 絶唔清走 repo 根 / 含 .git 嘅目錄（本機同 branch-workflow 都靠呢條保護）
    clean = (not a.commit
             and os.path.abspath(a.out) != os.path.abspath(a.repo)
             and not os.path.isdir(os.path.join(a.out, '.git')))
    files = extract(a.zip, a.out, clean=clean)
    kept = copy_static(a.out, a.repo)
    version = read_version(a.out)
    missing = validate(a.out, files)
    sw = {'bumped': False, 'why': '--no-sw-bump'} if a.no_sw_bump else bump_sw(a.out, a.repo, version)

    report = {'version': version, 'out': a.out, 'files': len(files),
              'staticKept': kept, 'missingOptional': missing, 'sw': sw}
    if a.commit:
        report['git'] = git_commit(a.repo, version)

    log('版本 ' + version + ' · ' + str(len(files)) + ' 個檔 → ' + a.out)
    if kept:
        log('由 repo 保留原有靜態檔：' + ', '.join(kept))
    if missing:
        log('⚠️ 缺可選檔：' + ', '.join(missing))
    log('sw.js: ' + sw['why'])
    print('DEPLOY_REPORT=' + json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print('[deploy] ERROR: ' + str(e), file=sys.stderr)
        sys.exit(1)
