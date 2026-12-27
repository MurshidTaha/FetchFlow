"""Persistent independent download queue settings."""
from datetime import datetime,timedelta
import json
import os
from pathlib import Path

DEFAULT={"enabled":True,"start":"00:00","end":"00:00","days":list(range(7)),"parallel":3,"limit":0,"priority":0}

def load_queues(path):
    try:data=json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError,ValueError):data={}
    return {"Default":dict(DEFAULT,**data.get("Default",{})),**{name:dict(DEFAULT,**value) for name,value in data.items() if name!="Default"}}

def save_queues(path,queues):
    path=Path(path)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(queues,indent=2),encoding="utf-8")
    os.replace(tmp,path)

def minutes(value):
    hour,minute=map(int,value.split(":"))
    if not (0<=hour<24 and 0<=minute<60):raise ValueError("Use HH:MM in 24-hour time.")
    return hour*60+minute

def eligible(config,now=None):
    if not config["enabled"]:return False
    now=now or datetime.now()
    current=now.hour*60+now.minute
    start,end=minutes(config["start"]),minutes(config["end"])
    if start==end:return now.weekday() in config["days"]
    if start<end:return now.weekday() in config["days"] and start<=current<end
    return (current>=start and now.weekday() in config["days"]) or (current<end and (now-timedelta(days=1)).weekday() in config["days"])
