
# -*- coding: utf-8 -*-
import json
import sys
from threading import Thread
import threading
import time
import traceback
try:
    from oai_dialogue import comm, udp
except:
    import comm, udp

class Command(object):
    def __init__(self):
        self.command = self.__class__.__name__
        
class ConfigTabletWifi(Command):
    def __init__(self, ssid, pwd, security_type="wep"):
        # type (str, str, str) -> SetWifiCredentials
        super(ConfigTabletWifi, self).__init__()
        self.ssid = ssid
        self.pwd = pwd
        self.security_type = security_type

class OpenUrlOnTablet(Command):
    def __init__(self, url):
        # type: (str) -> OpenUrlOnTablet
        super(OpenUrlOnTablet, self).__init__()
        self.url = url
        
class ConfigSpeech(Command):
    def __init__(self, language, animated, speed):
        # type: (str, bool, int) -> ConfigSpeech
        super(ConfigSpeech, self).__init__()
        self.language = language
        self.animated = animated
        self.speed = speed

class Say(Command):
    def __init__(self, text):
        # type: (str) -> Say
        super(Say, self).__init__()
        self.text = text

class ConfigAudio(Command):
    def __init__(self, output_volume):
        # type: (int) -> ConfigAudio
        super(ConfigAudio, self).__init__()
        self.output_volume = output_volume

import ast
import inspect
import socket
import os
from datetime import datetime
ZMQ_PORT = 51001

_all_command_names = []
with open(inspect.getsourcefile(lambda: None) or __file__, "r") as f:
    tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if any([isinstance(base, ast.Name) and base.id == Command.__name__ for base in node.bases]):
                _all_command_names.append(node.name)

def parse_json(jsn):
    dct = jsn if isinstance(jsn,dict) else json.loads(jsn)
    command_name = dct.get("command")
    if command_name in _all_command_names:
        del dct["command"]
        command = eval(command_name + "(**dct)")
        return command


class CommandReceiver:
    def __init__(self, callback):
        # type: (callable[[Command], None]) -> CommandReceiver
        self.callback = callback
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("0.0.0.0", ZMQ_PORT))
        self.sock.listen(5)
        def loop():
            while self.running:
                try:
                    self.sock.settimeout(1.0)
                    try:
                        conn, addr = self.sock.accept()
                    except socket.timeout:
                        continue
                        
                    data = conn.recv(4096)
                    if data:
                        request = json.loads(data.decode('utf-8'))
                        print('request:', request)
                        command_name = request.get("command", None)
                        if command_name in _all_command_names:
                            parms = request.copy()
                            del parms["command"]
                            command = eval(command_name + "(**parms)")
                            self.callback(command)
                
                        response = {'time': datetime.now().isoformat()}
                        conn.sendall(json.dumps(response).encode('utf-8'))
                    conn.close()
                except Exception:
                    traceback.print_exc()            

        t = Thread(target=loop)
        t.daemon = True
        t.start()
                
    def stop(self):
        self.running = False
        try:
            self.sock.close()
        except:
            pass
 
class CommandSender:
    def __init__(self, host=None):
        if host is None:
            host = os.getenv("ROBOT_IP", "nao")
        self.host = host

    def send(self, command):
        # type: (Command) -> None
        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(2.0)
                s.connect((self.host, ZMQ_PORT))
                s.sendall(json.dumps(command.__dict__).encode('utf-8'))
                data = s.recv(4096)
                s.close()
                response = json.loads(data.decode('utf-8'))
                print(response)
                return response
            except Exception as e:
                time.sleep(.5)


