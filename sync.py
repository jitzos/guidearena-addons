"""Build installable, source-only Forever ZIPs. Never execute upstream files."""
import base64, hashlib, io, json, pathlib, re, subprocess, tempfile, urllib.request, zipfile

REPO = "jitzos/guidearena-addons"
MIT = "permissionisherebygrantedfreeofchargetoanypersonobtainingacopyofthissoftwareandassociateddocumentationfilesthesoftwaretodealinthesoftwarewithoutrestrictionincludingwithoutlimitationtherightstousecopymodifymergepublishdistributesublicenseandorsellcopiesofthesoftwareandtopermitpersonstowhomthesoftwareisfurnishedtodososubjecttothefollowingconditionstheabovecopyrightnoticeandthispermissionnoticeshallbeincludedinallcopiesorsubstantialportionsofthesoftwarethesoftwareisprovidedasiswithoutwarrantyofanykindexpressorimpliedincludingbutnotlimitedtothewarrantiesofmerchantabilityfitnessforaparticularpurposeandnoninfringementinnoeventshalltheauthorsorcopyrightholdersbeliableforanyclaimdamagesorotherliabilitywhetherinanactionofcontracttortorotherwisearisingfromoutoforinconnectionwiththesoftwareortheuseorotherdealingsinthesoftware"
def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def gh(*args, data=None):
    return subprocess.check_output(["gh", *args], input=data)

def read_url(url):
    with urllib.request.urlopen(url,timeout=25) as response:
        return response.read(16000000)

