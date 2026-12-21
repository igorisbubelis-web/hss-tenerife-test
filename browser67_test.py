from playwright.sync_api import sync_playwright
import subprocess,os,tempfile
with tempfile.TemporaryDirectory() as d:
 env=dict(os.environ,HSS_DB=d+'/test.db',HSS_ADMIN_PASSWORD='fictional-test-password',HSS_INSECURE_TEST='1',PORT='18767');p=subprocess.Popen(['python','server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  import time;time.sleep(.4)
  with sync_playwright() as pw:
   for engine in ('chromium','webkit'):
    try:
     b=getattr(pw,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}),timeout=5000)
     for w in (390,1280):
      page=b.new_page(viewport={'width':w,'height':900});page.goto('http://127.0.0.1:18767/',timeout=5000);page.screenshot(path=f'evidence/alpha67-{engine}-{w}.png');print(engine,w,'loaded');page.close()
     b.close()
    except Exception as e: print(engine,str(e)[:500])
 finally:p.terminate();p.wait()
