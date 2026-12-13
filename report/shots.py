import re, subprocess, requests, os
B="http://localhost:5001"; D="report/build"; F="report/fig"
CH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
s=requests.Session()
t=re.search(r'name="_csrf" value="([^"]+)"',s.get(B+"/login").text).group(1)
css=open("app/static/style.css").read(); js=open("app/static/app.js").read()
def inline(html):
    html=re.sub(r'<link[^>]*stylesheet[^>]*>',lambda m:"<style>"+css+"</style>",html)
    html=re.sub(r'<script[^>]*src="[^"]*app\.js[^"]*"[^>]*></script>',lambda m:"<script>"+js.replace("</script>","<\\/script>")+"</script>",html)
    return html
def shot(name,html,w=1440,h=900):
    p=os.path.abspath(f"{D}/{name}.html"); open(p,"w").write(inline(html))
    subprocess.run([CH,"--headless=new","--disable-gpu","--hide-scrollbars",f"--window-size={w},{h}","--virtual-time-budget=3000",f"--screenshot={os.path.abspath(F)}/{name}.png","file://"+p],capture_output=True)
shot("ui_login",s.get(B+"/login").text,1280,760)
s.post(B+"/login",data={"username":"admin","password":os.environ.get("DEMO_PASSWORD","foodloop123"),"_csrf":t})
for n,path,h in [("ui_dashboard","/",1250),("ui_inventory","/inventory",1100),("ui_requests","/requests",1100),("ui_deliveries","/deliveries",1000),("ui_partners","/partners",1000),("ui_analytics","/analytics",1340),("ui_activity","/activity",1000)]:
    shot(n,s.get(B+path).text,1440,h)
