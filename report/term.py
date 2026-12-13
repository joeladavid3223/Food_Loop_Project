import subprocess, html, os, sys
CH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
D="report/build"; F="report/fig"
def sh(cmd):
    r=subprocess.run(cmd,shell=True,capture_output=True,text=True,executable="/bin/bash")
    return (r.stdout+r.stderr).replace("mysql: [Warning] Using a password on the command line interface can be insecure.\n","")
def my(sql,extra=""):
    open(f"{D}/_q.sql","w").write(sql)
    return sh(f"mysql -uroot -t --force {extra} foodloop < {D}/_q.sql")
def term(name,title,text,width=1180):
    text=text.rstrip("\n"); lines=text.split("\n")
    maxlen=max(len(l) for l in lines)
    w=max(700,min(1700,int(maxlen*7.9)+60)); h=len(lines)*18+84
    body="".join(f"<div>{html.escape(l) or '&nbsp;'}</div>" for l in lines)
    page=f"""<html><body style="margin:0;background:#fff"><div style="width:{w-2}px;background:#1e1f22;border-radius:8px;overflow:hidden;font-family:Menlo,monospace;border:1px solid #444">
<div style="background:#3a3b3f;color:#bbb;padding:8px 14px;font:12px -apple-system,Helvetica">
<span style="display:inline-block;width:11px;height:11px;border-radius:50%;background:#ff5f56;margin-right:6px"></span><span style="display:inline-block;width:11px;height:11px;border-radius:50%;background:#ffbd2e;margin-right:6px"></span><span style="display:inline-block;width:11px;height:11px;border-radius:50%;background:#27c93f;margin-right:12px"></span>{html.escape(title)}</div>
<div style="padding:12px 16px;color:#d8dee9;font-size:12.5px;line-height:18px;white-space:pre">{body}</div></div></body></html>"""
    p=os.path.abspath(f"{D}/{name}.html"); open(p,"w").write(page)
    subprocess.run([CH,"--headless=new","--disable-gpu","--hide-scrollbars",f"--window-size={w},{h}",f"--screenshot={os.path.abspath(F)}/{name}.png","file://"+p],capture_output=True)
    print(name,w,h)
