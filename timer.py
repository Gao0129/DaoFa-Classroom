import json, os, threading, time, traceback
from pathlib import Path
from warnings import warn as log

DATA_DIR = Path.cwd() / 'data'
import ctypes as ct
from ctypes import wintypes as wt
import winsound
user=ct.windll.user32
user.GetAncestor.restype=wt.HWND
user.GetAncestor.argtypes=[wt.HWND,wt.UINT]
user.GetForegroundWindow.restype=wt.HWND
user.SetForegroundWindow.argtypes=[wt.HWND]
user.ShowWindow.argtypes=[wt.HWND,ct.c_int]
user.IsIconic.argtypes=[wt.HWND]
user.GetWindowTextW.argtypes=[wt.HWND,wt.LPWSTR,ct.c_int]
user.GetClassNameW.argtypes=[wt.HWND,wt.LPWSTR,ct.c_int]
user.IsWindow.argtypes=[wt.HWND]
def main_window():
    found=[]
    @ct.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    def match(hwnd,_):
        title=ct.create_unicode_buffer(512)
        cls=ct.create_unicode_buffer(128)
        user.GetClassNameW(hwnd,cls,128)
        if not cls.value.startswith('Chrome_WidgetWin_'):return True
        user.GetWindowTextW(hwnd,title,512)
        if not title.value.startswith('道法软件 · 课堂助手'):return True
        found.append(hwnd)
        return False
    user.EnumWindows(match,0)
    return found[0] if found else None

def front():
    hwnd=main_window()
    if hwnd:
        if user.IsIconic(hwnd):user.ShowWindow(hwnd,9)
        user.SetForegroundWindow(hwnd)

close_request=threading.Event()

lock=threading.RLock()
duration=remaining=60000
deadline=0
phase='ready'
sound_lock=threading.Lock()
def bell():
    if not sound_lock.acquire(False):return
    try:
        try:
            winsound.PlaySound(str(Path(__file__).with_name('bell.wav')),winsound.SND_FILENAME|winsound.SND_NODEFAULT)
        except Exception as exc:
            log('铃声播放失败，尝试蜂鸣音 '+repr(exc))
            for _ in range(3):
                try:winsound.Beep(1100,280)
                except Exception:
                    winsound.MessageBeep()
                    break
                time.sleep(.2)
    finally:sound_lock.release()
def clock_state(action=''):
    global duration,remaining,deadline,phase
    with lock:
        now=time.monotonic()
        if phase=='done' and now>=deadline:
            duration=remaining=60000
            phase='ready'
        previous=phase
        if phase=='running':remaining=max(0,round((deadline-now)*1000))
        if phase=='running' and not remaining:
            phase='done'
            threading.Thread(target=bell,daemon=True).start()
        if action=='toggle':
            if phase=='running':phase='paused'
            else:
                remaining=remaining or duration
                phase='running'
        elif action=='reset':
            remaining=duration
            phase='ready'
        elif action.startswith('set:'):
            duration=remaining=int(action[4:])
            phase='ready'
        elif action.startswith('add:'):
            remaining=max(0,min(5999000,remaining+int(action[4:])))
            if phase=='ready':duration=remaining=max(1000,remaining)
            elif not remaining:phase='done'
            elif phase=='done':phase='paused'
        if phase=='done' and previous!='done':
            deadline=now+4.0
        if action and phase=='running':deadline=now+remaining/1000
        return dict(ms=remaining,total=duration,phase=phase)
def watch():
    while True:
        time.sleep(.12)
        if phase in ('running','done'):clock_state()
threading.Thread(target=watch,daemon=True).start()
show_request=threading.Event()
worker=None
def open_timer_window():
    global worker
    with lock:
        close_request.clear()
        show_request.set()
        if not worker or not worker.is_alive():
            worker=threading.Thread(target=panel,daemon=True)
            worker.start()
def panel():
    try:make_panel()
    except Exception:log(traceback.format_exc())
