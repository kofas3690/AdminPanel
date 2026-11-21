import json, os, subprocess, sys, tempfile, stat
if os.geteuid()!=0:
    print('skipped: this test needs root (the helper chowns the file to root). Run: sudo python3 tests/test_presets_save.py'); sys.exit(77)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d=tempfile.mkdtemp(); conf=d+"/presets.json"
src=open(ROOT+"/packaging/live/sbin/adminpanel-presets").read().replace('CONF = "/etc/adminpanel/presets.json"','CONF = %r'%conf)
h=d+"/helper.py"; open(h,"w").write(src)
def run(*a, inp=None):
    r=subprocess.run(["python3",h,*a],input=inp,capture_output=True,text=True); return r.returncode,r.stdout,r.stderr
good={"presets":[{"id":"check-disk","label":"Check disk usage","description":"df","kind":"safe","argv":["/usr/bin/df","-h"],"timeout":10},
                 {"id":"up","label":"Uptime","kind":"safe","argv":["/usr/bin/uptime"],"timeout":5,"admin_only":True}]}
c,o,e=run("save",inp=json.dumps(good)); assert c==0 and json.loads(o)=={"saved":2},(c,o,e)
st=os.stat(conf); assert st.st_uid==0 and not st.st_mode&(stat.S_IWGRP|stat.S_IWOTH) and st.st_mode&0o644==0o644
c,o,e=run("dump"); j=json.loads(o); assert [p["id"] for p in j["presets"]]==["check-disk","up"] and j["presets"][0]["argv"]==["/usr/bin/df","-h"] and j["max"]==20
c,o,e=run("list"); assert "argv" not in json.loads(o)["presets"][0]
c,o,e=run("run","up"); assert c==0 and json.loads(o)["ok"]
# second save makes a backup of the first
good2={"presets":good["presets"][:1]}; run("save",inp=json.dumps(good2)); assert os.path.exists(conf+".bak") and len(json.loads(open(conf+".bak").read())["presets"])==2
# rejections (and the file stays as it was)
before=open(conf).read()
bad=[ ({"presets":[{**good["presets"][0],"argv":["/bin/sh","-c","id"]}]},"shell or interpreter"),
      ({"presets":[{**good["presets"][0],"argv":["/usr/bin/env","id"]}]},"shell or interpreter"),
      ({"presets":[{**good["presets"][0],"argv":["df","-h"]}]},"full path"),
      ({"presets":[{**good["presets"][0],"argv":["/nonexistent/x"]}]},"missing"),
      ({"presets":[{**good["presets"][0],"id":"Bad ID"}]},"id must be"),
      ({"presets":[{**good["presets"][0],"timeout":99}]},"time limit"),
      ({"presets":[{**good["presets"][0],"kind":"x"}]},"kind"),
      ({"presets":[{**good["presets"][0],"label":" "}]},"name is required"),
      ({"presets":[good["presets"][0],good["presets"][0]]},"used twice"),
      ({"presets":[good["presets"][0]]*21},"at most 20"),
      ({"nope":1},"expected"), ]
for body,frag in bad:
    c,o,e=run("save",inp=json.dumps(body)); assert c!=0 and frag in e,(body,c,e)
    assert open(conf).read()==before
c,o,e=run("save",inp="not json"); assert c!=0 and "valid JSON" in e
c,o,e=run("save",inp="x"*(65*1024)); assert c!=0 and "too much" in e
# hand-written preset with a shell still LISTS and runs (unchanged behaviour); only the editor refuses it
open(conf,"w").write(json.dumps({"presets":[{"id":"legacy","label":"Legacy","kind":"safe","argv":["/bin/sh","-c","echo hi"],"timeout":5}]})); os.chmod(conf,0o644)
c,o,e=run("list"); assert [p["id"] for p in json.loads(o)["presets"]]==["legacy"],(o,e)
c,o,e=run("run","legacy"); assert json.loads(o)["output"].strip()=="hi"
c,o,e=run("dump"); assert json.loads(o)["presets"][0]["argv"][0]=="/bin/sh"
print("presets save ok")
