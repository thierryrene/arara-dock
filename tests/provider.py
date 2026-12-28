"""Mock just the browser end of the native messaging pipe."""
import json
import os
from pathlib import Path
import struct
from subprocess import Popen, PIPE
from threading import Thread


class Browser:
    def __init__(self):
        assert os.environ.get('ARARA_ISOLATED') == 'yes'
        self.path = Path.home() / 'host-Firefox'
        if not self.path.exists():
            self.path.write_bytes(Path('browser/host').read_bytes())
            self.path.chmod(0o700)
        self.process = Popen([self.path], stdin=PIPE, stdout=PIPE)
        self.actions = []
        self.worker = Thread(target=self.run, daemon=True)
        self.worker.start()

    def run(self):
        while True:
            header = self.process.stdout.read(4)
            if not header:
                return
            size, = struct.unpack('=I', header)
            req = json.loads(self.process.stdout.read(size))
            self.actions.append(req)
            if req['op'] == 'list':
                rows = [dict(private=False, id=i, window=i // 3, title=title,
                             active=i % 3 == 0, audible=i == 2) for i, title in enumerate((
                                 'Arara Dock · Projeto', 'Agenda da semana', 'Sessão de música',
                                 'Documentação', 'Planejamento', 'Painel de métricas'))]
                rows.append(dict(private=True, id=42, window=3, title='Privada'))
            else:
                rows = True
            msg = json.dumps(dict(serial=req['serial'], result=rows)).encode()
            self.process.stdin.write(struct.pack('=I', len(msg)) + msg)
            self.process.stdin.flush()

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=3)
        self.worker.join(timeout=2)
        self.process.stdout.close()
