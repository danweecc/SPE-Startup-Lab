"""Optional process boundary for each authenticated browser session."""
import json,multiprocessing,threading,time

def serve(pipe):
    from web_lab import Lab
    lab=Lab()
    try:
        while True:
            if not pipe.poll(3):
                if lab.r:
                    lab.key_sequence=None
                    lab.r.setptt(0)
                    lab.r.plant.drive.enabled=False
                    if getattr(lab.r,"pickup",None):lab.r.pickup.stop()
                continue
            args=pipe.recv()
            if args is None:break
            try:
                reply=lab.handle(*args)
                msg=json.dumps([True,reply],allow_nan=False)
            except Exception as exc:
                lab.running=False
                msg=json.dumps([False,str(exc)[:180]])
            pipe.send_bytes(msg.encode())
    except (EOFError,BrokenPipeError):
        pass
    finally:pipe.close()

class Worker:
    def __init__(self):
        self.lock=threading.Lock()
        self.touched=time.monotonic()
        ctx=multiprocessing.get_context('spawn')
        self.pipe,child=ctx.Pipe()
        self.process=ctx.Process(target=serve,args=(child,),daemon=True)
        self.process.start()
        child.close()
        self.empty=False

    def handle(self,*args):
        try:
            self.pipe.send(args)
            if not self.pipe.poll(25):raise TimeoutError()
            good,value=json.loads(self.pipe.recv_bytes(2097152))
        except (OSError,EOFError):
            self.close()
            raise ValueError('Worker stopped. Reload the board.') from None
        if not good:raise ValueError(value)
        self.empty=args[0].get('op')=='unload'
        return value

    def close(self):
        if self.process.is_alive():
            try:self.pipe.send(None)
            except OSError:pass
            self.process.join(1)
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(1)
        self.pipe.close()
