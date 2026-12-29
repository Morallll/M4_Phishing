"""MAIL GUARD. Flask và máy chủ dự phòng cùng dùng Service.check."""
import json
from pathlib import Path
from bridge import ROOT,prepare

def summary(service):
    return {k:service.report[k] for k in ('model','email','url','train','test','excluded_unknown')}

def create_app(service):
    from flask import Flask,render_template,request,jsonify
    web=Flask(__name__)
    web.config['MAX_CONTENT_LENGTH']=256*1024
    @web.get('/')
    def index():
        return render_template('index.html')
    @web.get('/api/info')
    def info():
        return jsonify(summary(service))
    @web.post('/api/check')
    def check():
        result,status=service.check(request.get_json(silent=True))
        return jsonify(result),status
    @web.errorhandler(413)
    def oversized(_):
        return jsonify(success=False,message='Dữ liệu quá dài.'),413
    return web

def local_server(service,port):
    from http.server import BaseHTTPRequestHandler,HTTPServer
    paths={'/':('templates/index.html','text/html'),
           '/static/css/style.css':('static/css/style.css','text/css'),
           '/static/js/script.js':('static/js/script.js','text/javascript')}
    class Handler(BaseHTTPRequestHandler):
        def reply(self,obj,status=200,mime='application/json'):
            data=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type',mime+'; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.path=='/api/info':
                return self.reply(summary(service))
            if self.path not in paths:
                return self.send_error(404)
            name,mime=paths[self.path]
            self.reply((ROOT/name).read_bytes(),200,mime)
        def do_POST(self):
            if self.path!='/api/check':
                return self.send_error(404)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<=size<=262144:
                    return self.reply(dict(success=False,message='Dữ liệu quá dài.'),413)
                data=json.loads(self.rfile.read(size)) if self.headers.get_content_type()=='application/json' else None
            except (ValueError,RecursionError):
                data=None
            self.reply(*service.check(data))
        def log_message(self,*args):
            pass
    return HTTPServer(('127.0.0.1',port),Handler)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--local',action='store_true')
    parser.add_argument('--port',type=int,default=5000)
    args=parser.parse_args()
    service,_=prepare()
    print(summary(service),flush=True)
    print(f'http://127.0.0.1:{args.port}',flush=True)
    if not args.local:
        try:
            web=create_app(service)
        except ModuleNotFoundError as exc:
            if exc.name!='flask':
                raise
            args.local=True
    if args.local:
        with local_server(service,args.port) as http:
            http.serve_forever()
    else:
        web.run(host='127.0.0.1',port=args.port,debug=False)

# Tương thích các bài kiểm thử của Hậu dùng "import app; app.app.test_client()".
def __getattr__(name):
    if name == 'app':
        globals()['app'] = create_app(prepare()[0])
        return globals()['app']
    raise AttributeError(name)
