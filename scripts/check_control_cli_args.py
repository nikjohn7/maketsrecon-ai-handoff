"""Exercise installed Claude argument parsing against a localhost fake API.

Uses synthetic text/key, bare mode (no subscription auth), isolated config and
an explicit loopback API URL. This is an optional CLI integration probe, not a
unit test or real model run. It cannot verify provider availability or billing.
The client is terminated after the fake endpoint receives the parsed prompt;
this does not exercise a completed model response or provider error handling.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.recorded_control import BoundedRunner
from marketsrecon.recording import RecordingError


def main():
    requests=[]
    received=threading.Event()
    watchers=[]
    prompt='Synthetic control argument-parser probe.'
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            body=json.dumps({'type':'error','error':{'type':'authentication_error','message':'synthetic localhost rejection'}}).encode()
            self.send_response(401); self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
            if prompt in json.dumps(requests[-1].get('messages',[])):
                received.set()
        def log_message(self,*args):
            pass
    with tempfile.TemporaryDirectory(prefix='task04-cli-probe-') as name:
        root=Path(name)
        server=HTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        environment={'PATH':os.environ['PATH'],'HOME':os.environ['HOME'],
            'CLAUDE_CONFIG_DIR':str(root/'config'),'ANTHROPIC_API_KEY':'synthetic-localhost-only',
            'ANTHROPIC_BASE_URL':f'http://127.0.0.1:{server.server_port}',
            'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC':'1'}
        class ProbeProcess(subprocess.Popen):
            def communicate(self,input=None,timeout=30):
                return super().communicate(input=input,timeout=timeout)
        def launch(command,**kwargs):
            command=command[:1]+['--bare']+command[1:]
            kwargs['env']=environment
            process=ProbeProcess(command,**kwargs)
            def stop_probe():
                received.wait(20)
                if process.poll() is None:
                    process.terminate()
            watcher=threading.Thread(target=stop_probe,daemon=True)
            watchers.append(watcher); watcher.start()
            return process
        runner=BoundedRunner(root,launch=launch)
        try:
            try:
                runner(['claude','-p','--output-format','json','--model','claude-opus-5-5','--effort','high',prompt],prompt)
            except RecordingError:
                pass
            else:
                raise AssertionError('fake API must reject authentication')
            if not requests or not any(prompt in json.dumps(body.get('messages',[])) for body in requests):
                raise AssertionError('prompt did not reach localhost stub')
            print('PASS: corrected argument vector delivered synthetic prompt to localhost stub; no real provider or subscription authentication used')
        finally:
            server.shutdown(); server.server_close(); thread.join()
            received.set()
            for watcher in watchers: watcher.join()


if __name__=='__main__':
    main()
