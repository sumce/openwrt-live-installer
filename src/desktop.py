"""Full-screen installer wizard; all disk and network operations use the shared backend."""
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import installer as i
import capacity
import target_config
from gui_strings import LANGUAGES, tr

BG="#f5f7fa"; WHITE="#ffffff"; INK="#172333"; MUTED="#56687a"
BORDER="#d6dfe7"; NAV="#192b3c"; NAV_ACTIVE="#30495e"; ACCENT="#087c75"; DANGER="#b42318"
PHASES={"Downloading/copying":"download_phase","Decompressing":"decompress_phase",
        "Writing":"write_phase","Verifying":"verify_phase","Expanding":"expand_phase","Checking":"check_phase"}

class Desktop:
    def __init__(self, root, language="zh", scan=True):
        self.root=root
        self.language=language
        root.title(i.TITLE)
        root.configure(bg=BG)
        # X.Org is started directly, without a window manager. Use actual framebuffer size.
        root.overrideredirect(True)
        root.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
        self.width=root.winfo_screenwidth()
        self.events=queue.Queue()
        self.active=False
        self.cancellable=False
        self.cancel_event=threading.Event()
        self.page="network"; self.source_mode="online"
        self.prepared=None; self.completed=False; self.installed_lan=None
        self.versions=[]; self.images=[]; self.disks=[]; self.partitions=[]; self.speed_results={}
        self.ifaces=[]; self.net_result=""
        self.last_status="ready"; self.last_detail=""
        self.controls=[]; self.manual_controls=[]
        self.vars={k:tk.StringVar(root,value=v) for k,v in {
            "iface":"","method":"dhcp","address":"","prefix":"24","gateway":"",
            "dns":"1.1.1.1, 8.8.8.8","version":"","image":"","mirror":"Official",
            "partition":"","path":"","sha":"","disk":"","capacity":"","capacity_mode":"default",
            "target_mode":"default","target_lan":"192.168.1.1","target_mask":"24",
            "target_dhcp":"on","target_gateway":"","target_dns":""}.items()}
        self.status=tk.StringVar(root)
        self.style=ttk.Style(root)
        self.style.theme_use("clam")
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.bind("<Alt-F4>",lambda _:self.close())
        root.bind("<F11>",lambda _:self.fit_screen())
        root.bind("<Configure>",self.on_screen_configure,add="+")
        self.render()
        if scan:
            self.scan_network()
        root.after(80,self.poll)

    def t(self,key): return tr(self.language,key)
    def v(self,key): return self.vars[key]
    def fit_screen(self):
        self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
    def on_screen_configure(self,event):
        if event.widget==self.root:
            # Adapt to resolution changes without replacing application's input state.
            sw,sh=self.root.winfo_screenwidth(),self.root.winfo_screenheight()
            if (event.width,event.height)!=(sw,sh):
                self.fit_screen()
    def status_text(self,key,detail=""):
        self.last_status,self.last_detail=key,detail
        self.status.set(self.t(key)+(f" · {detail}" if detail else ""))
    def safe(self,fn):
        try: fn()
        except Exception as e: self.error(e)
    def error(self,e):
        self.status_text("error",str(e))
        messagebox.showerror(self.t("error"),str(e),parent=self.root)
    def info(self,key):
        messagebox.showinfo(i.TITLE,self.t(key),parent=self.root)
    def warning(self,key):
        messagebox.showwarning(i.TITLE,self.t(key),parent=self.root)
    def yes(self,key):
        return messagebox.askyesno(i.TITLE,self.t(key),parent=self.root)

    def configure_style(self):
        family={"zh":"Noto Sans CJK SC","en":"DejaVu Sans","ja":"Noto Sans CJK JP","ko":"Noto Sans CJK KR"}[self.language]
        size=10 if self.width<900 else 11
        s=self.style
        s.configure(".",font=(family,size),foreground=INK,background=WHITE)
        s.configure("TFrame",background=WHITE)
        s.configure("TLabel",background=WHITE,foreground=INK)
        s.configure("Muted.TLabel",foreground=MUTED)
        s.configure("Title.TLabel",font=(family,21 if self.width>=900 else 17,"bold"),foreground=INK)
        s.configure("Section.TLabel",font=(family,size+2,"bold"),foreground=INK)
        s.configure("Alert.TLabel",foreground=DANGER)
        s.configure("TButton",padding=(12,7),borderwidth=1,relief="flat",
                    background=WHITE,foreground=INK,bordercolor=BORDER,lightcolor=WHITE,darkcolor=WHITE)
        s.map("TButton",background=[("disabled",BG),("active","#e9eff4")],foreground=[("disabled","#9aa8b4")])
        s.configure("Primary.TButton",background=ACCENT,foreground=WHITE,bordercolor=ACCENT)
        s.map("Primary.TButton",background=[("disabled","#d8e5e3"),("active","#066a64")],foreground=[("disabled","#809a98"),("!disabled",WHITE)])
        s.configure("Danger.TButton",background=DANGER,foreground=WHITE,bordercolor=DANGER)
        s.map("Danger.TButton",background=[("disabled","#f0dddd"),("active","#911c14")],foreground=[("disabled","#ad8884"),("!disabled",WHITE)])
        s.configure("TEntry",padding=7,fieldbackground=WHITE,bordercolor=BORDER,lightcolor=WHITE,darkcolor=WHITE)
        s.configure("TCombobox",padding=6,fieldbackground=WHITE,bordercolor=BORDER)
        s.map("TCombobox",fieldbackground=[("readonly",WHITE),("disabled",BG)])
        s.configure("TRadiobutton",background=WHITE,foreground=INK,padding=(0,5))
        s.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor="#e3e9ed",bordercolor="#e3e9ed",lightcolor=ACCENT,darkcolor=ACCENT)
        self.font=(family,size)

    def register(self,widget,state="normal",manual=False):
        self.controls.append((widget,state))
        if manual: self.manual_controls.append(widget)
        return widget
    def button(self,parent,key,command,primary=False,danger=False):
        b=ttk.Button(parent,text=self.t(key),command=lambda:self.safe(command),
                     style="Danger.TButton" if danger else ("Primary.TButton" if primary else "TButton"))
        return self.register(b)
    def entry(self,parent,key,manual=False):
        return self.register(ttk.Entry(parent,textvariable=self.v(key)),manual=manual)
    def combo(self,parent,key,values=()):
        return self.register(ttk.Combobox(parent,textvariable=self.v(key),values=values,state="readonly",width=18),"readonly")
    def label(self,parent,key,r,column=0,span=2,style="Muted.TLabel"):
        w=ttk.Label(parent,text=self.t(key),style=style,justify="left",wraplength=self.wrap)
        w.grid(row=r,column=column,columnspan=span,sticky="ew",pady=(4,10))
        return w
    def field(self,parent,key,widget,row):
        ttk.Label(parent,text=self.t(key),wraplength=160,justify="left").grid(row=row,column=0,sticky="w",padx=(0,16),pady=6)
        widget.grid(row=row,column=1,sticky="ew",pady=6)
    def buttons(self,parent,row,items,span=2):
        frame=ttk.Frame(parent)
        frame.grid(row=row,column=0,columnspan=span,sticky="w",pady=(10,12))
        for key,fn,primary in items: self.button(frame,key,fn,primary).pack(side="left",padx=(0,7))
        return frame
    def set_page(self,page):
        if self.active: return
        if self.completed and page!="finish": return
        self.page=page; self.render()
        if page=="disk": self.scan_disks()
    def set_language(self,value):
        if self.active: return
        self.language=next(k for k,v in LANGUAGES.items() if v==value)
        self.render()
    def render(self):
        for child in self.root.winfo_children(): child.destroy()
        self.controls=[]; self.manual_controls=[]; self.capacity_entry=None; self.settings_controls=[]
        self.configure_style()
        self.width=self.root.winfo_screenwidth()
        narrow=self.width<900
        self.wrap=max(235,self.width-(165 if narrow else 218)-80)
        # Application top bar
        header=ttk.Frame(self.root,padding=(16,11,16,11)); header.pack(fill="x")
        ttk.Label(header,text=i.TITLE,style="Title.TLabel").pack(side="left")
        self.langvar=tk.StringVar(self.root,value=LANGUAGES[self.language])
        lang=ttk.Combobox(header,textvariable=self.langvar,values=list(LANGUAGES.values()),state="readonly",width=11)
        lang.pack(side="right")
        lang.bind("<<ComboboxSelected>>",lambda _:self.set_language(self.langvar.get()))
        self.register(lang,"readonly")
        if not narrow:
            ttk.Label(header,text=f"x86-64  ·  {i.boot_mode()}",style="Muted.TLabel").pack(side="right",padx=14)
        ttk.Separator(self.root).pack(fill="x")
        # Footer: task status and explicit controls stay visible while the page scrolls.
        footer=ttk.Frame(self.root,padding=(12,9)); footer.pack(side="bottom",fill="x")
        self.bar=ttk.Progressbar(footer,mode="determinate",length=120 if not narrow else 75)
        self.bar.pack(side="left",padx=(0,9))
        ttk.Label(footer,textvariable=self.status,wraplength=max(150,self.width-445),justify="left").pack(side="left",fill="x",expand=True)
        self.button(footer,"reboot",self.reboot).pack(side="right")
        self.button(footer,"terminal",self.close).pack(side="right",padx=5)
        self.cancel_button=ttk.Button(footer,text=self.t("cancel"),command=self.cancel_event.set)
        self.cancel_button.pack(side="right",padx=5)
        self.cancel_button.configure(state="disabled")
        ttk.Separator(self.root).pack(side="bottom",fill="x")
        # Sidebar wizard navigation
        body=tk.Frame(self.root,bg=BG); body.pack(fill="both",expand=True)
        side=tk.Frame(body,bg=NAV,width=145 if narrow else 205)
        side.pack(side="left",fill="y"); side.pack_propagate(False)
        for step,key in enumerate(("network","source","settings","disk","finish"),1):
            selected=self.page==key
            b=tk.Button(side,text=f"{step}  {self.t(key)}",anchor="w",font=self.font,
                        bg=NAV_ACTIVE if selected else NAV,fg=WHITE if selected else "#c9d5df",
                        activebackground=NAV_ACTIVE,activeforeground=WHITE,
                        relief="flat",bd=0,padx=14,pady=15,highlightthickness=0,
                        command=lambda k=key:self.set_page(k))
            b.pack(fill="x",padx=(5,5),pady=(3,0))
            if (key=="finish" and not self.completed) or (self.completed and key!="finish"):
                b.configure(state="disabled",disabledforeground="#90a2b1")
            else: self.register(b)
        if narrow:
            ttk.Label(side,text=f"x86-64 · {i.boot_mode()}",background=NAV,foreground="#c9d5df").pack(side="bottom",pady=12)
        # Scrollable page, including small ESXi/physical screen modes.
        canvas=tk.Canvas(body,background=WHITE,highlightthickness=0)
        scrollbar=ttk.Scrollbar(body,orient="vertical",command=canvas.yview)
        scrollbar.pack(side="right",fill="y"); canvas.pack(side="left",fill="both",expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        content=ttk.Frame(canvas,padding=(22 if narrow else 32,20,22 if narrow else 32,18))
        content.columnconfigure(1,weight=1)
        window=canvas.create_window(0,0,anchor="nw",window=content)
        content.bind("<Configure>",lambda _:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=e.width))
        def scroll(e):
            canvas.yview_scroll(-1 if e.num==4 or getattr(e,"delta",0)>0 else 1,"units")
        canvas.bind("<Button-4>",scroll); canvas.bind("<Button-5>",scroll); canvas.bind("<MouseWheel>",scroll)
        ttk.Label(content,text=self.t(self.page),style="Title.TLabel").grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,9))
        getattr(self,"page_"+self.page)(content)
        self.status_text(self.last_status,self.last_detail)
        self.sync_controls()

    def sync_controls(self):
        for w,state in self.controls:
            w.configure(state="disabled" if self.active else state)
        if not self.active and self.v("method").get()!="manual":
            for w in self.manual_controls: w.configure(state="disabled")
        if self.capacity_entry is not None:
            self.capacity_entry.configure(state="normal" if not self.active and self.v("capacity_mode").get()=="custom" else "disabled")
        for w,state in self.settings_controls:
            w.configure(state=state if not self.active and target_config.supported(self.prepared) and self.v("target_mode").get()=="custom" else "disabled")
        self.cancel_button.configure(state="normal" if self.active and self.cancellable else "disabled")

    def task(self,fn,done=None,cancellable=False):
        if self.active: return
        self.active=True; self.cancellable=cancellable; self.cancel_event.clear()
        self.status_text("working"); self.sync_controls()
        self.bar.configure(mode="indeterminate"); self.bar.start(15)
        def worker():
            try:
                value=fn()
                self.events.put(("done",value,done))
            except i.Cancelled: self.events.put(("cancelled",None,None))
            except Exception as e: self.events.put(("error",e,None))
        threading.Thread(target=worker,daemon=True).start()

    def progress(self,message):
        if self.cancellable and self.cancel_event.is_set(): raise i.Cancelled()
        self.events.put(("progress",message,None))

    def show_progress(self,msg):
        phase=getattr(msg,"phase",None)
        total=getattr(msg,"total",None)
        done=getattr(msg,"done",0)
        speed=getattr(msg,"speed",None)
        if phase in PHASES:
            detail=self.t(PHASES[phase])
            if total:
                self.bar.stop(); self.bar.configure(mode="determinate",maximum=100,value=min(done/total*100,100))
                detail+=f" · {done/1024**2:.1f}/{total/1024**2:.1f} MiB ({done/total*100:.0f}%)"
            else:
                if str(self.bar.cget("mode"))!="indeterminate":
                    self.bar.configure(mode="indeterminate"); self.bar.start(15)
                if done: detail+=f" · {done/1024**2:.1f} MiB"
            if speed: detail+=f" · {speed/1024**2:.2f} MiB/s"
            self.status.set(detail)
        else:
            self.status.set(str(msg))

    def poll(self):
        try:
            while True:
                kind,value,callback=self.events.get_nowait()
                if kind=="progress": self.show_progress(value); continue
                self.active=False; self.cancellable=False
                self.bar.stop(); self.bar.configure(mode="determinate",value=0)
                self.sync_controls()
                if kind=="error": self.error(value)
                elif kind=="cancelled": self.status_text("cancelled")
                else:
                    self.status_text("success")
                    if callback: self.safe(lambda:callback(value))
        except queue.Empty: pass
        self.root.after(80,self.poll)

    def page_network(self,p):
        self.label(p,"net_intro",1)
        self.ifbox=self.combo(p,"iface",self.ifaces); self.field(p,"interface",self.ifbox,2)
        row=ttk.Frame(p)
        for text,value in (("DHCP","dhcp"),(self.t("manual"),"manual")):
            self.register(ttk.Radiobutton(row,text=text,value=value,variable=self.v("method"),command=self.sync_controls)).pack(side="left",padx=(0,14))
        self.field(p,"method",row,3)
        for n,k,key in ((4,"address","address"),(5,"prefix","mask"),(7,"gateway","gateway"),(8,"dns","dns")):
            self.field(p,key,self.entry(p,k,True),n)
        self.label(p,"mask_hint",6)
        self.buttons(p,9,[("scan",self.scan_network,False),("apply",self.connect,True),("test",self.test_network,False)])
        ttk.Label(p,text=self.t("status"),style="Section.TLabel").grid(row=10,column=0,columnspan=2,sticky="w")
        self.net_label=ttk.Label(p,text=self.net_result or "—",wraplength=self.wrap,justify="left",style="Muted.TLabel")
        self.net_label.grid(row=11,column=0,columnspan=2,sticky="ew",pady=(5,12))
        self.buttons(p,12,[("next",lambda:self.set_page("source"),True)])

    def scan_network(self):
        def scan(): return i.interfaces(),i.network_status()
        def done(result):
            self.ifaces,self.net_result=result
            if self.v("iface").get() not in self.ifaces: self.v("iface").set(self.ifaces[0] if self.ifaces else "")
            self.render()
        self.task(scan,done)
    def connect(self):
        iface,method,address,gateway,dns,prefix=[self.v(k).get() for k in ("iface","method","address","gateway","dns","prefix")]
        if method=="manual":
            addr=i.parse_ipv4(address,prefix)
            self.v("address").set(str(addr.ip)); self.v("prefix").set(str(addr.network.prefixlen))
            address,prefix=str(addr.ip),str(addr.network.prefixlen)
        def done(result):
            self.net_result=result; self.render()
        self.task(lambda:i.configure_network(iface,method,address,gateway,dns,prefix),done)
    def test_network(self):
        def done(result):
            self.net_result=self.t("reachable")+"\n"+result; self.render()
        self.task(i.test_connection,done)

    def invalidate_prepared(self):
        if self.prepared:
            i.cleanup(self.prepared); self.prepared=None
            self.v("capacity").set("")
            self.v("capacity_mode").set("default")
            self.v("disk").set("")
            self.v("target_mode").set("default")
    def change_source_mode(self,mode):
        if self.source_mode!=mode: self.invalidate_prepared(); self.source_mode=mode
        self.render()
    def image_selection(self):
        idx=self.imgbox.current()
        if idx<0 or idx>=len(self.images): raise ValueError(self.t("select_image"))
        item=self.images[idx]
        if item["version"]!=self.v("version").get(): raise ValueError(self.t("select_image"))
        return item
    def page_source(self,p):
        self.label(p,"source_intro",1)
        f=ttk.Frame(p); f.grid(row=2,column=0,columnspan=2,sticky="w",pady=(0,8))
        for mode in ("online","offline"):
            self.button(f,mode,lambda m=mode:self.change_source_mode(m),primary=self.source_mode==mode).pack(side="left",padx=(0,7))
        if self.source_mode=="online":
            self.verbox=self.combo(p,"version",self.versions); self.field(p,"version",self.verbox,3)
            self.verbox.bind("<<ComboboxSelected>>",lambda _:self.safe(self.change_version))
            self.buttons(p,4,[("load_versions",self.load_versions,False),("refresh",self.change_version,False)])
            self.imgbox=self.combo(p,"image",[i.fmt_image(x) for x in self.images]); self.field(p,"image",self.imgbox,5)
            self.imgbox.bind("<<ComboboxSelected>>",lambda _:self.invalidate_prepared())
            self.label(p,"fs_note",6)
            self.field(p,"mirror",self.combo(p,"mirror",list(i.SOURCES)),7)
            f=self.buttons(p,8,[("speedtest",self.test_sources,False)])
            if self.speed_results:
                result="   ·   ".join(f"{name}: {speed:.0f}" if speed is not None else f"{name}: {self.t('unavailable')}" for name,speed in self.speed_results.items())
                ttk.Label(p,text=result,wraplength=self.wrap,style="Muted.TLabel").grid(row=9,column=0,columnspan=2,sticky="ew",pady=5)
            self.label(p,"sample",10); self.label(p,"verify_note",11)
            self.buttons(p,12,[("back",lambda:self.set_page("network"),False),("download",self.prepare_online,True)])
        else:
            self.partition_box=self.combo(p,"partition",[x["path"]+" ("+str(x.get("fstype"))+")" for x in self.partitions])
            self.field(p,"partition",self.partition_box,3)
            self.buttons(p,4,[("scan",self.scan_partitions,False),("mount",self.mount_partition,False)])
            f=ttk.Frame(p); self.entry(f,"path").pack(side="left",fill="x",expand=True); self.button(f,"browse",self.browse).pack(side="left",padx=(5,0))
            self.field(p,"file",f,5); self.field(p,"sha",self.entry(p,"sha"),6)
            self.label(p,"local_warn",7)
            self.buttons(p,8,[("back",lambda:self.set_page("network"),False),("prepare",self.prepare_local,True)])
    def load_versions(self):
        def done(values):
            self.versions=values
            self.v("version").set(next((x for x in values if x!="snapshot" and "-rc" not in x),values[0] if values else ""))
            self.change_version()
        self.task(i.versions,done)
    def change_version(self):
        self.invalidate_prepared()
        version=self.v("version").get()
        self.images=[]; self.speed_results={}; self.v("image").set("")
        self.render()
        if not version: return
        def done(items):
            self.images=items
            self.v("image").set(i.fmt_image(items[0]) if items else "")
            self.render()
        self.task(lambda:i.images(version),done)
    def test_sources(self):
        item=self.image_selection()
        def done(results):
            self.speed_results=results
            good=[(x,v) for x,v in results.items() if v is not None]
            if good: self.v("mirror").set(max(good,key=lambda x:x[1])[0])
            self.render()
        self.task(lambda:i.probe_sources(item),done)
    def prepared_done(self,prepared):
        self.invalidate_prepared(); self.prepared=prepared
        self.status_text("prepared"); self.set_page("settings" if target_config.supported(prepared) else "disk")
    def prepare_online(self):
        item=self.image_selection()
        if item["boot"]!=i.boot_mode() and not self.yes("boot_mismatch"): return
        if item["version"]=="snapshot" and not self.yes("snapshot_warn"): return
        source=self.v("mirror").get()
        self.invalidate_prepared()
        self.task(lambda:i.prepare_image(item=item,source=source,progress=self.progress),self.prepared_done,True)
    def scan_partitions(self):
        def done(parts):
            self.partitions=parts; self.v("partition").set(parts[0]["path"]+" ("+str(parts[0].get("fstype"))+")" if parts else "")
            self.render()
        self.task(i.local_partitions,done)
    def mount_partition(self):
        idx=self.partition_box.current()
        if idx<0: return
        path=self.partitions[idx]["path"]
        self.task(lambda:i.mount_local(path),lambda p:self.v("path").set(p+"/"))
    def browse(self):
        path=Path(self.v("path").get() or "/mnt")
        if not path.is_dir(): path=path.parent
        choice=filedialog.askopenfilename(parent=self.root,initialdir=str(path),filetypes=[("IMG","*.img *.img.gz"),("*","*")])
        if choice: self.v("path").set(choice)
    def prepare_local(self):
        path=self.v("path").get().strip(); checksum=self.v("sha").get().strip()
        if not checksum and not self.yes("trust"): return
        self.invalidate_prepared()
        self.task(lambda:i.prepare_image(local=path,expected=checksum,progress=self.progress),self.prepared_done,True)

    def target_settings(self):
        if not target_config.supported(self.prepared) or self.v("target_mode").get()!="custom":
            return None
        return target_config.validate(*(self.v(k).get() for k in
            ("target_lan","target_mask","target_dhcp","target_gateway","target_dns")))
    def settings_next(self):
        self.target_settings()
        self.set_page("disk")
    def page_settings(self,p):
        self.label(p,"settings_intro",1)
        if not target_config.supported(self.prepared):
            self.label(p,"settings_unavailable",2)
            self.buttons(p,3,[("back",lambda:self.set_page("source"),False),("next",self.settings_next,True)])
            return
        modes=ttk.Frame(p)
        for key,mode in (("settings_default","default"),("settings_custom","custom")):
            self.register(ttk.Radiobutton(modes,text=self.t(key),variable=self.v("target_mode"),value=mode,command=self.sync_controls)).pack(anchor="w")
        modes.grid(row=2,column=0,columnspan=2,sticky="w",pady=4)
        for row,label,key in ((3,"lan_address","target_lan"),(4,"mask","target_mask"),(6,"lan_gateway","target_gateway"),(7,"dns","target_dns")):
            w=self.entry(p,key)
            self.settings_controls.append((w,"normal")); self.field(p,label,w,row)
        dhcp=ttk.Frame(p)
        for key,mode in (("dhcp_on","on"),("dhcp_off","off")):
            w=self.register(ttk.Radiobutton(dhcp,text=self.t(key),variable=self.v("target_dhcp"),value=mode))
            w.pack(anchor="w"); self.settings_controls.append((w,"normal"))
        self.field(p,"lan_dhcp",dhcp,5)
        self.label(p,"settings_hint",8)
        self.buttons(p,9,[("back",lambda:self.set_page("source"),False),("next",self.settings_next,True)])

    def page_disk(self,p):
        self.label(p,"target_intro",1)
        if self.prepared:
            text=self.prepared["name"]+"\n"+f"{self.prepared['size']/1024**2:.1f} MiB · "+self.t("verified" if self.prepared["verified"] else "unverified")
            ttk.Label(p,text=text,wraplength=self.wrap,justify="left").grid(row=2,column=0,columnspan=2,sticky="ew",pady=(0,10))
        else: self.label(p,"no_image",2)
        self.available=[d for d in self.disks if not d["reason"]]
        self.diskbox=self.combo(p,"disk",[i.describe(d) for d in self.available])
        self.field(p,"target",self.diskbox,3)
        self.buttons(p,4,[("scan",self.scan_disks,False)])
        ttk.Label(p,text=self.t("disk_scan"),style="Section.TLabel").grid(row=5,column=0,columnspan=2,sticky="w")
        text="\n".join(i.describe(d)+" · "+(self.t("protected")+": "+d["reason"] if d["reason"] else self.t("eligible")) for d in self.disks) or self.t("no_disks")
        ttk.Label(p,text=text,style="Muted.TLabel",wraplength=self.wrap,justify="left").grid(row=6,column=0,columnspan=2,sticky="ew",pady=8)
        if self.prepared and self.prepared.get("official") and self.prepared.get("filesystem")=="Ext4":
            options=ttk.Frame(p)
            for key,mode in (("original","default"),("custom_size","custom"),("fill_disk","all")):
                self.register(ttk.Radiobutton(options,text=self.t(key),variable=self.v("capacity_mode"),value=mode,command=self.sync_controls)).pack(anchor="w")
            self.field(p,"capacity",options,7)
            self.capacity_entry=self.entry(p,"capacity")
            self.field(p,"custom_gib",self.capacity_entry,8)
            self.label(p,"capacity_hint",9)
        elif self.prepared: self.label(p,"capacity_local",8)
        ttk.Separator(p).grid(row=10,column=0,columnspan=2,sticky="ew",pady=8)
        self.label(p,"erase_warn",11,style="Alert.TLabel")
        f=ttk.Frame(p); f.grid(row=12,column=0,columnspan=2,sticky="w",pady=8)
        self.button(f,"back",lambda:self.set_page("settings" if target_config.supported(self.prepared) else "source")).pack(side="left",padx=(0,7))
        b=self.button(f,"install",self.flash,danger=True); b.pack(side="left")
        if not self.prepared or not self.available:
            self.controls[-1]=(b,"disabled"); b.configure(state="disabled")
    def scan_disks(self):
        def done(disks):
            old=self.v("disk").get()
            self.disks=disks
            if old not in [i.describe(d) for d in disks if not d["reason"]]: self.v("disk").set("")
            self.render()
        self.task(i.disk_list,done)
    def flash(self):
        if not self.prepared: return self.warning("no_image")
        idx=self.diskbox.current()
        if idx<0: return self.warning("select_disk")
        d=self.available[idx]
        prepared=self.prepared
        mode=self.v("capacity_mode").get()
        root_gib=None
        config=self.target_settings()
        extra=("\n"+self.t("lan_address")+": "+config["address"]+"/"+str(config["prefix"])) if config else ""
        if prepared.get("official") and prepared.get("filesystem")=="Ext4" and mode!="default":
            root_gib="all" if mode=="all" else self.v("capacity").get().strip()
            if not root_gib: raise ValueError(self.t("custom_gib"))
            _,_,_,sectors,_=capacity.root_geometry(prepared,int(d["size"]),root_gib)
            extra+=f"\n{self.t('capacity')}: {sectors*512/1024**3:.2f} GiB"
        if int(d["size"])<prepared["size"]: return self.warning("disk_small")
        token=f"ERASE {d['path']}"
        typed=simpledialog.askstring(self.t("confirm"),i.describe(d)+extra+"\n\n"+self.t("erase_warn")+"\n\n"+self.t("type_token")+"\n"+token,parent=self.root)
        if typed!=token: return
        def done(_):
            self.installed_lan=config["address"] if config else None
            self.completed=True; self.page="finish"; self.status_text("complete")
            self.render()
        self.task(lambda:i.install_with_capacity(prepared,d,typed,self.progress,root_gib,config),done)
    def page_finish(self,p):
        self.label(p,"complete",1,style="Section.TLabel")
        self.label(p,"remove",2)
        if self.installed_lan:
            self.label(p,"settings_access",3)
            ttk.Label(p,text="http://"+self.installed_lan,style="Section.TLabel").grid(row=4,column=0,columnspan=2,sticky="w")
        self.buttons(p,5,[("reboot",self.reboot,True)])
    def close(self):
        if self.active: return self.warning("busy")
        i.cleanup(self.prepared)
        self.root.destroy()
    def reboot(self):
        if self.active: return self.warning("busy")
        if self.yes("reboot_confirm"): i.run(["reboot","-f"])

def launch():
    root=tk.Tk()
    Desktop(root)
    root.mainloop()