def make_panel():
    import tkinter as tk
    w=tk.Tk()
    w.withdraw()
    w.overrideredirect(True)
    w.attributes('-topmost',True)
    w.configure(bg='white')
    canvas=tk.Canvas(w,highlightthickness=0,bg='white')
    canvas.pack(fill='both',expand=True)
    path=os.path.join(DATA_DIR,'timer-position.json')
    class View:
        visible=False
        expanded=False
        drag=None
        was_down=False
        last=None
        buttons=[]
    v=View()
    def bounds():
        r=wt.RECT()
        if user.SystemParametersInfoW(48,0,ct.byref(r),0):return r.left,r.top,r.right,r.bottom
        return 0,0,w.winfo_screenwidth(),w.winfo_screenheight()
    L,T,R,B=bounds()
    v.x,v.y=R-164,T+26
    try:
        with open(path) as f:v.x,v.y=map(int,json.load(f))
    except Exception:pass
    def layout(big):
        v.expanded=big
        v.until=time.monotonic()+8
        v.last=None
        W,H=(280,266) if big else (140,54)
        l,t,r,b=bounds()
        v.x=min(max(l,v.x),r-140)
        v.y=min(max(t,v.y),b-54)
        x=v.x if v.x+W<=r else max(l,v.x+140-W)
        y=v.y if v.y+H<=b else max(t,v.y+54-H)
        v.W,v.H=W,H
        w.geometry(f'{W}x{H}+{x}+{y}')
        w.deiconify()
        w.update_idletasks()
        w.attributes('-topmost',True)
        w.lift()
        v.visible=True
        v.hwnd=user.GetAncestor(w.winfo_id(),2)
        g=ct.windll.gdi32
        g.CreateRoundRectRgn.restype=wt.HANDLE
        region=g.CreateRoundRectRgn(0,0,W+1,H+1,26,26)
        user.SetWindowRgn(wt.HWND(v.hwnd),wt.HANDLE(region),1)
        paint()
    def card(x,y,a,b,rad,fill,edge=''):
        canvas.create_polygon(x+rad,y,a-rad,y,a,y,a,y+rad,a,b-rad,a,b,a-rad,b,x+rad,b,x,b,x,b-rad,x,y+rad,x,y,smooth=True,fill=fill,outline=edge)
    def label(x,y,text,size,ink,font='Microsoft YaHei UI'):
        canvas.create_text(x,y,text=text,font=(font,-size,'bold'),fill=ink)
    def button(x,y,width,height,text,cmd,bg='#F0F4F7',ink='#30435A'):
        card(x,y,x+width,y+height,8,bg)
        label(x+width/2,y+height/2,text,14,ink)
        v.buttons.append((x,y,x+width,y+height,cmd))
    def paint():
        s=clock_state()
        n=(s['ms']+999)//1000
        p=s['phase']
        blink=p=='done' and int(time.monotonic()*2)%2
        idle=not v.expanded and p in ('ready','paused')
        text=time.strftime('%H:%M') if idle else f'{n//60:02d}:{n%60:02d}'
        key=(text,p,blink,v.expanded)
        if v.last==key:return
        v.last=key
        canvas.delete('all')
        v.buttons=[]
        card(1,1,v.W-1,v.H-1,14,'#FFFEFC','#BFCAD4')
        ink='#BA5B08' if p=='paused' else ('#F8A09D' if blink else '#C83236') if p=='done' or (p=='running' and n<=10) else '#172C40'
        label(v.W/2,34 if v.expanded else 26,text,40 if v.expanded else 36,ink,'Consolas')
        if not v.expanded:return
        button(240,10,28,28,'×','close','#F3F4F4')
        for i,sec in enumerate([30,60,120,180]):
            button(14+i*64,68,59,32,'30秒' if i==0 else str(i)+'分','set:'+str(sec*1000))
        for i,sec in enumerate([-60,-30,-10,60,30,10]):
            button(14+i%3*86,108+i//3*36,80,30,('+' if sec>0 else '−')+('1分' if abs(sec)==60 else str(abs(sec))+'秒'),'add:'+str(sec*1000),'#F6F7F8' if sec<0 else '#E6F5F1','#245F57' if sec>0 else '#445568')
        button(14,184,164,38,{'running':'暂停','paused':'继续'}.get(p,'开始'),'toggle','#12766C','white')
        button(186,184,80,38,'重置','reset')
        button(14,228,118,30,'主界面','main','#FFFEFC')
        button(148,228,118,30,'收起  ∧','fold','#FFFEFC')
    def press(e):
        v.until=time.monotonic()+8
        cmd=next((a for x,y,r,b,a in v.buttons if x<=e.x<=r and y<=e.y<=b),None)
        v.drag=(e.x_root,e.y_root,v.x,v.y,cmd)
        v.moved=False
    def move(e):
        if not v.drag:return
        x,y,a,b,cmd=v.drag
        if cmd:return
        dx,dy=e.x_root-x,e.y_root-y
        if not v.moved and abs(dx)+abs(dy)<5:return
        v.moved=True
        v.x,v.y=a+dx,b+dy
        layout(v.expanded)
    def release(e):
        if not v.drag:return
        cmd=v.drag[-1]
        v.drag=None
        if v.moved:
            try:
                with open(path,'w') as f:json.dump([v.x,v.y],f)
            except OSError:pass
        elif not v.expanded:layout(True)
        elif cmd=='close':
            v.visible=False
            w.withdraw()
        elif cmd=='main':
            layout(False)
            front()
        elif cmd=='fold' or not cmd:layout(False)
        else:
            s=clock_state(cmd)
            if cmd=='toggle' and s['phase']=='running':layout(False)
            else:paint()
    def tick():
        if close_request.is_set():
            close_request.clear()
            show_request.clear()
            v.visible=False
            v.drag=None
            w.withdraw()
        if show_request.is_set():
            v.owner=main_window()
            show_request.clear()
            layout(False)
        if v.visible and v.owner and not user.IsWindow(v.owner):
            v.owner=main_window()
            if not v.owner:
                v.visible=False
                v.drag=None
                w.withdraw()
                clock_state('reset')
        if v.visible:
            if v.expanded and v.last and v.last[1]=='done' and phase=='ready' and remaining==60000 and not v.drag:
                layout(False)
            if v.expanded:
                down=user.GetAsyncKeyState(1)<0
                x,y=w.winfo_pointerxy()
                outside=not(0<=x-w.winfo_rootx()<v.W and 0<=y-w.winfo_rooty()<v.H)
                if not v.drag and (time.monotonic()>=v.until or (down and not v.was_down and outside)):layout(False)
                v.was_down=down
            paint()
        w.after(35 if v.visible and v.expanded else 120,tick)
    canvas.bind('<ButtonPress-1>',press)
    canvas.bind('<B1-Motion>',move)
    canvas.bind('<ButtonRelease-1>',release)
    w.bind('<Escape>',lambda e:layout(False))
    w.protocol('WM_DELETE_WINDOW',lambda: (setattr(v,'visible',False),w.withdraw()))
    tick()
    w.mainloop()
