"""Build dist/index.html and (optionally) deploy to 腾讯云开发 CloudBase.

Build always runs. Add `--deploy` to also push the cloud function and the static
site via the CloudBase CLI (`tcb` / `cloudbase`).

Config lives in deploy_config.json:
    { "envId": "你的环境ID", "sync_api": "https://<envId>-<appid>.ap-shanghai.app.tcloudbase.com/sync" }

sync_api 是云端同步后端地址（HTTP 云函数经网关 WEB_SCF 路由暴露的公开地址，
形如 https://<envId>-<appid>.ap-shanghai.app.tcloudbase.com/sync）。
留空则页面不启用云端同步（仅本地使用）。该地址含账号 appid，无法仅凭 envId 推导，
首次部署后请从控制台「HTTP 服务路由」里复制填入。
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
BOOKS = ['必考词', '基础词']            # order == the site's book order
FILES = {'必考词': 'words.json', '基础词': 'words_jc.json'}
CONFIG = os.path.join(HERE, 'deploy_config.json')
DATA = os.path.join(HERE, 'data')     # 词表等数据（整理后放 data/ 下）
APP = os.path.join(HERE, 'app')       # site_template.html（整理后放 app/ 下）
FUNCTION = 'sync'                     # functions/<name>/ is the cloud function


def load_config():
    if not os.path.exists(CONFIG):
        return {'envId': '', 'sync_api': ''}
    c = json.load(open(CONFIG, encoding='utf-8'))
    return {'envId': (c.get('envId') or '').strip(),
            'sync_api': (c.get('sync_api') or '').strip()}


def load_words(book):
    path = os.path.join(DATA, FILES[book])
    if not os.path.exists(path):
        path = os.path.join(HERE, FILES[book])   # 兼容旧布局（词表仍在根目录）
    return (json.load(open(path, encoding='utf-8')) or []) if os.path.exists(path) else []


def load_json(name):
    path = os.path.join(DATA, name)
    return (json.load(open(path, encoding='utf-8')) or []) if os.path.exists(path) else []


def build(sync_api):
    data = []
    for bi, book in enumerate(BOOKS):
        for w in load_words(book):
            if w['unit'] is None or not w['word']:
                continue
            o = w['other'] if w['keys'] else []
            shown = set(w['keys']) | set(o)
            data.append({'b': bi, 'u': w['unit'], 'w': w['word'], 'd': w['def'],
                         'k': w['keys'], 'o': o,
                         'p': {k: v for k, v in (w.get('pos') or {}).items() if k in shown}})
    data.sort(key=lambda r: (r['b'], r['u'], r['w'].lower()))

    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    names = json.dumps(BOOKS, ensure_ascii=False)
    api = json.dumps(sync_api)        # '' or a full URL, as a JS string literal

    tpl_path = os.path.join(APP, 'site_template.html')
    if not os.path.exists(tpl_path):
        tpl_path = os.path.join(HERE, 'site_template.html')   # 兼容旧布局
    tpl = open(tpl_path, encoding='utf-8').read()
    assert '/*__WORDS__*/' in tpl and '/*__BOOKS__*/' in tpl and '/*__SYNC_API__*/' in tpl
    html = (tpl.replace('/*__WORDS__*/[]', payload)
               .replace('/*__BOOKS__*/[]', names)
               .replace("/*__SYNC_API__*/''", '/*__SYNC_API__*/' + api))

    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, 'index.html')
    open(out, 'w', encoding='utf-8').write(html)
    return out, len(data)


def cli_name():
    return 'tcb' if shutil.which('tcb') else ('cloudbase' if shutil.which('cloudbase') else None)


def run(cmd_str):
    print('>', cmd_str)
    return subprocess.call(cmd_str, shell=True)


def deploy(env_id):
    bin_ = cli_name()
    if not bin_:
        print('[错误] 未找到 CloudBase CLI，请先执行：')
        print('        npm i -g @cloudbase/cli')
        print('        然后： tcb login')
        return 1
    fn_dir = os.path.join(HERE, 'functions', FUNCTION)
    if not os.path.exists(os.path.join(fn_dir, 'index.js')):
        print('[错误] 找不到云函数', fn_dir)
        return 1
    # 云函数为 HTTP 函数（web server 监听 9000，见 functions/sync/scf_bootstrap）。
    # 不带 --path：公开路由已在首次部署时经网关 WEB_SCF 建好，重复部署无需重建。
    if run('%s fn deploy %s --httpFn --force -e %s' % (bin_, FUNCTION, env_id)) != 0:
        print('  若提示“未知命令”，可能是旧版 CLI，手动执行： %s functions:deploy %s -e %s'
              % (bin_, FUNCTION, env_id))
        return 1
    return run('%s hosting deploy %s -e %s' % (bin_, DIST, env_id))


def main():
    cfg = load_config()
    sync_api = cfg['sync_api']

    out, n = build(sync_api)
    print('built   :', out)
    print('size    :', round(os.path.getsize(out) / 1024), 'KB')
    print('words   :', n)
    print('sync    :', sync_api or '(未配置，页面不启用云端同步)')

    if '--deploy' not in sys.argv[1:]:
        return 0
    if not cfg['envId']:
        print('[错误] 请先在 deploy_config.json 里填 envId（云开发环境 ID）。')
        return 1

    print('[deploy] 云函数 + 静态托管 ->', cfg['envId'])
    if deploy(cfg['envId']) != 0:
        print('[错误] 部署失败，请检查上方输出。')
        return 1
    print('完成！访问地址见控制台「静态网站托管」，默认形如 https://%s.tcloudbaseapp.com/' % cfg['envId'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
