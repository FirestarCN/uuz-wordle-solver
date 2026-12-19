from __future__ import annotations
import ctypes, json, sys, threading, queue, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageGrab, ImageOps
from core import Solver, Recognizer, COLORS, LABELS, resource

TITLE = 'Wordle求解器'

class CropDialog(tk.Toplevel):
    def __init__(self,parent,image,done):
        super().__init__(parent); self.title('拖动框选棋盘'); self.transient(parent); self.grab_set()
        self.image=image; self.done=done
        display=image.copy(); display.thumbnail((1000,650))
        self.scale=display.width/image.width; self.photo=ImageTk.PhotoImage(display)
        ttk.Label(self,text='拖动鼠标框选完整棋盘，保留方格边框，然后点击“使用选区”。').pack(padx=16,pady=10)
        self.canvas=tk.Canvas(self,width=display.width,height=display.height,highlightthickness=0,cursor='crosshair')
        self.canvas.pack(padx=16); self.canvas.create_image(0,0,image=self.photo,anchor='nw')
        self.start=None; self.rect=None; self.bounds=None
        self.canvas.bind('<ButtonPress-1>',self.press); self.canvas.bind('<B1-Motion>',self.drag)
        bar=ttk.Frame(self);bar.pack(pady=12)
        ttk.Button(bar,text='使用选区',command=self.apply).pack(side='left',padx=6)
        ttk.Button(bar,text='取消',command=self.destroy).pack(side='left',padx=6)
    def press(self,e):
        self.start=(e.x,e.y)
        if self.rect: self.canvas.delete(self.rect)
        self.rect=self.canvas.create_rectangle(e.x,e.y,e.x,e.y,outline='#e85b25',width=3)
    def drag(self,e):
        if self.start:
            x,y=self.start; self.bounds=(min(x,e.x),min(y,e.y),max(x,e.x),max(y,e.y)); self.canvas.coords(self.rect,*self.bounds)
    def apply(self):
        if not self.bounds or self.bounds[2]-self.bounds[0]<30 or self.bounds[3]-self.bounds[1]<30:
            messagebox.showinfo('选择区域','请先拖动鼠标选择棋盘。',parent=self);return
        box=tuple(round(v/self.scale) for v in self.bounds)
        cropped=self.image.crop(box); self.destroy(); self.done(cropped,'裁剪选区')

class GuessRow:
    def __init__(self,app,number,word='',marks=None,conf=None):
        self.app=app; self.marks=list(marks or [0]*app.n);self.conf=conf or [1]*app.n
        self.frame=ttk.Frame(app.rows_inner); self.frame.pack(fill='x',pady=4)
        self.label=ttk.Label(self.frame,text=f'{number:02}',width=3,foreground='#717b8e');self.label.pack(side='left')
        self.var=tk.StringVar(value=word)
        self.entry=ttk.Entry(self.frame,textvariable=self.var,width=13,font=('Consolas',12))
        self.entry.pack(side='left',padx=(0,10));self.entry.bind('<KeyRelease>',self.changed)
        self.buttons=[]
        for j in range(app.n):
            b=tk.Button(self.frame,width=2,height=1,font=('Consolas',12,'bold'),relief='flat',borderwidth=0,cursor='hand2',command=lambda j=j:self.cycle(j))
            b.pack(side='left',padx=2,ipady=5); b.bind('<Button-3>',lambda e,j=j:self.menu(e,j));self.buttons.append(b)
        ttk.Button(self.frame,text='删除',width=5,command=lambda:app.remove_row(self)).pack(side='left',padx=(8,0))
        self.paint()
    def changed(self,e=None):
        value=''.join(c for c in self.var.get().upper() if 'A'<=c<='Z')[:self.app.n]
        if value!=self.var.get():self.var.set(value)
        self.conf=[1]*self.app.n;self.paint()
    def paint(self):
        word=self.var.get()
        for j,b in enumerate(self.buttons):
            m=self.marks[j]
            b.configure(text=word[j] if j<len(word) else '·',bg=COLORS[m],fg='white' if m>=0 else '#1f2937',highlightthickness=1 if self.conf[j]<.76 else 0,highlightbackground='#e85b25')
    def cycle(self,j):
        self.marks[j]=(self.marks[j]+1)%3; self.paint(); self.app.solve()
    def menu(self,e,j):
        menu=tk.Menu(self.frame,tearoff=0)
        for mark in (0,1,2):menu.add_command(label=LABELS[mark],command=lambda mark=mark:self.setmark(j,mark))
        menu.tk_popup(e.x_root,e.y_root)
    def setmark(self,j,m): self.marks[j]=m;self.paint();self.app.solve()