def build(source, rule, previous):
    repo, toc, category = rule
    z = zipfile.ZipFile(io.BytesIO(source))
    revision = z.comment.decode()
    require(re.fullmatch('[a-f0-9]{40}',revision), 'missing commit')
    require(sum(i.file_size for i in z.infolist()) < 50000000, 'size')
    root = z.namelist()[0]
    paths = [p[len(root):] for p in z.namelist() if p.startswith(root) and not p.endswith('/')]
    license_path, = [p for p in paths if re.fullmatch(r'LICEN[CS]E(\.md|\.txt)?',p,re.I)]
    license_bytes = z.read(root+license_path)
    license_text = license_bytes.decode('utf-8-sig')
    prefix, sep, body = license_text.partition("Permission is hereby granted")
    require(re.search(r'(?im)^copyright.*\d{4}.*\w',prefix) and len(prefix)<220 and
            re.sub('[^a-z]','',(sep+body).lower()) == MIT, 'MIT terms')
    if previous:
        require(previous['licenseSha256']==sha(license_bytes),'license changed')
    directory, _, filename = toc.rpartition('/')
    folder = filename[:-4].removesuffix('_Camelot')
    require(re.fullmatch(r'[\w!-]+',folder,re.ASCII) and (not directory or directory.split('/')[-1]==folder),'folder')
    base = directory+'/' if directory else ''
    files = {'LICENSE-GuideArena-upstream.txt': license_bytes}
    for path in paths:
        if not path.startswith(base) or path==license_path:
            continue
        name = path[len(base):]
        if not base and (name.startswith('.') or name.endswith('.md')):
            continue
        require(re.fullmatch(r'[\w .!()+/-]+\.(lua|xml|toc|txt|md)',name,re.I|re.ASCII)
                and all(part and not part.startswith('.') and not part.endswith(('.', ' '))
                        and not re.fullmatch(r'(?i)(con|nul|prn|aux|com\d|lpt\d)(\..*)?',part)
                        for part in name.split('/')), 'unsafe or unsupported file')
        require(not re.search(r'(?i)(^|/)(libs?|vendor|third.party|external|licen[cs]e|copying|notice)',name),'vendor')
        raw = z.read(root+path)
        code = raw.decode('utf-8-sig')
        require('\x00' not in code and not re.search(r'(?i)all rights reserved|spdx-license-identifier:(?! *MIT)|non.commercial|do not redistribute|@no-lib-strip@|@project-version@',code),'review terms or packaging')
        files[name] = raw
    require(len(set(k.lower() for k in files))==len(files) and any(k.endswith('.lua') for k in files),'invalid files')
    t = files[filename].decode('utf-8-sig')
    def field(key):
        m = re.search(r'(?im)^##[ \t]*'+key+r':[ \t]*(.*)$',t)
        return m[1].strip() if m else ''
    interfaces = [int(x) for x in re.findall(r'\b1600[1-9]\b',field('Interface'))]
    author, version = field('Author'), field('Version')
    require(interfaces and author and version and '@' not in version,'metadata')
    require(not field('RequiredDeps') and not field('Dependencies') and not field('DependsOn'),'requires dependency')
    for key, raw in files.items():
        if key == filename:
            refs = [x.strip() for x in t.splitlines() if x.strip() and not x.strip().startswith('#')]
        elif key.lower().endswith('.xml'):
            refs = re.findall(r'''(?i)<(?:Script|Include)\s+file=["']([^"']+)''',raw.decode())
        else:
            continue
        for ref in refs:
            require((pathlib.PurePosixPath(key).parent/ref.replace('\\','/')).as_posix().lower() in {k.lower() for k in files}, 'missing reference')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,'w') as package:
        for name in sorted(files):
            package.writestr(zipfile.ZipInfo(folder+'/'+name),files[name],zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(buf) as package:
        require(package.testzip() is None and package.read(folder+'/'+filename)==files[filename], 'CRC')
    data = buf.getvalue()
    item = dict(id=folder.lower(),name=folder,category=category,author=author,version=version,
                interfaces=interfaces,folders=[folder],toc=filename,license='MIT',licenseSha256=sha(license_bytes),
                licenseUrl=f'https://github.com/{repo}/blob/{revision}/{license_path}',
                source=f'https://github.com/{repo}/tree/{revision}',revision=revision,
                sha256=sha(data),size=len(data),dependencies=[])
    if previous:
        require(previous['author']==author and previous['source'].split('/tree/')[0]==item['source'].split('/tree/')[0],'credit change')
    return item, data

def main():
    path = 'catalog/forever.json'
    catalog = json.loads(pathlib.Path(path).read_text())
    items = {x['id']:x for x in catalog['addons']}
    cache, changed = {}, {}
    for rule in json.loads(pathlib.Path('approved.json').read_text()):
        repo, toc, _ = rule
        try:
            if repo not in cache:
                cache[repo] = read_url('https://codeload.github.com/'+repo+'/zip/HEAD')
            key = pathlib.Path(toc).stem.removesuffix('_Camelot').lower()
            old = items.get(key)
            item, data = build(cache[repo],rule,old)
            if old and item['sha256']==old['sha256']:
                continue
            changed[item['name']+'.zip'] = data
            items[key] = item
        except Exception as e:
            print('Held',toc,str(e)[:80])
    print('Validated',len(changed),list(changed))
    if not changed or not pathlib.Path('publish.enabled').exists():
        return
    tag = 'forever-'+sha(json.dumps([x['sha256'] for x in items.values()]).encode())[:20]
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in changed.items():
            (pathlib.Path(tmp)/name).write_bytes(data)
        if subprocess.run(['gh','release','view',tag,'-R',REPO],capture_output=True).returncode:
            gh('release','create',tag,'-R',REPO,'--title',tag,'--notes','Source-only Forever packages. Original credits and MIT notices are included.',*map(str,pathlib.Path(tmp).glob('*.zip')))
        for item in items.values():
            if 'downloadUrl' in item:
                continue
            name = item['name']+'.zip'
            url = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
            require(sha(read_url(url))==item['sha256'],'release mismatch')
            item['downloadUrl'] = url
    catalog['addons'] = sorted(items.values(),key=lambda x:x['id'])
    payload = dict(message='Refresh verified Forever downloads',sha=gh('api',f'repos/{REPO}/contents/{path}','--jq','.sha').decode().strip(),
                   content=base64.b64encode((json.dumps(catalog,indent=2)+'\n').encode()).decode())
    gh('api','-X','PUT',f'repos/{REPO}/contents/{path}','--input','-',data=json.dumps(payload).encode())

if __name__ == '__main__':
    main()
