#!/usr/bin/env python3
"""Build an exact non-root scratch OCI layout and narrow Docker contexts."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'integrations/action'))
from artifacts import manifest_assets,verify_archive

OWNER=65532
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def sha(data):return hashlib.sha256(data).hexdigest()
def blob(root,data,media):
    digest=sha(data);path=root/'blobs/sha256'/digest
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():assert path.read_bytes()==data
    else:path.write_bytes(data)
    return {'mediaType':media,'digest':'sha256:'+digest,'size':len(data)}


def layer(files):
    raw=io.BytesIO()
    with tarfile.open(fileobj=raw,mode='w',format=tarfile.USTAR_FORMAT) as tar:
        for name,mode,owner in [('usr',0o755,0),('usr/local',0o755,0),('usr/local/bin',0o755,0),('licenses',0o755,0),('licenses/go',0o755,0),('licenses/yaml-v3',0o755,0),('work',0o755,OWNER),('reports',0o700,OWNER)]:
            entry=tarfile.TarInfo(name);entry.type=tarfile.DIRTYPE;entry.mode=mode;entry.uid=entry.gid=owner;tar.addfile(entry)
        for name,payload,mode in files:
            entry=tarfile.TarInfo(name);entry.size=len(payload);entry.mode=mode;tar.addfile(entry,io.BytesIO(payload))
    data=raw.getvalue();return data,gzip.compress(data,compresslevel=9,mtime=0)


def build(manifest,mirror,output):
    document,assets=manifest_assets(manifest);output.mkdir(parents=True,exist_ok=False)
    layout=output/'oci';layout.mkdir();(layout/'oci-layout').write_text('{"imageLayoutVersion":"1.0.0"}\n');manifests=[]
    for arch in ('amd64','arm64'):
        asset=assets['linux/'+arch];files=verify_archive(mirror/asset.name,asset,all_members=True)
        selected=[('usr/local/bin/faultline',files['faultline'][0],0o755),('licenses/Faultline-LICENSE',files['LICENSE'][0],0o644)]
        for name,(payload,_) in sorted(files.items()):
            if name.startswith('licenses/') and name!='licenses/README.md':selected.append((name,payload,0o644))
        raw,compressed=layer(selected);layer_descriptor=blob(layout,compressed,'application/vnd.oci.image.layer.v1.tar+gzip')
        cfg={'architecture':arch,'os':'linux','config':{'User':f'{OWNER}:{OWNER}','Entrypoint':['/usr/local/bin/faultline'],'Cmd':['help'],'WorkingDir':'/work','Labels':{'org.opencontainers.image.version':asset.release,'org.opencontainers.image.source':'https://github.com/orivstelq/faultline','org.opencontainers.image.description':'Local candidate; no registry publication'}},'rootfs':{'type':'layers','diff_ids':['sha256:'+sha(raw)]},'history':[{'created_by':'verified Faultline archive, scratch layer'}]}
        config=blob(layout,canonical(cfg),'application/vnd.oci.image.config.v1+json');image=blob(layout,canonical({'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','config':config,'layers':[layer_descriptor]}),'application/vnd.oci.image.manifest.v1+json');image['platform']={'os':'linux','architecture':arch};manifests.append(image)
        context=output/('context-'+arch);context.mkdir()
        (context/'faultline').write_bytes(files['faultline'][0]);(context/'faultline').chmod(0o755)
        for name,payload,mode in selected[1:]:
            path=context/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(payload);path.chmod(mode)
        for name in ('work','reports'):(context/name).mkdir()
        (context/'Dockerfile').write_text('FROM scratch\nCOPY --chmod=0755 faultline /usr/local/bin/faultline\nCOPY licenses/ /licenses/\nCOPY --chown=65532:65532 work/ /work/\nCOPY --chown=65532:65532 reports/ /reports/\nUSER 65532:65532\nWORKDIR /work\nENTRYPOINT ["/usr/local/bin/faultline"]\nCMD ["help"]\n')
        (context/'.dockerignore').write_text('*\n!faultline\n!licenses/\n!licenses/**\n!work/\n!reports/\n!Dockerfile\n')
    (layout/'index.json').write_bytes(canonical({'schemaVersion':2,'mediaType':'application/vnd.oci.image.index.v1+json','manifests':manifests}))
    validate(layout,assets)
    return manifests


def validate(layout,assets):
    def read(d):
        data=(layout/'blobs/sha256'/d['digest'].split(':')[1]).read_bytes();assert 'sha256:'+sha(data)==d['digest'] and len(data)==d['size'];return data
    index=json.loads((layout/'index.json').read_text());assert len(index['manifests'])==2
    for descriptor in index['manifests']:
        arch=descriptor['platform']['architecture'];image=json.loads(read(descriptor));config=json.loads(read(image['config']));assert config['architecture']==arch and config['config']['User']==f'{OWNER}:{OWNER}' and config['config']['Entrypoint']==['/usr/local/bin/faultline'];raw=gzip.decompress(read(image['layers'][0]));assert config['rootfs']['diff_ids']==['sha256:'+sha(raw)]
        with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
            assert tar.getmember('reports').uid==OWNER and tar.getmember('reports').mode==0o700
            assert tar.getmember('usr/local/bin/faultline').mode==0o755
    return index


def main():
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('mirror',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    first=args.output/'first';second=args.output/'second';args.output.mkdir(parents=True,exist_ok=False)
    a=build(args.manifest,args.mirror,first);b=build(args.manifest,args.mirror,second)
    def files(root):return {str(path.relative_to(root)):sha(path.read_bytes()) for path in root.rglob('*') if path.is_file()}
    assert a==b and files(first)==files(second)
    (args.output/'oci-checksums.json').write_text(json.dumps({'manifests':a,'files':files(first),'runtime':'not_run'},indent=2)+'\n');print('Two deterministic OCI layouts built and digest/mode/owner checked (runtime not exercised)')


if __name__=='__main__':main()
