"""Textes et boutons entiers à la taille minimale de la fenêtre : tableau de bord, investigations, recherche.
Vraie fenêtre, base temporaire, aucun réseau, config.ini jamais lu ni écrit."""
import os
import tempfile
import time
import tkinter as tk
from tkinter import font, ttk

import osint_launcher as ol
import store
import theme


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def cut(top):
    """[(texte, pixels manquants)] des étiquettes et boutons affichés moins larges ou moins hauts que leur contenu."""
    out = []
    for w in walk(top):
        if w.winfo_class() not in ('TLabel', 'Label', 'TButton') or not w.winfo_manager():
            continue
        parent = w.nametowidget(w.winfo_parent())
        if parent.winfo_class() in ('TEntry', 'TCombobox', 'Text'):  # exemple grisé dans un champ
            continue
        if not parent.winfo_viewable():
            continue
        limit = min(parent.winfo_rootx() + parent.winfo_width(), top.winfo_rootx() + top.winfo_width())
        shown = min(w.winfo_width(), limit - w.winfo_rootx()) if w.winfo_ismapped() else 0
        bottom = parent.winfo_rooty() + parent.winfo_height()
        tall = min(w.winfo_height(), bottom - w.winfo_rooty()) if w.winfo_ismapped() else 0
        miss = max(w.winfo_reqwidth() - shown, w.winfo_reqheight() - tall)
        if miss > 1:
            out.append((str(w.cget('text')), miss))
    return out


def pump(top):
    for _ in range(6):
        top.update()
        time.sleep(0.02)


# --- theme.flow : passe à la ligne, revient sur une ligne, suit un bouton dont le texte change
root = tk.Tk()
root.geometry('600x200')
bar = ttk.Frame(root)
bar.pack(fill='x')
btns = [ttk.Button(bar, text=t) for t in ('Enregistrer', 'Archiver', 'Supprimer')]
theme.flow(bar)
pump(root)
assert len({b.winfo_y() for b in btns}) == 1 and not cut(root), cut(root)
one = bar.winfo_height()
root.geometry(f'{btns[0].winfo_reqwidth() + btns[1].winfo_reqwidth() + 20}x200')
pump(root)
assert btns[2].winfo_y() > btns[0].winfo_y() and bar.winfo_height() > one and not cut(root), cut(root)
root.geometry('600x200')
pump(root)
assert len({b.winfo_y() for b in btns}) == 1 and bar.winfo_height() == one
btns[0].configure(text='Enregistrer les modifications')
pump(root)
assert btns[1].winfo_x() >= btns[0].winfo_x() + btns[0].winfo_reqwidth()
root.destroy()

# --- theme.scroll_page : barre seulement si la hauteur manque, molette, clavier, retour en haut
def seen(w, view):
    return w.winfo_rooty() >= view.winfo_rooty() and w.winfo_rooty() + w.winfo_height() <= view.winfo_rooty() + view.winfo_height()


root = tk.Tk()
root.geometry('300x600')
page = ttk.Frame(root)
page.pack(fill='both', expand=True)
body = theme.scroll_page(page)
view = body.master
clicks = []
btns = [ttk.Button(body, text=f'Bouton {i}', command=lambda i=i: clicks.append(i)) for i in range(10)]
for b in btns:
    b.pack()
pump(root)
bar = next(w for w in page.winfo_children() if w.winfo_class() == 'TScrollbar')
assert not bar.winfo_ismapped() and all(seen(b, view) for b in btns)
btns[0].event_generate('<MouseWheel>', delta=-120)
pump(root)
assert seen(btns[0], view), 'rien à faire défiler : la page ne bouge pas'
root.geometry('300x120')
pump(root)
assert bar.winfo_ismapped() and seen(btns[0], view) and not seen(btns[9], view)
assert bar.get()[0] == 0 and abs(bar.get()[1] - view.winfo_height() / body.winfo_height()) < 0.01, bar.get()
btns[9].event_generate('<<TraverseIn>>')
pump(root)
assert seen(btns[9], view), 'bouton atteint au clavier hors de vue'
btns[9].invoke()
assert clicks == [9]
for _ in range(20):
    btns[9].event_generate('<MouseWheel>', delta=120)
pump(root)
assert seen(btns[0], view) and bar.get()[0] == 0
for _ in range(20):
    btns[0].event_generate('<MouseWheel>', delta=-120)
pump(root)
assert seen(btns[9], view) and bar.get()[1] == 1
root.tk.call(bar.cget('command'), 'moveto', '0')
pump(root)
assert seen(btns[0], view)
root.geometry('300x600')
pump(root)
assert not bar.winfo_ismapped() and all(seen(b, view) for b in btns)
root.destroy()

# --- vraie fenêtre à sa taille minimale
with tempfile.TemporaryDirectory() as tmp:
    store.DB_FILE = os.path.join(tmp, 'noctule.db')
    ol.settings.put = lambda *a, **k: None
    ol.settings.get = lambda *a, **k: ''
    ol.App.update_startup = lambda self: None
    db = store.Store(store.DB_FILE)
    inv = db.create('Exemple Société', 'example.com')
    app = ol.App(onboarding=False)
    app.set_active(inv)
    w, h = app.minsize()
    app.geometry(f'{w}x{h}')
    for name in ('dashboard', 'investigations'):
        app.show(name)
        pump(app)
        assert not cut(app.pages[name]), (name, cut(app.pages[name]))
        for tv in (x for x in walk(app.pages[name]) if x.winfo_class() == 'Treeview' and x.master.master.winfo_viewable()):
            assert tv.winfo_ismapped() and tv.winfo_height() >= 40, (name, 'liste écrasée', tv.winfo_height())
    for tv in (app.pages['investigations'].tv, app.pages['dashboard'].inv_tv):
        assert sum(tv.column(c, 'width') for c in tv['columns']) <= tv.winfo_width(), 'colonne de la liste hors cadre'
        day = tv.item(tv.get_children()[0], 'values')[2]
        need = font.Font(app, ttk.Style(app).lookup('Treeview', 'font') or 'TkDefaultFont').measure(day)
        assert len(day) == 16 and tv.column('upd', 'width') >= need + 8, ('date coupée', day, tv.column('upd', 'width'), need)
    chart = app.pages['dashboard'].chart
    assert chart.bbox('all')[2] <= chart.winfo_width(), 'histogramme hors cadre'
    for name in ('assistant', 'settings'):  # dernières entrées du menu : atteintes au clavier puis cliquées
        btn = app.nav_btns[name]
        btn.event_generate('<<TraverseIn>>')
        pump(app)
        assert seen(btn, btn.master.master.master), (name, 'hors du menu')
        btn.invoke()
        assert app.page_name == name
    app.show('search')
    for cat in ol.CATEGORIES:
        app.search_category(cat)
        for i in range(app.tool_list.size()):
            app.tool_list.selection_clear(0, 'end')
            app.tool_list.selection_set(i)
            app.show_tool()
            pump(app)
            assert not cut(app), (app.current['name'], cut(app))
    app.destroy()
print('TEST LAYOUT OK')
