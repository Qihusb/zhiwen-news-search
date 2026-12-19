"""Double-click start.cmd. Reuse the running service and launch the default browser."""
import json,os,socket,threading,time,urllib.request,webbrowser
from versioning import backend_version

def compatible(port,version):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/version',timeout=1) as response:
            info=json.load(response)
            return info.get('service')=='zhiwen' and info.get('backend')==version
    except Exception:
        return False

def available(port):
    with socket.socket() as s:
        try:s.bind(('127.0.0.1',port));return True
        except OSError:return False

def choose_port(start,version):
    for port in range(start,min(start+50,65536)):
        if compatible(port,version):return port,True
        if available(port):return port,False
    raise RuntimeError('没有找到可用的本地端口。')

def open_browser(port,version):
    for _ in range(450):
        if compatible(port,version):
            webbrowser.open(f'http://127.0.0.1:{port}/')
            return
        time.sleep(.5)
if __name__=='__main__':
    preferred=int(os.environ.get('NEWS_PORT',8765))
    version=backend_version()
    port,reuse=choose_port(preferred,version)
    url=f'http://127.0.0.1:{port}/'
    if port!=preferred:print(f'端口 {preferred} 已被其他服务或旧版本使用，改用 {port}。',flush=True)
    if reuse:
        webbrowser.open(url)
    else:
        os.environ['NEWS_PORT']=str(port)
        print('知闻新闻检索  '+url+'  启动后请保持本窗口打开，按 Ctrl+C 退出。')
        threading.Thread(target=open_browser,args=(port,version),daemon=True).start()
        import runpy
        runpy.run_module('app',run_name='__main__')
