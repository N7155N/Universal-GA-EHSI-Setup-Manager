"""Tkinter desktop dashboard. All scans run off the GUI thread."""
import csv, json, queue, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import VERSION, BASELINE
from .inventory import scan

BG="#0d1922"; PANEL="#142631"; EDGE="#29434e"; FG="#e6eff2"; MUTED="#a0b8c2"; CYAN="#79d7e6"; AMBER="#f4c871"; GREEN="#7cdbaf"
COLORS={"DETECTED":GREEN,"PRESENT":GREEN,"SCHEMA OK":GREEN,"REVIEW":AMBER,"MISSING":AMBER,"UNVERIFIED":AMBER,"EXCLUDED":MUTED,"UNAVAILABLE":MUTED,"NOT TESTED":MUTED}

class App:
    def __init__(self,root):
        self.root=root; self.results=None; self.manual_roots=[];self.manual_ehsi=[];self.overrides={};self.queue=queue.Queue()
        root.title(f"Universal GA EHSI Setup & Data Manager v{VERSION}")
        root.configure(bg=BG);root.geometry("1120x740");root.minsize(780,580)
        s=ttk.Style(root);s.theme_use("clam")
        s.configure(".",font=("Segoe UI",10),background=BG,foreground=FG,fieldbackground=PANEL,bordercolor=EDGE)
        s.configure("TFrame",background=BG);s.configure("Panel.TFrame",background=PANEL)
        s.configure("TLabel",background=BG,foreground=FG)
        s.configure("Title.TLabel",font=("Segoe UI",19,"bold"),foreground=FG)
        s.configure("Sub.TLabel",foreground=MUTED)
        s.configure("Accent.TLabel",foreground=CYAN,font=("Segoe UI",11,"bold"))
        s.configure("TButton",padding=(10,6),background=PANEL,foreground=FG,borderwidth=1)
        s.map("TButton",background=[("active",EDGE),("disabled",BG)],foreground=[("disabled",MUTED)])
        s.configure("Primary.TButton",background=CYAN,foreground=BG)
        s.map("Primary.TButton",background=[("active",GREEN),("disabled",EDGE)])
        s.configure("TRadiobutton",background=BG,foreground=FG,indicatorcolor=EDGE)
        s.map("TRadiobutton",indicatorcolor=[("selected",CYAN)],background=[("active",BG)])
        s.configure("TNotebook",background=BG,borderwidth=0)
        s.configure("TNotebook.Tab",background=PANEL,foreground=MUTED,padding=(15,9))
        s.map("TNotebook.Tab",background=[("selected",EDGE)],foreground=[("selected",CYAN)])
        s.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=30,borderwidth=0)
        s.configure("Treeview.Heading",background=EDGE,foreground=FG,padding=(6,7),font=("Segoe UI",10,"bold"))
        s.map("Treeview",background=[("selected","#28546a")],foreground=[("selected",FG)])
        shell=ttk.Frame(root,padding=18);shell.pack(fill="both",expand=True)
        header=ttk.Frame(shell);header.pack(fill="x")
        ttk.Label(header,text="UNIVERSAL GA EHSI",style="Title.TLabel").pack(side="left")
        ttk.Label(header,text=f"v{VERSION}  /  FOUNDATION",style="Accent.TLabel").pack(side="right")
        ttk.Label(shell,text="Setup & Data Manager  •  Instrument baseline v"+BASELINE,style="Sub.TLabel").pack(anchor="w",pady=(0,15))
        bar=ttk.Frame(shell);bar.pack(fill="x")
        ttk.Label(bar,text="Inventory scope",style="Accent.TLabel").pack(side="left",padx=(0,10))
        self.mode=tk.StringVar(value="native");self.radio=[]
        for value,title in [("native","Native"),("hybrid","Hybrid")]:
            w=ttk.Radiobutton(bar,text=title,value=value,variable=self.mode,command=self.mode_changed);w.pack(side="left",padx=(0,12));self.radio.append(w)
        self.scan_btn=ttk.Button(bar,text="Scan system",style="Primary.TButton",command=self.start);self.scan_btn.pack(side="right")
        self.root_btn=ttk.Button(bar,text="Add X-Plane location",command=lambda:self.add_folder("xplane"));self.root_btn.pack(side="right",padx=(0,8))
        self.mode_hint=ttk.Label(shell,style="Sub.TLabel",text="Native preview • external databases and weather services are not inspected.");self.mode_hint.pack(anchor="w",pady=(6,12))
        self.cards=ttk.Frame(shell);self.cards.pack(fill="x",pady=(0,12))
        self.counters={}
        for label in ["SIMULATORS","COMPONENTS","REFERENCE PROVIDERS","NEEDS ATTENTION"]:
            box=tk.Frame(self.cards,bg=PANEL,highlightbackground=EDGE,highlightthickness=1,padx=12,pady=8)
            box.pack(side="left",fill="x",expand=True,padx=(0,5))
            tk.Label(box,text=label,bg=PANEL,fg=MUTED,font=("Segoe UI",9)).pack(anchor="w")
            val=tk.Label(box,text="—",bg=PANEL,fg=CYAN,font=("Segoe UI",23,"bold"));val.pack(anchor="w");self.counters[label]=val
        self.tabs=ttk.Notebook(shell);self.tabs.pack(fill="both",expand=True)
        self.trees={}
        for name in ["X-Plane","Components","Reference database","Online / runtime"]:
            frame=ttk.Frame(self.tabs,padding=8);self.tabs.add(frame,text=name)
            actions=ttk.Frame(frame);actions.pack(fill="x",pady=(0,6))
            if name=="Components":self.ehsi_btn=ttk.Button(actions,text="Add EHSI folder",command=lambda:self.add_folder("ehsi"));self.ehsi_btn.pack(side="left")
            elif name=="Reference database":
                self.db_kind=tk.StringVar(value="openaip")
                self.db_combo=ttk.Combobox(actions,textvariable=self.db_kind,values=("openaip","geodata","gpkg","terrain"),state="readonly",width=14);self.db_combo.pack(side="left")
                self.db_btn=ttk.Button(actions,text="Select database",command=self.add_db);self.db_btn.pack(side="left",padx=6)
                self.clear_btn=ttk.Button(actions,text="Clear overrides",command=self.clear_db);self.clear_btn.pack(side="left")
            table=ttk.Frame(frame);table.pack(fill="both",expand=True)
            tree=ttk.Treeview(table,columns=("component","status","detail"),show="headings",selectmode="browse")
            tree.heading("component",text="Component / provider");tree.heading("status",text="State");tree.heading("detail",text="Evidence")
            tree.column("component",width=225,minwidth=130);tree.column("status",width=118,minwidth=100,stretch=False);tree.column("detail",width=570,minwidth=300)
            vs=ttk.Scrollbar(table,orient="vertical",command=tree.yview);hs=ttk.Scrollbar(table,orient="horizontal",command=tree.xview)
            tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
            table.columnconfigure(0,weight=1);table.rowconfigure(0,weight=1)
            tree.grid(row=0,column=0,sticky="nsew");vs.grid(row=0,column=1,sticky="ns");hs.grid(row=1,column=0,sticky="ew")
            for status,color in COLORS.items():tree.tag_configure(status,foreground=color)
            tree.bind("<<TreeviewSelect>>",lambda event,t=tree:self.details(t));self.trees[name]=tree
        self.detail=tk.Text(shell,height=5,wrap="word",bg=PANEL,fg=FG,insertbackground=FG,relief="flat",font=("Segoe UI",10),padx=10,pady=7)
        self.detail.pack(fill="x",pady=(8,8));self.set_detail("Select Native or Hybrid and scan. Select a result to see its file path and supporting evidence.")
        footer=ttk.Frame(shell);footer.pack(fill="x")
        self.status=ttk.Label(footer,text="READY • read-only inspection",style="Sub.TLabel");self.status.pack(side="left")
        self.export_btn=ttk.Button(footer,text="Export JSON / CSV",command=self.export,state="disabled");self.export_btn.pack(side="right")
        self.busy=False;self.mode_changed();root.after(100,self.poll)
    def set_detail(self,text):
        self.detail.configure(state="normal");self.detail.delete("1.0","end");self.detail.insert("1.0",text);self.detail.configure(state="disabled")
    def mode_changed(self):
        hybrid=self.mode.get()=="hybrid"
        self.mode_hint.configure(text="Hybrid preview • inspect local reference data; no API calls or configuration changes." if hybrid else "Native preview • external databases and weather services are not inspected.")
        if not getattr(self,"busy",False):
            self.db_btn.configure(state="normal" if hybrid else "disabled")
            self.clear_btn.configure(state="normal" if hybrid else "disabled")
            self.db_combo.configure(state="readonly" if hybrid else "disabled")
        self.invalidate()
    def invalidate(self):
        self.results=None
        for tree in self.trees.values():tree.delete(*tree.get_children())
        for val in self.counters.values():val.configure(text="—")
        self.export_btn.configure(state="disabled")
        self.status.configure(text="READY • scan to refresh selected scope")
    def add_folder(self,kind):
        p=filedialog.askdirectory(title="Select X-Plane root" if kind=="xplane" else "Select extracted EHSI folder")
        if p:
            (self.manual_roots if kind=="xplane" else self.manual_ehsi).append(p)
            self.invalidate();self.start()
    def add_db(self):
        if self.mode.get()!="hybrid":return
        p=filedialog.askopenfilename(title="Choose "+self.db_kind.get()+" database",filetypes=[("SQLite / GeoPackage","*.sqlite *.sqlite3 *.db *.gpkg"),("All files","*")])
        if p:self.overrides[self.db_kind.get()]=p;self.invalidate();self.start()
    def clear_db(self):self.overrides.clear();self.invalidate();self.start()
    def start(self):
        if self.busy:return
        self.invalidate();self.busy=True
        for w in [self.scan_btn,self.root_btn,self.ehsi_btn,self.db_btn,self.clear_btn,self.db_combo,*self.radio]:w.configure(state="disabled")
        self.status.configure(text="SCANNING • local evidence only");self.set_detail("Inspecting known locations. Large databases may take several seconds.")
        args=(self.mode.get(),list(self.manual_roots),list(self.manual_ehsi),dict(self.overrides))
        def worker():
            try:self.queue.put((True,scan(*args)))
            except Exception as e:self.queue.put((False,f"{type(e).__name__}: inspection could not complete"))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:ok,data=self.queue.get_nowait()
        except queue.Empty:pass
        else:
            self.busy=False
            for w in [self.scan_btn,self.root_btn,self.ehsi_btn,*self.radio]:w.configure(state="normal")
            h=self.mode.get()=="hybrid";self.db_btn.configure(state="normal" if h else "disabled");self.clear_btn.configure(state="normal" if h else "disabled");self.db_combo.configure(state="readonly" if h else "disabled")
            if ok:self.show(data)
            else:self.status.configure(text="SCAN FAILED");self.set_detail(data)
        self.root.after(100,self.poll)
    def show(self,data):
        self.results=data
        rows=data["rows"]
        for i,r in enumerate(rows):
            self.trees[r["group"]].insert("","end",iid=str(i),values=(r["name"],r["status"],r["detail"]),tags=(r["status"],))
        counts=[sum(r["name"]=="Simulator installation" and r["status"]=="DETECTED" for r in rows),sum(r["group"]=="Components" and r["status"] in ("PRESENT","DETECTED") for r in rows),len({r["name"].split(" / ")[0] for r in rows if r["group"]=="Reference database" and r["status"]=="SCHEMA OK"}),sum(r["status"] in ("REVIEW","MISSING","UNVERIFIED") for r in rows)]
        for val,n in zip(self.counters.values(),counts):val.configure(text=str(n))
        self.status.configure(text=f"COMPLETE • {len(rows)} evidence rows • {data['preview_mode'].upper()} • local only")
        self.export_btn.configure(state="normal");self.set_detail("Scan complete. Select a row to inspect its path and evidence. Presence is not proof of live simulator compatibility.")
    def details(self,tree):
        if not self.results or not tree.selection():return
        r=self.results["rows"][int(tree.selection()[0])]
        self.set_detail(f"{r['name']}  |  {r['status']}\n{r['path'] or 'No local file'}\n{r['detail']}\n"+(json.dumps(r["evidence"],ensure_ascii=False) if r["evidence"] else ""))
    def export(self):
        if not self.results:return
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON report","*.json"),("CSV report","*.csv")],title="Save inventory (contains local file paths)")
        if not path:return
        if not messagebox.askyesno("Export private inventory","The report contains local paths. Save it privately, and redact paths before sharing. Continue?"):return
        try:
            from .report import write_report
            write_report(Path(path),self.results)
            self.status.configure(text="REPORT SAVED • local file paths included")
        except (OSError,ValueError):messagebox.showerror("Export failed","Could not create a new report. Choose a new filename outside simulator and database folders.")

def launch():
    root=tk.Tk();App(root);root.mainloop()
