"""Double-click start.cmd. Reuse the running service and launch the default browser."""
import json,os,threading,time,urllib.request,webbrowser
port=int(os.environ.get('NEWS_PORT',8765))
url=f'http://127.0.0.1:{port}/'
def running():
    try:
        with urllib.request.urlopen(url+'api/stats',timeout=1) as response:
            return 'trending' in json.load(response)
    except Exception:
        return False
def open_browser():
    for _ in range(450):
        if running():
            webbrowser.open(url)
            return
        time.sleep(.5)
if __name__=='__main__':
    if running():
        webbrowser.open(url)
    else:
        print('知闻新闻检索  '+url+'  启动后请保持本窗口打开，按 Ctrl+C 退出。')
        threading.Thread(target=open_browser,daemon=True).start()
        import runpy
        runpy.run_module('app',run_name='__main__')
