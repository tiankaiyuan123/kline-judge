"""FIFO admission ahead of image packing, with a final atomic debit by the existing client.
No network connections or credential handling. One gate per client, including all retries.
"""
import collections,threading,time
from contextlib import contextmanager

class Admission:
    def __init__(self,lock,available,timeout=1900):
        # available() reads the reconciled balance with the same lock held.
        self.cv=threading.Condition(lock)
        self.available=available
        self.timeout=timeout
        self.queue=collections.deque()
        self.packing={}
        self.stats=[]
    def changed(self):
        # Invoke after releasing the existing reconciliation lock.
        with self.cv:self.cv.notify_all()
    @contextmanager
    def turn(self,task,reserve):
        if reserve<=0:raise ValueError('nonpositive hold')
        ticket=object()
        start=time.monotonic()
        with self.cv:
            self.queue.append(ticket)
            try:
                while self.queue[0] is not ticket or self.available()-sum(self.packing.values())<reserve:
                    left=self.timeout-(time.monotonic()-start)
                    if left<=0:raise TimeoutError('admission timed out')
                    self.cv.wait(min(1,left))
                self.packing[ticket]=reserve
                self.stats.append((task,time.monotonic()-start))
            finally:
                self.queue.remove(ticket)
                self.cv.notify_all()
        def admitted():
            # Call immediately after the debit and before HTTP, outside the lock.
            with self.cv:
                self.packing.pop(ticket,None)
                self.cv.notify_all()
        try:yield admitted
        finally:admitted()

class PacedTransport:
    """Remove the temporary packing hold when the metered POST begins.
    Wrap around the upload transport once. All attempts still use the client cap.
    """
    def __init__(self,http,admission):
        self.http=http
        self.admission=admission
        self.current=threading.local()
    def __getattr__(self,name):return getattr(self.http,name)
    def post(self,url,**kwargs):
        if url=='v1/chat/completions' and getattr(self.current,'release',None):
            self.current.release()
        return self.http.post(url,**kwargs)
    def attempt(self,fn,run,task,prompt,images,validate,*,reserve):
        with self.admission.turn(task,reserve) as release:
            self.current.release=release
            try:return fn(run,task,prompt,images,validate)
            finally:self.current.release=None