class App(tk.Tk):
    def __init__(self,initial=None,demo=False):
        super().__init__();self.title(TITLE);self.geometry('1100x790');self.minsize(1010,730)
        self.configure(bg='#f5f6fa');self.protocol('WM_DELETE_WINDOW',self.close)
        try:self.iconbitmap(str(resource('sample.png').parent.parent/'icon.ico'))
        except Exception:pass
        self.solver=Solver();self.recognizer=None;self.events=queue.Queue();self.busy=False;self.n=5;self.rows=[];self.image=None;self.photo=None;self.all_results=[];self.closed=False
        style=ttk.Style(self);style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10));style.configure('TFrame',background='#f5f6fa');style.configure('TLabel',background='#f5f6fa',foreground='#253047')
        style.configure('TButton',padding=(9,7));style.configure('Title.TLabel',font=('Microsoft YaHei UI',23,'bold'))
        style.configure('Sub.TLabel',foreground='#717b8e');style.configure('Treeview',rowheight=29,font=('Consolas',12))
        outer=ttk.Frame(self,padding=22);outer.pack(fill='both',expand=True)
        ttk.Label(outer,text=TITLE,style='Title.TLabel').pack(anchor='w')
        ttk.Label(outer,text='识别截图 · 核对反馈 · 找出候选词    |    支持 5–10 个字母，离线运行',style='Sub.TLabel').pack(anchor='w',pady=(3,16))
        bar=ttk.Frame(outer);bar.pack(fill='x')
        self.open_button=ttk.Button(bar,text='导入截图',command=self.open_file);self.open_button.pack(side='left',padx=(0,8))
        self.paste_button=ttk.Button(bar,text='读取剪贴板',command=self.paste);self.paste_button.pack(side='left',padx=(0,8))
        self.crop_button=ttk.Button(bar,text='裁剪图片',command=self.crop);self.crop_button.pack(side='left',padx=(0,8))
        ttk.Button(bar,text='载入示例',command=self.demo).pack(side='left',padx=(0,8))
        ttk.Button(bar,text='使用说明',command=self.help).pack(side='right')
        settings=ttk.Frame(outer);settings.pack(fill='x',pady=(14,8))
        ttk.Label(settings,text='单词长度').pack(side='left')
        self.length=tk.StringVar(value='自动识别')
        self.length_box=ttk.Combobox(settings,textvariable=self.length,state='readonly',values=['自动识别']+list(map(str,range(5,11))),width=10)
        self.length_box.pack(side='left',padx=8);self.length_box.bind('<<ComboboxSelected>>',self.length_changed)
        ttk.Button(settings,text='手动录入 / 清空',command=self.manual).pack(side='left',padx=8)
        self.common=tk.BooleanVar(value=False)
        ttk.Checkbutton(settings,text='仅常用词',variable=self.common,command=self.solve).pack(side='right')
        self.status=tk.StringVar(value='导入游戏截图，或复制图片后按 Ctrl+V。也可直接手动录入。')
        ttk.Label(outer,textvariable=self.status,style='Sub.TLabel',wraplength=1010).pack(anchor='w',pady=(0,12))
        content=ttk.Panedwindow(outer,orient='horizontal');content.pack(fill='both',expand=True)
        left=ttk.Frame(content);right=ttk.Frame(content,padding=(20,0,0,0));content.add(left,weight=3);content.add(right,weight=2)
        ttk.Label(left,text='截图预览',font=('Microsoft YaHei UI',11,'bold')).pack(anchor='w')
        self.preview=tk.Canvas(left,bg='white',height=168,highlightthickness=1,highlightbackground='#dce1e9')
        self.preview.pack(fill='x',pady=(8,12));self.preview.bind('<Configure>',lambda e:self.draw_preview())
        ttk.Label(left,text='核对识别结果',font=('Microsoft YaHei UI',11,'bold')).pack(anchor='w')
        ttk.Label(left,text='修改左侧单词；点击方格切换 灰 → 黄 → 绿，右键可直接选色。',style='Sub.TLabel',wraplength=620).pack(anchor='w',pady=(4,8))
        scrollframe=ttk.Frame(left);scrollframe.pack(fill='both',expand=True)
        self.rows_canvas=tk.Canvas(scrollframe,bg='#f5f6fa',highlightthickness=0,height=245)
        scroll=ttk.Scrollbar(scrollframe,orient='vertical',command=self.rows_canvas.yview);scroll.pack(side='right',fill='y');self.rows_canvas.pack(side='left',fill='both',expand=True)
        self.rows_canvas.configure(yscrollcommand=scroll.set)
        self.rows_inner=ttk.Frame(self.rows_canvas);self.rows_canvas.create_window((0,0),window=self.rows_inner,anchor='nw')
        self.rows_inner.bind('<Configure>',lambda e:self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox('all')))
        actions=ttk.Frame(left);actions.pack(side='bottom',fill='x',pady=(10,0),before=scrollframe)
        ttk.Button(actions,text='+ 添加一行',command=self.add_row).pack(side='left')
        ttk.Button(actions,text='推导候选词',command=self.solve).pack(side='right')
        ttk.Label(right,text='候选答案',font=('Microsoft YaHei UI',11,'bold')).pack(anchor='w')
        self.answer=tk.StringVar(value='等待截图')
        ttk.Label(right,textvariable=self.answer,font=('Consolas',24,'bold'),foreground='#527346').pack(anchor='w',pady=(10,4))
        self.count=tk.StringVar(value='按英文使用频率排序，排名并非确定概率。')
        ttk.Label(right,textvariable=self.count,style='Sub.TLabel',wraplength=345).pack(anchor='w',pady=(0,10))
        tableframe=ttk.Frame(right);tableframe.pack(fill='both',expand=True)
        self.table=ttk.Treeview(tableframe,columns=('word','frequency'),show='headings',selectmode='browse')
        self.table.heading('word',text='候选词');self.table.heading('frequency',text='常用程度')
        self.table.column('word',width=195,anchor='w');self.table.column('frequency',width=105,anchor='center')
        scrollbar=ttk.Scrollbar(tableframe,orient='vertical',command=self.table.yview);self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side='left',fill='both',expand=True);scrollbar.pack(side='right',fill='y');self.table.bind('<Double-1>',lambda e:self.copy())
        resultbar=ttk.Frame(right);resultbar.pack(side='bottom',fill='x',pady=(10,0),before=tableframe)
        ttk.Button(resultbar,text='复制候选词',command=self.copy).pack(side='left')
        ttk.Button(resultbar,text='导入自定义词库',command=self.import_words).pack(side='right')
        ttk.Label(outer,text='灰色重复字母会限制数量；空白行不参与筛选。橙色边框表示字母需要核对。',style='Sub.TLabel').pack(side='bottom',anchor='w',pady=(16,0),before=content)
        for _ in range(3):self.add_row()
        self.bind('<Control-v>',self.global_paste);self.bind('<Control-V>',self.global_paste)
        self.bind('<Control-o>',lambda e:self.open_file());self.after(100,self.poll)
        if demo:self.after(250,self.demo)
        elif initial:self.after(250,lambda:self.load_path(initial))
    def close(self):self.closed=True;self.destroy()
    def global_paste(self,e):
        if isinstance(self.focus_get(),(tk.Entry,ttk.Entry)):return
        self.paste();return 'break'
    def selected_length(self):return None if self.length.get()=='自动识别' else int(self.length.get())
    def length_changed(self,e=None):
        if self.busy:return
        n=self.selected_length()
        if n and n!=self.n:
            self.n=n;self.reset_rows();self.clear_results();self.status.set(f'已切换为 {n} 个字母。请重新识别图片或填写猜词。')
            if self.image:self.load_image(self.image,'当前截图')
    def reset_rows(self,values=None):
        for row in self.rows:row.frame.destroy()
        self.rows=[]
        if values:
            for word,marks,conf in values:self.add_row(word,marks,conf)
        else:
            for _ in range(3):self.add_row()
    def add_row(self,word='',marks=None,conf=None):
        if len(self.rows)>=12:return
        self.rows.append(GuessRow(self,len(self.rows)+1,word,marks,conf))
    def remove_row(self,row):
        row.frame.destroy();self.rows.remove(row)
        for i,r in enumerate(self.rows):r.label.configure(text=f'{i+1:02}')
        self.solve()
    def manual(self):
        if self.busy:return
        self.n=self.selected_length() or self.n;self.length.set(str(self.n));self.reset_rows();self.clear_results()
        self.status.set(f'手动录入：每行填写 {self.n} 个字母，再点击方格设置颜色。')
    def clear_results(self):
        self.table.delete(*self.table.get_children());self.answer.set('等待线索');self.count.set('按英文使用频率排序，排名并非确定概率。');self.all_results=[]
    def open_file(self):
        if self.busy:return
        p=filedialog.askopenfilename(title='选择游戏截图',filetypes=[('图片文件','*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff'),('所有文件','*.*')])
        if p:self.load_path(p)
    def load_path(self,path):
        try:
            with Image.open(path) as im:image=ImageOps.exif_transpose(im).convert('RGB').copy()
            self.load_image(image,Path(path).name)
        except Exception as e:messagebox.showerror('无法打开图片',str(e))
    def paste(self):
        if self.busy:return
        try:
            value=ImageGrab.grabclipboard()
            if isinstance(value,Image.Image):self.load_image(value.copy(),'剪贴板图片');return
            if isinstance(value,list) and value:self.load_path(value[0]);return
        except Exception:pass
        try:
            text=self.clipboard_get().strip().strip('"')
            if Path(text).is_file():self.load_path(text);return
        except Exception:pass
        messagebox.showinfo('剪贴板中没有图片','请先复制截图图片，或复制图片文件，再点击“读取剪贴板”。')
    def crop(self):
        if self.busy:return
        if self.image is None:messagebox.showinfo('请先导入图片','导入截图后可框选棋盘区域。');return
        CropDialog(self,self.image,self.load_image)
    def demo(self):
        if self.busy:return
        self.length.set('自动识别');self.load_path(resource('sample.png'))
    def load_image(self,image,source):
        if self.busy:return
        self.image=image.convert('RGB');self.image.thumbnail((3000,3000),Image.Resampling.LANCZOS)
        self.draw_preview();self.busy=True;self.clear_results();self.status.set(f'正在识别 {source}，请稍候…')
        self.open_button.configure(state='disabled');self.paste_button.configure(state='disabled');self.crop_button.configure(state='disabled');self.length_box.configure(state='disabled')
        target=self.image.copy();length=self.selected_length()
        def work():
            com=ctypes.windll.ole32.CoInitializeEx(None,0)
            try:
                if self.recognizer is None:self.recognizer=Recognizer()
                self.events.put(('board',self.recognizer.read(target,length)))
            except Exception as e:self.events.put(('error',str(e)))
            finally:
                if com in (0,1):ctypes.windll.ole32.CoUninitialize()
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        if self.closed:return
        try:
            kind,value=self.events.get_nowait();self.busy=False
            for b in (self.open_button,self.paste_button,self.crop_button):b.configure(state='normal')
            self.length_box.configure(state='readonly')
            if kind=='error':
                self.status.set(value);messagebox.showinfo('需要调整图片',value)
            else:
                self.n=value.length;self.reset_rows([(''.join(t.letter for t in row),[t.mark for t in row],[t.confidence for t in row]) for row in value.rows])
                self.status.set(f'识别到 {value.length} 列、{len(value.rows)} 行。请核对下方字母和颜色。'+(' '+value.warnings[0] if value.warnings else ''))
                self.solve()
        except queue.Empty:pass
        self.after(100,self.poll)
    def draw_preview(self):
        if self.image is None:
            self.preview.delete('all');self.preview.create_text(max(150,self.preview.winfo_width()/2),80,text='截图会显示在这里',fill='#8992a2',font=('Microsoft YaHei UI',12));return
        im=self.image.copy();im.thumbnail((max(100,self.preview.winfo_width()-12),158),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(im);self.preview.delete('all');self.preview.create_image(self.preview.winfo_width()/2,84,image=self.photo,anchor='center')
    def solve(self):
        if self.busy:return
        rows=[]
        for i,row in enumerate(self.rows):
            word=row.var.get().strip().upper()
            if not word:continue
            if len(word)!=self.n or not word.isascii() or not word.isalpha():
                self.clear_results();self.answer.set('请补全猜词');self.count.set(f'第 {i+1} 行需要 {self.n} 个英文字母。');return
            if any(m<0 for m in row.marks):
                self.clear_results();self.answer.set('请确认颜色');self.count.set(f'第 {i+1} 行有未确认的反馈颜色。');return
            rows.append((word,row.marks))
        if not rows:self.clear_results();return
        found=self.solver.solve(self.n,rows,self.common.get());self.all_results=found
        self.table.delete(*self.table.get_children())
        if not found:
            self.answer.set('没有匹配词');self.count.set('请核对字母和颜色，取消“仅常用词”，或导入游戏词库。');return
        self.answer.set(found[0][0])
        self.count.set('仅剩 1 个符合线索的词。' if len(found)==1 else f'{len(found):,} 个词符合线索，按使用频率排序。'+(' 显示前 500 个。' if len(found)>500 else ''))
        for word,score in found[:500]:
            label='非常常用' if score>=5 else '常用' if score>=4 else '较常见' if score>=3 else '较少见' if score>=2 else '罕见'
            self.table.insert('', 'end', values=(word,label))
        if self.table.get_children():self.table.selection_set(self.table.get_children()[0])
    def copy(self):
        selected=self.table.selection()
        if not selected:return
        word=self.table.item(selected[0],'values')[0];self.clipboard_clear();self.clipboard_append(word);self.status.set(f'已复制 {word}。')
    def import_words(self):
        p=filedialog.askopenfilename(title='导入 UTF-8 单词列表',filetypes=[('文本文件','*.txt *.csv'),('所有文件','*.*')])
        if not p:return
        try:n=self.solver.import_words(p);self.status.set(f'本次运行已加入 {n:,} 个自定义词。');self.solve()
        except Exception as e:messagebox.showerror('无法导入词库',str(e))
    def help(self):
        messagebox.showinfo('使用说明',
            '1. 将单词长度设为自动识别，或选择游戏的 5–10 个字母。\n'
            '2. 导入截图，或复制图片后点击“读取剪贴板” / 按 Ctrl+V。\n'
            '3. 核对字母和颜色；不清楚时先裁剪到棋盘，再重新识别。\n'
            '4. 左侧输入框可改字母；方格左键切色，右键直接选择颜色。\n'
            '5. 点击“推导候选词”；双击候选词即可复制。\n\n'
            '规则：先分配绿色，再从左到右分配黄色。重复字母的灰色会限制该字母的数量。\n'
            '候选词按常用程度排序，不代表游戏官方答案概率。\n'
            '内置约 9.3 万个 5–10 字母词及美式、英式拼写。可导入 UTF-8 文本词库，每行一个词；仅在本次运行生效。\n'
            '截图只在本机处理，不联网。Windows 英语 OCR 不可用时会使用内置字形识别，请仔细核对。\n'
            '无法保证识别每一种字体、主题或模糊截图；真实答案也可能不在内置词库中。\n'
            '“载入示例”可验证程序，示例答案为 INDUSTRIAL。')

def diagnose(path,report):
    try:
        b=Recognizer().read(Image.open(path))
        rows=[(''.join(t.letter for t in row),[t.mark for t in row]) for row in b.rows]
        result={'length':b.length,'rows':rows,'warnings':b.warnings,'candidates':Solver().solve(b.length,rows)}
    except Exception as e:result={'error':str(e),'traceback':traceback.format_exc()}
    Path(report).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    if '--diagnose' in sys.argv:
        i=sys.argv.index('--diagnose');diagnose(sys.argv[i+1],sys.argv[i+2])
    else:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:pass
        app=App(initial=sys.argv[1] if len(sys.argv)>1 and sys.argv[1]!='--demo' else None,demo='--demo' in sys.argv);app.mainloop()
