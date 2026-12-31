"""Dedicated 500 USD goal ledger. Fixed-point amounts and serialized reservations."""
import json
import sqlite3
import time
import uuid
from pathlib import Path
from contextlib import closing

ROOT=Path(__file__).resolve().parent
OLD=ROOT/'money.sqlite'
DB=ROOT.parent/'runs'/'goal-ledger.sqlite'
SCALE=1_000_000_000
LIMIT=500*SCALE
# Nanodollars per token. Use the approved study's existing USD estimates.
RATES={'judge':(300,6,1200),'vision':(300,300,1200),'planner':(300,6,1200),'glm':(1400,1400,4400)}

def db():
    DB.parent.mkdir(exist_ok=True,parents=True)
    con=sqlite3.connect(DB,timeout=45,isolation_level=None)
    con.execute("""CREATE TABLE IF NOT EXISTS calls (
      id TEXT PRIMARY KEY,job TEXT,kind TEXT,started REAL,reserved INTEGER NOT NULL,
      amount INTEGER,ended REAL,i INTEGER DEFAULT 0,c INTEGER DEFAULT 0,o INTEGER DEFAULT 0,
      status INTEGER, model TEXT, output_limit INTEGER, effort TEXT, CHECK(amount IS NULL OR amount>=0))""")
    con.execute("""CREATE VIEW IF NOT EXISTS requests_all AS SELECT id,job,kind,started,
       coalesce(amount,reserved)*1.0/1000000000 usd,case when amount is null then 'hold' else 'paid' end stage,
       i,c,o,status from calls""")
    return con

def totals():
    with closing(db()) as con:
        paid,hold,n,i,c,o=con.execute("""SELECT sum(amount),sum(case when amount IS NULL then reserved else 0 end),count(*),sum(i),sum(c),sum(o) FROM calls""").fetchone()
    paid=paid or 0
    hold=hold or 0
    return dict(limit=LIMIT/SCALE,paid=paid/SCALE,pending=hold/SCALE,requests=n,input=i or 0,cache=c or 0,output=o or 0,available=(LIMIT-paid-hold)/SCALE)

def reserve_call(job,kind,request,nbytes):
    if kind not in RATES:raise ValueError('unpriced model')
    n=request['max_tokens']
    if type(n)!=int or not 0<n<=65536 or nbytes<=0:raise ValueError('invalid bounds')
    # Text BPE cannot exceed the byte count of the payload plus framing overhead.
    # For multimodal calls count even the base64 text in the request as billable.
    cap=(nbytes+8192)*RATES[kind][0]+n*RATES[kind][2]
    key=uuid.uuid4().hex
    with closing(db()) as con:
        con.execute('BEGIN IMMEDIATE')
        used=con.execute('SELECT coalesce(sum(coalesce(amount,reserved)),0) FROM calls').fetchone()[0]
        if (ROOT/'PAUSE').exists() or (ROOT/'halted').exists() or used+cap>LIMIT:
            raise RuntimeError('Goal paused or reservation exceeds the remaining USD budget')
        con.execute('INSERT INTO calls(id,job,kind,started,reserved,model,output_limit,effort) VALUES(?,?,?,?,?,?,?,?)',
            (key,job,kind,time.time(),cap,request['model'],n,request.get('reasoning_effort','disabled')))
        con.commit()
    return key

def settle(key,i,c,o,status=200):
    if not all(type(v)==int for v in (i,c,o)) or not 0<=c<=i or o<0:raise ValueError('invalid receipt')
    with closing(db()) as con:
        con.execute('BEGIN IMMEDIATE')
        row=con.execute('SELECT kind,reserved FROM calls WHERE id=? AND amount IS NULL',(key,)).fetchone()
        if not row:raise ValueError('unknown or duplicate receipt')
        kind,cap=row
        a,b,d=RATES[kind]
        usd=(i-c)*a+c*b+o*d
        con.execute('UPDATE calls SET amount=?,i=?,c=?,o=?,status=?,ended=? WHERE id=?',(usd,i,c,o,status,time.time(),key))
        if usd>cap:(ROOT/'halted').touch()
        con.commit()
    if usd>cap:raise RuntimeError('Receipt exceeds configured bound. Stop and inspect pricing.')

def receipt(con,key):
    stmt='select stage,usd,i,c,o from requests_all where id=?'
    row=con.execute(stmt,(key,)).fetchone()
    if row is None and OLD.is_file():
        with closing(sqlite3.connect('file:'+str(OLD)+'?mode=ro',uri=True)) as legacy:
            row=legacy.execute(stmt,(key,)).fetchone()
    return row

if __name__=='__main__':print(json.dumps(totals()))

