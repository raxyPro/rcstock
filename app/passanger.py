import os
import sys
sys.path.insert(0, os.path.dirname(__file__))


def application(environ, start_response):
    start_response('200 OK', [('Content-Type', 'text/plain')])
    message = 'It works!\n'
    version = 'Python %s\n' % sys.version.split()[0]
    e = "my sql installed successfully"
    try:
        import mysql
    except:
        e = " error installing mysql"
    v = sys.version
    response = '\n'.join([message, version,e,v])
    return [response.encode()]
